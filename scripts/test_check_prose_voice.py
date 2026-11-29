"""Tests for scripts/check_prose_voice.py, the marketing-opener gate.

Why this exists
---------------
A gate that reads prose for a register is only worth wiring up if it fails on
the register and stays quiet on everything else. Both halves are pinned below:

* it **misses** an opener, which is the whole point of the check; and
* it **cries wolf** -- flagging a command name, a page's markup, an attribute,
  a CSS rule inside a style block, or a word that already opens a real
  instruction here (unlock, boost, deploy, protect). A false alarm in a gate
  teaches people to bypass it, which is worse than not having the gate.

The fixtures are synthetic and small, so one rule can be read in isolation. The
last class runs the same scan over this real repository, because that is the
claim the gate actually makes.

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

import check_prose_voice  # noqa: E402

OPENER = check_prose_voice.RULE_OPENER
PHRASE = check_prose_voice.RULE_PHRASE

# One wording for each pattern the phrase rule carries. A pattern that stops
# matching is a rule that quietly stopped working, so every entry is driven, and
# a scan below proves that no pattern is left without one.
PHRASES = (
    "Let's dive into the settings.",
    "Let's look at the settings.",
    "Here's the thing about timezones.",
    "Here's why the channel matters.",
    "Honestly? It depends on the server.",
    "At its core, this is a filter.",
    "In today's servers, a raid needs a calendar.",
    "I'm not saying the log is wrong.",
    "It is not just a filter, it is a policy.",
    "More than just a bot.",
    "Not only the roles but also the channels came across.",
    "Let that sink in.",
    "A game-changer for your server.",
    "This shows the importance of the queue.",
    "The roster is a testament to the staff.",
    "The server continues to thrive.",
    "Warnings play a vital role here.",
    "The future looks bright.",
    "This is crucial.",
    "A robust check runs on every action.",
    "Seamless setup from the first click.",
    "Delve into the logs.",
    "The panel can leverage the audit log.",
    "The moderation landscape moved on.",
    "The role actually applies.",
    "Experts believe a calendar helps.",
    "The panel serves as a control panel.",
    "The tool functions as a wrapper.",
    "The daemon operates as a service.",
    "Designed to help you post faster.",
    "Note that the channel must be public.",
    "Add a role in order to see the page.",
    "In short, the bot does it.",
    "Moreover, the log keeps the reason.",
    "Ultimately, the log answers the question.",
    "It could potentially hide a rule.",
    "When it comes to raids, the calendar is first.",
    "The account is tied to that server.",
    "The role is associated with a channel.",
    "The panel works in association with the log.",
    "It covers everything from warnings to bans.",
    "The bot logs every edit, highlighting the changes.",
    "The table below compares the two modes.",
    "Great question!",
    "As an AI, I cannot join a voice channel.",
    "While details are limited, the log exists.",
    "Whether you're a raider or a host, this fits.",
)

# Wording that looks like the register and is not: a product page, a card name,
# an instruction, and an ordinary idiom. Each was a candidate for the list and
# was left out after reading the site, so adding one back is the false alarm
# this pin exists to catch.
ORDINARY_WORDING = (
    "The Showcase page lists your server.",
    "The Empower card adds a pip.",
    "Unlock the server with a verified role.",
    "Keep the guild's decks in one place.",
    "Read the output again after a change.",
    # A Wizard101 realm is a server, and the Tapestry is a room in the game with
    # commands named after it, so neither word is a tell on this site.
    "Pick a realm, then meet at the Tapestry.",
    "Navigate to Embed Builder and pick a channel.",
    "The bot lets a member claim one wizard.",
    # "Linked" and "offers" have an ordinary sense here, so only the vague
    # pairings and the longer stand-ins are patterns.
    "The role is linked to a channel.",
    "The command offers a shortcut.",
    # A guide that says what it covers is answering a real question; only the
    # false-friendly forms of that sentence are flagged.
    "This page covers cookies and browser storage.",
    "This guide covers the ping side.",
    "This page answers one question.",
    # Three items in a row is ordinary English, and the tell is a triad with a
    # lesson attached, which no pattern can see.
    "Warnings, timeouts and kicks each carry a reason.",
)

# Words that open a real instruction somewhere on this site. Each one was a
# candidate for the opener set and was left out after checking the tree, so
# adding one back is the false alarm this pin exists to catch.
WORDS_DOING_ORDINARY_WORK = (
    "unlock", "boost", "stream", "explore", "deploy", "protect",
    "schedule", "track", "rank", "set", "run", "open",
)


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
        return check_prose_voice.scan_text(text, path.suffix.lower(), path)

    def run_check(self, argv=()):
        """Return (exit code, combined output) for the synthetic tree."""
        out = io.StringIO()
        args = ["--root", str(self.root), *argv]
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = check_prose_voice.main(args)
        return code, out.getvalue()

    def only_finding(self, relative, text):
        found = self.scan(relative, text)
        self.assertEqual(len(found), 1, found)
        return found[0]


class PageProseTests(ScannerTestCase):
    """Rule 1: the visible text of a page."""

    def test_a_flagged_opener_is_found(self):
        found = self.only_finding("page.html", '<p class="lead">Eliminate timezone math for your raids.</p>\n')
        self.assertEqual(found.rule, OPENER)
        self.assertEqual(found.line, 1)
        self.assertIn("Eliminate", found.label)
        self.assertIn("Eliminate timezone math for your raids.", found.snippet)

    def test_the_column_points_at_the_opener(self):
        found = self.only_finding("page.html", '<p class="lead">Eliminate timezone math.</p>\n')
        self.assertEqual(found.column, len('<p class="lead">') + 1)

    def test_every_opener_in_the_set_is_found(self):
        for word in sorted(check_prose_voice.MARKETING_OPENERS):
            with self.subTest(word=word):
                self.assertEqual(len(self.scan("page.html", f"<p>{word.capitalize()} the wait.</p>\n")), 1)

    def test_a_sentence_later_in_the_run_is_found(self):
        found = self.only_finding("page.html", "<p>Keep it simple. Eliminate the wait.</p>\n")
        self.assertEqual(found.column, len("<p>Keep it simple. ") + 1)

    def test_the_first_sentence_of_a_block_is_found(self):
        found = self.only_finding("page.html", "<p>Eliminate the wait. Then post it.</p>\n")
        self.assertEqual(found.column, len("<p>") + 1)

    def test_mid_sentence_is_not_an_opener(self):
        self.assertEqual(self.scan("page.html", "<p>The bot can eliminate the wait.</p>\n"), [])

    def test_a_capital_mid_sentence_is_not_an_opener(self):
        self.assertEqual(self.scan("page.html", "<p>The bot can Eliminate the wait.</p>\n"), [])

    def test_another_form_of_the_verb_is_not_an_opener(self):
        """Only a bare opener counts; the -ing and -s forms are pinned here."""
        for sentence in (
            "Elimination of the wait is the point.",
            "Monitoring designated threads keeps them open.",
            "Streamlining the logs is not a sentence here.",
        ):
            with self.subTest(sentence=sentence):
                self.assertEqual(self.scan("page.html", f"<p>{sentence}</p>\n"), [])

    def test_a_lowercase_continuation_is_not_an_opener(self):
        self.assertEqual(self.scan("page.html", "<p>Eliminate the wait. and then some</p>\n"), self.scan("page.html", "<p>Eliminate the wait.</p>\n"))

    def test_an_abbreviation_does_not_start_a_sentence(self):
        """`e.g. eliminate x` is one sentence, so the adverb is not an opener."""
        self.assertEqual(self.scan("page.html", "<p>Times work as usual, e.g. eliminate the guess.</p>\n"), [])

    def test_an_ordinary_instruction_passes(self):
        text = (
            "<p>Open Log Config and choose All logs in one channel.</p>\n"
            "<p>Run /antiraid audit and read the output.</p>\n"
            "<p>Set your timezone first with /timezone set.</p>\n"
        )
        self.assertEqual(self.scan("page.html", text), [])

    def test_every_ordinary_instruction_word_is_left_out(self):
        """The calibration promise in the module comment, pinned to the gate."""
        for word in WORDS_DOING_ORDINARY_WORK:
            with self.subTest(word=word):
                self.assertNotIn(word, check_prose_voice.MARKETING_OPENERS)


class MarkupTests(ScannerTestCase):
    """Only what a reader reads is prose."""

    def test_an_attribute_is_not_prose(self):
        self.assertEqual(self.scan("page.html", '<a href="#" title="Deploy the panel">Invite</a>\n'), [])

    def test_a_meta_description_is_not_prose(self):
        self.assertEqual(self.scan("page.html", '<meta name="description" content="Eliminate timezone math.">\n'), [])

    def test_a_comment_is_not_prose(self):
        self.assertEqual(self.scan("page.html", "<!-- Eliminate the old copy -->\n"), [])

    def test_a_comment_spanning_lines_covers_all_of_them(self):
        text = "<!-- Eliminate the old copy\n     and Protect the rest\n-->\n<p>Fine.</p>\n"
        self.assertEqual(self.scan("page.html", text), [])

    def test_text_after_a_closed_comment_is_prose_again(self):
        found = self.only_finding("page.html", "<!-- a note --><p>Eliminate the wait.</p>\n")
        self.assertEqual(found.line, 1)

    def test_a_style_body_is_not_prose(self):
        text = "<style>\n  /* Elegant card */\n  .Boost { color: red; }\n</style>\n"
        self.assertEqual(self.scan("page.html", text), [])

    def test_a_script_body_is_not_prose(self):
        self.assertEqual(self.scan("page.html", '<script>var x = "Deploy now.";</script>\n'), [])

    def test_blanking_a_block_keeps_the_line_number_of_what_follows(self):
        text = "<script>\n  // Protect it\n</script>\n<p>Eliminate the wait.</p>\n"
        found = self.only_finding("page.html", text)
        self.assertEqual(found.line, 4)

    def test_a_script_tag_carrying_attributes_is_blanked_too(self):
        text = '<script type="application/ld+json">\n{"description": "Eliminate the wait."}\n</script>\n'
        self.assertEqual(self.scan("page.html", text), [])

    def test_the_blanking_preserves_the_line_count(self):
        text = "<style>\n  .a { color: red; }\n</style>\n<p>Fine.</p>\n"
        blanked = check_prose_voice.blank_raw_text_blocks(text)
        self.assertEqual(len(blanked.splitlines()), len(text.splitlines()))

    def test_an_unclosed_tag_does_not_swallow_the_rest_of_the_line(self):
        self.assertEqual(self.scan("page.html", "<p Follow </p>\n"), [])

    def test_a_script_block_that_is_never_closed_is_still_read(self):
        """A page with broken HTML fails towards reporting, not towards silence."""
        found = self.only_finding("page.html", "<script>\n<p>Eliminate the wait.</p>\n")
        self.assertEqual(found.line, 2)


class GuideDataTests(ScannerTestCase):
    """Rule 1 again, in the guide strings of docs-data.js."""

    def guide(self, body):
        return f'                "text": "{body}",\n'

    def test_a_flagged_opener_is_found(self):
        found = self.only_finding("docs-data.js", self.guide("Maintain order across large servers."))
        self.assertEqual(found.rule, OPENER)
        self.assertEqual(found.line, 1)
        self.assertEqual(found.column, len('                "text": "') + 1)

    def test_a_command_description_is_read(self):
        found = self.only_finding("docs-data.js", '                        "desc": "Automatically detect your timezone.",\n')
        self.assertIn("Automatically", found.label)

    def test_a_key_is_not_prose(self):
        self.assertEqual(self.scan("docs-data.js", '    "id": "antiraid",\n    "icon": "ph-shield-check",\n'), [])

    def test_a_command_name_is_not_prose(self):
        self.assertEqual(self.scan("docs-data.js", '                        "cmd": "/antiping protect",\n'), [])

    def test_escapes_are_decoded_for_the_reader(self):
        found = self.only_finding("docs-data.js", self.guide('Eliminate the \\"wait\\" entirely.'))
        self.assertEqual(found.snippet, 'Eliminate the "wait" entirely.')

    def test_a_broken_escape_does_not_crash_the_scan(self):
        found = self.only_finding("docs-data.js", self.guide("Eliminate it \\q."))
        self.assertEqual(found.snippet, "Eliminate it \\q.")

    def test_an_entirely_clean_guide_line_passes(self):
        self.assertEqual(self.scan("docs-data.js", self.guide("Open Log Config and pick a channel.")), [])

    def test_a_second_sentence_in_a_string_is_found(self):
        found = self.only_finding("docs-data.js", self.guide("It is on by default. Streamline it anyway."))
        self.assertIn("Streamline", found.label)


class MachinePhraseTests(ScannerTestCase):
    """Rule 2: the register that inflates an ordinary claim."""

    def test_every_phrase_in_the_set_is_found(self):
        for sentence in PHRASES:
            with self.subTest(sentence=sentence):
                found = self.scan("page.html", f"<p>{sentence}</p>\n")
                self.assertEqual(len(found), 1, found)
                self.assertEqual(found[0].rule, PHRASE)
                self.assertEqual(found[0].line, 1)

    def test_every_pattern_in_the_set_is_driven(self):
        """Widening the set is only safe if each new pattern is exercised."""
        for pattern, why in check_prose_voice.PHRASE_PATTERNS:
            with self.subTest(pattern=pattern.pattern, why=why):
                self.assertTrue(
                    any(pattern.search(sentence) for sentence in PHRASES),
                    f"no fixture drives {pattern.pattern}",
                )

    def test_the_set_covers_the_structural_families_of_the_list(self):
        """The why-labels are the humanizer's groupings, and each one is live."""
        labels = {why for _, why in check_prose_voice.PHRASE_PATTERNS}
        for expected in (
            "a staged run-up",
            "a saying that sounds deep",
            "arguing with no one",
            "a not-X-but-Y contrast",
            "a not-only-but-also build",
            "a one-line closer",
            "an inflated claim",
            "an inflated word",
            "sales language",
            "an overused AI word",
            "borrowed authority",
            "avoiding is and has",
            "a throat-clearing hedge",
            "a padded connector",
            "an emphasis adverb",
            "a stacked qualifier",
            "a vague connection",
            "a vague span",
            "a shallow -ing rider",
            "writing about the document instead of its subject",
            "chat residue",
            "a knowledge-limit disclaimer",
            "writing for every reader at once",
        ):
            with self.subTest(label=expected):
                self.assertIn(expected, labels)

    def test_a_word_this_site_uses_plainly_is_not_a_pattern(self):
        """A realm is a Wizard101 server here, so the word proves nothing."""
        joined = " ".join(pattern.pattern for pattern, _ in check_prose_voice.PHRASE_PATTERNS).lower()
        for word in ("realm", "tapestry", "navigate", "journey"):
            with self.subTest(word=word):
                self.assertNotIn(word, joined)

    def test_the_label_names_the_phrase_and_why(self):
        found = self.only_finding("page.html", "<p>At its core, this is a filter.</p>\n")
        self.assertIn('"At its core"', found.label)
        self.assertIn("sounds deep", found.label)

    def test_the_column_points_at_the_phrase(self):
        found = self.only_finding("page.html", "<p>At its core, this is a filter.</p>\n")
        self.assertEqual(found.column, len("<p>") + 1)

    def test_the_snippet_is_the_sentence_the_phrase_sits_in(self):
        text = "<p>Keep it short. At its core, this is a filter. Then post it.</p>\n"
        found = [item for item in self.scan("page.html", text) if item.rule == PHRASE][0]
        self.assertEqual(found.snippet, "At its core, this is a filter.")

    def test_an_ordinary_product_word_is_left_alone(self):
        for sentence in ORDINARY_WORDING:
            with self.subTest(sentence=sentence):
                self.assertEqual(self.scan("page.html", f"<p>{sentence}</p>\n"), [])

    def test_the_phrase_rule_is_not_the_opener_rule(self):
        """A sentence can open on an ordinary word and still carry a phrase."""
        found = self.only_finding("page.html", "<p>Choose a channel. It is not just a log.</p>\n")
        self.assertEqual(found.rule, PHRASE)

    def test_a_guide_string_is_read_for_phrases_too(self):
        found = self.only_finding("docs-data.js", '    "text": "At its core, a checklist.",\n')
        self.assertEqual(found.rule, PHRASE)

    def test_a_marker_exempts_the_phrase_on_its_line(self):
        self.write(
            "page.html",
            '<p>At its core, this is a filter.</p>  <!-- house-style: allow machine-phrase -- quoted -->\n',
        )
        findings, _ = check_prose_voice.find_findings(self.root)
        self.assertEqual(findings, [])

    def test_a_phrase_reaches_the_report(self):
        self.write("page.html", "<p>Seamless setup.</p>\n")
        code, output = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn(PHRASE, output)
        self.assertIn("Seamless", output)
        self.assertIn(f"house-style: allow {PHRASE}", output)


