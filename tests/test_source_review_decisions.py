import unittest

from src.source_watch import apply_review_decisions


class ReviewDecisionsTest(unittest.TestCase):
    def test_review_only_advances_exact_observation_and_is_idempotent(self):
        old, new, newer = 'a' * 64, 'b' * 64, 'c' * 64
        decision = {'source_id': 'CPR2', 'previous': old, 'observed': new,
                    'reviewer': 'Reviewer', 'reviewed_on': '2026-12-12',
                    'evidence': 'review record', 'decision': 'reviewed'}
        before = {'CPR2': old, 'CPR6': old}
        result = apply_review_decisions(before, {'CPR2': new, 'CPR6': newer}, [decision])
        self.assertEqual(result, {'CPR2': new, 'CPR6': old})
        self.assertEqual(apply_review_decisions(result, {'CPR2': new, 'CPR6': newer}, [decision]), result)
        self.assertEqual(apply_review_decisions(before, {'CPR2': newer, 'CPR6': newer}, [decision]), before)
        with self.assertRaises(ValueError):
            apply_review_decisions(before, {'CPR2': new}, [{**decision, 'reviewer': ''}])
