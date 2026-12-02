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

if __name__=='__main__':unittest.main()
