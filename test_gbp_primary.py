"""A London pence quote may use an issuer packet whose statements are in pounds."""
import copy
import unittest
from datetime import datetime, timezone

import live_analysis
import source_review

NOW = datetime(2026, 12, 9, 20, tzinfo=timezone.utc)


class PencePrimaryPacket(unittest.TestCase):
    def setUp(self):
        self.packet = source_review.load()['entries']['GAW']['valuation']['financial_packet']
        self.provider = dict(schema=live_analysis.VERSION, symbol='GAW.L', inputs={}, currency='GBp')

    def test_gbp_statements_accepted_for_gbp_pence_quote(self):
        facts = live_analysis.prefer_primary(self.provider, self.packet, as_of=NOW)
        self.assertTrue(facts['primary_current'])
        self.assertEqual(facts['inputs']['fcf'], 205100000)
        self.assertEqual(facts['inputs']['shares'], 33093000)

    def test_pence_factor_values_per_share_in_pence(self):
        facts = live_analysis.prefer_primary(self.provider, self.packet, as_of=NOW)
        out = live_analysis.calculate(dict(facts, beta=0.9),
                                      quote=dict(price=14930.0, observed_at='2026-12-09T16:30:00+00:00'),
                                      risk_free=0.05, mrp=0.05, as_of=NOW, cushion_tolerance=0.15)
        self.assertAlmostEqual(out['metrics']['market_cap'], 14930.0 / 100 * 33093000)
        self.assertAlmostEqual(out['metrics']['fcf_yield_pct'], (205.1e6 - 4.0e6) / (149.30 * 33093000) * 100, places=6)  # stock pay deducted

    def test_other_currency_mismatch_still_rejected(self):
        packet = copy.deepcopy(self.packet)
        packet['financial_currency'] = 'EUR'
        with self.assertRaises(ValueError):
            live_analysis.prefer_primary(self.provider, packet, as_of=NOW)


if __name__ == '__main__':
    unittest.main()
