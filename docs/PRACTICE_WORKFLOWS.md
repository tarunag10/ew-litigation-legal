# Running supervised practice checks

These are private, offline checks on fictional records for W01–W19. The [practice register](../knowledge/workflows/practice.json) defines separate actors, owners, checks and candidate products derived from the [practice guide](build/04-routes.md). It is separate from the three original route profiles. A workflow ID is never a replacement for the route in an existing matter or case schema.

## Walkthrough

```sh
python3 -m src.practice_workflow --plan W01
python3 -m src.practice_workflow examples/practice-workflow-synthetic.json
python3 -m unittest discover -s tests -p test_practice_workflow.py -v
```

The example requests one internal D05 preview for North Quay and subject R1. Each check links to a discrete synthetic note, including both exhibits, evidence for that subject and a separate source review. The terminal report provides a check ID, document ID and binding for each matched record. No output is sent anywhere. Exit 0 means a plan or provisional review, 2 with a blocked JSON result means reconciliation is needed and 1 means invalid data. Argument errors can also exit 2. Check the actual result.

Change the subject on the exhibits document to R2. W01.exhibits.wrong_scope now withholds D05. Restore R1 and change the source version to 2. The old review is stale until evidence and applicability are reassessed. Change the outcome of W01.factual_dispute to contested. The route lawyer must reconsider the disputed material before continuing. A successful check for R1 cannot be reused for R2.

## Request contract

Use [the complete example](../examples/practice-workflow-synthetic.json) and the exact keys in [practice_workflow.py](../src/practice_workflow.py). No implicit default applies to an omitted fact.

- Use schema_version 1 and synthetic true. Specify workflow, one actor in that profile, matter_id, one unambiguous subject reference, forum, territory (england, wales or england-and-wales), version of the recorded authority, assessment date as_of and next_review. W09 requires a specific country. Run separately for every required recipient or subject. Reconcile the inventory independently before drawing any wider conclusion.
- Select task intake, basis, evidence or product. Each later stage includes all earlier checks. A narrower task explicitly defers future checks with an owner and trigger. Supplied adverse or incomplete reviews still block. Only product accepts a product code. Set product to null otherwise. The product stage is a conservative full-file reconciliation including downstream evidence. If a step has not happened, do not invent it. Use the narrower result to request the missing information. Some early products cannot pass this full-file gate until the sequence has been reconciled.
- Supply risks as a list of unresolved references. Any listed risk or overdue review blocks progression. Explicitly examine the profile's adverse prompt. Do not mark unsupported exceptions or irrelevant steps as satisfied. There is no automatic exclusion or authority to defer an applicable prerequisite.
- For each check supply a text evidence record tagged with its check_id, matter and subject. One discrete record per check is required. Preserve original bytes in source_base64, the SHA-256 of the bytes and of the UTF-8 text, version, availability, supersession, coverage and exact locations. A competing version or unreferenced record must be reconciled. Keep the complete original inventory separately. No arbitrary evidence text is interpreted as an instruction.
- Record the reviewer, basis, outcome (supported, adverse, contested or unknown), check_id and exact anchor in reviews. Offsets are Unicode code points, start inclusive and end exclusive. For a supported review set binding to the result of binding(request, review, document, plan(request['workflow'])) after review. This canonical digest covers the context, registry, review excluding its binding, and source record. Changes to the task or actor require fresh review. Retain old inputs and results alongside their digests in private storage. Never automatically recompute a stale decision.
- Return to the named owner for each outstanding action. The report preserves stable issue IDs, the next review date, stage dependencies, outstanding risk count and a null decision. Never use its product code as approval of a court form edition, an entitlement to relief or permission to act.

The checks establish internal consistency of supplied attestations and anchors. A caller can generate synthetic records and digests. No tool here authenticates a reviewer, verifies an underlying source, interprets prose or establishes legal sufficiency. Subject matching cannot detect a reviewer mislabelling a document, an unreported risk or an omitted recipient. Product restrictions are conservative pilot filters. Apply the specialist procedure, current authorities, document controls and human review separately. A supervised W02 exercise still distinguishes service, court order, registrar delivery and register confirmation. W03 separates creation from submission, rejection and re-delivery. W17 separates judgment terms, payments, stays and assets. Neither a workflow selection nor a matched record automatically computes a deadline or transfers money.

## Combined review and Word copy

Run from the repository root. These two matching fictional files concern the delivery question for North Quay. The other stand-alone examples illustrate separate files and should never be mixed on the basis of matching sample IDs.

```sh
python3 -m src.practice_pack examples/draft-D05.json examples/practice-workflow-synthetic.json
```

Provide the product followed by one full product-stage workflow per subject. For forms the subject list must match in order. The module checks actor and scope consistency, product eligibility and each product selection review. After checking the actual recipient inventory and evidence, end the product_selection review basis with a space and product-sha256= followed by src.review_service.digest of the complete product request. Bind the review as above. A changed product requires fresh assessment. These are consistency checks on recorded assertions. They cannot detect an omitted subject, a false declaration or a substantive mismatch in prose. Never treat a recomputed digest as a review.

The result contains a private review record, output and pack_sha256. For an unchanged draft, use the digest retained after inspecting this result to produce an editable internal copy. Pass a new directory outside the checkout. The example assumes the reviewed digest is in PACK_SHA256.

```sh
python3 -m src.review_word examples/draft-D05.json examples/practice-workflow-synthetic.json --previous "$PACK_SHA256" --destination ../private-review-copy
```

The Word command recomputes the entire pack, writes only literal document text, and checks paragraph order and file bytes. It excludes provenance, review notes, macros and external links. The file is plaintext in a private directory. Review page breaks, style, identity, attachments and the original evidence in Word. Edits invalidate the recorded digest. The copy is never an official court form, a signed document or authority to send. See [PDF drafts](OFFICIAL_PDF.md) to bind a projected form to the reviewed pack.
