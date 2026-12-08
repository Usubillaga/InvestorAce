"""Stock snapshot card: DCF arithmetic, signal from the build, honest 'not yet scored' (no network)."""
import json
import unittest
from datetime import datetime, timezone
from html.parser import HTMLParser

import stock_snapshot as ss

NOW = datetime(2026, 12, 8, 19, 45, tzinfo=timezone.utc)


def build(**rows):
    snap = {'_evidence': {'captured_at': '2026-12-08T17:45:47+00:00'}}
    snap.update(rows)
    return snap


def adobe_row():
    return {'score': 8.5, 'opportunity': {
        'label': 'Buy', 'score': 8.3032, 'review_status': 'REVIEW_REQUIRED', 'price': 219.38,
        'quote_observed_at': '2026-12-08T17:35:29+00:00',
        'price_thresholds': {'buy': 366.513, 'strong_buy': 184.813}}}


def facts(ticker='ADBE', fcf=21.89, growth=0., discount=.105, terminal=.02):
    return dict(ticker=ticker, name=ticker, exchange='NASDAQ', currency='USD', price=200., price_note='close',
                period='Q3', rows=[dict(metric='Revenue <x>', value='$1', change='+1%', tone='pos')],
                guidance=['g1', 'g2'], dcf=dict(fcf_share=fcf, growth=growth, discount=discount, terminal=terminal,
                                                 basis='owner FCF'), watch='w', sources='s')


class Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.text = []

    def handle_data(self, data):
        self.text.append(data)


class SnapshotTests(unittest.TestCase):
    def test_dcf_matches_the_published_adobe_and_wolters_kluwer_cards(self):
        self.assertAlmostEqual(ss.dcf(21.89, 0., .105, .02), 241.4, delta=0.05)
        self.assertAlmostEqual(ss.dcf(5.96, .04, .09, .025), 100.2, delta=0.1)
        with self.assertRaises(ValueError):
            ss.dcf(1, 0, .02, .02)

    def test_signal_comes_from_the_build_and_never_from_the_facts_file(self):
        sig = ss.signal(build(ADBE=adobe_row()), 'ADBE')
        self.assertEqual((sig['label'], round(sig['buy'], 2), sig['legacy_label']), ('Buy', 366.51, 'Strong Buy'))
        html = ss.page([(facts(), sig)], now=NOW, build=build())
        self.assertIn('BUY&nbsp; 8.30 / 10', html)
        self.assertIn('Buy ≤ $366.51', html)
        self.assertIn('$219.38', html)                      # quote of the build, not the facts price
        self.assertIn('Base $241.38', html)
        self.assertIn('15% cushion: ≤ $205', html)           # floored
        self.assertIn('Quote 9.1% below base', html)
        self.assertIn('Revenue &lt;x&gt;', html)

    def test_unscored_ticker_says_so(self):
        self.assertIsNone(ss.signal(build(ADBE=adobe_row()), 'LYB'))
        self.assertIsNone(ss.signal(build(LYB={'opportunity': {'label': None, 'score': None}}), 'LYB'))
        html = ss.page([(facts('LYB'), None)], now=NOW)
        self.assertIn('NOT YET SCORED', html)
        self.assertIn('$200.00', html)

    def test_missing_strong_buy_threshold_and_two_stocks(self):
        row = adobe_row()
        row['opportunity']['price_thresholds']['strong_buy'] = None
        sig = ss.signal(build(WKL=row), 'WKL')
        html = ss.page([(facts(), sig), (facts('WKL'), None)], now=NOW)
        self.assertIn('Strong Buy: no published threshold', html)
        self.assertIn('width:1860px', html)
        self.assertEqual(html.count('class="card"'), 2)
        with self.assertRaises(ValueError):
            ss.page([], now=NOW)

    def test_lyb_facts_file_is_complete_and_reproduces_its_derivation(self):
        lyb = ss.load_facts('LYB')
        self.assertAlmostEqual(lyb['dcf']['fcf_share'], (1800 - 80 * 4 / 3) / 323.24, delta=0.005)
        self.assertTrue(all(u.startswith('https://') for u in lyb['source_urls']))
        parser = Text()
        parser.feed(ss.page([(lyb, ss.signal({}, 'LYB'))], now=NOW))
        text = ' '.join(parser.text)
        self.assertIn('NOT YET SCORED', text)
        self.assertIn('PR #334 PENDING', text)
        for key in ('rows', 'guidance', 'watch', 'sources', 'pending'):
            self.assertTrue(lyb[key])
        json.dumps(lyb)


if __name__ == '__main__':
    unittest.main()
