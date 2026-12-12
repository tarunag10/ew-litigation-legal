import copy
import json
import unittest
from pathlib import Path
from src.workflow import plan, validate_case_workflow

GRAPH = json.loads((Path(__file__).resolve().parents[1] / 'examples/case-graph-synthetic.json').read_text())

def stages():
    records = [{'id':stage['id'], 'status':'not_applicable', 'basis':'synthetic reason', 'reviewer':'reviewer'} for stage in plan('part8')['stages']]
    records[0] = {'id':'intake', 'status':'human_reviewed','basis':'synthetic check','reviewer':'reviewer',
                  'evidence_ids':['D01'],'anchors':[{'document_id':'D01','locator':'paragraph 1','quote':'hearing listed for 15 January'}]}
    return records

class CaseWorkflowTests(unittest.TestCase):
    def test_supported_stage_is_provisional(self):
        result = validate_case_workflow(GRAPH, stages())
        self.assertEqual(result['status'], 'provisional_human_review_required')
        self.assertFalse(result['reviewer_identity_verified'])
    def test_fabricated_or_missing_anchor_blocks(self):
        records = stages()
        records[0]['anchors'][0]['quote'] = 'fabricated'
        self.assertFalse(validate_case_workflow(GRAPH, records)['valid'])
        records = stages()
        records[0]['anchors'] = []
        self.assertFalse(validate_case_workflow(GRAPH, records)['valid'])
    def test_incomplete_graph_or_unresolved_stage_blocks(self):
        graph = copy.deepcopy(GRAPH)
        graph['actions'][0]['status'] = 'outstanding'
        self.assertEqual(validate_case_workflow(graph, stages())['status'], 'blocked')
        self.assertEqual(validate_case_workflow(GRAPH, stages()[:-1])['status'], 'blocked')

if __name__ == '__main__': unittest.main()
