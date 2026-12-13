import copy
import json
import unittest
from pathlib import Path
from src.deadline_record import validate

MATTER = json.loads((Path(__file__).resolve().parents[1] / 'examples/matter-synthetic.json').read_text())
MATTER['authorities'] = [{'id':'A1','status':'verified','checked_on':'2026-12-12','url':'https://example.org','pinpoint':'1'}]
EVENT = {'event_type':'hearing','status':'reviewed','timestamp':'2027-01-15T10:00:00+00:00','time_zone':'Europe/London',
         'assumptions':['fictional example'], 'method':'order', 'reviewer':'reviewer', 'authority_ids':['A1'],
         'evidence':[{'document_id':'D01','locator':'paragraph 1','quote':'hearing listed for 15 January 2027 at 10:00','document_version':'1','start':17,'end':60}], 'conflicts':[]}

class DeadlineRecordTests(unittest.TestCase):
    def test_synthetic_order_supports_recorded_date_and_time(self):
        example = json.loads((Path(__file__).resolve().parents[1] / 'examples/event-synthetic.json').read_text())
        quote = example['evidence'][0]['quote']
        self.assertIn('15 January 2027 at 10:00', quote)
        self.assertIn(quote, MATTER['documents'][0]['text'])
        self.assertTrue(example['timestamp'].startswith('2027-01-15T10:00:00'))

    def test_unknown_event_and_evidence_fields_are_invalid(self):
        self.assertFalse(validate(dict(EVENT, unexpected='x'), MATTER)['valid'])
        record = copy.deepcopy(EVENT)
        record['evidence'][0]['unexpected'] = 'x'
        self.assertFalse(validate(record, MATTER)['valid'])

    def test_provisional_example_remains_blocked(self):
        example = json.loads((Path(__file__).resolve().parents[1] / 'examples/event-synthetic.json').read_text())
        result = validate(example, MATTER)
        self.assertTrue(result['valid'])
        self.assertEqual(result['status'], 'blocked')
        self.assertFalse(result['deadline_calculated'])

    def test_supported_record_never_calculates_a_deadline(self):
        result = validate(EVENT, MATTER)
        self.assertEqual(result['status'], 'provisional_human_review_required')
        self.assertFalse(result['deadline_calculated'])
    def test_conflict_missing_offset_and_unknown_anchor_block(self):
        record = copy.deepcopy(EVENT)
        record['conflicts'] = ['another account']
        record['timestamp'] = '2027-01-15T10:00:00'
        self.assertEqual(validate(record, MATTER)['status'], 'blocked')
        record['evidence'][0]['quote'] = 'invented'
        self.assertFalse(validate(record, MATTER)['valid'])
    def test_missing_timestamp_blocks_but_malformed_is_invalid(self):
        record = copy.deepcopy(EVENT)
        del record['timestamp']
        result = validate(record, MATTER)
        self.assertTrue(result['valid'])
        self.assertEqual(result['status'], 'blocked')
        for value in ('not-a-date', '2027-02-30T12:00:00Z', '2027-01-15T10:00:00', '2027-01-15 10:00:00+00:00'):
            record['timestamp'] = value
            with self.subTest(value=value):
                self.assertFalse(validate(record, MATTER)['valid'])
        record['timestamp'] = '2027-01-15T10:00:00Z'
        self.assertTrue(validate(record, MATTER)['valid'])

    def test_stale_source_and_missing_basis_block(self):
        matter = copy.deepcopy(MATTER)
        matter['authorities'][0]['checked_on'] = '2026-12-11'
        record = copy.deepcopy(EVENT)
        record['method'] = ''
        self.assertEqual(validate(record, matter)['status'], 'blocked')

if __name__ == '__main__': unittest.main()
