# England and Wales Litigation Legal

Evidence-led research, matter planning and draft support for supervised civil litigation in England and Wales. The toolkit brings together the LEAN operating standard, route guidance, evidence and source records, structured handoffs, fictional evaluation cases and a weekly official-source watch.

Start with [the skill](skills/ew-litigation/SKILL.md), [the source matrix](docs/SOURCE_MATRIX.md) and [the operating standard](core/OPERATING_STANDARD.md). The priority routes cover Part 8, service, company restoration and company charges. Confirm the applicable law, court orders, facts and procedural route for each matter; a qualified reviewer decides advice, filing, service and other consequential actions. Keep confidential material in approved private systems.

The Python utilities run offline using the standard library. Run `python3 -m unittest discover -s tests -v` and see [validation](docs/VALIDATION.md) for the scope of the checks. The provisional service-date utility uses a bounded historical holiday snapshot and requires human review of its assumptions; see [time and calendar safeguards](docs/T02_TIME_AND_CALENDAR.md). The Lean model is described in [formal model](docs/FORMAL_MODEL.md).

The source watcher monitors registered public pages and queues observations for human review. See [source maintenance](docs/SOURCE_MAINTENANCE.md) and [watch coverage](docs/SOURCE_WATCH_COVERAGE.md).

Published for viewing and research reference. All rights reserved; see [LICENSE](LICENSE), subject to applicable law, platform terms and third-party rights.

PDF page review and comparison of explicitly identified conflicting claims are documented in [PDF visual review and conflicts](docs/PDF_VISUAL_REVIEW_AND_CONFLICTS.md). Review records are supplied attestations, not proof of reviewer identity, legal relevance or approval. Evidence-gated service calculations require the matching case graph and remain subject to human review.

For [court bundle navigation checks](practice/BUNDLES.md), select first-sheet or main-content numbering under the applicable directions. The optional offline PDF checker inspects footer text, numeric index links and specified bookmark targets without altering the bundle.

## Development

Start with the [implementation plan and build queue](docs/IMPLEMENTATION_PLAN.md#build-queue-for-the-next-implementation). Use [the builder runbook](docs/build/08-builder-runbook.md) and `python3 docs/build/ticket.py next` for a focused assignment. Run `python3 docs/build/check_plan.py` to check the catalogue, both development corpora and fictional intake walkthrough. Planned capabilities are tracked separately from implemented commands.

## Check one task against a case

Run from the repository root with Python 3.10 to 3.12 and London time-zone data available.

```sh
python3 -m src.task_check case-v2 examples/case-v2-synthetic.json --task intake --stages examples/intake-stages-synthetic.json
```

The example intentionally exits 2. Its intake evidence is present but nine instructions are unknown. Supply both options together for intake, route, service or full review. The stage file is an array of stage records. Without these options the command checks only the case. Exit 1 indicates invalid input, 2 indicates a valid blocked record and 0 still requires human review. Keep case files, paths and output private.

Urgent dates remain open for review. Past, today and upcoming refer to the supplied review instant in London. A different matter snapshot date also blocks. These labels do not establish whether a time limit has expired. See the [December audit and priorities](docs/REVIEW_2026-12-23.md).

## Local revision pilot

Run the [fictional workspace walkthrough](docs/WORKSPACE_PILOT.md) to save a case, review each recipient, compare revisions and check the supporting authority. Storage defaults to plaintext. For fictional exercises see [encrypted originals and signed reviews](docs/REVIEW_OPERATIONS.md). [Review changes](docs/REVIEW_CHANGES.md), [service evidence](docs/SERVICE_MATRIX.md) and [authority diagnostics](docs/AUTHORITY_DECISIONS.md) also run independently.

## Authority and procedural clocks

Run [case-bound order and deadline review](docs/DOCKET.md) for C01–C16, with [recipient evidence](docs/SERVICE_MATRIX.md) and [clause comparisons](docs/ORDER_REVIEW.md).

Run `python3 -m src.deadlines examples/deadlines/C03.json` for a blocked arithmetic preview. See the [16 calculation categories and private review history](docs/DEADLINE_ENGINE.md), [monitoring and recovery](docs/WATCH_ENGINE.md) and [Lean proof scope](docs/CLOCK_PROOFS.md). No preview authorises action.

## Standalone review and evaluation

Open the [local fictional workspace](docs/STANDALONE.md) in a desktop window or terminal. Run the [blinded evaluation workflow](docs/LEGAL_EVAL.md) for 19 workflow families, paired evidence checks, source-bound citation exercises and procedural clock regressions. Candidate execution and independent review remain separate.

## Supervised practice tools

See [local exhibit intake and review](docs/EVIDENCE_INTAKE.md). Start with [19 practice workflows and the combined Word preview](docs/PRACTICE_WORKFLOWS.md). See the [55 form worksheets](docs/FORM_WORKFLOW.md), [54 official PDF draft examples](docs/OFFICIAL_PDF.md), [60 drafting templates](docs/DRAFT_WORKFLOW.md) and [encrypted workspace and recovery drill](docs/PROTECTED_WORKSPACE.md). These local tools use fictional exercises. Legal review, publisher edition checks and all external actions remain with authorised people.
