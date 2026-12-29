"""Offline controls for bounded input validation, CLI metadata and issue preview."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from src import version as version_module
from src.github_review_issue import section
from src.json_input import load_bytes
from src.source_review_queue import build_queue
from src.source_watch import compare, retained_baseline

ROOT = Path(__file__).resolve().parents[1]
GOOD_URL = 'https://www.justice.gov.uk/courts/procedure-rules/civil/rules/part02'
DIGEST = 'a' * 64


def item(**changes):
    row = {'source_id': 'CPR2', 'url': GOOD_URL,
           'status': 'changed_review_required', 'observed': DIGEST}
    row.update(changes)
    return row


class JsonInputHardeningTests(unittest.TestCase):
    def test_non_bytes_input_is_a_value_error_not_attribute_error(self):
        for value in ('{}', None, 7, ['x'], memoryview(b'{}')):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, 'JSON bytes required'):
                load_bytes(value)
        self.assertEqual(load_bytes(bytearray(b'{"x":1}')), {'x': 1})
        self.assertEqual(load_bytes(b'{"x":1}'), {'x': 1})

    def test_duplicate_and_nonfinite_checks_unchanged(self):
        for raw, message in ((b'{"x":1,"x":2}', 'duplicate JSON key'),
                             (b'{"x":NaN}', 'non-finite JSON number')):
            with self.subTest(raw=raw), self.assertRaisesRegex(ValueError, message):
                load_bytes(raw)


class SourceWatchHardeningTests(unittest.TestCase):
    def test_invalid_baseline_is_rejected_even_when_source_not_checked(self):
        for previous in ({'REMOVED': 'not-a-digest'}, {'REMOVED': None}, {'REMOVED': 7}):
            with self.subTest(previous=previous), self.assertRaisesRegex(ValueError, 'invalid baseline fingerprint'):
                compare(previous, {})
            with self.subTest(previous=previous), self.assertRaisesRegex(ValueError, 'invalid baseline fingerprint'):
                retained_baseline(previous, {})
        with self.assertRaisesRegex(ValueError, 'invalid source id'):
            compare({'': DIGEST}, {})

    def test_valid_removed_source_and_current_checks_still_work(self):
        rows = compare({'REMOVED': DIGEST}, {'NEW': DIGEST})
        self.assertEqual([(r['id'], r['status']) for r in rows],
                         [('NEW', 'baseline_missing'), ('REMOVED', 'not_checked')])
        with self.assertRaisesRegex(ValueError, 'invalid current fingerprint'):
            compare({}, {'CPR2': 'bad'})


class ReviewIssueHardeningTests(unittest.TestCase):
    def test_section_rejects_malformed_fields_as_value_errors(self):
        cases = [
            (item(observed=''), 'invalid source digest'),
            (item(observed=0), 'invalid source digest'),
            (item(observed=None, last_success=''), 'invalid source digest'),
            (item(previous='bad'), 'invalid source digest'),
            (item(source_id=7), 'invalid source id'),
            (item(source_id=''), 'invalid source id'),
            (item(url=7), 'invalid public source URL'),
            (item(url=None), 'invalid public source URL'),
            (item(url='https://evil.example/x'), 'invalid public source URL'),
            (item(status='approved'), 'invalid queue status'),
        ]
        for row, message in cases:
            with self.subTest(row=row), self.assertRaisesRegex(ValueError, message):
                section([row])
        with self.assertRaisesRegex(ValueError, 'invalid source id'):
            section(['not an object'])
        with self.assertRaisesRegex(ValueError, 'queue must be a list'):
            section({})

    def test_section_accepts_valid_digest_and_escapes_cells(self):
        text = section([item(retrieval_status='ok|injected')])
        self.assertIn('| [CPR2](' + GOOD_URL + ') | changed_review_required ' + DIGEST[:16] + ' | ok/injected |', text)
        self.assertIn('not verified legal changes or approval', text)
        prior = section([item(previous=DIGEST, previous_observation=DIGEST, last_success=DIGEST)])
        self.assertIn('changed_review_required ' + DIGEST[:16], prior)

    def test_offline_cli_preview_needs_no_token_and_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'queue.json'
            path.write_text(json.dumps([item(retrieval_status='ok')]), encoding='utf-8')
            env = {k: v for k, v in __import__('os').environ.items() if not k.startswith('GITHUB_')}
            run = subprocess.run([sys.executable, '-m', 'src.github_review_issue', '--offline', str(path)],
                                 cwd=ROOT, capture_output=True, text=True, env=env, timeout=60)
            self.assertEqual(run.returncode, 0, run.stderr)
            report = json.loads(run.stdout)
            self.assertEqual(report['mode'], 'offline_preview')
            self.assertFalse(report['synced'])
            self.assertTrue(report['requires_human_review'])
            self.assertEqual(report['legal_status'], 'unverified')
            self.assertIn('CPR2', report['section'])
            path.write_text(json.dumps([item(url='https://evil.example/x')]), encoding='utf-8')
            bad = subprocess.run([sys.executable, '-m', 'src.github_review_issue', '--offline', str(path)],
                                 cwd=ROOT, capture_output=True, text=True, env=env, timeout=60)
            self.assertEqual(bad.returncode, 1)
            self.assertNotIn('Traceback', bad.stderr)


class SourceReviewQueueHardeningTests(unittest.TestCase):
    def registry(self, **changes):
        row = {'id': 'CPR2', 'title': 'Part 2', 'url': GOOD_URL}
        row.update(changes)
        return [row]

    def test_registry_and_retrieval_metadata_require_actionable_errors(self):
        report = [{'id': 'CPR2', 'status': 'fetch_failed'}]
        cases = [
            ('invalid registry source id', [{'title': 'Part 2', 'url': GOOD_URL}]),
            ('duplicate registry source id', self.registry(id='CPR2') + self.registry()),
            ('invalid registry title: CPR2', self.registry(title='')),
            ('invalid registry title: CPR2', self.registry(title=7)),
            ('invalid registry URL: CPR2', self.registry(url='http://www.justice.gov.uk/x')),
            ('invalid registry URL: CPR2', self.registry(url=GOOD_URL + ' with space')),
            ('invalid registry URL: CPR2', self.registry(url=None)),
        ]
        for message, registry in cases:
            with self.subTest(message=message, registry=registry), self.assertRaisesRegex(ValueError, message):
                build_queue(report, registry, {})
        with self.assertRaisesRegex(ValueError, 'invalid retrieval metadata'):
            build_queue(report, self.registry(), {'CPR2': 500})

    def test_valid_queue_and_unknown_id(self):
        rows = build_queue([{'id': 'CPR2', 'status': 'changed_review_required',
                             'previous': DIGEST, 'current': 'b' * 64}],
                           self.registry(), {'CPR2': 'ok'})
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['source_id'], 'CPR2')
        self.assertEqual(rows[0]['retrieval_status'], 'ok')
        self.assertEqual(rows[0]['legal_status'], 'unverified')
        self.assertTrue(rows[0]['requires_human_review'])
        with self.assertRaisesRegex(ValueError, 'unknown source id'):
            build_queue([{'id': 'NOPE', 'status': 'fetch_failed'}], self.registry(), {})


class VersionAndCliMetadataTests(unittest.TestCase):
    def test_manifests_agree_and_invalid_manifests_are_rejected(self):
        self.assertEqual(version_module.version(), '0.1.0')
        for path in version_module.MANIFESTS:
            self.assertEqual(version_module.manifest_version(path), '0.1.0')
        with tempfile.TemporaryDirectory() as directory:
            bad = Path(directory) / 'plugin.json'
            for payload in (['not an object'], {'name': 'other', 'version': '0.1.0'},
                            {'name': 'ew-litigation-legal', 'version': 'next'},
                            {'name': 'ew-litigation-legal', 'version': '1.0'}):
                bad.write_text(json.dumps(payload), encoding='utf-8')
                with self.subTest(payload=payload), self.assertRaisesRegex(ValueError, 'invalid plugin'):
                    version_module.manifest_version(bad)

    def test_add_version_fails_soft_when_manifests_disagree(self):
        import argparse
        import contextlib
        import io
        from unittest import mock
        with tempfile.TemporaryDirectory() as directory:
            first = Path(directory) / 'one.json'
            second = Path(directory) / 'two.json'
            first.write_text(json.dumps({'name': 'ew-litigation-legal', 'version': '0.1.0'}), encoding='utf-8')
            second.write_text(json.dumps({'name': 'ew-litigation-legal', 'version': '0.2.0'}), encoding='utf-8')
            parser = argparse.ArgumentParser(prog='demo')
            with mock.patch.object(version_module, 'MANIFESTS', (first, second)):
                version_module.add_version(parser)
                output = io.StringIO()
                with contextlib.redirect_stdout(output), self.assertRaises(SystemExit) as caught:
                    parser.parse_args(['--version'])
                self.assertEqual(caught.exception.code, 0)
                self.assertIn('ew-litigation-legal unavailable', output.getvalue())

    def test_version_cli_and_entrypoint_flags(self):
        run = subprocess.run([sys.executable, '-m', 'src.version', '--json'], cwd=ROOT,
                             capture_output=True, text=True, timeout=60)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(json.loads(run.stdout),
                         {'name': 'ew-litigation-legal', 'version': '0.1.0', 'manifests': 2})
        plain = subprocess.run([sys.executable, '-m', 'src.version'], cwd=ROOT,
                               capture_output=True, text=True, timeout=60)
        self.assertEqual(plain.stdout.strip(), 'ew-litigation-legal 0.1.0')
        for module in ('src.task_check', 'src.deadlines', 'src.docket', 'src.legal_eval',
                       'src.order_review', 'src.service_matrix', 'src.workspace',
                       'src.github_review_issue', 'src.contract_eval'):
            with self.subTest(module=module):
                result = subprocess.run([sys.executable, '-m', module, '--version'], cwd=ROOT,
                                        capture_output=True, text=True, timeout=60)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn('ew-litigation-legal 0.1.0', result.stdout)


if __name__ == '__main__':
    unittest.main()
