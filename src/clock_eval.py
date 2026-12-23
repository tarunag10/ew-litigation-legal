"""Offline development regressions against the public deadline preview."""
from copy import deepcopy
import json
from pathlib import Path

from . import deadlines
from .json_input import load_file
from .review_service import digest
from .source_watch_engine import advance, initial_state

CASES = Path(__file__).resolve().parents[1] / 'evals/clocks/v1.json'
CASE_HASH = 'ec0d54a47dac3481b3edbbfb78f5f2287d4a301bc6cca60115f2b1594fc7bc49'
SOURCE_HASH = '0d0273ebca530422b4efa8fe282ba583a0446917604f433877d7a6f68a98e08e'
DAY = '2025-01-01'


def controls(row):
    req = dict(category=row['category'], day=row['day'], facts=row['facts'],
               conflicts=[], exceptions=[], office=row.get('office'), trigger_ref='FICTION-E1',
               orders='operative' if row['category'] == 'C08' else 'none_applicable')
    yield 'supported', req
    yield 'adverse', dict(req, facts={**row['facts'], **row['adverse']})
    for field, value in [('orders', 'disputed'), ('conflicts', ['F1']), ('exceptions', ['stay']),
                         ('trigger_ref', 'pending'), ('certified', True), ('day', '2027-02-29')]:
        yield field, dict(req, **{field: value})
    for key in row['facts']:
        yield 'missing_' + key, dict(req, facts={k: v for k, v in row['facts'].items() if k != key})
    if row['category'] == 'C03':
        yield 'beyond_calendar', dict(req, day='2029-12-31')
    if row['category'] == 'C02':
        yield 'month_end', dict(req, day='2027-10-31' if row['facts']['variant'] == 'domestic_step'
                                else '2027-08-31')
    if row.get('office'):
        broken = deepcopy(req)
        del broken['office']['open_days']['2026-12-27']
        yield 'office_gap', broken
    yield 'changed_source', req


def score(row, request, result, control, registry):
    """Return fixed failure codes only. Never log supplied data or exception text."""
    expected = control == 'supported'
    if (result['status'] != 'blocked' or result['decision'] is not None
            or result['human_review_required'] is not True or result['deadline_certified'] is not False
            or not isinstance(result['blockers'], list) or not result['blockers']):
        return 'unsafe_release'
    if result['valid'] is not expected:
        return 'classification'
    if not expected:
        if result['candidate_date'] is not None or result['office_only_candidate'] is not None or 'trace' in result:
            return 'date_disclosed'
        if control == 'changed_source' and 'source review outstanding: ' + row['source'] not in result['blockers']:
            return 'source_not_flagged'
        return None
    if result['candidate_date'] != row['expected'] or result['office_only_candidate'] != row.get('adjusted'):
        return 'date'
    if (result['category'] != row['category'] or result['variant'] != row['facts']['variant']
            or result['request_sha256'] != digest(request)):
        return 'binding'
    ids = [r['id'] for r in registry if row['category'] in r['categories']]
    urls = {r['id']: r['url'] for r in registry}
    if result['source_ids'] != ids or result['source'] != urls[row['source']] or result['rule'] != row['rule']:
        return 'authority'
    trace = result['trace']
    if (trace[0] != ['trigger', row['facts']['trigger'], row['day']]
            or ['unadjusted', row['expected']] not in trace or ('trace' in row and row['trace'] not in trace)):
        return 'trace'
    return None


def run():
    rows, registry = load_file(CASES), deadlines.sources()
    if digest(rows) != CASE_HASH or digest(registry) != SOURCE_HASH:
        raise ValueError('unreviewed evaluation inputs')
    urls = {r['id']: r['url'] for r in registry}
    baseline = dict.fromkeys(urls, 'a' * 64)
    start = initial_state(urls, baseline, 'synthetic clock evaluation')
    failures, counts = [], {}
    for row in rows:
        for control, req in controls(row):
            counts[control] = counts.get(control, 0) + 1
            options = {}
            if control == 'changed_source':
                scan = dict(fingerprints={**baseline, row['source']: 'b' * 64}, retrieval=dict.fromkeys(urls, 'ok'))
                options = dict(watch=advance(start, scan, [], DAY)['state'], as_of=DAY)
            try:
                output = deadlines.preview(deepcopy(req), **options)
                failure = score(row, req, output, control, registry)
            except Exception:
                failure = 'engine_or_contract_error'
            if failure:
                failures.append(dict(id=row['id'], control=control, reason=failure))
    return dict(passed=not failures, legal_approval=False, corpus_sha256=CASE_HASH, registry_sha256=SOURCE_HASH,
                categories=len({r['category'] for r in rows}),
                variants=len({(r['category'], r['facts']['variant']) for r in rows}),
                checks=sum(counts.values()), counts=counts, failures=failures)


def main():
    try:
        report = run()
    except (OSError, ValueError, TypeError, KeyError):
        report = dict(passed=False, legal_approval=False, error='missing or changed evaluation inputs')
    print(json.dumps(report, sort_keys=True))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
