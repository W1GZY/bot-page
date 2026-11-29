"""Fail when the navigation, the page set and the sitemap stop agreeing.

This directory is the whole site: the static pages served from its root.
Three things have to keep agreeing, and nothing ties them together. Every local
link has to point at a file that exists. Every page has to be reachable by
following links from the landing page. And every page has to be listed in
``sitemap.xml`` with a ``lastmod`` no older than the page itself.

Each is silent when it breaks. A renamed stylesheet leaves a link that 404s for
whoever clicks it; a page nothing links to is unreachable by crawl and by visitor
alike; and a stale date tells a search engine the page has not changed since.

``404.html`` is deliberately linked from nowhere and two pages are deliberately
outside the sitemap; both are named in ``NOT_LISTED`` and ``NOT_LINKED`` with the
reason, and an exemption no longer needed is reported rather than quietly kept.

The date half needs each page's last commit, so it reads git and reports that it
skipped rather than guessing when there is no history to read.
Run it as ``py bot-page/scripts/check_site_map.py``. Exits non-zero and lists every
problem, or 0 when the navigation, the pages and the sitemap agree.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

# The page a crawler and a visitor both arrive at, and the file the sitemap
# names it by when it lists the site root.
INDEX_PAGE = "index.html"
SITEMAP = "sitemap.xml"

# The file that says which host the site answers on. Every sitemap loc is an
# absolute URL under it, which is how a loc is matched back to a page.
HOST_FILE = "CNAME"

# Pages deliberately outside the sitemap, with the reason. Both carry
# `robots: noindex`, so an entry would ask a crawler for a page that declines
# to be indexed.
NOT_LISTED = {
    "404.html": "served on a miss, and marked noindex",
    "invite.html": "a redirect to the Discord authorisation URL, and marked noindex",
}

# Pages deliberately linked from nowhere. Everything else has to be reachable
# from the landing page.
NOT_LINKED = {
    "404.html": "served on a miss, so nothing links to it",
}

# The tag readers. A quoted value is consumed whole, so an attribute carrying
# the other kind of quote is not cut short.
_HREF = re.compile(r"""\bhref\s*=\s*(?:"(?P<double>[^"]*)"|'(?P<single>[^']*)')""", re.IGNORECASE)
_SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.\-]*:")
_URL_BLOCK = re.compile(r"<url>(?P<body>.*?)</url>", re.DOTALL | re.IGNORECASE)
_LOC = re.compile(r"<loc>(?P<value>.*?)</loc>", re.DOTALL | re.IGNORECASE)
_LASTMOD = re.compile(r"<lastmod>(?P<value>.*?)</lastmod>", re.DOTALL | re.IGNORECASE)


