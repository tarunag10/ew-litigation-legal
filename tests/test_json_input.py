import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from src.json_input import MAX_BYTES, load_file

ROOT = Path(__file__).resolve().parents[1]

class JsonInputTests(unittest.TestCase):
    def test_rejects_ambiguous_nonfinite_and_oversized_files(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'matter.json'
            for content in (b'{"x":1,"x":2}', b'{"x":NaN}', b'{"x":Infinity}', b'\xff', b' ' * (MAX_BYTES + 1)):
                path.write_bytes(content)
                with self.subTest(content=content[:30]), self.assertRaises(ValueError):
                    load_file(path)
            path.write_text('{"x":1}', encoding='utf-8')
            self.assertEqual(load_file(path), {'x':1})

    def test_matter_and_graph_clis_fail_on_duplicate_key(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'input.json'
            path.write_text('{"matter_id":"one","matter_id":"two"}', encoding='utf-8')
            for module in ('src.matter', 'src.case_graph'):
                result = subprocess.run([sys.executable, '-m', module, str(path)], cwd=ROOT, capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('duplicate JSON key', result.stderr)
                self.assertNotIn('two', result.stderr)
