"""Tests for scripts/check_inline_styles.py, the site-wide style gate.

The gate exists because every declaration on every page now lives in a
stylesheet, and an inline style outranks a class without any warning: the page
still works, the element just stops following the file. The gate has to see
that on any page, not only the landing one, and it has to name the place the
style belongs: index.css on the landing page, docs.css on the guide pages, the
page's own <style> block on the two policies, global.css everywhere else.

A gate is only worth running if it catches that and stays quiet on markup that
only looks like it, so both halves are pinned here: the detection shapes (a
style on a real tag, single or double quoted, empty, behind a handler that
carries its own `>`), the quiet shapes (a commented-out element, a style inside
a script string, an attribute that merely ends in `-style`, a dot-prefixed
scratch page), the pages it must not skip, and the hint it prints.

Run from bot-page or from scripts/:

    py -m unittest discover -s scripts -p "test_check_inline_styles.py" -v
"""

import contextlib
import io
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
SITE_ROOT = SCRIPTS_DIR.parent

sys.path.insert(0, str(SCRIPTS_DIR))

import check_inline_styles as gate  # noqa: E402

PAGE_FIXTURE = """<!DOCTYPE html>
<html lang="en">
<head>
__HEAD__</head>
<body>
__BODY__</body>
</html>
"""


def page(body: str, head: str = "") -> str:
    return PAGE_FIXTURE.replace("__HEAD__", head).replace("__BODY__", body)


class SiteTestCase(unittest.TestCase):
    def site(self, **pages: str) -> Path:
        """A temporary site holding one file per keyword, named after it."""
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        for name, body in pages.items():
            filename = name.replace("__dot__", ".").replace("__", "-") + ".html"
            (root / filename).write_text(body, encoding="utf-8")
        return root

    def findings(self, body: str, **others: str) -> list[str]:
        return gate.check(self.site(**{"index": page(body)}, **others))


class DetectionTest(SiteTestCase):
    def test_a_page_without_styles_passes(self):
        self.assertEqual(self.findings('<div class="mock-shell">text</div>'), [])

    def test_a_double_quoted_style_is_reported(self):
        findings = self.findings('<div class="a" style="display: none;">x</div>')
        self.assertEqual(len(findings), 1)
        self.assertIn("<div>", findings[0])
        self.assertIn("display: none", findings[0])

    def test_a_single_quoted_style_is_reported(self):
        findings = self.findings("<span style='color: red'>x</span>")
        self.assertEqual(len(findings), 1)
        self.assertIn("<span>", findings[0])
        self.assertIn("color: red", findings[0])

    def test_an_empty_style_is_still_reported(self):
        findings = self.findings('<p style="">x</p>')
        self.assertEqual(len(findings), 1)
        self.assertIn("empty", findings[0])

    def test_the_line_number_points_at_the_element(self):
        body = '<div class="a">ok</div>\n<span style="color: red">x</span>\n'
        findings = self.findings(body)
        self.assertEqual(len(findings), 1)
        line = int(findings[0].split(" line ")[1].split(" ")[0])
        self.assertTrue(page(body).splitlines()[line - 1].strip().startswith("<span"))

    def test_a_handler_with_its_own_angle_bracket_does_not_hide_the_style(self):
        body = (
            '<button onclick="switchTab(\'docs\'); setTimeout(()=>go(), 50);" '
            'class="btn" style="padding: 10px;">Read</button>'
        )
        findings = self.findings(body)
        self.assertEqual(len(findings), 1)
        self.assertIn("<button>", findings[0])
        self.assertIn("padding: 10px", findings[0])

    def test_a_style_on_another_page_names_that_page(self):
        findings = self.findings(
            '<div class="a">ok</div>', tos=page('<h1 style="color: red">x</h1>')
        )
        self.assertEqual(len(findings), 1)
        self.assertTrue(findings[0].startswith("tos.html line "), findings[0])

    def test_every_page_is_scanned(self):
        findings = gate.check(
            self.site(
                index=page('<div class="a">ok</div>'),
                docs=page('<p style="margin: 0">x</p>'),
                status=page('<p style="margin: 0">x</p>'),
            )
        )
        self.assertEqual(len(findings), 2)
        self.assertEqual({finding.split(" ")[0] for finding in findings}, {"docs.html", "status.html"})


