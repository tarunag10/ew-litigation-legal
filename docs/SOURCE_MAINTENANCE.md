# Source maintenance

The existing source register is a historical research snapshot, not proof of present law. At point of use, a qualified reviewer checks the official source, actual provision and pinpoint, jurisdiction, commencement, amendments, transitional rules, court guide and order. Record reviewer, date, source, legal character, scope and uncertainty; retain superseded records.

The offline `python -m src.source_watch baseline.json observed.json` compares caller-supplied SHA-256 fingerprints. It never fetches URLs, establishes authorship, detects legal significance, approves a source or changes the register. `changed_review_required`, `baseline_missing`, `fetch_failed` and `not_checked` are distinct. A caller must preserve the previous baseline on failure. Any future network retrieval requires an approved source list, sensible rate limits, redirect and confidentiality controls, and explicit opt-in; no scheduled source watcher has been enabled.

Review flow: detect candidate change; inspect primary law and applicability; record a qualified legal decision and tests; publish a versioned update. For an error, mark the affected rule suspended, assess impact on affected matters, add a regression case and document the correction. An unchanged hash is not verification of current law.
