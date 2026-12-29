from copy import deepcopy
from pathlib import Path
import unittest

from src import docket
from src.json_input import load_file
from src.review_service import digest
from test_service_v3 import supported
from test_service_matrix import evidence

ROOT = Path(__file__).resolve().parents[1]/'examples'


def envelope(case, jobs, service=None, orders=None):
    mid = case['graph']['matter']['matter_id']
    if orders is None:
        orders = dict(schema_version=1,matter_id=mid,snapshot_sha256=digest(case),expected_order_ids=[],orders=[])
    return dict(schema_version=1,matter_id=mid,snapshot_sha256=digest(case),orders=orders,
                service=service,jobs=jobs)


def clock(code):
    case = load_file(ROOT/'workspace-case-synthetic.json')
    request = load_file(ROOT/'deadlines'/f'{code}.json')
    request['trigger_ref'] = 'T1'
    if code in ('C12','C13'):
        case['graph']['matter']['route']='company-charge' if code=='C12' else 'company-restoration'
    if code=='C16':
        case['graph']['matter']['court']=request['facts']['forum']
    if code=='C06':
        case['graph']['matter']['route']='part7'
    event = dict(id='T1',kind=request['facts']['trigger'],date=request['day'],status='evidenced',
                 evidence=[evidence(case,'SOURCE',dict(date=request['day'],kind=request['facts']['trigger']))])
    case['graph']['events'] = [event]
    job = dict(category=code,recipient='R1',capacity='respondent',obligation_id='TEST',owner='Lawyer',
               request=request)
    job['scope'] = evidence(case,'BINDING',docket.scope_record(case,job))
    return case,envelope(case,[job])


class DocketTests(unittest.TestCase):
    def test_scoped_event_and_recipient_change(self):
        case,plan = clock('C05')
        result = docket.run(case,plan)
        self.assertTrue(result['valid'],result)
        self.assertEqual(result['rows'][0]['candidate_date'],'2026-10-15')
        plan['jobs'][0]['recipient']='R2'
        row = docket.run(case,plan)['rows'][0]
        self.assertIsNone(row['candidate_date'])
        self.assertIn('scope',str(row['blockers']))

    def test_service_reconciliation(self):
        case,matrix = supported('claim_form',timestamp='2027-03-25T16:30:00Z',as_of='2027-03-31')
        plan = envelope(case,[],matrix)
        a,b = docket.run(case,plan)['rows']
        self.assertEqual(a['candidate_date'],'2027-03-31')
        self.assertEqual(a['category'],'C03')
        matrix['attempts'][1]['status']='bounced'
        next_a,next_b = docket.run(case,plan)['rows']
        self.assertEqual(next_a,a)
        self.assertIsNone(next_b['candidate_date'])
        self.assertEqual(next_b['recipient'],'R2')

    def test_all_sixteen_and_adverse_corpus(self):
        from src import docket_eval
        report = docket_eval.run()
        self.assertTrue(report['passed'],report)
        self.assertEqual((report['categories'],report['checks']),(16,96))
        self.assertFalse(report['legal_approval'])

    def test_urgent_date_and_bad_inventory(self):
        case,plan = clock('C06')
        row = docket.run(case,plan)['rows'][0]
        self.assertEqual(row['timing'],'past')
        self.assertIn('escalate immediately',str(row['blockers']))
        case['instructions']['urgent_dates']=['2026-11-20']
        plan['snapshot_sha256']=plan['orders']['snapshot_sha256']=digest(case)
        view = docket.run(case,plan)
        self.assertIsNone(view['rows'][0]['candidate_date'])
        self.assertEqual(view['urgent_dates'],['2026-11-20'])
        self.assertFalse(docket.run(case,dict(plan,jobs=plan['jobs']*2))['valid'])
        self.assertFalse(docket.run(case,dict(plan,service={'schema_version':2}))['valid'])

    def test_no_cross_route_response_or_future_trigger(self):
        case,plan = clock('C06')
        case['graph']['matter']['route']='part8'
        plan['snapshot_sha256']=plan['orders']['snapshot_sha256']=digest(case)
        row = docket.run(case,plan)['rows'][0]
        self.assertIn('route does not match response procedure',row['blockers'])
        self.assertIsNone(row['candidate_date'])
        case,plan = clock('C09')
        plan['jobs'][0]['request']['day']='2027-12-01'
        row = docket.run(case,plan)['rows'][0]
        self.assertIn('completed trigger after review date',row['blockers'])
        self.assertIsNone(row['candidate_date'])

    def test_receipt_is_not_the_step_and_cutoff_is_local(self):
        for seconds,expected in (('29:59','2026-07-01'),('30:00','2026-07-02'),('30:01','2026-07-02')):
            case,matrix = supported(timestamp='2026-07-01T15:'+seconds+'Z',received='2026-07-03T09:00:00Z')
            row = docket.run(case,envelope(case,[],matrix))['rows'][0]
            self.assertEqual(row['candidate_date'],expected)
            self.assertEqual(row['category'],'C04')
            self.assertEqual(row['actual_receipt'][:10],'2026-07-03')
            self.assertEqual(row['london_step'][11:13],'16')

    def test_no_clock_on_other_party_proof_or_incomplete_inventory(self):
        case,matrix = supported()
        matrix['checks']['attempts'][0]['contents']=matrix['checks']['attempts'][1]['contents']
        rows = docket.run(case,envelope(case,[],matrix))['rows']
        self.assertIsNone(rows[0]['candidate_date'])
        self.assertEqual(rows[1]['candidate_date'],'2026-07-01')
        matrix['inventory'].pop()
        self.assertTrue(all(r['candidate_date'] is None for r in docket.run(case,envelope(case,[],matrix))['rows']))

    def test_scope_relabelling_and_failed_watch(self):
        case = load_file(ROOT/'order-case.json')
        plan = load_file(ROOT/'order-docket.json')
        self.assertEqual(docket.run(case,plan,watch={})['withheld'],3)
        plan['orders']['orders'][1]['clauses'][0].update(replaces=None,obligation_id='other')
        self.assertEqual(docket.run(case,plan)['withheld'],3)

    def test_workspace_replay_compares_two_real_revisions(self):
        import json, subprocess, sys, tempfile
        from src.workspace.repository import Workspace
        case = load_file(ROOT/'order-case.json')
        plan = load_file(ROOT/'order-docket.json')
        before,earlier = deepcopy(case),deepcopy(plan)
        docs = before['graph']['matter']['documents']
        docs[:] = [d for d in docs if d['id'] not in ('ORD2','NOTE-ORD2')]
        register = earlier['orders']
        register['orders'].pop()
        register['expected_order_ids'].remove('ORD2')
        earlier['snapshot_sha256']=register['snapshot_sha256']=digest(before)
        earlier['jobs'][0]['request'].update(order_id='ORD1',clause_id='C1')
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'private'
            store = Workspace.create(path)
            store.save(before,base=0,request_id='before')
            store.save(case,base=1,request_id='after')
            old = path/'earlier.json'
            old.write_text(json.dumps(earlier))
            cmd = [sys.executable,'-m','src.workspace','--root',str(path),'docket','SYN-001',
                   '--revision','2','--plan',str(ROOT/'order-docket.json'),'--prior-revision','1',
                   '--prior-plan',str(old)]
            r = subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(r.returncode,2,r.stderr)
            result = json.loads(r.stdout)
            self.assertCountEqual([c['change'] for c in result['changes']],['recalculated','unchanged','unchanged'])
            self.assertFalse(result['deadline_certified'])
            self.assertEqual(result['current']['rows'][0]['candidate_instant'],'2027-01-15T16:00:00+00:00')

    def test_invalid_or_withdrawn_scope_and_monitor_state(self):
        for code in sorted(docket.EVENTS):
            case,plan = clock(code)
            self.assertEqual(docket.run(case,plan,watch={})['withheld'],1)
            case['graph']['matter']['documents'][-1]['superseded']=True
            plan['snapshot_sha256']=plan['orders']['snapshot_sha256']=digest(case)
            self.assertEqual(docket.run(case,plan)['withheld'],1)
        case,matrix = supported()
        self.assertEqual(docket.run(case,envelope(case,[],matrix),watch={})['withheld'],2)

    def test_legacy_service_not_promoted(self):
        case = load_file(ROOT/'workspace-case-synthetic.json')
        result = docket.run(case,envelope(case,[],load_file(ROOT/'workspace-matrix-synthetic.json')))
        self.assertFalse(result['valid'])
        self.assertEqual(result['rows'],[])
        checked = docket.run(case,envelope(case,[],load_file(ROOT/'workspace-matrix-v3.json')))
        self.assertEqual(checked['withheld'],2)
        self.assertNotIn('example.invalid',str(checked))

