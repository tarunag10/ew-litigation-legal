# C08 order-bound time review

Use this local exercise with fictional cases. Start with the [order register](ORDER_REVIEW.md) and its source documents. The preview cross-checks one supplied fixed instant. A direction to serve evidence, a hearing and another respondent's evidence remain separate.

```sh
python3 -m src.order_clock examples/order-case.json examples/order-review.json examples/order-clock.json
python3 -m unittest discover -s tests -p test_order_clock.py -v
```

The [request](../examples/order-clock.json) identifies the exact matter, recipient, capacity, obligation, order and clause. The command checks the case and reruns the order comparison before selecting a single candidate. The selected direction must have an exact London instant, a compatible offset and lifecycle evidence. Enter all known exceptions. An unresolved exception, competing direction in scope, stay, missing expected order, incomplete time or mismatched request withholds the preview. Unresolved case blockers stop it too. The command retains urgent dates supplied in a structurally valid, matching case.

Supply `--watch PATH` to check a local clock monitoring snapshot against today in UTC. Stale or unavailable observations and pending relevant changes withhold the candidate. Without this option the output explicitly records the missing source check.

The example moves R1's evidence from 8 to 15 January 2027 at 16:00. R2 remains on 8 January. The R1 hearing stays at 10:00 on 15 January. Referencing the superseded clause C1 with the new register produces no candidate. Test the earlier and later versions together using test_variation_leaves_other_obligations_unchanged.

## Reading the result

- Exit 2 with valid true means a blocked working preview. Exit 1 means no candidate. Invalid command syntax can also exit 2. The result cannot certify a deadline, trigger service or authorise an external action.
- Record the snapshot, source IDs, dependency digest, request and trace privately. For a later review, use the updated clause IDs and provide the previous dependency_sha256 as prior_dependency_sha256. Every call recomputes the result. The change field compares the supplied digest with the scoped dependencies. It cannot authenticate previous work. The full case digest may change while an unrelated obligation remains unchanged.
- The preview calls the existing fixed-time directions path. It never infers a midnight deadline, adds a relative period, rolls an express time over a weekend or supplies a trigger to another clock. It checks the pinned 2027 [calendar](T02_TIME_AND_CALENDAR.md). Source currency and court-specific exceptions require separate verification.

## Court office evidence

Only filing clauses take an office object in this pilot. Set office to null for other kinds. For a filing supply opens and closes as London offset-bearing instants plus anchor, a standard exact document reference with document_id, document_version, locator, quote, start and end. The quote must equal the canonical compact JSON of the following fictional data.

```json
{"closes":"2027-01-15T17:00:00+00:00","court":"fictional court","day":"2027-01-15","matter_id":"SYN-001","opens":"2027-01-15T09:00:00+00:00"}
```

For a closure use null for both instants. Closed, unverified, wrong-day, split-hour or out-of-range intervals require human review. The opening instant is included. At the closing boundary the tool withholds a candidate. This conservative software check makes no determination of filing timeliness. See [CPR 2.8 and 2.9](https://www.justice.gov.uk/courts/procedure-rules/civil/rules/part02). Verify the applicable order, court, channel, opening evidence, complete record, source currency and legal effect independently. The software cannot infer the correct type of act from prose or detect an omitted order outside the declared inventory.
