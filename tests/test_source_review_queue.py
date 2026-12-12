import json
import unittest
from pathlib import Path
from src.source_review_queue import build_queue
from src.source_watch import compare, retained_baseline

ROOT = Path(__file__).resolve().parents[1]
SOURCES = json.loads((ROOT/'sources.json').read_text())

class SourceReviewQueueTests(unittest.TestCase):
    def test_changes_failures_and_unchanged_are_separate(self):
        old = {'CPR2':'a'*64, 'CPR6':'b'*64}
        current = {'CPR2':'c'*64, 'CPR6':None, 'CPR7':'d'*64}
        queue = build_queue(compare(old,current), SOURCES, {'CPR2':'ok','CPR6':'http_403','CPR7':'ok'})
        self.assertEqual({q['source_id'] for q in queue}, {'CPR2','CPR6'})
        self.assertTrue(all(q['legal_status']=='unverified' and q['requires_human_review'] for q in queue))
        retained = retained_baseline(old,current)
        self.assertEqual(retained['CPR2'], 'a'*64)
        self.assertEqual(retained['CPR6'], 'b'*64)
        self.assertEqual(retained['CPR7'], 'd'*64)
    def test_unknown_id_or_status_rejected(self):
        with self.assertRaises(ValueError): build_queue([{'id':'unknown','status':'fetch_failed'}], SOURCES, {})
        with self.assertRaises(ValueError): build_queue([{'id':'CPR2','status':'approved'}], SOURCES, {})

if __name__ == '__main__': unittest.main()
