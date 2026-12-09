"""Current window vs. last fiscal year for every stock: how many labels would change? (User's request, 9 Dec 2026,
after the LULU check: official Buy 7.064, buy up to 123.92; current window Buy 7.046, buy up to 104.47.)
Research only: no label, score, ranking or trading rule reads this.

The official v18.1 model takes margins, cash flow and valuation from the trailing four quarters, but revenue growth
and share change from the last two fiscal years. A company whose sales turned since its fiscal year end (LULU: +4.9%
for the year, -8.7% in Q3) or that bought back a lot of stock since then keeps last year's reading for up to a year.

For every stock of the last build this study reads Yahoo's quarterly statements (the same provider the build
uses) and recomputes the official model with
  G     revenue growth of the latest quarter vs. the same quarter a year earlier
  D     change in shares outstanding (Ordinary Shares Number) over the same year, buybacks into shareholder yield
  G+D   both
through current_shadow.adjusted_row, the code the LULU panel uses. Everything else stays as in the build.

Rules fixed before the run:
- A stock is compared only when Yahoo's latest quarter is the build's financial period (same window), the year-ago
  quarter is 330-400 days earlier and both values are positive. Where the build caught up from the SEC and Yahoo
  still shows an older quarter, the same two inputs come from the SEC filings for the build period (3-month
  revenue, or fiscal year minus 9-month YTD for a fourth quarter; common shares outstanding from the balance sheet,
  else the cover page, a year apart). US filers only. Fiscal-year packets (semiannual reporters) and
  other mismatches are counted as skipped, with the reason.
- Issuer-checked one-offs and share classes (LULU's tariff refund, exchangeable shares) are NOT in this study; they
  need an issuer check each. So LULU here differs from its panel.
- This measures sensitivity, not which reading is right. Whether quarterly inputs predict returns better needs
  point-in-time history and is a separate backtest.
"""
import json
import math
import os
import statistics
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'ttm_study.json'
OUT_MD = ROOT / 'backtests' / 'ttm_study.md'
VARIANTS = (('G', ('quarter_revenue_growth_pct',)), ('D', ('share_change_pct',)),
            ('G+D', ('quarter_revenue_growth_pct', 'share_change_pct')))
ORDER = ('Strong Buy', 'Buy', 'Hold Positive', 'Hold Negative', 'Sell')
REVENUE_ROWS = ('Total Revenue', 'Operating Revenue')
SHARE_ROWS = ('Ordinary Shares Number',)


def latest_bundle(folder=ROOT / 'history' / 'runs'):
    for path in sorted(folder.glob('*.json'), reverse=True):
        doc = json.loads(path.read_text())
        if (doc.get('_evidence') or {}).get('inputs'):
            return path, doc
    raise SystemExit('no build with evidence inputs')


def symbol(row):
    for url in (row.get('dynamic_analysis') or {}).get('source_urls') or []:
        if '/quote/' in url:
            return url.split('/quote/')[1].split('/')[0].replace('%5E', '^')
    return None


def _value(frame, names, column):
    for name in names:
        if frame is not None and name in frame.index:
            v = frame.loc[name, column]
            try:
                v = float(v)
            except (TypeError, ValueError):
                continue
            if math.isfinite(v):
                return v
    return None


def year_ago(columns, latest):
    near = [c for c in columns if 330 <= (latest - c).days <= 400]
    return min(near, key=lambda c: abs((latest - c).days - 365)) if near else None


def change(frame, names, period):
    """(pct, latest, year-ago) or (None, reason)."""
    if frame is None or frame.empty:
        return None, 'no quarterly data'
    cols = sorted(frame.columns, reverse=True)
    latest = cols[0]
    if latest.date().isoformat() != period:
        return None, f'Yahoo quarter {latest.date()} is not the build period {period}'
    prior = year_ago(cols, latest)
    if prior is None:
        return None, 'no quarter a year earlier'
    a, b = _value(frame, names, latest), _value(frame, names, prior)
    if a is None or b is None or a <= 0 or b <= 0:
        return None, 'missing or nonpositive value'
    return (100 * (a / b - 1), latest.date().isoformat(), prior.date().isoformat()), None


def fetch(sym, tries=3):
    import yfinance as yf
    for attempt in range(tries):
        try:
            t = yf.Ticker(sym)
            return t.quarterly_income_stmt, t.quarterly_balance_sheet
        except Exception as exc:          # network hiccup: retry, then give up on this stock
            err = exc
            time.sleep(2 * (attempt + 1))
    raise err


# ---- SEC fallback: the build caught up from the SEC and Yahoo still shows an older quarter (US filers only)
SEC_SHARES = ('CommonStockSharesOutstanding',)


