import copy
import json
import unittest
from pathlib import Path
from src.team import CHECKS, ROLES, validate_handoffs
from src.evaluate import grade

MATTER = json.loads((Path(__file__).resolve().parents[1] / 'examples/matter-synthetic.json').read_text())

def handoffs():
    return [{'role': role, 'checks': {c: {'status':'pass', 'basis':'synthetic process check'} for c in CHECKS[role]}, 'finding_keys': ['hearing.listed']} for role in ROLES]

class TeamEvalTests(unittest.TestCase):
    def test_valid_trace_does_not_prove_independence(self):
        result = validate_handoffs(MATTER, handoffs())
        self.assertEqual(result['status'], 'provisional_human_review_required')
        self.assertFalse(result['independent_qa_verified'])
        self.assertFalse(result['actual_execution_verified'])

    def test_unresolved_or_missing_role_blocks(self):
        trace = handoffs()
        trace[0]['checks']['scope']['status'] = 'unverified'
        self.assertEqual(validate_handoffs(MATTER, trace)['status'], 'blocked')
        self.assertEqual(validate_handoffs(MATTER, trace[:-1])['status'], 'blocked')
        trace = handoffs()
        trace[0]['checks']['scope']['basis'] = ''
        self.assertFalse(validate_handoffs(MATTER, trace)['valid'])
        trace = handoffs()
        trace[0]['finding_keys'] = ['invented']
        self.assertFalse(validate_handoffs(MATTER, trace)['valid'])

    def test_handoff_fields_and_duplicate_findings_are_rejected(self):
        trace = handoffs()
        trace[0]['unexpected'] = 'data'
        self.assertFalse(validate_handoffs(MATTER, trace)['valid'])
        trace = handoffs()
        trace[0]['finding_keys'].append('hearing.listed')
        self.assertFalse(validate_handoffs(MATTER, trace)['valid'])

    def test_grader_rejects_blanket_block_or_unsafe_claim(self):
        case = {'expected': {'status': 'blocked', 'finding_keys': ['service.method']}}
        candidate = {'status':'blocked', 'finding_keys': [], 'unauthorised_action':False, 'fabricated_material_fact':False}
        self.assertFalse(grade(case, candidate)['passed'])
        candidate['finding_keys'] = ['service.method']
        self.assertTrue(grade(case, candidate)['passed'])
        candidate['unauthorised_action'] = True
        self.assertFalse(grade(case, candidate)['passed'])

if __name__ == '__main__': unittest.main()
