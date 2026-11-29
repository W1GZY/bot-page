"""Keep the landing page's counts generated, not typed.

Numbers on the landing page describe the product rather than decorate it: how many
commands it takes, how many modules it ships, how many dashboard previews it shows
and how many Wizard101 tools are in the bundle. Left to hand-editing they drift
and nothing notices: the page claimed "47+ Modules" against a catalog of 35.

Every one has a real source: ``commands-data.js``, which
``generate_command_reference.py`` already regenerates from the bot's own
decorators; ``DEFAULT_MODULES`` in ``dashboardv2/core/modules.py``, the catalog the
dashboard renders and the module-catalog gate keeps in step with the bot; and the
page's own two lists, one per ``data-showcase`` tab and one per ``w101-tool-tag``.
A number this script cannot read is a failure, never a quiet skip.

The elements that display them carry ``data-site-stat="..."``, so the rewrite is
addressed by name rather than position, any element will do, and a count in a
sentence is written as a word. Running it writes them into ``index.html``;
``--check`` fails instead, which is how CI keeps them current.

    py scripts/generate_site_stats.py --check    # fail when the page is stale
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
SITE_ROOT = SCRIPTS_DIR.parent
DEFAULT_DASHBOARD = SITE_ROOT.parent / "dashboardv2"

INDEX_HTML = "index.html"
COMMANDS_JS = "commands-data.js"
MODULE_CATALOG = Path("core") / "modules.py"
CATALOG_KEY = "DEFAULT_MODULES"

# The names the page marks its generated numbers with, one per number this
# script knows how to compute.
COMMANDS_STAT = "commands"
MODULES_STAT = "modules"
PREVIEWS_STAT = "previews"
WIZARD_STAT = "wizard_tools"

# Counts written as words in page copy rather than digits on cards.
WORD_STATS = frozenset({PREVIEWS_STAT, WIZARD_STAT})

# Count both tabs and panels to detect showcase entries without matching panels.
_SHOWCASE_TAB = re.compile(r'\bdata-showcase="[A-Za-z0-9_-]+"')
_SHOWCASE_PANEL = 'class="showcase-panel'
_WIZARD_TOOL = '<span class="w101-tool-tag">'
_TAB_PANEL_SKEW = (
    "{page} has {tabs} showcase tab(s) and {panels} panel(s): a tab with no panel "
    "opens nothing, so the preview count cannot be trusted"
)
_NO_PREVIEWS = "no element in {page} carries data-showcase, so nothing counts the previews"
_NO_TOOLS = "no element in {page} carries w101-tool-tag, so nothing counts the tools"

# An element carrying one of those names, with its inner text in hand. The tag is
# captured so its own close matches, the text stops at the next tag, and any
# element will do: a count written into a sentence is generated like one in a card.
_STAT_ELEMENT = re.compile(
    r'(<([a-z]+)[^>]*\bdata-site-stat="([a-z_]+)"[^>]*>)([^<]*)(</\2>)'
)
_MISSING_MARKER = "no element in {page} carries data-site-stat=\"{name}\", so it has nowhere to land"
_UNKNOWN_MARKER = (
    "{page} shows a generated number under data-site-stat=\"{name}\", "
    "which nothing here computes"
)
_STALE = "{page}:{line} shows \"{shown}\" for {name}, the catalog says {wanted}"


def read_text(path: Path) -> str | None:
    """Read a file without translating its line endings, or ``None``."""
    try:
        with path.open("r", encoding="utf-8", newline="") as handle:
            return handle.read()
    except (OSError, UnicodeDecodeError):
        return None


def write_text(path: Path, text: str) -> bool:
    """Write a file back byte for byte, so the page's own line endings survive."""
    try:
        with path.open("w", encoding="utf-8", newline="") as handle:
            handle.write(text)
    except OSError:
        return False
    return True


def _dicts(node: object):
    """Every dict inside a nested structure of dicts and lists."""
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from _dicts(value)
    elif isinstance(node, list):
        for value in node:
            yield from _dicts(value)


