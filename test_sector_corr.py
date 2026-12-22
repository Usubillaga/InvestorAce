import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

import risk_view as rv
import sector_corr as sc


def closes(n=400, k=9, common=0.0, seed=1):
    rng = np.random.default_rng(seed)
    f = rng.normal(0, 0.01, (n, 1))
    r = common * f + rng.normal(0, 0.01, (n, k))
    idx = pd.bdate_range('2024-01-01', periods=n)
    return pd.DataFrame(100 * np.cumprod(1 + r, axis=0), index=idx, columns=sc.SECTORS[:k])


class SectorCorrTest(unittest.TestCase):
    def test_low_and_high_correlation(self):
        lo, hi = sc.compute(closes(common=0.0)), sc.compute(closes(common=3.0))
        self.assertLess(abs(lo['value']), 0.15)
        self.assertGreater(hi['value'], 0.8)
        self.assertEqual(hi['n'], 9)
        self.assertLessEqual(len(hi['series']), sc.KEEP)
        self.assertTrue(0 <= hi['pct_rank'] <= 1)

    def test_rank_of_a_jump(self):
        c = closes(n=500, common=0.0)
        rng = np.random.default_rng(7)
        shock = rng.normal(0, 0.03, (63, 1)) + rng.normal(0, 0.002, (63, 9))
        c.iloc[-63:] = c.iloc[-64].to_numpy() * np.cumprod(1 + shock, axis=0)
        s = sc.compute(c)
        self.assertGreater(s['value'], 0.9)
        self.assertGreater(s['pct_rank'], 0.8)

    def test_missing_fund_is_skipped(self):
        c = closes()
        c['XLY'] = np.nan
        self.assertEqual(sc.compute(c)['n'], 8)

    def test_log_once_per_date(self):
        s = sc.compute(closes())
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'c.jsonl'
            self.assertEqual(sc.log(p, s), 1)
            self.assertEqual(sc.log(p, s), 0)
            self.assertEqual(json.loads(p.read_text())['date'], s['date'])
        self.assertEqual(sc.log(Path('x'), None), 0)

    def test_box_languages_and_page(self):
        s = sc.compute(closes(common=1.0))
        self.assertEqual(sc.box(None), '')
        de = sc.box(s, 'de')
        self.assertIn('Korrelation der US-Sektoren', de)
        self.assertIn('0,66', de)
        self.assertIn('<svg', de)
        self.assertIn('0.66', sc.box(s, 'en'))
        self.assertIn('más alta que', sc.box(s, 'es'))
        self.assertEqual(rv._sector_corr({}, 'en'), '')
        self.assertIn('id="sector-corr"', rv._sector_corr({'sector_corr': s}, 'en'))


if __name__ == '__main__':
    unittest.main()
