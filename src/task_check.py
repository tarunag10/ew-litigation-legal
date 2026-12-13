"""Report structural and task status with distinct exit codes, without authorising action."""
import argparse
import json
from .case_graph import validate as validate_graph
from .json_input import load_file
from .matter import validate as validate_matter


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kind', choices=('matter', 'case-graph'))
    parser.add_argument('path')
    args = parser.parse_args()
    try:
        record = load_file(args.path)
    except (OSError, ValueError):
        print(json.dumps({'valid': False, 'status': 'blocked', 'errors': ['unable to read valid input'], 'human_review_required': True}))
        return 1
    result = (validate_matter if args.kind == 'matter' else validate_graph)(record)
    print(json.dumps(result, indent=2))
    if not result['valid']:
        return 1
    if result['status'] == 'blocked':
        return 2
    if result['status'] in {'ready_for_human_review', 'provisional_human_review_required'}:
        return 0
    return 1


if __name__ == '__main__':
    raise SystemExit(main())
