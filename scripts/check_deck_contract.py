"""Guard the field contract between the community deck and the public API.

The landing page's card stack is filled from one payload built by three files:
``get_public_servers`` in ``alert/cogs/web/web_server_cog.py`` (the bot serves the
fields), ``api_public_servers`` in ``dashboardv2/routes/public.py`` (the route
re-publishes them, rebuilding each entry from scratch), and ``index.js`` in ``bot-page``
(the deck renders them).

A field renamed on one side is silent. Nothing raises: the card builder reads a name that
is not in the payload, that card loses its text, and the page still renders - one blank
line where the server's own description should be. That is how this feature shipped
broken, with the site reading ``tagline`` while the API served ``description``.

One entry field is deliberately not served, and is named in ``SITE_ONLY_ENTRY_FIELDS``
with a reason. No local alias is allowed - the deck reads the served name, so a rename has
to happen on all three sides at once. A source the check cannot find is reported.

Run it as ``py bot-page/scripts/check_deck_contract.py --site bot-page --dashboard
dashboardv2 --bot alert``. Exits non-zero and lists every mismatch, or exits 0 when a
sibling tree is absent (a single-repo CI checkout).
"""

from __future__ import annotations

import argparse
import ast
import re
import sys
from pathlib import Path

# Entry fields the deck is allowed to read that the public API does not serve,
# with the reason each one exists. A field here is either an older local name
# kept working for a seed or a cached payload, or something only a hand-written
# seed carries. Neither can be served: the API has no such field.
SITE_ONLY_ENTRY_FIELDS = {
    "tags": (
        "optional labels a hand-written seed may carry; the API serves none, "
        "because a server's own copy is what gets reviewed and its tags are not"
    ),
}

# The API field the card's own text comes from. The deck has to read this one
# under the name the API serves it, or every card silently loses its text.
# Renaming the field is fine - it just has to be renamed here too, on purpose.
COPY_CONTRACT_KEY = "description"

# The deck is the block between these two section comments in index.js.
DECK_START_MARKER = "Communities using SeanBot deck"
DECK_END_MARKER = "Live server count"

_DECK_FIELD_READ = re.compile(r"\bserver\.([A-Za-z_$][A-Za-z0-9_$]*)")
_SEED_ENTRY_FIELD = re.compile(r"^ {5}([A-Za-z_][A-Za-z0-9_]*)\s+-\s+\S", re.MULTILINE)

_INDEX_JS = "index.js"
_SEED_JS = "servers-data.js"
_ROUTE_PY = Path("routes") / "public.py"
_BOT_PY = Path("cogs") / "web" / "web_server_cog.py"


