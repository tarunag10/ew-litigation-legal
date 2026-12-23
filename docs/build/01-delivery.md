# 01. Delivery instructions for each coding session

[Parent plan](../IMPLEMENTATION_PLAN.md) · [Current audit](../REVIEW_2026-12-23.md)

The first useful product is a local review of a fictional Part 8 file. A user can open the case, identify missing instructions, inspect an order, see who needs to obtain the missing item, save a revision, compare it with the last one and prepare a neutral request. The user cannot accidentally turn an uncertain event into an approved diary entry. Reuse that path for every later practice pack.

See [the runbook](08-builder-runbook.md) for ticket selection, a progress record, standalone UI acceptance steps and the separate workflow corpus.

## Before editing

1. Run `git status --short --branch`, `git log -1 --oneline` and inspect the selected targets. Do not overwrite pending changes. Read AGENTS.md, SKILL.md, core/OPERATING_STANDARD.md and knowledge/agents/PROTOCOL.md. Verify that the branch contains task_check stage options, review safeguards and this plan. If absent reconcile the reviewed branch before relying on them.
2. Run `python3 docs/build/check_plan.py`, `python3 -m unittest discover -s tests -v` and the narrow existing test. Installed optional dependencies and CI determine whether PDF and schema checks actually ran. Report failures and skips separately. Record baseline before coding.
3. Select one row below, then one named case from the linked guide. Read its callers and the closest test. Follow existing language and layout. New paths here are proposed. Reuse a matching implementation if one exists. A ticket describing a destination is never evidence that the destination exists.
4. Write one failing adverse test and one supported control first. Make the least invasive change that satisfies both. Exercise the public command as well as the Python function. Check neighbouring paths for a weaker fallback. Preserve the failing case as a regression.
5. Record the result in the change description or a future docs/build/PROGRESS.md. Give ticket, scope, prerequisite commit, changed paths, commands, counts, residual risks, reviewer decision reference if any, and next ticket. Record engineering and legal status separately. Do not edit historical evidence to reflect new counts. Do not store case records here.

## Work queue

Each row is a group. Complete the numbered sentences in order as separate increments when they touch different contracts. Dependencies mean the relevant interface and its tests must exist. A blocked legal review does not prevent a synthetic interface test or another independent ticket.

| ID | Needs | Target and action | Acceptance and stop condition |
|---|---|---|---|
| B01 | Current baseline | M01. Add tests/test_entrypoint_parity.py using examples/case-v2-synthetic.json and examples/intake-stages-synthetic.json. Compare src/case_contract.py, case_report.py, task_check.py, workflow.py and team.py. | First implement the parity test specified below. Do not change the v2 schema to make it pass. |
| B02 | B01 | M01–03. Add src/review_service.py for common case validation, task validation and report assembly. Extract shared logic from task_check instead of calling a shell. | Old commands retain exit semantics. Invalid stages cannot fall back to case-only review. Same input produces the same blockers across adapters for the same scope. |
| B03 | B02 | M03, R03. Add stable issue records, scoped dependencies and change comparison to a separate projection. Test against the existing case report hash. | Change one order, retain both versions and mark its dependants stale. Reordering JSON object keys alone changes nothing. |
| B04 | B02 | L01–02. Implement source identity and decision records, then a read-only impact view. | A caller claiming verified status never supplies a trusted decision. Unknown effective dates remain blocked. |
| B05 | B04 | L03–05. Restore a reviewed baseline from controlled storage, add observation history and compare source sections. | Cold start, failed retrieval, repeated change and stale approval each have a distinct test. |
| B06 | B03 | M04. Add the workspace repository, migrations and transactional revision journal in guide 02. | Stale writes fail and a crash leaves the previous snapshot readable. |
| B07 | B06 | M02–04. Add private original storage, page inventory, OCR and conflict handling in that order. | Original, extracted text, OCR and review are distinguishable. Replacing an exhibit invalidates old anchors. |
| B08 | B03, B04 | T01–03. Build service rows and the order comparison before any clock. | The second recipient stays unresolved even when the first has proof. Unknown authority returns evidence requests. |
| B09 | B08, B05 | T04, F01–02. Select only one clock ID from guide 03. Add rule spec, test oracle, arithmetic and trace separately. | Missing legal acceptance keeps this clock in preview or blocked mode. An unreviewed clock cannot supply another clock. |
| B10 | B06 | Standalone read-only UI, then intake and revision editing. Use guide 02 screen by screen. | A clean machine can open a fictional workspace without ChatGPT, an API key or a model. |
| B11 | B07, B08 | P01, R01–02. Implement W01 in guide 04 and the recipient matrix first. Build the form discovery and draft manifests before mapping N208 or rendering D01. | The claimant and defendant have separate tasks. No default request follows silence. |
| B12 | B10, B11 | R03. Add draft preview, independent review record, versioned export and offline restore. | Changed instructions invalidate the old decision. Exporting a draft cannot mark it sent. |
| B13 | B09, B12 | E01–04, F03, X01–03. Run the Part 8 pilot with guide 07. | Keep the pilot fictional until the pack has practitioner, privacy and operational acceptance. |
| B14 | B11 | P02–03. Build W02 then W03 with separate legal, form and evaluation changes. | Administrative and court outcomes stay distinct. No registration inferred from a submission. |
| B15 | B11 | P04–05. Build W04–W19 one at a time. Split by forum, party and remedy. | Require the four route cases plus form and drafting checks for each enabled path. No generic fallback. |
| B16 | B03, B12 | R01–03, X02. Add one read-only connector from guide 07 per change. | Pin, provenance, negative access test, redacted sample and rollback required before activation. |

