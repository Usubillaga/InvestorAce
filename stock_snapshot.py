"""InvestorAce™ stock snapshot card: the published model signal next to a separate 5-year DCF.

One or two stocks per card. The signal, price thresholds and quote come from the latest nightly build
in history/runs (never typed by hand); the quarter, guidance, DCF inputs and watch line come from
snapshots/<TICKER>.json, which cites its sources. A stock the latest build did not score is shown as
"not yet scored", never with an invented label.

Usage:
    python stock_snapshot.py LYB [WKL] [--out earnings] [--no-render]
writes <out>/<tickers>-snapshot-<date>.html plus .png (2x) and .pdf via
.claude/skills/stock-snapshot/scripts/render.cjs (Node Playwright).
"""
import argparse
import json
import subprocess
from datetime import datetime, timezone
from html import escape as e
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FACTS = ROOT / 'snapshots'
RUNS = ROOT / 'history' / 'runs'
RENDER = ROOT / '.claude' / 'skills' / 'stock-snapshot' / 'scripts' / 'render.cjs'
CUSHION = 0.15
SCALE = [('Strong Buy', '≥8.50'), ('Buy', '7.00–<8.50'), ('Hold Positive', '5.50–<7.00'),
         ('Hold Negative', '3.50–<5.50'), ('Sell', '<3.50')]
SYMBOL = {'USD': '$', 'EUR': '€', 'GBP': '£', 'CHF': 'CHF ', 'CAD': 'C$', 'DKK': 'DKK '}


def dcf(fcf_share, growth, discount, terminal, years=5):
    """Base value per share: FCF grows at `growth` for `years` years, then a Gordon terminal value."""
    if discount <= terminal:
        raise ValueError('discount rate must exceed terminal growth')
    pv = sum(fcf_share * (1 + growth) ** t / (1 + discount) ** t for t in range(1, years + 1))
    last = fcf_share * (1 + growth) ** years
    return pv + last * (1 + terminal) / (discount - terminal) / (1 + discount) ** years


def latest_build(runs=RUNS):
    paths = sorted(Path(runs).glob('*.json'))
    return json.loads(paths[-1].read_text(encoding='utf-8')) if paths else {}


def signal(build, ticker):
    """The published automatic signal of `ticker` in one build, or None when that build did not score it."""
    row = build.get(ticker)
    opportunity = row.get('opportunity') if isinstance(row, dict) else None
    if not isinstance(opportunity, dict) or not opportunity.get('label') or opportunity.get('score') is None:
        return None
    thresholds = opportunity.get('price_thresholds') or {}
    legacy = row.get('score')
    return dict(label=opportunity['label'], score=opportunity['score'], review=opportunity.get('review_status'),
                buy=thresholds.get('buy'), strong_buy=thresholds.get('strong_buy'), price=opportunity.get('price'),
                quote_at=opportunity.get('quote_observed_at'), legacy_score=legacy,
                legacy_label=_band(legacy), captured=((build.get('_evidence') or {}).get('captured_at')))


def _band(score):
    if score is None:
        return None
    for limit, name in ((3.5, 'Sell'), (5.5, 'Hold Negative'), (7.0, 'Hold Positive'), (8.5, 'Buy')):
        if score < limit:
            return name
    return 'Strong Buy'


def _money(cur, value, nd=2):
    return '—' if value is None else f'{cur}{value:,.{nd}f}'


def _when(stamp):
    """'Dec 8  17:35 UTC' from an ISO time."""
    t = datetime.fromisoformat(str(stamp).replace('Z', '+00:00')).astimezone(timezone.utc)
    return f'{t:%b} {t.day}  {t:%H:%M} UTC'


def _signal_box(sig, facts, cur):
    if not sig:
        pending = facts.get('pending') or {}
        return ('<div class="sig pending"><div class="cap">AUTOMATIC INVESTORACE SIGNAL</div>'
                f'<div class="sigrow"><b class="big">NOT YET SCORED</b><span class="rev">{e(pending.get("status", ""))}</span></div>'
                f'<div class="thr">{e(pending.get("detail", "Not in the latest nightly build"))}</div>'
                f'<div class="small">{e(pending.get("note", "First label after the next build that includes it"))}</div></div>')
    strong = (f'Strong Buy ≤ {_money(cur, sig["strong_buy"])}' if sig['strong_buy'] is not None
              else 'Strong Buy: no published threshold')
    buy = f'Buy ≤ {_money(cur, sig["buy"])}' if sig['buy'] is not None else 'Buy: no published threshold'
    review = (sig.get('review') or '').replace('_', ' ')
    legacy = (f'Legacy display: {sig["legacy_label"]} {sig["legacy_score"]:.2f}  •  not the active signal'
              if sig.get('legacy_score') is not None else '')
    return ('<div class="sig"><div class="cap">AUTOMATIC INVESTORACE SIGNAL</div>'
            f'<div class="sigrow"><b class="big">{e(sig["label"].upper())}&nbsp; {sig["score"]:.2f} / 10</b>'
            f'<span class="rev">{e(review)}</span></div>'
            f'<div class="thr">{e(buy)} &nbsp;•&nbsp; {e(strong)}</div><div class="small">{e(legacy)}</div></div>')


