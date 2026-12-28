"""InvestorAce™ daily alert (owner, 28 Dec 2026: "daily alert for overbought, strong buying in the S&P 500 and the NYSE,
strong selling too; everything daily"). After each US close, for S&P 500 members and all other NYSE companies:

  overbought      up 2 or more standard deviations with RSI(14) >= 70, any volume (sigma_move_study.py: the 2-3 sigma cell
                  passed as a warning; above 3 sigma was information there)
  strong buying   volume >= 2x its 20-session mean, close above the previous close
  strong selling  volume >= 2x, close below the previous close

Same definitions and liquidity (close >= $5, $1M a day) as volume_day_study.py. Written in Spanish to
volume-alert/<session>.md and latest.json; the workflow posts alert-message.txt once per session on issue 241, so GitHub
notifies the user, and volume_alert_view.py shows it as the orange tab of the dashboard. Information only: no score, label, order or trading rule reads it. The studies covered NYSE and Nasdaq
together; the NYSE was not measured on its own.
"""
import json
import math
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

import hammer_allus_study as ha
import hammer_volume_study as hv
import insider_paper_watch as ip
import sigma_move_study as sm
import volume_day_direction_study as dd
import volume_day_signals as vs
import volume_day_study as vd
from volume_day_card import CROWDED, day, num, pct

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'volume-alert'
MESSAGE = ROOT / 'alert-message.txt'
ROWS = 12                    # rows per table in the message; the file of the day has all
MIN_SHARE = 0.7              # share of the stocks that must have the session's prices, else no alert is written
GROUPS = {'spx': 'S&P 500', 'nyse': 'NYSE (fuera del S&P 500)'}


def fetch_sec():
    import urllib.request
    agent = os.environ.get('SEC_USER_AGENT') or 'InvestorAce research bot research@example.com'
    req = urllib.request.Request(ha.TICKERS_URL, headers={'User-Agent': agent})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode('utf-8'))['data']


def universe(data, members):
    """{ticker: (group, name)}: S&P 500 members on any exchange, then the other NYSE companies."""
    name = {t: n for _, n, t, _ in data if t}
    nyse = set(ha.universe([r for r in data if r[3] == 'NYSE']))
    return {t: ('spx' if t in members else 'nyse', name.get(t, t)) for t in sorted(nyse | members)}


def reading(f):
    """The last session of one stock, or None when it is too thin or too new."""
    f = f.dropna(subset=['Close', 'Volume'])
    if len(f) < 62:
        return None
    c, v = f['Close'].to_numpy(float), f['Volume'].to_numpy(float)
    avg, dollar = v[-vd.VOL_WINDOW - 1:-1].mean(), (c * v)[-20:].mean()
    if not (c[-1] >= ha.MIN_PRICE and dollar >= ha.MIN_DOLLAR_VOL and avg > 0):
        return None
    row = {'ratio': v[-1] / avg, 'move': c[-1] / c[-2] - 1, 'rsi': float(dd.rsi(c)[-1]), 'sigma': float(sm.zscore(c)[-1]),
           'close': c[-1], 'dollar': dollar}
    return {k: float(x) if math.isfinite(x) else None for k, x in row.items()}


def overbought(r):
    return r['sigma'] is not None and r['rsi'] is not None and r['sigma'] >= 2 and r['rsi'] >= dd.OVERBOUGHT


def oversold(r):
    return r['sigma'] is not None and r['rsi'] is not None and r['sigma'] <= -2 and r['rsi'] <= dd.OVERSOLD


def lists(rows):
    rows = sorted(rows, key=lambda r: -r['dollar'])
    out = {('over', None): [r for r in rows if overbought(r)]}
    for side, sign in (('buy', 1), ('sell', -1)):
        for g in GROUPS:
            out[side, g] = [r for r in rows if r['group'] == g and r['ratio'] >= vd.LOW and sign * r['move'] > 0]
    return out


def mark(r):
    notes = [w for w, yes in (('sobrecompra', overbought(r)), ('sobreventa', oversold(r)),
                              ('más de 3×', r['ratio'] > vd.HIGH and r['move'] > 0)) if yes]
    return ', '.join(notes)


def table(rows, limit=None):
    L = ['| Acción | Día | Volumen | Tamaño | RSI | Etapa | Nota |', '|---|---:|---:|---:|---:|---:|---|']
    for r in rows[:limit]:
        name = r['name'].replace('|', ' ').replace('@', ' ')[:28]
        sigma = '—' if r['sigma'] is None else ('−' if r['sigma'] < 0 else '+') + num(abs(r['sigma'])) + 'σ'
        rsi = '—' if r['rsi'] is None else num(r['rsi'], 0)
        L.append(f'| **{r["ticker"]}** {name} | {pct(r["move"])} | {num(r["ratio"])}× | {sigma} | {rsi} | '
                 f'{r["stage"] or "no determinable"} | {mark(r)} |')
    if limit and len(rows) > limit:
        L += ['', f'… y {len(rows) - limit} más en el archivo del día.']
    return L


