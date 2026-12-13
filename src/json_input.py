"""Read bounded JSON while rejecting ambiguous and non-finite values."""
import json
import math
from pathlib import Path

MAX_BYTES = 2 * 1024 * 1024


def load_file(path):
    def unique_pairs(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('duplicate JSON key')
            result[key] = value
        return result

    def reject_constant(value):
        raise ValueError('non-finite JSON number')

    def finite_float(value):
        number = float(value)
        if not math.isfinite(number):
            raise ValueError('non-finite JSON number')
        return number

    with Path(path).open('rb') as source:
        data = source.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError('JSON file exceeds size limit')
    try:
        return json.loads(data.decode('utf-8'), object_pairs_hook=unique_pairs,
                          parse_constant=reject_constant, parse_float=finite_float)
    except (UnicodeDecodeError, RecursionError) as exc:
        raise ValueError('invalid JSON encoding or nesting') from exc
