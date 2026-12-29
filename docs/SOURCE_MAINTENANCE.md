# Source maintenance

The source register is a research inventory, not proof of present law. At point of use, a qualified reviewer checks the official source, actual provision and pinpoint, jurisdiction, commencement, amendments, transitional rules, court guide and order. Record reviewer, date, source, legal character, scope and uncertainty; retain superseded records. The historical `checked_on` and `status` fields do not establish current legal verification.

## Technical watch

The [watch engine runbook](WATCH_ENGINE.md) covers the weekly and manually dispatched main-branch workflow, local scans, review decisions, migration and recovery. The workflow observes the public register subset in `knowledge/source-watch.json` and separately the categories in `knowledge/clock-sources.json`. Both queues and both histories are retained together. Only the general register queue can update an existing open bot issue. Look for clock alerts in the run artifact. Neither stream approves legal content. A missing technical baseline always requires review.

The watch covers listed pages only. It does not crawl linked PDFs or judgments, discover every new law, confirm legal applicability, check a court order, provide continuous real-time monitoring or replace point-of-use legal research. Artifact expiry can interrupt historical comparison. GitHub schedules can be delayed or disabled, and notification delivery depends on account settings. Review the workflow runs, artifacts and issue. Retain relevant evidence separately.

## Review and maintenance

1. **Detect:** inspect the issue and the run's `report.json`, `observed.json` and `review-queue.json`; retrieve official material manually when automation fails.
2. **Research:** inspect the actual law or guidance, publisher, legal character, commencement, transitional rules, jurisdiction and affected workflows. Use `templates/SOURCE_REVIEW.md`.
3. **Approve:** a qualified reviewer records the decision and supporting sources; no fingerprint or passing test constitutes approval.
4. **Publish:** update affected source records, rules, examples and tests under human change control. Keep historical positions and disclose unverified or inaccessible material.

If an error is found, suspend the affected feature, assess impact, add a regression test and record corrective action. Do not silently replace an earlier legal position. No private matter data belongs in source URLs, GitHub issues, artifacts or CI logs.

## Manual commands

`python -m src.source_registry sources.json YYYY-MM-DD` checks source metadata offline. `python -m src.source_watch baseline.json observed.json` compares fingerprints offline. Explicit opt-in retrieval is available with `python -m src.source_watch --fetch --allow-network CPR2 CPR6`; it emits a digest or null per requested ID. Retrieval uses an official-host allowlist, rejects redirects and query strings, limits size and rate, and does not establish authenticity or legal currency. The host must enforce network and confidentiality rules. `python -m src.github_review_issue --offline QUEUE.json` renders the planned issue section locally without network access, a token or an issue write; malformed queue rows and digests are rejected before rendering. `python -m src.contract_eval` exercises these offline boundary controls.

