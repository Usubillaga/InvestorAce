"""Read-only global insider disclosure scanner. No InvestorAce score or order changes."""
import argparse
import csv
from dataclasses import asdict, dataclass, replace
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from html import escape
import json
from pathlib import Path
import re
import time
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

from insider import _strip_namespaces, _text
import bafin_insider
import sweden_insider

SEC = 'https://www.sec.gov/Archives/'
# Verified Form 20-F fallbacks (see GLOBAL-INSIDER-SCANNER.md) where Form 4
# omits the jurisdiction. Never infer it from a ticker or the owner's address.
_SEC_JAPAN_CIKS = frozenset({'1094517','1070304'})
_SEC_HEADER = re.compile(r'<SEC-HEADER>[^\n]*\n(.*?)</SEC-HEADER>', re.S)
_SEC_ISSUER = re.compile(r'^ISSUER:[ \t]*\r?\n(.*?)(?=^[A-Z][A-Z -]*:[ \t]*\r?$|\Z)', re.M | re.S)
_SEC_COMPANY = re.compile(r'^[ \t]+COMPANY DATA:[ \t]*\r?\n(.*?)(?=\r?\n[ \t]*\r?\n|\Z)', re.M | re.S)
# Verified against https://www.sec.gov/submit-filings/filer-support-resources/edgar-calendar .
SEC_HOLIDAYS = {date.fromisoformat('2026-'+d) for d in (
    '01-01','01-19','02-16','05-25','06-19','07-03','09-07','10-12','11-11','11-26','12-25')}

SSE = 'https://www.sse.com.cn/regulation/supervision/change/'
SZSE = 'https://www.szse.cn/disclosure/'
SSE_API = 'https://query.sse.com.cn/commonQuery.do'
SZSE_API = 'https://www.szse.cn/api/report/ShowReport/data'
MANUAL_HOSTS = {
    'EU': {'bafin.de', 'www.bafin.de', 'portal.mvp.bafin.de', 'amf-france.org', 'bdif.amf-france.org',
           'www.amf-france.org', 'fca.org.uk', 'www.fca.org.uk', 'data.fca.org.uk', 'www.six-group.com'},
    'JP': {'www.jpx.co.jp', 'jpx.co.jp', 'www.release.tdnet.info', 'www.fsa.go.jp', 'fsa.go.jp',
           'disclosure2.edinet-fsa.go.jp', 'disclosure.edinet-fsa.go.jp'},
}
_PATH = re.compile(r'^edgar/data/(\d{1,10})/(\d{10}-\d{2}-\d{6})\.txt$')
_XML = re.compile(r'<(?:\w+:)?ownershipDocument\b.*?</(?:\w+:)?ownershipDocument\s*>', re.S)
_CODE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9.\-]{0,15}$')


@dataclass(frozen=True)
class Event:
    source: str
    market: str
    ticker: str
    issuer: str
    owner: str
    role: str
    transaction_date: str
    publication_date: str | None
    kind: str
    shares: str | None
    price: str
    currency: str | None
    amount: str | None
    quantity_precision: str
    source_url: str
    reference: str
    owner_key: str = ''
    instrument_id: str | None = None
    venue_mic: str | None = None
    execution_venue: str | None = None
    related_party: bool | None = None
    revision_state: str | None = None
    issuer_cik: str | None = None
    issuer_foreign_symbol: str | None = None
    issuer_country: str | None = None


def day(raw):
    s = str(raw or '')
    try:
        if not re.fullmatch(r'\d{4}-?\d{2}-?\d{2}', s):
            return None
        return date.fromisoformat(s)
    except ValueError:
        return None


def number(raw):
    try:
        value = str(raw).strip()
        if not re.fullmatch(r'(?:\d{1,15}|\d{1,3}(?:,\d{3}){1,4})(?:\.\d{1,12})?', value):
            return None
        n = Decimal(value.replace(',', ''))
        return n if n.is_finite() and 0 < n <= Decimal('1e15') else None
    except (InvalidOperation, ValueError):
        return None


def fmt(n):
    value = format(n, 'f')
    return value.rstrip('0').rstrip('.') if '.' in value else value


