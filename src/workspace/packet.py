"""Combined review of a stored service file, never a service decision."""
from ..authority_decision import resolve_authority
from ..review_service import digest, scoped_report
from ..service_matrix import validate as inventory


def packet(workspace, matter_id, revision, stages, matrix, authority):
    case = workspace.read(matter_id, revision)
    matter = case['graph']['matter']
    task = scoped_report(case, stages, 'service')
    service = inventory(case, matrix)
    law = resolve_authority(authority)
    components = {'workflow': task['result'], 'service': service, 'authority': law}
    changes = workspace.compare(matter_id, revision - 1, revision) if revision > 1 else None
    errors = [f'{key}: {msg}' for key, part in components.items() for msg in part['errors']]
    blockers = [f'{key}: {msg}' for key, part in components.items() for msg in part['blockers']]
    if changes and changes['status'] == 'blocked':
        blockers.append('review prior revision and affected dependencies')
    if law['valid']:
        for field in ('jurisdiction', 'court', 'route', 'as_of'):
            if authority[field] != matter[field]:
                errors.append('authority scope differs from matter: ' + field)
        if service['valid']:
            classes = {r['document_class'] for r in matrix['requirements']}
            if classes != {authority['document_type'].replace('-', '_')}:
                blockers.append('authority document type does not cover the supplied pack')
            dates = {row['london_step'][:10] for row in service['rows'] if row['london_step']}
            if dates != {authority['event_date']}:
                blockers.append('authority date does not match all recorded London steps')
    blockers.append('confirm authority relevance for every recipient and event')
    queue = workspace.issues(matter_id,revision)
    if queue['pending']:
        blockers.append('review outstanding workspace issues')
    body = {'issue_queue_sha256': digest(queue), 'pending_reviews': queue['pending'],
            'schema_version': 1, 'kind': 'service-review-packet', 'revision': revision,
            'snapshot_sha256': task['snapshot_sha256'], 'matrix_sha256': digest(matrix),
            'authority_request_sha256': digest(authority), 'task_report': task, 'service': service,
            'authority': law, 'previous_changes': changes, 'errors': sorted(set(errors)),
            'blockers': sorted(set(blockers)), 'valid': not errors, 'status': 'blocked',
            'decision': None, 'human_review_required': True, 'deadline_calculated': False}
    return {**body, 'packet_sha256': digest(body)}
