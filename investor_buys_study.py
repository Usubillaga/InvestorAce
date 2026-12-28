"""InvestorAce™ study: does it pay to buy what well-known investors bought, while it is still near or below their price?
(owner, 28 Dec 2026: "David Tepper, Buffett, Pershing Square ... comprar las compañías que más fueron compradas por
inversores ... si se compran cuando tienen ganancias debajo de 10% o en negativo").

Data: the SEC's Form 13F data sets (every manager's US stock list at quarter end, from mid-2013); CUSIP to ticker
through the SEC's fails-to-deliver files. Lists are public up to 45 days after the quarter.

Rules, fixed before the run:
  named     the 30 well-known managers in NAMED (picked today, so with hindsight: they are famous because they did well)
  focused   every manager with 5-40 US stocks and at least $1 billion in that quarter's list (no hindsight in the choice)
  buy       a stock that is new in the list or whose share count, corrected for splits, grew 10%+ since the previous
            quarter, and is at least 0.5% of the list; options left out
  gain      last close before the entry / average close of the quarter in which they bought, minus 1 (13F shows no
            purchase price, so the quarter's average stands in for it)
  entry     the first open more than 47 days after the quarter end, when all lists are public
  most      the 10 stocks bought by most managers of the group (at least 2; ties: larger summed share of the lists)
  stock     NYSE/Nasdaq, close >= $5, 20-day dollar volume >= $10M before the entry
  excess    vs the S&P 500, held 63, 126 or 252 sessions; one equal-weight basket per quarter
  edge      excess minus the average of all other NYSE/Nasdaq stocks of that quarter in the same gain class
            (below 0, 0-10%, above 10%)
Passes: "most bought with a gain below 10%", for named and for focused, each on its own: at 126 AND 252 sessions the mean
  quarterly excess vs the S&P 500 is above zero with Newey-West t >= 2.5, positive before and from 2020, and the edge is
  above zero; at least 15 quarters in each half. Everything else, the three investors included, is information.
Limits: companies that no longer trade are missing (takeovers too); a list shows neither sales within the quarter nor
short positions; no costs. Research only: no rule in InvestorAce reads this.
"""
import io
import json
import re
import sys
import time
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

import crash_turn_study as ct
import edge_trio_study as et
import hammer_volume_study as hv
import insider_study as ins
import pead_hold_study as ph

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'investor_buys.json'
OUT_MD = ROOT / 'backtests' / 'investor_buys.md'
PAGE_13F = 'https://www.sec.gov/data-research/sec-markets-data/form-13f-data-sets'
PAGE_FTD = 'https://www.sec.gov/data-research/sec-markets-data/fails-deliver-data'
NAMED = {
    'Buffett (Berkshire)': [1067983], 'Tepper (Appaloosa)': [1656456, 1006438],
    'Ackman (Pershing Square)': [1336528, 2026053], 'Klarman (Baupost)': [1061768], 'Einhorn (Greenlight)': [1079114],
    'Loeb (Third Point)': [1040273], 'Druckenmiller (Duquesne)': [1536411], 'Li Lu (Himalaya)': [1709323],
    'Akre': [1112520], 'Coleman (Tiger Global)': [1167483], 'Halvorsen (Viking)': [1103804],
    'Mandel (Lone Pine)': [1061165], 'ValueAct': [1418814], 'Icahn': [921669], 'Peltz (Trian)': [1345471],
    'Singer (Elliott)': [1791786, 1048445], 'Soros': [1029160], 'Burry (Scion)': [1649339], 'Smith (Fundsmith)': [1569205],
    'Laffont (Coatue)': [1135730], 'Hohn (TCI)': [1647251, 1362598], 'Paulson': [1035674], 'Pabrai (Dalal)': [1549575],
    'Meister (Corvex)': [1535472], 'Starboard': [1517137], 'Marks (Oaktree)': [949509], 'Abrams': [1358706],
    'Berkowitz (Fairholme)': [1056831], 'Robbins (Glenview)': [1138995], 'Gerstner (Altimeter)': [1541617]}
