"""Private review history and dependency checks. Local records are diagnostic only."""
import argparse
from collections import defaultdict
from contextlib import closing
import json
import os
import re
import sqlite3

from . import authority_decision as authority
from .json_input import load_bytes, load_file
from .review_changes import _index, _affected, _ref
from .review_service import digest, canonical_bytes, review
from .source_watch_engine import load_state, observation
from .workspace.repository import _root, _private


def check(condition):
    if not condition:
        raise ValueError('invalid review history or dependency')


def validate(row, prior):
    check(isinstance(row, dict) and row.keys() == authority.DECISION)
    for field in ('decision_id', 'reviewer_ref'):
        check(authority._known(row[field]) and len(row[field]) <= 128)
    for field in ('content_sha256', 'binding_sha256'):
        check(isinstance(row[field], str) and re.fullmatch('[a-f0-9]{64}', row[field]))
    for field in ('conditions_met', 'exceptions_excluded', 'reviewed_open_end'):
        check(type(row[field]) is bool)
    check(authority._day(row['reviewed_on']) and authority._day(row['valid_until'])
          and row['reviewed_on'] <= row['valid_until'])
    check(row['state'] in ('accepted', 'rejected', 'revoked'))
    if prior:
        check(prior['reviewed_on'] <= row['reviewed_on'])
    if row['state'] == 'revoked':
        check(prior and prior['state'] == 'accepted' and prior['content_sha256'] == row['content_sha256'])


class Ledger:
    """Serialise appends and check linkage on each read. Never fall back to an older decision."""
    def __init__(self, root, *, create=False):
        root = _root(root)
        if create:
            root.mkdir(mode=0o700)
        _private(root)
        self.path = root / 'authority.sqlite3'
        if create:
            os.close(os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
            with closing(self.connect()) as db:
                db.execute('CREATE TABLE history (seq INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL, '
                           'payload BLOB NOT NULL, chain TEXT NOT NULL)')

    def connect(self):
        check(not self.path.is_symlink() and self.path.is_file() and self.path.stat().st_nlink == 1)
        _private(self.path.parent)
        _private(self.path)
        return sqlite3.connect(self.path.as_uri() + '?mode=rw', uri=True)

    @staticmethod
    def replay(db):
        latest, head = {}, None
        for i, (seq, ident, raw, chain) in enumerate(db.execute(
                'SELECT seq,id,payload,chain FROM history ORDER BY seq'), 1):
            row = load_bytes(raw)
            validate(row, latest.get(row['binding_sha256']))
            check(i == seq and row['decision_id'] == ident and chain == digest([seq, head, row]))
            latest[row['binding_sha256']] = row
            head = chain
        return latest, head

    def append(self, row):
        with closing(self.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            latest, head = self.replay(db)
            check(isinstance(row, dict))
            validate(row, latest.get(row.get('binding_sha256')))
            seq = db.execute('SELECT COUNT(*) FROM history').fetchone()[0] + 1
            chain = digest([seq, head, row])
            db.execute('INSERT INTO history VALUES (?,?,?,?)',
                       (seq, row['decision_id'], canonical_bytes(row), chain))
            return chain

    def resolve(self, request, watch, **references):
        with closing(self.connect()) as db:
            latest, head = self.replay(db)

        def evidence(source_id, binding):
            if binding in latest:
                return dict(observation=observation(watch, source_id), decision=latest[binding])
            return None

        report = authority.resolve_authority(request, provider=evidence, **references)
        return dict(report, ledger_head=head, watch_sha256=digest(watch))


def impact(case, watch, prior=None):
    """Trace unavailable, changed or unrecognised authorities through private case dependencies."""
    check(review('case-v2', case)['valid'])
    matter = case['graph']['matter']
    rules = {r['version_id']: r for r in load_file(authority.rule_register.REGISTER)['rules']}
    affected = set()
    for item in matter['authorities']:
        row = rules.get(item.get('rule_version_id'))
        if row and row['url'] == item['url'] and row['source_id'] in watch['urls']:
            obs = observation(watch, row['source_id'])
            sid = row['source_id']
            # Technical acceptance cannot refresh a finding made against an older baseline.
            if prior is None:
                unchanged = watch['baseline'].get(sid) == obs['content_sha256'] and not any(
                    sid in run['decisions'] for run in watch['runs'])
            else:
                old = observation(prior, sid)
                unchanged = (old['url'] == obs['url'] and old['available'] and not old['pending_change']
                             and old['content_sha256'] == obs['content_sha256']
                             and prior['runs'] == watch['runs'][:len(prior['runs'])]
                             and not any(sid in run['decisions'] for run in watch['runs'][len(prior['runs']):]))
            if (unchanged and obs['url'] == item['url'] and obs['available'] and not obs['pending_change']
                    and obs['checked_on'] == matter['as_of']):
                continue
        affected.add(('authority', item['id']))
    edges = defaultdict(set)
    _index(case, edges)
    stale = [_ref(node) for node in sorted(_affected(affected, edges)) if not node[0].startswith('_')]
    return dict(status='blocked', decision=None, case_sha256=digest(case),
                watch_sha256=digest(watch), prior_sha256=digest(prior) if prior else None,
                requires_recheck=stale)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    from .version import add_version
    add_version(parser)
    sub = parser.add_subparsers(dest='command', required=True)
    for cmd, fields in [('init', ['root']), ('append', ['root', 'decision']),
                        ('resolve', ['root', 'scope', 'state']), ('impact', ['case', 'state'])]:
        p = sub.add_parser(cmd)
        if cmd == 'impact':
            p.add_argument('--prior', help='general watch state retained with the finding')
        for field in fields:
            p.add_argument(field)
    args = parser.parse_args()
    try:
        if args.command == 'impact':
            result = impact(load_file(args.case), load_state(args.state),
                            load_state(args.prior) if args.prior is not None else None)
        elif args.command == 'init':
            Ledger(args.root, create=True)
            result = dict(created=True)
        elif args.command == 'append':
            result = dict(ledger_head=Ledger(args.root).append(load_file(args.decision)))
        else:
            result = Ledger(args.root).resolve(load_file(args.scope), load_state(args.state))
    except (sqlite3.Error, OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError):
        print(json.dumps(dict(status='blocked', error='check private ledger, reference data and inputs')))
        return 1
    print(json.dumps(result, indent=2))
    return 1 if result.get('valid') is False else 2 if 'status' in result else 0


if __name__ == '__main__':
    raise SystemExit(main())
