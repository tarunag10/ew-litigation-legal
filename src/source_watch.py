"""Compare supplied public-source fingerprints offline; never determines legal effect."""
import json
import sys
import re


def compare(previous, current):
    if not isinstance(previous, dict) or not isinstance(current, dict):
        raise ValueError('fingerprints must be objects')
    result = []
    for source_id, observed in sorted(current.items()):
        if not isinstance(source_id, str) or not source_id:
            raise ValueError('invalid source id')
        before = previous.get(source_id)
        if before is not None and (not isinstance(before, str) or not re.fullmatch('[0-9a-f]{64}', before)):
            raise ValueError('invalid baseline fingerprint')
        if observed is None:
            status = 'fetch_failed'
        elif not isinstance(observed, str) or not re.fullmatch('[0-9a-f]{64}', observed):
            raise ValueError('invalid current fingerprint')
        elif before is None:
            status = 'baseline_missing'
        elif before == observed:
            status = 'unchanged'
        else:
            status = 'changed_review_required'
        result.append({'id': source_id, 'status': status, 'previous': before, 'current': observed})
    for source_id in sorted(set(previous) - set(current)):
        result.append({'id': source_id, 'status': 'not_checked', 'previous': previous[source_id], 'current': None})
    return result


def retained_baseline(previous, current):
    """Initialise new fingerprints; preserve old baseline on change or failure."""
    comparison = compare(previous, current)
    updated = dict(previous)
    for row in comparison:
        if row['status'] == 'baseline_missing':
            updated[row['id']] = row['current']
    return updated


def apply_review_decisions(previous, current, decisions):
    """Advance only the specific fingerprint acknowledged by a recorded reviewer."""
    from datetime import date
    if not isinstance(previous, dict) or not isinstance(current, dict) or not isinstance(decisions, list):
        raise ValueError('invalid review decisions')
    result = dict(previous)
    seen = set()
    for item in decisions:
        if not isinstance(item, dict) or set(item) != {'source_id', 'previous', 'observed', 'reviewer', 'reviewed_on', 'evidence', 'decision'}:
            raise ValueError('invalid review decision')
        sid = item['source_id']
        if not isinstance(sid, str) or sid in seen or sid not in previous or sid not in current:
            raise ValueError('unknown or duplicate reviewed source')
        seen.add(sid)
        if any(not isinstance(item[k], str) or not item[k].strip() for k in ('reviewer', 'evidence', 'decision')):
            raise ValueError('review details required')
        try:
            date.fromisoformat(item['reviewed_on'])
        except (TypeError, ValueError):
            raise ValueError('valid review date required') from None
        for k in ('previous', 'observed'):
            if not isinstance(item[k], str) or not re.fullmatch('[0-9a-f]{64}', item[k]):
                raise ValueError('invalid reviewed fingerprint')
        if result[sid] == item['observed']:
            continue
        if result[sid] != item['previous']:
            raise ValueError('review decision does not match baseline')
        if current[sid] == item['observed']:
            result[sid] = item['observed']
    return result


