import json
import unittest
from pathlib import Path
import opportunity_view


class AdobeSignalReview(unittest.TestCase):
    def test_displayed_buy_ceiling_never_rounds_above_computed_boundary(self):
        item = {'price_thresholds': {'price': 100, 'buy': 161.5856877583265,
                                     'strong_buy': 60.005, 'basis': 'PRICE_ONLY_RESCORE'}}
        text = opportunity_view.entry(item)
        self.assertIn('Model threshold: Buy ≤ 161.58', text)
        self.assertIn('Model threshold: Strong Buy ≤ 60.00', text)

    def test_adobe_review_is_dated_and_has_an_open_objection(self):
        root = Path(__file__).parent
        notes = json.loads((root / 'scanner_notes.json').read_text())
        r = notes["entries"]["ADBE"]
        self.assertEqual(r.get('as_of'), '2026-12-03')
        self.assertNotIn('7,88', r['counterargument'])
        self.assertIn('ADBE-NORM', {x["id"] for x in r["objections"] if x["status"] == "open"})
