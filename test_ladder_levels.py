import json
import unittest

import numpy as np
import pandas as pd

import ladder_levels as ll


def bars(n=900, sd=0.02, seed=3):
    c = 100 * np.exp(np.cumsum(np.random.default_rng(seed).normal(0, sd, n)))
    return pd.DataFrame({'Open': c, 'High': c * 1.01, 'Low': c * .99, 'Close': c, 'Volume': 1e6},
                        index=pd.bdate_range('2023-01-02', periods=n))


class LadderLevelsTest(unittest.TestCase):
    def test_levels_start_at_the_last_close_and_fall_by_half_a_month(self):
        f = bars()
        r = ll.levels(f)
        json.dumps(r, allow_nan=False)
        self.assertEqual(r['levels'][0], f['Close'].iloc[-1])
        steps = np.diff(np.log(r['levels']))
        self.assertTrue(np.allclose(steps, -r['month'] / 2))
        self.assertAlmostEqual(r['range'][0], r['levels'][2])                 # two half months down = the range's floor
        self.assertEqual(r['touched'], sorted(r['touched'], reverse=True))
        self.assertTrue(5 < r['days_in_range'] < 60)

    def test_a_price_tied_to_an_offer_is_still(self):
        f = bars()
        self.assertFalse(ll.levels(f)['still'])
        f.iloc[-25:, :4] = 50 + 0.01 * np.arange(25)[:, None]
        self.assertTrue(ll.levels(f)['still'])

    def test_short_history_stays_unknown(self):
        r = ll.levels(bars(100))
        self.assertEqual((r['touched'], r['days_in_range'], r['stage']), (None, None, None))
        self.assertIsNone(ll.levels(bars(40)))

    def test_touched_by_hand(self):
        o, low = np.full(300, 100.0), np.full(300, 99.0)
        low[-1] = 80.0
        self.assertEqual(ll.touched(o, low, [0, .1], life=100), [1.0, 1 / 201])


if __name__ == '__main__':
    unittest.main()
