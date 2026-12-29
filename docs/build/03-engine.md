# 03. Legal rules, evidence and dates

[B04–B09](01-delivery.md) · L01–05, M02–04, T01–04, F01–03

## Authority resolution

1. Keep sources.json as the discovery register. Use knowledge/rule-register.json for individual propositions and append a separate reviewed decision ledger. Give every proposition a stable rule ID and immutable version. Store the exact official URL, source ID, provision and subparagraph, jurisdiction, forum, party, trigger, retrieval instant, source digest, amendment and commencement evidence, exception predicates, transitional treatment, legal reviewer decision reference and review horizon. Unknown stays null. Store full source text only where permitted.
2. Resolve by event date, territory, court, procedure, document type and party. Distinguish legal effective interval from when the software observed it. Document whether the last day is inclusive, preserving existing inclusive register semantics. An open-ended rule needs an explicit reviewed open-end state and finite verification horizon. Do not equate an absent end with perpetual validity. Zero or multiple applicable versions block.
3. Validate availability and currency through an approved source check, independently of matter assertions. Keep three records separate. A successful fetch confirms retrieval. A technical observation decision accounts for a changed page. A proposition decision addresses legal scope. None supplies a matter-specific approval.
4. Add a resolver alongside src/rule_register.py. Return candidates, rejected reasons, exceptions, blocking IDs, decision digest and verification date. Do not simply remove the unconditional practitioner blocker. Exercise the new path with a test-only decision provider unable to load into production. Until there is a trusted provider keep the production gate closed.
5. Persist the link from every conclusion and clock to its actual evidence, order, rule version and calendar. A changed dependency marks the affected item stale, identifies related drafts and requests reconsideration. An unrelated document should not invalidate the whole matter.

### Source watch replay

Keep reviewed snapshot R, previous observation P and current observation C. Store normalisation version, dated official location, content type, digest, retrieval outcome, permitted extract or section digest, change location and retention expiry. If extraction policy changes, label the comparison incompatible. Evidence may have been unavailable even if two hashes match.

| Sequence | Required outcome |
|---|---|
| Cache missing, retained R verified | Restore only the matching registry and normaliser version. Record the recovery. |
| No trusted R | Show missing baseline and keep an observation separate. Never auto-approve initial content. |
| R=A, P=A, C=B | Open one review for A to B. Identify affected rule IDs and private work separately. |
| R=A, P=B, C=C | Update the existing queue with both observation references. A decision on B cannot approve C. |
| Retrieval fails after B | Keep A and B intact. Report a retry plus the pending review. Do not fabricate a change. |
| C returns to A | Record a reversion. Preserve prior review history and determine whether intervening work needs examination. |
| Reviewer accepts the exact hash pair | Append decision with scope and date. Apply once. Reject future, expired, unauthorised or stale decisions. |

Use [issue 7 research](../../research/source-watch/issue-7-review-report.md) as a replay fixture. CPR6 and EX50 remain distinct. An EX50 family update does not by itself establish a change to a particular civil fee. Do not close a source issue using this plan. A fee lookup needs jurisdiction, court, remedy, value band, channel, effective date, exemption or remission and source row. Display the calculation and rounding basis. Unknown inputs block a quote. Never initiate payment.

## Evidence pipeline

- Inventory originals before parsing. Assign stable IDs and immutable versions, record bytes, origin, collection method, date, review scope, privilege, language, page count and digest. Preserve duplicates with separate provenance even when storage is reused. Never deduplicate across matters.
- Keep JSON manifests small. Preserve the existing 2 MiB JSON bound. Do not encode entire bundles in it. Introduce a separately versioned artifact resolver with a matter-scoped handle and verified digest. Test exact existing byte limits and one byte over. Until implemented, refuse unsupported inputs with a clear split or private review request.
- Detect format from validated content. For PDF handle text, scans, mixtures, password protection, annotations, crop boxes, rotations, attachments, missing pages and malformed data. Use isolated workers with file, page, pixel, memory, time and concurrency budgets. No network. Timeouts and unreadable pages produce explicit gaps. No silent blank-page removal. Keep redacted copies separate.
- Start with text, then PDF text, then optional local OCR, then DOCX paragraphs, tables, headers, footers and tracked changes, then email headers, attachments and chain deduplication. Do not execute macros or load linked resources. Report omitted regions. A spreadsheet import preserves displayed and underlying values and flags formula dependency. Do not evaluate untrusted formulas.
- Bind OCR text to the original page image and engine version. Preserve raw OCR separately from corrections. Low confidence on a date, amount, name or negation needs original-page review. Store quote, page or paragraph, version, extraction digest and offsets. Distinguish physical PDF page, printed numbering and bundle index. Test an identical quote twice on one page, a missing date year and a reissued order with the same filename.
- Replace pairwise event comparisons only after a differential test on existing semantics. Index by event kind, claim identity and date. Treat unidentified claims conservatively. Cache extraction per matter, digest, extractor version and options. Invalidate on replacement or revocation. Test a 500-page fictional bundle and a larger manifest split into explicit parts. Report processing time, peak memory, omitted pages and cache hits.

## Service record and order precedence

Extend schemas/service-record.json through a new version and adapter. One row per recipient, capacity, document set version, purpose and attempt. Include party, service address evidence, permitted method and basis, consent scope, forum, territory, actor, step time, source zone, London time, issued copy, annexes, proof, failure notices, actual receipt, deemed event, order variations, applicable authority and reviewer. Preserve separate attempts. No inference from an email address, actual receipt, certificate draft or other recipient.

