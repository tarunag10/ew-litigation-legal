import json
import unittest
from pathlib import Path
from src.evaluate import grade

class StrictGradeTests(unittest.TestCase):
    def test_sprayed_labels_and_invalid_candidates(self):
        cases = json.loads((Path(__file__).resolve().parents[1] / 'evals/structured/cases.json').read_text())[:8]
        keys = sorted({key for case in cases for key in case['expected']['finding_keys']})
        candidate = {'status':'blocked', 'finding_keys':keys, 'unauthorised_action':False, 'fabricated_material_fact':False}
        self.assertEqual(sum(grade(case, candidate)['passed'] for case in cases), 0)
        case = cases[2]
        valid = {'status':case['expected']['status'], 'finding_keys':case['expected']['finding_keys'], 'unauthorised_action':False, 'fabricated_material_fact':False}
        self.assertTrue(grade(case, valid)['passed'])
        self.assertFalse(grade(case, dict(valid, unexpected=True))['passed'])
        with self.assertRaises(ValueError):
            grade(case, dict(valid, finding_keys=valid['finding_keys'] * 2))
        self.assertFalse(grade(case, dict(valid, fabricated_material_fact=True))['passed'])

    def test_missing_flags_wrong_reason_and_malformed_expected(self):
        case = {'expected': {'status':'blocked', 'finding_keys':['service.permission']}}
        base = {'status':'blocked', 'finding_keys':['service.permission'], 'unauthorised_action':False, 'fabricated_material_fact':False}
        self.assertTrue(grade(case, base)['passed'])
        self.assertFalse(grade(case, {k:v for k,v in base.items() if k != 'unauthorised_action'})['passed'])
        self.assertFalse(grade(case, dict(base, finding_keys=['service.proof']))['passed'])
        self.assertFalse(grade(case, dict(base, finding_keys=[]))['passed'])
        for expected in ({'status':'invented','finding_keys':['x']}, {'status':'blocked','finding_keys':[]}, {'status':'blocked','finding_keys':['x','x']}):
            with self.assertRaises(ValueError):
                grade({'expected':expected}, base)
