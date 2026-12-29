# Formal model and verification history

See [Clock proofs and verification scope](CLOCK_PROOFS.md) for the current definitions, audit procedure, finite comparisons and limitations. The finite-calendar proofs and ID-tagged bridge supersede the earlier three-example check. The original selection definitions and theorems remain available. The current review model also covers required checks, blocker preservation, non-authorisation and digest-transition replay. Check the formal GitHub Actions job for the exact revision before claiming a successful build.

## Historical baseline, before the clock engine

The Lean model in `formal/Litigation/BusinessDay.lean` includes a finite Boolean calendar representation whose entries describe successive days after a trigger. A helper converts these caller-supplied classifications into offsets, and a selection function proves that a list with two leading elements returns the second, that appending further elements leaves that result unchanged, and that lists with fewer than two elements have no result. Lean 4.28.0 compiled the definitions and proofs in GitHub Actions run 49026826739; the workflow also checked for incomplete-proof placeholders.

The selection theorems assume an already filtered, ordered list. The finite Boolean calendar is exercised by three concrete Lean examples, but its ordering, count and coverage properties are not generally proved. The model assumes correct classifications and does **not** prove the Python loop, the conversion from real dates and holidays into calendar entries, or general equivalence to Python. Three bounded Lean/Python fixtures agree; those examples are not a general equivalence proof. The program cannot establish valid service, correct facts, actual holidays, the applicable rule, current law, or the absence of an overriding order. The model and its legal interpretation still require independent review.

The offline `tests/test_service_properties.py` separately compares the Python function with a finite enumeration over synthetic dates and holiday sets, checks extension of coverage and insufficient coverage, and detects a deliberately faulty inclusion-of-start example. This is software testing, not an independent legal review.

The GitHub workflow pins the Lean action commit and Lean toolchain version, but the action installs Elan using the upstream installer at run time. This is not a fully hermetic or independently audited supply chain; assess and pin installer artifacts before relying on it for a release.