THREE = ('Buffett (Berkshire)', 'Tepper (Appaloosa)', 'Ackman (Pershing Square)')
HOLDS, JUDGE, SPLIT = (63, 126, 252), (126, 252), pd.Timestamp('2020-01-01')
WAIT_DAYS, GREW, WEIGHT, TOP, MIN_BUYERS = 47, 1.10, 0.005, 10, 2
FOCUS_N, FOCUS_USD, MIN_DOLLAR, MIN_Q, T_PASS = (5, 40), 1e9, 1e7, 15, 2.5
CLASSES = {'low': 'Gain below 10% (decides)', 'neg': 'Below their price', 'mid': 'Gain 0-10%', 'high': 'Gain above 10%',
           'all': 'All'}
WHO = {'named|most': 'Most bought by the 30 well-known investors', 'focused|most': 'Most bought by focused managers',
       'named|all': 'Every purchase of the 30 investors', **{f'{n}|all': n for n in THREE}}

# same company under a new name AND a new CUSIP, which the name check cannot see: Google, Priceline (Booking)
RENAMED = {'38259P508': 'GOOGL', '38259P706': 'GOOGL', '741503403': 'BKNG'}


# ---------- SEC data ----------

def _get(url):
    for attempt in range(3):
        try:
            time.sleep(0.2)
            return ins._bytes(url)
        except Exception:                                    # noqa: BLE001 - retried, then reported by the caller
            if attempt == 2:
                raise
            time.sleep(10)


def links(page, pattern):
    found = re.findall(r'href="([^"]*' + pattern + r'[^"]*\.zip)"', _get(page).decode('utf-8', 'replace'))
    return [u if u.startswith('http') else 'https://www.sec.gov' + u for u in dict.fromkeys(found)]


def _tsv(z, name, cols, **kw):
    path = next(n for n in z.namelist() if n.upper().endswith(name))
    return pd.read_csv(z.open(path), sep='\t', usecols=cols, dtype=str, quoting=3, on_bad_lines='skip',
                       encoding='latin-1', **kw)


def lists(blob):
    """Stock lists in one 13F data set: who (cik), period, cusip, value in dollars, shares (named or focused size)."""
    z = zipfile.ZipFile(io.BytesIO(blob))
    s = _tsv(z, 'SUBMISSION.TSV', ['ACCESSION_NUMBER', 'FILING_DATE', 'SUBMISSIONTYPE', 'CIK', 'PERIODOFREPORT'])
    s = s[s['SUBMISSIONTYPE'].isin(['13F-HR', '13F-HR/A'])]
    s = s.merge(_tsv(z, 'COVERPAGE.TSV', ['ACCESSION_NUMBER', 'AMENDMENTTYPE']), on='ACCESSION_NUMBER', how='left')
    s = s.merge(_tsv(z, 'SUMMARYPAGE.TSV', ['ACCESSION_NUMBER', 'TABLEENTRYTOTAL', 'TABLEVALUETOTAL']),
                on='ACCESSION_NUMBER', how='left')
    s['filed'] = pd.to_datetime(s['FILING_DATE'], format='%d-%b-%Y', errors='coerce')
    s['period'] = pd.to_datetime(s['PERIODOFREPORT'], format='%d-%b-%Y', errors='coerce')
    s['cik'] = pd.to_numeric(s['CIK'], errors='coerce')
    s = s.dropna(subset=['filed', 'period', 'cik'])
    s = s[(s['filed'] - s['period']).dt.days.between(0, WAIT_DAYS)]
    unit = np.where(s['filed'] < pd.Timestamp('2023-01-03'), 1000.0, 1.0)
    total = pd.to_numeric(s['TABLEVALUETOTAL'], errors='coerce') * unit
    rows = pd.to_numeric(s['TABLEENTRYTOTAL'], errors='coerce')
    named = {c for v in NAMED.values() for c in v}
    s = s[s['cik'].isin(named) | ((rows <= 120) & (total >= FOCUS_USD / 2))]
    want, parts = set(s['ACCESSION_NUMBER']), []
    for c in _tsv(z, 'INFOTABLE.TSV', ['ACCESSION_NUMBER', 'CUSIP', 'VALUE', 'SSHPRNAMT', 'SSHPRNAMTTYPE', 'PUTCALL'],
                  chunksize=500_000):
        parts.append(c[c['ACCESSION_NUMBER'].isin(want) & (c['SSHPRNAMTTYPE'] == 'SH') & c['PUTCALL'].isna()])
    t = pd.concat(parts).merge(s[['ACCESSION_NUMBER', 'cik', 'period', 'filed', 'AMENDMENTTYPE']], on='ACCESSION_NUMBER')
    t['value'] = pd.to_numeric(t['VALUE'], errors='coerce') * np.where(t['filed'] < pd.Timestamp('2023-01-03'), 1000., 1.)
    t['shares'] = pd.to_numeric(t['SSHPRNAMT'], errors='coerce')
    t['cusip'] = t['CUSIP'].str.strip().str.upper().str.zfill(9)
    return t[(t['value'] > 0) & (t['shares'] > 0)][['ACCESSION_NUMBER', 'cik', 'period', 'filed', 'AMENDMENTTYPE', 'cusip',
                                                   'value', 'shares']]


