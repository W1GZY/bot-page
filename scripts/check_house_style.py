"""Fail when machine-writing habits creep back into this repo's source.

Four rules, each narrow and each naming exactly what it found, because a gate that
cries wolf teaches people to bypass it: the typographic punctuation an editor
substitutes (em dash, en dash, ellipsis, curly quotes) where plain ASCII exists; a
comment heading in Title Case or ALL CAPS; a run of line comments past
`MAX_COMMENT_RUN` lines, which reads as an essay stapled to the code; and a module
docstring past `MAX_MODULE_DOCSTRING` lines, the loudest tell of all.

A docstring over budget is paid down rather than rewritten: the file is listed in
``house_style_baseline.txt`` beside this script, ``--update-baseline`` rewrites that
list, and an entry no longer needed is itself reported, so the debt can only shrink
on purpose.

A genuine exception opts out where the reader can see it, naming the rule (or, for
typography, the codepoint) and the reason, as in ``house-style: allow heading --
<why>``. Markers cover only what they name; binary, generated and vendored trees and
scratch files are skipped, so a full scan is cheap enough to run on every commit.
"""

from __future__ import annotations

import argparse
import ast
import re
import sys
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

SOURCE_SUFFIXES = frozenset(
    {".py", ".js", ".mjs", ".html", ".htm", ".css", ".md", ".txt", ".yml", ".yaml"}
)

SKIP_DIRS = frozenset(
    {
        ".git", "__pycache__", ".ruff_cache", ".freebuff", "node_modules",
        ".venv", ".venv_verify", "site-packages", "dist-info", "instance",
        ".probe", ".pytest_cache",
    }
)

# Generated or binary trees. Never prose, and a byte here is data.
SKIP_PATH_PREFIXES = ("assets", "emojis")

# Scratch files left behind by tooling are not source. The `_tmp_` prefix is
# what the editors here write before moving a file into place.
TEMP_NAME_MARKERS = (".tmp.", "-tmp.", ".bak.", "_tmp_")

RULE_TYPOGRAPHY = "typography"
RULE_HEADING = "heading"
RULE_BUDGET = "comment-budget"
RULE_DOCSTRING = "docstring-budget"
RULE_NAMES = (RULE_TYPOGRAPHY, RULE_HEADING, RULE_BUDGET, RULE_DOCSTRING)

# A run of line comments longer than this is reported. See the docstring: this
# is a budget chosen just above the longest block in the repo, so the rule
# ratchets rather than asking for a rewrite.
MAX_COMMENT_RUN = 12

# The front door of a Python file. A docstring is documentation, so it is not
# held to the comment budget, but past this many lines it is a design essay, and
# that is the loudest tell of all.
MAX_MODULE_DOCSTRING = 20

# The docstring debts, one repo-relative path per line, kept beside this script
# so a file can be recorded rather than rewritten. See --update-baseline.
BASELINE_NAME = "house_style_baseline.txt"
BASELINE_PATH = Path(__file__).resolve().parent / BASELINE_NAME

# Three words, all capitalised, is a heading. Two is a label.
HEADING_MIN_WORDS = 3

AI_TYPOGRAPHY = {
    "\u2014": "em dash",
    "\u2013": "en dash",
    "\u2026": "ellipsis",
    "\u2018": "left single quote",
    "\u2019": "right single quote",
    "\u201c": "left double quote",
    "\u201d": "right double quote",
}

BOX_DRAWING_RE = re.compile("[\u2500-\u257f]")
BOX_DRAWING_NAME = "box-drawing banner"

# How a comment starts, per file type. Language-aware on purpose: for CSS a line
# beginning with `#` is a selector, not a comment, and for markup a line
# beginning with `--` is an attribute, not decoration. Getting this wrong in the
# permissive direction is what would flag the embed builder's divider presets.
COMMENT_PREFIXES = {
    ".py": ("#",),
    ".js": ("//", "/*", "*"),
    ".css": ("/*", "*"),
    ".html": ("<!--",),
    ".htm": ("<!--",),
    ".md": ("<!--",),
    ".txt": ("#",),
    ".yml": ("#",),
    ".yaml": ("#",),
}

# Only the single-line ones. A block comment is documentation, and the comment
# budget is about notes inside a function.
LINE_COMMENT_PREFIXES = {
    ".py": ("#",),
    ".js": ("//",),
    ".html": ("//", "<!--"),
    ".txt": ("#",),
    ".yml": ("#",),
    ".yaml": ("#",),
}

HEADING_WORD_RE = re.compile(r"^[A-Z][A-Za-z0-9]*$")
# Punctuation, a path or a backtick means prose or code, not a heading.
HEADING_EXCLUDE_RE = re.compile(r"[`()\[\]{}/\\|@#$%^&*+=<>~\"',.:;!?]|[-_]")

