"""Compare a few abstract Lean offsets with the existing Python function."""
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from src.service import claim_form_deemed_service

result = subprocess.run(['lake', 'env', 'lean', 'Litigation/BusinessDay.lean'], cwd=root / 'formal', capture_output=True, text=True, check=True)
lines = [line.strip() for line in result.stdout.splitlines() if re.fullmatch(r'(?:some \d+|none)', line.strip())]
if lines != ['some 2', 'some 6', 'none']:
    raise SystemExit('unexpected Lean fixture output: ' + repr(lines))
first = date(2026, 12, 14)
second = date(2026, 12, 24)
assert (claim_form_deemed_service(first, set(), first, date(2026, 12, 31)) - first).days == 2
assert (claim_form_deemed_service(second, {date(2026, 12, 25), date(2026, 12, 28)}, second, date(2027, 1, 5)) - second).days == 6
try:
    claim_form_deemed_service(first, set(), first, date(2026, 12, 15))
except ValueError:
    pass
else:
    raise AssertionError('insufficient coverage did not fail')
print('Three bounded Lean/Python fixtures agree; general equivalence is not proved.')
