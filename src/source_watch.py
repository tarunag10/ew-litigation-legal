"""Compare supplied public-source fingerprints offline; never determines legal effect."""
import json
import sys
import re


def compare(previous, current):
    if not isinstance(previous, dict) or not isinstance(current, dict):
        raise ValueError('fingerprints must be objects')
    for source_id, before in previous.items():
        if not isinstance(source_id, str) or not source_id:
            raise ValueError('invalid source id')
        if not isinstance(before, str) or not re.fullmatch('[0-9a-f]{64}', before):
            raise ValueError('invalid baseline fingerprint')
    result = []
    for source_id, observed in sorted(current.items()):
        if not isinstance(source_id, str) or not source_id:
            raise ValueError('invalid source id')
        before = previous.get(source_id)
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


def validate_watch_inputs(previous, source_ids, decisions, enrolments, as_of):
    """Validate the complete baseline and decisions before any retrieval."""
    from datetime import date
    if not isinstance(source_ids, list) or not source_ids or not all(isinstance(x, str) and x.strip() for x in source_ids) or len(set(source_ids)) != len(source_ids):
        raise ValueError('invalid source list')
    if not isinstance(previous, dict) or not previous or not isinstance(enrolments, list) or not all(isinstance(x, str) and x.strip() for x in enrolments) or len(set(enrolments)) != len(enrolments):
        raise ValueError('invalid baseline or enrolments')
    if set(enrolments) != set(source_ids) - set(previous) or set(previous) - set(source_ids):
        raise ValueError('baseline IDs require explicit enrolment or removal review')
    if any(not isinstance(v, str) or not re.fullmatch('[0-9a-f]{64}', v) for v in previous.values()):
        raise ValueError('invalid baseline fingerprint')
    try:
        today = date.fromisoformat(as_of)
        if today.isoformat() != as_of:
            raise ValueError
    except (TypeError, ValueError):
        raise ValueError('invalid run date') from None
    if not isinstance(decisions, list):
        raise ValueError('invalid review decisions')
    seen = set()
    for item in decisions:
        if not isinstance(item, dict) or set(item) != {'source_id', 'previous', 'observed', 'observed_on', 'reviewer', 'reviewed_on', 'evidence', 'decision', 'affected_rules'}:
            raise ValueError('invalid review decision')
        sid = item['source_id']
        if not isinstance(sid, str) or sid in seen or sid not in previous:
            raise ValueError('unknown or duplicate reviewed source')
        seen.add(sid)
        if item['decision'] not in {'accept_technical', 'pending', 'reject'} or any(not isinstance(item[k], str) or not item[k].strip() for k in ('reviewer', 'evidence')):
            raise ValueError('review details required')
        if not isinstance(item['affected_rules'], list) or not item['affected_rules'] or not all(isinstance(x, str) and x.strip() for x in item['affected_rules']):
            raise ValueError('affected rules required')
        try:
            observed = date.fromisoformat(item['observed_on'])
            reviewed = date.fromisoformat(item['reviewed_on'])
            if observed.isoformat() != item['observed_on'] or reviewed.isoformat() != item['reviewed_on'] or not observed <= reviewed <= today:
                raise ValueError
        except (TypeError, ValueError):
            raise ValueError('valid review date required') from None
        for k in ('previous', 'observed'):
            if not isinstance(item[k], str) or not re.fullmatch('[0-9a-f]{64}', item[k]):
                raise ValueError('invalid reviewed fingerprint')
        if previous[sid] not in {item['previous'], item['observed']}:
            raise ValueError('review decision does not match baseline')


def apply_review_decisions(previous, current, decisions, as_of, enrolments=()):
    """Advance only an explicitly accepted fingerprint observed again."""
    validate_watch_inputs(previous, list(current), decisions, list(enrolments), as_of)
    result = dict(previous)
    for item in decisions:
        sid = item['source_id']
        if item['decision'] != 'accept_technical' or result[sid] == item['observed']:
            continue
        if current[sid] == item['observed']:
            result[sid] = item['observed']
    return result


MAX_HEADING_SECTIONS = 128