def report(d, limit=None):
    q, e = lists(d['rows']), d['edges']
    L = [f'### InvestorAce™ · Alerta diaria · {day(d["asof"])} {d["asof"][:4]}', '',
         f'Sobrecompra **{len(q["over", None])}** · compra fuerte **{len(q["buy", "spx"])}** S&P 500, '
         f'**{len(q["buy", "nyse"])}** NYSE · venta fuerte **{len(q["sell", "spx"])}** S&P 500, '
         f'**{len(q["sell", "nyse"])}** NYSE', '']
    if d['median_ratio'] >= CROWDED:
        L += [f'⚠️ La acción mediana negoció {num(d["median_ratio"])}× su volumen normal (vencimientos o índices): hoy el 2× dice '
              'poco de cada acción.', '']
    parts = [('⚠️ Sobrecompra (RSI ≥ 70 y subida de 2σ o más)', q['over', None])]
    parts += [(f'{"🟢 Compra" if s == "buy" else "🔴 Venta"} fuerte · {GROUPS[g]}', q[s, g]) for s in ('buy', 'sell') for g in GROUPS]
    for title, rows in parts:
        L += [f'#### {title}', '', *(table(rows, limit) if rows else ['Ninguna.']), '']
    L += ['**Cómo leerlo (backtests 2000–2026, 10 sesiones, frente a las demás acciones):** sobrecompra '
          f'{pct(e["over"], 2)}; compra 2–3× {pct(e["buy"], 2)}; compra de más de 3× '
          f'{pct(e["buy3"], 2)}; venta 2–3× en el S&P 500 {pct(e["sell"], 2)}, antes de costes. '
          'El NYSE no se midió por separado. Compra o venta fuerte = volumen de 2× o más con cierre al alza o a la baja. '
          'Ordenadas por dinero negociado.', '',
          'Información, no una orden de compra ni de venta. La nota del modelo no cambia.', '']
    return '\n'.join(L)


def scan(uni, end, fetch=vs.fetch_recent):
    """(session, rows, median volume ratio) of the last completed session."""
    idx = hv.download(['^GSPC'], fetch=fetch).get('^GSPC')
    if idx is None or idx.empty:
        raise SystemExit('no ^GSPC prices from Yahoo: no alert')
    session = idx.index[idx.index <= end][-1]
    rows, ratios, got, seen = [], [], 0, 0
    tickers = sorted(uni)
    for i in range(0, len(tickers), hv.CHUNK):
        for t, f in hv.download(tickers[i:i + hv.CHUNK], fetch=fetch).items():
            f = f[f.index <= end]
            seen += 1
            if not len(f) or f.index[-1] != session:
                continue
            got += 1
            r = reading(f)
            if r is None:
                continue
            ratios.append(r['ratio'])
            if (r['ratio'] >= vd.LOW and r['move']) or overbought(r):
                stage = ip.weekly_stage(f['Close'])
                rows.append({'ticker': t, 'group': uni[t][0], 'name': uni[t][1], **r, 'stage': stage[0] if stage else None})
        print(f'{min(i + hv.CHUNK, len(tickers))}/{len(tickers)}', file=sys.stderr, flush=True)
    if not ratios or got < MIN_SHARE * seen or seen < MIN_SHARE * len(uni):
        raise SystemExit(f'only {got} of {len(uni)} stocks have prices for {session.date()}: no alert')
    return str(session.date()), rows, float(np.median(ratios)), len(ratios)


def main(now=None):
    import panic_backtest as pb
    now = now or datetime.now(timezone.utc)
    MESSAGE.unlink(missing_ok=True)
    members = {pb.yahoo(t) for t in pb.fetch_members()[-1][1]}
    asof, rows, median, stocks = scan(universe(fetch_sec(), members), pd.Timestamp(vs.last_complete(now)))
    latest = OUT / 'latest.json'
    if latest.exists() and json.loads(latest.read_text(encoding='utf-8'))['asof'] >= asof:
        print(f'{asof} already reported.')
        return
    study, sigma = (json.loads((ROOT / 'backtests' / f).read_text(encoding='utf-8')) for f in ('volume_day.json', 'sigma_move.json'))
    c = study['cells']
    edges = {'over': sigma['cells']['up|2-3s|rsi']['now']['edge'], 'buy': c['up|2-3x|all']['edge'],
             'buy3': c['up|>3x|all']['edge'], 'sell': c['down|2-3x|member']['edge']}
    d = {'asof': asof, 'made': now.isoformat(timespec='seconds'), 'stocks': stocks, 'median_ratio': median, 'edges': edges, 'rows': rows}
    OUT.mkdir(exist_ok=True)
    (OUT / f'{asof}.md').write_text(report(d), encoding='utf-8')
    latest.write_text(json.dumps(d, indent=1, allow_nan=False) + '\n', encoding='utf-8')
    link = f'https://github.com/{os.environ.get("GITHUB_REPOSITORY", "Usubillaga/InvestorAce")}/blob/main/volume-alert/{asof}.md'
    MESSAGE.write_text(report(d, ROWS) + f'\n[Lista completa]({link})\n', encoding='utf-8')
    print(MESSAGE.read_text(encoding='utf-8'))


if __name__ == '__main__':
    main()
