import json
import tempfile
import unittest
from pathlib import Path

import source_health as sh


def run(available=10, total=10, missing=(), fundamentals=None):
    record = {'_data_quality': {'quotes_available': available, 'quotes_total': total,
                                'missing_quotes': {t: 'no quote' for t in missing}}}
    if fundamentals is not None:
        record['_source_health'] = {'fundamentals': fundamentals}
    return record


HEALTHY = dict(refreshed=90, retained_newer_period=0, sec_newer_quarter=3, sec_primary=40,
               cached=2, unavailable=1, specialized=20)


class FakeGitHub:
    def __init__(self, issues=()):
        self.issues, self.calls = list(issues), []

    def call(self, method, path, body=None):
        self.calls.append((method, path, body))
        return self.issues if method == 'GET' else {}


class SourceHealthTest(unittest.TestCase):
    def test_healthy_builds_raise_no_alarm(self):
        rows, alarms = sh.evaluate([(f'2026121{i}T', run(fundamentals=HEALTHY)) for i in range(3)])
        self.assertEqual(alarms, [])
        self.assertAlmostEqual(rows[-1]['fundamentals_gap'], 3 / 93)

    def test_rcat_three_builds_in_a_row_alarms_even_above_95_percent(self):
        runs = [(f'r{i}', run(173, 174, missing=('RCAT',))) for i in range(3)]
        _, alarms = sh.evaluate(runs)
        self.assertEqual(len(alarms), 1)
        self.assertIn('RCAT', alarms[0])

    def test_two_builds_without_a_quote_are_not_yet_a_streak(self):
        runs = [('r0', run()), ('r1', run(9, 10, ('X',))), ('r2', run(173, 174, ('X',)))]
        _, alarms = sh.evaluate(runs)
        self.assertEqual(alarms, [])

    def test_low_coverage_and_fundamentals_gap_alarm(self):
        bad = dict(HEALTHY, refreshed=50, cached=30, unavailable=13)
        _, alarms = sh.evaluate([('r0', run(80, 100, fundamentals=bad))])
        self.assertEqual(len(alarms), 2)
        self.assertIn('80/100', alarms[0])
        self.assertIn('Fundamentaldaten', alarms[1])

    def test_old_runs_without_counts_skip_the_fundamentals_rule(self):
        rows, alarms = sh.evaluate([('r0', run())])
        self.assertIsNone(rows[0]['fundamentals_gap'])
        self.assertEqual(alarms, [])
        self.assertIn('| r0 | 10/10 |', sh.report(rows, alarms))

    def test_issue_opens_updates_and_closes(self):
        gh = FakeGitHub()
        self.assertEqual(sh.sync_issue(gh, ['x'], 'body'), 'opened')
        self.assertEqual(gh.calls[-1], ('POST', 'issues', {'title': sh.ISSUE_TITLE, 'body': 'body'}))
        gh = FakeGitHub([{'number': 7, 'title': sh.ISSUE_TITLE}])
        self.assertEqual(sh.sync_issue(gh, ['x'], 'b2'), 'updated')
        self.assertEqual(gh.calls[-1], ('PATCH', 'issues/7', {'body': 'b2'}))
        gh = FakeGitHub([{'number': 7, 'title': sh.ISSUE_TITLE}])
        self.assertEqual(sh.sync_issue(gh, [], 'ok'), 'closed')
        self.assertEqual(gh.calls[-1], ('PATCH', 'issues/7', {'state': 'closed'}))
        self.assertEqual(sh.sync_issue(FakeGitHub(), [], 'ok'), 'none')

    def test_pull_requests_with_the_same_title_are_ignored(self):
        gh = FakeGitHub([{'number': 3, 'title': sh.ISSUE_TITLE, 'pull_request': {}}])
        self.assertEqual(sh.sync_issue(gh, ['x'], 'b'), 'opened')

    def test_load_runs_sorts_by_name_and_keeps_the_last(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ('20261201T1', '20261203T1', '20261202T1'):
                Path(tmp, name + '.json').write_text(json.dumps(run()), encoding='utf-8')
            self.assertEqual([r for r, _ in sh.load_runs(tmp, limit=2)], ['20261202T1', '20261203T1'])


if __name__ == '__main__':
    unittest.main()
