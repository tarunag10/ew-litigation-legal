# Changelog

All notable changes to this repository are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.0.0/). This repository is published for viewing
and research reference under a proprietary licence; see [LICENSE](LICENSE). No entry constitutes
legal advice, practitioner approval or authorisation to file or serve.

## [Unreleased]

### Added

- `python -m src.version` and `--version` on the argparse entry points, reading the version from
  both plugin manifests and failing if they disagree.
- `--offline` preview for `python -m src.github_review_issue`: renders the review-issue section
  locally without network access, a token or an issue write.
- Deterministic offline contract evaluation corpus (`evals/contracts/v1.json`) and runner
  (`python -m src.contract_eval`), wired into the offline CI checks.
- Missing repository hygiene: `SECURITY.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`,
  `CHANGELOG.md`, `.github/dependabot.yml`, pull request and issue templates, `.editorconfig` and
  `pyproject.toml` (ruff configuration only; no packaging).
- Tests covering malformed JSON reader input, source-watch baseline validation, review-issue
  section validation, review-queue registry metadata and CLI version/preview metadata.

### Changed

- `src.json_input.load_bytes` now rejects non-bytes/bytearray input with a clear `ValueError`
  instead of an `AttributeError`.
- Public-source review validation now checks every baseline fingerprint, including sources
  absent from the current observation, and rejects non-string or empty identifiers.
- Review-issue rendering rejects non-string source identifiers, non-string or disallowed URLs and
  malformed or empty digest fields with `ValueError` rather than raising `TypeError`/`AttributeError`.
- Review-queue construction validates registry titles, URLs, duplicate identifiers and retrieval
  metadata with actionable `ValueError` messages instead of leaking `KeyError`.
- Removed unused imports and variables reported by ruff (`E9`/`F` rules) across source and tests.

### Notes

- Legal source content, pinned rule/form/calendar snapshots and all "human review required" gates
  are unchanged. Issue #7 (legal source watch human review queue) remains open for qualified human
  legal judgement.
