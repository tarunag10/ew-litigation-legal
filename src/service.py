"""Narrow CPR 6.14 model; caller must verify validity and calendar completeness."""
from datetime import date, timedelta
import argparse
import json

def claim_form_deemed_service(step_date, holidays, coverage_start, coverage_end):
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

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('step', 'holidays', 'coverage-start', 'coverage-end'):
        parser.add_argument('--'+arg, required=True)
    args = parser.parse_args()
    try:
        result = claim_form_deemed_service(date.fromisoformat(args.step), {date.fromisoformat(x) for x in args.holidays.split(',') if x}, date.fromisoformat(args.coverage_start), date.fromisoformat(args.coverage_end))
    except (TypeError, ValueError, OverflowError) as e:
        parser.error(str(e))
    print(json.dumps({'provisional_date': result.isoformat(), 'rule': 'CPR 6.14', 'status': 'human_review_required', 'assumptions': ['known relevant step', 'valid permitted service', 'complete supplied England and Wales holiday calendar', 'no overriding rule or order']}))

if __name__ == '__main__': main()
