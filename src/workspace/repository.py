"""Transactional synthetic v2 snapshots. No attachments outside the JSON envelope."""
from contextlib import closing, contextmanager
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import re
import sqlite3

from ..json_input import MAX_BYTES, load_bytes
from ..review_service import canonical_bytes, digest, review
from ..review_changes import compare

_SCHEMA = """
BEGIN IMMEDIATE;
CREATE TABLE matter (id TEXT PRIMARY KEY, head INTEGER NOT NULL CHECK(head>=0));
CREATE TABLE revision (
    matter_id TEXT NOT NULL REFERENCES matter(id), number INTEGER NOT NULL CHECK(number>0),
    parent INTEGER, snapshot BLOB NOT NULL, digest TEXT NOT NULL,
    PRIMARY KEY(matter_id,number),
    FOREIGN KEY(matter_id,parent) REFERENCES revision(matter_id,number)
);
CREATE TABLE journal (
    matter_id TEXT NOT NULL, request_id TEXT NOT NULL, number INTEGER NOT NULL,
    fingerprint TEXT NOT NULL, status TEXT NOT NULL, created_utc TEXT NOT NULL,
    PRIMARY KEY(matter_id,request_id), UNIQUE(matter_id,number),
    FOREIGN KEY(matter_id,number) REFERENCES revision(matter_id,number)
);
PRAGMA user_version=1;
COMMIT;
"""


class Conflict(ValueError):
    """Another revision won the write or a request ID was reused."""


def _root(path):
    path = Path(path).absolute()
    root = path.resolve()
    checkout = Path(__file__).resolve().parents[2]
    # Resolve platform aliases such as the system temporary directory before
    # enforcing the checkout boundary. Do not follow a workspace symlink.
    if root.is_relative_to(checkout) or path.is_symlink():
        raise ValueError('use a private folder outside the checkout')
    return root


def _private(path):
    stat = path.stat()
    if os.name == 'posix' and (stat.st_uid != os.getuid() or stat.st_mode & 0o077):
        raise ValueError('private owner-only permissions required')


def _verified(data, expected):
    if not isinstance(data, bytes) or hashlib.sha256(data).hexdigest() != expected:
        raise ValueError('snapshot integrity check failed')
    return load_bytes(data)


class Workspace:
    @classmethod
    def create(cls, root):
        root = _root(root)
        root.mkdir(mode=0o700)
        path = root / 'cases.sqlite3'
        path.touch(mode=0o600, exist_ok=False)
        with closing(sqlite3.connect(path)) as db:
            db.execute('PRAGMA foreign_keys=ON')
            db.executescript(_SCHEMA)
        return cls(root)

    def __init__(self, root):
        self.path = _root(root) / 'cases.sqlite3'

    @contextmanager
    def _open(self):
        path = self.path
        if (path.is_symlink() or path.parent.is_symlink() or not path.is_file()
                or path.stat().st_nlink != 1 or _root(path.parent) != path.parent):
            raise ValueError('invalid workspace')
        _private(path.parent)
        _private(path)
        with closing(sqlite3.connect(path.as_uri() + '?mode=rw', uri=True)) as db:
            db.execute('PRAGMA foreign_keys=ON')
            if db.execute('PRAGMA user_version').fetchone() != (1,):
                raise ValueError('unsupported workspace version')
            with db:
                yield db

    def save(self, case, *, base, request_id):
        return self._commit(case,base=base,request_id=request_id)

    def _commit(self, case, *, base, request_id, intake_id=None):
        if (type(base) is not int or base < 0 or not isinstance(request_id, str)
                or not re.fullmatch(r'[A-Za-z0-9_.-]{1,100}', request_id)):
            raise ValueError('invalid write parameters')
        data = canonical_bytes(case)
        snapshot = load_bytes(data)
        result = review('case-v2', snapshot)
        if not result['valid'] or snapshot['graph']['matter'].get('synthetic') is not True:
            raise ValueError('valid explicitly fictional v2 case required')
        mid = snapshot['graph']['matter']['matter_id']
        checksum = hashlib.sha256(data).hexdigest()
        fingerprint = digest([base, checksum])
        with self._open() as db:
            db.execute('BEGIN IMMEDIATE')
            prior = db.execute('SELECT fingerprint,number,status FROM journal WHERE matter_id=? AND request_id=?',
                               (mid, request_id)).fetchone()
            if prior:
                if prior[0] != fingerprint:
                    raise Conflict('request ID reused')
                self._read(db, mid, prior[1], checksum)
                return self._receipt(prior[1], checksum, prior[2])
            if base == 0:
                db.execute('INSERT OR IGNORE INTO matter VALUES (?,0)', (mid,))
            changed = db.execute('UPDATE matter SET head=head+1 WHERE id=? AND head=?', (mid, base))
            if changed.rowcount != 1:
                raise Conflict('revision mismatch')
            from .intake import documents, preserve
            prior_ids = set()
            if base:
                before = self._read(db,mid,base)
                preserve(before,snapshot)
                prior_ids = {d['id'] for d in documents(before) if 'intake' in d}
            new_ids = {d['id'] for d in documents(snapshot) if 'intake' in d} - prior_ids
            if new_ids != (set() if intake_id is None else {intake_id}):
                raise ValueError('use the exhibit intake command')
            number = base + 1
            db.execute('INSERT INTO revision VALUES (?,?,?,?,?)', (mid, number, base or None, data, checksum))
            db.execute('INSERT INTO journal VALUES (?,?,?,?,?,?)',
                       (mid, request_id, number, fingerprint, result['status'], datetime.now(timezone.utc).isoformat()))
        return self._receipt(number, checksum, result['status'])

    @staticmethod
    def _receipt(number, checksum, status):
        return {'revision': number, 'snapshot_sha256': checksum, 'status': status,
                'human_review_required': True, 'decision': None}

    @staticmethod
    def _read(db, mid, number, expected=None):
        row = db.execute('SELECT snapshot,digest FROM revision WHERE matter_id=? AND number=? AND length(snapshot)<=?',
                         (mid, number, MAX_BYTES)).fetchone()
        if not row or (expected is not None and expected != row[1]):
            raise ValueError('missing or inconsistent revision')
        case = _verified(*row)
        if (case['graph']['matter']['matter_id'] != mid
                or case['graph']['matter'].get('synthetic') is not True):
            raise ValueError('wrong matter')
        from .intake import inventory
        inventory(case)
        return case

    def read(self, mid, number):
        if type(number) is not int or number < 1:
            raise ValueError('invalid revision')
        with self._open() as db:
            return self._read(db, mid, number)

    def compare(self, mid, before, after):
        return compare(self.read(mid, before), self.read(mid, after))

    def issues(self, mid, number):
        from .issues import project
        with self._open() as db:
            db.execute('BEGIN')
            return project(db,mid,number)

    def track(self, mid, number, request):
        from .issues import record
        with self._open() as db:
            return record(db,mid,number,request)
