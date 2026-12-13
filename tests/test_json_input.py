import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from src.json_input import MAX_BYTES, MAX_DEPTH, load_file

ROOT = Path(__file__).resolve().parents[1]

class JsonInputTests(unittest.TestCase):
    def test_rejects_ambiguous_nonfinite_and_oversized_files(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'matter.json'
            for content in (b'{"x":1,"x":2}', b'{"x":NaN}', b'{"x":Infinity}', b'{"x":1e999}', b'\xff', b' ' * (MAX_BYTES + 1)):
                path.write_bytes(content)
                with self.subTest(content=content[:30]), self.assertRaises(ValueError):
                    load_file(path)
            path.write_text('{"x":1}', encoding='utf-8')
            self.assertEqual(load_file(path), {'x':1})

    def test_depth_limit_respects_strings_and_fails_before_decode(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'input.json'
            path.write_text('[' * MAX_DEPTH + '0' + ']' * MAX_DEPTH)
            self.assertIsInstance(load_file(path), list)
            path.write_text('[' * (MAX_DEPTH + 1) + '0' + ']' * (MAX_DEPTH + 1))
            with self.assertRaisesRegex(ValueError, 'depth limit'):
                load_file(path)
            run = subprocess.run([sys.executable, '-m', 'src.task_check', 'case-v2', str(path)], cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(run.returncode, 1)
            self.assertNotIn('Traceback', run.stderr)
            path.write_text(json.dumps({'text': '[{' * 100 + '\\"' + ']}' * 100}))
            self.assertIn('[{', load_file(path)['text'])

    def test_matter_and_graph_clis_fail_on_duplicate_key(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'input.json'
            path.write_text('{"matter_id":"one","matter_id":"two"}', encoding='utf-8')
            for module in ('src.matter', 'src.case_graph'):
                result = subprocess.run([sys.executable, '-m', module, str(path)], cwd=ROOT, capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('duplicate JSON key', result.stderr)
                self.assertNotIn('two', result.stderr)

    def test_other_cli_json_inputs_reject_duplicate_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'input.json'
            path.write_text('{"x":1,"x":2}', encoding='utf-8')
            commands = [
                ['src.eval_manifest', str(path)],
                ['src.eval_input', str(path), 'case'],
                ['src.evaluate', str(path), str(path)],
                ['src.source_registry', str(path), '2026-12-12'],
                ['src.source_watch', str(path), str(path)],
                ['src.github_review_issue', str(path)],
            ]
            for args in commands:
                with self.subTest(module=args[0]):
                    result = subprocess.run([sys.executable, '-m', *args], cwd=ROOT, capture_output=True, text=True)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertNotIn('Traceback', result.stderr)
