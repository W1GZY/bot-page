"""Tests for the public-site drift checks and the command-reference generator.

Run from the repo root or from scripts/:

    py -m unittest discover -s scripts -p "test_*.py"

Every test builds its own inputs, so nothing here reads or writes the live
`commands-data.js`, `docs-data.js`, or the bot checkout.
"""

from __future__ import annotations

import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS_DIR))

import generate_command_reference as gen  # noqa: E402
import site_sync as sync  # noqa: E402


class NormalizeWordsTests(unittest.TestCase):
    def test_folds_separators_so_module_keys_match_page_copy(self) -> None:
        self.assertEqual(sync.normalize_words("Anti-Ping"), sync.normalize_words("antiping"))
        self.assertEqual(sync.normalize_words("Ban Relay"), sync.normalize_words("ban_relay"))
        self.assertEqual(sync.normalize_words("Deck Builder"), sync.normalize_words("deckbuilder"))

    def test_hyphenated_module_is_found_in_page_text(self) -> None:
        page = sync.normalize_words("<h3>Anti-Ping</h3><p>Customizable ping protection.</p>")
        self.assertIn(sync.normalize_words("antiping"), page)


class resolveCitationTests(unittest.TestCase):
    def test_pulls_the_command_out_of_prose(self) -> None:
        self.assertEqual(sync.resolve_citation("Run `/create` to begin."), "/create")
        self.assertEqual(sync.resolve_citation("/event config poll"), "/event config poll")

    def test_ignores_entries_that_are_not_commands(self) -> None:
        self.assertIsNone(sync.resolve_citation("Vote Report (Message Context Menu)"))
        self.assertIsNone(sync.resolve_citation("role:ROLE_ID"))


class CitationStatusTests(unittest.TestCase):
    KNOWN = {
        "/create",
        "/timeout",
        "/staff diagnose",
        "/staff members",
        "/event cancel",
    }
    GROUP_NAMES = {"create", "timeout", "staff", "event", "thread", "appeals"}

    def status(self, citation: str) -> str:
        return sync.citation_status(citation, self.KNOWN, self.GROUP_NAMES)

    def test_exact_command_is_ok(self) -> None:
        self.assertEqual(self.status("/create"), "ok")

    def test_subcommand_is_ok(self) -> None:
        self.assertEqual(self.status("/staff diagnose"), "ok")

    def test_arguments_after_a_leaf_command_are_not_subcommands(self) -> None:
        # `/timeout member 10m` is a leaf command plus parameters, not a missing
        # `/timeout member`. Reading it as a subcommand was a false positive.
        self.assertEqual(self.status("/timeout member 10m"), "ok")
        self.assertEqual(self.status("/event cancel [id]"), "ok")

    def test_wrong_subcommand_of_a_known_group_is_flagged(self) -> None:
        # `/event create` and `/appeal list` do not exist. `/appeals` does, which
        # is exactly the pluralisation bug the auditor was built to catch.
        self.assertNotEqual(self.status("/appeal list"), "ok")
        self.assertEqual(self.status("/appeal list"), "stale")

    def test_nested_group_the_generator_cannot_see_is_only_a_verify_item(self) -> None:
        # Grafted groups are invisible to the generator and require verification.
        self.assertEqual(self.status("/thread network create"), "unresolved")

    def test_unknown_group_is_stale(self) -> None:
        self.assertEqual(self.status("/calendar set_channel"), "stale")


