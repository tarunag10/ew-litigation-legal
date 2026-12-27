"""Replayable public observations. Technical decisions never establish law or approval."""
import argparse
from copy import deepcopy
from datetime import date, datetime, timezone
import hashlib
import json
from pathlib import Path
import re

from .json_input import load_file, MAX_BYTES
from .source_registry import audit
from .source_watch import MAX_HEADING_SECTIONS, fetch_registered, validate_watch_inputs

ROOT = Path(__file__).resolve().parents[1]
NORMALISER = 'visible-html-v1-or-raw'
VERSION = 1


def _require(condition):
    if not condition:
        raise ValueError('invalid or incompatible source watch evidence')


def _hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def _fingerprint(value):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value)


def _day(value):
    _require(isinstance(value, str) and date.fromisoformat(value).isoformat() == value)


def _urls(urls):
    _require(isinstance(urls, dict) and 0 < len(urls) <= 32)
    for sid, url in urls.items():
        _require(isinstance(sid, str) and re.fullmatch('[A-Za-z0-9_-]{1,96}', sid))
        _require(isinstance(url, str) and url.startswith('https://') and url.strip() == url)


def initial_state(urls, baseline, provenance):
    """Only externally verified technical fingerprints belong in baseline. Empty is unresolved."""
    _urls(urls)
    _require(isinstance(provenance, str) and provenance.strip() and len(provenance) <= 256)
    _require(isinstance(baseline, dict) and set(baseline) <= set(urls))
    _require(all(_fingerprint(value) for value in baseline.values()))
    return {'version': VERSION, 'normaliser': NORMALISER, 'urls': dict(urls),
            'baseline': dict(baseline), 'provenance': provenance, 'runs': []}


def _configuration(clocks):
    if clocks:
        records = load_file(ROOT / 'knowledge/clock-sources.json')
        urls = {row['id']: row['url'] for row in records}
        _require(len(records) == len(urls))
        rules = [{'rule_id': cat, 'source_id': row['id']} for row in records for cat in row['categories']]
    else:
        records = load_file(ROOT / 'sources.json')
        ids = load_file(ROOT / 'knowledge/source-watch.json')['source_ids']
        urls = {row['id']: row['url'] for row in records if row['id'] in ids}
        _require(len(ids) == len(urls) and set(ids) == set(urls))
        rules = load_file(ROOT / 'knowledge/rule-register.json')['rules']
    _urls(urls)
    return records, urls, rules


def _transition(item, sid, current, status, as_of, decision):
    """Keep the previous successful observation across failures and the incident across reversions."""
    old, prior = item['baseline'], item['last_success']
    reason = 'fetch_failed'
    if current is not None:
        if current != prior:
            item['first_seen'] = as_of
        if old is None:
            reason = 'baseline_missing'
        elif current != old:
            reason = 'changed_review_required'
        elif item['pending']:
            reason = 'reverted_review_required'
        else:
            reason = 'unchanged'
        if reason != 'unchanged':
            item['pending'] = True
        if decision is not None:
            # Pending and reject cannot advance. The exact prior incident must
            # still be present on an independent fresh retrieval.
            _require(item['pending'] and prior == current and decision['previous'] == old
                     and decision['observed'] == current and decision['source_id'] == sid
                     and decision['observed_on'] == item['first_seen'])
            check = dict(decision, previous=old or current)
            validate_watch_inputs({sid: old or current}, [sid], [check], [], as_of)
            if decision['decision'] == 'accept_technical':
                item.update(baseline=current, pending=False)
                reason = 'accepted_technical'
        item.update(last_success=current, last_success_on=as_of)
    else:
        _require(decision is None)
    item.update(current=current, retrieval=status, checked_on=as_of, reason=reason,
                previous_observation=prior, previous_baseline=old)


def _replay(state):
    _require(isinstance(state, dict) and set(state) - {'sections'} == {
        'version', 'normaliser', 'urls', 'baseline', 'provenance', 'runs'})
    _require(type(state['version']) is int and state['version'] == VERSION
             and state['normaliser'] == NORMALISER and isinstance(state['runs'], list))
    initial_state(state['urls'], state['baseline'], state['provenance'])
    rows = {sid: dict(baseline=state['baseline'].get(sid), last_success=None, last_success_on=None,
                      current=None, checked_on=None, pending=sid not in state['baseline'], first_seen=None)
            for sid in state['urls']}
    previous_date, consumed = '', set()
    for run in state['runs']:
        _require(isinstance(run, dict) and set(run) == {'date', 'fingerprints', 'retrieval', 'decisions'})
        _day(run['date'])
        _require(previous_date <= run['date'])
        previous_date = run['date']
        for key in ('fingerprints', 'retrieval'):
            _require(isinstance(run[key], dict) and run[key].keys() == rows.keys())
        _require(isinstance(run['decisions'], dict) and run['decisions'].keys() <= rows.keys())
        for sid, item in rows.items():
            current, status = run['fingerprints'][sid], run['retrieval'][sid]
            _require(isinstance(status, str) and re.fullmatch('[a-z0-9_]{1,48}', status))
            _require((status == 'ok' and _fingerprint(current)) or (status != 'ok' and current is None))
            decision = run['decisions'].get(sid)
            if sid in run['decisions']:
                _require(isinstance(decision, dict) and _hash(decision) not in consumed)
                consumed.add(_hash(decision))
            _transition(item, sid, current, status, run['date'], decision)
    sections = state.get('sections', {})
    _require(isinstance(sections, dict) and sections.keys() <= rows.keys())
    for sid, values in sections.items():
        _require(rows[sid]['last_success'] is not None and isinstance(values, list)
                 and 1 <= len(values) <= MAX_HEADING_SECTIONS + 1 and all(map(_fingerprint, values)))
    return rows, consumed