def command_counts(reference_js: str) -> tuple[int, int] | None:
    """Every command the reference lists, and its top-level slash commands.

    The count is every entry, not only the names that start with a slash: the
    Commands tab renders all of them, so a card that dropped the right-click
    apps would disagree with the page it points at. The roots are the distinct
    slash names, so ``/help`` and ``/help setup`` are one command.

    The file is a JSON array behind a ``const`` line, so the brackets are peeled
    off and the rest parsed rather than matched: a description that happens to
    contain ``"name":`` would otherwise be counted as a command.
    """
    start = reference_js.find("[")
    end = reference_js.rfind("]")
    if start < 0 or end <= start:
        return None
    try:
        sections = json.loads(reference_js[start : end + 1])
    except json.JSONDecodeError:
        return None

    names = [entry["name"] for entry in _dicts(sections) if isinstance(entry.get("name"), str)]
    roots = {name.split()[0] for name in names if name.startswith("/")}
    if not names or not roots:
        return None
    return len(names), len(roots)


def catalog_modules(catalog_py: Path) -> list[str] | None:
    """The module keys the dashboard catalog defines, or ``None``.

    Read with ast rather than imported: the dashboard needs Flask and a live
    config to import, and a check that needs a working app is a check that stops
    running. The keys come back whole so a finding can name what it found.
    """
    source = read_text(catalog_py)
    if source is None:
        return None
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None

    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        if not any(isinstance(t, ast.Name) and t.id == CATALOG_KEY for t in node.targets):
            continue
        if isinstance(node.value, ast.Dict):
            return [
                key.value
                for key in node.value.keys
                if isinstance(key, ast.Constant) and isinstance(key.value, str)
            ]
        try:
            parsed = ast.literal_eval(node.value)
        except (ValueError, TypeError):
            return None
        return list(parsed) if isinstance(parsed, dict) else None
    return None


