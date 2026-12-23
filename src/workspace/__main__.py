"""Local revision pilot for fictional v2 case files only."""
import argparse
import json
import sqlite3

from ..json_input import load_file
from ..review_service import scoped_report, exit_code, report
from .packet import packet
from .repository import Workspace, Conflict


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('init')
    for command in ('import', 'revise'):
        p = commands.add_parser(command)
        p.add_argument('--case', required=True)
        p.add_argument('--request-id', required=True)
        if command == 'revise':
            p.add_argument('id')
            p.add_argument('--base', required=True, type=int)
    for command in ('show', 'check', 'compare', 'packet'):
        p = commands.add_parser(command)
        p.add_argument('id')
        if command == 'compare':
            p.add_argument('--from', dest='before', type=int, required=True)
            p.add_argument('--to', dest='after', type=int, required=True)
        else:
            p.add_argument('--revision', required=True, type=int)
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
        db = Workspace(args.root)
        if args.command == 'init':
            Workspace.create(args.root)
            result = {'created': True, 'synthetic_only': True}
        elif args.command in ('import', 'revise'):
            case = load_file(args.case)
            if args.command == 'revise' and (args.base < 1 or case['graph']['matter']['matter_id'] != args.id):
                raise ValueError
            result = db.save(case, base=getattr(args, 'base', 0), request_id=args.request_id)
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
    except (OSError, ValueError, TypeError, KeyError, sqlite3.Error, OverflowError, RecursionError):
        result, code = {'error': 'invalid input or workspace unavailable'}, 1
    print(json.dumps(result, indent=2))
    return code


if __name__ == '__main__':
    raise SystemExit(main())
