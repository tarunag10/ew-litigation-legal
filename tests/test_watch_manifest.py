import json
import unittest
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]

class WatchManifestTests(unittest.TestCase):
    def test_manifest_covers_nonhistorical_registered_sources_only(self):
        registry = json.loads((ROOT/'sources.json').read_text())
        ids = json.loads((ROOT/'knowledge/source-watch.json').read_text())['source_ids']
        self.assertEqual(len(ids), len(set(ids)))
        self.assertLessEqual(len(ids), 32)
        self.assertEqual(set(ids), {s['id'] for s in registry if s['status'] != 'historical'})
        for source in registry:
            if source['id'] in ids:
                with self.subTest(source=source['id']):
                    parsed = urlsplit(source['url'])
                    self.assertEqual(parsed.scheme, 'https')
                    self.assertIn(parsed.hostname, {'www.justice.gov.uk','www.legislation.gov.uk','www.gov.uk','assets.publishing.service.gov.uk'})
                    self.assertFalse(parsed.query or parsed.fragment or parsed.username or parsed.password)

if __name__ == '__main__': unittest.main()
