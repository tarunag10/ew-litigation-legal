"""Single-owner encrypted fictional workspace. No automatic plaintext fallback."""
from contextlib import closing, contextmanager
from datetime import datetime
import base64
import getpass
import hashlib
import os
import sqlite3
import tempfile
import warnings

from ..json_input import load_bytes, MAX_BYTES
from ..review_service import canonical_bytes, digest, report
from . import issues, attachments
from .repository import Workspace, _SCHEMA, _private, _root

LIVE = b'EWL-V1-L'
BACKUP = b'EWL-V1-B'
LIMIT = 32 * 1024 * 1024


def check(ok):
    if not ok:
        raise ValueError('vault verification failed')


def prompt(label='Workspace', confirm=False):
    with warnings.catch_warnings():
        warnings.simplefilter('error', getpass.GetPassWarning)
        try:
            value = getpass.getpass(label + ' passphrase: ')
            if confirm:
                check(value == getpass.getpass('Repeat passphrase: '))
            return value
        except (getpass.GetPassWarning, EOFError) as exc:
            raise ValueError('secure terminal required') from exc


def cipher(password, salt):
    from cryptography.hazmat.primitives.kdf.argon2 import Argon2id
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    check(isinstance(password, str) and 16 <= len(password.strip()) <= len(password) <= 1024)
    kdf = Argon2id(salt=salt, length=32, iterations=3, lanes=4, memory_cost=65536)
    return AESGCM(kdf.derive(password.encode()))


def seal(data, password, purpose):
    check(len(data) <= LIMIT)
    salt, nonce = os.urandom(16), os.urandom(12)
    header = purpose + salt + nonce
    return header + cipher(password, salt).encrypt(nonce, data, header)


def unlock(path, password, purpose, expected=None):
    from cryptography.exceptions import InvalidTag
    check(path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1)
    _private(path)
    with path.open('rb') as source:
        data = source.read(LIMIT + 53)
    if expected is not None:
        check(hashlib.sha256(data).hexdigest() == expected)
    check(52 <= len(data) <= LIMIT + 52 and data.startswith(purpose))
    try:
        return cipher(password, data[8:24]).decrypt(data[24:36], data[36:], data[:36])
    except InvalidTag:
        raise ValueError('authentication failed') from None


@contextmanager
def lock(folder):
    import fcntl
    check(_root(folder) == folder)
    _private(folder)
    fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield fd
    finally:
        os.close(fd)


def publish(path, blob, directory):
    fd, tmp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as out:
            out.write(blob)
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp, path)
        os.fsync(directory)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def records(db):
    """Bounded logical snapshot. No SQL, database pages or unvalidated schema carried over."""
    check(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)])
    check(not db.execute('PRAGMA foreign_key_check').fetchall())
    heads = dict(db.execute('SELECT id,head FROM matter'))
    count = sum(heads.values())
    check(0 <= count <= 4096 and all(v > 0 for v in heads.values()))
    for table in ('revision','journal'):
        check(db.execute('SELECT count(*) FROM '+table).fetchone()[0] == count)
    buffer = bytearray()
    for mid, head in sorted(heads.items()):
        has_events = False
        for n in range(1,head+1):
            case = Workspace._read(db,mid,n)
            audit = report(case)
            check(audit['result']['valid'])
            row = db.execute('SELECT parent,request_id,fingerprint,status,created_utc FROM revision '
                             'JOIN journal USING(matter_id,number) WHERE matter_id=? AND number=?',
                             (mid,n)).fetchone()
            check(row and row[0] == (n-1 or None) and row[2] == digest([n-1,audit['snapshot_sha256']]))
            check(datetime.fromisoformat(row[4]).tzinfo is not None)
            header = [n,row[1],row[3],row[4],audit['report_sha256']]
            actions = issues.events(db,mid,n)
            if actions:
                header.append(actions)
                has_events = True
            meta = canonical_bytes(header)
            body = canonical_bytes(case)
            check(len(meta) <= MAX_BYTES and len(body) <= MAX_BYTES)
            buffer.extend(meta + b'\n' + body + b'\n')
            check(len(buffer) <= LIMIT)
        if has_events:
            issues.project(db,mid,head)
    attachments.append_records(db,buffer,LIMIT)
    return bytes(buffer)


