"""Opaque originals in the encrypted snapshot. Never parse or automatically disclose."""
import base64
import hashlib

from ..json_input import load_bytes
from ..review_service import canonical_bytes, digest
from .intake import metadata, source
from .extract import require

MAX_ORIGINAL = 16 * 1024 * 1024
MAX_COUNT = 256
SCHEMA = """CREATE TABLE original (
    mid TEXT, revision INTEGER, doc TEXT, version TEXT, header BLOB, content BLOB,
    PRIMARY KEY(mid,doc,version),
    FOREIGN KEY(mid,revision) REFERENCES revision(matter_id,number))"""


def validate(db, header, raw):
    require(isinstance(header,dict) and set(header)=={
        'record','matter_id','revision','snapshot_sha256','metadata','sha256','size'})
    require(header['record']=='original-v1' and type(header['revision']) is int)
    require(type(header['size']) is int and 0<len(raw)==header['size']<=MAX_ORIGINAL)
    require(hashlib.sha256(raw).hexdigest()==header['sha256'])
    fields = header['metadata']
    metadata(fields)
    require(set(fields)=={'document_id','version','origin','received','privilege','expected'})
    row = db.execute('SELECT digest FROM revision WHERE matter_id=? AND number=?',
                     (header['matter_id'],header['revision'])).fetchone()
    require(isinstance(header['matter_id'],str) and row==(header['snapshot_sha256'],))
    return header['matter_id'], header['revision'], fields['document_id'], fields['version']


def insert(db, header, raw):
    key = validate(db,header,raw)
    require(db.execute('SELECT count(*) FROM original').fetchone()[0]<MAX_COUNT)
    db.execute('INSERT INTO original VALUES (?,?,?,?,?,?)',(*key,canonical_bytes(header),raw))


def append_records(db, buffer, limit):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='original'").fetchone():
        return
    for index, row in enumerate(db.execute('SELECT * FROM original ORDER BY mid,doc,version')):
        require(index<MAX_COUNT)
        head, raw = row[-2:]
        require(validate(db,load_bytes(head),raw)==row[:4])
        require(len(buffer)+len(head)+2+4*((len(raw)+2)//3)<=limit)
        buffer.extend(head+b'\n')
        buffer.extend(base64.b64encode(raw))
        buffer.extend(b'\n')


def archive(vault, mid, revision, path, fields):
    from .vault import Vault
    require(isinstance(vault,Vault) and type(revision) is int)
    metadata(fields)
    raw = source(path,limit=MAX_ORIGINAL)
    with vault._open() as db:
        require(db.execute('SELECT head FROM matter WHERE id=?',(mid,)).fetchone()==(revision,))
        case = vault._read(db,mid,revision)
        header = dict(record='original-v1',matter_id=mid,revision=revision,snapshot_sha256=digest(case),
                      metadata=fields,sha256=hashlib.sha256(raw).hexdigest(),size=len(raw))
        insert(db,header,raw)
    return dict(original=header,extracted=False,review_required=True)


def inventory(vault, mid, revision):
    from .vault import Vault
    require(isinstance(vault,Vault) and type(revision) is int)
    with vault._open() as db:
        vault._read(db,mid,revision)
        return manifest(db,mid,revision)


def manifest(db, mid, revision):
    return [load_bytes(row[0]) for row in db.execute(
            'SELECT header FROM original WHERE mid=? AND revision=? ORDER BY doc,version',(mid,revision))]


def retrieve(vault, header):
    from .vault import Vault
    require(isinstance(vault,Vault))
    with vault._open() as db:
        row = db.execute('SELECT content FROM original WHERE header=?',(canonical_bytes(header),)).fetchone()
        require(row is not None)
        validate(db,header,row[0])
        return row[0]
