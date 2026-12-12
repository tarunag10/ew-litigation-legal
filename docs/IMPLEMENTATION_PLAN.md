# EW Litigation: end-to-end implementation plan

Status: implementation started; no phase is complete solely because this plan exists. This is a supervised research and drafting toolkit, not a certified legal service. A qualified practitioner must verify legal propositions, source currency, matter facts, decisions and work product. No autonomous filing, service, sending, signing, advice approval or deadline certification. Public repository data must be fictional or approved public material. Preserve the existing research-only rights notice and existing starter material.

## Baseline and design principles

The starter has route notes, a historical source register, five schemas, eight fictional evaluation prompts, ten offline tests and a narrow provisional date function. It does not implement agents, validated handoffs, live model evaluations, complete case handling, comprehensive deadline calculations or formal proofs. The Conveyancing repository supplies the patterns for scoped roles, deterministic evidence checks, conservative blocking, source change review and separate measures of code versus model performance. Contract Intelligence supplies LEAN, intake and issue-record patterns. Adapt concepts to litigation; do not transfer property-specific legal classifications or copy restricted third-party material.

## Phase 1: Core evidence and case model

- Define a versioned synthetic matter record: jurisdiction, court, route, stage, parties and role, document identifiers, versions, readable coverage and locators, chronology, source authorities, issues, actions, dependencies and review states.
- Give findings stable keys and factual statuses: evidenced, asserted, missing, unverified or conflicting. Distinguish facts from legal propositions, inference and proposed action. Preserve adverse evidence and alternative dates.
- Introduce litigation-specific severity and urgency dimensions; distinguish a concern, an unresolved check and a true action-blocker. No empty blocker list equals authorisation.
- Implement fail-closed structural and cross-record validation, including duplicate IDs, evidence/document relationships, exact quote anchors, authority dates, conflicts and missing review. Avoid storing or discovering private matter files automatically.
- **Acceptance:** synthetic passing and failing examples; tests for partial documents, invalid locators, missing and conflicting evidence, stale/unknown authority and invented approvals. State what the validator cannot establish.

## Phase 2: Workflow routing and practice packs

- Model stages from pre-action through issue, service, statements of case, case management, disclosure/evidence, applications, hearing, judgment, enforcement and appeal. Stage presence is not completion. Capture not-applicable reasons and reviewer decisions.
- First add narrowly defined Part 8, company restoration and company-charge profiles using the existing notes, official forms directory and source references; mark unknown route or specialist court as provisional. Add general civil and specialist court profiles only when reviewed.
- Create matter intake, chronology, evidence inventory, issues/actions, orders, service records, correspondence and hearing preparation templates. Official forms remain links to the official publisher, not recreated prescribed forms.
- **Acceptance:** route selection tests, stage and document matrix coverage, sample incomplete and complete synthetic matters, no automatic legal route decision.

## Phase 3: Legal authorities and change control

- Upgrade source records with exact provision/pinpoint, publisher, authority type, jurisdiction, effective and commencement dates, transitional and superseded status, retrieval/check date, review status, owner and applicability. Research the live official CPR, practice directions, relevant legislation, court guides and forms with a solicitor; retain unverified status where unavailable.
- Implement an explicitly enabled, rate-limited, read-only watcher on public URLs. Record retrieval status and fingerprint; a page change queues human legal review, never updates substantive rules. Failed fetches and first-run baselines must remain distinguishable from no change.
- Add legal review record, source expiry/recheck procedure, release notes and an incident process for a stale source or defective calculator.
- **Acceptance:** deterministic offline watcher fixtures (changed, unchanged, missing baseline, failure), no network in default tests, a reviewable source change record and an observed actual workflow run before claiming monitoring is operational.

## Phase 4: Service and deadlines

- Separate actual event, issue, relevant service step, deemed service, receipt, filing, response and hearing. Record method, time zone, evidence, complete holiday coverage, exceptions and court orders.
- Write reviewed, source-pinned specifications before each calculation. Keep the existing limited date calculation; add methods or time calculations only after jurisdiction, rule versions and exceptions are independently reviewed. Unknown input or incomplete coverage must produce no definitive date.
- Cross-check against independently derived synthetic examples, boundary/property tests and, when practical, an independent implementation. Court orders and manual decisions carry provenance and never silently override evidence.
- **Acceptance:** no unsupported input produces a confident date; demonstrate weekend/holiday, boundary, conflicting-evidence and exceptional cases; record separate legal and software review.

## Phase 5: Supervised roles and handoffs

- Define role registry and narrow prompts for intake, evidence, research, route, service, deadlines, drafting, coordination and QA. Define required checks, evidence scopes, source access and handoff dependencies.
- Validate schemas, stable finding keys, quote anchors, authority status and mandatory checks. Fail closed on invalid, missing, conflicting or unresolved material. The coordinator cannot authorise action or clear a failed gate by consensus.
- Provide an offline sequential planner and a caller-supplied runner interface with explicit role scopes and limits. No provider SDK, background execution, network access, tool invocation, sending or matter persistence by default. Independent QA means a separate approved execution with appropriate access; otherwise label it unverified.
- **Acceptance:** positive and adversarial mocked role traces, missing role, malformed output, leakage and fabricated evidence tests. Documentation distinguishes deterministic checks, actual isolation and lawyer review.