def make(source, market, symbol, issuer, owner, role, when, published, kind, shares, price,
         currency, precision, url, ref, owner_key=''):
    if not (_CODE.fullmatch(str(symbol or '')) and owner and day(when) and shares and price):
        return None
    if published is not None and (not day(published) or day(published) < day(when)):
        return None
    return Event(source, market, str(symbol), str(issuer), str(owner), str(role or ''),
                 day(when).isoformat(), day(published).isoformat() if published else None, kind,
                 fmt(shares), fmt(price), currency, fmt(shares * price) if currency else None,
                 precision, url, ref, owner_key)


def parse_index(text, expected_day):
    if not re.search(r'^CIK\|Company Name\|Form Type\|Date Filed\|File ?Name\s*$', text, re.M | re.I):
        raise ValueError('unrecognized EDGAR master index')
    entries = {}
    for line in text.splitlines():
        p = line.split('|')
        if len(p) != 5 or p[2] not in {'4', '4/A'}:
            continue
        path = _PATH.fullmatch(p[4])
        if not path or day(p[3]) != expected_day:
            raise ValueError('malformed or unexpected form index row')
        previous = entries.get(path[2])
        if previous is None or p[2] == '4/A':
            entries[path[2]] = (p[4], p[2])
    return list(entries.values())


def _sec_issuer_country(text, cik):
    """Use only the SGML issuer's incorporation field, never an address."""
    if not cik:
        return None
    header = _SEC_HEADER.search(text)
    issuer = _SEC_ISSUER.search(header[1]) if header else None
    company = _SEC_COMPANY.search(issuer[1]) if issuer else None
    if company:
        header_cik = re.search(r'^[ \t]+CENTRAL INDEX KEY:[ \t]*(\d{1,10})[ \t]*\r?$', company[1], re.M)
        if not header_cik or header_cik[1].lstrip('0') != cik:
            return None
        incorporation = re.search(r'^[ \t]+STATE OF INCORPORATION:[ \t]*([A-Z0-9]{2})[ \t]*\r?$', company[1], re.M)
        if incorporation:
            return 'JP' if incorporation[1] == 'M0' else None
    return 'JP' if cik in _SEC_JAPAN_CIKS else None


def sec_rows(text, path, form, filed):
    matched = _XML.search(text)
    if matched is None:
        raise ValueError('no ownership XML in Form 4')
    root = _strip_namespaces(ET.fromstring(matched[0]))
    ticker = root.findtext('issuer/issuerTradingSymbol')
    issuer = root.findtext('issuer/issuerName') or ''
    cik_raw = (root.findtext('issuer/issuerCik') or '').strip()
    cik = cik_raw.lstrip('0') if re.fullmatch(r'[0-9]{1,10}',cik_raw) else ''
    foreign_symbol = (root.findtext('issuer/issuerForeignTradingSymbol') or '').strip() or None
    country = _sec_issuer_country(text[:matched.start()],cik)
    market = 'JP-ISSUER' if country=='JP' else 'SEC'
    ids, names, roles = [], [], set()
    for owner in root.findall('reportingOwner'):
        names.append(owner.findtext('reportingOwnerId/rptOwnerName') or '')
        ids.append((owner.findtext('reportingOwnerId/rptOwnerCik') or '').lstrip('0'))
        rel = owner.find('reportingOwnerRelationship')
        if rel is not None:
            for field, role in [('isDirector','director'),('isOfficer','officer'),('isTenPercentOwner','10% owner')]:
                if (rel.findtext(field) or '').lower() in {'1','true'}:
                    roles.add(role)
    key = f'{cik}:'+','.join(sorted(ids)) if cik and ids and all(ids) else ''
    result = []
    for line, tx in enumerate(root.findall('nonDerivativeTable/nonDerivativeTransaction'), 1):
        if tx.findtext('transactionCoding/transactionCode') != 'P' or _text(tx,'transactionAmounts/transactionAcquiredDisposedCode') != 'A':
            continue
        event = make('SEC Form 4',market,ticker,issuer,' / '.join(filter(None,names)),', '.join(sorted(roles)),
                     _text(tx,'transactionDate'),filed,'amendment_review' if form=='4/A' else 'purchase_venue_unknown',
                     number(_text(tx,'transactionAmounts/transactionShares')),
                     number(_text(tx,'transactionAmounts/transactionPricePerShare')),
                     None,'reported',SEC+path,f'{_PATH.fullmatch(path)[2]}:{line}',key)
        if event:
            result.append(replace(event,issuer_cik=cik or None,issuer_foreign_symbol=foreign_symbol,issuer_country=country))
    return result