class HintTest(SiteTestCase):
    """The finding has to send the reader to the file the style belongs in."""

    def hint(self, body: str, head: str) -> str:
        findings = gate.check(self.site(**{"index": page(body, head)}))
        self.assertEqual(len(findings), 1)
        return findings[0].split(": move it to ", 1)[1]

    def test_the_landing_page_points_at_index_css(self):
        head = '<link rel="stylesheet" href="global.css?v=1"><link rel="stylesheet" href="index.css?v=2">\n'
        self.assertEqual(self.hint('<div style="color: red">x</div>', head), "a class in index.css")

    def test_a_guide_page_points_at_docs_css(self):
        head = '<link rel="stylesheet" href="global.css"><link rel="stylesheet" href="docs.css">\n'
        self.assertEqual(self.hint('<div style="color: red">x</div>', head), "a class in docs.css")

    def test_a_page_without_its_own_sheet_points_at_global_css(self):
        head = '<link rel="stylesheet" href="global.css">\n'
        self.assertEqual(self.hint('<div style="color: red">x</div>', head), "a class in global.css")

    def test_a_page_with_a_style_block_points_at_that_block(self):
        head = '<link rel="stylesheet" href="global.css">\n<style>.a { color: red; }</style>\n'
        self.assertEqual(
            self.hint('<div style="color: red">x</div>', head),
            "a rule in the page's own <style> block",
        )

    def test_a_remote_sheet_is_never_the_answer(self):
        head = (
            '<link rel="stylesheet" href="https://unpkg.com/icons/style.css">\n'
            '<link rel="stylesheet" href="global.css">\n'
        )
        self.assertEqual(self.hint('<div style="color: red">x</div>', head), "a class in global.css")


class QuietTest(SiteTestCase):
    def test_a_style_inside_a_comment_is_ignored(self):
        self.assertEqual(self.findings('<!-- <div style="display: none;">x</div> -->'), [])

    def test_a_style_inside_a_script_string_is_ignored(self):
        body = '<script>\n  const markup = \'<div style="display: none;"></div>\';\n</script>\n'
        self.assertEqual(self.findings(body), [])

    def test_an_attribute_that_ends_in_style_is_not_a_style(self):
        self.assertEqual(self.findings('<div data-style="compact" x-style="y">x</div>'), [])

    def test_an_svg_presentation_attribute_is_not_a_style(self):
        self.assertEqual(self.findings('<svg><path fill="none" stroke="currentColor"/></svg>'), [])

    def test_a_dot_prefixed_scratch_page_is_not_a_page(self):
        findings = gate.check(
            self.site(
                index=page('<div class="a">ok</div>'),
                __dot__banner__preview=page('<img style="max-width: 100%">'),
            )
        )
        self.assertEqual(findings, [])


class FailureTest(SiteTestCase):
    def test_a_site_with_no_pages_is_reported(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        findings = gate.check(root)
        self.assertEqual(len(findings), 1)
        self.assertIn("no .html pages found", findings[0])

    def test_an_unreadable_page_is_reported(self):
        root = self.site(index=page('<div class="a">ok</div>'))
        (root / "broken.html").write_bytes(b"<html>\xff</html>")
        findings = gate.check(root)
        self.assertEqual(len(findings), 1)
        self.assertIn("broken.html could not be read", findings[0])

    def test_main_exits_non_zero_and_names_the_line(self):
        root = self.site(index=page('<div style="color: red">x</div>'))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = gate.main(["--site", str(root)])
        self.assertEqual(code, 1)
        self.assertIn("inline-style:", out.getvalue())
        self.assertIn("color: red", out.getvalue())
        self.assertIn("1 problem(s) found", out.getvalue())


class RealSiteTest(unittest.TestCase):
    """The site this gate guards, scanned end to end."""

    def test_every_real_page_is_clean(self):
        self.assertEqual(gate.check(SITE_ROOT), [])

    def test_the_pages_this_gate_migrated_are_in_scope(self):
        names = {path.name for path in gate.pages(SITE_ROOT)}
        self.assertLessEqual(
            {
                "index.html",
                "docs.html",
                "commands.html",
                "features.html",
                "setup.html",
                "status.html",
                "tos.html",
                "cookies.html",
                "404.html",
                "invite.html",
            },
            names,
        )

    def test_the_real_site_reports_ok(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = gate.main(["--site", str(SITE_ROOT)])
        self.assertEqual(code, 0)
        self.assertIn("inline-style: OK", out.getvalue())


if __name__ == "__main__":
    unittest.main()
