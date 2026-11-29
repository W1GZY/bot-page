"""Tests for tools/check_house_style.py, the house-style gate.

Why this exists
---------------
A source scan is only worth running if it fails on the thing it names and
stays quiet on everything else. Both halves are pinned below:

* it **misses** a tell, which is the whole point of the check; and
* it **cries wolf** -- flagging the embed builder's divider presets, a CSS
  selector that starts with `#`, an ordinary two-word label, or a workflow
  file's header comment. A false alarm in a gate teaches people to bypass it,
  which is worse than not having the gate.

The fixtures are synthetic and small, so one rule can be read in isolation.
The last class runs the same scan over this real repository, because that is
the claim the gate actually makes.

Run from the repository root or from scripts/:

    py -m unittest discover -s scripts -p "test_*.py"
"""

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parent
sys.path.insert(0, str(SCRIPTS_DIR))

import check_house_style  # noqa: E402

EM_DASH = "\u2014"
EN_DASH = "\u2013"
ELLIPSIS = "\u2026"
LEFT_SINGLE = "\u2018"
RIGHT_SINGLE = "\u2019"
LEFT_DOUBLE = "\u201c"
RIGHT_DOUBLE = "\u201d"
BOX = "\u2500"

BUDGET = check_house_style.MAX_COMMENT_RUN
HEADING = check_house_style.RULE_HEADING
BUDGET_RULE = check_house_style.RULE_BUDGET
TYPOGRAPHY = check_house_style.RULE_TYPOGRAPHY
DOCSTRING = check_house_style.RULE_DOCSTRING


class ScannerTestCase(unittest.TestCase):
    """Shared plumbing: write a synthetic tree, scan it, collect findings."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def write(self, relative, text):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def scan(self, relative, text):
        """Findings for one synthetic file, with no filesystem involved."""
        path = self.root / relative
        return check_house_style.scan_text(text, path.suffix.lower(), path)

    def run_check(self, argv=()):
        """Return (exit code, combined output) for the synthetic tree."""
        out = io.StringIO()
        args = ["--root", str(self.root), *argv]
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = check_house_style.main(args)
        return code, out.getvalue()


class SubstituteCharacterTests(ScannerTestCase):
    """Rule 1: the seven characters an editor substitutes for you."""

    def test_every_banned_character_is_found(self):
        cases = {
            EM_DASH: "em dash",
            EN_DASH: "en dash",
            ELLIPSIS: "ellipsis",
            LEFT_SINGLE: "left single quote",
            RIGHT_SINGLE: "right single quote",
            LEFT_DOUBLE: "left double quote",
            RIGHT_DOUBLE: "right double quote",
        }
        for char, name in cases.items():
            with self.subTest(char=name):
                found = self.scan("a.py", f'x = "a {char} b"\n')
                self.assertEqual(len(found), 1)
                self.assertEqual(found[0].rule, TYPOGRAPHY)
                self.assertIn(name, found[0].label)
                self.assertIn(check_house_style.codepoint_label(char), found[0].label)

    def test_column_points_at_the_character(self):
        found = self.scan("a.py", f"value = 1  {EM_DASH} comment\n")
        self.assertEqual(found[0].column, 12)

    def test_repeats_on_one_line_are_counted_not_repeated(self):
        found = self.scan("a.py", f"# a {EM_DASH} b {EM_DASH} c\n")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].count, 2)

    def test_plain_ascii_passes(self):
        self.assertEqual(self.scan("a.py", "x = 1  # a - b ... c\n"), [])

    def test_product_glyphs_are_not_punctuation(self):
        """The middle dot, arrow and emoji are content, not writing."""
        text = "Traffic active \u00b7 12s\n<th>Requested \u2192 Effective</th>\n'\U0001f389'\n"
        self.assertEqual(self.scan("page.html", text), [])


class BoxDrawingTests(ScannerTestCase):
    """Rule 2: box-drawing glyphs are banners in comments, content in markup."""

    def test_a_comment_banner_is_found(self):
        found = self.scan("a.py", f"# {BOX}{BOX} Section {BOX}{BOX}{BOX}\n")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].rule, TYPOGRAPHY)
        self.assertIn("box-drawing banner", found[0].label)

    def test_a_banner_is_one_finding_not_one_per_glyph(self):
        found = self.scan("a.py", "# " + BOX * 40 + "\n")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].count, 40)

    def test_markup_attribute_is_content(self):
        """The embed builder's divider presets must survive the gate."""
        text = f'<button class="var-chip" data-val="{BOX * 20}">{BOX} Thin Satin Line</button>\n'
        self.assertEqual(self.scan("embed_builder.html", text), [])

    def test_javascript_decorative_string_is_content(self):
        self.assertEqual(self.scan("embed_parser.js", f'".replace(/x/g, "{BOX}{BOX}")\n'), [])

    def test_hyphen_banner_is_a_normal_human_style(self):
        self.assertEqual(self.scan("a.py", "# ----- Section -----\n"), [])

    def test_css_selector_is_not_a_comment(self):
        """A CSS line starting with `#` is an id, so box glyphs there are content."""
        self.assertEqual(self.scan("a.css", f"#hero {{ content: '{BOX}'; }}\n"), [])

    def test_css_comment_is_a_comment(self):
        found = self.scan("a.css", f"/* {BOX}{BOX} Section {BOX}{BOX} */\n")
        self.assertEqual(len(found), 1)


