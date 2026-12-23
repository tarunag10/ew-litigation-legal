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
