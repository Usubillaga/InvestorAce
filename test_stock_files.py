"""Per-stock downloads: every card and report in earnings/ is offered with its formats (no network)."""
import tempfile
import unittest
from pathlib import Path

import opportunity_view
import stock_files
import weekly_research


class StockFilesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name) / 'earnings'
        self.folder.mkdir()
        for name in ('lulu-scorecard-2026-12-08.png', 'lulu-scorecard-2026-12-08.pdf',
                     'lulu-scorecard-2026-12-08.html', 'lulu-q3-fy2026-call.html', 'lulu-q3-fy2026-call.png',
                     'aaoi-resumen-2026-12-07.png', 'aaoi-resumen-2026-12-07.pdf', 'aaoi-resumen-2026-12-07.json',
                     'CRM_FY27-Q3_earnings-infographic.pdf', 'antero-q3-2026.html',
                     'jd-bidu-review-2026-11-25.json', 'jd-deep-dive-2026-11-25.html'):
            (self.folder / name).write_bytes(b'<html><head><title>x</title></head></html>')

    def tearDown(self):
        self.tmp.cleanup()

    def test_one_item_per_card_with_all_its_formats(self):
        lulu = stock_files.for_ticker('LULU', self.folder)
        self.assertEqual([(i['kind'], sorted(i['formats'])) for i in lulu],
                         [('Scorecard', ['html', 'pdf', 'png']), ('Earnings call', ['html', 'png'])])
        aaoi, = stock_files.for_ticker('aaoi', self.folder)          # json is data, not a download format
        self.assertEqual((aaoi['kind'], sorted(aaoi['formats'])), ('Resumen (ES)', ['pdf', 'png']))
        self.assertEqual(stock_files.for_ticker('CRM', self.folder)[0]['kind'], 'Earnings infographic')
        self.assertEqual(stock_files.for_ticker('AR', self.folder)[0]['stem'], 'antero-q3-2026')
        self.assertEqual(stock_files.for_ticker('BIDU', self.folder), [])   # the BIDU review has no page
        self.assertEqual([i['stem'] for i in stock_files.for_ticker('JD', self.folder)], ['jd-deep-dive-2026-11-25'])

    def test_panel_links_and_downloads(self):
        html = stock_files.panel('LULU', self.folder)
        self.assertIn('href="earnings/lulu-scorecard-2026-12-08.png" download="lulu-scorecard-2026-12-08.png"', html)
        self.assertIn('href="earnings/lulu-scorecard-2026-12-08.pdf" download=', html)
        self.assertIn('href="earnings/lulu-scorecard-2026-12-08.html">Open</a>', html)
        self.assertEqual(stock_files.panel('ZZZ', self.folder), '')

    def test_repository_cards_reach_the_evaluation_panel(self):
        # Every PNG built so far belongs to an item that the site publishes.
        names = {n for i in stock_files.items() for n in i['formats'].values()}
        for png in stock_files.FOLDER.glob('*.png'):
            self.assertIn(png.name, names)
        self.assertIn('lulu-scorecard-2026-12-08.png', stock_files.panel('LULU'))
        self.assertIn('opportunity-downloads', opportunity_view.CSS)

    def test_index_lists_image_only_cards_and_png_downloads(self):
        ((_, html),) = weekly_research.earnings_index(self.folder)
        self.assertIn('AAOI · Resumen (ES) · 2026-12-07', html)
        self.assertIn('href="earnings/aaoi-resumen-2026-12-07.png" download=', html)
        self.assertIn('href="earnings/lulu-q3-fy2026-call.png" download=', html)
        # Each card is shown as a lazy-loaded image that opens the full PNG.
        self.assertIn('<img src="earnings/aaoi-resumen-2026-12-07.png" loading="lazy"', html)
        self.assertEqual(html.count('<img '), html.count('download="') - html.count('.pdf" download='))

    def test_german_summary_cards_get_their_own_kind(self):
        self.assertEqual(stock_files._kind('tka-zusammenfassung-2026-12-10'), 'Zusammenfassung (DE)')


class BuyGapTests(unittest.TestCase):
    def test_live_quote_is_used_only_in_the_card_currency(self):
        import json
        with tempfile.TemporaryDirectory() as tmp:
            val = {'shares_m': 100, 'scenarios': [{'name': 'Base', 'fcf_bn': 1.0, 'rate': 0.1}]}   # Buy = 80
            Path(tmp, 'XX.json').write_text(json.dumps({'ticker': 'XX', 'currency': 'GBP', 'price': 100.0, 'valuation': val}))
            card = stock_files.buy_gap('XX', tmp)
            self.assertEqual((card['price'], card['live']), (100.0, False))
            pence = stock_files.buy_gap('XX', tmp, (7000.0, '2026-12-24 20:34 UTC', 'GBp'))
            self.assertEqual((pence['price'], pence['live'], pence['asof']), (70.0, True, '2026-12-24 20:34 UTC'))
            self.assertAlmostEqual(pence['ratio'], 70 / 80)
            other = stock_files.buy_gap('XX', tmp, (90.0, 'ts', 'USD'))
            self.assertEqual((other['price'], other['live']), (100.0, False))


if __name__ == '__main__':
    unittest.main()
