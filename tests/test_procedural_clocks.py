"""Direct controls for the bounded E&W civil clock arithmetic (C01-C11).

C12-C16 specialist boundaries are covered by tests/test_specialist_clocks.py.
"""
from datetime import date
import unittest

from src.clock_math import ClockError
from src.procedural_clocks import RULES, calculate, iso, months, require, url


class ProceduralClockTests(unittest.TestCase):
    def test_registered_rules_cover_c05_to_c11(self):
        self.assertEqual(set(RULES), {'C05', 'C06', 'C07', 'C09', 'C10', 'C11'})

    def test_every_registered_variant_routes_to_its_rule(self):
        day = date(2026, 10, 1)
        for code, variants in RULES.items():
            for variant, (trigger, rule, amount, act) in variants.items():
                with self.subTest(code=code, variant=variant):
                    facts = {'variant': variant, 'trigger': trigger}
                    if code == 'C05':
                        facts['jurisdiction_contested'] = variant == 'jurisdiction_no_application'
                    if code == 'C06' and variant == 'ordinary_additional_claim':
                        facts.update(permission_required=False, contribution_or_counterclaim=False)
                    if code == 'C09' and variant == 'relevant_period':
                        facts.update(specified_days=21, trial='not_listed')
                    if code == 'C10' and variant == 'budget':
                        facts.update(represented=True, dq_budget=False)
                    if code == 'C11':
                        facts.update(special_route=False, court_directed_period=False)
                    trace = []
                    result, rule_text, source = calculate(code, day, facts, trace)
                    self.assertIsInstance(result, date)
                    self.assertEqual(rule_text, 'CPR ' + rule)
                    self.assertEqual(source, url(int(rule.split('.')[0])))
                    self.assertTrue(trace)
                    if act == 'concurrent':
                        self.assertEqual(result, day)

    def test_clear_day_and_business_day_paths(self):
        trace = []
        day = date(2027, 3, 25)
        c01 = {'variant': 'clear_days', 'trigger': 'event', 'days': 5,
               'direction': 'forward', 'exclude_event': False}
        self.assertEqual(calculate('C01', day, c01, trace)[0], date(2027, 4, 5))
        self.assertIn(['2027-03-26', 'holiday'], trace)
        self.assertIn(['2027-03-29', 'holiday'], trace)
        self.assertEqual(calculate('C01', day, dict(c01, days=6), [])[0], date(2027, 3, 31))
        self.assertEqual(calculate('C01', day, dict(c01, days=6, exclude_event=True), [])[0],
                         date(2027, 4, 1))
        self.assertEqual(calculate('C01', day, dict(c01, direction='backward', exclude_event=True), [])[0],
                         date(2027, 3, 17))
        with self.assertRaises(ClockError):
            calculate('C01', day, dict(c01, direction='backward'), [])
        for bad in (0, True, 2.0, '3', 3661):
            with self.assertRaises(ClockError):
                calculate('C01', day, dict(c01, days=bad), [])
        for year in (2025, 2029):
            with self.assertRaises(ClockError):
                calculate('C01', date(year, 12, 31), c01, [])

    def test_calendar_month_paths_and_boundaries(self):
        self.assertEqual(months(date(2026, 12, 15), 1), date(2027, 1, 15))
        self.assertEqual(months(date(2026, 12, 15), 3), date(2027, 3, 15))
        self.assertEqual(months(date(2026, 12, 31), 1), date(2027, 1, 31))
        self.assertEqual(months(date(2024, 2, 29), 4), date(2024, 6, 29))
        self.assertEqual(months(date(2024, 2, 29), 48), date(2028, 2, 29))
        with self.assertRaises(ClockError):
            months(date(2026, 12, 31), 4)
        with self.assertRaises(ClockError):
            months(date(2024, 2, 29), 12)
        day = date(2026, 10, 1)
        for variant, rule in (('domestic_step', 'CPR 7.5(1)'), ('service_out', 'CPR 7.5(2)')):
            with self.subTest(variant=variant):
                result, rule_text, source = calculate(
                    'C02', day, {'variant': variant, 'trigger': 'issue', 'extension': False}, [])
                self.assertEqual(rule_text, rule)
                self.assertEqual(source, url(7))
                self.assertIn(result, (date(2027, 2, 1), date(2027, 4, 1)))
        self.assertEqual(calculate('C10', day, {'variant': 'commence_assessment', 'trigger': 'judgment'}, [])[0],
                         date(2027, 1, 1))
        self.assertEqual(calculate('C02', date(2024, 2, 29),
                                   {'variant': 'domestic_step', 'trigger': 'issue', 'extension': False}, [])[0],
                         date(2024, 6, 29))
        with self.assertRaises(ClockError):
            calculate('C02', date(2026, 12, 31),
                      {'variant': 'domestic_step', 'trigger': 'issue', 'extension': False}, [])

    def test_service_deeming_and_deadline_in_the_past(self):
        post = {'variant': 'first_class_post', 'trigger': 'service_step',
                'document_class': 'other', 'territory': 'england-and-wales'}
        self.assertEqual(calculate('C04', date(2027, 3, 25), post, [])[0], date(2027, 3, 30))
        stamp = dict(post, variant='electronic_sent', timestamp='2027-03-25T16:30:00Z')
        self.assertEqual(calculate('C04', date(2027, 3, 25), stamp, [])[0], date(2027, 3, 30))
        claim = {'variant': 'deemed_claim', 'trigger': 'relevant_step',
                 'document_class': 'claim_form', 'territory': 'england-and-wales'}
        self.assertEqual(calculate('C03', date(2027, 3, 25), claim, [])[0], date(2027, 3, 31))

    def test_agreed_defence_and_extension_paths(self):
        day = date(2026, 10, 1)
        agreed = {'variant': 'agreed_defence', 'trigger': 'particulars_served', 'ack_filed': True,
                  'agreed_days': 14, 'agreement_ref': 'AGR-1', 'court_notified_in_writing': True}
        self.assertEqual(calculate('C06', day, agreed, [])[0], date(2026, 11, 12))
        self.assertEqual(calculate('C06', day, dict(agreed, ack_filed=False), [])[0], date(2026, 10, 29))
        for bad in ({'agreed_days': 0}, {'agreed_days': 29}, {'agreement_ref': ' '},
                    {'court_notified_in_writing': False}, {'trigger': 'claim_served'}):
            with self.assertRaises(ClockError):
                calculate('C06', day, dict(agreed, **bad), [])

    def test_fixed_time_and_withdrawal_special_variants(self):
        fixed = {'variant': 'fixed_time', 'trigger': 'order', 'timestamp': '2026-10-02T10:00:00Z',
                 'milestone': 'trial', 'clause_ref': 'C1'}
        result, rule, source = calculate('C08', date(2026, 10, 1), fixed, [])
        self.assertEqual(result, date(2026, 10, 2))
        self.assertIn('CPR 2.9', rule)
        self.assertEqual(source, url(2))
        with self.assertRaises(ClockError):
            calculate('C08', date(2026, 10, 1), dict(fixed, milestone='other'), [])
        with self.assertRaises(ClockError):
            calculate('C08', date(2026, 10, 4), fixed, [])
        withdrawal = {'variant': 'withdrawal_application', 'trigger': 'acceptance_notice',
                      'withdrawal_served': '2026-09-30', 'period_end': '2026-10-20',
                      'trial': 'not_listed'}
        self.assertEqual(calculate('C09', date(2026, 10, 1), withdrawal, [])[0], date(2026, 10, 8))
        self.assertEqual(calculate('C09', date(2026, 10, 1), dict(withdrawal, trial='2026-11-10'), [])[0],
                         date(2026, 10, 8))
        with self.assertRaises(ClockError):
            calculate('C09', date(2026, 10, 1), dict(withdrawal, withdrawal_served='2026-10-02'), [])

    def test_notice_window_crosses_spring_bank_holiday(self):
        result, rule, source = calculate(
            'C07', date(2026, 5, 6), {'variant': 'notice', 'trigger': 'hearing'}, [])
        self.assertEqual(result, date(2026, 4, 29))
        self.assertEqual(rule, 'CPR 23.7(1)')
        self.assertEqual(source, url(23))

    def test_missing_or_extra_facts_raise(self):
        day = date(2026, 10, 1)
        base = {'variant': 'acknowledgment', 'trigger': 'claim_served', 'jurisdiction_contested': False}
        for facts in ({'variant': 'acknowledgment', 'trigger': 'claim_served'},
                      dict(base, extra=True), dict(base, trigger='wrong'),
                      dict(base, jurisdiction_contested=True)):
            with self.subTest(facts=facts), self.assertRaises(ClockError):
                calculate('C05', day, facts, [])
        with self.assertRaises(ClockError):
            require(False, 'custom message')
        with self.assertRaises(ValueError):
            iso('2027-02-29')
        with self.assertRaises(ValueError):
            iso('2026-10-01T00:00:00')
        self.assertEqual(url(47), 'https://www.justice.gov.uk/courts/procedure-rules/civil/rules/'
                                 'part-47-procedure-for-detailed-assessment')


if __name__ == '__main__':
    unittest.main()
