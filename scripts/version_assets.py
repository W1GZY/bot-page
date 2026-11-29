"""Version the site's asset references, so a cached copy cannot disagree.

A stylesheet, a screenshot and a font each keep their URL for ever, so a browser
may answer with the copy it already holds. GitHub Pages allows ten minutes of
that, which is long enough for a replaced file to sit behind a page that changed
a moment ago: new markup meets last week's rules, a new screenshot is never
shown, and nothing raises. The page still loads, so the symptom is only something
on screen looking wrong.

The cure is to change the URL when the file changes. Every local reference
carries the first eight hex digits of its own file's SHA-256, read from the tree,
so the URL moves when the file moves and at no other time. The references are
stamped inwards out: a font inside the stylesheet that declares it, a dataset
inside the loader in index.js, and then the pages that name any of them.

Only a file this site serves is managed, and only a type a browser holds on to;
anything else local is reported rather than left quietly unversioned.

Run it as ``py bot-page/scripts/version_assets.py`` to stamp the site, or with
``--check`` to fail on a reference that does not carry its file's hash.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path
from typing import NamedTuple

SCRIPTS_DIR = Path(__file__).resolve().parent
SITE_ROOT = SCRIPTS_DIR.parent

VERSION_PARAM = "v"
DIGEST_LENGTH = 8
CNAME = "CNAME"

# A reference this script versions: a file a browser holds on to by URL, where a
# replacement at the same URL may never be seen.
ASSET_SUFFIXES = frozenset(
    {
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".webp",
        ".avif",
        ".svg",
        ".ico",
        ".woff2",
        ".woff",
        ".ttf",
        ".otf",
        ".pdf",
    }
)

# A reference this script leaves alone on purpose: a page is a page, not an
# asset, and a link to one is not a fetch a browser caches.
PAGE_SUFFIXES = frozenset({".html", ".htm"})

# A script is versioned like an asset. It is also the one kind of file that
# pulls in files no page names: index.js builds the dataset loader from its own
# table, so the src it injects is a string in a script and nowhere else.
SCRIPT_SUFFIXES = frozenset({".js", ".mjs"})

# A stylesheet is versioned where a page links it, from the text this run stamps,
# rather than from the bytes on disk: a font change has to move the stylesheet
# before the page that links it can move.
STYLESHEET_SUFFIX = ".css"

# Suffixes whose line endings a checkout may convert. A PNG never is, and is
# hashed as it lies.
TEXT_SUFFIXES = frozenset({".css", ".html", ".htm", ".js", ".mjs", ".svg", ".txt"})

# The attributes a page fetches a file with. Which one it is does not decide
# anything: the suffix does, so an anchor to another page and a script tag fall
# out on their own.
RESOURCE_ATTRIBUTES = ("src", "data-src", "srcset", "content", "href")

# A reference in one of these is expected to name an asset, so a type this script
# does not version is reported rather than skipped. The hrefs are left out: an
# href may point at a page, a download or a fragment, and a meta content carries
# prose and numbers as often as it carries an image.
ASSET_ATTRIBUTES = ("src", "data-src", "srcset")

_TAG = re.compile(r"<([a-zA-Z][\w-]*)((?:[^>\"']|\"[^\"]*\"|'[^']*')*)>")
_TAG_ATTRIBUTE = re.compile(
    r"""([A-Za-z_:][-A-Za-z0-9_:.]*)\s*=\s*(?:"([^"]*)"|'([^']*)')"""
)
_URL_FUNCTION = re.compile(
    r"""url\(\s*(?P<quote>['"]?)(?P<target>[^'")]+)(?P=quote)\s*\)""", re.IGNORECASE
)
_STRING_LITERAL = re.compile(r"""(['"])([^'"\n]*)\1""")
_OWN_HOST = re.compile(r"(?i)^https?://([^/]+)(/.*)?$")

# The only query a reference may carry. A reference that grows a second parameter
# is reported rather than quietly rewritten, because dropping it would change
# what the page asks for.
_MANAGED_QUERY = re.compile(rf"^[?]{VERSION_PARAM}=[0-9a-f]{{{DIGEST_LENGTH}}}$")

_MISSING = "{where}:{line} references {href}, which is not in this site, so it has no hash"
_UNKNOWN = "{where}:{line} references {href}, a {suffix} file this script does not version"
_UNMANAGED = "{where}:{line} references {href}; a reference carries only ?{param}=<hash>"
_STALE = "{where}:{line} references {href}, but {name} hashes to {digest}"
_IMPORT = "{where}:{line} pulls in {href}; a stylesheet is stamped where a page links it"
_OK = "asset-versions: OK - every local asset reference carries its file's hash"


