import copy
import unittest
from src.event_contract import migrate_event, validate_event_v2
from test_deadline_record import EVENT, MATTER

class EventContractTests(unittest.TestCase):
    def test_migration_retains_original_and_runtime_result(self):
        source = copy.deepcopy(EVENT)
        result = migrate_event(source)
        self.assertEqual(result['original'], source)
        self.assertEqual(result['event']['schema_version'], 2)
        self.assertEqual(validate_event_v2(result['event'], MATTER)['status'], 'provisional_human_review_required')
        result['event']['evidence'][0]['quote'] = 'different'
        self.assertEqual(source, EVENT)
        self.assertFalse(validate_event_v2(result['event'], MATTER)['valid'])

    def test_rejects_unsupported_versions_and_obligation_aliases(self):
        for change in ({'schema_version': 3}, {'schema_version': True}, {'event_type': []}, {'event':'hearing'}, {'source_ids':['A1']}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                migrate_event(dict(EVENT, **change))
        self.assertFalse(validate_event_v2(dict(EVENT, schema_version=3), MATTER)['valid'])
