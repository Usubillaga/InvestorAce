"""Daily macro watch: public output intentionally contains no source levels or deltas."""
import argparse
import csv
import io
import json
import os
import tempfile
from bisect import bisect_right
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

SCHEMA = 'macro-pressure-v1'
START_AFTER = date(2026, 12, 17)
DAY = timedelta(days=1)
BASIS_POINTS = Decimal(100)
BERLIN = ZoneInfo('Europe/Berlin')
ECB = 'https://data-api.ecb.europa.eu/service/data/EXR/D.USD.EUR.SP00.A'
FRED = 'https://fred.stlouisfed.org'
STATES = ('monitoring', 'pressure', 'relief')


def session(d):
    # TARGET and typical Federal Reserve/H.15 closures. Unexpected absences are
    # handled as missing input, never filled. The latest complete row is decisive.
    if d.weekday() >= 5 or (d.month, d.day) in {(1,1),(5,1),(12,25),(12,26)}:
        return False
    # Gregorian Easter (Meeus/Jones/Butcher).
    a = d.year % 19
    b,c = divmod(d.year,100)
    e,f = divmod(b,4)
    h = (19*a+b-e-(b-(b+8)//25+1)//3+15)%30
    i,k = divmod(c,4)
    l = (32+2*f+2*i-h-k)%7
    n = h+l-7*((a+11*h+22*l)//451)+114
    easter = date(d.year,n//31,n%31+1)
    if d in (easter-DAY*2,easter+DAY):
        return False
    monday_number = (d.day-1)//7+1
    if d.weekday() == 0 and ((d.month in (1,2) and monday_number==3)
                            or (d.month, monday_number) in {(9,1),(10,2)}
                            or (d.month==5 and (d+7*DAY).month==6)):
        return False
    if d.month == 11 and d.weekday()==3 and monday_number==4:
        return False
    # DFII10 is H.15 Board of Governors data, not a Reserve Bank service.
    # https://www.federalreserve.gov/aboutthefed/k8.htm
    fixed = {(1,1),(6,19),(7,4),(11,11),(12,25)}
    previous, following = d-DAY, d+DAY
    return ((d.month,d.day) not in fixed
            and not (d.weekday()==0 and (previous.month,previous.day) in fixed)
            and not (d.weekday()==4 and (following.month,following.day) in fixed))


def next_sessions(d, count):
    dates = []
    while len(dates) < count:
        d += DAY
        if session(d):
            dates.append(d)
    return dates


def read_csv(body, dates, value, *, key=None):
    reader = csv.DictReader(io.StringIO(body.removeprefix('\ufeff')))
    headers = set(reader.fieldnames or [])
    field = next((name for name in dates if name in headers), None)
    if not field or value not in headers or (key and not {'KEY','OBS_STATUS'} <= headers):
        raise ValueError('unexpected source schema')
    out = {}
    seen = set()
    for row in reader:
        if key and (row['KEY'] != key or row['OBS_STATUS'] != 'A'):
            raise ValueError('unexpected ECB series or observation status')
        d = date.fromisoformat(row[field])
        if d in seen:
            raise ValueError('duplicate observations')
        seen.add(d)
        raw = row[value].strip()
        if raw in ('', '.'):
            continue
        x = Decimal(raw)
        if not x.is_finite():
            raise ValueError('nonfinite observation')
        out[d] = x
    if not out:
        raise ValueError('no observations')
    return out


def restore(old):
    if old is None:
        return dict(schema=SCHEMA, status='unavailable', as_of=None,
                    valid_until=None, state=None, last_event=None)
    if not isinstance(old, dict) or set(old) != {
        'schema','status','as_of','valid_until','state','last_event'
    } or old['schema'] != SCHEMA or old['status'] not in ('ok','unavailable'):
        raise ValueError('invalid previous public state')
    mark, expiry, state, event = (old[k] for k in ('as_of','valid_until','state','last_event'))
    if mark is None:
        if any(x is not None for x in (expiry,state,event)) or old['status'] != 'unavailable':
            raise ValueError('invalid initial state')
    else:
        d = date.fromisoformat(mark)
        if d.isoformat() != mark or state not in STATES or expiry != expires(d):
            raise ValueError('invalid previous observation')
        if state == 'monitoring':
            if event is not None:
                raise ValueError('unexpected previous transition')
        elif (not isinstance(event,dict) or set(event) != {'kind','date'}
              or event['kind'] != state or not START_AFTER < date.fromisoformat(event['date']) <= d):
            raise ValueError('invalid previous transition')
    return old.copy()


def expires(d):
    deadline = datetime.combine(next_sessions(d,3)[-1], datetime.min.time(), BERLIN)
    return deadline.replace(hour=22,minute=30).astimezone(timezone.utc).isoformat()


def evaluate(fx, rates, credit, now, prior=None):
    result = restore(prior)
    now = now.astimezone(BERLIN)
    dates = sorted(d for d in rates.keys() & fx.keys() & credit.keys() if d <= now.date() and session(d))
    if len(dates) < 7 or now >= datetime.fromisoformat(expires(dates[-1])):
        return dict(result,status='unavailable')
    latest = dates[-1]
    mark = date.fromisoformat(result['as_of']) if result['as_of'] else None
    if mark and mark > latest:
        return dict(result,status='unavailable')
    first = max(6, bisect_right(dates,mark)) if mark else len(dates)-1

    def valid_window(index):
        # The two consecutive comparisons share one seven-session window.
        # A missing row invalidates only windows which touch the gap, never
        # bridges it, and does not reset the last confirmed state.
        window = dates[index-6:index+1]
        return (next_sessions(window[0],6) == window[1:]
                and all(Decimal('.1') <= fx[d] <= 10 and abs(rates[d]) <= 30
                        and 0 <= credit[d] <= 100 for d in window))

    if not valid_window(len(dates)-1):
        return dict(result,status='unavailable')

    def flags(index):
        a,b = dates[index-5],dates[index]
        # Compare as products rather than rounding FX changes at the boundary.
        rate_change = BASIS_POINTS*(rates[b]-rates[a])
        credit_change = BASIS_POINTS*(credit[b]-credit[a])
        return (100*fx[a] >= 101*fx[b] and rate_change >= 15 and credit_change >= 25,
                sum((fx[a] <= fx[b], rate_change <= 0, credit_change <= 0)) >= 2)

    state = result['state'] or 'monitoring'
    for i in range(first,len(dates)):
        if dates[i] <= START_AFTER or not valid_window(i):
            continue
        before, current = flags(i-1), flags(i)
        transition = ('pressure' if state != 'pressure' and before[0] and current[0]
                      else 'relief' if state == 'pressure' and before[1] and current[1] else None)
        if transition:
            state = transition
            result['last_event'] = dict(kind=state,date=dates[i].isoformat())
    return dict(result,status='ok',as_of=latest.isoformat(),valid_until=expires(latest),state=state)


class FredTable(HTMLParser):
    def __init__(self):
        super().__init__()
        self.row = None
        self.cell = None
        self.rows = []

    def handle_starttag(self, tag, _attrs):
        if tag == 'tr':
            self.row = []
        if tag in ('td','th') and self.row is not None:
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in ('td','th') and self.cell is not None:
            self.row.append(''.join(self.cell).strip())
            self.cell = None
        if tag == 'tr' and self.row is not None:
            if len(self.row) == 2:
                self.rows.append(tuple(self.row))
            self.row = None
            self.cell = None


def read_fred_table(body, label, start):
    rows = []
    if '<table' in body.lower():
        table = FredTable()
        table.feed(body)
        if ('Series ID',label) not in table.rows:
            raise ValueError('wrong FRED series')
        pairs = table.rows
    else:
        pairs = [line.split() for line in body.splitlines() if len(line.split())==2]
    for d,value in pairs:
        if len(d)==10 and d[4]=='-' and d >= start and d[0].isdigit():
            rows.append(f'{d},{value}')
    return read_csv('DATE,'+label+'\n'+'\n'.join(rows),('DATE',),label)


def download(url, limit=500000):
    req = Request(url, headers={'User-Agent':'InvestorAce macro research monitor/1.0'})
    with urlopen(req, timeout=15) as response:
        payload = response.read(limit+1)
    if len(payload) > limit:
        raise ValueError('oversized source')
    return payload.decode('utf-8-sig')


def fetch(label, now):
    start = (now.date()-timedelta(days=120)).isoformat()
    if label == 'ECB':
        body = download(f'{ECB}?format=csvdata&startPeriod={start}')
        return read_csv(body,('TIME_PERIOD',),'OBS_VALUE',key='EXR.D.USD.EUR.SP00.A')
    key = os.getenv('FRED_API_KEY')
    if key:
        try:
            query = urlencode(dict(series_id=label, api_key=key, file_type='json',
                                   observation_start=start, units='lin'))
            payload = json.loads(download('https://api.stlouisfed.org/fred/series/observations?'+query))
            rows = payload['observations']
            return read_csv('DATE,'+label+'\n'+'\n'.join(
                f"{r['date']},{r['value']}" for r in rows),('DATE',),label)
        except (OSError,ValueError,TypeError,KeyError,ArithmeticError):
            pass  # Never log an API URL carrying a credential.
    try:
        body = download(f'{FRED}/graph/fredgraph.csv?id={label}&cosd={start}')
        return read_csv(body,('observation_date','DATE'),label)
    except (OSError,ValueError,ArithmeticError):
        # Same official series, alternate FRED distribution page, not another vendor.
        body = download(f'{FRED}/data/{label}',limit=4000000)
        return read_fred_table(body,label,start)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--previous', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    prior = restore(json.loads(args.previous.read_text()) if args.previous else None)
    now = datetime.now(timezone.utc)
    series = []
    for label in ('ECB','DFII10','BAMLH0A0HYM2'):
        try:
            series.append(fetch(label,now))
        except (OSError,ValueError,ArithmeticError):
            print(f'{label}: data not confirmed')
            break
    fresh = evaluate(*series,now,prior) if len(series)==3 else dict(prior,status='unavailable')
    args.output.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.NamedTemporaryFile(mode='w', dir=args.output.parent, delete=False) as tmp:
        tmp.write(json.dumps(fresh,sort_keys=True,allow_nan=False)+'\n')
    os.replace(tmp.name,args.output)
    print(f"Macro watch: {fresh['status']} · common observation {fresh['as_of'] or 'none'}")


if __name__ == '__main__':
    main()
