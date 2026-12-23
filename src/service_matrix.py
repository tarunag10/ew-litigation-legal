"""Offline v2 evidence inventory. No service, legal approval or date calculation."""
import argparse
import json
from datetime import timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .review_service import digest, review
from .deadline_record import _parse_timestamp, _valid_timestamp, event_shape_errors
from .evidence_anchor import validate_anchor
from .json_input import load_file

SCOPE = 'recipient capacity purpose actor territory document_class method address'.split()
STATES = {'planned', 'attempted', 'recorded', 'bounced', 'disputed', 'returned'}


def _text(value):
    return isinstance(value, str) and value.strip() == value and bool(value)


def _require(condition):
    if not condition:
        raise ValueError('malformed service matrix')


def _fields(obj, names):
    _require(isinstance(obj, dict) and set(obj) == set(names.split()))


def _index(rows):
    _require(isinstance(rows, list) and len(rows) <= 500)
    result = {}
    for row in rows:
        _require(isinstance(row, dict) and _text(row.get('id')) and row['id'] not in result)
        result[row['id']] = row
    return result


def _anchor(ref, label, docs, matter_id, errors, blockers, expected=None):
    if ref is None:
        blockers.append(label + ' missing')
        return
    _require(not event_shape_errors({'evidence': [ref]}))
    invalid, missing = validate_anchor(ref, docs, matter_id)
    errors.extend(label + ': ' + message for message in invalid)
    blockers.extend(label + ': ' + message for message in missing)
    if expected is not None:
        # Match a supplied structured source record, never infer scope from prose.
        encoded = json.dumps(expected, sort_keys=True, separators=(',', ':'), ensure_ascii=False)
        if ref['quote'] != encoded:
            blockers.append(label + ' does not establish exact scope')


def _time(attempt, as_of, blockers):
    stamp, zone = attempt['timestamp'], attempt['time_zone']
    _require(stamp is None or _valid_timestamp(stamp))
    _require(zone is None or _text(zone))
    if stamp is None or zone is None:
        blockers.append('step time or zone missing')
        return None
    instant = _parse_timestamp(stamp)
    utc = instant.astimezone(timezone.utc)
    try:
        local = utc.astimezone(ZoneInfo(zone))
        london = utc.astimezone(ZoneInfo('Europe/London'))
    except (ZoneInfoNotFoundError, OverflowError, ValueError):
        blockers.append('step time zone unavailable')
        return None
    if local.utcoffset() != instant.utcoffset():
        blockers.append('step time and offset disagree')
        return None
    if as_of is None or utc > _parse_timestamp(as_of):
        blockers.append('review instant missing or before the asserted step')
    return london.isoformat()


def _result(errors, blockers, rows):
    return {'valid': not errors, 'status': 'blocked', 'errors': sorted(set(errors)),
            'blockers': sorted(set(blockers)), 'rows': rows, 'human_review_required': True,
            'deadline_calculated': False, 'decision': None}


