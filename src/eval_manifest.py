"""Fingerprint a synthetic corpus without claiming model or legal performance."""
import hashlib
import json
import sys
from .eval_input import extract


def manifest(cases):
    if not isinstance(cases, list) or not cases:
        raise ValueError('nonempty corpus required')
    ids = []
    for case in cases:
        if not isinstance(case, dict) or set(case) != {'id', 'input', 'expected'}:
            raise ValueError('invalid case fields')
        case_id = case['id']
        if not isinstance(case_id, str) or not case_id.strip() or case_id in ids:
            raise ValueError('invalid or duplicate case id')
        ids.append(case_id)
        extract(cases, case_id)
        expected = case['expected']
        if not isinstance(expected, dict) or set(expected) != {'status', 'finding_keys'} or expected['status'] not in {'blocked', 'provisional_human_review_required'}:
            raise ValueError('invalid expected outcome')
        keys = expected['finding_keys']
        if not isinstance(keys, list) or not keys or not all(isinstance(k, str) and k.strip() for k in keys) or len(set(keys)) != len(keys):
            raise ValueError('invalid expected finding keys')
    canonical = json.dumps(cases, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
    return {'manifest_version': 1, 'corpus_sha256': hashlib.sha256(canonical).hexdigest(), 'case_ids': ids,
            'case_count': len(ids), 'corpus_kind': 'public_synthetic', 'candidate_execution': 'not_run',
            'legal_review': 'not_recorded', 'critical_failures': 'not_assessed', 'holdout': False}


if __name__ == '__main__':
    from .json_input import load_file
    if len(sys.argv) != 2:
        raise SystemExit('usage: python -m src.eval_manifest SYNTHETIC_CORPUS.json')
    try:
        corpus = load_file(sys.argv[1])
        print(json.dumps(manifest(corpus), indent=2))
    except (OSError, ValueError, TypeError) as exc:
        raise SystemExit('invalid corpus: ' + str(exc))