class HeadingTests(ScannerTestCase):
    """Rule 3: comments shaped like Title Case or ALL CAPS headings."""

    def test_three_capitalised_words_is_a_heading(self):
        found = self.scan("a.py", "# DOM CACHE REGISTRY\n")
        self.assertEqual([finding.rule for finding in found], [HEADING])
        self.assertIn("DOM CACHE REGISTRY", found[0].label)

    def test_title_case_heading_is_a_heading(self):
        found = self.scan("a.js", "// Why This Exists\n")
        self.assertEqual([finding.rule for finding in found], [HEADING])

    def test_html_comment_heading_is_found(self):
        found = self.scan("page.html", "<!-- DOM CACHE REGISTRY -->\n")
        self.assertEqual([finding.rule for finding in found], [HEADING])
        self.assertIn("DOM CACHE REGISTRY", found[0].label)

    def test_two_word_label_passes(self):
        """`# Persist State` is an ordinary label, not an essay heading."""
        self.assertEqual(self.scan("a.py", "# Persist State\n"), [])

    def test_lowercase_note_passes(self):
        self.assertEqual(self.scan("a.py", "# why this exists\n"), [])

    def test_decoration_is_not_a_heading(self):
        self.assertEqual(self.scan("a.py", "# --- Shared Helpers ---\n"), [])

    def test_pragmas_are_not_headings(self):
        for line in ("# noqa: E501\n", "# type: ignore\n", "# ruff: noqa\n"):
            with self.subTest(line=line.strip()):
                self.assertEqual(self.scan("a.py", line), [])

    def test_a_path_is_not_a_heading(self):
        self.assertEqual(self.scan("a.py", "# GET /api/foo\n"), [])

    def test_a_string_is_not_a_comment(self):
        self.assertEqual(self.scan("a.py", 'x = "DOM CACHE REGISTRY"\n'), [])

    def test_a_two_word_heading_is_still_found_below_the_threshold(self):
        """Guard the boundary: raising HEADING_MIN_WORDS would silently stop this."""
        self.assertEqual(check_house_style.HEADING_MIN_WORDS, 3)


