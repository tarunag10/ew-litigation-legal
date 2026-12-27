"""Recompute a fictional case's C01-C16 review queue without chaining candidates."""
import argparse
import json
from . import deadlines, order_review, service_matrix
from .evidence_anchor import validate_anchor
from .json_input import load_file
from .review_service import canonical_bytes, digest, review

SPECIALIST = {'C11','C12','C13','C14','C15','C16'}
EVENTS = SPECIALIST | {'C01','C02','C05','C06','C07','C09','C10'}
IDENTITY = ('category','recipient','capacity','obligation_id')
FAILURES = (KeyError,TypeError,ValueError,IndexError,AttributeError,OSError,OverflowError,RecursionError)


def require(ok):
    if not ok:
        raise ValueError('invalid docket')


def token(value):
    return (isinstance(value,str) and 0<len(value)<=100 and value.strip()==value
            and value.isprintable() and value.casefold() not in ('unknown','pending','n/a'))


def scope_record(case,job):
    """Canonical scope note for a separate, exact evidence anchor."""
    matter = case['graph']['matter']
    request = job['request']
    event = next((e for e in case['graph']['events'] if e['id']==request['trigger_ref']),None)
    require(event)
    refs = {ref['document_id'] for ref in event['evidence']}
    inputs = {doc['id']:digest(doc) for doc in matter['documents'] if doc['id'] in refs}
    context = {key:matter[key] for key in ('matter_id','route','court','jurisdiction')}
    return dict(record='clock_scope',matter_id=matter['matter_id'],
                **{key:job[key] for key in IDENTITY},
                binding=digest([context,event,inputs,request]))


def _order_gaps(orders,job):
    gaps = []
    # Ordinary clocks cannot decide which competing act a direction displaces.
    kinds = {'C01':{'filing','service'},'C02':{'service'},'C03':{'service'},'C04':{'service'},
             'C05':{'evidence','filing','service'},'C06':{'filing','service'},
             'C07':{'hearing','service','filing'},'C09':{'hearing','service'},
             'C10':{'hearing','filing','service'}}
    kinds.update(dict.fromkeys(SPECIALIST, {'hearing','filing','service','evidence','disclosure'}))
    for row in orders['rows']:
        if row['state']=='superseded':
            continue
        if row['kind']=='stay':
            gaps.append('stay requires review')
        elif row['recipient']==job['recipient'] and (
                row['obligation_id']==job['obligation_id'] or row['kind']=='other'
                or row['kind'] in kinds[job['category']]):
            gaps.append('compare operative direction '+row['clause_id'])
    return gaps


def _row(mid,job,extra=None):
    row = {k:job[k] for k in IDENTITY}
    row.update(owner=job['owner'],row_id=digest([mid,row,extra]),candidate_date=None,
               candidate_instant=None,office_only_candidate=None,decision=None,
               deadline_certified=False,status='blocked',blockers=[],dependency_sha256=None)
    return row


def _publish(row,result,inputs):
    row['blockers'].extend(result['blockers'] + result.get('errors',[]))
    if not result['valid'] or not result.get('candidate_date'):
        return
    for key in ('candidate_date','candidate_instant','office_only_candidate','rule','source','source_ids',
                'trace','precision','variant','request_sha256','engine_version','watch_sha256'):
        if key in result:
            row[key] = result[key]
    calendar = sorted(d.isoformat() for d in deadlines.civil.HOLIDAYS)
    row['dependency_sha256'] = digest([inputs,result.get('dependency_sha256'),row['candidate_date'],
                                      row['office_only_candidate'],row.get('source_ids'),row.get('watch_sha256'),
                                      row.get('engine_version'), row.get('rule'), row.get('source'),calendar])


