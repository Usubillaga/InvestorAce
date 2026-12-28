"""InvestorAce™ study: does a 10-K whose text changed a lot warn of trouble? (owner, 28 Dec 2026: "Ambas").

Why: Cohen, Malloy and Nguyen ("Lazy Prices", Journal of Finance 2020) find that companies which rewrite their annual
report lag afterwards, with no reaction on the filing day. The text is data none of the earlier studies used.

Rules, fixed before the run:
  sample    10-Ks filed 2006-now by companies that were S&P 500 members on the filing day (point-in-time lists), with
            the previous 10-K filed 300-430 days earlier
  text      main document of the filing; tags, the hidden XBRL header, numbers and one-letter words removed
  similar   cosine of the word counts of the two reports (decides). Jaccard overlap of the vocabularies and the cosine
            of the risk-factor section (Item 1A) are reported beside it and decide nothing
  changer   the lowest 20% of similarity among the members' 10-Ks filed in the previous four calendar quarters
            (at least 100 of them); rest = everyone else
  entry     the first open after the filing day
  crash     the worst close of the next 126 sessions is at least 20% below the entry
  gap       changers minus rest, inside the same filing year and the same tercile of prior 60-session volatility,
            averaged per year; so a good year or plain high volatility is not counted as information
  t         mean of the yearly gaps over its standard error (one number per year)
Passes, each on its own:
  risk      crash gap above zero with t >= 2.5, positive in 2006-2015 and in 2016-now
  lag       excess-return gap vs the S&P 500 below zero with t <= -2.5 at 126 AND 252 sessions, negative in both halves
  both need at least 100 changers in each half.
Risk is the main question (only risk measures have passed so far); lag is the paper's claim.
Limits: companies that no longer trade are missing, so crashes are undercounted; reports that move their discussion to
an exhibit are compared on the main document only; no costs. Research only: no rule in InvestorAce reads this.
"""
import gzip
import html
import json
import os
import random
import re
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd

import crash_turn_study as ct
import edge_trio_study as et
import hammer_volume_study as hv
import pead_insider_members_study as pm

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / 'backtests' / 'filing_change.json'
OUT_MD = ROOT / 'backtests' / 'filing_change.md'
CACHE = ROOT / '.cache' / 'filing_change.json'
DOC = 'https://www.sec.gov/Archives/edgar/data/{}/{}/{}'
START, SPLIT = pd.Timestamp('2006-01-01'), pd.Timestamp('2016-01-01')
SHARE, MIN_REF, MIN_HALF, T_PASS = 0.20, 100, 100, 2.5
CRASH, VOL_DAYS, HOLD = -0.20, 60, 126
MIN_WORDS = 2000                       # a shorter main document is a wrapper around exhibits
WORKERS = 6
BUDGET = 80 * 60                       # seconds for the SEC downloads; companies come in random order
MEASURES = {'cos': 'Whole report, cosine (decides)', 'jac': 'Whole report, vocabulary overlap',
            'risk': 'Risk factors only, cosine'}
OUTCOMES = {'crash': 'Crash (-20% within 126 sessions)', 'd126': 'Excess return, 126 sessions',
            'd252': 'Excess return, 252 sessions'}
HIDDEN = re.compile(r'<ix:header\b.*?</ix:header>|<(script|style)\b.*?</\1>|<!--.*?-->', re.S | re.I)
ITEM_1A = re.compile(r'\bitem\s*1a\b.{0,20}?risk\s+factors', re.I)
AFTER_1A = re.compile(r'\bitem\s*(?:1b\b|1c\b|2\b.{0,20}?propert)', re.I)


# ---------- text ----------

def plain(raw):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', HIDDEN.sub(' ', raw))))


def words(text):
    return Counter(re.findall(r'[a-z]{2,}', text.lower()))


def risk_section(text):
    """The longest stretch from an 'Item 1A Risk Factors' heading to the next item (the table of contents is short)."""
    best = ''
    for m in ITEM_1A.finditer(text):
        end = AFTER_1A.search(text, m.end())
        part = text[m.end():end.start()] if end else ''
        if len(part) > len(best):
            best = part
    return best


def cosine(a, b):
    if not a or not b:
        return None
    dot = sum(n * b[w] for w, n in a.items() if w in b)
    return dot / (sum(n * n for n in a.values()) * sum(n * n for n in b.values())) ** 0.5


