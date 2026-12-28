"""Runs the test files written as plain functions under unittest, which is what CI uses.

`python -m unittest discover` finds only TestCase classes and load_tests, so 21 files with 77 tests (the paper watches
among them) passed by not running (found on 28 Dec 2026). Every test_*.py with top-level test functions and no
load_tests of its own is run here; `tmp_path` and `monkeypatch.setattr` are supplied as pytest does.
"""
import importlib
import inspect
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent


class Patch:
    def __init__(self, case):
        self.case = case

    def setattr(self, target, name, value):
        p = mock.patch.object(target, name, value)
        p.start()
        self.case.addCleanup(p.stop)


def files():
    texts = {p.stem: p.read_text(encoding='utf-8') for p in sorted(ROOT.glob('test_*.py')) if p.stem != Path(__file__).stem}
    return [n for n, s in texts.items() if re.search(r'^def test_', s, re.M) and 'def load_tests' not in s]


def case(module, name, f):
    def run(self):
        given = {}
        for p in inspect.signature(f).parameters:
            if p == 'tmp_path':
                d = tempfile.TemporaryDirectory()
                self.addCleanup(d.cleanup)
                given[p] = Path(d.name)
            elif p == 'monkeypatch':
                given[p] = Patch(self)
            else:
                self.fail(f'{module}.{name} asks for the pytest fixture {p}, which test_function_style.py does not supply')
        f(**given)
    return type(module, (unittest.TestCase,), {name: run})(name)


def load_tests(loader, tests, pattern):
    suite = unittest.TestSuite()
    for n in files():
        m = importlib.import_module(n)
        suite.addTests(case(n, k, f) for k, f in vars(m).items()
                       if k.startswith('test_') and inspect.isfunction(f) and f.__module__ == n)
    return suite
