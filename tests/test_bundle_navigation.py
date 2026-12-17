import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from src.bundle_navigation import check

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(importlib.util.find_spec("fitz"), "optional PDF backend")
class BundleNavigationTests(unittest.TestCase):
    def fixture(self, mode="index", flaw=None):
        import fitz

        path = self.root / "fictional.pdf"
        offset = 0 if mode == "index" else 2
        with fitz.open() as doc:
            for _ in range(5):
                doc.new_page(width=595, height=842)
            spec = {"index_pages": 2, "links": [], "bookmarks": {"Fictional statement": 5-offset}}
            for i, physical in enumerate(([3, 4], [5])):
                page = doc[i]
                page.insert_text((42, 42), "Fictional index")
                numbers = [p-offset for p in physical]
                page.insert_text((490, 96), "-".join(map(str, numbers)))
                words = [w for w in page.get_text("words", delimiters="-") if w[4].isdigit()]
                spec["links"].append({"index_sheet": i+1, "printed_pages": numbers})
                for target, word in zip(physical, words):
                    if flaw == "missing-link" and target == 4:
                        continue
                    hot = fitz.Rect(word[:4])
                    if flaw == "range-hotspot" and target == 3:
                        hot |= fitz.Rect(words[1][:4])
                    page.insert_link({"kind": fitz.LINK_GOTO, "from": hot,
                                      "page": target-2 if flaw == "wrong-link" and target == 4 else target-1})
            for i, page in enumerate(doc):
                if i >= 2:
                    page.insert_text((48, 85), "Fictional exhibit")
                if i >= offset and not (flaw == "missing-footer" and i == 3):
                    page.insert_text((294, 812), str(i-offset+1))
            if flaw == "numbered-index":
                doc[0].insert_text((294, 812), "1")
            if flaw == "rotation":
                doc[3].set_rotation(180)
            doc.set_toc([[1, "Fictional statement", 4 if flaw == "wrong-bookmark" else 5]])
            doc.save(path)
        return path, spec

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_index_numbering_is_default(self):
        path, spec = self.fixture()
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        self.assertEqual(check(path, spec), (digest, []))
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), digest)

    def test_main_content_numbering(self):
        path, spec = self.fixture("main-content")
        self.assertEqual(check(path, spec, "main-content")[1], [])

    def test_wrong_mode_is_not_accepted(self):
        path, spec = self.fixture("index")
        with self.assertRaisesRegex(ValueError, "substantive pages"):
            check(path, spec, "main-content")

    def assert_flaw(self, mode, flaw, message):
        path, spec = self.fixture(mode, flaw)
        self.assertIn(message, "\n".join(check(path, spec, mode)[1]))

    def test_wrong_links_in_both_modes(self):
        for mode, label in (("index", 4), ("main-content", 2)):
            with self.subTest(mode=mode):
                self.assert_flaw(mode, "wrong-link", f"link marked {label} points to PDF sheet 3; expected sheet 4")

    def test_missing_manifest_reference_detected(self):
        self.assert_flaw("index", "missing-link", "do not match the manifest")

    def test_shared_range_hotspot_is_not_two_links(self):
        self.assert_flaw("index", "range-hotspot", "does not cover exactly one")

    def test_numbered_index_in_main_content_mode(self):
        self.assert_flaw("main-content", "numbered-index", "centred footer expected []")

    def test_missing_footer_in_index_mode(self):
        self.assert_flaw("index", "missing-footer", "centred footer expected ['4']")

    def test_rotation_flag(self):
        self.assert_flaw("index", "rotation", "rotated or non-portrait")

    def test_bookmark_target(self):
        self.assert_flaw("main-content", "wrong-bookmark", "expected one target at PDF sheet 5")

    def test_no_manifest_coverage_rejected(self):
        path, spec = self.fixture()
        spec["links"].pop()
        with self.assertRaisesRegex(ValueError, "cover every index sheet"):
            check(path, spec)

    def test_cli_selects_mode_and_reports_hash(self):
        path, spec = self.fixture("main-content")
        mf = self.root / "manifest.json"
        mf.write_text(json.dumps(spec), encoding="utf-8")
        args = [sys.executable, "-m", "src.bundle_navigation", str(path), str(mf)]
        default = subprocess.run(args, cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(default.returncode, 2, default.stdout + default.stderr)
        good = subprocess.run(args + ["--numbering-start", "main-content"], cwd=ROOT,
                              capture_output=True, text=True)
        self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
        self.assertIn("PDF SHA-256:", good.stdout)
        self.assertIn("numbering: main-content", good.stdout)