ALLOW_RE = re.compile(r"house-style:\s*allow(?P<body>[^\n]*)", re.IGNORECASE)
CODEPOINT_RE = re.compile(r"U\+([0-9A-Fa-f]{4,6})")


@dataclass
class Finding:
    """One thing the gate objects to, on one line."""

    rule: str
    path: Path
    line: int
    column: int
    label: str
    snippet: str
    count: int = 1
    exempted: bool = False
    problem: str = ""

    def describe(self, root: Path) -> str:
        try:
            where = self.path.relative_to(root)
        except ValueError:
            where = self.path
        head = f"{self.rule}  {where}:{self.line}:{self.column}  {self.label}"
        if self.count > 1:
            head += f" x{self.count}"
        if self.problem:
            return f"{head}\n    {self.problem}\n    {to_ascii(self.snippet)}"
        return f"{head}\n    {to_ascii(self.snippet)}"


def to_ascii(text: str) -> str:
    """Render ``text`` so that any console can print it.

    A snippet is quoted back to the reader, so by definition it holds the very
    character being reported -- and a box-drawing glyph is not encodable in a
    legacy console codepage, which would turn a clean failure report into a
    traceback. Runs of the same glyph collapse to one marker; the count is
    already on the line above, so nothing is lost.
    """
    out: list[str] = []
    index = 0
    while index < len(text):
        char = text[index]
        if ord(char) < 128:
            out.append(char)
            index += 1
            continue
        end = index
        while end < len(text) and text[end] == char:
            end += 1
        out.append(f"<U+{ord(char):04X}>")
        index = end
    return "".join(out)


def codepoint_label(char: str) -> str:
    return f"U+{ord(char):04X}"


def is_comment_line(line: str, suffix: str) -> bool:
    """True when the line is comment decoration, not content.

    Conservative by design: the line has to *start* with a comment marker.
    A markup attribute holding box-drawing glyphs therefore reads as content,
    which is exactly right.
    """
    prefixes = COMMENT_PREFIXES.get(suffix)
    if not prefixes:
        return False
    stripped = line.lstrip()
    return any(stripped.startswith(prefix) for prefix in prefixes)


def line_comment_body(line: str, suffix: str) -> str | None:
    """The text after a single-line comment marker, or None if there is none."""
    prefixes = LINE_COMMENT_PREFIXES.get(suffix, ())
    stripped = line.lstrip()
    for prefix in prefixes:
        if stripped.startswith(prefix):
            body = stripped[len(prefix):]
            if prefix == "<!--":
                # A single-line HTML comment carries its own closer.
                body = body.rsplit("-->", 1)[0]
            return body.strip()
    return None


def is_heading(body: str) -> bool:
    """True for a comment body shaped like a Title Case or ALL CAPS heading."""
    if HEADING_EXCLUDE_RE.search(body):
        return False
    words = body.split()
    if len(words) < HEADING_MIN_WORDS:
        return False
    return all(HEADING_WORD_RE.match(word) for word in words)


def declared_allowances(line: str) -> tuple[set[str], set[int], bool]:
    """(rules, codepoints, named_anything) declared by markers on this line."""
    rules: set[str] = set()
    codepoints: set[int] = set()
    for match in ALLOW_RE.finditer(line):
        body = match.group("body")
        for name in RULE_NAMES:
            if re.search(rf"\b{re.escape(name)}\b", body, re.IGNORECASE):
                rules.add(name)
        for point in CODEPOINT_RE.findall(body):
            codepoints.add(int(point, 16))
    return rules, codepoints, bool(rules or codepoints)


def has_allow_marker(line: str) -> bool:
    return bool(ALLOW_RE.search(line))


def is_exempt(finding: Finding, rules: set[str], codepoints: set[int]) -> bool:
    if finding.rule in rules:
        return True
    if finding.rule != RULE_TYPOGRAPHY:
        return False
    match = re.match(r"U\+([0-9A-F]{4,6})$", finding.label.split(" ")[0])
    return bool(match) and int(match.group(1), 16) in codepoints


