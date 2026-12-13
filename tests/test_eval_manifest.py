import copy
import json
import unittest
from pathlib import Path
from src.eval_manifest import manifest

CASES = json.loads((Path(__file__).resolve().parents[1] / 'evals/structured/cases.json').read_text())

class EvalManifestTests(unittest.TestCase):
    def test_fingerprint_and_status_are_honest(self):
        first = manifest(CASES)
        self.assertEqual(first['case_count'], len(CASES))
        self.assertEqual(first['candidate_execution'], 'not_run')
        self.assertFalse(first['holdout'])
        changed = copy.deepcopy(CASES)
        changed[0]['expected']['finding_keys'].append('different')
        self.assertNotEqual(first['corpus_sha256'], manifest(changed)['corpus_sha256'])
    def test_bad_cases_fail_before_reporting(self):
        with self.assertRaises(ValueError): manifest(CASES + [CASES[0]])
        bad = copy.deepcopy(CASES)
        bad[0]['expected']['finding_keys'] = []
        with self.assertRaises(ValueError): manifest(bad)

if __name__ == '__main__': unittest.main()
