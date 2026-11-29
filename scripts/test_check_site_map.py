"""Tests for scripts/check_site_map.py, the navigation and sitemap gate.

The site is a set of static pages in one directory, and three things have to keep
agreeing about that set with nothing tying them together: every local link
points at a file that exists, every page is reachable from the landing page, and
every page is in ``sitemap.xml`` with a ``lastmod`` the page has earned. All
three break silently - a 404 only for whoever clicks the link, an orphan page
only for a crawler, a stale date only to a search engine.

A gate is only worth running if it fails on the thing it names and stays quiet
on everything else, so both halves are pinned here. It **misses** nothing about
a link to a file that is gone, an orphan page, a page left out of the sitemap, a
loc naming a page that is not there or sitting under another host, a duplicate
entry, a missing or malformed or future or stale lastmod. It **cries wolf** on
the externals, fragments and in-page anchors every page legitimately carries, on
the two pages that are deliberately unlisted, on the page that is deliberately
linked from nowhere, and on the real repository.
Run it from the bot-page directory or from scripts/:

    py -m unittest discover -s scripts -p "test_check_site_map.py" -v
"""

import contextlib
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parent
SITE_ROOT = SCRIPTS_DIR.parent

sys.path.insert(0, str(SCRIPTS_DIR))

import check_site_map as gate  # noqa: E402

HOME = "https://sean.bot.nu/"
# The day the site last changed, so the real-site test is deterministic. A page
# that changes today moves this forward with it, along with its sitemap lastmod.
TODAY = date(2026, 10, 29)
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def page(title: str, body: str = "") -> str:
    """A minimal page, with whatever links the test wants in its body."""
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        "<head>\n"
        f"    <title>{title}</title>\n"
        "</head>\n"
        "<body>\n"
        f"{body}\n"
        "</body>\n"
        "</html>\n"
    )


def sitemap(entries: list[tuple[str, str]]) -> str:
    """A sitemap holding one url entry per (loc, lastmod) pair."""
    rows = "\n".join(
        f"  <url>\n    <loc>{loc}</loc>\n    <lastmod>{lastmod}</lastmod>\n  </url>"
        for loc, lastmod in entries
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{rows}\n"
        "</urlset>\n"
    )


def site_files(**overrides: str) -> dict[str, str]:
    """The smallest site that passes: two pages that link to each other, listed."""
    files = {
        "CNAME": "sean.bot.nu",
        "index.html": page("Home", '<a href="docs.html">Docs</a>'),
        "docs.html": page("Docs", '<a href="index.html">Home</a>'),
        "sitemap.xml": sitemap([(HOME, "2026-09-23"), (f"{HOME}docs.html", "2026-09-23")]),
    }
    files.update(overrides)
    return files


def build(files: dict[str, str], root: Path) -> None:
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


@contextlib.contextmanager
def no_history():
    """Run with the page dates stood down.

    A scratch directory is not guaranteed to be outside a repository, so the
    date rule is switched off explicitly rather than left to chance. What a
    checkout without history does is pinned by its own tests below.
    """
    with mock.patch.object(gate, "history_gap", return_value="no history here"):
        yield


