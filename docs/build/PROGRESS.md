# Engineering progress

Baseline 6191bb5, 23 December 2026. Check the implementing commit and CI before resuming. No practitioner approval or live matter use is recorded.

| Group | Delivered in this increment | Remaining scope |
|---|---|---|
| B01 | tests/test_entrypoint_parity.py covers v2 results, stages, past urgency, valid callbacks, broken anchors and invalid versions | Preserve the controls as new consumers are added |
| B02 | src/review_service.py supplies shared reviews, case reports and separately bound stage reports for the CLI and workspace | Recheck parity on each new adapter |
| B03 | src/review_changes.py compares two valid snapshots and traces stale dependencies | See the issue history increment below. Independent review and broader coverage remain open |
| B04 | src/authority_decision.py provides offline version diagnostics and synthetic decision tests | Independent evidence provider, practitioner decision ledger, live source verification and impact projection |
| B06 | src/workspace provides a fictional SQLite revision and journal pilot | Migrations, external artifacts, authentication, protected backups and retention |
| B08 | src/service_matrix.py checks supplied recipient inventories. The workspace packet combines current controls | Complete recipient discovery, operative order analysis, all service methods and eligibility |

See the B07 increment below for original exhibits and page provenance. B04, B06 and B08 are partial prototypes. Do not mark them completed in the selector. Keep B05 and B09 dependent on the reviewed authority work. See the [walkthrough](../WORKSPACE_PILOT.md) and [queue](01-delivery.md).

## Authority and clock increment

B04 adds a local diagnostic ledger and case impact projection. B05 adds replayable monitoring of separate general and clock registries with digest-bound recovery. B09 adds bounded previews across C01–C16 and a Lean comparison bridge. See [scope and adverse cases](../DEADLINE_ENGINE.md). Keep these tickets open for authenticated review, dated proposition evidence, live recovery validation, clause and recipient binding, comprehensive exceptions and approved legal oracles. No acceptance or matter-specific clearance is implied.

## Evaluation and read-only workspace

B10 provides a [native and terminal viewer](../STANDALONE.md). B13 provides [offline evaluation exchange](../LEGAL_EVAL.md), clock and citation regressions, and reviewer reconciliation. Outstanding work includes authenticated review, private holdout, actual model traces, full workflow execution, accessible user testing and production data controls.

## Practice products and protected storage

From ba0d820, B11–B15 add supervised W01–W19 checks, discovery worksheets, plain text and Word working copies and cross-product regression tests. B06/B16 add an opt-in POSIX vault, migration and verified recovery. See the [combined walkthrough](../PRACTICE_WORKFLOWS.md) and [recovery drill](../PROTECTED_WORKSPACE.md). [PDF draft checks](../OFFICIAL_PDF.md) cover 181 fields across 54 pinned attachments. Keep remaining field mapping, legal validation, signed distribution, managed credentials, independent review and production release open.

## B03 issue history after 0efac33

The [workspace walkthrough](../WORKSPACE_PILOT.md#issue-ownership-and-rechecks) covers the CLI, Issues view and encrypted recovery. src/workspace/issues.py reconstructs the queue from revisions and recorded actions. The repository, reader, packet and vault use the same projection. Check tests/test_issue_history.py and tests/test_vault.py, then run the full test discovery and plan check in guide 01. The baseline ran 295 tests with eight optional local PDF skips. This increment adds eight regressions.

Engineering scope includes assignment, conflicting writes, local recheck and reopening, subject retirement, historical replay and recovery. No independent reviewer is recorded. Keep authenticated identity, a persisted reverse dependency index, full blocker coverage, wider performance testing and operational acceptance open. B07 is the next storage task.

## B07 after 2fd0636

See [ten intake checks and the replacement exercise](../EVIDENCE_INTAKE.md). The workspace CLI and Evidence view share the v2 snapshot and vault. The extractor, manifest, scoped references and local review records are exercised in tests/test_intake.py, tests/test_vault.py and schema_tests/test_schema_examples.py. The previous baseline ran 303 unit tests with eight local optional skips. Run guide 01 and verify the mixed scan test under Python 3.12 with the PDF dependencies and English Tesseract.

Open work includes separate large-object storage and garbage collection, signed review of complete coverage, managed access, retention and safe deletion. See B08 below for the subsequent comparison work. No operational or practitioner acceptance is recorded.

## B08 and C01–C10 after 92e9062

The [docket walkthrough](../DOCKET.md) joins the v3 service inventory, scoped order comparison and fixed-time C08 checks with the other nine clocks. New entry points include src.order_review, src.order_clock, src.docket and the workspace docket command. The v2 service matrix remains available for diagnostics. See tests/test_service_v3.py, tests/test_order_review.py, tests/test_order_clock.py, tests/test_docket.py and schema tests. Run guide 01 plus python3 -m src.docket_eval. Baseline 319 tests with nine local optional skips. The 60 new public integration controls use recorded fictional expectations.

Remaining work includes non-party discovery, broader methods and specialist exceptions, independent proposition and consent decisions, relative order interpretation, expanded calendar coverage, trusted identities and production verification. The next case integrations are C11–C16, keeping existing specialist restrictions. No legal or production approval is recorded.