def _near(facts, end, tolerance=7):
    hits = [f for f in facts if abs((f['end'] - end).days) <= tolerance]
    return min(hits, key=lambda f: abs((f['end'] - end).days), default=None)


def sec_quarter_revenue(companyfacts, end, today):
    """(value, how) of the quarter ending `end`: tagged 3-month window, else fiscal year minus 9-month YTD."""
    import market_universe as mu
    facts = mu._durations(companyfacts, mu.REVENUE, 'USD', today)
    quarters = [f for f in facts if 60 <= (f['end'] - f['start']).days <= 120]
    hit = _near(quarters, end)
    if hit:
        return hit['val'], 'SEC 3-month'
    year = _near([f for f in facts if 330 <= (f['end'] - f['start']).days <= 400], end)
    if year:
        ytd = [f for f in facts if 250 <= (f['end'] - f['start']).days <= 290
               and abs((f['start'] - year['start']).days) <= 7]
        if ytd:
            nine = max(ytd, key=lambda f: f['end'])
            return year['val'] - nine['val'], 'SEC fiscal year minus 9-month YTD'
    return None, None


def sec_shares(companyfacts, end, today):
    """Common shares outstanding at `end` and a year earlier (balance sheet, else cover page)."""
    import market_universe as mu
    for tags, taxonomy, lag, basis in ((SEC_SHARES, 'us-gaap', 7, 'SEC balance sheet common shares outstanding'),
                                       (('EntityCommonStockSharesOutstanding',), 'dei', 75,
                                        'SEC 10-Q/10-K cover common shares outstanding')):
        points = list(mu._instants(companyfacts, tags, 'shares', today, taxonomy).values())
        after = [f for f in points if 0 <= (f['end'] - end).days <= lag] if taxonomy == 'dei' else \
                [f for f in points if abs((f['end'] - end).days) <= lag]
        if not after:
            continue
        now = min(after, key=lambda f: abs((f['end'] - end).days))
        prior = _near(points, now['end'] - timedelta(days=365), 25)
        if prior and now['val'] > 0 and prior['val'] > 0 and 0.5 < now['val'] / prior['val'] < 2:
            return now, prior, basis
    return None, None, None


class Sec:
    def __init__(self, agent):
        import insider
        import market_universe as mu
        self.mu, self.client = mu, mu.SecClient(agent, log=print)
        self.ciks = insider.ciks(self.client.get_json(insider.TICKERS_URL))

    def facts(self, sym, end, today):
        import sec_quarters
        cik = self.ciks.get(sym.upper()) or self.ciks.get(sym.upper().replace('-', '.'))
        if not cik:
            return None, 'no SEC CIK (not a US filer)'
        payload = self.client.get_json(self.mu.companyfacts_url(cik)) or {'facts': {}}
        if sec_quarter_revenue(payload, end, today)[0] is None:
            # companyfacts can lag a filed report; read that filing's XBRL instance (as the build does)
            filing = sec_quarters.newer_filing(self.client.get_json(self.mu.submissions_url(cik)),
                                               end - timedelta(days=8), today)
            if filing and abs((filing['report'] - end).days) <= 7:
                extra = sec_quarters.parse_instance(
                    self.client.get_text(sec_quarters.instance_url(cik, filing)) or '', filing)
                payload = sec_quarters.merge_facts(payload, extra) if extra else payload
        return payload, None


def sec_inputs(row, sec, sym, today=None):
    """Same output as quarter_inputs, from SEC filings for the build period."""
    today = today or date.today()
    period = (row.get('dynamic_analysis') or {}).get('financial_period')
    end = date.fromisoformat(period)
    payload, why = sec.facts(sym, end, today)
    if payload is None:
        return None, why
    return sec_from_facts(payload, period, today)


def sec_from_facts(payload, period, today):
    end = date.fromisoformat(period)
    out = dict(period_end=period, checked_at=today.isoformat(), source='SEC')
    now, how = sec_quarter_revenue(payload, end, today)
    before, how_prior = sec_quarter_revenue(payload, end - timedelta(days=364), today)
    if now and before and now > 0 and before > 0:
        out.update(quarter_revenue_growth_pct=100 * (now / before - 1), growth_basis=f'{how} / {how_prior}')
    a, b, basis = sec_shares(payload, end, today)
    if a:
        out.update(share_change_pct=100 * (a['val'] / b['val'] - 1),
                   share_quarters=[a['end'].isoformat(), b['end'].isoformat()], share_change_basis=basis)
    if 'quarter_revenue_growth_pct' not in out and 'share_change_pct' not in out:
        return None, 'SEC: no 10-Q/10-K XBRL for the build period yet (build read the press release)'
    return out, None


