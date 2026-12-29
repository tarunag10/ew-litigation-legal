# Contributing

This is a research-reference repository for supervised England and Wales civil litigation support.
Read [README.md](README.md), [AGENTS.md](AGENTS.md), [SKILL.md](SKILL.md),
[core/OPERATING_STANDARD.md](core/OPERATING_STANDARD.md) and
[knowledge/agents/PROTOCOL.md](knowledge/agents/PROTOCOL.md) before changing behaviour.
The [LICENSE](LICENSE) is proprietary: no licence is granted to copy, modify or distribute except
as permitted by that licence or with prior written permission. Do not relicense any file.

## Ground rules

- Use **fictional data only** in fixtures, tests, issues, pull requests and logs. Never commit
  client or matter material, credentials, tokens or private storage paths.
- Every output is provisional and requires qualified human review. Do not remove the "not legal
  advice", "human review required", `decision: null`, `deadline_certified: false` or
  `filing_authorised: false` style controls, and never claim unperformed checks, independent
  review, authority to file or serve, or a verified legal position.
- Legal references, rule versions, form editions, source hashes and calendar snapshots are
  evidence-bound. Do not change a legal proposition, source record, pinned digest or eval corpus
  without citing the authoritative source and recording the reviewer/date. Follow
  [docs/SOURCE_MAINTENANCE.md](docs/SOURCE_MAINTENANCE.md) and
  [templates/SOURCE_REVIEW.md](templates/SOURCE_REVIEW.md).
- Keep the runtime standard-library only. Optional test/PDF/schema/vault dependencies stay in the
  pinned `requirements-*.txt` files; do not add frameworks, databases or network services.
- Keep changes focused and reviewable. Do not delete existing tests to make a suite pass.

## Development setup

Use Python 3.10–3.12 (CI runs 3.10, 3.11 and 3.12). On a fresh checkout:

```sh
python3 -m venv .venv          # or: uv venv .venv --python 3.12
. .venv/bin/activate
python -m pip install -r requirements-vault.txt -r requirements-schema.txt -r requirements-pdf-test.txt
```

The optional mixed-page OCR regression also needs English Tesseract (`tesseract-ocr`,
`tesseract-ocr-eng`); the desktop tests run under `xvfb-run`.

## Verification commands

Run these from the repository root before opening a pull request:

```sh
python -m unittest discover -s schema_tests -v
python -m unittest discover -s tests -v
python -m src.matter examples/matter-synthetic.json
python -m src.workflow part8
python -m src.team part8
python docs/build/check_plan.py
python -m src.legal_eval controls
python -m src.clock_eval
python -m src.docket_eval
python -m src.citation_eval
python -m src.contract_eval
xvfb-run -a python -m unittest discover -s app_tests -v   # desktop tests (needs Tk + Xvfb)
ruff check --select E9,F .                                  # lint (see pyproject.toml)
```

Some exits are intentional: `python -m src.task_check` returns `0` provisional, `2` valid but
blocked and `1` invalid; `examples/case-v2-synthetic.json` and the example clock previews are
blocked by design. `clock_eval`, `docket_eval`, `citation_eval`, `legal_eval controls`,
`contract_eval` and `check_plan.py` must exit 0.

## Checks for every change

- [ ] Tests and evals above pass (document any pre-existing or environment skip).
- [ ] New validation logic fails closed with an actionable error message and raises `ValueError`
      (or the documented `ClockError`) rather than leaking `KeyError`, `TypeError` or
      `AttributeError` on malformed input.
- [ ] Fixtures use fictional data and remain offline (no network, no model calls, no paid APIs).
- [ ] Safety fields, blockers, disclaimers and pinned digests are preserved or deliberately
      updated with their reviewer evidence.
- [ ] `CHANGELOG.md` has an entry under `[Unreleased]`.
- [ ] No secrets, private matter data, generated artifacts or vendor files in the diff.

## Pull requests

Use the pull request template. Describe the legal/engineering scope, commands run and their
results, and any deferred human or legal review. Maintainers merge with squash after review.
Security reports follow [SECURITY.md](SECURITY.md), not a public issue.
