"""Validate date-event provenance, not procedural law or a computed deadline."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import re
from .matter import validate as validate_matter
from .evidence_anchor import validate_anchor
from .rule_register import assess_authority

EVENT_TYPES = {'issue', 'service_step', 'deemed_service', 'receipt', 'filing', 'response', 'hearing', 'order', 'delivery'}
EVENT_FIELDS = {'event_type', 'status', 'timestamp', 'time_zone', 'assumptions', 'method', 'reviewer', 'authority_ids', 'evidence', 'conflicts'}


def _parse_timestamp(value):
    # Python 3.10 only accepts three or six fractional digits. Retain up to
    # microseconds consistently and reject precision that would be lost.
    normalized = value.upper().replace('Z', '+00:00')
    normalized = re.sub(r'\.([0-9]+)', lambda m: '.' + m[1].ljust(6, '0'), normalized)
    return datetime.fromisoformat(normalized)


def london_date(value):
    return _parse_timestamp(value).astimezone(ZoneInfo('Europe/London')).date().isoformat()


def _valid_timestamp(value):
    # Restrict to the RFC 3339 form shared with the published schema.
    if not isinstance(value, str) or not re.fullmatch(
            r'[0-9]{4}-[0-9]{2}-[0-9]{2}[Tt][0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:[Zz]|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])', value):
        return False
    try:
        parsed = _parse_timestamp(value)
        parsed.astimezone(timezone.utc)  # Reject UTC underflow and overflow.
        return parsed.utcoffset() is not None and not value.endswith('-00:00')
    except (ValueError, OverflowError):
        return False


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
    if 'timestamp' in record and not _valid_timestamp(record['timestamp']):
        errors.append('invalid event timestamp')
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
                if (not isinstance(ref, dict) or not {'document_id', 'locator', 'quote'} <= set(ref) or set(ref) - {'document_id', 'locator', 'quote', 'document_version', 'start', 'end'} or
                        not all(isinstance(ref[k], str) and ref[k].strip() for k in ('document_id', 'locator', 'quote'))):
                    errors.append('invalid event evidence fields')
                    continue
                if 'document_version' in ref and (not isinstance(ref['document_version'], str) or not ref['document_version'].strip()):
                    errors.append('invalid event evidence version')
                if 'start' in ref or 'end' in ref:
                    start, end = ref.get('start'), ref.get('end')
                    if type(start) is not int or type(end) is not int or start < 0 or end - start != len(ref['quote']):
                        errors.append('invalid event evidence offsets')
                key = (ref['document_id'], ref['locator'], ref['quote'])
                if key in seen:
                    errors.append('duplicate event evidence')
                seen.add(key)
    return errors


def validate(record, matter):
    errors, blockers = [], []
    uk_local_time = None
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
        if 'timestamp' not in record:
            blockers.append('timestamp and explicit UTC offset required')
        if not isinstance(record.get('time_zone'), str) or not record['time_zone'].strip():
            blockers.append('time zone not recorded')
        zone_name = record.get('time_zone')
        if isinstance(zone_name, str) and zone_name.strip():
            try:
                zone = ZoneInfo(zone_name)
                if _valid_timestamp(record.get('timestamp')):
                    value = record['timestamp']
                    parsed = _parse_timestamp(value)
                    local = parsed.astimezone(timezone.utc).astimezone(zone)
                    if local.replace(tzinfo=None) != parsed.replace(tzinfo=None) or local.utcoffset() != parsed.utcoffset():
                        errors.append('timestamp and named time zone are inconsistent')
                    else:
                        uk = parsed.astimezone(ZoneInfo('Europe/London'))
                        uk_local_time = {'timestamp': uk.isoformat(), 'time_zone': 'Europe/London',
                                         'designation': uk.tzname()}
            except (ZoneInfoNotFoundError, ValueError, OverflowError):
                blockers.append('named time zone unavailable or invalid')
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
                event_date = record.get('timestamp', '')[:10] if _valid_timestamp(record.get('timestamp')) else None
                ae, ab = validate_anchor(ref, docs, matter.get('matter_id'), event_date)
                errors.extend('event evidence: ' + x for x in ae)
                blockers.extend('event evidence: ' + x for x in ab)
            if _valid_timestamp(record.get('timestamp')):
                stated_time = record['timestamp'][11:16]
                if not any(isinstance(ref, dict) and isinstance(ref.get('quote'), str) and re.search(r'(?<![0-9])' + re.escape(stated_time) + r'(?![0-9])', ref['quote']) for ref in refs):
                    blockers.append('event time not evidenced in quotation')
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
                if isinstance(ident, str) and ident in available:
                    # Use the validated London calendar date. If the named zone
                    # cannot be reconciled, temporal coverage remains unresolved.
                    event_date = uk_local_time['timestamp'][:10] if uk_local_time else None
                    assessment = assess_authority(available[ident], matter, event_date)
                    blockers.extend('authority ' + ident + ': ' + b for b in assessment['blockers'])
        if not isinstance(record.get('reviewer'), str) or not record['reviewer'].strip():
            blockers.append('reviewer not recorded')
        if not isinstance(record.get('conflicts'), list) or not all(isinstance(x, str) and x.strip() for x in record['conflicts']):
            errors.append('conflicts must be an array of nonempty strings')
        elif record['conflicts']:
            blockers.append('conflicting event evidence requires review')
        return {'valid': not errors, 'status': 'blocked' if errors or blockers else 'provisional_human_review_required',
                'errors': sorted(set(errors)), 'blockers': sorted(set(blockers)), 'human_review_required': True,
                'deadline_calculated': False, 'uk_local_time': uk_local_time}
    except (TypeError, KeyError, ValueError):
        return {'valid': False, 'status': 'blocked', 'errors': ['malformed event record'], 'blockers': [],
                'human_review_required': True, 'deadline_calculated': False}
