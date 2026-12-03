"""Protect the CGI and dLocal valuation boundaries using the published registry."""
import unittest
from datetime import datetime

import live_analysis as live
import source_review


NOW = datetime.fromisoformat('2026-12-03T09:30:00+00:00')


class CrossBorderAuditPackets(unittest.TestCase):
    def test_cgi_uses_all_economic_shares_and_total_reinvestment_in_cad(self):
        entry = source_review.load()['entries'].get('GIB', {})
        packet = entry.get('valuation', {}).get('financial_packet')
        fact = live.prefer_primary(dict(schema=live.VERSION, symbol='GIB-A.TO',
            financial_period='2026-09-30', currency='CAD', financial_currency='CAD',
            basis='TTM', beta=1., inputs=dict(shares=179986706,fcf=2211894000)),
            packet, as_of=NOW)
        self.assertEqual(fact['basis'], 'FY')
        self.assertEqual(fact['inputs']['shares'], 204_052_739)
        self.assertEqual(fact['inputs']['cash'], 493_857_000)
        result = live.calculate(fact, risk_free=.04, mrp=.05, as_of=NOW)
        self.assertEqual(result['parameters']['currency_factor'], 1.)
        self.assertEqual(result['inputs']['valuation_fcf'], 1_850_638_000)

    def test_new_provider_quarter_cannot_reintroduce_cgi_listed_class_only(self):
        packet = source_review.load()['entries']['GIB']['valuation']['financial_packet']
        provider = dict(schema=live.VERSION, symbol='GIB-A.TO', financial_period='2026-12-31',
                        currency='CAD', financial_currency='CAD', basis='TTM', beta=1.,
                        shares_basis='YAHOO_CURRENT_SNAPSHOT_UNDATED',
                        inputs=dict(shares=180_000_000,fcf=2_000_000_000))
        cutoff = datetime.fromisoformat('2027-02-01T10:00:00+00:00')
        fact = live.prefer_primary(provider, packet, as_of=cutoff)
        self.assertEqual(fact['financial_period'], '2026-12-31')
        self.assertEqual(fact['inputs']['fcf'], 2_000_000_000)
        self.assertIsNone(fact['inputs']['shares'])
        self.assertEqual(fact['shares_basis'], 'ISSUER_ALL_CLASSES_REFRESH_REQUIRED')
        self.assertIsNone(live.calculate(fact, risk_free=.04, mrp=.05,
                                         as_of=cutoff)['valuation']['ngv_per_share'])

    def test_dlo_keeps_reported_facts_but_blocks_invalid_merchant_cash_valuation(self):
        valuation = source_review.load()['entries']['DLO']['valuation']
        before = datetime.fromisoformat('2026-12-02T23:59:59+00:00')
        self.assertFalse(source_review.valuation_input_conflicts(valuation, as_of=before))
        conflicts = source_review.valuation_input_conflicts(valuation, as_of=NOW)
        self.assertEqual([x['code'] for x in conflicts], ['MERCHANT_FUNDS_IN_VALUATION'])
        facts = dict(symbol='DLO', financial_period='2026-09-30', basis='TTM',
                     currency='USD', financial_currency='USD', beta=1.,
                     inputs=dict(shares=286_469_957, fcf=449_026_000),
                     valuation_input_conflicts=conflicts)
        result = live.calculate(facts, risk_free=.04, mrp=.05, as_of=NOW)
        self.assertEqual(result['inputs']['fcf'], 449_026_000)
        self.assertIsNone(result['inputs']['valuation_fcf'])
        self.assertIsNone(result['valuation']['ngv_per_share'])
        self.assertIsNone(result['valuation']['dcf_per_share'])
