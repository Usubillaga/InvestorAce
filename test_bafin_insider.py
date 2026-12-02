import unittest
from datetime import date
import bafin_insider as b

class BafinTest(unittest.TestCase):
    def test_exact_reported_value_and_no_inferred_quantity(self):
        row={'Instrumentsart':'Aktie','Geschäftsart':'Kauf','ISIN':'DE000AUM0V10','Geschäftsort Code':'XETR',
             'Geschäftsdatum':'2026-11-13','Durchschnittspreis':'32,06 EUR','Aggregiertes Volumen':'99.397,70 EUR',
             'Emittent Name':'AUMOVIO SE','Meldepflichtiger':'Example person','Position/Status':'Vorstand'}
        result=b.trade(row,date(2026,11,16),'35232','https://portal.mvp.bafin.de/example')
        self.assertEqual((result['amount'],result['shares'],result['venue_mic'],result['instrument_id']),('99397.70',None,'XETR','DE000AUM0V10'))
        for invalid in ({'Geschäftsart':'Verkauf'},{'Instrumentsart':'Derivat'},{'Geschäftsort Code':''},{'Geschäftsort Code':'XOFF'},{'Aggregiertes Volumen':'123 USD'}):
            self.assertIsNone(b.trade(row|invalid,date(2026,11,16),'35232','https://portal.mvp.bafin.de/example'))

    def test_official_link_grammar(self):
        self.assertIsNone(b.safe_link('https://portal.mvp.bafin.de.evil.test/database/DealingsInfo/sucheForm.do','sucheForm.do'))
        self.assertTrue(b.safe_link('sucheForm.do?d-4000784-p=2','sucheForm.do'))

    def test_trade_search_buffer_and_publication_filter(self):
        def fetch(url,*args):
            if 'sucheForm.do' in url:
                self.assertIn('zeitraumVon=02.11.2026',url)
                def row(ref, pub):
                    cols=['Issuer','1','DE000AUM0V10','Owner','Vorstand','Aktie','Kauf','13.11.2026','Xetra',pub]
                    cols[0]=f'<a href="ergebnisListe.do?meldungId={ref}">Issuer</a>'
                    return '<tr>'+''.join(f'<td>{x}</td>' for x in cols)+'</tr>'
                return 'Datum der Aktivierung<table>'+row(35232,'16.11.2026 10:00:00')+row(99,'14.11.2026 11:00:00')+'</table>'
            if 'ergebnisListe.do' in url:
                self.assertIn('meldungId=35232',url)
                return '<a href="transaktionListe.do?meldungId=35232&amp;meldepflichtigerId=1">detail</a>'
            if 'd-123-e=3' not in url:
                return '<a href="transaktionListe.do?meldungId=35232&amp;d-123-e=3">XML</a>'
            return '<table><row><column>ISIN</column><column>Geschäftsort Code</column><column>Aggregiertes Volumen</column></row></table>'
        d=date(2026,11,16)
        rows,status=b.scan(d,d,fetch)
        self.assertEqual((rows,status['notices'],status['failed']),([],1,0))

if __name__=='__main__':unittest.main()
