"""InvestorAce™ card: the current opportunistic insider purchases from the paper watch (owner, 27 Dec 2026: "make a
card with the current insider purchases").

Data: insider-paper/log.json (insider_paper_watch.py: Form 4 filings, Yahoo daily bars, weekly Weinstein stage from
completed weekly closes, 40-week SMA, slope vs 4 weeks earlier) and company names from the SEC ticker file.
Usage: python insider_signals_card.py -> earnings/insider-buys-<updated>.{html,png,pdf}
"""
import html as H
import json
from pathlib import Path

import edge_trio_study as et
import stage12_list as sl

ROOT = Path(__file__).resolve().parent
LOG = ROOT / 'insider-paper' / 'log.json'
# a ticker that was in the S&P 500 under another company (the member file lists tickers, not companies)
NOT_SP = {'BBT': 'BBT in the S&P 500 was BB&T (now Truist); today BBT is Beacon Financial'}


def _p(x, d=1):
    return f'{x * 100:+.{d}f}%'


def _c(x):
    return 'pos' if x > 0 else 'neg'


def build(log, names):
    rows, notes = [], []
    entries = sorted(log['entries'], key=lambda e: (-('sp' in e['groups'] and e['ticker'] not in NOT_SP), -e['value']))
    for e in entries:
        groups = [g for g in e['groups'] if not (g == 'sp' and e['ticker'] in NOT_SP)]
        if e['ticker'] in NOT_SP:
            notes.append(NOT_SP[e['ticker']])
        ws = e.get('weekly_stage')
        stage = (f'<span class="v vS">Stage {ws["stage"]}</span><br><span class="nt">{_p(ws["close"] / ws["sma40"] - 1, 0)}'
                 ' vs 40W</span>') if ws else '—'
        lat = e['latest']
        own = lat['close'] / e['entry_open'] - 1
        rows.append(
            f'<tr><td class="tk">{e["ticker"]}<br><span class="nt">{H.escape(names.get(e["ticker"], ""))[:34]}</span></td>'
            f'<td>{"S&amp;P 500" if "sp" in groups else "NYSE"}</td><td>{e["filed"][5:]}</td><td>{len(e["owners"])}</td>'
            f'<td class="v">${e["value"] / 1e6:,.2f}M</td><td>{stage}</td>'
            f'<td>{e["entry_date"][5:]} @ {e["entry_open"]:,.2f}</td><td>{lat["close"]:,.2f}</td>'
            f'<td class="{_c(own)}">{_p(own)}</td><td class="{_c(lat["excess"])} v">{_p(lat["excess"])}</td></tr>')
    sp = [e for e in entries if 'sp' in e['groups'] and e['ticker'] not in NOT_SP]
    st = [e.get('weekly_stage', {}).get('stage') for e in entries]
    v = log['verdict']
    return f'''<!DOCTYPE html><html><head><meta charset="utf-8"><title>InvestorAce™ insider purchases</title>
<style>{sl.CSS}.warn{{background:#fff4e5;border-left:5px solid #c77700;border-radius:8px;padding:12px 16px;margin:14px 0;font-size:14px;line-height:1.45}}</style></head>
<body><div class="wrap"><div class="hero"><div class="k">INVESTORACE™ · INSIDER PAPER WATCH · {log["updated"]}</div>
<h1>Current opportunistic insider purchases</h1><p>Open-market purchases of $25,000 or more by officers and directors who do not
buy in the same month every year (Form 4, SEC), at companies ever in the S&amp;P 500 or listed on the NYSE. Filed
{min(e["filed"] for e in entries)} – {max(e["filed"] for e in entries)}; prices to the close of {log["updated"]}.</p></div>
<div class="warn"><b>Paper only, not a buy list.</b> In the backtest (2006–2026, 317,824 purchases) these purchases in S&amp;P 500
stocks beat stocks bought in the same month by only +0.7% after 3 years and +0.9% after 4 (t 0.4 / 0.3): insiders mostly buy when
the whole market has fallen. On NYSE stocks the gap was +1.9% to +3.8% at 1–3 years (t 2.3–2.9), but that group was not fixed
before the run, so the watch judges it separately: NYSE purchases after 1 year vs the S&amp;P 500 ({log.get("verdict_nyse", {}).get("matured", 0)} of {v["needed"]} matured). S&amp;P 500 verdict after {v["needed"]} entries with 60 sessions: {v["matured"]} so far.</div>
<div class="sum"><div><b>{len(entries)}</b>purchases logged</div><div><b>{len(sp)}</b>in S&amp;P 500 companies</div>
<div><b>{sum(s == 4 for s in st)} / {len(entries)}</b>in weekly stage 4</div><div><b>${sum(e["value"] for e in entries) / 1e6:,.0f}M</b>bought in total</div></div>
<table class="t"><tr><th>Stock</th><th>Group</th><th>Filed</th><th>Insiders</th><th>Value</th><th>Weekly stage</th><th>Entry (open)</th>
<th>{log["updated"][5:]}</th><th>Return</th><th>vs S&amp;P 500</th></tr>
{"".join(rows)}</table>
<div class="foot">Value = shares × price of all open-market purchases in the insider's Form 4. Entry = open after the filing day.
Weekly stage: 40-week SMA of completed weekly closes (week to {entries[0].get("weekly_stage", {}).get("week", "—")}), slope vs 4 weeks earlier (Yahoo daily bars). Group: S&amp;P 500 = ever a member
(point-in-time file); {"; ".join(dict.fromkeys(notes)) + "." if notes else ""} Most insider buying happens after falls, so stage 4 is
the usual case here; the watch records the stage but does not filter on it. {" ".join("Corrected " + c["date"] + ": " + H.escape(c["note"]) for c in log.get("corrections", []))} Sources: SEC EDGAR Form 4 filings and Form 4 data sets, SEC
ticker file, Yahoo daily bars (insider-paper/log.json).<br>InvestorAce™ · personal research, not investment advice · paper only.</div></div></body></html>'''


def main():
    log = json.loads(LOG.read_text())
    names = {r[2]: r[1] for r in et._get(et.TICKERS_URL)['data']}
    out = ROOT / 'earnings' / f'insider-buys-{log["updated"]}.html'
    out.write_text(build(log, names), encoding='utf-8')
    sl.render(out.resolve())
    print(out)


if __name__ == '__main__':
    main()
