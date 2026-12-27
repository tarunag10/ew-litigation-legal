"""Offline v2 and v3 evidence inventory. No service, legal approval or date calculation."""
import argparse
import base64
from hashlib import sha256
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


def _inventory(matrix, matter, parties, docs, errors, gaps):
    """Reconcile the supplied party roster independently of any attempt."""
    observed, expected = set(), {}
    entries = matrix['inventory']
    _require(isinstance(entries,list) and len(entries)<=500)
    for entry in entries:
        _fields(entry,'recipient capacity required exclusion')
        who = entry['recipient']
        _require(who in parties and who not in observed and _text(entry['capacity']))
        observed.add(who)
        if parties[who]!=entry['capacity']:
            gaps.append(who+': capacity differs from case')
        packs = entry['required']
        _require(isinstance(packs,list) and len(packs)<=500)
        if not packs:
            scope = dict(record='excluded',matter_id=matter['matter_id'],recipient=who,
                         capacity=entry['capacity'],court=matter['court'],route=matter['route'],
                         as_of=matter['as_of'])
            _anchor(entry['exclusion'],who+': exclusion evidence',docs,matter['matter_id'],errors,gaps,scope)
        else:
            _require(entry['exclusion'] is None)
        for pack in packs:
            _fields(pack,'id primary annexes documents')
            q,primary,annexes,versions = (pack[k] for k in ('id','primary','annexes','documents'))
            _require(_text(q) and q not in expected and len(expected)<500 and _text(primary))
            _require(isinstance(annexes,list) and all(map(_text,annexes))
                     and len(set(annexes))==len(annexes) and primary not in annexes)
            _require(isinstance(versions,dict) and 1<=len(versions)<=100
                     and all(_text(k) and _text(v) for k,v in versions.items()))
            if set(versions)!={primary,*annexes}:
                gaps.append(q+': inconsistent primary or annex inventory')
            expected[q] = (who,entry['capacity'],pack)
    gaps.extend(who+': party not reconciled' for who in sorted(parties.keys()-observed))
    return expected


def _source_integrity(doc, mid):
    """Check pack bytes separately from the scope attestation and its source."""
    encoded = doc.get('source_base64')
    if (doc.get('matter_id')!=mid or doc.get('locations_complete') is not True
            or not isinstance(encoded,str) or not 0<len(encoded)<=13_333_336):
        return False
    try:
        raw = base64.b64decode(encoded,validate=True)
    except ValueError:
        return False
    if not raw or len(raw)>10_000_000 or sha256(raw).hexdigest()!=doc.get('source_sha256'):
        return False
    text = doc['text'].encode()
    if sha256(text).hexdigest()!=doc.get('text_sha256'):
        return False
    if doc.get('source_format')=='text':
        return raw==text and bool(doc['text'].strip())
    if doc.get('source_format')!='pdf' or not raw.startswith(b'%PDF-'):
        return False
    # Reuse the intake worker's size, CPU, page and time bounds. An asserted
    # coverage flag or a PDF header cannot establish that this copy is readable.
    from .workspace.extract import extract
    try:
        pages,gaps,_,_,_ = extract(raw,'pdf',False)
    except ValueError:
        return False
    expected = [{'locator':'page '+str(i),'text':page,'coverage':'complete'}
                for i,page in enumerate(pages,1)]
    return (all(page.strip() for page in pages) and set(gaps)<={'visual_review'}
            and '\f'.join(pages)==doc['text'] and doc.get('locations')==expected)