def final_lists(t):
    """The list as known at the entry: the last full report of the quarter plus later 'new holdings' amendments."""
    t = t.sort_values(['filed', 'ACCESSION_NUMBER'])
    new = t['AMENDMENTTYPE'].fillna('') == 'NEW HOLDINGS'
    full = t[~new].groupby(['cik', 'period'])[['ACCESSION_NUMBER', 'filed']].last()
    t = t.merge(full.add_prefix('last_').reset_index(), on=['cik', 'period'])      # may be empty: 2013 Q2 has no lists
    new = t['AMENDMENTTYPE'].fillna('') == 'NEW HOLDINGS'
    t = t[(t['ACCESSION_NUMBER'] == t['last_ACCESSION_NUMBER']) | (new & (t['filed'] >= t['last_filed']))]
    return t.groupby(['cik', 'period', 'cusip'], as_index=False)[['value', 'shares']].sum()


def _word(name):
    w = re.findall(r'[A-Z0-9]+', str(name).upper())
    return next((x for x in w if x != 'THE'), '')


def cusip_map(files, data):
    """{cusip: universe ticker} from fails-to-deliver files in time order and the SEC's ticker rows."""
    chosen = {c: t for t, c in et.universe(data)}
    by_symbol = {re.sub(r'[^A-Z]', '', str(t).upper()): (int(c), n) for c, n, t, _ in data if t}
    seen, last = {}, 0
    for k, blob in enumerate(files):
        z = zipfile.ZipFile(io.BytesIO(blob))
        d = pd.read_csv(z.open(z.namelist()[0]), sep='|', dtype=str, quoting=3, on_bad_lines='skip', encoding='latin-1')
        d.columns = [c.strip().upper() for c in d.columns]
        d = d.dropna(subset=['CUSIP', 'SYMBOL']).drop_duplicates('CUSIP', keep='last')
        for c, s, n in zip(d['CUSIP'], d['SYMBOL'], d['DESCRIPTION']):
            seen[c.strip().upper().zfill(9)] = (re.sub(r'[^A-Z]', '', s.upper()), n, k)
        last = k
    out = {}
    for c, (s, n, k) in seen.items():
        if s in by_symbol and by_symbol[s][0] in chosen:
            # an old CUSIP's symbol may belong to another company today: then the names must agree
            if k >= last - 7 or _word(n) == _word(by_symbol[s][1]):
                out[c] = chosen[by_symbol[s][0]]
    out.update({c: chosen[by_symbol[s][0]] for c, s in RENAMED.items() if by_symbol.get(s, (None,))[0] in chosen})
    return out


# ---------- prices ----------

def entry_day(period):
    return pd.Timestamp(period) + pd.DateOffset(days=WAIT_DAYS)


def quarter_rows(t, f, idx, periods):
    """One row per quarter for a stock: price at quarter end, average, gain, later excess, liquid or not."""
    f = ct.clean(f)
    if len(f) < 130:
        return []
    ix = idx.reindex(f.index)
    o, c, v = (f[k].to_numpy(float) for k in ('Open', 'Close', 'Volume'))
    io_, ic = ix['Open'].to_numpy(float), ix['Close'].to_numpy(float)
    cv, n, out = c * v, len(c), []
    for p in periods:
        a = int(f.index.searchsorted(p - pd.offsets.QuarterEnd(1), 'right'))
        z = int(f.index.searchsorted(p, 'right')) - 1
        e = int(f.index.searchsorted(entry_day(p), 'right'))
        if z - a < 40 or e - z > 45 or (p - f.index[z]).days > 7:
            continue
        avg = c[a:z + 1].mean()
        r = {'t': t, 'period': p, 'close': c[z], 'avg': avg, 'gain': c[e - 1] / avg - 1, 'now': c[-1] / avg - 1,
             'liquid': bool(c[e - 1] >= et.MIN_PRICE and cv[max(0, e - 20):e].mean() >= MIN_DOLLAR)}
        for h in HOLDS:
            r[f'd{h}'] = (float(np.clip(c[e + h - 1] / o[e] - ic[e + h - 1] / io_[e], -1, 3))
                          if e + h <= n and o[e] > 0 else np.nan)
        out.append(r)
    return out


