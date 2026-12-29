"""C08 fixed-time projections for one direction, recipient and capacity at a time."""
import argparse
from datetime import timezone
import json
import re
from zoneinfo import ZoneInfo

from . import calendar_evidence as calendar
from . import deadlines, order_review
from .clock_math import ClockError
from .deadline_record import _parse_timestamp, _valid_timestamp, event_shape_errors
from .evidence_anchor import validate_anchor
from .json_input import load_file
from .procedural_clocks import require
from .review_service import canonical_bytes, digest, review

SCOPE = ('recipient', 'capacity', 'obligation_id')
FIELDS = {'schema_version', 'matter_id', *SCOPE, 'order_id', 'clause_id', 'time_zone',
          'office', 'exceptions', 'prior_dependency_sha256'}


def _london(stamp):
    require(_valid_timestamp(stamp), 'express date, time and UTC offset required')
    parsed = _parse_timestamp(stamp)
    local = parsed.astimezone(timezone.utc).astimezone(ZoneInfo('Europe/London'))
    require(parsed.utcoffset() == local.utcoffset(), 'time conflicts with London offset or DST gap')
    return local


def _office(matter, office, due, trace):
    """Check one exact office interval. No automatic change to an express direction."""
    require(isinstance(office, dict) and set(office) == {'opens', 'closes', 'anchor'},
            'office act requires opening evidence')
    ref = office['anchor']
    require(not event_shape_errors({'evidence': [ref]}), 'office evidence reference required')
    documents = {d['id']: d for d in matter['documents']}
    errors, blockers = validate_anchor(ref, documents, matter['matter_id'])
    record = dict(matter_id=matter['matter_id'], court=matter['court'], day=due.date().isoformat(),
                  opens=office['opens'], closes=office['closes'])
    require(not errors and not blockers and ref['quote'] == canonical_bytes(record).decode(),
            'office evidence must match the court, day and opening hours')
    trace.append(['office', record, digest(ref)])
    require(record['opens'] is not None or record['closes'] is not None,
            'office closed: obtain directions and check alternatives')
    start, end = _london(record['opens']), _london(record['closes'])
    require(start.date() == end.date() == due.date()
            and start.timestamp() <= due.timestamp() < end.timestamp(),
            'express time outside evidenced office interval')
    return digest([office, documents[ref['document_id']]])


