import unittest

from src.source_watch import apply_review_decisions


class ReviewDecisionsTest(unittest.TestCase):
    def test_review_only_advances_exact_observation_and_is_idempotent(self):
        old, new, newer = 'a' * 64, 'b' * 64, 'c' * 64
        decision = {'source_id': 'CPR2', 'previous': old, 'observed': new,
                    'reviewer': 'Reviewer', 'observed_on': '2026-12-11', 'reviewed_on': '2026-12-12',
                    'evidence': 'review record', 'decision': 'accept_technical', 'affected_rules': ['CPR2']}
        before = {'CPR2': old, 'CPR6': old}
        result = apply_review_decisions(before, {'CPR2': new, 'CPR6': newer}, [decision], '2026-12-12')
        self.assertEqual(result, {'CPR2': new, 'CPR6': old})
        self.assertEqual(apply_review_decisions(result, {'CPR2': new, 'CPR6': newer}, [decision], '2026-12-12'), result)
        self.assertEqual(apply_review_decisions(before, {'CPR2': newer, 'CPR6': newer}, [decision], '2026-12-12'), before)
        with self.assertRaises(ValueError):
            apply_review_decisions(before, {'CPR2': new, 'CPR6': newer}, [{**decision, 'reviewer': ''}], '2026-12-12')

    def test_pending_future_and_invalid_baselines_fail_closed(self):
        from src.source_watch import validate_watch_inputs, fingerprint_content
        old, new = 'a'*64, 'b'*64
        decision = {'source_id':'CPR2','previous':old,'observed':new,'observed_on':'2026-12-11', 'reviewed_on':'2026-12-12','reviewer':'reviewer','evidence':'record','decision':'pending','affected_rules':['CPR2']}
        self.assertEqual(apply_review_decisions({'CPR2':old}, {'CPR2':new}, [decision], '2026-12-12')['CPR2'], old)
        for bad in (dict(decision, reviewed_on='2099-01-01'), dict(decision, reviewed_on='2026-12-10'), dict(decision, decision='unknown'), dict(decision, affected_rules=[])):
            with self.assertRaises(ValueError): validate_watch_inputs({'CPR2':old}, ['CPR2'], [bad], [], '2026-12-12')
        for baseline, ids, enrolments in (({}, ['CPR2'], []), ({'CPR2':old}, ['CPR2','CPR6'], []), ({'CPR2':'bad'}, ['CPR2'], []), ({'CPR2':old, 'OLD':old}, ['CPR2'], [])):
            with self.assertRaises(ValueError): validate_watch_inputs(baseline, ids, [], enrolments, '2026-12-12')
        validate_watch_inputs({'CPR2':old}, ['CPR2','CPR6'], [], ['CPR6'], '2026-12-12')
        with self.assertRaises(ValueError): fingerprint_content(b'')
