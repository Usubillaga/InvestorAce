"""add_ticker places new rows in a sorted section so parallel additions rarely conflict."""
import unittest

import add_ticker

ENGINE = """X = 1
DATA = {
'ZZ': dict(yf='ZZ', fcf=1),
# --- curated group comment ---
'AA': dict(yf='AA', fcf=1,
    sub=(1, 2)),
}

# ---------------- engine ----------------
"""


def add(text, key):
    position, prefix = add_ticker.insertion_point(text, key)
    return text[:position] + prefix + f"'{key}': dict(yf='{key}'),\n" + text[position:]


def keys(text):
    return [line.split("'")[1] for line in text.splitlines() if line.startswith("'")]


class InsertionPointTests(unittest.TestCase):
    def test_first_addition_opens_the_sorted_section_before_the_closing_brace(self):
        text = add(ENGINE, 'MM')
        self.assertEqual(keys(text), ['ZZ', 'AA', 'MM'])
        self.assertIn(add_ticker.AUTO_SECTION + "\n'MM'", text)
        self.assertIn("'MM': dict(yf='MM'),\n}\n", text)
        compile(text, 'engine.py', 'exec')

    def test_later_additions_are_sorted_inside_the_section_only(self):
        text = ENGINE
        for key in ('O', 'GOOGL', 'CLX', 'AMD', 'ZTS'):
            text = add(text, key)
        self.assertEqual(keys(text), ['ZZ', 'AA', 'AMD', 'CLX', 'GOOGL', 'O', 'ZTS'])
        self.assertEqual(text.count(add_ticker.AUTO_SECTION), 1)
        self.assertIn("# --- curated group comment ---\n'AA'", text)
        compile(text, 'engine.py', 'exec')

    def test_parallel_additions_get_different_insertion_points(self):
        base = add(add(ENGINE, 'CLX'), 'O')
        self.assertNotEqual(add_ticker.insertion_point(base, 'AMD'),
                            add_ticker.insertion_point(base, 'GOOGL'))

    def test_real_engine_insertion_compiles(self):
        with open('engine.py', encoding='utf-8') as handle:
            source = handle.read()
        candidate = add(source, 'ZZZTEST')
        compile(candidate, 'engine.py', 'exec')
        self.assertLess(candidate.index("'ZZZTEST'"), candidate.index('# ---------------- engine'))


class BatchTests(unittest.TestCase):
    def test_batch_skips_failures_and_reports_them(self):
        from unittest import mock
        import io, contextlib
        calls = []
        def fake(raw):
            calls.append(raw)
            return 1 if raw == 'BAD' else 0
        out = io.StringIO()
        with mock.patch.object(add_ticker, 'add_one', fake), contextlib.redirect_stdout(out):
            self.assertEqual(add_ticker.main(['AAA', 'BAD', 'CCC']), 0)
            self.assertEqual(add_ticker.main(['BAD']), 1)
        self.assertEqual(calls, ['AAA', 'BAD', 'CCC', 'BAD'])
        self.assertIn('BATCH: 2 of 3 drafted or already present', out.getvalue())
        self.assertIn('FAILED BAD', out.getvalue())


class ScorecardNameTests(unittest.TestCase):
    def test_name_comes_from_the_scorecard_when_yahoo_has_none(self):
        import json, tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'EFOR.json').write_text(json.dumps({'ticker': 'EFOR', 'name': ' Example Corp '}))
            self.assertEqual(add_ticker.scorecard_name('EFOR', tmp), 'Example Corp')
            self.assertEqual(add_ticker.scorecard_name('NONE', tmp), '')
        self.assertTrue(add_ticker.scorecard_name('MTCH'))


if __name__ == '__main__':
    unittest.main()
