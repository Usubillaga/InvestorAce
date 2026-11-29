"""Keep the new source checks diagnostic and distributions tied to their class."""
import copy
import json
from pathlib import Path
import unittest
import source_review

ROOT = Path(__file__).parent


class November29Sources(unittest.TestCase):
    def setUp(self):
        # Pin this dated batch; later legitimate source reviews must remain possible.
        packet = json.loads((ROOT / 'docs/analysis/issuer-events-20261129/packet.json').read_text())
        self.doc = source_review.load()
        self.doc['entries'].update(copy.deepcopy(packet['register_entries']))
        self.doc = source_review.load(json.dumps(self.doc))
        self.m = {t: self.doc['entries'][t]['monitoring'] for t in ('ORCL', 'SNDK', 'JEQE')}

    def test_payable_passage_does_not_confirm_payment(self):
        for t in ('ORCL', 'JEQE'):
            for event in self.m[t]['payment_events']:
                self.assertIsNone(event['actual_payment_date'])
                changed = copy.deepcopy(self.doc)
                changed['entries'][t]['monitoring']['payment_events'][0]['status'] = 'PAYMENT_CONFIRMED'
                with self.assertRaises(ValueError):
                    source_review.load(json.dumps(changed))
        common, preferred = self.m['ORCL']['payment_events']
        self.assertEqual((common['kind'], common['amount']), ('common', .5))
        self.assertEqual((preferred['kind'], preferred['amount']), ('preferred', 1625))
        self.assertEqual(preferred['depositary_amount_derived'], 0.8125)
        self.assertEqual(self.m['JEQE']['payment_events'][0]['kind'], 'fund')
        self.assertEqual(self.m['JEQE']['insider_status'], 'NOT_APPLICABLE')

    def test_quarter_arithmetic_and_split_have_explicit_limits(self):
        paid = self.m['SNDK']['payments']
        self.assertEqual(paid['operating_cash_flow'] - paid['cash_ppe'], 6309)
        self.assertEqual(142289365 * 8, 1138314920)
        self.assertNotIn('financial_packet', self.doc['entries']['SNDK']['valuation'])
        sample = self.doc['entries']['SNDK']['insider']
        self.assertFalse(sample['coverage']['complete'])
        self.assertEqual(sample['transactions'][0]['code'], 'F')
        self.assertIsNone(sample['transactions'][0]['ten_b5_1'])

    def test_entry_dates_are_not_refreshed_by_global_envelope(self):
        prior = {t: source_review.entry_dates(row, self.doc)
                 for t, row in self.doc['entries'].items()}
        changed = copy.deepcopy(self.doc)
        changed['as_of'] = '2099-01-01'
        for ticker, dates in prior.items():
            self.assertEqual(source_review.entry_dates(changed['entries'][ticker], changed), dates)