class AllowMarkerTests(ScannerTestCase):
    """The escape hatch has to be narrow to be trustworthy."""

    def test_a_marker_on_the_line_exempts_it(self):
        self.write(
            "page.html",
            '<p>Eliminate the wait.</p>  <!-- house-style: allow marketing-opener -- quoted from a rival -->\n',
        )
        findings, _ = check_prose_voice.find_findings(self.root)
        self.assertEqual(findings, [])

    def test_a_marker_on_the_next_line_does_not_exempt_it(self):
        self.write(
            "page.html",
            "<p>Eliminate the wait.</p>\n<!-- house-style: allow marketing-opener -- too late -->\n",
        )
        findings, _ = check_prose_voice.find_findings(self.root)
        self.assertEqual([finding.rule for finding in findings], [OPENER])

    def test_a_marker_naming_the_other_gates_rule_is_not_this_gates_business(self):
        self.write(
            "page.html",
            "<p>Eliminate the wait.</p>  <!-- house-style: allow comment-budget -- plan -->\n",
        )
        findings, _ = check_prose_voice.find_findings(self.root)
        self.assertEqual([finding.rule for finding in findings], [OPENER])

    def test_a_marker_naming_nothing_is_reported_and_exempts_nothing(self):
        found = self.scan("page.html", "<p>Eliminate the wait.</p>  <!-- house-style: allow -->\n")
        problems = [finding for finding in found if finding.problem]
        self.assertEqual(len(problems), 1)
        self.assertEqual(problems[0].rule, "allow-marker")
        self.assertIn(OPENER, problems[0].problem)
        self.assertTrue(any(finding.rule == OPENER for finding in found))

    def test_a_bare_marker_on_a_clean_line_is_not_noise(self):
        self.assertEqual(self.scan("page.html", "<p>Keep it simple.</p>  <!-- house-style: allow -->\n"), [])

    def test_a_marker_inside_a_guide_string_exempts_it(self):
        body = "Maintain order. house-style: allow marketing-opener -- a quoted claim"
        self.write("docs-data.js", f'    "text": "{body}",\n')
        findings, _ = check_prose_voice.find_findings(self.root)
        self.assertEqual(findings, [])

    def test_exempted_findings_stay_visible_under_list(self):
        self.write(
            "page.html",
            "<p>Eliminate the wait.</p>  <!-- house-style: allow marketing-opener -- quoted -->\n",
        )
        code, output = self.run_check(["--list"])
        self.assertEqual(code, 0)
        self.assertIn("exempt", output)


