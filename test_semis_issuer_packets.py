"""Issuer fiscal dates supersede explicitly declared vendor month-end aliases."""
import unittest
from datetime import datetime

import live_analysis as live
import source_review


class IssuerFiscalDates(unittest.TestCase):
    def packet(self):
        return dict(schema=live.VERSION, symbol='TEST', currency='USD', financial_currency='USD',
                    published_at='2026-11-17T22:00:00+00:00', fetched_at='2026-12-03T08:30:00+00:00',
                    financial_period='2026-10-25', basis='FY', period_ends=['2026-10-25'],
                    inputs=dict(operating_cash_flow=90, capex=10, fcf=80, shares=5),
                    source_urls=['https://example.com/issuer-report'],
                    fiscal_period_aliases={'2026-10-31': '2026-10-25', '2025-10-31': '2025-10-26'},
                    annual_fcf_series=[dict(period='2026-10-25',value=80),dict(period='2025-10-26',value=40)])

    def provider(self, period='2026-10-31'):
        return dict(schema=live.VERSION, symbol='TEST', currency='USD', financial_currency='USD',
                    financial_period=period, basis='FY', period_ends=[period], quote_price=12,
                    inputs=dict(fcf=85,shares=5),
                    annual_fcf_series=[dict(period='2026-10-31',value=85),
                                       dict(period='2025-10-31',value=45),
                                       dict(period='2024-10-31',value=30)])

    def test_explicit_alias_cannot_outvote_issuer_or_duplicate_the_annual_series(self):
        result = live.prefer_primary(self.provider(), self.packet(),
                                    as_of=datetime.fromisoformat('2026-12-03T09:30:00+00:00'))
        self.assertEqual(result['financial_period'], '2026-10-25')
        self.assertEqual(result['inputs']['fcf'], 80)
        self.assertEqual([x['period'] for x in result['annual_fcf_series']],
                         ['2026-10-25', '2025-10-26', '2024-10-31'])
        self.assertEqual(result['annual_fcf_growth_pct'], 100.)
        self.assertEqual(result['quote_price'], 12)

    def test_newer_period_and_unavailable_packet_do_not_overwrite_current_facts(self):
        packet = self.packet()
        provider = self.provider('2027-01-31')
        cutoff = datetime.fromisoformat('2027-03-01T10:00:00+00:00')
        self.assertEqual(live.prefer_primary(provider, packet, as_of=cutoff)['financial_period'],
                         '2027-01-31')
        self.assertEqual(live.prefer_primary(provider, packet,
            as_of=datetime.fromisoformat('2026-11-20T12:00:00+00:00')), provider)

    def test_alias_cannot_be_used_to_relabel_an_unrelated_fiscal_period(self):
        packet = self.packet()
        packet['fiscal_period_aliases'] = {'2026-11-30': '2026-10-25'}
        with self.assertRaisesRegex(ValueError, 'Invalid fiscal period alias'):
            live.prefer_primary(self.provider(), packet,
                as_of=datetime.fromisoformat('2026-12-03T09:30:00+00:00'))

    def test_source_backed_semiconductor_rows_replace_july_inputs(self):
        reviews = source_review.load()['entries']
        expected = {'NVDA': (148_572_000_000, 140_897_000_000),
                    'AMAT': (6_196_000_000, 5_477_000_000)}
        for symbol, (fcf, after_sbc) in expected.items():
            with self.subTest(symbol=symbol):
                packet = reviews[symbol]['valuation']['financial_packet']
                provider = dict(self.provider('2026-07-31'),symbol=symbol,
                                annual_fcf_series=[])
                cutoff = datetime.fromisoformat('2026-12-03T09:30:00+00:00')
                facts = live.prefer_primary(provider, packet, as_of=cutoff)
                self.assertEqual(facts['financial_period'], '2026-10-25')
                self.assertTrue(facts['primary_current'])
                self.assertEqual(facts['inputs']['fcf'], fcf)
                self.assertEqual(live.calculate(facts, risk_free=.04, mrp=.05,
                    as_of=cutoff)['inputs']['valuation_fcf'], after_sbc)
