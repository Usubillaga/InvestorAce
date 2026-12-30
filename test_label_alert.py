import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import label_alert as la


def rec(label='Buy', score=7.2, price=25.0, t='BIRK'):
    return {'_portfolio': {}, t: {'price': price, 'opportunity': {'label': label, 'score': score, 'price_thresholds': {'buy': 28.5}}}}


def run(day):
    return f'202612{day:02d}T120000000000-' + 'a' * 32


FACTS = {'per_eur': {'USD': 1.25}, 'rows': {'BIRK': {'cur': 'USD', 'stage': 4, 'name': 'Birkenstock | Holding'}}}


class LabelAlertTest(unittest.TestCase):
    def play(self, *records):
        state, told = {}, []
        for i, r in enumerate(records, 1):
            state, events = la.step(state, run(i), r)
            told.append([(e['ticker'], e['kind']) for e in events])
        return state, told

    def test_a_stock_around_the_limit_is_told_once(self):
        _, told = self.play(rec('Hold Positive', 6.8, 32.5), rec(), rec('Hold Positive', 6.95), rec('Buy', 7.0), rec('Hold Positive', 6.85), rec())
        self.assertEqual(told, [[], [('BIRK', 'new')], [], [], [], []])

    def test_a_clear_loss_is_told_and_missing_inputs_are_not(self):
        state, told = self.play(rec(), rec(None, None), {}, rec('Hold Positive', 6.7), rec())
        self.assertEqual(told, [[('BIRK', 'new')], [], [], [('BIRK', 'gone')], [('BIRK', 'new')]])
        self.assertEqual(state['stocks']['BIRK']['day'], '2026-12-05')

    def test_strong_buy_up_is_told_and_down_to_buy_is_not(self):
        _, told = self.play(rec(), rec('Strong Buy', 8.6), rec('Buy', 8.0), rec('Buy', 8.0), rec('Hold Negative', 4.0))
        self.assertEqual(told, [[('BIRK', 'new')], [('BIRK', 'new')], [], [], [('BIRK', 'gone')]])

    def test_message_has_three_languages_the_crash_and_the_stage(self):
        state, _ = la.step({}, run(9), rec('Hold Positive', 6.8, 32.5))
        _, events = la.step(state, run(10), rec())
        text = la.message(events, FACTS, '2026-12-10')
        self.assertIn('25,00 $ (20,00 €)', text)
        self.assertIn('cae un 23 %', text)
        self.assertIn('4, en caída', text)
        self.assertIn('Birkenstock   Holding', text)
        self.assertEqual(text.count('<details>'), 2)
        self.assertEqual(la.message([], FACTS, '2026-12-10'), '')
        self.assertEqual({frozenset(w) for w in la.WORDS.values()}, {frozenset(la.WORDS['es'])})

    def test_the_same_build_is_read_once(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            la.save(root, la.step({}, run(9), rec('Hold Positive', 6.8, 32.5))[0])
            build = {'manifest': {'run_id': run(10)}, 'record': rec()}
            with patch('evidence.current_build', return_value=build), patch('builtins.print'):
                la.main(root)
                self.assertTrue((root / 'label-message.txt').read_text(encoding='utf-8'))
                la.main(root)
            self.assertFalse((root / 'label-message.txt').exists())
            log = (root / 'label-alert' / 'log.jsonl').read_text(encoding='utf-8').splitlines()
            self.assertEqual([json.loads(x)['ticker'] for x in log], ['BIRK'])

    def test_a_missing_state_is_an_error_and_not_a_flood(self):
        with tempfile.TemporaryDirectory() as d, self.assertRaises(SystemExit):
            la.main(d)


if __name__ == '__main__':
    unittest.main()
