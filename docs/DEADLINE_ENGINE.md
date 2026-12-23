# Supervised authority and deadline review

Use synthetic data only. This is a calculation and review tool. It cannot authenticate a reviewer, establish law at a particular instant, approve a matter, diary a final deadline, file or serve. Never feed one preview into another. A valid result is still blocked.

## Exercise one calculation

```sh
python3 -m src.deadlines examples/deadlines/C03.json
python3 -m src.deadlines examples/deadlines/C03.json --watch ../watch-clocks/watch-state.json --as-of 2026-12-23
python3 -m unittest discover -s tests -p test_deadlines.py -v
```

The second command illustrates a historical replay. Provide a matching, independently obtained clock state from [public monitoring](WATCH_ENGINE.md). Without a state the arithmetic is explicitly unverified. With a state the command withholds a date on registry mismatch, missing baseline, pending change, failure or observation date mismatch. The reference day defaults to UTC today. Passing an earlier day tests a snapshot only. A clock category conservatively checks all its registered dependencies. A successful scan cannot verify the holiday data, legal effect or operative version.

The first example starts on Thursday 25 March 2027. The trigger does not count. The finite England and Wales calendar excludes 26–29 March and counts 30 and 31 March. The output includes the request digest, primary rule and URL, monitored IDs, raw date, arithmetic trace and outstanding controls. Save the original request privately with the result to recover the exact inputs. Exit 2 means a blocked preview, 1 means no calculation. Invalid command syntax also exits 2. Inspect the JSON status and valid flag. Never treat an exit code as approval.

Provide an ISO date, a trigger evidence reference, one facts object, reviewed orders status and empty conflicts and exceptions lists. Unknown or extra fields fail. Inspect the actual documents first. The flags describe assumptions only. To cross-check an event, pass --case with a v2 case. The event must be evidenced, match the ID, kind and date, and pass structural case checks. For example change C07 to E1 and 2027-01-15 and use examples/workspace-case-synthetic.json. This link does not verify the method, attachments, service address, consent or party. Existing evidence-gated service and recipient checks remain independent. The order flag does not interpret order text.

## Calculation inventory

Use [one request per category](../examples/deadlines/). The exact civil trigger, act and period table is in [procedural_clocks.py](../src/procedural_clocks.py). The [source map](../knowledge/clock-sources.json) contains official URLs. Numerical examples are assertions in [test_deadlines.py](../tests/test_deadlines.py), with further [specialist tests](../tests/test_specialist_clocks.py).

| ID | Implemented boundary | Stop for review |
|---|---|---|
| C01 | CPR 2.8 forward and backward counts, excluded endpoint and short periods | Backward without event exclusion, unsupported calendar or uncertain office |
| C02 | CPR 7.5 domestic step and external service | Extension, missing corresponding date or uncertainty about completion |
| C03 | CPR 6.14 second qualifying day after relevant step in England and Wales | Different territory, document class, alternative direction or uncertain step |
| C04 | CPR 6.26 post, exchange, delivery, personal, fax completion and permitted electronic transmission | Unknown method, timestamp without offset, mismatched London date or unresolved permission |
| C05 | Part 8 acknowledgment, concurrent evidence, jurisdiction indication without application and reply | Actual contest, party mismatch or varied evidence period |
| C06 | Parts 10, 15 and 20. Separate particulars, acknowledgment and defence, agreed defence extension and ordinary additional claim | Unconfirmed agreement, partial variation, contribution or counterclaim |
| C07 | Part 23 notice, without-notice set-aside and no-representations applications | Urgent relief or different order |
| C08 | Express order timestamp or relative directions, disclosure, witness, expert and trial milestones | Unresolved clause, unless order, stay or partial variation |
| C09 | Part 36 specified relevant period, clarification, payment and contested early withdrawal application | Trial proximity, overlapping offers and same-day sequence ambiguity. No implied expiry of acceptance |
| C10 | Parts 3 and 47 budget and discussion, commencement, points, reply, hearing and provisional assessment challenge | Different judgment trigger, separate order, summary or fixed costs |
| C11 | Part 52 appellant filing and service, three respondent filing triggers and separate service | Special routes, different court direction or unresolved permission event |
| C12 | Ordinary charge and two series triggers | Delivery, rejection and extended order require separate evidence |
| C13 | Court, administrative and refusal window | Exceptions and disputed eligibility |
| C14 | Simple contract, ordinary tort and specialty risk anniversaries | Multiple causes, disputed accrual, disability, standstill, acknowledgment or other modifiers |
| C15 | Protected business tenancy section 25 and 26 application boundaries | Notice validity, territory, protection or extension uncertain |
| C16 | General and planning judicial review, personal set-aside and individual/company waiting periods | Immediate specialist review. Outer limits never resolve promptness or entitlement |

See [specialist scope](SPECIALIST_CLOCKS.md). No general next-working-day rule applies in this engine. For an eligible filing, office may be an object such as
`{"act":"court_office","evidence_ref":"fictional-opening-record","open_days":{"2026-12-25":false,"2026-12-26":false,"2026-12-27":false,"2026-12-28":false,"2026-12-29":true}}`.
A continuous evidenced sequence from the raw date through opening is required. Only office_only_candidate shifts. Verify channel, closing time and any parallel service duty separately. London time uses the system zone database. No inference of midnight from a date. The 2026–29 [holiday snapshot](https://www.gov.uk/bank-holidays) was transcribed on 23 December 2026. Recheck exceptional holidays and local closures. The older service utility retains its separate calendar bounds.

## Private authority history

```sh
python3 -m src.authority_ledger init ../fictional-reviews
python3 -m src.authority_ledger resolve ../fictional-reviews examples/workspace-authority-synthetic.json ../watch-general/watch-state.json
python3 -m src.authority_ledger impact examples/workspace-case-synthetic.json ../watch-general/watch-state.json
```

Use a new owner-only directory outside the checkout. Review the scope, version interval, commencement, amendments, transitions, source class, exceptions and precise source text. The candidate binding covers the scope including event date, version and source metadata. An independent host would need to authenticate the reviewer and protect the ledger head against rollback. This local research store provides neither guarantee. Do not use real approvals.

The synthetic round trip in [HistoryTests](../tests/test_authority_decision.py) supplies a dated test-only version. For an append use `python3 -m src.authority_ledger append ../fictional-reviews ../fictional-decision.json` with the exact ten decision fields in that fixture. Supply unique decision_id, reviewer_ref, state (accepted, rejected or revoked), binding_sha256, content_sha256 from the public observation, reviewed_on and valid_until inclusive, and Boolean conditions_met, exceptions_excluded and reviewed_open_end. A revocation must follow an acceptance for the same binding and content. Record the returned chain head independently. Replaying a duplicate ID or backdating a replacement fails. The newest decision supersedes previous ones even if expired. Compare the current same-day public observation with the decision again on resolution. The shipped undated propositions remain unresolved. No legal decisions ship with this change.

Impact lists private IDs requiring recheck through authority, finding and action links. Use --prior with the watch state retained at review. A different digest, divergent history or intervening technical decision requires recheck. Without that state any recorded decision for the source triggers conservative recheck. This projection only assesses technical observations. An empty list cannot detect missing links or drafts outside the graph. Keep its output private. See [proof scope](CLOCK_PROOFS.md) for the distinction between formally checked arithmetic, finite comparisons and legal judgments.
