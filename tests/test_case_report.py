import copy
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

from src.case_report import canonical_bytes, report

ROOT = Path(__file__).resolve().parents[1]
CASE = json.loads((ROOT / 'examples/case-v2-synthetic.json').read_text())


class CaseReportTests(unittest.TestCase):
    def test_deterministic_bound_to_snapshot_and_report(self):
        first = report(CASE)
        reordered = json.loads(json.dumps(CASE, sort_keys=True))
        self.assertEqual(first, report(reordered))
        body = {k: v for k, v in first.items() if k != 'report_sha256'}
        self.assertEqual(first['report_sha256'], hashlib.sha256(canonical_bytes(body)).hexdigest())
        changed = copy.deepcopy(CASE)
        changed['graph']['matter']['documents'][0]['text'] += ' changed'
        second = report(changed)
        self.assertNotEqual(first['snapshot_sha256'], second['snapshot_sha256'])
        self.assertNotEqual(first['report_sha256'], second['report_sha256'])
        self.assertEqual(first['result']['status'], 'blocked')
        self.assertIsNone(first['result']['decision'])
        self.assertNotIn('Fictional order', json.dumps(first))

    def test_cli_blocked_and_invalid(self):
        run = subprocess.run([sys.executable, '-m', 'src.case_report', 'examples/case-v2-synthetic.json'], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(run.returncode, 2)
        self.assertEqual(json.loads(run.stdout)['result']['status'], 'blocked')
        invalid = report({'schema_version': 3})
        self.assertFalse(invalid['result']['valid'])
        self.assertEqual(invalid['result']['status'], 'blocked')
