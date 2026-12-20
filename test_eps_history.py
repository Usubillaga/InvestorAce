import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

import eps_history as e
import stock_files

TODAY = date(2026, 12, 20)


def fact(start, end, val, filed, form='10-Q'):
    return dict(start=start, end=end, val=val, filed=filed, form=form)


def facts(*rows, tag='EarningsPerShareDiluted'):
    return {'facts': {'us-gaap': {tag: {'units': {'USD/shares': list(rows)}}}}}


# A fiscal year ending in late January; Q1-Q3 from 10-Qs, the year from the 10-K.
YEAR = [
    fact('2024-01-29', '2024-04-28', 1.00, '2024-05-29'),
    fact('2024-04-29', '2024-07-28', 1.10, '2024-08-28'),
    fact('2024-01-29', '2024-07-28', 2.10, '2024-08-28'),
    fact('2024-07-29', '2024-10-27', 1.20, '2024-11-26'),
    fact('2024-01-29', '2024-10-27', 3.30, '2024-11-26'),
    fact('2024-01-29', '2025-01-26', 4.60, '2025-03-01', '10-K'),
    fact('2025-01-27', '2025-04-27', 1.50, '2025-05-28'),
]


class Quarters(unittest.TestCase):
    def test_three_month_values_and_a_derived_fourth_quarter(self):
        rows, splits = e.quarters(facts(*YEAR), TODAY)
        self.assertEqual(splits, [])
        self.assertEqual([round(r['eps'], 4) for r in rows], [1.0, 1.1, 1.2, 1.3, 1.5])
        self.assertIn('derived', rows[3]['basis'])
        self.assertEqual(rows[3]['end'], date(2025, 1, 26))
        points = e.ttm(rows)
        self.assertEqual([p['ttm'] for p in points], [4.6, 5.1])

    def test_fourth_quarter_from_three_quarters_without_a_nine_month_fact(self):
        rows, _ = e.quarters(facts(*[f for f in YEAR if f['start'] != '2024-01-29' or f['end'] in
                                     ('2024-04-28', '2025-01-26')]), TODAY)
        self.assertAlmostEqual(rows[3]['eps'], 1.3, places=6)
        self.assertIn('three quarters', rows[3]['basis'])

    def test_a_gap_breaks_the_trailing_twelve_months(self):
        rows, _ = e.quarters(facts(*[f for f in YEAR if f['end'] != '2024-07-28']), TODAY)
        self.assertEqual(e.ttm([r for r in rows if r['end'] != date(2024, 7, 28)]), [])

    def test_basic_and_diluted_tag_when_diluted_is_absent(self):
        rows, _ = e.quarters(facts(*YEAR, tag='EarningsPerShareBasicAndDiluted'), TODAY)
        self.assertEqual(len(rows), 5)

    def test_future_filings_are_ignored(self):
        rows, _ = e.quarters(facts(*YEAR, fact('2025-04-28', '2025-07-27', 9.0, '2027-01-05')), TODAY)
        self.assertEqual(len(rows), 5)


class Splits(unittest.TestCase):
    def test_a_restated_period_reveals_the_split_and_older_values_are_divided(self):
        # 4:1 split in June 2025: the Q1 FY26 10-Q restates the year-ago quarter from 1.00 to 0.25.
        restated = YEAR + [fact('2024-01-29', '2024-04-28', 0.25, '2025-08-27'),
                           fact('2025-04-28', '2025-07-27', 0.40, '2025-08-27')]
        rows, splits = e.quarters(facts(*restated), TODAY)
        self.assertEqual(len(splits), 1)
        self.assertEqual(splits[0]['ratio'], 4)
        self.assertEqual(splits[0]['first_post'], date(2025, 8, 27))
        self.assertEqual([round(r['eps'], 4) for r in rows], [0.25, 0.275, 0.3, 0.325, 0.375, 0.4])

    def test_reverse_split(self):
        restated = YEAR + [fact('2024-01-29', '2024-04-28', 10.0, '2025-08-27')]
        _, splits = e.quarters(facts(*restated), TODAY)
        self.assertEqual(splits[0]['ratio'], 0.1)

    def test_an_ordinary_restatement_is_no_split(self):
        restated = YEAR + [fact('2024-01-29', '2024-04-28', 0.93, '2025-08-27')]
        self.assertEqual(e.quarters(facts(*restated), TODAY)[1], [])

    def test_known_split_from_engine_applies_until_a_filing_restates_it(self):
        sndk = [fact('2026-07-04', '2026-10-03', 52.6, '2026-11-05')]
        rows, splits = e.quarters(facts(*sndk), TODAY, dict(ratio=8, effective='2026-11-20'))
        self.assertAlmostEqual(rows[0]['eps'], 6.575)
        self.assertEqual(splits[0]['source'], 'engine.py share_split')
        later = sndk + [fact('2026-07-04', '2026-10-03', 6.575, '2027-02-05')]
        rows, splits = e.quarters(facts(*later), date(2027, 3, 1), dict(ratio=8, effective='2026-11-20'))
        self.assertEqual(len(splits), 1)                                  # detected; the known one is not added
        self.assertAlmostEqual(rows[0]['eps'], 6.575)

    def test_nice_ratio(self):
        self.assertEqual(e.nice_ratio(10.2), 10)
        self.assertEqual(e.nice_ratio(1.49), 1.5)
        self.assertIsNone(e.nice_ratio(1.2))
        self.assertIsNone(e.nice_ratio(-2))


