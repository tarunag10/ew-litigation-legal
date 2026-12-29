"""Evaluate a single fictional review task. No filing or live matter operation."""
import argparse
from datetime import date
import json
from pathlib import Path

from .evidence_anchor import validate_anchor
from .json_input import load_file
from .review_service import digest

REGISTRY = Path(__file__).resolve().parents[1] / 'knowledge/workflows/practice.json'
STAGES = ('intake', 'basis', 'evidence', 'product')
CONTEXT = 'workflow task product matter_id subject actor as_of forum territory authority_version'.split()
REQUIRED = {'schema_version', 'synthetic', *CONTEXT, 'next_review', 'documents', 'reviews', 'risks'}
DOCUMENT = set('id version matter_id status superseded text text_sha256 locations_complete locations '
               'source_base64 source_sha256 source_format subject check_id'.split())
ANCHOR = set('document_id document_version locator quote start end'.split())
REVIEW = {'check_id', 'reviewer', 'basis', 'outcome', 'anchor', 'binding'}


def _require(value):
    if not value:
        raise ValueError('invalid practice workflow')


def _known(value):
    return (isinstance(value, str) and 0 < len(value) <= 500 and value.isprintable()
            and value == value.strip() and value.casefold() not in {'unknown','pending','n/a','unverified','*'})


def _day(value):
    _require(isinstance(value, str) and date.fromisoformat(value).isoformat() == value)
    return value


def plan(workflow):
    data = load_file(REGISTRY)
    _require(data['schema_version'] == 1 and set(data['workflows']) == {f'W{i:02}' for i in range(1, 20)})
    profile = data['workflows'][workflow]
    stages = {'intake': data['intake'], **profile['checks'],
              'product': ['audience', 'product_selection', 'adverse_review', 'enclosures', 'handoff']}
    _require(tuple(stages) == STAGES and all(stages.values()))
    checks = {workflow + '.' + key: stage for stage, ids in stages.items() for key in ids}
    _require(len(checks) == sum(map(len, stages.values())))
    products = profile['products']
    _require(products and len(products) == len(set(products)))
    return dict(profile, checks=checks, workflow=workflow, registry_sha256=digest(data))


def binding(request, review, document, profile):
    """Bind scope, recorded review and original source, independent of other evidence."""
    return digest([profile['registry_sha256'], {k: request[k] for k in CONTEXT},
                   {k: v for k,v in review.items() if k != 'binding'}, document])


def _index(rows, fields, key):
    _require(isinstance(rows, list) and len(rows) <= 128)
    result = {}
    for row in rows:
        _require(isinstance(row, dict) and set(row) == fields and _known(row[key]) and row[key] not in result)
        result[row[key]] = row
    return result


def _check(request, review, documents, profile):
    if review is None:
        return 'missing'
    outcome = review['outcome']
    if outcome in ('unknown', 'adverse', 'contested'):
        return outcome
    _require(outcome == 'supported')
    if not (_known(review['reviewer']) and _known(review['basis'])):
        return 'review_required'
    anchor = review['anchor']
    _require(isinstance(anchor, dict) and set(anchor) == ANCHOR)
    doc = documents.get(anchor['document_id'])
    if not doc:
        return 'missing_document'
    if (doc['subject'] != request['subject'] or doc['matter_id'] != request['matter_id']
            or doc['check_id'] != review['check_id']):
        return 'wrong_scope'
    if (not _known(doc['version']) or doc['locations_complete'] is not True
            or doc['source_format'] != 'text' or not _known(anchor['quote'])
            or type(anchor['start']) is not int or type(anchor['end']) is not int):
        return 'coverage'
    if binding(request, review, doc, profile) != review['binding']:
        return 'stale'
    errors, blocks = validate_anchor(anchor, documents, request['matter_id'])
    if errors or blocks:
        return 'anchor'
    return None


