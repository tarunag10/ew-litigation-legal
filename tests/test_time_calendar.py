"""Boundary regressions; calendar facts and legal applicability remain reviewable."""
import copy
import unittest
from datetime import date
from test_deadline_record import EVENT, MATTER
from src.deadline_record import validate
from src.calendar_evidence import VERSION, CHECKED_ON
from src.service import provisional_service_date


class TimeZoneTests(unittest.TestCase):
    def test_real_instants_and_dst_boundaries(self):
        cases = {
            '2026-01-15T10:00:00+09:00': False,
            '2026-01-15T10:00:00+00:00': True,
            '2026-07-15T10:00:00+01:00': True,
            '2026-07-15T10:00:00+00:00': False,
            '2026-03-29T01:30:00+00:00': False,
            '2026-03-29T01:30:00+01:00': False,
            '2026-03-29T02:00:00+01:00': True,
            '2026-10-25T01:30:00+01:00': True,
            '2026-10-25T01:30:00+00:00': True,
            '2026-10-25T01:30:00+02:00': False,
            '2026-01-15T10:00:00-00:00': False,
        }
        for value, expected in cases.items():
            with self.subTest(value=value):
                self.assertEqual(validate(dict(EVENT, timestamp=value), MATTER)['valid'], expected)

    def test_uk_display_uses_gmt_and_bst(self):
        for stamp, designation in (('2026-01-15T10:00:00+00:00', 'GMT'),
                                   ('2026-07-15T10:00:00+01:00', 'BST'),
                                   ('2026-10-25T01:30:00+00:00', 'GMT'),
                                   ('2026-10-25T01:30:00+01:00', 'BST')):
            with self.subTest(stamp=stamp):
                result = validate(dict(EVENT, timestamp=stamp), MATTER)
                self.assertEqual(result['uk_local_time']['designation'], designation)
        self.assertIsNone(validate(dict(EVENT, timestamp='2026-01-15T10:00:00+09:00'), MATTER)['uk_local_time'])

    def test_missing_and_unknown_zone_block(self):
        for zone in ('', 'No/Such_Zone', '../London'):
            with self.subTest(zone=zone):
                self.assertEqual(validate(dict(EVENT, time_zone=zone), MATTER)['status'], 'blocked')

    def test_date_only_evidence_keeps_time_unknown(self):
        record = copy.deepcopy(EVENT)
        del record['timestamp']
        record['assumptions'].append('Only the calendar date is known')
        self.assertEqual(validate(record, MATTER)['status'], 'blocked')

    def test_conflicting_order_dates_block(self):
        record = copy.deepcopy(EVENT)
        record['conflicts'] = ['order A says 15 January; order B says 22 January']
        self.assertEqual(validate(record, MATTER)['status'], 'blocked')


class CalendarEvidenceTests(unittest.TestCase):
    def calculate(self, day, **kwargs):
        return provisional_service_date(date.fromisoformat(day), calendar_version=VERSION, checked_on=CHECKED_ON, **kwargs)

    def test_substitute_holidays(self):
        self.assertEqual(self.calculate('2027-12-24')['provisional_date'], '2027-12-30')
        self.assertEqual(self.calculate('2027-03-25')['provisional_date'], '2027-03-31')

    def test_incomplete_or_unverified_coverage_blocks(self):
        for day in ('2026-12-24', '2027-12-31', '2028-01-01'):
            with self.subTest(day=day), self.assertRaises(ValueError):
                self.calculate(day)
        with self.assertRaises(ValueError):
            provisional_service_date(date(2027, 1, 4), calendar_version='caller-empty', checked_on=CHECKED_ON)
        with self.assertRaises(ValueError):
            provisional_service_date(date(2027, 1, 4), calendar_version=VERSION, checked_on=date(2026, 12, 14))

    def test_conflicts_and_exceptional_closure_block(self):
        for kwargs in ({'conflicts': ['two court orders differ']}, {'exceptional_closures': ['court closed']}):
            with self.assertRaises(ValueError):
                self.calculate('2027-01-04', **kwargs)
