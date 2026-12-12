# Source maintenance

The source register is a research inventory, not proof of present law. At point of use, a qualified reviewer checks the official source, actual provision and pinpoint, jurisdiction, commencement, amendments, transitional rules, court guide and order. Record reviewer, date, source, legal character, scope and uncertainty; retain superseded records. The historical `checked_on` and `status` fields do not establish current legal verification.

## Technical watch

`knowledge/source-watch.json` explicitly selects 20 non-historical sources. The weekly GitHub Actions watch also supports manual runs, compares visible HTML text and link fingerprints (or raw bytes for non-HTML) with a cached baseline and writes reports and a review queue artifact. It maintains one GitHub issue for detected changes or retrieval failures, restricted to public source metadata. The issue has a machine-managed section that retains prior observations until a human reviews and edits or closes it, and preserves reviewer notes outside that section; it is never automatically closed. Only main-branch runs may update it. The workflow uses `issues: write` for this issue and `contents: read`; it does not alter legal rules, source records, client files or decisions. The issue and reports are public.

The first successful retrieval of a newly monitored page establishes a technical baseline; it is not a comparison or legal verification. On change or retrieval failure, the prior fingerprint is retained and the run fails for attention. The reviewer must assess the change or access problem and record a decision. To reset after review, first retain the relevant reports, then delete every Actions cache with the `litigation-source-visible-v2-` prefix for the default branch in GitHub Actions cache management and run the workflow manually. This resets comparisons for all watched pages, not just the reviewed page; successful fetches establish new baselines and cannot reveal changes since the discarded baselines. Do not reset while unresolved observations remain. Edit or close the review issue after recording the decision. HTML comparison excludes scripts, presentation attributes and hidden content to reduce dynamic-page noise; it can miss changes confined to excluded content. A changed page can still be cosmetic; an unchanged fingerprint can still be legally out of date. This normalization uses a new v2 cache namespace: older raw-byte fingerprints are not comparable and a fresh technical baseline is required. First retrievals, failures, blocked or redirected URLs and oversized pages are not treated as unchanged.

The watch covers listed pages only. It does not crawl linked PDFs or judgments, discover every new law, confirm legal applicability, check a court order, provide continuous real-time monitoring or replace point-of-use legal research. Cache eviction and artifact expiry can interrupt historical comparison. GitHub schedules can be delayed or disabled, and notification delivery depends on account settings. Review the workflow runs, artifacts and issue; retain relevant evidence outside ephemeral caches if needed.

## Review and maintenance

1. **Detect:** inspect the issue and the run's `report.json`, `observed.json` and `review-queue.json`; retrieve official material manually when automation fails.
2. **Research:** inspect the actual law or guidance, publisher, legal character, commencement, transitional rules, jurisdiction and affected workflows. Use `templates/SOURCE_REVIEW.md`.
3. **Approve:** a qualified reviewer records the decision and supporting sources; no fingerprint or passing test constitutes approval.
4. **Publish:** update affected source records, rules, examples and tests under human change control. Keep historical positions and disclose unverified or inaccessible material.

If an error is found, suspend the affected feature, assess impact, add a regression test and record corrective action. Do not silently replace an earlier legal position. No private matter data belongs in source URLs, GitHub issues, artifacts or CI logs.

## Manual commands

`python -m src.source_registry sources.json YYYY-MM-DD` checks source metadata offline. `python -m src.source_watch baseline.json observed.json` compares fingerprints offline. Explicit opt-in retrieval is available with `python -m src.source_watch --fetch --allow-network CPR2 CPR6`; it emits a digest or null per requested ID. Retrieval uses an official-host allowlist, rejects redirects and query strings, limits size and rate, and does not establish authenticity or legal currency. The host must enforce network and confidentiality rules.

The former single-source workflow was manually tested on 12 December 2026: runs 49025430238 and 49025492540 established and compared a CPR2 baseline. The expanded 20-source configuration established a normalized baseline in branch run 49035182201. Branch run 49035408329 restored that baseline and completed with no changes or retrieval failures. These observations are technical checks, not legal review; branch caches may not be available to main. The scheduled run has not yet been observed.
