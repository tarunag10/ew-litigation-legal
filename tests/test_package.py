"""Offline source-package integrity; not an installed-host discovery test."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class PackageIntegrityTests(unittest.TestCase):
    def test_plugin_skill_and_canonical_copy_are_in_sync(self):
        manifest = json.loads((ROOT / '.codex-plugin/plugin.json').read_text())
        self.assertEqual(manifest['name'], 'ew-litigation-legal')
        self.assertEqual(manifest['skills'], './skills')
        self.assertEqual((ROOT / 'SKILL.md').read_text(), (ROOT / 'skills/ew-litigation/SKILL.md').read_text())

    def test_profile_references_exist_and_are_relative(self):
        data = json.loads((ROOT / 'knowledge/workflows/profiles.json').read_text())
        for profile in data['profiles'].values():
            for reference in profile['references']:
                path = Path(reference)
                with self.subTest(reference=reference):
                    self.assertFalse(path.is_absolute())
                    self.assertNotIn('..', path.parts)
                    self.assertTrue((ROOT / path).is_file())

if __name__ == '__main__': unittest.main()