@contextmanager
def database(data):
    """Replay in memory and verify every revision and the recomputed report digests."""
    with closing(sqlite3.connect(':memory:')) as db:
        db.execute('PRAGMA temp_store=MEMORY')
        db.execute('PRAGMA foreign_keys=ON')
        db.executescript(_SCHEMA)
        db.execute(attachments.SCHEMA)
        check(len(data)<=LIMIT and data.count(b'\n') <= 8192+2*attachments.MAX_COUNT)
        lines = data.split(b'\n')
        check(lines.pop() == b'' and len(lines)%2 == 0)
        with db:
            for i in range(0,len(lines),2):
                header = load_bytes(lines[i])
                if isinstance(header,dict):
                    attachments.insert(db,header,base64.b64decode(lines[i+1],validate=True))
                    continue
                check(isinstance(header,list) and len(header) in (5,6))
                n, request, status, created, _ = header[:5]
                check(type(n) is int and n > 0)
                raw = lines[i+1]
                case = load_bytes(raw)
                mid = case['graph']['matter']['matter_id']
                checksum = hashlib.sha256(raw).hexdigest()
                if n == 1:
                    db.execute('INSERT INTO matter VALUES (?,0)',(mid,))
                check(db.execute('UPDATE matter SET head=? WHERE id=? AND head=?',(n,mid,n-1)).rowcount == 1)
                db.execute('INSERT INTO revision VALUES (?,?,?,?,?)',(mid,n,n-1 or None,raw,checksum))
                db.execute('INSERT INTO journal VALUES (?,?,?,?,?,?)',
                           (mid,request,n,digest([n-1,checksum]),status,created))
                if len(header)==6:
                    check(isinstance(header[5],list) and 0<len(header[5])<=issues.LIMIT)
                    for seq,event in enumerate(header[5],1):
                        issues.insert(db,mid,n,seq,event)
        check(records(db) == data)
        yield db


class Vault(Workspace):
    def __init__(self, root, password):
        check(os.name == 'posix')
        self.path = _root(root) / 'workspace.ewl'
        self._password = password

    @classmethod
    def create(cls, root, password, *, data=b''):
        instance = cls(root,password)
        with database(data):
            blob = seal(data,password,LIVE)
        instance.path.parent.mkdir(mode=0o700)
        with lock(instance.path.parent) as fd:
            publish(instance.path,blob,fd)
        return instance

    @classmethod
    def migrate(cls, source, destination, password):
        from .app import reader
        with reader(Workspace(source).path) as db:
            data = records(db)
        vault = cls.create(destination,password,data=data)
        result = vault.verify()
        check(result['snapshot_sha256'] == hashlib.sha256(data).hexdigest())
        return result

    @contextmanager
    def _open(self):
        with lock(self.path.parent) as fd:
            before = unlock(self.path,self._password,LIVE)
            with database(before) as db:
                with db:
                    yield db
                if db.total_changes and (after := records(db)) != before:
                    publish(self.path,seal(after,self._password,LIVE),fd)

    def verify(self):
        with self._open() as db:
            return dict(matters=db.execute('SELECT count(*) FROM matter').fetchone()[0],
                        revisions=db.execute('SELECT count(*) FROM revision').fetchone()[0],
                        snapshot_sha256=hashlib.sha256(records(db)).hexdigest(), verified=True)

    def backup(self, destination, recovery):
        check(recovery != self._password)
        with self._open() as db:
            data = records(db)
        blob = seal(data,recovery,BACKUP)
        root = _root(destination)
        root.mkdir(mode=0o700)
        with lock(root) as fd:
            path = root/'backup.ewl'
            publish(path,blob,fd)
            check(unlock(path,recovery,BACKUP) == data)
        return dict(backup_sha256=hashlib.sha256(blob).hexdigest(),
                    snapshot_sha256=hashlib.sha256(data).hexdigest())

    @classmethod
    def restore(cls, source, recovery, expected, destination, password):
        check(recovery != password)
        folder = _root(source)
        with lock(folder):
            path = folder/'backup.ewl'
            check(isinstance(expected,str))
            data = unlock(path,recovery,BACKUP,expected)
        vault = cls.create(destination,password,data=data)
        result = vault.verify()
        check(result['snapshot_sha256'] == hashlib.sha256(data).hexdigest())
        return result
