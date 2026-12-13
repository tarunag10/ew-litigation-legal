"""Deterministic comparison of explicitly identified, supplied claims.

No semantic equivalence, chronology, document completeness or legal effect is
inferred. Every claim and its evidence remain in the original record.
"""

def compare_claims(claims):
    errors, blockers, groups = [], [], {}
    for item in claims:
        if not isinstance(item, dict):
            continue
        ident, value, label = item.get('claim_id'), item.get('claim_value'), item.get('label')
        if ident is None and value is None:
            continue
        if not isinstance(ident, str) or not ident.strip() or not isinstance(value, str) or not value.strip():
            errors.append('claim identity and value must be nonempty strings: ' + str(label))
            continue
        groups.setdefault(ident, []).append((value.strip(), str(label)))
    for ident, members in groups.items():
        if len({value for value, _ in members}) > 1:
            blockers.append('conflicting supplied claim: ' + ident + ' (' + ', '.join(sorted(label for _, label in members)) + ')')
    return errors, blockers


def finding_claims(matter):
    return [{'claim_id': f.get('claim_id'), 'claim_value': f.get('claim_value'), 'label': 'finding ' + str(f.get('key'))}
            for f in matter.get('findings', []) if isinstance(f, dict)]


def event_claims(events):
    return [{'claim_id': e.get('claim_id'), 'claim_value': e.get('date') if e.get('claim_id') is not None else None,
             'label': 'event ' + str(e.get('id'))} for e in events if isinstance(e, dict)]