def card(facts, sig):
    cur = SYMBOL.get(facts['currency'], facts['currency'] + ' ')
    if sig and sig.get('price') is not None:
        price, price_note = sig['price'], _when(sig['quote_at']) if sig.get('quote_at') else 'latest build'
    else:
        price, price_note = facts['price'], facts['price_note']
    d = facts['dcf']
    base = dcf(d['fcf_share'], d['growth'], d['discount'], d['terminal'])
    cushion = int(base * (1 - CUSHION))            # floored after calculation
    gap = 100 * (1 - price / base)
    rows = ''.join(f'<tr><td>{e(r["metric"])}</td><td class="v">{e(r["value"])}</td>'
                   f'<td class="c {e(r.get("tone", ""))}">{e(r["change"])}</td></tr>' for r in facts['rows'])
    guidance = facts['guidance']
    return f'''<section class="card">
  <div class="head"><div><div class="tick">{e(facts["ticker"])} &nbsp;/&nbsp; {e(facts["exchange"])} &nbsp;/&nbsp; {e(facts["currency"])}</div>
  <h2>{e(facts["name"])}</h2></div>
  <div class="px"><b>{_money(cur, price)}</b><span>{e(price_note)}</span></div></div>
  {_signal_box(sig, facts, cur)}
  <div class="tblhead"><span class="cap g">{e(facts["period"])}</span><span class="cap">CHANGE / BASIS</span></div>
  <table>{rows}</table>
  <div class="cap g">COMPANY GUIDANCE</div>
  <div class="guid"><b>{e(guidance[0])}</b>{"<br>" + e(guidance[1]) if len(guidance) > 1 else ""}</div>
  <div class="dcf"><div class="cap b">INDEPENDENT 5-YEAR DCF &nbsp;/&nbsp; NOT A MODEL SIGNAL</div>
    <div class="big">Base {_money(cur, base)} &nbsp;•&nbsp; {CUSHION:.0%} cushion: ≤ {cur}{cushion}</div>
    <div class="par">{d["growth"] * 100:g}% cash-flow growth &nbsp;/&nbsp; {d["discount"] * 100:g}% discount &nbsp;/&nbsp; {d["terminal"] * 100:g}% terminal</div>
    <div class="note">{_money(cur, d["fcf_share"])}/share {e(d["basis"])}</div>
    <div class="small">Quote {abs(gap):.1f}% {"below" if gap > 0 else "above"} base. Cushion price floored after calculation.</div></div>
  <div class="watch">{e(facts["watch"])}</div>
</section>'''


