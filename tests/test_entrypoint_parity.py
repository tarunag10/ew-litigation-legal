"""B01. Compare like-for-like scopes and require preservation of case blockers."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from src import case_contract, case_report, task_check, team, workflow
from src.json_input import load_file
from src.review_service import review, scoped_report

ROOT = Path(__file__).resolve().parents[1]


class ParityTests(unittest.TestCase):
    def setUp(self):
        self.case = load_file(ROOT / 'examples/case-v2-synthetic.json')
        self.stages = load_file(ROOT / 'examples/intake-stages-synthetic.json')

    def complete(self):
        instructions = self.case['instructions']
        instructions.update({key: 'fictional' for key in instructions})
        instructions.update(as_of_instant='2026-12-12T10:00:00Z', alternative_routes=[], urgent_dates=[])

    def cli(self, scope=None):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'case.json'
            path.write_text(json.dumps(self.case))
            args = [sys.executable, '-m', 'src.task_check', 'case-v2', str(path)]
            if scope:
                stages = Path(tmp) / 'stages.json'
                stages.write_text(json.dumps(self.stages))
                args.extend(['--task', scope, '--stages', str(stages)])
            proc = subprocess.run(args, capture_output=True, cwd=ROOT, text=True)
            result = json.loads(proc.stdout)
            self.assertEqual(proc.returncode, 1 if not result['valid'] else 2 if result['status'] == 'blocked' else 0)
            return result

    def test_initial_and_supported_scope(self):
        result = review('case-v2', self.case)
        self.assertEqual(result, self.cli())
        self.assertEqual(len(result['blockers']), 9)
        self.assertEqual(result, case_report.report(self.case)['result'])
        self.assertEqual(result, task_check.task_result(case_contract.validate(self.case)))
        self.assertIsNone(result['decision'])
        self.complete()
        self.assertEqual(self.cli('intake')['status'], 'provisional_human_review_required')
        service = self.cli('service')
        self.assertEqual(service, task_check.task_result(workflow.validate_case_workflow(self.case, self.stages, 'service')))
        for stage in ['route-assessment', 'service']:
            self.assertIn('unresolved stage: ' + stage, service['blockers'])

    def test_case_blockers_survive_valid_callbacks(self):
        self.complete()
        self.case['graph']['matter']['synthetic'] = True
        self.case['instructions']['urgent_dates'] = ['2026-12-11']
        scopes = {r: {'task': 'synthetic', 'document_ids': [], 'prior_roles': []} for r in team.ROLES}
        calls = []
        def respond(role, payload):
            calls.append(role)
            return {'role': role, 'finding_keys': ['hearing.listed'],
                    'checks': {k: {'status': 'pass', 'basis': 'fictional'} for k in team.CHECKS[role]}}
        summary = team.run_synthetic(self.case, scopes, respond)['summary']
        self.assertTrue(summary['valid'])
        self.assertEqual(calls, list(team.ROLES))
        for result in [summary, self.cli('intake'), case_report.report(self.case)['result'],
                       case_contract.validate(self.case), workflow.validate_case_workflow(self.case, self.stages, 'intake')]:
            self.assertIn('urgent date requires review (past): 2026-12-11', result['blockers'])
        self.case['schema_version'] = 3
        calls.clear()
        self.assertFalse(self.cli('intake')['valid'])
        with self.assertRaises(ValueError):
            team.run_synthetic(self.case, scopes, respond)
        self.assertFalse(calls)

    def test_scope_is_bound_even_when_results_match(self):
        first = scoped_report(self.case, self.stages, 'intake')
        self.stages[0]['basis'] = 'Changed review note'
        second = scoped_report(self.case, self.stages, 'intake')
        self.assertEqual(first['result'], second['result'])
        self.assertNotEqual(first['report_sha256'], second['report_sha256'])
        self.assertEqual(first['snapshot_sha256'], case_report.report(self.case)['snapshot_sha256'])
        self.complete()
        del self.stages[0]['anchors'][0]['end']
        self.assertEqual(self.cli()['status'], 'provisional_human_review_required')
        self.assertEqual(self.cli('intake')['status'], 'blocked')

    def test_incomplete_or_incorrect_scope_never_downgrades(self):
        self.complete()
        for args in [dict(task='intake'), dict(stages=self.stages), dict(task='intake', stages=None),
                     dict(task=None, stages=None), dict(task='other', stages=[])]:
            self.assertFalse(review('case-v2', self.case, **args)['valid'])
        self.assertFalse(review('case-v2', self.case['graph'], task='intake', stages=self.stages)['valid'])
        self.assertFalse(review('case-graph', self.case['graph'], task='intake', stages=self.stages)['valid'])
