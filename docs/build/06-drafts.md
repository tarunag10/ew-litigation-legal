# 06. Draft library and document production

[B11–B15](01-delivery.md) · [Practice packs](04-routes.md)

## Build one template at a time

Create templates/drafts/Dxx/ with manifest.json, body.md, fictional-input.json, expected.md and adverse.json. Reuse templates/MATTER_INTAKE.md, EVIDENCE_CHRONOLOGY.md, SOURCE_REVIEW.md, court-update.md, cover-service.md and registrar-charge.md where applicable. Preserve existing links and behaviour. Start with plain text and Markdown. Add editable DOCX only after content, paragraph order and missing-field checks pass. Add a PDF render check after DOCX. Keep official forms in the separate form workflow.

Each manifest specifies id, version, applicable workstreams, actor, addressee, purpose, confidentiality class, permissible enclosure types, required facts, conditional sections, excluded content, legal source IDs, evidence scope, review dependencies, export formats and digest. Every assertion in an internal provenance map has a paragraph ID, type, supporting and contrary references, source date and review state. A legal assertion also needs a verified pinpoint and applicability. A contested fact must be attributed. Do not invent terms or use generic statements of truth. Obtain any required prescribed wording from an approved current source and leave execution to the authorised person.

Rendering order is access check, scope and audience, source facts, conflicts, eligibility, slot expansion, conditional sections, unresolved items, internal preview, human edits, comparison, independent check and version-bound export. Never execute expressions from matter text. A missing optional section disappears only under an explicit condition. A missing mandatory slot returns a named question and withholds the affected final product. A neutral request can still be drafted when permitted. Do not put internal blockers, model prompts, private comments or a provenance annex into outward correspondence. Keep the private review record separate.

## Template tickets

Each outline is the minimum ordered section list. The final column describes a control to test. Produce one realistic positive example and one adverse example per template.

