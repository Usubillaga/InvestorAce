import json
import unittest

import numpy as np
import pandas as pd

import equal_weight_study as ew


class EqualWeight(unittest.TestCase):
    def test_panic_part_on_the_real_results(self):
        panic = json.loads(ew.PANIC.read_text(encoding='utf-8'))
        a = ew.panic_part(panic)
        self.assertEqual(set(a['periods']), {'2000-2009', '2010-2019', '2020-now'})
        self.assertGreater(a['all']['n'], 0)
        self.assertIn('Equal weight', ew.report(dict(panic=a, any_date=None, verdict=ew.verdict(a, None))))

    def test_any_date_part_and_verdict(self):
        idx = pd.bdate_range('2003-05-01', periods=6000)
        t = np.arange(len(idx))
        close = pd.DataFrame({'RSP': 100 * np.exp(0.0004 * t), 'SPY': 100 * np.exp(0.0003 * t),
                              'QQQ': 100 * np.exp(0.0002 * t)}, index=idx)
        b = ew.any_date_part(close)
        self.assertEqual(len(b['starts']), 20)
        self.assertEqual(b['rsp_beats_mix_starts'], 20)
        a = dict(periods={p: dict(n=1, all_members=dict(mean=.5), mix=dict(mean=.4)) for p, _, _ in ew.PERIODS})
        self.assertTrue(ew.verdict(a, b)['passes'])
        a['periods']['2010-2019']['all_members']['mean'] = .3
        self.assertFalse(ew.verdict(a, b)['passes'])


if __name__ == '__main__':
    unittest.main()
