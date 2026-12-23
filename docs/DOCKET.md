# Supervised order and deadline review

B08 compares the supplied [service matrix](SERVICE_MATRIX.md) and [order register](ORDER_REVIEW.md) with a fictional case. The sixteen clock items in [guide 03](build/03-engine.md) now have one case-bound review command. It reuses the arithmetic in [the deadline engine](DEADLINE_ENGINE.md). No candidate is an approved diary entry or an input for a later clock.

## Try a partial variation

```sh
python3 -m src.docket examples/order-case.json examples/order-docket.json
python3 -m src.docket_eval
```

The first command exits 2 intentionally. It reports three separate London instants. R1's revised evidence direction is 15 January 2027 at 16:00. R2's evidence remains due in the exercise on 8 January at 16:00. The hearing remains on 15 January at 10:00. Look at clause IDs in the traces. Neither the date alone nor file upload order identifies the act to be reviewed. The second command runs 96 fictional controls and exits 0 when they pass.

For an existing [workspace](WORKSPACE_PILOT.md) use a private folder outside the checkout. These commands start a new synthetic exercise.

```sh
W="$(mktemp -d)/review"
python3 -m src.workspace --root "$W" init
python3 -m src.workspace --root "$W" import --case examples/order-case.json --request-id initial
python3 -m src.workspace --root "$W" docket SYN-001 --revision 1 --plan examples/order-docket.json
```

To compare revisions use the two original plan files. For example, append `--prior-revision 1 --prior-plan ../old.json` to a request for revision 2. Both plans must match their own snapshots. The workspace recomputes both against the installed engine and the same optional source observations. This compares inputs under one engine version. It does not reconstruct a historic source check. The comparison shows added, removed, unchanged, withheld and recalculated items without restoring a withdrawn date. The case revision is unchanged by either command. Keep the reports and plans privately. The supplied owner is a follow-up contact, never a reviewer credential.

## Review contract

A plan requires schema_version 1, matter_id, snapshot_sha256 from src.review_service.digest(case), orders, service and jobs. Include an order register even when a reviewer has checked and found no applicable orders. Supply null for service when no service attempts are being examined. At least one job or a version 3 matrix is required. Reconcile the intended job list independently. The program cannot discover an obligation absent from the inputs.

| Item | Required binding and limits |
|---|---|
| C01 | Named event, endpoints, direction and period. Review office availability separately. |
| C02 | Evidenced issue event and domestic claim-form step. Extensions or foreign service require separate review. |
| C03 | Claim form, primary and annex versions, address and authority records, issued copy, actual step and London day. |
| C04 | Other document, evidenced first-class post, personal delivery or permitted transmission. Keep actual receipt separate. |
| C05 | Part 8 route and a separately evidenced response or evidence trigger. |
| C06 | Part 7 route and an independent particulars or related event. Part 7 is accepted structurally for clocks. No new Part 7 workflow profile is implied. |
| C07 | Application trigger or hearing evidence. A competing hearing direction requires review. |
| C08 | One exact [fixed-time direction](ORDER_CLOCK.md) per recipient and obligation. This path uses 2027 coverage and checks filing office intervals. Relative or ambiguous wording needs review. |
| C09 | Separate offer event and explicit facts, including trial proximity where required. |
| C10 | Costs trigger and variant-specific conditions. Directions affecting filing or service require comparison. |
| C11 | Distinguish the decision, sealed notice, permission notification and filing events. A court-directed period needs separate review. |
| C12 | Use company-charge. Check the creation or series event. The preview cannot establish successful delivery or cure a rejection. |
| C13 | Use company-restoration. Separate court, administrative and refusal variants. Confirm eligibility, assets and exceptions independently. |
| C14 | Use separate obligation IDs for each cause and trigger. The earliest supplied illustration is withheld when a candidate is unavailable or a recorded accrual event is missing from the jobs. Check omitted causes independently. |
| C15 | Supply the territory and notice facts. A future termination date or proposed start can be a reference event. Check occupation and landlord identity independently. |
| C16 | The case court field must exactly match the forum code, such as administrative_court. Escalate immediately even if a date is returned. |

C11 and C14–16 use part7 or part8 as the underlying case context in this pilot. These codes cannot establish a specialist procedure. The [specialist engine](SPECIALIST_CLOCKS.md) still checks the request variant. Except for the C14 comparison, multiple events of the same trigger kind require manual reconciliation. An active direction for the same recipient prevents the specialist preview until reviewed. See the six additional inputs in evals/docket/C11.json through C16.json.

For C03 and C04 the matrix generates one row per requirement and attempt, including a missing-attempt row. No date is derived from the receipt. Unreconciled inventory, missing proof, a disputed attempt, multiple attempts on one requirement or a conflicting service direction prevent the relevant calculation. Do not treat a positive evidence check as proof that an address is lawful or that consent actually covers all attachments. Read the [Part 6 rules](https://www.justice.gov.uk/courts/procedure-rules/civil/rules/part06), [PD6A](https://www.justice.gov.uk/courts/procedure-rules/civil/rules/part06/pd_part06a) and [Part 7](https://www.justice.gov.uk/courts/procedure-rules/civil/rules/part07) for the applicable time and procedure.

Other jobs name category, recipient, capacity, obligation_id, owner, request and scope. Use a stable obligation ID across revisions. C08 supplies the order-clock request with scope null. For the other categories supply the original deadline request and a separate exact anchor in scope. Its quote must be the UTF-8 canonical JSON of src.docket.scope_record(case, job). That record binds the party, obligation, trigger, original event sources, forum, route and exact calculation inputs. It is a consistency check on a supplied review note. Independently review the source event and notes before use. The combined interface withholds general office adjustments, which need a separately evidenced opening history. See the [fictional inputs](../evals/docket) for the complete case and plan for each non-order example.

## Results and limitations

- Valid means the report can be inspected. Read blockers on the report and each row, including the supplied urgent dates. A null candidate is a withheld calculation. A past or same-day result requires immediate attention. Invalid input exits 1. The preview and withheld results exit 2. The application cannot send, approve, file, serve or update a calendar.
- Supply `--watch PATH` for current technical observations of clock sources. Unavailable, changed or stale observations withhold affected dates. Without it, candidates remain unverified arithmetic. Registry checks alone cannot establish legal currency, jurisdiction, exceptions, a complete calendar or office opening.
- All examples are fictional. The [evaluation module](../src/docket_eval.py) checks the corpus digest, candidate dates and adverse cases. It tests the software, without measuring model or practitioner performance. Independent factual, legal and operational acceptance remains outstanding.
