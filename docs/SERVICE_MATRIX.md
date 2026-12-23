# Service evidence inventory

This first B08/T01 increment compares intended packs with recorded attempts. It accepts an existing v2 case and a separate experimental v2 inventory. Run it only with private, access-controlled local paths.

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

The existing 500-character quote bound applies. Longer records and unstructured material require manual review. This tool does not authenticate originals, assess the legal meaning of a quotation, prove consent, check that all recipients were listed, decide the effect of an order, resolve legal authority or certify the pack contents. The source and scope remain caller-supplied. The old service-record schema lacks these bindings and cannot be used as a substitute. Dedicated migration, signed-off rule decisions, specialist orders, receipt chronology and date eligibility remain separate work.
