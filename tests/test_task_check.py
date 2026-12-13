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
            self.assertEqual(run(matter).returncode, 0)
            matter['documents'][0]['status'] = 'partial'
            blocked = run(matter)
            self.assertEqual(blocked.returncode, 2)
            self.assertTrue(json.loads(blocked.stdout)['valid'])
            matter['documents'][0]['id'] = ''
            self.assertEqual(run(matter).returncode, 1)

    def test_graph_and_malformed_input(self):
        result = subprocess.run([sys.executable, '-m', 'src.task_check', 'case-graph', 'examples/case-graph-synthetic.json'], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'input.json'
            path.write_text('{"x":1,"x":2}', encoding='utf-8')
            result = subprocess.run([sys.executable, '-m', 'src.task_check', 'matter', str(path)], cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertNotIn('Traceback', result.stderr)
