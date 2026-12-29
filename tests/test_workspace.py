"""Temporary fictional workspaces, separate connections and rollback controls."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from src.json_input import load_file
from src.workspace.repository import Workspace, Conflict

ROOT = Path(__file__).resolve().parents[1]


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'private'
        self.case = load_file(ROOT / 'examples/case-v2-synthetic.json')
        self.case['graph']['matter']['synthetic'] = True
        self.db = Workspace.create(self.path)
        self.mid = self.case['graph']['matter']['matter_id']

    def test_reopen_replay_and_diff(self):
        first = self.db.save(self.case, base=0, request_id='q1')
        self.assertEqual(first['revision'], 1)
        self.assertEqual(first['status'], 'blocked')
        self.assertEqual(Workspace(self.path).save(self.case, base=0, request_id='q1'), first)
        self.case['instructions']['scope'] = 'Check missing order'
        with self.assertRaises(Conflict):
            self.db.save(self.case, base=0, request_id='q1')
        with self.assertRaises(Conflict):
            self.db.save(self.case, base=0, request_id='q2')
        self.db.save(self.case, base=1, request_id='q2')
        self.assertIsNone(self.db.read(self.mid, 1)['instructions']['scope'])
        self.assertEqual(self.db.read(self.mid, 2), self.case)
        changes = self.db.compare(self.mid, 1, 2)
        self.assertTrue(changes['changes'])
        self.assertNotIn('Check missing order', json.dumps(changes))
        with self.assertRaises(ValueError):
            self.db.read('another', 1)

    def test_reject_invalid_nonfiction_and_reinitialisation(self):
        with self.assertRaises(FileExistsError):
            Workspace.create(self.path)
        for value in (False, 1, None):
            self.case['graph']['matter']['synthetic'] = value
            with self.assertRaises(ValueError):
                self.db.save(self.case, base=0, request_id='bad')
        with self.assertRaises(ValueError):
            self.db.save({'schema_version': 5}, base=0, request_id='x')

    def test_concurrent_writers(self):
        self.db.save(self.case, base=0, request_id='q1')
        def writer(key):
            try:
                return Workspace(self.path).save(self.case, base=1, request_id=key)['revision']
            except Conflict:
                return 'conflict'
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(pool.map(writer, ['q2', 'q3']), [2, 'conflict'])

    def test_journal_failure_rolls_back_and_bad_digest_blocks(self):
        self.db.save(self.case, base=0, request_id='q1')
        with sqlite3.connect(self.db.path) as con:
            con.execute("CREATE TRIGGER fail BEFORE INSERT ON journal BEGIN SELECT RAISE(ABORT,'stop'); END")
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.save(self.case, base=1, request_id='q2')
        with sqlite3.connect(self.db.path) as con:
            self.assertEqual(con.execute('SELECT head FROM matter').fetchone(), (1,))
            self.assertEqual(con.execute('SELECT COUNT(*) FROM revision').fetchone(), (1,))
            con.execute("UPDATE revision SET digest='changed'")
        with self.assertRaises(ValueError):
            self.db.read(self.mid, 1)

    def test_cli(self):
        source = self.path.parent / 'sample.json'
        source.write_text(json.dumps(self.case))
        def run(*args):
            return subprocess.run([sys.executable, '-m', 'src.workspace', '--root', str(self.path), *args],
                                  cwd=ROOT, text=True, capture_output=True)
        result = run('import', '--case', str(source), '--request-id', 'cli1')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['status'], 'blocked')
        check = run('check', self.mid, '--revision', '1', '--task', 'intake',
                    '--stages', 'examples/intake-stages-synthetic.json')
        self.assertEqual(check.returncode, 2)
        self.assertIsNone(json.loads(check.stdout)['result']['decision'])
        self.assertNotIn('Fictional order', check.stdout)
        self.assertEqual(run('import', '--case', str(source), '--request-id', 'cli2').returncode, 3)

    def test_combined_packet_binds_inputs_and_rejects_cross_case_reuse(self):
        from src.workspace.packet import packet
        from src.review_service import digest
        from test_service_matrix import fixture
        case, matrix = fixture()
        case['graph']['matter']['synthetic'] = True
        matrix['snapshot_sha256'] = digest(case)
        self.db.save(case, base=0, request_id='p1')
        query = dict(rule_id='cpr.6.14', jurisdiction='england-and-wales', court='fictional court',
                     route='part8', document_type='claim-form', party_role='claimant',
                     trigger='service_step', event_date='2026-07-01', as_of='2026-12-12')
        stages = load_file(ROOT / 'examples/intake-stages-synthetic.json')
        result = packet(self.db, self.mid, 1, stages, matrix, query)
        self.assertTrue(result['valid'], result['errors'])
        self.assertEqual(result['status'], 'blocked')
        self.assertEqual(len(result['service']['rows']), 2)
        self.assertIn('authority document type does not cover the supplied pack', result['blockers'])
        self.assertFalse(result['deadline_calculated'])
        self.assertEqual(result.pop('packet_sha256'), digest(result))
        case['instructions']['scope'] = 'new fictional scope'
        self.db.save(case, base=1, request_id='p2')
        changed = packet(self.db, self.mid, 2, stages, matrix, query)
        self.assertFalse(changed['valid'])
        self.assertTrue(changed['previous_changes']['stale'])
        self.assertIn('service: service matrix snapshot mismatch', changed['errors'])
        query['route'] = 'company-charge'
        self.assertFalse(packet(self.db, self.mid, 1, stages, matrix, query)['valid'])

    def test_symlink_and_unknown_schema(self):
        alias = self.path.parent / 'alias'
        alias.symlink_to(self.path, target_is_directory=True)
        with self.assertRaises(ValueError):
            Workspace(alias)
        with sqlite3.connect(self.db.path) as con:
            con.execute('PRAGMA user_version=99')
        with self.assertRaises(ValueError):
            self.db.save(self.case, base=0, request_id='schema')

    def test_documented_two_recipient_walkthrough(self):
        self.db.save(load_file(ROOT / 'examples/workspace-case-synthetic.json'), base=0, request_id='example')
        proc = subprocess.run([sys.executable, '-m', 'src.workspace', '--root', str(self.path),
                               'packet', 'SYN-001', '--revision', '1',
                               '--stages', 'examples/intake-stages-synthetic.json',
                               '--matrix', 'examples/workspace-matrix-synthetic.json',
                               '--authority', 'examples/workspace-authority-synthetic.json'],
                              cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 2, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertTrue(data['valid'])
        self.assertIn('attempt missing', data['service']['rows'][1]['blockers'])
        self.assertTrue(data['authority']['candidates'])
        self.assertNotIn('example.invalid', proc.stdout)
        self.assertNotIn('Fictional order', proc.stdout)