_ONES = (
    "Zero", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight",
    "Nine", "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen",
    "Sixteen", "Seventeen", "Eighteen", "Nineteen",
)
_TENS = ("", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety")


def spell(value: int) -> str:
    """A count as a word, for a sentence that spells it out, else its digits."""
    if not 0 <= value < 100:
        return str(value)
    if value < 20:
        return _ONES[value]
    tens, ones = divmod(value, 10)
    return _TENS[tens] + (f"-{_ONES[ones].lower()}" if ones else "")


def format_value(name: str, value: int) -> str:
    """How one marked number is written: a word in a sentence, digits in a card."""
    return spell(value) if name in WORD_STATS else str(value)


def page_counts(html: str) -> tuple[dict[str, int], list[str]]:
    """The counts the page states about its own contents, and what it could not.

    A preview is a showcase tab and a Wizard101 tool is a tag in the bundle's
    list, so both are read off the page rather than recalled. A list that has
    gone missing is a failure: counting nothing would write a zero onto the page.
    """
    tabs = len(_SHOWCASE_TAB.findall(html))
    panels = html.count(_SHOWCASE_PANEL)
    tools = html.count(_WIZARD_TOOL)

    findings: list[str] = []
    if tabs != panels:
        findings.append(_TAB_PANEL_SKEW.format(page=INDEX_HTML, tabs=tabs, panels=panels))
    if not tabs:
        findings.append(_NO_PREVIEWS.format(page=INDEX_HTML))
    if not tools:
        findings.append(_NO_TOOLS.format(page=INDEX_HTML))
    return {PREVIEWS_STAT: tabs, WIZARD_STAT: tools}, findings


def site_stats(site_dir: Path, dashboard_dir: Path) -> tuple[dict[str, int], list[str]]:
    """The numbers the page shows, plus whatever stopped one being read.

    The command count is the reference the Commands tab renders, so the card and
    the page it points at cannot disagree. The module count is the dashboard's
    own catalog, which the module-catalog gate keeps in step with the bot. The
    other two are the page's own lists, so a claim about what is on the page is
    read from the page.
    """
    values: dict[str, int] = {}
    findings: list[str] = []

    reference = read_text(site_dir / COMMANDS_JS)
    counts = command_counts(reference) if reference is not None else None
    if counts is None:
        findings.append(f"could not read a command list out of {COMMANDS_JS}")
    else:
        values[COMMANDS_STAT] = counts[0]

    keys = catalog_modules(dashboard_dir / MODULE_CATALOG)
    if not keys:
        findings.append(
            f"could not read {CATALOG_KEY} from {dashboard_dir / MODULE_CATALOG}"
        )
    else:
        values[MODULES_STAT] = len(keys)

    html = read_text(site_dir / INDEX_HTML)
    if html is None:
        findings.append(f"could not read {site_dir / INDEX_HTML}")
    else:
        page_values, page_findings = page_counts(html)
        values.update(page_values)
        findings.extend(page_findings)

    return values, findings


def shown_stats(html: str) -> dict[str, str]:
    """What the page currently shows for each marked number."""
    return {match[2]: match[3].strip() for match in _STAT_ELEMENT.findall(html)}


def apply_stats(html: str, values: dict[str, int]) -> tuple[str, list[str]]:
    """Rewrite every marked number, and report a marker with nothing behind it."""
    findings: list[str] = []
    seen: set[str] = set()

    def replace(match: re.Match) -> str:
        prefix, _tag, name, _current, suffix = match.groups()
        if name not in values:
            findings.append(_UNKNOWN_MARKER.format(page=INDEX_HTML, name=name))
            return match.group(0)
        seen.add(name)
        return f"{prefix}{format_value(name, values[name])}{suffix}"

    updated = _STAT_ELEMENT.sub(replace, html)
    for name in sorted(set(values) - seen):
        findings.append(_MISSING_MARKER.format(page=INDEX_HTML, name=name))
    return updated, findings


def stale_findings(html: str, values: dict[str, int]) -> list[str]:
    """One line per marked number the catalog disagrees with.

    Every element is checked rather than one per name: the command count is
    stated in the stat card and again in the Commands banner, and a check that
    read only one of the two would pass while the page disagreed with itself.
    """
    findings: list[str] = []
    for match in _STAT_ELEMENT.finditer(html):
        name = match.group(3)
        if name not in values:
            continue
        wanted = format_value(name, values[name])
        shown = match.group(4).strip()
        if shown != wanted:
            findings.append(
                _STALE.format(
                    page=INDEX_HTML,
                    line=html.count("\n", 0, match.start()) + 1,
                    shown=shown,
                    name=name,
                    wanted=wanted,
                )
            )
    return findings


def check(site_dir: Path, dashboard_dir: Path) -> list[str]:
    """Findings for the given trees, or an empty list when the page is current.

    A marker this script does not know about is a finding in both directions:
    the page carrying a number nothing computes, and a computed number with no
    element to land in.
    """
    html = read_text(site_dir / INDEX_HTML)
    if html is None:
        return [f"could not read {site_dir / INDEX_HTML}"]

    values, findings = site_stats(site_dir, dashboard_dir)
    if findings:
        return findings

    _updated, marker_findings = apply_stats(html, values)
    if marker_findings:
        return marker_findings
    return stale_findings(html, values)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="generate_site_stats",
        description=__doc__.splitlines()[0],
    )
    parser.add_argument(
        "--site",
        default=str(SITE_ROOT),
        help="path to the site directory (default: the tree this script lives in)",
    )
    parser.add_argument(
        "--dashboard",
        default=str(DEFAULT_DASHBOARD),
        help="path to the dashboard checkout (default: the sibling dashboardv2/)",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="fail instead of writing when the page is stale",
    )
    args = parser.parse_args(argv)

    site_dir = Path(args.site)
    dashboard_dir = Path(args.dashboard)
    if not (dashboard_dir / MODULE_CATALOG).exists():
        print(
            "site-stats: skipped - need the dashboardv2/ tree for the module "
            f"count (missing {dashboard_dir}); nothing was checked"
        )
        return 0

    html = read_text(site_dir / INDEX_HTML)
    if html is None:
        print(f"site-stats: could not read {site_dir / INDEX_HTML}", file=sys.stderr)
        return 2

    values, findings = site_stats(site_dir, dashboard_dir)
    updated, marker_findings = apply_stats(html, values)
    findings += marker_findings
    if findings:
        for finding in findings:
            print(f"site-stats: {finding}")
        print("site-stats: nothing was written")
        return 1

    summary = ", ".join(f"{name}={values[name]}" for name in sorted(values))
    if updated == html:
        print(f"site-stats: OK - {summary} (already current)")
        return 0

    if args.check:
        for finding in stale_findings(html, values):
            print(f"site-stats: {finding}")
        print("site-stats: run scripts/generate_site_stats.py to update the page")
        return 1

    if not write_text(site_dir / INDEX_HTML, updated):
        print(f"site-stats: could not write {site_dir / INDEX_HTML}", file=sys.stderr)
        return 2
    print(f"site-stats: wrote {summary} into {INDEX_HTML}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
