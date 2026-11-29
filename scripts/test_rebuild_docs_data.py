"""Regression tests for the documentation guide rebuild."""

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SITE_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = SITE_ROOT / "scripts"


class GuideRebuildTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=SITE_ROOT)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        scripts = self.root / "scripts"
        scripts.mkdir()
        for name in ("rebuild_docs_data.js", "docs_source.js"):
            shutil.copyfile(SCRIPTS / name, scripts / name)
        shutil.copyfile(SITE_ROOT / "docs-data.js", self.root / "docs-data.js")

    def rebuild(self):
        return subprocess.run(
            ["node", str(self.root / "scripts" / "rebuild_docs_data.js")],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )

    def test_rebuild_preserves_published_guides_and_is_idempotent(self):
        target = self.root / "docs-data.js"
        before = target.read_bytes()
        for _ in range(2):
            result = self.rebuild()
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(target.read_bytes(), before)

    def test_source_edit_is_published(self):
        source = self.root / "scripts" / "docs_source.js"
        text = source.read_text(encoding="utf-8")
        self.assertIn('"title": "Install and set up"', text)
        source.write_text(text.replace('"title": "Install and set up"',
                                       '"title": "Example revised guide"', 1), encoding="utf-8")
        result = self.rebuild()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('"title": "Example revised guide"',
                      (self.root / "docs-data.js").read_text(encoding="utf-8"))

    def test_duplicate_ids_are_rejected_without_overwriting_output(self):
        source = self.root / "scripts" / "docs_source.js"
        source.write_text("module.exports = [{id: 'same'}, {id: 'same'}];\n", encoding="utf-8")
        target = self.root / "docs-data.js"
        before = target.read_bytes()
        result = self.rebuild()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("duplicate ids", result.stderr)
        self.assertEqual(target.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
