"""Independent fictional clock controls. The examples establish no deadline."""
from datetime import date, datetime
import unittest

from src.specialist_clocks import SOURCES, calculate

ANCHOR = date(2026, 10, 1)
CHARGE = dict(standard_regime=True, extended=False)
LIMIT = dict(trigger='accrual', daytime_accrual=True, single_cause=True, modifiers=[])
LEASE = dict(territory='england', protected_business_tenancy=True, valid_notice=True, extension=False)
DEBT = dict(trigger='demand_served', eligible_debt=True, dispute=False, response=False, moratorium=False)
PROFILES = [
    ('C12', dict(CHARGE, variant='ordinary_charge', trigger='charge_created'), '2026-10-22', '859A(4)'),
    ('C12', dict(CHARGE, variant='series_deed', trigger='deed_executed'), '2026-10-22', '859B(6)(a)'),
    ('C12', dict(CHARGE, variant='series_no_deed', trigger='first_debenture_executed'), '2026-10-22', '859B(6)(b)'),
    ('C13', dict(variant='administrative_restoration', trigger='dissolution', former_director_or_member=True,
                 eligible_strike_off=True, administrative_conditions_met=True), '2032-10-01', '1024(4)'),
    ('C13', dict(variant='court_restoration', trigger='dissolution', standing_confirmed=True,
                 personal_injury=False, refusal_route=False), '2032-10-01', '1030(4)'),
    ('C13', dict(variant='refusal_window', trigger='refusal_notice_issued', eligible_strike_off=True,
                 timely_admin_application=True, registrar_refusal=True, standing_confirmed=True,
                 personal_injury=False), '2026-10-29', '1030(5)'),
    ('C14', dict(LIMIT, variant='simple_contract'), '2032-10-01', 's5 '),
    ('C14', dict(LIMIT, variant='ordinary_tort'), '2032-10-01', 's2 '),
    ('C14', dict(LIMIT, variant='specialty'), '2038-10-01', 's8 '),
    ('C15', dict(LEASE, variant='s25_application', trigger='termination_date'), '2026-10-01', '29A(2)(a)'),
    ('C15', dict(LEASE, variant='s26_application', trigger='proposed_start'), '2026-09-30', '29A(2)(b)'),
    ('C16', dict(variant='jr_general', trigger='grounds_first_arose', forum='administrative_court',
                 special_period=False), '2027-01-01', 'prompt action'),
    ('C16', dict(variant='jr_planning', trigger='grounds_first_arose', forum='administrative_court',
                 planning_acts_decision=True, shorter_period=False), '2026-11-12', '54.5(5)'),
    ('C16', dict(variant='bankruptcy_set_aside', trigger='demand_served', forum='bankruptcy',
                 debtor='individual', domestic_service=True, special_period=False), '2026-10-19', '10.4(2)'),
    ('C16', dict(DEBT, variant='company_demand', forum='winding_up', debtor='company',
                 registered_office=True), '2026-10-22', '123(1)(a)'),
    ('C16', dict(DEBT, variant='bankruptcy_demand', forum='bankruptcy', debtor='individual',
                 domestic_service=True, set_aside_application=False), '2026-10-22', '268(1)(a)'),
]


class SpecialistClocks(unittest.TestCase):
    def test_supported_profiles(self):
        for category, facts, expected, pinpoint in PROFILES:
            with self.subTest(profile=facts['variant']):
                day, rule, url = calculate(category, ANCHOR, facts)
                self.assertEqual(day.isoformat(), expected)
                self.assertIn(pinpoint, rule)
                self.assertIn(url, SOURCES[category])

    def test_no_inferred_or_extra_facts(self):
        for category, facts, _, _ in PROFILES:
            for key in facts:
                bad = facts.copy()
                del bad[key]
                for change in (bad, dict(facts, **{key: None}), dict(facts, reviewed=True)):
                    with self.subTest(variant=facts['variant'], key=key), self.assertRaises(ValueError):
                        calculate(category, ANCHOR, change)

    def test_opposite_or_numeric_flags_never_count(self):
        for category, facts, _, _ in PROFILES:
            for key, flag in facts.items():
                if type(flag) is bool:
                    for bad in (not flag, int(flag)):
                        with self.subTest(profile=facts['variant'], key=key, bad=bad), self.assertRaises(ValueError):
                            calculate(category, ANCHOR, dict(facts, **{key: bad}))

    def test_charge_and_restoration_trigger_confusion(self):
        for index, wrong in [(0, 'charge_signed'), (1, 'first_debenture_executed'),
                             (2, 'deed_executed'), (3, 'struck_off'), (4, 'order_sealed'), (5, 'refusal_received')]:
            code, facts, _, _ = PROFILES[index]
            with self.subTest(index=index), self.assertRaises(ValueError):
                calculate(code, ANCHOR, dict(facts, trigger=wrong))
        with self.assertRaises(ValueError):
            calculate('C12', date(2020, 12, 1), PROFILES[0][1])

    def test_anniversary_and_multiple_limitation_factors(self):
        for name in ('disability', 'standstill', 'latent_damage', 'personal_injury', 'part_payment'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                calculate('C14', ANCHOR, dict(LIMIT, variant='ordinary_tort', modifiers=[name]))
        for i in (3, 4, 6, 7):
            with self.assertRaises(ValueError):
                calculate(PROFILES[i][0], date(2024, 2, 29), PROFILES[i][1])

    def test_property_boundary(self):
        start = date(2024, 3, 1)
        self.assertEqual(calculate('C15', start, dict(PROFILES[10][1], territory='wales'))[0], date(2024, 2, 29))
        for field in ({'territory': 'unknown'}, {'territory': 'scotland'}, {'trigger': 'notice_given'}):
            with self.assertRaises(ValueError):
                calculate('C15', start, dict(PROFILES[9][1], **field))

    def test_specialist_scope_and_calendar(self):
        for i, fields in [(11, {'forum': 'tribunal'}), (12, {'trigger': 'letter_received'}),
                          (13, {'debtor': 'company'}), (14, {'forum': 'bankruptcy'})]:
            with self.subTest(i=i), self.assertRaises(ValueError):
                calculate('C16', ANCHOR, dict(PROFILES[i][1], **fields))
        with self.assertRaises(ValueError):
            calculate('C16', date(2026, 11, 30), PROFILES[11][1])

    def test_invalid_types_and_bounds(self):
        for code, day, facts in [('C12', datetime(2026, 10, 1), PROFILES[0][1]),
                                 ('C16', date.max, PROFILES[12][1]), ([], ANCHOR, {}),
                                 ('C13', ANCHOR, []), ('C14', ANCHOR, {'variant': []}),
                                 ('C11', ANCHOR, PROFILES[0][1]), ('C12', ANCHOR, PROFILES[5][1])]:
            with self.assertRaises(ValueError):
                calculate(code, day, facts)
