import unittest

import numpy as np
import pandas as pd

import knife_filter_backtest as kb


def daily(close, volume=2e6, splits=None, adj=None):
    idx = close.index
    return pd.DataFrame({'Close': close, 'Adj Close': close if adj is None else adj, 'Volume': volume,
                         'Stock Splits': 0.0 if splits is None else splits}, index=idx)


def world(flag_hurts, seed=3, n=80):
    """Synthetic universe: every stock is cheap-ish with random yield; half decelerate in revenue. When flag_hurts,
    decelerating stocks drift down over the next quarter; otherwise growth has no effect on returns."""
    rng = np.random.default_rng(seed)
    days = pd.bdate_range('2010-06-01', '2026-11-30')
    quarters, cash, rpo, frames, tickers = {}, {}, {}, {}, {}
    for k in range(n):
        cik, sym = 2000 + k, f'K{k:02d}'
        tickers[cik] = sym
        for y in range(2008, 2027):
            for q in (1, 2, 3, 4):
                prev = (quarters.get((y - 1, q)) or {}).get(cik, {}).get('rev')
                g = rng.choice([0.15, 0.0])               # alternating regimes create decelerations
                quarters.setdefault((y, q), {})[cik] = dict(rev=prev * (1 + g) if prev else 1e9, sh=1e8)
                prevr = (rpo.get((y - 1, q)) or {}).get(cik)
                rpo.setdefault((y, q), {})[cik] = prevr * (1 + rng.choice([0.15, 0.0])) if prevr else 2e9
            cash.setdefault(y, {})[cik] = dict(ocf=rng.uniform(2e8, 9e8), capex=-1e8, sbc=5e7, shares=1e8)
        g_t = kb.growth_table(quarters, rpo, cik)
        logp, px = np.log(60.0), []
        for d in days:
            row = kb.pg.at(g_t, d, 400)
            bad = row is not None and not pd.isna(row['decel']) and row['decel'] <= -kb.DECEL_PTS
            logp += (-0.004 if (flag_hurts and bad) else 0.0005) + rng.normal(0, 0.01)
            px.append(np.exp(logp))
        frames[sym] = daily(pd.Series(px, index=days))
    return frames, cash, quarters, rpo, tickers


class KnifeFilterTests(unittest.TestCase):
    def test_raw_price_restores_split_and_returns_use_adjusted_close(self):
        days = pd.bdate_range('2024-01-01', '2024-03-29')
        close = pd.Series(10.0, index=days)
        splits = pd.Series(0.0, index=days)
        splits.iloc[30] = 4.0                                   # 4-for-1 split mid-February
        w = kb.weekly_prices(daily(close, splits=splits, adj=close * 0.9), today='2025-01-01')
        self.assertAlmostEqual(w['Raw'].iloc[0], 40.0)          # traded at 40 before the split
        self.assertAlmostEqual(w['Raw'].iloc[-1], 10.0)
        self.assertAlmostEqual(w['Adj'].iloc[0], 9.0)

    def test_growth_table_reads_deceleration_and_rpo_gap(self):
        cik = 1
        quarters = {(2024, 4): {cik: dict(rev=100.0)}, (2025, 4): {cik: dict(rev=110.0)},
                    (2026, 4): {cik: dict(rev=121.0 * 1.0)}, (2023, 4): {cik: dict(rev=80.0)}}
        rpo = {(2025, 4): {cik: 100.0}, (2026, 4): {cik: 104.0}}
        t = kb.growth_table(quarters, rpo, cik).set_index('end')
        row = t.loc[pd.Timestamp('2026-12-31')]
        self.assertAlmostEqual(row['g'], 10.0)
        self.assertAlmostEqual(row['decel'], 0.0)               # 10% now vs 10% a year earlier
        self.assertAlmostEqual(row['rpo_gap'], -6.0)            # RPO +4% vs revenue +10%: the Adobe pattern
        early = t.loc[pd.Timestamp('2025-12-31')]
        self.assertAlmostEqual(early['decel'], 10.0 - 25.0)

    def test_cash_table_deducts_sbc_and_never_invents_it(self):
        cash = {2025: {1: dict(ocf=100.0, capex=-20.0, sbc=30.0, shares=10.0)},
                2026: {1: dict(ocf=100.0, capex=20.0, shares=10.0)}}
        t = kb.cash_table(cash, 1).set_index('end')
        self.assertAlmostEqual(t.loc[pd.Timestamp('2025-12-31'), 'fcf'], 50.0)
        self.assertAlmostEqual(t.loc[pd.Timestamp('2026-12-31'), 'fcf'], 80.0)

    def test_falling_trend_needs_price_below_a_falling_average(self):
        up = pd.Series(np.linspace(10, 50, 60))
        down = pd.Series(np.linspace(50, 10, 60))
        self.assertFalse(bool(kb.falling_trend(up).iloc[-1]))
        self.assertTrue(bool(kb.falling_trend(down).iloc[-1]))
        self.assertTrue(pd.isna(kb.falling_trend(down).iloc[10]))   # unknown before 44 weeks of data

    def test_flag_that_hurts_is_confirmed(self):
        r = kb.study(*world(True), today='2026-12-10')
        a1 = r['flags']['A1']
        self.assertGreater(a1['spread'], 0)
        self.assertTrue(a1['passes'], a1)
        self.assertIn('A1', r['passed'])
        self.assertIn('CONFIRMED for A1', kb.report(r))

    def test_flag_without_effect_is_not_confirmed(self):
        r = kb.study(*world(False), today='2026-12-10')
        self.assertFalse(r['flags']['A1']['passes'], r['flags']['A1'])
        self.assertFalse(r['flags']['A2']['passes'])
        self.assertGreater(r['flags']['A2']['dates'], 0)

    def test_empty_input(self):
        r = kb.study({}, {}, {}, {}, {})
        self.assertEqual(r['stocks'], 0)
        self.assertIn('No data', kb.report(r))


if __name__ == '__main__':
    unittest.main()
