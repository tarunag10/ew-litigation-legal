import unittest
from src.source_watch import compare, retained_baseline

class SourceWatchTests(unittest.TestCase):
    def test_change_failure_and_missing_baseline_are_distinct(self):
        old = {'changed':'a'*64, 'same':'b'*64, 'failed':'c'*64, 'not-checked':'d'*64}
        new = {'changed':'e'*64, 'same':'b'*64, 'failed':None, 'new':'f'*64}
        result = {row['id']:row for row in compare(old, new)}
        self.assertEqual([result[k]['status'] for k in ('changed','same','failed','not-checked','new')], ['changed_review_required','unchanged','fetch_failed','not_checked','baseline_missing'])
        self.assertEqual(result['failed']['previous'], 'c'*64)
        retained = retained_baseline(old, new)
        self.assertEqual(retained['changed'], 'a'*64)
        self.assertEqual(retained['failed'], 'c'*64)
        self.assertEqual(retained['new'], 'f'*64)
        with self.assertRaises(ValueError): compare({}, {'bad':'not a digest'})

class FetchTests(unittest.TestCase):
    def test_opt_in_failure_and_no_redirect_are_distinct(self):
        from src.source_watch import fetch_registered
        from unittest.mock import Mock
        with self.assertRaises(ValueError): fetch_registered(['CPR2'])
        with self.assertRaises(ValueError): fetch_registered(['CPR2', 'unknown'], allow_network=True)
        response = Mock()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=None)
        response.geturl.return_value = 'https://elsewhere.invalid/'
        response.status = 200
        opener = Mock()
        opener.open.return_value = response
        result = fetch_registered(['CPR2'], allow_network=True, opener=opener, pause=lambda _: None)
        self.assertIsNone(result['CPR2'])
        self.assertEqual(compare({'CPR2':'a'*64}, result)[0]['status'], 'fetch_failed')

    def test_failure_statuses_are_recorded_without_exception_text(self):
        from src.source_watch import fetch_registered
        from urllib.error import HTTPError, URLError
        from unittest.mock import Mock
        opener = Mock()
        opener.open.side_effect = HTTPError('https://example.test', 403, 'blocked', {}, None)
        result = fetch_registered(['CPR2'], allow_network=True, opener=opener, include_status=True)
        self.assertIsNone(result['fingerprints']['CPR2'])
        self.assertEqual(result['retrieval']['CPR2'], 'http_403')
        opener.open.side_effect = URLError('private error')
        result = fetch_registered(['CPR2'], allow_network=True, opener=opener, include_status=True)
        self.assertEqual(result['retrieval']['CPR2'], 'network_error')
        self.assertNotIn('private error', str(result))

    def test_bounded_body_and_hash(self):
        import hashlib
        from src.source_watch import fetch_registered
        from unittest.mock import Mock
        response = Mock()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=None)
        response.geturl.return_value = 'https://www.justice.gov.uk/courts/procedure-rules/civil/rules/part02'
        response.status = 200
        response.read.return_value = b'public text'
        opener = Mock()
        opener.open.return_value = response
        result = fetch_registered(['CPR2'], allow_network=True, opener=opener, pause=lambda _: None)
        self.assertEqual(result['CPR2'], hashlib.sha256(b'public text').hexdigest())
        response.read.return_value = b'x' * 1048577
        self.assertIsNone(fetch_registered(['CPR2'], allow_network=True, opener=opener, pause=lambda _: None)['CPR2'])

class ContentFingerprintTests(unittest.TestCase):
    def test_html_ignores_scripts_and_attributes_but_detects_text_and_link_changes(self):
        from src.source_watch import fingerprint_content
        a = b'<html><head><script>nonce=abc</script></head><body><main><h1>Rule</h1><a href="/form-a">Form</a></main></body></html>'
        b = b'<html class="random"><head><script>nonce=xyz</script></head><body><main><h1>Rule</h1><a class="x" href="/form-a">Form</a></main></body></html>'
        self.assertEqual(fingerprint_content(a), fingerprint_content(b))
        self.assertNotEqual(fingerprint_content(a), fingerprint_content(b.replace(b'Rule', b'New rule')))
        self.assertNotEqual(fingerprint_content(a), fingerprint_content(b.replace(b'/form-a', b'/form-b')))
    def test_non_html_hashes_exact_bytes_and_empty_html_fails(self):
        import hashlib
        from src.source_watch import fingerprint_content
        self.assertEqual(fingerprint_content(b'%PDF-synthetic'), hashlib.sha256(b'%PDF-synthetic').hexdigest())
        with self.assertRaises(ValueError): fingerprint_content(b'<html><head></head><body><script>x</script></body></html>')

if __name__ == '__main__': unittest.main()
