import json
from pathlib import Path
import re
import shlex
import unittest
from datetime import date, datetime, timezone
from unittest.mock import patch
import global_insider_scan as g

class GlobalInsiderTests(unittest.TestCase):
    def test_sec_index_valid_dates_and_accessions(self):
        rows = g.parse_index('CIK|Company Name|Form Type|Date Filed|Filename\n----\n10|C|4|2026-12-01|edgar/data/10/0000000010-26-000001.txt\n10|C|4/A|20261201|edgar/data/11/0000000010-26-000001.txt\n10|C|8-K|2026-12-01|edgar/data/10/0000000010-26-000003.txt', date(2026,12,1))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][1], '4/A')

    def test_sec_purchase_not_claimed_on_exchange(self):
        def tx(code,side,price='8',tag='nonDerivativeTransaction'):
            return f'<{tag}><transactionDate><value>2026-12-01</value></transactionDate><transactionCoding><transactionCode>{code}</transactionCode></transactionCoding><transactionAmounts><transactionShares><value>100</value></transactionShares><transactionPricePerShare><value>{price}</value></transactionPricePerShare><transactionAcquiredDisposedCode><value>{side}</value></transactionAcquiredDisposedCode></transactionAmounts></{tag}>'
        xml='<ownershipDocument><issuer><issuerCik>12</issuerCik><issuerName>Issuer</issuerName><issuerTradingSymbol>ABC</issuerTradingSymbol></issuer><reportingOwner><reportingOwnerId><rptOwnerCik>3</rptOwnerCik><rptOwnerName>Owner</rptOwnerName></reportingOwnerId></reportingOwner><nonDerivativeTable>'+tx('P','A')+tx('P','D')+tx('A','A')+tx('M','A')+tx('P','A','0')+tx('P','A','8','derivativeTransaction')+'</nonDerivativeTable></ownershipDocument>'
        args=(xml,'edgar/data/12/0000000012-26-000001.txt')
        rows=g.sec_rows(*args,'4',date(2026,12,1))
        self.assertEqual([(x.kind,x.ticker,x.price) for x in rows],[('purchase_venue_unknown','ABC','8')])
        self.assertEqual(g.sec_rows(*args,'4/A',date(2026,12,1))[0].kind,'amendment_review')

    def test_sec_japan_issuer_separate_from_reporting_and_execution_venue(self):
        def filing(cik, foreign_symbol, header='', code='P'):
            return f"""<SEC-HEADER>example
REPORTING-OWNER:
    OWNER DATA:
        CENTRAL INDEX KEY: 42
        STATE OF INCORPORATION: M0
{header}
</SEC-HEADER>
<ownershipDocument>
<issuer><issuerCik>{cik}</issuerCik><issuerName>Issuer</issuerName>
<issuerTradingSymbol>ABC</issuerTradingSymbol>
<issuerForeignTradingSymbol>{foreign_symbol}</issuerForeignTradingSymbol></issuer>
<reportingOwner><reportingOwnerId><rptOwnerCik>42</rptOwnerCik>
<rptOwnerName>Owner</rptOwnerName></reportingOwnerId></reportingOwner>
<nonDerivativeTable><nonDerivativeTransaction>
<transactionDate><value>2026-06-01</value></transactionDate>
<transactionCoding><transactionCode>{code}</transactionCode></transactionCoding>
<transactionAmounts><transactionShares><value>13.159</value></transactionShares>
<transactionPricePerShare><value>38.22</value></transactionPricePerShare>
<transactionAcquiredDisposedCode><value>A</value></transactionAcquiredDisposedCode></transactionAmounts>
</nonDerivativeTransaction></nonDerivativeTable></ownershipDocument>"""
        def rows(doc):
            return g.sec_rows(doc, 'edgar/data/42/0000000042-26-000001.txt', '4', date(2026,6,2))
        header = "ISSUER:\n    COMPANY DATA:\n        CENTRAL INDEX KEY: 0000000099\n        STATE OF INCORPORATION: M0"
        for doc, cik, symbol in [(filing('0000000099', '7203', header), '99', '7203'),
                                 (filing('0001070304', 'TSE: 8591'), '1070304', 'TSE: 8591')]:
            e, = rows(doc)
            self.assertEqual((e.source, e.market, e.issuer_country, e.issuer_cik,
                              e.issuer_foreign_symbol, e.kind, e.venue_mic, e.currency),
                             ('SEC Form 4','JP-ISSUER','JP',cik,symbol,'purchase_venue_unknown',None,None))
        for bad in (filing('77','TSE: 7203'), filing('88','7203',header)):
            e, = rows(bad)
            self.assertEqual(e.market,'SEC')
            self.assertIsNone(e.issuer_country)
        self.assertEqual(rows(filing('1094517','7203',code='A')), [])

    def test_shanghai_explicit_secondary_purchase_only(self):
        row=dict(COMPANY_CODE='688772',COMPANY_ABBR='Issuer',NAME='Insider',DUTY='Executive',STOCK_TYPE='A股',
                 CURRENCY_TYPE='人民币',CHANGE_NUM='137761',CURRENT_AVG_PRICE='14.525',CHANGE_REASON='二级市场买卖',
                 CHANGE_DATE='2026-11-30',FORM_DATE='2026-12-02')
        self.assertEqual(g.sse_row(row).amount,'2000978.525')
        for change in ({'CHANGE_NUM':'-1'},{'CHANGE_REASON':'股权激励实施'},{'STOCK_TYPE':'B股'},{'CURRENT_AVG_PRICE':'0'}):
            self.assertIsNone(g.sse_row(row|change))

    def test_shenzhen_ten_thousand_units_and_self_only(self):
        row=dict(zqdm='002353',zqjc='Issuer',ggxm='Insider',gdxm='Insider',gxlb='本人',zw='Director',
                 bdgs='1.32',bdjj='75.54',bdyy='竞价交易',jyrq='2026-12-01')
        a=g.szse_row(row)
        self.assertEqual((a.shares,a.amount,a.quantity_precision),('13200','997128','rounded_source'))
        for data in ({'gxlb':'配偶'},{'bdyy':'股权激励'},{'bdgs':'-1'},{'bdjj':'0'},{'zqdm':'200001'}):
            self.assertIsNone(g.szse_row(row|data))

    def test_manual_requires_official_link_and_no_unclassified(self):
        row=dict(market='JP',ticker='1234',issuer='Issuer',owner='Director',role='director',transaction_date='2026-12-01',
                 publication_date='2026-12-02',shares='10',price='12.7',currency='JPY',classification='market_purchase',
                 source_url='https://www.jpx.co.jp/example',reference='file page 2')
        self.assertEqual(g.manual_row(row).kind,'manual_market_purchase')
        for bad in ({'source_url':'https://www.jpx.co.jp.evil.example/fake'},{'classification':'ownership_increase'},{'reference':''}):
            self.assertIsNone(g.manual_row(row|bad))
    def test_sec_completed_new_york_days_on_monday_and_utc_rollover(self):
        monday=datetime(2026,11,30,13,35,tzinfo=timezone.utc)
        self.assertEqual(g.sec_filing_days(monday.date(),3,monday),[date(2026,11,27),date(2026,11,25),date(2026,11,24)])
        utc_tuesday=datetime(2026,12,1,1,0,tzinfo=timezone.utc)
        self.assertEqual(g.sec_filing_days(utc_tuesday.date(),1,utc_tuesday),[date(2026,11,27)])

    def test_scheduled_monday_recovers_friday_without_expanding_sec_window(self):
        monday = date(2026, 12, 7)
        friday = date(2026, 12, 4)
        after_friday_scan = dict(COMPANY_CODE='688772', COMPANY_ABBR='Issuer', NAME='Insider',
                                 DUTY='Executive', STOCK_TYPE='A股', CURRENCY_TYPE='人民币',
                                 CHANGE_NUM='12', CURRENT_AVG_PRICE='14', CHANGE_REASON='二级市场买卖',
                                 CHANGE_DATE=friday.isoformat(), FORM_DATE=friday.isoformat())
        workflow = Path(__file__).with_name('.github') / 'workflows/global-insider-scan.yml'
        text = workflow.read_text()
        command = re.search(r'^ *python3 (global_insider_scan[.]py .*)$', text, re.M)[1]
        days, = set(re.findall(r"inputs[.]days [|][|] '(\d+)'", text)) | set(re.findall(r"default: '(\d+)'", text))
        argv = shlex.split(command.replace('$(date -u +%F)', monday.isoformat()).replace('$DAYS', days))

        def scan_china(market, cutoff, days, cap):
            if market == 'CN-SZ':
                return [], dict(market=market)
            return real_china(market, cutoff, days, cap, fetch=lambda *a: json.dumps(
                dict(result=[after_friday_scan], pageHelp=dict(pageCount=1, pageNo=1))))

        real_china = g.china_scan
        with (patch('sys.argv', argv),
              patch.object(g, 'datetime', wraps=datetime) as clock,
              patch.object(g, 'sec_scan', return_value=([], {'status':'not_configured'})) as sec,
              patch.object(g, 'china_scan', side_effect=scan_china) as china,
              patch.object(g.bafin_insider, 'scan', return_value=([], {})) as bafin,
              patch.object(g.sweden_insider, 'scan', return_value=([], {})) as sweden,
              patch.object(g, 'write_output') as output, patch('builtins.print')):
            clock.now.return_value = datetime(2026, 12, 7, 13, 35, tzinfo=timezone.utc)
            g.main()
        data = output.call_args.args[0]
        self.assertEqual([(e['market'], e['transaction_date']) for e in data['events']],
                         [('CN-SH', friday.isoformat())])
        self.assertEqual(sec.call_args.args[:3], (monday, 3, 800))
        self.assertEqual(china.call_args.args, ('CN-SZ', monday, 4, 20))
        self.assertEqual(bafin.call_args.args[:2], (friday, monday))
        self.assertEqual(sweden.call_args.args, (friday, monday))

    def test_bad_source_is_not_reported_as_empty_complete(self):
        def down(*args):
            raise OSError('not available')
        d=date(2026,12,1)
        self.assertEqual(g.sec_scan(d,1,1,'test',fetch=down)[1]['status'],'unavailable')
        stat=g.china_scan('CN-SZ',d,1,1,fetch=down,pause=0)[1]
        self.assertEqual((stat['status'],stat['reason']),('unavailable','OSError: not available'))
        payload={'result':[{'CHANGE_DATE':'2026-11-30'}],'pageHelp':{'pageCount':1,'pageNo':1}}
        self.assertEqual(g.china_scan('CN-SH',d,1,1,fetch=lambda *a:json.dumps(payload))[1]['status'],'unavailable')

    def test_dropped_connection_is_tried_once_more(self):
        calls=[]
        def flaky(*args):
            calls.append(args)
            if len(calls)==1:
                raise OSError('reset')
            return json.dumps([{'data':[],'metadata':{'cols':{'bdgs':'变动股份数(万股)'},'pagecount':1,'pageno':1}}])
        stat=g.china_scan('CN-SZ',date(2026,12,1),1,1,fetch=flaky,pause=0)[1]
        self.assertEqual((len(calls),stat['status'],stat['rows_read'],stat.get('reason')),(2,'requested_pages_checked',0,None))

    def test_site_page_from_committed_snapshot_and_nav_label(self):
        import tempfile
        from weekly_research import add_research_link
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(g.site_pages(tmp),[])
            (Path(tmp)/'global-insider').mkdir()
            row=g.asdict(g.manual_row({'market':'EU','ticker':'ABC','issuer':'<b>Issuer</b>','owner':'O','role':'CEO',
                'transaction_date':'2026-12-01','publication_date':'2026-12-02','shares':'10','price':'5','currency':'EUR',
                'classification':'market_purchase','source_url':'https://portal.mvp.bafin.de/x','reference':'r1'}))
            data=g.report([],[{'market':'EU','source':'manual','status':'manual_only'}],date(2026,12,1),date(2026,12,2))
            data['events']=[row, dict(row, source_url='javascript:alert(1)', reference='r2')]
            (Path(tmp)/'global-insider'/'latest.json').write_text(json.dumps(data))
            [(name, page)]=g.site_pages(tmp)
            self.assertEqual(str(name),'global-insider.html')
            self.assertIn('href="index.html"',page)
            self.assertNotIn('<b>Issuer</b>',page)
            self.assertNotIn('javascript:',page)
            (Path(tmp)/'global-insider'/'latest.json').write_text('{"schema":"other"}')
            self.assertEqual(g.site_pages(tmp),[])
        html='<!doctype html><html><body><p>x</p></body></html>'
        self.assertIn('href="global-insider.html"',add_research_link(html,include_global_insider=True))
        self.assertNotIn('global-insider.html',add_research_link(html))

if __name__=='__main__': unittest.main()
