"""InvestorAce™ study: insider purchases (owner, 27 Dec 2026: "both" - insider cluster buys and net share buybacks).

Why: insiders buying with their own money is information that is neither the price nor the quarterly report
(Lakonishok and Lee 2001; Cohen, Malloy and Pomorski 2012, "opportunistic" insiders). Sales are left out: insiders
sell for taxes and diversification.

Data: the SEC "Insider Transactions Data Sets" (Forms 3/4/5 by quarter, www.sec.gov, 2006 on). Kept: Form 4
(not amendments), non-derivative open-market purchases (code P, acquired), by an officer or a director (owners
listed only as 10% holders or "other" are left out), at a price above zero.

Events, fixed before the run (event day = the Form 4 filing day, when the purchase became public; entry at the next
open):
  cluster  the filing on which 3 or more different insiders of one company have filed purchases within 30 calendar
           days; then no new cluster for that company for 90 days
  opp      a purchase of at least $25,000 by an "opportunistic" insider: one who did NOT buy in the same calendar month
           in each of the three previous calendar years (Cohen, Malloy and Pomorski); from 2009, first per company per
           90 days
  any      any officer or director purchase of at least $25,000, first per company per 90 days (reported only)
Exits as pead_hold_study (5 ... 252 sessions, or a close below the 50- / 200-day average). Excess vs the S&P 500;
baseline = 1-in-10 sample of liquid days in the same stage, group and half, held alike.
Passes (fixed before the run): cluster, stocks never in the S&P 500, all stages, at 60 AND at 126 sessions: mean and
median excess above the baseline in 2006-2015 and in 2016-now, and Newey-West t >= 2.0 on monthly means. Stage 2 and
the other events are reported beside it. Survivors only, no costs. Research only: no rule in InvestorAce reads this.
"""
import io
import json
import sys
import time
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

import edge_trio_study as et
import hammer_volume_study as hv
import pead_hold_study as ph
import sue_study as su

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'insider.json'
OUT_MD = ROOT / 'backtests' / 'insider.md'
CACHE = ROOT / '.cache' / 'insider_purchases_v2.csv'   # v2: net of same-filing sales, one row per filing
URL = 'https://www.sec.gov/files/structureddata/data/insider-transactions-data-sets/{}q{}_form345.zip'
START, SPLIT = pd.Timestamp('2006-04-01'), pd.Timestamp('2016-01-01')
OPP_FROM = pd.Timestamp('2009-01-01')
MIN_VALUE = 25_000.0
CLUSTER_N, CLUSTER_DAYS, GAP_DAYS = 3, 30, 90
LABELS = ('cluster', 'opp', 'any')
JUDGE = ('d60', 'd126')


def _bytes(url):
    import urllib.request
    req = urllib.request.Request(url, headers={'User-Agent': et.AGENT, 'Accept-Encoding': 'identity'})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def _tsv(z, name, cols):
    with z.open(name) as f:
        return pd.read_csv(f, sep='\t', usecols=cols, dtype=str, quoting=3, on_bad_lines='skip',
                           encoding='latin-1')


