import copy
import json
import unittest
from pathlib import Path
from src.matter import validate
from src.workflow import plan

EXAMPLE = json.loads((Path(__file__).resolve().parents[1] / 'examples/matter-synthetic.json').read_text())

class FoundationTests(unittest.TestCase):
    def test_valid_record_is_only_ready_for_human_review(self):
        result = validate(EXAMPLE)
        self.assertEqual(result['status'], 'ready_for_human_review')
        self.assertTrue(result['human_review_required'])

    def test_missing_and_fabricated_evidence_block(self):
        record = copy.deepcopy(EXAMPLE)
        record['findings'][0]['evidence'][0]['quote'] = 'invented text'
        self.assertFalse(validate(record)['valid'])
        record = copy.deepcopy(EXAMPLE)
        record['documents'][0]['status'] = 'partial'
        self.assertEqual(validate(record)['status'], 'blocked')

    def test_conflict_and_unknown_route_block(self):
        record = copy.deepcopy(EXAMPLE)
        record['findings'][0]['status'] = 'conflicting'
        record['route'] = 'unknown'
        self.assertEqual(validate(record)['status'], 'blocked')

    def test_stale_authority_and_duplicate_ids(self):
        record = copy.deepcopy(EXAMPLE)
        record['authorities'] = [{'id':'A1','status':'verified','checked_on':'2026-12-11','url':'https://example.org','pinpoint':'1'}]
        self.assertEqual(validate(record)['status'], 'blocked')
        record['documents'].append(copy.deepcopy(record['documents'][0]))
        self.assertFalse(validate(record)['valid'])

    def test_malformed_input_fails_closed(self):
        record = copy.deepcopy(EXAMPLE)
        record["route"] = []
        self.assertEqual(validate(record)["status"], "blocked")
        record = copy.deepcopy(EXAMPLE)
        record["findings"][0]["evidence"][0]["document_id"] = []
        self.assertFalse(validate(record)["valid"])

    def test_route_does_not_complete_stages(self):
        self.assertTrue(all(s['status'] == 'outstanding' for s in plan('part8')['stages']))
        with self.assertRaises(ValueError): plan('invented')

class StageReviewTests(unittest.TestCase):
    def test_missing_stage_and_unverified_review_block(self):
        from src.workflow import review_stages
        records = [{'id': s['id'], 'status':'not_applicable', 'basis':'synthetic reason', 'reviewer':'reviewer'} for s in plan('part8')['stages']]
        self.assertEqual(review_stages('part8', records, [])['status'], 'provisional_human_review_required')
        records[0] = {'id':'intake', 'status':'human_reviewed', 'basis':'synthetic check', 'reviewer':'reviewer', 'evidence_ids':['missing']}
        self.assertFalse(review_stages('part8', records, [])['valid'])
        self.assertEqual(review_stages('part8', records[:-1], [])['status'], 'blocked')

if __name__ == '__main__': unittest.main()
