"""Compare supplied public-source fingerprints offline; never determines legal effect."""
import json
import sys
import re


def compare(previous, current):
    if not isinstance(previous, dict) or not isinstance(current, dict):
        raise ValueError('fingerprints must be objects')
    result = []
    for source_id, observed in sorted(current.items()):
        if not isinstance(source_id, str) or not source_id:
            raise ValueError('invalid source id')
        before = previous.get(source_id)
        if before is not None and (not isinstance(before, str) or not re.fullmatch('[0-9a-f]{64}', before)):
            raise ValueError('invalid baseline fingerprint')
        if observed is None:
            status = 'fetch_failed'
        elif not isinstance(observed, str) or not re.fullmatch('[0-9a-f]{64}', observed):
            raise ValueError('invalid current fingerprint')
        elif before is None:
            status = 'baseline_missing'
        elif before == observed:
            status = 'unchanged'
        else:
            status = 'changed_review_required'
        result.append({'id': source_id, 'status': status, 'previous': before, 'current': observed})
    for source_id in sorted(set(previous) - set(current)):
        result.append({'id': source_id, 'status': 'not_checked', 'previous': previous[source_id], 'current': None})
    return result


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('usage: python -m src.source_watch BASELINE.json OBSERVED.json')
    try:
        with open(sys.argv[1], encoding='utf-8') as f: before = json.load(f)
        with open(sys.argv[2], encoding='utf-8') as f: after = json.load(f)
        print(json.dumps(compare(before, after), indent=2))
    except (OSError, ValueError) as exc:
        raise SystemExit(str(exc))
