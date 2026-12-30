import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import alpaca_probe as a

NOW = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)


def rows(n=260, close=50.):
    return [dict(t=(NOW - timedelta(days=n - i)).strftime('%Y-%m-%dT05:00:00Z'), c=close) for i in range(n)]


class AlpacaProbeTest(unittest.TestCase):
    def test_pages_are_joined_and_class_shares_translated(self):
        asked = []

        def get(params):
            asked.append(dict(params))
            if 'page_token' in params:
                return {'bars': {'BRK.B': rows()[130:]}, 'next_page_token': None}
            return {'bars': {'BRK.B': rows()[:130]}, 'next_page_token': 'x'}
        got, calls = a.bars(['BRK-B'], NOW, get)
        self.assertEqual((calls, len(got['BRK-B']), asked[0]['symbols']), (2, 260, 'BRK.B'))
        self.assertEqual(asked[0]['end'], '2026-12-30T11:44:00Z')

    def test_verdict_and_no_price_in_the_report(self):
        got, _ = a.bars(['KO', 'PEP'], NOW, lambda p: {'bars': {'KO': rows(), 'PEP': rows()}})
        build = {t: dict(opportunity=dict(price=p, quote_observed_at='2026-12-29T21:00:01+00:00'))
                 for t, p in (('KO', 50.1), ('PEP', 50.0))}
        r = a.judge(['KO', 'PEP'], got, a.stored_quotes(build), NOW)
        self.assertTrue(r['usable'])
        self.assertNotIn('50.', a.report(r, 1).replace('0.5%', ''))
        build['PEP']['opportunity']['price'], build['_meta'] = 60., dict(opportunity='text')
        r = a.judge(['KO', 'PEP', 'NEW'], got, a.stored_quotes(build), NOW)
        self.assertEqual((r['usable'], r['off'], r['missing']), (False, ['PEP'], ['NEW']))

    def test_intraday_quotes_are_not_compared_with_closes(self):
        self.assertEqual(a.stored_quotes({'KO': dict(opportunity=dict(price=1., quote_observed_at='2026-12-29T16:43:25+00:00'))}), {})

    def test_last_resort_prices_only_what_everything_else_missed(self):
        import engine as e
        bar = [dict(b, o=49., h=51., l=48., v=1000) for b in rows()]
        asked = []

        def get(params):
            asked.append((params['symbols'], params['adjustment']))
            return {'bars': {s: bar for s in params['symbols'].split(',')}}
        blank = lambda note='no quote', **x: dict(dict(cur='USD', price=None, price_note=note, sanity=(20, 90)), **x)
        data = {'AAA': blank(), 'BBB': blank('fetch failed: YFRateLimitError'), 'CCC': blank(price=10.), 'EUR': blank(cur='EUR'),
                'BAD': blank('REJECTED 5.00 outside 20-90'), 'BAND': blank(sanity=(60, 90))}
        with patch.object(e, 'DATA', data):
            frames = {}
            used = [t for t, d in data.items() if e.last_resort_price(t, d, frames, NOW, get)]
            self.assertEqual((used, asked), (['AAA', 'BBB'], [('AAA,BAND,BBB', 'all')]))
            self.assertEqual((data['AAA']['price'], data['AAA']['quote_time_status']), (50., 'DAILY_CLOSE'))
            self.assertEqual(data['AAA']['quote_observed_at'][:10], '2026-12-29')
            self.assertIn('Alpaca', data['AAA']['price_note'])
            self.assertEqual((data['CCC']['price'], data['BAND']['price']), (10., None))
            late = blank()
            self.assertFalse(e.last_resort_price('AAA', late, dict(frames), NOW + timedelta(days=6), get))
            with patch.dict('os.environ', {'ALPACA_KEY_ID': '', 'ALPACA_SECRET_KEY': ''}):      # no keys: off
                self.assertFalse(e.last_resort_price('AAA', blank(), {}, NOW))


if __name__ == '__main__':
    unittest.main()