def line_findings(line: str, number: int, suffix: str, path: Path) -> list[Finding]:
    """The typography and heading findings on a single line."""
    found: list[Finding] = []

    counts: dict[str, int] = {}
    first_column: dict[str, int] = {}
    for index, char in enumerate(line):
        if char in AI_TYPOGRAPHY or (
            BOX_DRAWING_RE.match(char) and is_comment_line(line, suffix)
        ):
            counts[char] = counts.get(char, 0) + 1
            first_column.setdefault(char, index + 1)

    if counts:
        # A banner is one finding per line rather than one per glyph.
        banner_count = sum(n for ch, n in counts.items() if BOX_DRAWING_RE.match(ch))
        reported: set[str] = set()
        for char, count in counts.items():
            if BOX_DRAWING_RE.match(char):
                label = codepoint_label(char)
                if label in reported:
                    continue
                reported.add(label)
                found.append(
                    Finding(
                        rule=RULE_TYPOGRAPHY,
                        path=path,
                        line=number,
                        column=first_column[char],
                        label=f"{label} ({BOX_DRAWING_NAME})",
                        snippet=line.strip(),
                        count=banner_count,
                    )
                )
                continue
            found.append(
                Finding(
                    rule=RULE_TYPOGRAPHY,
                    path=path,
                    line=number,
                    column=first_column[char],
                    label=f"{codepoint_label(char)} ({AI_TYPOGRAPHY[char]})",
                    snippet=line.strip(),
                    count=count,
                )
            )

    body = line_comment_body(line, suffix)
    if body is not None and is_heading(body):
        found.append(
            Finding(
                rule=RULE_HEADING,
                path=path,
                line=number,
                column=len(line) - len(line.lstrip()) + len(line.lstrip().split()[0]) + 1,
                label=f'heading "{body}"',
                snippet=line.strip(),
            )
        )
    return found


def budget_finding(lines: list[str], start: int, length: int, path: Path) -> Finding:
    return Finding(
        rule=RULE_BUDGET,
        path=path,
        line=start,
        column=1,
        label=f"comment block of {length} lines (budget {MAX_COMMENT_RUN})",
        snippet=lines[start - 1].strip(),
    )


def module_docstring_finding(text: str, path: Path) -> Finding | None:
    """A module docstring past the budget, or None.

    Parsed rather than pattern-matched, so a string that merely looks like a
    docstring -- an f-string, or a literal that is not the first statement -- is
    not mistaken for one. A file that does not parse is left to ruff and the
    compile gate.
    """
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return None
    if not tree.body:
        return None
    first = tree.body[0]
    if not isinstance(first, ast.Expr) or not isinstance(first.value, ast.Constant):
        return None
    if not isinstance(first.value.value, str):
        return None
    length = len(first.value.value.splitlines())
    if length <= MAX_MODULE_DOCSTRING:
        return None
    lines = text.splitlines()
    snippet = lines[first.lineno - 1].strip() if first.lineno <= len(lines) else '"""'
    return Finding(
        rule=RULE_DOCSTRING,
        path=path,
        line=first.lineno,
        column=first.col_offset + 1,
        label=f"module docstring of {length} lines (budget {MAX_MODULE_DOCSTRING})",
        snippet=snippet,
    )


def load_baseline(path: Path | None) -> list[str]:
    """The docstring debts recorded in ``path``, one repo-relative path per line."""
    if path is None or not path.is_file():
        return []
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return []
    return [
        line.strip().replace("\\", "/")
        for line in text.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]


def stale_baseline_findings(entries: list[str], root: Path) -> list[Finding]:
    """Baseline lines that no longer describe a long docstring, so the list shrinks."""
    return [
        Finding(
            rule=RULE_DOCSTRING,
            path=root / entry,
            line=1,
            column=1,
            label=f"baseline entry no longer needed: {entry}",
            snippet=entry,
            problem=(
                "the docstring is inside the budget now, or the file is gone; "
                "drop the line with `--update-baseline`"
            ),
        )
        for entry in entries
    ]


def docstring_offenders(root: Path) -> list[str]:
    """Repo-relative paths whose module docstring is over the budget."""
    offenders: list[str] = []
    for path in iter_source_files(root):
        if path.suffix.lower() != ".py":
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        if module_docstring_finding(text, path) is not None:
            offenders.append(path.relative_to(root).as_posix())
    return sorted(offenders)


def write_baseline(path: Path, offenders: list[str]) -> None:
    """Rewrite the docstring debt list."""
    header = (
        "# Module docstrings still over the budget, one repo-relative path per\n"
        "# line. Pay one down, then regenerate this with --update-baseline.\n"
    )
    body = "".join(f"{entry}\n" for entry in offenders)
    path.write_text(header + body, encoding="utf-8")


