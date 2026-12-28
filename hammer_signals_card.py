"""InvestorAce™ card: the latest 2x-volume hammer signals and what they did since (owner, 26 Dec 2026).

Data: research/hammer2x_signals_2026-12-24.json (signals from backtests/hammer_allus.json; prices after the signal
read by hand from TradingView daily bars). Usage: python hammer_signals_card.py -> earnings/hammer2x-signals-2026-12-26.*
"""
import json
import statistics
from pathlib import Path

import stage12_list as sl

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'research' / 'hammer2x_signals_2026-12-24.json'
OUT = ROOT / 'earnings' / 'hammer2x-signals-2026-12-26.html'


def _p(x, d=1):
    return f'{x * 100:+.{d}f}%'


def _c(x):
    return 'pos' if x > 0 else 'neg'


def build(d):
    rows = d['rows']
    ex = [r['ex'] for r in rows]
    stops = sum(r['stop'] is not None for r in rows)
    beat = sum(x > 0 for x in ex)
    body = []
    for r in rows:
        stop = f'hit, day {r["stop"]}' if r['stop'] is not None else 'not hit'
        body.append(
            f'<tr><td class="tk">{r["t"]}<br><span class="nt">{r["name"]}</span></td><td>{r["date"]}</td>'
            f'<td>{r["close"]:,.2f}</td><td>{r["low"]:,.2f}</td><td>{r["entry"]:,.2f}</td><td>{r["last"]:,.2f}</td>'
            f'<td class="{_c(r["ret"])}">{_p(r["ret"])}</td><td>{_p(r["spx"])}</td>'
            f'<td class="{_c(r["ex"])} v">{_p(r["ex"])}</td><td class="{_c(r["peak"])}">{_p(r["peak"])}'
            f' <span class="nt">d{r["peak_d"]}</span></td><td class="{"neg" if r["stop"] is not None else ""}">{stop}</td>'
            f'<td>{r["held"]}</td></tr>')
    html = f'''<!DOCTYPE html><html><head><meta charset="utf-8"><title>InvestorAce™ 2× hammer signals</title>
<style>{sl.CSS}.warn{{background:#fff4e5;border-left:5px solid #c77700;border-radius:8px;padding:12px 16px;margin:14px 0;font-size:14px;line-height:1.45}}</style></head>
<body><div class="wrap"><div class="hero"><div class="k">INVESTORACE™ · SIGNAL WATCH · {d["asof"]}</div>
<h1>Latest 2×-volume hammer signals</h1><p>Green hammer, volume ≥ 2× its 20-day average, after a 10-day fall, close above the
200-day SMA. Entry at the next open; returns to the close of {d["asof"]}.</p></div>
<div class="warn"><b>Not a buy list.</b> This rule failed the out-of-sample test: on 4,921 US stocks never in the S&amp;P 500
(1,774 signals since 2000) the 20-day excess was −0.08% against −0.21% after any uptrend day, −0.11 points since 2013,
t 1.3. It held only on S&amp;P 500 members, the sample it was found in. None of the 15 stocks below was in the S&amp;P 500.</div>
<div class="sum"><div><b>{len(rows)}</b>signals, Oct 19 – Dec 18</div><div><b class="{_c(statistics.mean(ex))}">{_p(statistics.mean(ex))}</b>mean vs S&amp;P 500 (median {_p(statistics.median(ex))})</div>
<div><b>{beat} / {len(rows)}</b>ahead of the S&amp;P 500</div><div><b>{stops} / {len(rows)}</b>closed below the hammer low</div></div>
<table class="t"><tr><th>Stock</th><th>Signal</th><th>Close</th><th>Hammer low</th><th>Entry (open)</th><th>Dec 24</th>
<th>Return</th><th>S&amp;P 500</th><th>vs S&amp;P</th><th>Best close</th><th>Close below low</th><th>Sessions</th></tr>
{"".join(body)}</table>
<div class="foot">Best close = highest close after the entry, with the session it came. "Close below low" = first close under the
hammer's low (the stop of the study). Signals 1–2 months old are too young to judge the 20-day rule on their own; the
card shows what happened, not an edge. SYNA and VREX traded in a narrow range after the signal [assumption: a pending
deal; not checked]. ACNB, FBIZ, BWFG and PLBC are four small banks that fell together in December. Stage: every signal
was above its 200-day SMA by rule; the Weinstein stage was not recorded for this list.<br>{d["source"]}<br>
InvestorAce™ · personal research, not investment advice · paper only.</div></div></body></html>'''
    return html


def main():
    d = json.loads(DATA.read_text())
    OUT.write_text(build(d), encoding='utf-8')
    sl.render(OUT.resolve())
    print(OUT)


if __name__ == '__main__':
    main()
