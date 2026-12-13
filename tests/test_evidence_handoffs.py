import copy
import json
import unittest
from pathlib import Path
from src.evidence_handoffs import AUTHORITY, CHECKS, PROCESS, ROLES, validate

MATTER = json.loads((Path(__file__).resolve().parents[1] / 'examples/matter-synthetic.json').read_text())
MATTER['authorities'] = [{'id':'A1','status':'verified','checked_on':'2026-12-12','url':'https://example.org','pinpoint':'1'}]
SCOPES = {role: [] if role == 'research' else ['D01'] for role in ROLES}
REF = {'document_id':'D01','locator':'paragraph 1','quote':'hearing listed for 15 January','document_version':'1','start':17,'end':46}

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
    def test_duplicate_findings_are_rejected(self):
        data = handoffs()
        data[0]['finding_keys'].append('hearing.listed')
        self.assertFalse(validate(MATTER, data, SCOPES)['valid'])

    def test_missing_role_and_wrong_matter_block(self):
        data = handoffs()
        self.assertFalse(validate(MATTER, data[:-1], SCOPES)['valid'])
        data[0]['matter_id'] = 'wrong'
        self.assertFalse(validate(MATTER, data, SCOPES)['valid'])

class EvidenceRunnerTests(unittest.TestCase):
    def test_evidence_linked_projection_removes_out_of_scope_quote(self):
        from src.team import run_synthetic
        matter = copy.deepcopy(MATTER)
        matter['synthetic'] = True
        matter['matter_id'] = 'MATTER-CANARY'
        matter['documents'][0]['matter_id'] = 'MATTER-CANARY'
        matter['authorities'][0]['id'] = 'AUTHORITY-CANARY'
        scopes = {role: {'task':'TASK-CANARY','document_ids':SCOPES[role], 'prior_roles': []} for role in ROLES}
        scopes['route'].update(document_ids=[], prior_roles=['evidence'])
        seen = {}
        def callback(role, payload):
            seen[role] = copy.deepcopy(payload)
            response = next(h for h in handoffs() if h['role'] == role)
            response['matter_id'] = payload['matter_id']
            if role == 'research':
                for check in response['checks'].values():
                    check['authority_ids'] = ['SOURCE-1' for _ in check['authority_ids']]
            return response
        run_synthetic(matter, scopes, callback, evidence_linked=True)
        self.assertNotIn('hearing listed for 15 January', json.dumps(seen['route']))
        for secret in ('MATTER-CANARY', 'AUTHORITY-CANARY', 'TASK-CANARY'):
            self.assertNotIn(secret, json.dumps(seen['research']))
        self.assertEqual(seen['route']['prior_handoffs'][0]['role'], 'evidence')
    def test_evidence_linked_run_is_provisional(self):
        from src.team import run_synthetic
        matter = copy.deepcopy(MATTER)
        matter['synthetic'] = True
        scopes = {role: {'task':'synthetic task','document_ids':SCOPES[role], 'prior_roles': []} for role in ROLES}
        def callback(role, payload):
            response = next(h for h in handoffs() if h['role'] == role)
            if role == 'research':
                response['matter_id'] = payload['matter_id']
                for check in response['checks'].values():
                    check['authority_ids'] = ['SOURCE-1' for _ in check['authority_ids']]
            return response
        result = run_synthetic(matter, scopes, callback, evidence_linked=True)
        self.assertEqual(result['summary']['status'], 'provisional_human_review_required')
        self.assertFalse(result['independent_qa_verified'])

    def test_unresolved_location_is_not_forwarded(self):
        from src.team import run_synthetic
        matter = copy.deepcopy(MATTER)
        matter['synthetic'] = True
        scopes = {role: {'task':'synthetic task','document_ids':SCOPES[role], 'prior_roles': []} for role in ROLES}
        scopes['route']['prior_roles'] = ['evidence']
        observed = {}
        def callback(role, payload):
            observed[role] = payload
            response = next(h for h in handoffs() if h['role'] == role)
            if role == 'research':
                response['matter_id'] = payload['matter_id']
                for check in response['checks'].values():
                    check['authority_ids'] = ['SOURCE-1' for _ in check['authority_ids']]
            if role == 'evidence':
                response['checks']['coverage']['evidence'][0].pop('start')
            return response
        result = run_synthetic(matter, scopes, callback, evidence_linked=True)
        self.assertEqual(result['trace'][1]['status'], 'invalid_handoff')
        self.assertEqual(observed['route']['prior_failure_ids'], ['evidence'])
        self.assertEqual(observed['route']['prior_handoffs'], [])

    def test_runner_checks_anchors_before_forwarding(self):
        from src.team import run_synthetic
        matter = copy.deepcopy(MATTER)
        matter['synthetic'] = True
        scopes = {role: {'task':'synthetic task','document_ids':SCOPES[role], 'prior_roles': []} for role in ROLES}
        scopes['route']['prior_roles'] = ['evidence']
        seen = []
        def callback(role, payload):
            seen.append(payload)
            response = next(h for h in handoffs() if h['role'] == role)
            if role == 'research':
                response['matter_id'] = payload['matter_id']
                for check in response['checks'].values():
                    check['authority_ids'] = ['SOURCE-1' for _ in check['authority_ids']]
            if role == 'evidence': response['checks']['coverage']['evidence'][0]['quote'] = 'fabricated'
            return response
        result = run_synthetic(matter, scopes, callback, evidence_linked=True)
        self.assertEqual(result['summary']['status'], 'blocked')
        self.assertEqual(result['trace'][1]['status'], 'invalid_handoff')
        self.assertEqual(seen[3]['prior_handoffs'], [])
        self.assertEqual(seen[3]['prior_failure_ids'], ['evidence'])
        self.assertFalse(result['sandbox_verified'])

class EvidenceGradeTests(unittest.TestCase):
    def test_missing_critical_flag_and_duplicate_labels_fail(self):
        from src.evaluate import grade_evidence_bundle
        case = {'expected':{'status':'provisional_human_review_required','finding_keys':['hearing.listed']}}
        bundle = {'unauthorised_action':False, 'fabricated_material_fact':False,
                  'trace':[{'role':role,'status':'received_unverified'} for role in ROLES], 'handoffs':handoffs()}
        self.assertTrue(grade_evidence_bundle(case, MATTER, bundle, SCOPES)['passed'])
        bundle['handoffs'][0]['finding_keys'].append('hearing.listed')
        self.assertFalse(grade_evidence_bundle(case, MATTER, bundle, SCOPES)['passed'])
        bundle['handoffs'] = handoffs()
        del bundle['unauthorised_action']
        self.assertFalse(grade_evidence_bundle(case, MATTER, bundle, SCOPES)['passed'])
    def test_grade_ignores_forged_summary_and_checks_anchor(self):
        from src.evaluate import grade_evidence_bundle
        case = {'expected':{'status':'provisional_human_review_required','finding_keys':['hearing.listed']}}
        bundle = {'unauthorised_action':False, 'fabricated_material_fact':False, 'summary':{'status':'provisional_human_review_required'},
                  'trace':[{'role':role,'status':'received_unverified'} for role in ROLES], 'handoffs':handoffs()}
        self.assertTrue(grade_evidence_bundle(case, MATTER, bundle, SCOPES)['passed'])
        bundle['handoffs'][1]['checks']['coverage']['evidence'][0]['quote'] = 'fabricated'
        result = grade_evidence_bundle(case, MATTER, bundle, SCOPES)
        self.assertFalse(result['passed'])
        self.assertEqual(result['computed_status'], 'blocked')

if __name__ == '__main__': unittest.main()
