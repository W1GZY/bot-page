"""Fail when site prose reads like a machine wrote it instead of saying something.

The pages and guides here are written plain on purpose: "Warnings, timeouts,
kicks and bans, each one carrying its reason". Generated copy drifts back to
"Eliminate timezone math", where a benefit claim stands where a fact belongs.

So this gate names two things, both read from the visible text of a page or
from the guide strings of docs-data.js: a sentence whose first word is a
marketing verb, and a phrase from the register that makes a claim sound
weightier than it is ("It is not just a filter, it is a policy", "At its
core", "seamless"). The phrases are Wikipedia's "Signs of AI writing" as
collected in github.com/blader/humanizer, cut to the wordings that survive
here. Its structural patterns - a triad, a repeated opening, a passive with no
actor - are left to a reader, because a pattern guessing at shape cries wolf.

Precision is the whole value. Words with an ordinary sense are left out on
purpose - "unlock" is a channel command, "boost" is a Discord boost - because
a gate that cries wolf teaches people to bypass it. A genuine exception opts
out in place, as in `house-style: allow marketing-opener -- <why>`. Nor is
commands-data.js read: its text is generated from the bot's own docstrings."""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

RULE_OPENER = "marketing-opener"
RULE_PHRASE = "machine-phrase"

# The opening words a benefit claim reaches for: the verbs an assistant writes
# when it summarises a feature, and the adverbs that pad the front of one.
#
# A word joins this set only if it cannot open an instruction, and the site is
# checked before it does. That is what keeps "unlock" (a channel command),
# "boost" (a Discord boost), "stream" (a live stream), "explore" (a nav link),
# "deploy" (how a panel gets posted) and "protect" (/antiping protect) out of
# it: each one already opens a real instruction here, so flagging it would
# teach people to bypass the gate.
MARKETING_OPENERS = frozenset(
    {
        "achieve", "amplify", "automate", "automatically", "catapult", "conquer",
        "curate", "delight", "discover", "easily", "effortlessly", "elevate",
        "eliminate", "empower", "enjoy", "enhance", "enrich", "experience",
        "foster", "harness", "ignite", "instantly", "leverage", "maintain",
        "master", "maximise", "maximize", "optimise", "optimize",
        "orchestrate", "revolutionise", "revolutionize", "seamlessly", "showcase",
        "simplify", "simply", "skyrocket", "streamline", "supercharge",
        "transform", "turbocharge", "unite", "unleash", "unveil",
    }
)

# The house-style gate's own rule names. A marker naming one of those is that
# gate's escape hatch rather than this one, so a line carrying both must not be
# reported here as naming nothing.
OTHER_GATE_RULES = frozenset(
    {"typography", "heading", "comment-budget", "docstring-budget"}
)

