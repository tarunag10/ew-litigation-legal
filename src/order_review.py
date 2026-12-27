"""Private comparison of supplied order clauses. No legal precedence inferred."""
import argparse
from collections import defaultdict
from datetime import date, timezone
import json
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .deadline_record import _parse_timestamp, _valid_timestamp, event_shape_errors
from .evidence_anchor import validate_anchor
from .json_input import load_bytes, load_file
from .review_service import canonical_bytes, digest, review as review_case

TIMES = ('made', 'sealed', 'received', 'operative')
SCOPE = ('recipient', 'capacity', 'obligation_id', 'kind')
KINDS = {'evidence', 'hearing', 'service', 'filing', 'disclosure', 'stay', 'other'}
FORMS = {'sealed_order', 'draft_consent_order', 'agreement', 'unsealed_order', 'unknown'}


def _require(condition, message='invalid order register'):
    if not condition:
        raise ValueError(message)


def _token(value):
    return isinstance(value, str) and 0 < len(value) <= 100 and value.isprintable() and value.strip() == value


def _instant(stamp, label, gaps):
    if stamp is None:
        gaps.append(label + ' missing')
        return None
    if not _valid_timestamp(stamp):
        _require(isinstance(stamp, str) and date.fromisoformat(stamp).isoformat() == stamp)
        gaps.append(label + ' date only')
        return None
    supplied = _parse_timestamp(stamp)
    utc = supplied.astimezone(timezone.utc)
    if utc.astimezone(ZoneInfo('Europe/London')).utcoffset() != supplied.utcoffset():
        gaps.append(label + ' differs from London offset')
    return utc


def _source(anchor, docs, mid, gaps):
    _require(not event_shape_errors({'evidence': [anchor]}))
    _require(set(anchor) == {'document_id', 'document_version', 'locator', 'quote', 'start', 'end'})
    doc = docs[anchor['document_id']]
    _require(doc.get('intake', {}).get('options', {}).get('privilege', 'internal') == 'internal',
             'restricted order evidence')
    errors, blockers = validate_anchor(anchor, docs, mid)
    _require(not errors, 'invalid order anchor')
    gaps.extend(blockers)
    return doc


def _omitted_notes(docs, orders):
    """Match the exact transcription convention. Never infer an order from prose."""
    declared = {(o['id'], o['summary']['document_id'], o['summary']['quote'])
                for o in orders if o['summary'] is not None}
    required = {'id', 'form', 'matter_id', 'clauses_sha256', *TIMES}
    for doc in docs.values():
        for line in doc['text'].splitlines():
            if '"clauses_sha256"' not in line:
                continue
            try:
                record = load_bytes(line.encode())
            except ValueError:
                continue
            if isinstance(record, dict) and set(record)==required:
                if (record['id'], doc['id'], line.strip()) not in declared:
                    return True
    return False


def _lifecycle(order, as_of, docs, mid, gaps, scope_gaps):
    _require(set(order) == {'id', 'form', 'summary', 'clauses', *TIMES})
    _require(order['form'] in FORMS)
    clauses = order['clauses']
    _require(isinstance(clauses, list) and 1 <= len(clauses) <= 200)
    for clause in clauses:
        _require(isinstance(clause, dict) and _token(clause['clause_id']))
    # The structured transcription covers scope and all anchors, independent of upload order.
    metadata = {k: order[k] for k in ('id', 'form', *TIMES)}
    metadata.update(matter_id=mid, clauses_sha256=digest(sorted(clauses, key=lambda c: c['clause_id'])))
    summary = order['summary']
    source_hash = None
    if summary is None or summary['document_id'] not in docs:
        gaps.append('order transcription missing')
    else:
        doc = _source(summary, docs, mid, gaps)
        source_hash = doc.get('source_sha256')
        if doc.get('locations_complete') is not True:
            gaps.append('order transcription coverage incomplete')
        if canonical_bytes(metadata).decode() != summary['quote']:
            gaps.append('order transcription does not match evidence')
    if gaps:
        scope_gaps.append('order scope untrusted: check transcription for '+order['id'])
    times = {k: _instant(order[k], k, gaps) for k in TIMES}
    for key, value in times.items():
        if value and (as_of is None or value > as_of):
            gaps.append(key + ' after review or review instant missing')
        if value and times['made'] and value < times['made']:
            gaps.append(key + ' precedes making')
    if order['form'] != 'sealed_order':
        gaps.append('instrument requires separate review')
    return times, digest([metadata, summary, source_hash])


def _compare(group, times):
    """Check the complete chain before treating any old clause as superseded."""
    sealed = {r['clause_id']:r for r in group if r['form']=='sealed_order'}
    parents = {r['clause_id']:r['replaces'] for r in group}
    for key in parents:
        seen = set()
        while key is not None:
            _require(key not in seen, 'cyclic variation')
            seen.add(key)
            key = parents[key]
    if not sealed:
        return
    predecessors = []
    for child in sealed.values():
        previous = child['replaces']
        if previous is None:
            continue
        if previous not in sealed:
            child['blockers'].append('variation refers to an unconfirmed instrument')
            continue
        predecessors.append(previous)
        before, after = times[sealed[previous]['order_id']], times[child['order_id']]
        for field in ('made','operative'):
            if before[field] and after[field] and before[field] >= after[field]:
                child['blockers'].append('variation chronology unresolved: ' + field)
    conflict = len(set(predecessors)) != len(sealed)-1
    uncertain = any(r['blockers'] for r in sealed.values())
    for key,row in sealed.items():
        if conflict:
            row['state'] = 'conflict'
            row['blockers'].append('competing directions for the same obligation')
        elif uncertain:
            row['state'] = 'unresolved'
            row['blockers'].append('verify all linked directions')
        else:
            row['state'] = 'superseded' if key in predecessors else 'candidate'


