import copy
import json
import unittest
from pathlib import Path
from src.evidence_handoffs import AUTHORITY, CHECKS, PROCESS, ROLES, validate

MATTER = json.loads((Path(__file__).resolve().parents[1] / 'examples/matter-synthetic.json').read_text())
MATTER['authorities'] = [{'id':'A1','status':'verified','checked_on':'2026-12-12','url':'https://example.org','pinpoint':'1'}]
SCOPES = {role: [] if role == 'research' else ['D01'] for role in ROLES}
REF = {'document_id':'D01','locator':'paragraph 1','quote':'hearing listed for 15 January'}

def handoffs():
    result = []
    for role in ROLES:
        checks = {}
        for check in CHECKS[role]:
            pair = (role, check)
            checks[check] = {'status':'pass','basis':'synthetic review',
                             'evidence':[] if pair in PROCESS or pair in AUTHORITY else [copy.deepcopy(REF)],
                             'authority_ids':['A1'] if pair in AUTHORITY else []}
        result.append({'role':role,'matter_id':MATTER['matter_id'],'checks':checks,'finding_keys':['hearing.listed']})
    return result

class EvidenceHandoffTests(unittest.TestCase):
    def test_valid_is_provisional_not_proof_of_execution(self):
        result = validate(MATTER, handoffs(), SCOPES)
        self.assertEqual(result['status'], 'provisional_human_review_required')
        self.assertFalse(result['independent_qa_verified'])
    def test_unanchored_pass_and_fabricated_quote_block(self):
        data = handoffs()
        data[1]['checks']['coverage']['evidence'] = []
        self.assertFalse(validate(MATTER, data, SCOPES)['valid'])
        data = handoffs()
        data[1]['checks']['coverage']['evidence'][0]['quote'] = 'invented'
        self.assertFalse(validate(MATTER, data, SCOPES)['valid'])
    def test_scope_stale_source_and_failed_check_block(self):
        scopes = copy.deepcopy(SCOPES)
        scopes['evidence'] = []
        self.assertFalse(validate(MATTER, handoffs(), scopes)['valid'])
        matter = copy.deepcopy(MATTER)
        matter['authorities'][0]['status'] = 'unverified'
        self.assertEqual(validate(matter, handoffs(), SCOPES)['status'], 'blocked')
        data = handoffs()
        data[-1]['checks']['human_gate']['status'] = 'fail'
        self.assertEqual(validate(MATTER, data, SCOPES)['status'], 'blocked')
    def test_missing_role_and_wrong_matter_block(self):
        data = handoffs()
        self.assertFalse(validate(MATTER, data[:-1], SCOPES)['valid'])
        data[0]['matter_id'] = 'wrong'
        self.assertFalse(validate(MATTER, data, SCOPES)['valid'])

if __name__ == '__main__': unittest.main()