def fingerprint_content(body, *, sections=None):
    """Hash visible HTML text and links, or raw bytes for non-HTML.

    Dynamic scripts and presentation markup are excluded. This can miss
    changes in hidden metadata or content delivered only by scripts.
    """
    import hashlib
    from html.parser import HTMLParser
    from urllib.parse import urlsplit

    if not isinstance(body, bytes):
        raise ValueError('content must be bytes')
    if not body:
        raise ValueError('empty_content')
    beginning = body[:4096].lower()
    if b'<html' not in beginning and b'<!doctype html' not in beginning:
        return hashlib.sha256(body).hexdigest()

    class VisibleHTML(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.stack, self.suppressed, self.main_depth = [], 0, 0
            self.all_parts, self.main_parts = [], []
            self.found_main = False
            self.all_headings, self.main_headings = [], []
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
            if sections is not None and not self.suppressed and tag in {'h1','h2','h3','h4','h5','h6'}:
                if len(self.all_headings) < MAX_HEADING_SECTIONS:
                    self.all_headings.append(len(self.all_parts))
                if self.main_depth and len(self.main_headings) < MAX_HEADING_SECTIONS:
                    self.main_headings.append(len(self.main_parts))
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
    if sections is not None:
        headings = parser.main_headings if parser.found_main else parser.all_headings
        bounds = [0, *headings, len(parts)]
        for start, end in zip(bounds, bounds[1:]):
            chunk = '\n'.join(parts[start:end]).encode('utf-8')
            sections.append(hashlib.sha256(b'heading-v1\n' + chunk).hexdigest())
    canonical = ('visible-html-v1\n' + '\n'.join(parts)).encode('utf-8')
    return hashlib.sha256(canonical).hexdigest()


def fetch_registered(source_ids, allow_network=False, opener=None, pause=None, include_status=False, *, registry=None, include_sections=False):
    """Fetch bounded public registry URLs only with explicit opt-in.

    This does not verify that the contents are law, current or authentic. The
    caller must supply only public source IDs; no matter identifiers belong in
    a registry. External restrictions and publisher terms still apply.
    """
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
    if registry is None:
        registry = json.loads((Path(__file__).resolve().parent.parent / 'sources.json').read_text(encoding='utf-8'))
    by_id = {item['id']: item for item in registry}
    if len(by_id) != len(registry):
        raise ValueError('duplicate registry id')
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
    observed, retrieval, locations = {}, {}, {}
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
                headers = getattr(response, 'headers', None)
                media = headers.get_content_type() if hasattr(headers, 'get_content_type') else None
                if isinstance(media, str) and media not in {
                        'text/html', 'application/xhtml+xml', 'application/pdf', 'text/plain',
                        'application/xml', 'text/xml', 'application/json'}:
                    raise ValueError('unexpected_response')
                if not body.strip() or any(token in body[:4096].lower() for token in (
                        b'<title>just a moment', b'<title>access denied', b'<title>captcha',
                        b'<title>verify you are human', b'<title>request blocked')):
                    raise ValueError('unexpected_response')
                sections = [] if include_sections else None
                observed[source_id] = fingerprint_content(body, sections=sections)
                if sections:
                    locations[source_id] = sections
                retrieval[source_id] = 'ok'
        except HTTPError as exc:
            observed[source_id] = None
            retrieval[source_id] = 'redirect' if 300 <= exc.code < 400 else 'http_' + str(exc.code)
        except ValueError as exc:
            observed[source_id] = None
            retrieval[source_id] = str(exc) if str(exc) in {'too_large', 'unexpected_response', 'empty_html_content', 'empty_content'} else 'invalid_response'
        except (URLError, OSError, TimeoutError):
            observed[source_id] = None
            retrieval[source_id] = 'network_error'
        except Exception:
            # Do not log exception strings, which might contain sensitive paths.
            observed[source_id] = None
            retrieval[source_id] = 'retrieval_error'
    if include_status:
        result = {'fingerprints': observed, 'retrieval': retrieval}
        if include_sections:
            result['sections'] = locations
        return result
    return observed


if __name__ == '__main__':
    from .json_input import load_file
    try:
        if len(sys.argv) >= 4 and sys.argv[1:3] == ['--fetch', '--allow-network']:
            print(json.dumps(fetch_registered(sys.argv[3:], allow_network=True), indent=2))
        elif len(sys.argv) == 3 and not sys.argv[1].startswith('--'):
            before = load_file(sys.argv[1])
            after = load_file(sys.argv[2])
            print(json.dumps(compare(before, after), indent=2))
        else:
            raise SystemExit('usage: python -m src.source_watch BASELINE.json OBSERVED.json | --fetch --allow-network SOURCE_ID [SOURCE_ID...]')
    except (OSError, ValueError) as exc:
        raise SystemExit(str(exc))
