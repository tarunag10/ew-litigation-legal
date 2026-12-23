"""Directional day counting. The supplied predicate owns calendar policy and coverage."""
from datetime import date, timedelta
from typing import Callable


MAX_SCAN_DAYS = 36600


class ClockError(ValueError):
    """A fixed public explanation safe to return with a withheld preview."""



def clear_days(day: date, n: int, eligible: Callable[[date], bool], *,
               backwards: bool = False, exclude_end: bool = False) -> date:
    """Count n qualifying dates strictly beyond day, then optionally skip the endpoint.

    The extra endpoint is exactly one calendar day. Closure handling, if applicable,
    is a separate operation. Raise on unknown classifications, never treat them as
    holidays. Callers must independently verify coverage of the anchor and endpoint.
    """
    if type(day) is not date or type(n) is not int or not 1 <= n <= MAX_SCAN_DAYS or not callable(eligible):
        raise ClockError('a date, positive integer and day predicate are required')
    if type(backwards) is not bool or type(exclude_end) is not bool:
        raise ClockError('direction and endpoint flags must be booleans')
    step = timedelta(days=-1 if backwards else 1)
    current = day
    try:
        budget = MAX_SCAN_DAYS
        while n:
            if not budget:
                raise ClockError('calendar scan limit exceeded')
            budget -= 1
            current += step
            available = eligible(current)
            if type(available) is not bool:
                raise ClockError('calendar classification unavailable')
            if available:
                n -= 1
        return current + step if exclude_end else current
    except OverflowError as exc:
        raise ClockError('date outside supported range') from exc


def business_after(day: date, n: int, eligible: Callable[[date], bool]) -> date:
    """Return the nth eligible day strictly after day."""
    return clear_days(day, n, eligible)
