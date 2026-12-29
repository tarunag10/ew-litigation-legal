"""Finite tagged comparison of compiled Lean, Python and direct enumeration."""
from datetime import date, timedelta
import itertools
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FORMAL = ROOT / 'formal'
sys.path.insert(0, str(ROOT))
from src.clock_math import business_after, clear_days
from src.service import claim_form_deemed_service
from src import calendar_evidence


def check(condition, message):
    if not condition:
        raise ValueError(message)


def vectors():
    for size in range(11):
        for values in itertools.product((False, True), repeat=size):
            yield 'v' + ''.join('1' if flag else '0' for flag in values), values


def oracle(bits):
    offsets = [i for i, eligible in enumerate(bits, 1) if eligible]
    return offsets[1] if len(offsets) > 1 else None


def parse_output(text, expected):
    results = {}
    for line in text.splitlines():
        if not line.startswith('CLOCK:'):
            continue
        match = re.fullmatch(r'CLOCK:(v[01]*):(none|[1-9][0-9]*)', line)
        check(match, 'malformed result')
        tag, value = match.groups()
        check(tag in expected and tag not in results, 'unexpected or duplicate tag ' + tag)
        results[tag] = None if value == 'none' else int(value)
        check(results[tag] == expected[tag], 'Lean result mismatch ' + tag)
    check(results.keys() == expected.keys(), 'missing Lean results')


def run(*args):
    result = subprocess.run(args, cwd=FORMAL, text=True, stdout=subprocess.PIPE)
    if result.returncode:
        print(result.stdout, file=sys.stderr)
        result.check_returncode()
    return result.stdout


def audit(tmp):
    files = sorted((FORMAL / 'Litigation').rglob('*.lean'))
    for path in [*files, *FORMAL.glob('*.lean')]:
        check(not re.search(r'\b(sorry|admit|axiom)\b', path.read_text()), 'unapproved proof construct: ' + path.name)
    names = ['Litigation.' + name for path in files for name in
             re.findall(r'^theorem (\w+)', path.read_text(), re.M)]
    check(len(names) >= 20, 'proof audit unexpectedly small')
    path = tmp / 'Audit.lean'
    path.write_text('import Litigation\n' + ''.join('#print axioms ' + name + '\n' for name in names))
    report = run('lake', 'env', 'lean', str(path))
    for name in names:
        if "'" + name + "' does not depend on any axioms" in report:
            continue
        match = re.search("'" + re.escape(name) + r"' depends on axioms:\s*\[([^\]]*)\]", report)
        check(match, 'missing axiom result for ' + name + ': ' + report)
        used = {item.strip() for item in match[1].split(',')}
        check(used <= {'propext', 'Classical.choice', 'Quot.sound'}, 'unapproved axioms ' + str(used))
    print('Audited', len(names), 'theorem dependencies')


def lean(tmp, expected):
    data = tmp / 'calendar.txt'
    data.write_text(''.join(tag + ':' + tag[1:] + '\n' for tag in expected))
    parse_output(run('lake', 'env', 'lean', '--run', 'Fixtures.lean', str(data)), expected)


def bounded_day(anchor, bits, backwards=False):
    def predicate(day):
        offset = (anchor - day if backwards else day - anchor).days
        if offset > len(bits):
            raise ValueError('outside coverage')
        check(offset > 0, 'anchor included')
        return bits[offset - 1]
    return predicate


def offset_or_none(fn, anchor):
    try:
        return abs((fn() - anchor).days)
    except ValueError as exc:
        if str(exc) != 'outside coverage' and not str(exc).startswith('holiday coverage ends'):
            raise
        return None


def check_python():
    anchor = date(2024, 2, 28)
    count = 0
    for tag, bits in vectors():
        expected = oracle(bits)
        result = offset_or_none(lambda: business_after(anchor, 2, bounded_day(anchor, bits)), anchor)
        check(result == expected, 'Python result mismatch ' + tag)
        for reverse in (False, True):
            answer = offset_or_none(lambda: clear_days(anchor, 2, bounded_day(anchor, bits, reverse),
                                                      backwards=reverse, exclude_end=True), anchor)
            check(answer == (expected + 1 if expected is not None else None), 'endpoint mismatch ' + tag)
        for start in range(7):
            first = anchor + timedelta(days=start)
            days = [first + timedelta(days=i) for i in range(1, len(bits) + 1)]
            actual_bits = tuple(flag and day.weekday() < 5 for day, flag in zip(days, bits))
            closed = {day for day, flag in zip(days, bits) if not flag}
            end = first + timedelta(days=len(bits))
            actual = offset_or_none(lambda: claim_form_deemed_service(first, closed, first, end), first)
            check(actual == oracle(actual_bits), 'date wrapper mismatch ' + tag)
            count += 1
    print('Compared', count, 'realisable Python weekday/holiday cases')
    snapshot = calendar_evidence
    for i in range((snapshot.END - snapshot.START).days + 1):
        day = snapshot.START + timedelta(days=i)
        future = [day + timedelta(days=j) for j in range(1, (snapshot.END - day).days + 1)]
        expected = oracle([d.weekday() < 5 and d not in snapshot.HOLIDAYS for d in future])
        actual = offset_or_none(lambda: claim_form_deemed_service(day, snapshot.HOLIDAYS,
                                                                 snapshot.START, snapshot.END), day)
        check(actual == expected, 'snapshot wrapper mismatch ' + day.isoformat())


if __name__ == '__main__':
    check_python()
    expected = {tag: oracle(bits) for tag, bits in vectors()}
    check(len(expected) == 2047, 'incomplete corpus')
    run('lake', 'build', 'Litigation')
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        audit(tmp)
        lean(tmp, expected)
    print('Lean and Python agree with enumeration on 2047 finite calendars. No legal conclusion.')
