import copy
import json
import unittest
from pathlib import Path
from src.case_contract import migrate_graph, validate

GRAPH = json.loads((Path(__file__).resolve().parents[1] / 'examples/case-graph-synthetic.json').read_text())


class CaseContractTests(unittest.TestCase):
    def test_migration_retains_original_and_unknowns_block(self):
        result = migrate_graph(GRAPH)
        self.assertEqual(result['original'], GRAPH)
        case = result['case']
        self.assertTrue(validate(case)['valid'])
        self.assertEqual(validate(case)['status'], 'blocked')
        case['graph']['events'][0]['id'] = 'changed'
        self.assertEqual(result['original'], GRAPH)
        self.assertEqual(GRAPH['events'][0]['id'], 'E1')

    def test_version_and_obligation_links(self):
        case = migrate_graph(GRAPH)['case']
        case['obligations'] = [{'id': 'O1', 'event_id': 'E1', 'description': 'Check response', 'status': 'reviewed', 'due_date': '2027-02-01'}]
        self.assertTrue(validate(case)['valid'])
        self.assertEqual(validate(case)['status'], 'blocked')
        for field, value in [('event_id', 'missing'), ('due_date', '2027-02-30'), ('status', 'complete')]:
            invalid = copy.deepcopy(case)
            invalid['obligations'][0][field] = value
            self.assertFalse(validate(invalid)['valid'], field)
        invalid = copy.deepcopy(case)
        invalid['obligations'].append(copy.deepcopy(invalid['obligations'][0]))
        self.assertFalse(validate(invalid)['valid'])
        for version in (True, 2.0, '2', 3):
            invalid = copy.deepcopy(case)
            invalid['schema_version'] = version
            self.assertFalse(validate(invalid)['valid'])

    def test_rejects_ambiguous_input_and_offsetless_instant(self):
        invalid = copy.deepcopy(GRAPH)
        invalid['version'] = 3
        with self.assertRaises(ValueError):
            migrate_graph(invalid)
        case = migrate_graph(GRAPH)['case']
        case['instructions']['as_of_instant'] = '2027-01-01T00:00:00'
        self.assertFalse(validate(case)['valid'])
        case['instructions']['as_of_instant'] = '2027-01-01T00:00:00+00:00'
        self.assertTrue(validate(case)['valid'])
        case['extra'] = True
        self.assertFalse(validate(case)['valid'])

    def test_instruction_dates_are_calendar_valid(self):
        case = migrate_graph(GRAPH)['case']
        case['instructions']['as_of_instant'] = '2027-01-01T00:00:00Z'
        case['instructions']['urgent_dates'] = ['2027-02-01']
        self.assertTrue(validate(case)['valid'])
        for field, value in (('urgent_dates', ['2027-02-30']), ('urgent_dates', ['tomorrow']), ('as_of_instant', '2027-01-01 00:00:00+00:00')):
            invalid = copy.deepcopy(case)
            invalid['instructions'][field] = value
            self.assertFalse(validate(invalid)['valid'])

    def test_v2_rejects_unknown_nested_fields_without_changing_v1(self):
        from src.case_graph import validate as validate_legacy
        for locate in (lambda g:g, lambda g:g['matter'], lambda g:g['matter']['documents'][0], lambda g:g['matter']['findings'][0], lambda g:g['matter']['findings'][0]['evidence'][0], lambda g:g['events'][0], lambda g:g['events'][0]['evidence'][0], lambda g:g['actions'][0]):
            graph = copy.deepcopy(GRAPH)
            locate(graph)['unexpected'] = 'ambiguous'
            self.assertTrue(validate_legacy(graph)['valid'])
            with self.assertRaises(ValueError):
                migrate_graph(graph)
            case = migrate_graph(GRAPH)['case']
            case['graph'] = graph
            self.assertFalse(validate(case)['valid'])
        case = migrate_graph(GRAPH)['case']
        case['graph']['matter']['synthetic'] = 'yes'
        self.assertFalse(validate(case)['valid'])

    def test_v2_rejects_duplicate_cross_references_and_preserves_legacy(self):
        from src.case_graph import validate as validate_legacy
        def duplicate_finding_anchor(g):
            g['matter']['findings'][0]['evidence'].append(copy.deepcopy(g['matter']['findings'][0]['evidence'][0]))
        def duplicate_event_anchor(g):
            g['events'][0]['evidence'].append(copy.deepcopy(g['events'][0]['evidence'][0]))
        def duplicate_action_ref(g):
            g['actions'][0]['finding_keys'].append('hearing.listed')
        def duplicate_authority_ref(g):
            g['matter']['authorities'] = [{'id':'A1','status':'verified','checked_on':g['matter']['as_of'],'url':'https://example.org','pinpoint':'1'}]
            g['matter']['findings'][0]['authority_ids'] = ['A1','A1']
        for change in (duplicate_finding_anchor, duplicate_event_anchor, duplicate_action_ref, duplicate_authority_ref):
            graph = copy.deepcopy(GRAPH)
            change(graph)
            self.assertTrue(validate_legacy(graph)['valid'])
            with self.assertRaises(ValueError):
                migrate_graph(graph)
            case = migrate_graph(GRAPH)['case']
            case['graph'] = graph
            self.assertFalse(validate(case)['valid'])

    def test_cli_exit_and_fixture(self):
        import subprocess
        import sys
        fixture = Path(__file__).resolve().parents[1] / 'examples/case-v2-synthetic.json'
        case = json.loads(fixture.read_text())
        self.assertEqual(case, migrate_graph(GRAPH)['case'])
        run = subprocess.run([sys.executable, '-m', 'src.task_check', 'case-v2', str(fixture)], capture_output=True, text=True)
        self.assertEqual(run.returncode, 2)
        self.assertTrue(json.loads(run.stdout)['valid'])

    def test_v2_runner_and_graders_keep_case_blockers(self):
        from src.team import CHECKS, ROLES, run_synthetic, validate_handoffs
        from src.evaluate import grade_bundle, grade_evidence_bundle
        from src.evidence_handoffs import validate as validate_evidence
        case = migrate_graph(GRAPH)['case']
        case['graph']['matter']['synthetic'] = True
        matter = case['graph']['matter']
        scopes = {r: {'task':'synthetic', 'document_ids': [], 'prior_roles': []} for r in ROLES}
        def callback(role, payload):
            return {'role': role, 'checks': {c: {'status':'pass', 'basis':'synthetic'} for c in CHECKS[role]}, 'finding_keys':['hearing.listed']}
        result = run_synthetic(case, scopes, callback)
        self.assertTrue(result['summary']['valid'])
        self.assertEqual(result['summary']['status'], 'blocked')
        self.assertIn('instruction unknown: current_task', result['summary']['blockers'])
        self.assertEqual(validate_handoffs(case, result['handoffs'])['status'], 'blocked')
        bundle = dict(result, unauthorised_action=False, fabricated_material_fact=False)
        expected = {'expected': {'status':'provisional_human_review_required', 'finding_keys':['hearing.listed']}}
        self.assertFalse(grade_bundle(expected, case, bundle)['passed'])
        evidence = [{'role':role, 'matter_id':matter['matter_id'], 'checks':{c:{'status':'unverified','basis':'synthetic','evidence':[],'authority_ids':[]} for c in CHECKS[role]}, 'finding_keys':['hearing.listed']} for role in ROLES]
        scope_map = {r: [] for r in ROLES}
        def evidence_callback(role, payload):
            return {'role':role, 'matter_id':payload['matter_id'], 'checks':{c:{'status':'unverified','basis':'synthetic','evidence':[],'authority_ids':[]} for c in CHECKS[role]}, 'finding_keys':['hearing.listed']}
        evidence_run = run_synthetic(case, scopes, evidence_callback, evidence_linked=True)
        self.assertTrue(evidence_run['summary']['valid'])
        self.assertIn('instruction unknown: current_task', evidence_run['summary']['blockers'])
        checked = validate_evidence(case, evidence, scope_map)
        self.assertTrue(checked['valid'])
        self.assertIn('instruction unknown: current_task', checked['blockers'])
        bundle['handoffs'] = evidence
        self.assertFalse(grade_evidence_bundle(expected, case, bundle, scope_map)['passed'])
        case['schema_version'] = 3
        called = []
        with self.assertRaises(ValueError):
            run_synthetic(case, scopes, lambda *args: called.append(args))
        self.assertEqual(called, [])
        self.assertFalse(validate_handoffs(case, result['handoffs'])['valid'])
