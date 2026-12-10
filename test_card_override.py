import json
import tempfile
import unittest
from pathlib import Path

import card_override as C


def notes(**objections):
    return {'schema_version': 1, 'entries': {t: {'objections': o} for t, o in objections.items()}}


OPEN = [{'id': 'X-SCORECARD', 'severity': 'major', 'status': 'open', 'message': 'm'}]


class CardOverrideTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / 'scorecards').mkdir()
        for ticker, score in (('PYPL', 6.2), ('GDDY', 7.2), ('LYB', 5.3)):
            (self.root / 'scorecards' / f'{ticker}.json').write_text(json.dumps({'ticker': ticker, 'score': score}))
        (self.root / 'scorecards' / 'LYB.es.json').write_text(json.dumps({'ticker': 'LYB', 'score': 9.9}))

    def tearDown(self):
        self.tmp.cleanup()

    def test_only_cards_with_an_open_material_objection_override(self):
        got = C.load(self.root, notes(PYPL=OPEN, GDDY=[], LYB=[dict(OPEN[0], status='verified')]))
        self.assertEqual(got, {'PYPL': {'label': 'Hold Positive', 'score': 6.2, 'objection': 'X-SCORECARD'}})

    def test_minor_objection_and_missing_card_do_not_override(self):
        got = C.load(self.root, notes(PYPL=[dict(OPEN[0], severity='minor')], MU=OPEN))
        self.assertEqual(got, {})

    def test_translated_facts_file_is_ignored(self):
        self.assertEqual(C.load(self.root, notes(LYB=OPEN))['LYB']['score'], 5.3)

    def test_labels_follow_scorecard_bands(self):
        self.assertEqual([C.label(x) for x in (8.5, 7.0, 6.99, 5.5, 3.5, 3.4)],
                         ['Strong Buy', 'Buy', 'Hold Positive', 'Hold Positive', 'Hold Negative', 'Sell'])

    def test_view_shows_card_first_and_model_as_overruled(self):
        html = C.pill({'label': 'Hold Positive', 'score': 6.2}) + C.wrap_model('<span>Buy</span>')
        self.assertLess(html.index('Hold Positive 6.2'), html.index('Model (overruled)'))
        self.assertIn('not tested', html)

    def test_repository_register_overrides_every_objected_model_buy_except_godaddy(self):
        got = C.load()
        self.assertIn('PYPL', got)
        self.assertNotIn('GDDY', got)
        self.assertTrue(all(v['label'] != 'Buy' and v['label'] != 'Strong Buy' for v in got.values()))


if __name__ == '__main__':
    unittest.main()
