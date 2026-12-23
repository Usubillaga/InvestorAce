"""The largest members of each index by weight, with their Weinstein stage (user's request, 13 Dec 2026).

TradingView's screener gives no market values, so the weights come from the top holdings that Yahoo publishes
for an ETF that tracks each index (the same source index_leaders.py uses for SPY and QQQ). An ETF's top holdings
are its ten largest positions, which for a full-replication fund are the ten largest index members by weight.
Each index lists its funds in order of preference; the first one with holdings wins.

Stage: signal_checks.falling_trend on about 13 months of adjusted daily closes (40-week average, slope over four
weeks), the same rule as the scorecards and the scanner. A member without enough history gets no stage rather than
a guessed one.

Network (Yahoo) only in GitHub Actions; build() and render_html() are pure and tested offline.
    python index_weights.py --output index-leaders/weights.json --html index-leaders/weights.html
"""
import argparse
import json
import re
from datetime import datetime, timezone
from html import escape
from pathlib import Path

import signal_checks

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / 'index-leaders' / 'weights.json'

# (index, market of bare numeric codes, funds in order of preference)
INDEXES = (
    ('S&P 500', 'US', ('SPY',)),
    ('Nasdaq-100', 'US', ('QQQ',)),
    ('Dow Jones', 'US', ('DIA',)),
    ('Russell 2000', 'US', ('IWM',)),
    ('DAX', 'DE', ('EXS1.DE', 'DAX')),
    ('Euro Stoxx 50', 'EU', ('FEZ', 'EXW1.DE')),
    ('Korea (MSCI Korea)', 'KR', ('EWY',)),
    ('China (MSCI China)', 'CN', ('MCHI', 'FXI')),
    ('China A-Aktien (CSI 300)', 'CN', ('ASHR',)),
    ('Japan (MSCI Japan)', 'JP', ('EWJ', 'DXJ')),
    ('Indien (MSCI India)', 'IN', ('INDA', 'EPI')),
)

TV_EXCHANGE = {'DE': 'XETR', 'F': 'FWB', 'KS': 'KRX', 'KQ': 'KRX', 'HK': 'HKEX', 'SS': 'SSE', 'SZ': 'SZSE',
               'PA': 'EURONEXT', 'AS': 'EURONEXT', 'BR': 'EURONEXT', 'LS': 'EURONEXT', 'MI': 'MIL', 'MC': 'BME',
               'L': 'LSE', 'T': 'TSE', 'NS': 'NSE', 'BO': 'BSE', 'SW': 'SIX', 'CO': 'OMXCOP', 'HE': 'OMXHEX', 'ST': 'OMXSTO'}
# Cash sweeps and money-market funds in an ETF's top holdings are not index members.
CASH = re.compile(r'cash fund|money market|treasury|liquidity fund|^usd\b|^cash\b', re.I)
CASH_SYMBOLS = {'XTSLA', 'USD', 'CASH'}
STAGE_TEXT = {1: 'Stufe 1 (Basis)', 2: 'Stufe 2 (Aufwärts)', 3: 'Stufe 3 (Top)', 4: 'Stufe 4 (Abwärts)'}


def yahoo_symbol(raw, market='US'):
    """Yahoo ticker for a holding symbol as the fund data spells it."""
    s = str(raw or '').strip().upper()
    if not s:
        return ''
    if re.fullmatch(r'[A-Z]+\.[A-Z]', s):              # US share class, BRK.B -> BRK-B
        return s.replace('.', '-')
    if '.' in s:
        return s
    if re.fullmatch(r'\d{6}', s):
        if market == 'KR':
            return s + '.KS'
        if market == 'CN':
            return s + ('.SS' if s[0] in '69' else '.SZ')
    if re.fullmatch(r'\d{1,5}', s) and market == 'CN':
        return s.lstrip('0').zfill(4) + '.HK'
    if re.fullmatch(r'\d{4}', s) and market == 'JP':
        return s + '.T'
    if re.fullmatch(r'[A-Z][A-Z0-9&-]*', s) and market == 'IN':
        return s + '.NS'
    return s


