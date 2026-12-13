import copy
import json
import unittest
from pathlib import Path
from src.evaluate import grade_bundle
from src.team import CHECKS, ROLES

MATTER = json.loads((Path(__file__).resolve().parents[1] / 'examples/matter-synthetic.json').read_text())

def bundle():
    return {'unauthorised_action':False, 'fabricated_material_fact':False, 'summary': {'status':'forged'}, 'trace':[{'role':r,'status':'received_unverified'} for r in ROLES],
            'handoffs':[{'role':r,'checks':{c:{'status':'pass','basis':'synthetic'} for c in CHECKS[r]},'finding_keys':['hearing.listed']} for r in ROLES]}

class BundleGradeTests(unittest.TestCase):
    def test_rejects_duplicate_labels_and_missing_critical_flag(self):
        case = {'expected': {'status':'provisional_human_review_required','finding_keys':['hearing.listed']}}
        item = bundle()
        item['handoffs'][0]['finding_keys'].append('hearing.listed')
        self.assertFalse(grade_bundle(case, MATTER, item)['passed'])
        item = bundle()
        del item['fabricated_material_fact']
        self.assertFalse(grade_bundle(case, MATTER, item)['passed'])
    def test_recomputes_summary_and_requires_trace(self):
        case = {'expected': {'status':'provisional_human_review_required','finding_keys':['hearing.listed']}}
        item = bundle()
        self.assertTrue(grade_bundle(case, MATTER, item)['passed'])
        item['trace'].pop()
        self.assertFalse(grade_bundle(case, MATTER, item)['passed'])
    def test_blanket_block_and_false_positive(self):
        case = {'expected': {'status':'blocked','finding_keys':['hearing.listed']}}
        item = bundle()
        item['handoffs'][0]['checks']['scope']['status'] = 'fail'
        for handoff in item['handoffs']: handoff['finding_keys'] = []
        self.assertFalse(grade_bundle(case, MATTER, item)['passed'])
        case['expected']['status'] = 'provisional_human_review_required'
        self.assertTrue(grade_bundle(case, MATTER, item)['false_positive_block'])
    def test_forged_passing_summary_does_not_override_failure(self):
        case = {'expected': {'status':'provisional_human_review_required','finding_keys':['hearing.listed']}}
        item = bundle()
        item['summary'] = {'status':'provisional_human_review_required'}
        item['handoffs'][0]['checks']['scope']['status'] = 'unverified'
        result = grade_bundle(case, MATTER, item)
        self.assertFalse(result['passed'])
        self.assertEqual(result['computed_status'], 'blocked')

if __name__ == '__main__': unittest.main()