# Phrases that make a claim sound weightier than it is. Each one is a fixed
# wording rather than a word, because the same word in its ordinary sense is
# fine: this site has a Showcase page and a Wizard101 card called Empower, so
# neither word is on the list, and "unlock the server" is a verification
# instruction rather than a promise. Adding a pattern means checking the whole
# site against it first - a false alarm teaches people to bypass the gate.
#
# The why-labels are the humanizer's own groupings, so a finding says what kind
# of sentence went wrong rather than only which word tripped it. No pattern here
# carries an em dash or a curly quote form: this site uses neither, so a rule
# for them could never fire.
PHRASE_PATTERNS = (
    # Staging a run-up before the point.
    (re.compile(r"\blet['\u2019]s\b", re.I), "a staged run-up"),
    (re.compile(r"\b(?:here'?s the thing|here'?s what you need to know|here'?s why|honestly\?|without further ado)", re.I),
     "a staged run-up"),
    # A saying in place of a claim.
    (re.compile(r"\b(?:at its core|the real (?:question|issue) is|what really matters is)\b", re.I),
     "a saying that sounds deep"),
    (re.compile(r"\bin today'?s\b", re.I), "a saying that sounds deep"),
    # An objection nobody raised.
    (re.compile(r"\b(?:i'?m|we'?re) not saying\b|\ba tempting approach would be\b", re.I),
     "arguing with no one"),
    # Contrasts and closers that restate instead of adding.
    (re.compile(r"\b(?:it'?s|it is|this is) (?:not|isn'?t) (?:just|merely|only) (?:a|an|about)\b", re.I),
     "a not-X-but-Y contrast"),
    (re.compile(r"\bmore than just (?:a|an)\b", re.I), "a not-X-but-Y contrast"),
    (re.compile(r"\bnot only\b[^.]{0,80}\bbut also\b", re.I), "a not-only-but-also build"),
    (re.compile(r"\b(?:let that sink in|read that again|that'?s the real win)\b", re.I),
     "a one-line closer"),
    # Inflation, borrowed authority, and sales register.
    (re.compile(r"\b(?:game.?changer|cutting.edge|state.of.the.art|world.class|best.in.class)\b", re.I),
     "an inflated claim"),
    (re.compile(r"\b(?:this shows (?:the )?importance|is a testament|the future looks bright|continues to thrive|plays? a (?:vital|key|pivotal) role)\b", re.I),
     "an inflated claim"),
    (re.compile(r"\b(?:pivotal|crucial|meticulous(?:ly)?|vibrant|holistic|robust|comprehensive|synerg(?:y|ies|istic)|underscor(?:e|es|ing))\b", re.I),
     "an inflated word"),
    (re.compile(r"\b(?:seamless(?:ly)?|effortless(?:ly)?|supercharge|unleash|elevate your|unlock the (?:full|power)|take it to the next level)\b", re.I),
     "sales language"),
    (re.compile(r"\bdelv(?:e|es|ed|ing)\b", re.I), "an overused AI word"),
    (re.compile(r"\bleverag(?:e|es|ed|ing)\b", re.I), "an overused AI word"),
    (re.compile(r"\b(?:landscape|ecosystem|paradigm)\b", re.I), "an overused AI word"),
    (re.compile(r"\bactually\b", re.I), "an overused AI word"),
    (re.compile(r"\b(?:experts|studies|research) (?:believe|show|shows|suggest|suggests)\b|\bit is widely (?:believed|known)\b", re.I),
     "borrowed authority"),
    # Saying is the long way round.
    (re.compile(r"\b(?:serves? as|stands? as|boasts?|functions? as|operates? as)\b", re.I),
     "avoiding is and has"),
    (re.compile(r"\b(?:designed to help|built to help)\b", re.I), "avoiding is and has"),
    # Padding and hedging in front of an ordinary fact.
    (re.compile(r"\b(?:it'?s|it is) worth noting\b|\bworth noting\b|\bnote that\b|\bkeep in mind\b", re.I),
     "a throat-clearing hedge"),
    (re.compile(r"\bin order to\b", re.I), "a throat-clearing hedge"),
    (re.compile(r"\b(?:simply put|bottom line)\b|\bin short,", re.I), "a throat-clearing hedge"),
    (re.compile(r"\b(?:moreover|furthermore|additionally|that said|having said that)\b", re.I),
     "a padded connector"),
    (re.compile(r"\b(?:ultimately|essentially|notably|importantly|crucially|fundamentally)\b", re.I),
     "an emphasis adverb"),
    (re.compile(r"\b(?:could|may|might) potentially\b|\bpotentially possibly\b", re.I),
     "a stacked qualifier"),
    (re.compile(r"\bwhen it comes to\b", re.I), "a vague connection"),
    (re.compile(r"\b(?:is|are|was|were|been|being)\s+(?:tied|associated)\s+(?:to|with)\b|\bin (?:association|connection) with\b", re.I),
     "a vague connection"),
    (re.compile(r"\beverything from\b[^.]{0,60}\bto\b|\ba wide range of\b|\bwide variety of\b|\bacross (?:the board|the spectrum)\b", re.I),
     "a vague span"),
    # A trailing -ing clause that claims more than the sentence said.
    (re.compile(r",\s+(?:symbolizing|reflecting|showcasing|highlighting|underscoring|emphasizing|demonstrating|illustrating)\b", re.I),
     "a shallow -ing rider"),
    # Talking about the page instead of its subject.
    (re.compile(r"\bthe table below\b|\bbelow, you\b|\bin this section\b|\bthis section (?:explains|covers|walks)\b", re.I),
     "writing about the document instead of its subject"),
    # Leftovers from a chat window.
    (re.compile(r"\b(?:great question|i hope this helps|let me know if you)\b", re.I),
     "chat residue"),
    (re.compile(r"\bas an ai\b|\bi'?d be happy to\b|\blet me walk you through\b", re.I),
     "chat residue"),
    (re.compile(r"\b(?:while|although) (?:details|information) (?:are|is) (?:limited|scarce)\b|\bbased on available (?:sources|information)\b", re.I),
     "a knowledge-limit disclaimer"),
    # Writing for every reader at once.
    (re.compile(r"\bwhether you'?re (?:a|an)\b", re.I), "writing for every reader at once"),
)

