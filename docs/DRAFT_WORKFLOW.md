# Evidence-bound draft previews

This offline tool assembles plain text for fictional records. The renderer has no send, sign, file, serve or export command. A separate [combined review](PRACTICE_WORKFLOWS.md) can produce an internal Word copy. The output is a private preview for a lawyer to compare with the original evidence. It is unsuitable for unreviewed use or real client material.

## Exercise the library

From the repository root, use Python 3.10 or later.

```sh
python3 -m src.draft_workflow --catalogue
python3 -m src.draft_workflow --request examples/draft-synthetic.json
python3 -m src.draft_workflow --example D18
python3 -m unittest discover -s tests -p test_draft_workflow.py -v
```

The first command identifies the workstreams, actor, audience, title, control question and ordered sections. The second previews a neutral request for a complete order and exhibit. Its text preserves the missing year. The third prints a fully populated fictional chronology request, including the input digest for the check record. It does not calculate a charge registration period or infer acceptance.

Each D01–D60 entry joins the [manifest and body](../templates/drafts/catalogue.json), [sample wording](../templates/drafts/examples.json) and [expected text hashes](../templates/drafts/expected.json) by ID. The sample factory expands the compact examples into complete requests. Regular rendering never loads the sample wording as a fallback. Existing standalone templates remain available. For comparison see [service cover](../templates/cover-service.md), [court update](../templates/court-update.md) and [registrar enquiry](../templates/registrar-charge.md). The numbered previews are sectioned working documents. Letters separate the salutation, opening, reviewed paragraphs and closing from the private review record.

## Positive and adverse controls

```python
from src.draft_workflow import example, render

request = example('D07', workflow='W06')
preview = render(request)
assert preview['status'] == 'provisional_human_review_required'
print(preview['text'])
request['reviews']['checks']['template_control'] = False
assert render(request)['text'] is None
```

Repeat for each ID using its own adverse control. For D07 a proposed admission needs express authority. For D12 retain the proposed status of the terms. For D46 keep the private schedule within the review team. For D60 an open undertaking blocks closure. A reviewer must record the actual check independently. The engine checks the supplied control outcome and cannot establish these facts from prose.

## Input contract

- Use the example as the exact JSON shape. Supply the synthetic flag, case team actor, matter ID, permitted workflow and template, version digest, audience, addressee and review date. Only the catalogue audience is supported. Never put hidden comments, private strategy, privileged material or unapproved enclosures in a letter. Recipient scope is checked for every paragraph.
- Provide one complete, preselected paragraph per named section, with document ID, version, locator, date, audience, clearance, current flag and SHA-256 of its exact UTF-8 wording. Each document may contribute multiple distinct locations at a single version. A duplicate location or unsupported section blocks assembly. All sections are mandatory in this version. To use attributed wording set type to attributed and supply the speaker. Any unresolved contrary material goes into conflicts and withholds the whole draft. Resolve it against original evidence before another review.
- Only approved_wording and attributed paragraph types are supported. The engine does not generate legal assertions or verify an authority, pinpoint, calculation, admission, mandate, chronology, signature, fee, judicial decision, privilege status or statement of truth. Use separate research and evidence review. Keep unsupported conclusions out of the supplied wording. Any references to enclosures are plain descriptions. No files are attached.
- Review scope, identity, disclosure, accuracy, currency, enclosures and the template-specific adverse control. Supply literal Boolean values. The review record includes a reviewer reference, the same date and the canonical SHA-256 from binding(request), which covers all fields except reviews. It detects stale input but cannot authenticate a reviewer or prevent a caller recomputing it. A caller's statement of approval never grants permission to act. Recheck the original record, contact and live source independently.
- Exit 0 means a preview or lookup succeeded. Exit 2 with a blocked JSON result means no text is available. Exit 1 signals an invalid file or lookup. Invalid CLI syntax can also exit 2. Preserve the full request, returned provenance, request digest and text digest privately. Never disclose the full response as correspondence.

When updating the library, review the catalogue against the workstream products and adverse controls, inspect each changed text in full, then update the catalogue digest and affected golden hashes. Repeat the positive, missing-section, wrong-audience, stale-review and adverse tests. DOCX and PDF rendering, redaction, signed approvals, adjudication and controlled export are outside this preview.
