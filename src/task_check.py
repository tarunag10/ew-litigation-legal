"""Report structural and task status with distinct exit codes, without authorising action."""
import argparse
import json
from .case_graph import validate as validate_graph
from .case_contract import validate as validate_case
from .json_input import load_file
from .matter import validate as validate_matter


def task_result(result):
    """Normalise legacy checker results; a separate decision is never inferred."""
    valid = result.get('valid') is True
    errors = result.get('errors', [])
    blockers = result.get('blockers', [])
    status = result.get('status')
    if errors:
        valid = False
    if not valid or blockers or status == 'blocked':
        status = 'blocked'
    elif status in {'ready_for_human_review', 'provisional_human_review_required'}:
        status = 'provisional_human_review_required'
    else:
        valid = False
        status = 'blocked'
        errors = list(errors) + ['unrecognised validator outcome']
    return {'schema_version': 2, 'valid': valid, 'status': status, 'errors': errors,
            'blockers': blockers, 'human_review_required': True, 'decision': None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kind', choices=('matter', 'case-graph', 'case-v2'))
    parser.add_argument('path')
    parser.add_argument('--stages', help='JSON array of stage records for case-v2')
    parser.add_argument('--task', choices=('intake', 'route', 'service', 'full'))
    args = parser.parse_args()
    try:
        if args.stages is not None or args.task is not None:
            if args.kind != 'case-v2' or not args.stages or not args.task:
                raise ValueError('case-v2, stages and task must be supplied together')
            from .workflow import validate_case_workflow
            record = load_file(args.path)
            if not isinstance(record, dict) or record.get('schema_version') != 2:
                raise ValueError('v2 case required')
            result = validate_case_workflow(record, load_file(args.stages), task=args.task)
        else:
            record = load_file(args.path)
            result = {'matter': validate_matter, 'case-graph': validate_graph, 'case-v2': validate_case}[args.kind](record)
    except (OSError, ValueError):
        result = {'valid': False, 'status': 'blocked', 'errors': ['unable to read valid input'], 'blockers': []}
    result = task_result(result)
    print(json.dumps(result, indent=2))
    if not result['valid']:
        return 1
    if result['status'] == 'blocked':
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
