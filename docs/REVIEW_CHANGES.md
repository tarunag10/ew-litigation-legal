# Comparing two private case snapshots

Use this first B03 review projection to identify records needing another look. It is read-only. Both inputs must be structurally valid v2 cases with identical matter IDs. A valid blocked snapshot is still useful for comparing outstanding work.

From the repository root, compare the fictional example to itself:

```sh
python3 -m src.review_changes examples/case-v2-synthetic.json examples/case-v2-synthetic.json
```

Expect exit 2 with empty changes and stale arrays. The missing instructions still block review. To demonstrate a revision in memory:

```python
from copy import deepcopy
from src.json_input import load_file
from src.review_changes import compare

previous = load_file('examples/case-v2-synthetic.json')
current = deepcopy(previous)
current['graph']['matter']['documents'][0]['superseded'] = True
delta = compare(previous, current)
assert {item['subject_id'] for item in delta['stale']} == {'A1', 'E1', 'hearing.listed'}
```

The application must verify the user's access to both snapshots before comparison. Matching IDs cannot establish permissions. Use opaque record IDs. The projection omits original text, quotations, dates, reviewer names and the matter ID, but contains caller-supplied record IDs and linkable digests. Keep it private. The CLI enforces the existing bounded JSON reader. In-memory callers must enforce equivalent bounds before passing JSON values.

## How to read the result

- Snapshot hashes use the existing case report canonical JSON encoding. JSON object key order makes no difference. Array reordering changes the snapshot digest. A list of independently identified entities reordered without content changes may have no per-entity changes.
- The changes array names each added, removed or revised entity with a typed ID and the two content digests. Null means absent on that side. Context fields and instruction fields are tracked separately. A renamed ID is a removal and an addition.
- The stale array covers pre-existing, still-present findings, events, conflicts, actions and obligations whose own content or dependencies changed. Added work needs initial review. Removed work remains in changes and in the original input. Never interpret deletion as resolution.
- The issue ID binds matter, check, task and typed subject rather than prose or dates. Each stale item includes one deterministic shortest triggering dependency with its before and after digests. Multiple independent causes can exist. Inspect the full changes list and source records. Owner and review date stay null until assigned by an authorised workflow. Severity describes the review flag only. Existing urgent or critical issues must retain their own priority.
- Any snapshot difference or blocked input yields blocked, exit 2. An identical provisional pair yields provisional human review, exit 0. Invalid, unreadable or cross-matter snapshots yield exit 1 or a Python ValueError. No result grants approval or updates a diary.

## Dependency boundaries

The comparison traverses the union of old and new links so removal of a conflict or evidence link cannot erase its historical impact. A document affects referencing events and findings. An authority affects referencing findings. Findings lead to actions, events to obligations. Explicit conflicts connect their events. Matching claim IDs connect findings and events. Potentially competing dates with an unidentified claim conservatively connect the same event kind. Changes to matter context, instructions or parties conservatively flag all surviving review subjects because v2 lacks per-task scope for these changes.

Only relationships represented in the supplied records can be compared. An order is an ordinary evidence document or event here. The module cannot interpret legal effect, discover missing links, identify a changed external rule without a changed case record or verify a reviewer's identity. Keep both input versions and their review history in approved storage. This projection supplies no persistence, approval ledger, rendered draft tracking or trusted timestamps. Revalidate current tasks and inspect both original case reports before any decision.
