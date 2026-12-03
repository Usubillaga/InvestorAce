"""Research-only, matched-universe SEC earnings-yield comparison. No orders."""
import argparse
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import math
from pathlib import Path
from statistics import mean
from zoneinfo import ZoneInfo
from urllib.request import Request, urlopen

SECTORS = {'semiconductor': ('MU','AMAT'), 'auto': ('F','GM'), 'industrial': ('CAT','DE')}
CIKS = dict(MU=723125, AMAT=6951, F=37996, GM=1467858, CAT=18230, DE=315189, TSLA=1318605)
AUTO_SENSITIVITY = {'auto_oem_sensitivity': ('GM','TSLA')}
# Verified issuer-announced split-effective days for the supplemental pair.
SPLITS = {'TSLA': {date(2020,8,31):5.0, date(2022,8,25):3.0}}
REV = ('RevenueFromContractWithCustomerExcludingAssessedTax', 'SalesRevenueNet', 'Revenues')
NY = ZoneInfo('America/New_York')

def cik_for(ticker):
    return CIKS[ticker]

def positive(x):
    return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x) and x>0

def dated(raw):
    try:
        return date.fromisoformat(raw)
    except (ValueError,TypeError):
        return None

def annuals(packet):
    """Match duration facts by period, accession and filing date, never by fy."""
    facts=packet.get('facts',{})
    gaap=facts.get('us-gaap',{})
    parsed={}
    for tag in (*REV,'OperatingIncomeLoss'):
        values={}
        for f in gaap.get(tag,{}).get('units',{}).get('USD',[]):
            start,end,filed=(dated(f.get(k)) for k in ('start','end','filed'))
            accn=f.get('accn')
            if f.get('form') not in {'10-K','10-K/A'} or not all((start,end,filed,accn)) or end>=filed:
                continue
            if not 350<=(end-start).days<=379 or (filed-end).days>1096:
                continue
            v=f.get('val')
            if isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v):
                values.setdefault((start,end,filed,accn),set()).add(v)
        parsed[tag]=values
    shares={}
    for f in facts.get('dei',{}).get('EntityCommonStockSharesOutstanding',{}).get('units',{}).get('shares',[]):
        e,fil=dated(f.get('end')),dated(f.get('filed'))
        val,accn=f.get('val'),f.get('accn')
        if e and fil and 0<=(fil-e).days<=90 and accn and positive(val) and f.get('form') in {'10-K','10-K/A'}:
            shares.setdefault((fil,accn),{}).setdefault(e,set()).add(val)
    rows=[]
    for key, op in parsed['OperatingIncomeLoss'].items():
        if len(op)!=1:
            continue
        start,end,filed,accn=key
        best_tag=next((tag for tag in REV if key in parsed[tag]),None)
        if not best_tag or len(parsed[best_tag][key])!=1:
            continue
        revenue=next(iter(parsed[best_tag][key]))
        if not positive(revenue):
            continue
        vint=shares.get((filed,accn),{})
        cover=vint[max(vint)] if vint else set()
        rows.append(dict(start=start,end=end,filed=filed,accn=accn,revenue=revenue,revenue_tag=best_tag,
                         operating=next(iter(op)),shares=next(iter(cover)) if len(cover)==1 else None,
                         shares_date=max(vint) if vint else None))
    return rows

def snapshot(rows, cutoff, years=10, *, include_current=False):
    # Exclude same-day filings (date only; filing could have arrived after close).
    by_year={}
    for r in rows:
        if r['filed']<cutoff:
            by_year.setdefault(r['end'].year,[]).append(r)
    required=years+int(not include_current)
    recent=sorted(by_year)[-required:]
    if len(recent)!=required or any(b-a!=1 for a,b in zip(recent,recent[1:])):
        return None
    known=[]
    for year in recent:
        vintages=by_year[year]
        # Some XBRL comparative periods round fiscal dates to month-end.
        # Nearby annual periods may be comparable; ambiguous longer shifts are not.
        if any((max(r[k] for r in vintages)-min(r[k] for r in vintages)).days>7
               for k in ('start','end')):
            return None
        known.append(max(vintages,key=lambda r:(r['filed'],r['accn'])))
    if (cutoff-known[-1]['end']).days>550:
        return None
    if any(not 330<=(b['end']-a['end']).days<=400 for a,b in zip(known,known[1:])):
        return None
    present=known[-1]
    shares=[r for r in by_year[recent[-1]] if positive(r['shares'])]
    if not shares:
        return None
    cover=max(shares,key=lambda r:(r['filed'],r['accn']))
    current=dict(present,shares=cover['shares'],shares_accession=cover['accn'],
                 shares_filed=cover['filed'],shares_date=cover.get('shares_date'))
    margins=[r['operating']/r['revenue'] for r in known]
    baseline=margins if include_current else margins[:-1]
    norm_margin=mean(baseline)
    return dict(current=current, years=len(baseline), margin=margins[-1], normalized_margin=norm_margin,
                normalized_operating=norm_margin*current['revenue'],annuals=known)

