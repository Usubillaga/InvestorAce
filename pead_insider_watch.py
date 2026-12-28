"""InvestorAce™ weekly scanner: insider purchase + PEAD above the 36-month SMA, with the Weinstein stage (owner's
decision, 28 Dec 2026: "make a bot that looks for that weekly", stages 1 and 2 considered).

Not a proven signal (nicht getestet / manuelle Entscheidung: the idea was tested and did not pass). In
pead_insider_members_study.py, on S&P 500 members, it had 210 events since 2006 and an edge of +0.1 pp at 60 and 0.0 pp
at 126 sessions over ordinary days of the same month (t -0.1 / -0.9). Paper only: never an order, no InvestorAce rule
reads this.

Every Saturday, for NYSE and Nasdaq companies with an earnings 8-K in the window (first run: 92 days, then 21):
  PEAD      reaction >= +5% vs the S&P 500 with >= 2x volume (pead_hold_study.py); close >= $5, $1M a day traded
  trend     last completed month above a 36-month SMA that is higher than 3 months earlier
  insiders  an officer's or director's open-market purchase of $25,000+ filed in the 90 days up to the reaction
  stage     weekly Weinstein stage on the reaction day; stages 1 and 2 are listed, 3 and 4 only recorded
Paper entry: the first open after the report that shows the signal (a weekly reader cannot buy earlier). Signals the
first run finds in the past are marked "seed", entered at the open after the reaction and never judged.
Fixed now, judged on stage 1-2 entries of S&P 500 members found by later runs, once 30 have 126 sessions: mean excess
> 0 with t >= 2.0 across entry-week means. All other stocks are reported beside it. At about 10 member signals a year
in the study, that takes several years.
"""
import json
import math
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

import crash_turn_study as ct
import edge_trio_study as et
import floor_combo_study as fc
import insider_paper_watch as ipw
import insider_study as ins
import pead_hold_study as ph
import pead_paper_watch as pw

ROOT = Path(__file__).resolve().parent
DIR = ROOT / 'pead-insider'
FILING = 'https://www.sec.gov/Archives/edgar/data/{}/{}/{}.txt'
FIRST_DAYS, NEXT_DAYS = 92, 21
HISTORY_DAYS = 1600                # 39 completed months for the 36-month SMA and its slope
HORIZONS = (20, 60, 126, 252)
JUDGE, MIN_MATURE, T_PASS = 126, 30, 2.0
STAGES = (1, 2)


def tries(fn, *args, n=3, sleep=time.sleep):
    for k in range(n):
        try:
            return fn(*args)
        except Exception:                                  # noqa: BLE001 - network: tried again, then raised
            if k == n - 1:
                raise
            sleep(2 * (k + 1))


def candidates(f, idx, e_days, since):
    """[details] of every PEAD reaction on or after `since` in the monthly uptrend."""
    f = ct.clean(f)
    if len(f) < 300:
        return []
    c, v = f['Close'].to_numpy(float), f['Volume'].to_numpy(float)
    ic = idx['Close'].reindex(f.index).to_numpy(float)
    dollar = pd.Series(c * v).rolling(20, min_periods=20).mean().to_numpy()
    trend = fc.monthly_trend(f)
    months = f['Close'].groupby(f.index.to_period('M')).last()
    out = []
    for R, react, _ in ph.reactions(c, v, ic, et.session_index(f.index, e_days)):
        if f.index[R] < pd.Timestamp(since) or c[R] < et.MIN_PRICE or not dollar[R] >= et.MIN_DOLLAR_VOL \
                or trend[R] != 'up':
            continue
        done = months[months.index < f.index[R].to_period('M')]
        ws = ipw.weekly_stage(f['Close'].iloc[:R + 1])
        out.append({'reaction_day': str(f.index[R].date()), 'react': react, 'close_r': float(c[R]),
                    'stage': ws[0] if ws else None,
                    'over_sma36': float(done.iloc[-1] / done.iloc[-fc.SMA_M:].mean() - 1)})
    return out


def purchases(sub, cik, day, text):
    """[(filed, owner, value)] of $25k+ officer/director purchases filed in the 90 days up to `day`."""
    rec = sub.get('filings', {}).get('recent', {})
    lo = (pd.Timestamp(day) - pd.Timedelta(days=fc.INSIDER_DAYS - 1)).date().isoformat()
    out = []
    for form, filed, acc in zip(rec.get('form', []), rec.get('filingDate', []), rec.get('accessionNumber', [])):
        if form != '4' or not lo <= filed <= day:
            continue
        issuer, buys = ipw.parse_form4(tries(text, FILING.format(cik, acc.replace('-', ''), acc)))
        time.sleep(1 / et.SEC_RATE)
        if issuer == cik:
            out += [(filed, o, float(v)) for o, v, _ in buys if v >= ins.MIN_VALUE]
    return out