def sse_row(row):
    if (row.get('STOCK_TYPE') != 'A股' or row.get('CURRENCY_TYPE') != '人民币' or
        row.get('CHANGE_REASON') not in {'二级市场买卖', '集中竞价交易', '竞价交易'}):
        return None
    return make('Shanghai Stock Exchange','CN-SH',row.get('COMPANY_CODE'),row.get('COMPANY_ABBR',''),
                row.get('NAME'),row.get('DUTY'),row.get('CHANGE_DATE'),row.get('FORM_DATE'),'market_purchase',
                number(row.get('CHANGE_NUM')),number(row.get('CURRENT_AVG_PRICE')),'CNY','reported',SSE,
                row['CHANGE_REASON'])


def szse_row(row):
    code = str(row.get('zqdm') or '')
    if (not re.fullmatch(r'(?:00[0-3]|30[01])\d{3}', code) or row.get('gxlb') != '本人' or
        row.get('bdyy') not in {'竞价交易','集中竞价','集中竞价交易'}):
        return None
    shares = number(row.get('bdgs'))
    return make('Shenzhen Stock Exchange','CN-SZ',code,row.get('zqjc',''),row.get('gdxm'),row.get('zw'),
                row.get('jyrq'),None,'market_purchase',shares * 10000 if shares else None,
                number(row.get('bdjj')),'CNY','rounded_source',SZSE,row['bdyy'])


def manual_row(row):
    url = str(row.get('source_url') or '')
    try:
        p = urlsplit(url)
    except ValueError:
        return None
    market = row.get('market')
    if (p.scheme != 'https' or p.hostname not in MANUAL_HOSTS.get(market, ()) or p.username or p.password or
        row.get('classification') != 'market_purchase' or not str(row.get('reference') or '').strip() or
        not re.fullmatch('[A-Z]{3}', str(row.get('currency') or ''))):
        return None
    return make('Manual primary-source review',market,row.get('ticker'),row.get('issuer',''),row.get('owner'),row.get('role'),
                row.get('transaction_date'),row.get('publication_date') or None,'manual_market_purchase',
                number(row.get('shares')),number(row.get('price')),row['currency'],'reported',url,row['reference'])


def get(url, agent, referer=None):
    headers = {'User-Agent': agent, 'Accept-Encoding': 'identity'}
    if referer:
        headers['Referer'] = referer
    with urlopen(Request(url, headers=headers), timeout=12) as res:
        raw = res.read(12_000_001)
    if len(raw) > 12_000_000:
        raise ValueError('source response exceeded bound')
    return raw.decode('utf-8-sig',errors='replace')


def sec_filing_days(cutoff, days, now):
    """Use completed New York dates; never request weekend indexes as expected filings."""
    ny_yesterday = now.astimezone(ZoneInfo('America/New_York')).date() - timedelta(days=1)
    d, out = min(cutoff, ny_yesterday), []
    while len(out) < days:
        if d.weekday() < 5 and d not in SEC_HOLIDAYS:
            out.append(d)
        d -= timedelta(days=1)
    return out


