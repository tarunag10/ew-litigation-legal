import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from src.json_input import load_file
from src.workspace.repository import Workspace, Conflict
from src.workspace.app import portfolio, detail

ROOT = Path(__file__).resolve().parents[1]


class IssueTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)/'work'
        self.store = Workspace.create(self.root)
        self.case = load_file(ROOT/'examples/case-v2-synthetic.json')
        self.case['graph']['matter']['synthetic'] = True
        self.mid = 'SYN-001'
        self.save(0)

    def save(self, base):
        self.store.save(self.case,base=base,request_id=str(base))

    def change(self, item, action='assign', **extra):
        event = dict(issue_id=item['issue_id'], expected=item['version'], action=action,
                     actor='Reviewer', reason='Checked fictional order')
        if action=='assign':
            event.update(owner_id='Alex',review_by='2027-01-03',next_action='Obtain evidence')
        return self.store.track(self.mid,item['revision'],dict(event,**extra))

    def test_assignment_and_conflict(self):
        initial = self.store.issues(self.mid,1)
        self.assertEqual(len(initial['issues']),9)
        item = initial['issues'][0]
        self.change(item)
        with self.assertRaises(Conflict):
            self.change(item)
        updated = Workspace(self.root).issues(self.mid,1)['issues'][0]
        self.assertEqual(updated['owner_id'],'Alex')
        with self.assertRaises(ValueError):
            self.change(updated,'recheck')
        self.save(1)
        with self.assertRaises(Conflict):
            self.change(updated)
        self.assertEqual(self.store.issues(self.mid,2)['issues'][0]['owner_id'],'Alex')

    def test_dependency_reopens_through_unchanged_revision(self):
        doc = self.case['graph']['matter']['documents'][0]
        doc['superseded'] = True
        self.save(1)
        def event(n):
            return next(x for x in self.store.issues(self.mid,n)['issues'] if x['subject_id']=='E1')
        self.assertEqual(event(2)['dependency']['subject_id'],'D01')
        self.change(event(2))
        self.change(event(2),'recheck')
        self.save(2)
        self.assertEqual(event(3)['state'],'rechecked')
        doc['superseded'] = False
        self.save(3)
        self.assertEqual(event(4)['state'],'stale')
        self.assertEqual(event(4)['owner_id'],'Alex')
        self.assertEqual(event(4)['issue_id'],event(2)['issue_id'])
        self.assertEqual(event(2)['state'],'rechecked')
        self.assertIn('Alex',detail(self.store.path,portfolio(self.store.path)[0],'Issues'))

    def test_invalid_changes_are_atomic(self):
        initial = self.store.issues(self.mid,1)
        item = initial['issues'][0]
        for change in (dict(review_by='2026-02-29'),dict(actor=' '),dict(owner_id='bad\nname'),
                       dict(reason=''),dict(approved=True),dict(created_utc='2027-01-01')):
            with self.assertRaises(ValueError):
                self.change(item,**change)
        self.assertEqual(initial,self.store.issues(self.mid,1))
        self.change(item)
        with self.store._open() as db:
            db.execute("UPDATE issue_event SET checksum='broken'")
        with self.assertRaises(ValueError):
            self.store.issues(self.mid,1)

    def test_parallel_writers_and_cross_matter(self):
        from concurrent.futures import ThreadPoolExecutor
        item = self.store.issues(self.mid,1)['issues'][0]
        def write(owner):
            try:
                self.change(item,owner_id=owner)
                return True
            except Conflict:
                return False
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sum(pool.map(write,['First','Second'])),1)
        self.assertEqual(len(self.store.issues(self.mid,1)['history']),1)
        with self.assertRaises(Conflict):
            self.store.track('other',1,{})

    def test_retire_and_reintroduce(self):
        def issue(n):
            return next(i for i in self.store.issues(self.mid,n)['issues'] if i['subject_id']=='scope')
        self.change(issue(1))
        self.case['instructions']['scope']='Fictional instruction'
        self.save(1)
        self.assertEqual(issue(2)['state'],'retired')
        self.case['instructions']['scope']=None
        self.save(2)
        self.assertEqual(issue(3)['state'],'open')
        self.assertIsNone(issue(3)['owner_id'])
        self.assertEqual(issue(3)['issue_id'],issue(1)['issue_id'])

    def test_command_and_case_hash(self):
        from src.review_service import report
        def run(*args):
            return subprocess.run([sys.executable,'-m','src.workspace','--root',str(self.root),*args],
                                  cwd=ROOT,text=True,capture_output=True)
        result = run('issues',self.mid,'--revision','1')
        self.assertEqual(result.returncode,2)
        queue = json.loads(result.stdout)
        item = queue['issues'][0]
        path = self.root/'event.json'
        path.write_text(json.dumps(dict(issue_id=item['issue_id'],expected=item['version'],
                                       action='assign',actor='Fictional',reason='Missing evidence',
                                       owner_id='Owner',review_by='2027-01-01',next_action='Obtain evidence')))
        args = ('track',self.mid,'--revision','1','--event',str(path))
        self.assertEqual(run(*args).returncode,0)
        self.assertEqual(run(*args).returncode,3)
        self.assertEqual(queue['report_sha256'],report(self.case)['report_sha256'])
        self.assertEqual(self.store.read(self.mid,1),self.case)

    def test_scoped_actions_and_neutral_key_order(self):
        graph = self.case['graph']
        graph['actions'][0]['status']='in_progress'
        graph['matter']['findings'][0]['severity']='critical'
        self.save(1)
        view = self.store.issues(self.mid,2)
        self.assertTrue(any(i['check_id']=='action.pending' for i in view['issues']))
        finding = next(i for i in view['issues'] if i['check_id']=='finding.review')
        self.assertEqual(finding['severity'],'critical')
        self.assertTrue(finding['supporting_anchor_ids'])
        self.case = json.loads(json.dumps(self.case,sort_keys=True))
        self.save(2)
        later = self.store.issues(self.mid,3)
        self.assertEqual(view['report_sha256'],later['report_sha256'])
        self.assertEqual([i['issue_id'] for i in view['issues']],[i['issue_id'] for i in later['issues']])
        self.assertEqual(view['pending'],later['pending'])