class Stage(unittest.TestCase):
    def test_stage_needs_44_weeks_and_follows_signal_checks(self):
        self.assertIsNone(e.stage([1.0] * 43))
        rising = [float(i) for i in range(1, 61)]
        self.assertEqual(e.stage(rising)['stage'], 2)
        self.assertEqual(e.stage(rising[:-1] + [1.0])['stage'], 3)
        self.assertEqual(e.stage(list(reversed(rising)))['stage'], 4)


def document(ttm_values, ticker='TEST'):
    return dict(ticker=ticker, generated_at='2026-12-20T08:00:00+00:00', eps_tag='EarningsPerShareDiluted',
                splits=[dict(ratio=8, last_pre='2026-11-19', first_post='2026-11-20')],
                ttm=[dict(end=f'{2024 + i // 4}-{3 * (i % 4) + 3:02d}-28', ttm=v) for i, v in enumerate(ttm_values)],
                prices=[[f'{2024 + m // 12}-{m % 12 + 1:02d}', 50 + m] for m in range(36)],
                stage=dict(stage=4, close=60.0, sma40=70.0, sma40_4w_ago=72.0))


class Render(unittest.TestCase):
    def test_positive_and_loss_making_charts(self):
        chart = e.svg(document([1.0, 1.5, 2.0, 3.0, 4.5]), 'InvestorAce: Buy 7.10')
        self.assertTrue(chart.startswith('<svg'))
        self.assertIn('P/E 18.9x', chart)                                 # 85 / 4.5 (last month-end close 85)
        self.assertIn('Stage 4 (decline)', chart)
        self.assertIn('InvestorAce: Buy 7.10', chart)
        self.assertIn('8:1 split around 2026-11-20', chart)
        self.assertIn('log scale, right', chart)
        loss = e.svg(document([-1.0, -0.5, 0.2, -0.3]))
        self.assertIn('P/E n/a (loss)', loss)
        self.assertIn('linear scale', loss)
        self.assertIn('stroke-dasharray', loss)                           # zero line
        self.assertIn('no label in the latest build', loss)
        self.assertIsNone(e.svg(document([1.0])))

    def test_label_line(self):
        record = {'A': {'opportunity': {'label': 'Hold Positive', 'score': 6.959}},
                  'B': {'opportunity': {'status': 'PARTIAL'}}}
        self.assertEqual(e.label_line(record, 'A'), 'InvestorAce: Hold Positive 6.96')
        self.assertEqual(e.label_line(record, 'B'), 'InvestorAce: no label (PARTIAL inputs)')
        self.assertIsNone(e.label_line(record, 'C'))

    def test_site_pages_and_the_stock_panel_link(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(e.site_pages(root), [])
            (root / 'eps-history').mkdir()
            (root / 'eps-history' / 'TEST.json').write_text(json.dumps(document([1.0, 2.0, 3.0])))
            (root / 'eps-history' / 'BAD.json').write_text('{"ticker": "BAD"}')
            (root / 'eps-history' / 'index.json').write_text('{}')
            (root / 'earnings').mkdir()
            pages = e.site_pages(root, dict(record={'TEST': {'opportunity': {'label': 'Buy', 'score': 7.5}}}))
            self.assertEqual([str(p) for p, _ in pages], ['eps-charts/TEST.svg'])
            self.assertIn('InvestorAce: Buy 7.50', pages[0][1])
            panel = stock_files.panel('test', folder=root / 'earnings')
            self.assertIn('href="eps-charts/TEST.svg"', panel)
            self.assertEqual(stock_files.panel('OTHER', folder=root / 'earnings'), '')


class Workflow(unittest.TestCase):
    def test_weekly_fetch_commits_only_its_folder(self):
        text = (Path(__file__).parent / '.github/workflows/eps-history.yml').read_text(encoding='utf-8')
        self.assertIn('python eps_history.py fetch', text)
        self.assertIn('git add -A -- eps-history/', text)
        self.assertIn('secrets.SEC_USER_AGENT', text)
        site = (Path(__file__).parent / 'weekly_research.py').read_text(encoding='utf-8')
        self.assertIn('eps_history.site_pages(root, committed_build)', site)


if __name__ == '__main__':
    unittest.main()
