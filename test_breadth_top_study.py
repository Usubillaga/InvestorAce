"""Hidden bear market under a record (no network)."""
import unittest

import numpy as np
import pandas as pd

import breadth_top_study as bt


def market(n=1800, seed=1):
    days = pd.bdate_range('1998-01-01', periods=n)
    rng = np.random.default_rng(seed)
    spx = pd.Series(100 * np.exp(np.cumsum(rng.normal(0.0004, 0.01, n))), index=days)
    names = [f'S{i}' for i in range(40)]
    dd = pd.DataFrame(-rng.uniform(0, 0.15, (n, 40)), index=days, columns=names)
    return spx, dd, pd.DataFrame(True, index=days, columns=names)


class Study(unittest.TestCase):
    def test_shares_count_only_priced_members(self):
        spx, dd, members = market(50)
        dd.iloc[:, :10] = -0.5
        dd.iloc[:, 10:20] = np.nan                   # unpriced members are left out, not counted as healthy
        members.iloc[:, 30:] = False
        share, priced, count = bt.shares_below(dd, members)
        self.assertEqual(int(priced.iloc[0]), 20)
        self.assertEqual(int(count.iloc[0]), 30)
        self.assertAlmostEqual(share[0.30].iloc[0], 0.5)

    def test_outcomes_and_events(self):
        spx = pd.Series(np.r_[np.linspace(100, 200, 300), np.linspace(200, 100, 300)],
                        index=pd.bdate_range('2000-01-03', periods=600))
        out = bt.outcomes(spx)
        self.assertAlmostEqual(out.loc[spx.index[299], 'fall'], (200 - 100 * 251 / 299) / 200 - 1, places=6)  # low 252 sessions on (both legs share 200)
        self.assertLess(out.loc[spx.index[299], 252], 0)
        self.assertEqual(bt.events([(0, 'a'), (5, 'b'), (130, 'c')]), ['a', 'c'])

    def test_rule_needs_all_periods(self):
        spx, dd, members = market(6800)
        r = bt.study(spx, dd, members, start='1999-01-01')
        self.assertIn('20/35', r['levels'])
        self.assertEqual(r['passed'], [])            # random breadth carries no warning
        self.assertIn('Verdict', bt.report(r))
        self.assertEqual(set(r['now']['shares']), {'10', '20', '30'})


if __name__ == '__main__':
    unittest.main()
