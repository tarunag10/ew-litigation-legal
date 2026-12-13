"""Audit a source register's metadata; never verifies the underlying law."""
import json
import sys
from datetime import date
from urllib.parse import urlsplit


def audit(records, as_of):
    try:
        if not isinstance(as_of, str) or date.fromisoformat(as_of).isoformat() != as_of or not isinstance(records, list) or not records:
            raise ValueError
        errors, rows, seen = [], [], set()
        for source in records:
            if not isinstance(source, dict) or not isinstance(source.get('id'), str) or not source['id'].strip():
                errors.append('invalid source id')
                continue
            source_id = source['id']
            if source_id in seen:
                errors.append('duplicate source id: ' + source_id)
            seen.add(source_id)
            url = source.get('url')
            parsed = urlsplit(url) if isinstance(url, str) else None
            if not parsed or parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password:
                errors.append('invalid https source URL: ' + source_id)
            for key in ('title', 'jurisdiction', 'limitations'):
                if not isinstance(source.get(key), str) or not source[key].strip():
                    errors.append('missing ' + key + ': ' + source_id)
            checked = source.get('checked_on')
            try:
                valid_date = isinstance(checked, str) and date.fromisoformat(checked).isoformat() == checked
            except ValueError:
                valid_date = False
            if not valid_date or checked > as_of:
                errors.append('invalid check date: ' + source_id)
            status = source.get('status')
            if status not in {'reviewed_text', 'partially_verified', 'historical', 'unverified'}:
                errors.append('invalid source status: ' + source_id)
            if source.get('authority_type') not in {'unverified', 'statute', 'rule', 'practice_direction', 'judgment', 'guidance', 'official_form'}:
                errors.append('invalid authority type: ' + source_id)
            for field in ('pinpoint', 'effective_from', 'commencement', 'transitional_notes', 'reviewed_by'):
                if field not in source or (source[field] is not None and (not isinstance(source[field], str) or not source[field].strip())):
                    errors.append('invalid ' + field + ': ' + source_id)
            effective = source.get('effective_from')
            if effective is not None:
                try:
                    if date.fromisoformat(effective).isoformat() != effective:
                        raise ValueError
                except (TypeError, ValueError):
                    errors.append('invalid effective_from: ' + source_id)
            if source.get('point_of_use_status') != 'unverified':
                errors.append('stored source cannot establish point-of-use verification: ' + source_id)
            rows.append({'id': source_id, 'recorded_status': status, 'checked_on': checked,
                         'point_of_use_status': 'historical_reference_only' if status == 'historical' else 'independent_verification_required'})
        return {'valid': not errors, 'errors': sorted(set(errors)), 'sources': rows,
                'as_of': as_of, 'law_verified': False, 'human_review_required': True}
    except (TypeError, ValueError):
        return {'valid': False, 'errors': ['invalid registry or as_of'], 'sources': [], 'law_verified': False, 'human_review_required': True}


if __name__ == '__main__':
    from .json_input import load_file
    if len(sys.argv) != 3:
        raise SystemExit('usage: python -m src.source_registry sources.json YYYY-MM-DD')
    try:
        data = load_file(sys.argv[1])
        result = audit(data, sys.argv[2])
        print(json.dumps(result, indent=2))
        raise SystemExit(0 if result['valid'] else 1)
    except (OSError, ValueError) as exc:
        raise SystemExit('unable to read registry: ' + str(exc))
