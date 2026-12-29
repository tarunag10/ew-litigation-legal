# Service evidence inventory

The legacy B08/T01 inventory compares intended packs with recorded attempts. It accepts an existing v2 case and a separate experimental v2 inventory. Run it only with private, access-controlled local paths.

```sh
python3 -m src.service_matrix CASE.json MATRIX.json
python3 -m unittest discover -s tests -p test_service_matrix.py -v
```

Use `src.service_matrix.validate(case, matrix)` for Python. Input errors return invalid and blocked (CLI exit 1). A valid inventory always returns blocked (exit 2), including when every row is provisionally complete. Output has no decision, no calculated deadline and no permission to serve. Keep reports private because they contain identifiers, times and case blockers.

## Shape and example

The [fictional fixture](../tests/test_service_matrix.py) constructs a complete case with two respondents and separate records. A second example below shows an incomplete inventory. Replace the illustrative digest with the case report's snapshot_sha256 for that exact case. Use a known party ID. Do not automatically rebind after a case change.

```json
{
  "schema_version": 2,
  "matter_id": "SYN-001",
  "snapshot_sha256": "replace-with-the-exact-case-snapshot-digest",
  "requirements": [{
    "id": "Q1", "recipient": "R1", "capacity": "respondent",
    "purpose": "service", "actor": "party", "territory": "england-and-wales",
    "document_class": "other", "method": "email", "address": "r1@example.invalid",
    "documents": {"D01": "1"}, "basis": null, "orders": null, "reviewer": null
  }],
  "attempts": [{
    "id": "A1", "requirement_id": "Q1", "status": "planned",
    "timestamp": null, "time_zone": null, "proof": null, "receipt": null,
    "challenges": []
  }]
}
```

Define the expected matrix separately from the attempts. Each requirement names one recipient and capacity, a purpose, actor, territory, document class, method, address and document ID to version map including annexes. Use null for unknown method, address, reviewer or order check. An empty order list means the caller reports none. Any supplied order anchor leaves interpretation open. The supported inventory vocabulary is court or party, claim_form or other, and post, email or personal. Unresolved or special methods and territories require separate review.

Retain each attempt under its own unique ID. States are planned, attempted, recorded, bounced, disputed and returned. Only recorded is a candidate for inventory completeness. A later attempt does not erase an earlier failure. A receipt never replaces step proof. Keep the original timestamp with explicit offset and named time zone. The London display is a conversion of that supplied instant only.

## Evidence boundary

Basis, proof, receipt and order references are ordinary v2 quotation anchors. Basis and proof additionally require exact compact JSON in the quoted source, with sorted object keys, UTF-8, no ASCII escaping of non-ASCII characters and no padding spaces. The basis record has the eight fields from SCOPE in src/service_matrix.py plus matter_id, documents, requirement_id and record set to basis. Proof uses the same fields with record set to proof, plus attempt_id, timestamp and time_zone. An exact match prevents a record from being reused for a different recipient, document set, address or attempt. No natural-language inference is performed. Preserve originals. Never manufacture a missing source record to pass these checks.

The existing 500-character quote bound applies. Longer records and unstructured material require manual review. The v2 inventory does not authenticate originals, assess the legal meaning of a quotation, prove consent, check that all recipients were listed, decide the effect of an order, resolve legal authority or certify the pack contents. The source and scope remain caller-supplied. The old service-record schema lacks these bindings and cannot be used as a substitute. Dedicated migration, signed-off rule decisions, specialist orders, receipt chronology and date eligibility remain separate work.

## Detailed service inventory v3

Use the [v3 schema](../schemas/service-matrix-v3.json) for the new reconciliation checks. The earlier matrix already uses version 2, so version 3 adds a separate expected roster and evidence checks. The adapter retains the original requirements and attempts and runs every v2 validation before the extra checks. Version 2 remains a diagnostic input with an explicit inventory gap. It cannot establish the v3 prerequisites.

```sh
python3 -m src.service_matrix examples/workspace-case-synthetic.json examples/workspace-matrix-v3.json
python3 -m unittest discover -s tests -p 'test_service*.py' -v
```

The [incomplete exercise](../examples/workspace-matrix-v3.json) exits 2. The first party's exclusion lacks evidence, respondent R1 has no separately scoped consent or contents proof, and R2 also lacks an attempt. The [positive controls](../tests/test_service_v3.py) generate the exact structured records from fictional inputs. No test record is suitable evidence for a case.

1. Obtain a party and pack inventory independently of the attempt log. Include every graph party with its capacity. Each required pack names the requirement ID, primary document, annex IDs and exact version map. Reconcile another reviewer's list of interested people against the graph first. The code cannot discover an omitted non-party. An empty required list needs an exclusion anchor. The expected compact JSON includes record set to excluded, matter_id, court, route, as_of, recipient and capacity. A missing expected requirement or party appears in inventory_gaps. Never interpret an empty row list as success.
2. Keep the original v2 basis and proof. In checks.requirements supply a row with the same ID as each requirement. Set representative to the named person or organisation, null for direct service, or unknown if unresolved. A named representative needs an acceptance record. Confirm address_changed is false only after checking changes. A changed or unknown address stays open. Require address_review for every method, consent for email and issued_copy for a claim form. Each reference is a v2 anchor quoting a compact JSON record with record equal to the field name and scope_sha256 as below. A contact address alone cannot meet these requirements.
3. Compute scope_sha256 using src.review_service.digest on a dictionary with keys scope, pack, hashes, court, route, orders and representative. Scope is the v2 basis record without record. Pack is the exact expected pack object, hashes maps all document IDs to their original byte SHA-256 values, and orders is the complete requirement order list. Preserve case sensitivity and list order. Check the actual instrument, identity, conditions and limits separately. A matching digest establishes only that the supplied data agree.
4. In checks.attempts provide each attempt ID, step_kind, contents, received and received_zone. The narrow recorded steps are sent for email, delivered for personal delivery and first_class_posted for post. An unspecified postal class remains unresolved. The contents anchor quotes record set to contents plus attempt_id, timestamp, time_zone, scope_sha256 and step_kind. Record any failure, challenge or return against the affected attempt and retain unsuccessful attempts separately.
5. Without a receipt keep receipt, received and received_zone null. With a receipt, the independent receipt anchor quotes the contents record with record changed to receipt and the fields received and received_zone added. The receipt must agree with its source zone and must fall between the step and review instants. Receipt and step have separate London displays. No deemed event follows automatically.
6. Read valid, errors, inventory_gaps, blockers and each row's inventory together. The result stays blocked for legal review. No eligibility or service conclusion follows from a complete inventory. Preserve the request and the exact case snapshot privately for review.

For PDFs the detailed pack check reuses the bounded local intake parser. It compares both parser page counts, native text, page order and complete page locations. Encrypted, malformed, mixed-content, cropped, blank, oversized or unavailable sources require manual review. A successful technical comparison does not attest to visual fidelity. The intake limits in [the evidence guide](EVIDENCE_INTAKE.md) apply.