class SpecialistTests(unittest.TestCase):
    def test_rebound_exceptions(self):
        for code,field,value in [('C11','court_directed_period',True),('C12','extended',True),
                                 ('C13','personal_injury',True),('C14','modifiers',['capacity']),
                                 ('C15','valid_notice',False),('C16','special_period',True)]:
            case,plan = clock(code)
            job = plan['jobs'][0]
            job['request']['facts'][field] = value
            job['scope'] = evidence(case,'UPDATED',docket.scope_record(case,job))
            row = docket.run(case,envelope(case,[job]))['rows'][0]
            self.assertIsNone(row['candidate_date'],code)
            self.assertNotIn('scope evidence mismatch',row['blockers'])

    def test_specialist_risk_and_ambiguity(self):
        for code in ('C11','C12','C13','C14','C15','C16'):
            case,plan = clock(code)
            if code=='C16':
                self.assertIn('immediately',docket.run(case,plan)['rows'][0]['urgent_review'])
            job = plan['jobs'][0]
            case['graph']['events'].append(dict(case['graph']['events'][0],id='T2'))
            view = docket.run(case,envelope(case,[job]))
            if code!='C14':
                self.assertIsNone(view['rows'][0]['candidate_date'])
                continue
            self.assertIsNone(view['limitation_review']['earliest_supplied_risk'])
            other = deepcopy(job)
            other['obligation_id']='SECOND'
            other['request']['trigger_ref']='T2'
            other['request']['facts']['variant']='specialty'
            other['scope']=evidence(case,'SECOND',docket.scope_record(case,other))
            view = docket.run(case,envelope(case,[other,job]))
            self.assertEqual(view['limitation_review']['earliest_supplied_risk'],'2032-10-01')
            self.assertEqual(view['rows'][0]['candidate_date'],'2038-10-01')

    def test_conflicting_specialist_context_even_with_new_note(self):
        for code,field,value in [('C16','court','bankruptcy'),('C12','route','part8'),
                                 ('C13','route','company-charge')]:
            case,plan = clock(code)
            case['graph']['matter'][field]=value
            job = plan['jobs'][0]
            job['scope']=evidence(case,'RECHECK',docket.scope_record(case,job))
            row = docket.run(case,envelope(case,[job]))['rows'][0]
            self.assertIsNone(row['candidate_date'])
            self.assertIn('mismatch',str(row['blockers']))
