# Contract inventory

This inventory distinguishes implemented checks from proposed shapes. JSON Schema checks shape, not factual support, legal applicability or reviewer identity. Runtime validators add some reference and blocker checks but are not full schema validators.

| Contract | Current consumer | Boundary and remaining work |
| --- | --- | --- |
| `case-v2.json` | `case_contract.validate`, `task_check`, `workflow.validate_case_workflow`, synthetic runner and bundle graders | Experimental envelope around a v1 graph, instruction fields and event-linked obligations. Legacy migration preserves an independent original and leaves unknown instructions null. The synthetic runner, bundle graders and read-only case report propagate envelope blockers. Other entry points and work-product exports do not yet use it. |
| `case-graph.json` | `case_graph.validate` and v2 envelope | V1 graph, with matter, parties, events, conflicts and actions. Schema describes shape; runtime checks additional references, duplicates and statuses. |
| `event-record.json`, `event-record-v2.json` | `deadline_record.validate`, `event_contract` | Legacy event and versioned event assertion, distinct from a deadline obligation. No deadline is calculated. |
| `deadline.json` | Proposed template only | Legacy proposed deadline shape, not accepted by the event validator or automatically migrated into an obligation. |
| `document.json`, `evidence.json` | Proposed templates only | Their shapes differ from the document and anchor fields actually accepted by `matter.validate`; full version, coverage and span contracts remain to be implemented. |
| `simple-handoff.json` | `team.validate_handoffs`, synthetic runner | Role/check assertions only; no evidence or proof of execution. |
| `evidence-handoff.json` | `evidence_handoffs.validate`, evidence-linked synthetic runner | Adds matter identity, references and role scopes. Semantic relevance and genuine independent review are not established. |
| `handoff.json` | Proposed template only | Not either runtime handoff format. |
| `source-record.json` | Public source registry checks | Metadata shape; a source record is not a verified proposition or legal decision. |
| `service-record.json` | Proposed template only | A complete recipient/document service matrix and its validator are T01 work. |
| `case-report-v2.json` | `case_report` | Read-only structural report with canonical snapshot and report digests; not a legal work product or an authenticated decision. |
| `task-result-v2.json` | `task_check` output | Normalised structural validity, blockers and provisional task status; decision is always null. Other validators retain legacy outputs. |

Do not treat this inventory as a statement that the M01 canonical model is complete. In particular, graph documents, findings, anchors and decisions need richer versioned contracts and shared use by other entry points and exports. Records may contain confidential material and belong only in an approved private workspace; examples in this repository are fictional.