## Phase 6: Evaluation and benchmarking

- Convert starter scenarios into versioned, synthetic cases with blinded candidate inputs and private-to-grader expected findings, evidence IDs, required checks and critical failure flags. Add complete positive controls, missing documents, source staleness, injection, contradictory dates, methods and orders.
- Grade evidence traceability, material issue recall, false-positive and false-negative blockers, source status, handoffs, confidentiality and unauthorised action. A fabricated material fact or authority, ignored blocker or invented approval is a critical failure irrespective of averages.
- Add an expert rubric, reproducible run manifest, versioned corpus, fixed holdout and documented baseline. Compare single-role and team approaches only with equal evidence and explicit differences in cost, context and calls.
- **Acceptance:** grader tests including forged results and blanket blocking; live runs, independent solicitor review and repeated trials separately recorded rather than implied by unit tests.

## Phase 7: Formal model and cross-checks

- Specify a finite abstract business-day calendar and input assumptions for the currently supported date model. State precise invariants and the boundary between mathematical proof and legal interpretation.
- Implement Lean proofs without `sorry` for the selected abstract properties, and shared fixtures or a reviewed conformance harness against Python. Include edge conditions and intentionally faulty implementation checks.
- **Acceptance:** Lean toolchain and proofs build in a reproducible environment, cross-language checks actually run, and limitations explain that proofs do not establish current law, facts or equivalence without evidence. If a toolchain is unavailable, preserve the reviewed specification and mark proof/build unverified.

## Phase 8: Packaging, security and release

- Add project adapters only for hosts whose discovery is actually tested. Keep a canonical skill and launchers to avoid drifting duplicate instructions. Test clean installation, paths, package contents and supported Python versions. Retain private-data and copyright boundaries.
- Add CI for offline tests, static checks and packaging; optionally a separate explicitly enabled source-watch workflow with least-privilege permissions. Pin third-party actions to reviewed commit SHAs and avoid third-party workflows with write tokens.
- Publish a versioned release only after tests, source and rights review, change log and legal/practitioner acceptance. Document features as experimental until their gates pass; no release or plugin installation is implied by a source commit.
- **Acceptance:** clean checkout tests, build and host-specific smoke records, human review evidence and rollback instructions. Do not assert integrations or audits that were not run.

## Working sequence and status

Work in numbered phases; commit and push reviewable increments. Each increment updates this plan with actual evidence, unresolved issues and next steps. Preserve user changes and the public research-only licence. Legal validation, live-model benchmarking, provider access, independent practitioner review and real host isolation require actual approved resources and must remain open if unavailable. No source, test, proof, approval or execution is to be invented.

- Plan published in commit `f1d56171b5f7de82bed72ab2fd15c76fed5700f6`.
- Phase 1: initial offline matter and versioned case-graph validation, chronology, conflict and action records, shape schema and synthetic examples added; broader schema coverage, semantic validation and practitioner review remain open.
- Phase 2: three profile navigation aids, outstanding stages and initial stage-record checks added; a candidate document matrix, blank records and quote-anchored checks connecting case graph and reviewed stages added; substantive legal applicability and practitioner-reviewed workflows remain open.
- Phase 3: source-metadata placeholders and audit, offline fingerprint comparison, opt-in bounded public-source retrieval, a blank review record and maintenance guidance added; a CPR2 retrieval attempt returned no fingerprint in the restricted environment; GitHub CPR2 fingerprint retrieval succeeded (run 49025194186); manual baseline run 49025430238 and subsequent unchanged comparison run 49025492540 succeeded, and a broader weekly 20-source watch and issue review queue were tested on a branch; run 49035182201 established normalized baselines and run 49035408329 restored them and reported no changes or retrieval failures. Main run 49035666764 established its baseline and completed the issue synchronization step; the scheduled run remains to be observed. No legal source review has yet been verified.
- Phase 4: existing limited date function retained and an experimental provenance check for distinct event records added; no new legal deadline calculation model or practitioner validation completed.
- Phase 5: role plan, fixed common safeguards and role briefs, self-reported checks, a separate evidence-linked scoped handoff validator and a synthetic-only callback harness added; evidence-linked validation is integrated into the synthetic runner and grader; no provider, runtime isolation, source verification or independent QA implemented.
- Phase 6: eight experimental structured cases, candidate-input extraction, a corpus fingerprint manifest, a bounded callback evaluation loop, an expert rubric and a handoff-status recomputing grader added; no live model or independent practitioner evaluation run.
- Phase 7: a narrow Lean selection proof, finite Boolean calendar examples and three bounded Lean/Python fixtures passed on Lean 4.28.0 in GitHub Actions run 49026826739. Full calendar properties, general implementation correspondence, legal interpretation and independent review remain open.
- Phase 8: offline CI passed on Python 3.10, 3.11 and 3.12 for commit `31cf226aa781b15beba72cb720c8d677f6823150` (GitHub Actions run 49022727432); offline source-package drift and profile-reference checks added; host installation, security and legal release reviews remain outstanding.

Initial increment tested locally with `python3 -m unittest discover -s tests -v` on Python 3.9.6. This does not establish legal correctness or model performance; the Python 3.10–3.12 GitHub Actions matrix passed for the first implementation increment; later commits require their own checks.