def jaccard(a, b):
    return len(a.keys() & b.keys()) / len(a.keys() | b.keys()) if a and b else None


def features(raw):
    text = plain(raw)
    whole, risk = words(text), words(risk_section(text))
    if sum(whole.values()) < MIN_WORDS:
        return None
    return whole, risk if sum(risk.values()) >= 300 else None


# ---------- SEC ----------

def annual_reports(block):
    """[(filed, accession, document)] of the 10-Ks in one submissions block."""
    return [(d, a, doc) for form, d, a, doc in zip(block.get('form', []), block.get('filingDate', []),
                                                  block.get('accessionNumber', []), block.get('primaryDocument', []))
            if form == '10-K' and doc]


def previous(rows, i):
    day = pd.Timestamp(rows[i][0])
    near = [(abs((day - pd.Timestamp(r[0])).days - 365), k) for k, r in enumerate(rows[:i])
            if 300 <= (day - pd.Timestamp(r[0])).days <= 430]
    return min(near)[1] if near else None


def get_text(url):
    import urllib.request
    req = urllib.request.Request(url, headers={'User-Agent': et.AGENT, 'Accept-Encoding': 'gzip'})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
        if r.headers.get('Content-Encoding') == 'gzip':
            data = gzip.decompress(data)
    return data.decode('utf-8', 'replace')


def company(cik, get=get_text, gap=WORKERS / et.SEC_RATE):
    """[(filed, cos, jac, risk)] for one company; its requests are at least `gap` seconds apart."""
    last = [0.0]

    def call(url):
        for attempt in range(3):
            wait = gap - (time.monotonic() - last[0])
            if wait > 0:
                time.sleep(wait)
            last[0] = time.monotonic()
            try:
                return get(url)
            except Exception:                              # noqa: BLE001 - retried, then this filing is left out
                if attempt == 2:
                    raise
                time.sleep(3 * gap * (attempt + 1))

    sub = json.loads(call(et.SUBMISSIONS.format(f'CIK{cik:010d}.json')))
    filings = sub.get('filings', {})
    rows = annual_reports(filings.get('recent', {}))
    for extra in filings.get('files', []):
        if str(extra.get('filingTo', '9')) >= '2004-06':
            rows += annual_reports(json.loads(call(et.SUBMISSIONS.format(extra['name']))))
    rows = sorted(r for r in set(rows) if r[0] >= '2004-06')
    feats, out, failed = {}, [], 0
    for i, (day, _, _) in enumerate(rows):
        j = previous(rows, i)
        if j is None or pd.Timestamp(day) < START:
            continue
        for k in (j, i):
            if k not in feats:
                try:
                    feats[k] = features(call(DOC.format(cik, rows[k][1].replace('-', ''), rows[k][2])))
                except Exception:                          # noqa: BLE001 - one filing must not stop the company
                    feats[k], failed = None, failed + 1
        a, b = feats[j], feats[i]
        feats = {i: b}
        if a and b:
            out.append((day, cosine(a[0], b[0]), jaccard(a[0], b[0]), cosine(a[1], b[1])))
    return out, failed


def load(ciks, budget=BUDGET):
    """({cik: rows}, coverage). Random but repeatable order, so a stop at the time budget leaves a fair sample."""
    if CACHE.exists():
        c = json.loads(CACHE.read_text())
        return {int(k): v for k, v in c['rows'].items()}, c['coverage']
    ciks = sorted(ciks)
    random.Random(1).shuffle(ciks)
    out, failed, errors, t0 = {}, 0, 0, time.monotonic()
    with ProcessPoolExecutor(min(WORKERS, max(2, (os.cpu_count() or 2) + 2))) as pool:
        jobs = {pool.submit(company, c): c for c in ciks}
        try:
            for n, job in enumerate(as_completed(jobs, timeout=budget), 1):
                try:
                    rows, bad = job.result()
                    failed += bad
                    if rows:
                        out[jobs[job]] = rows
                except Exception as e:                     # noqa: BLE001
                    errors += 1
                    if errors >= 25 and not out:
                        raise SystemExit(f'SEC does not answer: {e!r}')
                if n % 50 == 0:
                    print(f'10-K texts: {n}/{len(ciks)} companies, {time.monotonic() - t0:.0f} s', file=sys.stderr,
                          flush=True)
        except TimeoutError:
            print('time budget reached: the rest of the companies are left out', file=sys.stderr, flush=True)
            pool.shutdown(wait=False, cancel_futures=True)
    cov = {'companies': len(out), 'asked': len(ciks), 'failed_companies': errors, 'failed_filings': failed}
    CACHE.parent.mkdir(exist_ok=True)
    CACHE.write_text(json.dumps({'rows': out, 'coverage': cov}))
    return out, cov