class DecoratedNamesTests(unittest.TestCase):
    def test_finds_groups_built_as_constructors(self) -> None:
        # `commands.HybridGroup(usage, name="thread")` defines `/thread`, but it is
        # a constructor call rather than a decorator. Missing it made every
        # `/thread ...` citation look like a command that does not exist.
        source = (
            "thread_group = commands.HybridGroup(_usage, name=\"thread\", description=\"Threads\")\n"
            "thread_network = commands.HybridGroup(_u, name=\"network\", parent=thread_group)\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            cogs = Path(tmp)
            (cogs / "federation.py").write_text(source, encoding="utf-8")
            names = sync.decorated_names(cogs)
        self.assertIn("thread", names)
        self.assertIn("network", names)


class NestedCommandPathTests(unittest.TestCase):
    """The generator used to publish nested groups as if they were top level."""

    def collect(self, source: str) -> set[str]:
        with tempfile.TemporaryDirectory() as tmp:
            cogs = Path(tmp)
            (cogs / "sample.py").write_text(source, encoding="utf-8")
            by_category = gen.collect_commands(cogs)
        return {doc.name for docs in by_category.values() for doc in docs}

    def test_explicit_parent_keyword_nests_the_command(self) -> None:
        names = self.collect(
            """
import discord
from discord.ext import commands


class Sample(commands.Cog):
    @commands.hybrid_group(name="event", fallback="help")
    async def event_group(self, ctx): ...

    @commands.hybrid_group(name="config", parent=event_group)
    async def config_group(self, ctx): ...

    @config_group.command(name="poll")
    async def poll_category(self, ctx): ...
"""
        )
        self.assertIn("/event config poll", names)
        self.assertNotIn("/config poll", names)

    def test_attribute_chain_nests_the_command(self) -> None:
        names = self.collect(
            """
from discord.ext import commands


class Sample(commands.Cog):
    @commands.hybrid_group(name="giveaway")
    async def giveaway(self, ctx): ...

    @giveaway.group(name="config")
    async def config_group(self, ctx): ...

    @config_group.command(name="button")
    async def button(self, ctx): ...
"""
        )
        self.assertIn("/giveaway config button", names)
        self.assertNotIn("/button", names)

    def test_constructor_groups_nest_through_parent(self) -> None:
        names = self.collect(
            """
from discord.ext import commands

thread_group = commands.HybridGroup(_usage, name="thread")
thread_network = commands.HybridGroup(_u, name="network", parent=thread_group)


class Sample(commands.Cog):
    @thread_network.command(name="create")
    async def create(self, ctx): ...
"""
        )
        self.assertIn("/thread network create", names)


class CogFactoryTests(unittest.TestCase):
    """Cogs built by a factory take their group name from the call site.

    `make_stats_cog(group_name="emojis")` registers `/emojis top15`, but the class
    is built inside the factory where the name is only a variable. Reading the
    factory alone published the internal function name instead (`/stats_group`).
    """

    FACTORY = '''
import discord
from discord.ext import commands


def make_stats_cog(*, cls_name, group_name, group_description, top15_description):
    class _StatsCog(commands.Cog):
        def __init__(self, bot):
            self.bot = bot

        @commands.hybrid_group(name=group_name, description=group_description)
        async def stats_group(self, ctx):
            """Usage statistics."""

        @stats_group.command(name="top15", description=top15_description)
        async def top15(self, ctx):
            """Show top 15 most used."""

    _StatsCog.__name__ = cls_name
    return _StatsCog
'''

    def collect(self, files: dict[str, str]) -> set[str]:
        with tempfile.TemporaryDirectory() as tmp:
            cogs = Path(tmp)
            for name, source in files.items():
                (cogs / name).write_text(source, encoding="utf-8")
            by_category = gen.collect_commands(cogs)
        return {doc.name for docs in by_category.values() for doc in docs}

    def names_for(self, call_site: str) -> set[str]:
        return self.collect({"factory.py": self.FACTORY, "site.py": call_site})

    def test_group_name_comes_from_the_call_site(self) -> None:
        names = self.names_for(
            'EmojiCog = make_stats_cog(cls_name="EmojiCog", group_name="emojis", '
            'group_description="Chat Emoji statistics", top15_description="Typed emojis.")\n'
        )
        self.assertIn("/emojis top15", names)
        self.assertNotIn("/stats_group top15", names)

    def test_each_call_site_gets_its_own_group(self) -> None:
        names = self.names_for(
            'A = make_stats_cog(cls_name="A", group_name="emojis", '
            'group_description="Chat", top15_description="Typed emojis.")\n'
            'B = make_stats_cog(cls_name="B", group_name="reaction", '
            'group_description="Reactions", top15_description="Used reactions.")\n'
        )
        self.assertIn("/emojis top15", names)
        self.assertIn("/reaction top15", names)

    def test_description_comes_from_the_call_site(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cogs = Path(tmp)
            (cogs / "factory.py").write_text(self.FACTORY, encoding="utf-8")
            (cogs / "site.py").write_text(
                'EmojiCog = make_stats_cog(cls_name="EmojiCog", group_name="emojis", '
                'group_description="Chat Emoji statistics", '
                'top15_description="Show top 15 most typed emojis in chat.")\n',
                encoding="utf-8",
            )
            by_category = gen.collect_commands(cogs)
        descriptions = {
            doc.name: doc.description for docs in by_category.values() for doc in docs
        }
        self.assertEqual(descriptions["/emojis top15"], "Show top 15 most typed emojis in chat.")

    def test_non_literal_name_argument_publishes_nothing(self) -> None:
        # If the group name is not spelled out at the call site there is no way to
        # know it, so publishing the factory's internal name would be a guess.
        names = self.names_for(
            'NAME = "emojis"\n'
            'EmojiCog = make_stats_cog(cls_name="EmojiCog", group_name=NAME, '
            'group_description="Chat", top15_description="Typed emojis.")\n'
        )
        self.assertEqual({n for n in names if n.startswith(("/emojis", "/stats_group"))}, set())


class CheckCommandReferenceTests(unittest.TestCase):
    def run_check(self, known: set[str], site_js: str, docs_js: str = "", index_html: str = "") -> sync.Report:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "commands-data.js").write_text(site_js, encoding="utf-8")
            (root / "docs-data.js").write_text(docs_js, encoding="utf-8")
            (root / "index.html").write_text(index_html, encoding="utf-8")
            report = sync.Report()
            with mock.patch.multiple(
                sync,
                COMMANDS_JS=root / "commands-data.js",
                DOCS_JS=root / "docs-data.js",
                INDEX_HTML=root / "index.html",
            ):
                sync.check_commands(known, report)
                sync.check_card_links(report)
        return report

    def test_missing_command_fails_the_check(self) -> None:
        report = self.run_check(
            known={"/create", "/event cancel"},
            site_js='const commandsData = [{ "name": "/create" }];',
        )
        self.assertEqual(report.failures, 1)
        self.assertIn("/event cancel", report.render())

    def test_matching_reference_passes(self) -> None:
        report = self.run_check(known={"/create"}, site_js='[{ "name": "/create" }];')
        self.assertEqual(report.failures, 0)

    def test_card_pointing_at_a_missing_guide_fails(self) -> None:
        report = self.run_check(
            known=set(),
            site_js="[];",
            docs_js='[{"id": "quickstart"}]',
            index_html='<article data-doc="calendar"></article>',
        )
        self.assertEqual(report.failures, 1)
        self.assertIn("calendar", report.render())

    def test_card_links_resolve_against_guide_ids(self) -> None:
        report = self.run_check(
            known=set(),
            site_js="[];",
            docs_js='[{"id": "events"}]',
            index_html='<article data-doc="events"></article>',
        )
        self.assertEqual(report.failures, 0)


class ChangeWindowTests(unittest.TestCase):
    def test_watermark_is_recorded_and_read_back(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "site_sync_state.json"
            repo = Path(tmp)
            with mock.patch.object(sync, "STATE_PATH", state):
                self.assertEqual(sync.read_state(), {})
                sync.write_state(repo, "abc1234")
                self.assertEqual(sync.read_state()["bot_sha"], "abc1234")

    def test_corrupt_state_file_does_not_crash(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "site_sync_state.json"
            state.write_text("{ not json", encoding="utf-8")
            with mock.patch.object(sync, "STATE_PATH", state):
                self.assertEqual(sync.read_state(), {})


if __name__ == "__main__":
    unittest.main(verbosity=2)