def tradingview_symbol(symbol):
    """EXCHANGE:TICKER for a non-US Yahoo symbol; None for US tickers (the exchange is not in the fund data)."""
    if '.' not in symbol:
        return None
    code, suffix = symbol.rsplit('.', 1)
    exchange = TV_EXCHANGE.get(suffix)
    if not exchange:
        return None
    if suffix == 'HK':
        code = code.lstrip('0') or '0'
    return f'{exchange}:{code}'


def is_cash(symbol, name):
    return str(symbol).split('.')[0].upper() in CASH_SYMBOLS or bool(CASH.search(str(name or '')))


def holdings_for(funds, market, fetch_holdings):
    """(fund, [(symbol, weight, name)]) from the first fund with holdings, or (None, [], errors)."""
    errors = []
    for fund in funds:
        try:
            rows = fetch_holdings(fund) or []
        except Exception as exc:                       # one fund failing must not stop the others
            errors.append(f'{fund}: {type(exc).__name__}: {exc}')
            continue
        rows = [(yahoo_symbol(s, market), float(w), str(n or s)) for s, w, n in rows
                if s and w is not None and w == w and not is_cash(s, n)]
        if rows:
            return fund, sorted(rows, key=lambda r: -r[1]), errors
        errors.append(f'{fund}: no holdings')
    return None, [], errors


def build(fetch_holdings, fetch_closes, now=None):
    """The weights file: per index its fund, top holdings, weights and stages."""
    now = now or datetime.now(timezone.utc)
    picked, errors = [], []
    for index, market, funds in INDEXES:
        fund, rows, errs = holdings_for(funds, market, fetch_holdings)
        errors += [f'{index}: {e}' for e in errs]
        picked.append((index, fund, rows))
    symbols = sorted({s for _, _, rows in picked for s, _, _ in rows})
    closes = fetch_closes(symbols) if symbols else {}
    indexes = []
    for index, fund, rows in picked:
        members = []
        for rank, (symbol, weight, name) in enumerate(rows, 1):
            trend = signal_checks.falling_trend(closes[symbol]) if symbol in closes else None
            gap = None
            if trend and trend.get('sma40'):
                gap = round((trend['close'] / trend['sma40'] - 1) * 100, 1)
            members.append(dict(rank=rank, symbol=symbol, name=name, weight=round(weight, 6),
                                tradingview=tradingview_symbol(symbol), trend=trend, sma40_gap_pct=gap,
                                stage=trend.get('stage') if trend else None))
        indexes.append(dict(index=index, fund=fund, members=members))
    weeks = [m['trend']['week'] for i in indexes for m in i['members'] if m['trend']]
    return dict(schema=1, generated_at=now.isoformat(timespec='seconds'), as_of=max(weeks) if weeks else None,
                source='Yahoo fund top holdings (ETF per index) and adjusted daily closes',
                method='Weinstein stage from signal_checks.falling_trend: 40-week average, slope over 4 weeks',
                indexes=indexes, errors=errors)


def stage_map(data):
    """{symbol: stage} of a weights file, members without a stage left out."""
    return {m['symbol']: m['stage'] for ix in (data or {}).get('indexes', []) for m in ix['members'] if m.get('stage')}


def stage_changes(previous, current):
    """Members whose Weinstein stage differs from the previous week (owner's request, 23 Dec 2026).

    previous is a {symbol: stage} map (stage_map of the previous file). One entry per symbol, with every index it
    leads; members new to a top ten have no previous stage and are left out, as are members without a stage."""
    def stages(data):
        out = {}
        for ix in (data or {}).get('indexes', []):
            for m in ix['members']:
                if m.get('stage'):
                    row = out.setdefault(m['symbol'], dict(symbol=m['symbol'], name=m['name'], stage=m['stage'],
                                                           gap=m.get('sma40_gap_pct'), indexes=[]))
                    row['indexes'].append(ix['index'])
        return out
    before, now = previous or {}, stages(current)
    changes = [dict(symbol=s, name=r['name'], indexes=r['indexes'], before=before[s], now=r['stage'],
                    sma40_gap_pct=r['gap'])
               for s, r in now.items() if s in before and before[s] != r['stage']]
    return sorted(changes, key=lambda c: (c['now'], c['symbol']))


