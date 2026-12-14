"""Fictional dates and sources exercise register propagation, not legal effect."""
import copy
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from src import case_contract, deadline_record, evidence_handoffs, matter
from src.rule_register import load_register
from test_evidence_handoffs import handoffs, SCOPES

ROOT = Path(__file__).resolve().parents[1]


def read(name):
    return json.loads((ROOT / 'examples' / name).read_text())


class AuthorityIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.register = load_register()
        self.row = self.register['rules'][0]
        self.row.update(effective_from='2020-01-01', effective_to='2025-12-31',
                        commencement='fictional', transitional_provisions='fictional')
        self.auth = {'id': 'A1', 'status': 'verified', 'checked_on': '2026-12-12',
                     'url': self.row['url'], 'pinpoint': self.row['pinpoint'],
                     'rule_version_id': self.row['version_id']}
        self.matter = read('matter-synthetic.json')
        self.matter['authorities'] = [self.auth]
        self.patch = patch('src.rule_register.load_register', return_value=self.register)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def test_legal_finding_uses_explicit_event_date_not_as_of(self):
        finding = self.matter['findings'][0]
        finding.update(kind='legal', authority_ids=['A1'], event_date='2024-01-01')
        result = matter.validate(self.matter)
        self.assertTrue(result['valid'])
        self.assertNotIn('version outside effective interval', ' '.join(result['blockers']))
        self.assertIn('applicability and practitioner approval required', ' '.join(result['blockers']))
        finding['event_date'] = '2026-01-01'
        self.assertIn('version outside effective interval', ' '.join(matter.validate(self.matter)['blockers']))
        del finding['event_date']
        self.assertIn('event date unavailable', ' '.join(matter.validate(self.matter)['blockers']))
        finding['event_date'] = '2024-02-30'
        self.assertFalse(matter.validate(self.matter)['valid'])

    def test_deadline_and_case_propagate_version_checks(self):
        event = read('event-synthetic.json')
        event['authority_ids'] = ['A1']
        result = deadline_record.validate(event, self.matter)
        self.assertIn('version outside effective interval', ' '.join(result['blockers']))
        self.assertIn('authority availability unverified', ' '.join(result['blockers']))
        self.auth['rule_version_id'] = 'missing'
        self.assertIn('unknown rule version', ' '.join(deadline_record.validate(event, self.matter)['blockers']))
        case = read('case-v2-synthetic.json')
        case['graph']['matter']['authorities'] = [self.auth]
        case['graph']['matter']['findings'][0].update(kind='legal', authority_ids=['A1'], event_date='2024-01-01')
        self.assertIn('unknown rule version', ' '.join(case_contract.validate(case)['blockers']))

    def test_handoff_only_authority_is_assessed_and_date_not_guessed(self):
        result = evidence_handoffs.validate(self.matter, handoffs(), SCOPES)
        self.assertTrue(result['valid'])
        self.assertIn('research.authority: event date unavailable', result['blockers'])
        self.assertIn('research.authority: applicability and practitioner approval required', result['blockers'])
        self.auth['rule_version_id'] = 'unknown'
        self.assertIn('research.authority: unknown rule version', evidence_handoffs.validate(self.matter, handoffs(), SCOPES)['blockers'])

    def test_deadline_uses_validated_london_date_at_timezone_boundary(self):
        event = read('event-synthetic.json')
        event.update(authority_ids=['A1'], timestamp='2026-01-01T00:30:00+09:00', time_zone='Asia/Tokyo')
        result = deadline_record.validate(event, self.matter)
        self.assertTrue(result['valid'])
        self.assertTrue(result['uk_local_time']['timestamp'].startswith('2025-12-31'))
        self.assertNotIn('version outside effective interval', ' '.join(result['blockers']))
        event.update(timestamp='2026-01-01T09:00:00+09:00')
        self.assertIn('version outside effective interval', ' '.join(deadline_record.validate(event, self.matter)['blockers']))
        event.update(time_zone='Europe/London')
        result = deadline_record.validate(event, self.matter)
        self.assertFalse(result['valid'])
        self.assertIn('event date unavailable', ' '.join(result['blockers']))

    def test_authority_version_must_match_url_and_pinpoint(self):
        finding = self.matter['findings'][0]
        finding.update(kind='legal', authority_ids=['A1'], event_date='2024-01-01')
        self.assertNotIn('authority URL or pinpoint does not match', ' '.join(matter.validate(self.matter)['blockers']))
        for field, value in [('url', 'https://www.justice.gov.uk/other'), ('pinpoint', 'wrong')]:
            bad = copy.deepcopy(self.matter); bad['authorities'][0][field] = value
            self.assertIn('authority URL or pinpoint does not match', ' '.join(matter.validate(bad)['blockers']))