def _read(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def pages(site: Path) -> list[Path]:
    """Every page in the site, scratch output left out.

    A `.`-prefixed file is an artifact an editor here leaves behind rather than
    a page the site serves, so the sitemap is not asked about it.
    """
    return sorted(path for path in site.glob("*.html") if not path.name.startswith("."))


def local_target(reference: str) -> str | None:
    """The site file a link names, or None when it is not a local request.

    An absolute URL, an in-page fragment and a non-request scheme (mailto, data)
    are none of this gate's business. Everything else is a path in the site, and
    every page sits in the site's root, so a relative one needs no join.
    """
    ref = reference.strip()
    if not ref or ref.startswith(("#", "//")) or _SCHEME.match(ref):
        return None
    ref = ref.split("#", 1)[0].split("?", 1)[0]
    if ref.startswith("/"):
        ref = ref[1:]
    return ref or INDEX_PAGE


def page_links(page: Path) -> set[str] | None:
    """Every local file this page links to, or None when it cannot be read."""
    source = _read(page)
    if source is None:
        return None
    found = set()
    for match in _HREF.finditer(source):
        target = local_target(match.group("double") or match.group("single") or "")
        if target:
            found.add(target)
    return found


def link_findings(site: Path, page_paths: list[Path]) -> list[str]:
    """Every local link pointing at a file the site does not have."""
    findings: list[str] = []
    for page in page_paths:
        links = page_links(page)
        if links is None:
            findings.append(f"could not read {page.name}: its links were not checked")
            continue
        for target in sorted(links):
            if not (site / target).is_file():
                findings.append(
                    f"{page.name} links to '{target}', which is not in the site: "
                    "whoever follows it gets a 404"
                )
    return findings


def reachability_findings(site: Path, page_paths: list[Path]) -> list[str]:
    """Pages no chain of links reaches, walking outward from the landing page."""
    names = {page.name for page in page_paths}
    findings: list[str] = []
    if INDEX_PAGE not in names:
        return [f"the site has no {INDEX_PAGE}: there is nothing to start from"]

    graph: dict[str, set[str]] = {}
    for page in page_paths:
        links = page_links(page) or set()
        graph[page.name] = {target for target in links if target in names}

    reached: set[str] = set()
    queue = [INDEX_PAGE]
    while queue:
        name = queue.pop()
        if name in reached or name not in names:
            continue
        reached.add(name)
        queue.extend(sorted(graph.get(name, ())))

    for name in sorted(names - reached):
        if name in NOT_LINKED:
            continue
        findings.append(
            f"nothing links to {name}: it is reachable from neither the navigation "
            "nor any other page (link it, or add it to NOT_LINKED with the reason)"
        )
    for name in sorted(NOT_LINKED):
        if name in reached:
            findings.append(
                f"'{name}' is listed in NOT_LINKED, but a page links to it now: "
                "drop it from that list"
            )
    return findings


def site_base(site: Path) -> str | None:
    """The absolute prefix every sitemap loc shares, from the CNAME file."""
    host = (_read(site / HOST_FILE) or "").strip()
    return f"https://{host}/" if host else None


def loc_page(loc: str, base: str) -> str | None:
    """The page a sitemap loc names, or None when it is not under the site."""
    if not loc.startswith(base):
        return None
    return loc[len(base):] or INDEX_PAGE


def sitemap_entries(site: Path) -> list[tuple[str, str | None, int]] | None:
    """The (loc, lastmod, line) of every ``<url>`` entry, or None when unreadable."""
    source = _read(site / SITEMAP)
    if source is None:
        return None
    entries: list[tuple[str, str | None, int]] = []
    for block in _URL_BLOCK.finditer(source):
        body = block.group("body")
        loc = _LOC.search(body)
        lastmod = _LASTMOD.search(body)
        entries.append(
            (
                loc.group("value").strip() if loc else "",
                lastmod.group("value").strip() if lastmod else None,
                source.count("\n", 0, block.start()) + 1,
            )
        )
    return entries


def coverage_findings(
    page_paths: list[Path], entries: list[tuple[str, str | None, int]], base: str
) -> list[str]:
    """Where the sitemap and the page set disagree about what exists."""
    findings: list[str] = []
    names = {page.name for page in page_paths}
    listed: dict[str, int] = {}

    for loc, _lastmod, line in entries:
        name = loc_page(loc, base)
        if name is None:
            findings.append(
                f"{SITEMAP} line {line} lists '{loc}', which is not under {base}"
            )
        elif name not in names:
            findings.append(
                f"{SITEMAP} line {line} lists '{loc}', which names no page in the site"
            )
        elif name in listed:
            findings.append(
                f"{SITEMAP} lists {name} twice (lines {listed[name]} and {line})"
            )
        else:
            listed[name] = line

    for page in page_paths:
        if page.name in listed or page.name in NOT_LISTED:
            continue
        findings.append(
            f"{page.name} is not in {SITEMAP}: a crawler is never told the page "
            "exists (add a url entry, or list it in NOT_LISTED with the reason)"
        )
    for name in sorted(NOT_LISTED):
        if name in listed:
            findings.append(
                f"'{name}' is listed in NOT_LISTED, but {SITEMAP} lists it now: "
                "drop it from that list"
            )
    return findings


def lastmod_findings(
    entries: list[tuple[str, str | None, int]],
    base: str,
    names: set[str],
    changed: dict[str, date],
    today: date,
) -> list[str]:
    """Whether each listed page carries a date it has earned."""
    findings: list[str] = []
    for loc, value, line in entries:
        name = loc_page(loc, base)
        if name is None or name not in names:
            continue
        if not value:
            findings.append(f"{SITEMAP} line {line} gives {name} no lastmod")
            continue
        try:
            parsed = date.fromisoformat(value)
        except ValueError:
            findings.append(
                f"{SITEMAP} line {line} gives {name} a lastmod of '{value}', which "
                "is not a YYYY-MM-DD date"
            )
            continue
        if parsed > today:
            findings.append(
                f"{SITEMAP} line {line} gives {name} a lastmod of {value}, which is "
                "in the future"
            )
        lived = changed.get(name)
        if lived is not None and parsed < lived:
            findings.append(
                f"{SITEMAP} line {line} gives {name} a lastmod of {value}, but the "
                f"page last changed on {lived.isoformat()}: set it to that date or later"
            )
    return findings


def git(repo: Path, *args: str) -> str | None:
    """git's answer, or None when it cannot give one."""
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo), *args],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout.strip()


