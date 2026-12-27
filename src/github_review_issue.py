"""Maintain a single public-source review issue. No legal approval is implied."""
import json
import os
import re
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
from urllib.parse import urlsplit

BEGIN = '<!-- ew-litigation-source-watch:begin -->'
END = '<!-- ew-litigation-source-watch:end -->'
BOT = 'github-actions[bot]'
ALLOWED = {'www.justice.gov.uk', 'www.legislation.gov.uk', 'www.gov.uk', 'assets.publishing.service.gov.uk'}


def _safe(value, limit=200):
    return str(value or '').replace('\r',' ').replace('\n',' ').replace('|','/').replace('`', "'")[:limit]


def section(queue, previous_rows=()):
    if not isinstance(queue, list):
        raise ValueError('queue must be a list')
    rows = [BEGIN, '## Automated public-source observations', '',
            'These are technical observations, not verified legal changes or approval. A qualified reviewer must check current primary sources, commencement and applicability.', '',
            '| Source | Observation | Retrieval |', '|---|---|---|']
    for item in queue:
        if not isinstance(item, dict):
            raise ValueError('invalid source id')
        source_id = item.get('source_id')
        if not isinstance(source_id, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,96}', source_id):
            raise ValueError('invalid source id')
        url = item.get('url')
        if not isinstance(url, str):
            raise ValueError('invalid public source URL')
        parsed = urlsplit(url)
        if parsed.scheme != 'https' or parsed.hostname not in ALLOWED or parsed.username or parsed.password or parsed.query or parsed.fragment or any(c in url for c in ('\r','\n','|',' ')):
            raise ValueError('invalid public source URL')
        if item.get('status') not in {'changed_review_required', 'fetch_failed', 'not_checked'}:
            raise ValueError('invalid queue status')
        for field in ('observed', 'last_success', 'previous'):
            value = item.get(field)
            if value is not None and (not isinstance(value, str) or not re.fullmatch('[a-f0-9]{64}', value)):
                raise ValueError('invalid source digest')
        digest = item.get('observed') if item.get('observed') is not None else item.get('last_success')
        label = item['status']
        if item.get('reason') in ('baseline_missing', 'reverted_review_required'):
            label = item['reason']
        if digest is not None:
            label += ' ' + digest[:16]
        rows.append('| [' + _safe(source_id, 96) + '](' + url + ') | ' + _safe(label, 60) + ' | ' + _safe(item.get('retrieval_status'), 60) + ' |')
    for prior in previous_rows:
        if prior not in rows:
            rows.append(prior)
    if not queue and not previous_rows:
        rows.append('| None | No current technical observation; this is not legal verification. | — |')
    rows += ['', 'Observations remain listed until a human reviews and edits or closes this issue. Review current primary text, commencement, transition, jurisdiction and affected workflows; do not close solely because a page is unchanged.', END]
    return '\n'.join(rows)


def plan(queue, existing):
    new = section(queue)
    if not isinstance(existing, list):
        raise ValueError('issues must be a list')
    matches = [x for x in existing if isinstance(x, dict) and x.get('user', {}).get('login') == BOT and BEGIN in (x.get('body') or '')]
    if len(matches) > 1:
        raise ValueError('multiple bot review issues require manual reconciliation')
    if not matches:
        if not queue:
            return None
        return {'method':'POST','suffix':'issues','data':{'title':'[Legal source watch] Human review queue', 'body':new + '\n\n## Reviewer notes\n\nAdd decisions and follow-up outside the automated section.\n'}}
    issue = matches[0]
    body = issue.get('body') or ''
    if body.count(BEGIN) != 1 or body.count(END) != 1 or body.index(BEGIN) > body.index(END):
        raise ValueError('review issue markers require manual repair')
    if not queue:
        return None
    old_section = body[body.index(BEGIN):body.index(END)]
    old_rows = [line for line in old_section.splitlines() if line.startswith('| [')]
    new = section(queue, old_rows)
    updated = body[:body.index(BEGIN)] + new + body[body.index(END) + len(END):]
    if updated == body:
        return None
    number = issue.get('number')
    if type(number) is not int or number <= 0:
        raise ValueError('invalid issue number')
    return {'method':'PATCH','suffix':'issues/' + str(number),'data':{'body':updated}}


def sync(queue, repo, token, opener=None, *, allow_create=True):
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repo or '') or not token:
        raise ValueError('repository and token required')
    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None
    client = opener or build_opener(NoRedirect())
    def api(method, suffix, data=None):
        raw = None if data is None else json.dumps(data).encode()
        req = Request('https://api.github.com/repos/' + repo + '/' + suffix, data=raw, method=method,
                      headers={'Authorization':'Bearer ' + token,'Accept':'application/vnd.github+json',
                               'X-GitHub-Api-Version':'2022-11-28','User-Agent':'EW-Litigation-Source-Watch',
                               'Content-Type':'application/json'})
        with client.open(req, timeout=15) as response:
            return json.loads(response.read(2_000_000))
    existing = []
    for page in range(1, 11):
        items = api('GET', 'issues?state=open&per_page=100&page=' + str(page))
        if not isinstance(items, list):
            raise ValueError('unexpected issue list')
        existing.extend(i for i in items if 'pull_request' not in i)
        if len(items) < 100:
            break
    else:
        raise ValueError('too many open issues for safe deduplication')
    action = plan(queue, existing)
    if action and action['method'] == 'POST' and not allow_create:
        return {'action': 'needs_existing_issue'}
    if action:
        api(action['method'], action['suffix'], action['data'])
    return {'action':action['method'] if action else 'none'}


if __name__ == '__main__':
    import argparse
    from .json_input import load_file
    from .version import add_version
    parser = argparse.ArgumentParser(description=__doc__)
    add_version(parser)
    parser.add_argument('queue', help='private review-queue JSON in approved storage')
    parser.add_argument('--offline', action='store_true',
                        help='render the issue section locally without network or a token')
    args = parser.parse_args()
    try:
        queue = load_file(args.queue)
        if args.offline:
            result = {'mode': 'offline_preview', 'section': section(queue), 'synced': False,
                      'legal_status': 'unverified', 'requires_human_review': True}
        else:
            result = sync(queue, os.environ.get('GITHUB_REPOSITORY',''), os.environ.get('GITHUB_TOKEN',''))
        print(json.dumps(result))
    except (OSError, ValueError, HTTPError):
        # Do not expose tokens, untrusted error bodies or raw exception text.
        raise SystemExit('Review-issue synchronization failed; inspect permissions and retry.')
