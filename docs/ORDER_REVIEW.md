# B08 order comparison

Run this fictional Part 8 example locally from the repository root.

```sh
python3 -m src.order_review examples/order-case.json examples/order-review.json
python3 -m unittest discover -s tests -p 'test_order*.py' -v
```

The first command intentionally exits 2 for human review. Exit 1 means the supplied register or case is invalid. The private JSON result includes verbatim evidence and should remain in approved storage. No order is certified, no diary entry is written and no procedural rule is selected here.

## Worked example

| Clause | Scope | Record after comparison |
|---|---|---|
| C1 | R1 evidence | Superseded in the supplied chain by C4. Retain the original 8 January time. |
| C2 | R1 hearing | Still listed for 15 January 2027 at 10 am London time. |
| C3 | R2 evidence | Still recorded for 8 January 2027 at 4 pm London time. |
| C4 | R1 evidence | Candidate revised time on 15 January 2027 at 4 pm London time. The previous wording appears alongside it. |

The comparison uses explicit references. Uploading ORD2 first produces the same rows. Delete the link from C4 to C1 and the two competing directions become a conflict. Omitting ORD2 while retaining both expected IDs withholds every candidate. A draft agreement, proposed consent order or unresolved instrument is never treated as a sealed replacement.

## Input contract

Use the example pair together. An unchanged order register belongs to precisely one case snapshot.

- Supply schema_version 1, matter_id, snapshot_sha256 from src.review_service.digest(case), expected_order_ids and orders. Check the expected inventory separately. Two empty lists are a caller assertion of no orders. An omitted structured summary still present as a whole line in the case raises scope_untrusted. Missing or inconsistent transcriptions prevent reliance on the declared scope across the register. A document absent from both the case and the register remains undetectable.
- Each order has a unique id, form, made, sealed, received, operative, summary and clauses. Supported form values are sealed_order, unsealed_order, draft_consent_order, agreement and unknown. Keep each lifecycle event separate. Use a London timestamp with its explicit UTC offset, a calendar date for date-only evidence or null for unknown. A missing instant, inconsistent offset, future lifecycle event or unresolved chronology prevents a candidate. Do not assume that an order starts at sealing.
- Each clause has a globally unique clause_id, recipient, capacity, obligation_id, kind, due_at, anchor and replaces. Use the same stable obligation ID across variations. Kind is evidence, hearing, service, filing, disclosure, stay or other. Stays and other specialist directions require additional interpretation. The due_at field follows the same date precision convention and requires an express timestamp in the quotation before time projection. Do not invent timestamps for relative wording.
- Use one original evidence document per order. An anchor supplies document_id, document_version, locator, quote, start and end. Use the exact Unicode span with exclusive end. The existing evidence checks compare source bytes, location, version, text and PDF review where applicable. Restricted or unknown-access exhibits cannot supply displayed order text.
- The summary is a separate anchored structured transcription. Its quote must equal canonical_bytes of an object with id, form, made, sealed, received, operative, matter_id and clauses_sha256, decoded as UTF-8. The clauses digest covers the full list sorted by clause_id, including the original quotation anchors. Obtain the transcription after reviewing the original. A matching digest establishes consistency only. A fabricated transcription, omitted clause or inaccurate interpretation requires separate detection by a reviewer.
- Set replaces to null for a first direction. A variation names one earlier clause from another order with the same recipient, capacity, obligation and kind. Cycles and cross-scope links fail validation. Multiple roots or forks among sealed instruments report conflicts. Explicit chains with unresolved evidence remain unresolved.
- Review the whole result, including proposed directions and case blockers. The per-row dependency digest incorporates the scoped chain, source and transcription fingerprints, forum, route and jurisdiction. Changing an unrelated exhibit requires rebinding the register to the new case snapshot while preserving unaffected dependency digests. Recheck any changed direction against the original and obtain authorised review.

This bounded comparison accepts up to 100 orders, 200 clauses per order and 500 clauses in total. It does not decide legal priority, imply complete discovery, infer the effect of a stay or resolve ambiguous wording.
