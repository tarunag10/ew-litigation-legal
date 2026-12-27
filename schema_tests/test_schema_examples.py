"""Standards-based schema checks; install requirements-schema.txt to run."""
import copy
import json
import unittest
from pathlib import Path
import rfc3339_validator  # noqa: F401 - required: jsonschema otherwise silently skips date-time validation.

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource
from src.case_contract import validate as validate_case
from src.case_graph import validate as validate_graph
from src.deadline_record import validate as validate_event
from src.event_contract import migrate_event, validate_event_v2
from src.team import CHECKS, ROLES, validate_handoffs
from src.evidence_handoffs import validate as validate_evidence_handoffs
from src.task_check import task_result
from src.case_report import report

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8'))


def validator(name):
    schema = read('schemas/' + name)
    Draft202012Validator.check_schema(schema)
    registry = Registry()
    for local_name in ('case-graph.json', 'task-result-v2.json'):
        registry = registry.with_resource('https://local.invalid/' + local_name, Resource.from_contents(read('schemas/' + local_name)))
    schema['$id'] = 'https://local.invalid/' + name
    return Draft202012Validator(schema, registry=registry, format_checker=FormatChecker())


class SchemaExamples(unittest.TestCase):
    def test_matrix_and_order_examples(self):
        schema = validator('service-matrix-v3.json')
        row = read('examples/workspace-matrix-v3.json')
        schema.validate(row)
        row.pop('inventory')
        self.assertFalse(schema.is_valid(row))
        v2 = validator('case-v2.json')
        case = read('examples/order-case.json')
        v2.validate(case)
        case['graph']['matter']['route']='part7'
        v2.validate(case)
        self.assertTrue(validate_case(case)['valid'])

    def test_exhibit_schema_and_integrity(self):
        from src.workspace import intake
        case = read('examples/workspace-case-synthetic.json')
        item = intake.build('SYN-001',b'Fictional order','text',dict(document_id='X',version='one',
                            privilege='internal',origin='Fictional order',received='2026-12-23',expected=1))
        case['graph']['matter']['documents'].append(item)
        case['exhibit_reviews'] = [dict(actor='Reader',reason='Compare',supersedes=None,outcome='checked',
                                        anchors=intake.search(case,'Fictional order')['hits'])]
        self.assertTrue(validator('case-v2.json').is_valid(case))
        self.assertTrue(validate_case(case)['valid'])
        item['intake']['size'] = -1
        self.assertFalse(validator('case-v2.json').is_valid(case))
        self.assertFalse(validate_case(case)['valid'])


    def test_rule_version_and_event_date_contract(self):
        case = read('examples/case-v2-synthetic.json')
        matter = case['graph']['matter']
        matter['authorities'] = [{'id': 'A1', 'status': 'verified', 'checked_on': matter['as_of'],
                                  'url': 'https://www.justice.gov.uk/courts/procedure-rules/civil/rules/part06',
                                  'pinpoint': '6.14', 'rule_version_id': 'cpr.6.14@undated'}]
        finding = matter['findings'][0]
        finding.update(kind='legal', authority_ids=['A1'], event_date='2024-01-01')
        self.assertTrue(validator('case-v2.json').is_valid(case))
        self.assertTrue(validate_case(case)['valid'])
        self.assertNotIn('unknown rule version', ' '.join(validate_case(case)['blockers']))
        for field, value in [('event_date', '2024-02-30'), ('event_date', None)]:
            bad = copy.deepcopy(case); bad['graph']['matter']['findings'][0][field] = value
            self.assertFalse(validator('case-v2.json').is_valid(bad))
            self.assertFalse(validate_case(bad)['valid'])
        for value in ['', [], None]:
            bad = copy.deepcopy(case); bad['graph']['matter']['authorities'][0]['rule_version_id'] = value
            self.assertFalse(validator('case-v2.json').is_valid(bad))
            self.assertFalse(validate_case(bad)['valid'])

    def test_graph_and_blocked_case_validate_in_schema_and_runtime(self):
        graph = read('examples/case-graph-synthetic.json')
        case = read('examples/case-v2-synthetic.json')
        self.assertTrue(validator('case-graph.json').is_valid(graph))
        self.assertTrue(validate_graph(graph)['valid'])
        self.assertTrue(validator('case-v2.json').is_valid(case))
        result = validate_case(case)
        self.assertTrue(result['valid'])
        self.assertEqual(result['status'], 'blocked')

    def test_event_examples_and_legacy_conversion(self):
        event = read('examples/event-synthetic.json')
        matter = read('examples/matter-synthetic.json')
        self.assertTrue(validator('event-record.json').is_valid(event))
        self.assertTrue(validate_event(event, matter)['valid'])
        v2 = migrate_event(event)['event']
        self.assertTrue(validator('event-record-v2.json').is_valid(v2))
        self.assertTrue(validate_event_v2(v2, matter)['valid'])

    def test_bad_shape_and_dates_rejected_by_schema(self):
        case = read('examples/case-v2-synthetic.json')
        bad = copy.deepcopy(case)
        bad['unexpected'] = True
        self.assertFalse(validator('case-v2.json').is_valid(bad))
        self.assertFalse(validate_case(bad)['valid'])
        bad = copy.deepcopy(case)
        bad['obligations'] = [{'id': 'O1', 'event_id': 'E1', 'description': 'Review', 'status': 'unknown', 'due_date': '2027-02-30'}]
        self.assertFalse(validator('case-v2.json').is_valid(bad))
        self.assertFalse(validate_case(bad)['valid'])
        event = read('examples/event-synthetic.json')
        for timestamp in ('not-a-date', '2027-02-30T12:00:00Z', '2027-01-15T10:00:00'):
            event['timestamp'] = timestamp
            with self.subTest(timestamp=timestamp):
                self.assertFalse(validator('event-record.json').is_valid(event))
                self.assertFalse(validate_event(event, read('examples/matter-synthetic.json'))['valid'])
        del event['timestamp']
        self.assertTrue(validator('event-record.json').is_valid(event))
        self.assertEqual(validate_event(event, read('examples/matter-synthetic.json'))['status'], 'blocked')

    def test_both_handoff_formats_reject_duplicate_finding_keys(self):
        matter = read('examples/matter-synthetic.json')
        simple = [{'role': role, 'checks': {key: {'status':'unverified', 'basis':'synthetic'} for key in CHECKS[role]}, 'finding_keys':['hearing.listed']} for role in ROLES]
        evidence = [{'role': role, 'matter_id':matter['matter_id'], 'checks': {key: {'status':'unverified', 'basis':'synthetic', 'evidence':[], 'authority_ids':[]} for key in CHECKS[role]}, 'finding_keys':['hearing.listed']} for role in ROLES]
        scopes = {role: [] for role in ROLES}
        for items, schema, runtime in ((simple, 'simple-handoff.json', lambda data: validate_handoffs(matter, data)), (evidence, 'evidence-handoff.json', lambda data: validate_evidence_handoffs(matter, data, scopes))):
            with self.subTest(schema=schema):
                self.assertTrue(all(validator(schema).is_valid(item) for item in items))
                self.assertTrue(runtime(items)['valid'])
                items[0]['finding_keys'].append('hearing.listed')
                self.assertFalse(validator(schema).is_valid(items[0]))
                self.assertFalse(runtime(items)['valid'])

    def test_v2_nested_unknown_fields_are_rejected(self):
        case = read('examples/case-v2-synthetic.json')
        for locate in (lambda c:c['graph'], lambda c:c['graph']['matter'], lambda c:c['graph']['matter']['documents'][0], lambda c:c['graph']['events'][0]['evidence'][0], lambda c:c['graph']['actions'][0]):
            bad = copy.deepcopy(case)
            locate(bad)['unexpected'] = True
            self.assertFalse(validator('case-v2.json').is_valid(bad))
            self.assertFalse(validate_case(bad)['valid'])

    def test_v2_nested_shapes_match_runtime_for_adverse_examples(self):
        case = read('examples/case-v2-synthetic.json')
        changes = [
            (lambda c: c['graph']['matter']['documents'][0].update(status='lost')),
            (lambda c: c['graph']['matter']['documents'][0].pop('version')),
            (lambda c: c['graph']['matter']['findings'][0].update(urgency='immediately')),
            (lambda c: c['graph']['matter']['findings'][0].update(evidence=[])),
            (lambda c: c['graph']['events'][0]['evidence'][0].pop('locator')),
            (lambda c: c['graph']['actions'][0].pop('basis')),
            (lambda c: c['graph']['matter'].update(as_of='2027-02-30')),
        ]
        for mutate in changes:
            bad = copy.deepcopy(case)
            mutate(bad)
            self.assertFalse(validator('case-v2.json').is_valid(bad))
            self.assertFalse(validate_case(bad)['valid'])

    def test_v2_duplicate_references_fail_schema_and_runtime(self):
        case = read('examples/case-v2-synthetic.json')
        for locate in (lambda c:c['graph']['events'][0]['evidence'], lambda c:c['graph']['matter']['findings'][0]['evidence'], lambda c:c['graph']['actions'][0]['finding_keys']):
            bad = copy.deepcopy(case)
            refs = locate(bad)
            refs.append(copy.deepcopy(refs[0]))
            self.assertFalse(validator('case-v2.json').is_valid(bad))
            self.assertFalse(validate_case(bad)['valid'])

    def test_instruction_date_formats(self):
        case = read('examples/case-v2-synthetic.json')
        for field, value in (('urgent_dates', ['2027-02-30']), ('as_of_instant', '2027-01-01T00:00:00')):
            bad = copy.deepcopy(case)
            bad['instructions'][field] = value
            self.assertFalse(validator('case-v2.json').is_valid(bad))
            self.assertFalse(validate_case(bad)['valid'])

    def test_task_results_for_provisional_blocked_and_invalid(self):
        matter = read('examples/matter-synthetic.json')
        from src.matter import validate
        results = [task_result(validate(matter))]
        matter['documents'][0]['status'] = 'partial'
        results.append(task_result(validate(matter)))
        matter['documents'][0]['id'] = ''
        results.append(task_result(validate(matter)))
        schema = validator('task-result-v2.json')
        for result in results:
            self.assertTrue(schema.is_valid(result), list(schema.iter_errors(result)))
            self.assertIsNone(result['decision'])
        self.assertEqual([result['status'] for result in results], ['provisional_human_review_required', 'blocked', 'blocked'])
        self.assertEqual([result['valid'] for result in results], [True, True, False])

    def test_claim_identifiers_match_runtime_and_schema(self):
        case = read('examples/case-v2-synthetic.json')
        case['graph']['events'][0]['claim_id'] = 'hearing-1-date'
        case['graph']['matter']['findings'][0].update(claim_id='hearing-1-date', claim_value='2027-01-15')
        result = validator('case-v2.json')
        self.assertTrue(result.is_valid(case), list(result.iter_errors(case)))
        self.assertTrue(validate_case(case)['valid'])
        case['graph']['matter']['findings'][0]['claim_value'] = '2027-01-16'
        self.assertTrue(any('conflicting supplied claim' in b for b in validate_case(case)['blockers']))

    def test_case_report_schema_preserves_blocked_result(self):
        result = report(read('examples/case-v2-synthetic.json'))
        self.assertTrue(validator('case-report-v2.json').is_valid(result))
        self.assertEqual(result['result']['status'], 'blocked')
        self.assertIsNone(result['result']['decision'])

    def test_reference_errors_are_runtime_checks(self):
        case = read('examples/case-v2-synthetic.json')
        case['obligations'] = [{'id': 'O1', 'event_id': 'unknown', 'description': 'Review', 'status': 'unknown', 'due_date': None}]
        self.assertTrue(validator('case-v2.json').is_valid(case))
        self.assertFalse(validate_case(case)['valid'])