# ---------- prices ----------

def outcomes(f, idx, filed):
    """One dict per filing: crash and excess returns from the first open after the filing day."""
    f = ct.clean(f)
    if len(f) < 300:
        return []
    ix = idx.reindex(f.index)
    o, c = f['Open'].to_numpy(float), f['Close'].to_numpy(float)
    io, ic = ix['Open'].to_numpy(float), ix['Close'].to_numpy(float)
    vol = pd.Series(np.log(c)).diff().rolling(VOL_DAYS, min_periods=VOL_DAYS).std().to_numpy()
    out = []
    for day in filed:
        i = int(f.index.searchsorted(pd.Timestamp(day), 'right'))
        row = {'crash': np.nan, 'd126': np.nan, 'd252': np.nan, 'vol': np.nan}
        if 0 < i < len(c) and (f.index[i] - pd.Timestamp(day)).days <= 7 and o[i] > 0:
            row['vol'] = vol[i - 1]
            if i + HOLD <= len(c):
                row['crash'] = float(c[i:i + HOLD].min() / o[i] - 1 <= CRASH)
            for h in (126, 252):
                if i + h <= len(c):
                    row[f'd{h}'] = c[i + h - 1] / o[i] - ic[i + h - 1] / io[i]
        out.append(row)
    return out


# ---------- judgement ----------

def changers(d, col):
    """True for the lowest SHARE of similarity against the 10-Ks of the previous four calendar quarters."""
    q = d['date'].dt.to_period('Q').map(lambda p: p.ordinal)
    out = pd.Series(np.nan, index=d.index)
    for k in sorted(q.unique()):
        ref = d.loc[(q >= k - 4) & (q < k), col].dropna()
        if len(ref) >= MIN_REF:
            now = d.loc[q == k, col].dropna()
            out.loc[now.index] = (now <= ref.quantile(SHARE)).astype(float)
    return out


def gaps(d, name):
    """Yearly gap (changers minus rest) inside volatility terciles, weighted by the changers in each tercile."""
    x = d.dropna(subset=['chg', name, 'vol']).copy()
    x['year'] = x['date'].dt.year
    x['cell'] = x.groupby('year')['vol'].transform(lambda s: np.ceil(s.rank(pct=True) * 3))
    rest = x[x['chg'] == 0].groupby(['year', 'cell'])[name].mean()
    ch = x[x['chg'] == 1]
    key = pd.MultiIndex.from_frame(ch[['year', 'cell']])
    diff = pd.Series(ch[name].to_numpy() - rest.reindex(key).to_numpy(), index=ch['year'])
    return diff.dropna().groupby(level=0).mean(), x


def judge(d, name):
    g, x = gaps(d, name)
    ch = x[x['chg'] == 1]
    early = g[g.index < SPLIT.year]
    late = g[g.index >= SPLIT.year]
    n = [int((ch['year'] < SPLIT.year).sum()), int((ch['year'] >= SPLIT.year).sum())]
    r = {'changers': int(len(ch)), 'rest': int((x['chg'] == 0).sum()), 'n_halves': n, 'years': int(len(g)),
         'changer_mean': float(ch[name].mean()) if len(ch) else None,
         'rest_mean': float(x.loc[x['chg'] == 0, name].mean()) if (x['chg'] == 0).any() else None,
         'gap': float(g.mean()) if len(g) else None, 'early': float(early.mean()) if len(early) else None,
         'late': float(late.mean()) if len(late) else None, 'by_year': {int(k): float(v) for k, v in g.items()}}
    se = g.std(ddof=1) / len(g) ** 0.5 if len(g) >= 5 else 0
    r['t'] = float(g.mean() / se) if se > 0 else None
    sign = 1 if name == 'crash' else -1
    r['enough'] = min(n) >= MIN_HALF
    r['passes'] = bool(r['enough'] and r['t'] is not None and sign * r['t'] >= T_PASS
                       and sign * r['early'] > 0 and sign * r['late'] > 0)
    return r


