import copy
import json
import unittest
from pathlib import Path
from src.case_contract import migrate_graph, validate

GRAPH = json.loads((Path(__file__).resolve().parents[1] / 'examples/case-graph-synthetic.json').read_text())


class CaseContractTests(unittest.TestCase):
    def test_migration_retains_original_and_unknowns_block(self):
        result = migrate_graph(GRAPH)
        self.assertEqual(result['original'], GRAPH)
        case = result['case']
        self.assertTrue(validate(case)['valid'])
        self.assertEqual(validate(case)['status'], 'blocked')
        case['graph']['events'][0]['id'] = 'changed'
        self.assertEqual(result['original'], GRAPH)
        self.assertEqual(GRAPH['events'][0]['id'], 'E1')

    def test_version_and_obligation_links(self):
        case = migrate_graph(GRAPH)['case']
        case['obligations'] = [{'id': 'O1', 'event_id': 'E1', 'description': 'Check response', 'status': 'reviewed', 'due_date': '2027-02-01'}]
        self.assertTrue(validate(case)['valid'])
        self.assertEqual(validate(case)['status'], 'blocked')
        for field, value in [('event_id', 'missing'), ('due_date', '2027-02-30'), ('status', 'complete')]:
            invalid = copy.deepcopy(case)
            invalid['obligations'][0][field] = value
            self.assertFalse(validate(invalid)['valid'], field)
        invalid = copy.deepcopy(case)
        invalid['obligations'].append(copy.deepcopy(invalid['obligations'][0]))
        self.assertFalse(validate(invalid)['valid'])
        for version in (True, 2.0, '2', 3):
            invalid = copy.deepcopy(case)
            invalid['schema_version'] = version
            self.assertFalse(validate(invalid)['valid'])

    def test_rejects_ambiguous_input_and_offsetless_instant(self):
        invalid = copy.deepcopy(GRAPH)
        invalid['version'] = 3
        with self.assertRaises(ValueError):
            migrate_graph(invalid)
        case = migrate_graph(GRAPH)['case']
        case['instructions']['as_of_instant'] = '2027-01-01T00:00:00'
        self.assertFalse(validate(case)['valid'])
        case['instructions']['as_of_instant'] = '2027-01-01T00:00:00+00:00'
        self.assertTrue(validate(case)['valid'])
        case['extra'] = True
        self.assertFalse(validate(case)['valid'])

    def test_instruction_dates_are_calendar_valid(self):
        case = migrate_graph(GRAPH)['case']
        case['instructions']['as_of_instant'] = '2027-01-01T00:00:00Z'
        case['instructions']['urgent_dates'] = ['2027-02-01']
        self.assertTrue(validate(case)['valid'])
        for field, value in (('urgent_dates', ['2027-02-30']), ('urgent_dates', ['tomorrow']), ('as_of_instant', '2027-01-01 00:00:00+00:00')):
            invalid = copy.deepcopy(case)
            invalid['instructions'][field] = value
            self.assertFalse(validate(invalid)['valid'])

    def test_cli_exit_and_fixture(self):
        import subprocess
        import sys
        fixture = Path(__file__).resolve().parents[1] / 'examples/case-v2-synthetic.json'
        case = json.loads(fixture.read_text())
        self.assertEqual(case, migrate_graph(GRAPH)['case'])
        run = subprocess.run([sys.executable, '-m', 'src.task_check', 'case-v2', str(fixture)], capture_output=True, text=True)
        self.assertEqual(run.returncode, 2)
        self.assertTrue(json.loads(run.stdout)['valid'])
