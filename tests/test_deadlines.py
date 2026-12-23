"""Independent, synthetic vectors for the public preview boundary."""
import json
from pathlib import Path
import unittest

from src.deadlines import CATEGORIES, preview, sources

EXAMPLES = Path(__file__).resolve().parents[1] / 'examples'
EXPECTED = {
    'C01': '2027-04-05', 'C02': '2027-02-01', 'C03': '2027-03-31', 'C04': '2027-03-30',
    'C05': '2026-10-15', 'C06': '2026-10-29', 'C07': '2026-09-28', 'C08': '2026-10-15',
    'C09': '2026-10-22', 'C10': '2026-09-09', 'C11': '2026-10-22', 'C12': '2026-10-22',
    'C13': '2032-10-01', 'C14': '2032-10-01', 'C15': '2026-09-30', 'C16': '2027-01-01',
}


def fixture(code, **facts):
    request = json.loads((EXAMPLES / 'deadlines' / f'{code}.json').read_text())
    request['facts'].update(facts)
    return request


class DeadlineTests(unittest.TestCase):
    def check(self, request, expected=None, **options):
        result = preview(request, **options)
        self.assertEqual(result['valid'], expected is not None, (request, result))
        self.assertEqual(result['candidate_date'], expected)
        self.assertEqual(result['status'], 'blocked')
        self.assertIsNone(result['decision'])
        self.assertIs(result['deadline_certified'], False)
        self.assertIs(result['human_review_required'], True)
        self.assertTrue(result['blockers'])
        if expected is None:
            self.assertIsNone(result['office_only_candidate'])
        return result

    def test_examples(self):
        self.assertEqual(set(CATEGORIES), set(EXPECTED))
        registry = {r['id']: r['url'] for r in sources()}
        for code, expected in EXPECTED.items():
            with self.subTest(code=code):
                request = fixture(code)
                r = self.check(request, expected)
                self.assertEqual(r['category'], code)
                self.assertTrue(r['rule'])
                self.assertIn(r['source'], [registry[k] for k in r['source_ids']])
                self.assertIn(['unadjusted', expected], r['trace'])
                self.assertIsNone(r['office_only_candidate'])
                self.assertEqual(preview(request), r)
                changed = self.check(dict(request, trigger_ref='FICTIONAL-E2'), expected)
                self.assertNotEqual(changed['request_sha256'], r['request_sha256'])

    def test_reject_incomplete_or_ambiguous(self):
        for code in EXPECTED:
            good = fixture(code)
            for field in good:
                self.check({k: v for k, v in good.items() if k != field})
            for field in good['facts']:
                self.check(dict(good, facts={k: v for k, v in good['facts'].items() if k != field}))
            for fields in [dict(orders='unknown'), dict(exceptions=['extension']), dict(conflicts=['other']),
                           dict(trigger_ref='pending'), dict(deadline_certified=True), dict(day='2027-02-29'),
                           dict(day='20261001'), dict(day=None), dict(category='C17')]:
                self.check(dict(good, **fields))
            for fields in [dict(variant='unknown'), dict(trigger='unknown'), dict(ignore=True)]:
                self.check(fixture(code, **fields))
        for bad in [None, [], {}, 'clock']:
            self.check(bad)

    def test_direction_and_holidays(self):
        result = self.check(fixture('C01'), '2027-04-05')
        self.assertIn(['2027-03-26', 'holiday'], result['trace'])
        self.assertIn(['2027-03-29', 'holiday'], result['trace'])
        self.check(fixture('C01', days=6), '2027-03-31')
        self.check(fixture('C01', days=6, exclude_event=True), '2027-04-01')
        self.check(fixture('C01', direction='backward', exclude_event=True), '2027-03-17')
        self.check(fixture('C01', direction='backward'))
        for n in (0, True, 2.0, '3', 3661, -1):
            self.check(fixture('C01', days=n))
        for code in ('C01', 'C03'):
            for day in ('2025-12-31', '2029-12-31'):
                self.check(dict(fixture(code), day=day))
        for variant in ('disclosure', 'expert', 'trial', 'directions'):
            self.check(fixture('C08', variant=variant), '2026-10-15')
        self.check(dict(fixture('C08'), orders='none_applicable'))

    def test_service(self):
        self.check(fixture('C02', variant='service_out'), '2027-04-01')
        self.check(fixture('C02', extension=True))
        self.check(dict(fixture('C02'), day='2026-10-31'))
        self.check(dict(fixture('C02'), day='9999-12-31'))
        self.check(fixture('C03', document_class='other'))
        self.check(fixture('C04', document_class='claim_form'))
        for variant in ('first_class_post', 'document_exchange'):
            request = fixture('C04', variant=variant)
            self.check(request)
            del request['facts']['timestamp']
            self.check(request, '2027-03-30')
            # Friday posting, second calendar day Sunday, adjusted to Monday.
            self.check(dict(request, day='2027-07-02'), '2027-07-05')
        for variant in ('personal', 'permitted_address', 'fax_completed', 'electronic_sent'):
            for stamp, expected in [
                ('2027-03-25T16:29:59Z', '2027-03-25'),
                ('2027-03-25T16:30:00Z', '2027-03-30'),
                ('2027-03-25T16:30:01Z', '2027-03-30'),
                ('2027-03-26T09:00:00Z', '2027-03-30'),
                ('2027-07-02T15:29:59Z', '2027-07-02'),
                ('2027-07-02T15:30:00Z', '2027-07-05'),
                ('2027-07-02T16:30:00+01:00', '2027-07-05'),
                ('2027-07-03T09:00:00Z', '2027-07-05'),
                ('2027-07-02T23:30:00Z', None),
                ('2027-07-02T10:00:00', None),
            ]:
                request = fixture('C04', variant=variant, timestamp=stamp)
                self.check(dict(request, day=stamp[:10]), expected)

    def test_procedural_variants_from_october_first(self):
        for code, variant, trigger, expected in [
            ('C05', 'claimant_evidence', 'claim_filed', '2026-10-01'),
            ('C05', 'defendant_evidence', 'ack_filed', '2026-10-01'),
            ('C05', 'jurisdiction_no_application', 'ack_filed', '2026-10-15'),
            ('C05', 'reply', 'defendant_evidence_served', '2026-10-15'),
            ('C06', 'ack_following_particulars', 'particulars_served', '2026-10-15'),
            ('C06', 'ack_with_claim', 'claim_served', '2026-10-15'),
            ('C06', 'defence_without_ack', 'particulars_served', '2026-10-15'),
            ('C06', 'ordinary_additional_claim', 'additional_claim_issued', '2026-10-15'),
            ('C07', 'without_notice_set_aside', 'order_served', '2026-10-08'),
            ('C07', 'no_representations', 'order_served', '2026-10-08'),
            ('C09', 'clarification_request', 'offer_made', '2026-10-08'),
            ('C09', 'clarification_response', 'request_received', '2026-10-08'),
            ('C09', 'single_sum_payment', 'acceptance', '2026-10-15'),
            ('C10', 'discussion_report', 'first_cmc', '2026-09-23'),
            ('C10', 'commence_assessment', 'judgment', '2027-01-01'),
            ('C10', 'points_of_dispute', 'commencement_served', '2026-10-22'),
            ('C10', 'reply_to_points', 'points_served', '2026-10-22'),
            ('C10', 'request_hearing', 'commencement_period_expired', '2027-01-01'),
            ('C10', 'challenge_provisional', 'notice_received', '2026-10-22'),
            ('C11', 'appellant_serve', 'notice_sealed', '2026-10-15'),
            ('C11', 'respondent_permission_below', 'appellant_notice_served', '2026-10-15'),
            ('C11', 'respondent_permission_above', 'permission_notification_served', '2026-10-15'),
            ('C11', 'respondent_combined_hearing', 'combined_notification_served', '2026-10-15'),
            ('C11', 'respondent_serve', 'respondent_notice_filed', '2026-10-08'),
        ]:
            with self.subTest(variant=variant):
                facts = dict(variant=variant, trigger=trigger)
                if code == 'C05':
                    facts.update(jurisdiction_contested=variant == 'jurisdiction_no_application')
                if code == 'C11':
                    facts.update(special_route=False, court_directed_period=False)
                if variant == 'ordinary_additional_claim':
                    facts.update(permission_required=False, contribution_or_counterclaim=False)
                request = dict(fixture(code), day='2026-10-01', facts=facts)
                self.check(request, expected)
                for field, value in facts.items():
                    if type(value) is bool:
                        self.check(dict(request, facts={**facts, field: not value}))

    def test_scope(self):
        self.check(fixture('C05', jurisdiction_contested=True))
        self.check(fixture('C09', specified_days=20))
        self.check(fixture('C09', trial='2026-10-22'))
        self.check(fixture('C09', trial='2026-12-01', specified_days=28), '2026-10-29')
        self.check(fixture('C10', represented=False))
        self.check(fixture('C10', dq_budget=True))
        self.check(fixture('C11', special_route=True))
        self.check(fixture('C11', court_directed_period=True))

    def test_office_evidence_only_adjusts_filing(self):
        days = {f'2026-12-{n}': n == 29 for n in range(25, 30)}
        office = dict(act='court_office', evidence_ref='FICTIONAL-OPEN', open_days=days)
        request = dict(fixture('C05'), day='2026-12-11', office=office)
        result = self.check(request, '2026-12-25')
        self.assertEqual(result['office_only_candidate'], '2026-12-29')
        self.check(dict(request, office=dict(office, evidence_ref='')))
        self.check(dict(fixture('C03'), office=office, day='2026-12-23'))
        self.check(dict(fixture('C11', variant='appellant_serve', trigger='notice_sealed'),
                        day='2026-12-11', office=office))
        days['2026-12-27'] = 0
        self.check(request)
        del days['2026-12-27']
        self.check(request)

    def test_linked_case(self):
        case = json.loads((EXAMPLES / 'case-v2-synthetic.json').read_text())
        request = dict(fixture('C07'), trigger_ref='E1', day='2027-01-15')
        self.check(request, case=case)
        case['instructions'] = dict.fromkeys(case['instructions'], 'fictional')
        case['instructions'].update(as_of_instant='2026-12-12T10:00:00Z', alternative_routes=[], urgent_dates=[])
        result = self.check(request, '2027-01-11', case=case)
        self.assertIn('case_sha256', [s[0] for s in result['trace']])
        self.check(dict(request, day='2027-01-14'), case=case)
        self.check(dict(request, trigger_ref='E2'), case=case)
        self.check(dict(fixture('C06'), trigger_ref='E1', day='2027-01-15'), case=case)

    def test_express_order_and_agreement(self):
        facts = dict(variant='fixed_time', trigger='order', timestamp='2026-10-15T15:00:00Z',
                     milestone='witness', clause_ref='fictional-para-3')
        request = dict(fixture('C08'), facts=facts)
        result = self.check(request, '2026-10-15')
        self.assertIn(['London', '2026-10-15T16:00:00+01:00', 'express order time'], result['trace'])
        self.check(dict(request, facts=dict(facts, timestamp='2026-10-15T16:00:00')))
        defence = fixture('C06', variant='agreed_defence', ack_filed=True, agreed_days=28,
                          agreement_ref='fictional', court_notified_in_writing=True)
        self.check(defence, '2026-11-26')
        for change in (dict(agreed_days=29), dict(court_notified_in_writing=False), dict(ack_filed=1)):
            self.check(dict(defence, facts={**defence['facts'], **change}))

    def test_withdrawal_before_trial(self):
        facts = dict(variant='withdrawal_application', trigger='acceptance_notice',
                     withdrawal_served='2026-09-30', period_end='2026-10-03', trial='2026-10-06')
        request = dict(fixture('C09'), facts=facts)
        self.check(request, '2026-10-05')
        self.check(dict(request, facts=dict(facts, trial='not_listed')), '2026-10-08')
        self.check(dict(request, facts=dict(facts, withdrawal_served='2026-10-01')))

    def test_watch_cannot_grant_approval(self):
        from src.source_watch_engine import advance, initial_state
        urls = {r['id']: r['url'] for r in sources()}
        base = dict.fromkeys(urls, 'a'*64)
        initial = initial_state(urls, base, 'fictional')
        when = '2026-12-23'

        def scan(**updates):
            return advance(initial, dict(fingerprints={**base, **updates},
                                         retrieval=dict.fromkeys(urls, 'ok')), [], when)['state']

        request = fixture('C03')
        self.check(request, EXPECTED['C03'], watch=scan(), as_of=when)
        self.check(request, EXPECTED['C03'], watch=scan(CPR8='b'*64), as_of=when)
        self.check(request, watch=scan(CPR6='b'*64), as_of=when)
        self.check(request, watch=scan(), as_of='2026-12-24')
        self.check(request, watch=initial, as_of=when)

    def test_monitor_follows_current_insolvency_publication(self):
        urls = [row['url'] for row in sources() if 'C16' in row['categories']]
        self.assertIn('https://www.legislation.gov.uk/uksi/2016/1024/rule/10.4/data.html', urls)
        self.check(fixture('C03'), as_of='2026-12-23')