def split_factor(ticker,start,end=None):
    """Multiply splits strictly after start and at or before end (if supplied)."""
    return math.prod(ratio for dt,ratio in SPLITS.get(ticker,{}).items() if dt>start and (end is None or dt<=end))


def quotes(packet, ticker):
    result=packet['chart']['result'][0]
    meta=result['meta']
    if (meta.get('symbol'),meta.get('currency'),meta.get('exchangeTimezoneName'))!=(ticker,'USD','America/New_York'):
        raise ValueError(f'{ticker}: unexpected symbol, quote currency or timezone')
    # Reverse the vendor's split back-adjustment for valuation only.
    # Require the known issuer-confirmed corporate action set exactly.
    splits={datetime.fromtimestamp(f['date'],timezone.utc).astimezone(NY).date():
            f['numerator']/f['denominator']
            for f in result.get('events',{}).get('splits',{}).values()}
    if splits!=SPLITS.get(ticker,{}):
        raise ValueError(f'{ticker}: unverified or missing split schedule')
    series=result['indicators']
    raw=series['quote'][0]['close']
    adjusted=series['adjclose'][0]['adjclose']
    stamps=result['timestamp']
    if not len(raw)==len(adjusted)==len(stamps):
        raise ValueError(f'{ticker}: unequal price arrays')
    days=[datetime.fromtimestamp(ts,timezone.utc).astimezone(NY).date() for ts in stamps]
    if days!=sorted(set(days)):
        raise ValueError(f'{ticker}: repeated or unordered quote date')
    return {d:(u*split_factor(ticker,d),a) for d,u,a in zip(days,raw,adjusted) if positive(u) and positive(a)}

def price_window(p, signal_day):
    prev=max((d for d in p if d<=signal_day),default=None)
    entry=min((d for d in p if d>signal_day),default=None)
    exit_target=date(signal_day.year+1,signal_day.month,signal_day.day)
    exit_day=min((d for d in p if d>exit_target),default=None)
    if not all((prev,entry,exit_day)) or any(n>7 for n in
        ((signal_day-prev).days,(entry-signal_day).days,(exit_day-exit_target).days)):
        return None
    return prev,entry,exit_day

def comparison(fundamentals, prices, first=2015, last=2025, years=10, *, sectors=SECTORS, include_current=False):
    records,missing=[],[]
    for year in range(first,last+1):
        signal=date(year,6,30)
        for sector,tickers in sectors.items():
            pair=[]
            for ticker in tickers:
                snapshot_data=snapshot(fundamentals[ticker],signal,years,include_current=include_current)
                price_data=price_window(prices[ticker],signal)
                if snapshot_data is None or price_data is None:
                    missing.append(dict(ticker=ticker,year=year,
                                        reason='ANNUALS_OR_SHARES' if snapshot_data is None else 'PRICE_OR_RETURN'))
                    continue
                prev,entry,exit_day=price_data
                financial=snapshot_data['current']
                valuation_close=prices[ticker][prev][0]
                share_factor=split_factor(ticker,financial['shares_date'] or financial['filed'],prev)
                cap=financial['shares']*share_factor*valuation_close
                pair.append(dict(ticker=ticker, valuation_date=prev, valuation_close=valuation_close,
                                 entry_date=entry,exit_date=exit_day,market_cap=cap,
                                 raw_yield=financial['operating']/cap,
                                 normalized_yield=snapshot_data['normalized_operating']/cap,
                                 margin=snapshot_data['margin'],normalized_margin=snapshot_data['normalized_margin'],
                                 total_return=prices[ticker][exit_day][1]/prices[ticker][entry][1]-1,
                                 evidence=snapshot_data['annuals'], latest_cover_accession=financial['shares_accession'],
                                 latest_cover_date=financial['shares_date'], shares=financial['shares'],
                                 cover_split_factor=share_factor))
            if len(pair)!=len(tickers) or len({(p['valuation_date'],p['entry_date'],p['exit_date']) for p in pair})!=1:
                if len(pair)==len(tickers):
                    missing.append(dict(ticker='+'.join(tickers),year=year,reason='VENUE_DATE_MISMATCH'))
                continue
            raw=max(pair,key=lambda q:(q['raw_yield'],q['ticker']))
            norm=max(pair,key=lambda q:(q['normalized_yield'],q['ticker']))
            records.append(dict(sector=sector,year=year,raw_pick=raw['ticker'],normalized_pick=norm['ticker'],
                                raw_return=raw['total_return'],normalized_return=norm['total_return'],
                                pair_benchmark=mean(p['total_return'] for p in pair),candidates=pair))
    return records,missing

