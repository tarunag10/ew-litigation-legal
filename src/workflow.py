"""Render a route profile; selecting a profile is not a legal decision."""
import json
import sys
from pathlib import Path

PROFILES = Path(__file__).resolve().parent.parent / "knowledge" / "workflows" / "profiles.json"


def plan(route):
    data = json.loads(PROFILES.read_text(encoding="utf-8"))
    if route not in data["profiles"]:
        raise ValueError("unknown route; human route review required")
    profile = data["profiles"][route]
    return {"route": route, "stages": [{"id": s, "status": "outstanding"} for s in data["stages"]], "references": profile["references"], "specialist_checks": profile["specialist_checks"], "human_review_required": True}


def review_stages(route, records, known_evidence_ids):
    """Check explicit stage records, not legal applicability or reviewer authority."""
    try:
        expected = [s['id'] for s in plan(route)['stages']]
        if not isinstance(records, list) or not isinstance(known_evidence_ids, list):
            raise ValueError('stage records and evidence IDs must be arrays')
        if not all(isinstance(x, str) and x for x in known_evidence_ids):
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
            if status not in {'outstanding', 'evidence_received', 'human_reviewed', 'not_applicable'}:
                errors.append('invalid stage status: ' + stage)
                continue
            if status in {'outstanding', 'evidence_received'}:
                unresolved.append(stage)
            else:
                if not isinstance(entry.get('reviewer'), str) or not entry['reviewer'].strip():
                    errors.append('missing reviewer: ' + stage)
                if not isinstance(entry.get('basis'), str) or not entry['basis'].strip():
                    errors.append('missing basis: ' + stage)
                if status == 'human_reviewed':
                    evidence = entry.get('evidence_ids')
                    if not isinstance(evidence, list) or not evidence or any(not isinstance(x, str) or x not in known for x in evidence):
                        errors.append('missing or unknown evidence: ' + stage)
        for stage in expected:
            if stage not in by_id:
                unresolved.append(stage)
        return {'valid': not errors, 'status': 'blocked' if errors or unresolved else 'provisional_human_review_required', 'errors': errors, 'unresolved_stages': unresolved, 'human_review_required': True}
    except (TypeError, ValueError, KeyError):
        return {'valid': False, 'status': 'blocked', 'errors': ['malformed stage record or route'], 'unresolved_stages': [], 'human_review_required': True}


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: python -m src.workflow ROUTE")
    try:
        print(json.dumps(plan(sys.argv[1]), indent=2))
    except ValueError as exc:
        raise SystemExit(str(exc))

