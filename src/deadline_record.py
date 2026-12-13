"""Validate date-event provenance, not procedural law or a computed deadline."""
from datetime import datetime
from .matter import validate as validate_matter

EVENT_TYPES = {'issue', 'service_step', 'deemed_service', 'receipt', 'filing', 'response', 'hearing', 'order', 'delivery'}
EVENT_FIELDS = {'event_type', 'status', 'timestamp', 'time_zone', 'assumptions', 'method', 'reviewer', 'authority_ids', 'evidence', 'conflicts'}


def event_shape_errors(record):
    """Check supplied fields without treating absent optional facts as errors."""
    if not isinstance(record, dict):
        return ['event must be an object']
    errors = []
    if set(record) - EVENT_FIELDS:
        errors.append('unknown event fields')
    for field in ('timestamp', 'time_zone', 'method', 'reviewer'):
        if field in record and (not isinstance(record[field], str) or not record[field].strip()):
            errors.append('invalid event field: ' + field)
    for field in ('assumptions', 'conflicts', 'authority_ids'):
        if field in record:
            values = record[field]
            if (not isinstance(values, list) or not all(isinstance(x, str) and x.strip() for x in values)
                    or len(values) != len(set(values))):
                errors.append('invalid event list: ' + field)
    if 'evidence' in record:
        refs = record['evidence']
        if not isinstance(refs, list):
            errors.append('invalid event evidence')
        else:
            seen = set()
            for ref in refs:
                if (not isinstance(ref, dict) or set(ref) != {'document_id', 'locator', 'quote'} or
                        not all(isinstance(ref[k], str) and ref[k].strip() for k in ref)):
                    errors.append('invalid event evidence fields')
                    continue
                key = (ref['document_id'], ref['locator'], ref['quote'])
                if key in seen:
                    errors.append('duplicate event evidence')
                seen.add(key)
    return errors


def validate(record, matter):
    errors, blockers = [], []
    try:
        parent = validate_matter(matter)
        errors.extend(parent['errors'])
        blockers.extend(parent['blockers'])
        if not isinstance(record, dict) or not isinstance(matter, dict):
            raise ValueError
        errors.extend(event_shape_errors(record))
        if record.get('event_type') not in EVENT_TYPES:
            errors.append('invalid event type')
        if record.get('status') not in {'unknown', 'provisional', 'disputed', 'reviewed'}:
            errors.append('invalid status')
        if record.get('status') != 'reviewed':
            blockers.append('event status requires review')
        stamp = record.get('timestamp')
        try:
            parsed = datetime.fromisoformat(stamp) if isinstance(stamp, str) else None
        except ValueError:
            parsed = None
        if parsed is None or parsed.tzinfo is None or parsed.utcoffset() is None:
            blockers.append('timestamp and explicit UTC offset required')
        if not isinstance(record.get('time_zone'), str) or not record['time_zone'].strip():
            blockers.append('time zone not recorded')
        if not isinstance(record.get('assumptions'), list) or not all(isinstance(x, str) and x.strip() for x in record['assumptions']):
            errors.append('assumptions must be an array of nonempty strings')
        if not isinstance(record.get('method'), str) or not record['method'].strip():
            blockers.append('method or event basis not recorded')
        docs = {d['id']: d for d in matter.get('documents', []) if isinstance(d, dict) and isinstance(d.get('id'), str)}
        refs = record.get('evidence')
        if not isinstance(refs, list) or not refs:
            blockers.append('event evidence missing')
        else:
            for ref in refs:
                if isinstance(ref, dict) and set(ref) != {'document_id', 'locator', 'quote'}:
                    errors.append('invalid event evidence fields')
                    continue
                if not isinstance(ref, dict) or not isinstance(ref.get('document_id'), str) or ref['document_id'] not in docs:
                    errors.append('unknown event document')
                    continue
                doc = docs[ref['document_id']]
                quote, locator = ref.get('quote'), ref.get('locator')
                if not isinstance(quote, str) or not quote.strip() or not isinstance(doc.get('text'), str) or quote not in doc['text'] or not isinstance(locator, str) or not locator.strip():
                    errors.append('invalid event evidence anchor')
                if doc.get('status') != 'available':
                    blockers.append('event document incomplete')
        ids = record.get('authority_ids')
        available = {a['id']: a for a in matter.get('authorities', []) if isinstance(a, dict) and isinstance(a.get('id'), str)}
        if not isinstance(ids, list) or not ids:
            blockers.append('applicable authority not recorded')
        else:
            for ident in ids:
                if not isinstance(ident, str) or ident not in available:
                    errors.append('unknown authority reference')
                elif available[ident].get('status') != 'verified' or available[ident].get('checked_on') != matter.get('as_of'):
                    blockers.append('authority requires point-of-use verification')
        if not isinstance(record.get('reviewer'), str) or not record['reviewer'].strip():
            blockers.append('reviewer not recorded')
        if not isinstance(record.get('conflicts'), list) or not all(isinstance(x, str) and x.strip() for x in record['conflicts']):
            errors.append('conflicts must be an array of nonempty strings')
        elif record['conflicts']:
            blockers.append('conflicting event evidence requires review')
        return {'valid': not errors, 'status': 'blocked' if errors or blockers else 'provisional_human_review_required',
                'errors': sorted(set(errors)), 'blockers': sorted(set(blockers)), 'human_review_required': True,
                'deadline_calculated': False}
    except (TypeError, KeyError, ValueError):
        return {'valid': False, 'status': 'blocked', 'errors': ['malformed event record'], 'blockers': [],
                'human_review_required': True, 'deadline_calculated': False}
