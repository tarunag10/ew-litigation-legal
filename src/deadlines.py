"""Calculate a private arithmetic preview. Never certifies a deadline or chains previews."""
import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path

from . import procedural_clocks as civil, specialist_clocks as specialist
from .json_input import load_file
from .review_service import digest, review

REGISTRY = Path(__file__).resolve().parents[1] / 'knowledge/clock-sources.json'
CATEGORIES = tuple(f'C{i:02}' for i in range(1, 17))
FIELDS = set('category day facts conflicts orders exceptions trigger_ref office'.split())


def sources():
    rows = load_file(REGISTRY)
    ids = {row['id']: row['url'] for row in rows}
    civil.require(len(rows) == len(ids) == len(set(ids.values())), 'duplicate source')
    return rows


def _office(raw, office, category, trace):
    if office is None:
        return None
    civil.require(category in ('C01', 'C05', 'C06', 'C07', 'C08', 'C10', 'C11')
                  and isinstance(office, dict) and set(office) == {'act', 'evidence_ref', 'open_days'}
                  and office['act'] == 'court_office' and isinstance(office['evidence_ref'], str)
                  and office['evidence_ref'].strip(), 'court-office applicability or evidence missing')
    act = next((x[1] for x in trace if x[0] == 'act'), None)
    civil.require(act in (None, 'file', 'file_and_serve', 'file_and_exchange')
                  and not any(x[0] == 'clear_days' and (x[2] == 'backward' or x[3] == 'exclude_event')
                              for x in trace), 'cannot shift service, linked or backward event')
    days = office['open_days']
    civil.require(isinstance(days, dict) and 1 <= len(days) <= 31
                  and all(civil.iso(k) and type(v) is bool for k, v in days.items()))
    for n in range(31):
        day = (raw + timedelta(days=n)).isoformat()
        civil.require(day in days, 'office opening evidence incomplete')
        trace.append(['office', day, days[day]])
        if days[day]:
            return day
    raise ValueError('no evidenced open date')


def _run(request, case):
    civil.require(isinstance(request, dict) and set(request) == FIELDS, 'invalid clock envelope')
    category, facts = request['category'], request['facts']
    civil.require(category in CATEGORIES and isinstance(facts, dict)
                  and isinstance(facts.get('variant'), str) and isinstance(facts.get('trigger'), str))
    day = civil.iso(request['day'])
    ref = request['trigger_ref']
    civil.require(isinstance(ref, str) and ref.strip() == ref and ref and ref.isprintable() and ref.casefold() not in ('unknown', 'pending'))
    civil.require(request['conflicts'] == [] and request['exceptions'] == [],
                  'unresolved conflict, extension or exception')
    civil.require(request['orders'] == ('operative' if category == 'C08' else 'none_applicable'),
                  'order review or variation outstanding')
    trace = [['trigger', facts['trigger'], day.isoformat()]]
    if case is not None:
        parent = review('case-v2', case)
        civil.require(parent['valid'] and parent['status'] != 'blocked', 'case requires review')
        event = next((e for e in case['graph']['events'] if e['id'] == ref), None)
        civil.require(event and event.get('status') == 'evidenced' and event.get('date') == request['day']
                      and event.get('kind') == facts['trigger'], 'case event, kind or date mismatch')
        trace.append(['case_sha256', digest(case)])
    if category in specialist.SOURCES:
        raw, rule, source = specialist.calculate(category, day, facts)
        trace.append(['unadjusted_specialist_boundary', facts['variant'], (raw-day).days])
    else:
        raw, rule, source = civil.calculate(category, day, facts, trace)
    if any(len(step) == 2 and step[1] in ('business', 'holiday', 'weekend') for step in trace):
        civil.require(2026 <= raw.year <= 2029, 'calendar endpoint outside snapshot')
        trace.append(['calendar', civil.CALENDAR, 'England and Wales', '2026-01-01', '2029-12-31', '2026-12-23'])
    trace.append(['unadjusted', raw.isoformat()])
    adjusted = _office(raw, request['office'], category, trace)
    related = [r for r in sources() if category in r['categories']]
    civil.require(any(r['url'] == source for r in related), 'unregistered clock source')
    return dict(engine_version=1, precision='instant' if facts['variant'] == 'fixed_time' else 'date',
                category=category, variant=facts['variant'], source=source, rule=rule, trace=trace,
                source_ids=[r['id'] for r in related], candidate_date=raw.isoformat(),
                office_only_candidate=adjusted, request_sha256=digest(request))


def preview(request, *, case=None, watch=None, as_of=None):
    """No caller assertions can turn a calculation into permission to rely on it."""
    result = dict(valid=False, status='blocked', decision=None, human_review_required=True,
                  deadline_certified=False, candidate_date=None, office_only_candidate=None,
                  blockers=['legal applicability and practitioner decision required'])
    try:
        civil.require(as_of is None or watch is not None, 'watch state required for dated replay')
        calculation = _run(request, case)
        if case is None:
            result['blockers'].append('no matching case evidence verified')
        if watch is None:
            result['blockers'].append('no current source observation checked')
        else:
            from .source_watch_engine import observation
            checked = as_of if as_of is not None else datetime.now(timezone.utc).date().isoformat()
            civil.require(civil.iso(checked) <= datetime.now(timezone.utc).date(), 'future observation date')
            civil.require(watch['urls'] == {r['id']: r['url'] for r in sources()}, 'watch registry mismatch')
            pending = []
            for sid in calculation['source_ids']:
                obs = observation(watch, sid)
                if obs['checked_on'] != checked or not obs['available'] or obs['pending_change']:
                    pending.append(sid)
            if pending:
                result['blockers'].append('source review outstanding: ' + ', '.join(pending))
                return result
            result['blockers'].append('observation alone does not establish current law')
            calculation['as_of'] = checked
            calculation['watch_sha256'] = digest(watch)
        result.update(calculation, valid=True)
    except civil.ClockError as exc:
        result['blockers'].append(str(exc))
    except (KeyError, TypeError, ValueError, OverflowError, OSError, AttributeError, RecursionError):
        result['blockers'].append('check input, scope, dates, calendar coverage and evidence')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    from .version import add_version
    add_version(parser)
    parser.add_argument('request')
    parser.add_argument('--case')
    parser.add_argument('--watch')
    parser.add_argument('--as-of', help='watch replay date (defaults to UTC today)')
    args = parser.parse_args()
    try:
        state = None
        if args.watch is not None:
            from .source_watch_engine import load_state
            state = load_state(args.watch, {r['id']: r['url'] for r in sources()})
        case = load_file(args.case) if args.case is not None else None
        if args.case is not None and not isinstance(case, dict):
            raise ValueError
        result = preview(load_file(args.request), case=case, watch=state, as_of=args.as_of)
    except (KeyError, OSError, ValueError, TypeError):
        result = preview(None)
    print(json.dumps(result, indent=2))
    return 2 if result['valid'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
