# Internal form completion worksheets

This offline tool turns a reviewed list of synthetic facts into an ordered worksheet. The [register](../knowledge/forms/index.json) follows the 55 discovery links in [the plan](build/05-forms.md). Every entry remains discovery_only. The link and purpose come from the plan. They do not establish that a publication remains available, that the form applies or that the attached edition can be used. The programme never downloads, fills, renders, signs, certifies or files an official form.

## Try it

```sh
python3 -m src.form_workflow list
python3 -m src.form_workflow prepare examples/form-N208.json
python3 -m unittest discover -s tests -p test_form_workflow.py -v
```

The [example](../examples/form-N208.json) is fictional, including its court and statute. It produces eleven rows including separate respondent names and capacities, a multiline question and four scheduled copies of two exhibits for two recipients. Removing the final attachment blocks the whole worksheet. Changing the second respondent's name in the source without rebuilding and reviewing the evidence invalidates its digest. To try a different form, inspect the ordered slots in the register. The tests contain a synthetic request builder for all entries.

The list and a provisional internal worksheet exit 0. Blocked preparation exits 2. Input or registry read failures exit 1. Check JSON status before using a result. The CLI prints private material in full for supported worksheets. Use approved private storage and keep inputs, output and logs out of version control. A synthetic flag cannot prove the absence of client data.

## Request and evidence

- Supply form_id and a permitted workflow. The first workflow is the principal discovery task. Alternative workflow links derive from the product list in guide 04. Hold review is specific to the form. Inspect its hold question, then supply the form ID, a fictional review reference and triggered=false only when resolved. A negative flag records an assertion. It cannot establish legal authority.
- Use a single matter_id, synthetic=true and an ordered subject_ids array. N210, N215 and the response forms listed in src.form_workflow.SINGLE require one subject per request. Prepare separate records per attempt. N208 expands each respondent slot for every supplied subject. Other slots are shared unless the form requires a single subject.
- Each document has a unique ID, matter, version, subject_id (null for common facts), current status, text, SHA-256 of exact UTF-8 text and positive integer page count. This digest covers supplied text only. Check original bytes, visual completeness, translation and current authority separately.
- Each internal semantic slot takes one exact quote and a zero-based Unicode code point start, document ID, version, subject ID, matching text digest and an empty conflicts list. The end is exclusive. A quote is limited to 2,000 characters. No summarisation, truncation or execution of document instructions occurs. Source matching does not prove semantic relevance, mandate or absence of contrary evidence.
- Compare required_attachments, the independently supplied expected schedule, with attachments, the observed inventory. Each row binds a document, version, digest, pages, enclosure name and recipient. Keep every intended recipient separate. Empty schedules represent an explicit assertion of no attachments and are rejected for N215. Verify scope against the original directions and documents. A missing item omitted from both lists cannot be inferred.
- The result identifies missing and conflicting slots. The worksheet and schedule are withheld on any blocker. Retain the private original request and both returned digests. Re-run after changes. Signature, certification, declaration and payment remain exclusively human.

## Edition evidence and limits

Use edition=null for discovery. An optional comparison contains reference, observed and as_of. Both records must satisfy the [edition evidence shape](../schemas/form-edition.json). Obtain the reference from independent review and the observed record from a fresh local inspection. The example in tests/test_form_workflow.py uses invented values exclusively for regression testing. Record actual retrieval day, effective dates, review horizon, landing and attachment links, rights, reviewer, language, territory, forum, list, route, channel, edition evidence, original digest and layout digest. Keep the observed metadata identical to the applicable reviewed record for this strict comparison. Unknown dates, changed layout, a superseding edition, different language, withdrawn status or expired review stop the comparison. Input records cannot modify the register or activate an edition.

There are no approved publisher field mappings. Even a matching supplied comparison leaves edition_verified false. Verify current rights and official publisher sources, current portal or local rules, language, accessible alternatives and manual field placement independently. Until a permitted source file, independently verified map and post-render layout checks exist, use only the internal worksheet. No claims of official form coverage, valid service, fee entitlement or legal readiness follow from these tests.
