"""Tests for scripts/check_deck_contract.py, the deck-field gate.

The gate compares the entry fields the landing page's deck reads against the fields the
dashboard's public route republishes and the fields the bot serves. It exists because that
comparison is what was missing when the feature shipped broken: the site read ``tagline``
while the API served ``description``, every card rendered its name and member count and no
text, and nothing anywhere raised.

A gate is only worth running if it fails on the thing it names and stays quiet on
everything else, so both halves are pinned here: it **misses** the drift on a deck reading
a field the API never serves, a seed documenting one, a route publishing a field the bot
does not send, the copy field renamed on one side, and a source the check cannot read at
all; and it **cries wolf** on a ``server`` object belonging to a different section of the
page, a seed documenting the one field the API genuinely does not have, a served field the
deck does not use, and the real repository, which the last class scans end to end. The
fixtures are synthetic and small, so one rule can be read in isolation.

Run from the bot-page directory or from scripts/:

    py -m unittest discover -s scripts -p "test_check_deck_contract.py" -v
"""

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
SITE_ROOT = SCRIPTS_DIR.parent
REPO_ROOT = SITE_ROOT.parent
DASHBOARD_ROOT = REPO_ROOT / "dashboardv2"
BOT_ROOT = REPO_ROOT / "alert"

sys.path.insert(0, str(SCRIPTS_DIR))

import check_deck_contract as gate  # noqa: E402

COPY = gate.COPY_CONTRACT_KEY

# The site's deck, cut down to the shape the gate looks for: a section between
# the two banners that reads fields off a server object, a mapper that writes an
# entry back out, and a second section with a server object of its own that must
# stay out of the contract. __COPY__ is substituted rather than formatted, so
# the braces are the JavaScript's.
INDEX_FIXTURE = """(function () {
    /* Communities using SeanBot deck */
    function buildCard(server) {
        return String(server.__COPY__ || '').trim();
    }
    function sanitizeServers(raw) {
        return raw.map(server => ({
            name: String(server.name).trim(),
            __COPY__: String(server.__COPY__ || '').trim(),
        }));
    }
})();

(function () {
    /* Live server count */
    function elsewhere(server) {
        return server.members;
    }
})();
"""

SEED_FIXTURE = """/* ==========================================================================
   Recommended servers for the landing page deck.

   Entry shape (the API's own field names):
     name        - server name, shown as the card title (required)
     __COPY__ - the server's own short description
     tags        - optional labels, at most three
   ========================================================================== */

const featuredServers = [];
"""

ROUTE_FIXTURE = '''def api_public_servers():
    servers = []
    for entry in raw_servers:
        name = str(entry.get("name") or "")[:100]
        servers.append({
            "name": name,
            "icon": str(entry.get("icon") or "")[:300],
            "__COPY__": str(entry.get("__COPY__") or "")[:140],
            "invite": str(entry.get("invite") or "")[:200],
        })
    return servers
'''

BOT_FIXTURE = '''async def handle_request(self, data):
    if action == "get_public_stats":
        return web.json_response({"servers": 1})
    elif action == "get_public_servers":
        showcase_servers = []
        for showcase_doc in docs:
            showcase_servers.append({
                "name": str(name)[:100],
                "icon": icon,
                "__COPY__": str(doc.get(COPY_FIELD) or "")[:140],
                "invite": str(doc.get(INVITE_FIELD) or "")[:200],
            })
        return web.json_response({"servers": showcase_servers})
'''


def index_text(copy=COPY):
    return INDEX_FIXTURE.replace("__COPY__", copy)


def seed_text(copy=COPY):
    return SEED_FIXTURE.replace("__COPY__", copy)


def route_text(copy=COPY):
    return ROUTE_FIXTURE.replace("__COPY__", copy)


def bot_text(copy=COPY):
    return BOT_FIXTURE.replace("__COPY__", copy)


