"""Offline verification of detached, role-scoped fictional reviews. No signing keys here."""
import argparse
from datetime import date, datetime, timezone
import json
import re
import sqlite3

from .json_input import load_file
from .review_service import canonical_bytes, digest, report


def require(ok):
    if not ok:
        raise ValueError('invalid or untrusted review')


def authorised(policy, pin):
    require(isinstance(policy,dict) and set(policy)=={'version','members'} and digest(policy)==pin)
    require(type(policy['version']) is int and policy['version']==1)
    members = policy['members']
    require(isinstance(members,dict) and 1<=len(members)<=100)
    seen = set()
    for name, record in members.items():
        require(re.fullmatch('[a-z0-9][a-z0-9_.-]{0,63}',name))
        require(isinstance(record,dict) and set(record)=={'role','key','from','until','revoked'})
        require(record['role'] in ('case_reviewer','grader','adjudicator'))
        require(re.fullmatch('[a-f0-9]{64}',record['key']) and record['key'] not in seen)
        require(type(record['revoked']) is bool)
        require(date.fromisoformat(record['from'])<=date.fromisoformat(record['until']))
        seen.add(record['key'])
    return members


def message(pin, role, reviewer, binding, payload):
    return canonical_bytes(['ewl-review-v1',pin,role,reviewer,binding,payload])


def verify(policy, pin, role, binding, envelope):
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    members = authorised(policy,pin)
    require(isinstance(envelope,dict) and set(envelope)=={'reviewer','payload','signature'})
    name = envelope['reviewer']
    require(isinstance(name,str) and name in members)
    row = members[name]
    today = datetime.now(timezone.utc).date()
    require(row['role']==role and not row['revoked'])
    require(date.fromisoformat(row['from'])<=today<=date.fromisoformat(row['until']))
    require(re.fullmatch('[a-f0-9]{128}',envelope['signature']))
    key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(row['key']))
    try:
        key.verify(bytes.fromhex(envelope['signature']),message(pin,role,name,binding,envelope['payload']))
    except InvalidSignature:
        raise ValueError('review signature mismatch') from None
    return name, envelope['payload']


def subject(vault, mid, revision):
    from .workspace.vault import Vault
    from .workspace.attachments import manifest
    require(isinstance(vault,Vault) and type(revision) is int)
    with vault._open() as db:
        require(db.execute('SELECT head FROM matter WHERE id=?',(mid,)).fetchone()==(revision,))
        case = vault._read(db,mid,revision)
        return dict(matter_id=mid,revision=revision,snapshot_sha256=digest(case),
                    report_sha256=report(case)['report_sha256'],
                    originals_sha256=digest(manifest(db,mid,revision)))


def case_review(vault, mid, revision, policy, pin, envelope):
    context = subject(vault,mid,revision)
    name, payload = verify(policy,pin,'case_reviewer',digest(context),envelope)
    require(isinstance(payload,dict) and set(payload)=={'finding','note'})
    require(payload['finding'] in ('checked','escalate','needs_evidence'))
    require(isinstance(payload['note'],str) and payload['note'].isprintable()
            and payload['note'].strip() and len(payload['note'])<=1000)
    return dict(subject=context,reviewer=name,policy_sha256=pin,receipt_sha256=digest(envelope),
                finding=payload['finding'],decision=None,external_action_authorised=False)


def panel(plan, answers, policy, pin, envelopes):
    from .legal_eval import adjudicate
    require(isinstance(envelopes,list) and 2<=len(envelopes)<=3)
    binding = digest([plan,answers])
    reviews = {ticket:[] for ticket in plan['tickets']}
    seen = set()
    for i, envelope in enumerate(envelopes):
        role = 'grader' if i<2 else 'adjudicator'
        name, batch = verify(policy,pin,role,binding,envelope)
        require(name not in seen and isinstance(batch,dict) and batch and batch.keys()<=reviews.keys())
        seen.add(name)
        if i<2:
            require(batch.keys()==reviews.keys())
        for ticket, row in batch.items():
            require(isinstance(row,dict) and row.get('reviewer')==name)
            reviews[ticket].append(row)
    result = adjudicate(plan,answers,reviews)
    result.update(independent_review='verified_distinct_keys',policy_sha256=pin,
                  receipts_sha256=digest(envelopes),identity_verified=False)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    from .version import add_version
    add_version(parser)
    sub = parser.add_subparsers(dest='command',required=True)
    for name in ('subject','case','panel'):
        p = sub.add_parser(name)
        if name=='panel':
            p.add_argument('plan')
            p.add_argument('answers')
        else:
            p.add_argument('root')
            p.add_argument('matter')
            p.add_argument('revision',type=int)
        if name!='subject':
            p.add_argument('policy')
            p.add_argument('pin')
            p.add_argument('signed')
    args = parser.parse_args()
    try:
        if args.command!='subject':
            values = load_file(args.policy),args.pin,load_file(args.signed)
        if args.command=='panel':
            result = panel(load_file(args.plan),load_file(args.answers),*values)
        else:
            from .workspace.vault import Vault, prompt
            target = Vault(args.root,prompt()),args.matter,args.revision
            result = subject(*target) if args.command=='subject' else case_review(*target,*values)
        print(json.dumps(result,indent=2))
        return 0 if result.get('review_controls_passed',True) else 2
    except (ValueError,TypeError,KeyError,ImportError,OSError,OverflowError,sqlite3.Error,RecursionError):
        print('{"error":"Review verification failed"}')
        return 1


if __name__=='__main__':
    raise SystemExit(main())
