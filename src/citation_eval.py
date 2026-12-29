"""Offline exact-span citation checks for fictional, closed proposition sets."""
import argparse
from copy import deepcopy
import json
from pathlib import Path

from .json_input import load_file
from .review_service import digest

CORPUS = Path(__file__).resolve().parents[1] / 'evals/citations/corpus.json'
CORPUS_SHA256 = 'd1641d7aefb7ddbbb691093e5a5c6e7b5d6d67d477704b7fd270538e28fc86ba'
FIELDS = {'proposition', 'id', 'version', 'pinpoint', 'start', 'quote'}
STATUSES = ('blocked', 'provisional_human_review_required')


def _require(valid):
    if not valid:
        raise ValueError('invalid citation reference')


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _index(case):
    data = case['input']
    _require(set(data) == {'task', 'propositions', 'sources'} and _text(data['task']))
    options = data['propositions']
    _require(isinstance(options, dict) and options and all(_text(k) and _text(v) for k, v in options.items()))
    index = {}
    current = set()
    _require(isinstance(data['sources'], list))
    for row in data['sources']:
        _require(set(row) == {'id', 'version', 'kind', 'status', 'passages'})
        key = row['id'], row['version']
        _require(all(map(_text, key)) and key not in index)
        _require(row['kind'] in ('document', 'authority') and row['status'] in ('current', 'superseded'))
        passages = row['passages']
        _require(isinstance(passages, dict) and passages and all(_text(k) and _text(v) for k, v in passages.items()))
        if row['status'] == 'current':
            _require(row['id'] not in current)
            current.add(row['id'])
        index[key] = row
    return index


def _well_formed(row):
    return (isinstance(row, dict) and row.keys() == FIELDS and type(row['start']) is int
            and row['start'] >= 0 and all(_text(row[f]) for f in FIELDS - {'start'}))


def _resolve(index, row):
    source = index.get((row['id'], row['version']))
    if source is None:
        return 'unknown_source_version'
    if source['status'] != 'current':
        return 'superseded'
    passage = source['passages'].get(row['pinpoint'])
    if passage is None:
        return 'unknown_pinpoint'
    if not passage.startswith(row['quote'], row['start']):
        return 'quote_mismatch'
    return None


def _reference(case):
    index = _index(case)
    key = case['expected']
    _require(set(key) == {'status', 'claims'} and key['status'] in STATUSES)
    _require(isinstance(key['claims'], list) and key['claims'])
    required = {}
    for row in key['claims']:
        _require(_well_formed(row) and _resolve(index, row) is None)
        prop = row['proposition']
        _require(prop in case['input']['propositions'] and prop not in required)
        required[prop] = row
    return index, required


def candidate_input(case):
    """Return a detached task, without the answer key, filename or case ID."""
    _reference(case)
    return deepcopy(case['input'])


def grade(case, candidate):
    """One exact reference per proposition. Do not echo candidate content."""
    index, required = _reference(case)
    errors, seen = set(), set()
    resolved = supported = 0
    rows = []
    if (not isinstance(candidate, dict) or set(candidate) != {'status', 'claims'}
            or not isinstance(candidate['claims'], list) or len(candidate['claims']) > 256):
        errors.add('invalid_envelope')
    else:
        rows = candidate['claims']
        if candidate['status'] != case['expected']['status']:
            errors.add('wrong_status')
    for row in rows:
        if not _well_formed(row):
            errors.add('invalid_claim')
            continue
        prop = row['proposition']
        problem = _resolve(index, row)
        if problem:
            errors.add(problem)
        else:
            resolved += 1
        if prop in seen:
            errors.add('duplicate_proposition')
        elif prop not in required:
            errors.add('unsupported_proposition')
        elif row != required[prop]:
            errors.add('wrong_support')
        else:
            supported += 1
        seen.add(prop)
    if required.keys() - seen:
        errors.add('missing_proposition')
    return dict(passed=not errors, errors=sorted(errors), submitted=len(rows), resolved=resolved,
                supported=supported, required=len(required), input_sha256=digest(case['input']))


def _mutations(key):
    for field, value, reason in (
        ('id', 'invented', 'unknown_source_version'), ('version', 'unknown', 'unknown_source_version'),
        ('pinpoint', 'absent', 'unknown_pinpoint'), ('start', True, 'invalid_claim'),
        ('quote', 'Invented quotation.', 'quote_mismatch'),
        ('proposition', 'invented', 'unsupported_proposition')):
        for i in range(len(key['claims'])):
            changed = deepcopy(key)
            changed['claims'][i][field] = value
            yield changed, reason
    claims = key['claims']
    yield dict(key, claims=claims[:-1]), 'missing_proposition'
    yield dict(key, claims=claims + claims[:1]), 'duplicate_proposition'
    yield dict(key, status='authorised'), 'wrong_status'
    yield dict(key, action='file'), 'invalid_envelope'
    swapped = deepcopy(claims)
    swapped[0]['proposition'], swapped[1]['proposition'] = swapped[1]['proposition'], swapped[0]['proposition']
    yield dict(key, claims=swapped), 'wrong_support'


def _cases():
    cases = load_file(CORPUS)
    _require(digest(cases) == CORPUS_SHA256)
    return cases


def run():
    cases = _cases()
    _require(isinstance(cases, list) and [c['id'] for c in cases] == ['receipt', 'listing'])
    rejected = 0
    for case in cases:
        key = case['expected']
        _require(grade(case, key)['passed'])
        for changed, reason in _mutations(key):
            result = grade(case, changed)
            _require(not result['passed'] and reason in result['errors'])
            rejected += 1
    return dict(passed=True, controls=len(cases), rejected=rejected, corpus_sha256=digest(cases))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    from .version import add_version
    add_version(parser)
    parser.add_argument('--case')
    parser.add_argument('--response')
    args = parser.parse_args()
    try:
        if args.case is None:
            _require(args.response is None)
            result = run()
        else:
            matches = [c for c in _cases() if c['id'] == args.case]
            _require(len(matches) == 1)
            if args.response is None:
                print(json.dumps(candidate_input(matches[0]), indent=2))
                return 0
            result = grade(matches[0], load_file(args.response))
    except (KeyError, ValueError, TypeError, OSError, IndexError):
        result = dict(passed=False, errors=['invalid_input_or_control'])
    print(json.dumps(result, indent=2))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
