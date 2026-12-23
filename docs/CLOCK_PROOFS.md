# Calendar and review proof scope

The v4.28.0 toolchain in formal/lean-toolchain is the intended compiler. Run these commands from the repository root. The bridge builds the library explicitly, inspects theorem dependencies and runs the fixture program. No model, network request or live matter is part of the arithmetic.

```sh
python3 -m unittest discover -s tests -p test_clock_math.py -v
python3 formal/check_fixtures.py
```

| Contract | Formal definitions and claims | Python evidence |
|---|---|---|
| One Boolean per day after an excluded trigger | Litigation.BusinessDay uses zipIdx with a starting index. Bounds, strict order, lookup at positive offsets and length equal to the true count hold over arbitrary finite lists. | src.clock_math.business_after and a direct enumeration oracle over lengths 0–10 |
| Select the second qualifying date | second_none, selected_second and stable_second cover insufficient qualifying dates, membership, exactly one qualifying predecessor and stability under suffix extension. | 2,047 tagged calendar vectors, 14,329 projected weekday/holiday combinations and each start in the pinned snapshot |
| Reverse direction and additional excluded endpoint | The Boolean selection theorem uses traversal distance only. It has no Gregorian interpretation. | clear_days is also compared using both directions and one additional calendar day. Unit tests exercise leap and overflow boundaries. |
| Required task checks | Litigation.Review defines a finite list of check IDs and a task-specific lookup. Missing, duplicate, failed or stale required evidence, conflicts and an empty mandatory set preclude readiness. Combining unresolved lists retains their members. Review cannot authorise a task. | Abstract model only. No equivalence to a Python validator is asserted. |
| Single accepted source transition | advance changes at most one source with the expected old value. Reapplying the same transition is idempotent. | The premise is prior acceptance, not a proof of reviewer authority, content integrity or suitability of the change. |

The generated audit calls Lean's dependency printer for each named theorem and permits only propext, Classical.choice and Quot.sound. The source scan rejects incomplete proof markers and user-declared axioms. This is an engineering check rather than an audit of the compiler or installer. The CI action and toolchain are pinned in the repository. The upstream bootstrap path still requires separate provenance review.

The bridge requires one exact result per vector ID, rejects duplicate, extra, missing or malformed tags and compares with an independent enumeration. The mutation controls inject incorrect outputs for an included trigger, selection of the first day, an ignored closure and overextended coverage. These controls test the comparator. They do not rewrite production functions. The separate real-date test projects weekends to false and treats other closed days as synthetic exclusions.

Every date traversal requires a positive count and a Boolean predicate supplied by the caller, with at most 36,600 scanned days. An extra endpoint skips exactly one calendar day after counting. The caller remains responsible for coverage of the trigger and endpoint, legal eligibility, threshold and method selection, shorter-period exceptions, calendar freshness, filing cut-offs and conflicting orders. Finite testing does not prove that Python and Lean are equivalent for all inputs. No proof or calculated date is authority to act.