def sec_scan(cutoff, days, limit, agent, fetch=get, *, now=None):
    stat = dict(market='SEC', source='SEC EDGAR daily Form 4 indexes', status='not_configured', checked=0,
                files_indexed=0, failed=0, missing_dates=[], capped=False, timed_out=False)
    selected = sec_filing_days(cutoff, days, now or datetime.now(timezone.utc))
    stat.update(filing_dates=[d.isoformat() for d in selected], calendar='New York completed weekdays; official 2026 EDGAR holidays excluded; other years weekends only')
    if not agent:
        return [],stat
    rows, seen = [], set()
    deadline = time.monotonic() + 360
    for d in selected:
        url = f'{SEC}edgar/daily-index/{d.year}/QTR{(d.month-1)//3+1}/master.{d:%Y%m%d}.idx'
        try:
            entries = parse_index(fetch(url,agent),d)
        except (OSError,ValueError):
            stat['missing_dates'].append(d.isoformat())
            continue
        for path,form in entries:
            accession = _PATH.fullmatch(path)[2]
            if accession in seen:
                continue
            seen.add(accession)
            if stat['checked'] >= limit:
                stat['capped'] = True
                continue
            if time.monotonic() >= deadline:
                stat['timed_out'] = True
                continue
            stat['checked'] += 1
            try:
                rows.extend(sec_rows(fetch(SEC+path,agent),path,form,d))
            except (OSError,ValueError,ET.ParseError):
                stat['failed'] += 1
            if fetch is get:
                time.sleep(.21)
    stat['files_indexed'] = len(seen)
    stat['status'] = ('unavailable' if len(stat['missing_dates'])==days or (stat['checked'] and stat['checked']==stat['failed'])
                      else 'partial' if stat['missing_dates'] or stat['failed'] or stat['capped'] or stat['timed_out'] else 'indexed_dates_checked')
    review = {(r.owner_key,r.transaction_date) for r in rows if r.kind=='amendment_review' and r.owner_key}
    # Avoid surfacing potentially replaced purchases alongside an amendment. This is not a full amendment resolver.
    return [r for r in rows if r.kind=='amendment_review' or (r.owner_key,r.transaction_date) not in review],stat


def retried(fetch, *args, pause=3):
    """One more try after a dropped connection; a second failure is the source's answer."""
    try:
        return fetch(*args)
    except OSError:
        time.sleep(pause)
        return fetch(*args)


def china_scan(market, cutoff, days, cap, fetch=get, pause=3):
    stat = dict(market=market,source='Shanghai Stock Exchange' if market=='CN-SH' else 'Shenzhen Stock Exchange',
                status='unavailable',pages=0,pages_reported=None,rows_read=0)
    rows=[]
    start=cutoff-timedelta(days=days-1)
    for page in range(1,cap+1):
        try:
            if market=='CN-SH':
                query = dict(sqlId='COMMON_SSE_XXPL_CXJL_SSGSGFBDQK_S',isPagination='true',
                             BEGIN_DATE=start.isoformat(),END_DATE=cutoff.isoformat())
                query.update({'pageHelp.pageSize':25,'pageHelp.pageNo':page,'pageHelp.beginPage':page,
                              'pageHelp.endPage':page,'pageHelp.cacheSize':1})
                data=json.loads(retried(fetch, SSE_API+'?'+urlencode(query), 'Mozilla/5.0 (compatible; InvestorAce/1.0)', SSE,
                                        pause=pause))
                values,paging=data['result'],data['pageHelp']
                total, actual=int(paging['pageCount']),int(paging['pageNo'])
                convert,key=sse_row,'CHANGE_DATE'
            else:
                query=dict(SHOWTYPE='JSON',CATALOGID='1801_cxda',TABKEY='tab1',PAGENO=page,
                           txtStart=start.isoformat(),txtEnd=cutoff.isoformat())
                data=json.loads(retried(fetch, SZSE_API+'?'+urlencode(query), 'Mozilla/5.0 (compatible; InvestorAce/1.0)', SZSE,
                                        pause=pause))[0]
                values,paging=data['data'],data['metadata']
                if '(万股)' not in paging['cols']['bdgs'] or data.get('error'):
                    raise ValueError('unexpected Shenzhen units or error')
                total,actual=int(paging['pagecount']),int(paging['pageno'])
                convert,key=szse_row,'jyrq'
            if actual!=page or not isinstance(values,list) or any(
                not day(v.get(key)) or not start<=day(v[key])<=cutoff for v in values
            ):
                raise ValueError('date/page filters not honored')
            stat['pages']+=1
            stat['pages_reported']=total
            stat['rows_read']+=len(values)                    # rows of every kind; only market purchases become events
            for line in values:
                event=convert(line)
                if event and (not event.publication_date or day(event.publication_date) <= cutoff):
                    rows.append(event)
            if page>=total:
                stat['status']='requested_pages_checked'
                return rows,stat
        except (OSError,ValueError,KeyError,IndexError,TypeError) as error:
            stat['status']='partial' if stat['pages'] else 'unavailable'
            stat['reason']=f'{type(error).__name__}: {error}'[:160]    # so that a dead source can be told from a changed one
            return rows,stat
    stat['status']='partial'
    return rows,stat


