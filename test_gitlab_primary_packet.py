"""Reproduce the stale July GTLB row through the production refresh boundary."""
import copy
import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import engine


class GitLabPrimaryPacket(unittest.TestCase):
    def test_october_issuer_facts_replace_july_vendor_period_not_the_market_quote(self):
        cutoff = datetime.fromisoformat('2026-12-03T08:59:00+00:00')
        quote_time = '2026-12-02T21:00:00+00:00'
        row = dict(copy.deepcopy(engine.DATA['GTLB']), price=53.71,
                   quote_observed_at=quote_time)
        vendor = dict(schema=engine.LIVE_ANALYSIS.VERSION, symbol='GTLB', currency='USD',
                      financial_currency='USD', financial_period='2026-07-31',
                      period_ends=['2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'],
                      basis='TTM', fetched_at='2026-12-02T22:00:00+00:00', beta=1., inputs={'shares': 165_500_000, 'fcf': 224_000_000})

        def offline(_):
            raise OSError('fixture: provider unavailable')

        with tempfile.TemporaryDirectory() as tmp, patch.object(engine, 'DATA', {'GTLB': row}), \
             patch.object(engine.WACC, 'resolve_risk_free', return_value=4.):
            cache = Path(tmp) / 'facts.json'
            cache.write_text(json.dumps({'schema': engine.LIVE_ANALYSIS.VERSION,
                                         'entries': {'GTLB': vendor}}), encoding='utf-8')
            engine.refresh_dynamic_analysis(cache_path=cache, as_of=cutoff, ticker_factory=offline)

        result = row['dynamic_analysis']
        self.assertEqual(result['financial_period'], '2026-10-31')
        self.assertEqual(result['data_status'], 'PRIMARY_INPUTS')
        self.assertEqual(result['inputs']['shares'], 166_293_000)
        self.assertEqual(result['inputs']['operating_cash_flow'], 255_371_000)
        self.assertEqual(result['inputs']['fcf'], 248_697_000)
        self.assertEqual(result['inputs']['stock_based_compensation'], 255_427_000)
        self.assertEqual(result['inputs']['valuation_fcf'], -6_730_000)
        self.assertIsNone(result['valuation']['ngv_per_share'])
        self.assertEqual((row['price'], row['quote_observed_at']), (53.71, quote_time))
