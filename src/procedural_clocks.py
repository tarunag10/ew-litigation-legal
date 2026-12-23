"""Bounded E&W civil arithmetic. Scope assertions do not prove legal applicability."""
from calendar import monthrange
from datetime import date, time, timedelta
from zoneinfo import ZoneInfo

from .clock_math import ClockError, business_after, clear_days
from .deadline_record import _valid_timestamp, _parse_timestamp

ROOT = 'https://www.justice.gov.uk/courts/procedure-rules/civil/rules/part'
CALENDAR = 'https://www.gov.uk/bank-holidays'
HOLIDAYS = frozenset(date.fromisoformat(d) for d in """
2026-01-01 2026-04-03 2026-04-06 2026-05-04 2026-05-25 2026-08-31 2026-12-25 2026-12-28
2027-01-01 2027-03-26 2027-03-29 2027-05-03 2027-05-31 2027-08-30 2027-12-27 2027-12-28
2028-01-03 2028-04-14 2028-04-17 2028-05-01 2028-05-29 2028-08-28 2028-12-25 2028-12-26
2029-01-01 2029-03-30 2029-04-02 2029-05-07 2029-05-28 2029-08-27 2029-12-25 2029-12-26
""".split())


def url(part):
    return ROOT + ('-47-procedure-for-detailed-assessment' if part == 47 else f'{part:02d}')


def require(test, message='incomplete, inconsistent or unsupported facts'):
    if not test:
        raise ClockError(message)


def iso(value):
    require(isinstance(value, str))
    day = date.fromisoformat(value)
    require(day.isoformat() == value)
    return day


def months(day, count):
    year, month = divmod(day.year * 12 + day.month - 1 + count, 12)
    require(day.day <= monthrange(year, month + 1)[1], 'no corresponding calendar date; review month end')
    return date(year, month + 1, day.day)


# Trigger, rule, period and required act. Negative counts mean clear days before an event.
RULES = {
    'C05': {
        'acknowledgment': ('claim_served', '8.3(1)', 14, 'file'),
        'defendant_evidence': ('ack_filed', '8.5(3)-(4)', 0, 'concurrent'),
        'jurisdiction_no_application': ('ack_filed', '8.5(3)', 14, 'file'),
        'reply': ('defendant_evidence_served', '8.5(5)-(6)', 14, 'file_and_serve'),
        'claimant_evidence': ('claim_filed', '8.5(1)', 0, 'concurrent'),
    },
    'C06': {
        'ack_following_particulars': ('particulars_served', '10.3(1)(a)', 14, 'file'),
        'ack_with_claim': ('claim_served', '10.3(1)(b)', 14, 'file'),
        'defence_without_ack': ('particulars_served', '15.4(1)(a)', 14, 'file'),
        'defence_with_ack': ('particulars_served', '15.4(1)(b)', 28, 'file'),
        'ordinary_additional_claim': ('additional_claim_issued', '20.8(1)(b)', 14, 'serve'),
    },
    'C07': {
        'notice': ('hearing', '23.7(1)', -3, 'serve'),
        'without_notice_set_aside': ('order_served', '23.10', 7, 'file'),
        'no_representations': ('order_served', '23.8(3)(b)', 7, 'file'),
    },
    'C09': {
        'clarification_request': ('offer_made', '36.8(1)', 7, 'request'),
        'clarification_response': ('request_received', '36.8(2)', 7, 'respond'),
        'single_sum_payment': ('acceptance', '36.14(6)', 14, 'pay'),
        'relevant_period': ('offer_made', '36.5(1)(c)', None, 'period'),
    },
    'C10': {
        'budget': ('first_cmc', '3.13(1)(b)', -21, 'file_and_exchange'),
        'discussion_report': ('first_cmc', '3.13(2)', -7, 'file'),
        'commence_assessment': ('judgment', '47.7', 'months', 'serve'),
        'points_of_dispute': ('commencement_served', '47.9(2)', 21, 'serve'),
        'reply_to_points': ('points_served', '47.13(2)', 21, 'serve'),
        'request_hearing': ('commencement_period_expired', '47.14(1)', 'months', 'file'),
        'challenge_provisional': ('notice_received', '47.15(7)', 21, 'file_and_serve'),
    },
    'C11': {
        'appellant_file': ('decision', '52.12(2)(b)', 21, 'file'),
        'appellant_serve': ('notice_sealed', '52.12(3)', 14, 'serve'),
        'respondent_permission_below': ('appellant_notice_served', '52.13(4)-(5)(a)', 14, 'file'),
        'respondent_permission_above': ('permission_notification_served', '52.13(4)-(5)(b)', 14, 'file'),
        'respondent_combined_hearing': ('combined_notification_served', '52.13(4)-(5)(c)', 14, 'file'),
        'respondent_serve': ('respondent_notice_filed', '52.13(6)', 7, 'serve'),
    },
}


