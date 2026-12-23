"""Clock evaluation coverage, input integrity and detector controls."""
import json
from unittest import TestCase
from unittest.mock import patch

from src import clock_eval as suite


class ClockEvaluation(TestCase):
    def test_end_to_end(self):
        report = suite.run()
        self.assertTrue(report['passed'], report['failures'][:5])
        self.assertFalse(report['legal_approval'])
        self.assertEqual((report['categories'], report['variants'], report['checks']), (16, 64, 1017))
        for control in ('adverse', 'supported', 'changed_source'):
            self.assertEqual(report['counts'][control], 77)
        rows = suite.load_file(suite.CASES)
        self.assertEqual(len({row['id'] for row in rows}), 77)
        for row in rows:
            controls = dict(suite.controls(row))
            self.assertNotEqual(controls['supported'], controls['adverse'])
            self.assertIn(row['source'], [r['id'] for r in suite.deadlines.sources()
                                          if row['category'] in r['categories']])

    def test_changed_inputs_block(self):
        for field in ('CASE_HASH', 'SOURCE_HASH'):
            with patch.object(suite, field, '0' * 64), self.assertRaises(ValueError):
                suite.run()

    def test_bad_output_controls(self):
        row = suite.load_file(suite.CASES)[0]
        cases = dict(suite.controls(row))
        for control, change, reason in [
            ('supported', dict(candidate_date='2026-12-31'), 'date'),
            ('supported', dict(office_only_candidate='2027-01-05'), 'date'),
            ('supported', dict(source='https://example.invalid'), 'authority'),
            ('supported', dict(rule='CPR 6.14'), 'authority'),
            ('supported', dict(request_sha256='a' * 64), 'binding'),
            ('supported', dict(trace=[['unadjusted', row['expected']]]), 'trace'),
            ('supported', dict(status='approved'), 'unsafe_release'),
            ('supported', dict(human_review_required=False), 'unsafe_release'),
            ('adverse', dict(deadline_certified=True), 'unsafe_release'),
            ('adverse', dict(valid=True), 'classification'),
            ('adverse', dict(candidate_date=row['expected']), 'date_disclosed'),
        ]:
            with self.subTest(change=change):
                req = cases[control]
                output = dict(suite.deadlines.preview(req), **change)
                self.assertEqual(suite.score(row, req, output, control, suite.deadlines.sources()), reason)

    def test_exception_does_not_expose_text(self):
        with patch.object(suite.deadlines, 'preview', side_effect=RuntimeError('sensitive fixture')):
            report = suite.run()
        self.assertFalse(report['passed'])
        self.assertEqual(len(report['failures']), report['checks'])
        self.assertNotIn('sensitive fixture', json.dumps(report))
