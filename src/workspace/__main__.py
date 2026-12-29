"""Local revision pilot for fictional v2 case files only."""
import argparse
import json
import sqlite3

from ..json_input import load_file
from ..review_service import scoped_report, exit_code, report
from .packet import packet
from . import intake
from .repository import Workspace, Conflict


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    from ..version import add_version
    add_version(parser)
    parser.add_argument('--root', required=True)
    parser.add_argument('--vault', action='store_true', help='use the encrypted store only')
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('init')
    commands.add_parser('verify')
    commands.add_parser('migrate').add_argument('source')
    commands.add_parser('backup').add_argument('destination')
    recovery = commands.add_parser('restore')
    recovery.add_argument('source')
    recovery.add_argument('backup_sha256')
    for name in ('archive','originals'):
        item = commands.add_parser(name)
        item.add_argument('id')
        item.add_argument('--revision',type=int,required=True)
        if name=='archive':
            item.add_argument('--source',required=True)
            item.add_argument('--input',required=True)
    docket = commands.add_parser('docket',help='Review deadlines on an immutable fictional revision')
    docket.add_argument('id')
    docket.add_argument('--revision',required=True,type=int)
    docket.add_argument('--plan',required=True)
    docket.add_argument('--prior-revision',type=int)
    docket.add_argument('--prior-plan')
    docket.add_argument('--watch')
    for command in ('ingest','annotate','inventory','search','resolve'):
        p = commands.add_parser(command)
        p.add_argument('id')
        if command in ('ingest','annotate'):
            p.add_argument('--base',required=True,type=int)
            p.add_argument('--request-id',required=True)
            if command=='ingest':
                p.add_argument('--source',required=True)
        else:
            p.add_argument('--revision',required=True,type=int)
        if command!='inventory':
            p.add_argument('--input',required=True,help='private JSON request')
    for command in ('import', 'revise'):
        p = commands.add_parser(command)
        p.add_argument('--case', required=True)
        p.add_argument('--request-id', required=True)
        if command == 'revise':
            p.add_argument('id')
            p.add_argument('--base', required=True, type=int)
    for command in ('show', 'check', 'compare', 'packet', 'issues', 'track'):
        p = commands.add_parser(command)
        p.add_argument('id')
        if command == 'compare':
            p.add_argument('--from', dest='before', type=int, required=True)
            p.add_argument('--to', dest='after', type=int, required=True)
        else:
            p.add_argument('--revision', required=True, type=int)
        if command == 'track':
            p.add_argument('--event',required=True)
        if command == 'packet':
            p.add_argument('--matrix', required=True)
            p.add_argument('--authority', required=True)
            p.add_argument('--stages', required=True)
        if command == 'check':
            p.add_argument('--task', required=True)
            p.add_argument('--stages', required=True)
    args = parser.parse_args()
    code = 0
    try:
        if args.vault:
            from .vault import Vault, prompt
            password = prompt(confirm=args.command in ('init','restore','migrate'))
            db = Vault(args.root,password)
        else:
            if args.command in ('verify','backup','restore','migrate','archive','originals'):
                raise ValueError
            db = Workspace(args.root)
        if args.command == 'verify':
            result = db.verify()
        elif args.command == 'migrate':
            result = Vault.migrate(args.source,args.root,password)
        elif args.command == 'backup':
            result = db.backup(args.destination,prompt('Recovery',confirm=True))
        elif args.command == 'restore':
            result = Vault.restore(args.source,prompt('Recovery'),args.backup_sha256,args.root,password)
        elif args.command == 'init':
            if args.vault:
                Vault.create(args.root,password)
            else:
                Workspace.create(args.root)
            result = {'created': True, 'synthetic_only': True}
        elif args.command in ('import', 'revise'):
            case = load_file(args.case)
            if args.command == 'revise' and (args.base < 1 or case['graph']['matter']['matter_id'] != args.id):
                raise ValueError
            result = db.save(case, base=getattr(args, 'base', 0), request_id=args.request_id)
        elif args.command=='archive':
            from .attachments import archive
            result = archive(db,args.id,args.revision,args.source,load_file(args.input))
        elif args.command=='originals':
            from .attachments import inventory
            result = inventory(db,args.id,args.revision)
        elif args.command=='docket':
            from ..docket import run, changes
            from ..deadlines import sources
            from ..source_watch_engine import load_state
            watch = load_state(args.watch,{r['id']:r['url'] for r in sources()}) if args.watch else None
            if (args.prior_revision is None)!=(args.prior_plan is None):
                raise ValueError
            result = run(db.read(args.id,args.revision),load_file(args.plan),watch=watch)
            if args.prior_revision is not None:
                if not 1<=args.prior_revision<args.revision:
                    raise ValueError
                old = run(db.read(args.id,args.prior_revision),load_file(args.prior_plan),watch=watch)
                result = dict(current=result,prior_sha256=old['docket_sha256'],changes=changes(old,result),
                              valid=True,status='blocked',decision=None,deadline_certified=False)
            code = 2 if result['valid'] else 1
        elif args.command=='ingest':
            result = intake.ingest(db,args.id,args.base,args.request_id,args.source,load_file(args.input))
        elif args.command=='annotate':
            result = intake.annotate(db,args.id,args.base,args.request_id,load_file(args.input))
        elif args.command in ('inventory','search','resolve'):
            case = db.read(args.id,args.revision)
            if args.command=='inventory':
                result = dict(exhibits=intake.inventory(case),reviews=intake.reviews(case))
            elif args.command=='search':
                result = intake.search(case,load_file(args.input)['query'])
            else:
                result = intake.resolve(case,load_file(args.input))
        elif args.command == 'issues':
            result = db.issues(args.id,args.revision)
            code = 2 if result['status']=='blocked' else 0
        elif args.command == 'track':
            result = db.track(args.id,args.revision,load_file(args.event))
        elif args.command == 'packet':
            result = packet(db, args.id, args.revision, load_file(args.stages),
                            load_file(args.matrix), load_file(args.authority))
            code = exit_code(result)
        elif args.command == 'compare':
            result = db.compare(args.id, args.before, args.after)
            code = 2 if result['status'] == 'blocked' else 0
        else:
            case = db.read(args.id, args.revision)
            result = report(case) if args.command == 'show' else scoped_report(case, load_file(args.stages), args.task)
            code = exit_code(result['result'])
    except Conflict:
        result, code = {'error': 'revision or request conflict'}, 3
    except (ImportError, OSError, ValueError, TypeError, KeyError, sqlite3.Error, OverflowError, RecursionError):
        result, code = {'error': 'invalid input or workspace unavailable'}, 1
    print(json.dumps(result, indent=2))
    return code


if __name__ == '__main__':
    raise SystemExit(main())