def parse_quarter(blob):
    """Officer/director open-market purchases in one quarterly zip: cik, filed, owner, month, value."""
    z = zipfile.ZipFile(io.BytesIO(blob))
    sub = _tsv(z, 'SUBMISSION.tsv', ['ACCESSION_NUMBER', 'FILING_DATE', 'DOCUMENT_TYPE', 'ISSUERCIK'])
    sub = sub[sub['DOCUMENT_TYPE'] == '4']
    own = _tsv(z, 'REPORTINGOWNER.tsv', ['ACCESSION_NUMBER', 'RPTOWNERCIK', 'RPTOWNER_RELATIONSHIP'])
    rel = own['RPTOWNER_RELATIONSHIP'].fillna('')
    own = own[rel.str.contains('Director') | rel.str.contains('Officer')]
    tr = _tsv(z, 'NONDERIV_TRANS.tsv', ['ACCESSION_NUMBER', 'TRANS_DATE', 'TRANS_CODE', 'TRANS_SHARES',
                                        'TRANS_PRICEPERSHARE', 'TRANS_ACQUIRED_DISP_CD'])
    tr['sh'] = pd.to_numeric(tr['TRANS_SHARES'], errors='coerce')
    sold = tr[tr['TRANS_CODE'] == 'S'].groupby('ACCESSION_NUMBER')['sh'].sum()
    tr = tr[(tr['TRANS_CODE'] == 'P') & (tr['TRANS_ACQUIRED_DISP_CD'] == 'A')].copy()
    tr['value'] = tr['sh'] * pd.to_numeric(tr['TRANS_PRICEPERSHARE'], errors='coerce')
    tr = tr[tr['value'] > 0]
    tr['tdate'] = pd.to_datetime(tr['TRANS_DATE'], format='%d-%b-%Y', errors='coerce')
    val = tr.groupby('ACCESSION_NUMBER').agg(value=('value', 'sum'), sh=('sh', 'sum'), tdate=('tdate', 'min'))
    # a sale and buy-back in the same filing (personal planning, trust transfers) is not a net purchase
    net = val['sh'] - sold.reindex(val.index).fillna(0)
    val = val[net > 0].assign(value=lambda v: v['value'] * (net[net > 0] / v['sh']))
    m = sub.merge(own, on='ACCESSION_NUMBER').merge(val, left_on='ACCESSION_NUMBER', right_index=True)
    # a joint filing reports the same shares once per owner: keep one buyer per filing
    m = m.assign(_o=pd.to_numeric(m['RPTOWNERCIK'], errors='coerce')).sort_values('_o')
    m = m.drop_duplicates('ACCESSION_NUMBER')
    out = pd.DataFrame({'cik': pd.to_numeric(m['ISSUERCIK'], errors='coerce'),
                        'filed': pd.to_datetime(m['FILING_DATE'], format='%d-%b-%Y', errors='coerce'),
                        'owner': pd.to_numeric(m['RPTOWNERCIK'], errors='coerce'),
                        'tdate': m['tdate'], 'value': m['value'].astype(float)})
    return out.dropna(subset=['cik', 'filed', 'owner'])


def fetch(get=_bytes, today=None, sleep=time.sleep):
    today = today or pd.Timestamp.today()
    parts = []
    for y in range(2006, today.year + 1):
        for q in range(1, 5):
            if pd.Timestamp(y, 3 * q - 2, 1) > today:
                break
            try:
                blob = get(URL.format(y, q))
            except Exception as e:                              # noqa: BLE001 - a quarter not yet published
                print(f'insider data {y}q{q}: {e}', file=sys.stderr, flush=True)
                continue
            parts.append(parse_quarter(blob))
            print(f'insider data {y}q{q}: {len(parts[-1])} purchases', file=sys.stderr, flush=True)
            sleep(0.5)
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(
        columns=['cik', 'filed', 'owner', 'tdate', 'value'])


def load():
    if CACHE.exists():
        df = pd.read_csv(CACHE, parse_dates=['filed', 'tdate'])
        if len(df):
            return df
    df = fetch()
    CACHE.parent.mkdir(exist_ok=True)
    df.to_csv(CACHE, index=False)
    return df


def _thin(days, gap=GAP_DAYS):
    out, last = [], None
    for d in sorted(days):
        if last is None or (d - last).days >= gap:
            out.append(d)
            last = d
    return out


def events(p):
    """{cik: [(day, label)]} from the purchases table."""
    p = p.dropna(subset=['filed']).sort_values('filed')
    p = p.assign(month=p['tdate'].fillna(p['filed']).dt.month, year=p['tdate'].fillna(p['filed']).dt.year)
    bought = set(zip(p['owner'], p['year'], p['month']))
    routine = np.array([all((o, y - k, m) in bought for k in (1, 2, 3))
                        for o, y, m in zip(p['owner'], p['year'], p['month'])], bool)
    p = p.assign(routine=routine)
    out = {}
    for cik, g in p.groupby('cik'):
        evs = []
        big = g[g['value'] >= MIN_VALUE]
        evs += [(d, 'any') for d in _thin(big['filed'])]
        opp = big[~big['routine'] & (big['filed'] >= OPP_FROM)]
        evs += [(d, 'opp') for d in _thin(opp['filed'])]
        days, owners = g['filed'].to_numpy(), g['owner'].to_numpy()
        hits = []
        for i in range(len(days)):
            lo = days[i] - np.timedelta64(CLUSTER_DAYS, 'D')
            window = owners[(days > lo) & (days <= days[i])]
            if len(set(window)) >= CLUSTER_N:
                hits.append(pd.Timestamp(days[i]))
        evs += [(d, 'cluster') for d in _thin(hits)]
        if evs:
            out[int(cik)] = [(str(d.date()), lab) for d, lab in evs]
    return out