def calculate(category, day, facts, trace):
    """Return an unadjusted date, rule and URL. No general weekend roll-forward."""
    variant = facts['variant']
    trigger = facts['trigger']

    def fields(*extra):
        require(set(facts) == {'variant', 'trigger', *extra})

    def business(d):
        require(2026 <= d.year <= 2029, 'outside England and Wales holiday snapshot')
        eligible = d.weekday() < 5 and d not in HOLIDAYS
        trace.append([d.isoformat(), 'business' if eligible else 'weekend' if d.weekday() >= 5 else 'holiday'])
        return eligible

    def period(n, back=False, exclude=False):
        require(type(n) is int and 1 <= n <= 3660)
        trace.append(['clear_days', n, 'backward' if back else 'forward', 'exclude_event' if exclude else 'within'])
        if n <= 5:
            business(day)
        return clear_days(day, n, business if n <= 5 else lambda d: True,
                          backwards=back, exclude_end=exclude)

    if category == 'C08' and variant == 'fixed_time':
        fields('timestamp', 'milestone', 'clause_ref')
        require(trigger == 'order' and facts['milestone'] in ('trial','disclosure','witness','expert','directions')
                and isinstance(facts['clause_ref'], str) and facts['clause_ref'].strip())
        stamp = facts['timestamp']
        require(_valid_timestamp(stamp))
        local = _parse_timestamp(stamp).astimezone(ZoneInfo('Europe/London'))
        require(local.date() >= day, 'deadline precedes order')
        trace.extend([['act', 'fixed'], ['London', local.isoformat(), 'express order time']])
        return local.date(), 'express order, CPR 2.9', url(2)

    if category == 'C06' and variant == 'agreed_defence':
        fields('ack_filed', 'agreed_days', 'agreement_ref', 'court_notified_in_writing')
        extra = facts['agreed_days']
        require(trigger == 'particulars_served' and type(facts['ack_filed']) is bool
                and type(extra) is int and 1 <= extra <= 28
                and facts['court_notified_in_writing'] is True
                and isinstance(facts['agreement_ref'], str) and facts['agreement_ref'].strip(),
                'check defence agreement, length and court notification')
        base = 28 if facts['ack_filed'] else 14
        trace.extend([['act', 'file'], ['base_days', base], ['agreed_extension_days', extra]])
        return period(base + extra), 'CPR 15.4 and 15.5', url(15)

    if category == 'C09' and variant == 'withdrawal_application':
        fields('withdrawal_served', 'period_end', 'trial')
        withdrawal, end = iso(facts['withdrawal_served']), iso(facts['period_end'])
        require(trigger == 'acceptance_notice' and withdrawal < day < end,
                'check sequence of withdrawal, acceptance and relevant period')
        last = period(7)
        if facts['trial'] != 'not_listed':
            trial = iso(facts['trial'])
            require(trial > end, 'check trial proximity')
            last = min(last, trial - timedelta(days=1))
            trace.append(['before_first_day_of_trial', trial.isoformat()])
        return last, 'CPR 36.10(2)(b)', url(36)

    if category in ('C01', 'C08'):
        fields('days', 'direction', 'exclude_event')
        if category == 'C08':
            require(variant in ('disclosure', 'witness', 'expert', 'trial', 'directions'))
            require(trigger in ('order', 'order_served', 'hearing', 'trial'))
        else:
            require(variant == 'clear_days' and trigger == 'event')
        require(facts['direction'] in ('forward', 'backward') and type(facts['exclude_event']) is bool)
        back = facts['direction'] == 'backward'
        require(not back or facts['exclude_event'], 'backward calculation requires event exclusion')
        result = period(facts['days'], back, facts['exclude_event'])
        return result, 'CPR 2.8' + (' and supplied order' if category == 'C08' else ''), url(2)

    if category == 'C02':
        fields('extension')
        require(trigger == 'issue' and facts['extension'] is False and variant in ('domestic_step', 'service_out'))
        domestic = variant == 'domestic_step'
        trace.append(['calendar_months', 4 if domestic else 6,
                      'complete relevant step before midnight' if domestic else 'service abroad, not dispatch'])
        return months(day, 4 if domestic else 6), 'CPR 7.5(1)' if domestic else 'CPR 7.5(2)', url(7)

    if category == 'C03':
        fields('document_class', 'territory')
        require(variant == 'deemed_claim' and trigger == 'relevant_step'
                and facts['document_class'] == 'claim_form' and facts['territory'] == 'england-and-wales')
        business(day)
        trace.append(['business_days_after', 2])
        return business_after(day, 2, business), 'CPR 6.14', url(6)

    if category == 'C04':
        require(trigger == 'service_step' and facts['document_class'] == 'other'
                and facts['territory'] == 'england-and-wales')
        today = business(day)
        if variant in ('first_class_post', 'document_exchange'):
            fields('document_class', 'territory')
            second = day + timedelta(days=2)
            trace.append(['second_calendar_day', second.isoformat()])
            result = second if business(second) else business_after(second, 1, business)
        else:
            fields('document_class', 'territory', 'timestamp')
            require(variant in ('personal', 'permitted_address', 'fax_completed', 'electronic_sent'))
            stamp = facts['timestamp']
            require(_valid_timestamp(stamp), 'valid offset-bearing timestamp required')
            local = _parse_timestamp(stamp).astimezone(ZoneInfo('Europe/London'))
            require(local.date() == day, 'London step date mismatch')
            trace.append(['London', local.isoformat(), 'strictly before 16:30'])
            result = day if today and local.time() < time(16, 30) else business_after(day, 1, business)
        return result, 'CPR 6.26', url(6)

    expected, rule, amount, act = RULES[category][variant]
    require(trigger == expected, 'wrong triggering event')
    trace.append(['act', act])
    if category == 'C05':
        fields('jurisdiction_contested')
        require(facts['jurisdiction_contested'] is (variant == 'jurisdiction_no_application'))
    elif category == 'C06' and variant == 'ordinary_additional_claim':
        fields('permission_required', 'contribution_or_counterclaim')
        require(facts['permission_required'] is False and facts['contribution_or_counterclaim'] is False)
    elif category == 'C09' and variant == 'relevant_period':
        fields('specified_days', 'trial')
        amount = facts['specified_days']
        require(type(amount) is int and 21 <= amount <= 3660)
        require(facts['trial'] == 'not_listed' or iso(facts['trial']) > day + timedelta(days=amount),
                'offer or relevant period close to trial')
        trace.append(['not an acceptance expiry'])
    elif category == 'C10' and variant == 'budget':
        fields('represented', 'dq_budget')
        require(facts['represented'] is True and facts['dq_budget'] is False)
    elif category == 'C11':
        fields('special_route', 'court_directed_period')
        require(facts['special_route'] is False and facts['court_directed_period'] is False)
    else:
        fields()
    if act == 'concurrent':
        trace.append(['same time as trigger, not end of day'])
        result = day
    elif amount == 'months':
        trace.append(['calendar_months', 3])
        result = months(day, 3)
    else:
        result = period(abs(amount), amount < 0, amount < 0)
    if variant in ('notice', 'appellant_serve', 'respondent_serve'):
        trace.append(['as soon as practicable; outer boundary only'])
    return result, 'CPR ' + rule, url(int(rule.split('.')[0]))