class FileSelectionTests(ScannerTestCase):
    """Which files are scanned, and which are data rather than prose."""

    def test_pages_and_the_guide_data_are_kept(self):
        self.write("index.html", "<p>Fine.</p>\n")
        self.write("docs-data.js", "const docsData = [];\n")
        files = [path.name for path in check_prose_voice.iter_prose_files(self.root)]
        self.assertEqual(files, ["docs-data.js", "index.html"])

    def test_binary_and_dependency_trees_are_skipped(self):
        self.write("assets/notes.html", "<p>Eliminate it.</p>\n")
        self.write("node_modules/thing/page.html", "<p>Eliminate it.</p>\n")
        self.write("__pycache__/page.html", "<p>Eliminate it.</p>\n")
        findings, scanned = check_prose_voice.find_findings(self.root)
        self.assertEqual(findings, [])
        self.assertEqual(scanned, 0)

    def test_scratch_a_tool_left_behind_is_skipped(self):
        self.write("preview.tmp.html", "<p>Eliminate it.</p>\n")
        self.write("notes.bak.html", "<p>Eliminate it.</p>\n")
        self.write(".banner-preview.html", "<p>Eliminate it.</p>\n")
        findings, scanned = check_prose_voice.find_findings(self.root)
        self.assertEqual(findings, [])
        self.assertEqual(scanned, 0)

    def test_the_generated_command_reference_is_skipped(self):
        """Its text came from the bot, so a finding would be fixed elsewhere."""
        self.write("commands-data.js", '"desc": "Eliminate the wait."\n')
        self.assertEqual(check_prose_voice.iter_prose_files(self.root), [])

    def test_prose_outside_a_page_is_skipped(self):
        self.write("README.md", "Eliminate the wait.\n")
        self.write("app.py", 'print("Eliminate the wait.")\n')
        self.assertEqual(check_prose_voice.iter_prose_files(self.root), [])


