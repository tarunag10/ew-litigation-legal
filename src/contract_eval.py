"""Deterministic offline contract controls for the public JSON, source-watch and CLI boundaries."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

from .github_review_issue import section
from .json_input import load_bytes, load_file
from .review_service import digest
from .source_review_queue import build_queue
from .source_watch import compare
from .version import add_version

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / 'evals' / 'contracts' / 'v1.json'
CORPUS_SHA256 = '7dd9ebb7091fb3a75467e2adfc1c89faaa12350e77421c24314e700b6d7dc275'


def _load():
    global CASES
    raw = load_file(CORPUS)
    if not isinstance(raw, dict) or set(raw) != {'schema_version', 'description', 'cases'}:
        raise ValueError('invalid contract corpus envelope')
    cases = raw['cases']
    if not isinstance(cases, list) or not cases:
        raise ValueError('contract corpus requires cases')
    bad = [c for c in cases if not isinstance(c, dict) or not isinstance(c.get('id'), str) or not c['id']]
    if bad or len({c['id'] for c in cases}) != len(cases):
        raise ValueError('invalid or duplicate contract case id')
    if digest(raw) != CORPUS_SHA256:
        raise ValueError('unreviewed contract corpus')
    return raw


def _case_id(value):
    return value if isinstance(value, str) else 'unknown'


def _rejected(case, exc):
    error = case.get('error')
    return isinstance(error, str) and error in str(exc)


def check(case):
    """Run one fixture case and return (passed, detail)."""
    kind = case.get('kind')
    if kind == 'reject_json':
        try:
            load_bytes(case['text'].encode('utf-8'))
        except ValueError as exc:
            return _rejected(case, exc), 'json error text'
        return False, 'invalid JSON was accepted'
    if kind == 'reject_bytes':
        try:
            load_bytes(case['text'])
        except ValueError as exc:
            return _rejected(case, exc), 'json bytes error text'
        return False, 'non-bytes input was accepted'
    if kind in ('reject_compare', 'accept_compare'):
        try:
            rows = compare(case['previous'], case['current'])
        except ValueError as exc:
            return kind == 'reject_compare' and _rejected(case, exc), 'compare rejection'
        if kind == 'reject_compare':
            return False, 'invalid fingerprints accepted'
        actual = [{'id': r['id'], 'status': r['status']} for r in rows]
        return actual == case['expected'], 'compare rows'
    if kind in ('reject_section', 'accept_section'):
        try:
            text = section([case['item']])
        except ValueError as exc:
            return kind == 'reject_section' and _rejected(case, exc), 'section rejection'
        if kind == 'reject_section':
            return False, 'invalid queue item accepted'
        return all(part in text for part in case['contains']), 'section rendering'
    if kind in ('reject_queue', 'accept_queue'):
        try:
            rows = build_queue(case['report'], case['registry'], case['retrieval'])
        except ValueError as exc:
            return kind == 'reject_queue' and _rejected(case, exc), 'queue rejection'
        if kind == 'reject_queue':
            return False, 'invalid queue input accepted'
        actual = [{'source_id': r['source_id'], 'status': r['status']} for r in rows]
        return actual == case['expected'], 'queue rows'
    if kind == 'cli':
        args = [sys.executable, '-m', case['module'], *case.get('args', [])]
        run = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, timeout=60)
        if run.returncode != case['exit_code']:
            return False, 'exit code'
        if 'json_fields' in case:
            try:
                data = json.loads(run.stdout)
            except ValueError:
                return False, 'cli JSON output'
            return all(data.get(k) == v for k, v in case['json_fields'].items()), 'cli JSON fields'
        if 'status' in case:
            try:
                data = json.loads(run.stdout)
            except ValueError:
                return False, 'cli JSON status'
            return data.get('status') == case['status'] and data.get('decision') is None, 'cli status'
        return True, 'cli'
    raise ValueError('unsupported contract case kind: ' + str(kind))


def run():
    raw = _load()
    cases = raw['cases']
    failures = []
    for case in cases:
        try:
            passed, detail = check(case)
        except (KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError):
            passed, detail = False, 'invalid case or runner error'
        if not passed:
            failures.append({'id': _case_id(case.get('id')), 'detail': detail})
    return dict(passed=not failures, controls=len(cases), failures=failures,
                corpus_sha256=digest(raw), legal_approval=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_version(parser)
    parser.parse_args()
    try:
        report = run()
    except (OSError, ValueError, KeyError, TypeError):
        report = dict(passed=False, controls=0, failures=[{'id': 'corpus', 'detail': 'invalid corpus'}],
                      corpus_sha256=None, legal_approval=False)
    print(json.dumps(report, sort_keys=True))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
