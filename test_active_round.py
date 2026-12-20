"""Daily trading round run by GitHub Actions (active-round.yml)."""
import unittest
from datetime import date
from pathlib import Path

import active_round as ar


class Calendar(unittest.TestCase):
    def test_weekends_holidays_and_uncovered_years_are_skipped(self):
        self.assertEqual(ar.skip_reason(date(2026, 11, 21)), 'weekend')
        self.assertEqual(ar.skip_reason(date(2026, 11, 26)), 'NYSE holiday')          # Thanksgiving
        self.assertEqual(ar.skip_reason(date(2026, 12, 25)), 'NYSE holiday')
        self.assertIsNone(ar.skip_reason(date(2026, 11, 23)))
        self.assertIsNone(ar.skip_reason(date(2026, 11, 27)))                         # half day, open
        self.assertIn('calendar', ar.skip_reason(date(2028, 1, 4)))
        self.assertTrue(all(date.fromisoformat(d).weekday() < 5 for d in ar.NYSE_HOLIDAYS))


class Workflow(unittest.TestCase):
    def test_orders_go_through_intake_once_per_day_and_never_through_paper_order(self):
        text = (Path(__file__).parent / '.github/workflows/active-round.yml').read_text(encoding='utf-8')
        self.assertIn("cron: '43 12 * * 1-5'", text)
        self.assertIn('python active_round.py plan', text)
        self.assertIn('python active_trading.py intake', text)
        self.assertIn('startswith($day)', text)                                       # duplicate guard
        self.assertIn('Ledger push failed', text)
        self.assertIn('.cancelled_by == $id', text)
        self.assertNotIn('secrets.', text)                                            # GITHUB_TOKEN only
        paper = (Path(__file__).parent / '.github/workflows/paper-order.yml').read_text(encoding='utf-8')
        self.assertIn("author_association == 'OWNER'", paper)                         # bot issues not re-recorded

    def test_backup_schedules_run_once_and_before_the_cut_off(self):
        import re
        root = Path(__file__).parent / '.github/workflows'
        text = (root / 'active-round.yml').read_text(encoding='utf-8')
        times = [(int(h), int(m)) for m, h in re.findall(r"cron: '(\d+) (\d+) \* \* 1-5'", text)]
        self.assertGreaterEqual(len(times), 3)                                        # GitHub drops or delays runs
        self.assertTrue(all((h, m) < (19, 30) for h, m in times))
        self.assertIn("needs.guard.outputs.run == 'true'", text)
        self.assertIn('-ge 1930', text)
        self.assertIn('select(.name == "round" and .conclusion == "success")', text)  # a skipped run is no round
        deploy = (root / 'deploy.yml').read_text(encoding='utf-8')
        self.assertGreaterEqual(len(re.findall(r"- cron: '", deploy)), 3)
        self.assertIn("needs.guard.outputs.run == 'true'", deploy)
        self.assertIn('select(.name == "build-and-deploy" and .conclusion == "success")', deploy)
        self.assertIn('if [ "$EVENT" != schedule ]', deploy)                          # pushes always build

    def test_a_finished_build_starts_the_guarded_round(self):
        text = (Path(__file__).parent / '.github/workflows/active-round.yml').read_text(encoding='utf-8')
        self.assertIn('  workflow_run:\n    workflows: [build-and-deploy, index-leaders]\n    types: [completed]', text)
        self.assertIn("if: github.event_name != 'workflow_run' || github.event.workflow_run.conclusion == 'success'", text)
        self.assertIn('if [ "$EVENT" = workflow_dispatch ]', text)                    # only a manual run skips the guard
        self.assertNotIn('if [ "$EVENT" != schedule ]', text)
        self.assertIn('date -u +%u)" -ge 6', text)                                    # Saturday builds start no round


if __name__ == '__main__':
    unittest.main()