| ID | Product | Ordered inputs and sections | Adverse control |
|---|---|---|---|
| D01 | Part 8 route memo | Instructions, issue, enabling provision, dispute assessment, court, evidence, alternatives, recommendation | Material dispute cannot be suppressed |
| D02 | Intake note | Identity, authority, scope, funding, conflicts, urgency, missing records, owner | Unverified capacity remains open |
| D03 | Letter before claim | Parties, facts, obligation, breach, loss, documents, response request, ADR | No invented protocol period |
| D04 | Pre-action response | Allegation schedule, attributed response, documents, disputed quantum, proposals | Silence is not an admission |
| D05 | Part 8 question and relief schedule | Court, applicant, respondents, concise question, declarations, alternatives, exhibits | No added cause of action |
| D06 | Particulars of claim | Parties, jurisdiction, material facts, duty, breach, causation, loss, remedy, verification | Unsupported loss or interest withheld |
| D07 | Defence | Pleaded paragraph, admit or deny or require proof, reasons, alternative case, relief | Require express admission authority |
| D08 | Reply | Defence point, necessary response, source, factual dispute, procedural basis | Distinguish Part 8 reply evidence from Part 7 pleading |
| D09 | Quantum schedule | Head, date, basis, currency, supporting item, credit, mitigation, subtotal, interest | No duplicate claim or silent credit |
| D10 | Service covering letter | Recipient, capacity, reference, exact enclosures, proposed method, contact | No assertion of prior valid service |
| D11 | Counterclaim or additional claim | Parties, procedural basis, facts, cause, loss, relief, permission | No relief against an unnamed party |
| D12 | Draft order | Court, claim, parties, recitals, operative paragraphs, responsible person, time, costs | Proposed terms never described as made |
| D13 | Witness statement | Witness identity, basis of knowledge, chronology, attributed information, exhibits, verification | No unconfirmed first-person recollection |
| D14 | Application support note | Jurisdiction, power, relief, evidence, notice, urgency, adverse points, draft terms | No automatic without-notice conclusion |
| D15 | Restoration options | Company history, applicant, alternatives, assets, standing, limitations, authority contacts | Do not assume administrative eligibility |
| D16 | Restoration evidence | Dissolution, applicant knowledge, reason, purpose, assets, notices, conditions, exhibits | No invented non-objection |
| D17 | Restoration follow-up | Order reference, copy, delivery channel, conditions, receipt, register check | No restoration assertion from order alone |
| D18 | Charge chronology | Instrument, execution, creation candidates, delivery, rejection, correction, competing entries | Do not conflate receipt and registration |
| D19 | Charge extension evidence | Capacity, security, cause of delay, alternative grounds, prejudice, adverse facts, exhibits | No invented explanation for delay |
| D20 | Charge order proposal | Company, charge identity, statutory relief, proposed period, terms, costs | No guaranteed security priority |
| D21 | Registrar delivery letter | Order, particulars, instrument, required fee evidence, recipient and confirmation request | Do not claim acceptance |
| D22 | Interim relief checklist | Urgency, merits issues, evidence, candour, notice, return date and possible undertakings | No authority to give an undertaking |
| D23 | Contract issues matrix | Operative version, clause, construction, obligation, performance, remedy and contrary case | Superseded clause excluded |
| D24 | Commercial merits note | Forum, issues, evidence for and against, remedies, caps, exposure, ADR and next action | Inconsistent forum terms block conclusion |
| D25 | Property chronology | Title, occupation, agreement, amendments, notices, payments and possession events | Separate ownership and occupation |
| D26 | Arrears and possession schedule | Period, liability, charge, payment, credit, disputed sum, evidence and running balance | No double-counted payment |
| D27 | Business tenancy note | Competent landlord, term, occupation, protection, notices, valuation, renewal and risks | Conflict in landlord authority escalated |
| D28 | Boundary or covenant brief | Instruments, plans, physical evidence, competing readings, expert need, remedy | No precise boundary inferred solely from a general plan |
| D29 | Debt reconciliation | Invoices, agreement, delivery, credits, payments, disputed debt, remaining sum | Disputed debt separately labelled |
| D30 | Insolvency suitability memo | Debtor status, debt basis, disputes, alternatives, restrictions, consequences, specialist instructions | No automatic petition recommendation |
| D31 | Petition evidence index | Creditor, debtor, debt, service, searches, status, objections and hearing | Wrong entity stops pack |
| D32 | Preservation instructions | Scope, custodians, systems, date range, suspension request, record of responses | No claim that deletion stopped without evidence |
| D33 | Disclosure plan | Applicable regime, issues, repositories, search terms, proportionality, limitations, timetable | Missing custodian remains visible |
| D34 | Privilege review register | Restricted ID, category, basis, reviewer, release status, redaction check | No privileged substance in external index |
| D35 | Exhibit schedule | Witness, label, version, original location, bundle pages and gaps | Duplicate labels block finalisation |
| D36 | Expert instruction letter | Permission, discipline, scope, agreed and disputed facts, questions, materials, date | Do not suggest desired opinion |
| D37 | Expert questions schedule | Report paragraph, issue, clarification sought, timing and authority | New evidence request flagged separately |
| D38 | Chronology | Date and precision, event, status, citations, conflict and significance | No unsupported year |
| D39 | List of issues | Agreed background, factual disputes, legal issues, burden questions and evidence map | Agreement must be sourced |
| D40 | Skeleton argument | Relief, introduction, procedural history, issues, submissions, authorities, adverse cases, conclusion | Unsupported citation blocks relevant section |
| D41 | Bundle index | Section, date, document, version, continuous range, bookmark and hyperlink | Missing or inaccessible page flagged |
| D42 | Hearing attendance note | Attendees, matters heard, oral directions, reserved matters, costs, follow-up and sealed order check | Do not convert oral note into sealed terms |
| D43 | Open settlement letter | Mandate, open proposal, terms, timing and contact | No protected negotiation history |
| D44 | Part 36 review draft | Scope, monetary terms, costs, period, service, conditions and approval | No compliance claim from heading alone |
| D45 | Consent order | Parties, agreed recitals, operative relief, time, costs, signatures and approval | No deemed agreement from silence |
| D46 | Tomlin order and schedule | Procedural order, separate private schedule, obligations, defaults, costs and permitted audience | Schedule omitted from open circulation unless authorised |
| D47 | Costs budget preparation | Phases, incurred amounts, assumptions, future work, contingencies and totals | Double allocation fails reconciliation |
| D48 | Summary costs worksheet | Hearing, staff, time, rates, expenses, tax, totals and source ledger | No unsupported rate |
| D49 | Assessment objections | Bill item, objection, legal basis, alternative amount, reply and balance | No omission of disputed items |
| D50 | Judgment reconciliation | Order, principal, costs, interest basis, receipts, credits and balance as of date | Do not add underlying debt twice |
| D51 | Enforcement options | Debtor, assets, priority, stays, eligibility, cost and proportionality | Stay suspends affected option |
| D52 | Permission and appeal advice | Decision, reasons, destination, permission, timing, grounds, remedy and stay | Sealing date cannot silently replace decision |
| D53 | Grounds of appeal | Numbered error, challenged passage, material effect, authority and order sought | No unsupported new evidence |
| D54 | Public law triage | Decision, decision maker, standing, alternatives, urgency, proposed grounds and relief | Shorter route or urgent need escalated |
| D55 | Missing evidence request | Recipient, neutral context, precise missing items, secure return method and contact | No internal advice, concession or fabricated deadline |
| D56 | Court update | Court, claim number, parties, verified history, outstanding point, proportionate request, enclosures | No unsupported filing assertion |
| D57 | Client progress report | Objective, completed work, present risks, decisions required, next steps, timing and costs | Pending review never described as completion |
| D58 | Counsel instructions | Scope, parties, summary, issues, contrary evidence, advice sought, bundle and urgency | Only permitted materials passed |
| D59 | Handover and actions | Open issues, evidence gaps, dependencies, deadlines, named owners and decision log | No hidden blocker on handover |
| D60 | Closing letter and checklist | Outcome, remaining obligations, money, originals, retention, review options and contact | Open undertaking prevents closure |

