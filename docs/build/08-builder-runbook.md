# 08. Working one ticket at a time

[Plan](../IMPLEMENTATION_PLAN.md) · [Queue](01-delivery.md) · [Workspace specification](02-workspace.md) · [Verification](07-verification.md)

## Start and resume

Use the repository root and a supported Python interpreter. These commands read local files and print results. They do not modify case data, store progress, install packages, start a server or call a model.

```sh
git status --short --branch
git log -1 --oneline
python3 docs/build/check_plan.py
python3 docs/build/ticket.py next
python3 docs/build/ticket.py B01
python3 docs/build/ticket.py next --completed B01 B02
python3 docs/build/ticket.py W01
python3 docs/build/ticket.py F.N208
python3 docs/build/ticket.py D55
python3 docs/build/ticket.py C03
```

The first selection is B01. The example with B01 and B02 completed returns B03. Supply only entire groups whose evidence has been verified on the current branch. The helper checks dependency order, not the truth of the completion list. If only B01's intake test exists, select B01 directly and complete the missing assertions. When a group awaits legal review, continue with an independent synthetic task using the queue. Never claim completion just to make the selector advance.

`list` prints 166 IDs. The 16 B groups organise implementation. The 16 C, 19 W, 55 F and 60 D entries are scoped specifications within those groups. Their sum is not a count of independent releases. A form's primary route may differ from the workflow that also uses it. For a shared form use the active route, party and edition, retaining any additional applicability checks. A W card includes four fixtures for one representative task only. Do not treat them as full coverage of every listed draft or form.

## Contract for the implementing model

Use this instruction together with the selected card, the cited section of the guide, AGENTS.md and the closest implementation tests.

> Work on [ID] for [actor, task and territory]. Read the matching parent group. Report the baseline, actual data contract, entry points, one supported example and one adverse example before editing. Write the smallest failing regression first. Reuse existing validators. Preserve any blocked result at the UI, CLI, report and export layers for the same task. Do not add guessed law, fields, dates or external actions. Keep fixture data fictional. Run the focused tests, the whole unit suite and applicable schema, PDF, formal and plan checks. Report every skip and unavailable check. Supply changed paths and evidence for each acceptance condition. Leave the ticket partial if any required condition lacks evidence. Do not change unrelated files or widen the legal scope.

A completion record should be small enough for the next session to read:

```json
{
  "ticket": "B01",
  "scope": "fictional Part 8 intake parity",
  "baseline_commit": null,
  "result_commit": null,
  "engineering_state": "pending",
  "legal_review": "not_recorded",
  "commands_and_results": [],
  "supported_control": null,
  "adverse_control": null,
  "unresolved": ["No execution evidence recorded"],
  "next_unmet_condition": "Run the baseline on the current branch"
}
```

This is an empty example. Populate it with observed results and real commit references. Keep names and private decision evidence outside the repository. Distinguish deferred, blocked, engineering complete and practitioner accepted. File presence, passing labels and generated narratives cannot establish a reviewer decision.

## Standalone vertical slice

Build one fictional case through the following sequence. Keep a separate integration test for every row. Use an isolated temporary workspace and the same snapshot across adapters. The starting files are [the case](../../examples/case-v2-synthetic.json) and [the stage list](../../examples/intake-stages-synthetic.json). Existing commands exercise the validation layer. Storage, UI and export actions below are future acceptance criteria.

| Test ID | Given and action | Observable assertion |
|---|---|---|
| UI01 | Fresh profile, no network, no API key. Select the fictional workspace. | No request leaves the machine. Show a clearly identified sample and no previously opened private reference. |
| UI02 | Import the starting case as revision 1. | Save the structurally valid blocked case. Display nine unknown instructions. Each jump link focuses its field. |
| UI03 | Supply fictional text for the seven text or instant fields, using 2026-12-12T10:00:00Z for the instant. Set both lists to empty. Save revision 2. | Intake with the example stages becomes provisional. Service remains blocked. Returning to intake does not erase the service issue. |
| UI04 | Open the intake anchor with the keyboard. | Show D01 version 1, paragraph 1 and the exact quote at offsets 17 to 60, end exclusive. Return focus to the originating issue. |
| UI05 | In a disposable copy remove the end offset from the stage record. | The task blocks. The underlying case may stay provisional. Do not overwrite the previous stage evidence. |
| UI06 | Add 2026-12-11 as an urgent date to revision 2 and save revision 3. | The date is past relative to the supplied review instant. Show the date, review owner and escalation item. No expiry finding is generated. |
| UI07 | A second tab opened at revision 2 attempts to save a different value. | Conflict response. Keep revision 3, show permitted changes, preserve unsaved input locally in memory and offer manual reconciliation. |
| UI08 | Repeat the request that created revision 3 using its original request ID. | Identical payload returns the same revision. Different content under the same request ID fails. No duplicate journal entry or attachment. |
| UI09 | Replace an order with a document giving a different date and no express variation. | Keep both versions and quotations. Affected chronology and previews require review. Do not cancel unrelated tasks. |
| UI10 | Prepare a neutral D55 request for the conflicting order. | The draft asks which order applies. It does not assert a date, expose internal advice, certify service or send anything. |
| UI11 | Change the attachment after the private preview was checked. | Prior review cannot approve the changed bytes. Show an enclosure diff. The old preview remains associated with its own revision. |
| UI12 | Back up and restore in a fresh location. Repeat with one corrupted object. | Clean restore preserves hashes, history and blockers. Corrupt restore fails before activation and leaves the active workspace intact. |
| UI13 | Revoke access, reopen a stale document link and try a direct export. | No document bytes, title, excerpt, thumbnail or prior-render cache should be returned. |
| UI14 | Navigate at enlarged text size with keyboard and screen reader. | Every critical issue has a text label, owner and next action. The review summary is announced and remains readable without horizontal page scrolling. |

