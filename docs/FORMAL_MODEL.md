# Formal model: prefiltered business-day offsets

The Lean model in `formal/Litigation/BusinessDay.lean` accepts an **already filtered, ordered list of strictly future business-day offsets**. It proves that a list with two leading elements returns the second, that appending further elements leaves that result unchanged, and that lists with fewer than two elements have no result. Lean 4.28.0 compiled the definitions and proofs in GitHub Actions run 49026099237; the workflow also checked for incomplete-proof placeholders.

The model assumes its input already has the required order, future dates and correct business-day classification. It does **not** prove those assumptions, the Python loop, the conversion between dates and offsets, the complete calendar model, or general equivalence to Python. Three bounded Lean/Python fixtures agree; those examples are not a general equivalence proof. The program cannot establish valid service, correct facts, actual holidays, the applicable rule, current law, or the absence of an overriding order. The model and its legal interpretation still require independent review.

The offline `tests/test_service_properties.py` separately compares the Python function with a finite enumeration over synthetic dates and holiday sets, checks extension of coverage and insufficient coverage, and detects a deliberately faulty inclusion-of-start example. This is software testing, not an independent legal review.

A fuller formalisation should define finite calendar coverage and classifications in Lean, prove the complete model's ordering, count and coverage properties, and establish a stronger correspondence to the Python implementation with shared fixtures and mutation tests. The proof is an engineering aid only and never authorises an action.

The GitHub workflow pins the Lean action commit and Lean toolchain version, but the action installs Elan using the upstream installer at run time. This is not a fully hermetic or independently audited supply chain; assess and pin installer artifacts before relying on it for a release.
