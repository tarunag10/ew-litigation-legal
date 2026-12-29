## Summary

Describe the bug fix, feature or documentation change and the legal/engineering scope it affects.

## Safety and legal scope

- [ ] Fictional data only; no client or matter material, credentials, tokens or private paths.
- [ ] All provisional / human-review / blocked / `decision: null` gates preserved or strengthened.
- [ ] No legal proposition, source record, form edition, calendar snapshot or pinned digest changed
      without cited source review evidence and a reviewer reference.
- [ ] `LICENSE` and third-party rights untouched (proprietary, all rights reserved).

## Verification

Commands run from the repository root and results:

```text
python -m unittest discover -s schema_tests -v
python -m unittest discover -s tests -v
python docs/build/check_plan.py
python -m src.legal_eval controls
python -m src.clock_eval
python -m src.docket_eval
python -m src.citation_eval
python -m src.contract_eval
ruff check --select E9,F .
```

Optional/desktop checks (`xvfb-run -a python -m unittest discover -s app_tests -v`, Tesseract OCR):

## Notes and deferred human review

List anything intentionally deferred, any pre-existing baseline failure, and any question that
requires a qualified practitioner or an independent reviewer. Do not claim legal approval.
