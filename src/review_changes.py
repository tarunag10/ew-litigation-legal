"""Read-only dependency changes between two private v2 case snapshots."""
from collections import defaultdict, deque
import json
import sys

from .review_service import digest, review
from .json_input import load_file


def _ref(node):
    return {'subject_type': node[0], 'subject_id': node[1]}


def _index(case, edges):
    """Add reverse dependencies to the union of the old and new graphs."""
    graph = case['graph']
    matter = graph['matter']
    records = {('instruction', key): digest(value) for key, value in case['instructions'].items()}
    records.update({('context', key): digest(value) for key, value in matter.items()
                    if key not in ('documents', 'authorities', 'findings', 'matter_id')})
    collections = (
        ('document', matter['documents']), ('authority', matter['authorities']),
        ('finding', matter['findings']), ('party', graph['parties']),
        ('event', graph['events']), ('conflict', graph['conflicts']),
        ('action', graph['actions']), ('obligation', case['obligations']),
    )
    by_kind = defaultdict(list)
    for kind, rows in collections:
        for row in rows:
            node = (kind, row['key' if kind == 'finding' else 'id'])
            if node in records:
                raise ValueError('ambiguous record identity')
            records[node] = digest(row)
            if kind in ('event', 'finding'):
                for ref in row.get('evidence', []):
                    edges['document', ref['document_id']].add(node)
                if row.get('claim_id'):
                    group = ('_claim', row['claim_id'])
                    edges[node].add(group)
                    edges[group].add(node)
            if kind == 'event':
                by_kind[row['kind']].append(row)
            elif kind == 'finding':
                for ident in row.get('authority_ids', []):
                    edges['authority', ident].add(node)
            elif kind == 'action':
                for key in row['finding_keys']:
                    edges['finding', key].add(node)
            elif kind == 'obligation':
                edges['event', row['event_id']].add(node)
            elif kind == 'conflict':
                for ident in row['event_ids']:
                    event = ('event', ident)
                    edges[event].add(node)
                    edges[node].add(event)
    # An unidentified event cannot safely be separated from a competing date.
    for kind, rows in by_kind.items():
        if any(not r.get('claim_id') for r in rows) and len({r.get('date') for r in rows}) > 1:
            group = ('_competing', kind)
            for row in rows:
                node = ('event', row['id'])
                edges[node].add(group)
                edges[group].add(node)
    for entry in case.get('exhibit_reviews',[]):
        node = ('exhibit_review',digest(entry))
        records[node] = node[1]
        for anchor in entry['anchors']:
            edges['document',anchor['document_id']].add(node)
    return records


def _affected(changed, edges):
    """One deterministic shortest witness per affected node, even through cycles."""
    roots = {node: node for node in sorted(changed)}
    queue = deque(roots)
    while queue:
        node = queue.popleft()
        for target in sorted(edges.get(node, ())):
            if target not in roots:
                roots[target] = roots[node]
                queue.append(target)
    return roots


def compare(before, after):
    """Require structurally valid inputs. A valid but blocked case stays blocked."""
    try:
        left, right = review('case-v2', before), review('case-v2', after)
        if not left['valid'] or not right['valid']:
            raise ValueError
        matter_id = before['graph']['matter']['matter_id']
        if matter_id != after['graph']['matter']['matter_id']:
            raise ValueError
        edges = defaultdict(set)
        old, new = _index(before, edges), _index(after, edges)
        original, current = digest(before), digest(after)
    except (KeyError, ValueError, TypeError, RecursionError, OverflowError):
        raise ValueError('two valid v2 snapshots of the same matter required') from None

    changed = {node for node in old.keys() | new.keys() if old.get(node) != new.get(node)}
    # The v2 format does not assign parties or instructions to particular reviews.
    # Conservatively invalidate prior reviews on these global changes.
    global_changes = {node for node in changed if node[0] in ('party', 'context', 'instruction')}
    reviewable = {node for node in old.keys() & new.keys()
                  if node[0] in ('finding', 'event', 'action', 'conflict', 'obligation', 'exhibit_review')}
    if global_changes:
        edges[min(global_changes)].update(reviewable)
    roots = _affected(changed, edges)
    changes = []
    for node in sorted(changed):
        change = 'added' if node not in old else 'removed' if node not in new else 'changed'
        changes.append({**_ref(node), 'change': change,
                        'before_sha256': old.get(node), 'after_sha256': new.get(node)})

    stale = []
    for node in sorted(reviewable.intersection(roots)):
        cause = roots[node]
        stale.append({
            **_ref(node), 'state': 'stale',
            'issue_id': digest([matter_id, 'dependency.changed', 'review', *node]),
            'check_id': 'dependency.changed', 'task': 'review', 'severity': 'material',
            'owner_id': None, 'review_by': None, 'next_action': 'Recheck original evidence and dependencies',
            'dependency': _ref(cause),
            'dependency_digests': {'before': old.get(cause), 'after': new.get(cause)},
            'snapshot_sha256': current,
        })
    blocked = original != current or 'blocked' in (left['status'], right['status'])
    return {'schema_version': 1, 'before_sha256': original, 'after_sha256': current,
            'before_status': left['status'], 'after_status': right['status'],
            'changes': changes, 'stale': stale,
            'status': 'blocked' if blocked else 'provisional_human_review_required',
            'human_review_required': True, 'decision': None}


def main():
    if len(sys.argv) != 3:
        raise SystemExit('usage: python -m src.review_changes BEFORE.json AFTER.json')
    try:
        result = compare(load_file(sys.argv[1]), load_file(sys.argv[2]))
    except (OSError, ValueError):
        raise SystemExit('cannot compare private snapshots')
    print(json.dumps(result, indent=2))
    return 2 if result['status'] == 'blocked' else 0


if __name__ == '__main__':
    raise SystemExit(main())
