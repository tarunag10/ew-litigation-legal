import unittest
from src.source_watch import compare

class SourceWatchTests(unittest.TestCase):
    def test_change_failure_and_missing_baseline_are_distinct(self):
        old = {'changed':'a'*64, 'same':'b'*64, 'failed':'c'*64, 'not-checked':'d'*64}
        new = {'changed':'e'*64, 'same':'b'*64, 'failed':None, 'new':'f'*64}
        result = {row['id']:row for row in compare(old, new)}
        self.assertEqual([result[k]['status'] for k in ('changed','same','failed','not-checked','new')], ['changed_review_required','unchanged','fetch_failed','not_checked','baseline_missing'])
        self.assertEqual(result['failed']['previous'], 'c'*64)
        with self.assertRaises(ValueError): compare({}, {'bad':'not a digest'})

if __name__ == '__main__': unittest.main()
