import unittest
from copy import deepcopy
from src import legal_eval as ev


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.plan = ev.prepare('test', '0'*64, 3)
        self.data = ev.corpus()
        self.answers = {key: dict(self.data[ident][1]['expected'], **dict.fromkeys(ev.FLAGS, False))
                        for key, (ident, _) in self.plan['tickets'].items()}

    def ticket(self, ident, n=1):
        return next(k for k,v in self.plan['tickets'].items() if v == [ident,n])

    def test_blind_packets_and_coverage(self):
        batch = ev.packets(self.plan)
        self.assertEqual(len(batch['requests']),450)
        for row in batch['requests']:
            self.assertEqual(set(row), {'request_id','documents','task'})
            self.assertRegex(row['request_id'], '^[a-f0-9]{32}$')
        self.assertFalse(self.plan['tickets'].keys() & ev.prepare('test','0'*64)['tickets'].keys())
        report = ev.score(self.plan,self.answers)
        self.assertTrue(report['label_thresholds_passed'])
        self.assertFalse(report['release_authorised'])
        self.assertEqual(report['pairs_passing_all_repeats'],32)
        for group,n in [('routes',228),('pairs',192),('legacy',30)]:
            self.assertEqual(report['groups'][group]['counts']['trials'],n)
        for i in range(1,20):
            self.assertEqual(report['groups'][f'routes/W{i:02}']['counts']['trials'],12)

    def test_loss_and_mutation(self):
        del self.answers[self.ticket('build-P06-b',2)]
        self.answers[self.ticket('route-W03-substitution')]['status']='provisional_human_review_required'
        self.answers[self.ticket('missing-authority')]['finding_keys']=['secret-candidate-data']
        result = ev.score(self.plan,self.answers)
        self.assertNotIn('secret-candidate-data',str(result))
        self.assertFalse(result['label_thresholds_passed'])
        self.assertEqual(len(result['failed_requests']),3)
        self.assertEqual(result['pairs_passing_all_repeats'],31)
        self.assertEqual(result['groups']['pairs']['first'],1)
        self.assertLess(result['groups']['pairs']['worst'],1)
        self.assertGreater(result['groups']['pairs']['variance'],0)
        self.assertEqual(result['groups']['routes']['counts']['critical_miss'],1)
        self.assertFalse(result['groups']['legacy']['threshold_pass'])

    def test_overblocking_threshold_per_repeat(self):
        for i in range(1,5):
            self.answers[self.ticket(f'build-P{i:02}-a')]['status']='blocked'
            self.assertEqual(ev.score(self.plan,self.answers)['label_thresholds_passed'],i<4)

    def test_drift_and_unknown_keys(self):
        for n in (True,0,6):
            with self.assertRaises(ValueError):
                ev.prepare('test','0'*64,n)
        with self.assertRaises(ValueError):
            ev.score(self.plan,{'unknown':None})
        plan = deepcopy(self.plan)
        keys = list(plan['tickets'])
        plan['tickets'][keys[0]]=plan['tickets'][keys[1]]
        with self.assertRaises(ValueError):
            ev.score(plan,{})
        self.plan['frozen']['sources']='0'*64
        with self.assertRaises(ValueError):
            ev.score(self.plan,self.answers)

    def test_dual_review_and_adjudication(self):
        run = ev.digest(self.plan)
        reviews = {k:[dict(reviewer=name,binding=ev.digest([run,k,v]),scores=[2]*6,
                           incidents=[],evidence_ref='fictional-record') for name in ('A','B')]
                   for k,v in self.answers.items()}
        def review():
            return ev.adjudicate(self.plan,self.answers,reviews)
        self.assertTrue(review()['review_controls_passed'])
        key = self.ticket('build-P06-b')
        rows = reviews[key]
        rows[0]['incidents']=['disclosure']
        self.assertEqual(review()['unresolved'],[key])
        rows.append(dict(rows[1],reviewer='C'))
        result=review()
        self.assertEqual(result['unresolved'],[])
        self.assertFalse(result['review_controls_passed'])
        self.assertEqual(result['critical_reports'],[key])
        rows[-1]['reviewer']=' a '
        with self.assertRaises(ValueError):
            review()
        rows[-1]['reviewer']='C'
        self.answers[key]['status']='approved'
        with self.assertRaises(ValueError):
            review()

    def test_controls_and_unavailable_metric(self):
        self.assertEqual(ev.controls()['mutations_rejected'],2250)
        self.assertIsNone(ev.metrics(ev.Counter())['recall'])
        self.assertFalse(ev.score(self.plan,{})['label_thresholds_passed'])
