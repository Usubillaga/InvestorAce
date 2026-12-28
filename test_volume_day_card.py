import unittest

import volume_day_card as vc


def row(**k):
    return {'ticker': 'AAA', 'name': 'A & B', 'member': True, 'date': '2026-12-28', 'side': 'down', 'ratio': 2.4,
            'move': -0.031, 'dollar': 5e7, 'stage': None, 'since': None, 'spx': None, 'rsi': 28.0, 'sigma': -2.2, **k}


class CardTest(unittest.TestCase):
    def setUp(self):
        self.d = {'asof': '2026-12-28', 'made': '2026-12-28T21:40:00+00:00', 'stocks': 10,
                  'days': {'2026-12-18': {'median_ratio': 1.67}, '2026-12-28': {'median_ratio': 0.9}},
                  'rows': [row(), row(ticker='BBB', side='up', move=.05, rsi=75.0, stage=2, date='2026-12-18'),
                           row(ticker='CCC', side='up', move=.05, rsi=75.0, stage=2, member=False, since=.02, spx=.01)]}

    def test_crowded_day_is_left_out(self):
        p = vc.pick(self.d)
        self.assertEqual([len(p[k]) for k in ('down', 'up', 'oversold', 'overbought')], [1, 0, 1, 1])

    def test_card(self):
        cell = {'pos': .52, 'edge': .001}
        study = {'cells': {k: cell for k in ('down|2-3x|all', 'up|2-3x|all', 'up|>3x|all', 'down|2-3x|member')},
                 'any': {'pos': .523}, 'meta': {'stocks': 5729}}
        now = {'now': {'edge': -.0031, 'late': -.0032}}
        t = vc.build(self.d, study, {'cells': {'down|2-3s|rsi': now, 'up|2-3s|rsi': now}})
        for x in ('no determinable', 'Etapa 2', 'A &amp; B', '−3,1 %', '−2,2σ', '18 dic', '+1,0 %', '5.729', '−0,31 %'):
            self.assertIn(x, t)
        self.assertNotIn('BBB', t)


if __name__ == '__main__':
    unittest.main()
