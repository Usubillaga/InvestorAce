"""Conservative acquisition scan of Finansinspektionen's Swedish PDMR register."""
from collections import defaultdict
import csv
from datetime import date
from decimal import Decimal
import io
import re
import time
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit
from urllib.request import Request, urlopen

from bafin_insider import Page

ROOT='https://marknadssok.fi.se'
SEARCH=ROOT+'/Publiceringsklient/sv-SE/Search/Search'
DETAIL=ROOT+'/Publiceringsklient/sv-SE/Rapportsammanst%C3%A4llning/Index/'
DETAIL_PATH=urlsplit(DETAIL).path
TERMS='https://www.fi.se/en/about-fi/about-fi.se/open-data/'
ID=re.compile(r'[A-Z0-9]{5,20}-[0-9]+')
VENUES={'NASDAQ STOCKHOLM AB','FIRST NORTH SWEDEN','SPOTLIGHT STOCK MARKET',
        'NORDIC GROWTH MARKET','NGM NORDIC SME','NGM EQUITY'}
KEYS=('Publiceringsdatum','Emittent','Person i ledande ställning','Närstående','Karaktär',
      'Instrumenttyp','ISIN','Transaktionsdatum','Volym','Volymsenhet','Pris','Valuta')
FIELDS=set(KEYS)|{'Befattning','Anmälningsskyldig','Handelsplats','Status','Korrigering','Är kopplad till aktieprogram'}

def d(raw):
    try: return date.fromisoformat(raw[:10])
    except (ValueError,TypeError): return None

def n(raw):
    s=''.join(raw.split()).replace(',','.')
    if re.fullmatch(r'\d{1,15}(?:\.\d{1,12})?',s):
        v=Decimal(s)
        return v if v>0 else None
    return None

def norm(raw):
    return ' '.join(raw.split())

def key(fields):
    pub,issuer,owner,related,nature,instrument,isin,when,shares,unit,price,cur=fields
    return (d(pub),norm(issuer),norm(owner),norm(related),nature,instrument,isin,d(when),
            n(shares),unit,n(price),cur)

def csv_key(row):
    return key([row.get(k,'') for k in KEYS])

def parse_export(raw):
    if len(raw)<2: raise ValueError('empty FI export')
    if raw.startswith((b'\xff\xfe',b'\xfe\xff')): text=raw.decode('utf-16')
    elif raw[1:2]==b'\x00': text=raw.decode('utf-16-le')
    else: text=raw.decode('utf-8-sig')
    rows=csv.DictReader(io.StringIO(text,newline=''),delimiter=';')
    if not FIELDS<=set(rows.fieldnames or ()): raise ValueError('unrecognized FI CSV')
    out=list(rows)
    if any(any(r.get(f) is None for f in FIELDS) or None in r for r in out):
        raise ValueError('malformed FI CSV row')
    return out

def safe(href):
    p=urlsplit(urljoin(ROOT,href))
    if (p.scheme,p.netloc)!=('https','marknadssok.fi.se'):return None
    return p

def listing(text,first,last):
    out={}
    for row in Page(text).rows:
        if len(row)!=16 or not row[15][1]: continue
        p=safe(row[15][1])
        if not p or not p.path.startswith(DETAIL_PATH): continue
        ref=p.path[len(DETAIL_PATH):]
        if not ID.fullmatch(ref):continue
        rowkey=key([row[i][0] for i in [0,1,2,4,5,7,8,9,10,11,12,13]])
        if rowkey[0] and first<=rowkey[0]<=last:
            out[ref]=rowkey
    return out

