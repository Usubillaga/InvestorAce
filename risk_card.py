"""InvestorAce™ crash-risk card for chosen stocks (owner, 27 Dec 2026: "make a card with the risk alert, BSX and CRM").

Data: risk-view/substages.json (weekly Weinstein sub-stage, 26-week volatility tercile, top-alarm conditions, week to
the date in the file), backtests/substage.json (crash rates 2010-now), scorecards/<T>.json (score, Buy zones) and the
latest close passed on the command line. Information only: no label, score or rule reads it.
Usage: python risk_card.py BSX=47.05 CRM=156.67 --asof 2026-12-24 -> earnings/risk-<tickers>-<asof>.{html,png,pdf}
"""
import argparse
import html as H
import json
import math
import statistics
from pathlib import Path

import risk_view as rv
import stage12_list as sl
import stock_scorecard as sc
import weekly_digest as wd

ROOT = Path(__file__).resolve().parent
VOL = {'L': 'low', 'M': 'mid', 'H': 'high'}
COND = {'T1': 'price ≥ 2× its 52-week low', 'T2': '≥ 40% above the 40-week average', 'T3': 'volume climax, weak close',
        'T4': '26-week high ≥ 4 weeks old and ≥ 10% below it', 'T5': 'weekly RSI fell from > 70 to < 60',
        'T6': 'distribution (down-week volume dominates)', 'T7': '40-week average flattening after a rise'}


def _p(x, d=0):
    return f'{x * 100:.{d}f}%'


def _names(ts):
    return ts[0] if len(ts) == 1 else ', '.join(ts[:-1]) + ' and ' + ts[-1]


def panel(t, row, bt, price, med):
    risk, _ = rv.stock_risk(row, bt)
    grid = bt['risk']['grid'][row['code']]
    alert = risk >= wd.RISK_ALERT
    cells = ''.join(f'<td class="{"hl" if k == row["vb"] else ""}">{_p(grid[k]["crash"])}<br><span class="nt">'
                    f'{VOL[k]} vol.</span></td>' for k in ('L', 'M', 'H'))
    f = json.loads((ROOT / 'scorecards' / f'{t}.json').read_text(encoding='utf-8'))
    v = sc.valuation(f['valuation'], f['price'])
    hits = ''.join(f'<li><b>{h}</b> {COND[h]}</li>' for h in row.get('top_hits', [])) or '<li>none</li>'
    ad = {'A': 'accumulation (up-week volume dominates)', 'D': 'distribution (down-week volume dominates)'}.get(
        row.get('ad'), 'neutral')
    near = row.get('near')
    far = '' if near is None else (f'<tr><th>52-week high</th><td>{_p(near - 1)} below it'
                                   + (' · <b>among the 10% farthest: +' + _p(rv.far_lift(bt) or 0, 1)
                                      + ' crash risk added</b>' if row.get('far') and rv.far_lift(bt) else '')
                                   + '</td></tr>')
    return f'''<div class="pan"><div class="ph"><div><div class="tk2">{t}</div><div class="nm">{H.escape(f["name"])}</div></div>
<div class="badge {"bad" if alert else "ok"}">{"ON THE ALERT" if alert else "NOT ON THE ALERT"}<br><span>crash risk {_p(risk)}
(alert ≥ {_p(wd.RISK_ALERT)})</span></div></div>
<table class="t"><tr><th>Weinstein sub-stage</th><td>{rv.sub_name(row["code"])} · {row["weeks"]} weeks in stage</td></tr>
<tr><th>Volatility (26 weeks)</th><td>{_p(row["vol"] * math.sqrt(52))} a year · {VOL[row["vb"]]} tercile of the universe</td></tr>
<tr><th>Volume</th><td>{ad}</td></tr>
{far}<tr><th>Top alarm</th><td>{row.get("top", 0)} of 7 conditions<ul class="c">{hits}</ul></td></tr></table>
<div class="k3">Crash ≥ 20% within 13 weeks, sub-stage {rv.sub_name(row["code"])}, 2010–now</div>
<table class="t g"><tr>{cells}</tr></table>
<p class="nt">Universe median this week: {_p(med)}. Highlighted: this stock's cell.</p>
<table class="t"><tr><th>Scorecard</th><td>{sc.score_text(f["score"])} / 10 · {sc._band(f["score"])}</td></tr>
<tr><th>Price (close)</th><td><b>${price:,.2f}</b></td></tr>
<tr><th>Card Buy / Strong Buy</th><td>${v["buy"]:,.2f} / ${v["strong_buy"]:,.2f} · price {(price / v["buy"] - 1) * 100:+.0f}% vs Buy</td></tr></table></div>'''


