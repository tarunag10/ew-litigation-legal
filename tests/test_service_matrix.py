"""Synthetic inventory tests, including positive controls without legal decisions."""
import base64
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from src.case_report import canonical_bytes
from src.service_matrix import validate


def evidence(case, name, record):
    raw = canonical_bytes(record)
    text = raw.decode()
    digest = hashlib.sha256(raw).hexdigest()
    case['graph']['matter']['documents'].append({
        'id': name, 'version': '1', 'matter_id': 'SYN-001', 'superseded': False,
        'text': text, 'text_sha256': digest, 'status': 'available', 'locations_complete': True,
        'locations': [{'locator': 'paragraph 1', 'text': text, 'coverage': 'complete'}],
        'source_format': 'text', 'source_sha256': digest, 'source_base64': base64.b64encode(raw).decode()})
    return dict(document_id=name, document_version='1', locator='paragraph 1', quote=text,
                start=0, end=len(text))


def fixture():
    case = json.loads((Path(__file__).resolve().parents[1] / 'examples/case-v2-synthetic.json').read_text())
    case['instructions'] = dict.fromkeys(case['instructions'], 'fictional')
    case['instructions'].update(as_of_instant='2026-12-12T10:00:00Z', alternative_routes=[], urgent_dates=[])
    matrix = dict(schema_version=2, matter_id='SYN-001', requirements=[], attempts=[])
    for i in ('1', '2'):
        case['graph']['parties'].append(dict(id='R'+i, role='respondent'))
        scope = dict(recipient='R'+i, capacity='respondent', purpose='service', actor='party',
                     territory='england-and-wales', document_class='other', method='email',
                     address='r'+i+'@example.invalid', documents={'D01': '1'})
        basis = dict(scope, matter_id='SYN-001', requirement_id='Q'+i)
        ref = evidence(case, 'B'+i, dict(basis, record='basis'))
        matrix['requirements'].append(dict(scope, id='Q'+i, basis=ref, orders=[], reviewer='fictional'))
        step = dict(timestamp='2026-07-01T11:00:00Z', time_zone='UTC')
        proof = evidence(case, 'P'+i, dict(basis, **step, attempt_id='A'+i, record='proof'))
        matrix['attempts'].append(dict(step, id='A'+i, requirement_id='Q'+i,
                                       status='recorded', proof=proof, receipt=None, challenges=[]))
    matrix['snapshot_sha256'] = hashlib.sha256(canonical_bytes(case)).hexdigest()
    return case, matrix


class ServiceMatrixTests(unittest.TestCase):
    def setUp(self):
        self.case, self.matrix = fixture()
        self.req = self.matrix['requirements'][0]
        self.step = self.matrix['attempts'][0]

    def test_complete_inventory_cannot_approve(self):
        original = copy.deepcopy(self.matrix)
        result = validate(self.case, self.matrix)
        self.assertTrue(result['valid'], result)
        self.assertEqual(result['status'], 'blocked')
        self.assertIsNone(result['decision'])
        self.assertFalse(result['deadline_calculated'])
        self.assertEqual(self.matrix, original)
        self.assertEqual(len(result['rows']), 2)
        for row in result['rows']:
            self.assertEqual(row['inventory'], 'provisional_human_review_required', row)
            self.assertEqual(row['london_step'], '2026-07-01T12:00:00+01:00')

    def test_missing_attempt_and_reused_proof(self):
        second = self.matrix['attempts'].pop()
        rows = validate(self.case, self.matrix)['rows']
        self.assertIn('attempt missing', rows[1]['blockers'])
        second['proof'] = self.step['proof']
        self.matrix['attempts'].append(second)
        rows = validate(self.case, self.matrix)['rows']
        self.assertFalse(rows[0]['blockers'])
        self.assertIn('step proof does not establish exact scope', rows[1]['blockers'])

    def test_material_changes_invalidate_scope(self):
        for key, value in [('documents', {'D01': '1', 'annex': '1'}), ('documents', {'D01': '2'}),
                           ('purpose', 'notification'), ('method', 'post'), ('capacity', 'solicitor'),
                           ('address', 'changed@example.invalid'), ('territory', 'overseas'),
                           ('basis', None), ('orders', [self.req['basis']]), ('orders', None)]:
            with self.subTest(key=key):
                matrix = copy.deepcopy(self.matrix)
                matrix['requirements'][0][key] = value
                rows = validate(self.case, matrix)['rows']
                self.assertEqual(rows[0]['inventory'], 'incomplete')
                self.assertFalse(rows[1]['blockers'])

    def test_receipt_does_not_replace_step_or_cure_challenge(self):
        for change in [dict(proof=None, receipt=self.step['proof']), dict(status='bounced'),
                       dict(status='planned'), dict(status='returned'), dict(challenges=['disputed']),
                       dict(timestamp='2026-07-01T11:00:00+01:00'), dict(time_zone='Europe/London')]:
            matrix = copy.deepcopy(self.matrix)
            matrix['attempts'][0].update(change)
            self.assertEqual(validate(self.case, matrix)['rows'][0]['inventory'], 'incomplete')

    def test_prior_failure_preserved(self):
        self.matrix['attempts'].append(dict(self.step, id='retry'))
        self.step['status'] = 'bounced'
        rows = validate(self.case, self.matrix)['rows']
        self.assertIn('attempt requires review: bounced', rows[0]['blockers'])
        self.assertIn('step proof does not establish exact scope', rows[1]['blockers'])

    def test_unknown_and_malformed_references(self):
        for change in (dict(id='A2'), dict(requirement_id='missing'), dict(status='approved'),
                       dict(proof={'quote': 'invented'}), dict(deemed_date='today')):
            matrix = copy.deepcopy(self.matrix)
            matrix['attempts'][0].update(change)
            self.assertFalse(validate(self.case, matrix)['valid'])
        self.case['instructions']['urgent_dates'] = ['2026-12-11']
        self.assertFalse(validate(self.case, self.matrix)['valid'])
        self.matrix['snapshot_sha256'] = hashlib.sha256(canonical_bytes(self.case)).hexdigest()
        self.assertIn('urgent date requires review (past): 2026-12-11', validate(self.case, self.matrix)['blockers'])

    def test_cli_no_evidence_in_report(self):
        with tempfile.TemporaryDirectory() as directory:
            paths = [Path(directory) / name for name in ('case.json', 'matrix.json')]
            for path, data in zip(paths, (self.case, self.matrix)):
                path.write_text(json.dumps(data))
            run = subprocess.run([sys.executable, '-m', 'src.service_matrix', *paths],
                                 cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True)
            self.assertEqual(run.returncode, 2, run.stderr)
            self.assertEqual(len(json.loads(run.stdout)['rows']), 2)
            self.assertNotIn('example.invalid', run.stdout)
