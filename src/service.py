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
        current += timedelta(days=1)
        if current > coverage_end:
            raise ValueError('holiday coverage ends before calculation is complete')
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
            'status': 'human_review_required', 'calendar': {'version': calendar.VERSION,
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
    for arg in ('step', 'calendar-version', 'checked-on'):
        parser.add_argument('--' + arg, required=True)
    args = parser.parse_args()
    try:
        result = provisional_service_date(date.fromisoformat(args.step), calendar_version=args.calendar_version,
                                          checked_on=date.fromisoformat(args.checked_on))
    except (TypeError, ValueError, OverflowError) as e:
        parser.error(str(e))
    print(json.dumps(result))

if __name__ == '__main__': main()
