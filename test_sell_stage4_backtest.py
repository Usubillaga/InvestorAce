import unittest

import numpy as np
import pandas as pd

import sell_stage4_backtest as ss


class SellStage4Test(unittest.TestCase):
    def test_paths_exit_at_first_stage4_close(self):
        adj = np.array([100, 95, 80, 60, 70, 90.0])
        falling = [False, False, True, True, False, False]
        hold, ext, sold, whip = ss.paths(adj, falling, 0, 5)
        self.assertAlmostEqual(hold, -0.10)
        self.assertAlmostEqual(ext, -0.20)        # sold at the week-2 close
        self.assertTrue(sold)
        self.assertTrue(whip)                     # 90 at the end > 80 at the exit
        _, ext, sold, _ = ss.paths(adj, [False] * 6, 0, 5)
        self.assertAlmostEqual(ext, -0.10)
        self.assertFalse(sold)
        self.assertIsNone(ss.paths(adj, falling, 2, 5))

    def test_cheap_set_ranks_all_then_drops_stage4_entries(self):
        p = pd.DataFrame([dict(date=1, sym=f'S{k}', yld=float(k), eligible=k != 9) for k in range(10)])
        cheap = ss.cheap_set(p)
        self.assertEqual(sorted(cheap['sym']), ['S8'])   # S9 is cheapest but in stage 4

    def test_exit_rule_that_cuts_big_losses_passes(self):
        rows = []
        rng = np.random.default_rng(0)
        for d in pd.date_range('2012-02-24', periods=56, freq='13W'):
            for k in range(20):
                crash = rng.random() < 0.2
                hold = -0.35 if crash else 0.05
                rows.append(dict(date=d, hold13=hold, exit13=-0.12 if crash else 0.05, sold13=crash, whip13=False))
        r = ss.horizon_result(pd.DataFrame(rows), 13)
        self.assertTrue(r['passes'], r['checks'])
        self.assertAlmostEqual(r['big_loss_exit'], 0.0)

    def test_report_renders(self):
        self.assertIn('No data', ss.report({'stocks': 0}))


if __name__ == '__main__':
    unittest.main()
