"""Regime nowcast study (no network)."""
import unittest

import numpy as np
import pandas as pd

import macro
import regime_nowcast_study as rn


class Nowcast(unittest.TestCase):
    def test_classify_matches_the_live_classifier(self):
        sig = dict(cpi_yoy=3.95, cpi_yoy_3m_change=0.65, unemployment_gap=0.0, unemployment_12m_change=-0.22,
                   payrolls_3m_avg_thousands=137.)
        live = macro.classify(-2.4, 0.0, sig)['regime']
        mine = rn._classify(-2.4, 0.0, dict(cpi_level=macro._clip((3.95 - 2.5) / 1.5), cpi_trend=1.0,
                                            labour=macro.labour_signal(0.0, -0.22), payrolls=1.0))
        self.assertEqual((live, mine), ('INFLATION', 'INFLATION'))

    def test_fit_recovers_a_linear_signal_and_clips(self):
        rng = np.random.default_rng(0)
        X = rng.normal(size=(200, 3))
        y = np.clip(0.3 * X[:, 0] - 0.2 * X[:, 2], -1, 1)
        model = rn.fit(X, y, ridge=0.01)
        self.assertLess(np.abs(model(X) - y).mean(), 0.02)
        self.assertLessEqual(model(np.array([[50., 0, 0]]))[0], 1.0)

    def test_official_signals_only_use_data_up_to_the_month(self):
        months = pd.date_range('2010-01-01', '2012-12-01', freq='MS')
        rows = [dict(date=str(m.date()), value=100 * 1.002 ** i) for i, m in enumerate(months)]
        sig = rn.official_signals(dict(cpi=rows, unemployment=[], payrolls=[]), [months[20], months[30]])
        self.assertAlmostEqual(sig[months[20]]['cpi_level'], macro._clip((100 * (1.002 ** 12 - 1) - 2.5) / 1.5), places=2)  # the live code rounds y/y to 0.01pp
        self.assertNotIn('labour', sig[months[20]])

    def test_study_runs_end_to_end(self):
        idx = pd.date_range('2003-06-01', '2025-12-01', freq='MS')
        rng = np.random.default_rng(1)
        feat = pd.DataFrame(rng.normal(size=(len(idx), 12)), index=idx,
                            columns=['copper', 'oil', 'gold', 'spx', 'rates', 'breakeven', 'cu_au', 'staffing',
                                     'transports', 'consumer', 'g_market', 'i_market'])
        official = {m: dict(cpi_level=float(np.tanh(feat.loc[m, 'oil'])), cpi_trend=0.1, labour=0.2,
                            payrolls=float(np.tanh(feat.loc[m, 'staffing']))) for m in idx}
        r = rn.study(feat, official)
        self.assertGreater(r['quality']['cpi_level']['r'], 0.8)
        self.assertIn('Verdict', rn.report(r))


if __name__ == '__main__':
    unittest.main()
