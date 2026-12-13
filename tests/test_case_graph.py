import copy
import json
import unittest
from pathlib import Path
from src.case_graph import validate

GRAPH = json.loads((Path(__file__).resolve().parents[1] / 'examples/case-graph-synthetic.json').read_text())

class CaseGraphTests(unittest.TestCase):
    def test_positive_is_provisional(self):
        result = validate(GRAPH)
        self.assertEqual(result['status'], 'provisional_human_review_required')
        self.assertTrue(result['human_review_required'])

    def test_event_provenance_and_unresolved_action(self):
        graph = copy.deepcopy(GRAPH)
        graph['events'][0]['evidence'][0]['quote'] = 'fabricated'
        self.assertFalse(validate(graph)['valid'])
        graph = copy.deepcopy(GRAPH)
        graph['actions'][0]['status'] = 'outstanding'
        self.assertEqual(validate(graph)['status'], 'blocked')

    def test_conflicting_dates_retained_and_blocked(self):
        graph = copy.deepcopy(GRAPH)
        other = copy.deepcopy(graph['events'][0])
        other.update(id='E2', date='2027-01-16', status='disputed')
        graph['events'].append(other)
        graph['conflicts'] = [{'id':'C1','description':'Different dates','event_ids':['E1','E2']}]
        self.assertEqual(validate(graph)['status'], 'blocked')
        graph['conflicts'][0]['event_ids'] = ['E1','E1']
        self.assertFalse(validate(graph)['valid'])

    def test_version_and_duplicate_identifiers_fail_closed(self):
        for version in (True, 1.0, '1', 2, None):
            graph = copy.deepcopy(GRAPH)
            graph['version'] = version
            with self.subTest(version=version):
                self.assertFalse(validate(graph)['valid'])
        for collection in ('parties', 'events', 'actions'):
            graph = copy.deepcopy(GRAPH)
            graph[collection].append(copy.deepcopy(graph[collection][0]))
            with self.subTest(collection=collection):
                self.assertFalse(validate(graph)['valid'])

    def test_malformed_and_unknown_dependencies_fail_closed(self):
        graph = copy.deepcopy(GRAPH)
        graph['actions'][0]['finding_keys'] = ['unknown']
        self.assertFalse(validate(graph)['valid'])
        self.assertFalse(validate({'version': True})['valid'])

if __name__ == '__main__': unittest.main()
