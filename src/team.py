"""Offline role planner and handoff validation; no models, tools or access isolation."""
import json
import sys
from .matter import validate
from .workflow import plan as route_plan

ROLES = ("intake", "evidence", "research", "route", "service", "deadlines", "drafting", "coordinator", "qa")
CHECKS = {
    "intake": ("scope", "instructions"), "evidence": ("coverage", "conflicts", "injection"),
    "research": ("authority", "currency"), "route": ("jurisdiction", "route"),
    "service": ("recipient", "method", "proof"), "deadlines": ("events", "orders", "calendar"),
    "drafting": ("evidence", "approval"), "coordinator": ("coverage", "blockers"),
    "qa": ("original_evidence", "adverse_interpretations", "human_gate")
}


def plan(route):
    route_plan(route)
    return {"roles": [{"id": role, "checks": list(CHECKS[role])} for role in ROLES],
            "execution": "not_run", "independent_qa": "not_independently_executed", "human_review_required": True}


def _validate_handoffs(matter, handoffs):
    """Check presence and claims only, not actual execution or adequacy of review."""
    result = validate(matter)
    errors = list(result['errors'])
    blockers = list(result['blockers'])
    if not isinstance(handoffs, list):
        handoffs = []
        errors.append('handoffs must be an array')
    seen = []
    for item in handoffs:
        if not isinstance(item, dict) or item.get('role') not in ROLES:
            errors.append('invalid role handoff')
            continue
        role = item['role']
        seen.append(role)
        checks = item.get('checks')
        if not isinstance(checks, dict) or set(checks) != set(CHECKS[role]):
            errors.append('missing or extra checks: ' + role)
            continue
        for check, item_check in checks.items():
            if not isinstance(item_check, dict) or set(item_check) != {'status', 'basis'}:
                errors.append('check must contain status and basis: ' + role + '.' + check)
                continue
            status, basis = item_check['status'], item_check['basis']
            if status not in {'pass', 'fail', 'unverified'} or not isinstance(basis, str) or not basis.strip():
                errors.append('invalid check status or basis: ' + role + '.' + check)
            elif status != 'pass':
                blockers.append('unresolved check: ' + role + '.' + check)
        ids = item.get('finding_keys')
        available = {f.get('key') for f in matter.get('findings', []) if isinstance(f, dict)} if isinstance(matter, dict) else set()
        if not isinstance(ids, list) or any(not isinstance(x, str) or x not in available for x in ids):
            errors.append('unknown finding keys: ' + role)
    if seen != list(ROLES):
        errors.append('role order or coverage incomplete')
    return {'valid': not errors, 'status': 'blocked' if errors or blockers else 'provisional_human_review_required',
            'errors': errors, 'blockers': sorted(set(blockers)), 'human_review_required': True,
            'actual_execution_verified': False, 'independent_qa_verified': False}


def validate_handoffs(matter, handoffs):
    try:
        return _validate_handoffs(matter, handoffs)
    except (TypeError, KeyError, ValueError):
        return {'valid': False, 'status': 'blocked', 'errors': ['malformed handoff'], 'blockers': [], 'human_review_required': True, 'actual_execution_verified': False, 'independent_qa_verified': False}


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('usage: python -m src.team ROUTE')
    try:
        print(json.dumps(plan(sys.argv[1]), indent=2))
    except ValueError as exc:
        raise SystemExit(str(exc))