def event(row,ref):
    if (not ID.fullmatch(ref) or row.get('Karaktär')!='Förvärv' or row.get('Instrumenttyp')!='Aktie' or
        row.get('Är kopplad till aktieprogram') not in ('','Nej') or row.get('Volymsenhet')!='Antal' or
        row.get('Handelsplats','').upper() not in VENUES or row.get('Status')!='Aktuell'):
        return None
    pub,when=d(row.get('Publiceringsdatum','')),d(row.get('Transaktionsdatum',''))
    shares,price=n(row.get('Volym','')),n(row.get('Pris',''))
    isin,cur=row.get('ISIN',''),row.get('Valuta','')
    related=row.get('Närstående')=='Ja'
    pdmr=row.get('Person i ledande ställning','')
    buyer=row.get('Anmälningsskyldig','') if related else (row.get('Anmälningsskyldig') or pdmr)
    if (not pub or not when or pub<when or not shares or not price or not buyer or
        not re.fullmatch(r'[A-Z]{2}[A-Z0-9]{9}[0-9]',isin) or not re.fullmatch('[A-Z]{3}',cur)):
        return None
    correction=row.get('Korrigering')=='Ja'
    return dict(source='Finansinspektionen (FI) PDMR',market='SE',ticker=isin,issuer=row['Emittent'],owner=buyer,
                role=row.get('Befattning',''),transaction_date=when.isoformat(),publication_date=pub.isoformat(),
                kind='amendment_review' if correction else 'market_purchase',shares=format(shares.normalize(),'f'),
                price=format(price.normalize(),'f'),currency=cur,amount=format((shares*price).normalize(),'f'),
                quantity_precision='reported',source_url=DETAIL+ref+'?s%C3%B6kfunktion=Insyn',reference=ref,
                instrument_id=isin,execution_venue=row['Handelsplats'],related_party=related,
                revision_state='corrected' if correction else 'current')

def match(rows, seen):
    ids, records=defaultdict(list),defaultdict(list)
    for ref, k in seen.items(): ids[k].append(ref)
    for row in rows: records[csv_key(row)].append(row)
    events=[]; unmatched=0
    for k, entries in records.items():
        for row in entries:
            if not event(row,'A0000-1'): continue
            if len(entries)!=1 or len(ids[k])!=1:
                unmatched+=1
                continue
            events.append(event(row,ids[k][0]))
    return events,unmatched

def fetch(url):
    with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0 (compatible; InvestorAce/1.0)'}),timeout=10) as r:
        if not safe(r.geturl()): raise ValueError('unexpected FI response origin')
        data=r.read(8_000_001)
    if len(data)>8_000_000: raise ValueError('FI payload exceeds bound')
    return data

def scan(first,last,read=fetch,max_pages=12):
    stat=dict(market='SE',source='Finansinspektionen (FI) PDMR',source_url=TERMS,status='unavailable',
              pages=0,rows_exported=0,unmatched=0,capped=False)
    params={'SearchFunctionType':'Insyn','Publiceringsdatum.From':first.isoformat(),'Publiceringsdatum.To':last.isoformat()}
    try:
        rows=parse_export(read(SEARCH+'?'+urlencode(params|{'button':'export'})))
        if any(not (d(r['Publiceringsdatum']) and first<=d(r['Publiceringsdatum'])<=last) for r in rows):
            raise ValueError('FI did not honor publication dates')
    except (OSError,ValueError,csv.Error):
        return [],stat
    stat['rows_exported']=len(rows)
    seen={}; pending=[SEARCH+'?'+urlencode(params|{'button':'search'})]; visited=set(); failures=0
    while pending and len(visited)<max_pages:
        u=pending.pop(0)
        if u in visited: continue
        visited.add(u)
        try:
            if read is fetch: time.sleep(1)
            text=read(u).decode('utf-8-sig')
            seen.update(listing(text,first,last))
            stat['pages']+=1
            targets={}
            for href in Page(text).links:
                p=safe(href)
                if not p or p.path!=urlsplit(SEARCH).path+'/Insyn':continue
                q=parse_qs(p.query)
                if any(q.get(k)!=[v] for k,v in params.items()):continue
                num=q.get('page',[''])[0]
                if num.isdecimal() and int(num)>1:targets[int(num)]=p.geturl()
            for _,target in sorted(targets.items()):
                if target not in visited and target not in pending:pending.append(target)
        except (OSError,ValueError):
            failures+=1
    events,unmatched=match(rows,seen)
    stat.update(unmatched=unmatched,capped=bool(pending),failed=failures)
    stat['status']='partial' if failures or unmatched or pending or not stat['pages'] else 'requested_pages_checked'
    return events,stat
