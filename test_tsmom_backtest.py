import json
import unittest

import numpy as np
import pandas as pd

import tsmom_backtest as tm


def closes(n=7000, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range('1995-01-02', periods=n)
    out = {}
    for i, s in enumerate(tm.BASKET + ('QQQ',)):
        c = 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.012, n)))
        c[2000:2500] *= np.linspace(1, 0.5, 500)          # a long bear market
        c[2500:] *= 0.5
        out[s] = pd.Series(c, index=idx)
    return out, pd.Series(0.0001, index=idx)


class TSMom(unittest.TestCase):
    def test_position_changes_only_after_month_ends(self):
        frames, cash = closes()
        c = frames['SPY']
        for rule in ('tsmom12', 'sma10'):
            p = tm.positions(c, cash, rule)
            changed = p.index[p.diff().fillna(0) != 0]
            me = set(tm.month_ends(c).index)
            self.assertTrue(all(d in me for d in changed))

    def test_trend_rule_steps_aside_in_a_long_bear_market(self):
        frames, cash = closes()
        p = tm.positions(frames['SPY'], cash, 'tsmom12')
        self.assertLess(p.iloc[2300:2600].mean(), 0.5)

    def test_study_report_and_json(self):
        frames, cash = closes()
        r = tm.study(frames, cash)
        self.assertIsNotNone(r['basket'])
        self.assertIn('verdict', r['assets']['SPY']['tsmom12'])
        json.dumps(r, allow_nan=False, default=lambda o: o.item())
        self.assertIn('Diversified basket', tm.report(r))


if __name__ == '__main__':
    unittest.main()
