import unittest
from datetime import date
import sweden_insider as s

class SwedenTests(unittest.TestCase):
    def setUp(self):
        self.row={'Publiceringsdatum':'2026-12-02 17:14:34','Emittent':'Issuer',
                  'Anmälningsskyldig':'Buyer','Person i ledande ställning':'PDMR','Befattning':'Director',
                  'Närstående':'','Korrigering':'','Är kopplad till aktieprogram':'',
                  'Karaktär':'Förvärv','Instrumenttyp':'Aktie','ISIN':'SE0014960373',
                  'Transaktionsdatum':'2026-12-02','Volym':'791,0','Volymsenhet':'Antal',
                  'Pris':'143,67','Valuta':'SEK','Handelsplats':'NASDAQ STOCKHOLM AB','Status':'Aktuell'}

    def test_strict_purchase_and_exclusions(self):
        x=s.event(self.row,'A004E000-1')
        self.assertEqual((x['amount'],x['execution_venue'],x['related_party']),('113642.97','NASDAQ STOCKHOLM AB',False))
        for bad in ({'Är kopplad till aktieprogram':'Ja'},{'Karaktär':'Utnyttjande'},
                    {'Handelsplats':'Utanför handelsplats'},{'Status':'Historik'},{'Instrumenttyp':'Option'}):
            self.assertIsNone(s.event(self.row|bad,'A004E000-1'))

    def test_report_id_party_and_revision(self):
        x=s.event(self.row|{'Närstående':'Ja','Korrigering':'Ja'},'A004E000-2')
        self.assertEqual((x['kind'],x['reference'],x['related_party']),('amendment_review','A004E000-2',True))

    def test_explicit_report_id_from_list(self):
        cells=['2026-12-02','Issuer','PDMR','Director','','Förvärv','Stock','Aktie','SE0014960373',
               '2026-12-02','791','Antal','143,67','SEK','', '<a href="/Publiceringsklient/sv-SE/Rapportsammanst%C3%A4llning/Index/A004E000-1?s%C3%B6kfunktion=Insyn">Anmälan</a>']
        page='<table><tr>'+''.join(f'<td>{x}</td>' for x in cells)+'</tr></table>'
        values=s.listing(page,date(2026,12,2),date(2026,12,2))
        self.assertEqual(values['A004E000-1'],s.csv_key(self.row))
        self.assertEqual(s.listing(page,date(2026,12,3),date(2026,12,3)),{})

    def test_multiple_candidates_are_not_arbitrarily_joined(self):
        key=s.csv_key(self.row)
        seen={'A004E000-1':key,'A004E000-2':key}
        self.assertEqual(s.match([self.row],seen),([],1))
if __name__=='__main__':unittest.main()
