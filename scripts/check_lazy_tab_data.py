"""Fail if a page breaks the arrangement that keeps the two tab datasets lazy.

The landing page renders the guides and the command reference as tabs, so
``docs-data.js`` (~210 KB) and ``commands-data.js`` (~100 KB) are not fetched
until a tab is opened: ``index.js`` injects the script on demand, and starts it
early on intent read from a ``data-tab`` attribute. That is cheap to undo by
accident, and every way of undoing it is silent - the same tag every other page
uses, a control that still works but pays full price, a tag order that only
breaks on the two pages nobody opens locally.

So five things are pinned. A dataset may only be downloaded by the one page it
belongs to, in a script tag or a preload. That page must go on downloading it
before ``index.js`` runs, by execution order rather than document order. The
loader's table in ``index.js`` must still name both datasets, each probed by the
global its file declares. Every control that opens a tab must name that tab in
``data-tab``, and every ``data-tab`` must name a view the page has.

Run it as ``py bot-page/scripts/check_lazy_tab_data.py``. Exits non-zero and
lists every problem, or 0 when the site is arranged as intended.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

# Each dataset belongs to exactly one page: the page whose single tab renders it.
# index.html renders both, but behind tabs, so it may list neither.
DATASET_PAGES = {
    "docs-data.js": "docs.html",
    "commands-data.js": "commands.html",
}

INDEX_JS = "index.js"

# The loader's table, and the indentation that closes it. The table is read as
# text rather than executed, so this gate needs no browser.
LOADER_TABLE_MARKER = "const tabDataSources = {"
LOADER_TABLE_END = "\n    };"

# Quoted attribute values are consumed whole, because an inline handler can
# carry a `>` of its own (`()=>activateDoc(...)`) and cutting the tag there would
# lose every attribute after it.
_ANY_TAG = re.compile(r"<([a-zA-Z][\w-]*)((?:\"[^\"]*\"|'[^']*'|[^>\"'])*)>")
_ATTR = re.compile(r"([A-Za-z][A-Za-z0-9-]*)\s*=\s*\"([^\"]*)\"")
_FLAG = re.compile(r"(?<![\w-])(defer|async)(?![\w-])")
_FETCHING_RELS = frozenset({"preload", "modulepreload"})
_LOADER_ENTRY = re.compile(
    r"\{\s*src:\s*'([^']+)',\s*loaded:\s*([A-Za-z_$][\w$]*)\s*\}"
)
_DECLARED_GLOBAL = re.compile(r"^const\s+([A-Za-z_$][\w$]*)\s*=", re.MULTILINE)
_TESTED_GLOBAL = re.compile(r"typeof\s+([A-Za-z_$][\w$]*)\s*!==")
_SWITCH_TAB = re.compile(r"switchTab\(\s*'([A-Za-z0-9_]+)'")
_DATA_TAB = re.compile(r"data-tab=\"([^\"]*)\"")
_VIEW_ID = re.compile(r"id=\"view-([A-Za-z0-9_-]*)\"")


def _read(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def _plain_name(reference: str) -> str:
    """The file a src or href points at, without any query or fragment."""
    return reference.split("?")[0].split("#")[0].rsplit("/", 1)[-1]


def _tags(source: str) -> list[tuple[str, str]]:
    """Every start tag in the document, as (lowercase name, attributes)."""
    return [(name.lower(), attributes) for name, attributes in _ANY_TAG.findall(source)]


def page_dataset_refs(page: Path) -> set[str] | None:
    """Every dataset this page would download, from script srcs and preloads.

    Both count, because a preload fetches the file just as eagerly as a script
    tag while being even easier to mistake for tidying up.
    """
    source = _read(page)
    if source is None:
        return None
    found: set[str] = set()
    for name, attributes in _tags(source):
        attrs = {key.lower(): value for key, value in _ATTR.findall(attributes)}
        if name == "script":
            reference = attrs.get("src")
        elif name == "link" and attrs.get("rel", "").lower() in _FETCHING_RELS:
            reference = attrs.get("href")
        else:
            continue
        if reference and _plain_name(reference) in DATASET_PAGES:
            found.add(_plain_name(reference))
    return found


def script_refs(page: Path) -> list[tuple[str, bool, bool]] | None:
    """Each external script as (file, deferred, asynchronous), in document order."""
    source = _read(page)
    if source is None:
        return None
    refs: list[tuple[str, bool, bool]] = []
    for name, attributes in _tags(source):
        if name != "script":
            continue
        attrs = {key.lower(): value for key, value in _ATTR.findall(attributes)}
        reference = attrs.get("src")
        if not reference:
            continue
        flags = set(_FLAG.findall(attributes))
        refs.append((_plain_name(reference), "defer" in flags, "async" in flags))
    return refs


def execution_order(page: Path) -> list[str] | None:
    """Script files in the order the browser runs them.

    Plain scripts run in document order while the page is parsed and deferred
    ones run after that, so a deferred file runs after every plain one however
    early it appears. Comparing document positions instead would pass an order
    that leaves the dataset undefined when index.js builds the tab.
    """
    refs = script_refs(page)
    if refs is None:
        return None
    plain = [name for name, defer, asynchronous in refs if not defer and not asynchronous]
    delayed = [name for name, defer, asynchronous in refs if defer and not asynchronous]
    return plain + delayed


def declared_globals(dataset: Path) -> set[str] | None:
    """The top-level globals a generated dataset file declares."""
    source = _read(dataset)
    if source is None:
        return None
    return set(_DECLARED_GLOBAL.findall(source)) or None


def loader_entries(index_js: Path) -> list[tuple[str, str]] | None:
    """The (dataset file, probe function) pairs in index.js's loader table.

    The file a src names, not the reference: ``version_assets.py`` stamps it with
    its own hash, so the entry reads ``docs-data.js?v=<hash>`` in the tree. This
    gate is about which file is fetched and by whom, so the query comes off here
    the same way it comes off a script tag's src.
    """
    source = _read(index_js)
    if source is None:
        return None
    start = source.find(LOADER_TABLE_MARKER)
    if start < 0:
        return None
    end = source.find(LOADER_TABLE_END, start)
    if end < 0:
        return None
    return [
        (_plain_name(dataset), probe)
        for dataset, probe in _LOADER_ENTRY.findall(source[start:end])
    ]


def tested_globals(index_js: Path, probe: str) -> set[str] | None:
    """The globals a named ``loaded:`` probe tests."""
    source = _read(index_js)
    if source is None:
        return None
    start = source.find(f"function {probe}(")
    if start < 0:
        return None
    end = source.find("\n    }", start)
    body = source[start:end if end > start else start + 400]
    return set(_TESTED_GLOBAL.findall(body)) or None


def page_findings(site: Path) -> list[str]:
    """Every dataset a page downloads early, or fails to download at all."""
    findings: list[str] = []
    seen: dict[str, set[str]] = {}

    for page in sorted(site.glob("*.html")):
        found = page_dataset_refs(page)
        if found is None:
            continue
        seen[page.name] = found
        for dataset, owner in sorted(DATASET_PAGES.items()):
            if dataset in found and page.name != owner:
                findings.append(
                    f"{page.name} downloads {dataset} on every visit, before any "
                    f"tab is opened: the tab belongs to {owner}, and {INDEX_JS} is "
                    "meant to fetch that file when the tab is opened"
                )

    for dataset, owner in sorted(DATASET_PAGES.items()):
        if owner in seen and dataset not in seen[owner]:
            findings.append(
                f"{owner} no longer downloads {dataset}: {INDEX_JS} builds that "
                "page on load without waiting for a fetch, so it would build "
                "against a global that is not there"
            )
    return findings


def order_findings(site: Path) -> list[str]:
    """Whether each owner page runs its dataset before it runs index.js."""
    findings: list[str] = []

    for dataset, owner in sorted(DATASET_PAGES.items()):
        page = site / owner
        refs = script_refs(page)
        if refs is None:
            continue

        for name, _defer, asynchronous in refs:
            if name in (dataset, INDEX_JS) and asynchronous:
                findings.append(
                    f"{owner} loads {name} with async, which lets it run at any "
                    "point: the dataset has to be defined before index.js builds "
                    "that page's single tab"
                )

        order = execution_order(page) or []
        if dataset not in order or INDEX_JS not in order:
            continue
        if order.index(dataset) > order.index(INDEX_JS):
            findings.append(
                f"{owner} runs {INDEX_JS} before {dataset}: index.js builds that "
                "page's single tab on load without waiting for a fetch, so it "
                "would build against a global that is not there yet"
            )
    return findings


def loader_findings(site: Path) -> list[str]:
    """Every way the lazy loader in index.js has stopped doing its job."""
    index_js = site / INDEX_JS
    entries = loader_entries(index_js)
    if entries is None:
        return [
            f"could not find the lazy loader table ({LOADER_TABLE_MARKER}) in "
            f"{INDEX_JS}: nothing was checked for it, and a landing page with no "
            "dataset tags would open both tabs empty"
        ]

    findings: list[str] = []
    listed = {dataset for dataset, _ in entries}
    for dataset in sorted(DATASET_PAGES):
        if dataset not in listed:
            findings.append(
                f"{INDEX_JS} never fetches {dataset}: its tab would open empty, "
                "because no page lists the file either"
            )

    for dataset, probe in entries:
        declared = declared_globals(site / dataset)
        if not declared:
            findings.append(f"could not read the global {dataset} declares")
            continue
        tested = tested_globals(index_js, probe)
        if not tested:
            findings.append(
                f"could not read what the {dataset} probe '{probe}' tests"
            )
            continue
        if not tested & declared:
            findings.append(
                f"the {dataset} probe '{probe}' tests {sorted(tested)}, but "
                f"{dataset} declares {sorted(declared)}: the tab would take its "
                "data for already loaded and never fetch the file"
            )
    return findings


def opener_findings(site: Path) -> list[str]:
    """Whether the controls that open a tab are wired the way intent reads them.

    The prefetch finds its tab in ``data-tab``, so a control without one opens
    the tab and drops the head start, and a control naming a different tab warms
    the wrong file. Both are invisible on the page.
    """
    findings: list[str] = []

    for page in sorted(site.glob("*.html")):
        source = _read(page)
        if source is None:
            continue

        views = set(_VIEW_ID.findall(source))
        for value in _DATA_TAB.findall(source):
            if value not in views:
                findings.append(
                    f"{page.name} carries data-tab=\"{value}\", which names no "
                    "view on the page: switchTab would hide every view and leave "
                    "it blank"
                )

        for name, attributes in _tags(source):
            for tab in _SWITCH_TAB.findall(attributes):
                data_tabs = _DATA_TAB.findall(attributes)
                if not data_tabs:
                    findings.append(
                        f"{page.name}'s <{name}> opens the {tab} tab inline but "
                        "carries no data-tab: the dataset prefetch reads intent "
                        "from that attribute, so the tab loses its head start"
                    )
                elif tab not in data_tabs:
                    findings.append(
                        f"{page.name}'s <{name}> opens the {tab} tab but carries "
                        f"data-tab=\"{data_tabs[0]}\": the prefetch would warm "
                        "the wrong dataset"
                    )
    return findings


def check(site: Path) -> list[str]:
    """Every finding for this checkout, grouped by what it is about."""
    return (
        page_findings(site)
        + order_findings(site)
        + loader_findings(site)
        + opener_findings(site)
    )


def main(argv: list[str] | None = None) -> int:
    script = Path(__file__).resolve()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--site",
        default=str(script.parent.parent),
        help="path to the site checkout (default: this repo)",
    )
    args = parser.parse_args(argv)

    site = Path(args.site)
    findings = check(site)
    if findings:
        for finding in findings:
            print(f"lazy-tab-data: {finding}")
        print(f"lazy-tab-data: {len(findings)} problem(s) found")
        return 1

    owners = ", ".join(sorted(DATASET_PAGES.values()))
    print(
        "lazy-tab-data: OK - neither dataset is downloaded before its tab is "
        f"opened, {owners} run theirs first, and every tab opener names its tab"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
