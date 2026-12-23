"""Shared offline case and task checks. Only the caller chooses the scope."""
import hashlib
import json
from .case_graph import validate as validate_graph
from .case_contract import validate as validate_case
from .matter import validate as validate_matter
from .workflow import validate_case_workflow

_UNSET = object()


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


def canonical_bytes(value):
    """Encode a JSON value deterministically; this is not a hash of source file bytes."""
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode('utf-8')


def review(kind, record, *, stages=_UNSET, task=_UNSET):
    """Omitting both scope arguments requests structural review only."""
    validators = {'case-v2': validate_case, 'case-graph': validate_graph, 'matter': validate_matter}
    if stages is _UNSET and task is _UNSET and kind in validators:
        return task_result(validators[kind](record))
    if (kind != 'case-v2' or not isinstance(record, dict) or record.get('schema_version') != 2
            or not isinstance(stages, list) or not isinstance(task, str) or not task):
        return task_result({'valid': False, 'errors': ['invalid review scope']})
    return task_result(validate_case_workflow(record, stages, task))


def digest(value):
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def report(case):
    """Maintain the existing case-report-v2 contract and digest."""
    body = {'schema_version': 2, 'snapshot_sha256': digest(case), 'result': review('case-v2', case)}
    return {**body, 'report_sha256': digest(body)}


def scoped_report(case, stages, task):
    """Use a separate envelope so an intake result cannot stand for service."""
    if not isinstance(task, str) or not task:
        raise ValueError('task name required')
    body = {'schema_version': 1, 'kind': 'task-review', 'task': task,
            'snapshot_sha256': digest(case), 'stages_sha256': digest(stages),
            'result': review('case-v2', case, stages=stages, task=task)}
    return {**body, 'report_sha256': digest(body)}


def exit_code(result):
    if not result['valid']:
        return 1
    return 2 if result['status'] == 'blocked' else 0
