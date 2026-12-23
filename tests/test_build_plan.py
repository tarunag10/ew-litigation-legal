"""Offline checks for developer guidance, never a claim of legal coverage."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

from docs.build.ticket import build_card, catalogue, next_group


class PlanTests(unittest.TestCase):
    def test_plan_control_suite(self):
        result = subprocess.run([sys.executable, 'docs/build/check_plan.py'],
                                cwd=Path(__file__).resolve().parents[1],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('76 route controls passed', result.stdout)

    def test_queue_requires_evidence_order(self):
        items = catalogue()
        self.assertEqual(next_group(items, [])['id'], 'B01')
        self.assertEqual(next_group(items, ['B01', 'B02'])['id'], 'B03')
        for bad in (['B02'], ['B01', 'B01'], ['W01'], ['B99']):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                next_group(items, bad)

    def test_card_namespaces(self):
        items = catalogue()
        self.assertIn('F.N208', build_card(items, 'W01')['products'])
        self.assertIn('W01', build_card(items, 'D55')['workflow_ids'])
        self.assertEqual(build_card(items, 'C03')['parent_groups'], ['B09'])
        with self.assertRaises(KeyError):
            build_card(items, 'N208')

    def test_candidate_input_projection(self):
        root = Path(__file__).resolve().parents[1]
        result = subprocess.run([sys.executable, '-m', 'src.eval_input', 'docs/build/route-cases.json',
                                 'route-W03-substitution'], cwd=root, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(set(json.loads(result.stdout)), {'task', 'documents'})
        self.assertNotIn('route-W03', result.stdout)
        self.assertNotIn('w03.d18', result.stdout)
