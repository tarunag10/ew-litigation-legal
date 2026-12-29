"""Versioned case envelope; validation never verifies law or authorises action."""
import copy
from datetime import date
from .case_graph import validate as validate_graph
from zoneinfo import ZoneInfoNotFoundError
from .deadline_record import _valid_timestamp, london_date

CONTEXT = ('as_of_instant', 'court_list', 'alternative_routes', 'party_capacity',
           'scope', 'client_objective', 'current_task', 'urgent_dates', 'decision_owner')
OBLIGATION_FIELDS = {'id', 'event_id', 'description', 'status', 'due_date'}


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _valid_date(value):
    try:
        return isinstance(value, str) and date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def _unknown_graph_fields(graph):
    """Reject unrecognised v2 graph data without changing legacy v1 checks."""
    errors = []
    def check(value, fields, label):
        if isinstance(value, dict) and set(value) - set(fields.split()):
            errors.append('unknown ' + label + ' fields')
    check(graph, 'version matter parties events actions conflicts', 'graph')
    if not isinstance(graph, dict):
        return errors
    matter = graph.get('matter')
    check(matter, 'matter_id jurisdiction court route stage as_of documents authorities findings synthetic', 'matter')
    if isinstance(matter, dict):
        if 'synthetic' in matter and type(matter['synthetic']) is not bool:
            errors.append('invalid synthetic flag')
        for field, allowed in (('documents', 'id version status text matter_id superseded text_sha256 locations_complete locations source_base64 source_sha256 source_format visual_reviews intake'), ('authorities', 'id status checked_on url pinpoint rule_version_id'), ('findings', 'key kind status value severity urgency evidence authority_ids claim_id claim_value event_date')):
            items = matter.get(field)
            if isinstance(items, list):
                for item in items:
                    check(item, allowed, field)
                    if field == 'findings' and isinstance(item, dict) and isinstance(item.get('evidence'), list):
                        for anchor in item['evidence']:
                            check(anchor, 'document_id locator quote document_version start end', 'finding evidence')
    for field, allowed in (('parties', 'id role'), ('events', 'id kind status date evidence claim_id'), ('actions', 'id description owner status finding_keys reviewer basis'), ('conflicts', 'id description event_ids')):
        items = graph.get(field)
        if isinstance(items, list):
            for item in items:
                check(item, allowed, field)
                if field == 'events' and isinstance(item, dict) and isinstance(item.get('evidence'), list):
                    for anchor in item['evidence']:
                        check(anchor, 'document_id locator quote document_version start end', 'event evidence')
    return errors


def _duplicate_graph_references(graph):
    """Reject repeated references; repeated evidence is not independent support."""
    errors = []
    def check_strings(values, label):
        if isinstance(values, list) and all(isinstance(value, str) for value in values) and len(values) != len(set(values)):
            errors.append('duplicate ' + label)
    def check_anchors(values, label):
        if not isinstance(values, list):
            return
        anchors = []
        for ref in values:
            if isinstance(ref, dict) and all(isinstance(ref.get(key), str) for key in ('document_id', 'locator', 'quote')):
                anchors.append((ref['document_id'], ref['locator'], ref['quote']))
        if len(anchors) != len(set(anchors)):
            errors.append('duplicate ' + label)
    if not isinstance(graph, dict):
        return errors
    matter = graph.get('matter')
    if isinstance(matter, dict) and isinstance(matter.get('findings'), list):
        for finding in matter['findings']:
            if isinstance(finding, dict):
                check_strings(finding.get('authority_ids'), 'finding authority reference')
                check_anchors(finding.get('evidence'), 'finding evidence anchor')
    if isinstance(graph.get('events'), list):
        for event in graph['events']:
            if isinstance(event, dict):
                check_anchors(event.get('evidence'), 'event evidence anchor')
    if isinstance(graph.get('actions'), list):
        for action in graph['actions']:
            if isinstance(action, dict):
                check_strings(action.get('finding_keys'), 'action finding reference')
    return errors


def migrate_graph(graph):
    """Preserve the v1 original; unavailable instruction fields remain unknown."""
    result = validate_graph(graph)
    if not result['valid'] or _unknown_graph_fields(graph) or _duplicate_graph_references(graph):
        raise ValueError('legacy graph needs review before v2 migration')
    return {'original': copy.deepcopy(graph), 'case': {
        'schema_version': 2, 'graph': copy.deepcopy(graph),
        'instructions': {key: None for key in CONTEXT}, 'obligations': []}}


