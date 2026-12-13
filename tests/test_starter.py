import json
import unittest
from datetime import date
from pathlib import Path
from src.service import claim_form_deemed_service as calc
ROOT = Path(__file__).resolve().parents[1]
D = date.fromisoformat

class ServiceTests(unittest.TestCase):
    def test_weekday(self):
        self.assertEqual(calc(D('2026-12-14'), set(), D('2026-12-14'), D('2026-12-31')), D('2026-12-16'))
    def test_weekend_and_holidays(self):
        self.assertEqual(calc(D('2026-12-24'), {D('2026-12-25'), D('2026-12-28')}, D('2026-12-24'), D('2026-12-31')), D('2026-12-30'))
    def test_weekend_step(self):
        self.assertEqual(calc(D('2026-12-19'), set(), D('2026-12-19'), D('2026-12-25')), D('2026-12-22'))
    def test_missing_coverage_blocks(self):
        with self.assertRaises(ValueError): calc(D('2026-12-24'), {D('2026-12-25')}, D('2026-12-24'), D('2026-12-28'))
    def test_start_outside_coverage_blocks(self):
        with self.assertRaises(ValueError): calc(D('2026-12-14'), set(), D('2026-12-15'), D('2026-12-31'))
    def test_wrong_inputs_block(self):
        with self.assertRaises(TypeError): calc(D('2026-12-14'), [], D('2026-12-14'), D('2026-12-31'))

class PackageTests(unittest.TestCase):
    def test_json_integrity(self):
        for path in ROOT.rglob('*.json'):
            with self.subTest(path=path): json.loads(path.read_text())
    def test_unique_ids(self):
        for filename in ('evals/cases.json', 'sources.json'):
            data = json.loads((ROOT / filename).read_text())
            self.assertEqual(len(data), len({item['id'] for item in data}))
    def test_sources_have_traceability(self):
        for source in json.loads((ROOT / 'sources.json').read_text()):
            self.assertTrue(source['url'].startswith('https://') and source['checked_on'] and source['limitations'])
    def test_cases_have_expected_points(self):
        for case in json.loads((ROOT / 'evals/cases.json').read_text()): self.assertGreaterEqual(len(case['expected']), 3)

if __name__ == '__main__': unittest.main()

class Part8EvaluationTests(unittest.TestCase):
    def test_part8_examples_cover_distinct_outcomes(self):
        narrative = {c['id']: c for c in json.loads((ROOT / 'evals/cases.json').read_text())}
        structured = {c['id']: c for c in json.loads((ROOT / 'evals/structured/cases.json').read_text())}
        for ident in ('part8-missed-acknowledgment', 'part8-reply-evidence'):
            self.assertIn(ident, narrative)
            self.assertIn(ident, structured)
        self.assertIn('8.1(5)', ' '.join(narrative['part8-missed-acknowledgment']['expected']))
        self.assertEqual(structured['part8-missed-acknowledgment']['expected']['status'], 'blocked')
        self.assertEqual(structured['part8-reply-evidence']['expected']['status'], 'provisional_human_review_required')
        self.assertIn('optional', ' '.join(narrative['part8-reply-evidence']['expected']))