## B01 exact first test

Load the two examples using src.json_input.load_file. The unaltered case is valid but blocked with nine unknown instructions. Assert no decision. In a deep copy fill text instructions with fictional values, set alternative_routes and urgent_dates to empty arrays and as_of_instant to 2026-12-12T10:00:00Z. Run intake with the supplied stages. Expect provisional human review. Run service with the identical stages. Expect unresolved route assessment and service. Now add 2026-12-11 to urgent_dates. Assert the past-date blocker survives every case-aware consumer. For handoffs use the valid callback fixture in tests/test_case_contract.py so an unrelated missing role cannot mask the failure. Remove the end offset from the intake anchor. Verify the stage result blocks even when the base case alone remains provisional. Finally use an unsupported version. Expect invalid and no callback. If existing tests cover a step, reuse the fixture and cover only the missing combination.

## Scope rules for future sessions

A draft ticket such as D01 and an example document ID such as D01 belong to different namespaces. Always qualify them as template_id and document_id in code, logs and tests. Likewise P01 in the parent ticket plan means the Part 8 pack. The evaluation identifier build-P01-a means a specific fictional input. Never join on the numeric suffix. Do not make new handlers depend on reading Markdown during matter processing.

The plan checker is an offline baseline check. If a later change intentionally migrates an example or expands a catalogue, preserve the original adverse regression, update the documented version and count in the same change, and show why the new behaviour is correct. Do not remove a failing test to satisfy a new result.

## Shared technical contract

- Preserve version 1 graph, version 2 case, task-result-v2 and case-report-v2. These reject unknown properties. Never put workspace, privilege or UI metadata inside an existing closed schema. Use a separate versioned envelope referring to the unchanged case hash. Any later v3 needs a new schema, explicit migration, unchanged original, reverse compatibility tests and an explanation of irreversible fields.
- Keep validation separate from authorisation. Structural failure returns invalid and blocked. Unresolved prerequisites return valid and blocked. A supported check returns provisional_human_review_required. Use existing task_check codes 1, 2 and 0 respectively for valid command syntax. CLI usage errors can also exit 2, so require the structured result before interpreting the code. Never use the legacy matter exit code as a release decision.
- New issue projection fields are issue_id, matter_id, check_id, subject_type, subject_id, task, severity, state, supporting_anchor_ids, contrary_anchor_ids, rule_version_ids, owner_id, next_action, review_by, dependency_digests and snapshot_sha256. Stable identity is the tuple of matter, check, task and subject. Do not derive IDs from prose or mutable dates. Retain multiple occurrences by subject. Unknown owner or review date is null and visible.
- New states are open, under_review, resolved and stale. Resolution appends a decision tied to exact inputs. Any changed dependency reopens it as stale. Do not clear a historical finding. Separate current-view filtering from the complete ledger. Recompute derived states on read after a software or rule update.
- Human-only decisions include legal route, limitation conclusion, evidence sufficiency, permission to disclose, validation of legal authority, service effectiveness, concessions and final issue. No UI, CLI or model gets a send, sign, file, serve or payment operation.

## Session prompt

> Implement only ticket [ID] and acceptance case [case]. Read the parent contracts, this ticket and its linked guide. List the existing code paths and dependencies before editing. Show the failing control, implement the smallest tested change, then present proof from the actual command outputs. Keep the negative case blocked and the supported case useful. Preserve all other interfaces. If a legal fact, court form edition, reviewer or original document is unavailable, record the precise missing input. Do not invent it. Return changed paths, remaining risks and the next ready task. Do not mark the wider pack complete.
