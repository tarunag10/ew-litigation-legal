# Fictional workspace exercises

These exercises extend B07, B10, B12 and B13. They require no network or model. Run the [encrypted workspace setup](PROTECTED_WORKSPACE.md) first. Use only synthetic material, keep the working directory outside the checkout and install requirements-vault.txt. The desktop and terminal can also edit plaintext exercise workspaces.

## Preserve an original

Run before editing the first sample revision.

```sh
printf 'Fictional exhibit' > "$BASE/input"
printf '%s' '{"document_id":"EX1","version":"1","origin":"Fictional bundle","received":"2026-12-01","privilege":"unknown","expected":null}' > "$BASE/meta.json"
python3 -m src.workspace --vault --root "$BASE/live" archive SYN-001 --revision 1 --source "$BASE/input" --input "$BASE/meta.json"
python3 -m src.workspace --vault --root "$BASE/live" originals SYN-001 --revision 1
```

The archive records the supplied provenance, size and byte digest against the current revision. Document ID and version pairs in this archive are immutable per matter. Use a new version for corrections. The revision inventory is exact and does not carry items forward. Existing case JSON and text anchors remain unchanged. The archive is a separate collection of unexamined originals. It cannot establish correspondence with an extracted page, resolve a missing document or supply proof for a clock. Use ordinary ingest for supported small files. No parsing, OCR, opening or automatic export of archived content occurs. The Python retrieve(vault, header) function returns exact bytes for a matching inventory entry.

Limits are 16 MiB per original, 256 originals and 32 MiB for the entire logical vault including base64 overhead and history. Leave space for future revisions. Each write replaces the encrypted snapshot. Take a fresh backup after changes and restore it into a new directory using the current release. Older readers reject archives with original records. Backups created before archiving cannot recover subsequent additions. Deleting the input is never automatic.

## Confirm a revision

```sh
python3 -m src.workspace.app --vault --root "$BASE/live" --edit --terminal
```

Enter `1 edit`, then `scope`, then `Compare the two fictional notices`. Read the old value, new value and review status. Enter SAVE to append or any other response to cancel. Omit --terminal for the desktop Edit intake button. Reopen Changes and recheck dependencies. Only scope, client_objective, current_task, decision_owner, party_capacity and court_list are editable here. Values must be printable, nonblank and at most 500 characters. Changing an owner label grants no permissions.

## Verify detached reviews

The vault still has a single local owner. Verification checks signatures for specific review roles. It does not control OS access, authenticate the operator or prove the signer's qualifications. A trusted operator independently provisions a policy and its canonical SHA-256 digest through separate channels. Never take the pin from the review submission. A user able to replace both can choose their own reviewers. Revoke a key by distributing a replacement policy and pin. Old envelopes must then be signed again. No private key is stored here.

Use policy version 1 with a members object keyed by lowercase IDs. Each member has role (case_reviewer, grader or adjudicator), key (unique raw Ed25519 public key as 64 lowercase hex digits), from and until (inclusive ISO dates evaluated in UTC), and revoked (boolean). See [the executable synthetic example](../tests/test_reviewer.py). Use src.review_service.digest for all JSON bindings. The external signer signs the exact bytes from src.reviewer.message(pin, role, reviewer, binding, payload). Return an envelope containing only reviewer, payload and signature (128 lowercase hex digits).

```sh
python3 -m src.reviewer subject "$BASE/live" SYN-001 2
python3 -m src.reviewer case "$BASE/live" SYN-001 2 policy.json "$PIN" signed.json
python3 -m src.reviewer panel plan.json answers.json policy.json "$PIN" panel.json
```

For a case, the binding is the digest of the subject output. Verify the case revision, report and exact revision archive inventory first. The payload has finding (checked, escalate or needs_evidence) and a printable note of up to 1,000 characters. Recompute after any change. Retain the signed record and receipt separately. The receipt is a point-in-time check and never releases or approves a document.

For a [blinded evaluation](LEGAL_EVAL.md), give graders opaque ticket IDs and answers. The coordinator supplies digest([plan,answers]) as the run binding and digest([digest(plan),ticket,answer]) for each ticket. Each grader signs a complete dictionary from ticket ID to their own existing review row. Submit an array of two distinct grader envelopes, then optionally an adjudicator envelope covering disputed tickets only. An unresolved disagreement or any critical incident prevents a pass. A signed panel does not attest actual model execution or independent human identity. Exit codes are 0 for successful verification, 1 for invalid input or verification failure and 2 for unmet panel controls. Preserve failing results as well as passes.
