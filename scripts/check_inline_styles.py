"""Fail when a page carries an authored inline style.

Every declaration on this site lives in a stylesheet: the Discord mockups and
the comparison table in index.css, the guide and command layouts in docs.css,
the picker, page chrome and legal-page rhythm in global.css, the cookie
table's column widths in cookies.html's own ``<style>`` block. An inline style outranks all of it, so one
re-added ``style="..."`` silently takes an element back out of that system and
the page grows a second answer for the same value.

The styles the pages do carry at runtime are written by their scripts (reveal
delays, tab and panel display, the theme picker's swatch colours), so the
markup itself needs none. Anything that looks like one here is a regression.

Run it as ``py bot-page/scripts/check_inline_styles.py``. Exits non-zero and
names every offending line, or 0 when every page is clean.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

# A page with no stylesheet of its own still gets the shared sheet, so that is
# the last resort when the finding has to say where a style belongs.
DEFAULT_STYLESHEET = "global.css"

# Comments and script bodies can quote markup without rendering it, so both are
# blanked before the scan. Blanking keeps every newline, so a reported line
# number is still the one in the file.
_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
_SCRIPT_OR_STYLE = re.compile(r"<(script|style)\b.*?</\1\s*>", re.DOTALL | re.IGNORECASE)

# Quoted attribute values are consumed whole, because an inline handler can
# carry a `>` of its own (`()=>activateDoc(...)`) and cutting the tag there
# would hide every attribute after it.
_TAG = re.compile(r"""<([a-zA-Z][\w-]*)((?:[^>"']|"[^"]*"|'[^']*')*)>""")
_ATTR = re.compile(r"""([A-Za-z][A-Za-z0-9-]*)\s*=\s*("([^"]*)"|'([^']*)')""")
_STYLE_ATTR = re.compile(r"""(?<![\w-])style\s*=\s*("([^"]*)"|'([^']*)')""")
_STYLE_BLOCK = re.compile(r"<style\b", re.IGNORECASE)

_REMOTE = re.compile(r"^(?:[a-z]+:)?//", re.IGNORECASE)


def _read(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def _blank(match: re.Match[str]) -> str:
    """The match's text replaced by spaces, with its newlines kept."""
    return re.sub(r"[^\n]", " ", match.group(0))


def rendered_markup(source: str) -> str:
    """The page with comments and script or style bodies blanked out."""
    source = _SCRIPT_OR_STYLE.sub(_blank, source)
    return _COMMENT.sub(_blank, source)


def _line_of(source: str, offset: int) -> int:
    return source.count("\n", 0, offset) + 1


def pages(site: Path) -> list[Path]:
    """Every page at the top of the site, in a stable order.

    A dot-prefixed file is a local preview or scratch copy that no server
    publishes, so it is not a page this gate has to hold.
    """
    return sorted(path for path in site.glob("*.html") if not path.name.startswith("."))


def _attributes(attributes: str) -> dict[str, str]:
    found: dict[str, str] = {}
    for match in _ATTR.finditer(attributes):
        value = match.group(3) if match.group(3) is not None else match.group(4)
        found[match.group(1).lower()] = value
    return found


def stylesheets(source: str) -> list[str]:
    """The site's own stylesheets this page loads, in load order.

    Remote sheets are skipped: a style on the page belongs in a file this repo
    owns, and naming an icon CDN would send the reader nowhere.
    """
    names: list[str] = []
    for tag in _TAG.finditer(rendered_markup(source)):
        if tag.group(1).lower() != "link":
            continue
        attrs = _attributes(tag.group(2))
        rel = attrs.get("rel", "").lower().split()
        href = attrs.get("href", "")
        if "stylesheet" in rel and href and not _REMOTE.match(href):
            names.append(href.split("?")[0].split("#")[0].rsplit("/", 1)[-1])
    return names


def target_hint(source: str) -> str:
    """Where a style found on this page belongs, in the words of the finding."""
    if _STYLE_BLOCK.search(source):
        return "a rule in the page's own <style> block"
    loaded = stylesheets(source)
    return f"a class in {loaded[-1] if loaded else DEFAULT_STYLESHEET}"


def page_findings(page: Path) -> list[str]:
    """Every inline style on this page, one finding each."""
    source = _read(page)
    if source is None:
        return [f"{page.name} could not be read, so no inline styles were checked"]

    markup = rendered_markup(source)
    hint = target_hint(source)
    findings: list[str] = []
    for tag in _TAG.finditer(markup):
        name, attributes = tag.group(1).lower(), tag.group(2)
        style = _STYLE_ATTR.search(attributes)
        if style is None:
            continue
        declarations = style.group(2) if style.group(2) is not None else style.group(3)
        line = _line_of(source, tag.start())
        findings.append(
            f"{page.name} line {line} gives <{name}> an inline style "
            f"({declarations.strip() or 'empty'}): move it to {hint}"
        )
    return findings


def check(site: Path) -> list[str]:
    """Findings for every page of this checkout."""
    site_pages = pages(site)
    if not site_pages:
        return [f"no .html pages found in {site}, so no inline styles were checked"]
    findings: list[str] = []
    for page in site_pages:
        findings.extend(page_findings(page))
    return findings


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
            print(f"inline-style: {finding}")
        print(f"inline-style: {len(findings)} problem(s) found")
        return 1

    count = len(pages(site))
    print(
        f"inline-style: OK - all {count} pages carry no inline styles; every "
        "declaration lives in a stylesheet"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
