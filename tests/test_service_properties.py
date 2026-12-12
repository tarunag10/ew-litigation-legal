"""Finite model checks only; no conclusion about applicable procedural law."""
import unittest
from datetime import date, timedelta
from src.service import claim_form_deemed_service


def reference(step, holidays, end):
    days = (step + timedelta(days=n) for n in range(1, (end - step).days + 1))
    candidates = [day for day in days if day.weekday() < 5 and day not in holidays]
    if len(candidates) < 2:
        raise ValueError('insufficient coverage')
    return candidates[1]


class ServicePropertyTests(unittest.TestCase):
    def test_against_independent_finite_enumeration(self):
        start = date(2026, 12, 1)
        for n in range(35):
            step = start + timedelta(days=n)
            end = step + timedelta(days=14)
            for offsets in ((), (1,), (1, 2), (2, 5, 6)):
                holidays = {step + timedelta(days=i) for i in offsets}
                with self.subTest(step=step, offsets=offsets):
                    expected = reference(step, holidays, end)
                    self.assertEqual(claim_form_deemed_service(step, holidays, step, end), expected)
                    self.assertEqual(claim_form_deemed_service(step, holidays, step, end + timedelta(days=7)), expected)
    def test_mutant_that_includes_start_is_detected(self):
        step = date(2026, 12, 14)
        end = step + timedelta(days=7)
        mutant = [step + timedelta(days=n) for n in range(8) if (step + timedelta(days=n)).weekday() < 5][1]
        self.assertNotEqual(mutant, reference(step, set(), end))
    def test_insufficient_coverage_fails(self):
        step = date(2026, 12, 24)
        holidays = {date(2026, 12, 25), date(2026, 12, 28)}
        with self.assertRaises(ValueError): reference(step, holidays, date(2026, 12, 29))
        with self.assertRaises(ValueError): claim_form_deemed_service(step, holidays, step, date(2026, 12, 29))

if __name__ == '__main__': unittest.main()