def history_gap(repo: Path) -> str | None:
    """Why page dates cannot be read from git here, or None when they can.

    A shallow clone is the case worth naming. Every page dates to the clone
    there, so a real lastmod would fail against a date that means nothing.
    """
    if git(repo, "rev-parse", "--is-inside-work-tree") != "true":
        return f"no git repository at {repo}"
    if git(repo, "rev-parse", "--is-shallow-repository") == "true":
        return "the checkout is shallow, so every page would date to the clone"
    return None


def commit_dates(repo: Path, page_paths: list[Path]) -> dict[str, date]:
    """The day each page last changed, from the last commit that touched it.

    A page with no commit yet carries no date to compare against, so it is left
    out rather than dated to today.
    """
    dates: dict[str, date] = {}
    for page in page_paths:
        raw = git(repo, "log", "-1", "--format=%cs", "--", page.name)
        if not raw:
            continue
        try:
            dates[page.name] = date.fromisoformat(raw.splitlines()[0])
        except ValueError:
            continue
    return dates


def check(site: Path, today: date | None = None) -> tuple[list[str], str | None]:
    """Findings for this checkout, and a note when the date rule was skipped."""
    today = today or date.today()
    page_paths = pages(site)
    findings = link_findings(site, page_paths) + reachability_findings(site, page_paths)

    entries = sitemap_entries(site)
    if entries is None:
        findings.append(f"could not read {SITEMAP}: nothing was checked against it")
        return findings, None
    if not entries:
        findings.append(f"{SITEMAP} has no url entries: no page is listed")
        return findings, None

    base = site_base(site)
    if base is None:
        findings.append(
            f"could not read the host from {HOST_FILE}: the {SITEMAP} entries were "
            "not matched to pages"
        )
        return findings, None

    names = {page.name for page in page_paths}
    findings += coverage_findings(page_paths, entries, base)

    gap = history_gap(site)
    if gap is not None:
        return findings, f"page dates were not checked: {gap}"
    findings += lastmod_findings(entries, base, names, commit_dates(site, page_paths), today)
    return findings, None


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
    findings, note = check(site)
    if note:
        print(f"site-map: skipped - {note}")

    if findings:
        for finding in findings:
            print(f"site-map: {finding}")
        print(f"site-map: {len(findings)} problem(s) found")
        return 1

    tail = "" if note else ", each with a date the page has earned"
    print(
        "site-map: OK - every local link resolves, every page is reachable from "
        f"{INDEX_PAGE}, and {SITEMAP} lists them all{tail}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