def scan_text(text: str, suffix: str, path: Path) -> list[Finding]:
    """Every finding in ``text``, with the exempted ones marked and kept."""
    lines = text.splitlines()
    findings: list[Finding] = []

    for number, line in enumerate(lines, start=1):
        findings.extend(line_findings(line, number, suffix, path))

    if suffix == ".py":
        docstring = module_docstring_finding(text, path)
        if docstring is not None:
            findings.append(docstring)

    # Runs are measured after the per-line rules so a marker on the first line
    # of a block is applied once, by the shared pass below.
    run_start = 0
    run_length = 0
    for number, line in enumerate(lines, start=1):
        if line_comment_body(line, suffix) is not None:
            if run_length == 0:
                run_start = number
            run_length += 1
            continue
        if run_length > MAX_COMMENT_RUN and run_start > 1:
            findings.append(budget_finding(lines, run_start, run_length, path))
        run_length = 0
    if run_length > MAX_COMMENT_RUN and run_start > 1:
        findings.append(budget_finding(lines, run_start, run_length, path))

    # Resolve the escape hatches, then flag markers that name nothing we know.
    for finding in findings:
        rules, codepoints, _ = declared_allowances(lines[finding.line - 1])
        if is_exempt(finding, rules, codepoints):
            finding.exempted = True

    marked_lines = {
        number
        for number, line in enumerate(lines, start=1)
        if has_allow_marker(line)
    }
    hit_lines = {finding.line for finding in findings}
    for number in sorted(marked_lines & hit_lines):
        _, _, named = declared_allowances(lines[number - 1])
        if named:
            continue
        findings.append(
            Finding(
                rule="allow-marker",
                path=path,
                line=number,
                column=1,
                label="allow marker names nothing",
                snippet=lines[number - 1].strip(),
                problem=(
                    "name a rule (" + ", ".join(RULE_NAMES) + ") or a codepoint, "
                    "as in `house-style: allow comment-budget -- <reason>`"
                ),
            )
        )

    findings.sort(key=lambda finding: (finding.line, finding.rule))
    return findings


def iter_source_files(root: Path) -> list[Path]:
    """Every prose-bearing file under ``root``, skipping noise and binary trees."""
    found: list[Path] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(marker in path.name for marker in TEMP_NAME_MARKERS):
            continue
        relative = path.relative_to(root).as_posix()
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if relative.startswith(SKIP_PATH_PREFIXES):
            continue
        if path.suffix.lower() in SOURCE_SUFFIXES:
            found.append(path)
    return found


def find_findings(root: Path, baseline_path: Path | None = None) -> tuple[list[Finding], int]:
    """Scan ``root``; return (unaccounted findings, files scanned).

    ``baseline_path`` is the docstring debt list. Without one, every over-budget
    docstring is reported, which is what the tests want.
    """
    baseline = load_baseline(baseline_path)
    paid: set[str] = set()
    unaccounted: list[Finding] = []
    files = iter_source_files(root)
    for path in files:
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for finding in scan_text(text, path.suffix.lower(), path):
            if finding.exempted:
                continue
            if finding.rule == RULE_DOCSTRING:
                relative = path.relative_to(root).as_posix()
                if relative in baseline:
                    paid.add(relative)
                    continue
            unaccounted.append(finding)
    # Staleness is only meaningful for the tree the list was written for: a scan
    # of another checkout (--root ..) would otherwise report every entry as
    # stale, since none of its paths exist there.
    if baseline_path is not None and root in baseline_path.resolve().parents:
        unaccounted.extend(
            stale_baseline_findings([e for e in baseline if e not in paid], root)
        )
    return unaccounted, len(files)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Fail on machine-writing tells: typographic dashes and quotes, "
        "Title Case comment headings, over-long comment blocks and over-long "
        "module docstrings."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=REPO_ROOT,
        help="checkout to scan (default: this repository)",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="also list exempted occurrences, so the escape hatches stay visible",
    )
    parser.add_argument(
        "--update-baseline",
        action="store_true",
        help=f"rewrite {BASELINE_NAME} from what the scan finds now",
    )
    args = parser.parse_args(argv)

    # A failure report must survive a legacy console codepage; see to_ascii.
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

    root = args.root.resolve()

    if args.update_baseline:
        offenders = docstring_offenders(root)
        write_baseline(BASELINE_PATH, offenders)
        print(
            f"{len(offenders)} docstring(s) over {MAX_MODULE_DOCSTRING} lines "
            f"recorded in {BASELINE_NAME}."
        )
        return 0

    if args.list:
        for path in iter_source_files(root):
            text = path.read_text(encoding="utf-8", errors="ignore")
            for finding in scan_text(text, path.suffix.lower(), path):
                if finding.exempted:
                    print(f"exempt  {finding.describe(root)}")
        print()

    findings, scanned = find_findings(root, BASELINE_PATH)
    if not findings:
        print(f"{scanned} file(s) scanned. No machine-writing tells found.")
        return 0

    by_rule: dict[str, int] = {}
    for finding in findings:
        by_rule[finding.rule] = by_rule.get(finding.rule, 0) + 1

    summary = ", ".join(f"{count} {rule}" for rule, count in sorted(by_rule.items()))
    print(f"{len(findings)} finding(s) in {scanned} file(s): {summary}\n")
    for finding in findings:
        print(finding.describe(root))
    print()
    print(
        "Plain ASCII punctuation, lowercase comment notes, comment blocks under "
        f"{MAX_COMMENT_RUN} lines, and module docstrings under "
        f"{MAX_MODULE_DOCSTRING}. A genuine exception opts out in place: "
        "`house-style: allow <rule> -- <reason>`."
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