def _strict(case, matrix):
    _fields(matrix,'schema_version matter_id snapshot_sha256 requirements attempts inventory checks')
    _require(type(matrix['schema_version']) is int and matrix['schema_version']==3)
    # Reuse every v2 check on the unchanged matrix fields, including case binding.
    base = {k:matrix[k] for k in ('matter_id','snapshot_sha256','requirements','attempts')}
    result = _review(case,dict(base,schema_version=2))
    if not result['rows']:
        return dict(result,matrix_version=3,inventory_gaps=['case or matrix unavailable'])
    graph = case['graph']
    matter = graph['matter']
    mid = matter['matter_id']
    parties = {p['id']:p['role'] for p in graph['parties']}
    docs = {d['id']:d for d in matter['documents']}
    errors,blockers,gaps = result['errors'],result['blockers'],[]
    expected = _inventory(matrix,matter,parties,docs,errors,gaps)
    required,attempts = _index(matrix['requirements']),_index(matrix['attempts'])
    _fields(matrix['checks'],'requirements attempts')
    checks,records = _index(matrix['checks']['requirements']),_index(matrix['checks']['attempts'])
    _require(checks.keys()<=required.keys() and records.keys()<=attempts.keys())
    for q in sorted(expected.keys()-required.keys()):
        gaps.append(expected[q][0]+': missing requirement '+q)
    integrity = {}
    for row in result['rows']:
        q,a = row['requirement_id'],row['attempt_id']
        req = required[q]
        bad,missing = row['errors'],row['blockers']
        detail,record = checks.get(q),records.get(a)
        attempt = attempts.get(a)
        row.update(source_timestamp=attempt['timestamp'] if attempt else None,
                   time_zone=attempt['time_zone'] if attempt else None,london_receipt=None,step_kind=None)
        if q not in expected:
            missing.append('requirement absent from expected roster')
        else:
            who,capacity,pack = expected[q]
            if (who,capacity)!=(req['recipient'],req['capacity']):
                missing.append('recipient or capacity differs from expected roster')
            if (pack['documents']!=req['documents']
                    or set(req['documents'])!={pack['primary'],*pack['annexes']}):
                missing.append('primary or annex versions differ from expected inventory')
        if not detail:
            missing.append('requirement checks missing')
        if attempt and not record:
            missing.append('attempt checks missing')
        binding = None
        if detail:
            _fields(detail,'id representative address_changed address_review acceptance consent issued_copy')
            _require(detail['representative'] is None or _text(detail['representative']))
            _require(detail['address_changed'] is None or type(detail['address_changed']) is bool)
            if detail['address_changed'] is not False:
                missing.append('changed or unresolved address')
            if detail['representative']=='unknown':
                missing.append('representative unresolved')
            hashes = {key:docs.get(key,{}).get('source_sha256') for key in req['documents']}
            for key in hashes:
                if key not in integrity:
                    integrity[key] = _source_integrity(docs.get(key,{}),mid)
                if not integrity[key]:
                    missing.append('document source or coverage unknown: '+key)
            scope = {k:req[k] for k in SCOPE}
            scope.update(matter_id=mid,requirement_id=q,documents=req['documents'])
            binding = digest(dict(scope=scope,pack=expected[q][2] if q in expected else None,hashes=hashes,
                                  court=matter['court'],route=matter['route'],orders=req['orders'],
                                  representative=detail['representative']))
            for field,needed in [('address_review',True),('acceptance',detail['representative'] is not None),
                                 ('consent',req['method']=='email'),('issued_copy',req['document_class']=='claim_form')]:
                if needed or detail[field] is not None:
                    _anchor(detail[field],field,docs,mid,bad,missing,dict(record=field,scope_sha256=binding))
        if record:
            _fields(record,'id step_kind contents received received_zone')
            kind = record['step_kind']
            _require(kind is None or _text(kind))
            row['step_kind'] = kind
            if not kind or kind!={'post':'first_class_posted','personal':'delivered','email':'sent'}.get(req['method']):
                missing.append('method-specific step unresolved')
            step = dict(attempt_id=a,timestamp=attempt['timestamp'],time_zone=attempt['time_zone'],
                        scope_sha256=binding,step_kind=kind)
            _anchor(record['contents'],'contents',docs,mid,bad,missing,dict(step,record='contents'))
            if any(x is not None for x in (attempt['receipt'],record['received'],record['received_zone'])):
                receipt = dict(timestamp=record['received'],time_zone=record['received_zone'])
                timing = []
                row['london_receipt'] = _time(receipt,case['instructions']['as_of_instant'],timing)
                missing.extend('receipt: '+message for message in timing)
                if row['london_receipt'] and row['london_step']:
                    if _parse_timestamp(record['received'])<_parse_timestamp(attempt['timestamp']):
                        missing.append('receipt predates step')
                _anchor(attempt['receipt'],'receipt scope',docs,mid,bad,missing,
                        dict(step,record='receipt',received=record['received'],received_zone=record['received_zone']))
        if missing or bad:
            row['inventory']='incomplete'
        prefix = q+('/'+a if a else '')+': '
        errors.extend(prefix+x for x in bad)
        blockers.extend(prefix+x for x in missing)
        row['errors'],row['blockers'] = sorted(set(bad)),sorted(set(missing))
    blockers.extend(gaps)
    return dict(_result(errors,blockers,result['rows']),matrix_version=3,inventory_gaps=sorted(set(gaps)))


def validate(case, matrix):
    """Validate an expected inventory independently of the submitted attempts."""
    try:
        if matrix.get('schema_version')==3:
            return _strict(case,matrix)
        return dict(_review(case,matrix),matrix_version=2,
                    inventory_gaps=['legacy inventory lacks independent roster and pack reconciliation'])
    except (KeyError, TypeError, ValueError, OverflowError, RecursionError, AttributeError):
        return _result(['invalid case or service matrix fields or references'], [], [])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    from .version import add_version
    add_version(parser)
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