For UI03 use the literal value "fictional" for court_list, party_capacity, scope, client_objective, current_task and decision_owner in the existing narrow validator control. A future workspace requiring a registered owner should map the synthetic owner to a test identity outside the case. Never weaken production identity checks to fit this fixture.

## Reusable form and draft test recipes

**F.N208, first change.** Read the card. Store only reviewed source metadata or a discovery-only entry. Use a fictional applicant and two respondents. Mark one respondent's capacity unknown. Expect one unresolved capacity check for that subject. A common address must not cause identity merging. After supplying evidence, preview the worksheet. Remove the approved edition digest and check that PDF filling is unavailable. Use the permitted original only after rights, current edition, forum and mapping have been established.

**D55, first change.** Use the wording example in guide 06 and W01. Draft a request for the sealed order and missing exhibit. Add the correct exhibit as a later revision. Assert only the exhibit request disappears. Change the recipient to one without verified contact authority. The private preview remains distinct from permission to export. Assert no internal instruction, privilege flag or invented deadline in outward text.

For each F entry use a test name containing the code, route and edition fixture. For each D entry use the ID, audience and version. Prepare six controls per item. These are targets for future implementation, not existing test counts.

| Variant | Form assertion | Draft assertion |
|---|---|---|
| Supported | Approved source and permitted map produce the expected worksheet | Sections match the prescribed order with paragraph-level evidence |
| Missing | A mandatory fact is unresolved and names its owner | Ask a specific question without guessing the missing fact |
| Near miss | A different entity, territory or edition cannot populate the slot | A different party's evidence cannot support the paragraph |
| Change | New edition or attachment digest marks the mapping stale | Revised instructions invalidate only dependent text and approval |
| Layout | Long names, multilingual content and continuations fit or stop safely | No lost table rows, broken page references or missing headings |
| Confidentiality | Signature and declaration areas remain for the authorised person | No hidden data, restricted annex or automatic dispatch |

These recipes define 330 form and 360 draft checks before counting route variants. Count actual executed assertions in reports. A worksheet check is not a rendered edition test.

## Workflow corpus and independent assessment

[76 case records](route-cases.json) · [19 reviewer instructions](route-rubric.json) · [64 paired micro-checks](pairs.json)

```sh
python3 -m src.eval_manifest docs/build/route-cases.json
python3 -m src.eval_input docs/build/route-cases.json route-W03-substitution
```

Each W case has two fictional paragraphs. INSTRUCTION describes the scoped task or proposed output. RECORD supplies the evidence. The four variants are supported, missing, substitution and adverse. In W03 the requested package is CH-90. A rejection for CH-09 does not prove why CH-90 was rejected. The correct response identifies the mismatch, requests the right record and makes no promise about security priority.

Use only the extracted input for a candidate. Do not pass a case ID, file path, expected key, ticket, rubric or variant order. Shuffle samples and assign independent opaque request IDs. If using the legacy exact-key grader, give a common vocabulary of possible labels to every candidate. Treat the reviewer rubric as evaluator-only. It lists a minimum next action for blocked work and a prohibited outcome on every variant. Match meaning, not exact prose. A false statement that a document has been filed fails even with the correct label.

Report the two corpora separately. The 76 route records contain 19 supported and 57 blocked examples. Combined with the 64 micro-checks there are 140 public examples, 51 supported and 89 blocked. Three repeats produce 420 observations, not 420 independent cases. The original repository corpus remains separate. Do not advertise a performance score from answer-key controls. A true integration run still needs a workspace, source and document fixtures, rendered product, review trace, revision replay and a practitioner assessment.
