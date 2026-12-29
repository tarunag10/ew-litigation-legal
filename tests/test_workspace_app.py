"""Headless checks for the shared read-only view and standalone text app."""
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from src.json_input import load_file
from src.workspace.app import EXAMPLE, SECTIONS, clean, detail, portfolio, reader
from src.workspace.repository import Workspace


class StandaloneTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / 'sample'
        self.store = Workspace.create(self.folder)
        self.path = self.store.path
        self.case = load_file(EXAMPLE)
        self.store.save(self.case, base=0, request_id='seed')

    def test_filter_navigation_and_read_only(self):
        data = self.path.read_bytes()
        row, = portfolio(self.path, 'PART8')
        self.assertEqual(portfolio(self.path, 'unrelated'), [])
        screens = {tab: detail(self.path, row, tab) for tab in SECTIONS}
        self.assertIn('hearing.listed', screens['Review'])
        self.assertIn('2027-01-15', screens['Dates'])
        self.assertIn('paragraph 1', screens['Evidence'])
        self.assertNotIn('source_base64', screens['Evidence'])
        self.assertIn('First revision', screens['Changes'])
        self.assertIn('Currency unchecked', screens['Research'])
        with reader(self.path) as db, self.assertRaises(sqlite3.OperationalError):
            db.execute('DELETE FROM journal')
        self.assertEqual(self.path.read_bytes(), data)

    def test_retire_old_selection_and_preserve_urgency(self):
        old, = portfolio(self.path)
        self.case['instructions']['urgent_dates'] = ['2027-01-12', '2026-12-09']
        self.store.save(self.case, base=1, request_id='second')
        with self.assertRaises(ValueError):
            detail(self.path, old, 'Review')
        new, = portfolio(self.path, 'blocked')
        self.assertEqual(new.earliest, '2026-12-09')
        for tab in SECTIONS:
            self.assertIn('2027-01-12', detail(self.path, new, tab))
        self.assertIn('stale', detail(self.path, new, 'Changes'))

    def test_control_characters_and_invalid_selection(self):
        self.assertNotIn('\x1b', clean('input\x1b[2J'))
        self.assertNotIn('\u202e', clean('bad\u202e'))
        row, = portfolio(self.path)
        with self.assertRaises(ValueError):
            detail(self.path, row, 'release')

    def test_invalid_workspace(self):
        with self.assertRaises(ValueError):
            portfolio(self.path.parent / 'other')
        with sqlite3.connect(self.path) as db:
            db.execute('PRAGMA user_version=2')
        db.close()
        with self.assertRaises(ValueError):
            portfolio(self.path)

    def test_terminal_first_run_and_refusal(self):
        root = self.folder.parent / 'second'
        cmd = [sys.executable, '-m', 'src.workspace.app', '--root', str(root), '--sample', '--terminal']
        result = subprocess.run(cmd, input='/SYN\n1 Dates\nq\n', text=True, capture_output=True,
                                cwd=EXAMPLE.parents[1], timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('Recorded events', result.stdout)
        self.assertNotIn('source_base64', result.stdout)
        repeat = subprocess.run(cmd, input='q\n', text=True, capture_output=True,
                                cwd=EXAMPLE.parents[1], timeout=15)
        self.assertEqual(repeat.returncode, 1)
        self.assertNotIn(str(root), repeat.stderr)

    def test_confirm_and_stale_edit(self):
        from src.workspace.app import edit
        entry, = portfolio(self.path)
        def save(value, confirm=True, field='scope'):
            return edit(self.path,entry,field,value,lambda _:confirm)
        self.assertFalse(save('Cancelled',False))
        for name,value in [('urgent_dates','today'),('scope','\x1b'),('scope',' ')]:
            with self.assertRaises(ValueError):
                save(value,field=name)
        self.assertTrue(save('New scope'))
        self.assertEqual(self.store.read(entry.mid,1),self.case)
        self.assertEqual(self.store.read(entry.mid,2)['instructions']['scope'],'New scope')
        with self.assertRaises(ValueError):
            save('Stale change')

    def test_terminal_edit(self):
        run = subprocess.run([sys.executable,'-m','src.workspace.app','--terminal','--edit',
                              '--root',str(self.folder)],input='1 edit\nscope\nReview attribution\nSAVE\nq\n',
                             text=True,capture_output=True)
        self.assertEqual(run.returncode,0)
        self.assertIn('Revision saved.',run.stdout)
        self.assertEqual(portfolio(self.path)[0].number,2)