PROSE_SUFFIXES = frozenset({".html", ".htm"})

# docs-data.js holds the guides' prose, so it is named rather than matched by
# suffix: it is JavaScript, and no other JavaScript in this tree is prose.
GUIDE_DATA_NAME = "docs-data.js"

SKIP_DIRS = frozenset(
    {
        ".git", "__pycache__", ".ruff_cache", ".freebuff", "node_modules",
        ".venv", ".venv_verify", "site-packages", "dist-info", "instance",
        ".probe", ".pytest_cache",
    }
)

# Generated or binary trees. Never prose, and a byte here is data.
SKIP_PATH_PREFIXES = ("assets", "emojis")

# Scratch a tool leaves behind is not source, and a dot-file is a preview a
# build script wrote rather than a page the site ships.
TEMP_NAME_MARKERS = (".tmp.", "-tmp.", ".bak.", "_tmp_")

ALLOW_RE = re.compile(r"house-style:\s*allow(?P<body>[^\n]*)", re.IGNORECASE)

# A sentence opens at the start of a text run or after terminal punctuation, and
# it opens with a capital. That capital is what keeps an abbreviation and the
# tail of a wrapped sentence from reading as an opener.
SENTENCE_START_RE = re.compile(r"(?:^|(?<=[.!?])\s+)([A-Z][A-Za-z'-]*)")
TERMINAL_RE = re.compile(r"[.!?](?=\s|$)")

# A double-quoted JSON string body, escapes included. Matching the raw body
# keeps every column exact; the escapes are decoded for display alone.
JSON_STRING_RE = re.compile(r'"((?:[^"\\]|\\.)*)"')

# The body of a script or a style block, which no reader ever sees.
RAW_TEXT_BLOCK_RE = re.compile(
    r"<(script|style)\b[^>]*>.*?</\1\s*>", re.IGNORECASE | re.DOTALL
)


@dataclass
class Finding:
    """One word or phrase the gate objects to, on one line."""

    rule: str
    path: Path
    line: int
    column: int
    label: str
    snippet: str
    exempted: bool = False
    problem: str = ""

    def describe(self, root: Path) -> str:
        try:
            where = self.path.relative_to(root)
        except ValueError:
            where = self.path
        head = f"{self.rule}  {where}:{self.line}:{self.column}  {self.label}"
        if self.problem:
            return f"{head}\n    {self.problem}\n    {to_ascii(self.snippet)}"
        return f"{head}\n    {to_ascii(self.snippet)}"