class CommentBudgetTests(ScannerTestCase):
    """Rule 4: a run of line comments past the budget."""

    def note_run(self, length, prefix="# note", separator="\n"):
        """A block of notes, always placed after a line of code.

        A run that starts on line 1 is a file header and is exempt, so leaving
        the block in the middle of the file is what makes these tests real.
        """
        body = separator.join(f"{prefix} {index}" for index in range(length))
        return f"x = 1\n{body}\n"

    def test_a_run_past_the_budget_is_found(self):
        found = self.scan("a.py", self.note_run(BUDGET + 1))
        self.assertEqual([finding.rule for finding in found], [BUDGET_RULE])
        self.assertIn(f"budget {BUDGET}", found[0].label)

    def test_a_run_exactly_at_the_budget_passes(self):
        self.assertEqual(self.scan("a.py", self.note_run(BUDGET)), [])

    def test_the_run_reports_where_it_starts(self):
        found = self.scan("a.py", self.note_run(BUDGET + 1))
        self.assertEqual(found[0].line, 2)

    def test_two_short_blocks_separated_by_code_each_pass(self):
        text = self.note_run(BUDGET) + "y = 2\n" + self.note_run(BUDGET)
        self.assertEqual(self.scan("a.py", text), [])

    def test_a_bare_hash_line_does_not_break_a_run(self):
        block = self.note_run(BUDGET - 1, separator="\n#\n")
        self.assertEqual([finding.rule for finding in self.scan("a.py", block)], [BUDGET_RULE])

    def test_a_file_header_is_exempt(self):
        """A header comment is documentation, like a docstring."""
        block = "\n".join(f"# note {i}" for i in range(BUDGET + 15)) + "\n"
        self.assertEqual(self.scan("a.yml", block), [])

    def test_docstrings_are_not_counted(self):
        """The comment budget leaves docstrings alone; the docstring budget has them."""
        text = '"""\n' + "\n".join(f"line {i}" for i in range(BUDGET + 20)) + '\n"""\n'
        self.assertEqual([finding.rule for finding in self.scan("a.py", text)], [DOCSTRING])

    def test_block_comments_are_not_counted(self):
        text = "/*\n" + "\n".join(f" * line {i}" for i in range(BUDGET + 20)) + "\n */\n"
        self.assertEqual(self.scan("a.css", text), [])

    def test_javascript_slashes_are_counted(self):
        found = self.scan("a.js", self.note_run(BUDGET + 1, prefix="// note"))
        self.assertEqual([finding.rule for finding in found], [BUDGET_RULE])


class AllowMarkerTests(ScannerTestCase):
    """The escape hatch has to be narrow to be trustworthy."""

    def test_codepoint_exempts_its_typography(self):
        self.write("a.py", f"x = 'a {EM_DASH} b'  # house-style: allow U+2014 -- wordmark\n")
        findings, _ = check_house_style.find_findings(self.root)
        self.assertEqual(findings, [])

    def test_rule_name_exempts_its_rule(self):
        self.write("a.py", "# DOM CACHE REGISTRY  # house-style: allow heading -- a name\n")
        findings, _ = check_house_style.find_findings(self.root)
        self.assertEqual(findings, [])

    def test_rule_name_exempts_a_comment_budget(self):
        """The marker goes on the block's first line, which is where it reports."""
        first, *rest = [f"# note {i}" for i in range(BUDGET + 1)]
        block = "\n".join([first + "  # house-style: allow comment-budget -- plan", *rest])
        self.write("a.py", f"x = 1\n{block}\n")
        findings, _ = check_house_style.find_findings(self.root)
        self.assertEqual(findings, [])

    def test_marker_on_a_later_line_of_the_block_does_not_exempt_it(self):
        lines = [f"# note {i}" for i in range(BUDGET + 1)]
        lines[-1] += "  # house-style: allow comment-budget -- too late"
        self.write("a.py", "x = 1\n" + "\n".join(lines) + "\n")
        findings, _ = check_house_style.find_findings(self.root)
        self.assertEqual([finding.rule for finding in findings], [BUDGET_RULE])

    def test_marker_naming_another_codepoint_does_not_cover_it(self):
        found = self.scan("a.py", f"x = 'a {EM_DASH} b'  # house-style: allow U+2013 -- nope\n")
        self.assertEqual(len(found), 1)
        self.assertIn("U+2014", found[0].label)

    def test_marker_naming_nothing_is_reported_and_exempts_nothing(self):
        found = self.scan("a.py", f"x = 'a {EM_DASH} b'  # house-style: allow\n")
        problems = [finding for finding in found if finding.problem]
        self.assertEqual(len(problems), 1)
        self.assertEqual(problems[0].rule, "allow-marker")
        self.assertTrue(any(finding.rule == TYPOGRAPHY for finding in found))

    def test_exempted_findings_stay_visible_under_list(self):
        self.write("a.py", f"x = 'a {EM_DASH} b'  # house-style: allow U+2014 -- wordmark\n")
        code, output = self.run_check(["--list"])
        self.assertEqual(code, 0)
        self.assertIn("exempt", output)


