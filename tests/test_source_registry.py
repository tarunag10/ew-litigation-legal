import copy
import json
import unittest
from pathlib import Path
from src.source_registry import audit

SOURCES = json.loads((Path(__file__).resolve().parents[1] / 'sources.json').read_text())

class RegistryTests(unittest.TestCase):
    def test_registry_does_not_claim_current_law(self):
        result = audit(SOURCES, '2026-12-12')
        self.assertTrue(result['valid'])
        self.assertFalse(result['law_verified'])
        self.assertTrue(all(row['point_of_use_status'] in {'historical_reference_only','independent_verification_required'} for row in result['sources']))
    def test_bad_url_date_and_duplicate_fail(self):
        records = [copy.deepcopy(SOURCES[0]), copy.deepcopy(SOURCES[0])]
        records[0]['url'] = 'https://user:secret@example.com/path'
        records[0]['checked_on'] = '2099-01-01'
        self.assertFalse(audit(records, '2026-12-12')['valid'])
        self.assertFalse(audit([], 'nonsense')['valid'])
        source = copy.deepcopy(SOURCES[0])
        source['point_of_use_status'] = 'verified'
        self.assertFalse(audit([source], '2026-12-12')['valid'])

if __name__ == '__main__': unittest.main()
