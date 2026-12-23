# 05. Official form discovery and completion

[B11, B14, B15](01-delivery.md) · [Workflow IDs](04-routes.md)

These are separate discovery tickets. A link identifies a publisher page, not an approved form edition. Scope includes civil claims and adjacent specialist routes. Do not present all results as suitable for a matter. Some procedures require a portal, local variant, prescribed wording or specialist direction. If the publisher has withdrawn a form preserve the historical record and disable selection. Do not generate a lookalike, copy protected content or reuse a previous case's completed PDF.

## One form per change

1. Create a proposed knowledge/forms/index.json and schemas/form-edition.json. Store form_id, publisher, official landing URL, applicable territory, language, court, list, route, actor, stage, purpose, format, portal alternative, edition evidence, effective dates, retrieved_at, attachment URL and digest, rights decision, reviewer reference, review horizon and superseded_by. Validate uniqueness by form, territory, language, edition and digest. Add access alternatives for inaccessible PDF or portal-only editions.
2. Start at discovery_only. Check the [HMCTS directory](https://www.gov.uk/government/collections/court-and-tribunal-forms), [County Court collection](https://www.gov.uk/government/collections/county-court-forms), [CPR forms](https://www.justice.gov.uk/courts/procedure-rules/civil/forms), relevant rule, direction, court guide and current channel. Log contradictions. An available PDF alone cannot establish permission to file by PDF.
3. Separate reviewed_link, mapped_for_preview, approved_for_draft, stale and withdrawn states. Require explicit evidence for each transition. A changed template digest invalidates its map and affected previews. Keep manual instructions usable if automated filling is unavailable. No public CI downloads of client documents.
4. Add one map per permitted edition. Use semantic slot IDs and verified publisher field IDs or measured coordinates. Record source path, evidence anchor, transform, conditional requirement, max width and lines, allowed values, repeat handling, reviewer and missing-value behaviour. Never invent PDF field names. Fields for signature, certification, fee payment and personal declarations stay for the authorised person.
5. On a permitted local copy, preflight every value before writing. Compare the original and rendered pages, page count, labels, unchanged regions and extractable text. Reject truncation, collisions, missing fonts, invalid dates, page rotation errors and incorrect selection boxes. Where the layout cannot be verified, return an ordered completion worksheet. Never flatten away fields needed by a recipient.
6. Keep a separate schedule of attachments with version, required condition, expected page count, enclosure name and recipient. A form complete in isolation does not mean the pack is complete. Produce an internal issue list and a private draft only. No auto-submission.

## Candidate register

Use the form code as the sub-ticket suffix, for example B11.F.N208. The middle column lists data to establish, not an assertion that every item is a field on the official form. Each last column is a regression. Every mapping also needs a supported, missing-input, wrong-edition and changed-layout test.

| Code | Workflow and intended use | Source facts for mapping | Stop or branch when |
|---|---|---|---|
| [N208](https://www.gov.uk/government/publications/form-n208-claim-form-cpr-part-8) | W01 Part 8 claim | Parties, court, question, statutory basis, remedy, evidence list | Mandate or material dispute unresolved |
| [N210](https://www.gov.uk/government/publications/form-n210-acknowledgment-of-service-cpr-part-8) | W01 response | Issued reference, respondent, position, jurisdiction, evidence | Another respondent's copy or special route |
| [N210A](https://www.gov.uk/government/publications/form-n210a-acknowledgment-of-service-part-8-costs-only-claim) | W01 costs-only response | Confirm costs-only route and party | Ordinary claim selected |
| [N215](https://www.gov.uk/government/publications/form-n215-certificate-of-service) | W01 service record | Recipient, exact documents, step, method, address and proof | Only intention or receipt known |
| [N510](https://www.gov.uk/government/publications/form-n510-service-out-of-the-jurisdiction) | W05 service abroad triage | Basis, territory, permission question and jurisdiction | No reviewed basis for this particular route |
| [N1](https://www.gov.uk/government/publications/form-n1-claim-form-cpr-part-7) | W05 Part 7 issue | Claimants, defendants, remedy, value, interest, particulars | Wrong forum, channel or incomplete value basis |
| [N9](https://www.gov.uk/government/publications/form-n9-response-pack) | W06 acknowledgment | Served pack, participant, intended response | Part 8 or contested jurisdiction left unchecked |
| [N9A](https://www.gov.uk/government/publications/form-n9a-form-of-admission-specified-amount) | W06 specified admission | Admitted sum, mandate, means and proposal | No express admission instructions |
| [N9B](https://www.gov.uk/government/publications/form-n9b-defence-counterclaim-specified-amount) | W06 specified defence | Allegation responses, payment proof and counterclaim | Unspecified claim |
| [N9C](https://www.gov.uk/government/publications/form-n9c-admission-unspecified-amount-and-non-money-claims) | W06 unspecified admission | Scope of admission and quantum position | Amount inferred from correspondence |
| [N9D](https://www.gov.uk/government/publications/form-n9d-defence-counterclaim-unspecified-amount-and-non-money-claims) | W06 unspecified defence | Disputed allegations and counterclaim | Wrong response pack |
| [N211](https://www.gov.uk/government/publications/form-n211-claim-form-additional-claims-cpr-part-20) | W06 additional claim | Additional parties, relief, permission and service | Permission unresolved |
| [N213](https://www.gov.uk/government/publications/form-n213-acknowledgment-of-servicepart-20-claim) | W06 additional claim response | Additional claim reference and responding party | Main claim response substituted |
| [N225](https://www.gov.uk/government/publications/form-n225-request-for-judgment-and-reply-to-admission-specified-amount) | W05 specified judgment request | Route, service, response, payments and eligibility | Part 8, active defence or disputed service |
| [N227](https://www.gov.uk/government/publications/form-n227-request-for-judgment-by-default-amount-to-be-decided-by-the-court) | W05 unspecified judgment request | Route, service, response and assessment | Amount classification unknown |
| [N235](https://www.gov.uk/government/publications/form-n235-certificate-of-suitability-of-litigation-friend) | W05 litigation friend | Capacity, proposed person and suitability evidence | Conflict or uncertain capacity |
| [N244](https://www.gov.uk/government/publications/form-n244-application-notice) | W07 application | Order sought, reasons, evidence, hearing and notice | Specific form required or basis unknown |
| [N16A](https://www.gov.uk/government/publications/form-n16a-application-for-injunction-general-form) | W07 injunction application | Proposed terms, urgency, evidence and notice | Undertaking or without-notice authority unresolved |
| [N5](https://www.gov.uk/government/publications/make-a-claim-for-possession-of-a-property-form-n5) | W09 possession | Applicant, occupiers, property, grounds and jurisdiction | Wrong territorial rules |
| [N119](https://www.gov.uk/government/publications/give-details-of-a-claim-for-possession-of-a-rented-residential-property-form-n119) | W09 rented property | Occupation terms, notices, arrears, grounds | Mortgage route substituted |
| [N120](https://www.gov.uk/government/publications/form-n120-particulars-of-claim-mortgaged-residential-premises) | W09 mortgage possession | Security, terms, ledger and correspondence | Unverified lender or balance |
| [N121](https://www.gov.uk/government/publications/form-n121-particulars-of-claim-trespassers) | W09 trespass | Land, occupation, entitlement and chronology | Potential tenancy unresolved |
| [N11](https://www.gov.uk/government/publications/form-n11-defence-form) | W09 possession defence triage | Issued response pack, occupation and defence | Specialist variant applies |
| [N11M](https://www.gov.uk/government/publications/form-n11m-defence-form-mortgaged-residential-premises) | W09 mortgage response | Mortgage, payment evidence, proposals | Rented property response selected |
| [N11R](https://www.gov.uk/government/publications/form-n11r-defence-form) | W09 rented property response | Tenure, arrears disputes, disrepair and evidence | Territorial or procedural mismatch |
| [N180](https://www.gov.uk/government/publications/form-n180-directions-questionnaire-small-claims-track) | W12 small claims directions | Court notice, parties, witnesses and hearing needs | Track unresolved |
| [N181](https://www.gov.uk/government/publications/form-n181-directions-questionnaire-fast-track-and-multi-track) | W12 other track directions | Track, issues, witnesses, experts and timetable | Old edition or wrong allocation |
| [N263](https://www.gov.uk/government/publications/form-n263-disclosure-report) | W12 disclosure report | Locations, custodians, volumes, costs and proposals | Specialist regime unclassified |
| [N265](https://www.gov.uk/government/publications/form-n265-list-of-documents-standard-disclosure) | W12 standard disclosure | Search scope, inspection, withheld and unavailable items | Privileged content exposed |
| [N266](https://www.gov.uk/government/publications/form-n266-notice-to-admit-facts-admission-of-facts) | W12 facts and admissions | Exact fact schedule and express authority | Unauthorised concession |
| [N268](https://www.gov.uk/government/publications/form-n268-notice-to-prove-documents-at-trial) | W12 proof at trial | Document IDs, disputed authenticity and timing | Ambiguous document identity |
| [N20](https://www.gov.uk/government/publications/form-n20-witness-summons) | W13 witness summons | Witness, date, venue, evidence and service arrangements | Permission or expense handling unresolved |
| [N170](https://www.gov.uk/government/publications/form-n170-listing-questionnaire-pre-trial-checklist) | W14 trial checklist | Directions compliance, witnesses, listing and estimates | Outstanding direction described as complete |
| [N242A](https://www.gov.uk/government/publications/form-n242a-notice-of-offer-to-settle-section-1-part-36) | W15 offer | Scope, amount, costs, time and authority | Generic offer assumed compliant |
| [N260](https://www.gov.uk/government/publications/form-n260-make-a-summary-assessment-of-costs-youve-incurred) | W16 summary costs | Time, rates, disbursements, tax, stage and hearing | Missing ledger or duplicate item |
| [N252](https://www.gov.uk/government/publications/form-n252-notice-of-commencement-of-assessment) | W16 assessment commencement | Entitlement, bill, parties and service | Entitlement uncertain |
| [N258](https://www.gov.uk/government/publications/form-n258-request-for-provisional-general-detailed-assessment) | W16 assessment request | Bill, objections, status and assessment type | Incorrect assessment route |
| [N245](https://www.gov.uk/government/publications/form-n245-application-for-suspension-of-a-warrant-and-or-variation-of-an-order) | W17 vary or suspend | Order, payments, warrant and financial evidence | Wrong remedy |
| [N293A](https://www.gov.uk/government/publications/form-n293a-combined-certificate-of-judgment-and-request-for-writ-of-fieri-facias-or-writ-of-possession) | W17 enforcement transfer | Judgment, balance, court, remedy and eligibility | Restriction or stay unknown |
| [N316](https://www.gov.uk/government/publications/form-n316-application-for-order-that-debtor-attend-court-for-questioning) | W17 individual questioning | Debtor identity, order and balance | Corporate debtor |
| [N316A](https://www.gov.uk/government/publications/form-n316a-application-for-order-that-officer-of-the-debtor-company-attend-court-for-questioning) | W17 company officer | Debtor company, officer and supporting records | Debtor and officer conflated |
| [N325](https://www.gov.uk/government/publications/form-n325-request-for-warrant-for-possession-of-land) | W17 possession warrant | Operative order, occupation and conditions | Suspension or permission issue |
| [N325A](https://www.gov.uk/government/publications/form-n325a-request-for-warrant-for-possession-of-land-following-a-suspended-order-for-possession) | W17 suspended possession | Suspension terms and breach evidence | Breach disputed |
| [N337](https://www.gov.uk/government/publications/form-n337-request-for-attachment-of-earnings-order) | W17 earnings | Debtor, employer, balance and eligibility | Employment unknown |
| [N349](https://www.gov.uk/government/publications/form-n349-application-for-third-party-debt-order) | W17 third-party debt | Parties, suspected debt and basis | Unsupported ownership |
| [N379](https://www.gov.uk/government/publications/form-n379-application-for-charging-order-on-land-cpr-part-73) | W17 land charging order | Title, interests, debt and affected persons | Similar name without title match |
| [N380](https://www.gov.uk/government/publications/form-n380-application-for-charging-order-on-securities-cpr-part-73) | W17 securities charging order | Securities, ownership and debt | Land form substituted |
| [N161](https://www.gov.uk/government/publications/form-n161-appellants-notice-all-appeals-except-small-claims-track-appeals-and-appeals-to-the-family-division-of-the-high-court) | W18 appeal | Decision, route, permission, grounds and relief | Specialist or small claims route |
| [N162](https://www.gov.uk/government/publications/form-n162-respondents-notice-for-all-appeals-except-appeals-to-the-family-division-of-the-high-court) | W18 respondent | Appellant material, respondent position, reasons and relief | Wrong destination |
| [N164](https://www.gov.uk/government/publications/form-n164-appellants-notice-small-claims-track-only) | W18 small claims appeal | Allocation evidence, decision and grounds | Track assumed |
| [N461](https://www.gov.uk/government/publications/apply-for-a-judicial-review-of-a-decision-form-n461) | W18 judicial review triage | Public decision, parties, alternatives, urgency and remedy | Used as an ordinary appeal |
| [N434](https://www.gov.uk/government/publications/form-n434-notice-of-change-of-solicitor) | W19 representation change | Parties, representation, addresses and instructions | Authority or notice unresolved |
| [RT01](https://www.gov.uk/government/publications/apply-for-administrative-restoration-to-the-register-rt01) | W02 administrative restoration | Number, applicant, eligibility and outstanding requirements | Court route required |
| [MR01](https://www.gov.uk/government/publications/register-particulars-of-a-charge-mr01) | W03 charge particulars | Company, instrument, dates and particulars | Wrong entity, historic route or application to extend time |
| [COMP1](https://www.gov.uk/government/publications/apply-to-wind-up-a-company-that-owes-you-money-form-comp-1) | W11 company petition triage | Creditor, company, debt, dispute and jurisdiction | Personal bankruptcy, contested debt or absent specialist approval |

## Worked map for B11.F.N208

Use only a synthetic worksheet until a permitted original edition is verified. Example facts are deliberately fictional. The names below are internal semantic keys.

| Semantic slot | Source | Example behaviour |
|---|---|---|
| applicant.name | Reviewed party record plus D02 paragraph 1 | North Quay Example Ltd. A changed company number requires reconciliation. |
| respondent[n].capacity | Party and capacity evidence for each subject | R1 company and R2 individual remain separate. An address alone cannot identify capacity. |
| forum | Validated court, list and route decision | Missing list opens forum.review. No default court. |
| question | Reviewed issue and instruction IDs | Ask for interpretation of clause 4 only. An unapproved damages claim cannot be added. |
| relief | Current authorised relief schedule | Preserve alternative relief as alternatives. Conflicting instructions block. |
| evidence | Ordered exhibit manifest | Exhibit B missing keeps the enclosure check open. |
| certification | Human-only area | Leave for completion. No saved signature or inferred consent. |

Use a second test with a long Welsh name, accented characters, multiple addresses, two respondents and a multiline question. Verify text and ink boundaries at normal and enlarged view. If a continuation page is permitted, show its link and page total. Otherwise stop before overflow. For N210 bind only the responding subject. For N215 never reuse the recipient or enclosure array without confirming identical proof. For N244 keep the requested order, evidence and hearing estimate in separate facts. For MR01 do not treat the particulars workflow as the court extension application.

## Further discovery queue

Research EX50 fee guidance, EX160 remission, costs precedents H, R and T, specialist disclosure documents, English and Welsh possession variants, lease renewal and property tribunal routes, insolvency statutory demands, personal petitions, service abroad documents, court-specific guides, applications for transcripts and enforcement variants. Give each territory and edition its own manifest before use. A missing code means discovery required. Never guess one. Add compact completion notes, an accessible text alternative, one fictional filled worksheet, one intentionally incomplete worksheet, a layout comparison and retrieval history per supported edition.