def _project(case, register, request, result, watch):
    require(isinstance(request, dict) and set(request) == FIELDS
            and type(request['schema_version']) is int and request['schema_version'] == 1,
            'invalid order clock request')
    parent = review('case-v2', case)
    require(parent['valid'], 'invalid case')
    matter = case['graph']['matter']
    require(request['matter_id'] == matter['matter_id'] and matter.get('synthetic') is True,
            'matching fictional matter required')
    result['urgent_dates'] = case['instructions']['urgent_dates']
    result['snapshot_sha256'] = digest(case)
    result['request_sha256'] = digest(request)
    result['blockers'].extend(parent['blockers'])
    require(parent['status'] != 'blocked', 'case requires review')
    prior = request['prior_dependency_sha256']
    require(prior is None or isinstance(prior, str) and re.fullmatch('[a-f0-9]{64}', prior),
            'invalid prior dependency digest')
    require(request['exceptions'] == [], 'exception or stay requires review')
    require(request['time_zone'] == 'Europe/London', 'explicit Europe/London scope required')

    assessment = order_review.review(case, register)
    result['blockers'].extend(assessment['blockers'])
    require(assessment['valid'], 'invalid or outdated order register')
    require(not assessment['scope_untrusted'], 'verify order scope and transcription')
    rows = assessment['rows']
    active = [r for r in rows if r['state'] != 'superseded'
              and all(r[key] == request[key] for key in SCOPE)]
    require(len(active) == 1 and active[0]['state'] == 'candidate' and not active[0]['blockers'],
            'resolve competing, proposed or incomplete directions for this obligation')
    row = active[0]
    require(all(row[k] == request[k] for k in ('order_id', 'clause_id')),
            'clause superseded or outside requested scope')
    require(row['kind'] in ('hearing', 'evidence', 'filing', 'service', 'disclosure')
            and not any(r['kind'] == 'stay' and r['state'] != 'superseded' for r in rows),
            'stay or unsupported direction requires review')
    trace = result['trace']
    trace.append(['clause', row['order_id'], row['clause_id'], row['recipient'], row['capacity'],
                  row['obligation_id'], row['kind'], row['dependency_sha256']])
    due = _london(row['due_at'])
    order = next(r for r in register['orders'] if r['id'] == row['order_id'])
    operative = _parse_timestamp(order['operative']).astimezone(ZoneInfo('Europe/London'))
    require(due.timestamp() >= operative.timestamp(), 'express time before operative instant')
    day = due.date()
    require(calendar.START <= day <= calendar.END, 'date outside bounded calendar')
    calendar_sha = digest([calendar.VERSION, calendar.SOURCE, calendar.START.isoformat(),
                           calendar.END.isoformat(), sorted(d.isoformat() for d in calendar.HOLIDAYS)])
    trace.append(['calendar', calendar.VERSION, calendar.SOURCE, calendar.START.isoformat(),
                  calendar.END.isoformat(), day in calendar.HOLIDAYS, day.weekday() >= 5, calendar_sha])
    office_digest = None
    if row['kind'] == 'filing':
        office_digest = _office(matter, request['office'], due, trace)
    else:
        require(request['office'] is None, 'no office adjustment for this direction')
    calculation = deadlines.preview(dict(
        category='C08', day=operative.date().isoformat(), trigger_ref=row['order_id'],
        orders='operative', office=None, conflicts=[], exceptions=[],
        facts=dict(variant='fixed_time', trigger='order', timestamp=row['due_at'],
                   milestone='directions', clause_ref=row['clause_id'])), watch=watch)
    result['blockers'].extend(b for b in calculation['blockers'] if b != 'no matching case evidence verified')
    require(calculation['valid'] and calculation['candidate_date'] == day.isoformat(),
            'fixed-time clock unavailable')
    trace.extend(calculation['trace'])
    scope = {key: request[key] for key in ('matter_id', *SCOPE, 'order_id', 'clause_id', 'time_zone')}
    dependency = digest([scope, matter['court'], matter['route'], row['dependency_sha256'],
                         calculation['request_sha256'], calculation['engine_version'],
                         calculation['source_ids'], calculation.get('watch_sha256'), calendar_sha, office_digest])
    if day in calendar.HOLIDAYS or day.weekday() >= 5:
        result['blockers'].append('express time on holiday or weekend: review without automatic adjustment')
    if due.timestamp() <= _parse_timestamp(case['instructions']['as_of_instant']).timestamp():
        result['blockers'].append('express time reached or passed: escalate immediately')
    result.update({k: calculation[k] for k in ('source', 'rule', 'engine_version', 'variant', 'watch_sha256')
                   if k in calculation})
    result.update(valid=True, scope=scope, source_ids=calculation['source_ids'],
                  candidate_instant=due.isoformat(), candidate_date=day.isoformat(),
                  dependency_sha256=dependency, precision='instant',
                  change='initial' if prior is None else 'unchanged' if prior == dependency else 'recalculated')


def preview(case, register, request, *, watch=None):
    result = dict(valid=False, category='C08', status='blocked', decision=None, human_review_required=True,
                  deadline_certified=False, external_action_authorised=False,
                  candidate_date=None, candidate_instant=None, change='withheld',
                  dependency_sha256=None, urgent_dates=None, trace=[], errors=[],
                  blockers=['verify applicable law, complete orders and evidence with a practitioner'])
    try:
        _project(case, register, request, result, watch)
    except ClockError as exc:
        result['blockers'].append(str(exc))
    except (ValueError, KeyError, TypeError, AttributeError, OSError, OverflowError, RecursionError, StopIteration):
        result['errors'].append('invalid case, register, calendar or evidence')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    from .version import add_version
    add_version(parser)
    for key in ('case', 'register', 'request'):
        parser.add_argument(key)
    parser.add_argument('--watch')
    args = parser.parse_args()
    try:
        watch = None
        if args.watch:
            from .source_watch_engine import load_state
            watch = load_state(args.watch, {r['id']: r['url'] for r in deadlines.sources()})
        result = preview(load_file(args.case), load_file(args.register), load_file(args.request), watch=watch)
    except (OSError, ValueError):
        parser.error('cannot read private input')
    print(json.dumps(result, indent=2))
    return 2 if result['valid'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
