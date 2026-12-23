"""Public observation replay and workflow recovery, using no live registry traffic."""
import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import MagicMock, Mock, patch
from zipfile import ZipFile

from src.github_review_issue import BOT, plan, sync
from src.source_watch import fetch_registered
from src.source_watch_engine import (advance, initial_state, load_state, observation, scan,
                                     _configuration)
from src.source_watch_restore import restore

URLS = {'CPR6': 'https://www.justice.gov.uk/courts/procedure-rules/civil/rules/part06'}
A, B, C = (v * 64 for v in 'abc')
DAY = '2026-12-21'
RULES = [{'source_id': 'CPR6', 'rule_id': '6.14'}, {'source_id': 'CPR8', 'rule_id': '8.3'}]


def fetch(value):
    return dict(fingerprints={'CPR6': value}, retrieval={'CPR6': 'ok' if value else 'network_error'})


def decision(previous=A, observed=B, when=DAY):
    return dict(source_id='CPR6', decision='accept_technical', previous=previous, observed=observed,
                observed_on=when, reviewed_on=when, affected_rules=['6.14'],
                reviewer='synthetic reviewer', evidence='fictional retained report')


class WatchEngineTests(TestCase):
    def setUp(self):
        self.state = initial_state(URLS, {'CPR6': A}, 'test')

    def step(self, value, decisions=(), today=DAY):
        result = advance(self.state, fetch(value), list(decisions), today, RULES)
        self.state = result['state']
        return result

    def test_repeated_change_failure_reversion_and_new_incident(self):
        self.assertEqual(self.step(A)['queue'], [])
        first = self.step(B)
        self.assertEqual(first['queue'][0]['affected_rules'], ['6.14'])
        failure = self.step(None)
        self.assertEqual(failure['queue'][0]['status'], 'fetch_failed')
        self.assertEqual(failure['queue'][0]['last_success'], B)
        self.assertFalse(observation(self.state, 'CPR6')['available'])
        third = self.step(C, [decision()])
        self.assertEqual(third['report'][0]['previous_observation'], B)
        self.assertTrue(third['queue'][0]['stale_decision'])
        reverted = self.step(A)
        self.assertEqual(reverted['queue'][0]['reason'], 'reverted_review_required')
        self.assertTrue(observation(self.state, 'CPR6')['pending_change'])
        self.assertEqual(self.step(A, [decision(A, A)])['queue'], [])
        self.assertTrue(self.step(B)['queue'])
        self.assertEqual(len(first['state']['runs']), 2)

    def test_only_exact_prior_observation_can_advance_once(self):
        self.step(B)
        self.assertTrue(self.step(B, [dict(decision(), decision='pending')])['queue'])
        accepted = self.step(B, [decision()])
        self.assertFalse(accepted['queue'])
        self.assertFalse(observation(self.state, 'CPR6')['pending_change'])
        self.assertEqual(self.step(B, [decision()])['report'][0]['status'], 'unchanged')
        self.step(C)
        self.assertEqual(self.step(C, [decision(), decision(B, C)])['queue'], [])
        self.assertEqual(self.step(B, [decision()])['report'][0]['previous'], C)

    def test_no_implicit_first_approval(self):
        self.state = initial_state(URLS, {}, 'cold')
        self.assertEqual(self.step(B)['queue'][0]['reason'], 'baseline_missing')
        self.assertTrue(self.step(B)['queue'])
        self.assertFalse(self.step(B, [decision(None, B)])['queue'])

    def test_invalid_dates_partial_scans_inconsistent_observations(self):
        self.step(B)
        with self.assertRaises(ValueError):
            self.step(B, [dict(decision(), reviewed_on='2099-01-01')])
        with self.assertRaises(ValueError):
            self.step(C, today='2026-12-20')
        with self.assertRaises(ValueError):
            advance(self.state, {'fingerprints': {}, 'retrieval': {}}, [], DAY)
        with self.assertRaises(ValueError):
            advance(self.state, dict(fetch(B), retrieval={'CPR6': 'network_error'}), [], DAY)

    def test_recovery_replays_decisions_and_rejects_url_or_normaliser_change(self):
        self.step(B)
        self.step(B, [decision()])
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'state.json'
            path.write_text(json.dumps(self.state))
            self.assertEqual(load_state(path, URLS), self.state)
            with self.assertRaises(ValueError):
                load_state(path, {'CPR6': URLS['CPR6'] + 'changed'})
            for change in ({'normaliser': 'old'}, {'version': True}, {'baseline': {'CPR6': C}}):
                path.write_text(json.dumps(dict(self.state, **change)))
                with self.assertRaises(ValueError):
                    load_state(path, URLS)

    def test_artifact_transport_integrity_and_cache_loss(self):
        self.step(B)
        raw = io.BytesIO()
        with ZipFile(raw, 'w') as archive:
            for prefix in ('', 'clocks/'):
                archive.writestr(prefix + 'watch-state.json', json.dumps(self.state))
        body = raw.getvalue()
        digest = hashlib.sha256(body).hexdigest()
        self.assertEqual(restore(body, digest, URLS, URLS), (self.state, self.state))
        with self.assertRaises(ValueError):
            restore(body, A, URLS, URLS)
        with self.assertRaises(ValueError):
            restore(body, digest, URLS, {})

    def test_distinct_issue_observations_and_update_only(self):
        first = self.step(B)['queue']
        issue = {'number': 7, 'user': {'login': BOT}, 'body': plan(first, [])['data']['body']}
        self.assertIsNone(plan(first, [issue]))
        second = self.step(C)['queue']
        body = plan(second, [issue])['data']['body']
        self.assertIn(B[:16], body)
        self.assertIn(C[:16], body)
        client = MagicMock()
        client.open.return_value = io.BytesIO(b'[]')
        result = sync(second, 'test/repo', 'synthetic', opener=client, allow_create=False)
        self.assertEqual(result['action'], 'needs_existing_issue')
        self.assertEqual(client.open.call_count, 1)

    def test_clock_scan_is_opt_in_and_persistent(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            with self.assertRaises(ValueError):
                scan(path, clocks=True)
            with patch('src.source_watch_engine.fetch_registered') as fake:
                for clocks in (False, True):
                    output = path / str(clocks)
                    _, urls, _ = _configuration(clocks)
                    fake.return_value = dict(fingerprints=dict.fromkeys(urls, B), retrieval=dict.fromkeys(urls, 'ok'))
                    self.assertEqual(len(scan(output, clocks, allow_network=True)['queue']), len(urls))
                    scan(output, clocks, allow_network=True)
                    state = load_state(output / 'watch-state.json', urls)
                    self.assertEqual(len(state['runs']), 2)
                    self.assertEqual(json.loads((output / 'baseline.json').read_text()), {})

    def test_challenge_and_bad_media_are_failures(self):
        client = MagicMock()
        response = client.open.return_value.__enter__.return_value
        response.status = 200
        response.geturl.return_value = URLS['CPR6']
        for media, body in [('text/html', b'<html><title>Access denied</title></html>'),
                            ('image/jpeg', b'x'), ('text/plain', b'  ')]:
            response.headers.get_content_type.return_value = media
            response.read.return_value = body
            self.assertIsNone(fetch_registered(['CPR6'], allow_network=True, opener=client)['CPR6'])

    def test_section_locations_across_failure_without_public_text(self):
        from src.source_watch import fingerprint_content
        client = MagicMock()
        response = client.open.return_value.__enter__.return_value
        response.status = 200
        response.headers.get_content_type.return_value = 'text/html'
        response.geturl.return_value = URLS['CPR6']

        def page(value, hidden):
            body = (b'<html><head><title>DO-NOT-COPY</title></head><main>'
                    b'<h1>FIRST-TITLE</h1><div hidden><h2>' + hidden + b'</h2></div>'
                    b'<h2>SECOND-TITLE</h2>' + value + b'</main></html>')
            response.read.return_value = body
            fetched = fetch_registered(['CPR6'], allow_network=True, opener=client,
                                       include_status=True, include_sections=True)
            self.assertEqual(fetched['fingerprints']['CPR6'], fingerprint_content(body))
            result = advance(self.state, fetched, [], DAY)
            self.state = result['state']
            for text in ('DO-NOT-COPY', 'FIRST-TITLE', 'SECOND-TITLE', 'BODY-CONTENT'):
                self.assertNotIn(text, json.dumps([fetched, result]))
            return result['report'][0]['changed_sections']

        self.assertIsNone(page(b'BODY-CONTENT', b'noise'))
        self.assertEqual(page(b'BODY-CONTENT', b'other'), [])
        self.assertIsNone(self.step(None)['report'][0]['changed_sections'])
        self.assertEqual(page(b'BODY-CONTENT changed', b'other'), [2])
        self.assertIsNone(self.step(B)['report'][0]['changed_sections'])
        self.assertNotIn('CPR6', self.state['sections'])

    def test_section_overflow_is_coalesced_and_invalid_metadata_is_rejected(self):
        from src.source_watch import fingerprint_content
        before, after = [], []
        body = b'<html>' + b'<h2>section</h2>' * 300
        fingerprint_content(body, sections=before)
        fingerprint_content(body + b'updated', sections=after)
        self.assertEqual(len(before), 129)
        self.assertEqual(before[:-1], after[:-1])
        self.assertNotEqual(before[-1], after[-1])
        for invalid in (before + [A], ['raw heading'], []):
            with self.assertRaises(ValueError):
                advance(self.state, dict(fetch(B), sections={'CPR6': invalid}), [], DAY)