def _job(case,register,orders,job,common,watch):
    graph = case['graph']
    matter = graph['matter']
    mid = matter['matter_id']
    require(isinstance(job,dict) and set(job)=={*IDENTITY,'request','owner','scope'})
    require(all(token(job[k]) for k in (*IDENTITY,'owner')))
    category,req = job['category'],job['request']
    require(category in EVENTS|{'C08'} and isinstance(req,dict))
    row = _row(mid,job)
    gaps = row['blockers']
    gaps.extend(common)
    if not any(p['id']==job['recipient'] and p['role']==job['capacity'] for p in graph['parties']):
        gaps.append('recipient capacity mismatch')
    if category=='C08':
        from .order_clock import preview
        require(job['scope'] is None and all(job[k]==req[k] for k in IDENTITY[1:]))
        if not gaps:
            result = preview(case,register,req,watch=watch)
            _publish(row,result,[result.get('dependency_sha256'),job['owner']])
        return row
    gaps.extend(_order_gaps(orders,job))
    require(req['category']==category)
    if category in ('C05','C06') and matter['route']!=('part8' if category=='C05' else 'part7'):
        gaps.append('route does not match response procedure')
    if category in SPECIALIST:
        routes = {'C12':{'company-charge'}, 'C13':{'company-restoration'}}
        if matter['route'] not in routes.get(category,{'part7','part8'}):
            gaps.append('specialist route mismatch')
        if category!='C14' and sum(e['kind']==req['facts']['trigger'] for e in graph['events']) != 1:
            gaps.append('specialist trigger missing or ambiguous')
        if category=='C16':
            if matter['court']!=req['facts'].get('forum'):
                gaps.append('specialist forum mismatch')
            row['urgent_review'] = 'Escalate to a specialist and review urgency immediately regardless of candidate date'
        if category=='C14':
            row['scope_warning'] = 'Single cause illustration only. Review all accrual dates and modifiers.'
    if category=='C02' and req['facts'].get('variant')!='domestic_step':
        gaps.append('external service requires specialist review')
    if (not (category=='C15' and req['facts']['trigger'] in ('termination_date','proposed_start'))
            and req['facts']['trigger'] not in ('hearing','trial','first_cmc','event')
            and req['day']>matter['as_of']):
        gaps.append('completed trigger after review date')
    if req.get('office') is not None:
        gaps.append('separate court office evidence required')
    scope = job['scope']
    if not isinstance(scope,dict) or set(scope)!={'document_id','document_version','locator','start','end','quote'}:
        gaps.append('scope note or boundaries missing')
        return row
    docs = {d['id']:d for d in matter['documents']}
    try:
        expected = canonical_bytes(scope_record(case,job)).decode()
        errors,missing = validate_anchor(scope,docs,mid)
        event = next(e for e in graph['events'] if e['id']==req['trigger_ref'])
        if (errors or missing or scope['quote']!=expected
                or any(ref['document_id']==scope['document_id'] for ref in event['evidence'])):
            gaps.append('scope evidence mismatch')
    except FAILURES:
        gaps.append('scope evidence missing')
    if not gaps:
        result = deadlines.preview(req,case=case,watch=watch)
        _publish(row,result,[job,digest(docs[scope['document_id']])])
    return row


def _attempts(case,matrix,orders,common,watch):
    """Build only from v3 proof. No supplied candidate, deemed day or chain input."""
    checked = service_matrix.validate(case,matrix)
    require(checked['valid'] and matrix['schema_version']==3)
    reqs = {r['id']:r for r in matrix['requirements']}
    attempts = {a['id']:a for a in matrix['attempts']}
    rows = []
    docs = {doc['id']:doc for doc in case['graph']['matter']['documents']}
    for item in checked['rows']:
        q,a = item['requirement_id'],item['attempt_id']
        req = reqs[q]
        attempt = attempts.get(a)
        claim = req['document_class']=='claim_form'
        job = dict(category='C03' if claim else 'C04',obligation_id=q,recipient=req['recipient'],
                   capacity=req['capacity'],owner=req['reviewer'])
        row = _row(matrix['matter_id'],job,a)
        rows.append(row)
        row.update(attempt_id=a,london_step=item['london_step'],actual_receipt=item.get('london_receipt'),
                   step_kind=item.get('step_kind'),source_timestamp=item.get('source_timestamp'),
                   time_zone=item.get('time_zone'))
        gaps = row['blockers']
        gaps.extend([*common,*checked['inventory_gaps'],*item['errors'],*item['blockers'],*_order_gaps(orders,job)])
        if not attempt or not item['london_step'] or item['inventory']!='provisional_human_review_required':
            gaps.append('verified step inventory required')
        if sum(t['requirement_id']==q for t in attempts.values())>1:
            gaps.append('reconcile multiple attempts')
        method = {'email':('sent','electronic_sent'),'personal':('delivered','personal'),
                  'post':('first_class_posted','first_class_post')}.get(req['method'])
        if not method or method[0]!=item.get('step_kind'):
            gaps.append('specific step required')
        if gaps:
            continue
        facts = dict(variant='deemed_claim' if claim else method[1],
                     trigger='relevant_step' if claim else 'service_step',
                     document_class=req['document_class'],territory=req['territory'])
        if not claim and req['method']!='post':
            facts['timestamp'] = attempt['timestamp']
        request = dict(category=job['category'],day=item['london_step'][:10],trigger_ref=a,
                       facts=facts,conflicts=[],exceptions=[],office=None,orders='none_applicable')
        result = deadlines.preview(request,watch=watch)
        result['blockers'] = [x for x in result['blockers'] if x!='no matching case evidence verified']
        result['blockers'].append('check recipient, service validity and operative method independently')
        checks = [r for group,key in [('requirements',q),('attempts',a)]
                  for r in matrix['checks'][group] if r['id']==key]
        # Include document contents even when an unrelated paragraph changes under the same ID.
        refs = [req['basis'],attempt['proof'],attempt['receipt']]
        refs.extend(v for check in checks for v in check.values() if isinstance(v,dict))
        keys = set(req['documents']) | {ref['document_id'] for ref in refs if ref}
        sources = {k:digest(docs[k]) for k in keys}
        _publish(row,result,[req,attempt,checks,request,sources])
    return rows,checked