def _run(req):
    _require(isinstance(req, dict) and set(req) == REQUIRED and type(req['schema_version']) is int
             and req['schema_version'] == 1 and req['synthetic'] is True)
    profile = plan(req['workflow'])
    _require(req['task'] in STAGES and req['actor'] in profile['actors'])
    _require(req['territory'] in ('england', 'wales', 'england-and-wales'))
    _require(all(_known(req[k]) for k in ('matter_id','subject','forum','authority_version')))
    if req['task'] == 'product':
        _require(req['product'] in profile['products'])
        _require(req['actor'] in profile.get('product_actors', {}).get(req['product'], profile['actors']))
    else:
        _require(req['product'] is None)
    documents = _index(req['documents'], DOCUMENT, 'id')
    reviews = _index(req['reviews'], REVIEW, 'check_id')
    checks = profile['checks']
    _require(reviews.keys() <= checks.keys())
    _require(isinstance(req['risks'], list) and all(_known(x) for x in req['risks']))
    actions, passed, deferred = [], [], []
    owner = profile['owner']

    def block(key, reason, message):
        actions.append(dict(id=key + '.' + reason, owner=owner, check_id=key, reason=reason,
                            next_action=message, scope=req['subject'], review_by=req['next_review']))

    if _day(req['next_review']) < _day(req['as_of']):
        block(req['workflow'], 'overdue', 'Escalate overdue review and check dates immediately.')
    if req['risks']:
        block(req['workflow'], 'risk', 'Resolve all outstanding risks before proceeding.')
    if req['workflow'] == 'W09' and req['territory'] == 'england-and-wales':
        block('W09.territory_regime', 'unresolved', 'Establish England or Wales for this property.')
    for doc in documents.values():
        review = reviews.get(doc['check_id'])
        if not review or not isinstance(review['anchor'], dict) or review['anchor'].get('document_id') != doc['id']:
            block(req['workflow'], 'unreconciled_document', 'Reconcile unused evidence and competing versions.')
            break
    for key, stage in checks.items():
        review = reviews.get(key)
        if not review and STAGES.index(stage) > STAGES.index(req['task']):
            deferred.append(dict(check_id=key, owner=owner, trigger=stage))
            continue
        problem = _check(req, review, documents, profile)
        if problem:
            name = key.split('.')[1].replace('_', ' ')
            block(key, problem, f'Recheck {name} against current evidence for this subject.')
        else:
            passed.append(dict(check_id=key, document_id=review['anchor']['document_id'],
                               binding=review['binding']))
    # Confirm the review schedule, never perform actions or infer legal approval.
    products = [req['product']] if req['task'] == 'product' and not actions else []
    return dict(valid=True, workflow=req['workflow'], owner=owner, task=req['task'],
                status='blocked' if actions else 'provisional_human_review_required',
                products=products, blockers=[a['id'] for a in actions], actions=actions,
                passed=passed, deferred=deferred, next_review=req['next_review'],
                risk_count=len(req['risks']), adverse_prompt=profile['adverse'],
                snapshot_sha256=digest(req), registry_sha256=profile['registry_sha256'])


def run(request):
    try:
        result = _run(request)
    except (ValueError, TypeError, KeyError, AttributeError, OSError, OverflowError, RecursionError):
        result = dict(valid=False, workflow=None, status='blocked', products=[], actions=[],
                      blockers=['invalid_practice_request'])
    return dict(result, human_review_required=True, decision=None,
                external_action_authorised=False, legal_currency_verified=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    from .version import add_version
    add_version(parser)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--plan')
    group.add_argument('request', nargs='?')
    args = parser.parse_args()
    try:
        if args.plan:
            print(json.dumps(plan(args.plan), indent=2))
            return 0
        result = run(load_file(args.request))
    except (ValueError, TypeError, KeyError, OSError):
        result = run(None)
    print(json.dumps(result, indent=2))
    return 1 if not result['valid'] else 2 if result['status'] == 'blocked' else 0


if __name__ == '__main__':
    raise SystemExit(main())