def quarter_inputs(row, frames):
    period = (row.get('dynamic_analysis') or {}).get('financial_period')
    if not period:
        return None, 'no financial period in the build'
    income, balance = frames
    growth, why_g = change(income, REVENUE_ROWS, period)
    shares, why_d = change(balance, SHARE_ROWS, period)
    if growth is None and shares is None:
        return None, why_g
    out = dict(period_end=period, checked_at=datetime.now(timezone.utc).date().isoformat())
    if growth:
        out.update(quarter_revenue_growth_pct=growth[0], growth_quarters=[growth[1], growth[2]])
    if shares:
        out.update(share_change_pct=shares[0], share_quarters=[shares[1], shares[2]],
                   share_change_basis='Yahoo quarterly balance sheet, shares outstanding a year apart')
    return out, None if growth and shares else (why_g or why_d)


def newer_than_yahoo(why):
    """'Yahoo quarter A is not the build period B' with B after A: the build caught up from the SEC."""
    parts = why.split()
    return len(parts) >= 9 and parts[8] > parts[2]


def compare(ticker, row, opp, inputs):
    import engine
    context = dict(regime=opp['current_regime'], weights=opp['regime_weights'])
    official = engine.opportunity(row, as_of=engine.ASSESSMENT.timestamp(opp['as_of']), **context)
    out = dict(official=dict(label=official.get('label'), score=official.get('score'),
                             buy=(official.get('price_thresholds') or {}).get('buy')),
               build_label=opp.get('label'), variants={})
    for name, keys in VARIANTS:
        if not all(k in inputs for k in keys):
            continue
        shadow = {k: v for k, v in inputs.items() if k in keys or k in ('period_end', 'checked_at', 'share_change_basis')}
        shadow['sources'] = [dict(url=f'https://finance.yahoo.com/quote/{symbol(row)}/financials/', title='Yahoo quarterly')
                             if inputs.get('source') != 'SEC' else
                             dict(url='https://www.sec.gov/cgi-bin/browse-edgar', title='SEC 10-Q/10-K XBRL')]
        res = engine.current_comparison(ticker, row, official,
                                        {'entries': {ticker: {'valuation': {'current_shadow': shadow}}}}, **context)
        s = res.get('current_shadow') or {}
        if s.get('status') == 'COMPARED':
            out['variants'][name] = dict(label=s['label'], score=s['score'], buy=s.get('buy'),
                                         changes={c['key']: [c['official'], c['shadow']] for c in s['changes']})
    return out


def step(a, b):
    try:
        return ORDER.index(b) - ORDER.index(a)      # >0: worse label
    except ValueError:
        return None


def summarize(results, skipped):
    summary = {}
    for name, _ in VARIANTS:
        # a label change needs a label on both sides (an incomplete official score is not a change)
        rows = [(t, r) for t, r in results.items() if name in r['variants']
                and r['official']['label'] and r['variants'][name]['label']]
        moved = [(t, r) for t, r in rows if r['variants'][name]['label'] != r['official']['label']]
        deltas = [r['variants'][name]['score'] - r['official']['score'] for _, r in rows
                  if r['official']['score'] is not None and r['variants'][name]['score'] is not None]
        buys = [r['variants'][name]['buy'] / r['official']['buy'] - 1 for _, r in rows
                if r['official']['buy'] and r['variants'][name]['buy']]
        transitions = {}
        for t, r in moved:
            key = f"{r['official']['label']} -> {r['variants'][name]['label']}"
            transitions.setdefault(key, []).append(t)
        summary[name] = dict(
            compared=len(rows), label_changes=len(moved),
            down=sum(1 for _, r in moved if (step(r['official']['label'], r['variants'][name]['label']) or 0) > 0),
            up=sum(1 for _, r in moved if (step(r['official']['label'], r['variants'][name]['label']) or 0) < 0),
            median_score_delta=statistics.median(deltas) if deltas else None,
            mean_abs_score_delta=statistics.fmean(abs(d) for d in deltas) if deltas else None,
            median_buy_change_pct=100 * statistics.median(buys) if buys else None,
            transitions={k: sorted(v) for k, v in sorted(transitions.items())})
    return summary


