# Local litigation review pilot

The command line supports fictional cases only. It requires Python 3.10–3.12 with SQLite and London time-zone data. Use a new folder in a private location outside the checkout. See the [standalone viewer](STANDALONE.md) for local review. The pilot has no encryption at rest, authentication, backup service or independent reviewer. The synthetic flag is a caller assertion. Keep real files and client information out of this pilot.

## Try the two-recipient case

Run these commands from the repository root in a POSIX shell. The final review intentionally exits 2.

```sh
ROOT="$(mktemp -d)/review"
python3 -m src.workspace --root "$ROOT" init
python3 -m src.workspace --root "$ROOT" import --case examples/workspace-case-synthetic.json --request-id example-import
python3 -m src.workspace --root "$ROOT" packet SYN-001 --revision 1 --stages examples/intake-stages-synthetic.json --matrix examples/workspace-matrix-synthetic.json --authority examples/workspace-authority-synthetic.json
```

The first respondent has a structured record. The second lacks an attempt. Only intake has been reviewed. The authority resolver lacks independent verification. Inspect service.rows, task_report.result.blockers and authority.candidates separately. No deadline or approval is produced.

## Working with revisions

- Use `show SYN-001 --revision 1` after the root option to obtain a case report without exporting the original documents. Use `check SYN-001 --revision 1 --task intake --stages examples/intake-stages-synthetic.json` for the narrower intake check.
- In a separate private copy of the fictional case, change instructions.scope. Use `revise SYN-001 --base 1 --request-id edit-1 --case PATH` then `compare SYN-001 --from 1 --to 2`. A comparison with changes remains blocked. [Review changes](REVIEW_CHANGES.md) identifies affected records. Reusing the old service matrix with revision 2 is invalid. Recheck the evidence before creating a new matrix.
- Storage operations exit 0 after a successful write or an identical replay, even when the case status is blocked. Conflicting requests or stale base revisions exit 3. Invalid data exits 1. Review commands return 2 for a valid blocked result and 0 for provisional review. Read the JSON as well as the exit code. Usage errors may also return 2.
- The service packet combines [service evidence](SERVICE_MATRIX.md), [authority diagnostics](AUTHORITY_DECISIONS.md), workflow checks and, from revision 2, the comparison to the immediately preceding revision. It is always blocked pending review. One supplied authority request cannot establish the applicable law for every recipient. Reports contain identifiers and must stay private.

## Storage design and limits

The case must be a structurally valid v2 envelope with graph.matter.synthetic set to true. Blocked cases can be stored. A write transaction advances the matter head, appends the canonical snapshot and saves a request receipt in the journal. Replay is scoped to matter, request ID, base and snapshot. The original receipt records status at save time. Run a fresh review for current status. SQLite serialises writers. A stale writer gets a conflict and must reconcile with the later version. Readback verifies the snapshot digest and identity. This detects accidental changes, not intentional rewriting by someone with database access.

The database is plaintext. Use an owner-only directory on POSIX. Existing files, unknown schema versions, workspace symlinks and storage in the source checkout are refused. Files are bounded by the existing JSON reader. Separate artifact storage, automatic stale-decision enforcement across the full revision history, migrations beyond schema 1, production identity, protected backups and a UI remain future work. The pilot has no submission or transmission capability.