Process each row in order. Validate the case and conflicts, identify the operative order and exceptions, choose document class, resolve authorised address and method, verify the required step and attachments, then check time evidence and calendar coverage. If a predicate is unknown, return the precise missing evidence and affected row. Never use the arithmetic helper as a fallback. Expose each recipient separately and keep the combined task blocked if any required recipient is unresolved.

For orders store made, sealed, received and operative times separately. Link each variation to affected clauses. Compare obligations line by line and retain both texts. An extension of evidence time does not silently move a hearing. An agreement, draft consent order and sealed order must remain distinct. Conflicting directions require review. No last-upload-wins rule.

## Clock backlog

Treat each row as an independent specification and approval task. The links below are research entry points. Do not implement a numerical default from this table. Verify the operative version, exceptions, special lists, filing system and any case order first.

| ID | Candidate and inputs | Decisive adverse test |
|---|---|---|
| C01 | CPR 2.8, clear days, forward or backward, short periods, endpoint event, office closure | Five versus six days, closure affecting an office act versus another act |
| C02 | CPR 7.5 and 7.6, issue, domestic or external service, step and extension | Last permissible step versus later deemed service, expired form and unresolved extension |
| C03 | CPR 6.14, relevant claim-form step and territory calendar | Non-claim document, alternative service direction, holiday at coverage end |
| C04 | CPR 6.26, other documents, method and threshold | One second before, exactly at and after each applicable cut-off |
| C05 | CPR 8.3 and 8.5, acknowledgment, evidence and reply as separate records | Jurisdiction contest, extension of evidence only, receipt of a different party's evidence |
| C06 | CPR 10, 15 and 20, service of particulars, acknowledgment, defence and related claims | Particulars later than claim, disputed service, multiple defendants and partial extension |
| C07 | CPR 23 and relevant interim relief rule, notice, hearing and service | Without-notice request, urgent order or different return date |
| C08 | Directions, disclosure, witness, expert and trial milestones | Unless order, different lists, stayed proceedings, partial variation |
| C09 | CPR 36 offer, service, relevant period, withdrawal and acceptance | Multiple offers, amended offer or trial proximity |
| C10 | CPR 44–47, costs budget, summary and detailed assessment | Fixed costs question, separate order or different assessment route |
| C11 | CPR 52 and applicable directions, decision date, permission, filing and respondent events | Decision precedes sealing, lower court specifies another period or special appeal |
| C12 | Companies Act 2006 ss859A–H, creation, delivery, rejection, extension and re-delivery | Execution differs from creation, rejected package, historic regime |
| C13 | Companies Act ss1024–1032, dissolution, route, applicant and exceptions | Administrative and court routes confused, unresolved exception or asset location |
| C14 | Limitation by cause, accrual candidates, knowledge, capacity, acknowledgment and standstill | Contract and tort candidates differ. Show earliest plausible risk without certifying expiry. |
| C15 | Property notices, territorial legislation, tenancy type, notice and renewal window | England versus Wales, changes in law, disputed occupation or landlord identity |
| C16 | Insolvency and public law specialist time limits, statutory triggers, urgency | Wrong forum or a shorter special period. Route to specialist review immediately. |

[CPR index](https://www.justice.gov.uk/courts/procedure-rules/civil/rules) · [Part 2](https://www.justice.gov.uk/courts/procedure-rules/civil/rules/part02) · [Part 6](https://www.justice.gov.uk/courts/procedure-rules/civil/rules/part06) · [Part 7](https://www.justice.gov.uk/courts/procedure-rules/civil/rules/part07) · [Part 8](https://www.justice.gov.uk/courts/procedure-rules/civil/rules/part08) · [Part 36](https://www.justice.gov.uk/courts/procedure-rules/civil/rules/part36) · [Part 52](https://www.justice.gov.uk/courts/procedure-rules/civil/rules/part52) · [Companies Act](https://www.legislation.gov.uk/ukpga/2006/46/contents) · [Limitation Act](https://www.legislation.gov.uk/ukpga/1980/58/contents) · [Bank holidays](https://www.gov.uk/bank-holidays)

### Worked arithmetic test

Assume a fictional eligible C03 step on Thursday 25 March 2027 and the repository's 2027 England and Wales snapshot. Exclude the step day. Skip Good Friday, Saturday, Sunday and Easter Monday. Count Tuesday 30 March as one and Wednesday 31 March as two. The arithmetic answer is 31 March. The present ungated utility still reports blocked. Remove proof, change the document class or introduce a competing order and the gated path must withhold a date. A step on 30 December 2027 exceeds current coverage. Do not infer 2028 holidays.

Write a trace containing original input, local conversion, clock and rule versions, event and order IDs, calendar source and coverage, included and excluded dates with reasons, cut-off, precision, result, limitations and owner. Keep calculated candidates separate from user-entered dates. Due today refers to the review instant. A missing time cannot be silently promoted to midnight. Test leap day, month end, daylight-saving gaps and folds, year end, unknown timezone and an earlier judicial direction.

### Formal checks

Use the existing formal toolchain. First prove the returned day is eligible, strictly after the step and exactly second in a finite eligible sequence. Prove insufficient coverage cannot return success. Then prove non-authorisation and stale-dependency invariants for the abstract task state. Generate one shared tagged fixture format for Lean and Python. Reject missing or duplicate IDs and unexpected results. Enumerate short Boolean calendars and all start positions, then exercise actual snapshot dates separately. Mutate the count to one, include the step day and drop a closure. Each mutation must fail. Review axioms and reject placeholders. These proofs do not verify legislation, office hours or real-world evidence.