def report(bundle_path, results, skipped, summary):
    out = ['# Current window vs. last fiscal year: label sensitivity', '',
           f'Build: `{bundle_path.name}` · stocks in build: {len(results) + len(skipped)} · recomputed: {len(results)}'
           f" (of which {sum(1 for r in results.values() if r['official']['label'])} have a complete official label)"
           f' · skipped: {len(skipped)}. The study reproduces the build label in '
           f"{sum(1 for r in results.values() if r['official']['label'] == r['build_label'])} of {len(results)} cases.", '',
           'Research only. G = latest-quarter revenue growth, D = share change over the same year (buybacks into '
           'shareholder yield), G+D = both. One-offs and share classes are not adjusted (issuer checks only). '
           f"Inputs from SEC filings where the build is newer than Yahoo: {sum(1 for r in results.values() if r.get('inputs', {}).get('source') == 'SEC')} stocks, marked (SEC).", '',
           '| Variant | Compared | Label changes | Worse | Better | Median score Δ | Mean abs score Δ | Median buy-up-to Δ |',
           '|---|---|---|---|---|---|---|---|']
    fmt = lambda v, d=3: '—' if v is None else f'{v:+.{d}f}'
    for name, s in summary.items():
        out.append(f"| {name} | {s['compared']} | {s['label_changes']} | {s['down']} | {s['up']} | "
                   f"{fmt(s['median_score_delta'])} | {fmt(s['mean_abs_score_delta'])} | "
                   f"{fmt(s['median_buy_change_pct'], 1)}{'%' if s['median_buy_change_pct'] is not None else ''} |")
    out += ['', '## Stocks whose label changes in any variant', '',
            '| Ticker | Official | G | D | G+D | Score official → G+D | Buy up to official → G+D '
            '| Revenue growth FY → Q | Share change FY → YoY |',
            '|---|---|---|---|---|---|---|---|---|']
    num = lambda x: '—' if x is None else f'{x:.1f}'
    buy = lambda x: '—' if not x else f'{x:.2f}'
    sc = lambda x: '—' if x is None else f'{x:.3f}'
    for t, r in sorted(results.items()):
        v = r['variants']
        if not r['official']['label'] or all(x['label'] in (r['official']['label'], None) for x in v.values()):
            continue
        last = v.get('G+D') or v.get('G') or v.get('D')
        g = (v.get('G') or {}).get('changes', {}).get('g')
        d = (v.get('D') or {}).get('changes', {}).get('d')
        lab = lambda k: v[k]['label'] if k in v else '—'
        out.append(f"| {t}{' (SEC)' if r.get('inputs', {}).get('source') == 'SEC' else ''} | {r['official']['label']} | {lab('G')} | {lab('D')} | {lab('G+D')} | "
                   f"{sc(r['official']['score'])} → {sc(last['score'])} | {buy(r['official']['buy'])} → {buy(last['buy'])} | "
                   f"{num(g[0]) if g else '—'} → {num(g[1]) if g else '—'} | {num(d[0]) if d else '—'} → {num(d[1]) if d else '—'} |")
    reasons = {}
    for t, r in results.items():
        if not r['official']['label']:
            skipped = dict(skipped, **{t: 'official label incomplete (no comparison)'})
    for t, why in skipped.items():
        reasons.setdefault(why.split(' 20')[0] if why.startswith('Yahoo quarter') else why, []).append(t)
    out += ['', '## Skipped', ''] + [f'- {k}: {len(v)} ({", ".join(sorted(v))})' for k, v in sorted(reasons.items())]
    return '\n'.join(out) + '\n'


def main():
    bundle_path, bundle = latest_bundle()
    inputs = bundle['_evidence']['inputs']
    results, skipped, sec = {}, {}, None
    for ticker, row in sorted(inputs.items()):
        opp = (bundle.get(ticker) or {}).get('opportunity')
        sym = symbol(row)
        if not opp or not opp.get('as_of') or not sym:
            skipped[ticker] = 'no official assessment or symbol in the build'
            continue
        try:
            frames = fetch(sym)
        except Exception as exc:
            skipped[ticker] = f'Yahoo fetch failed: {type(exc).__name__}'
            continue
        quarter, why = quarter_inputs(row, frames)
        if quarter is None and why.startswith('Yahoo quarter') and newer_than_yahoo(why):
            if sec is None and os.environ.get('SEC_USER_AGENT'):
                sec = Sec(os.environ['SEC_USER_AGENT'])
            if sec is not None:
                quarter, why = sec_inputs(row, sec, sym)
            else:
                why += '; SEC fallback needs SEC_USER_AGENT'
        if quarter is None:
            skipped[ticker] = why
            continue
        try:
            res = compare(ticker, row, opp, quarter)
        except Exception as exc:
            skipped[ticker] = f'model error: {type(exc).__name__}: {exc}'
            continue
        if not res['variants']:
            skipped[ticker] = 'comparison not possible (period mismatch in the model row)'
            continue
        res['inputs'] = quarter
        results[ticker] = res
        time.sleep(0.3)
    summary = summarize(results, skipped)
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(dict(build=bundle_path.name, run_at=datetime.now(timezone.utc).isoformat(),
                                        summary=summary, results=results, skipped=skipped), indent=1, default=str))
    text = report(bundle_path, results, skipped, summary)
    OUT_MD.write_text(text)
    print(text)


if __name__ == '__main__':
    main()
