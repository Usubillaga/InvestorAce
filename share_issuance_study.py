"""InvestorAce™ study: net share buybacks and issuance (owner, 27 Dec 2026: "both" - insider buys and net buybacks).

Why: companies that shrink their share count tend to do better afterwards and heavy issuers worse (Ikenberry,
Lakonishok and Vermaelen 1995; Pontiff and Woodgate 2008). Data the price studies did not use: the share count the
company itself reports on the cover of its 10-K (XBRL dei:EntityCommonStockSharesOutstanding, all classes summed).

Rules, fixed before the run:
  change     shares on this 10-K cover / shares on the previous 10-K cover (filed 300-430 days earlier) - 1
  splits     a ratio within 1.5% of a split ratio (1.5, 2, 3, 4, 5, 10, 20 or their inverses, and 1/8, 1/15, 1/25,
             1/30, 1/40, 1/50) or beyond 3x / below 1/3 is dropped: the cover count is not split-adjusted
  deciles    buyback = the lowest 10% of the changes of all 10-Ks filed in the previous four calendar quarters
             (point in time), issue = the highest 10%, mid = the rest
  event day  the 10-K filing day; entry at the next open
Exits, excess and baseline as sue_study. Passes (fixed before the run): buyback decile, stocks never in the S&P 500,
all stages, at 60 AND at 126 sessions: mean and median excess above the baseline in 2010-2017 and in 2018-now,
and Newey-West t >= 2.0 on monthly means. Issue (should lag), stage 2 and the spread are reported beside it.
Survivors only, no costs. Research only: no rule in InvestorAce reads this.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

import edge_trio_study as et
import hammer_volume_study as hv
import insider_study as ins
import pead_hold_study as ph
import sue_study as su

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'share_issuance.json'
OUT_MD = ROOT / 'backtests' / 'share_issuance.md'
CACHE = ROOT / '.cache' / 'sec_shares.json'
CONCEPT = 'https://data.sec.gov/api/xbrl/companyconcept/CIK{:010d}/dei/EntityCommonStockSharesOutstanding.json'
SPLIT = su.SPLIT
LABELS = ('buyback', 'issue', 'mid')
JUDGE = ('d60', 'd126')
SPLITS = [1.5, 2, 3, 4, 5, 10, 20]
SPLITS = SPLITS + [1 / x for x in SPLITS] + [1 / 8, 1 / 15, 1 / 25, 1 / 30, 1 / 40, 1 / 50]
TOL = 0.015


def split_like(ratio):
    if not ratio > 0 or ratio > 3 or ratio < 1 / 3:
        return True
    return any(abs(ratio / s - 1) <= TOL for s in SPLITS)


def changes(facts):
    """[(filed, change)] for each 10-K, from the cover facts (one accession may list several classes)."""
    by = {}
    for f in facts:
        if f.get('form') != '10-K' or not f.get('accn'):
            continue
        a = by.setdefault(f['accn'], {'filed': f['filed'], 'ends': {}})
        a['ends'].setdefault(f['end'], 0.0)
        a['ends'][f['end']] += float(f['val'])
    rows = []
    for a in by.values():
        last = max(a['ends'])                      # the cover date; an older end in the same filing is a comparative
        rows.append((pd.Timestamp(a['filed']), a['ends'][last]))
    rows.sort()
    out = []
    for i, (filed, sh) in enumerate(rows):
        prev = [(abs((filed - f).days - 365), s) for f, s in rows[:i] if 300 <= (filed - f).days <= 430]
        if not prev or sh <= 0:
            continue
        p = min(prev)[1]
        if p <= 0:
            continue
        ratio = sh / p
        if not split_like(ratio):
            out.append((str(filed.date()), ratio - 1))
    return out


def fetch(ciks, get=et._get, rate=et.SEC_RATE, sleep=time.sleep, clock=time.monotonic):
    out, last = {}, 0.0
    for n, cik in enumerate(ciks, 1):
        wait = 1.0 / rate - (clock() - last)
        if wait > 0:
            sleep(wait)
        last = clock()
        try:
            data = get(CONCEPT.format(cik))
            ev = changes(data.get('units', {}).get('shares', []))
        except Exception:                                  # noqa: BLE001 - 404 when the company has no cover tag
            continue
        if ev:
            out[cik] = ev
        if n % 500 == 0:
            print(f'shares: {n}/{len(ciks)} companies, {len(out)} with changes', file=sys.stderr, flush=True)
    return out


def load(ciks):
    if CACHE.exists():
        cached = {int(k): [tuple(x) for x in v] for k, v in json.loads(CACHE.read_text()).items()}
        if cached:
            return cached
    got = fetch(ciks)
    CACHE.parent.mkdir(exist_ok=True)
    CACHE.write_text(json.dumps({str(k): v for k, v in got.items()}))
    return got


def label(rows):
    """rows: [(cik, filed, change)] -> DataFrame with label buyback / issue / mid (point in time, sue_study.label)."""
    lab = su.label(pd.DataFrame(rows, columns=['cik', 'filed', 'sue']))
    lab['label'] = lab['label'].map({'top': 'issue', 'bottom': 'buyback', 'mid': 'mid'})
    return lab


def summarize(ev, base, coverage):
    out = {'coverage': coverage, 'tables': {}, 'spread': {}}
    for lab in LABELS:
        for g in ('never', 'ever'):
            for s in (2, 'all'):
                out['tables'][f'{lab}|{g}|{s}'] = {n: su.judge(ev, base, lab, g, s, n) for n in su.EXITS}
    for g in ('never', 'ever'):
        for s in (2, 'all'):
            out['spread'][f'{g}|{s}'] = {n: su.spread(ev, g, s, n, hi='buyback', lo='issue') for n in su.EXITS}
    t = out['tables']['buyback|never|all']
    out['decides'] = all(t[n]['passes'] for n in JUDGE)
    return out


def report(r, meta):
    cov = r['coverage']
    L = [f'# InvestorAce™ — net share buybacks and issuance (10-K cover share count, SEC) ({meta["asof"]})', '',
         f'{meta["stocks"]:,} NYSE and Nasdaq stocks with Yahoo prices; {cov["companies"]:,} companies, '
         f'{cov["events"]:,} 10-K share-count changes labelled (split-like ratios dropped). buyback = the lowest 10% '
         'of the year-on-year changes of the previous four quarters, issue = the highest 10%. Entry at the open after '
         'the 10-K filing day. Excess vs the S&P 500; baseline = sampled liquid days in the same stage, held alike. '
         'Survivors only, no costs. Rules fixed before the run; research only.', '',
         f'**Verdict (buyback decile, never in the S&P 500, all stages, 60 and 126 sessions): '
         f'{"passes" if r["decides"] else "does not pass"}.**', '']
    L += ins.table(r, LABELS, halves=('2010–17', '2018–'))
    L += ['## Buyback minus issue decile (monthly means)', '']
    for key, sp in r['spread'].items():
        g, s = key.split('|')
        L.append(f'- {g} in the S&P 500, {"all stages" if s == "all" else "stage 2"}: ' + '; '.join(
            f'{ph.EXIT_LABEL[n]} {su._p(sp[n].get("mean"))}'
            + ('' if sp[n].get('t') is None else f' (t {sp[n]["t"]:.1f})') for n in su.EXITS if sp[n].get('n')))
    return '\n'.join(L) + '\n'


def main():
    import panic_backtest as pb
    pairs = et.universe(et._get(et.TICKERS_URL)['data'])
    ever = {pb.yahoo(t) for _, mem in pb.fetch_members() for t in mem}
    ch = load([c for _, c in pairs])
    lab = label([(cik, filed, x) for cik, evs in ch.items() for filed, x in evs])
    by_cik = {}
    for r in lab.itertuples():
        by_cik.setdefault(r.cik, []).append((str(r.filed.date()), r.label))
    idx = hv.download(['^GSPC']).get('^GSPC')
    if idx is None or idx.empty:
        raise SystemExit('no ^GSPC prices from Yahoo: the excess returns need the index')
    ev, base = ph.Store(), ph.Store()
    cik_of = dict(pairs)
    tickers = [t for t, _ in pairs]
    got = 0
    for i in range(0, len(tickers), hv.CHUNK):
        frames = hv.download(tickers[i:i + hv.CHUNK])
        got += len(frames)
        for t, f in frames.items():
            su.scan(t, f, idx, 'ever' if t in ever else 'never', by_cik.get(cik_of[t], []), ev, base, labels=LABELS)
        print(f'{min(i + hv.CHUNK, len(tickers))}/{len(tickers)} tickers, {got} with prices', file=sys.stderr,
              flush=True)
    result = summarize(ev, base, {'companies': len(ch), 'events': int(len(lab)),
                                  'median_change': float(np.median([x for v in ch.values() for _, x in v]))
                                  if ch else None})
    meta = {'asof': str(idx.index[-1].date()), 'tickers': len(tickers), 'stocks': got}
    result['meta'] = meta
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(result, indent=1, allow_nan=False, default=float) + '\n', encoding='utf-8')
    text = report(result, meta)
    OUT_MD.write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
