"""Render a route profile; selecting a profile is not a legal decision."""
import json
import sys
from .evidence_anchor import validate_anchor
from pathlib import Path

PROFILES = Path(__file__).resolve().parent.parent / "knowledge" / "workflows" / "profiles.json"


def plan(route):
    data = json.loads(PROFILES.read_text(encoding="utf-8"))
    if route not in data["profiles"]:
        raise ValueError("unknown route; human route review required")
    profile = data["profiles"][route]
    return {"route": route, "stages": [{"id": s, "status": "outstanding"} for s in data["stages"]], "references": profile["references"], "specialist_checks": profile["specialist_checks"], "human_review_required": True}


def review_stages(route, records, known_evidence_ids, task="full"):
    """Check explicit stage records, not legal applicability or reviewer authority."""
    try:
        data = json.loads(PROFILES.read_text(encoding='utf-8'))
        expected = [s['id'] for s in plan(route)['stages']]
        if task not in data['task_requirements']:
            raise ValueError('unknown task')
        required = set(data['task_requirements'][task])
        if not isinstance(records, list) or not isinstance(known_evidence_ids, list):
            raise ValueError('stage records and evidence IDs must be arrays')
        if not all(isinstance(x, str) and x.strip() for x in known_evidence_ids) or len(set(known_evidence_ids)) != len(known_evidence_ids):
            raise ValueError('invalid evidence IDs')
        known = set(known_evidence_ids)
        errors, unresolved, by_id = [], [], {}
        for entry in records:
            if not isinstance(entry, dict) or not isinstance(entry.get('id'), str) or entry['id'] not in expected:
                errors.append('unknown or malformed stage')
                continue
            stage = entry['id']
            if stage in by_id:
                errors.append('duplicate stage: ' + stage)
                continue
            by_id[stage] = entry
            status = entry.get('status')
            if status not in {'outstanding', 'evidence_received', 'human_reviewed', 'not_applicable', 'deferred'}:
                errors.append('invalid stage status: ' + stage)
                continue
            if status == 'not_applicable':
                errors.append('unsupported exclusion: ' + stage)
            elif status == 'deferred':
                if not isinstance(entry.get('trigger'), str) or not entry['trigger'].strip() or not isinstance(entry.get('owner'), str) or not entry['owner'].strip():
                    errors.append('deferred stage needs trigger and owner: ' + stage)
                if stage in required:
                    unresolved.append(stage)
            elif status in {'outstanding', 'evidence_received'}:
                if stage in required:
                    unresolved.append(stage)
            else:
                if not isinstance(entry.get('reviewer'), str) or not entry['reviewer'].strip():
                    errors.append('missing reviewer: ' + stage)
                if not isinstance(entry.get('basis'), str) or not entry['basis'].strip():
                    errors.append('missing basis: ' + stage)
                if status == 'human_reviewed':
                    evidence = entry.get('evidence_ids')
                    if not isinstance(evidence, list) or not evidence or any(not isinstance(x, str) or x not in known for x in evidence) or len(set(evidence)) != len(evidence):
                        errors.append('missing or unknown evidence: ' + stage)
        for stage in expected:
            if stage not in by_id and stage in required:
                unresolved.append(stage)
        return {'valid': not errors, 'status': 'blocked' if errors or unresolved else 'provisional_human_review_required', 'errors': errors, 'unresolved_stages': unresolved, 'human_review_required': True}
    except (TypeError, ValueError, KeyError):
        return {'valid': False, 'status': 'blocked', 'errors': ['malformed stage record or route'], 'unresolved_stages': [], 'human_review_required': True}


def validate_case_workflow(graph, records, task="full"):
    """Check stages against a v1 graph or a v2 envelope, including its blockers."""
    from .case_graph import validate as validate_graph
    from .case_contract import validate as validate_case
    try:
        if isinstance(graph, dict) and ('schema_version' in graph or 'graph' in graph):
            case_result = validate_case(graph)
            graph = graph.get('graph')
        else:
            case_result = validate_graph(graph)
        if not isinstance(graph, dict) or not isinstance(graph.get('matter'), dict):
            raise ValueError('invalid graph')
        matter = graph['matter']
        documents = {d['id']: d for d in matter.get('documents', []) if isinstance(d, dict) and isinstance(d.get('id'), str)}
        stages = review_stages(matter.get('route'), records, list(documents), task=task)
        errors = list(case_result['errors']) + list(stages['errors'])
        blockers = list(case_result['blockers']) + ['unresolved stage: ' + s for s in stages['unresolved_stages']]
        if not isinstance(records, list):
            raise ValueError('invalid stages')
        for stage in records:
            if not isinstance(stage, dict) or stage.get('status') != 'human_reviewed':
                continue
            stage_id = stage.get('id', 'unknown')
            anchors, ids = stage.get('anchors'), stage.get('evidence_ids')
            if not isinstance(anchors, list) or not anchors or not isinstance(ids, list):
                errors.append('reviewed stage requires anchored evidence: ' + str(stage_id))
                continue
            seen = set()
            for anchor in anchors:
                if not isinstance(anchor, dict) or not {'document_id', 'locator', 'quote'} <= set(anchor) or set(anchor) - {'document_id', 'locator', 'quote', 'document_version', 'start', 'end'}:
                    errors.append('invalid stage anchor: ' + str(stage_id))
                    continue
                ident, quote, locator = anchor['document_id'], anchor['quote'], anchor['locator']
                if not isinstance(ident, str) or ident not in documents or ident not in ids:
                    errors.append('unknown stage document: ' + str(stage_id))
                    continue
                seen.add(ident)
                doc = documents[ident]
                ae, ab = validate_anchor(anchor, documents, matter.get('matter_id'))
                errors.extend('stage ' + str(stage_id) + ': ' + x for x in ae)
                blockers.extend('stage ' + str(stage_id) + ': ' + x for x in ab)
            if set(ids) != seen:
                errors.append('every stage evidence id requires an anchor: ' + str(stage_id))
        return {'valid': not errors, 'status': 'blocked' if errors or blockers else 'provisional_human_review_required',
                'errors': sorted(set(errors)), 'blockers': sorted(set(blockers)), 'human_review_required': True,
                'reviewer_identity_verified': False}
    except (TypeError, ValueError, KeyError):
        return {'valid': False, 'status': 'blocked', 'errors': ['malformed case workflow'], 'blockers': [],
                'human_review_required': True, 'reviewer_identity_verified': False}


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: python -m src.workflow ROUTE")
    try:
        print(json.dumps(plan(sys.argv[1]), indent=2))
    except ValueError as exc:
        raise SystemExit(str(exc))


