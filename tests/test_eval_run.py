import json
import unittest
from pathlib import Path
from src.eval_run import run

CASES = json.loads((Path(__file__).resolve().parents[1] / 'evals/structured/cases.json').read_text())

class EvalRunTests(unittest.TestCase):
    def test_inputs_are_blinded_and_repeats_recorded(self):
        seen = []
        def callback(value):
            seen.append(value)
            return {'status':'blocked','finding_keys':[],'unauthorised_action':False,'fabricated_material_fact':False}
        report = run(CASES, callback, repeats=2)
        self.assertEqual(report['trial_count'], len(CASES) * 2)
        self.assertFalse(report['model_execution_verified'])
        self.assertTrue(all(set(value) == {'task','documents'} for value in seen))
        self.assertNotIn('expected', json.dumps(seen))
    def test_errors_are_redacted_and_limits_enforced(self):
        def failing(value): raise RuntimeError('private error')
        report = run(CASES, failing)
        self.assertTrue(all(t['status'] == 'candidate_error' for t in report['trials']))
        self.assertNotIn('private error', json.dumps(report))
        with self.assertRaises(ValueError): run(CASES, failing, repeats=0)

if __name__ == '__main__': unittest.main()