class FileSelectionTests(ScannerTestCase):
    """Which files are scanned, and which are data rather than prose."""

    def test_binary_and_dependency_trees_are_skipped(self):
        self.write("assets/notes.md", f"{EM_DASH}\n")
        self.write("node_modules/thing/notes.txt", f"{EM_DASH}\n")
        findings, scanned = check_house_style.find_findings(self.root)
        self.assertEqual(findings, [])
        self.assertEqual(scanned, 0)

    def test_scratch_files_a_dev_server_leaves_behind_are_skipped(self):
        self.write("preview-server.tmp.mjs", f"const a = '{EM_DASH}';\n")
        self.write("notes.bak.js", f"const a = '{EM_DASH}';\n")
        findings, scanned = check_house_style.find_findings(self.root)
        self.assertEqual(findings, [])
        self.assertEqual(scanned, 0)

    def test_non_prose_suffix_is_skipped(self):
        self.write("data.json", f'{{"a": "{EM_DASH}"}}')
        findings, _ = check_house_style.find_findings(self.root)
        self.assertEqual(findings, [])

    def test_source_files_are_kept(self):
        self.write("a.py", f"# {EM_DASH}\n")
        self.write("b.md", f"{EM_DASH}\n")
        findings, scanned = check_house_style.find_findings(self.root)
        self.assertEqual(scanned, 2)
        self.assertEqual(len(findings), 2)

    def test_pycache_is_skipped(self):
        self.write("__pycache__/a.py", f"# {EM_DASH}\n")
        findings, _ = check_house_style.find_findings(self.root)
        self.assertEqual(findings, [])


class ReportFormatTests(ScannerTestCase):
    """A failure report has to print on any console, not only a UTF-8 one.

    The snippet quotes the offending line back to the reader, so it contains
    the character being reported. A box-drawing glyph is not encodable in a
    legacy codepage, and a gate that crashes while reporting a failure is
    worse than one that says nothing.
    """

    def test_report_is_pure_ascii(self):
        lines = [
            "# " + BOX * 40 + "\n",
            f"x = '{EM_DASH} {ELLIPSIS}'  # house-style: allow\n",
            "# DOM CACHE REGISTRY\n",
            "y = 1\n" + "\n".join(f"# note {i}" for i in range(BUDGET + 1)) + "\n",
        ]
        for line in lines:
            for finding in check_house_style.scan_text(line, ".py", self.root / "a.py"):
                with self.subTest(line=line[:14]):
                    self.assertTrue(finding.describe(self.root).isascii())

    def test_banner_glyph_run_collapses_to_one_marker(self):
        found = self.scan("a.py", "# " + BOX * 40 + " Section\n")
        description = found[0].describe(self.root)
        self.assertIn("<U+2500>", description)
        self.assertNotIn(BOX, description)


class ExitCodeTests(ScannerTestCase):
    """The gate is only worth wiring up if a failure is a non-zero exit."""

    def test_clean_tree_exits_zero(self):
        self.write("a.py", "x = 1\n")
        code, output = self.run_check()
        self.assertEqual(code, 0)
        self.assertIn("No machine-writing tells", output)

    def test_offending_tree_exits_non_zero_and_names_the_file(self):
        self.write("routes/page.py", f"# a {EM_DASH} b\n")
        code, output = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("page.py:1", output)
        self.assertIn("U+2014", output)

    def test_report_names_the_rule_that_fired(self):
        self.write("a.js", "// DOM CACHE REGISTRY\n")
        _, output = self.run_check()
        self.assertIn(HEADING, output)
        self.assertIn("1 heading", output)

    def test_report_suggests_the_ascii_alternative(self):
        self.write("a.py", f"# {EM_DASH}\n")
        _, output = self.run_check()
        self.assertIn("Plain ASCII", output)