def build(picks, asof, sub, bt):
    risk = wd.risks(sub, bt)
    med = statistics.median(r for r, _ in risk.values())
    flagged = sum(r >= wd.RISK_ALERT for r, _ in risk.values())
    pans = ''.join(panel(t, sub['rows'][t], bt, p, med) for t, p in picks)
    css = sl.CSS + '''.pans{display:grid;grid-template-columns:repeat(var(--n),1fr);gap:18px;margin-top:14px}.pan{background:#fff;border-radius:14px;padding:18px 20px;min-width:0}
.ph{display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:10px}.tk2{font-size:30px;font-weight:800}.nm{color:#5b6b7f}
.badge{border-radius:10px;padding:8px 12px;font-weight:800;font-size:13px;text-align:right}.badge span{font-weight:600;font-size:12px}
.bad{background:#fde8e8;color:#b42318}.ok{background:#e6f4ea;color:#1e7b3a}.t th{text-align:left;width:38%;color:#5b6b7f;font-weight:600}
.g{table-layout:fixed;width:100%}.g td{text-align:center;font-size:20px;font-weight:700;width:33%}.g td.hl{background:#fff1cc;border-radius:8px}.k3{margin:12px 0 4px;font-weight:700;color:#14213d}

.pan .t{table-layout:fixed;width:100%}.pan .t td,.pan .t th{white-space:normal;overflow-wrap:anywhere}ul.c{margin:4px 0 0 16px;padding:0;font-size:12px}.warn{background:#fff4e5;border-left:5px solid #c77700;border-radius:8px;padding:12px 16px;margin:14px 0;font-size:14px;line-height:1.45}'''
    return f'''<!DOCTYPE html><html><head><meta charset="utf-8"><title>InvestorAce™ crash-risk card</title><style>{css}</style></head>
<body><div class="wrap"><div class="hero"><div class="k">INVESTORACE™ · CRASH-RISK ALERT · WEEK TO {sub["week"]}</div>
<h1>{_names([t for t, _ in picks])}: how risky is the chart?</h1><p>Measured share of stock-weeks in the same Weinstein sub-stage
and volatility tercile that fell 20% or more within 13 weeks (2010–now). Prices: close of {asof}.</p></div>
<div class="warn"><b>Risk, not a forecast of return.</b> The volatility split passed its test (t ≥ 2, both halves); no sub-stage
predicts returns. The alert threshold of {_p(wd.RISK_ALERT)} is the owner's choice, not tested. This week {flagged} of {len(risk)}
universe members are on the alert.</div><div class="pans" style="--n:{min(len(picks), 3)}">{pans}</div>
<div class="foot">Sub-stage: stage from the 40-week average of completed weekly closes; early = 8 weeks or fewer in the stage.
Volatility tercile: within the universe that week. Top alarm: 7 conditions from the top/bottom study, logged from 21 Dec 2026, not
a passed test. Card Buy = 20% below the scorecard's no-growth Base value. Sources: risk-view/substages.json (Yahoo weekly bars),
backtests/substage.md, scorecards/*.json, TradingView closes.<br>InvestorAce™ · personal research, not investment advice.</div></div></body></html>'''


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('picks', nargs='+', help='TICKER=close')
    ap.add_argument('--asof', required=True)
    a = ap.parse_args(argv)
    picks = [(p.split('=')[0].upper(), float(p.split('=')[1])) for p in a.picks]
    sub = json.loads((ROOT / 'risk-view' / 'substages.json').read_text(encoding='utf-8'))
    bt = json.loads((ROOT / 'backtests' / 'substage.json').read_text(encoding='utf-8'))
    out = ROOT / 'earnings' / f'risk-{"-".join(t.lower() for t, _ in picks)}-{a.asof}.html'
    out.write_text(build(picks, a.asof, sub, bt), encoding='utf-8')
    sl.render(out.resolve())
    print(out)


if __name__ == '__main__':
    main()
