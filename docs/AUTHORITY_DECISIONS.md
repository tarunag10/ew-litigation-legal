# Authority version diagnostics (B04, initial slice)

Use `python3 -m src.authority_decision PATH` from the repository root with a private UTF-8 JSON scope file. Example fictional request:

```json
{
  "rule_id": "cpr.6.14",
  "jurisdiction": "england-and-wales",
  "court": "fictional-court",
  "route": "part8",
  "document_type": "claim-form",
  "party_role": "claimant",
  "trigger": "service_step",
  "event_date": "2026-12-20",
  "as_of": "2026-12-23"
}
```

These are the only fields. Use the London event date already reconciled to the source timestamp. The as-of date is the date of the requested review. The tool does not verify either against matter evidence. Use exact scope identifiers. Unknown dates, extra approval fields, unreadable input and malformed registries return invalid with exit 1. A structurally valid query exits 2 and always stays blocked for independent matter review. The current register leaves dates and court unresolved. There is no production approval provider.

## Interpreting the report

`resolve_authority(request)` in [authority_decision.py](../src/authority_decision.py) reads the bounded registry files and runs both existing audits. It lists every registered version of the requested rule with source, pinpoint, inclusive interval, conditions, exceptions and reasons. A definite territory, court or interval mismatch can exclude a row. An unresolved competing row prevents selection even if another has a review. No assumption of universal applicability is made for an unknown court. Future events remain blocked. Keep reports private.

The binding digest covers the exact requested scope including event date, full proposition and corresponding source record using sorted compact UTF-8 JSON. A later as-of date requires a new observation but may reuse an otherwise unchanged review within its finite horizon. Changing a different source leaves the binding unchanged unless the overall register fails audit. This digest describes dependencies only. It does not authenticate a reviewer or the publisher.

The private evidence reader returns nothing in production. Only [synthetic tests](../tests/test_authority_decision.py) replace it. Its future host would have to supply a current observation for the exact registered URL and source with a known content digest, affirmative availability and no pending change. A separate decision must identify the reviewer and decision, bind that digest and the scope, be accepted and in date, and cover conditions and exceptions. An explicitly null end additionally requires an explicit reviewed open end and finite review horizon. A missing field is never enough. Matching synthetic evidence reports a decision digest and verification date. Even a unique match leaves the matter decision null.

No network retrieval, persistent decision ledger, authenticated reviewer, daily clock verification, legal interpretation, private matter dependency index or automatic release is supplied. The existing [rule checks](RULE_REGISTER.md), case validation, service calculation and source-watch decisions remain unchanged. A trusted host, amendment and transitional evidence and separate matter-specific review are necessary before considering any downstream use.
