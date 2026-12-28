import unittest

import numpy as np
import pandas as pd

import nasdaq_stage2_bot as bot

XML = b"""<edgarSubmission xmlns="http://www.sec.gov/edgar/nport"><formData><invstOrSecs>
<invstOrSec><name>Alpha</name><cusip>111</cusip><pctVal>6.0</pctVal><assetCat>EC</assetCat></invstOrSec>
<invstOrSec><name>Beta</name><cusip>222</cusip><pctVal>4.0</pctVal><assetCat>EC</assetCat></invstOrSec>
<invstOrSec><name>New Co</name><cusip>999</cusip><pctVal>5.0</pctVal><assetCat>EC</assetCat></invstOrSec>
<invstOrSec><name>Bill</name><cusip>333</cusip><pctVal>9.0</pctVal><assetCat>STIV</assetCat></invstOrSec>
</invstOrSecs></formData></edgarSubmission>"""


class NportTest(unittest.TestCase):
    def test_top20_maps_cusips_and_reports_newcomers(self):
        rows, unmapped = bot.top20_from_nport(XML, {'111': 'AAA', '222': 'BBB'})
        self.assertEqual(rows, [['AAA', 6.0], ['BBB', 4.0]])
        self.assertEqual(unmapped, [('New Co', '999', 5.0)])


class ReplayTest(unittest.TestCase):
    def test_books_start_at_100k_and_c_holds_cash_for_non_stage2(self):
        idx = pd.bdate_range('2025-01-01', '2026-12-31')
        up = np.linspace(100, 200, len(idx))
        down = np.linspace(200, 100, len(idx))
        close = pd.DataFrame({'UP': up, 'DOWN': down, 'QQQ': up}, index=idx)
        snaps = {pd.Timestamp('2025-12-31'): {'UP': 50.0, 'DOWN': 50.0}}
        books = bot.replay(close, pd.Series(0.0, index=idx), snaps, pd.Timestamp('2026-01-02'))
        self.assertAlmostEqual(books['C']['curve'][0][1], bot.START_EQUITY * (1 - 0.001 * 0.5), delta=1)
        self.assertEqual(list(books['D']['holdings']), ['UP'])
        self.assertAlmostEqual(books['C']['cash'] + sum(books['C']['holdings'].values()), 1.0)
        self.assertGreater(books['C']['cash'], 0.3)
        self.assertGreater(books['D']['equity'], books['B']['equity'])


if __name__ == '__main__':
    unittest.main()
