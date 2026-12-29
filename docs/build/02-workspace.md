# 02. Standalone litigation workspace

[Build queue](01-delivery.md) · B02, B03, B06, B10, B12

## Product boundary and defaults

Build a local single-user application first. This is a proposed implementation choice. Keep the existing offline Python core. Use sqlite3, pathlib and explicit transactions for the private repository. Use server-rendered HTML, local CSS and small native JavaScript modules for the first browser UI. If an HTTP framework is required, isolate it in an optional app dependency set with reviewed versions, hashes and licence records. No external assets, analytics, remote model, cloud database or online account are needed for the pilot. Do not expose a development server to a network. A hosted multi-user edition is a separate release requiring identity, tenant isolation, revocation, concurrency and operational review.

All three adapters call the same review service. CLI and standalone work without a plugin. The plugin may operate in text-only mode using a minimal handoff. It must say when local checks did not run. Keep source monitoring outside the matter process. Give that worker public source identifiers only.

## Repository design

Create src/workspace/ with repository.py, migrations/, revisions.py, attachments.py, access.py, audit.py and backup.py. Put HTTP adapters under app/ and browser tests under app_tests/. Keep existing imports free of optional UI dependencies. Store all private data outside the repository in a user-selected, approved directory. Refuse a path inside the checkout, a symlink escape or a public/shared folder without an authorised storage decision. The OS account is the pilot identity boundary. SQLite is not encrypted by default. Require verified protected storage for real use. A free-text reviewer name is an attestation only.

| Table | Keys and essential fields | Invariant |
|---|---|---|
| matter | id, display_reference, status, head_revision, created_utc, retention_policy_id, hold | No client name in paths, URLs or diagnostic logs. Archive is reversible. |
| revision | matter_id, revision, parent_revision, case_json, snapshot_sha256, created_utc, actor_id, change_reason | Composite primary key. Immutable canonical case bytes from case_report. Newest head updates in the same transaction. |
| artifact | matter_id, artifact_id, version, source_digest, media_type, byte_count, storage_key, class, privilege, source, received_utc | Unique version within a matter. Source is immutable. Replacement creates another version. |
| page | matter_id, artifact_id, version, page_no, extraction_id, coverage, text_digest, renderer_version, image_digest | Page numbers start at one. Unknown coverage stays visible. Separate extraction versions. |
| anchor | matter_id, anchor_id, artifact_id, version, extraction_id, locator, start, end, quote_digest | References one permitted source. Offsets count Unicode code points. |
| issue / dependency | matter_id, issue_id, revision, state, owner, next_action, dependency_kind, dependency_id, digest | Keep one issue row per revision and separate child rows for dependencies. Secondary index on reverse dependency. |
| event / obligation | matter_id, revision, id, kind, subject, event_ref, precision, zone, authority_ref, state | Derived projection from the revision plus separate reviewed clock records. No editable duplicate source of truth. |
| work_product | matter_id, output_id, version, revision, template_digest, output_digest, audience, state, storage_key | The reviewed render and exported bytes must match. |
| decision | matter_id, decision_id, subject_id, revision, input_manifest_digest, reviewer_identity, trust_level, scope, decision, reason, timestamp, supersedes | Append only during retention. A later revocation supersedes a decision. Unknown trust cannot count as independent approval. |
| journal | matter_id, sequence, request_id, actor, operation, object_ref, result_code, timestamp | Unique request ID per operation and matter. Exclude quotations, credentials and free-form client details. |

Enable foreign keys on every connection. Reference composite matter keys everywhere, including background jobs. Check ownership before looking up the artifact. Use UTC for audit and preserve original timestamp, named zone, precision and London display separately. Store financial quantities as currency, decimal string and explicit rounding basis. Never sum different currencies. Index matter and revision, event time, unresolved issues and owner. Derive search indexes inside the same private boundary and invalidate on deletion or permission change.

### Revision write algorithm

1. Check workspace access, input size, schema version, request ID and base revision. Preserve an incomplete but valid blocked case. Invalid imports go to a private correction preview only. Do not replace the head.
2. Stage new attachments under random private names. Compute digest and verify content before referencing them. Treat filenames as display data. Move validated objects to immutable storage on the same filesystem before committing references. Never overwrite an existing object.
3. Start a write transaction. If request ID and payload digest were already committed, return the saved response. A reused ID with different bytes conflicts. Compare base revision and current head. On mismatch return a conflict containing version numbers only and offer a permitted diff.
4. Insert revision, changed dependencies, stale flags and journal entry. Advance head with a conditional update against the old head. If row count differs from one, roll back. Publish no success message until commit.
5. On restart reconcile unreferenced staged files after checking active jobs and retention. A lost attachment blocks dependent uses. Never recreate missing originals from OCR. Test power failure before object move, after move, before commit and immediately after commit.

## User journeys and acceptance

