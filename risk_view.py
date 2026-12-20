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
    """(code, weeks in the current stage, capped) for the last completed week, or None without 44 weeks of data.
    capped: the run starts with the series, so the stock may have been in the stage longer."""
    codes = sb.substages(close).tolist()
    if not codes or codes[-1] is None:
        return None
    stage, weeks = codes[-1][0], 0
    for c in reversed(codes):
        if c is None or c[0] != stage:
            break
        weeks += 1
    return codes[-1], weeks, weeks == sum(c is not None for c in codes)


def fetch(root=ROOT, log=print):
    import yfinance as yf
    import engine
    from weinstein_backtest import weekly
    symbols = {t: d['yf'] for t, d in engine.DATA.items() if d.get('yf')}
    raw = yf.download(sorted(set(symbols.values())), period='3y', auto_adjust=True, progress=False, threads=False,
                      group_by='ticker')
    have = set(raw.columns.get_level_values(0)) if not raw.empty else set()
    rows, missing, weeks = {}, [], set()
    for ticker, sym in sorted(symbols.items()):
        if sym not in have:
            missing.append(ticker)
            continue
        w = weekly(raw[sym][['Open', 'High', 'Low', 'Close', 'Volume']])['Close'].dropna()
        now = current(w) if len(w) else None
        if now is None:
            missing.append(ticker)
            continue
        rows[ticker] = dict(code=now[0], weeks=now[1], capped=now[2])
        weeks.add(str(w.index[-1].date()))
    out = dict(schema='risk-view-v1', fetched_at=datetime.now(timezone.utc).isoformat(timespec='seconds'),
               week=max(weeks) if weeks else None, rows=rows, missing=missing)
    path = Path(root) / DATA
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(out, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    log(f'risk-view: {len(rows)} stocks, {len(missing)} without data, week {out["week"]}')
    return out


def _load(path):
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


def render(data, backtest, record):
    e = html.escape
    subs = (backtest or {}).get('test13', {}).get('subs', {})
    order = sorted((s for s in NAME if (subs.get(s) or {}).get('crash') is not None), key=lambda s: subs[s]['crash'])
    rows = (data or {}).get('rows', {})
    if not order or not rows:
        body = '<p class="warn">Sin datos todavía: falta risk-view/substages.json o backtests/substage.json.</p>'
        return _page(body, '')
    groups = {s: [] for s in order}
    for ticker, row in rows.items():
        if row.get('code') not in groups:
            continue
        op = ((record or {}).get(ticker) or {}).get('opportunity') or {}
        score = op.get('score') if isinstance(op.get('score'), (int, float)) else None
        groups[row['code']].append(dict(t=ticker, label=op.get('label'), score=score, weeks=row.get('weeks'),
                                        capped=row.get('capped')))
    lo, hi = subs[order[0]]['crash'], subs[order[-1]]['crash']
    sections = []
    for i, s in enumerate(order, 1):
        x, color = subs[s], STAGE_COLOR[s[0]]
        width = 30 + 70 * ((x['crash'] - lo) / (hi - lo) if hi > lo else 0)
        items = sorted(groups[s], key=lambda r: (r['score'] is None, -(r['score'] or 0), r['t']))
        lines = ''.join(
            f'<div class="row"><b>{e(r["t"])}</b>'
            f'<span style="color:{LABEL_COLOR.get(r["label"], "#6e7681")}">{e(r["label"] or "sin etiqueta")}</span>'
            f'<span class="sc">{"" if r["score"] is None else f"{r["score"]:.1f}"}</span>'
            f'<span class="wk">{"≥" if r["capped"] else ""}{r["weeks"]} sem</span></div>' for r in items)
        thin = (' · <i>pocos datos</i>' if (x.get('share') or 0) < THIN else '')
        excess = '' if x.get('excess') is None else f' · exceso medio 13 sem {100 * x["excess"]:+.1f} %'
        sections.append(
            f'<section style="border-top:3px solid {color}"><h2><span class="pr">{i}</span>Fase {e(NAME[s])}'
            f'<small>{len(items)}</small></h2><p class="d">{e(DESC[s])}</p>'
            f'<p class="d">Desplomes ≥20 % en 13 semanas: <b>{100 * x["crash"]:.1f} %</b>{excess}{thin}</p>'
            f'<div class="bar"><div style="width:{width:.0f}%;background:{color}"></div></div>{lines}</section>')
    missing = data.get('missing') or []
    sub = (f'{sum(len(g) for g in groups.values())} acciones · semana al {e(str(data.get("week")))} · grupos de menor '
           'a mayor riesgo medido · dentro de cada grupo: nota del modelo, de mayor a menor')
    foot = ('Riesgo: proporción de semanas-acción, 2010–hoy, en que el cierre semanal cayó al menos un 20 % en las 13 '
            'semanas siguientes (backtests/substage.md; universo actual, con sesgo de supervivencia).<br>'
            'Fase: cierre semanal frente a la media de 40 semanas y su pendiente a 4 semanas. Inicial = 8 semanas o '
            'menos en la fase; final = más de 8 (la fase 2 también es final si el precio supera la media en más de un '
            '25 %). «≥» = la serie de 3 años empieza ya en esa fase.<br>'
            + (f'Sin datos suficientes: {e(", ".join(missing))}.<br>' if missing else '')
            + 'Solo vista: ninguna etiqueta, nota ni regla de compra o venta lee esta página.')
    body = ('<p class="warn">Esto ordena por <b>riesgo</b>, no por rentabilidad esperada. En el backtest (2010–hoy) '
            'ninguna subfase predice la rentabilidad de forma fiable. La compra la sigue decidiendo el modelo.</p>'
            f'<div class="grid">{"".join(sections)}</div><footer>{foot}</footer>')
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
            '.row{display:grid;grid-template-columns:64px 1fr 36px 58px;font-size:12.5px;padding:3px 0;'
            'border-bottom:1px solid #30363d}.sc{text-align:right;color:#c9d1d9}.wk{text-align:right;color:#9aa0a6}'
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
