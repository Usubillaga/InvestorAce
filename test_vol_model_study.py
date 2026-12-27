import unittest

import numpy as np
import pandas as pd

import vol_model_study as vm


def synthetic(n_sym=9, weeks=1100, seed=3):
    rng = np.random.default_rng(seed)
    idx = pd.date_range('1995-01-06', periods=weeks, freq='W-FRI')
    out, daily = {}, {}
    for k in range(n_sym):
        vol = 0.02 + 0.01 * k
        s2, r = vol ** 2, []
        for _ in range(weeks):                       # GARCH-like clustering
            s2 = vol ** 2 * 0.1 + 0.1 * (r[-1] ** 2 if r else s2) + 0.8 * s2
            r.append(rng.normal(0, np.sqrt(s2)))
        out[f'S{k}'] = pd.Series(100 * np.exp(np.cumsum(r)), index=idx)
        didx = pd.bdate_range(idx[0] - pd.Timedelta(days=4), idx[-1])
        dr = rng.normal(0, vol / np.sqrt(5), len(didx))
        daily[f'S{k}'] = pd.Series(100 * np.exp(np.cumsum(dr)), index=didx)
    return out, daily


class EstimatorTest(unittest.TestCase):
    def test_ewma_tracks_a_volatility_jump(self):
        r = pd.DataFrame({'a': np.r_[np.full(60, 0.01), np.full(60, 0.05)] * np.tile([1, -1], 60)})
        v = vm.ewma(r)
        self.assertTrue(np.isnan(v['a'].iloc[10]))
        self.assertAlmostEqual(v['a'].iloc[59], 0.01, places=3)
        self.assertGreater(v['a'].iloc[-1], 0.045)

    def test_garch_fit_finds_persistence_and_stays_stationary(self):
        w, _ = synthetic()
        prm = vm.fit_garch(vm.returns_matrix(w), end='2100-01-01')
        self.assertLess(prm['alpha'] + prm['beta'] + prm['gamma'] / 2, 1)
        self.assertGreater(prm['beta'], 0.5)
        self.assertEqual(prm['gamma'], 0.0)

    def test_garch_forecast_between_now_and_long_run(self):
        r = pd.DataFrame({'a': np.r_[np.full(80, 0.01), np.full(5, 0.08)] * np.tile([1, -1], 85)[:85]})
        prm = dict(alpha=0.1, beta=0.85, gamma=0.0)
        v = vm.garch_vol(r, prm)['a']
        lr = np.sqrt(vm.long_run(r)['a'].iloc[-1])
        self.assertGreater(v.iloc[-1], lr)

    def test_har_fit_and_forecast(self):
        _, d = synthetic(n_sym=3, weeks=400)
        rvs = {s: vm.weekly_rv(c) for s, c in d.items()}
        prm = vm.fit_har(rvs)
        self.assertIsNotNone(prm)
        v = vm.har_vol(rvs['S2'], prm)
        self.assertGreater(v.dropna().median(), vm.har_vol(rvs['S0'], prm).dropna().median())


class RunTest(unittest.TestCase):
    def test_run_and_report(self):
        w, d = synthetic()
        r = vm.run(w, d)
        self.assertEqual(r['assets'], 9)
        for n in vm.CANDIDATES:
            self.assertIn(n, r['result'])
            self.assertIn('passes', r['result'][n])
        md = vm.report(r)
        self.assertIn('Volatility models', md)
        self.assertIn('GJR-GARCH', md)


if __name__ == '__main__':
    unittest.main()
