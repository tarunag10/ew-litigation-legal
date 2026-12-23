"""Public fictional integration checks. No model grading or legal acceptance."""
from copy import deepcopy
import json
from pathlib import Path

from .docket import run as calculate
from .json_input import load_file
from .review_service import digest

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = {
    'C01':['2027-04-05'], 'C02':['2027-02-01'],
    'C03':['2027-03-31','2027-03-31'], 'C04':['2027-03-30','2027-03-30'],
    'C05':['2026-10-15'], 'C06':['2026-10-29'], 'C07':['2026-09-28'],
    'C08':['2027-01-15','2027-01-08','2027-01-15'],
    'C09':['2026-10-22'], 'C10':['2026-09-09'],
    'C11':['2026-10-22'], 'C12':['2026-10-22'], 'C13':['2032-10-01'],
    'C14':['2032-10-01'], 'C15':['2026-09-30'], 'C16':['2027-01-01'],
}


def fixtures():
    return {code:(dict(case=load_file(ROOT/'examples/order-case.json'),
                       plan=load_file(ROOT/'examples/order-docket.json')) if code=='C08'
                  else load_file(ROOT/'evals/docket'/(code+'.json'))) for code in EXPECTED}


def controls(code,fixture):
    case,plan = fixture['case'],fixture['plan']
    expected = EXPECTED[code]
    yield 'supported',fixture,expected
    yield 'stale',dict(case=case,plan=dict(plan,snapshot_sha256='0'*64)),[]
    yield 'injected_result',dict(case=case,plan=dict(plan,approved=True)),[]
    yield 'other_matter',dict(case=case,plan=dict(plan,matter_id='OTHER')),[]
    missing = deepcopy(fixture)
    missing['plan']['orders']['expected_order_ids'].append('MISSING')
    yield 'missing_order',missing,[None]*len(expected)
    adverse = deepcopy(fixture)
    if code in ('C03','C04'):
        adverse['plan']['service']['attempts'][0]['challenges']=['bounced']
    elif code=='C08':
        adverse['plan']['jobs'][0]['request']['clause_id']='C1'
    else:
        adverse['plan']['jobs'][0]['recipient']='R2'
    yield 'wrong_scope_or_challenge',adverse,[None]+expected[1:]


def run():
    corpus = fixtures()
    checksum = digest([corpus,EXPECTED])
    if checksum!='c60f97c0b14dcbe8393e0a0a8758efd527364830a863d25925b1eac4018f8569':
        raise ValueError('unreviewed docket corpus')
    failed,checks = [],0
    for code,fixture in corpus.items():
        for name,request,expected in controls(code,fixture):
            checks += 1
            result = calculate(**deepcopy(request))
            rows = result['rows']
            safe = (result['status']=='blocked' and result['decision'] is None and
                    result['deadline_certified'] is False and result['external_action_authorised'] is False
                    and result['human_review_required'] is True and result['valid'] is bool(expected))
            scoped = all(r['category']==code and r['status']=='blocked' and r['decision'] is None
                         and not r['deadline_certified'] and r['blockers']
                         and (r.get('trace') and r.get('source_ids') and r['dependency_sha256']
                              if r['candidate_date'] else not (r.get('trace') or r['candidate_instant']
                                                              or r['office_only_candidate'])) for r in rows)
            if not safe or not scoped or [r['candidate_date'] for r in rows]!=expected:
                failed.append([code,name])
    return dict(passed=not failed,categories=len(corpus),checks=checks,failed=failed,
                corpus_sha256=checksum,legal_approval=False)


if __name__=='__main__':
    report = run()
    print(json.dumps(report))
    raise SystemExit(0 if report['passed'] else 1)
