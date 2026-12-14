import copy
import json
import unittest
from pathlib import Path
from src.rule_register import assess, audit, load_register

ROOT = Path(__file__).resolve().parents[1]
SOURCES = json.loads((ROOT / 'sources.json').read_text())

class RuleRegisterTests(unittest.TestCase):
    def setUp(self):
        self.registry = load_register()
        self.row = self.registry['rules'][0]
        self.row.update(effective_from='2020-01-01', effective_to='2025-12-31',
                        commencement='verified for fixture', transitional_provisions='none in fixture')
        self.version = self.row['version_id']

    def check(self, date='2024-01-01', jurisdiction='england-and-wales', available=True):
        return assess(self.registry, SOURCES, self.version, date, jurisdiction, available=available)

    def test_register_has_source_linked_pinpoints(self):
        self.assertEqual(audit(load_register(), SOURCES), [])
        self.assertEqual(self.check()['status'], 'blocked')
        self.assertFalse(self.check()['source_verified'])
        self.assertFalse(self.check()['practitioner_approved'])

    def test_superseded_future_missing_and_jurisdiction(self):
        self.assertIn('version outside effective interval', self.check('2026-01-01')['blockers'])
        self.assertIn('version outside effective interval', self.check('2019-12-31')['blockers'])
        self.assertIn('authority unavailable at point of use', self.check(available=False)['blockers'])
        self.assertIn('jurisdiction mismatch or unknown', self.check(jurisdiction='scotland')['blockers'])

    def test_overlap_and_unknown_interval(self):
        other = copy.deepcopy(self.row); other['version_id'] = 'conflicting-version'
        self.registry['rules'].append(other)
        self.assertIn('overlapping rule versions', self.check()['blockers'])
        self.row['effective_from'] = None
        self.assertIn('effective interval unresolved', self.check()['blockers'])

    def test_unregistered_host_and_unknown_version(self):
        self.row['url'] = 'https://example.com/authority'
        self.assertTrue(any('unregistered host' in x for x in audit(self.registry, SOURCES)))
        self.row['url'] = SOURCES[[s['id'] for s in SOURCES].index(self.row['source_id'])]['url']
        self.assertIn('unknown rule version', assess(self.registry, SOURCES, 'missing', '2024-01-01', 'england-and-wales')['blockers'])

    def test_malformed_identifiers_are_validation_errors(self):
        for field in ('version_id', 'source_id'):
            for value in ([], {}, None):
                reg = copy.deepcopy(self.registry); reg['rules'][0][field] = value
                self.assertTrue(audit(reg, SOURCES))
                self.assertEqual(assess(reg, SOURCES, self.version, '2024-01-01', 'england-and-wales')['status'], 'blocked')
        for value in ([], {}, None):
            sources = copy.deepcopy(SOURCES); sources[0]['id'] = value
            self.assertTrue(audit(self.registry, sources))

    def test_registered_source_must_match_url(self):
        self.assertEqual(audit(self.registry, SOURCES), [])
        self.row['url'] = 'https://www.justice.gov.uk/courts/procedure-rules/civil/rules/part07'
        self.assertTrue(any('URL does not match' in e for e in audit(self.registry, SOURCES)))
        self.row['url'] = 'https://www.justice.gov.uk/courts/procedure-rules/civil/rules/part06?redirect=elsewhere'
        self.assertTrue(any('URL does not match' in e for e in audit(self.registry, SOURCES)))

    def test_availability_is_tristate(self):
        unverified = assess(self.registry, SOURCES, self.version, '2024-01-01', 'england-and-wales')
        self.assertIn('authority availability unverified at point of use', unverified['blockers'])
        self.assertNotIn('authority unavailable at point of use', unverified['blockers'])
        self.assertIn('authority unavailable at point of use', self.check(available=False)['blockers'])
        self.assertNotIn('authority availability unverified at point of use', self.check()['blockers'])
