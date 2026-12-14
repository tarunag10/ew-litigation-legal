"""Evidence-linked handoff checks; no execution, authenticity or legal approval."""
from .matter import validate as validate_matter
from .evidence_anchor import validate_anchor
from .rule_register import assess_authority
from .team import CHECKS, ROLES

# Process checks may be described without a matter-document quote. The fact of
# independent execution or actual human review is never inferred from a pass.
PROCESS = {('intake', 'scope'), ('intake', 'instructions'), ('evidence', 'injection'),
           ('drafting', 'approval'), ('coordinator', 'coverage'), ('coordinator', 'blockers'),
           ('qa', 'human_gate')}
AUTHORITY = {('research', 'authority'), ('research', 'currency')}


def validate(matter, handoffs, scopes):
    errors, blockers = [], []
    try:
        from .case_contract import unwrap_matter
        matter, case_result = unwrap_matter(matter)
        base = validate_matter(matter)
        errors.extend(base['errors'])
        blockers.extend(base['blockers'])
        if case_result is not None:
            errors.extend(case_result['errors'])
            blockers.extend(case_result['blockers'])
        if not isinstance(matter, dict) or not isinstance(handoffs, list) or not isinstance(scopes, dict) or set(scopes) != set(ROLES):
            raise ValueError('invalid inputs')
        docs = {d['id']: d for d in matter['documents']}
        authorities = {a['id']: a for a in matter['authorities']}
        known_findings = {f['key'] for f in matter['findings']}
        for role in ROLES:
            allowed = scopes[role]
            if not isinstance(allowed, list) or not all(isinstance(x, str) and x in docs for x in allowed) or len(set(allowed)) != len(allowed):
                errors.append('invalid document scope: ' + role)
        if scopes.get('research') != []:
            errors.append('research scope must exclude matter documents')
        if len(handoffs) != len(ROLES) or any(not isinstance(h, dict) or h.get('role') != role for h, role in zip(handoffs, ROLES)):
            errors.append('role order or coverage incomplete')
        for handoff in handoffs:
            if not isinstance(handoff, dict) or handoff.get('role') not in ROLES:
                errors.append('invalid handoff')
                continue
            role = handoff['role']
            if set(handoff) != {'role', 'matter_id', 'checks', 'finding_keys'} or handoff.get('matter_id') != matter.get('matter_id'):
                errors.append('handoff identity or fields invalid: ' + role)
            keys = handoff.get('finding_keys')
            if not isinstance(keys, list) or not all(isinstance(k, str) and k in known_findings for k in keys) or len(keys) != len(set(keys)):
                errors.append('unknown finding keys: ' + role)
            checks = handoff.get('checks')
            if not isinstance(checks, dict) or set(checks) != set(CHECKS[role]):
                errors.append('required checks missing: ' + role)
                continue
            for check, data in checks.items():
                name = role + '.' + check
                if not isinstance(data, dict) or set(data) != {'status', 'basis', 'evidence', 'authority_ids'}:
                    errors.append('invalid check fields: ' + name)
                    continue
                status, basis, refs, auths = data['status'], data['basis'], data['evidence'], data['authority_ids']
                if status not in {'pass', 'fail', 'unverified'} or not isinstance(basis, str) or not basis.strip() or not isinstance(refs, list) or not isinstance(auths, list):
                    errors.append('invalid check: ' + name)
                    continue
                if status != 'pass':
                    blockers.append('unresolved check: ' + name)
                if status == 'pass' and (role, check) not in PROCESS and (role, check) not in AUTHORITY and not refs:
                    errors.append('matter-dependent pass lacks evidence: ' + name)
                if status == 'pass' and (role, check) in AUTHORITY and not auths:
                    errors.append('authority check lacks source: ' + name)
                for ref in refs:
                    if not isinstance(ref, dict) or not {'document_id', 'locator', 'quote'} <= set(ref) or set(ref) - {'document_id', 'locator', 'quote', 'document_version', 'start', 'end'} or not isinstance(ref.get('document_id'), str) or ref['document_id'] not in docs:
                        errors.append('unknown evidence: ' + name)
                        continue
                    doc = docs[ref['document_id']]
                    if ref['document_id'] not in scopes.get(role, []):
                        errors.append('evidence outside role scope: ' + name)
                    ae, ab = validate_anchor(ref, docs, matter.get('matter_id'))
                    errors.extend(name + ': ' + x for x in ae)
                    blockers.extend(name + ': ' + x for x in ab)
                for aid in auths:
                    if not isinstance(aid, str) or aid not in authorities:
                        errors.append('unknown authority: ' + name)
                    else:
                        if authorities[aid].get('status') != 'verified' or authorities[aid].get('checked_on') != matter.get('as_of'):
                            blockers.append('unverified authority: ' + name)
                        # Handoffs do not identify a legally relevant date; do not
                        # substitute the research date or guess from finding keys.
                        assessment = assess_authority(authorities[aid], matter, None)
                        blockers.extend(name + ': ' + b for b in assessment['blockers'])
        return {'valid': not errors, 'status': 'blocked' if errors or blockers else 'provisional_human_review_required',
                'errors': sorted(set(errors)), 'blockers': sorted(set(blockers)), 'human_review_required': True,
                'execution_verified': False, 'independent_qa_verified': False}
    except (TypeError, KeyError, ValueError):
        return {'valid': False, 'status': 'blocked', 'errors': ['malformed evidence handoff'], 'blockers': [],
                'human_review_required': True, 'execution_verified': False, 'independent_qa_verified': False}
