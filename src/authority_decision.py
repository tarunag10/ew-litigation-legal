"""Offline version and review diagnostics. No legal approval or production trust provider."""
import hashlib
import json
import re
import sys
from datetime import date

from . import rule_register, source_registry
from .json_input import load_file


SCOPE = frozenset('rule_id jurisdiction court route document_type party_role trigger event_date as_of'.split())
OBSERVATION = frozenset('source_id url checked_on content_sha256 available pending_change'.split())
DECISION = frozenset('decision_id reviewer_ref state binding_sha256 content_sha256 reviewed_on '
                     'valid_until conditions_met exceptions_excluded reviewed_open_end'.split())


def _known(value):
    return (isinstance(value, str) and bool(value) and value == value.strip()
            and value.isprintable() and value.casefold() not in {'unknown', 'unverified', 'pending', 'n/a', '*'})


def _day(value):
    try:
        return isinstance(value, str) and date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def _hash(value):
    data = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
    return hashlib.sha256(data.encode('utf-8')).hexdigest()


def binding_digest(request, row, source):
    """Bind the exact event and scope, proposition and source metadata, independent of query date."""
    scope = {key: request[key] for key in SCOPE - {'as_of'}}
    return _hash({'version': 1, 'scope': scope, 'proposition': row, 'source': source})


def _read_evidence(version_id, binding_sha256):
    """Reserved for an independently controlled host. No plugins or matter-provided data."""
    return None


def _review(row, binding, as_of, reasons, provider):
    try:
        proof = (_read_evidence(row['version_id'], binding) if provider is None
                 else provider(row['source_id'], binding))
    except Exception:
        # Provider exceptions may include privileged identifiers.
        proof = None
    if not isinstance(proof, dict) or set(proof) != {'observation', 'decision'}:
        reasons.add('evidence_unavailable')
        return None
    obs, decision = proof['observation'], proof['decision']
    if (not isinstance(obs, dict) or set(obs) != OBSERVATION
            or not isinstance(decision, dict) or set(decision) != DECISION):
        reasons.add('evidence_malformed')
        return None
    if (obs['source_id'] != row['source_id'] or obs['url'] != row['url']
            or obs['available'] is not True or obs['pending_change'] is not False):
        reasons.add('source_unresolved')
    if obs['checked_on'] != as_of:
        reasons.add('observation_stale')
    digest = obs['content_sha256']
    if (not isinstance(digest, str) or not re.fullmatch('[a-f0-9]{64}', digest)
            or digest != decision['content_sha256'] or decision['binding_sha256'] != binding):
        reasons.add('evidence_mismatch')
    if (decision['state'] != 'accepted' or not _known(decision['decision_id'])
            or not _known(decision['reviewer_ref'])):
        reasons.add('decision_unconfirmed')
    if decision['conditions_met'] is not True or decision['exceptions_excluded'] is not True:
        reasons.add('applicability_unresolved')
    reviewed, horizon = decision['reviewed_on'], decision['valid_until']
    if not (_day(reviewed) and _day(horizon) and row['retrieved_on'] <= reviewed <= as_of <= horizon):
        reasons.add('review_date_unresolved')
    if decision['reviewed_open_end'] is not (row.get('effective_to') is None):
        reasons.add('interval_review_mismatch')
    return decision if not reasons else None


def _candidate(request, row, source, provider):
    reasons = set()
    day, as_of = request['event_date'], request['as_of']
    start, end = row.get('effective_from'), row.get('effective_to')
    # Exclude only a demonstrably different forum, territory or interval.
    # A missing review must never be used as a tie-breaker between versions.
    for key in ('jurisdiction', 'court'):
        if not _known(row[key]):
            reasons.add(key + '_unknown')
        elif row[key] != request[key]:
            reasons.add(key + '_mismatch')
    if (start and day < start) or (end and day > end):
        reasons.add('outside_interval')
    possible = not reasons.intersection({'court_mismatch', 'jurisdiction_mismatch', 'outside_interval'})
    if not start:
        reasons.add('effective_start_unknown')
    if 'effective_to' not in row:
        reasons.add('effective_end_unknown')
    if not all(_known(value) for value in row['conditions'] + row['exceptions']):
        reasons.add('applicability_unresolved')
    for key in ('commencement', 'amendments', 'transitional_provisions'):
        if not _known(row[key]):
            reasons.add(key + '_unknown')
    if row['retrieved_on'] > as_of or day > as_of:
        reasons.add('future_event_or_retrieval')
    if source['authority_type'] not in ('rule', 'statute', 'practice_direction') or source['status'] != 'reviewed_text':
        reasons.add('source_classification_unresolved')
    binding = binding_digest(request, row, source)
    decision = _review(row, binding, as_of, reasons, provider) if possible else None
    if end is None and not decision:
        reasons.add('effective_end_unknown')
    return dict(version_id=row['version_id'], source_id=row['source_id'], pinpoint=row['pinpoint'],
                url=row['url'], conditions=list(row['conditions']), exceptions=list(row['exceptions']),
                effective_from=start, effective_to=end, potentially_in_scope=possible,
                binding_sha256=binding, decision_sha256=_hash(decision) if decision else None,
                verification_date=as_of if decision else None, reasons=sorted(reasons))


def _report(errors=(), candidates=()):
    possible = [item for item in candidates if item['potentially_in_scope']]
    blockers = {'matter_practitioner_review_required'}
    matching = None
    if errors:
        blockers.add('invalid_input')
    elif not possible:
        blockers.add('no_matching_version')
    else:
        for item in possible:
            blockers.update(item['reasons'])
        if len(possible) > 1:
            blockers.add('ambiguous_versions')
        elif not possible[0]['reasons']:
            matching = possible[0]['version_id']
    return dict(valid=not errors, errors=list(errors), status='blocked', blockers=sorted(blockers),
                candidates=list(candidates), matching_version_id=matching, human_review_required=True,
                decision=None, practitioner_approved=False, deadline_calculated=False)


def resolve_authority(request, *, register=None, sources=None, provider=None):
    """Evaluate a closed scope against reference data, without accepting caller trust assertions."""
    if (not isinstance(request, dict) or set(request) != SCOPE
            or not all(_known(v) for v in request.values())
            or not _day(request['event_date']) or not _day(request['as_of'])):
        return _report(['invalid_scope'])
    try:
        if register is None:
            register = load_file(rule_register.REGISTER)
        if sources is None:
            sources = load_file(rule_register.SOURCES)
        if (not isinstance(register, dict) or type(register.get('schema_version')) is not int
                or rule_register.audit(register, sources)
                or not source_registry.audit(sources, request['as_of'])['valid']):
            return _report(['invalid_reference_data'])
        by_id = {item['id']: item for item in sources}
        candidates = [_candidate(request, row, by_id[row['source_id']], provider) for row in register['rules']
                      if row['rule_id'] == request['rule_id']]
        return _report(candidates=sorted(candidates, key=lambda item: item['version_id']))
    except (OSError, TypeError, KeyError, ValueError, AttributeError, RecursionError, OverflowError):
        return _report(['reference_data_unavailable'])


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('usage: python -m src.authority_decision PATH')
    try:
        result = resolve_authority(load_file(sys.argv[1]))
    except (OSError, ValueError):
        result = _report(['invalid_input'])
    print(json.dumps(result, indent=2))
    raise SystemExit(2 if result['valid'] else 1)
