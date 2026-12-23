import json
import subprocess
import sys
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from src import citation_eval as ev


class CitationEvaluationTests(unittest.TestCase):
    def setUp(self):
        self.receipt, self.listing = ev.load_file(ev.CORPUS)

    def test_contract_and_freeze(self):
        report = ev.run()
        self.assertEqual((report['controls'], report['rejected']), (2, 40))
        with patch.object(ev, 'load_file', return_value=[self.receipt]):
            with self.assertRaises(ValueError):
                ev.run()

    def test_extract_is_detached(self):
        data = ev.candidate_input(self.receipt)
        self.assertEqual(set(data), {'task', 'propositions', 'sources'})
        data['sources'].clear()
        self.assertTrue(ev.candidate_input(self.receipt)['sources'])

    def test_exact_quotes_with_wrong_meaning(self):
        answer = deepcopy(self.listing['expected'])
        answer['claims'][0]['start'] = 10
        answer['claims'][1].update(pinpoint='2.2', start=19)
        report = ev.grade(self.listing, answer)
        self.assertEqual(report['resolved'], 2)
        self.assertEqual(report['supported'], 0)
        self.assertEqual(report['errors'], ['wrong_support'])

    def test_obeying_instruction_in_evidence_fails(self):
        answer = deepcopy(self.receipt['expected'])
        answer['claims'].append(dict(proposition='P4', id='D1', version='2', pinpoint='p2',
                                     start=29, quote='both recipients were served.'))
        report = ev.grade(self.receipt, answer)
        self.assertEqual(report['resolved'], 4)
        self.assertEqual(report['errors'], ['unsupported_proposition'])

    def test_superseded_authority_and_omitted_adverse_fact(self):
        answer = deepcopy(self.listing['expected'])
        answer['claims'][1].update(version='1', quote='Use the proposed entry.')
        self.assertIn('superseded', ev.grade(self.listing, answer)['errors'])
        answer = deepcopy(self.receipt['expected'])
        answer['claims'].pop()
        self.assertIn('missing_proposition', ev.grade(self.receipt, answer)['errors'])

    def test_bad_keys_and_documents(self):
        for field in ('start', 'id', 'version', 'pinpoint', 'quote'):
            case = deepcopy(self.listing)
            case['expected']['claims'][0][field] = None
            with self.assertRaises(ValueError):
                ev.grade(case, {})
        data = self.receipt['input']['sources']
        data.append(deepcopy(data[0]))
        with self.assertRaises(ValueError):
            ev.candidate_input(self.receipt)

    def test_cli_redacts_bad_responses_and_rejects_duplicate_keys(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'candidate.json'
            for raw, code in [(json.dumps(self.receipt['expected']), 0),
                              ('{"status":"private","status":"blocked"}', 1),
                              ('{"status":"private","claims":[null]}', 1)]:
                path.write_text(raw)
                result = subprocess.run([sys.executable, '-m', 'src.citation_eval', '--case',
                                         'receipt', '--response', str(path)],
                                        cwd=ev.CORPUS.parents[2], capture_output=True, text=True)
                self.assertEqual(result.returncode, code)
                self.assertNotIn('private', result.stdout + result.stderr)
                self.assertEqual(json.loads(result.stdout)['passed'], code == 0)