class ReportFormatTests(ScannerTestCase):
    """The report has to print on any console, not only a UTF-8 one."""

    def test_a_snippet_holding_a_glyph_is_reported_as_ascii(self):
        found = self.only_finding("page.html", "<p>Eliminate the \u2b50 noise.</p>\n")
        description = found.describe(self.root)
        self.assertTrue(description.isascii(), description)
        self.assertIn("<U+2B50>", description)

    def test_the_report_names_the_rule_and_the_word(self):
        self.write("page.html", "<p>Eliminate the wait.</p>\n")
        code, output = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn(OPENER, output)
        self.assertIn("Eliminate", output)
        self.assertIn("page.html:1:", output)

    def test_the_report_counts_what_it_found(self):
        self.write("page.html", "<p>Eliminate the wait.</p>\n<p>Unite the servers.</p>\n")
        _, output = self.run_check()
        self.assertIn("2 finding(s) in 1 file(s)", output)

    def test_the_report_says_how_to_opt_out(self):
        self.write("page.html", "<p>Protect nothing. Eliminate it.</p>\n")
        _, output = self.run_check()
        self.assertIn(f"house-style: allow {OPENER}", output)


class ExitCodeTests(ScannerTestCase):
    """The gate is only worth wiring up if a failure is a non-zero exit."""

    def test_clean_tree_exits_zero(self):
        self.write("page.html", "<p>Open the dashboard and pick a channel.</p>\n")
        code, output = self.run_check()
        self.assertEqual(code, 0)
        self.assertIn("No marketing-register openers or machine phrases found", output)

    def test_an_empty_tree_exits_zero(self):
        code, output = self.run_check()
        self.assertEqual(code, 0)
        self.assertIn("0 file(s) scanned", output)

    def test_offending_tree_exits_non_zero(self):
        self.write("setup.html", "<p>Eliminate the guesswork.</p>\n")
        code, output = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("setup.html:1", output)


class RealRepositoryTests(unittest.TestCase):
    """The claim the gate actually makes, checked against this checkout."""

    def test_the_site_is_free_of_marketing_register_openers(self):
        findings, scanned = check_prose_voice.find_findings(REPO_ROOT)
        self.assertEqual({finding.rule for finding in findings}, set(), "both rules are read here")
        self.assertGreater(scanned, 8, "the scan should be walking real pages")
        self.assertEqual(
            findings,
            [],
            "\n".join(finding.describe(REPO_ROOT) for finding in findings),
        )

    def test_every_opener_is_lowercase_ascii(self):
        for word in check_prose_voice.MARKETING_OPENERS:
            with self.subTest(word=word):
                self.assertEqual(word, word.lower())
                self.assertTrue(word.isascii())


if __name__ == "__main__":
    unittest.main()