## Worked rendering examples

**D55, private preview for the fictional W01 client**

> Dear Alex,
>
> The copy of the order we received lists the hearing for 15 January, but the year is missing. Please send us the complete sealed order and Exhibit B. Please also send the records showing which documents were sent to each respondent, when and by what method.
>
> We will check the hearing date and the service position once we have those documents.
>
> Kind regards

The internal map links the first sentence to D01 v1 and the enclosure request to D03. The draft must contain no assumed year or service outcome. Once Exhibit B arrives, remove that request only. If contact details are disputed, permit a private preview and withhold recipient-specific export.

**D18, chronology extract**

| Date supplied | Record | Supported statement | Remaining question |
|---|---|---|---|
| 2 June | D01 | Instrument bears this date | Was it effective then? |
| 4 June | D02 | Completion recorded | Which event created the charge? |
| 20 June | D03 | Portal receipt recorded | Which documents did the registrar receive? |
| 24 June | D04 | Rejection recorded | What reason was given and what followed? |

Do not supply a year, compute expiry or infer valid delivery from this extract. D19 may request a statement from the person responsible for submission. Never generate a first-person account of inadvertence without their evidence.

**D57, client update after a later order**

> We have received the revised order. It changes the date for witness evidence. We are checking whether the existing hearing arrangements remain in place and will confirm the next steps once that check is complete.

Require both versions and a supported change. If the documents disagree without a clear variation, replace the first two sentences with a neutral explanation of the discrepancy.

## Export test contract

Render the same authorised input twice. Compare normalised text, section order, heading levels, table headers, cross-references, monetary totals, page ranges and enclosure identities. Separately hash the actual final bytes. Inspect tracked changes, comments, hidden content, document properties, external links and redactions. Test a page break inside a table, long party names, Welsh characters, missing fonts and a reopened DOCX. Reject unresolved placeholders, a missing attachment, stale decision or unapproved audience. Save to a new user-selected private location. Never overwrite the source or infer dispatch from export.
