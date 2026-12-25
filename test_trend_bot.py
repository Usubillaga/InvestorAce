import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path

import trend_bot as bot
import trend_bot_view as view


def sessions(n, start='2025-01-02'):
    out, d = [], dt.date.fromisoformat(start)
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += dt.timedelta(days=1)
    return out


class TrendBotTest(unittest.TestCase):
    def series(self, closes, start='2025-01-02'):
        return list(zip(sessions(len(closes), start), closes))

    def test_completed_drops_current_week_on_weekdays(self):
        daily = self.series([100.0] * 10, '2026-12-14')          # Mon 14 .. Fri 25 Dec
        thursday = dt.date(2026, 12, 24)
        kept = bot.completed(daily, thursday)
        self.assertEqual(kept[-1][0], '2026-12-18')
        saturday = dt.date(2026, 12, 26)
        self.assertEqual(bot.completed(daily, saturday)[-1][0], '2026-12-25')

    def test_rising_market_is_fully_invested(self):
        daily = self.series([100 + i * 0.2 for i in range(420)])
        today = dt.date.fromisoformat(daily[-1][0]) + dt.timedelta(days=1)
        state, _ = bot.evaluate(daily, {}, today, inception='2099-01-01')
        self.assertTrue(state['above200'] and state['golden'] and state['v2'])
        self.assertEqual((state['V6'], state['V7']), (1.0, 1.0))

    def test_fall_takes_v6_out_before_v7(self):
        # A long rise, then a two-week drop below the 200-day average: the 50-day is still above the 200-day.
        closes = [100 + i * 0.2 for i in range(400)] + [150 - i * 4 for i in range(10)]
        daily = self.series(closes)
        today = dt.date.fromisoformat(daily[-1][0]) + dt.timedelta(days=2)
        state, _ = bot.evaluate(daily, {}, today, inception='2099-01-01')
        self.assertFalse(state['above200'])
        self.assertTrue(state['golden'])
        self.assertEqual(state['V6'], 0.5)
        self.assertEqual(state['V7'], 1.0)

    def test_books_replay_from_inception(self):
        closes = [100 + i * 0.2 for i in range(420)]
        daily = self.series(closes)
        inception = daily[300][0]
        today = dt.date.fromisoformat(daily[-1][0]) + dt.timedelta(days=2)
        _, books = bot.evaluate(daily, {}, today, inception=inception)
        hold = books['hold']['weeks']
        self.assertEqual(hold[0]['equity'], bot.START_EQUITY)
        self.assertAlmostEqual(hold[-1]['equity'] / hold[0]['equity'], hold[-1]['close'] / hold[0]['close'], places=6)
        self.assertGreater(books['V6']['weeks'][-1]['equity'], bot.START_EQUITY)

    def test_changes(self):
        before = {'week': 'a', 'v2': True, 'above200': True, 'golden': True, 'V6': 1.0, 'V7': 1.0}
        after = dict(before, above200=False, V6=0.5)
        self.assertEqual([c['part'] for c in bot.changes(before, after)], ['above200', 'V6'])
        self.assertEqual(bot.changes(None, after), [])

    def test_offline_run_and_pages(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = bot.run(tmp, offline=True, today=dt.date(2026, 12, 24))
            self.assertEqual(set(result['indices']), {'sp500', 'nasdaqcom'})
            self.assertTrue((Path(tmp) / 'log.jsonl').exists())
            pages = dict(view.pages(Path(tmp) / 'latest.json'))
            self.assertEqual(set(map(str, pages)), set(view.FILES.values()))
            self.assertIn('V6', pages[Path('trend-bot.es.html')])
            json.loads((Path(tmp) / 'latest.json').read_text())
        self.assertIn('trend-bot.es.html', view.embed('<nav class="dashboard-nav" data-dashboard-nav><a>x</a></nav>', 'es'))
        once = view.embed('<nav data-dashboard-nav></nav>', 'en')
        self.assertEqual(once, view.embed(once, 'en'))
        self.assertIn('Aún sin lectura', dict(view.pages(Path('/nonexistent.json')))[Path('trend-bot.es.html')])


if __name__ == '__main__':
    unittest.main()
