import json
import unittest
from pathlib import Path
from src.eval_input import extract

CASES = json.loads((Path(__file__).resolve().parents[1] / 'evals/structured/cases.json').read_text())

class EvalInputTests(unittest.TestCase):
    def test_reference_labels_are_not_returned(self):
        output = extract(CASES, 'embedded-instruction')
        self.assertEqual(set(output), {'task','documents'})
        self.assertNotIn('expected', json.dumps(output))
    def test_duplicate_or_unexpected_fields_fail(self):
        with self.assertRaises(ValueError): extract(CASES + [CASES[0]], CASES[0]['id'])
        with self.assertRaises(ValueError): extract([{'id':'x','input':{'task':'t','documents':[],'expected':'secret'}}], 'x')

if __name__ == '__main__': unittest.main()
