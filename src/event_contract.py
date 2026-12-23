"""Explicit migration of event assertions; never infers missing legal facts."""
import copy
from .deadline_record import EVENT_FIELDS, EVENT_TYPES, event_shape_errors


def migrate_event(record):
    """Copy an unversioned event into v2, retaining a separate original copy.

    Legacy deadline obligations use different fields and must be reviewed rather
    than renamed automatically. This adapter does not validate legal sufficiency.
    """
    if not isinstance(record, dict):
        raise ValueError('event must be an object')
    version = record.get('schema_version')
    if 'schema_version' in record and (type(version) is not int or version != 2):
        raise ValueError('unsupported event version')
    if set(record) - (EVENT_FIELDS | {'schema_version'}):
        raise ValueError('unknown or ambiguous event fields')
    if (not isinstance(record.get('event_type'), str) or record['event_type'] not in EVENT_TYPES or
            not isinstance(record.get('status'), str) or record['status'] not in {'unknown', 'provisional', 'disputed', 'reviewed'}):
        raise ValueError('invalid event type or status')
    if not isinstance(record.get('assumptions'), list) or not isinstance(record.get('conflicts'), list):
        raise ValueError('assumptions and conflicts required')
    if event_shape_errors({k: v for k, v in record.items() if k != 'schema_version'}):
        raise ValueError('invalid event fields')
    original = copy.deepcopy(record)
    migrated = copy.deepcopy(record)
    migrated['schema_version'] = 2
    return {'original': original, 'event': migrated, 'human_review_required': True}


def validate_event_v2(record, matter):
    """Apply the existing event checks after requiring explicit v2 identity."""
    from .deadline_record import validate
    if not isinstance(record, dict) or type(record.get('schema_version')) is not int or record['schema_version'] != 2:
        return {'valid': False, 'status': 'blocked', 'errors': ['unsupported event version'], 'blockers': [],
                'human_review_required': True, 'deadline_calculated': False}
    event = copy.deepcopy(record)
    del event['schema_version']
    return validate(event, matter)