def update(e, f, idx):
    f = ct.clean(f)
    ws = ipw.weekly_stage(f['Close'])
    if ws:
        e['stage_now'], e['stage_week'] = ws[0], ws[3]
    i = int(f.index.searchsorted(pd.Timestamp(e['found']), 'right'))      # first session after the report
    if i >= len(f):
        return e
    o, c = f['Open'].to_numpy(float), f['Close'].to_numpy(float)
    ix = idx.reindex(f.index)
    io, ic = ix['Open'].to_numpy(float), ix['Close'].to_numpy(float)

    def excess(j):
        return float((c[j] / o[i] - 1) - (ic[j] / io[i] - 1))
    e['entry_date'], e['entry_open'] = str(f.index[i].date()), float(o[i])
    e['latest'] = {'date': str(f.index[-1].date()), 'close': float(c[-1]), 'excess': excess(len(c) - 1)}
    e['outcomes'] = {str(h): excess(i + h - 1) for h in HORIZONS if i + h - 1 < len(c)}
    return e


def verdict(entries, member):
    rows = [e for e in entries if not e['seed'] and e['member'] == member and e['stage'] in STAGES
            and str(JUDGE) in e.get('outcomes', {})]
    res = {'matured': len(rows), 'needed': MIN_MATURE}
    if rows:
        x = pd.Series([e['outcomes'][str(JUDGE)] for e in rows], index=pd.DatetimeIndex([e['entry_date'] for e in rows]))
        res['mean'] = float(x.mean())
        w = x.groupby(x.index.to_period('W')).mean()
        if len(w) > 2 and w.std(ddof=1) > 0:
            res['t'] = float(w.mean() / (w.std(ddof=1) / math.sqrt(len(w))))
        if len(rows) >= MIN_MATURE:
            res['passes'] = bool(res['mean'] > 0 and res.get('t', 0) >= T_PASS)
    return res


def _p(x):
    return '' if x is None else f'{x * 100:+.1f}%'


def _table(entries):
    L = ['| Stock | S&P 500 | Reaction day | Reaction | Insider buys (90 d) | Stage then | Stage now | Month vs SMA 36 | '
         'Paper entry | Latest excess | 20 d | 60 d | 126 d | Note |',
         '|---|---|---|---:|---|---:|---:|---:|---|---:|---:|---:|---:|---|']
    for e in sorted(entries, key=lambda e: (e['reaction_day'], e['ticker']), reverse=True):
        out = e.get('outcomes', {})
        entry = f'{e["entry_date"]} {e["entry_open"]:.2f}' if 'entry_open' in e else 'next open'
        L.append(f'| {e["ticker"]} | {"yes" if e["member"] else ""} | {e["reaction_day"]} | {_p(e["react"])} | '
                 f'${e["value"] / 1e3:,.0f}k, {e["insiders"]} insider(s), last {e["last_buy"]} | {e["stage"] or ""} | '
                 f'{e.get("stage_now") or ""} | {_p(e["over_sma36"])} | {entry} | '
                 f'{_p((e.get("latest") or {}).get("excess"))} | {_p(out.get("20"))} | {_p(out.get("60"))} | '
                 f'{_p(out.get("126"))} | {"seed" if e["seed"] else ""} |')
    if not entries:
        L.append('| none |' + ' |' * 13)
    return L


def report(log):
    new = [e for e in log['entries'] if e['found_run'] == log['run'] and e['stage'] in STAGES]
    old = [e for e in log['entries'] if e['found_run'] != log['run'] and e['stage'] in STAGES]
    rest = [e for e in log['entries'] if e['stage'] not in STAGES]
    v, s = log['verdict'], log['stats']

    def line(x):
        return (f'{x["matured"]} of {x["needed"]} matured' + (f', mean {_p(x["mean"])}' if 'mean' in x else '')
                + (f', t {x["t"]:.1f}' if 't' in x else '')
                + (f' — **{"passes" if x["passes"] else "does not pass"}**' if 'passes' in x else ''))
    L = [f'# InvestorAce™ — weekly scanner: insiders + PEAD above the 36-month SMA ({log["run"]})', '',
         '**A list to research, not a buy list.** In the backtest on S&P 500 members this combination did not beat '
         'ordinary days (210 events since 2006, edge 0.0 pp at 126 sessions, t −0.9; '
         'backtests/pead_insider_members.md). Followed on paper by owner decision, 28 Dec 2026.', '',
         f'Prices to {log["prices_to"]}. Checked {s["companies"]:,} companies with earnings since {s["since"]}: '
         f'{s["pead"]} strong reactions in the monthly uptrend, {s["both"]} with an insider purchase'
         + (f'; {s["errors"]} could not be read' if s['errors'] else '') + '.', '',
         '## New this week, stage 1 or 2', '', *_table(new), '', '## Earlier signals, stage 1 or 2', '', *_table(old),
         '', '## Recorded only: stage 3 or 4 on the reaction day', '', *_table(rest), '',
         f'Paper verdict at 126 sessions (mean > 0, t ≥ {T_PASS}), S&P 500 members: {line(v["member"])}. Other stocks, '
         f'for information: {line(v["other"])}. Seed entries were found looking back and are never judged.', '',
         'Excess = return minus the S&P 500 from the paper entry. Stage: 40-week SMA, completed weeks. Sources: SEC EDGAR '
         '(8-K, Form 4), Yahoo prices.', '', 'InvestorAce™ · personal research, not investment advice · paper only.', '']
    return '\n'.join(L)


