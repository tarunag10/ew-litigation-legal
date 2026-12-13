import base64
import copy
import hashlib
import json
import unittest
from pathlib import Path
from src.team import CHECKS, ROLES, run_synthetic

MATTER = json.loads((Path(__file__).resolve().parents[1] / 'examples/matter-synthetic.json').read_text())
MATTER['synthetic'] = True

def scopes():
    return {role: {'task':'Perform the fictional check', 'document_ids': [] if role == 'research' else ['D01'], 'prior_roles': []} for role in ROLES}

def runner(role, payload):
    return {'role':role, 'checks':{c:{'status':'pass','basis':'synthetic test'} for c in CHECKS[role]}, 'finding_keys':['hearing.listed']}

class RunnerTests(unittest.TestCase):
    def test_handoff_projection_and_research_task_exclude_canary(self):
        matter = copy.deepcopy(MATTER)
        matter['documents'][0]['text'] += ' SECRET-CANARY'
        matter['matter_id'] = 'MATTER-CANARY'
        matter['documents'][0]['matter_id'] = 'MATTER-CANARY'
        matter['documents'][0]['text_sha256'] = hashlib.sha256(matter['documents'][0]['text'].encode()).hexdigest()
        matter['documents'][0]['locations'][0]['text'] = matter['documents'][0]['text']
        matter['documents'][0]['source_sha256'] = matter['documents'][0]['text_sha256']
        matter['documents'][0]['source_base64'] = base64.b64encode(matter['documents'][0]['text'].encode()).decode()
        scope = scopes()
        scope['research']['task'] = 'SECRET-CANARY'
        scope['route']['task'] = 'SECRET-CANARY'
        scope['route']['document_ids'] = []
        scope['route']['prior_roles'] = ['evidence']
        scope['service']['document_ids'] = []
        scope['service']['prior_roles'] = ['route']
        seen = {}
        def callback(role, payload):
            seen[role] = payload
            response = runner(role, payload)
            response['checks'][next(iter(CHECKS[role]))]['basis'] = 'SECRET-CANARY'
            return response
        result = run_synthetic(matter, scope, callback)
        self.assertIn('SECRET-CANARY', json.dumps(seen['evidence']))
        for role in ('research', 'route', 'service'):
            self.assertNotIn('SECRET-CANARY', json.dumps(seen[role]))
        self.assertNotIn('MATTER-CANARY', json.dumps(seen['research']))
        self.assertEqual(seen['route']['prior_handoffs'][0]['role'], 'evidence')
        self.assertEqual(seen['service']['prior_handoffs'][0]['role'], 'route')
        self.assertFalse(result['sandbox_verified'])
    def test_scopes_and_gold_are_not_shared(self):
        seen = []
        def observe(role, payload):
            seen.append(payload)
            return runner(role, payload)
        matter = copy.deepcopy(MATTER)
        matter['documents'][0]['expected'] = 'gold-label'
        result = run_synthetic(matter, scopes(), observe)
        self.assertEqual(result['summary']['status'], 'blocked')
        self.assertFalse(result['sandbox_verified'])
        self.assertEqual(seen[2]['documents'], [])
        self.assertTrue(all('untrusted data' in p['instructions'] and 'Do not send' in p['instructions'] for p in seen))
        self.assertTrue(all('findings' not in p and 'expected' not in p for p in seen))
        self.assertNotIn('gold-label', json.dumps(seen))

    def test_research_scope_and_non_synthetic_rejected(self):
        scope = scopes()
        scope['research']['document_ids'] = ['D01']
        calls = []
        with self.assertRaises(ValueError): run_synthetic(MATTER, scope, lambda *args: calls.append(args))
        self.assertEqual(calls, [])
        matter = copy.deepcopy(MATTER)
        matter['synthetic'] = False
        with self.assertRaises(ValueError): run_synthetic(matter, scopes(), runner)

    def test_exception_redacted_and_missing_role_blocks(self):
        def failing(role, payload):
            if role == 'evidence': raise RuntimeError('sensitive detail')
            return runner(role, payload)
        result = run_synthetic(MATTER, scopes(), failing)
        self.assertEqual(result['summary']['status'], 'blocked')
        self.assertEqual(result['trace'][1]['status'], 'runner_error')
        self.assertNotIn('sensitive detail', json.dumps(result))

    def test_duplicate_findings_are_rejected_before_forwarding(self):
        scope = scopes()
        scope['route']['prior_roles'] = ['evidence']
        seen = {}
        def duplicate(role, payload):
            seen[role] = payload
            response = runner(role, payload)
            if role == 'evidence':
                response['finding_keys'].append('hearing.listed')
            return response
        result = run_synthetic(MATTER, scope, duplicate)
        self.assertEqual(result['trace'][1]['status'], 'invalid_handoff')
        self.assertEqual(seen['route']['prior_handoffs'], [])
        self.assertEqual(seen['route']['prior_failure_ids'], ['evidence'])

    def test_limits_and_scope_order(self):
        result = run_synthetic(MATTER, scopes(), runner, max_chars=1)
        self.assertEqual(result['summary']['status'], 'blocked')
        scope = scopes()
        scope['intake']['prior_roles'] = ['qa']
        with self.assertRaises(ValueError): run_synthetic(MATTER, scope, runner)

if __name__ == '__main__': unittest.main()
