import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class TaskCheckTests(unittest.TestCase):
    def test_exit_distinguishes_provisional_blocked_and_invalid(self):
        matter = json.loads((ROOT / 'examples/matter-synthetic.json').read_text())
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'input.json'
            def run(record):
                path.write_text(json.dumps(record), encoding='utf-8')
                return subprocess.run([sys.executable, '-m', 'src.task_check', 'matter', str(path)], cwd=ROOT, capture_output=True, text=True)
            provisional = run(matter)
            self.assertEqual(provisional.returncode, 0)
            self.assertEqual(json.loads(provisional.stdout)['schema_version'], 2)
            self.assertIsNone(json.loads(provisional.stdout)['decision'])
            self.assertEqual(json.loads(provisional.stdout)['status'], 'provisional_human_review_required')
            matter['documents'][0]['status'] = 'partial'
            blocked = run(matter)
            self.assertEqual(blocked.returncode, 2)
            self.assertTrue(json.loads(blocked.stdout)['valid'])
            matter['documents'][0]['id'] = ''
            invalid = run(matter)
            self.assertEqual(invalid.returncode, 1)
            self.assertEqual(json.loads(invalid.stdout)['status'], 'blocked')

    def test_normalisation_fails_closed_on_inconsistent_results(self):
        from src.task_check import task_result
        outcome = task_result({'valid': True, 'status': 'ready_for_human_review', 'errors': [], 'blockers': ['missing']})
        self.assertTrue(outcome['valid'])
        self.assertEqual(outcome['status'], 'blocked')
        outcome = task_result({'valid': True, 'status': 'ready_for_human_review', 'errors': ['bad'], 'blockers': []})
        self.assertFalse(outcome['valid'])
        outcome = task_result({'valid': True, 'status': 'unknown', 'errors': [], 'blockers': []})
        self.assertFalse(outcome['valid'])

    def test_graph_and_malformed_input(self):
        result = subprocess.run([sys.executable, '-m', 'src.task_check', 'case-graph', 'examples/case-graph-synthetic.json'], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'input.json'
            path.write_text('{"x":1,"x":2}', encoding='utf-8')
            result = subprocess.run([sys.executable, '-m', 'src.task_check', 'matter', str(path)], cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertNotIn('Traceback', result.stderr)