def summarize(d, coverage):
    out = {'coverage': coverage, 'tables': {}}
    for m in MEASURES:
        x = d.assign(chg=changers(d, m))
        out['tables'][m] = {n: judge(x, n) for n in OUTCOMES}
    t = out['tables']['cos']

    def word(names):
        return ('passes' if all(t[n]['passes'] for n in names) else
                'does not pass' if all(t[n]['enough'] for n in names) else 'too few filings')
    out['verdict'] = {'risk': word(['crash']), 'lag': word(['d126', 'd252'])}
    return out


def _p(x):
    return '—' if x is None else f'{x * 100:+.1f}%'


def _pp(x):
    return '—' if x is None else f'{x * 100:+.1f} pp'


def report(r, meta):
    c, v = r['coverage'], r['verdict']
    L = [f'# InvestorAce™ — rewritten annual reports as a warning (10-K text, SEC) ({meta["asof"]})', '',
         f'{meta["events"]:,} 10-Ks of {c["priced"]:,} companies that were S&P 500 members on the filing day, compared '
         f'with the report of the year before ({c["companies"]:,} of {c["asked"]:,} companies read, '
         f'{c["failed_filings"]:,} documents failed). Changer = the 20% least similar of the previous four quarters. '
         'Entry at the first open after the filing. Gap = changers minus the rest, inside the same year and '
         'volatility tercile. Companies that no longer trade are missing. Rules fixed before the run; research only.',
         '', f'**Verdict — crash warning: {v["risk"]}; lower returns: {v["lag"]}.**', '']
    for m, title in MEASURES.items():
        L += [f'## {title}', '',
              '| Outcome | Changers | Rest | Changers: average | Rest: average | Gap | 2006–15 | 2016– | Years | t | '
              'Passes |', '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|']
        for n, label in OUTCOMES.items():
            x = r['tables'][m][n]
            ok = 'yes' if x['passes'] else 'no' if x['enough'] else 'too few'
            L.append(f'| {label} | {x["changers"]:,} | {x["rest"]:,} | {_p(x["changer_mean"])} | {_p(x["rest_mean"])} | '
                     f'{_pp(x["gap"])} | {_pp(x["early"])} | {_pp(x["late"])} | {x["years"]} | '
                     f'{"—" if x["t"] is None else format(x["t"], ".1f")} | {ok if m == "cos" else f"({ok})"} |')
        L.append('')
    return '\n'.join(L).rstrip() + '\n'


def main():
    import panic_backtest as pb
    dates, flags = pm.membership([(d, {pb.yahoo(t) for t in m}) for d, m in pb.fetch_members()])
    since = max(0, dates.searchsorted(START, 'right') - 1)
    members = {t for t, x in flags.items() if x[since:].any()}
    pairs = [(t, c) for t, c in et.universe(et._get(et.TICKERS_URL)['data']) if t in members]
    rows, cov = load([c for _, c in pairs])
    cik_of = {t: c for t, c in pairs if c in rows}
    idx = hv.download(['^GSPC']).get('^GSPC')
    if idx is None or idx.empty:
        raise SystemExit('no ^GSPC prices from Yahoo: the excess returns need the index')
    tickers, parts = sorted(cik_of), []
    for i in range(0, len(tickers), hv.CHUNK):
        for t, f in hv.download(tickers[i:i + hv.CHUNK]).items():
            r = pd.DataFrame(rows[cik_of[t]], columns=['date', 'cos', 'jac', 'risk'])
            r['date'] = pd.to_datetime(r['date'])
            r = r[pm.is_member(pd.DatetimeIndex(r['date']), dates, flags[t])].reset_index(drop=True)
            got = outcomes(f, idx, r['date']) if len(r) else []
            if got:
                parts.append(pd.concat([r, pd.DataFrame(got)], axis=1).assign(t=t))
    d = pd.concat(parts, ignore_index=True)
    for m in MEASURES:
        d[m] = pd.to_numeric(d[m])
    result = summarize(d, {**cov, 'members': len(members), 'priced': len(parts)})
    meta = {'asof': str(idx.index[-1].date()), 'events': int(len(d))}
    result['meta'] = meta
    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(result, indent=1, allow_nan=False, default=float) + '\n', encoding='utf-8')
    text = report(result, meta)
    OUT_MD.write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
