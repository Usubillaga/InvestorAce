import unittest
from datetime import datetime, timedelta, timezone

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


if __name__ == '__main__':
    unittest.main()