| Screen | Controls and information | Expected behaviour under failure |
|---|---|---|
| First run | Choose private location, inspect storage readiness, create a fictional sandbox or open a workspace, show offline status and installed versions | Unsupported database opens read-only or refuses safely. No automatic downgrade. |
| Portfolio | Search by reference, filter by route, owner, urgency and blocker, sort by earliest supplied risk, include unknown dates separately | A missing date never sorts into a reassuring completed group. Do not expose other matters in search results. |
| Intake | Party roles, capacity, objective, court/list, order, alternative routes, client authority, instructions, conflicts, urgency and review owner | Unknown, none and disputed are different. Save partial case with blockers. Show affected fields in an error summary. |
| Matter overview | Current task, critical issues, who acts next, evidence gaps, latest revision and changes since review | A stale decision is shown beside its changed dependency. No single percentage implies legal readiness. |
| Documents | Inventory, versions, missing pages, OCR status, privilege and side-by-side pinpoint preview | Selecting a citation opens the exact page and version. A stale or inaccessible page explains why it cannot be relied on. |
| Chronology | Filter by actual, alleged, proposed, ordered and deemed events. Compare competing accounts | Preserve both dates. Never pick the newest upload as legally controlling. |
| Service and diary | Recipient rows, document versions, clock basis, order, timezone, calculation trace, review status and follow-up owner | An urgent supplied date stays visible even while calculation is disabled. No calendar write during the pilot. |
| Research | Provision, exact proposition, official link, scope, observation date, review decision, affected outputs | Offline mode shows the snapshot age and pending changes. Never label cached material current by default. |
| Forms and drafts | Route filter, edition status, source-to-field preview, missing facts, internal and external views | Preserve edits when a source changes. Show a diff. Refuse to replace a manually edited document silently. |
| Review and export | Reviewer checklist, conflicting evidence, pending approvals, audience and enclosure manifest | Revocation or a changed digest cancels release. A private draft is possible only within its allowed scope. |
| Administration | Backup, restore preview, retention, hold, audit and version report | Restore into an empty location. Refuse a destructive restore into the live workspace. |

Provide keyboard-only operation, visible focus, descriptive button labels, skip links, semantic headings and tables, text equivalents for calendar and diagram views, screen-reader status announcements, adjustable text, high contrast and zoom without clipping. Do not convey status by colour alone. Test focus after dialogs and validation errors. Include printable text views of every material decision.

## Proposed interfaces, all local

These commands and routes are future contracts. Keep today's src.task_check and src.case_report working. Use an explicit workspace configuration, opaque IDs, JSON output and stable error codes.

| CLI suffix after python -m src.workspace | Local HTTP operation | Test result |
|---|---|---|
| init --root PATH | No remote equivalent | Refuse a nonempty unrecognised directory. |
| import --case PATH --request-id ID | POST /v1/matters | 201 with revision 1 or 422 with field paths. Valid blocked data is importable. |
| show ID --revision N | GET /v1/matters/ID/revisions/N | 200 with authorised projection and revision token. |
| revise ID --base N --case PATH --request-id ID | POST /v1/matters/ID/revisions with If-Match | 201 or 409. Never silently merge conflicting changes. |
| check ID --task intake --revision N | POST /v1/matters/ID/checks | 200 with structured task outcome even if blocked. No write to case facts. |
| compare ID --from A --to B | GET /v1/matters/ID/changes?from=A&to=B | Added, removed, changed and stale items, grouped by identity. |
| preview ID --template D01 --revision N | POST /v1/matters/ID/previews | Private preview, unresolved slots and manifest or a scoped block. |
| export ID --output O --version V | POST /v1/matters/ID/exports | Recheck access and digest immediately before writing a new private file. |
| backup / restore --verify | Local administration only | Report verification counts without matter text. |

Bind to loopback only with an unpredictable session secret. Check host, origin and anti-forgery token for mutations. No wildcard cross-origin access. Keep secrets out of URLs, browser storage and logs. Use same-site HTTP-only session cookies, no shared caching, restrictive content policy and escaped plain text for imported data. Reject arbitrary filesystem paths from HTTP. End sessions on lock. Enforce authorisation in the service even if the UI has hidden a control.

## Recovery and deployment

Maintain ordered migrations with checksums. Back up before migration using a consistent database snapshot and a matching object manifest. Use established authenticated encryption and approved key storage, with recovery documented separately. Verify the archive in a fresh directory, check every referenced digest and foreign key, reopen a blocked example, compare report hashes and record restore time. Test wrong key, corrupt attachment, disk full, interrupted upgrade, stale index, legal hold and an older app opening newer data. Prevent deleted material reappearing from backup without applying retention decisions. Never promise secure deletion solely from a database delete.

Package one versioned local application with a reproducible install, offline sample workspace, start/stop instructions, health check, upgrade and rollback. Separate optional OCR, model and PDF extras. Test on a clean Mac and Windows host before advertising either. Existing CLI users must not need a UI installation. A second user, external access or shared database requires a separate design and tests for independent permissions, sessions, isolation, backups and incident response.