class FixtureTestCase(unittest.TestCase):
    """Shared plumbing: write a synthetic three-repo tree and run the gate."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.site = self.root / "bot-page"
        self.dashboard = self.root / "dashboardv2"
        self.bot = self.root / "alert"
        self.index_js = self.site / "index.js"
        self.seed_js = self.site / "servers-data.js"
        self.public_py = self.dashboard / "routes" / "public.py"
        self.cog_py = self.bot / "cogs" / "web" / "web_server_cog.py"
        self.write_index(index_text())
        self.write_seed(seed_text())
        self.write_route(route_text())
        self.write_bot(bot_text())

    def write(self, path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def write_index(self, text):
        return self.write(self.index_js, text)

    def write_seed(self, text):
        return self.write(self.seed_js, text)

    def write_route(self, text):
        return self.write(self.public_py, text)

    def write_bot(self, text):
        return self.write(self.cog_py, text)

    def fields(self):
        """The four extracted sets, as the gate reads them."""
        return (
            gate.deck_read_fields(self.index_js),
            gate.documented_entry_fields(self.seed_js),
            gate.route_published_fields(self.public_py),
            gate.bot_served_fields(self.cog_py),
        )

    def findings(self):
        result = gate.check(self.site, self.dashboard, self.bot)
        self.assertIsNotNone(result, "the fixture tree should be readable")
        return result

    def run_gate(self, argv=()):
        """Return (exit code, combined output) for the synthetic tree."""
        out = io.StringIO()
        args = [
            "--site", str(self.site),
            "--dashboard", str(self.dashboard),
            "--bot", str(self.bot),
            *argv,
        ]
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = gate.main(args)
        return code, out.getvalue()


class ExtractionTests(FixtureTestCase):
    """What each side of the contract is read as."""

    def test_the_deck_reads_only_its_own_section(self):
        reads, _, _, _ = self.fields()
        self.assertEqual(reads, {COPY, "name"})

    def test_a_server_object_outside_the_deck_is_not_read_into_the_contract(self):
        self.write_index(index_text().replace("return server.members;", "return server.blurb;"))
        reads, _, _, _ = self.fields()
        self.assertNotIn("blurb", reads)

    def test_the_seed_documents_its_entry_shape(self):
        _, documented, _, _ = self.fields()
        self.assertEqual(documented, {"name", COPY, "tags"})

    def test_the_route_and_the_bot_are_read_from_their_own_blocks(self):
        _, _, published, served = self.fields()
        self.assertEqual(published, {"name", "icon", COPY, "invite"})
        self.assertEqual(served, published)

    def test_an_agreeing_tree_passes(self):
        code, output = self.run_gate()
        self.assertEqual(code, 0, output)
        self.assertEqual(self.findings(), [])


class DeckReadRuleTests(FixtureTestCase):
    """Rule 1: the deck reads a field the public API does not serve."""

    def test_a_deck_reading_a_field_the_api_never_serves_fails(self):
        self.write_index(index_text().replace("server.name", "server.invented"))
        findings = self.findings()
        self.assertTrue(any("'invented'" in finding for finding in findings), findings)

    def test_the_old_alias_for_the_copy_field_fails(self):
        # The regression this gate exists for: the deck reading "tagline" while
        # the API served "description" rendered a blank card and raised nothing.
        self.write_index(index_text(copy="tagline"))
        findings = self.findings()
        self.assertTrue(any("'tagline'" in finding for finding in findings), findings)

    def test_a_served_field_the_deck_does_not_use_is_quiet(self):
        # The deck need not render every field the API serves; only the other
        # direction is a bug. Over-reporting here would be a false alarm.
        _, _, published, _ = self.fields()
        reads, _, _, _ = self.fields()
        self.assertIn("invite", published)
        self.assertNotIn("invite", reads)
        self.assertEqual(self.findings(), [])

    def test_the_gate_fails_and_says_so_on_a_break(self):
        self.write_index(index_text(copy="tagline"))
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn("reads entry field 'tagline'", output)
        self.assertIn("deck-contract: 2 problem(s) found", output)


class SeedShapeRuleTests(FixtureTestCase):
    """Rule 2: the seed documents an entry field the API does not serve."""

    def test_a_seed_documenting_an_unserved_field_fails(self):
        self.write_seed(seed_text().replace(
            "     tags        - optional labels, at most three",
            "     tagline     - the older local name",
        ))
        findings = self.findings()
        self.assertTrue(any("'tagline'" in finding for finding in findings), findings)

    def test_the_one_site_only_field_the_api_lacks_is_allowed(self):
        _, documented, published, _ = self.fields()
        self.assertIn("tags", documented)
        self.assertNotIn("tags", published)
        self.assertEqual(self.findings(), [])


class RouteAndBotRuleTests(FixtureTestCase):
    """Rule 3: the route publishes a field the bot does not send."""

    def test_a_route_publishing_a_field_the_bot_never_sends_fails(self):
        self.write_bot(bot_text().replace('                "icon": icon,\n', ""))
        findings = self.findings()
        self.assertTrue(any("'icon'" in finding for finding in findings), findings)

    def test_a_bot_serving_the_copy_field_under_another_name_fails(self):
        self.write_bot(bot_text().replace(
            '"{0}": str(doc.get(COPY_FIELD) or "")[:140],'.format(COPY),
            '"tagline": str(doc.get(COPY_FIELD) or "")[:140],',
        ))
        findings = self.findings()
        self.assertTrue(any("'{0}'".format(COPY) in finding for finding in findings), findings)


class CopyFieldRuleTests(FixtureTestCase):
    """The copy field itself: served, and read under the served name."""

    def test_a_deck_that_stops_reading_the_copy_field_fails(self):
        self.write_index(index_text().replace("server.{0}".format(COPY), "server.absent"))
        findings = self.findings()
        self.assertTrue(any("render blank" in finding for finding in findings), findings)

    def test_renaming_the_copy_field_in_the_route_fails(self):
        self.write_route(route_text(copy="blurb"))
        findings = self.findings()
        self.assertTrue(
            any("no longer serves the card's text" in finding for finding in findings),
            findings,
        )

    def test_the_copy_field_may_never_be_allow_listed_as_an_alias(self):
        # Tolerating a second local name for a field the API does serve is what
        # broke this feature, so the allow-list must not carry one.
        self.assertNotIn(COPY, gate.SITE_ONLY_ENTRY_FIELDS)


class AllowanceRuleTests(FixtureTestCase):
    """An allowance that no longer earns its place is a finding."""

    def test_a_stale_site_only_allowance_fails(self):
        findings = gate.contract_findings(
            deck_reads={"name", COPY},
            seed_documents={"name", COPY},
            published={"name", COPY},
            served={"name", COPY},
            site_only={"tags": "no longer read anywhere"},
        )
        self.assertTrue(any("SITE_ONLY_ENTRY_FIELDS" in finding for finding in findings), findings)

    def test_an_allowance_that_is_still_read_is_quiet(self):
        findings = gate.contract_findings(
            deck_reads={"name", COPY, "tags"},
            seed_documents={"name", COPY},
            published={"name", COPY},
            served={"name", COPY},
            site_only={"tags": "labels a seed may carry"},
        )
        self.assertEqual(findings, [])


class UnreadableSourceTests(FixtureTestCase):
    """A source the gate cannot read is reported, never quietly skipped."""

    def test_a_deck_without_its_section_banners_is_reported(self):
        self.write_index("(function () { return 1; })();\n")
        findings = self.findings()
        self.assertTrue(
            any("could not read the deck's section" in finding for finding in findings),
            findings,
        )

    def test_a_seed_without_its_entry_shape_is_reported(self):
        self.write_seed("const featuredServers = [];\n")
        findings = self.findings()
        self.assertTrue(any("documented entry shape" in finding for finding in findings), findings)

    def test_a_route_without_its_payload_block_is_reported(self):
        self.write_route("def api_public_servers():\n    return []\n")
        findings = self.findings()
        self.assertTrue(any("public route rebuilds" in finding for finding in findings), findings)

    def test_a_bot_without_the_action_branch_is_reported(self):
        self.write_bot("async def handle_request(self, data):\n    return None\n")
        findings = self.findings()
        self.assertTrue(any("public payload" in finding for finding in findings), findings)

    def test_a_missing_bot_tree_skips_instead_of_passing_silently(self):
        self.cog_py.unlink()
        code, output = self.run_gate()
        self.assertEqual(code, 0)
        self.assertIn("skipped", output)
        self.assertIn("nothing was checked", output)

    def test_a_missing_dashboard_tree_skips_instead_of_passing_silently(self):
        self.public_py.unlink()
        code, output = self.run_gate()
        self.assertEqual(code, 0)
        self.assertIn("skipped", output)


class RealRepositoryTests(unittest.TestCase):
    """The claim the gate actually makes, run over this checkout."""

    def test_the_real_repository_agrees(self):
        findings = gate.check(SITE_ROOT, DASHBOARD_ROOT, BOT_ROOT)
        if findings is None:
            self.skipTest("the sibling dashboardv2/ and alert/ trees are not checked out")
        self.assertEqual(findings, [])

    def test_the_gate_can_still_read_every_source_in_this_checkout(self):
        # If a pattern stops matching, the gate would pass without checking
        # anything. These are the reads that keep that from happening quietly.
        deck_reads = gate.deck_read_fields(SITE_ROOT / "index.js")
        documented = gate.documented_entry_fields(SITE_ROOT / "servers-data.js")
        published = gate.route_published_fields(DASHBOARD_ROOT / "routes" / "public.py")
        served = gate.bot_served_fields(BOT_ROOT / "cogs" / "web" / "web_server_cog.py")
        self.assertTrue(deck_reads, "the deck's section markers moved")
        self.assertTrue(documented, "the seed's entry shape moved")
        self.assertTrue(published, "the route's payload block moved")
        self.assertTrue(served, "the bot's payload block moved")
        self.assertIn(COPY, deck_reads)
        self.assertIn(COPY, published)
        self.assertIn(COPY, served)

    def test_main_exits_zero_on_this_checkout(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = gate.main([])
        self.assertEqual(code, 0, out.getvalue())
        self.assertIn("deck-contract: OK", out.getvalue())


if __name__ == "__main__":
    unittest.main()