def _rows(case, register):
    graph = case['graph']
    matter = graph['matter']
    mid = matter['matter_id']
    docs = {d['id']:d for d in matter['documents']}
    parties = {p['id']:p['role'] for p in graph['parties']}
    _require(set(register)=={'schema_version','matter_id','snapshot_sha256','expected_order_ids','orders'})
    _require(type(register['schema_version']) is int and register['schema_version']==1)
    _require(register['matter_id']==mid and register['snapshot_sha256']==digest(case), 'order scope mismatch')
    expected, orders = register['expected_order_ids'], register['orders']
    _require(isinstance(expected,list) and isinstance(orders,list) and len(expected)<=100 and len(orders)<=100)
    _require(all(_token(k) for k in expected) and len(set(expected))==len(expected))
    _require(sum(len(order['clauses']) for order in orders)<=500, 'too many clauses')
    as_of = case['instructions']['as_of_instant']
    scope_gaps = []
    if _omitted_notes(docs,orders):
        scope_gaps.append('order scope untrusted: omitted order transcription')
    rows, times, sources = {}, {}, set()
    groups = defaultdict(list)
    for order in orders:
        key = order['id']
        _require(_token(key) and key not in times and key in expected, 'duplicate or undeclared order')
        gaps = []
        times[key], attestation = _lifecycle(order, _parse_timestamp(as_of) if as_of else None, docs, mid, gaps, scope_gaps)
        source_ids = {c['anchor']['document_id'] for c in order['clauses']}
        _require(len(source_ids)==1 and not sources.intersection(source_ids), 'ambiguous order source')
        sources.update(source_ids)
        for clause in order['clauses']:
            _require(set(clause)=={'clause_id','replaces','due_at','anchor',*SCOPE})
            cid = clause['clause_id']
            _require(cid not in rows and all(_token(clause[k]) for k in SCOPE))
            _require(clause['kind'] in KINDS and clause['recipient'] in parties)
            _require(clause['replaces'] is None or _token(clause['replaces']))
            missing = gaps.copy()
            if parties[clause['recipient']] != clause['capacity']:
                missing.append('recipient capacity mismatch')
            doc = _source(clause['anchor'], docs, mid, missing)
            if doc.get('locations_complete') is not True or doc.get('status')!='available':
                scope_gaps.append('order scope untrusted: incomplete order source '+key)
            text = clause['anchor']['quote']
            due = clause['due_at']
            _instant(due, 'due_at', missing)
            if due and due not in text:
                missing.append('exact time or date absent from quoted direction')
            if clause['kind'] in ('stay','other'):
                missing.append('specialist interpretation required')
            scope = tuple(clause[k] for k in SCOPE)
            row = dict(clause, order_id=key, form=order['form'], text=text, previous_text=None,
                       state='proposed' if order['form'] in ('agreement','draft_consent_order') else 'unresolved',
                       lifecycle={k:order[k] for k in TIMES}, blockers=missing,
                       source_sha256=doc.get('source_sha256'), transcription_sha256=attestation)
            rows[cid] = row
            groups[scope].append(row)
    for row in rows.values():
        if row['replaces'] is not None:
            prior = rows[row['replaces']]
            _require(prior['order_id']!=row['order_id'] and all(row[k]==prior[k] for k in SCOPE),
                     'variation must name a different order with matching scope')
            row['previous_text'] = prior['text']
    absent = sorted(set(expected)-times.keys())
    if absent:
        scope_gaps.append('order scope untrusted: expected order missing')
    for group in groups.values():
        for row in group:
            if absent:
                row['blockers'].append('expected order missing')
        _compare(group,times)
        if scope_gaps:
            for row in group:
                if row['state'] in ('candidate','superseded'):
                    row['state'] = 'unresolved'
                    row['blockers'].append('order scope untrusted')
        fingerprint = digest([mid, matter['court'], matter['route'], matter['jurisdiction'], absent,
                              sorted(group,key=lambda r:r['clause_id'])])
        for row in group:
            row['dependency_sha256'] = digest([fingerprint,row['clause_id']])
    return [rows[key] for key in sorted(rows)], absent, scope_gaps


def review(case, register):
    result = dict(valid=False, scope_untrusted=True, errors=[], blockers=[], rows=[], decision=None, status='blocked',
                  human_review_required=True, deadline_calculated=False, external_action_authorised=False)
    try:
        audit = review_case('case-v2', case)
        _require(audit['valid'] and isinstance(register,dict))
        rows, absent, scope_gaps = _rows(case, register)
        blockers = ['confirm the order inventory and legal effect independently', *audit['blockers']]
        blockers.extend(scope_gaps)
        blockers.extend('missing order: '+key for key in absent)
        blockers.extend(row['clause_id']+': '+gap for row in rows for gap in row['blockers'])
        result.update(valid=True,scope_untrusted=bool(scope_gaps),rows=rows,blockers=sorted(set(blockers)),
                      snapshot_sha256=digest(case),register_sha256=digest(register))
    except (TypeError, KeyError, AttributeError, ValueError, RecursionError, OverflowError, ZoneInfoNotFoundError):
        result['blockers'].append('order scope untrusted: invalid register or evidence')
        result['errors'].append('invalid case, order inventory, lifecycle, linkage or evidence')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    from .version import add_version
    add_version(parser)
    parser.add_argument('case')
    parser.add_argument('register')
    args = parser.parse_args()
    try:
        result = review(load_file(args.case),load_file(args.register))
    except (OSError,ValueError):
        result = review(None,None)
    print(json.dumps(result,indent=2))
    return 2 if result['valid'] else 1


if __name__=='__main__':
    raise SystemExit(main())
