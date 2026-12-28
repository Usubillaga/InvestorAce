import json
import unittest

import numpy as np
import pandas as pd

import hammer_volume_study as hv


def frame(n=600, seed=1):
    rng = np.random.default_rng(seed)
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, n)))
    o = c * (1 + rng.normal(0, 0.003, n))
    h = np.maximum(o, c) * 1.004
    l = np.minimum(o, c) * 0.996
    v = np.full(n, 1e6)
    idx = pd.bdate_range('2005-01-03', periods=n)
    return pd.DataFrame({'Open': o, 'High': h, 'Low': l, 'Close': c, 'Volume': v}, index=idx)


class HammerVolumeTest(unittest.TestCase):
    def test_hammer_shape(self):
        # open 100, close 101 (body 1), low 96 (lower 4), high 101.5 (upper 0.5)
        o, h, l, c, v = (np.array([x]) for x in (100., 101.5, 96., 101., 1.))
        f = hv.features(o, h, l, c, v)
        self.assertTrue(f['hammer'][0])
        f = hv.features(o, np.array([104.]), l, c, v)          # long upper shadow: not a hammer
        self.assertFalse(f['hammer'][0])

    def test_volume_and_decline(self):
        f = frame(60)
        i = 40
        f.iloc[i, f.columns.get_loc('Close')] = f['Close'].iloc[i - 10] * 0.9
        c = f['Close'].iloc[i]
        f.iloc[i, f.columns.get_loc('Open')] = c * 0.99
        f.iloc[i, f.columns.get_loc('High')] = c * 1.001
        f.iloc[i, f.columns.get_loc('Low')] = c * 0.95
        f.iloc[i, f.columns.get_loc('Volume')] = 3e6
        o, h, l, c, v = (f[k].to_numpy(float) for k in ('Open', 'High', 'Low', 'Close', 'Volume'))
        flags = hv.features(o, h, l, c, v)
        self.assertTrue(flags['main'][i])
        self.assertTrue(flags['main_vol2'][i])

    def test_download_one_ticker_with_multiindex(self):
        f = frame(30)
        raw = pd.concat({'^GSPC': f}, axis=1)                   # what yfinance returns for one ticker
        out = hv.download(['^GSPC'], fetch=lambda b: (raw, False), sleep=lambda s: None)
        self.assertEqual(list(out), ['^GSPC'])
        self.assertEqual(len(out['^GSPC']), 30)
        flat = hv.download(['X'], fetch=lambda b: (f, False), sleep=lambda s: None)
        self.assertEqual(len(flat['X']), 30)

    def test_rise_stops_below_hammer_low(self):
        o = np.array([10, 10, 10, 10, 10, 10.])
        l = np.array([9, 9, 9, 9, 9, 9.])
        c = np.array([10, 11, 12, 8.5, 13, 13.])
        gain, peak, held, stopped = hv.rise(o, l, c, 0, cap=5)
        self.assertAlmostEqual(gain, 0.2)
        self.assertEqual((peak, held, stopped), (2, 3, True))

    def test_study_and_report(self):
        frames = {f'S{i}': frame(seed=i) for i in range(4)}
        idx = frame(seed=99)
        for t, f in frames.items():                            # plant hammers on high volume after falls
            for i in range(250, 560, 37):
                c = f['Close'].iloc[i - 10] * 0.9
                f.iloc[i, :4] = [c * 0.99, c * 1.001, c * 0.95, c]
                f.iloc[i, 4] = 4e6
        members = pd.DataFrame(True, index=idx.index, columns=list(frames))
        r = hv.study(frames, idx, members, start=pd.Timestamp('2005-06-01'), split=pd.Timestamp('2006-06-01'))
        self.assertGreater(r['variants']['main']['n'], 0)
        self.assertIn('rise', r['variants']['main'])
        json.dumps(r, allow_nan=False, default=float)
        text = hv.report(r, {'asof': '2007-04-01', 'stocks': 4, 'missing': 0})
        self.assertIn('Main signal', text)
        self.assertIn('Verdict', text)
        rt = hv.study(frames, idx, members, start=pd.Timestamp('2005-06-01'), split=pd.Timestamp('2006-06-01'),
                      trend=True)
        self.assertNotIn('main_sma200', rt['variants'])
        self.assertLessEqual(rt['baseline']['all'][20]['n'], r['baseline']['all'][20]['n'])
        self.assertIn('above their SMA 200', hv.report(rt, {'asof': '2007-04-01', 'stocks': 4, 'missing': 0,
                                                             'trend': True}))


if __name__ == '__main__':
    unittest.main()