def fingerprint_content(body):
    """Hash visible HTML text and links, or raw bytes for non-HTML.

    Dynamic scripts and presentation markup are excluded. This can miss
    changes in hidden metadata or content delivered only by scripts.
    """
    import hashlib
    from html.parser import HTMLParser
    from urllib.parse import urlsplit

    if not isinstance(body, bytes):
        raise ValueError('content must be bytes')
    beginning = body[:4096].lower()
    if b'<html' not in beginning and b'<!doctype html' not in beginning:
        return hashlib.sha256(body).hexdigest()

    class VisibleHTML(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.stack, self.suppressed, self.main_depth = [], 0, 0
            self.all_parts, self.main_parts = [], []
            self.found_main = False
        def add(self, value):
            value = ' '.join(value.split())
            if value and not self.suppressed:
                self.all_parts.append(value)
                if self.main_depth:
                    self.main_parts.append(value)
        def handle_starttag(self, tag, attrs):
            if tag in {'area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'}:
                return
            attributes = dict(attrs)
            hidden = tag in {'script','style','noscript','svg','nav','footer','header','head'} or 'hidden' in attributes or attributes.get('aria-hidden') == 'true'
            is_main = tag == 'main' or attributes.get('role') == 'main'
            self.stack.append((tag, hidden, is_main))
            if hidden:
                self.suppressed += 1
            if is_main:
                self.found_main = True
                self.main_depth += 1
            if tag == 'a' and not self.suppressed:
                href = attributes.get('href') or ''
                parsed = urlsplit(href)
                if href and parsed.scheme.lower() in {'', 'https'} and not href.startswith('#'):
                    self.add('LINK:' + href)
        def handle_startendtag(self, tag, attrs):
            self.handle_starttag(tag, attrs)
            if self.stack and self.stack[-1][0] == tag:
                self.handle_endtag(tag)
        def handle_endtag(self, tag):
            # Pop only a matching open tag; malformed HTML cannot expose skipped scripts.
            positions = [i for i, entry in enumerate(self.stack) if entry[0] == tag]
            if not positions:
                return
            for _, hidden, is_main in self.stack[positions[-1]:]:
                self.suppressed -= int(hidden)
                self.main_depth -= int(is_main)
            del self.stack[positions[-1]:]
        def handle_data(self, data):
            self.add(data)
    parser = VisibleHTML()
    parser.feed(body.decode('utf-8', errors='replace'))
    parts = parser.main_parts if parser.found_main else parser.all_parts
    if not parts:
        raise ValueError('empty_html_content')
    canonical = ('visible-html-v1\n' + '\n'.join(parts)).encode('utf-8')
    return hashlib.sha256(canonical).hexdigest()


def fetch_registered(source_ids, allow_network=False, opener=None, pause=None, include_status=False):
    """Fetch bounded public registry URLs only with explicit opt-in.

    This does not verify that the contents are law, current or authentic. The
    caller must supply only public source IDs; no matter identifiers belong in
    a registry. External restrictions and publisher terms still apply.
    """
    import hashlib
    import time
    from urllib.error import HTTPError, URLError
    from pathlib import Path
    from urllib.parse import urlsplit
    from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request

    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None

    if allow_network is not True:
        raise ValueError('network access must be explicitly enabled')
    if not isinstance(source_ids, list) or not 1 <= len(source_ids) <= 32 or not all(isinstance(x, str) and x for x in source_ids) or len(set(source_ids)) != len(source_ids):
        raise ValueError('supply one to 32 unique source ids')
    registry = json.loads((Path(__file__).resolve().parent.parent / 'sources.json').read_text(encoding='utf-8'))
    by_id = {item['id']: item for item in registry}
    allowed_hosts = {'www.justice.gov.uk', 'www.legislation.gov.uk', 'www.gov.uk', 'assets.publishing.service.gov.uk'}
    # Preflight every URL before making a request.
    requests = []
    for source_id in source_ids:
        source = by_id.get(source_id)
        if not source:
            raise ValueError('unknown source id')
        url = source.get('url', '')
        parts = urlsplit(url)
        if parts.scheme != 'https' or parts.hostname not in allowed_hosts or parts.username or parts.password or parts.port not in (None, 443) or parts.query or parts.fragment:
            raise ValueError('source URL is outside approved public registry hosts')
        requests.append((source_id, url))
    client = opener or build_opener(ProxyHandler({}), NoRedirect())
    delay = pause or time.sleep
    observed, retrieval = {}, {}
    for index, (source_id, url) in enumerate(requests):
        if index:
            delay(1)
        try:
            request = Request(url, headers={'User-Agent': 'EW-Litigation-Source-Review/0.1'})
            with client.open(request, timeout=10) as response:
                if response.geturl() != url or response.status != 200:
                    raise ValueError('unexpected_response')
                body = response.read(1048577)
                if len(body) > 1048576:
                    raise ValueError('too_large')
                observed[source_id] = fingerprint_content(body)
                retrieval[source_id] = 'ok'
        except HTTPError as exc:
            observed[source_id] = None
            retrieval[source_id] = 'redirect' if 300 <= exc.code < 400 else 'http_' + str(exc.code)
        except ValueError as exc:
            observed[source_id] = None
            retrieval[source_id] = str(exc) if str(exc) in {'too_large', 'unexpected_response', 'empty_html_content'} else 'invalid_response'
        except (URLError, OSError, TimeoutError):
            observed[source_id] = None
            retrieval[source_id] = 'network_error'
        except Exception:
            # Do not log exception strings, which might contain sensitive paths.
            observed[source_id] = None
            retrieval[source_id] = 'retrieval_error'
    return {'fingerprints': observed, 'retrieval': retrieval} if include_status else observed


if __name__ == '__main__':
    try:
        if len(sys.argv) >= 4 and sys.argv[1:3] == ['--fetch', '--allow-network']:
            print(json.dumps(fetch_registered(sys.argv[3:], allow_network=True), indent=2))
        elif len(sys.argv) == 3 and not sys.argv[1].startswith('--'):
            with open(sys.argv[1], encoding='utf-8') as f: before = json.load(f)
            with open(sys.argv[2], encoding='utf-8') as f: after = json.load(f)
            print(json.dumps(compare(before, after), indent=2))
        else:
            raise SystemExit('usage: python -m src.source_watch BASELINE.json OBSERVED.json | --fetch --allow-network SOURCE_ID [SOURCE_ID...]')
    except (OSError, ValueError) as exc:
        raise SystemExit(str(exc))
