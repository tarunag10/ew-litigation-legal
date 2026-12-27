"""Build a public-source review queue; no law or source records are updated."""
from datetime import datetime, timezone


def build_queue(report, registry, retrieval):
    if not isinstance(report, list) or not isinstance(registry, list) or not isinstance(retrieval, dict):
        raise ValueError('invalid report, registry or retrieval metadata')
    sources = {}
    for item in registry:
        if not isinstance(item, dict) or not isinstance(item.get('id'), str) or not item['id'].strip():
            raise ValueError('invalid registry source id')
        if item['id'] in sources:
            raise ValueError('duplicate registry source id: ' + item['id'])
        if not isinstance(item.get('title'), str) or not item['title'].strip():
            raise ValueError('invalid registry title: ' + item['id'])
        if (not isinstance(item.get('url'), str) or not item['url'].startswith('https://')
                or any(c.isspace() for c in item['url'])):
            raise ValueError('invalid registry URL: ' + item['id'])
        sources[item['id']] = item
    for key, value in retrieval.items():
        if not isinstance(key, str) or not isinstance(value, str):
            raise ValueError('invalid retrieval metadata')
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