def report(rows, statuses, first, last):
    rows = sorted(set(rows),key=lambda r:(r.publication_date or r.transaction_date,r.market,r.ticker,r.reference),reverse=True)
    return dict(schema='investorace-global-insider-v1',window_start=first.isoformat(),window_end=last.isoformat(),
                observed_at=datetime.now(timezone.utc).isoformat(),coverage=statuses,
                events=[asdict(r) for r in rows])


def write_output(data, output):
    output.mkdir(parents=True,exist_ok=True)
    rows=data['events']
    (output/'global-insider.json').write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    with (output/'global-insider.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=Event.__dataclass_fields__)
        writer.writeheader()
        for row in rows:
            # Protect spreadsheet users without altering JSON and HTML.
            writer.writerow({k: "'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v
                             for k,v in row.items()})
    (output/'global-insider.html').write_text(render_html(data),encoding='utf-8')


# Published copy for the InvestorAce site (user's request, 4 Dec 2026): the weekday workflow commits the JSON here and
# the site build renders it as global-insider.html with a link in the research navigation.
SNAPSHOT = Path('global-insider') / 'latest.json'
PAGE = 'global-insider.html'


def site_pages(root):
    try:
        data = json.loads((Path(root) / SNAPSHOT).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return []
    if data.get('schema') != 'investorace-global-insider-v1':
        return []
    return [(Path(PAGE), render_html(data, site=True))]


def render_html(data, site=False):
    rows=data['events']
    labels = {'market_purchase':'Börsenkauf gemeldet','purchase_venue_unknown':'Kauf gemeldet · Handelsplatz unklar',
              'amendment_review':'Korrekturmeldung · prüfen','manual_market_purchase':'Manuell belegter Börsenkauf'}
    keys=['market','ticker','issuer_foreign_symbol','issuer_country','issuer','owner','role','transaction_date','publication_date','kind','shares','price','currency','amount','quantity_precision','venue_mic','execution_venue','related_party','revision_state']
    names=['Markt / Gruppe','SEC-/Börsenticker','Ausländischer Ticker','Emittentenland','Emittent','Käufer','Rolle','Transaktion','Meldung','Typ','Stück','Preis','Währung','Volumen','Präzision','MIC','Handelsplatz','Nahestehend','Meldestatus']
    market_labels={'SEC':'SEC-Meldungen','JP-ISSUER':'Japanische Emittenten (SEC)','JP':'Japan (inländische Quellen)'}
    esc=lambda v:escape(str(v if v is not None else '—'),quote=True)
    lines=['<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">',
           '<title>InvestorAce: Insiderkäufe</title><style>body{font:16px system-ui;margin:2rem;color:#132734}table{border-collapse:collapse;min-width:100%}td,th{padding:.5rem;border-bottom:1px solid #ccc;text-align:left}section{overflow:auto}select{font:inherit}</style>',
           ('<p><a href="index.html">← InvestorAce</a></p>' if site else ''),
           '<h1>InvestorAce: Insiderkäufe</h1>',
           f"<p><small>Abgerufen: {esc(data.get('observed_at'))}</small></p>",
           f"<p>{esc(data['window_start'])} bis {esc(data['window_end'])}. Keine Kaufempfehlung oder Order. Kein Vollmarktversprechen. Japanische SEC-Meldungen belegen keinen japanischen Handelsplatz.</p>",
           '<h2>Quellenabdeckung</h2><ul>']
    status_labels = {'not_configured':'SEC-Kontakt nicht konfiguriert','not_connected':'kein automatischer Datenfeed',
                     'manual_only':'nur belegte manuelle Eingaben','unavailable':'Quelle oder Zeitraum nicht verfügbar',
                     'partial':'Teildaten','indexed_dates_checked':'abgerufene EDGAR-Tagesindizes geprüft',
                     'requested_pages_checked':'gemeldete Seiten im Zeitraum geprüft'}
    lines.extend(f"<li>{esc(market_labels.get(s['market'],s['market']))}: {esc(status_labels.get(s['status'], s['status']))} "
                 f"<small>{esc(' · '.join(f'{k}: {v}' for k,v in s.items() if k not in ('market','source','status')))}</small></li>"
                 for s in data['coverage'])
    lines.extend(['</ul>','<label>Markt / Gruppe <select id="market"><option value="">Alle Meldungen</option>'+
                  ''.join(f'<option value="{esc(m)}">{esc(market_labels.get(m,m))}</option>' for m in sorted({r["market"] for r in rows}))+'</select></label> ',
                  '<label>Typ <select id="kind"><option value="">Alle Typen</option>'+
                  ''.join(f'<option value="{esc(k)}">{esc(v)}</option>' for k,v in labels.items())+'</select></label>',
                  '<section><table><thead><tr>'+''.join(f'<th>{x}</th>' for x in names+['Quelle'])+'</tr></thead><tbody>'])
    for row in rows:
        metadata=f"data-market=\"{esc(row['market'])}\" data-kind=\"{esc(row['kind'])}\""
        cols=''.join(f'<td>{esc(labels.get(row[k],row[k]) if k=="kind" else market_labels.get(row[k],row[k]) if k=="market" else row[k])}</td>' for k in keys)
        url=str(row.get('source_url') or '')
        link=f'<a href="{esc(url)}" rel="noopener noreferrer">Original</a>' if url.startswith('https://') else '—'
        lines.append(f"<tr {metadata}>{cols}<td>{link}</td></tr>")
    lines.append("""</tbody></table></section>
<script>
for(const f of document.querySelectorAll('select')) f.addEventListener('change',()=>{
 const m=document.getElementById('market').value,k=document.getElementById('kind').value;
 for(const r of document.querySelectorAll('tbody tr')) r.hidden=Boolean((m&&r.dataset.market!==m)||(k&&r.dataset.kind!==k));
});
</script>""")
    return '\n'.join(lines)


def main():
    import os
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--as-of',type=date.fromisoformat,default=datetime.now(timezone.utc).date()-timedelta(days=1))
    parser.add_argument('--days',type=int,default=3,help='inclusive calendar days for non-SEC sources')
    parser.add_argument('--sec-days',type=int,help='completed EDGAR filing days (default: --days)')
    parser.add_argument('--sec-limit',type=int,default=100)
    parser.add_argument('--cn-pages',type=int,default=10)
    parser.add_argument('--manual-csv',type=Path)
    parser.add_argument('--out',type=Path,default=Path('reports/global-insider'))
    args=parser.parse_args()
    sec_days=args.days if args.sec_days is None else args.sec_days
    if not (1<=args.days<=30 and 1<=sec_days<=30 and 1<=args.sec_limit<=2000 and 1<=args.cn_pages<=40):
        parser.error('days and sec-days 1–30; sec-limit 1–2000; cn-pages 1–40')
    if args.as_of>datetime.now(timezone.utc).date():
        parser.error('as-of cannot be in the future')
    rows, sec=sec_scan(args.as_of,sec_days,args.sec_limit,os.environ.get('SEC_USER_AGENT'))
    statuses=[sec,dict(market='JP-ISSUER',source='SEC Form 4',
                       status='not_connected' if sec['status']=='not_configured' else 'unavailable' if sec['status']=='unavailable' else 'partial',
                       accepted=sum(r.market=='JP-ISSUER' and r.kind=='purchase_venue_unknown' for r in rows))]
    for market in ('CN-SH','CN-SZ'):
        added,stat=china_scan(market,args.as_of,args.days,args.cn_pages)
        rows.extend(added)
        statuses.append(stat)
    start=args.as_of-timedelta(days=args.days-1)
    german,stat=bafin_insider.scan(start,args.as_of,get)
    rows.extend(Event(**e) for e in german)
    statuses.append(stat)
    swedish,stat=sweden_insider.scan(start,args.as_of)
    rows.extend(Event(**e) for e in swedish)
    statuses.append(stat)
    manual=[]
    if args.manual_csv:
        with args.manual_csv.open(encoding='utf-8-sig',newline='') as f:
            manual=[e for r in csv.DictReader(f) if (e:=manual_row(r)) and start<=day(e.publication_date or e.transaction_date)<=args.as_of]
    rows.extend(manual)
    for market in ('EU','JP'):
        statuses.append(dict(market=market,source='manual',status='manual_only' if args.manual_csv else 'not_connected',
                             accepted=sum(r.market==market for r in manual)))
    data=report(rows,statuses,start,args.as_of)
    write_output(data,args.out)
    print(json.dumps({'events':len(data['events']),'coverage':statuses},ensure_ascii=False))

if __name__=='__main__':
    main()