class Stamped(NamedTuple):
    """What a reference should say, and anything that stopped it saying it."""

    value: str
    problems: list[str]
    stale: list[str]


def read_text(path: Path) -> str | None:
    """Read a file without translating its line endings, or ``None``."""
    try:
        with path.open("r", encoding="utf-8", newline="") as handle:
            return handle.read()
    except (OSError, UnicodeDecodeError):
        return None


def write_text(path: Path, text: str) -> bool:
    """Write a file back byte for byte, so its own line endings survive."""
    try:
        with path.open("w", encoding="utf-8", newline="") as handle:
            handle.write(text)
    except OSError:
        return False
    return True


def digest(path: Path) -> str | None:
    """The first characters of a file's SHA-256, or ``None`` if it is unreadable.

    Line endings are normalised for a file type a checkout may convert, so a
    checkout on Windows and one on Linux agree. Otherwise the same stylesheet
    would need a restamp on the machine that did not change it, and a file nobody
    touched would fail CI. A PNG is never converted, and is hashed as it lies.
    """
    try:
        data = path.read_bytes()
    except OSError:
        return None
    return digest_text(data, path.suffix)


def digest_text(data: bytes | str, suffix: str) -> str:
    """The hash of a file's content, normalised if this type may be converted."""
    raw = data.encode("utf-8") if isinstance(data, str) else data
    if suffix.lower() in TEXT_SUFFIXES:
        raw = raw.replace(b"\r\n", b"\n")
    return hashlib.sha256(raw).hexdigest()[:DIGEST_LENGTH]


def site_host(site_dir: Path) -> str | None:
    """The host this site answers on, read from its CNAME, or ``None``.

    Read rather than written down, so the one place the domain is named stays the
    one place it is named.
    """
    text = read_text(site_dir / CNAME)
    if text is None:
        return None
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return lines[0] if lines else None


def pages(site_dir: Path) -> list[Path]:
    """The site's own pages: an ``.html`` file that is not a hidden scratch copy.

    ``scripts/check_site_map.py`` reads the page set the same way, so the two
    gates agree on what ships and a local preview file is not asked to carry a
    version nobody deployed.
    """
    return sorted(
        path for path in site_dir.glob("*.html") if not path.name.startswith(".")
    )


def stylesheets(site_dir: Path) -> list[Path]:
    """The site's own stylesheets, read the same way as its pages."""
    return sorted(
        path for path in site_dir.glob("*.css") if not path.name.startswith(".")
    )


def scripts(site_dir: Path) -> list[Path]:
    """The site's own scripts, read the same way as its pages."""
    return sorted(
        path for path in site_dir.glob("*.js") if not path.name.startswith(".")
    )


def reference_parts(value: str) -> tuple[str, str, str]:
    """A reference as its bare path, its query and its fragment."""
    before, mark, fragment = value.partition("#")
    base, _mark, query = before.partition("?")
    return base, query, fragment if mark else ""


def local_file(base: str, site_dir: Path, host: str | None) -> Path | None:
    """The file a reference names, if this site serves it, else ``None``."""
    if not base or base.startswith(("#", "/?")):
        return None
    if base.lower().startswith(("data:", "mailto:", "blob:", "//")):
        return None
    match = _OWN_HOST.match(base)
    if match:
        if not host or match.group(1).lower() != host.lower():
            return None
        path = match.group(2) or "/"
    elif base.startswith("/"):
        path = base
    else:
        path = f"/{base}"
    return site_dir / path.lstrip("/")


def version_of(path: Path, cache: dict[Path, str | None]) -> str | None:
    """The hash a reference to this file should carry, remembered per run."""
    key = path.resolve()
    if key not in cache:
        cache[key] = digest(path)
    return cache[key]


