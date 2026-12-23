from pathlib import Path
import unittest

from src.json_input import load_file
from src.order_review import review
from src.review_service import digest

EXAMPLES = Path(__file__).resolve().parents[1]/'examples'


class OrderReviewTests(unittest.TestCase):
    def setUp(self):
        self.case = load_file(EXAMPLES/'order-case.json')
        self.register = load_file(EXAMPLES/'order-review.json')

    def rows(self):
        result = review(self.case,self.register)
        self.assertTrue(result['valid'],result)
        self.assertIsNone(result['decision'])
        self.assertEqual(result['status'],'blocked')
        return {r['clause_id']:r for r in result['rows']}

    def test_partial_variation_and_upload_order(self):
        rows = self.rows()
        self.assertEqual(rows['C1']['state'],'superseded')
        self.assertEqual(rows['C4']['state'],'candidate')
        self.assertEqual(rows['C4']['previous_text'],rows['C1']['text'])
        self.assertEqual(rows['C2']['kind'],'hearing')
        self.assertEqual(rows['C3']['recipient'],'R2')
        self.assertEqual(rows['C3']['state'],'candidate')
        self.register['orders'].reverse()
        self.assertEqual(rows,self.rows())

    def test_cross_recipient_variation(self):
        self.register['orders'][1]['clauses'][0]['replaces']='C3'
        self.assertFalse(review(self.case,self.register)['valid'])

    def test_upload_or_incomplete_inventory_cannot_choose(self):
        import base64
        from hashlib import sha256
        from src.review_service import canonical_bytes
        # A competing order is evidenced here, distinct from an edited transcription.
        order = self.register['orders'][1]
        order['clauses'][0]['replaces']=None
        record = {k:v for k,v in order.items() if k not in ('summary','clauses')}
        record.update(matter_id='SYN-001',clauses_sha256=digest(order['clauses']))
        raw = canonical_bytes(record)
        note = next(d for d in self.case['graph']['matter']['documents'] if d['id']=='NOTE-ORD2')
        note.update(text=raw.decode(),source_base64=base64.b64encode(raw).decode(),
                    source_sha256=sha256(raw).hexdigest(),text_sha256=sha256(raw).hexdigest())
        note['locations'][0]['text']=raw.decode()
        order['summary'].update(quote=raw.decode(),end=len(raw.decode()))
        self.register['snapshot_sha256']=digest(self.case)
        rows = self.rows()
        self.assertEqual([rows[k]['state'] for k in ('C1','C4')],['conflict','conflict'])
        self.assertEqual(rows['C2']['state'],'candidate')
        self.register['orders'].pop()
        self.assertTrue(all(row['state']=='unresolved' for row in self.rows().values()))
        self.register.update(orders=[],expected_order_ids=[])
        self.assertEqual(self.rows(),{})
        self.assertTrue(review(self.case,self.register)['blockers'])

    def test_draft_or_agreement_does_not_override(self):
        for form in ('agreement','draft_consent_order'):
            self.register['orders'][1]['form']=form
            rows = self.rows()
            self.assertEqual(rows['C4']['state'],'proposed')
            self.assertNotEqual(rows['C1']['state'],'superseded')

    def test_lifecycle_time_and_coverage(self):
        second = self.register['orders'][1]
        for field,value,problem in (
                ('made','2026-12-05T09:00:00Z','precedes making'),
                ('operative','2026-12-13T10:00:00Z','after review'),
                ('sealed','2026-12-03','date only'),
                ('received',None,'missing'),
                ('operative','2026-12-03T12:00:00+09:00','London offset')):
            with self.subTest(field=field,value=value):
                stamp = second[field]
                second[field]=value
                rows = self.rows()
                self.assertEqual(rows['C4']['state'],'unresolved')
                self.assertIn(problem,' '.join(rows['C4']['blockers']))
                self.assertNotEqual(rows['C1']['state'],'superseded')
                second[field]=stamp
        second['sealed']='invalid'
        self.assertFalse(review(self.case,self.register)['valid'])

    def test_dependency_is_scoped_and_stale_anchors_fail(self):
        before = self.rows()
        doc = next(d for d in self.case['graph']['matter']['documents'] if d['id']=='ORD2')
        doc['superseded']=True
        self.assertFalse(review(self.case,self.register)['valid'])
        self.register['snapshot_sha256']=digest(self.case)
        after = self.rows()
        for key in ('C1','C4'):
            self.assertNotEqual(before[key]['dependency_sha256'],after[key]['dependency_sha256'])
            self.assertEqual(after[key]['state'],'unresolved')
        for key in ('C2','C3'):
            self.assertEqual(before[key],after[key])
        self.register['orders'][1]['clauses'][0]['anchor']['document_version']='wrong'
        self.assertFalse(review(self.case,self.register)['valid'])

    def test_cycle_and_duplicate_ids_fail(self):
        original = self.register['orders'][0]['clauses'][0]
        original['replaces']='C4'
        self.assertFalse(review(self.case,self.register)['valid'])
        original['replaces']=None
        original['clause_id']='C4'
        self.assertFalse(review(self.case,self.register)['valid'])

    def test_scope_and_timestamp_cannot_be_relabelled(self):
        clause = self.register['orders'][1]['clauses'][0]
        clause['due_at']='2027-02-28T11:00:00Z'
        row = self.rows()['C4']
        self.assertEqual(row['state'],'unresolved')
        self.assertIn('absent from quoted direction',' '.join(row['blockers']))
        self.assertIn('transcription',' '.join(row['blockers']))
        clause['kind']='hearing'
        self.assertFalse(review(self.case,self.register)['valid'])

    def test_cli_and_invalid_input(self):
        import json
        import subprocess
        import sys
        def run(path):
            return subprocess.run([sys.executable,'-m','src.order_review',
                                   str(EXAMPLES/'order-case.json'),str(EXAMPLES/path)],
                                  cwd=EXAMPLES.parent,capture_output=True,text=True)
        normal=run('order-review.json')
        self.assertEqual(normal.returncode,2)
        self.assertEqual(json.loads(normal.stdout)['rows'],list(self.rows().values()))
        self.assertEqual(run('order-case.json').returncode,1)
        for register in [None,{},dict(self.register,schema_version=True),dict(self.register,orders=[None])]:
            self.assertFalse(review(self.case,register)['valid'])

    def test_relabelled_variation_cannot_revive_old_date(self):
        self.assertFalse(review(self.case,self.register)['scope_untrusted'])
        self.register['orders'][1]['clauses'][0].update(replaces=None,obligation_id='OTHER')
        result = review(self.case,self.register)
        self.assertTrue(result['valid'])
        self.assertTrue(result['scope_untrusted'])
        self.assertIn('order scope untrusted',' '.join(result['blockers']))
        self.assertFalse(any(r['state']=='candidate' for r in result['rows']))

    def test_case_notes_reveal_omitted_orders_even_when_expectations_edited(self):
        for count in (1,0):
            self.register['orders'] = self.register['orders'][:count]
            self.register['expected_order_ids'] = self.register['expected_order_ids'][:count]
            result = review(self.case,self.register)
            self.assertTrue(result['scope_untrusted'])
            self.assertIn('omitted order transcription',' '.join(result['blockers']))
        case = load_file(EXAMPLES/'workspace-case-synthetic.json')
        self.register['snapshot_sha256']=digest(case)
        self.assertFalse(review(case,self.register)['scope_untrusted'])

    def test_summary_coverage_and_missing_inventory(self):
        doc = next(d for d in self.case['graph']['matter']['documents'] if d['id']=='NOTE-ORD2')
        for field,value in [('superseded',True),('locations_complete',False),('status','partial')]:
            original = doc[field]
            doc[field] = value
            self.register['snapshot_sha256']=digest(self.case)
            self.assertTrue(review(self.case,self.register)['scope_untrusted'])
            doc[field] = original
        self.register['snapshot_sha256']=digest(self.case)
        self.register['orders'].pop()
        self.assertTrue(review(self.case,self.register)['scope_untrusted'])