def _read(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def deck_source(index_js: Path) -> str | None:
    """The deck's own section of index.js, or ``None`` when it cannot be found.

    Scoped to the section so a different ``server`` object elsewhere on the
    page cannot contribute fields to this contract.
    """
    source = _read(index_js)
    if source is None:
        return None
    start = source.find(DECK_START_MARKER)
    end = source.find(DECK_END_MARKER, start + 1) if start >= 0 else -1
    if start < 0 or end < 0:
        return None
    return source[start:end]


def deck_read_fields(index_js: Path) -> set[str] | None:
    """Every entry field the deck reads off a server object."""
    source = deck_source(index_js)
    if source is None:
        return None
    fields = set(_DECK_FIELD_READ.findall(source))
    return fields or None


def documented_entry_fields(seed_js: Path) -> set[str] | None:
    """Every field the seed file's header comment documents an entry as having.

    Read from the comment rather than the array: the array ships empty in
    production, and it is the comment a developer copies when pasting a real
    response in to preview the deck.
    """
    source = _read(seed_js)
    if source is None:
        return None
    header = source.split("*/", 1)[0]
    fields = set(_SEED_ENTRY_FIELD.findall(header))
    return fields or None


def _parse(path: Path) -> ast.Module | None:
    source = _read(path)
    if source is None:
        return None
    try:
        return ast.parse(source)
    except SyntaxError:
        return None


def _append_dict_keys(node: ast.AST, owner: str) -> set[str] | None:
    """Keys of the first ``<owner>.append({...})`` literal found under ``node``."""
    for call in ast.walk(node):
        if not isinstance(call, ast.Call):
            continue
        func = call.func
        if not isinstance(func, ast.Attribute) or func.attr != "append":
            continue
        target = func.value
        name = target.id if isinstance(target, ast.Name) else getattr(target, "attr", None)
        if name != owner or not call.args or not isinstance(call.args[0], ast.Dict):
            continue
        keys = {
            key.value
            for key in call.args[0].keys
            if isinstance(key, ast.Constant) and isinstance(key.value, str)
        }
        if keys:
            return keys
    return None


def _function(tree: ast.AST, name: str) -> ast.AST | None:
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            return node
    return None


def _action_branch(tree: ast.AST, action: str) -> ast.AST | None:
    """The ``elif action == "<action>":`` branch of a bot request handler."""
    for node in ast.walk(tree):
        if not isinstance(node, ast.If):
            continue
        test = node.test
        if not isinstance(test, ast.Compare) or len(test.ops) != 1:
            continue
        if not isinstance(test.ops[0], ast.Eq) or len(test.comparators) != 1:
            continue
        for side, other in ((test.left, test.comparators[0]), (test.comparators[0], test.left)):
            if isinstance(side, ast.Name) and isinstance(other, ast.Constant) and other.value == action:
                return node
    return None


def route_published_fields(public_py: Path) -> set[str] | None:
    """Every field the dashboard's public route puts back on each entry."""
    tree = _parse(public_py)
    if tree is None:
        return None
    handler = _function(tree, "api_public_servers")
    if handler is None:
        return None
    return _append_dict_keys(handler, "servers")


def bot_served_fields(cog_py: Path) -> set[str] | None:
    """Every field the bot's ``get_public_servers`` action serves."""
    tree = _parse(cog_py)
    if tree is None:
        return None
    branch = _action_branch(tree, "get_public_servers")
    if branch is None:
        return None
    return _append_dict_keys(branch, "showcase_servers")


def contract_findings(
    *,
    deck_reads: set[str],
    seed_documents: set[str],
    published: set[str],
    served: set[str],
    site_only: dict[str, str] = SITE_ONLY_ENTRY_FIELDS,
) -> list[str]:
    """Human-readable mismatches between the three sides of the payload."""
    findings: list[str] = []
    allowed = set(site_only)

    for field in sorted(deck_reads - published - allowed):
        findings.append(
            f"the deck reads entry field '{field}', which the public API does "
            "not serve: the card loses whatever that field carried, silently"
        )
    for field in sorted(seed_documents - published - allowed):
        findings.append(
            f"{_SEED_JS} documents entry field '{field}', which the public API "
            "does not serve: a seed pasted from a real response will not render "
            "it (serve it, or list it in SITE_ONLY_ENTRY_FIELDS with a reason)"
        )
    for field in sorted(published - served):
        findings.append(
            f"the public route publishes '{field}', which the bot does not "
            "send: the route would serve an empty string for it"
        )

    if COPY_CONTRACT_KEY not in published:
        findings.append(
            f"the public API no longer serves the card's text as "
            f"'{COPY_CONTRACT_KEY}': rename it here too, so the deck cannot "
            "drift onto a name nothing serves"
        )
    elif COPY_CONTRACT_KEY not in deck_reads:
        findings.append(
            f"the deck never reads '{COPY_CONTRACT_KEY}', the field the API "
            "serves the card's text under: every card would render blank"
        )

    for field in sorted(allowed - deck_reads - seed_documents):
        findings.append(
            f"'{field}' is listed in SITE_ONLY_ENTRY_FIELDS but nothing reads "
            "or documents it any more: drop it from the allow-list"
        )
    return findings


def _unreadable_findings(
    *, deck_reads, seed_documents, published, served
) -> list[str]:
    """Report a source this check could not read instead of passing it quietly."""
    findings: list[str] = []
    for value, description in (
        (deck_reads, f"the deck's section of {_INDEX_JS}"),
        (seed_documents, f"the documented entry shape in {_SEED_JS}"),
        (published, f"the entry the public route rebuilds in {_ROUTE_PY}"),
        (served, f"the public payload in {_BOT_PY}"),
    ):
        if not value:
            findings.append(f"could not read {description}: nothing was checked for it")
    return findings


def check(site_dir: Path, dashboard_dir: Path, bot_dir: Path) -> list[str] | None:
    """Findings for the given trees, or ``None`` when a tree is missing."""
    public_py = dashboard_dir / _ROUTE_PY
    cog_py = bot_dir / _BOT_PY
    if not public_py.exists() or not cog_py.exists():
        return None

    deck_reads = deck_read_fields(site_dir / _INDEX_JS)
    seed_documents = documented_entry_fields(site_dir / _SEED_JS)
    published = route_published_fields(public_py)
    served = bot_served_fields(cog_py)

    findings = _unreadable_findings(
        deck_reads=deck_reads,
        seed_documents=seed_documents,
        published=published,
        served=served,
    )
    if findings:
        return findings

    return contract_findings(
        deck_reads=deck_reads,
        seed_documents=seed_documents,
        published=published,
        served=served,
    )


def main(argv: list[str] | None = None) -> int:
    script = Path(__file__).resolve()
    site_default = script.parent.parent
    repo_default = site_default.parent
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--site",
        default=str(site_default),
        help="path to the site checkout (default: this repo)",
    )
    parser.add_argument(
        "--dashboard",
        default=str(repo_default / "dashboardv2"),
        help="path to the dashboard checkout (default: the sibling dashboardv2/)",
    )
    parser.add_argument(
        "--bot",
        default=str(repo_default / "alert"),
        help="path to the bot checkout (default: the sibling alert/)",
    )
    args = parser.parse_args(argv)

    site_dir = Path(args.site)
    dashboard_dir = Path(args.dashboard)
    bot_dir = Path(args.bot)
    missing = []
    if not (dashboard_dir / _ROUTE_PY).exists():
        missing.append(str(dashboard_dir))
    if not (bot_dir / _BOT_PY).exists():
        missing.append(str(bot_dir))
    if missing:
        print(
            "deck-contract: skipped - need the dashboardv2/ and alert/ trees "
            f"beside the site (missing {', '.join(missing)}); nothing was checked"
        )
        return 0

    findings = check(site_dir, dashboard_dir, bot_dir)
    if findings:
        for finding in findings:
            print(f"deck-contract: {finding}")
        print(f"deck-contract: {len(findings)} problem(s) found")
        return 1

    published = route_published_fields(dashboard_dir / _ROUTE_PY) or set()
    print(
        "deck-contract: OK - the deck, the public route and the bot agree on "
        f"{len(published)} field(s) ({', '.join(sorted(published))}), plus "
        f"{len(SITE_ONLY_ENTRY_FIELDS)} site-only field(s) the API never serves"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
