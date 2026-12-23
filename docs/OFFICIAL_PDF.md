# Private PDF drafts from publisher blanks

The [edition register](../knowledge/forms/pdf.json) covers 54 English PDF attachments and 181 selected text fields, checked on 23 December 2026. It records the publication attachment, SHA-256, page count and each field's zero-based page, exact widget name and rounded rectangle in points. The [worksheet register](../knowledge/forms/index.json) gives the corresponding GOV.UK landing page. [COMP1](https://www.gov.uk/government/publications/apply-to-wind-up-a-company-that-owes-you-money-form-comp-1) has an OpenDocument form. Use its original editable file and worksheet.

## Exercise N208

From the checkout in an environment with Python 3.12, use a fresh destination outside the checkout. The review PDF remains editable and unencrypted. Use fictional data only.

```sh
python -m pip install -r requirements-pdf-test.txt
python -m src.form_pdf list
python -m src.form_pdf fetch N208 --destination ../blanks
python -m src.form_pdf fill examples/form-N208.json ../blanks/N208-blank.pdf --destination ../drafts
```

Only fetch needs network access after installation. It checks that the pinned attachment is still linked from GOV.UK and that the bytes match. A local blank may become outdated after download. Recheck before use. The offline command writes N208-review.pdf and prints a receipt with the input, source and output hashes and populated keys. Preserve it privately with the original request. A modified file requires fresh review. On POSIX use owner-only directories. Existing files are never overwritten.

For any other mapped form use its exact code, for example the following.

```sh
python -m src.form_pdf example N244 > ../exercise-N244.json
python -m src.form_pdf fetch N244 --destination ../blanks
python -m src.form_pdf fill ../exercise-N244.json ../blanks/N244-blank.pdf --destination ../drafts
```

## Field selection

Start with a [worksheet request](FORM_WORKFLOW.md). The generated exercises demonstrate the evidence structure. Numbered Test values are distinct placement probes. They have no legal significance.

| Form | Automatic entries from worksheet facts |
| --- | --- |
| N208 | Forum, applicant, respondent names in subject order, then questions, statutory basis, relief and evidence in the details box |
| N210 | Issued reference and responding defendant |
| N215 | Documents served and recipient |
| N1 | Claimants and defendants. Check addresses and postcodes separately |
| N244 | Order sought and reasons on separate lines in question 3 |
| N293A | Court |
| Remaining PDFs | Explicit caption evidence only. Use list to inspect available keys |

For additional fields supply pdf_fields keyed by the register's semantic name. Each entry must contain document, version, sha256, start, quote and conflicts. Use a current common document with null subject_id, matching matter and exact quoted text. No override of automatic fields is accepted. N5 and N119 require pdf_territory set to England. Use the appropriate separate edition for other jurisdictions. A supplied edition comparison must match the pinned English attachment and the worksheet checks.

For a supervised pack include pdf_fields even when empty. Follow [combined review](PRACTICE_WORKFLOWS.md) with the full PDF request as the product. Review the projected text and map digest before saving the pack digest. Append `--workflow ../subject1.json ../subject2.json --previous "$PACK_SHA256"` to fill, with one workflow per subject in order. This repeats the review and rejects a changed pack. Standalone exercises have no pack receipt.

## Review and recovery

Compare every value visually with its source and printed label. Empty unused_mappings means all mapped fields were exercised. Many other boxes remain manual. Check the route, parties, capacity, addresses, deadlines, court directions, fees, enclosures, signatures, declarations and filing channel independently. No signing, certification, payment, upload or submission is performed.

If the blank changes, the field is read-only, the text is too wide, a glyph cannot be verified or the appearance check fails, no new PDF is saved. Keep the full wording. For a worksheet copy remove only pdf_fields and pdf_territory from a separate input and run `python -m src.form_workflow prepare` with that file. Check the original edition and enter remaining information manually.

The public inspection runs weekly, on related pull requests in this repository and on demand via `python -m src.form_audit --allow-network`. It processes publisher blanks and generated fictional inputs in memory. PyMuPDF checks form-fill permission, widget geometry, text fit and visible changes. A disposable flattened copy checks extracted text. pypdf independently compares field values and types. Page images outside the mapped rectangles and a one-point margin must match at 72 dpi. These checks cannot determine legal meaning, semantic placement or appearance in every viewer. A failed inspection identifies the affected code and leaves the maps unchanged. Check availability, edition, rights and labels before updating the map and its integrity digest together. Repeat the audit and obtain independent review before operational use.

## Source terms

Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). See [GOV.UK terms](https://www.gov.uk/help/terms-conditions). Keep publisher notices intact. These private exercises use original blanks without redistributing templates or extracting logos and crests. Check specific notices, excluded rights and any third-party material separately. No publisher endorsement, individual permission grant or professional approval is implied.
