"""Versioned authority records and conservative applicability checks.

This is structural checking, not a legal opinion or source verification.
Effective intervals are inclusive; unknown boundaries do not establish coverage.
"""
import json
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

REGISTER = Path(__file__).resolve().parents[1] / 'knowledge' / 'rule-register.json'
SOURCES = Path(__file__).resolve().parents[1] / 'sources.json'
HOSTS = {'www.justice.gov.uk', 'www.legislation.gov.uk'}


def _date(value):
    try:
        return isinstance(value, str) and date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def load_register():
    with REGISTER.open(encoding='utf-8') as f:
        return json.load(f)


def audit(register, sources):
    errors = []
    if not isinstance(register, dict) or register.get('schema_version') != 1 or not isinstance(register.get('rules'), list) or not register['rules'] or not isinstance(sources, list):
        return ['invalid register or sources']
    source_ids = {s.get('id') for s in sources if isinstance(s, dict)}
    ids = set()
    for row in register['rules']:
        if not isinstance(row, dict):
            errors.append('invalid rule'); continue
        version = row.get('version_id')
        if not isinstance(version, str) or not version.strip() or version in ids:
            errors.append('invalid or duplicate version id')
        ids.add(version)
        for field in ('rule_id', 'source_id', 'pinpoint', 'url', 'summary', 'jurisdiction', 'court', 'commencement', 'transitional_provisions', 'amendments'):
            if not isinstance(row.get(field), str) or not row[field].strip():
                errors.append(f'{version}: missing {field}')
        for field in ('conditions', 'exceptions'):
            if not isinstance(row.get(field), list) or not row[field] or not all(isinstance(x, str) and x.strip() for x in row[field]):
                errors.append(f'{version}: invalid {field}')
        if row.get('source_id') not in source_ids:
            errors.append(f'{version}: unregistered source')
        try:
            url = urlsplit(row.get('url', ''))
            if url.scheme != 'https' or url.hostname not in HOSTS or url.username or url.password or url.port not in (None, 443):
                errors.append(f'{version}: unregistered host')
        except (ValueError, TypeError):
            errors.append(f'{version}: invalid URL')
        for field in ('effective_from', 'effective_to', 'publication_date'):
            if row.get(field) is not None and not _date(row[field]):
                errors.append(f'{version}: invalid {field}')
        if not _date(row.get('retrieved_on')):
            errors.append(f'{version}: invalid retrieval date')
        start, end = row.get('effective_from'), row.get('effective_to')
        if _date(start) and _date(end) and start > end:
            errors.append(f'{version}: inverted effective interval')
    return sorted(set(errors))


def assess(register, sources, version_id, event_date, jurisdiction, *, available=False):
    """Resolve a version without inferring legal applicability from a match."""
    errors = audit(register, sources)
    blockers = []
    if errors:
        return {'status': 'blocked', 'errors': errors, 'blockers': ['invalid rule register']}
    rows = register['rules']
    selected = [r for r in rows if r['version_id'] == version_id]
    if len(selected) != 1:
        return {'status': 'blocked', 'errors': [], 'blockers': ['unknown rule version']}
    row = selected[0]
    if not _date(event_date):
        blockers.append('event date unavailable')
    if jurisdiction != row['jurisdiction']:
        blockers.append('jurisdiction mismatch or unknown')
    if not available:
        blockers.append('authority unavailable at point of use')
    start, end = row.get('effective_from'), row.get('effective_to')
    if not _date(start) or not _date(end):
        blockers.append('effective interval unresolved')
    elif _date(event_date) and not start <= event_date <= end:
        blockers.append('version outside effective interval')
    if _date(event_date):
        candidates = [r for r in rows if r['rule_id'] == row['rule_id'] and _date(r.get('effective_from')) and _date(r.get('effective_to')) and r['effective_from'] <= event_date <= r['effective_to']]
        if len(candidates) > 1:
            blockers.append('overlapping rule versions')
    if row.get('commencement') == 'unknown' or row.get('transitional_provisions') == 'unknown':
        blockers.append('commencement or transitional treatment unresolved')
    blockers.append('applicability and practitioner approval required')
    return {'status': 'blocked', 'errors': [], 'blockers': sorted(set(blockers)), 'version_id': version_id,
            'conditions': row['conditions'], 'exceptions': row['exceptions'],
            'source_verified': False, 'formal_verified': False, 'practitioner_approved': False}


def assess_authority(authority, matter, event_date):
    try:
        with SOURCES.open(encoding='utf-8') as f:
            sources = json.load(f)
        # Availability is deliberately not inferred from caller-supplied status.
        return assess(load_register(), sources, authority.get('rule_version_id'), event_date,
                      matter.get('jurisdiction'), available=False)
    except (OSError, ValueError, TypeError):
        return {'status': 'blocked', 'errors': [], 'blockers': ['rule register unavailable']}