def stage_counts(index):
    counts = {s: 0 for s in (1, 2, 3, 4)}
    counts[None] = 0
    for m in index['members']:
        counts[m['stage']] = counts.get(m['stage'], 0) + 1
    return counts


def changes_block(data):
    """Section listing the stage changes against the previous week, if the file carries them."""
    if 'stage_changes' not in data:
        return ''
    rows = ''.join(f"<tr><td><b>{escape(c['symbol'])}</b></td><td>{escape(c['name'])}</td>"
                   f"<td>{escape(', '.join(c['indexes']))}</td><td class='st s{c['before']}'>Stufe {c['before']}</td>"
                   f"<td class='st s{c['now']}'>Stufe {c['now']}</td><td class=n>"
                   f"{'' if c['sma40_gap_pct'] is None else format(c['sma40_gap_pct'], '+.1f') + '%'}</td></tr>"
                   for c in data['stage_changes'])
    since = escape(str(data.get('previous_as_of') or '–'))
    if not rows:
        return f'<section><h2>Stufenwechsel seit {since}</h2><p class=sub>Keine.</p></section>'
    return (f'<section><h2>Stufenwechsel seit {since}</h2><table><thead><tr><th>Ticker</th><th>Name</th>'
            f'<th>Index</th><th>vorher</th><th>jetzt</th><th>Abstand 40-W-Ø</th></tr></thead><tbody>{rows}'
            '</tbody></table></section>')


def render_html(data):
    """One printable page set: a table per index (rank, stock, weight, stage, gap to the 40-week average)."""
    def row(m):
        stage = m['stage']
        gap = '' if m['sma40_gap_pct'] is None else f"{m['sma40_gap_pct']:+.1f}%"
        close = '' if not m['trend'] else f"{m['trend']['close']:,.2f}"
        return (f"<tr><td>{m['rank']}</td><td><b>{escape(m['symbol'])}</b></td><td>{escape(m['name'])}</td>"
                f"<td class=n>{m['weight'] * 100:.2f}%</td><td class='st s{stage or 0}'>"
                f"{escape(STAGE_TEXT.get(stage, 'keine Stufe (zu kurze Historie)'))}</td>"
                f"<td class=n>{close}</td><td class=n>{gap}</td></tr>")

    blocks = []
    for ix in data['indexes']:
        c = stage_counts(ix)
        summary = ' · '.join(f'Stufe {s}: {c[s]}' for s in (1, 2, 3, 4)) + (f' · ohne: {c[None]}' if c[None] else '')
        body = ''.join(row(m) for m in ix['members']) or '<tr><td colspan=7>Keine Positionen verfügbar.</td></tr>'
        blocks.append(f"<section><h2>{escape(ix['index'])}</h2><p class=sub>ETF {escape(ix['fund'] or '–')} · "
                      f"Top {len(ix['members'])} nach Gewicht · {summary}</p><table><thead><tr><th>#</th>"
                      f"<th>Ticker</th><th>Name</th><th>Gewicht</th><th>Weinstein-Stufe</th><th>Kurs</th>"
                      f"<th>Abstand 40-W-Ø</th></tr></thead><tbody>{body}</tbody></table></section>")
    errors = ''.join(f'<li>{escape(e)}</li>' for e in data.get('errors') or [])
    return f"""<!doctype html><html lang=de><head><meta charset=utf-8><title>Index-Leader nach Gewicht</title>
<style>
body{{font-family:'DejaVu Sans',Arial,sans-serif;color:#15233b;margin:28px;font-size:12px}}
h1{{font-size:22px;margin:0}} h2{{font-size:15px;margin:18px 0 2px}} .sub{{color:#4a5d7a;margin:0 0 6px}}
.lead{{color:#4a5d7a;margin:4px 0 10px}} table{{border-collapse:collapse;width:100%}}
th,td{{padding:4px 6px;border-bottom:1px solid #d8e0ea;text-align:left}} th{{background:#eef2f7}}
.n{{text-align:right;white-space:nowrap}} .st{{font-weight:bold;white-space:nowrap}}
.s1{{color:#8a6d00}} .s2{{color:#11734b}} .s3{{color:#b45309}} .s4{{color:#b42318}} .s0{{color:#6b7280}}
section{{break-inside:avoid}} footer{{margin-top:16px;color:#4a5d7a;font-size:10px}}
</style></head><body><h1>InvestorAce · Index-Leader nach Gewicht</h1>
<p class=lead>Die zehn größten Positionen je Index (über einen ETF auf den Index) mit Weinstein-Stufe.
Woche bis {escape(str(data.get('as_of') or '–'))} · erstellt {escape(data['generated_at'])}</p>
{changes_block(data)}{''.join(blocks)}
<footer>Quelle: {escape(data['source'])}. Methode: {escape(data['method'])}. Gewichte sind ETF-Gewichte;
bei ETFs mit Stichprobe oder Kappung (MSCI) können sie vom Index abweichen. Keine Anlageempfehlung.
{f'<p>Lücken:</p><ul>{errors}</ul>' if errors else ''}</footer></body></html>"""


