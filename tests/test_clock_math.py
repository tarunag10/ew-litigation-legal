"""Abstract arithmetic, harness corruption and mutation controls."""
from datetime import date, datetime
import unittest

from formal.check_fixtures import check_python, oracle, parse_output, vectors
from src.clock_math import business_after, clear_days, MAX_SCAN_DAYS


class ClockMathTests(unittest.TestCase):
    def test_direction_and_excluded_endpoint(self):
        anchor = date(2024, 3, 1)
        weekdays = lambda d: d.weekday() < 5
        self.assertEqual(clear_days(anchor, 1, weekdays, backwards=True), date(2024, 2, 29))
        self.assertEqual(clear_days(anchor, 1, weekdays, backwards=True, exclude_end=True), date(2024, 2, 28))
        self.assertEqual(clear_days(anchor, 1, weekdays), date(2024, 3, 4))
        self.assertEqual(clear_days(date(2024, 2, 29), 1, weekdays, exclude_end=True), date(2024, 3, 2))

    def test_reject_unknown_days_invalid_counts_and_overflow(self):
        anchor = date(2024, 2, 28)
        for count in (0, -1, True, 1.0, MAX_SCAN_DAYS + 1):
            with self.assertRaises(ValueError):
                business_after(anchor, count, lambda _: True)
        for value in (None, 'no', 0, 1, False):
            with self.assertRaises(ValueError):
                business_after(anchor, 1, lambda _: value)
        for day in (date.max, datetime(2024, 2, 28)):
            with self.assertRaises(ValueError):
                business_after(day, 1, lambda _: True)
        with self.assertRaises(ValueError):
            clear_days(date.min, 1, lambda _: True, backwards=True)
        with self.assertRaises(ValueError):
            clear_days(anchor, 1, lambda _: True, exclude_end=1)

    def test_exhaustive_python(self):
        self.assertEqual(len(list(vectors())), 2047)
        check_python()

    def test_tagged_result_integrity(self):
        expected = {'v': None, 'v11': 2}
        correct = 'CLOCK:v11:2\nCLOCK:v:none\n'
        parse_output(correct, expected)
        for bad in (correct + correct, correct + 'CLOCK:v1:none', 'CLOCK:v:none',
                    correct + 'CLOCK:invalid', correct.replace(':2', ':1')):
            with self.assertRaises(ValueError):
                parse_output(bad, expected)

    def test_four_mutants_are_killed(self):
        for mutation, bits, erroneous in [
            ('included anchor', (True, True), 1),
            ('first qualifying day', (False, True, True), 2),
            ('ignored closure', (True, False, True), 2),
            ('coverage extended', (True,), 2)
        ]:
            tag = 'v' + ''.join(str(int(b)) for b in bits)
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                parse_output(f'CLOCK:{tag}:{erroneous}', {tag: oracle(bits)})
