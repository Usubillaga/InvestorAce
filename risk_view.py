"""Universe grouped by measured crash risk of its Weinstein sub-stage (asked for on 20 Dec 2026). Display only.

fetch   weekly closes (3 years of daily Yahoo bars folded into weeks ending Friday; the week in progress is dropped)
        for every universe member -> risk-view/substages.json with each stock's sub-stage and weeks in its stage.
render  site page riesgo-desplome.html: the eight sub-stages ordered by the crash rate measured in
        backtests/substage.md (2010-now, 13 weeks), each group sorted by the model score of the current build.

The backtest found no sub-stage that predicts returns (all |t| < 2), so this page ranks risk, not buy priority.
No label, score or trading rule reads these files.
"""
import argparse
import html
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

import substage_backtest as sb

ROOT = Path(__file__).resolve().parent
DATA = Path('risk-view') / 'substages.json'
BACKTEST = Path('backtests') / 'substage.json'
PAGE = Path('riesgo-desplome.html')
NAME = {'2e': '2 inicial', '1l': '1 final', '1e': '1 inicial', '2l': '2 final', '4l': '4 final', '3e': '3 inicial',
        '4e': '4 inicial', '3l': '3 final'}
DESC = {'2e': 'Avance recién empezado', '2l': 'Avance maduro o extendido', '1e': 'Base recién formada',
        '1l': 'Base larga', '3e': 'Techo empezando', '3l': 'Techo largo', '4e': 'Caída recién empezada',
        '4l': 'Caída larga'}
STAGE_COLOR = {'1': '#d29922', '2': '#3fb950', '3': '#db6d28', '4': '#e5534b'}
LABEL_COLOR = {'Strong Buy': '#2ea043', 'Buy': '#3fb950', 'Hold Positive': '#9aa0a6', 'Hold Negative': '#c38a4f',
               'Sell': '#e5534b'}
THIN = 0.01                     # sub-stages under 1% of the backtest's observations get a "few data" note


def current(close):
    """dict(code, weeks, capped, bounce, vol) for the last completed week, or None without 44 weeks of data.
    capped: the run starts with the series, so the stock may have been in the stage longer."""
    st = sb.stages(close)
    if not len(st) or st['code'].iloc[-1] is None:
        return None
    known = int(st['code'].notna().sum())
    weeks = int(st['weeks'].iloc[-1])
    vol = sb.volatility(close).iloc[-1]
    return dict(code=st['code'].iloc[-1], weeks=weeks, capped=weeks >= known, bounce=bool(st['bounce'].iloc[-1]),
                vol=None if pd.isna(vol) else round(float(vol), 5))


def snapshot(weeklies):
    """{ticker: weekly closes} -> the risk-view file: each stock's sub-stage now and its volatility tercile."""
    rows, missing, weeks = {}, [], set()
    for ticker, w in sorted(weeklies.items()):
        w = w.dropna() if w is not None else w
        now = current(w) if w is not None and len(w) else None
        if now is None:
            missing.append(ticker)
            continue
        rows[ticker] = now
        weeks.add(str(w.index[-1].date()))
    tickers = sorted(rows)
    for ticker, b in zip(tickers, sb.terciles([rows[t]['vol'] for t in tickers])):
        rows[ticker]['vb'] = b
    return dict(schema='risk-view-v2', fetched_at=datetime.now(timezone.utc).isoformat(timespec='seconds'),
                week=max(weeks) if weeks else None, rows=rows, missing=missing)