def real_site(files: dict[str, str]) -> list[str]:
    """Findings from ``check`` for a site built in a scratch directory."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        build(files, root)
        with no_history():
            findings, _note = gate.check(root, today=TODAY)
        return findings


def entries_for(pairs: list[tuple[str, str | None]]) -> list[tuple[str, str | None, int]]:
    """Sitemap entries as the parser would hand them on, with fake line numbers."""
    return [(loc, lastmod, index + 2) for index, (loc, lastmod) in enumerate(pairs)]


class LocalTargetTest(unittest.TestCase):
    """Which references count as a file in the site."""

    def test_relative_name_is_local(self):
        self.assertEqual(gate.local_target("docs.html"), "docs.html")

    def test_root_relative_is_local(self):
        self.assertEqual(gate.local_target("/docs.html"), "docs.html")

    def test_asset_path_is_local(self):
        self.assertEqual(
            gate.local_target("assets/fonts/inter-latin.woff2"),
            "assets/fonts/inter-latin.woff2",
        )

    def test_bare_root_is_the_landing_page(self):
        self.assertEqual(gate.local_target("/"), gate.INDEX_PAGE)

    def test_fragment_alone_is_not_a_file(self):
        self.assertIsNone(gate.local_target("#docs"))

    def test_empty_is_not_a_file(self):
        self.assertIsNone(gate.local_target("   "))

    def test_external_url_is_left_alone(self):
        self.assertIsNone(gate.local_target("https://unpkg.com/@phosphor-icons/web"))

    def test_non_request_scheme_is_left_alone(self):
        self.assertIsNone(gate.local_target("mailto:someone@example.com"))

    def test_protocol_relative_url_is_left_alone(self):
        self.assertIsNone(gate.local_target("//cdn.example.com/style.css"))

    def test_fragment_is_dropped_from_a_file(self):
        self.assertEqual(gate.local_target("docs.html#top"), "docs.html")

    def test_query_is_dropped_from_a_file(self):
        self.assertEqual(gate.local_target("docs.html?tab=2"), "docs.html")


class LinkTest(unittest.TestCase):
    """Links that point at nothing, and the ones that are fine."""

    def test_link_to_a_missing_file_is_reported(self):
        findings = real_site(
            site_files(**{"index.html": page("Home", '<a href="gone.html">Gone</a>')})
        )
        self.assertTrue(any("gone.html" in finding for finding in findings), findings)

    def test_link_to_a_missing_asset_is_reported(self):
        findings = real_site(
            site_files(
                **{"docs.html": page("Docs", '<link rel="stylesheet" href="docs.css">')}
            )
        )
        self.assertTrue(any("docs.css" in finding for finding in findings), findings)

    def test_links_that_resolve_are_quiet(self):
        findings = real_site(
            site_files(
                **{
                    "index.html": page(
                        "Home",
                        '<a href="docs.html#top">Docs</a>\n'
                        '<a href="/docs.html">Docs</a>\n'
                        '<a href="#overview">Top</a>\n'
                        '<a href="https://unpkg.com">Icons</a>\n'
                        '<a href="mailto:someone@example.com">Mail</a>',
                    )
                }
            )
        )
        self.assertEqual(findings, [])

    def test_unreadable_page_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build(site_files(), root)
            (root / "broken.html").mkdir()
            with no_history():
                findings, _note = gate.check(root, today=TODAY)
        self.assertTrue(
            any("could not read broken.html" in finding for finding in findings), findings
        )


class ReachabilityTest(unittest.TestCase):
    """Pages a chain of links never arrives at."""

    def test_orphan_page_is_reported(self):
        findings = real_site(site_files(**{"lonely.html": page("Lonely")}))
        self.assertTrue(
            any("lonely.html" in finding and "nothing links" in finding for finding in findings),
            findings,
        )

    def test_reached_at_two_hops(self):
        findings = real_site(
            {
                **site_files(),
                "deep.html": page("Deep", '<a href="index.html">Home</a>'),
                "docs.html": page("Docs", '<a href="index.html">Home</a><a href="deep.html">D</a>'),
                "sitemap.xml": sitemap(
                    [
                        (HOME, "2026-09-23"),
                        (f"{HOME}docs.html", "2026-09-23"),
                        (f"{HOME}deep.html", "2026-09-23"),
                    ]
                ),
            }
        )
        self.assertEqual(findings, [])

    def test_exempt_page_is_not_reported(self):
        findings = real_site(
            {
                **site_files(),
                "404.html": page("Not found", '<a href="/">Home</a>'),
            }
        )
        self.assertEqual(findings, [])

    def test_exempt_page_that_is_linked_is_reported(self):
        findings = real_site(
            {
                **site_files(),
                "404.html": page("Not found", '<a href="/">Home</a>'),
                "docs.html": page("Docs", '<a href="index.html">Home</a><a href="404.html">X</a>'),
            }
        )
        self.assertTrue(
            any("NOT_LINKED" in finding and "404.html" in finding for finding in findings),
            findings,
        )

    def test_site_without_a_landing_page_is_reported(self):
        findings = real_site(
            {
                "CNAME": "sean.bot.nu",
                "docs.html": page("Docs"),
                "sitemap.xml": sitemap([(f"{HOME}docs.html", "2026-09-23")]),
            }
        )
        self.assertTrue(any("no index.html" in finding for finding in findings), findings)


class CoverageTest(unittest.TestCase):
    """What the sitemap says exists against what does."""

    def pages(self, *names: str) -> list[Path]:
        return [Path(name) for name in names]

    def test_page_missing_from_the_sitemap_is_reported(self):
        findings = gate.coverage_findings(
            self.pages("index.html", "docs.html", "setup.html"),
            entries_for([(HOME, "2026-09-23"), (f"{HOME}docs.html", "2026-09-23")]),
            HOME,
        )
        self.assertEqual(len(findings), 1)
        self.assertIn("setup.html", findings[0])

    def test_deliberately_unlisted_pages_are_quiet(self):
        findings = gate.coverage_findings(
            self.pages("index.html", "404.html", "invite.html"),
            entries_for([(HOME, "2026-09-23")]),
            HOME,
        )
        self.assertEqual(findings, [])

    def test_loc_naming_no_page_is_reported(self):
        findings = gate.coverage_findings(
            self.pages("index.html"),
            entries_for([(HOME, "2026-09-23"), (f"{HOME}gone.html", "2026-09-23")]),
            HOME,
        )
        self.assertTrue(any("names no page" in finding for finding in findings), findings)

    def test_loc_under_another_host_is_reported(self):
        findings = gate.coverage_findings(
            self.pages("index.html"),
            entries_for([(HOME, "2026-09-23"), ("https://example.com/", "2026-09-23")]),
            HOME,
        )
        self.assertTrue(any("not under" in finding for finding in findings), findings)

    def test_duplicate_listing_is_reported(self):
        findings = gate.coverage_findings(
            self.pages("index.html", "docs.html"),
            entries_for(
                [
                    (HOME, "2026-09-23"),
                    (f"{HOME}docs.html", "2026-09-23"),
                    (f"{HOME}docs.html", "2026-09-23"),
                ]
            ),
            HOME,
        )
        self.assertTrue(any("twice" in finding for finding in findings), findings)

    def test_stale_exemption_is_reported(self):
        findings = gate.coverage_findings(
            self.pages("index.html", "404.html"),
            entries_for([(HOME, "2026-09-23"), (f"{HOME}404.html", "2026-09-23")]),
            HOME,
        )
        self.assertTrue(any("NOT_LISTED" in finding for finding in findings), findings)

    def test_root_stands_for_the_landing_page(self):
        findings = gate.coverage_findings(
            self.pages("index.html"), entries_for([(HOME, "2026-09-23")]), HOME
        )
        self.assertEqual(findings, [])


class LastmodTest(unittest.TestCase):
    """Whether a listed page carries a date it has earned."""

    def names(self) -> set[str]:
        return {"index.html", "docs.html"}

    def test_missing_lastmod_is_reported(self):
        findings = gate.lastmod_findings(
            entries_for([(HOME, None)]), HOME, self.names(), {}, TODAY
        )
        self.assertTrue(any("no lastmod" in finding for finding in findings), findings)

    def test_malformed_lastmod_is_reported(self):
        findings = gate.lastmod_findings(
            entries_for([(HOME, "23/09/2026")]), HOME, self.names(), {}, TODAY
        )
        self.assertTrue(any("not a YYYY-MM-DD date" in finding for finding in findings), findings)

    def test_future_lastmod_is_reported(self):
        findings = gate.lastmod_findings(
            entries_for([(HOME, TOMORROW)]), HOME, self.names(), {}, TODAY
        )
        self.assertTrue(any("in the future" in finding for finding in findings), findings)

    def test_stale_lastmod_is_reported(self):
        findings = gate.lastmod_findings(
            entries_for([(HOME, "2026-09-12")]),
            HOME,
            self.names(),
            {"index.html": date(2026, 9, 22)},
            TODAY,
        )
        self.assertEqual(len(findings), 1)
        self.assertIn("2026-09-22", findings[0])

    def test_date_matching_the_change_is_quiet(self):
        findings = gate.lastmod_findings(
            entries_for([(HOME, "2026-09-23")]),
            HOME,
            self.names(),
            {"index.html": date(2026, 9, 23)},
            TODAY,
        )
        self.assertEqual(findings, [])

    def test_page_with_no_commit_yet_is_quiet(self):
        findings = gate.lastmod_findings(
            entries_for([(HOME, "2026-09-23")]), HOME, self.names(), {}, TODAY
        )
        self.assertEqual(findings, [])

    def test_page_the_entry_does_not_name_is_skipped(self):
        findings = gate.lastmod_findings(
            entries_for([(f"{HOME}gone.html", None)]), HOME, self.names(), {}, TODAY
        )
        self.assertEqual(findings, [])


class SkipTest(unittest.TestCase):
    """The date rule stands down when there is no history to read."""

    def test_history_gap_names_a_repository_that_is_not_there(self):
        gap = gate.history_gap(SITE_ROOT / "definitely-not-a-checkout")
        self.assertIsNotNone(gap)
        self.assertIn("no git repository", gap or "")

    def test_skipped_dates_are_reported_as_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build(site_files(), root)
            with no_history():
                findings, note = gate.check(root, today=TODAY)
        self.assertEqual(findings, [])
        self.assertIn("page dates were not checked", note or "")

    def test_a_tidy_site_passes(self):
        self.assertEqual(real_site(site_files()), [])

    def test_unreadable_sitemap_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build({"CNAME": "sean.bot.nu", "index.html": page("Home")}, root)
            with no_history():
                findings, _note = gate.check(root, today=TODAY)
        self.assertTrue(
            any("could not read sitemap.xml" in finding for finding in findings), findings
        )

    def test_empty_sitemap_is_reported(self):
        findings = real_site(site_files(**{"sitemap.xml": sitemap([])}))
        self.assertTrue(any("no url entries" in finding for finding in findings), findings)

    def test_missing_host_is_reported(self):
        findings = real_site(
            {
                "index.html": page("Home"),
                "sitemap.xml": sitemap([(HOME, "2026-09-23")]),
            }
        )
        self.assertTrue(any("could not read the host" in finding for finding in findings), findings)


class RealSiteTest(unittest.TestCase):
    """The repository this gate guards, scanned end to end.

    The date rule reads the last commit of each page, so these two tests go on
    passing only while each page's lastmod keeps up with the page. A failure
    here is the gate working: bump that page's lastmod in the same commit that
    changed it.
    """

    def test_the_real_site_satisfies_the_gate(self):
        # The real repo is judged against the real calendar date: a pinned date
        # goes stale and reports every page that changed since as "in the future".
        findings, _note = gate.check(SITE_ROOT, today=date.today())
        self.assertEqual(findings, [])

    def test_every_exemption_names_a_real_page(self):
        names = {path.name for path in gate.pages(SITE_ROOT)}
        self.assertLessEqual(set(gate.NOT_LISTED), names)
        self.assertLessEqual(set(gate.NOT_LINKED), names)


if __name__ == "__main__":
    unittest.main()
