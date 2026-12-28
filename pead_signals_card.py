"""InvestorAce™ card: the current PEAD signals in stage 2 from the paper watch (owner, 27 Dec 2026).

Data: pead-paper/log.json (pead_paper_watch.py) and research/pead_signals_stage_2026-12-24.json (weekly Weinstein
stage, 40-week SMA of completed weekly closes, slope vs 4 weeks earlier, read by hand from TradingView).
Usage: python pead_signals_card.py -> earnings/pead-signals-2026-12-27.{html,png,pdf}
"""
import json
from pathlib import Path

import numpy as np

import stage12_list as sl

ROOT = Path(__file__).resolve().parent
LOG = ROOT / 'pead-paper' / 'log.json'
STAGE = ROOT / 'research' / 'pead_signals_stage_2026-12-24.json'
OUT = ROOT / 'earnings' / 'pead-signals-2026-12-27.html'
HOLIDAYS = ['2026-12-25', '2027-01-01', '2027-01-18', '2027-02-15']   # NYSE closed


def _p(x, d=1):
    return f'{x * 100:+.{d}f}%'


def _c(x):
    return 'pos' if x > 0 else 'neg'


def build(log, st):
    rows = []
    for e in sorted(log['entries'], key=lambda e: e['filing']):
        s = st['stage'][e['ticker']]
        check = np.busday_offset(e['reaction_day'], 20, holidays=HOLIDAYS)
        own = e['latest']['close'] / e['entry_open'] - 1
        rows.append(
            f'<tr><td class="tk">{e["ticker"]}<br><span class="nt">{st["names"][e["ticker"]]}</span></td>'
            f'<td>{"no" if e["group"] == "never" else "yes"}</td><td>{e["filing"]}</td>'
            f'<td class="pos v">{_p(e["react"])}</td><td>{"yes" if e.get("confirmed") else "no"}</td>'
            f'<td>{e["entry_date"][5:]} @ {e["entry_open"]:,.2f}</td><td>{e["latest"]["close"]:,.2f}</td>'
            f'<td class="{_c(own)}">{_p(own)}</td><td class="{_c(e["latest"]["excess"])} v">{_p(e["latest"]["excess"])}</td>'
            f'<td><span class="v vS">Stage {s["value"]}</span><br><span class="nt">{_p(s["close"] / s["sma40"] - 1, 0)} '
            f'vs 40W</span></td><td>{str(check)[5:]}</td></tr>')
    v = log['verdict']
    html = f'''<!DOCTYPE html><html><head><meta charset="utf-8"><title>InvestorAce™ PEAD signals in stage 2</title>
<style>{sl.CSS}.warn{{background:#fff4e5;border-left:5px solid #c77700;border-radius:8px;padding:12px 16px;margin:14px 0;font-size:14px;line-height:1.45}}</style></head>
<body><div class="wrap"><div class="hero"><div class="k">INVESTORACE™ · PEAD PAPER WATCH · {log["updated"]}</div>
<h1>Current PEAD signals in stage 2</h1><p>Earnings 8-K, 2-session reaction ≥ +5% vs the S&amp;P 500 with 2× volume, stock
above a rising SMA 200. Earnings filed {min(e["filing"] for e in log["entries"])} – {max(e["filing"] for e in log["entries"])}; prices to the close of {log["updated"]}.</p></div>
<div class="warn"><b>Paper only, not a buy list.</b> The rule passed once in nine tests: on stocks never in the S&amp;P 500, inside
stage 2, +0.34% vs −0.15% on any stage-2 day over 20 sessions (t 2.5), hit rate 49%, negative at 60 sessions. The holding-period
study is still running. Verdict after {v["needed"]} matured entries of stocks never in the S&amp;P 500: {v["matured"]} so far.</div>
<div class="sum"><div><b>{len(log["entries"])}</b>signals in stage 2</div><div><b>{sum(e["group"] == "never" for e in log["entries"])}</b>never in the S&amp;P 500 (the tested group)</div>
<div><b>{sum(bool(e.get("confirmed")) for e in log["entries"])} / {len(log["entries"])}</b>held +5% the next day</div><div><b>{sum(1 for v in log["checked"].values() if v in ("none", "signal"))}</b>earnings 8-Ks checked</div></div>
<table class="t"><tr><th>Stock</th><th>Ever S&amp;P 500</th><th>Filed</th><th>Reaction</th><th>Held next day</th><th>Entry (open)</th>
<th>Dec 24</th><th>Return</th><th>vs S&amp;P 500</th><th>Weekly stage</th><th>20-session check</th></tr>
{"".join(rows)}</table>
<div class="foot">Reaction = close of the session after the filing day vs the close before the filing, minus the S&amp;P 500. Entry = open
after the reaction session. Weekly stage: 40-week SMA of completed weekly closes, slope vs 4 weeks earlier (TradingView, week to
Thu 24 Dec). The study tested stocks never in the S&amp;P 500; CarMax and Worthington were members at some time, so for them the
tested edge does not apply. BlackBerry trades 57% above its 40-week average: an extended stock. Late December has few earnings
reports, so the list is short. Sources: SEC EDGAR daily index and company submissions (8-K item 2.02), Yahoo daily bars
(pead-paper/log.json), TradingView weekly bars.<br>InvestorAce™ · personal research, not investment advice · paper only.</div></div></body></html>'''
    return html


def main():
    OUT.write_text(build(json.loads(LOG.read_text()), json.loads(STAGE.read_text())), encoding='utf-8')
    sl.render(OUT.resolve())
    print(OUT)


if __name__ == '__main__':
    main()