def fetch(root=ROOT, log=print):
    import yfinance as yf
    import engine
    from weinstein_backtest import weekly
    symbols = {t: d['yf'] for t, d in engine.DATA.items() if d.get('yf')}
    raw = yf.download(sorted(set(symbols.values())), period='3y', auto_adjust=True, progress=False, threads=False,
                      group_by='ticker')
    have = set(raw.columns.get_level_values(0)) if not raw.empty else set()
    out = snapshot({t: weekly(raw[y][['Open', 'High', 'Low', 'Close', 'Volume']])['Close'] if y in have else None
                    for t, y in symbols.items()})
    path = Path(root) / DATA
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(out, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    log(f'risk-view: {len(out["rows"])} stocks, {len(out["missing"])} without data, week {out["week"]}')
    return out


def _load(path):
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


def stock_risk(row, backtest):
    """(crash rate, source) for one stock: its sub-stage x volatility tercile cell when the backtest found that
    volatility separates crash risk and the cell is large enough; otherwise the sub-stage's rate."""
    subs = backtest.get('test13', {}).get('subs', {})
    code = row.get('code')
    base = (subs.get(code) or {}).get('crash')
    cell = ((backtest.get('risk') or {}).get('grid', {}).get(code) or {}).get(row.get('vb')) or {}
    min_cell = (backtest.get('rule') or {}).get('min_cell', sb.MIN_CELL)
    if backtest.get('vol_passes') and cell.get('crash') is not None and cell.get('obs', 0) >= min_cell:
        return cell['crash'], 'cell'
    return base, 'stage'


VB_COLOR = {'L': '#3fb950', 'M': '#d29922', 'H': '#f85149'}


def matrix(backtest, today=None):
    """Sub-stage x volatility tercile table of crash rates, safest cells first marked; '' without the grid."""
    e = html.escape
    combos = backtest.get('combos') or {}
    if not combos:
        return ''
    min_cell = (backtest.get('rule') or {}).get('min_cell', 200)
    ok = sorted((c for c in combos if combos[c]['obs'] >= min_cell and combos[c]['crash'] is not None),
                key=lambda c: combos[c]['crash'])
    rank = {c: i for i, c in enumerate(ok, 1)}
    subs = (backtest.get('test13') or {}).get('subs') or {}
    order = sorted((s for s in NAME if (subs.get(s) or {}).get('crash') is not None), key=lambda s: subs[s]['crash'])
    cut = backtest.get('cutoffs') or {}
    head = ''.join(f'<th>{t}</th>' for t in ('Subfase', 'Vol. baja', 'Vol. media', 'Vol. alta'))
    body = ''
    for s in order:
        cells = ''
        for b in 'LMH':
            x = combos.get(s + b) or {}
            if s + b in rank:
                cells += (f'<td style="color:{risk_color(x["crash"])}">{100 * x["crash"]:.0f} %'
                          f'<small>#{rank[s + b]}</small></td>')
            else:
                cells += f'<td class="th">pocos datos ({x.get("obs", 0)})</td>'
        body += f'<tr><th>{e(NAME[s])}</th>{cells}</tr>'
    t = backtest.get('combo_test') or {}
    verdict = ('estable: el orden de 2010–17 se repitió en 2018–hoy' if t.get('passes') else
               'no estable: el orden de 2010–17 no se repitió en 2018–hoy')
    lo, hi = cut.get('low_mid'), cut.get('mid_high')
    limits = ('' if lo is None or hi is None else
              f'Volatilidad anual: baja hasta ~{100 * lo:.0f} %, media hasta ~{100 * hi:.0f} %, alta por encima '
              '(tercios del universo cada semana; valor típico 2010–hoy). ')
    if today and limits:
        limits += (f'Esta semana el universo está más agitado: baja hasta {100 * today[0]:.0f} %, media hasta '
                   f'{100 * today[1]:.0f} %. ')
    return (f'<div class="mx"><h3>Desplomes ≥20 % en 13 semanas por subfase y volatilidad (2010–hoy)</h3>'
            f'<table><tr>{head}</tr>{body}</table><p class="d">{limits}#1 = combinación más segura. '
            f'Orden de seguridad {e(verdict)} (Spearman {t.get("rho") or 0:.2f}). Menos riesgo no significa más '
            'rentabilidad.</p></div>')


def today_cutoffs(rows):
    """(top of the low tercile, top of the mid tercile) this week, annualised; None without all three terciles."""
    top = {}
    for row in rows.values():
        if row.get('vol') is not None and row.get('vb'):
            top[row['vb']] = max(top.get(row['vb'], 0), row['vol'] * 52 ** 0.5)
    return (top['L'], top['M']) if {'L', 'M', 'H'} <= set(top) else None


def risk_color(rate):
    """Green below 6 %, amber below 15 %, red from there: the colour follows the number."""
    return '#3fb950' if rate < 0.06 else '#d29922' if rate < 0.15 else '#f85149'


def _row(r, vb_name):
    e = html.escape
    color = LABEL_COLOR.get(r['label'], '#6e7681')
    score = '' if r['score'] is None else f"{r['score']:.1f}"
    risk = '' if r['risk'] is None else f"{100 * r['risk']:.0f} %"
    tone = '' if r['risk'] is None else f' style="color:{risk_color(r["risk"])}"'
    vol = '' if r.get('vol') is None else f"{100 * r['vol'] * 52 ** 0.5:.0f} %"
    vtone = VB_COLOR.get(r['vb'], '#9aa0a6')
    weeks = ('≥' if r['capped'] else '') + f"{r['weeks']} sem" + (' ↑' if r['bounce'] else '')
    return (f'<div class="row"><b>{e(r["t"])}</b><span style="color:{color}">{e(r["label"] or "sin etiqueta")}</span>'
            f'<span class="sc">{score}</span><span class="rk"{tone} title="{e(vb_name.get(r["vb"], ""))}">{risk}</span>'
            f'<span class="vo" style="color:{vtone}">{vol}</span><span class="wk">{weeks}</span></div>')


def render(data, backtest, record):
    e = html.escape
    backtest = backtest or {}
    subs = backtest.get('test13', {}).get('subs', {})
    order = sorted((s for s in NAME if (subs.get(s) or {}).get('crash') is not None), key=lambda s: subs[s]['crash'])
    rows = (data or {}).get('rows', {})
    if not order or not rows:
        body = '<p class="warn">Sin datos todavía: falta risk-view/substages.json o backtests/substage.json.</p>'
        return _page(body, '')
    per_stock = bool(backtest.get('vol_passes'))
    groups = {s: [] for s in order}
    for ticker, row in rows.items():
        if row.get('code') not in groups:
            continue
        op = ((record or {}).get(ticker) or {}).get('opportunity') or {}
        score = op.get('score') if isinstance(op.get('score'), (int, float)) else None
        risk, _ = stock_risk(row, backtest)
        groups[row['code']].append(dict(t=ticker, label=op.get('label'), score=score, weeks=row.get('weeks'),
                                        capped=row.get('capped'), bounce=row.get('bounce'), vb=row.get('vb'),
                                        vol=row.get('vol'), risk=risk))
    lo, hi = subs[order[0]]['crash'], subs[order[-1]]['crash']
    vb_name = {'L': 'vol. baja', 'M': 'vol. media', 'H': 'vol. alta'}
    sections = []
    for i, s in enumerate(order, 1):
        x, color = subs[s], STAGE_COLOR[s[0]]
        width = 30 + 70 * ((x['crash'] - lo) / (hi - lo) if hi > lo else 0)
        items = sorted(groups[s], key=lambda r: (r['risk'] if r['risk'] is not None else 9, r['score'] is None,
                                                 -(r['score'] or 0), r['t']))
        lines = ''.join(_row(r, vb_name) for r in items)
        thin = (' · <i>pocos datos</i>' if (x.get('share') or 0) < THIN else '')
        sections.append(
            f'<section style="border-top:3px solid {color}"><h2><span class="pr">{i}</span>Fase {e(NAME[s])}'
            f'<small>{len(items)}</small></h2><p class="d">{e(DESC[s])}</p>'
            f'<p class="d">Desplomes ≥20 % en 13 semanas (grupo): <b>{100 * x["crash"]:.1f} %</b>{thin}</p>'
            f'<div class="bar"><div style="width:{width:.0f}%;background:{color}"></div></div>'
            '<div class="row hd"><span>Acción</span><span>Modelo</span><span class="sc">Nota</span>'
            '<span class="rk">Riesgo</span><span class="vo">Vol.</span><span class="wk">En fase</span></div>'
            f'{lines}</section>')
    missing = data.get('missing') or []
    sub = (f'{sum(len(g) for g in groups.values())} acciones · semana al {e(str(data.get("week")))} · grupos de menor '
           'a mayor riesgo medido · dentro de cada grupo: riesgo de la acción, luego nota del modelo')
    risk_note = ('«Riesgo» de cada acción: tasa de desplomes de su subfase en su tercio de volatilidad de 26 semanas '
                 '(baja, media o alta dentro del universo esa semana). «Vol.»: volatilidad anualizada de la acción '
                 '(desviación de los rendimientos semanales de 26 semanas × √52), en verde, ámbar o rojo según su tercio.' if per_stock else
                 '«Riesgo»: la tasa de su subfase; en el backtest la volatilidad no separó el riesgo de forma fiable, '
                 'así que no se muestra un riesgo propio por acción.')
    foot = ('Riesgo: proporción de semanas-acción, 2010–hoy, en que el cierre semanal cayó al menos un 20 % en las 13 '
            'semanas siguientes (backtests/substage.md; universo actual, con sesgo de supervivencia). '
            f'{risk_note}<br>'
            'Fase (media de 40 semanas): fase 4 si el cierre está más de un 15 % por debajo de la media o sobre una '
            'media que cae (↑ = rebote dentro de la fase 4); fase 1 exige una media plana; un cambio de fase necesita '
            '2 cierres semanales seguidos. Inicial = 8 semanas o menos en la fase; final = más de 8 (la fase 2 también '
            'es final si el precio supera la media en más de un 25 %). «≥» = la serie de 3 años empieza ya en esa fase.<br>'
            + (f'Sin datos suficientes: {e(", ".join(missing))}.<br>' if missing else '')
            + 'Solo vista: ninguna etiqueta, nota ni regla de compra o venta lee esta página.')
    body = ('<p class="warn">Esto ordena por <b>riesgo</b>, no por rentabilidad esperada. En el backtest (2010–hoy) '
            'ninguna subfase predice la rentabilidad de forma fiable. La compra la sigue decidiendo el modelo.</p>'
            f'{matrix(backtest, today_cutoffs(rows))}<div class="grid">{"".join(sections)}</div><footer>{foot}</footer>')
    return _page(body, sub)


def _page(body, sub):
    return ('<!DOCTYPE html><html lang="es"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Riesgo de desplome · InvestorAce</title><style>'
            'body{margin:0;background:#1e2228;color:#e8eaed;font-family:Inter,system-ui,Arial,sans-serif}'
            'header{padding:24px 16px 8px;max-width:1600px;margin:auto;display:flex;justify-content:space-between;'
            'gap:16px;align-items:flex-end;flex-wrap:wrap}h1{margin:0;font-size:26px}'
            '.sub{color:#9aa0a6;font-size:14px;margin-top:6px}.brand{font-weight:800;font-size:20px}'
            '.warn{max-width:1568px;margin:8px auto;padding:10px 14px;border-left:3px solid #d29922;'
            'background:#2a2620;font-size:14px}'
            '.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:14px;padding:12px 16px;'
            'max-width:1600px;margin:auto;box-sizing:border-box}'
            'section{background:#262b32;border-radius:10px;padding:12px 14px}'
            'h2{margin:0;font-size:18px;display:flex;align-items:center;gap:8px}'
            'h2 small{color:#9aa0a6;font-weight:400;margin-left:auto}'
            '.pr{background:#3a414b;border-radius:50%;width:24px;height:24px;display:inline-flex;align-items:center;'
            'justify-content:center;font-size:13px}.d{color:#c9d1d9;font-size:12.5px;margin:5px 0}'
            '.bar{height:5px;background:#30363d;border-radius:3px;margin:6px 0 8px}.bar div{height:5px;border-radius:3px}'
            '.row{display:grid;grid-template-columns:52px 1fr 30px 38px 40px 60px;font-size:12.5px;padding:3px 0;'
            'border-bottom:1px solid #30363d}.hd{color:#9aa0a6;font-size:11px}.rk{text-align:right;color:#f0b37e}.sc{text-align:right;color:#c9d1d9}.wk{text-align:right;color:#9aa0a6}.vo{text-align:right}'
            '.mx{max-width:1568px;margin:8px auto;padding:10px 14px;background:#262b32;border-radius:10px}'
            '.mx h3{margin:0 0 6px;font-size:15px}.mx table{border-collapse:collapse;font-size:13px}'
            '.mx th,.mx td{padding:4px 12px;text-align:right;border-bottom:1px solid #30363d}.mx th:first-child{text-align:left}'
            '.mx td small{color:#9aa0a6;margin-left:6px;font-size:10.5px}.mx .th{color:#6e7681;font-size:11px}'
            'footer{color:#9aa0a6;font-size:12.5px;padding:10px 16px 28px;line-height:1.5;max-width:1600px;margin:auto}'
            '</style></head><body><header><div><h1>Universo por riesgo de desplome (subfase de Weinstein)</h1>'
            f'<div class="sub">{sub}</div></div><div class="brand">InvestorAce</div></header>{body}</body></html>')


def site_pages(root, build):
    """[(riesgo-desplome.html, page)] for the site build; a notice page while the data files are missing."""
    root = Path(root)
    record = (build or {}).get('record') if isinstance(build, dict) else None
    return [(PAGE, render(_load(root / DATA), _load(root / BACKTEST), record))]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['fetch', 'render'])
    parser.add_argument('output', nargs='?', type=Path, default=Path('research-output'))
    args = parser.parse_args()
    if args.command == 'fetch':
        fetch()
        return
    from evidence import current_build
    args.output.mkdir(parents=True, exist_ok=True)
    for path, page in site_pages(ROOT, current_build(ROOT / 'history')):
        (args.output / path).write_text(page, encoding='utf-8')
        print(args.output / path)


if __name__ == '__main__':
    main()
