"""Create a read-only v2 case review report on stdout; never authorises action."""
import hashlib
import json
import sys

from .case_contract import validate
from .json_input import load_file
from .task_check import task_result


def canonical_bytes(value):
    """Encode a JSON value deterministically; this is not a hash of source file bytes."""
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode('utf-8')


def report(case):
    result = task_result(validate(case))
    body = {'schema_version': 2, 'snapshot_sha256': hashlib.sha256(canonical_bytes(case)).hexdigest(),
            'result': result}
    return {**body, 'report_sha256': hashlib.sha256(canonical_bytes(body)).hexdigest()}


def main():
    if len(sys.argv) != 2:
        raise SystemExit('usage: python -m src.case_report /approved/private/case.json')
    try:
        result = report(load_file(sys.argv[1]))
    except (OSError, ValueError, TypeError, UnicodeError, RecursionError):
        raise SystemExit('unable to read or encode case')
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if not result['result']['valid']:
        return 1
    return 2 if result['result']['status'] == 'blocked' else 0


if __name__ == '__main__':
    raise SystemExit(main())