CSS = '''
:root{--navy:#13263d;--bg:#edf2f6;--ink:#13263d;--green:#0f7a5c;--mint:#e2f1ec;--blue:#e9f0fa;--bl:#3a5a86;--rust:#8a4a12;--red:#b3261e;--muted:#4f5d6e}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font-family:'DejaVu Sans','Liberation Sans',sans-serif}
header{background:var(--navy);color:#fff;padding:22px 52px 30px;display:flex;justify-content:space-between;align-items:flex-end;gap:24px}
header .crumb{color:#7fe0bd;font-weight:700;letter-spacing:.06em;font-size:17px}header h1{font-family:'DejaVu Serif',serif;font-size:48px;margin:6px 0 0}
header .when{text-align:right}header .when b{font-size:19px;letter-spacing:.04em}header .when div{color:#b8c6d6;font-size:21px;margin-top:14px}
main{display:grid;gap:28px;padding:16px 50px 0}
.card{background:#fff;border-radius:18px;padding:22px 26px 14px}
.head{display:flex;justify-content:space-between;gap:16px}.tick{color:var(--green);font-weight:700;font-size:16px;letter-spacing:.05em}
h2{font-family:'DejaVu Serif',serif;font-size:40px;margin:4px 0 10px}.px{text-align:right;white-space:nowrap}.px b{font-size:33px;display:block;margin-top:4px}.px span{color:var(--muted);font-size:16px}
.cap{font-size:14px;font-weight:700;letter-spacing:.05em;color:var(--muted)}.cap.g{color:var(--green)}.cap.b{color:var(--bl)}
.sig{background:var(--mint);border-radius:12px;padding:10px 16px;margin:4px 0 14px}.sig .cap{color:var(--green)}
.sig.pending{background:#f3efe4}.sig.pending .cap{color:var(--rust)}
.sigrow{display:flex;justify-content:space-between;align-items:baseline;gap:12px}.big{font-size:28px;font-weight:700}.rev{color:var(--rust);font-weight:700;font-size:18px;letter-spacing:.04em;white-space:nowrap}
.thr{font-weight:700;font-size:19px;margin-top:6px}.small{color:var(--muted);font-size:14px;margin-top:4px}
.tblhead{display:flex;justify-content:space-between;margin-top:6px}
table{width:100%;border-collapse:collapse;margin:4px 0 12px;font-size:19px}tr:nth-child(odd){background:#f0f4f8}td{padding:5px 9px}
td.v{text-align:right;font-weight:700;white-space:nowrap}td.c{text-align:right;color:var(--muted);font-size:16px;white-space:nowrap}td.c.neg{color:var(--red)}td.c.pos{color:var(--green)}
.guid{font-size:19px;margin:4px 0 12px;line-height:1.4}
.dcf{background:var(--blue);border-radius:12px;padding:10px 16px}.dcf .par{font-size:18px;margin-top:6px}.dcf .note{color:var(--bl);font-size:17px;margin-top:4px}
.watch{font-size:19px;margin:14px 0 6px;line-height:1.4}
footer{padding:16px 52px 18px}footer .s{margin:6px 0 10px}footer .s b{white-space:nowrap}footer .src{color:var(--muted);font-size:15px}
'''


def page(stocks, *, now, build=None):
    """HTML for one or two stocks: [(facts, signal or None)]."""
    if not 1 <= len(stocks) <= 2:
        raise ValueError('a snapshot holds one or two stocks')
    title = facts_title = ' & '.join(f.get('short_name') or f['name'] for f, _ in stocks)
    width = 100 + 880 * len(stocks)
    scale = ' &nbsp;|&nbsp; '.join(f'<b>{name} {rng}</b>' for name, rng in SCALE)
    sources = ' '.join(f['sources'] for f, _ in stocks)
    built = (build or {}).get('_evidence', {}).get('captured_at')
    stamp = f'{now:%d %b %Y}  /  {now:%H:%M} UTC'.upper()
    return f'''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{e(title)}</title>
<style>{CSS}body{{width:{width}px}}main{{grid-template-columns:repeat({len(stocks)},1fr)}}footer .s{{font-size:{18 if len(stocks) == 1 else 21}px}}</style></head><body>
<header><div><div class="crumb">INVESTORACE &nbsp;/&nbsp; STOCK SNAPSHOTS</div><h1>{e(facts_title)}</h1></div>
<div class="when"><b>{e(stamp)}</b><div>Published model signal vs. separate DCF</div></div></header>
<main>{"".join(card(f, s) for f, s in stocks)}</main>
<footer><div class="cap g">INVESTORACE SCORE SCALE</div><div class="s">{scale}</div>
<div class="src">Model price thresholds are not fair values or approved entries.{(" Signal: build of " + e(built[:16].replace("T", " ")) + " UTC.") if built else ""} {e(sources)}</div></footer></body></html>'''


def load_facts(ticker, folder=FACTS):
    path = Path(folder) / f'{ticker.upper()}.json'
    if not path.exists():
        raise SystemExit(f'No facts file {path}: write it from the primary sources first (see the stock-snapshot skill).')
    return json.loads(path.read_text(encoding='utf-8'))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('tickers', nargs='+')
    parser.add_argument('--out', default=str(ROOT / 'earnings'))
    parser.add_argument('--no-render', action='store_true')
    args = parser.parse_args(argv)
    now = datetime.now(timezone.utc)
    build = latest_build()
    stocks = [(load_facts(t), signal(build, t.upper())) for t in args.tickers]
    out = Path(args.out) / f'{"-".join(t.lower() for t in args.tickers)}-snapshot-{now:%Y-%m-%d}'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.with_suffix('.html').write_text(page(stocks, now=now, build=build), encoding='utf-8')
    print(out.with_suffix('.html'))
    if not args.no_render:
        subprocess.run(['node', str(RENDER), str(out.with_suffix('.html')), str(out)], check=True)


if __name__ == '__main__':
    main()
