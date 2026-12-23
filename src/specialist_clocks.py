"""C12–C16 raw risk boundaries under explicit assumptions. No approval, filing or service."""
from datetime import date, timedelta

from .clock_math import ClockError

_CA = 'https://www.legislation.gov.uk/ukpga/2006/46/section/'
_LA = 'https://www.legislation.gov.uk/ukpga/1980/58/section/'
_LTA = 'https://www.legislation.gov.uk/ukpga/Eliz2/2-3/56/section/'
_IA = 'https://www.legislation.gov.uk/ukpga/1986/45/section/'
_IR = 'https://www.legislation.gov.uk/uksi/2016/1024/rule/10.4/2026-07-16/data.html'
_JR = 'https://www.justice.gov.uk/courts/procedure-rules/civil/rules/part54'

SOURCES = {
    'C12': [_CA + n for n in ('859A', '859B', '859E', '859F')],
    'C13': [_CA + n for n in ('1024', '1030')],
    'C14': [_LA + n for n in ('5', '2', '8')],
    'C15': [_LTA + n for n in ('29A', '29B', '25', '26')],
    'C16': [_JR, _IR, _IA + '123', _IA + '268'],
}


def _require(condition, message):
    if not condition:
        raise ClockError(message)


def _scope(facts, trigger, **fields):
    """Require affirmative scope and negative exceptions. Omitted is not false."""
    expected = {'trigger': trigger, **fields}
    _require(set(facts) == {'variant', *expected}, 'missing or additional specialist scope fields')
    for key, value in expected.items():
        _require(type(facts[key]) is type(value) and facts[key] == value,
                 'specialist review required for ' + key)


def _months(day, count):
    year, month = divmod(day.year * 12 + day.month - 1 + count, 12)
    try:
        return date(year, month + 1, day.day)
    except ValueError:
        raise ClockError('no matching calendar date; month-end or leap-day review required') from None


def _charge(day, facts):
    # Later rule changes still require source review. Do not apply the modern
    # ordinary period to historic charges or emergency filing extensions.
    _require(day >= date(2022, 1, 1), 'historic charge regime outside pilot')
    variants = {
        'ordinary_charge': ('charge_created', '859A(4)', '859A'),
        'series_deed': ('deed_executed', '859B(6)(a)', '859B'),
        'series_no_deed': ('first_debenture_executed', '859B(6)(b)', '859B'),
    }
    trigger, section, source = variants[facts['variant']]
    _scope(facts, trigger, standard_regime=True, extended=False)
    return day + timedelta(days=21), 'Companies Act 2006 s' + section + ' delivery', _CA + source


def _restoration(day, facts):
    _require(day >= date(2010, 1, 1), 'historical dissolution outside pilot')
    variant = facts['variant']
    if variant == 'court_restoration':
        _scope(facts, 'dissolution', standing_confirmed=True, personal_injury=False, refusal_route=False)
        return _months(day, 72), 'Companies Act 2006 s1030(4) court application', _CA + '1030'
    if variant == 'administrative_restoration':
        _scope(facts, 'dissolution', eligible_strike_off=True, former_director_or_member=True,
               administrative_conditions_met=True)
        return _months(day, 72), 'Companies Act 2006 s1024(4) registrar receipt', _CA + '1024'
    if variant == 'refusal_window':
        _scope(facts, 'refusal_notice_issued', eligible_strike_off=True, timely_admin_application=True,
               registrar_refusal=True, standing_confirmed=True, personal_injury=False)
        return (day + timedelta(days=28), 'Companies Act 2006 s1030(5) separate refusal window',
                _CA + '1030')
    raise ClockError('unsupported restoration route')


def _limitation(day, facts):
    # Never combine causes, restart a period or decide when time began.
    variants = {'simple_contract': ('5', 72), 'ordinary_tort': ('2', 72), 'specialty': ('8', 144)}
    section, months = variants[facts['variant']]
    _scope(facts, 'accrual', daytime_accrual=True, single_cause=True, modifiers=[])
    _require(day >= date(1981, 1, 1), 'historic accrual outside pilot')
    return _months(day, months), 'Limitation Act 1980 s' + section + ' risk anniversary', _LA + section


def _property(day, facts):
    _require(day >= date(2005, 1, 1), 'historic business tenancy outside pilot')
    territory = facts.get('territory')
    _require(territory in ('england', 'wales'), 'unresolved property territory')
    variant = facts['variant']
    section = 'Landlord and Tenant Act 1954 s29A(2)'
    if variant == 's25_application':
        _scope(facts, 'termination_date', territory=territory, protected_business_tenancy=True,
               valid_notice=True, extension=False)
        return day, section + '(a) statutory period end', _LTA + '29A'
    if variant == 's26_application':
        _scope(facts, 'proposed_start', territory=territory, protected_business_tenancy=True,
               valid_notice=True, extension=False)
        return day - timedelta(days=1), section + '(b) statutory period end', _LTA + '29A'
    raise ClockError('unsupported property procedure')


def _special(day, facts):
    _require(day >= date(2023, 1, 1), 'historic specialist procedure outside pilot')
    variant = facts['variant']
    if variant == 'jr_general':
        _scope(facts, 'grounds_first_arose', forum='administrative_court', special_period=False)
        return _months(day, 3), 'CPR 54.5(1) outer limit only; prompt action required', _JR
    if variant == 'jr_planning':
        _scope(facts, 'grounds_first_arose', forum='administrative_court',
               planning_acts_decision=True, shorter_period=False)
        return day + timedelta(days=42), 'CPR 54.5(5) planning judicial review', _JR
    if variant == 'bankruptcy_set_aside':
        _scope(facts, 'demand_served', forum='bankruptcy', debtor='individual',
               domestic_service=True, special_period=False)
        return day + timedelta(days=18), 'Insolvency Rules 2016 r10.4(2) set-aside application', _IR
    if variant == 'company_demand':
        _scope(facts, 'demand_served', forum='winding_up', debtor='company', registered_office=True,
               eligible_debt=True, dispute=False, response=False, moratorium=False)
        return day + timedelta(days=21), 'Insolvency Act 1986 s123(1)(a) waiting period only', _IA + '123'
    if variant == 'bankruptcy_demand':
        _scope(facts, 'demand_served', forum='bankruptcy', debtor='individual', domestic_service=True,
               eligible_debt=True, dispute=False, response=False, moratorium=False, set_aside_application=False)
        return day + timedelta(days=21), 'Insolvency Act 1986 s268(1)(a) waiting period only', _IA + '268'
    raise ClockError('unsupported specialist procedure')


_CALCULATORS = {'C12': _charge, 'C13': _restoration, 'C14': _limitation, 'C15': _property, 'C16': _special}


def calculate(category: str, day: date, facts: dict) -> tuple[date, str, str]:
    """Return one unadjusted candidate, pinpoint and source for a single route."""
    _require(type(day) is date and type(facts) is dict and type(category) is str
             and type(facts.get('variant')) is str, 'invalid specialist clock request')
    try:
        return _CALCULATORS[category](day, facts)
    except KeyError:
        raise ClockError('unsupported specialist category or variant') from None
    except OverflowError:
        raise ClockError('specialist date outside supported range') from None
