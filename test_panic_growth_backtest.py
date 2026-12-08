"""Panic buys of steady growers with the Pine exits (no network)."""
import unittest

import numpy as np
import pandas as pd

import panic_growth_backtest as pg
from test_growth_quality_backtest import quarters_for


class ExitTests(unittest.TestCase):
    def test_euphoria_and_decline(self):
        heat = pd.Series([10, 30, 60, 91, 95, 93, 50])
        self.assertEqual(pg.euphoria_pos(heat, 0), (4, False))           # close after the first close >= 90
        self.assertEqual(pg.euphoria_pos(heat, 0, decline=True), (6, False))   # close after 95 -> 93
        self.assertEqual(pg.euphoria_pos(pd.Series([10, 30, 60, 70]), 0), (3, True))

    def test_sma_rules(self):
        close = pd.Series([90., 90, 90, 110, 95, 95, 95])
        sma = pd.Series(100., index=close.index)
        vol = pd.Series([2., 2, 2, 2, 2, 0.5, 2])
        # close: already under the SMA with volume on the first session after the entry -> sold at once
        self.assertEqual(pg.sma_exit_pos(close, sma, vol, 0, 6, 'close'), 2)
        # cross: needs the previous close at or above the SMA -> session 4 (110 -> 95), sold at the close after
        self.assertEqual(pg.sma_exit_pos(close, sma, vol, 0, 6, 'cross'), 5)
        self.assertEqual(pg.sma_exit_pos(close, sma, pd.Series(0.5, index=close.index), 0, 6, 'close'), 6)

    def test_cost_on_both_sides(self):
        self.assertAlmostEqual(pg._ret(np.array([100., 110.]), 0, 1), 1.1 * 0.999 ** 2 - 1)
        self.assertIsNone(pg._ret(np.array([np.nan, 110.]), 0, 1))


def market(seed=3):
    """40 stocks and an index with one crash in 2015 and a full recovery; steady growers (high k % 10) recover more."""
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range('2010-06-01', '2018-12-28')
    t = np.arange(len(idx))
    crash = (idx >= '2015-08-03') & (idx < '2015-09-15')
    drift = np.where(crash, -0.012, 0.0009)
    spx = pd.Series(1000 * np.exp(np.cumsum(drift)), idx)
    vix = pd.Series(np.where(crash, 45., 11.), idx)
    frames, tickers, quarters = {}, {}, {}
    for k in range(40):
        g = 0.02 * (k % 10)
        d = drift + np.where(~crash & (idx > '2015-09-15'), 0.0002 * (k % 10), 0) + rng.normal(0, 0.003, len(t))
        close = pd.Series(30 * np.exp(np.cumsum(d)), idx)
        frames[f'S{k}'] = pd.DataFrame({'Close': close, 'Adj Close': close, 'Volume': np.where(crash, 1e7, 5e6)})
        tickers[k] = f'S{k}'
        for key, by in quarters_for(k, g, years=10).items():
            quarters.setdefault(key, {}).update(by)
    annual = {k: {y: dict(ocf=110.0, ni=100.0, shares=10.0) for y in range(2009, 2019)} for k in range(40)}
    members = [(pd.Timestamp('2009-01-02'), [f'S{k}' for k in range(40)])]
    return frames, quarters, annual, tickers, spx, vix, members


class StudyTests(unittest.TestCase):
    def test_end_to_end(self):
        frames, quarters, annual, tickers, spx, vix, members = market()
        run = {'S9': {'opportunity': {'label': 'Hold Positive', 'price_thresholds': {'buy': 12.5}}}}
        r = pg.study(frames, quarters, annual, tickers, spx, vix, members, run=run, reference=['2015-08-20'])
        self.assertEqual(len(r['events']), 1)
        e = r['events'][0]
        self.assertTrue(e['date'].startswith('2015-0'))
        self.assertEqual(e['names'], {'TOP': 8, 'ALL': 40})
        self.assertGreater(e['exits']['euphoria']['TOP'], e['exits']['euphoria']['ALL'])
        self.assertEqual(r['summary']['exits']['euphoria']['top_wins'], 1)
        self.assertFalse(r['summary']['helps'])                       # one signal is never enough
        # in a crash every stock is under its SMA 200 on heavy volume: the close rule sells almost at once,
        # the 63-session grace does not
        self.assertGreater(e['exits']['close']['ALL_early'], 0.5)
        self.assertEqual(e['exits']['close_after_63']['ALL_early'], 0.0)
        self.assertEqual(r['scan']['date'], '2018-12-28')
        self.assertFalse(r['scan']['panic'])
        names = {n['sym']: n for n in r['scan']['names']}
        self.assertIn('S9', names)
        self.assertEqual(names['S9']['buy'], 12.5)
        md = pg.report(r)
        self.assertIn('Verdict', md)
        self.assertIn('Scanner', md)

    def test_no_signal_before_start(self):
        frames, quarters, annual, tickers, spx, vix, members = market()
        r = pg.study(frames, quarters, annual, tickers, spx, vix, members, start='2016-01-01')
        self.assertEqual(r['events'], [])
        self.assertIn('No events', pg.report(r))


if __name__ == '__main__':
    unittest.main()
