"""Bounded read-only importer for the German BaFin directors' dealings register."""
from datetime import date, datetime, timedelta
from decimal import Decimal
from html.parser import HTMLParser
import re
import time
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit
import xml.etree.ElementTree as ET

BASE = 'https://portal.mvp.bafin.de/database/DealingsInfo/'
SEARCH = BASE + 'sucheForm.do'
UA = 'Mozilla/5.0 (compatible; InvestorAce/1.0)'
# Conservative German venue list. Explicit MIC is required, not the displayed place name.
MIC = {'XETR','XFRA','XBER','XDUS','XHAM','XHAN','XMUN','XSTU','TGAT','XGAT'}
MONEY = re.compile(r'^([0-9]{1,14}|[0-9]{1,3}(?:\.[0-9]{3}){1,4})(?:,([0-9]{1,12}))?\s+([A-Z]{3})$')

def safe_link(href, target):
    base = urlsplit(urljoin(BASE,href))
    if (base.scheme,base.netloc,base.path)==('https','portal.mvp.bafin.de','/database/DealingsInfo/'+target):
        return base.geturl()
    return None

class Page(HTMLParser):
    def __init__(self,text):
        super().__init__(convert_charrefs=True)
        self.links,self.rows=[],[]
        self.row,self.cell=None,None
        self.feed(text)
    def handle_starttag(self,tag,attrs):
        if tag=='tr': self.row=[]
        if tag=='td' and self.row is not None: self.cell=['',None]
        if tag=='a':
            href=dict(attrs).get('href')
            if href:
                self.links.append(href)
                if self.cell is not None: self.cell[1]=href
    def handle_data(self,data):
        if self.cell is not None: self.cell[0]+=data
    def handle_endtag(self,tag):
        if tag=='td' and self.cell is not None:
            self.cell[0]=' '.join(self.cell[0].split())
            self.row.append(self.cell)
            self.cell=None
        if tag=='tr' and self.row is not None:
            self.rows.append(self.row)
            self.row=self.cell=None

def url_params(url):
    return {k:v[0] for k,v in parse_qs(urlsplit(url).query).items()}

def money(value):
    m=MONEY.fullmatch(str(value or '').strip())
    if not m: return None
    d=Decimal(m[1].replace('.','')+('.'+m[2] if m[2] else ''))
    return (format(d,'f'),m[3]) if d>0 else None

def trade(row,published,ref,url):
    isin, mic = row.get('ISIN',''),row.get('Geschäftsort Code','')
    if (row.get('Instrumentsart')!='Aktie' or row.get('Geschäftsart')!='Kauf' or
        mic not in MIC or not re.fullmatch(r'[A-Z]{2}[A-Z0-9]{9}[0-9]',isin)):
        return None
    try: when=date.fromisoformat(row.get('Geschäftsdatum',''))
    except ValueError: return None
    price, amount=money(row.get('Durchschnittspreis')),money(row.get('Aggregiertes Volumen'))
    if when>published or not price or not amount or price[1]!=amount[1] or not row.get('Meldepflichtiger'):
        return None
    return dict(source='BaFin Directors Dealings', market='DE', ticker=isin, issuer=row.get('Emittent Name',''),
                owner=row['Meldepflichtiger'],role=row.get('Position/Status',''),transaction_date=when.isoformat(),
                publication_date=published.isoformat(),kind='market_purchase',shares=None,price=price[0],
                currency=price[1],amount=amount[0],quantity_precision='not_reported',source_url=url,
                reference=ref,instrument_id=isin,venue_mic=mic)

def xml_rows(text):
    root=ET.fromstring(text)
    if root.tag!='table': raise ValueError('unexpected BaFin XML')
    rows=[[x.text or '' for x in r.findall('column')] for r in root.findall('row')]
    if not rows or not {'ISIN','Geschäftsort Code','Aggregiertes Volumen'}<=set(rows[0]):
        raise ValueError('missing BaFin transaction columns')
    if any(len(r)!=len(rows[0]) for r in rows[1:]): raise ValueError('incomplete BaFin XML row')
    return [dict(zip(rows[0],r)) for r in rows[1:]]

def scan(first,last,fetch,limit=20):
    status=dict(market='DE',source='BaFin Directors Dealings', status='unavailable',
                pages=0,notices=0,failed=0,capped=False)
    trade_first=first-timedelta(days=14)
    status['trade_search_start']=trade_first.isoformat()
    params=dict(zeitraum=3,emittentName='*',zeitraumVon=trade_first.strftime('%d.%m.%Y'),
                zeitraumBis=last.strftime('%d.%m.%Y'),locale='de_DE')
    pending=[SEARCH+'?'+urlencode(params)]; visits=set(); seen=set(); out=[]
    deadline=time.monotonic()+120
    def request(url): return fetch(url,UA,SEARCH)
    while pending and len(visits)<5:
        url=pending.pop(0)
        if url in visits: continue
        visits.add(url)
        try:
            text=request(url)
            if 'Datum der Aktivierung' not in text and 'Keine Treffer' not in text:
                raise ValueError('unrecognized BaFin results')
            page=Page(text); status['pages']+=1
        except (OSError,ValueError):
            status['failed']+=1
            continue
        for href in page.links:
            target=safe_link(href,'sucheForm.do')
            if not target: continue
            q=url_params(target)
            pages=[k for k in q if re.fullmatch(r'd-\d+-p',k)]
            if (pages and all(k in q and q[k]==params[k] for k in ('emittentName','zeitraumVon','zeitraumBis')) and
                not any(re.fullmatch(r'd-\d+-(?:s|e)',k) for k in q) and target not in visits and target not in pending):
                pending.append(target)
        for row in page.rows:
            if len(row)!=10 or not row[0][1] or row[5][0]!='Aktie' or row[6][0]!='Kauf': continue
            notice=safe_link(row[0][1],'ergebnisListe.do')
            if not notice: continue
            q=url_params(notice); ref=q.get('meldungId','')
            if not ref.isdecimal() or ref in seen: continue
            seen.add(ref)
            try:
                published=datetime.strptime(row[9][0][:10],'%d.%m.%Y').date()
                transacted=datetime.strptime(row[7][0][:10],'%d.%m.%Y').date()
            except ValueError:
                status['failed']+=1
                continue
            if not trade_first<=transacted<=last:
                status['failed']+=1
                continue
            if not first<=published<=last:
                continue
            if status['notices']>=limit or time.monotonic()>=deadline:
                status['capped']=True
                continue
            status['notices']+=1
            try:
                details=[u for h in Page(request(notice)).links if (u:=safe_link(h,'transaktionListe.do')) and
                         url_params(u).get('meldungId')==ref and url_params(u).get('meldepflichtigerId','').isdecimal()]
                if len(set(details))!=1: raise ValueError('missing or ambiguous BaFin detail')
                detail=details[0]
                exports=[u for h in Page(request(detail)).links if (u:=safe_link(h,'transaktionListe.do')) and
                         url_params(u).get('meldungId')==ref and any(re.fullmatch(r'd-\d+-e',k) and v=='3'
                         for k,v in url_params(u).items())]
                if len(set(exports))!=1: raise ValueError('missing or ambiguous BaFin XML')
                for i, record in enumerate(xml_rows(request(exports[0])),1):
                    hit=trade(record,published,f'{ref}:{i}',detail)
                    if hit: out.append(hit)
            except (OSError,ValueError,TypeError,ET.ParseError):
                status['failed']+=1
    if pending: status['capped']=True
    if status['pages']: status['status']='partial' if status['failed'] or status['capped'] else 'requested_pages_checked'
    return out,status
