"""Synthetic records exercise decision binding. The production reader has no provider."""
import copy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from src import authority_decision as decision
from src.json_input import load_file
from src.rule_register import REGISTER, SOURCES

ROOT = Path(__file__).resolve().parents[1]


class DecisionTests(unittest.TestCase):
    def setUp(self):
        self.request = dict(rule_id='cpr.6.14', jurisdiction='england-and-wales',
                            court='fictional-court', route='part8', document_type='claim-form',
                            party_role='claimant', trigger='service_step',
                            event_date='2026-12-20', as_of='2026-12-23')
        self.row = load_file(REGISTER)['rules'][0]
        self.assertEqual(self.row['rule_id'], self.request['rule_id'])
        self.row.update(version_id='fictional-v1', court='fictional-court', effective_from='2026-12-20',
                        effective_to='2026-12-23', commencement='fixture', amendments='fixture',
                        transitional_provisions='fixture')
        self.register = dict(schema_version=1, rules=[self.row])
        self.source = next(s for s in load_file(SOURCES) if s['id'] == self.row['source_id'])
        self.source.update(authority_type='rule', status='reviewed_text')
        self.sources = [self.source]
        self.evidence = dict(
            observation=dict(url=self.row['url'], source_id=self.row['source_id'], checked_on='2026-12-23',
                             content_sha256='a'*64, available=True, pending_change=False),
            decision=dict(decision_id='fictional-D1', reviewer_ref='fictional-reviewer', state='accepted',
                          binding_sha256=decision.binding_digest(self.request, self.row, self.source),
                          content_sha256='a'*64, reviewed_on='2026-12-22', valid_until='2026-12-23',
                          conditions_met=True, exceptions_excluded=True, reviewed_open_end=False))

    def resolve(self):
        with patch.object(decision, '_read_evidence', return_value=self.evidence):
            return decision.resolve_authority(self.request, register=self.register, sources=self.sources)

    def test_single_inclusive_candidate_still_requires_human(self):
        for day in ('2026-12-20', '2026-12-23'):
            self.request['event_date'] = day
            self.evidence['decision']['binding_sha256'] = decision.binding_digest(self.request, self.row, self.source)
            result = self.resolve()
            self.assertEqual(result['matching_version_id'], 'fictional-v1', result)
            self.assertEqual(result['status'], 'blocked')
            self.assertIsNone(result['decision'])
            self.assertFalse(result['practitioner_approved'])
            self.assertEqual(result['candidates'][0]['verification_date'], '2026-12-23')
            self.assertEqual(len(result['candidates'][0]['decision_sha256']), 64)

    def test_no_provider_and_no_caller_approval(self):
        result = decision.resolve_authority(self.request, register=self.register, sources=self.sources)
        self.assertIn('evidence_unavailable', result['blockers'])
        for field in ('verified', 'provider', 'decision', 'available'):
            self.assertFalse(decision.resolve_authority(dict(self.request, **{field: True}))['valid'])

    def test_active_register_reports_unknowns(self):
        result = decision.resolve_authority(self.request)
        self.assertTrue(result['valid'])
        self.assertIsNone(result['matching_version_id'])
        self.assertIn('effective_start_unknown', result['blockers'])
        self.assertIn('effective_end_unknown', result['blockers'])
        self.assertIn('court_unknown', result['blockers'])

    def test_scope_or_proposition_change_invalidates(self):
        for obj, field in [(self.request, k) for k in ('route', 'party_role', 'trigger', 'document_type',
                                                       'court', 'jurisdiction')] + [
                (self.row, 'summary'), (self.row, 'pinpoint'), (self.source, 'title')]:
            with self.subTest(field=field), patch.dict(obj, {field: 'different'}):
                self.assertIsNone(self.resolve()['matching_version_id'])
        with patch.dict(self.request, as_of='2026-12-24'):
            self.assertIn('observation_stale', self.resolve()['blockers'])

    def test_unsafe_or_unbound_evidence(self):
        for key, variants in [('decision', dict(state='revoked', valid_until='2026-12-22', reviewer_ref=' ',
                                                 reviewed_on='2026-12-24', binding_sha256='0'*64,
                                                 conditions_met=1, exceptions_excluded=False,
                                                 content_sha256='b'*64, extra=True)),
                              ('observation', dict(checked_on='2026-12-22', source_id='NEW', url='https://',
                                                   available=1, pending_change=True, content_sha256='bad'))]:
            for field, value in variants.items():
                with self.subTest(field=field), patch.dict(self.evidence[key], {field: value}):
                    self.assertIsNone(self.resolve()['matching_version_id'])
        self.evidence.pop('observation')
        self.assertIsNone(self.resolve()['matching_version_id'])

    def test_open_interval_requires_finite_review_and_explicit_state(self):
        self.row['effective_to'] = None
        evidence = self.evidence['decision']
        evidence['binding_sha256'] = decision.binding_digest(self.request, self.row, self.source)
        self.assertIn('effective_end_unknown', self.resolve()['blockers'])
        evidence['reviewed_open_end'] = True
        self.assertEqual(self.resolve()['matching_version_id'], 'fictional-v1')
        evidence['valid_until'] = None
        self.assertIsNone(self.resolve()['matching_version_id'])

    def test_overlap_unknown_competitor_and_historical_version(self):
        other = dict(self.row, version_id='fictional-v2')
        self.register['rules'].append(other)
        self.assertIn('ambiguous_versions', self.resolve()['blockers'])
        other['effective_from'] = None
        self.assertIsNone(self.resolve()['matching_version_id'])
        other.update(effective_from='2025-01-01', effective_to='2025-12-31')
        self.assertEqual(self.resolve()['matching_version_id'], 'fictional-v1')
        self.register['rules'].append(copy.deepcopy(other))
        self.assertFalse(self.resolve()['valid'])

    def test_no_candidates_or_future_event(self):
        with patch.dict(self.request, rule_id='fictional.unknown'):
            self.assertIn('no_matching_version', self.resolve()['blockers'])
        with patch.dict(self.request, event_date='2026-12-24'):
            self.assertIn('no_matching_version', self.resolve()['blockers'])
            self.assertIn('outside_interval', self.resolve()['candidates'][0]['reasons'])
        with patch.dict(self.request, event_date='2026-12-23', as_of='2026-12-22'):
            self.assertIn('future_event_or_retrieval', self.resolve()['blockers'])

    def test_bad_input_or_provider_failure(self):
        for request in [None, [], dict(self.request, event_date='2026-02-30'),
                        dict(self.request, as_of='20261223'), dict(self.request, trigger='unknown')]:
            self.assertFalse(decision.resolve_authority(request)['valid'])
        with patch.object(decision, '_read_evidence', side_effect=RuntimeError('private detail')):
            result = decision.resolve_authority(self.request, register=self.register, sources=self.sources)
        self.assertIn('evidence_unavailable', result['blockers'])
        self.assertNotIn('private detail', str(result))

    def test_cli(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'query.json'
            for content, code in [(json.dumps(self.request), 2), ('{"a":1,"a":2}', 1)]:
                path.write_text(content, encoding='utf-8')
                proc = subprocess.run([sys.executable, '-m', 'src.authority_decision', str(path)],
                                      cwd=ROOT, text=True, capture_output=True)
                self.assertEqual(proc.returncode, code, proc.stderr)
                self.assertEqual(json.loads(proc.stdout)['status'], 'blocked')


class HistoryTests(unittest.TestCase):
    def setUp(self):
        from src.authority_ledger import Ledger
        from src.source_watch_engine import initial_state, advance
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = Ledger(Path(tmp.name) / 'history', create=True)
        fixture = DecisionTests()
        fixture.setUp()
        self.scope = fixture.request
        self.references = dict(register=fixture.register, sources=fixture.sources)
        self.item = fixture.evidence['decision']
        self.start = initial_state({'CPR6': fixture.row['url']}, {'CPR6': 'a'*64}, 'fixture')

        def scan(value, day='2026-12-23'):
            return advance(self.start, dict(fingerprints={'CPR6': value*64},
                                            retrieval={'CPR6': 'ok'}), [], day)['state']
        self.scan = scan

    def resolve(self, state):
        return self.store.resolve(self.scope, state, **self.references)

    def test_revocation_does_not_resurrect_old_decisions(self):
        import sqlite3
        self.store.append(self.item)
        self.assertEqual(self.resolve(self.scan('a'))['matching_version_id'], 'fictional-v1')
        self.assertIn('observation_stale', self.resolve(self.scan('a', '2026-12-22'))['blockers'])
        self.assertIn('source_unresolved', self.resolve(self.scan('b'))['blockers'])
        self.store.append(dict(self.item, state='revoked', decision_id='D2'))
        self.assertIsNone(self.resolve(self.scan('a'))['matching_version_id'])
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.append(self.item)
        with self.assertRaises(ValueError):
            self.store.append(dict(self.item, decision_id='D3', reviewed_on='2026-12-21'))

    def test_corruption_and_malformed_rows(self):
        from contextlib import closing
        for change in [dict(state='revoked'), dict(reviewed_open_end=1), dict(extra='x')]:
            with self.assertRaises(ValueError):
                self.store.append(dict(self.item, **change))
        self.store.append(self.item)
        with closing(self.store.connect()) as db, db:
            db.execute("UPDATE history SET chain='invalid'")
        with self.assertRaises(ValueError):
            self.resolve(self.scan('a'))

    def test_private_dependency_impact(self):
        from src.authority_ledger import impact
        case = load_file(ROOT / 'examples/workspace-case-synthetic.json')
        matter = case['graph']['matter']
        row = load_file(REGISTER)['rules'][0]
        matter['authorities'].append(dict(id='T1', status='verified', checked_on=matter['as_of'],
                                          rule_version_id=row['version_id'], url=row['url'], pinpoint='6.14'))
        matter['findings'][0]['authority_ids'] = ['T1']
        self.assertEqual(impact(case, self.scan('a', matter['as_of']))['requires_recheck'], [])
        report = impact(case, self.scan('b', matter['as_of']))
        self.assertEqual([r['subject_type'] for r in report['requires_recheck']], ['action','authority','finding'])
        self.assertNotIn('hearing listed', json.dumps(report))

    def test_technical_acceptance_does_not_refresh_a_finding(self):
        from src.authority_ledger import impact
        from src.source_watch_engine import advance
        case = load_file(ROOT / 'examples/workspace-case-synthetic.json')
        matter = case['graph']['matter']
        day = matter['as_of']
        row = load_file(REGISTER)['rules'][0]
        matter['authorities'].append(dict(id='T1', status='verified', checked_on=day,
                                          rule_version_id=row['version_id'], url=row['url'], pinpoint='6.14'))
        prior = self.scan('a', day)
        fetch = dict(fingerprints={'CPR6': 'b'*64}, retrieval={'CPR6': 'ok'})
        changed = advance(prior, fetch, [], day)['state']
        accept = dict(source_id='CPR6', previous='a'*64, observed='b'*64, observed_on=day,
                      reviewed_on=day, reviewer='fictional', decision='accept_technical',
                      evidence='fixture', affected_rules=['cpr.6.14'])
        current = advance(changed, fetch, [accept], day)['state']
        self.assertTrue(impact(case, current, prior)['requires_recheck'])
        self.assertTrue(impact(case, current)['requires_recheck'])
        self.assertFalse(impact(case, current, current)['requires_recheck'])
