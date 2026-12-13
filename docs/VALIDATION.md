# Validation and limits

Run `python3 -m unittest discover -s tests -v`. For fictional examples, run `python3 -m src.matter examples/matter-synthetic.json`, `python3 -m src.workflow part8` and `python3 -m src.team part8`. The record validator checks explicit fields and exact strings within supplied text. It does not establish that a document is authentic, complete, that a locator is correct, that the quotation supports the conclusion, or that an authority was genuinely checked. 'Verified' is a caller assertion. It never authorises an action.

`src.team` checks a proposed set of role-labelled handoffs, not that model calls or independent QA occurred; a synthetic-only caller-supplied callback runner is included, but no model provider or access isolation is included. Its checks are self-reported. The evaluation grader checks case labels and self-reported flags; it cannot detect a fabricated claim independently or certify legal quality. Human review of original documents and current law is mandatory. Do not put real matters in this repository, logs or public CI.

GitHub Actions runs the offline checks and the Lean model. For the proof scope and the boundary between software checks and legal interpretation, see `docs/FORMAL_MODEL.md`.

`src.deadline_record.validate(record, matter)` checks an explicit event type, offset-bearing timestamp, recorded time zone, event basis, evidence anchor, authority references and reviewer assertion. Conflicting or incomplete inputs remain blocked. It does not calculate a deadline, check that an offset matches a time zone, establish service validity, verify an authority or authenticate a reviewer. It does not automatically apply an order or choose between competing dates.

`schemas/event-record.json` describes the inputs read by `src.deadline_record.validate`. `schemas/deadline.json` describes a separate proposed deadline obligation and does not supply that validator's event format. `examples/event-synthetic.json` is intentionally provisional and requires review. Shape checks and the event validator do not establish legal applicability or compute an obligation's deadline.

The matter and case-graph command-line readers reject duplicate JSON keys, non-finite numbers, invalid UTF-8 and files larger than 2 MiB. These checks apply to those command-line readers; Python callers and other JSON entry points must enforce their own input bounds. Event records reject unknown top-level and evidence-anchor fields. JSON Schema conformance, schema/runtime parity for all fields and named-zone offset checks remain separate work.
