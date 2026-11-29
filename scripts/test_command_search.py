"""Tests for command-search.js, the plain-language layer over the command list.

The reference is generated from decorators, so its descriptions speak in the
bot's vocabulary: /log ignore_log_add says "Stop logging anything in a
channel", not "stop logging a channel". These tests pin the intent mapping and
the ordering that puts the command a reader meant above its neighbours, plus
the script wiring that makes both command pages load the module.

Run from bot-page or scripts/:

    py -m unittest discover -s scripts -p "test_command_search.py" -v
"""

import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
SITE_ROOT = SCRIPTS_DIR.parent

HARNESS = """
const fs = require('fs');
const vm = require('vm');
const path = require('path');
const root = process.env.COMMAND_SEARCH_ROOT;
const search = require(path.join(root, 'command-search.js'));
const context = vm.createContext({});
vm.runInContext(fs.readFileSync(path.join(root, 'commands-data.js'), 'utf8'), context);
const commandsDatabase = vm.runInContext('commandsDatabase', context);
const entries = search.prepare(commandsDatabase);
const queries = JSON.parse(process.env.COMMAND_SEARCH_QUERIES);
const highlightCases = [
    { text: '/log ignore_log_add', query: 'stop logging a channel' },
    { text: 'Stop logging anything in a channel.', query: 'stop logging a channel' },
    { text: 'Turn off logs', query: 'turn off logs' },
    { text: 'Nothing relevant here', query: 'ban a member' }
];
const output = {
    firstEntry: entries[0] ? entries[0].command.name : null,
    total: entries.length,
    results: queries.map(query => ({
        query,
        names: search.search(entries, query).results.map(result => result.entry.command.name)
    })),
    highlights: highlightCases.map(item => ({
        text: item.text,
        marks: search.matchRanges(item.text, item.query).map(range => item.text.slice(range.start, range.end))
    }))
};
process.stdout.write(JSON.stringify(output));
"""


def run_queries(queries):
    """Rank the real command dataset with the shipped module."""
    environment = dict(os.environ)
    environment["COMMAND_SEARCH_ROOT"] = str(SITE_ROOT)
    environment["COMMAND_SEARCH_QUERIES"] = json.dumps(queries)
    result = subprocess.run(
        ["node", "-e", HARNESS],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=environment,
        check=True,
    )
    return json.loads(result.stdout)


class IntentSearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if shutil.which("node") is None:
            raise unittest.SkipTest("node is required to exercise command-search.js")
        cls.data = run_queries([
            "stop logging a channel",
            "how do I stop logging in a channel",
            "disable logging for a channel",
            "turn off logs in a channel",
            "resume logging a channel",
            "ignore_log_add",
            "ban a member",
            "create a poll",
            "xylophone quantum",
            "",
        ])
        cls.ranked = {item["query"]: item for item in cls.data["results"]}

    def assert_first(self, query, command):
        names = self.ranked[query]["names"]
        self.assertTrue(names, f"no results for {query!r}")
        self.assertEqual(names[0], command, f"{query!r} ranked {names[:5]}")

    def test_stop_logging_intent_finds_the_ignore_command(self):
        for query in [
            "stop logging a channel",
            "how do I stop logging in a channel",
            "disable logging for a channel",
            "turn off logs in a channel",
        ]:
            self.assert_first(query, "/log ignore_log_add")

    def test_general_ignore_outranks_reaction_only_variant(self):
        names = self.ranked["stop logging a channel"]["names"]
        self.assertIn("/log ignore_reaction_add", names)
        self.assertLess(
            names.index("/log ignore_log_add"),
            names.index("/log ignore_reaction_add"),
        )

    def test_resume_intent_finds_the_unadd_command(self):
        self.assert_first("resume logging a channel", "/log ignore_log_unadd")

    def test_exact_name_still_wins(self):
        self.assert_first("ignore_log_add", "/log ignore_log_add")

    def test_plain_language_works_outside_logging(self):
        self.assert_first("ban a member", "/ban")
        self.assert_first("create a poll", "/poll create")

    def test_unknown_words_do_not_invent_matches(self):
        self.assertEqual(self.ranked["xylophone quantum"]["names"], [])

    def test_empty_query_keeps_the_generated_order(self):
        names = self.ranked[""]["names"]
        self.assertEqual(len(names), self.data["total"])
        self.assertEqual(names[0], self.data["firstEntry"])

    def test_matching_query_terms_are_returned_for_highlighting(self):
        highlights = {item["text"]: item["marks"] for item in self.data["highlights"]}
        self.assertEqual(
            highlights["/log ignore_log_add"],
            ["log", "ignore", "log"],
        )
        self.assertEqual(
            highlights["Stop logging anything in a channel."],
            ["Stop", "logging", "channel"],
        )
        self.assertEqual(highlights["Turn off logs"], ["Turn off", "logs"])
        self.assertEqual(highlights["Nothing relevant here"], [])


class PageWiringTests(unittest.TestCase):
    def test_both_command_pages_load_the_module_before_index_js(self):
        for page in ("commands.html", "index.html"):
            source = (SITE_ROOT / page).read_text(encoding="utf-8")
            module_at = source.find('src="command-search.js')
            index_at = source.find('src="index.js')
            self.assertNotEqual(module_at, -1, f"{page} does not load command-search.js")
            self.assertNotEqual(index_at, -1, f"{page} does not load index.js")
            self.assertLess(module_at, index_at, f"{page} runs index.js before the search module")


if __name__ == "__main__":
    unittest.main()