def stamp_reference(
    value: str,
    site_dir: Path,
    host: str | None,
    where: str,
    line: int,
    cache: dict[Path, str | None],
    *,
    from_page: bool,
    report: bool,
) -> Stamped:
    """One reference stamped with the hash of the file it names.

    ``from_page`` allows a stylesheet suffix, because that is the only place one
    is pulled in from. ``report`` raises a local reference of a type this script
    does not version, which is how a new file type is noticed rather than left
    quietly cached for ever.
    """
    base, query, fragment = reference_parts(value)
    target = local_file(base, site_dir, host)
    if target is None:
        return Stamped(value, [], [])

    suffix = target.suffix.lower()
    if suffix in PAGE_SUFFIXES:
        return Stamped(value, [], [])
    if suffix not in ASSET_SUFFIXES and suffix not in SCRIPT_SUFFIXES:
        if suffix != STYLESHEET_SUFFIX:
            if not report:
                return Stamped(value, [], [])
            return Stamped(
                value,
                [
                    _UNKNOWN.format(
                        where=where, line=line, href=value, suffix=suffix or "no"
                    )
                ],
                [],
            )
        if not from_page:
            return Stamped(
                value, [_IMPORT.format(where=where, line=line, href=value)], []
            )

    if not target.is_file():
        return Stamped(value, [_MISSING.format(where=where, line=line, href=value)], [])
    if query and not _MANAGED_QUERY.match(f"?{query}"):
        return Stamped(
            value,
            [
                _UNMANAGED.format(
                    where=where, line=line, href=value, param=VERSION_PARAM
                )
            ],
            [],
        )

    marker = version_of(target, cache)
    if marker is None:
        return Stamped(value, [_MISSING.format(where=where, line=line, href=value)], [])

    stamped = f"{base}?{VERSION_PARAM}={marker}" + (f"#{fragment}" if fragment else "")
    if stamped == value:
        return Stamped(value, [], [])
    return Stamped(
        stamped,
        [],
        [
            _STALE.format(
                where=where,
                line=line,
                href=value,
                name=base,
                digest=f"{VERSION_PARAM}={marker}",
            )
        ],
    )


def _tag_attributes(tag: str) -> dict[str, str]:
    """A tag's attributes by lowercased name, with their quotes removed."""
    found: dict[str, str] = {}
    for name, double, single in _TAG_ATTRIBUTE.findall(tag):
        found[name.lower()] = double if double else single
    return found


def stamp_srcset(
    value: str,
    site_dir: Path,
    host: str | None,
    where: str,
    line: int,
    cache: dict[Path, str | None],
    *,
    from_page: bool,
    report: bool,
) -> Stamped:
    """Every candidate in a srcset stamped, with its width or density kept."""
    candidates: list[str] = []
    problems: list[str] = []
    stale: list[str] = []
    for candidate in value.split(","):
        if not candidate.strip():
            continue
        head, _sep, descriptor = candidate.strip().partition(" ")
        result = stamp_reference(
            head,
            site_dir,
            host,
            where,
            line,
            cache,
            from_page=from_page,
            report=report,
        )
        problems.extend(result.problems)
        stale.extend(result.stale)
        spent = f"{result.value} {descriptor.strip()}" if descriptor.strip() else result.value
        candidates.append(spent)
    return Stamped(", ".join(candidates), problems, stale)


def stamp_html(
    html: str,
    site_dir: Path,
    host: str | None,
    where: str,
    cache: dict[Path, str | None],
) -> tuple[str, list[str], list[str]]:
    """Every asset reference in a page stamped, with what stopped the rest."""
    problems: list[str] = []
    stale: list[str] = []
    edits: list[tuple[int, int, str]] = []

    for tag in _TAG.finditer(html):
        attributes = _tag_attributes(tag.group(0))
        icon_link = "icon" in attributes.get("rel", "").lower()
        for attribute in _TAG_ATTRIBUTE.finditer(tag.group(0)):
            name = attribute.group(1).lower()
            if name not in RESOURCE_ATTRIBUTES:
                continue
            group = 2 if attribute.group(2) is not None else 3
            start = tag.start() + attribute.start(group)
            end = tag.start() + attribute.end(group)
            value = attribute.group(group)
            line = html.count("\n", 0, start) + 1
            stamp = stamp_srcset if name == "srcset" else stamp_reference
            result = stamp(
                value,
                site_dir,
                host,
                where,
                line,
                cache,
                from_page=True,
                report=name in ASSET_ATTRIBUTES or (name == "href" and icon_link),
            )
            problems.extend(result.problems)
            stale.extend(result.stale)
            if result.value != value:
                edits.append((start, end, result.value))

    return _applied(html, edits), problems, stale


