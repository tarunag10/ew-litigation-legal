"""Synthetic tests for the C08 order-to-clock bridge."""
from pathlib import Path
from unittest import TestCase

from src.json_input import load_file
from src.order_clock import preview

EXAMPLES = Path(__file__).resolve().parents[1]/'examples'


class OrderClockTests(TestCase):
    def setUp(self):
        self.case = load_file(EXAMPLES/'order-case.json')
        self.register = load_file(EXAMPLES/'order-review.json')
        self.request = load_file(EXAMPLES/'order-clock.json')

    def check(self, expected=None, **changes):
        result = preview(self.case, self.register, dict(self.request, **changes))
        self.assertEqual(result['candidate_instant'], expected, result)
        self.assertEqual(result['valid'], expected is not None, result)
        self.assertIsNone(result['decision'])
        self.assertFalse(result['deadline_certified'])
        self.assertEqual(result['status'], 'blocked')
        if not expected:
            self.assertIsNone(result['candidate_date'])
            self.assertEqual(result['change'], 'withheld')
        return result

    def test_partial_variation(self):
        self.check('2027-01-15T16:00:00+00:00')
        self.check(order_id='ORD1', clause_id='C1')
        self.check('2027-01-08T16:00:00+00:00', recipient='R2', order_id='ORD1', clause_id='C3')
        self.check('2027-01-15T10:00:00+00:00', obligation_id='HEARING', order_id='ORD1', clause_id='C2')

    def test_ambiguous_or_unbound(self):
        for mutation in (dict(recipient='R2'), dict(capacity='claimant'), dict(clause_id='C3'),
                         dict(time_zone='UTC'), dict(exceptions=['stay']), dict(prior_dependency_sha256='x'),
                         dict(matter_id='other'), dict(office={}), dict(schema_version=True), dict(approved=True)):
            with self.subTest(mutation=mutation):
                self.check(**mutation)

    def test_variation_leaves_other_obligations_unchanged(self):
        from src.review_service import digest
        order = self.register['orders'].pop()
        self.register['expected_order_ids'].remove('ORD2')
        docs = self.case['graph']['matter']['documents']
        removed = [d for d in docs if d['id'] in ('ORD2','NOTE-ORD2')]
        for d in removed:
            docs.remove(d)
        self.register['snapshot_sha256'] = digest(self.case)
        hearing = dict(order_id='ORD1', clause_id='C2', obligation_id='HEARING')
        other = dict(order_id='ORD1', clause_id='C3', recipient='R2')
        h = self.check('2027-01-15T10:00:00+00:00', **hearing)
        r = self.check('2027-01-08T16:00:00+00:00', **other)
        first = self.check('2027-01-08T16:00:00+00:00', order_id='ORD1', clause_id='C1')
        self.register['orders'].append(order)
        docs.extend(removed)
        self.register['expected_order_ids'].append('ORD2')
        self.register['snapshot_sha256'] = digest(self.case)
        updated = self.check('2027-01-15T16:00:00+00:00',prior_dependency_sha256=first['dependency_sha256'])
        self.assertEqual(updated['change'],'recalculated')
        for old,scope in ((h,hearing),(r,other)):
            new = self.check(old['candidate_instant'],prior_dependency_sha256=old['dependency_sha256'],**scope)
            self.assertEqual(new['change'],'unchanged')
            self.assertNotEqual(new['snapshot_sha256'],old['snapshot_sha256'])

    def test_urgent_dates_survive_withholding(self):
        self.case['instructions']['urgent_dates'] = ['2026-12-12']
        self.assertEqual(self.check()['urgent_dates'], ['2026-12-12'])

    def test_changed_evidence_or_missing_direction(self):
        self.register['expected_order_ids'].append('ORD3')
        self.check()
        self.register['expected_order_ids'].pop()
        self.register['orders'][1]['clauses'][0]['due_at']='2027-01-15'
        self.check()

    def test_precision_and_dst(self):
        from src.order_clock import _london
        for invalid in ('2027-01-15',None,'2027-03-28T01:30:00+00:00','2027-01-15T16:00:00+09:00'):
            with self.assertRaises(ValueError):
                _london(invalid)
        self.assertEqual(_london('2027-10-31T01:30:00+01:00').fold,0)
        self.assertEqual(_london('2027-10-31T01:30:00+00:00').fold,1)

    def test_office_hours_and_closure(self):
        from base64 import b64encode
        from hashlib import sha256
        from src.review_service import digest,canonical_bytes
        from src.order_clock import _london, _office
        matter = self.case['graph']['matter']
        due = _london('2027-01-15T16:00:00+00:00')

        def evidence(start,end):
            record = dict(matter_id='SYN-001',court=matter['court'],day='2027-01-15',opens=start,closes=end)
            raw = canonical_bytes(record)
            text = raw.decode()
            checksum = sha256(raw).hexdigest()
            doc = dict(id='Office',version='1',matter_id='SYN-001',superseded=False,status='available',
                       text=text,text_sha256=checksum,locations_complete=True,
                       locations=[dict(locator='paragraph 1',text=text,coverage='complete')],
                       source_format='text',source_sha256=checksum,source_base64=b64encode(raw).decode())
            matter['documents'] = [doc]
            return dict(opens=start,closes=end,anchor=dict(document_id='Office',document_version='1',
                        locator='paragraph 1',quote=text,start=0,end=len(text)))

        start = '2027-01-15T09:00:00+00:00'
        office = evidence(start,'2027-01-15T17:00:00+00:00')
        self.assertEqual(_office(matter,office,due,[]),digest([office,matter['documents'][0]]))
        for invalid in (None,dict(office,closes='2027-01-15T18:00:00+00:00')):
            with self.assertRaises(ValueError):
                _office(matter,invalid,due,[])
        for start,end in ((None,None),(start,'2027-01-15T16:00:00+00:00'),
                          (start,'2027-01-16T17:00:00+00:00')):
            with self.assertRaises(ValueError):
                _office(matter,evidence(start,end),due,[])

    def test_cli(self):
        import json,subprocess,sys
        result = subprocess.run([sys.executable,'-m','src.order_clock',
                                 *[str(EXAMPLES/file) for file in ('order-case.json','order-review.json','order-clock.json')]],
                                cwd=EXAMPLES.parent,capture_output=True,text=True)
        self.assertEqual(result.returncode,2,result.stderr)
        self.assertEqual(json.loads(result.stdout)['candidate_date'],'2027-01-15')

    def test_watch_is_applied(self):
        from datetime import datetime, timezone
        from src.source_watch_engine import advance, initial_state
        from src.deadlines import sources
        from src.review_service import digest
        urls = {r['id']: r['url'] for r in sources()}
        base = dict.fromkeys(urls, 'a'*64)
        when = datetime.now(timezone.utc).date().isoformat()
        for changed in (False, True):
            hashes = dict(base, CPR2='b'*64) if changed else base
            watch = advance(initial_state(urls,base,'fictional'),
                            dict(fingerprints=hashes,retrieval=dict.fromkeys(urls,'ok')),[],when)['state']
            result = preview(self.case,self.register,self.request,watch=watch)
            self.assertEqual(result['valid'],not changed,result)
            if changed:
                self.assertIsNone(result['candidate_date'])
                self.assertIn('CPR2',' '.join(result['blockers']))
            else:
                self.assertEqual(result['watch_sha256'],digest(watch))
                self.assertEqual(result['source'],urls['CPR2'])
                self.assertIn('2.9',result['rule'])
