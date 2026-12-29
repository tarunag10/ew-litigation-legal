import importlib.util
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from src.json_input import load_file
from src.workspace import vault
from src.workspace.app import portfolio, reader, detail
from src.workspace.repository import Conflict

PASSWORD = 'fictional-only-vault-pass'
RECOVERY = 'fictional-only-recovery-password'
NEW = 'different-fictional-password'


@unittest.skipUnless(os.name == 'posix' and importlib.util.find_spec('cryptography'), 'optional POSIX vault')
class VaultTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.live = self.folder/'live'
        self.copy = self.folder/'copy'
        self.other = self.folder/'other'
        self.v = vault.Vault.create(self.live,PASSWORD)
        self.case = load_file(Path(__file__).resolve().parents[1]/'examples/case-v2-synthetic.json')
        self.case['graph']['matter']['synthetic'] = True
        self.mid = self.case['graph']['matter']['matter_id']

    def test_encrypted_history_and_restore(self):
        receipt = self.v.save(self.case,base=0,request_id='new')
        self.assertEqual(receipt['status'],'blocked')
        self.case['instructions']['scope'] = 'Private fictional scope'
        self.v.save(self.case,base=1,request_id='revise')
        original = self.v.verify()
        self.assertEqual(original['revisions'],2)
        result = self.v.backup(self.copy,RECOVERY)
        for path in (self.v.path,self.copy/'backup.ewl'):
            self.assertNotIn(b'Private fictional scope',path.read_bytes())
            self.assertEqual(path.stat().st_mode & 0o077,0)
        self.assertEqual(vault.Vault.restore(self.copy,RECOVERY,result['backup_sha256'],self.other,NEW),original)
        restored = vault.Vault(self.other,NEW)
        self.assertEqual(restored.read(self.mid,2),self.case)
        self.assertNotEqual(restored.path.read_bytes(),self.v.path.read_bytes())
        entry, = portfolio(restored)
        self.assertIn('Private fictional scope',detail(restored,entry,'Intake'))
        with reader(restored) as db, self.assertRaises(sqlite3.OperationalError):
            db.execute('DELETE FROM journal')
        with self.assertRaises(Conflict):
            restored.save(self.case,base=1,request_id='stale')
        with self.assertRaises(FileExistsError):
            vault.Vault.restore(self.copy,RECOVERY,result['backup_sha256'],self.other,NEW)

    def test_wrong_credentials_and_damage(self):
        with self.assertRaises(ValueError):
            vault.Vault(self.live,NEW).verify()
        with self.assertRaises(ValueError):
            self.v.backup(self.copy,PASSWORD)
        receipt = self.v.backup(self.copy,RECOVERY)
        for key, sha in ((PASSWORD,receipt['backup_sha256']),(RECOVERY,'0'*64)):
            with self.assertRaises(ValueError):
                vault.Vault.restore(self.copy,key,sha,self.other,NEW)
            self.assertFalse(self.other.exists())
        data = bytearray(self.v.path.read_bytes())
        data[-1] ^= 1
        self.v.path.write_bytes(data)
        with self.assertRaises(ValueError):
            self.v.verify()

    def test_atomic_publication_and_permissions(self):
        old = self.v.path.read_bytes()
        with patch('src.workspace.vault.os.replace',side_effect=OSError('disk error')), self.assertRaises(OSError):
            self.v.save(self.case,base=0,request_id='one')
        self.assertEqual(self.v.path.read_bytes(),old)
        self.assertEqual(list(self.live.resolve().iterdir()),[self.v.path])
        self.v.path.chmod(0o644)
        with self.assertRaises(ValueError):
            self.v.verify()

    def test_replay_and_busy_writer(self):
        r = self.v.save(self.case,base=0,request_id='one')
        self.assertEqual(r,self.v.save(self.case,base=0,request_id='one'))
        with vault.lock(self.v.path.parent), self.assertRaises(BlockingIOError):
            self.v.verify()
        with self.assertRaises(ValueError):
            vault.Vault.create(self.other,'short')
        self.assertFalse(self.other.exists())

    def test_migrate_without_altering_source(self):
        source = vault.Workspace.create(self.other)
        source.save(self.case,base=0,request_id='old')
        original = source.path.read_bytes()
        result = vault.Vault.migrate(self.other,self.copy,PASSWORD)
        self.assertEqual(result['revisions'],1)
        migrated = vault.Vault(self.copy,PASSWORD)
        self.assertEqual(migrated.read(self.mid,1),self.case)
        self.assertEqual(migrated.save(self.case,base=0,request_id='old')['revision'],1)
        self.assertEqual(source.path.read_bytes(),original)

    def test_issue_history_survives_migration_edit_and_recovery(self):
        source = vault.Workspace.create(self.other)
        source.save(self.case,base=0,request_id='old')
        item = source.issues(self.mid,1)['issues'][0]
        request = dict(issue_id=item['issue_id'],expected=item['version'],actor='First',
                       action='assign',reason='Fictional scope review',owner_id='PrivateReviewOwner',
                       review_by='2026-12-28',next_action='Request instructions')
        receipt = source.track(self.mid,1,request)
        vault.Vault.migrate(self.other,self.copy,PASSWORD)
        store = vault.Vault(self.copy,PASSWORD)
        self.assertEqual(store.issues(self.mid,1),source.issues(self.mid,1))
        store.track(self.mid,1,dict(request,expected=receipt['issue']['version'],actor='Second'))
        store.save(self.case,base=1,request_id='new')
        backup = self.folder/'backup'
        target = self.folder/'target'
        info = store.backup(backup,RECOVERY)
        self.assertNotIn(b'PrivateReviewOwner',(backup/'backup.ewl').read_bytes())
        vault.Vault.restore(backup,RECOVERY,info['backup_sha256'],target,NEW)
        result = vault.Vault(target,NEW).issues(self.mid,2)
        self.assertEqual(result,store.issues(self.mid,2))
        self.assertEqual([e['actor'] for e in result['history']],['First','Second'])

    def test_originals_and_anchored_review_survive_recovery(self):
        from src.workspace import intake
        self.v.save(self.case,base=0,request_id='seed')
        original = self.folder/'order.txt'
        original.write_bytes(b'Confidential fictional order')
        intake.ingest(self.v,self.mid,1,'add',original,dict(document_id='X',version='one',
                      privilege='internal',origin='Fictional order',received='2026-12-23',expected=1))
        anchors = intake.search(self.v.read(self.mid,2),'fictional order')['hits']
        self.assertEqual(len(anchors),1)
        review = dict(actor='Reviewer',reason='Example',outcome='uncertain',anchors=anchors,supersedes=None)
        intake.annotate(self.v,self.mid,2,'annotate',review)
        saved = self.v.backup(self.copy,RECOVERY)
        original.unlink()
        self.assertNotIn(b'Confidential fictional order',(self.copy/'backup.ewl').read_bytes())
        vault.Vault.restore(self.copy,RECOVERY,saved['backup_sha256'],self.other,NEW)
        restored = vault.Vault(self.other,NEW).read(self.mid,3)
        self.assertEqual(intake.reviews(restored)[0]['state'],'uncertain')
        self.assertEqual(intake.resolve(restored,anchors[0])['excerpt'],'Confidential fictional order')

    def test_large_original_recovery_and_binding(self):
        from src.workspace.attachments import archive, inventory, retrieve
        raw = b'private synthetic exhibit\x00'*100000
        path = self.folder/'input.bin'
        path.write_bytes(raw)
        fields = dict(document_id='PHOTO',version='1',origin='Synthetic',received='2026-10-01',
                      privilege='unknown',expected=None)
        self.v.save(self.case,base=0,request_id='new')
        original = archive(self.v,self.mid,1,path,fields)['original']
        self.assertNotIn(raw[:100],self.v.path.read_bytes())
        with self.assertRaises(sqlite3.IntegrityError):
            archive(self.v,self.mid,1,path,fields)
        self.v.save(self.case,base=1,request_id='again')
        with self.assertRaises(ValueError):
            archive(self.v,self.mid,1,path,dict(fields,version='2'))
        self.assertEqual(inventory(self.v,self.mid,2),[])
        saved = self.v.backup(self.copy,RECOVERY)
        path.unlink()
        vault.Vault.restore(self.copy,RECOVERY,saved['backup_sha256'],self.other,NEW)
        other = vault.Vault(self.other,NEW)
        self.assertEqual(inventory(other,self.mid,1),[original])
        self.assertEqual(retrieve(other,original),raw)
        for change in (dict(revision=2),dict(matter_id='OTHER'),dict(sha256='f'*64)):
            with self.assertRaises(ValueError):
                retrieve(other,dict(original,**change))