def run(today=None, get=et._get, text=pw._text, fetch_prices=pw.prices, members=None, folder=DIR):
    import panic_backtest as pb
    today = today or datetime.now(timezone.utc).date()
    path = Path(folder) / 'log.json'
    first = not path.exists()
    log = {'entries': []} if first else json.loads(path.read_text(encoding='utf-8'))
    since = today - timedelta(days=FIRST_DAYS if first else NEXT_DAYS)
    ticker_of = {c: t for t, c in et.universe(tries(get, et.TICKERS_URL)['data'])}
    rows = members if members is not None else pb.fetch_members()
    member = {pb.yahoo(t) for t in rows[-1][1]}
    filers = set()
    for k in range((today - since).days + 1):
        day = since + timedelta(days=k)
        if day.weekday() < 5:
            filers |= pw.eightk_ciks(day, text)
    if not filers:
        raise SystemExit('no 8-K filings read from the EDGAR daily indexes')
    subs, earn, errors = {}, {}, 0
    for cik in sorted(filers & set(ticker_of)):
        try:
            sub = tries(get, et.SUBMISSIONS.format(f'CIK{cik:010d}.json'))
        except Exception:                                  # noqa: BLE001 - counted in the report
            errors += 1
            continue
        time.sleep(1 / et.SEC_RATE)
        days = sorted({d for d in et.earnings_dates(sub.get('filings', {}).get('recent', {}))
                       if since.isoformat() <= d <= today.isoformat()})
        if days:
            earn[cik], subs[cik] = days, {'filings': {'recent': {k: sub['filings']['recent'].get(k, []) for k in (
                'form', 'filingDate', 'accessionNumber')}}}
    open_e = [e for e in log['entries'] if not all(str(h) in e.get('outcomes', {}) for h in HORIZONS)]
    need = {ticker_of[c] for c in earn} | {e['ticker'] for e in open_e}
    px = fetch_prices(need | {'^GSPC'}, str(today - timedelta(days=HISTORY_DAYS)))
    idx = px.get('^GSPC')
    if idx is None or idx.empty:
        idx = tries(fetch_prices, {'^GSPC'}, str(today - timedelta(days=HISTORY_DAYS))).get('^GSPC')
    if idx is None or idx.empty:
        raise SystemExit('no ^GSPC prices from Yahoo')
    known = {(e['ticker'], e['reaction_day']) for e in log['entries']}
    n_pead = n_both = 0
    for cik, days in earn.items():
        t = ticker_of[cik]
        if t not in px:
            continue
        for x in candidates(px[t], idx, days, since):
            n_pead += 1
            try:
                buys = purchases(subs[cik], cik, x['reaction_day'], text)
            except Exception:                              # noqa: BLE001 - counted; read again next week
                errors += 1
                continue
            if not buys:
                continue
            n_both += 1
            if (t, x['reaction_day']) in known:
                continue
            shares = {(d, v) for d, _, v in buys}          # a joint filing lists the same purchase once per owner
            log['entries'].append({'ticker': t, 'member': t in member, **x, 'value': sum(v for _, v in shares),
                                   'insiders': len({o for _, o, _ in buys}), 'last_buy': max(d for d, _, _ in buys),
                                   'seed': first, 'found_run': today.isoformat(),
                                   'found': x['reaction_day'] if first else today.isoformat()})
    for e in log['entries']:
        if e['ticker'] in px:
            update(e, px[e['ticker']], idx)
    log.update(run=today.isoformat(), prices_to=str(idx.index[-1].date()),
               stats={'since': since.isoformat(), 'companies': len(earn), 'pead': n_pead, 'both': n_both,
                      'errors': errors},
               verdict={'member': verdict(log['entries'], True), 'other': verdict(log['entries'], False)})
    Path(folder).mkdir(exist_ok=True)
    path.write_text(json.dumps(log, indent=1, sort_keys=True, allow_nan=False) + '\n', encoding='utf-8')
    (Path(folder) / 'README.md').write_text(report(log), encoding='utf-8')
    return log


def main():
    print(report(run(date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else None)))


if __name__ == '__main__':
    main()
