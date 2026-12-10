"""Watch the market-data sources across builds and raise one GitHub issue on trouble.

Yahoo is the only quote and fundamentals feed. A block or an outage does not
crash the build: rows fall back to NO QUOTE or to cached facts and the site
still publishes. That is why RCAT sat without a quote for 70 builds in
Oct-Nov 2026 and nobody noticed. This script reads the archived runs in
history/runs and applies three rules, fixed before any alarm fired:

  1. quote coverage of the newest build below 95%;
  2. the same ticker without a quote in each of the last 3 builds;
  3. more than 10% of the Yahoo-refreshed companies came back cached or
     unavailable in the newest build (needs the _source_health counts that
     builds store since this script was added).

With --issue it opens (or updates) one issue titled ISSUE_TITLE while a rule
fails and closes it with a comment once every rule passes. It only reads the
archive and only writes that issue; it never changes a label or a price.
"""

import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path

ISSUE_TITLE = 'Datenquellen-Störung'
MIN_QUOTE_COVERAGE = 0.95
STREAK = 3
MAX_FUNDAMENTALS_GAP = 0.10
TABLE_BUILDS = 30


def load_runs(root='history/runs', limit=TABLE_BUILDS):
    """Newest-last list of (run_id, record) for the last `limit` archived builds."""
    paths = sorted(Path(root).glob('*.json'))[-limit:]
    runs = []
    for path in paths:
        try:
            runs.append((path.stem, json.loads(path.read_text(encoding='utf-8'))))
        except (OSError, ValueError):
            continue
    return runs


def summary(run_id, record):
    """One row: quote coverage and fundamentals counts of a single build."""
    quality = record.get('_data_quality') or {}
    total = quality.get('quotes_total') or 0
    available = quality.get('quotes_available') or 0
    fundamentals = (record.get('_source_health') or {}).get('fundamentals')
    gap = None
    if isinstance(fundamentals, dict):
        fetched = sum(int(fundamentals.get(k) or 0)
                      for k in ('refreshed', 'retained_newer_period', 'cached', 'unavailable'))
        missed = int(fundamentals.get('cached') or 0) + int(fundamentals.get('unavailable') or 0)
        gap = (missed / fetched) if fetched else None
    return dict(run=run_id, when=run_id[:8], quotes_available=available, quotes_total=total,
                coverage=(available / total) if total else None,
                missing=sorted((quality.get('missing_quotes') or {}).keys()),
                fundamentals=fundamentals if isinstance(fundamentals, dict) else None,
                fundamentals_gap=gap)


def evaluate(runs):
    """Return (rows, alarms). Each alarm is a short German sentence."""
    rows = [summary(run_id, record) for run_id, record in runs]
    alarms = []
    if not rows:
        return rows, ['Keine archivierten Builds gefunden.']
    last = rows[-1]
    if last['coverage'] is None:
        alarms.append('Der neueste Build enthält keine Kursabdeckung (_data_quality fehlt).')
    elif last['coverage'] < MIN_QUOTE_COVERAGE:
        alarms.append(f"Kursabdeckung {last['quotes_available']}/{last['quotes_total']} "
                      f"({last['coverage']:.0%}) liegt unter {MIN_QUOTE_COVERAGE:.0%}.")
    if len(rows) >= STREAK:
        stuck = set(rows[-1]['missing'])
        for row in rows[-STREAK:-1]:
            stuck &= set(row['missing'])
        if stuck:
            alarms.append(f'Ohne Kurs in den letzten {STREAK} Builds: ' + ', '.join(sorted(stuck)) + '.')
    if last['fundamentals_gap'] is not None and last['fundamentals_gap'] > MAX_FUNDAMENTALS_GAP:
        f = last['fundamentals']
        alarms.append(f"Fundamentaldaten: {f.get('cached', 0)} aus dem Cache und {f.get('unavailable', 0)} "
                      f"nicht verfügbar ({last['fundamentals_gap']:.0%} > {MAX_FUNDAMENTALS_GAP:.0%}).")
    return rows, alarms


def report(rows, alarms):
    """Markdown body: verdict, alarms and the build table (newest first)."""
    lines = ['**Status: ' + ('ALARM' if alarms else 'OK') + '**', '']
    lines += [f'- {a}' for a in alarms] or ['- Alle drei Regeln erfüllt.']
    lines += ['', 'Regeln: Kursabdeckung ≥ 95 %; kein Titel 3 Builds in Folge ohne Kurs; '
              'höchstens 10 % der Fundamentaldaten aus Cache oder fehlend.', '',
              '| Build | Kurse | Ohne Kurs | Fundamental neu | Cache | Fehlt |',
              '|---|---|---|---|---|---|']
    for row in reversed(rows):
        f = row['fundamentals'] or {}
        fresh = (int(f.get('refreshed') or 0) + int(f.get('retained_newer_period') or 0)) if f else '–'
        lines.append(f"| {row['run'][:15]} | {row['quotes_available']}/{row['quotes_total']} | "
                     f"{', '.join(row['missing']) or '–'} | {fresh} | "
                     f"{f.get('cached', '–') if f else '–'} | {f.get('unavailable', '–') if f else '–'} |")
    return '\n'.join(lines) + '\n'


class GitHub:
    """Minimal REST client for the repository's issues (GITHUB_TOKEN)."""

    def __init__(self, repo, token):
        self.repo, self.token = repo, token

    def call(self, method, path, body=None):
        req = urllib.request.Request(
            f'https://api.github.com/repos/{self.repo}/{path}', method=method,
            data=None if body is None else json.dumps(body).encode(),
            headers={'Authorization': f'Bearer {self.token}', 'Accept': 'application/vnd.github+json',
                     'User-Agent': 'InvestorAce source-health'})
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read() or b'null')


def open_issue(client):
    for issue in client.call('GET', 'issues?state=open&per_page=100') or []:
        if issue.get('title') == ISSUE_TITLE and 'pull_request' not in issue:
            return issue
    return None


def sync_issue(client, alarms, body):
    """Open/update the issue while alarming; close it once healthy. Returns the action."""
    issue = open_issue(client)
    if alarms:
        if issue is None:
            client.call('POST', 'issues', dict(title=ISSUE_TITLE, body=body))
            return 'opened'
        client.call('PATCH', f"issues/{issue['number']}", dict(body=body))
        return 'updated'
    if issue is not None:
        client.call('POST', f"issues/{issue['number']}/comments",
                    dict(body='Alle Regeln wieder erfüllt; Issue automatisch geschlossen.\n\n' + body))
        client.call('PATCH', f"issues/{issue['number']}", dict(state='closed'))
        return 'closed'
    return 'none'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--runs', default='history/runs')
    parser.add_argument('--issue', action='store_true', help='open/update/close the GitHub issue')
    args = parser.parse_args(argv)
    rows, alarms = evaluate(load_runs(args.runs))
    body = report(rows, alarms)
    print(body)
    summary_path = os.environ.get('GITHUB_STEP_SUMMARY')
    if summary_path:
        with open(summary_path, 'a', encoding='utf-8') as fh:
            fh.write('## Datenquellen\n\n' + body)
    if args.issue:
        repo, token = os.environ.get('GITHUB_REPOSITORY'), os.environ.get('GITHUB_TOKEN')
        if not (repo and token):
            print('GITHUB_REPOSITORY/GITHUB_TOKEN missing; issue not synced', file=sys.stderr)
            return 1
        print('Issue:', sync_issue(GitHub(repo, token), alarms, body))
    return 0


if __name__ == '__main__':
    sys.exit(main())
