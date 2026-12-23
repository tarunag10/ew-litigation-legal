"""Synthetic v2 snapshots only. No source or decision is certified here."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import unittest

from src.case_report import report
from src.review_changes import compare

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / 'examples/case-v2-synthetic.json'


def stale(result):
    return {item['subject_id']: item for item in result['stale']}


class ChangeTests(unittest.TestCase):
    def setUp(self):
        self.before = json.loads(FIXTURE.read_text())
        self.before['obligations'].append(dict(id='O1', event_id='E1', description='Prepare',
                                               status='reviewed', due_date='2027-01-14'))
        self.after = copy.deepcopy(self.before)
        self.graph = self.after['graph']
        self.matter = self.graph['matter']

    def test_no_change_preserves_blockers_and_existing_snapshot_hash(self):
        result = compare(self.before, json.loads(json.dumps(self.before, sort_keys=True)))
        self.assertEqual(result['before_sha256'], report(self.before)['snapshot_sha256'])
        self.assertEqual(result['before_sha256'], result['after_sha256'])
        self.assertEqual(result['changes'], [])
        self.assertEqual(result['stale'], [])
        self.assertEqual(result['status'], 'blocked')
        self.assertIsNone(result['decision'])

    def test_unblocked_no_change(self):
        self.before['obligations'] = []
        instructions = self.before['instructions']
        instructions.update({k: 'fictional' for k in instructions})
        instructions.update(as_of_instant='2026-12-12T10:00:00Z', urgent_dates=[], alternative_routes=[])
        result = compare(self.before, self.before)
        self.assertEqual(result['status'], 'provisional_human_review_required')
        self.assertTrue(result['human_review_required'])

    def test_changed_document_reaches_actions_and_obligations_privately(self):
        self.matter['documents'][0]['superseded'] = True
        snapshots = copy.deepcopy((self.before, self.after))
        result = compare(self.before, self.after)
        self.assertEqual((self.before, self.after), snapshots)
        self.assertEqual(result['after_sha256'], report(self.after)['snapshot_sha256'])
        self.assertEqual(set(stale(result)), {'A1', 'hearing.listed', 'O1', 'E1'})
        self.assertEqual(stale(result)['O1']['dependency']['subject_id'], 'D01')
        self.assertNotIn('Fictional order', json.dumps(result))
        self.assertNotIn('supervisor', json.dumps(result))
        self.assertNotIn('2027-01-14', json.dumps(result))
        self.assertNotIn('SYN-001', json.dumps(result))

    def test_authority_scope_and_stable_issue_identity(self):
        for case in (self.before, self.after):
            matter = case['graph']['matter']
            matter['authorities'] = [dict(id='A1', url='https://example.org', pinpoint='1',
                                           status='verified', checked_on=matter['as_of'])]
            matter['findings'][0]['authority_ids'] = ['A1']
        self.matter['authorities'][0]['pinpoint'] = '2'
        first = stale(compare(self.before, self.after))
        self.assertEqual(set(first), {'hearing.listed', 'A1'})
        self.assertEqual(first['A1']['dependency']['subject_type'], 'authority')
        self.matter['authorities'][0]['pinpoint'] = '3'
        second = stale(compare(self.before, self.after))
        self.assertEqual(first['A1']['issue_id'], second['A1']['issue_id'])
        self.assertNotEqual(first['A1']['dependency_digests'], second['A1']['dependency_digests'])

    def test_order_version_and_unrelated_document(self):
        self.matter['documents'].append(dict(self.matter['documents'][0], id='D02'))
        added = compare(self.before, self.after)
        self.assertEqual(added['changes'][0]['change'], 'added')
        self.assertEqual(added['stale'], [])
        self.assertEqual(compare(self.after, self.before)['changes'][0]['change'], 'removed')
        self.matter['documents'][0]['version'] = '2'
        self.matter['findings'][0]['evidence'][0]['document_version'] = '2'
        self.graph['events'][0]['evidence'][0]['document_version'] = '2'
        self.assertIn('O1', stale(compare(self.before, self.after)))

    def test_conflict_addition_removal_and_competing_date(self):
        self.graph['events'].append(dict(self.graph['events'][0], id='E2', date='2027-01-16', status='disputed'))
        self.assertIn('O1', stale(compare(self.before, self.after)))
        self.graph['events'][1]['date'] = '2027-01-15'
        prior = copy.deepcopy(self.after)
        self.graph['conflicts'] = [dict(id='C1', event_ids=['E1', 'E2'], description='Dispute')]
        for old, new in [(prior, self.after), (self.after, prior)]:
            result = stale(compare(old, new))
            self.assertEqual(set(result), {'E1', 'E2', 'O1'})
            self.assertEqual(result['O1']['dependency']['subject_id'], 'C1')

    def test_obligation_and_global_changes(self):
        self.after['obligations'][0]['due_date'] = None
        self.assertEqual(set(stale(compare(self.before, self.after))), {'O1'})
        self.after['instructions']['scope'] = 'Private text'
        result = compare(self.before, self.after)
        self.assertIn('A1', stale(result))
        self.assertNotIn('Private text', json.dumps(result))

    def test_invalid_and_cross_matter_rejected(self):
        with self.assertRaises(ValueError):
            compare({}, self.after)
        self.matter['matter_id'] = 'OTHER'
        self.matter['documents'][0]['matter_id'] = 'OTHER'
        self.assertTrue(report(self.after)['result']['valid'])
        with self.assertRaisesRegex(ValueError, 'same matter'):
            compare(self.before, self.after)

    def test_cli_private_error_and_blocked_status(self):
        cmd = [sys.executable, '-m', 'src.review_changes', str(FIXTURE)]
        run = subprocess.run(cmd + [str(FIXTURE)], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(run.returncode, 2)
        self.assertEqual(json.loads(run.stdout)['changes'], [])
        failed = subprocess.run(cmd + ['sensitive-name.json'], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(failed.returncode, 1)
        self.assertNotIn('sensitive-name', failed.stderr)
