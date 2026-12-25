import unittest

import leading_indicators_backtest as b


class LeadingTest(unittest.TestCase):
    def test_change_3m(self):
        s = {b.shift('2020-12', k): 100.0 for k in range(12, 15)}
        s.update({b.shift('2020-12', k): 90.0 for k in range(3)})
        self.assertAlmostEqual(b.change_3m(s, '2020-12'), -10)
        self.assertIsNone(b.change_3m(s, '2021-01'))

    def test_episodes(self):
        sig = {'2020-01': False, '2020-02': True, '2020-03': True, '2020-04': False, '2020-05': True}
        self.assertEqual(b.episodes(sig), ['2020-02', '2020-05'])

    def test_recession_record(self):
        months = [b.shift('2012-12', k) for k in range(144, -1, -1)]  # 2001-01 .. 2012-12
        rec = {m: 0 for m in months}
        for m in ('2008-01', '2008-02'):
            rec[m] = 1
        sig = {m: m in ('2007-06', '2007-07', '2004-01') for m in months}
        leads, false, open_now = b.recession_record(sig, rec)
        self.assertEqual(leads, {'2008-01': 7})
        self.assertEqual(false, ['2004-01'])
        self.assertEqual(open_now, [])

    def test_build_runs_on_repo_data(self):
        signals = b.build(b.load())
        self.assertEqual(len(signals), 7)
        self.assertEqual(max(signals['F NFCI above 0']), b.LAST_MONTH)


if __name__ == '__main__':
    unittest.main()