def _review(case, matrix):
    parent = review('case-v2', case)
    if not parent['valid']:
        return _result(parent['errors'], parent['blockers'], [])
    graph = case['graph']
    matter = graph['matter']
    mid = matter['matter_id']
    docs = {doc['id']: doc for doc in matter['documents']}
    parties = {party['id']: party['role'] for party in graph['parties']}
    _fields(matrix, 'schema_version matter_id snapshot_sha256 requirements attempts')
    _require(type(matrix['schema_version']) is int and matrix['schema_version'] == 2)
    _require(matrix['matter_id'] == mid)
    if matrix['snapshot_sha256'] != digest(case):
        return _result(['service matrix snapshot mismatch'], parent['blockers'], [])
    required = _index(matrix['requirements'])
    attempts = _index(matrix['attempts'])
    _require(required)
    grouped = {key: [] for key in required}
    for attempt in attempts.values():
        _fields(attempt, 'id requirement_id status timestamp time_zone proof receipt challenges')
        _require(attempt['status'] in STATES and attempt['requirement_id'] in required)
        _require(isinstance(attempt['challenges'], list) and all(map(_text, attempt['challenges'])))
        grouped[attempt['requirement_id']].append(attempt)

    errors, blockers, rows = [], list(parent['blockers']), []
    blockers.append('authority, required recipients and service effectiveness require independent review')
    for key, req in required.items():
        _fields(req, 'id documents basis orders reviewer ' + ' '.join(SCOPE))
        _require(req['recipient'] in parties)
        _require(all(req[k] is None or _text(req[k]) for k in SCOPE))
        _require(req['reviewer'] is None or _text(req['reviewer']))
        _require(isinstance(req['documents'], dict) and 1 <= len(req['documents']) <= 100)
        _require(all(_text(k) and _text(v) for k, v in req['documents'].items()))
        invalid, gaps = [], []
        for field in SCOPE + ['reviewer']:
            if req[field] is None or req[field] == 'unknown':
                gaps.append(field + ' unresolved')
        if req['capacity'] != parties[req['recipient']]:
            gaps.append('capacity differs from recorded party role; review required')
        if req['purpose'] != 'service':
            gaps.append('notification or unknown purpose cannot establish service')
        if req['territory'] != 'england-and-wales':
            gaps.append('territory requires specialist review')
        if req['actor'] not in ('court', 'party'):
            gaps.append('responsibility unresolved')
        if req['document_class'] not in ('claim_form', 'other'):
            gaps.append('document class unresolved')
        if req['method'] not in ('post', 'email', 'personal'):
            gaps.append('special method requires review')
        for doc_id, version in req['documents'].items():
            doc = docs.get(doc_id)
            if not doc or doc.get('version') != version:
                gaps.append('required document or version missing: ' + doc_id)
            elif doc.get('status') != 'available' or doc.get('superseded') is not False:
                gaps.append('required document incomplete or superseded: ' + doc_id)
        if req['orders'] is None:
            gaps.append('order check missing')
        else:
            _require(isinstance(req['orders'], list) and len(req['orders']) <= 100)
            if req['orders']:
                gaps.append('operative order and any variation require review')
            for order in req['orders']:
                _anchor(order, 'order', docs, mid, invalid, gaps)
        scope = {field: req[field] for field in SCOPE}
        scope.update(matter_id=mid, documents=req['documents'], requirement_id=key)
        _anchor(req['basis'], 'method and address authority', docs, mid, invalid, gaps,
                dict(scope, record='basis'))
        for attempt in grouped[key] or [None]:
            missing, bad = gaps.copy(), invalid.copy()
            london = None
            if attempt is None:
                missing.append('attempt missing')
            else:
                if attempt['status'] != 'recorded':
                    missing.append('attempt requires review: ' + attempt['status'])
                if attempt['challenges']:
                    missing.append('later challenge or failure requires review')
                london = _time(attempt, case['instructions']['as_of_instant'], missing)
                step = dict(scope, attempt_id=attempt['id'], timestamp=attempt['timestamp'],
                            time_zone=attempt['time_zone'])
                _anchor(attempt['proof'], 'step proof', docs, mid, bad, missing, dict(step, record='proof'))
                if attempt['receipt'] is not None:
                    _anchor(attempt['receipt'], 'receipt', docs, mid, bad, missing)
            aid = attempt['id'] if attempt else None
            prefix = f'{key}/{aid}: ' if aid else f'{key}: '
            errors.extend(prefix + x for x in bad)
            blockers.extend(prefix + x for x in missing)
            rows.append({'requirement_id': key, 'recipient': req['recipient'], 'attempt_id': aid,
                         'london_step': london, 'receipt_supplied': bool(attempt and attempt['receipt']),
                         'inventory': 'incomplete' if missing or bad else 'provisional_human_review_required',
                         'errors': sorted(set(bad)), 'blockers': sorted(set(missing))})
    return _result(errors, blockers, rows)


def validate(case, matrix):
    """Validate an expected inventory independently of the submitted attempts."""
    try:
        return _review(case, matrix)
    except (KeyError, TypeError, ValueError, OverflowError, RecursionError, AttributeError):
        return _result(['invalid case or service matrix fields or references'], [], [])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case')
    parser.add_argument('matrix')
    args = parser.parse_args()
    try:
        result = validate(load_file(args.case), load_file(args.matrix))
    except (OSError, ValueError):
        result = _result(['unable to read service inputs'], [], [])
    print(json.dumps(result, indent=2))
    return 2 if result['valid'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