def klass(gain):
    return np.where(gain < 0, 'neg', np.where(gain <= 0.10, 'mid', 'high'))


# ---------- purchases ----------

def purchases(t, prices):
    """Purchases: who, period, ticker, share of the list, growth (inf = new) and whether the manager is focused."""
    count = t.groupby(['cik', 'period'])['cusip'].transform('nunique')
    total = t.groupby(['cik', 'period'])['value'].transform('sum')
    t = t.assign(weight=t['value'] / total, focused=count.between(*FOCUS_N) & (total >= FOCUS_USD)).dropna(subset=['t'])
    name = {c: n for n, v in NAMED.items() for c in v}
    t = t.assign(who=t['cik'].map(name).fillna(t['cik'].astype(int).astype(str)))
    t = t.groupby(['who', 'period', 't'], as_index=False).agg(value=('value', 'sum'), shares=('shares', 'sum'),
                                                             weight=('weight', 'sum'), focused=('focused', 'max'))
    t = t.merge(prices[['t', 'period', 'close']], on=['t', 'period'], how='left')
    # value / adjusted close counts split-adjusted shares; a list filed in the wrong unit is 1000 times off
    r = t['value'] / t['shares'] / t['close']
    t['units'] = t['value'] / t['close'] * np.where(r < 0.05, 1000, np.where(r > 200, 0.001, 1))
    prev = t[['who', 'period', 't', 'units']].copy()
    prev['period'] = prev['period'] + pd.offsets.QuarterEnd(1)
    had = set(zip(prev['who'], prev['period']))
    t = t.merge(prev.rename(columns={'units': 'before'}), on=['who', 'period', 't'], how='left', indicator=True)
    known = np.array([k in had for k in zip(t['who'], t['period'])], bool)
    t['grew'] = np.where(t['_merge'] == 'left_only', np.inf, t['units'] / t['before'])
    return t[known & (t['grew'] >= GREW) & (t['weight'] >= WEIGHT)].drop(columns=['_merge', 'before'])


def most(b):
    g = b.groupby(['period', 't'], as_index=False).agg(buyers=('who', 'nunique'), weight=('weight', 'sum'))
    g = g[g['buyers'] >= MIN_BUYERS].sort_values(['period', 'buyers', 'weight'], ascending=[True, False, False])
    return g


def baskets(b, prices):
    """{key: rows with prices} for every line of WHO; the top 10 is taken within each gain class."""
    named, focused = b[b['who'].isin(NAMED)], b[b['focused']]
    px = prices[prices['liquid']]
    sets = {'named|most': most(named), 'focused|most': most(focused), 'named|all': named[['period', 't']].drop_duplicates()}
    sets.update({f'{n}|all': named.loc[named['who'] == n, ['period', 't']] for n in THREE})
    return {k: v.merge(px, on=['period', 't']) for k, v in sets.items()}


def choose(x, cls, top):
    k = klass(x['gain'])
    y = x if cls == 'all' else x[k != 'high'] if cls == 'low' else x[k == cls]
    return y.groupby('period').head(TOP) if top else y


