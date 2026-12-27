"""Read bounded JSON while rejecting ambiguous and non-finite values."""
import json
import math
from pathlib import Path

MAX_BYTES = 2 * 1024 * 1024
MAX_DEPTH = 64


def load_file(path):
    with Path(path).open('rb') as source:
        data = source.read(MAX_BYTES + 1)
    return load_bytes(data)


def load_bytes(data):
    """Apply identical bounds and JSON checks to stored snapshots."""
    if not isinstance(data, (bytes, bytearray)):
        raise ValueError('JSON bytes required')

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

    if len(data) > MAX_BYTES:
        raise ValueError('JSON file exceeds size limit')
    try:
        text = data.decode('utf-8')
        depth = 0
        quoted = escaped = False
        for char in text:
            if quoted:
                if escaped:
                    escaped = False
                elif char == '\\':
                    escaped = True
                elif char == '"':
                    quoted = False
            elif char == '"':
                quoted = True
            elif char in '[{':
                depth += 1
                if depth > MAX_DEPTH:
                    raise ValueError('JSON nesting exceeds depth limit')
            elif char in ']}':
                depth -= 1
        result = json.loads(text, object_pairs_hook=unique_pairs,
                            parse_constant=reject_constant, parse_float=finite_float)
        # JSON escapes may decode to lone surrogates even from valid UTF-8.
        json.dumps(result, ensure_ascii=False).encode('utf-8')
        return result
    except (UnicodeError, RecursionError) as exc:
        raise ValueError('invalid JSON encoding or nesting') from exc
