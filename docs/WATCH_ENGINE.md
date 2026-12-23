# Operating the public source watch

Keep client information, matter identifiers, private URLs and secrets out of the registries, workflow artifacts, review records and issues. Assume the whole output is public. Only use registries reviewed for publisher permissions and disclosure. An unchanged digest gives no assurance of currency, commencement or legal effect. Follow [source maintenance](SOURCE_MAINTENANCE.md) before relying on any provision.

## Observe

The Monday 06:17 UTC and manual main-branch runs share a concurrency group. The read-only job restores history, scans both lists, then uploads `public-source-watch`. A separate job can append general alerts to the existing bot issue. It cannot open an issue through this workflow or automatically close one. Clock alerts stay in the artifact. The publish job fails for attention if either queue has entries, even after successful publication. Check the artifact and run logs before diagnosing a retrieval outage. Do not rerun old runs to bypass a newer decision.

For a local scan, use a trusted working directory outside the repository. Keep the two output directories separate and reuse them across runs. For continuity, seed them with the corresponding validated watch-state files from the latest trusted artifact. A fresh directory starts with every source unresolved.

```sh
python3.12 -m src.source_watch_engine --output ../watch-general --allow-network
python3.12 -m src.source_watch_engine --output ../watch-clocks --clocks --allow-network
```

Run each command independently. Exit 2 with the printed summary means review or retry. Exit 0 means both successful retrieval and no outstanding queue for that registry. Invalid arguments also exit 2 with a usage error. Exceptions, missing outputs or an interrupted run invalidate the scan. Do not run two writers in the same directory. The final state file is replaced atomically after the reports. Only that file drives the next scan.

The fetcher preflights registered HTTPS hosts, rejects redirects, restricts response size to 1 MiB, checks media types and rejects several common access-block pages. HTML hashing uses visible text and links. Scripts, styling, hidden content, external attachments and some dynamic content may escape detection. Other bodies use raw bytes. A publisher can return an undetected error page. Inspect the primary document itself.

## Read and review

Look in the artifact root for general sources and under `clocks/` for deadline sources. Each directory contains the following.

| File | Meaning |
| --- | --- |
| watch-state.json | Original technical baseline, provenance, URL bindings, normaliser and chronological runs with applied decisions |
| observed.json | Digest or null plus retrieval outcome for each source on this scan |
| report.json | Prior technical baseline R, previous successful observation P, current observation C, first seen date, pending state and affected rules or clock categories |
| review-queue.json | Entries needing attention, including failed retrievals and stale decisions |
| baseline.json | Derived technical fingerprints after decisions. Insufficient by itself for recovery |

For HTML, `report.json` includes `changed_sections` against P. Position 0 is text before the first visible heading. Positions 1 through 128 count visible H1 to H6 headings in document order within the same content used for the main fingerprint. Position 128 includes the rest of a long page. For example, `[2]` points to the second heading or its content. An inserted heading can shift later positions. Empty means no positional digest difference. Null means no comparable pair, including the first scan after migration, non-HTML or failed retrievals. Inspect the source itself to confirm the change.

Only SHA-256 digests and ordinal positions are retained from this comparison. Failed scans preserve the prior successful index. The next successful scan replaces it. These hints do not change the primary fingerprint, technical baseline, alert status or legal authority assessment.

For example, with R=A and scans A, B, failure, A, the third scan preserves P=B and queues a failure. The fourth scan still needs review even though C=A. Review the intervening change. A clean baseline with only a transient failure is available again after a successful unchanged fetch. Missing baselines require review even after repeated identical readings.

Submit decisions through reviewed changes to `knowledge/source-review-decisions.json` or, for clocks, `knowledge/clock-source-review-decisions.json` (create an array if absent). Supply one active record per source. Use the exact public report values and identify the reviewer and evidence. This fictional example illustrates a pending first observation.

```json
[{
  "source_id": "CPR6",
  "previous": null,
  "observed": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
  "observed_on": "2026-12-21",
  "reviewed_on": "2026-12-22",
  "reviewer": "Example reviewer",
  "evidence": "Synthetic run 123, report.json, public page checked manually",
  "affected_rules": ["6.14"],
  "decision": "pending"
}]
```

Copy `previous` from R, `observed` from C and `observed_on` from `first_seen`. Do not accept a failed fetch. List the affected dependencies and document manual assessment if no direct mapping exists. Only `accept_technical` advances R upon independent matching retrieval of a previously observed incident. Reversions can require R=C. The review date must fall between first observation and scan day inclusive. `pending` and `reject` preserve the incident. Previously consumed records are ignored, mismatches are flagged. Remove obsolete records via review. The history tracks technical decisions only. Verify actual reviewer identity and authority through repository controls. Separately recheck all dependent rules, calculations and legal decisions.

## Recovery

The restore job reads the preceding completed eligible main workflow run, including runs which failed during publication. It checks the artifact's GitHub SHA-256 digest, reads only bounded named JSON entries, replays both histories and compares both URL maps. No cache is required. The one legacy migration recognises only the pinned digest for artifact 17452022208 from run 50832914225 and the matching original URL map. It imports its complete baseline and observations, leaving the new clock list unresolved. If the artifact is missing, expired, malformed or incompatible, stop and investigate. Never treat a cold start as recovery.

1. Archive the original artifact, run identity, digest and relevant issue history independently. Verify repository, branch, workflow, reviewer provenance and retention. Reconcile any gaps against pending alerts. JSON validation alone does not authenticate a local file.
2. Through reviewed changes, place both complete trusted states in `knowledge/source-state-recovery.json` and `knowledge/clock-state-recovery.json`. Bind the override to exactly the intended next workflow run number in `knowledge/source-watch-recovery.json`, for example `{"run_number":123}`. This is the workflow sequence number, distinct from the run ID. Do not overwrite pending decisions, import a baseline alone, or copy untrusted state. Registry or normaliser changes require deliberate migration with preserved historical evidence and unresolved new bindings.
3. Dispatch on main. Check `recovery.json`, histories and queues. Remove the temporary recovery files through review. Verify the next run restores the new artifact. If continuity cannot be established, leave the affected sources blocked.
4. Archive before expiry and monitor file growth. Each state is bounded to 2 MiB and the downloaded archive to 16 MiB. Plan a reviewed migration before reaching limits. There is no automatic history truncation.

For offline regression checks run `python3.12 -m unittest discover -s tests -p 'test_watch_engine*.py'`. Tests use synthetic data and mocked network responses. A successful offline run does not demonstrate GitHub token permissions, artifact availability or publisher access.
