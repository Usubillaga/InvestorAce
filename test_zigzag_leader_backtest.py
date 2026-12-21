"""Zig-zag + leadership back test (no network)."""
import unittest

import numpy as np
import pandas as pd

import zigzag_leader_backtest as zb


def base():
    # 20 weeks: run to 100, pull back to 80, retest ~99, higher low 86, retest ~99.5, tight finish 93-99
    high = [96, 100, 98, 92, 88, 90, 95, 99, 97, 93, 91, 94, 98.5, 99.5, 97, 96, 98, 99, 98, 99]
    low = [90, 95, 90, 84, 80, 82, 88, 93, 90, 87, 86, 88, 93, 95, 93, 93, 94, 95, 95, 96]
    return np.array(high, float), np.array(low, float)


class ZigZagTests(unittest.TestCase):
    def test_mature_base_breaks_out(self):
        h, l = base()
        self.assertTrue(zb.zigzag(h, l, 101.0))

    def test_no_breakout_or_wrong_shape_fails(self):
        h, l = base()
        self.assertFalse(zb.zigzag(h, l, 99.0))                       # close below the base high
        flat_h, flat_l = np.full(20, 100.0), np.full(20, 99.0)
        self.assertFalse(zb.zigzag(flat_h, flat_l, 101.0))            # too shallow
        wide_l = l.copy()
        wide_l[-3] = 70.0
        self.assertFalse(zb.zigzag(h, wide_l, 101.0))                 # late range wider: no compression
        self.assertFalse(zb.zigzag(h[:-1], l[:-1], 101.0))            # wrong length

    def test_leadership_flags_top_sector_and_top_stock(self):
        idx = pd.date_range('2015-01-02', periods=40, freq='W-FRI')
        data, sectors = {}, {}
        for k in range(4):
            for j in range(10):
                drift = 0.01 * (k + 1) + 0.001 * j
                data[f'S{k}{j}'] = 100 * np.cumprod(np.full(40, 1 + drift))
                sectors[f'S{k}{j}'] = f'Sec{k}'
        closes = pd.DataFrame(data, index=idx)
        lead_sector, leader = zb.sector_leadership(closes, sectors)
        last = idx[-1]
        self.assertFalse(lead_sector.loc[last, 'S00'])                # weakest sector is not in the top 3
        self.assertTrue(lead_sector.loc[last, 'S39'])
        self.assertTrue(leader.loc[last, 'S39'])                      # top of its sector
        self.assertFalse(leader.loc[last, 'S30'])

    def test_study_runs_and_reports(self):
        rng = np.random.default_rng(3)
        idx = pd.date_range('2010-01-01', '2024-12-27', freq='W-FRI')
        weeklies, sectors = {}, {}
        for k in range(3):
            for j in range(12):
                c = 50 * np.exp(np.cumsum(rng.normal(0.003 * (k + 1), 0.04, len(idx))))
                w = pd.DataFrame({'Close': c, 'High': c * 1.03, 'Low': c * 0.97}, index=idx)
                weeklies[f'S{k}{j}'] = w
                sectors[f'S{k}{j}'] = f'Sec{k}'
        r = zb.study(weeklies, sectors)
        self.assertEqual(set(r['summary']), set(zb.VARIANTS))
        self.assertGreater(r['summary']['C']['signals'], 0)
        text = zb.report(r)
        self.assertIn('Verdict', text)


if __name__ == '__main__':
    unittest.main()
