#!/usr/bin/env python3
"""Congress trade tracker (owner's request, 24 Dec 2026): STOCK Act periodic transaction reports of the
House (Clerk) and the Senate (eFD), parsed from the official sources only.

Flag rule, fixed by the owner (not tested in advance / manual decision): two or more different members,
excluding managed-looking accounts, report the same side (buy or sell) of the same ticker with transaction
dates no more than 30 days apart. Flagged tickers that are not in the universe are proposed through the
add-ticker workflow. The tracker changes no score, label or trading rule.

Use: the reports may not be used for any commercial purpose (5 U.S.C. 13107); the owner confirmed on
24 Dec 2026 that InvestorAce is a personal, non-commercial project. The Senate agreement is accepted on
that basis.

    python congress_trades.py [--offline] [--today YYYY-MM-DD] [--out congress-trades]
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import html as htmllib
import io
import json
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from http.cookiejar import CookieJar
from pathlib import Path

UA = 'InvestorAce research bot research@example.com'
ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'congress-trades'
HOUSE = 'https://disclosures-clerk.house.gov/public_disc'
SENATE = 'https://efdsearch.senate.gov'
LEGISLATORS = 'https://raw.githubusercontent.com/unitedstates/congress-legislators/main/'
WINDOW_DAYS = 30          # transaction dates of a cluster lie within this many days
MIN_MEMBERS = 2           # owner's rule: two or more different members
MANAGED_MIN = 300         # stock trades in the last 365 days that mark a managed-looking account
ACTIVE_DAYS = 120         # a flag stays listed this long after it became public
MAX_PROPOSALS = 3         # add-ticker proposals per weekly run
PAUSE = 0.3               # seconds between House requests
SENATE_PAUSE = 3.0        # the Senate site refused requests at a faster pace (24 Dec 2026)
SENATE_BACKOFF = (60, 300, 900)  # seconds to wait before re-opening the Senate session after a refusal
RETRY_DAYS = (6, 0)       # Sunday and Monday runs retry only when the Senate was not fully read

TYPES = {'P': 'buy', 'S': 'sell', 'S (partial)': 'sell', 'E': 'exchange',
         'Purchase': 'buy', 'Sale (Full)': 'sell', 'Sale (Partial)': 'sell', 'Sale': 'sell', 'Exchange': 'exchange'}
OWNERS = {'JT': 'joint', 'SP': 'spouse', 'DC': 'child', 'Joint': 'joint', 'Spouse': 'spouse', 'Child': 'child',
          'Self': 'self'}
TX = re.compile(r'^(?:(JT|SP|DC)\s+)?(.*?)\s*\b(P|S \(partial\)|S|E)\s+(\d\d/\d\d/\d{4})\s+(\d\d/\d\d/\d{4})\s+(.*)$')
TICKER = re.compile(r'\(([A-Z][A-Z0-9.\-]{0,6})\)\s*\[([A-Z]{2})\]')
ATYPE = re.compile(r'\[([A-Z]{2})\]')
META = re.compile(r'^(?:F\s+S\s*:|S\s+O\s*:|D\s*:|C\s*:|L\s*:|\*|I\s|Digitally Signed|Filing ID|Name:|Status:|'
                  r'State/District|ID\s+Owner|Type\b|Date\b|Amount\b|Transaction$|\$200\?|Gains|Clerk of the House|Cap\.|'
                  r'P\s+T\s+R|T$|F\s+I$)')
SPLIT = re.compile(r'\(([A-Z][A-Z0-9.\-]{0,6})\)\s*\[([A-Z]{2})\]$')


def parse_date(text):
    return dt.datetime.strptime(text.strip(), '%m/%d/%Y').date()


def amount_bounds(text):
    numbers = [int(n.replace(',', '')) for n in re.findall(r'\$([\d,]+)', re.sub(r'\$200\?', '', text))]
    return (numbers[0] if numbers else None, numbers[1] if len(numbers) > 1 else None)


# ---------------------------------------------------------------- House
def parse_house(text):
    """Trades from the text of an electronically filed House PTR (pypdf plain extraction)."""
    trades, buffer, last, page_break = [], [], None, False
    for raw in text.replace('\x00', '').split('\n'):
        line = raw.strip()
        if not line:
            continue
        match = TX.match(line)
        if match:
            owner, head, kind, traded, notified, amount = match.groups()
            asset = ' '.join(buffer + ([head] if head else []))
            tickers, atypes = TICKER.findall(asset), ATYPE.findall(asset)
            low, high = amount_bounds(amount)
            last = dict(owner=OWNERS.get(owner or (buffer[0].split()[0] if buffer else ''), 'self'),
                        asset=re.sub(r'\s*\[[A-Z]{2}\].*', '', re.sub(r'^(JT|SP|DC)\s+', '', asset))[:100],
                        ticker=tickers[-1][0] if tickers else '', atype=atypes[-1] if atypes else '',
                        type=TYPES[kind], traded=parse_date(traded).isoformat(),
                        notified=parse_date(notified).isoformat(), amount=amount.strip(), low=low, high=high)
            trades.append(last)
            buffer, page_break = [], False
            continue
        if last is not None and not buffer and line.startswith('$') and last['high'] is None:
            last['amount'] = (last['amount'] + ' ' + line).strip()
            last['low'], last['high'] = amount_bounds(last['amount'])
            continue
        if META.match(line):
            page_break = page_break or line.startswith('ID')
            buffer = []
            continue
        split = SPLIT.search(line)
        if split and page_break and not buffer and last is not None and not last['atype']:
            # the asset name continued on the next page, after the table header
            last['ticker'], last['atype'] = split.groups()
            last['asset'] = (last['asset'] + ' ' + line[:split.start()].strip()).strip()[:100]
            page_break = False
            continue
        buffer.append(line)
    for trade in trades:
        trade['amount'] = re.sub(r'\s*\$200\?\s*', ' ', trade['amount']).strip()
    return trades


def fetch(url, opener=None, data=None, headers=None, timeout=60):
    request = urllib.request.Request(url, data=data, headers={'User-Agent': UA, **(headers or {})})
    with (opener.open(request, timeout=timeout) if opener else urllib.request.urlopen(request, timeout=timeout)) as r:
        return r.read()


def house_index(year):
    archive = zipfile.ZipFile(io.BytesIO(fetch('%s/financial-pdfs/%dFD.zip' % (HOUSE, year))))
    root = ET.fromstring(archive.read('%dFD.xml' % year).decode('utf-8-sig'))
    rows = []
    for m in root:
        if m.findtext('FilingType') != 'P':
            continue
        name = ' '.join(x for x in (m.findtext('First'), m.findtext('Last'), m.findtext('Suffix')) if x).strip()
        rows.append(dict(id='H%s' % m.findtext('DocID'), doc=m.findtext('DocID'), chamber='house', member=name,
                         district=m.findtext('StateDst') or '', filed=parse_date(m.findtext('FilingDate')).isoformat(),
                         url='%s/ptr-pdfs/%d/%s.pdf' % (HOUSE, year, m.findtext('DocID')), year=year))
    return rows


def house_report(row):
    import pypdf
    reader = pypdf.PdfReader(io.BytesIO(fetch(row['url'])))
    text = '\n'.join(page.extract_text() or '' for page in reader.pages)
    if len(text.strip()) < 200:
        return 'scanned', []
    trades = parse_house(text)
    return ('ok' if trades else 'unparsed'), trades


# ---------------------------------------------------------------- Senate
def senate_opener():
    jar = CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    home = fetch(SENATE + '/search/home/', opener).decode('utf-8', 'ignore')
    token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', home).group(1)
    fetch(SENATE + '/search/home/', opener, urllib.parse.urlencode(
        {'csrfmiddlewaretoken': token, 'prohibition_agreement': '1'}).encode(), {'Referer': SENATE + '/search/home/'})
    return opener, jar


def senate_index(start, opener, jar):
    csrf = next(c.value for c in jar if c.name == 'csrftoken')
    rows, offset = [], 0
    while True:
        form = dict(start=offset, length=100, report_types='[11]', filer_types='[]',
                    submitted_start_date=start.strftime('%m/%d/%Y 00:00:00'), submitted_end_date='',
                    candidate_state='', senator_state='', office_id='', first_name='', last_name='',
                    csrfmiddlewaretoken=csrf)
        page = json.loads(fetch(SENATE + '/search/report/data/', opener, urllib.parse.urlencode(form).encode(),
                                {'Referer': SENATE + '/search/', 'X-CSRFToken': csrf}))
        for first, last, _, link, filed in page['data']:
            href = re.search(r'href="([^"]+)"', link).group(1)
            kind = 'paper' if '/paper/' in href else 'ptr'
            rows.append(dict(id='S' + href.rstrip('/').split('/')[-1], chamber='senate', kind=kind,
                             member=('%s %s' % (first, last)).strip(), last=last.split(',')[0].strip(),
                             district='', filed=parse_date(filed).isoformat(), url=SENATE + href,
                             amendment='Amendment' in link))
        offset += 100
        if offset >= page['recordsTotal'] or not page['data']:
            return rows
        time.sleep(SENATE_PAUSE)


def clean(cell):
    return htmllib.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', cell))).strip()


def parse_senate(page):
    """Trades from an electronic Senate PTR page (the transactions table)."""
    table = re.search(r'<tbody>(.*?)</tbody>', page, re.S)
    trades = []
    for row in re.findall(r'<tr>(.*?)</tr>', table.group(1) if table else '', re.S):
        cells = re.findall(r'<td[^>]*>(.*?)</td>', row, re.S)
        if len(cells) < 8:
            continue
        name = re.sub(r'<div.*', '', cells[4], flags=re.S)
        ticker = clean(cells[3])
        low, high = amount_bounds(clean(cells[7]))
        trades.append(dict(owner=OWNERS.get(clean(cells[2]), 'self'), asset=clean(name)[:100],
                           ticker='' if ticker in ('--', '') else re.sub(r'[^A-Z0-9.\-]', '', ticker.upper()),
                           atype='ST' if clean(cells[5]) == 'Stock' else clean(cells[5]),
                           type=TYPES.get(clean(cells[6]), 'other'), traded=parse_date(clean(cells[1])).isoformat(),
                           notified='', amount=clean(cells[7]), low=low, high=high))
    return trades


def senate_report(row, opener):
    if row['kind'] == 'paper':
        return 'scanned', []
    trades = parse_senate(fetch(row['url'], opener).decode('utf-8', 'ignore'))
    return ('ok' if trades else 'unparsed'), trades


# ---------------------------------------------------------------- store
def load_store(out):
    path = Path(out) / 'reports.jsonl'
    if not path.exists():
        return {}
    return {r['id']: r for r in map(json.loads, path.read_text(encoding='utf-8').splitlines()) if r}


def save_store(out, store):
    rows = sorted(store.values(), key=lambda r: (r['filed'], r['id']))
    (Path(out) / 'reports.jsonl').write_text(
        ''.join(json.dumps(r, ensure_ascii=False, sort_keys=True) + '\n' for r in rows), encoding='utf-8')


def update(store, today, log=print, save=None):
    """Fetch the reports not yet in the store (current and previous filing year). Returns (added, problems);
    a chamber that cannot be reached is reported, not fatal, and what was read is saved as it goes."""
    added, problems = 0, []
    save = save or (lambda: None)
    for year in sorted({today.year - 1, today.year}):
        try:
            index = house_index(year)
        except Exception as error:  # a missing annual index (early January) is not fatal
            problems.append('House %d index: %s' % (year, error))
            continue
        for row in index:
            if row['id'] in store:
                continue
            try:
                row['status'], row['trades'] = house_report(row)
            except Exception as error:
                log('house %s: %s' % (row['doc'], error))
                continue
            store[row['id']] = row
            added += 1
            if added % 50 == 0:
                save()
            time.sleep(PAUSE)
    save()
    try:
        opener, jar = senate_opener()
        index = senate_index(dt.date(today.year - 1, 1, 1), opener, jar)
    except Exception as error:
        problems.append('Senate eFD: %s' % error)
        return added, problems
    todo = [row for row in index if row['id'] not in store]
    position, backoff = 0, 0
    while position < len(todo):
        row = todo[position]
        try:
            row['status'], row['trades'] = senate_report(row, opener)
        except Exception as error:
            log('senate %s: %s' % (row['id'], error))
            if backoff >= len(SENATE_BACKOFF):
                problems.append('Senate eFD: %d of %d new reports not read after %d pauses (%s)' % (
                    len(todo) - position, len(todo), backoff, error))
                break
            wait = SENATE_BACKOFF[backoff]
            backoff += 1
            log('senate: waiting %d s, then a new session (%d/%d)' % (wait, backoff, len(SENATE_BACKOFF)))
            save()
            sleep(wait)
            try:
                opener, jar = senate_opener()
            except Exception as again:
                log('senate session: %s' % again)
            continue
        store[row['id']] = row
        added += 1
        position += 1
        backoff = 0
        if added % 50 == 0:
            save()
        time.sleep(SENATE_PAUSE)
    save()
    return added, problems


def sleep(seconds):  # separate so the tests can skip the waits
    time.sleep(seconds)


def senate_incomplete(problems):
    return any(p.startswith('Senate') for p in problems)


# ---------------------------------------------------------------- enrich and flag
def legislators(cache=None):
    """Party and committees by House district and by Senate last name (unitedstates/congress-legislators)."""
    import yaml
    def get(name):
        if cache and (Path(cache) / name).exists():
            return (Path(cache) / name).read_text(encoding='utf-8')
        return fetch(LEGISLATORS + name).decode('utf-8')
    people = yaml.safe_load(get('legislators-current.yaml'))
    names = {c['thomas_id']: c['name'] for c in yaml.safe_load(get('committees-current.yaml'))}
    seats = collections.defaultdict(list)
    for code, members in yaml.safe_load(get('committee-membership-current.yaml')).items():
        if code in names:
            for m in members:
                seats[m['bioguide']].append(re.sub(r'^(House |Senate )?Committee on (the )?', '', names[code]))
    house, senate = {}, collections.defaultdict(list)
    for p in people:
        term = p['terms'][-1]
        info = dict(party=term['party'], committees=sorted(set(seats.get(p['id']['bioguide'], []))),
                    state=term['state'], last=p['name']['last'].lower())
        if term['type'] == 'rep':
            house['%s%02d' % (term['state'], term.get('district') or 0)] = info
            house.setdefault('by_last', {}).setdefault(info['last'], []).append(info)
        else:
            senate[p['name']['last'].lower()].append(info)
    return house, senate


def who(report, house, senate):
    if report['chamber'] == 'house':
        # The district in the filing index can be an old one (McBath filed as GA07 after moving to GA-06), so
        # the seat counts only when its holder has the filer's last name; otherwise a unique last name decides.
        seat = house.get(report['district'])
        name = ' %s ' % plain(person(report['member']))
        if seat and (not seat.get('last') or ' %s ' % plain(seat['last']) in name):
            return seat
        found = [last for last in house.get('by_last', {}) if ' %s ' % plain(last) in name]
        if not found:
            return None
        longest = max(found, key=len)  # 'mcclain delaney' before 'mcclain'
        match = house['by_last'][longest]
        return match[0] if len(match) == 1 else None
    match = senate.get(report.get('last', '').lower(), [])
    return match[0] if len(match) == 1 else None


def plain(text):
    """Lower case without accents or punctuation: 'Sánchez' -> 'sanchez'."""
    import unicodedata
    text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode().lower()
    return ' '.join(re.findall(r"[a-z']+", text))


def person(name):
    """'John J Mr McGuire III' -> 'John J McGuire III' (the House index puts titles inside the name)."""
    return re.sub(r'\s+', ' ', re.sub(r'\b(Mr|Ms|Mrs|Dr|Hon)\.?(?=\s)', '', name)).strip()


def trades_of(store, house=None, senate=None):
    """All trades, once each: an amendment repeats the trades of the report it corrects."""
    rows, seen = [], set()
    for report in sorted(store.values(), key=lambda r: (r['filed'], r['id'])):
        info = who(report, house or {}, senate or {}) if (house or senate) else None
        for trade in report.get('trades', []):
            key = (person(report['member']), trade['ticker'] or trade['asset'], trade['type'], trade['traded'], trade['amount'],
                   trade['owner'])
            if key in seen:
                continue
            seen.add(key)
            rows.append(dict(trade, member=person(report['member']), chamber=report['chamber'], filed=report['filed'],
                             report=report['url'], district=report.get('district', ''),
                             party=(info or {}).get('party', '')[:1], committees=(info or {}).get('committees', []),
                             lag=(dt.date.fromisoformat(report['filed']) - dt.date.fromisoformat(trade['traded'])).days))
    return rows


def managed(rows, today):
    since = today - dt.timedelta(days=365)
    count = collections.Counter(r['member'] for r in rows if r['ticker'] and dt.date.fromisoformat(r['traded']) >= since)
    return {m: n for m, n in count.items() if n >= MANAGED_MIN}


def flags(rows, today, skip=()):
    """Clusters of >= MIN_MEMBERS members on the same side of a ticker within WINDOW_DAYS of transaction dates."""
    out = []
    pool = [r for r in rows if r['ticker'] and r['atype'] == 'ST' and r['type'] in ('buy', 'sell')
            and r['member'] not in skip]
    groups = collections.defaultdict(list)
    for r in pool:
        groups[(r['ticker'], r['type'])].append(r)
    for (ticker, side), items in groups.items():
        items.sort(key=lambda r: r['traded'])
        best = None
        for i, first in enumerate(items):
            start = dt.date.fromisoformat(first['traded'])
            window = [r for r in items[i:] if (dt.date.fromisoformat(r['traded']) - start).days <= WINDOW_DAYS]
            members = {r['member'] for r in window}
            if len(members) < MIN_MEMBERS:
                continue
            # public once the second member's report was filed
            first_filed = {}
            for r in window:
                first_filed[r['member']] = min(first_filed.get(r['member'], r['filed']), r['filed'])
            public = sorted(first_filed.values())[MIN_MEMBERS - 1]
            candidate = dict(ticker=ticker, side=side, members=sorted(members), count=len(members),
                             first_trade=window[0]['traded'], last_trade=window[-1]['traded'], public=public,
                             chambers=sorted({r['chamber'] for r in window}),
                             parties=sorted({r['party'] for r in window if r['party']}),
                             low=sum(r['low'] or 0 for r in window), high=sum(r['high'] or r['low'] or 0 for r in window),
                             asset=window[0]['asset'],
                             trades=[{k: r[k] for k in ('member', 'chamber', 'party', 'traded', 'filed', 'amount',
                                                        'owner', 'committees', 'report')} for r in window])
            if best is None or candidate['public'] > best['public'] or (
                    candidate['public'] == best['public'] and candidate['count'] > best['count']):
                best = candidate
        if best and (today - dt.date.fromisoformat(best['public'])).days <= ACTIVE_DAYS:
            out.append(best)
    out.sort(key=lambda f: (f['public'], f['count']), reverse=True)
    return out


def yahoo(ticker):
    return ticker.replace('.', '-')


def universe():
    try:
        import engine
    except Exception:  # the page still builds without the engine
        return set()
    names = set(engine.DATA)
    names.update(v.get('yf', '') for v in engine.DATA.values())
    return {n.upper() for n in names if n}


def summarize(store, today, house=None, senate=None, known=None, proposed=None, propose=True):
    rows = trades_of(store, house, senate)
    heavy = managed(rows, today)
    found = flags(rows, today, skip=heavy)
    known = universe() if known is None else known
    proposed = dict(proposed or {})
    for flag in found:
        flag['in_universe'] = yahoo(flag['ticker']) in known or flag['ticker'] in known
        flag['proposed'] = proposed.get(flag['ticker'])
    queue = []
    for flag in found:
        if not flag['in_universe'] and not flag['proposed'] and flag['ticker'] not in queue:
            queue.append(flag['ticker'])
    this_week = sum(1 for day in proposed.values() if 0 <= (today - dt.date.fromisoformat(day)).days < 7)
    to_add = queue[:max(0, MAX_PROPOSALS - this_week)] if propose else []
    for ticker in to_add:
        proposed[ticker] = today.isoformat()
    stock = [r for r in rows if r['ticker'] and r['atype'] == 'ST']
    late = sorted((r for r in stock if r['lag'] > 45), key=lambda r: r['filed'], reverse=True)
    recent = sorted((r for r in stock if r['type'] in ('buy', 'sell')
                     and (today - dt.date.fromisoformat(r['filed'])).days <= 14),
                    key=lambda r: (r['filed'], r['high'] or r['low'] or 0), reverse=True)
    coverage = collections.Counter((r['chamber'], r.get('status', '?')) for r in store.values())
    keep = ('member', 'chamber', 'party', 'ticker', 'asset', 'type', 'traded', 'filed', 'lag', 'amount', 'owner',
            'committees', 'report')
    return dict(
        generated=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'), today=today.isoformat(),
        rule=dict(min_members=MIN_MEMBERS, window_days=WINDOW_DAYS, managed_min=MANAGED_MIN, active_days=ACTIVE_DAYS,
                  max_proposals=MAX_PROPOSALS),
        coverage={'%s_%s' % k: v for k, v in sorted(coverage.items())},
        trades=len(stock), members=len({r['member'] for r in stock}),
        latest_filing=max((r['filed'] for r in store.values()), default=''),
        managed=dict(sorted(heavy.items(), key=lambda kv: -kv[1])),
        buys=[f for f in found if f['side'] == 'buy'], sells=[f for f in found if f['side'] == 'sell'],
        to_add=to_add, queued=[t for t in queue if t not in to_add], proposed=proposed,
        recent=[{k: r[k] for k in keep} for r in recent[:60]],
        late=dict(count=len(late), share=round(len(late) / len(stock) * 100, 1) if stock else None,
                  latest=[{k: r[k] for k in keep} for r in late[:25]]),
        sources={'House': HOUSE, 'Senate': SENATE + '/search/', 'Members and committees': LEGISLATORS})


def needs_retry(out=OUT):
    """A retry run (Sunday, Monday) is needed only when the last run did not read the Senate completely."""
    previous = Path(out) / 'latest.json'
    if not previous.exists():
        return True
    return senate_incomplete(json.loads(previous.read_text(encoding='utf-8')).get('problems', []))


def run(out=OUT, today=None, offline=False, cache=None, log=print, retry=False):
    today = today or dt.date.today()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    if retry and not needs_retry(out):
        log('retry run: the last run read the Senate completely; nothing to do')
        return None
    previous = out / 'latest.json'
    before = json.loads(previous.read_text(encoding='utf-8')) if previous.exists() else {}
    store = load_store(out)
    problems = []
    if not offline:
        added, problems = update(store, today, log, save=lambda: save_store(out, store))
        log('new reports: %d' % added)
        for problem in problems:
            log('PROBLEM: ' + problem)
    proposed = before.get('proposed', {})
    try:
        house, senate = legislators(cache)
    except Exception as error:
        log('legislators unavailable: %s' % error)
        house, senate = {}, {}
    data = summarize(store, today, house, senate, proposed=proposed, propose=not offline)
    data['problems'] = problems
    if senate_incomplete(problems):  # the date the Senate was last read completely stays visible
        data['senate_complete'] = before.get('senate_complete') if before else None
    elif not offline:
        data['senate_complete'] = data['generated']
    else:
        data['senate_complete'] = before.get('senate_complete')
    previous.write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    (out / 'to_add.txt').write_text(''.join(yahoo(t) + '\n' for t in data['to_add']), encoding='utf-8')
    log(text(data))
    return data


def text(data):
    lines = ['Congress trades %s: %d stock trades, %d members, latest filing %s' % (
        data['today'], data['trades'], data['members'], data['latest_filing'])]
    for side in ('buys', 'sells'):
        lines.append('%s flagged (>=%d members within %d days): %d' % (
            side, data['rule']['min_members'], data['rule']['window_days'], len(data[side])))
        for f in data[side][:10]:
            lines.append('  %s %d members public %s %s%s' % (f['ticker'], f['count'], f['public'],
                                                           ', '.join(f['members']),
                                                           '' if f['in_universe'] else ' [not in universe]'))
    lines.append('proposed to the universe this run: %s' % (', '.join(data['to_add']) or '-'))
    return '\n'.join(lines)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--offline', action='store_true', help='use only the stored reports')
    p.add_argument('--today', type=dt.date.fromisoformat)
    p.add_argument('--out', default=str(OUT))
    p.add_argument('--cache', help='directory with the congress-legislators YAML files')
    p.add_argument('--retry', action='store_true', help='run only if the last run did not read the Senate fully')
    a = p.parse_args(argv)
    run(a.out, a.today, a.offline, a.cache, retry=a.retry)


if __name__ == '__main__':
    sys.exit(main())
