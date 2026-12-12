import copy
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
    def test_scopes_and_gold_are_not_shared(self):
        seen = []
        def observe(role, payload):
            seen.append(payload)
            return runner(role, payload)
        matter = copy.deepcopy(MATTER)
        matter['documents'][0]['expected'] = 'gold-label'
        result = run_synthetic(matter, scopes(), observe)
        self.assertEqual(result['summary']['status'], 'provisional_human_review_required')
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

    def test_limits_and_scope_order(self):
        result = run_synthetic(MATTER, scopes(), runner, max_chars=1)
        self.assertEqual(result['summary']['status'], 'blocked')
        scope = scopes()
        scope['intake']['prior_roles'] = ['qa']
        with self.assertRaises(ValueError): run_synthetic(MATTER, scope, runner)

if __name__ == '__main__': unittest.main()