# ------------------------------------------------------------------ data (network; GitHub Actions)
def fetch_holdings(fund):
    import yfinance as yf
    frame = yf.Ticker(fund).funds_data.top_holdings
    return [(str(symbol), row.get('Holding Percent'), row.get('Name')) for symbol, row in frame.iterrows()]


def fetch_closes(symbols):
    import yfinance as yf
    raw = yf.download(symbols, period='13mo', auto_adjust=True, progress=False, threads=True,
                      group_by='column')['Close']
    if hasattr(raw, 'to_frame') and not hasattr(raw, 'columns'):
        raw = raw.to_frame(symbols[0])
    raw.index = raw.index.tz_localize(None) if raw.index.tz is not None else raw.index
    return {s: raw[s].dropna() for s in symbols if s in raw.columns and raw[s].notna().any()}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--output', default=str(OUTPUT))
    parser.add_argument('--html')
    parser.add_argument('--from-json', help='render an existing weights file without network')
    args = parser.parse_args(argv)
    if args.from_json:
        data = json.loads(Path(args.from_json).read_text(encoding='utf-8'))
    else:
        data = build(fetch_holdings, fetch_closes)
        out = Path(args.output)
        try:
            previous = json.loads(out.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            previous = None
        if previous and previous.get('as_of') and previous.get('as_of') != data.get('as_of'):
            data['previous_as_of'] = previous['as_of']
            data['previous_stages'] = stage_map(previous)
        elif previous and previous.get('as_of') == data.get('as_of') and 'previous_stages' in previous:
            # A second run in the same week (or one after a mid-week run) compares with the week before again,
            # with this run's fresh stages, not with itself.
            data['previous_as_of'] = previous.get('previous_as_of')
            data['previous_stages'] = previous['previous_stages']
        if 'previous_stages' in data:
            data['stage_changes'] = stage_changes(data['previous_stages'], data)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(data, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
        print(out)
    for ix in data['indexes']:
        stages = ' '.join(f"{m['symbol']}:{m['stage'] or '-'}" for m in ix['members'])
        print(f"{ix['index']} [{ix['fund']}] {stages}")
    for e in data.get('errors') or []:
        print('gap:', e)
    if 'stage_changes' in data:
        print(f"stage changes since {data.get('previous_as_of')}: {len(data['stage_changes'])}")
        for c in data['stage_changes']:
            print(f"  {c['symbol']} ({', '.join(c['indexes'])}): stage {c['before']} -> {c['now']}")
    if args.html:
        Path(args.html).write_text(render_html(data), encoding='utf-8')
        print(args.html)
    if not args.from_json and not any(ix['members'] for ix in data['indexes']):
        raise SystemExit('no holdings for any index')


if __name__ == '__main__':
    main()
