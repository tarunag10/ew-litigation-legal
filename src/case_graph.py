"""Validate a versioned, caller-supplied case graph without reading matter files."""
import json
import sys
from datetime import date
from .matter import validate as validate_matter
from .evidence_anchor import validate_anchor
from .conflicts import compare_claims, finding_claims, event_claims


def _valid_date(value):
    try:
        return isinstance(value, str) and date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def validate(graph):
    errors, blockers = [], []
    try:
        if not isinstance(graph, dict) or type(graph.get('version')) is not int or graph['version'] != 1:
            raise ValueError('unsupported graph version')
        matter = graph.get('matter')
        result = validate_matter(matter)
        errors.extend(result['errors'])
        blockers.extend(result['blockers'])
        if not isinstance(matter, dict):
            raise ValueError('invalid matter')
        documents = {d['id']: d for d in matter.get('documents', []) if isinstance(d, dict) and _text(d.get('id'))}
        findings = {f['key'] for f in matter.get('findings', []) if isinstance(f, dict) and _text(f.get('key'))}
        for name in ('parties', 'events', 'actions', 'conflicts'):
            if not isinstance(graph.get(name), list):
                errors.append(name + ' must be an array')
        if errors:
            return _result(errors, blockers)
        parties = set()
        for party in graph['parties']:
            if not isinstance(party, dict) or not _text(party.get('id')) or not _text(party.get('role')):
                errors.append('invalid party')
                continue
            if party['id'] in parties:
                errors.append('duplicate party id: ' + party['id'])
            parties.add(party['id'])
        if not parties:
            blockers.append('party roles not supplied')
        events = {}
        for event in graph['events']:
            if not isinstance(event, dict) or not _text(event.get('id')) or not _text(event.get('kind')):
                errors.append('invalid event')
                continue
            event_id = event['id']
            if event_id in events:
                errors.append('duplicate event id: ' + event_id)
                continue
            events[event_id] = event
            if event.get('status') not in {'evidenced', 'asserted', 'disputed', 'unknown'}:
                errors.append('invalid event status: ' + event_id)
            if event.get('date') is not None and not _valid_date(event['date']):
                errors.append('invalid event date: ' + event_id)
            if event.get('status') != 'evidenced' or event.get('date') is None:
                blockers.append('event unresolved: ' + event_id)
            refs = event.get('evidence')
            if not isinstance(refs, list):
                errors.append('event evidence must be an array: ' + event_id)
                continue
            if event.get('status') == 'evidenced' and not refs:
                errors.append('evidenced event needs an evidence anchor: ' + event_id)
            for ref in refs:
                if not isinstance(ref, dict) or not _text(ref.get('document_id')) or ref['document_id'] not in documents:
                    errors.append('unknown event document: ' + event_id)
                    continue
                ae, ab = validate_anchor(ref, documents, matter.get('matter_id'), event.get('date'))
                errors.extend('event ' + event_id + ': ' + x for x in ae)
                blockers.extend('event ' + event_id + ': ' + x for x in ab)
        # Similar event kinds with different dates require review even when the
        # caller failed to create a conflict record; separate hearings are
        # possible, so do not decide which event is correct.
        claim_errors, claim_blockers = compare_claims(finding_claims(matter) + event_claims(graph['events']))
        errors.extend(claim_errors)
        blockers.extend(claim_blockers)
        event_list = list(events.values())
        for index, left in enumerate(event_list):
            for right in event_list[index + 1:]:
                if not (left.get('claim_id') and right.get('claim_id') and left['claim_id'] != right['claim_id']) and left.get('kind') == right.get('kind') and left.get('date') and right.get('date') and left['date'] != right['date']:
                    blockers.append('possibly conflicting event dates: ' + left['id'] + ', ' + right['id'])
        conflicts = set()
        for conflict in graph['conflicts']:
            if not isinstance(conflict, dict) or not _text(conflict.get('id')):
                errors.append('invalid conflict')
                continue
            cid = conflict['id']
            if cid in conflicts:
                errors.append('duplicate conflict id: ' + cid)
            conflicts.add(cid)
            refs = conflict.get('event_ids')
            if not isinstance(refs, list) or len(refs) < 2 or not all(_text(x) and x in events for x in refs) or len(set(refs)) != len(refs):
                errors.append('conflict requires distinct known events: ' + cid)
            if not _text(conflict.get('description')):
                errors.append('conflict missing description: ' + cid)
            # Reviewer assertions are never an automated resolution.
            blockers.append('conflict requires human review: ' + cid)
        actions = set()
        for action in graph['actions']:
            if not isinstance(action, dict) or not _text(action.get('id')):
                errors.append('invalid action')
                continue
            aid = action['id']
            if aid in actions:
                errors.append('duplicate action id: ' + aid)
            actions.add(aid)
            if not _text(action.get('description')) or not _text(action.get('owner')):
                errors.append('action needs description and owner: ' + aid)
            if action.get('status') not in {'outstanding', 'in_progress', 'human_reviewed'}:
                errors.append('invalid action status: ' + aid)
            if action.get('status') != 'human_reviewed':
                blockers.append('action outstanding: ' + aid)
            elif not _text(action.get('reviewer')) or not _text(action.get('basis')):
                errors.append('reviewed action needs reviewer and basis: ' + aid)
            dependencies = action.get('finding_keys')
            if not isinstance(dependencies, list) or not all(_text(x) and x in findings for x in dependencies):
                errors.append('unknown action finding reference: ' + aid)
        return _result(errors, blockers)
    except (KeyError, TypeError, ValueError):
        return _result(['malformed case graph'], [])


def _result(errors, blockers):
    return {'valid': not errors, 'status': 'blocked' if errors or blockers else 'provisional_human_review_required',
            'errors': sorted(set(errors)), 'blockers': sorted(set(blockers)), 'human_review_required': True}


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('usage: python -m src.case_graph /approved/private/graph.json')
    try:
        from .json_input import load_file
        result = validate(load_file(sys.argv[1]))
        print(json.dumps(result, indent=2))
        raise SystemExit(0 if result['valid'] else 1)
    except (OSError, ValueError) as exc:
        raise SystemExit('unable to read graph: ' + str(exc))
