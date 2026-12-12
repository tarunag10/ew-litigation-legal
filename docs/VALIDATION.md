# Validation and limits

Run `python3 -m unittest discover -s tests -v`. For fictional examples, run `python3 -m src.matter examples/matter-synthetic.json`, `python3 -m src.workflow part8` and `python3 -m src.team part8`. The record validator checks explicit fields and exact strings within supplied text. It does not establish that a document is authentic, complete, that a locator is correct, that the quotation supports the conclusion, or that an authority was genuinely checked. 'Verified' is a caller assertion. It never authorises an action.

`src.team` checks a proposed set of role-labelled handoffs, not that model calls or independent QA occurred; a synthetic-only caller-supplied callback runner is included, but no model provider or access isolation is included. Its checks are self-reported. The evaluation grader checks case labels and self-reported flags; it cannot detect a fabricated claim independently or certify legal quality. Human review of original documents and current law is mandatory. Do not put real matters in this repository, logs or public CI.

The GitHub Actions definition runs offline checks when enabled by GitHub, but its existence does not establish that it has run. No current legal validation, installed-host discovery, security audit, expert-scored model evaluation or Lean proof is claimed.
