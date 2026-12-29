# Security policy

This repository contains offline Python utilities, JSON schemas, planning documents and a portable
skill for supervised England and Wales civil litigation support. It is published for viewing and
research reference. No licence is granted beyond what [LICENSE](LICENSE) and applicable law allow.
The toolkit provides no warranty, no legal advice, no court filing or service capability and no
authenticated matter store. Every output requires qualified human review.

## Reporting a vulnerability

Do not open a public issue for a security problem. Report it privately through the repository's
GitHub Security Advisories ("Report a vulnerability") on
<https://github.com/tarunag10/ew-litigation-legal/security/advisories/new>, or contact the
maintainer through the GitHub account that owns this repository. Include:

- the affected file, command or workflow and the version or commit;
- a minimal reproduction using **fictional** data only;
- the impact you believe is possible and any suggested mitigation.

Never include client or matter material, credentials, tokens, private locations, private document
content or personal data in a report, log, issue, pull request, fixture or CI output. Keep
confidential material in approved private systems.

## Scope

In scope:

- command injection, path traversal, symlink or permission bypasses in the CLI and workspace code;
- unbounded or unsafe parsing of JSON, PDF, DOCX, EML or archive inputs;
- unsafe HTML rendering or URL handling in source-watch and review-issue helpers;
- credential or token leakage in workflows, logs or error messages;
- workflow permission escalation, script injection or cache/artifact trust problems;
- logic that could present an unverified, conflicting or blocked record as safe or approved.

Out of scope:

- the legal accuracy or currency of any source, rule, form, draft or arithmetic result — report
  those as ordinary issues with a source citation and human review note;
- vulnerabilities requiring an already-compromised host, maintainer account or private key;
- missing features or documentation improvements.

## Handling

Maintainers will acknowledge a private report, triage it, and coordinate a fix and disclosure
through the advisory. Do not publicly disclose an unfixed vulnerability. Any change that touches
legal positions, schemas or safety gates must preserve the repository's "blocked / human review
required" defaults and must not claim legal approval or authorisation to file or serve.
