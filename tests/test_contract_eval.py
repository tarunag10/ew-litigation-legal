"""Deterministic contract evaluation corpus and pinned-digest checks."""
import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

from src import contract_eval

ROOT = Path(__file__).resolve().parents[1]


class ContractEvalTests(unittest.TestCase):
    def test_runner_passes_and_reports_no_approval(self):
        report = contract_eval.run()
        self.assertTrue(report['passed'], report['failures'])
        self.assertEqual(report['controls'], 18)
        self.assertEqual(report['failures'], [])
        self.assertFalse(report['legal_approval'])
        self.assertIsNotNone(report['corpus_sha256'])

    def test_pinned_corpus_rejects_unreviewed_changes(self):
        original = contract_eval.CORPUS_SHA256
        try:
            contract_eval.CORPUS_SHA256 = '0' * 64
            with self.assertRaisesRegex(ValueError, 'unreviewed contract corpus'):
                contract_eval.run()
        finally:
            contract_eval.CORPUS_SHA256 = original

    def test_cases_fail_closed_on_wrong_expectations(self):
        raw = json.loads(contract_eval.CORPUS.read_text(encoding='utf-8'))
        cases = {case['id']: case for case in raw['cases']}
        accepted = copy.deepcopy(cases['section-empty-digest'])
        accepted['item']['observed'] = 'a' * 64
        passed, detail = contract_eval.check(accepted)
        self.assertFalse(passed)
        self.assertEqual(detail, 'invalid queue item accepted')
        unsafe = copy.deepcopy(cases['section-renders-observation'])
        unsafe['item']['url'] = 'https://evil.example/x'
        passed, detail = contract_eval.check(unsafe)
        self.assertFalse(passed)
        self.assertEqual(detail, 'section rejection')
        with self.assertRaisesRegex(ValueError, 'unsupported contract case kind'):
            contract_eval.check({'id': 'unknown', 'kind': 'other'})

    def test_cli_exits_zero_and_emits_json(self):
        run = subprocess.run([sys.executable, '-m', 'src.contract_eval'], cwd=ROOT,
                             capture_output=True, text=True, timeout=120)
        self.assertEqual(run.returncode, 0, run.stderr)
        report = json.loads(run.stdout)
        self.assertTrue(report['passed'])
        self.assertEqual(report['controls'], 18)


if __name__ == '__main__':
    unittest.main()
