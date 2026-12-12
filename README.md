# England and Wales Litigation Legal Skill: starter 0.1

A standalone, synthetic-only foundation for supervised civil litigation work. Unzip and run `python3 -m unittest discover -s tests -v` from this directory. Python 3.10+ and the standard library suffice; no network or credentials. Start with SKILL.md, then practice and docs. `python3 -m src.service --step 2026-12-18 --holidays 2026-12-25,2026-12-28 --coverage-start 2026-12-18 --coverage-end 2026-12-31` demonstrates a date, not a legal opinion.

Includes modular guidance, official source register, structured JSON schemas, draft correspondence, decision trees, synthetic evaluation fixtures and a small fail-closed date prototype. The tests do not validate the law or prove court acceptance. It does not ingest documents, conduct searches, file, serve, send correspondence, run agents, calculate general deadlines or provide a Lean proof. Adapted architectural ideas, not a code copy or drop-in integration. Actual client information is not included. Seek qualified human review before any use on a matter.

Research snapshot 12 December 2026, based on the source texts available during research; actual point-in-time legislation, amendments, transitional provisions, specialist court guides, fees and procedural orders must be checked at use. Never use the bundled examples as instructions for a live matter.

## Plugin, workflow and rights

The portable skill is in `skills/ew-litigation/SKILL.md`; repository-relative resources are at the root. The Codex plugin manifest is `.codex-plugin/plugin.json`. See `core/OPERATING_STANDARD.md` and `knowledge/agents/PROTOCOL.md` for LEAN controls and supervised roles. Installation and host discovery have not yet been tested. Agent roles are guidance only, and evaluation fixtures have not been run against a model.

Published for viewing and research reference. All rights reserved; see [LICENSE](LICENSE), subject to applicable law, platform terms and any third-party rights. No general licence to use, copy or modify is granted.