def summarize(rows,sectors=SECTORS):
    changed=[r for r in rows if r['raw_pick']!=r['normalized_pick']]
    def avg(field,group):
        return mean(r[field] for r in group) if group else None
    def summary(group):
        if not group:
            return dict(n=0)
        raw,normalized,bm=(avg(k,group) for k in ('raw_return','normalized_return','pair_benchmark'))
        return dict(n=len(group),raw_mean=raw,normalized_mean=normalized,difference=normalized-raw,benchmark_mean=bm)
    # Year clusters prevent three same-date picks being treated as independent.
    cohorts=[dict(year=y,**summary([r for r in rows if r['year']==y])) for y in sorted({r['year'] for r in rows})]
    return dict(all=summary(rows),different_picks=summary(changed),cohorts=cohorts,
                excluding_latest=summary([r for r in rows if r['year']<2025]),
                recent_2022_on=summary([r for r in rows if r['year']>=2022]),
                sectors={k:summary([r for r in rows if r['sector']==k]) for k in sectors})

def fetch(url,agent):
    request=Request(url,headers={'User-Agent':agent,'Accept-Encoding':'identity'})
    with urlopen(request,timeout=35) as res:
        data=res.read(16_000_001)
    if len(data)>16_000_000:
        raise ValueError('response exceeds 16 MB')
    return data

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--download',action='store_true',help='populate absent cache files, never refresh existing ones')
    parser.add_argument('--sec-user-agent',help='SEC Fair Access user agent with your organization/contact')
    args=parser.parse_args()
    if args.download and not args.sec_user_agent:
        parser.error('--download requires --sec-user-agent')
    if args.download:
        args.cache.mkdir(parents=True,exist_ok=True)
    fa,px,hashes={},{},{}
    for tkr,cik in CIKS.items():
        targets=[
            ('sec',f'https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json',args.sec_user_agent),
            ('quote',f'https://query1.finance.yahoo.com/v8/finance/chart/{tkr}?period1=1419292800&period2=1796083200&interval=1d&events=div%2Csplits','Mozilla/5.0')
        ]
        for typ,url,agent in targets:
            f=args.cache/f'{tkr}.{typ}.json'
            if args.download and not f.exists():
                f.write_bytes(fetch(url,agent))
            content=f.read_bytes()
            hashes[f.name]=hashlib.sha256(content).hexdigest()
            obj=json.loads(content)
            if typ=='sec':
                if obj.get('cik')!=cik:
                    raise ValueError(f'{tkr}: SEC CIK mismatch')
                fa[tkr]=annuals(obj)
            else:
                px[tkr]=quotes(obj,tkr)
    strategies={}
    for name,years,include_current in (('10',10,False),('6',6,False),('inclusive_10',10,True)):
        rows,missing=comparison(fa,px,years=years,include_current=include_current)
        strategies[name]={'summary':summarize(rows),'missing':missing,'results':rows}
    supplemental,missing=comparison(fa,px,years=10,sectors=AUTO_SENSITIVITY)
    strategies['auto_oem_sensitivity_10']={'summary':summarize(supplemental,AUTO_SENSITIVITY),
                                          'missing':missing,'results':supplemental}
    args.out.write_text(json.dumps({'schema':'cycle-research-v1','sha256':hashes,'windows':strategies},
                                   indent=2,default=str,allow_nan=False)+'\n')

if __name__=='__main__':
    main()