def load_state(path, urls=None):
    state = load_file(path)
    _replay(state)
    _require(state['urls'] == (_configuration(False)[1] if urls is None else urls))
    return state


def observation(state, source_id):
    item = _replay(state)[0][source_id]
    return {'source_id': source_id, 'url': state['urls'][source_id], 'checked_on': item['checked_on'],
            'content_sha256': item['current'], 'available': item['current'] is not None,
            'pending_change': item['pending'] or item['current'] is None}


def advance(state, fetched, decisions, as_of, rules=()):
    """Append one scan without mutating earlier runs. A stale decision never clears a newer incident."""
    rows, consumed = _replay(state)
    _day(as_of)
    _require(isinstance(decisions, list))
    applied, stale = {}, set()
    for decision in decisions:
        _require(isinstance(decision, dict) and decision.get('source_id') in rows)
        sid = decision['source_id']
        item = rows[sid]
        if _hash(decision) in consumed:
            continue
        _require(sid not in applied and sid not in stale)
        current = fetched['fingerprints'][sid]
        if not (current and item['pending'] and item['last_success'] == current
                and decision.get('observed') == current and decision.get('previous') == item['baseline']
                and decision.get('observed_on') == item['first_seen']):
            stale.add(sid)
            continue
        applied[sid] = decision
    next_state = deepcopy(state)
    next_state['runs'].append({'date': as_of, 'fingerprints': deepcopy(fetched['fingerprints']),
                               'retrieval': deepcopy(fetched['retrieval']), 'decisions': deepcopy(applied)})
    # Only the last successful section index is needed. Repeating it per run
    # would exhaust the history limit quickly on long rules and legislation.
    sections = fetched.get('sections', {})
    _require(isinstance(sections, dict) and sections.keys() <= rows.keys())
    index = next_state.setdefault('sections', {})
    for sid in sections:
        _require(fetched['fingerprints'][sid] is not None)
    for sid, digest in fetched['fingerprints'].items():
        if digest is not None:
            index.pop(sid, None)
            if sid in sections:
                index[sid] = deepcopy(sections[sid])
    current_rows, _ = _replay(next_state)
    report, queue = [], []
    for sid, item in sorted(current_rows.items()):
        impact = sorted({r['rule_id'] for r in rules if r['source_id'] == sid})
        reason = item['reason']
        row = dict(id=sid, status=reason, previous=item['previous_baseline'], current=item['current'],
                   previous_observation=item['previous_observation'], last_success=item['last_success'],
                   last_success_on=item['last_success_on'], pending=item['pending'], affected_rules=impact,
                   first_seen=item['first_seen'], stale_decision=sid in stale)
        before = state.get('sections', {}).get(sid)
        after = sections.get(sid)
        row['changed_sections'] = None
        if before and after:
            from itertools import zip_longest
            row['changed_sections'] = [i for i, (a, b) in enumerate(zip_longest(before, after)) if a != b]
        report.append(row)
        if item['pending'] or item['current'] is None or sid in stale:
            queue.append(dict(source_id=sid, url=state['urls'][sid], previous=row['previous'],
                              observed=row['current'], last_success=row['last_success'],
                              status='fetch_failed' if item['current'] is None else 'changed_review_required',
                              reason=reason, retrieval_status=item['retrieval'], detected_on=as_of,
                              stale_decision=sid in stale, affected_rules=impact,
                              legal_status='unverified', requires_human_review=True))
    return dict(state=next_state, report=report, queue=queue)


def _write(path, data):
    raw = json.dumps(data, sort_keys=True, separators=(',', ':'), allow_nan=False).encode() + b'\n'
    _require(len(raw) <= MAX_BYTES)
    tmp = path.with_suffix('.tmp')
    tmp.write_bytes(raw)
    tmp.replace(path)


def scan(output, clocks=False, *, allow_network=False):
    _require(allow_network is True)
    registry, urls, rules = _configuration(clocks)
    today = datetime.now(timezone.utc).date().isoformat()
    if not clocks:
        _require(audit(registry, today)['valid'])
    output.mkdir(exist_ok=True)
    path = output / 'watch-state.json'
    state = load_state(path, urls) if path.exists() else initial_state(urls, {}, 'unreviewed cold start')
    key = 'clock-source-review-decisions.json' if clocks else 'source-review-decisions.json'
    decisions = ROOT / 'knowledge' / key
    decisions = load_file(decisions) if decisions.exists() else []
    fetched = fetch_registered(list(urls), allow_network=True, include_status=True, registry=registry,
                               include_sections=True)
    result = advance(state, fetched, decisions, today, rules)
    rows = _replay(result['state'])[0]
    _write(output / 'observed.json', fetched)
    _write(output / 'report.json', result['report'])
    _write(output / 'review-queue.json', result['queue'])
    _write(output / 'baseline.json', {sid: r['baseline'] for sid, r in rows.items() if r['baseline']})
    _write(path, result['state'])
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    from .version import add_version
    add_version(parser)
    parser.add_argument('--allow-network', action='store_true', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--clocks', action='store_true')
    args = parser.parse_args()
    result = scan(args.output, args.clocks, allow_network=args.allow_network)
    print('Sources:', len(result['report']), 'Review or retry:', len(result['queue']))
    raise SystemExit(2 if result['queue'] else 0)
