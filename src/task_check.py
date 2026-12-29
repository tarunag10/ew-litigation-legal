"""Report structural and task status with distinct exit codes, without authorising action."""
import argparse
import json
from .json_input import load_file
from .review_service import exit_code, review, task_result
from .version import add_version


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_version(parser)
    parser.add_argument('kind', choices=('matter', 'case-graph', 'case-v2'))
    parser.add_argument('path')
    parser.add_argument('--stages', help='JSON array of stage records for case-v2')
    parser.add_argument('--task', choices=('intake', 'route', 'service', 'full'))
    args = parser.parse_args()
    try:
        if args.stages is not None or args.task is not None:
            if args.kind != 'case-v2' or not args.stages or not args.task:
                raise ValueError('case-v2, stages and task must be supplied together')
            result = review(args.kind, load_file(args.path), stages=load_file(args.stages), task=args.task)
        else:
            result = review(args.kind, load_file(args.path))
    except (OSError, ValueError):
        result = task_result({'valid': False, 'errors': ['unable to read valid input']})
    print(json.dumps(result, indent=2))
    return exit_code(result)


if __name__ == '__main__':
    raise SystemExit(main())