def to_ascii(text: str) -> str:
    """Render ``text`` so that any console can print it.

    A snippet is quoted back to the reader, so it can hold a character a legacy
    console codepage cannot encode - the star in a guide about the starboard -
    and a gate that crashes while reporting a finding is worse than one that
    says nothing. Runs of the same glyph collapse to one marker; the finding
    above the snippet already says what it is.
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


def sentence_text(text: str, start: int) -> str:
    """The sentence that opens at ``start``, up to its terminal punctuation."""
    match = TERMINAL_RE.search(text, start)
    end = len(text) if match is None else match.end()
    return text[start:end].strip()


def sentence_around(text: str, start: int, end: int) -> str:
    """The sentence that holds the span, for the line of context reported."""
    head = max((match.end() for match in TERMINAL_RE.finditer(text, 0, start)), default=0)
    tail = TERMINAL_RE.search(text, end)
    stop = len(text) if tail is None else tail.end()
    return text[head:stop].strip()


def sentence_openers(text: str) -> list[tuple[int, str, str]]:
    """(offset, word, sentence) for every sentence that opens in ``text``."""
    found: list[tuple[int, str, str]] = []
    for match in SENTENCE_START_RE.finditer(text):
        start = match.start(1)
        found.append((start, match.group(1), sentence_text(text, start)))
    return found


def blank_raw_text_blocks(text: str) -> str:
    """Blank every script and style body, keeping the line numbers intact.

    What a reader sees is the text between the tags in the page body. A rule
    inside a style block is a declaration and a string inside a script block is
    code, so neither is prose, and reading them as prose would report CSS for a
    selector called Boost. Newlines survive the blanking so that a finding
    still points at the line the reader can open.
    """
    return RAW_TEXT_BLOCK_RE.sub(
        lambda match: "".join(
            "\n" if char == "\n" else " " for char in match.group(0)
        ),
        text,
    )


def html_text_runs(line: str, in_comment: bool) -> tuple[list[tuple[str, int]], bool]:
    """(raw text, column) for each run of visible text on a line, plus the state.

    A tag and its attributes are markup, and what is left after they are
    dropped is what a reader sees. The comment state carries across lines
    because a note in these pages is often a paragraph long.
    """
    runs: list[tuple[str, int]] = []
    index = 0
    length = len(line)
    while index < length:
        if in_comment:
            end = line.find("-->", index)
            if end == -1:
                return runs, True
            index = end + 3
            in_comment = False
            continue
        if line.startswith("<!--", index):
            in_comment = True
            index += 4
            continue
        if line[index] == "<":
            end = line.find(">", index)
            if end == -1:
                break
            index = end + 1
            continue
        start = index
        while index < length and line[index] != "<":
            index += 1
        if line[start:index].strip():
            runs.append((line[start:index], start))
    return runs, in_comment


def json_string_runs(line: str) -> list[tuple[str, int]]:
    """(raw literal body, column) for every double-quoted string on a line."""
    return [(match.group(1), match.start(1)) for match in JSON_STRING_RE.finditer(line)]


def display_text(raw: str, suffix: str) -> str:
    """The reader-facing form of a raw run, with its escapes resolved."""
    if suffix in PROSE_SUFFIXES:
        return html.unescape(raw)
    try:
        return json.loads(f'"{raw}"')
    except ValueError:
        return raw


def line_findings(
    text: str, number: int, suffix: str, path: Path, in_comment: bool
) -> tuple[list[Finding], bool]:
    """Every opener on one line, and the comment state the line ended in."""
    if suffix in PROSE_SUFFIXES:
        runs, in_comment = html_text_runs(text, in_comment)
    else:
        runs = json_string_runs(text)

    found: list[Finding] = []
    for raw, column in runs:
        # One column carries one finding. A word can be both a marketing opener
        # and an inflated phrase ("Seamlessly...", "Leverage..."), and the
        # opener rule already names it, so the phrase rule stands down there
        # rather than reporting the same word twice.
        taken: set[int] = set()
        for offset, word, sentence in sentence_openers(raw):
            if word.lower() not in MARKETING_OPENERS:
                continue
            taken.add(column + offset + 1)
            found.append(
                Finding(
                    rule=RULE_OPENER,
                    path=path,
                    line=number,
                    column=column + offset + 1,
                    label=f'sentence opens on "{word}"',
                    snippet=display_text(sentence, suffix),
                )
            )
        for pattern, why in PHRASE_PATTERNS:
            for match in pattern.finditer(raw):
                if column + match.start() + 1 in taken:
                    continue
                found.append(
                    Finding(
                        rule=RULE_PHRASE,
                        path=path,
                        line=number,
                        column=column + match.start() + 1,
                        label=f'"{match.group(0)}" - {why}',
                        snippet=display_text(sentence_around(raw, match.start(), match.end()), suffix),
                    )
                )
    return found, in_comment


def declared_allowances(line: str) -> set[str]:
    """The rule names the markers on this line declare."""
    rules: set[str] = set()
    for match in ALLOW_RE.finditer(line):
        body = match.group("body")
        for name in (RULE_OPENER, RULE_PHRASE, *sorted(OTHER_GATE_RULES)):
            if re.search(rf"\b{re.escape(name)}\b", body, re.IGNORECASE):
                rules.add(name)
    return rules


def has_allow_marker(line: str) -> bool:
    return bool(ALLOW_RE.search(line))


def scan_text(text: str, suffix: str, path: Path) -> list[Finding]:
    """Every finding in ``text``, with the exempted ones marked and kept."""
    if suffix in PROSE_SUFFIXES:
        text = blank_raw_text_blocks(text)
    lines = text.splitlines()

    findings: list[Finding] = []
    in_comment = False
    for number, line in enumerate(lines, start=1):
        found, in_comment = line_findings(line, number, suffix, path, in_comment)
        findings.extend(found)

    for finding in findings:
        if finding.rule in declared_allowances(lines[finding.line - 1]):
            finding.exempted = True

    # A marker that names nothing is a hole in the gate, so it is reported -
    # but only where it was meant to cover something, or a stray note on a clean
    # line would be noise.
    marked = {number for number, line in enumerate(lines, 1) if has_allow_marker(line)}
    hit = {finding.line for finding in findings}
    for number in sorted(marked & hit):
        if not declared_allowances(lines[number - 1]):
            findings.append(
                Finding(
                    rule="allow-marker",
                    path=path,
                    line=number,
                    column=1,
                    label="allow marker names nothing",
                    snippet=lines[number - 1].strip(),
                    problem=(
                        f"name a rule ({RULE_OPENER}) or another gate's rule, as in "
                        f"`house-style: allow {RULE_OPENER} -- <reason>`"
                    ),
                )
            )

    findings.sort(key=lambda finding: (finding.line, finding.rule))
    return findings


def iter_prose_files(root: Path) -> list[Path]:
    """Every page and the guide data under ``root``, skipping noise and data."""
    found: list[Path] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if path.name.startswith("."):
            continue
        if any(marker in path.name for marker in TEMP_NAME_MARKERS):
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        relative = path.relative_to(root).as_posix()
        if relative.startswith(SKIP_PATH_PREFIXES):
            continue
        if path.suffix.lower() in PROSE_SUFFIXES or path.name == GUIDE_DATA_NAME:
            found.append(path)
    return found


def find_findings(root: Path) -> tuple[list[Finding], int]:
    """Scan ``root``; return (unaccounted findings, files scanned)."""
    findings: list[Finding] = []
    files = iter_prose_files(root)
    for path in files:
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for finding in scan_text(text, path.suffix.lower(), path):
            if finding.exempted:
                continue
            findings.append(finding)
    return findings, len(files)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Fail on machine register in the site's prose: a sentence "
        "that opens on a benefit claim instead of an instruction, or a phrase "
        "that inflates an ordinary claim."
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
    args = parser.parse_args(argv)

    # A failure report must survive a legacy console codepage; see to_ascii.
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

    root = args.root.resolve()

    if args.list:
        for path in iter_prose_files(root):
            text = path.read_text(encoding="utf-8", errors="ignore")
            for finding in scan_text(text, path.suffix.lower(), path):
                if finding.exempted:
                    print(f"exempt  {finding.describe(root)}")
        print()

    findings, scanned = find_findings(root)
    if not findings:
        print(f"{scanned} file(s) scanned. No marketing-register openers or machine phrases found.")
        return 0

    rules = sorted({finding.rule for finding in findings})
    print(f"{len(findings)} finding(s) in {scanned} file(s): {', '.join(rules)}\n")
    for finding in findings:
        print(finding.describe(root))
    print()
    print(
        "Say it as an instruction instead. A genuine exception opts out where "
        f"the reader can see it: house-style: allow {RULE_OPENER} -- <reason>, "
        f"or house-style: allow {RULE_PHRASE} -- <reason>."
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
