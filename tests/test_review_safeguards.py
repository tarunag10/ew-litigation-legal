"""Fictional cross-module tests for review flags, time and evidence."""
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from src.case_contract import validate
from src.case_report import report
from src.deadline_record import validate as validate_event
from src.event_contract import migrate_event
from src.json_input import load_file
from src.matter import validate as validate_matter
from src.service import claim_form_deemed_service, evidence_gated_service_date
from src.workflow import validate_case_workflow
from src.team import validate_handoffs

ROOT = Path(__file__).resolve().parents[1]
STAGES = ROOT / 'examples/intake-stages-synthetic.json'


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.case = load_file(ROOT / 'examples/case-v2-synthetic.json')
        self.matter = self.case['graph']['matter']
        self.event = load_file(ROOT / 'examples/event-synthetic.json')
        self.context = self.case['instructions']
        self.context.update({k: 'fictional' for k in self.context})
        self.context.update(urgent_dates=[], alternative_routes=[], as_of_instant='2026-12-12T10:00:00Z')

    def test_dates_survive_report_workflow_and_handoffs(self):
        self.assertEqual(validate(self.case)['blockers'], [])
        self.context['urgent_dates'] = ['2026-12-11', '2026-12-12', '2026-12-13']
        for result in (report(self.case)['result'], validate_case_workflow(self.case, load_file(STAGES), 'intake'),
                       validate_handoffs(self.case, [])):
            self.assertEqual(result['status'], 'blocked')
            for when, day in zip(('past', 'today', 'upcoming'), self.context['urgent_dates']):
                self.assertIn(f'urgent date requires review ({when}): {day}', result['blockers'])

    def test_london_midnight_and_snapshot_mismatch(self):
        self.context.update(as_of_instant='2026-06-30T23:01:00.1Z', urgent_dates=['2026-07-01'])
        result = validate(self.case)
        self.assertTrue(result['valid'])
        self.assertIn('matter as_of differs from London review date', result['blockers'])
        self.assertIn('urgent date requires review (today): 2026-07-01', result['blockers'])
        self.context['as_of_instant'] = None
        self.assertIn('urgent date requires review (timing unknown): 2026-07-01', validate(self.case)['blockers'])

    def test_invalid_offsets_precision_and_date_bounds(self):
        for stamp in ('2027-01-15T10:00:00+00:60', '2027-01-15T10:00:00.1234567Z',
                      '0001-01-01T00:00:00+01:00', '9999-12-31T23:59:59-01:00'):
            with self.subTest(stamp=stamp):
                self.context['as_of_instant'] = stamp
                self.assertFalse(validate(self.case)['valid'])
                self.assertFalse(validate_event(dict(self.event, timestamp=stamp), self.matter)['valid'])
        with self.assertRaises(ValueError):
            claim_form_deemed_service(date.max, set(), date.max, date.max)

    def test_service_cross_midnight_stops_even_if_other_gates_pass(self):
        event = dict(self.event, event_type='service_step', timestamp='2027-01-15T23:30:00-05:00')
        graph = dict(matter=self.matter, events=[dict(id='E', kind='service_step', date='2027-01-15',
                                                     evidence=event['evidence'])])
        passed = dict(valid=True, status='provisional_human_review_required',
                      uk_local_time={'timestamp': '2027-01-16T04:30:00+00:00'})
        with patch('src.deadline_record.validate', return_value=passed), patch('src.case_graph.validate', return_value=passed):
            with self.assertRaisesRegex(ValueError, 'London'):
                evidence_gated_service_date(event, self.matter, graph=graph, event_id='E',
                                            calendar_version=None, checked_on=None)

    def test_ambiguous_event_migration(self):
        with self.assertRaises(ValueError):
            migrate_event(dict(self.event, schema_version=None))
        for fields in ({'start': True}, {'end': 100}, {'document_version': 2}, {'end': None}):
            ref = dict(self.event['evidence'][0], **fields)
            with self.assertRaises(ValueError):
                migrate_event(dict(self.event, evidence=[ref]))
        self.assertEqual(migrate_event(self.event)['event']['schema_version'], 2)

    def test_authority_urls(self):
        for url in ('https://', 'https://user@example.org', 'https://example.org:bad', 'https://a b'):
            self.matter['authorities'] = [dict(id='A', status='verified', url=url, pinpoint='1',
                                               checked_on=self.matter['as_of'])]
            self.assertFalse(validate_matter(self.matter)['valid'], url)

    def test_finding_date_requires_support(self):
        self.matter['findings'][0]['event_date'] = '2034-01-15'
        self.assertIn('full event date not evidenced', str(validate_matter(self.matter)['blockers']))

    def test_repeated_stage_document(self):
        records = load_file(STAGES)
        records[0]['evidence_ids'].append('D01')
        self.assertFalse(validate_case_workflow(self.case, records, 'intake')['valid'])

    def test_stage_cli(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'case.json'
            def check(value, args, expected):
                path.write_text(json.dumps(value))
                proc = subprocess.run([sys.executable, '-m', 'src.task_check', 'case-v2', str(path), *args],
                                      cwd=ROOT, capture_output=True, text=True)
                self.assertEqual(proc.returncode, expected, proc.stdout + proc.stderr)
                self.assertIsNone(json.loads(proc.stdout)['decision'])
            args = ['--stages', str(STAGES), '--task', 'intake']
            check(self.case, args, 0)
            check(self.case, args[:-1] + ['service'], 2)
            check(self.case, args[:2], 1)
            check(self.case['graph'], args, 1)
            self.context['scope'] = chr(0xd800)
            check(self.case, [], 1)
            self.context['scope'] = 'fictional'
            self.context['urgent_dates'] = ['2026-12-12']
            check(self.case, args, 2)