def run(case,plan,*,watch=None):
    output = dict(valid=False,status='blocked',decision=None,deadline_certified=False,
                  external_action_authorised=False,human_review_required=True,rows=[],errors=[],
                  urgent_dates=None,blockers=['independent legal and evidence review required'])
    try:
        audit = review('case-v2',case)
        require(audit['valid'] and case['graph']['matter'].get('synthetic') is True)
        output['urgent_dates'] = case['instructions']['urgent_dates']
        mid = case['graph']['matter']['matter_id']
        require(isinstance(plan,dict) and set(plan)=={'schema_version','snapshot_sha256','matter_id','jobs','service','orders'})
        require(type(plan['schema_version']) is int and plan['schema_version']==1 and plan['matter_id']==mid
                and plan['snapshot_sha256']==digest(case) and isinstance(plan['jobs'],list)
                and len(plan['jobs'])<=100 and (plan['jobs'] or plan['service'] is not None))
        register = plan['orders']
        orders = order_review.review(case,register)
        require(orders['valid'])
        common = list(audit['blockers'])
        if orders['scope_untrusted']:
            common.append('confirm completeness and scope of order transcriptions')
        if set(register['expected_order_ids'])!={order['id'] for order in register['orders']}:
            common.append('order inventory incomplete')
        if any(r['kind']=='stay' and r['state']!='superseded' for r in orders['rows']):
            common.append('review stay before calculation')
        rows = [_job(case,register,orders,j,common,watch) for j in plan['jobs']]
        risks = [r for r in rows if r['category']=='C14']
        if risks:
            triggers = {e['id'] for e in case['graph']['events'] if e['kind']=='accrual'}
            covered = {j['request']['trigger_ref'] for j in plan['jobs'] if j['category']=='C14'}
            complete = triggers==covered and all(r['candidate_date'] for r in risks)
            output['limitation_review'] = dict(
                unexamined_events=sorted(triggers-covered),
                earliest_supplied_risk=min(r['candidate_date'] for r in risks) if complete else None,
                expiry_certified=False)
            if not complete:
                output['blockers'].append('incomplete limitation comparison: escalate immediately')
        output['blockers'].extend(orders['blockers'])
        if plan['service'] is not None:
            service_rows,inventory = _attempts(case,plan['service'],orders,common,watch)
            rows.extend(service_rows)
            output['blockers'].extend(inventory['blockers'])
        require(len({r['row_id'] for r in rows})==len(rows))
        today = case['graph']['matter']['as_of']
        for row in rows:
            day = row['candidate_date']
            row['timing'] = ('withheld' if day is None else 'past' if day<today
                             else 'today' if day==today else 'upcoming')
            if row['timing'] in ('past','today'):
                row['blockers'].append('candidate date reached or passed: escalate immediately')
        output.update(valid=True,matter_id=mid,snapshot_sha256=digest(case),plan_sha256=digest(plan),
                      rows=rows,withheld=sum(r['candidate_date'] is None for r in rows))
        output['blockers'] = sorted(set(output['blockers']+common))
    except FAILURES:
        output['errors'].append('invalid evidence, order register, matrix or clock plan')
    return dict(output,docket_sha256=digest(output))


def changes(before,after):
    """Compare two recomputed reports. Never use saved candidate dates as inputs."""
    require(before['valid'] and after['valid'] and before['matter_id']==after['matter_id'])
    old,new = [{r['row_id']:r for r in view['rows']} for view in (before,after)]
    result = []
    for key in sorted(old.keys()|new.keys()):
        if key not in new:
            state='removed'
        elif key not in old:
            state='added'
        elif new[key]['candidate_date'] is None:
            state='withheld'
        elif old[key]['dependency_sha256']!=new[key]['dependency_sha256']:
            state='recalculated'
        else:
            state='unchanged'
        result.append(dict(row_id=key,change=state,prior_dependency=old.get(key,{}).get('dependency_sha256'),
                           current_dependency=new.get(key,{}).get('dependency_sha256')))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    from .version import add_version
    add_version(parser)
    parser.add_argument('case')
    parser.add_argument('plan')
    parser.add_argument('--watch')
    args = parser.parse_args()
    try:
        watch = None
        if args.watch:
            from .source_watch_engine import load_state
            watch = load_state(args.watch,{r['id']:r['url'] for r in deadlines.sources()})
        result = run(load_file(args.case),load_file(args.plan),watch=watch)
    except FAILURES:
        result = run(None,None)
    print(json.dumps(result,indent=2))
    return 2 if result['valid'] else 1


if __name__=='__main__':
    raise SystemExit(main())
