"""Create a read-only v2 case review report on stdout; never authorises action."""
import json
import sys

from .json_input import load_file
from .review_service import canonical_bytes, exit_code, report  # noqa: F401 - re-exported for callers


def main():
    if len(sys.argv) != 2:
        raise SystemExit('usage: python -m src.case_report /approved/private/case.json')
    try:
        result = report(load_file(sys.argv[1]))
    except (OSError, ValueError, TypeError, UnicodeError, RecursionError):
        raise SystemExit('unable to read or encode case')
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return exit_code(result['result'])


if __name__ == '__main__':
    raise SystemExit(main())
