"""Abstract business-day arithmetic and a separate evidence-gated interface."""
from datetime import date, timedelta
import argparse
import json
from . import calendar_evidence as calendar


def claim_form_deemed_service(step_date, holidays, coverage_start, coverage_end):
    """Pure arithmetic only. Caller-supplied coverage is not verified evidence."""
    if not all(type(d) is date for d in (step_date, coverage_start, coverage_end)):
        raise TypeError('dates must be datetime.date values')
    if coverage_start > step_date or coverage_end < step_date or coverage_end < coverage_start:
        raise ValueError('coverage must include the step date')
    if not isinstance(holidays, (set, frozenset)) or any(type(d) is not date for d in holidays):
        raise TypeError('holidays must be a set of dates')
    current, count = step_date, 0
    while count < 2:
        if current >= coverage_end:
            raise ValueError('holiday coverage ends before calculation is complete')
        current += timedelta(days=1)
        if current.weekday() < 5 and current not in holidays:
            count += 1
    return current


def provisional_service_date(step_date, *, calendar_version, checked_on, conflicts=(), exceptional_closures=()):
    """Require bounded snapshot evidence; never resolve conflicting orders or closures."""
    if calendar_version != calendar.VERSION or type(checked_on) is not date or checked_on != calendar.CHECKED_ON:
        raise ValueError('calendar version or snapshot check date unavailable')
    if not isinstance(conflicts, (list, tuple)) or not isinstance(exceptional_closures, (list, tuple)):
        raise TypeError('conflicts and exceptional closures must be sequences')
    if conflicts or exceptional_closures:
        raise ValueError('conflicting order dates or exceptional closures require review')
    result = claim_form_deemed_service(step_date, calendar.HOLIDAYS, calendar.START, calendar.END)
    return {'provisional_date': result.isoformat(), 'rule': 'CPR 6.14',
            'status': 'blocked', 'anchor_structurally_verified': False, 'calendar': {'version': calendar.VERSION,
            'source': calendar.SOURCE, 'territory': 'England and Wales',
            'checked_on': calendar.CHECKED_ON.isoformat(), 'coverage_start': calendar.START.isoformat(),
            'coverage_end': calendar.END.isoformat()},
            'assumptions': ['known relevant step', 'valid permitted service',
                            'no overriding rule or order', 'no unrecorded exceptional closure'],
            'limitations': ['Snapshot is historical; current completeness and subsequent changes are unverified',
                            'Bank holidays do not establish court office availability',
                            'No legal eligibility, absence of conflicts, or order interpretation has been verified']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    from .version import add_version
    add_version(parser)
    for arg in ('step', 'calendar-version', 'checked-on'):
        parser.add_argument('--' + arg, required=True)
    args = parser.parse_args()
    try:
        result = provisional_service_date(date.fromisoformat(args.step), calendar_version=args.calendar_version,
                                          checked_on=date.fromisoformat(args.checked_on))
    except (TypeError, ValueError, OverflowError) as e:
        parser.error(str(e))
    print(json.dumps(result))

def evidence_gated_service_date(event, matter, *, graph=None, event_id=None, calendar_version, checked_on, conflicts=(), exceptional_closures=()):
    """Calculate only after the event validator has no errors or blockers.

    This does not establish legal relevance, service validity, or approval. The
    legacy arithmetic interfaces remain explicitly ungated and experimental.
    """
    from .deadline_record import validate
    result = validate(event, matter)
    if not isinstance(event, dict) or event.get('event_type') != 'service_step':
        raise ValueError('service calculation requires a service step event')
    if not result['valid'] or result['status'] == 'blocked':
        raise ValueError('event evidence or other prerequisites require review')
    from .case_graph import validate as validate_graph
    if not isinstance(graph, dict) or graph.get('matter') != matter:
        raise ValueError('matching case graph required for conflicting evidence review')
    graph_result = validate_graph(graph)
    if not graph_result['valid'] or graph_result['status'] == 'blocked':
        raise ValueError('case graph evidence or conflicts require review')
    matches = [e for e in graph.get('events', []) if isinstance(e, dict) and e.get('id') == event_id]
    if len(matches) != 1 or matches[0].get('kind') != event['event_type'] or matches[0].get('date') != event['timestamp'][:10] or matches[0].get('evidence') != event.get('evidence'):
        raise ValueError('case graph does not match service event evidence')
    if not result.get('uk_local_time') or result['uk_local_time']['timestamp'][:10] != event['timestamp'][:10]:
        raise ValueError('service step date differs or is unavailable in London; review required')
    step = date.fromisoformat(result['uk_local_time']['timestamp'][:10])
    output = provisional_service_date(step, calendar_version=calendar_version, checked_on=checked_on,
                                      conflicts=conflicts, exceptional_closures=exceptional_closures)
    output['status'] = 'human_review_required'
    output['anchor_structurally_verified'] = True
    return output


if __name__ == '__main__':
    main()