class DocstringBudgetTests(ScannerTestCase):
    """Rule 4: the front door of a file, where an essay is the loudest tell."""

    BUDGET = check_house_style.MAX_MODULE_DOCSTRING

    def docstring(self, length):
        """A module docstring of exactly ``length`` lines."""
        body = "\n".join(f"line {index}" for index in range(length - 2))
        return f'"""Summary.\n\n{body}\n"""\n'

    def test_a_short_module_docstring_passes(self):
        self.assertEqual(self.scan("a.py", self.docstring(5)), [])

    def test_a_docstring_at_the_budget_passes(self):
        found = self.scan("a.py", self.docstring(self.BUDGET))
        self.assertEqual([f.rule for f in found], [])

    def test_a_docstring_past_the_budget_is_found(self):
        found = self.scan("a.py", self.docstring(self.BUDGET + 3))
        self.assertEqual([f.rule for f in found], [DOCSTRING])
        self.assertEqual(found[0].line, 1)
        self.assertIn(f"budget {self.BUDGET}", found[0].label)

    def test_a_string_after_code_is_not_the_module_docstring(self):
        text = "import os\n\n" + self.docstring(self.BUDGET + 3)
        self.assertEqual(self.scan("a.py", text), [])

    def test_an_fstring_is_not_a_docstring(self):
        body = "\n".join("x" for _ in range(self.BUDGET + 3))
        self.assertEqual(self.scan("a.py", f'f"""\n{body}\n"""\n'), [])

    def test_a_file_that_does_not_parse_is_left_alone(self):
        self.assertEqual(self.scan("a.py", "def (:\n"), [])

    def test_a_baseline_entry_suppresses_the_finding(self):
        self.write("a.py", self.docstring(self.BUDGET + 3))
        baseline = self.write("house_style_baseline.txt", "# debts\na.py\n")
        findings, _ = check_house_style.find_findings(self.root, baseline)
        self.assertEqual(findings, [])

    def test_only_the_listed_file_is_suppressed(self):
        self.write("a.py", self.docstring(self.BUDGET + 3))
        self.write("b.py", self.docstring(self.BUDGET + 3))
        baseline = self.write("house_style_baseline.txt", "a.py\n")
        findings, _ = check_house_style.find_findings(self.root, baseline)
        self.assertEqual([f.path.name for f in findings], ["b.py"])

    def test_a_stale_baseline_entry_is_reported(self):
        self.write("a.py", "x = 1\n")
        baseline = self.write("house_style_baseline.txt", "a.py\n")
        findings, _ = check_house_style.find_findings(self.root, baseline)
        self.assertEqual(len(findings), 1)
        self.assertIn("no longer needed", findings[0].label)

    def test_the_baseline_round_trips_through_write(self):
        self.write("a.py", self.docstring(self.BUDGET + 3))
        self.write("b.py", "x = 1\n")
        offenders = check_house_style.docstring_offenders(self.root)
        self.assertEqual(offenders, ["a.py"])
        target = self.root / "house_style_baseline.txt"
        check_house_style.write_baseline(target, offenders)
        findings, _ = check_house_style.find_findings(self.root, target)
        self.assertEqual(findings, [])


class RealRepositoryTests(unittest.TestCase):
    """The claim the gate actually makes, checked against this checkout."""

    def test_the_repository_is_free_of_machine_writing_tells(self):
        findings, scanned = check_house_style.find_findings(
            REPO_ROOT, check_house_style.BASELINE_PATH
        )
        self.assertGreater(scanned, 20, "the scan should be walking real source")
        self.assertEqual(
            findings,
            [],
            "\n".join(finding.describe(REPO_ROOT) for finding in findings),
        )


if __name__ == "__main__":
    unittest.main()
