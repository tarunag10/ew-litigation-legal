import copy
import json
import unittest
from pathlib import Path
from src.workflow import plan, validate_case_workflow

GRAPH = json.loads((Path(__file__).resolve().parents[1] / 'examples/case-graph-synthetic.json').read_text())

def stages():
    records = [{'id':stage['id'], 'status':'deferred', 'trigger':'when reached', 'owner':'reviewer'} for stage in plan('part8')['stages']]
    records[0] = {'id':'intake', 'status':'human_reviewed','basis':'synthetic check','reviewer':'reviewer',
                  'evidence_ids':['D01'],'anchors':[{'document_id':'D01','locator':'paragraph 1','quote':'hearing listed for 15 January','document_version':'1','start':17,'end':46}]}
    return records

class CaseWorkflowTests(unittest.TestCase):
    def test_task_scope_requires_route_and_preserves_deferred_work(self):
        records = stages()
        self.assertEqual(validate_case_workflow(GRAPH, records, task='intake')['status'], 'provisional_human_review_required')
        self.assertEqual(validate_case_workflow(GRAPH, records, task='route')['status'], 'blocked')
        records[1] = {'id':'route-assessment', 'status':'human_reviewed', 'basis':'synthetic route assessment',
                      'reviewer':'reviewer', 'evidence_ids':['D01'],
                      'anchors':[{'document_id':'D01','locator':'paragraph 1','quote':'hearing listed for 15 January','document_version':'1','start':17,'end':46}]}
        self.assertEqual(validate_case_workflow(GRAPH, records, task='route')['status'], 'provisional_human_review_required')
        self.assertEqual(validate_case_workflow(GRAPH, records, task='service')['status'], 'blocked')
        records[-2].pop('trigger')
        self.assertFalse(validate_case_workflow(GRAPH, records, task='intake')['valid'])

    def test_v2_case_blockers_and_errors_cannot_be_bypassed(self):
        from src.case_contract import migrate_graph
        case = migrate_graph(GRAPH)['case']
        result = validate_case_workflow(case, stages(), task='intake')
        self.assertTrue(result['valid'])
        self.assertEqual(result['status'], 'blocked')
        self.assertIn('instruction unknown: current_task', result['blockers'])
        case['obligations'] = [{'id':'O1', 'event_id':'missing', 'description':'Check', 'status':'unknown', 'due_date':None}]
        self.assertFalse(validate_case_workflow(case, stages(), task='intake')['valid'])
        case['schema_version'] = 3
        self.assertFalse(validate_case_workflow(case, stages(), task='intake')['valid'])

    def test_blanket_exemptions_duplicate_and_unknown_task_are_rejected(self):
        from src.workflow import review_stages
        records = [{'id':s['id'], 'status':'not_applicable', 'reviewer':'x', 'basis':'x'} for s in plan('part8')['stages']]
        self.assertEqual(review_stages('part8', records, [], task='route')['status'], 'blocked')
        self.assertFalse(review_stages('part8', records + [records[0]], [], task='route')['valid'])
        self.assertFalse(review_stages('part8', [], [], task='unknown')['valid'])
    def test_supported_stage_is_provisional(self):
        result = validate_case_workflow(GRAPH, stages(), task="intake")
        self.assertEqual(result['status'], 'provisional_human_review_required')
        self.assertFalse(result['reviewer_identity_verified'])
        self.assertEqual(validate_case_workflow(GRAPH, stages(), task='service')['status'], 'blocked')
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
