"""Audit the public site (sean.bot.nu) against the bot's real features.

`commands-data.js` is generated from the bot's decorators by
`generate_command_reference.py`; the landing page's module cards and the guides in
`docs-data.js` are not. The site therefore drifts whenever the bot changes: commands the
reference never lists, cards pointing at renamed or removed guides, guides citing commands
that no longer exist. This script finds that drift and prints a worklist.

Checks: the command reference against the cogs; every `data-doc="..."` on the landing page
against a guide id in `docs-data.js`; commands cited in the docs against the cogs; modules
the bot can run that the landing page never mentions; and what changed since the last sync.

Usage:

    py scripts/site_sync.py                    # audit everything
    py scripts/site_sync.py --since 2026-09-01 # override the diff window
    py scripts/site_sync.py --stamp            # record the bot HEAD as synced

Exit code is 1 when the first three checks find drift, so it can gate a commit or CI run.
The sync point lives in `scripts/site_sync_state.json`, not in `docs-data.js`.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import sys
from collections import Counter
from datetime import date
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
SITE_ROOT = SCRIPTS_DIR.parent
DEFAULT_BOT_REPO = SITE_ROOT.parent / "alert"
STATE_PATH = SCRIPTS_DIR / "site_sync_state.json"

sys.path.insert(0, str(SCRIPTS_DIR))

from generate_command_reference import collect_commands  # noqa: E402

COMMANDS_JS = SITE_ROOT / "commands-data.js"
DOCS_JS = SITE_ROOT / "docs-data.js"
INDEX_HTML = SITE_ROOT / "index.html"
MODULE_KEYS_PY = Path("cogs") / "staff" / "seanbot_admin.py"

NAME_RE = re.compile(r'"name":\s*"([^"]+)"')
DOC_ID_RE = re.compile(r'"id":\s*"([^"]+)"')
DOC_CMD_RE = re.compile(r'"cmd":\s*"([^"]+)"')
DATA_DOC_RE = re.compile(r'data-doc="([^"]+)"')
# A slash command, optionally followed by one more word. That word might be a
# subcommand (`/staff diagnose`) or a parameter name (`/timeout member`), so the
# caller resolves which by checking the registry.
CITATION_RE = re.compile(r"(/[a-z0-9][a-z0-9_]*(?: [a-z][a-z0-9_-]*){0,2})")
BACKTICK_CITATION_RE = re.compile(r"`(/[a-z0-9][a-z0-9_]*(?: [a-z][a-z0-9_-]*){0,2})")

SAMPLE = 6


class Report:
    """Collects findings so the output stays readable and testable."""

    def __init__(self) -> None:
        self.sections: list[tuple[str, str, list[str]]] = []
        self.failures = 0

    def add(self, title: str, status: str, lines: list[str], fails: bool = False) -> None:
        if fails:
            self.failures += 1
        self.sections.append((title, status, lines))

    def render(self, quiet: bool = False) -> str:
        out: list[str] = []
        for index, (title, status, lines) in enumerate(self.sections, start=1):
            out.append(f"{index}. {title}")
            out.append(f"   [{status}] {lines[0] if lines else ''}")
            if not quiet:
                for line in lines[1:]:
                    out.append(f"        {line}")
            out.append("")
        return "\n".join(out).rstrip()


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def run_git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return proc.stdout if proc.returncode == 0 else ""


def registered_commands(bot_repo: Path) -> dict[str, str]:
    """Every registered command, mapped to the category the generator assigned."""
    by_category = collect_commands(bot_repo / "cogs")
    found: dict[str, str] = {}
    for category, docs in by_category.items():
        for doc in docs:
            found[doc.name] = category
    return found


def decorated_names(cogs_dir: Path) -> set[str]:
    """Every name= declared on a command/group decorator, read textually.

    The AST generator cannot resolve groups that are nested (`giveaway config`)
    or grafted onto another cog at runtime (`botsupport giveawaybot`), so this
    looser scan is the tie-breaker for "does this group exist at all?". It also
    catches groups built as constructors rather than decorators
    (`commands.HybridGroup(usage, name="thread", ...)`), which is why the match
    is case-insensitive: those spell it `HybridGroup(`, not `group(`.
    """
    pattern = re.compile(
        r'(?:command|group)\s*\(\s*[^()]*?name\s*=\s*"([a-z0-9_]+)"', re.I | re.S
    )
    names: set[str] = set()
    for path in cogs_dir.rglob("*.py"):
        names |= set(pattern.findall(read(path)))
    return names


def citation_status(citation: str, known_paths: set[str], known_names: set[str]) -> str:
    """Classify a citation: ok | unresolved | stale.

    Guides write commands and their arguments the same way: ``/staff members``
    is a subcommand, ``/timeout member 10m`` is a leaf command plus parameters,
    so trailing words are peeled off until something matches the reference. A
    word is only forgiven as a parameter when the thing it follows is a leaf
    command with no subcommands of its own; otherwise it is a subcommand and the
    citation is judged as written.

    ``unresolved`` means the group exists in the cogs but the exact path is not
    in the generated reference, usually a nested or grafted group the
    generator cannot see, so a human should confirm rather than "fix" working
    docs. ``stale`` means no such group exists at all: a real error.
    """
    if citation in known_paths:
        return "ok"
    words = citation.split()
    for cut in range(len(words) - 1, 0, -1):
        base = " ".join(words[:cut])
        if base not in known_paths:
            continue
        if not any(name.startswith(base + " ") for name in known_paths):
            return "ok"  # a leaf command: everything after it is an argument
        break  # a group: the remaining word has to be a real subcommand
    group = words[0].lstrip("/")
    if group in known_names:
        return "unresolved"
    return "stale"


def resolve_citation(raw: str) -> str | None:
    """Pull the command out of a raw citation, or None if there is not one.

    Returns the longest form written (``/timeout member``, ``/bot support
    giveawaybot show``) and leaves the interpretion of trailing words to
    :func:`citation_status`. Non-commands (context-menu entries, placeholder
    arguments) contain no leading slash and come back as ``None``.
    """
    match = CITATION_RE.search(raw)
    return match.group(1) if match else None


def module_keys(bot_repo: Path) -> list[str]:
    """Read MODULE_KEYS out of the bot without importing discord."""
    path = bot_repo / MODULE_KEYS_PY
    if not path.exists():
        return []
    tree = ast.parse(read(path))
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            targets = [t.id for t in node.targets if isinstance(t, ast.Name)]
            if "MODULE_KEYS" in targets and isinstance(node.value, (ast.Set, ast.List, ast.Tuple)):
                return sorted(
                    elt.value
                    for elt in node.value.elts
                    if isinstance(elt, ast.Constant) and isinstance(elt.value, str)
                )
    return []


def read_state() -> dict:
    if not STATE_PATH.exists():
        return {}
    try:
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def write_state(bot_repo: Path, sha: str) -> None:
    """Record the sync point. The repo path is deliberately left out: it is
    derived from this file's location, and a local absolute path has no business
    in a committed state file."""
    STATE_PATH.write_text(
        json.dumps({"bot_sha": sha, "synced_at": date.today().isoformat()}, indent=4) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def shortened(items: list[str]) -> list[str]:
    if len(items) <= SAMPLE:
        return items
    return items[:SAMPLE] + [f"... and {len(items) - SAMPLE} more"]


def normalize_words(text: str) -> str:
    """Lowercase and drop separators, so "Anti-Ping" matches the key antiping."""
    return re.sub(r"[^a-z0-9]", "", text.lower())


def check_commands(known: set[str], report: Report) -> None:
    title = "Command reference (commands-data.js)"
    if not COMMANDS_JS.exists():
        report.add(title, "!", ["commands-data.js not found"], fails=True)
        return
    on_site = {m.group(1) for m in NAME_RE.finditer(read(COMMANDS_JS))}
    missing = sorted(known - on_site)
    extra = sorted(on_site - known)

    if not missing and not extra:
        report.add(title, "ok", [f"all {len(on_site)} commands match the bot"])
        return

    lines: list[str] = []
    if missing:
        lines.append(f"{len(missing)} command(s) the bot has are missing from the site")
        lines.extend(shortened(missing))
    if extra:
        lines.append(f"{len(extra)} command(s) on the site are not in the bot")
        lines.extend(shortened(extra))
    lines.append("fix: py scripts/generate_command_reference.py")
    report.add(title, "!", lines, fails=True)


def check_card_links(report: Report) -> set[str]:
    title = "Module card links (index.html -> docs-data.js)"
    if not (INDEX_HTML.exists() and DOCS_JS.exists()):
        report.add(title, "!", ["index.html or docs-data.js not found"], fails=True)
        return set()
    targets = Counter(DATA_DOC_RE.findall(read(INDEX_HTML)))
    doc_ids = set(DOC_ID_RE.findall(read(DOCS_JS)))
    broken = sorted(target for target in targets if target not in doc_ids)

    if not broken:
        report.add(title, "ok", [f"all {len(targets)} card links resolve to a guide"])
        return doc_ids

    lines = [f"{len(broken)} card(s) link to a guide that does not exist"]
    lines.extend(f"{target} ({targets[target]} card{'' if targets[target] == 1 else 's'})" for target in broken)
    lines.append("fix: repoint data-doc at an existing guide id, or add the missing guide")
    report.add(title, "!", lines, fails=True)
    return doc_ids


def check_citations(known: set[str], known_names: set[str], bot_repo: Path, report: Report) -> None:
    title = "Commands cited in the guides"
    sources: dict[str, list[str]] = {}

    if DOCS_JS.exists():
        docs_text = read(DOCS_JS)
        sources["docs-data.js"] = DOC_CMD_RE.findall(docs_text) + BACKTICK_CITATION_RE.findall(docs_text)

    reference = bot_repo / "SEANBOT_FEATURES.md"
    if reference.exists():
        sources["SEANBOT_FEATURES.md"] = BACKTICK_CITATION_RE.findall(read(reference))

    if not sources:
        report.add(title, "?", ["no guide files found"])
        return

    lines: list[str] = []
    stale_lines: list[str] = []
    unresolved_lines: list[str] = []
    total = 0
    for source, raw_citations in sources.items():
        cited = {r for r in (resolve_citation(raw) for raw in raw_citations) if r}
        total += len(cited)
        stale = sorted(c for c in cited if citation_status(c, known, known_names) == "stale")
        unresolved = sorted(c for c in cited if citation_status(c, known, known_names) == "unresolved")
        if stale or unresolved:
            lines.append(f"{source}: {len(cited)} commands cited")
        if stale:
            stale_lines.append(f"{source}: {len(stale)} cite a command or group that does not exist")
            stale_lines.extend(shortened(stale))
        if unresolved:
            unresolved_lines.append(
                f"{source}: {len(unresolved)} are in a group the generator cannot resolve (verify)"
            )
            unresolved_lines.extend(shortened(unresolved))

    # Both sections are always reported so the numbering in the summary stays
    # stable whether or not there is anything to fix.
    if stale_lines:
        stale_lines.append("fix: correct the guide (or add the command back if removal was a mistake)")
        report.add(title, "!", stale_lines, fails=True)
    else:
        report.add(title, "ok", [f"all {total} cited commands exist in the bot"])

    if unresolved_lines:
        unresolved_lines.append(
            "note: the generator reads decorators, so groups attached at runtime and "
            "groups invoked through a fallback= are outside what it can see"
        )
        report.add(title + " (verify)", "?", unresolved_lines)
    else:
        report.add(title + " (verify)", "ok", ["nothing to double-check by hand"])


def check_module_coverage(bot_repo: Path, report: Report) -> None:
    title = "Module coverage on the landing page"
    keys = module_keys(bot_repo)
    if not keys or not INDEX_HTML.exists():
        report.add(title, "?", ["could not read the module list"])
        return

    page = normalize_words(read(INDEX_HTML))

    def mentioned(key: str) -> bool:
        # The page spells modules naturally: `antiping` is "Anti-Ping",
        # `deckbuilder` is "deck builder", `bot_support` is "Bot Support".
        # Comparing on letters and digits alone folds all of those together.
        return normalize_words(key) in page

    unshown = [key for key in keys if not mentioned(key)]
    if not unshown:
        report.add(title, "ok", [f"all {len(keys)} modules are mentioned on the landing page"])
        return

    lines = [f"{len(unshown)} of {len(keys)} modules are never mentioned on the landing page (review)"]
    lines.extend(shortened(unshown))
    lines.append("note: a module can be covered under a different name, check before adding a card")
    report.add(title, "?", lines)


def check_changes(bot_repo: Path, since: str, report: Report) -> None:
    title = "What the bot changed"
    if not (bot_repo / ".git").exists():
        report.add(title, "?", [f"no git repo at {bot_repo}"])
        return

    state = read_state()
    watermark = state.get("bot_sha")
    if since:
        rev_range = None
    elif watermark:
        rev_range = f"{watermark}..HEAD"
    else:
        rev_range = None
        since = "30 days ago"

    # One git call: commit headers followed by the files each one touched.
    args = ["log", "--date=short", "--pretty=format:@@%h %ad %s", "--name-only", "--no-merges"]
    args.append(rev_range if rev_range else f"--since={since}")
    raw = run_git(bot_repo, *args)

    commits: list[str] = []
    feature: list[str] = []
    for block in raw.split("@@"):
        lines_in_block = [line for line in block.splitlines() if line.strip()]
        if not lines_in_block:
            continue
        header, touched = lines_in_block[0], lines_in_block[1:]
        commits.append(header)
        if any(path.startswith("cogs/") for path in touched):
            feature.append(header)

    lines = []
    if watermark and not since:
        lines.append(f"{len(commits)} commit(s) since {watermark[:7]}, {len(feature)} of them touched cogs/")
    else:
        lines.append(f"{len(commits)} commit(s) in the window, {len(feature)} of them touched cogs/")
    lines.extend(shortened(feature))
    if not watermark:
        lines.append("run --stamp once to record a sync point for next time")
    lines.append("review: features worth documenting, or a card that now needs new wording")
    report.add(title, "?", lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="site_sync", description=__doc__.splitlines()[0])
    parser.add_argument("--bot", type=Path, default=DEFAULT_BOT_REPO, help="path to the bot checkout")
    parser.add_argument("--since", default="", help="git date/range for the change list")
    parser.add_argument("--stamp", action="store_true", help="record the bot HEAD as the sync point")
    parser.add_argument("--quiet", action="store_true", help="section counts only")
    args = parser.parse_args(argv)

    bot_repo = args.bot.resolve()
    if not (bot_repo / "cogs").exists():
        print(f"error: no bot cogs at {bot_repo} (pass --bot PATH)", file=sys.stderr)
        return 2

    if args.stamp:
        sha = run_git(bot_repo, "rev-parse", "HEAD").strip()
        if not sha:
            print(f"error: could not read HEAD from {bot_repo}", file=sys.stderr)
            return 2
        write_state(bot_repo, sha)
        print(f"Recorded sync point {sha[:7]} for {bot_repo}")
        return 0

    head = run_git(bot_repo, "rev-parse", "--short", "HEAD").strip() or "unknown"
    known = set(registered_commands(bot_repo))
    known_names = decorated_names(bot_repo / "cogs")
    report = Report()
    check_commands(known, report)
    check_card_links(report)
    check_citations(known, known_names, bot_repo, report)
    check_module_coverage(bot_repo, report)
    check_changes(bot_repo, args.since, report)

    print(f"SeanBot public site sync check")
    print(f"  site: {SITE_ROOT}   bot: {bot_repo} @ {head}\n")
    print(report.render(quiet=args.quiet))

    if report.failures:
        print(f"\n{report.failures} check(s) need attention.")
        return 1
    print("\nSite is in sync with the bot.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