def validate(record):
    errors, blockers = [], []
    if not isinstance(record, dict) or set(record)-{'exhibit_reviews'} != {'schema_version', 'graph', 'instructions', 'obligations'}:
        return _result(['invalid case fields'], [])
    if type(record['schema_version']) is not int or record['schema_version'] != 2:
        return _result(['unsupported case version'], [])
    graph = record['graph']
    graph_result = validate_graph(graph)
    errors.extend(graph_result['errors'])
    errors.extend(_unknown_graph_fields(graph))
    errors.extend(_duplicate_graph_references(graph))
    blockers.extend(graph_result['blockers'])
    if 'exhibit_reviews' in record and not errors:
        from .workspace.intake import reviews
        try:
            for item in reviews(record):
                if item['state'] in ('uncertain','conflict','stale'):
                    blockers.append('exhibit review required: '+item['id'])
        except (KeyError,TypeError,ValueError,AttributeError,IndexError):
            errors.append('invalid exhibit review')
    instructions = record['instructions']
    if not isinstance(instructions, dict) or set(instructions) != set(CONTEXT):
        errors.append('invalid instruction fields')
    else:
        for key, value in instructions.items():
            if value is None:
                blockers.append('instruction unknown: ' + key)
            elif key in ('alternative_routes', 'urgent_dates'):
                if not isinstance(value, list) or not all(_text(item) for item in value) or len(value) != len(set(value)):
                    errors.append('invalid instruction: ' + key)
            elif not _text(value):
                errors.append('invalid instruction: ' + key)
        review_date = None
        if instructions['as_of_instant'] is not None and not _valid_timestamp(instructions['as_of_instant']):
            errors.append('invalid as_of_instant')
        elif instructions['as_of_instant'] is not None:
            try:
                review_date = london_date(instructions['as_of_instant'])
            except (ZoneInfoNotFoundError, ValueError, OverflowError):
                blockers.append('London review date unavailable')
            matter = graph.get('matter') if isinstance(graph, dict) else None
            if review_date and isinstance(matter, dict) and matter.get('as_of') != review_date:
                blockers.append('matter as_of differs from London review date')
        dates = instructions['urgent_dates']
        if dates is not None and (not isinstance(dates, list) or not all(_valid_date(value) for value in dates)):
            errors.append('invalid urgent date')
        elif dates:
            for day in dates:
                timing = ('timing unknown' if not review_date else 'past' if day < review_date
                          else 'today' if day == review_date else 'upcoming')
                blockers.append(f'urgent date requires review ({timing}): {day}')
    obligations = record['obligations']
    if not isinstance(obligations, list):
        errors.append('obligations must be an array')
    else:
        event_ids = {event['id'] for event in graph.get('events', []) if isinstance(event, dict) and _text(event.get('id'))} if isinstance(graph, dict) and isinstance(graph.get('events'), list) else set()
        ids = set()
        for item in obligations:
            if not isinstance(item, dict) or set(item) != OBLIGATION_FIELDS:
                errors.append('invalid obligation fields')
                continue
            ident = item['id']
            if not _text(ident):
                errors.append('invalid obligation id')
                continue
            if ident in ids:
                errors.append('duplicate obligation id: ' + ident)
            ids.add(ident)
            if not _text(item['event_id']) or item['event_id'] not in event_ids:
                errors.append('unknown obligation event: ' + ident)
            if not _text(item['description']):
                errors.append('invalid obligation description: ' + ident)
            if not isinstance(item['status'], str) or item['status'] not in {'unknown', 'provisional', 'disputed', 'reviewed'}:
                errors.append('invalid obligation status: ' + ident)
            due = item['due_date']
            if due is not None and not _valid_date(due):
                errors.append('invalid obligation date: ' + ident)
            # Caller-supplied status is not evidence of an authorised decision.
            blockers.append('obligation requires human review: ' + ident)
    return _result(errors, blockers)


def _result(errors, blockers):
    return {'valid': not errors, 'status': 'blocked' if errors or blockers else 'provisional_human_review_required',
            'errors': sorted(set(errors)), 'blockers': sorted(set(blockers)), 'human_review_required': True,
            'deadline_calculated': False}


def unwrap_matter(record):
    """Return a legacy matter or the matter within a validated v2 envelope.

    The caller must retain the returned validation result when composing checks.
    """
    if not isinstance(record, dict) or ('schema_version' not in record and 'graph' not in record):
        return record, None
    result = validate(record)
    graph = record.get('graph')
    matter = graph.get('matter') if isinstance(graph, dict) else None
    return matter, result