def stamp_css(
    text: str,
    site_dir: Path,
    host: str | None,
    where: str,
    cache: dict[Path, str | None],
) -> tuple[str, list[str], list[str]]:
    """Every url() in a stylesheet stamped, with what stopped the rest."""
    problems: list[str] = []
    stale: list[str] = []
    edits: list[tuple[int, int, str]] = []

    for match in _URL_FUNCTION.finditer(text):
        target = match.group("target").strip()
        line = text.count("\n", 0, match.start()) + 1
        result = stamp_reference(
            target,
            site_dir,
            host,
            where,
            line,
            cache,
            from_page=False,
            report=True,
        )
        problems.extend(result.problems)
        stale.extend(result.stale)
        if result.value != target:
            quote = match.group("quote")
            edits.append((match.start(), match.end(), f"url({quote}{result.value}{quote})"))

    return _applied(text, edits), problems, stale


def stamp_js(
    text: str,
    site_dir: Path,
    host: str | None,
    where: str,
    cache: dict[Path, str | None],
) -> tuple[str, list[str], list[str]]:
    """Every quoted reference to a local file in a script stamped.

    Nothing is refused from a script, because most of its strings are prose, keys
    and media types: a string only counts when it names a file this site serves.
    What it does say is which one has moved, so ``index.js`` naming a dataset that
    has been regenerated is reported at the line that names it.
    """
    stale: list[str] = []
    edits: list[tuple[int, int, str]] = []
    for match in _STRING_LITERAL.finditer(text):
        value = match.group(2)
        line = text.count("\n", 0, match.start()) + 1
        result = stamp_reference(
            value,
            site_dir,
            host,
            where,
            line,
            cache,
            from_page=True,
            report=False,
        )
        stale.extend(result.stale)
        if result.value != value:
            start = match.start(2)
            edits.append((start, match.end(2), result.value))
    return _applied(text, edits), [], stale


def _applied(text: str, edits: list[tuple[int, int, str]]) -> str:
    """A text with the given spans replaced, from the end so spans stay valid."""
    updated = text
    for start, end, value in reversed(edits):
        updated = updated[:start] + value + updated[end:]
    return updated


def scan(site_dir: Path) -> tuple[list[str], list[str], list[tuple[Path, str]]]:
    """The references this script refuses, the stale ones, and the files to stamp."""
    host = site_host(site_dir)
    refused: list[str] = []
    stale: list[str] = []
    updates: list[tuple[Path, str]] = []
    cache: dict[Path, str | None] = {}

    for sheet in stylesheets(site_dir):
        text = read_text(sheet)
        if text is None:
            refused.append(f"could not read {sheet}")
            continue
        stamped, problems, findings = stamp_css(text, site_dir, host, sheet.name, cache)
        refused.extend(problems)
        stale.extend(findings)
        cache[(site_dir / sheet.name).resolve()] = digest_text(stamped, sheet.suffix)
        if stamped != text:
            updates.append((sheet, stamped))

    for script in scripts(site_dir):
        text = read_text(script)
        if text is None:
            refused.append(f"could not read {script}")
            continue
        stamped, _problems, findings = stamp_js(text, site_dir, host, script.name, cache)
        stale.extend(findings)
        cache[(site_dir / script.name).resolve()] = digest_text(stamped, script.suffix)
        if stamped != text:
            updates.append((script, stamped))

    for page in pages(site_dir):
        html = read_text(page)
        if html is None:
            refused.append(f"could not read {page}")
            continue
        stamped, problems, findings = stamp_html(html, site_dir, host, page.name, cache)
        refused.extend(problems)
        stale.extend(findings)
        if stamped != html:
            updates.append((page, stamped))

    return refused, stale, updates


def check(site_dir: Path) -> list[str]:
    """Every finding for this site, or an empty list when the references match."""
    refused, stale, _updates = scan(site_dir)
    return refused + stale


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="version_assets",
        description=__doc__.splitlines()[0],
    )
    parser.add_argument(
        "--site",
        default=str(SITE_ROOT),
        help="path to the site directory (default: the tree this script lives in)",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="fail instead of writing when a reference does not carry its file's hash",
    )
    args = parser.parse_args(argv)

    site_dir = Path(args.site)
    if not pages(site_dir):
        print(f"asset-versions: no pages in {site_dir}; nothing was checked")
        return 0

    refused, stale, updates = scan(site_dir)
    if refused:
        for finding in refused:
            print(f"asset-versions: {finding}")
        print("asset-versions: nothing was written")
        return 1

    if not updates:
        print(_OK)
        return 0

    if args.check:
        for finding in stale:
            print(f"asset-versions: {finding}")
        print("asset-versions: run scripts/version_assets.py to stamp the site")
        return 1

    for path, updated in updates:
        if not write_text(path, updated):
            print(f"asset-versions: could not write {path}", file=sys.stderr)
            return 2
    print(f"asset-versions: stamped {len(updates)} file(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
