"""Build a public-source review queue; no law or source records are updated."""
import json
from datetime import datetime, timezone


def build_queue(report, registry, retrieval):
    if not isinstance(report, list) or not isinstance(registry, list) or not isinstance(retrieval, dict):
        raise ValueError('invalid report, registry or retrieval metadata')
    sources = {item['id']: item for item in registry if isinstance(item, dict) and isinstance(item.get('id'), str)}
    result = []
    now = datetime.now(timezone.utc).isoformat()
    for row in report:
        if not isinstance(row, dict) or row.get('status') not in {'changed_review_required', 'fetch_failed', 'not_checked', 'unchanged', 'baseline_missing'}:
            raise ValueError('invalid comparison row')
        sid = row.get('id')
        if not isinstance(sid, str) or sid not in sources:
            raise ValueError('unknown source id')
        status = row['status']
        if status in {'changed_review_required', 'fetch_failed', 'not_checked'}:
            source = sources[sid]
            result.append({'source_id':sid, 'title':source['title'], 'url':source['url'], 'status':status,
                           'retrieval_status':retrieval.get(sid, 'not_checked'), 'previous':row.get('previous'),
                           'observed':row.get('current'), 'detected_at_utc':now,
                           'legal_status':'unverified', 'requires_human_review':True})
    return result