def leg(y, h, ordinary):
    x = y.dropna(subset=[f'd{h}']).copy()
    key = pd.MultiIndex.from_arrays([x['period'], klass(x['gain'])])
    x['edge'] = x[f'd{h}'] - ordinary[f'd{h}'].reindex(key).to_numpy()
    q = x.groupby('period')[[f'd{h}', 'edge']].mean()
    s = q[f'd{h}']
    a, b = s[s.index < SPLIT], s[s.index >= SPLIT]

    def mean(v):
        return float(v.mean()) if v.notna().any() else None
    r = {'n': int(len(x)), 'quarters': int(len(q)), 'q_halves': [int(len(a)), int(len(b))], 'excess': mean(s),
         'median': float(x[f'd{h}'].median()) if len(x) else None, 'early': mean(a), 'late': mean(b),
         'edge': mean(q['edge']), 'beat': float((x[f'd{h}'] > 0).mean()) if len(x) else None,
         't': ph.nw_t(s.index, s, max(1, h // 63 - 1)) if len(q) else None}
    r['enough'] = min(r['q_halves']) >= MIN_Q
    r['passes'] = bool(r['enough'] and r['t'] is not None and r['t'] >= T_PASS and r['early'] > 0 and r['late'] > 0
                       and (r['edge'] or 0) > 0)
    return r


def summarize(b, prices, coverage):
    px = prices[prices['liquid']]
    ordinary = px.assign(k=klass(px['gain'])).groupby(['period', 'k'])[[f'd{h}' for h in HOLDS]].mean()
    out = {'coverage': coverage, 'tables': {}, 'verdict': {}}
    for key, x in baskets(b, prices).items():
        for cls in CLASSES:
            y = choose(x, cls, key.endswith('|most'))
            out['tables'][f'{key}|{cls}'] = {f'd{h}': leg(y, h, ordinary) for h in HOLDS}
    for g in ('named', 'focused'):
        t = [out['tables'][f'{g}|most|low'][f'd{h}'] for h in JUDGE]
        out['verdict'][g] = ('passes' if all(x['passes'] for x in t) else
                             'does not pass' if all(x['enough'] for x in t) else 'too few')
    last = b['period'].max()
    now = b[(b['period'] == last) & b['who'].isin(NAMED)].merge(prices[['t', 'period', 'avg', 'gain', 'now']],
                                                               on=['t', 'period'])
    top = most(now).merge(now[['t', 'avg', 'gain', 'now']].drop_duplicates('t'), on='t').head(20)
    out['latest'] = {
        'period': str(last.date()),
        'three': [{'who': r.who, 't': r.t, 'weight': r.weight, 'new': bool(np.isinf(r.grew)),
                   'grew': None if np.isinf(r.grew) else r.grew - 1, 'avg': r.avg, 'gain': r.gain, 'now': r.now}
                  for r in now[now['who'].isin(THREE)].sort_values(['who', 'weight'], ascending=[True, False]).itertuples()],
        'most': [{'t': r.t, 'buyers': int(r.buyers), 'who': sorted(now.loc[now['t'] == r.t, 'who']), 'avg': r.avg,
                  'gain': r.gain, 'now': r.now} for r in top.itertuples()]}
    return out


def _p(x, d=1):
    return '—' if x is None else f'{x * 100:+.{d}f}%'


def report(r, meta):
    c, v, now = r['coverage'], r['verdict'], r['latest']
    L = [f'# InvestorAce™ — buying what well-known investors bought ({meta["asof"]})', '',
         f'Form 13F lists of {c["quarters"]} quarters ({c["first"]} to {c["last"]}), {c["named"]} well-known managers and on '
         f'average {c["focused"]:.0f} focused managers a quarter. {c["mapped"] * 100:.0f}% of the well-known managers\' stock '
         'value has a ticker and prices today; the rest (funds, foreign listings, companies that no longer trade) is '
         'missing. Entry 47 days after the quarter end. Gain = price before the entry vs the average of the quarter they '
         'bought in. The 30 names were picked with hindsight. Rules fixed before the run; research only.', '',
         f'**Verdict, most bought with a gain below 10%: 30 well-known investors: {v["named"]}; focused managers: '
         f'{v["focused"]}.**', '']
    for key, title in WHO.items():
        L += [f'## {title}', '', '| Gain when public | Sessions | Stocks | Quarters | Excess vs S&P 500 | Median stock | '
              'Beat the index | Before 2020 | From 2020 | Edge vs similar | t | Passes |',
              '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|']
        for cls, name in CLASSES.items():
            for h in HOLDS:
                x = r['tables'][f'{key}|{cls}'][f'd{h}']
                ok = 'yes' if x['passes'] else 'no' if x['enough'] else 'too few'
                decides = key.endswith('|most') and cls == 'low' and h in JUDGE
                beat = '—' if x['beat'] is None else f'{x["beat"] * 100:.0f}%'
                L.append(f'| {name if key.endswith("|most") else name.replace(" (decides)", "")} | {h} | {x["n"]:,} | '
                         f'{x["quarters"]} | {_p(x["excess"])} | {_p(x["median"])} | {beat} | {_p(x["early"])} | '
                         f'{_p(x["late"])} | {_p(x["edge"])} | {"—" if x["t"] is None else format(x["t"], ".1f")} | '
                         f'{ok if decides else f"({ok})"} |')
        L.append('')
    L += [f'## Latest lists: purchases in the quarter to {now["period"]}', '',
          '| Investor | Stock | Purchase | Share of list | Quarter average | When public | Now |',
          '|---|---|---|---:|---:|---:|---:|']
    L += [f'| {x["who"]} | {x["t"]} | {"new" if x["new"] else _p(x["grew"], 0)} | {x["weight"] * 100:.1f}% | '
          f'{x["avg"]:.2f} | {_p(x["gain"])} | {_p(x["now"])} |' for x in now['three']]
    L += ['', '| Most bought | Buyers | Who | Quarter average | When public | Now |', '|---|---:|---|---:|---:|---:|']
    L += [f'| {x["t"]} | {x["buyers"]} | {", ".join(x["who"])} | {x["avg"]:.2f} | {_p(x["gain"])} | {_p(x["now"])} |'
          for x in now['most']]
    return '\n'.join(L) + '\n'


def load():
    """All stock lists and the ticker map."""
    parts = []
    urls = links(PAGE_13F, 'form13f')
    for i, u in enumerate(urls, 1):
        parts.append(final_lists(lists(_get(u))))      # a quarter's lists are all in one data set
        print(f'13F data {i}/{len(urls)}: {len(parts[-1])} rows', file=sys.stderr, flush=True)
    t = pd.concat(parts, ignore_index=True).drop_duplicates(['cik', 'period', 'cusip'], keep='last')
    ftd = {}
    for u in links(PAGE_FTD, 'cnsfails'):
        m = re.search(r'cnsfails(\d{4})(\d{2})([ab])', u)
        if m and int(m[1]) >= 2013:
            ftd[m[1] + m[2] + m[3]] = u
    keys = sorted(ftd)
    keep = [k for i, k in enumerate(keys) if i >= len(keys) - 8 or (k[4:6] in ('03', '06', '09', '12') and k[6] == 'a')]
    data = et._get(et.TICKERS_URL)['data']
    t['t'] = t['cusip'].map(cusip_map((_get(ftd[k]) for k in keep), data))
    return t, data


def main():
    t, data = load()
    periods = sorted(p for p in t['period'].unique() if pd.Timestamp(p).is_quarter_end)
    t = t[t['period'].isin(periods)]
    idx = hv.download(['^GSPC']).get('^GSPC')
    if idx is None or idx.empty:
        raise SystemExit('no ^GSPC prices from Yahoo: the excess returns need the index')
    tickers, rows = [x for x, _ in et.universe(data)], []
    for i in range(0, len(tickers), hv.CHUNK):
        for k, f in hv.download(tickers[i:i + hv.CHUNK]).items():
            rows += quarter_rows(k, f, idx, [pd.Timestamp(p) for p in periods])
        print(f'{min(i + hv.CHUNK, len(tickers))}/{len(tickers)} tickers', file=sys.stderr, flush=True)
    prices = pd.DataFrame(rows)
    b = purchases(t, prices)
    ciks = {c for v in NAMED.values() for c in v}
    mine = t[t['cik'].isin(ciks)]
    size = t.groupby(['cik', 'period']).agg(n=('cusip', 'nunique'), v=('value', 'sum'))
    focus = size[size['n'].between(*FOCUS_N) & (size['v'] >= FOCUS_USD)]
    priced = set(prices['t'])
    cov = {'quarters': len(periods), 'first': str(pd.Timestamp(periods[0]).date()),
           'last': str(pd.Timestamp(periods[-1]).date()),
           'named': sum(any(c in set(mine['cik']) for c in v) for v in NAMED.values()),
           'focused': float(focus.groupby(level='period').size().mean()),
           'mapped': float(mine.loc[mine['t'].isin(priced), 'value'].sum() / mine['value'].sum())}
    result = summarize(b, prices, cov)
    meta = {'asof': str(idx.index[-1].date())}
    result['meta'] = meta
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(result, indent=1, allow_nan=False, default=float) + '\n', encoding='utf-8')
    text = report(result, meta)
    OUT_MD.write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