def summarize(ev, base, coverage):
    out = {'coverage': coverage, 'tables': {}}
    for lab in LABELS:
        for g in ('never', 'ever'):
            for s in (2, 'all'):
                out['tables'][f'{lab}|{g}|{s}'] = {n: su.judge(ev, base, lab, g, s, n, split=SPLIT)
                                                   for n in su.EXITS}
    t = out['tables']['cluster|never|all']
    out['decides'] = all(t[n]['passes'] for n in JUDGE)
    return out


def _p(x, d=2):
    return '—' if x is None else f'{x * 100:+.{d}f}%'


def table(r, labels, groups=(('never', 'never in the S&P 500 (decides)'), ('ever', 'ever in the S&P 500')),
          halves=('2006–15', '2016–')):
    L = []
    for g, glabel in groups:
        for s in ('all', 2):
            L += [f'## {glabel} — {"all stages" if s == "all" else "stage 2"}', '',
                  f'| Event | Exit | Events | Excess (mean) | Median | Hit | Base excess | {halves[0]} vs base | '
                  f'{halves[1]} vs base | NW t | Passes |', '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|']
            for lab in labels:
                for name in su.EXITS:
                    v = r['tables'][f'{lab}|{g}|{s}'][name]
                    a, b = v['all']['sig'], v['all']['base']
                    if not a.get('n'):
                        continue
                    e = []
                    for half in ('early', 'late'):
                        x, bb = v[half]['sig'], v[half]['base']
                        e.append(_p(x['mean'] - bb['mean']) if x.get('n') and bb.get('n') else '—')
                    t = '—' if v['t'] is None else f'{v["t"]:.1f}'
                    L.append(f'| {lab} | {ph.EXIT_LABEL[name]} | {a["n"]:,} | {_p(a["mean"])} | {_p(a["median"])} | '
                             f'{a["hit"] * 100:.0f}% | {_p(b.get("mean"))} | {e[0]} | {e[1]} | {t} | '
                             f'{"yes" if v["passes"] else "no"} |')
            L.append('')
    return L


def report(r, meta):
    cov = r['coverage']
    L = [f'# InvestorAce™ — insider purchases (Form 4, SEC) ({meta["asof"]})', '',
         f'{meta["stocks"]:,} NYSE and Nasdaq stocks with Yahoo prices; {cov["purchases"]:,} officer and director '
         f'open-market purchases at {cov["companies"]:,} companies. cluster = 3+ insiders within 30 days; opp = a '
         '$25k+ purchase by an insider who did not buy in the same month in each of the 3 previous years; any = any '
         '$25k+ purchase.'
         'Net of sales in the same filing (a sale and buy-back is dropped); a joint filing counts once. '
         'Entry at the open after the Form 4 filing day. Excess vs the S&P 500; baseline = sampled '
         'liquid days in the same stage, held alike. Survivors only, no costs. Rules fixed before the run; research '
         'only.', '',
         f'**Verdict (cluster, never in the S&P 500, all stages, 60 and 126 sessions): '
         f'{"passes" if r["decides"] else "does not pass"}.**', '']
    return '\n'.join(L + table(r, LABELS))


def main():
    import panic_backtest as pb
    pairs = et.universe(et._get(et.TICKERS_URL)['data'])
    ever = {pb.yahoo(t) for _, mem in pb.fetch_members() for t in mem}
    purchases = load()
    by_cik = events(purchases)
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
            su.scan(t, f, idx, 'ever' if t in ever else 'never', by_cik.get(cik_of[t], []), ev, base, start=START,
                    labels=LABELS)
        print(f'{min(i + hv.CHUNK, len(tickers))}/{len(tickers)} tickers, {got} with prices', file=sys.stderr,
              flush=True)
    cov = {'purchases': int(len(purchases)), 'companies': int(purchases['cik'].nunique()),
           'events': {lab: sum(1 for v in by_cik.values() for _, x in v if x == lab) for lab in LABELS}}
    result = summarize(ev, base, cov)
    meta = {'asof': str(idx.index[-1].date()), 'tickers': len(tickers), 'stocks': got}
    result['meta'] = meta
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(result, indent=1, allow_nan=False, default=float) + '\n', encoding='utf-8')
    text = report(result, meta)
    OUT_MD.write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
