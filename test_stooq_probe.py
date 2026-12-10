import unittest
from datetime import date

import stooq_probe as sp

TODAY = date(2026, 12, 10)
QUOTE = 'Symbol,Date,Time,Open,High,Low,Close,Volume\nADBE.US,2026-12-09,22:00:00,205,209,190,192.18,9000000\n'
NODATA = 'Symbol,Date,Time,Open,High,Low,Close,Volume\nXXX.US,N/D,N/D,N/D,N/D,N/D,N/D,N/D\n'
HIST = 'Date,Open,High,Low,Close,Volume\n' + ''.join(f'2026-01-{1 + i % 28:02d},1,1,1,1,1\n' for i in range(250))


class StooqProbeTests(unittest.TestCase):
    def test_quote_needs_a_fresh_positive_close(self):
        self.assertEqual(sp.parse_quote(QUOTE, TODAY), (True, '192.18 on 2026-12-09'))
        ok, why = sp.parse_quote(NODATA, TODAY)
        self.assertFalse(ok)
        self.assertIn('no data', why)
        self.assertEqual(sp.parse_quote('', TODAY), (False, 'empty response'))
        ok, why = sp.parse_quote(QUOTE, date(2026, 12, 30))
        self.assertFalse(ok)
        self.assertIn('stale', why)

    def test_history_needs_enough_rows(self):
        self.assertTrue(sp.parse_history(HIST)[0])
        self.assertEqual(sp.parse_history(HIST.splitlines()[0] + '\n2026-01-02,1,1,1,1,1\n'), (False, '1 rows'))
        self.assertEqual(sp.parse_history('Get your apikey\n'), (False, 'no rows (Get your apikey)'))
        self.assertEqual(sp.parse_history(''), (False, 'empty response'))

    def test_probe_reports_each_market_and_errors(self):
        def get(url):
            if 'adbe.us' in url:
                return (QUOTE, None) if '/q/l/' in url else (HIST, None)
            return None, 'URLError: reset'
        r = sp.probe(get, TODAY)
        self.assertEqual(r['passed'], ['ADBE'])
        self.assertFalse(r['markets']['SAP.DE']['passes'])
        self.assertEqual(r['markets']['SAP.DE']['quote'], 'URLError: reset')
        md = sp.report(r)
        self.assertIn('1 of 9 markets pass', md)
        self.assertIn('usable as backup for: ADBE', md)
        self.assertIn('NOT usable', sp.report(sp.probe(lambda u: (None, 'x'), TODAY)))


if __name__ == '__main__':
    unittest.main()
