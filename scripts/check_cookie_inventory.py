"""Fail when the cookie policy stops describing what the site actually does.

`cookies.html` makes a short, checkable promise: no cookies, one localStorage theme key,
two sessionStorage cache keys, a single hardened dashboard session cookie, and no tracker.
Each is a fact about code in another file, and nothing ties them together - so an analytics
snippet or a "remember my last tab" key makes the page quietly false.

The gate reports an undocumented cookie or storage key, a key the table lists that
nothing touches any more, a kind mismatch, a key built from a variable and so unreadable,
an uninventoried storage API (IndexedDB, Cache Storage), a dashboard cookie the policy
does not know about, a sentence in `CLAIMS` that stopped being true, and a host a shipped
page loads but never names.

The inventory lives in the page: the table marked `data-site-inventory` is the source of
truth, read as `(kind, name)` rows, so adding a row there is how the gate stops
complaining.

Claims are matched against the page's prose with markup stripped, so a rewording
reports the claim as gone rather than retiring it silently; reads that name no
key, `scripts/` and dotfiles are ignored, and an exception opts out in place.
"""

from __future__ import annotations

import argparse
import html
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

SCRIPTS_DIR = Path(__file__).resolve().parent
SITE_ROOT = SCRIPTS_DIR.parent
DEFAULT_DASHBOARD = SITE_ROOT.parent / "dashboardv2"
POLICY_NAME = "cookies.html"

# The dashboard's own copy of the policy, rendered by Flask from the templates
# directory. The checker reads its inventory table and its sentences exactly as
# it reads the site's static page.
DASHBOARD_TEMPLATES = "templates"
DASHBOARD_POLICY = Path(DASHBOARD_TEMPLATES) / POLICY_NAME

# Stylesheets count as shipped source too. They are where an `@font-face`
# lives and where a `url()` or `@import` can reach a host no tag in the markup
# ever names, so leaving them out put both of those out of the checker's reach.
SOURCE_SUFFIXES = frozenset({".html", ".htm", ".js", ".mjs", ".css"})
JS_SUFFIXES = frozenset({".js", ".mjs"})

# `scripts/` holds the build tools (Node and Python) that never ship. A key in
# one of them is a build-time detail, not something a visitor's browser keeps.
# `_audit/` is the dashboard's captured-page scratch output: it is untracked, so
# CI never sees it, and it would otherwise put hosts in the inventory that no
# shipped page loads.
SKIP_DIRS = frozenset(
    {
        ".git",
        ".freebuff",
        ".probe",
        ".ruff_cache",
        ".venv",
        "__pycache__",
        "_audit",
        "instance",
        "node_modules",
        "scripts",
    }
)

# Scratch output a dev/build step leaves behind is not the shipped site.
TEMP_NAME_MARKERS = (".tmp.", "-tmp.", ".bak.")

KIND_COOKIE = "cookie"
KIND_LOCAL_STORAGE = "localStorage"
KIND_SESSION_STORAGE = "sessionStorage"
KIND_INDEXEDDB = "indexeddb"
KIND_CACHE = "cache"

# The spellings the policy table may use in its second cell.
KIND_ALIASES = {
    "cookie": KIND_COOKIE,
    "cookies": KIND_COOKIE,
    "localstorage": KIND_LOCAL_STORAGE,
    "sessionstorage": KIND_SESSION_STORAGE,
}

STORAGE_KINDS = (KIND_LOCAL_STORAGE, KIND_SESSION_STORAGE)

RULE_UNDOCUMENTED = "undocumented"
RULE_STALE = "stale"
RULE_KIND = "kind-mismatch"
RULE_DYNAMIC = "dynamic-name"
RULE_API = "uninventoried-api"
RULE_POLICY = "policy"
RULE_DASHBOARD = "dashboard"
RULE_CLAIM = "claim"
RULE_EXTERNAL = "external-host"
RULE_STORAGE = "storage-api"
RULE_MARKER = "allow-marker"
RULE_NAMES = (
    RULE_UNDOCUMENTED,
    RULE_STALE,
    RULE_KIND,
    RULE_DYNAMIC,
    RULE_API,
    RULE_POLICY,
    RULE_DASHBOARD,
    RULE_CLAIM,
    RULE_EXTERNAL,
    RULE_STORAGE,
)

# The page claims one dashboard cookie, and Flask names it `session` unless
# SESSION_COOKIE_NAME says otherwise. Adding a cookie to the dashboard fails
# here so the policy page and this set are updated together.
EXPECTED_DASHBOARD_COOKIES = frozenset({"session"})

# The browser-storage APIs the dashboard's page has to name when the panel uses
# them. IndexedDB and Cache Storage are absent on purpose: its table cannot
# express either, so a use is reported as uninventoried rather than documented.
DASHBOARD_STORAGE_LABELS = {
    KIND_COOKIE: (re.compile(r"\bcookies?\b", re.IGNORECASE), "cookies"),
    KIND_LOCAL_STORAGE: (re.compile(r"\blocalstorage\b", re.IGNORECASE), "localStorage"),
    KIND_SESSION_STORAGE: (re.compile(r"\bsessionstorage\b", re.IGNORECASE), "sessionStorage"),
}

# The site's own address, so a reference to itself is never something to name.
SELF_HOST_FILE = "CNAME"

# Loading a page means asking a host for a file or a response. These are the
# shapes that do that, and nothing else counts: a link a visitor clicks is a
# navigation, and a JSON-LD `@context` is a namespace, not a request. The tag
# regexes read the whole file rather than one line, so a wrapped tag still
# counts; only a URL split across lines is missed.
LOAD_ATTRIBUTE_RE = re.compile(r"""\b(?P<attr>src|data-src|srcset|poster)\s*=\s*(?P<q>["'])(?P<value>[^"']*)(?P=q)""", re.IGNORECASE)
LINK_TAG_RE = re.compile(r"<link\b(?P<attrs>[^>]*)>", re.IGNORECASE)
ATTR_RE = re.compile(r"""(?P<name>[A-Za-z-]+)\s*=\s*(?P<q>["'])(?P<value>[^"']*)(?P=q)""")
LOAD_RELS = frozenset({"stylesheet", "preconnect", "dns-prefetch", "preload", "prefetch", "modulepreload"})
CSS_URL_RE = re.compile(r"""url\(\s*["']?(?P<url>[^"')]+)["']?\s*\)""", re.IGNORECASE)
CSS_IMPORT_RE = re.compile(r"""@import\s+(?:url\()?\s*["'](?P<url>[^"')]+)["']""", re.IGNORECASE)
JS_LOAD_RE = re.compile(
    r"""\b(?:fetch|sendBeacon|importScripts)\s*\(\s*["'`](?P<url>[^"'`]+)["'`]|\.open\s*\(\s*["'][A-Z]+["']\s*,\s*(?P<url2>["'`][^"'`]+["'`])""",
    re.IGNORECASE,
)
JS_CONST_LOAD_RE = re.compile(
    r"""\b(?:fetch|sendBeacon|importScripts)\s*\(\s*(?P<ident>[A-Za-z_$][\w$]*)\s*[,)]|\.open\s*\(\s*["'][A-Z]+["']\s*,\s*(?P<ident2>[A-Za-z_$][\w$]*)\s*\)""",
    re.IGNORECASE,
)
# A shipped data file holds the image URLs a page renders later, which is how
# a CDN can be reached without any tag ever naming it.
MEDIA_URL_RE = re.compile(r"""https?://[^\s"'`<>)]+\.(?:png|jpe?g|gif|webp|svg|avif|ico)""", re.IGNORECASE)
URL_RE = re.compile(r"""https?://[^\s"'`<>)]+""")
LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "0.0.0.0", "::1"})

MARKER_ATTR = "data-site-inventory"
MARKER_RE = re.compile(r"cookie-inventory:\s*allow(?P<body>[^\n]*)", re.IGNORECASE)

TABLE_RE = re.compile(r"<table\b(?P<attrs>[^>]*)>(?P<body>.*?)</table>", re.DOTALL | re.IGNORECASE)
ROW_RE = re.compile(r"<tr\b[^>]*>(?P<body>.*?)</tr>", re.DOTALL | re.IGNORECASE)
CELL_RE = re.compile(r"<t[dh]\b[^>]*>(?P<body>.*?)</t[dh]>", re.DOTALL | re.IGNORECASE)
CODE_RE = re.compile(r"<code>(?P<name>[^<]+)</code>", re.IGNORECASE)
TAG_RE = re.compile(r"<[^>]+>")

COOKIE_ASSIGN_RE = re.compile(r"""document\s*\.\s*cookie\s*=\s*(?P<q>['"`])(?P<name>[^=;'"`$]*)=""")
COOKIE_ANY_RE = re.compile(r"document\s*\.\s*cookie")
COOKIE_STORE_RE = re.compile(r"""cookieStore\s*\.\s*set\s*\(""")

STORAGE_CALL_RE = re.compile(
    r"""(?P<store>localStorage|sessionStorage)\s*\.\s*(?P<method>setItem|getItem|removeItem)\s*\("""
)
STORAGE_INDEX_RE = re.compile(
    r"""(?P<store>localStorage|sessionStorage)\s*\[\s*(?P<q>['"])(?P<key>[^'"\]]*)(?P=q)\s*\]"""
)
STORAGE_PROP_RE = re.compile(
    r"""(?P<store>localStorage|sessionStorage)\s*\.\s*(?P<key>[A-Za-z_$][\w$]*)\s*=(?!=)"""
)
STORAGE_MEMBERS = frozenset({"setItem", "getItem", "removeItem", "clear", "key", "length"})

INDEXEDDB_RE = re.compile(r"""indexedDB\s*\.\s*open\s*\(\s*(?P<q>['"`])(?P<name>[^'"`]*)(?P=q)""")
INDEXEDDB_ANY_RE = re.compile(r"indexedDB")
CACHE_OPEN_RE = re.compile(r"""caches\s*\.\s*open\s*\(\s*(?P<q>['"`])(?P<name>[^'"`]*)(?P=q)""")
CACHE_ANY_RE = re.compile(r"caches\s*\.\s*open\s*\(")

SET_COOKIE_RE = re.compile(r"""set_cookie\s*\(\s*(?P<q>['"])(?P<name>[^'"]+)(?P=q)""")
# Flask spells this as a plain assignment, a config-attribute assignment, a
# keyword argument, or a dict key, so accept all four shapes.
SESSION_COOKIE_NAME_RE = re.compile(
    r"""SESSION_COOKIE_NAME['"]?\s*\]?\s*[=:]\s*(?P<q>['"])(?P<name>[^'"]+)(?P=q)"""
)

CONST_STRING_RE = re.compile(
    r"""\b(?:const|let|var)\s+(?P<name>[A-Za-z_$][\w$]*)\s*=\s*(?P<q>['"`])(?P<value>[^'"`]*)(?P=q)"""
)
IDENT_RE = re.compile(r"[A-Za-z_$][\w$]*")


@dataclass
class Usage:
    """One place the code touches a cookie or a storage key."""

    kind: str
    name: str | None
    path: Path
    line: int
    api: str
    snippet: str = ""


@dataclass
class Finding:
    """One thing the gate objects to, on one line."""

    rule: str
    path: Path
    line: int
    label: str
    name: str | None = None
    snippet: str = ""
    count: int = 1
    detail: str = ""
    exempted: bool = False

    def describe(self, root: Path, *extra_roots: Path) -> str:
        """The finding on one line, relative to whichever checkout holds it."""
        where = self.path
        for candidate in (root, *extra_roots):
            try:
                where = self.path.relative_to(candidate)
                break
            except ValueError:
                continue
        head = f"{self.rule}  {where}:{self.line}  {self.label}"
        if self.count > 1:
            head += f" x{self.count}"
        if self.detail:
            return f"{head}\n    {self.detail}"
        return head


def re_ci(pattern: str) -> re.Pattern:
    return re.compile(pattern, re.IGNORECASE)


@dataclass(frozen=True)
class Fact:
    """One setting that makes a sentence on the policy page true.

    `pattern` is what the code has to keep saying, `label` is how to describe it
    to a reader, and `report` finds the line holding the current value so a
    mismatch can quote it back instead of only complaining.
    """

    pattern: re.Pattern
    label: str
    report: re.Pattern


@dataclass(frozen=True)
class Claim:
    """One sentence from the policy page, and the facts that keep it honest."""

    phrase: re.Pattern
    why: str
    site_facts: tuple[Fact, ...] = ()
    site_forbids: tuple[Fact, ...] = ()
    dashboard_facts: tuple[Fact, ...] = ()
    dashboard_forbids: tuple[Fact, ...] = ()
    forbids_inventory_kind: str | None = None


def config_true(key: str) -> Fact:
    """A Flask flag set to True, spelled as a plain, attribute or keyword assignment."""
    return Fact(
        pattern=re.compile(rf"\b{key}['\"]?\s*\]?\s*[=:]\s*True"),
        label=f"{key} is still set to True",
        report=re.compile(rf".*\b{key}\b.*"),
    )


def config_value(key: str, value: str) -> Fact:
    """A Flask setting set to one particular string value."""
    return Fact(
        pattern=re.compile(rf"\b{key}['\"]?\s*\]?\s*[=:]\s*['\"]{re.escape(value)}['\"]", re.IGNORECASE),
        label=f"{key} is still {value}",
        report=re.compile(rf".*\b{key}\b.*"),
    )


def referenced(host_pattern: str, label: str) -> Fact:
    """A host the markup has to load from, rather than merely mention.

    A sentence naming a service is satisfied by a real request: an attribute or
    a URL literal pointing at the host, not by the host's name appearing in the
    page's own prose.
    """
    return Fact(
        pattern=re.compile(rf"""(?:href|src)\s*=\s*["'][^"']*{host_pattern}|['"]https?://{host_pattern}"""),
        label=label,
        report=re.compile(rf".*{host_pattern}.*"),
    )


def forbidden(pattern: str, label: str) -> Fact:
    """Something a sentence promises is absent, so finding it is the failure."""
    compiled = re.compile(pattern, re.IGNORECASE)
    return Fact(pattern=compiled, label=label, report=compiled)


# Analytics, advertising and tracking snippets by their telltale host or init
# call. A hit is not proof of tracking, but it is never something to add to a
# site whose policy says there is none, so the reader confirms it by hand.
TRACKER_PATTERNS = (
    r"googletagmanager\.com",
    r"google-analytics\.com",
    r"analytics\.google\.com",
    r"plausible\.io",
    r"posthog\.com",
    r"mixpanel\.com",
    r"hotjar\.com",
    r"clarity\.ms",
    r"doubleclick\.net",
    r"connect\.facebook\.net",
    r"umami\.is",
    r"segment\.(?:io|com)",
    r"datalayer\s*\.push",
    r"gtag\s*\(",
    r"fbq\s*\(",
    r"_paq\s*\.push",
)
TRACKER_FACTS = tuple(forbidden(pattern, "an analytics or tracking snippet") for pattern in TRACKER_PATTERNS)

COOKIE_WRITE_FACTS = (
    forbidden(r"document\s*\.\s*cookie\s*=", "a cookie write through document.cookie"),
    forbidden(r"cookieStore\s*\.\s*set\s*\(", "a cookie write through the Cookie Store API"),
)

# Every claim pairs a sentence with the settings that make it true. Keep the
# phrase loose enough to survive a rewrap or a change of wording that means the
#
# same thing, and exact enough that dropping the promise fails the check.
CLAIMS: tuple[Claim, ...] = (
    Claim(
        phrase=re_ci(r"sets\s+no\s+cookies\s+at\s+all"),
        why="section 1.1 says this website sets no cookies at all",
        site_forbids=COOKIE_WRITE_FACTS,
        forbids_inventory_kind=KIND_COOKIE,
    ),
    Claim(
        phrase=re_ci(r"no\s+analytics,\s+advertising,\s+or\s+tracking\s+cookies\s+or\s+pixels"),
        why="section 1.1 says there are no analytics, advertising or tracking cookies or pixels",
        site_forbids=TRACKER_FACTS,
    ),
    Claim(
        phrase=re_ci(r"serves\s+its\s+own\s+typefaces"),
        why="section 1.2 says the site serves its own typefaces from its own files",
        site_facts=(
            Fact(
                pattern=re.compile(r"@font-face"),
                label="a stylesheet still declares the face",
                report=re.compile(r".*@font-face.*"),
            ),
            Fact(
                pattern=re.compile(r"url\(\s*['\"]?assets/fonts/inter-latin\.woff2"),
                label="the Inter face still comes from the site's own assets/fonts directory",
                report=re.compile(r".*assets/fonts/.*"),
            ),
        ),
        # The point of the sentence: a font request must never leave this
        # origin, so the two hosts it used to come from are forbidden outright.
        site_forbids=(forbidden(r"fonts\.googleapis\.com|fonts\.gstatic\.com", "a third-party font host"),),
    ),
    Claim(
        phrase=re_ci(r"serves\s+the\s+Phosphor\s+icon\s+stylesheets"),
        why="section 1.2 names unpkg as serving the Phosphor icon stylesheets",
        site_facts=(referenced(r"unpkg\.com", "the pages still request Phosphor from unpkg.com"),),
    ),
    Claim(
        phrase=re_ci(r"serves\s+any\s+community\s+icon"),
        why="section 1.2 says a community icon comes from Discord's CDN",
        site_facts=(
            Fact(
                pattern=re.compile(r"server\.icon\b"),
                label="the community cards still render a data-supplied icon URL",
                report=re.compile(r".*server\.icon\b.*"),
            ),
        ),
    ),
    Claim(
        phrase=re_ci(r"answers\s+the\s+request\s+for\s+the\s+live\s+server\s+count"),
        why="section 1.2 says the dashboard answers the server-count request",
        site_facts=(
            Fact(
                pattern=re.compile(r"""['"]https?://dashboard-seanbo\.vercel\.app"""),
                label="the server count still comes from a dashboard URL in the site's own code",
                report=re.compile(r".*dashboard-seanbo\.vercel\.app.*"),
            ),
        ),
    ),
    Claim(
        phrase=re_ci(r"sends\s+no\s+cookies\s+and\s+no\s+credentials"),
        why="section 1.2 says the server-count request is anonymous",
        site_forbids=(forbidden(r"credentials\s*:\s*['\"]include", "a credentialed cross-site fetch"),),
        dashboard_forbids=(
            forbidden(r"Access-Control-Allow-Credentials", "a CORS header that would let cookies ride along"),
        ),
    ),
    Claim(
        phrase=re_ci(r"set\s+as\s+HttpOnly,\s+Secure,\s+and\s+SameSite=Lax"),
        why="section 1.3 promises a hardened session cookie",
        dashboard_facts=(
            config_true("SESSION_COOKIE_HTTPONLY"),
            config_true("SESSION_COOKIE_SECURE"),
            config_value("SESSION_COOKIE_SAMESITE", "Lax"),
        ),
    ),
    Claim(
        phrase=re_ci(r"(eight|8)\s+hours\s+have\s+passed\s+since\s+sign-in"),
        why="section 1.3 says the session cookie lasts eight hours",
        dashboard_facts=(
            Fact(
                pattern=re.compile(r"PERMANENT_SESSION_LIFETIME\s*=\s*timedelta\(\s*hours\s*=\s*8\s*\)"),
                label="PERMANENT_SESSION_LIFETIME is still timedelta(hours=8)",
                report=re.compile(r".*PERMANENT_SESSION_LIFETIME.*"),
            ),
        ),
    ),
    Claim(
        phrase=re_ci(r"no\s+third-party\s+tracker\s+runs\s+on\s+it"),
        why="section 1.3 says no third-party tracker runs on the dashboard",
        dashboard_forbids=TRACKER_FACTS,
    ),
)

# The dashboard's own page promises less than the site's, because there is less
# to say: one cookie, no trackers, and the handful of third-party files the
# panel loads. Each sentence is paired with the dashboard setting behind it the
# same way the site's sentences are.
DASHBOARD_CLAIMS: tuple[Claim, ...] = (
    Claim(
        phrase=re_ci(r"set\s+as\s+HttpOnly,\s+Secure,\s+and\s+SameSite=Lax"),
        why="the dashboard page promises a hardened session cookie",
        dashboard_facts=(
            config_true("SESSION_COOKIE_HTTPONLY"),
            config_true("SESSION_COOKIE_SECURE"),
            config_value("SESSION_COOKIE_SAMESITE", "Lax"),
        ),
    ),
    Claim(
        phrase=re_ci(r"(eight|8)\s+hours\s+have\s+passed\s+since\s+sign-in"),
        why="the dashboard page says the session cookie lasts eight hours",
        dashboard_facts=(
            Fact(
                pattern=re.compile(r"PERMANENT_SESSION_LIFETIME\s*=\s*timedelta\(\s*hours\s*=\s*8\s*\)"),
                label="PERMANENT_SESSION_LIFETIME is still timedelta(hours=8)",
                report=re.compile(r".*PERMANENT_SESSION_LIFETIME.*"),
            ),
        ),
    ),
    Claim(
        phrase=re_ci(r"no\s+analytics,\s+advertising,\s+or\s+tracking\s+cookies\s+or\s+pixels"),
        why="the dashboard page says there are no analytics, advertising or tracking cookies or pixels",
        dashboard_forbids=TRACKER_FACTS,
    ),
    Claim(
        phrase=re_ci(r"no\s+third-party\s+tracker\s+runs\s+on\s+the\s+dashboard"),
        why="the dashboard page says no third-party tracker runs on it",
        dashboard_forbids=TRACKER_FACTS,
    ),
    Claim(
        phrase=re_ci(r"serves\s+its\s+own\s+typefaces"),
        why="the dashboard page says the panel serves its own typefaces from its own files",
        dashboard_facts=(
            Fact(
                pattern=re.compile(r"@font-face\s*\{[^}]*font-family:\s*['\"]Inter['\"]"),
                label="the panel still declares its own Inter face",
                report=re.compile(r".*font-family:\s*['\"]Inter['\"].*"),
            ),
            Fact(
                pattern=re.compile(r"@font-face\s*\{[^}]*font-family:\s*['\"]Plus Jakarta Sans['\"]"),
                label="the panel still declares its own Plus Jakarta Sans face",
                report=re.compile(r".*font-family:\s*['\"]Plus Jakarta Sans['\"].*"),
            ),
            Fact(
                pattern=re.compile(r"url\(\s*['\"]?\.\./fonts/inter-latin\.woff2"),
                label="the Inter face still comes from the panel's own static/fonts directory",
                report=re.compile(r".*\.\./fonts/.*"),
            ),
        ),
        dashboard_forbids=(
            forbidden(r"fonts\.googleapis\.com|fonts\.gstatic\.com", "a third-party font host"),
        ),
    ),
    Claim(
        phrase=re_ci(r"serves\s+the\s+Phosphor\s+icon\s+stylesheets"),
        why="the dashboard page names unpkg as serving the Phosphor icons",
        dashboard_facts=(
            referenced(r"unpkg\.com", "the dashboard still requests Phosphor from unpkg.com"),
        ),
    ),
    Claim(
        phrase=re_ci(r"serves\s+Chart\.js\s+for\s+the\s+analytics\s+charts"),
        why="the dashboard page names cdnjs as serving Chart.js",
        dashboard_facts=(
            referenced(r"cdnjs\.cloudflare\.com", "the dashboard still requests Chart.js from cdnjs.cloudflare.com"),
        ),
    ),
    Claim(
        phrase=re_ci(r"serves\s+the\s+deck\s+builder's\s+drag-and-drop\s+library"),
        why="the dashboard page names jsDelivr as serving Sortable",
        dashboard_facts=(
            referenced(r"cdn\.jsdelivr\.net", "the dashboard still requests the sortable library from cdn.jsdelivr.net"),
        ),
    ),
    Claim(
        phrase=re_ci(r"serves\s+any\s+community\s+icon\s+or\s+emoji"),
        why="the dashboard page says Discord's CDN serves the icons and emoji it renders",
        dashboard_facts=(
            referenced(r"cdn\.discordapp\.com", "the dashboard still renders emoji from cdn.discordapp.com"),
        ),
    ),
)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def is_skipped(path: Path, root: Path) -> bool:
    """True for files that are not shipped: build tools, scratch output, dotfiles.

    The directory parts are read relative to ``root``, so a checkout that itself
    lives under a dot-directory is not mistaken for a tree of dotfiles.
    """
    try:
        parts = path.relative_to(root).parts
    except ValueError:
        parts = path.parts
    if any(part.startswith(".") for part in parts):
        return True
    if any(part in SKIP_DIRS for part in parts):
        return True
    if any(marker in path.name for marker in TEMP_NAME_MARKERS):
        return True
    if path.suffix.lower() not in SOURCE_SUFFIXES:
        return True
    return not path.is_file()


def iter_site_files(root: Path) -> list[Path]:
    if not root.is_dir():
        return []
    return [path for path in sorted(root.rglob("*")) if not is_skipped(path, root)]


@dataclass(frozen=True)
class ConstString:
    """One `const NAME = 'literal'` declaration, with the line it sits on."""

    line: int
    value: str


class ConstStrings:
    """The file's string constants, resolved to the declaration nearest above the use.

    One flat table keyed by name is not enough. `index.js` declares `const
    CACHE_KEY` once per section - one for the community deck, one for the live
    server count - and a table keyed by name alone credits every storage call in
    the file to whichever section came first. The second section's key then
    reads as unused while the first reads as over-used, and the page is told to
    delete a row that is still true and add one that looks like a duplicate.

    A use above every declaration of that name (hoisting, or a name this scan
    cannot see) falls back to the first declaration in the file, so the caller
    still gets an answer instead of a silent None.
    """

    def __init__(self, text: str) -> None:
        self._by_name: dict[str, list[ConstString]] = {}
        for match in CONST_STRING_RE.finditer(text):
            value = match.group("value")
            # `const KEYS = 'head' + 'er'` must not resolve to 'head', so the
            # literal has to end the expression rather than feed into an operator.
            tail = text[match.end():].lstrip(" \t")
            if "$" in value or (tail and tail[0] not in ";,)\n\r"):
                continue
            line = text.count("\n", 0, match.start()) + 1
            self._by_name.setdefault(match.group("name"), []).append(ConstString(line, value))

    def resolve(self, name: str, line: int) -> str | None:
        """What ``name`` is bound to at ``line``, or None when it is not a literal."""
        declarations = self._by_name.get(name)
        if not declarations:
            return None
        nearest: ConstString | None = None
        for declaration in declarations:
            if declaration.line > line:
                break
            nearest = declaration
        return (nearest or declarations[0]).value


def first_argument(line: str, index: int, consts: ConstStrings, number: int) -> tuple[str | None, bool]:
    """(name, readable) for the first argument at or after ``index``.

    A string literal or a constant bound to one is readable. Anything built from
    a variable, or a template with a substitution, is not: the value still lands
    in the browser, so the reader has to document it by hand.
    """
    rest = line[index:]
    stripped = rest.lstrip()
    if not stripped:
        return None, False
    char = stripped[0]
    if char in "\"'`":
        end = stripped.find(char, 1)
        if end == -1:
            return None, False
        value = stripped[1:end]
        if char == "`" and "${" in value:
            return None, False
        return (value or None), True
    match = IDENT_RE.match(stripped)
    if match:
        value = consts.resolve(match.group(0), number)
        if value is not None:
            return value, True
    return None, False


def line_usages(line: str, number: int, path: Path, consts: ConstStrings) -> list[Usage]:
    """Every cookie or storage touch on one line of a shipped file."""
    found: list[Usage] = []
    stripped = line.strip()

    if COOKIE_ANY_RE.search(line):
        assignment = COOKIE_ASSIGN_RE.search(line)
        found.append(
            Usage(KIND_COOKIE, assignment.group("name") if assignment else None, path, number, "document.cookie", stripped)
        )

    for match in COOKIE_STORE_RE.finditer(line):
        name, readable = first_argument(line, match.end(), consts, number)
        found.append(Usage(KIND_COOKIE, name if readable else None, path, number, "cookieStore.set", stripped))

    for match in STORAGE_CALL_RE.finditer(line):
        name, readable = first_argument(line, match.end(), consts, number)
        kind = match.group("store")
        found.append(Usage(kind, name if readable else None, path, number, f"{kind}.{match.group('method')}", stripped))

    for match in STORAGE_INDEX_RE.finditer(line):
        found.append(Usage(match.group("store"), match.group("key"), path, number, "subscript", stripped))

    for match in STORAGE_PROP_RE.finditer(line):
        if match.group("key") in STORAGE_MEMBERS:
            continue
        found.append(Usage(match.group("store"), match.group("key"), path, number, "property", stripped))

    if INDEXEDDB_ANY_RE.search(line):
        named = INDEXEDDB_RE.search(line)
        found.append(
            Usage(KIND_INDEXEDDB, named.group("name") if named else None, path, number, "indexedDB", stripped)
        )

    if CACHE_ANY_RE.search(line):
        named = CACHE_OPEN_RE.search(line)
        found.append(Usage(KIND_CACHE, named.group("name") if named else None, path, number, "caches.open", stripped))

    return found


def scan_text(text: str, path: Path) -> list[Usage]:
    consts = ConstStrings(text)
    usages: list[Usage] = []
    for number, line in enumerate(text.splitlines(), start=1):
        usages.extend(line_usages(line, number, path, consts))
    return usages


def scan_file(path: Path) -> list[Usage]:
    return scan_text(read(path), path)


@dataclass
class Evidence:
    """The shipped text of one checkout, and a way to point at the line that proves it."""

    root: Path
    texts: list[tuple[Path, str]] = field(default_factory=list)

    def has(self, pattern: re.Pattern, skip: Path | None = None) -> bool:
        """Whether any scanned file matcher, optionally leaving one out.

        `skip` is how a policy page is kept from quoting itself back as the
        evidence for its own sentence.
        """
        return any(pattern.search(text) for path, text in self.texts if path != skip)

    def locate(self, pattern: re.Pattern, skip: Path | None = None) -> tuple[Path, int, str] | None:
        """The first line anywhere in the checkout matching ``pattern``.

        `skip` leaves out one file, which the claims use to keep the policy page
        from quoting itself back as the evidence for its own sentence.
        """
        for path, text in self.texts:
            if skip is not None and path == skip:
                continue
            for number, line in enumerate(text.splitlines(), start=1):
                if pattern.search(line):
                    return path, number, line.strip()
        return None


def scan_site(site: Path) -> tuple[list[Usage], Evidence]:
    """Usages from the shipped files, plus the text the page's claims are read against."""
    evidence = Evidence(site)
    usages: list[Usage] = []
    for path in iter_site_files(site):
        text = read(path)
        evidence.texts.append((path, text))
        usages.extend(scan_text(text, path))
    return usages, evidence


@dataclass
class Policy:
    """What `cookies.html` promises."""

    path: Path
    # (kind, name) -> the line of the policy page that lists it
    inventory: dict[tuple[str, str], int]
    inventory_line: int | None
    documented_cookies: set[str]
    findings: list[Finding]


def parse_policy(path: Path) -> Policy:
    inventory: dict[tuple[str, str], int] = {}
    documented_cookies: set[str] = set()
    findings: list[Finding] = []
    inventory_line: int | None = None

    if not path.is_file():
        return Policy(
            path,
            inventory,
            None,
            documented_cookies,
            [Finding(RULE_POLICY, path, 1, f"{POLICY_NAME} is missing")],
        )

    text = read(path)
    for table in TABLE_RE.finditer(text):
        marked = MARKER_ATTR in table.group("attrs")
        if marked:
            inventory_line = text.count("\n", 0, table.start()) + 1
        for row in ROW_RE.finditer(table.group("body")):
            body = row.group("body")
            if "<th" in body.lower():
                continue
            cells = [match.group("body") for match in CELL_RE.finditer(body)]
            name_match = CODE_RE.search(cells[0]) if cells else None
            if name_match is None:
                continue
            name = name_match.group("name").strip()
            line = text.count("\n", 0, row.start()) + 1
            kind = None
            if len(cells) > 1:
                kind_word = TAG_RE.sub(" ", cells[1]).split()
                kind = KIND_ALIASES.get(kind_word[0].lower().rstrip(",")) if kind_word else None
            if kind is None:
                findings.append(
                    Finding(
                        RULE_POLICY,
                        path,
                        line,
                        f"row '{name}' has no readable stored-in cell",
                        name=name,
                        detail="start the second cell with Cookie, localStorage or sessionStorage",
                    )
                )
                continue
            if kind == KIND_COOKIE:
                documented_cookies.add(name)
            if marked:
                inventory[(kind, name)] = line

    if inventory_line is None:
        findings.append(
            Finding(
                RULE_POLICY,
                path,
                1,
                f"no {MARKER_ATTR} table found",
                detail="mark the site's inventory table with the attribute, or this gate has nothing to check against",
            )
        )

    return Policy(path, inventory, inventory_line, documented_cookies, findings)


def usage_label(usage: Usage) -> str:
    if usage.kind == KIND_COOKIE:
        return f"cookie '{usage.name}' ({usage.api})"
    if usage.name is None:
        return f"{usage.kind} key via {usage.api}"
    return f"{usage.kind} key '{usage.name}'"


def usage_findings(usages: list[Usage], policy: Policy) -> list[Finding]:
    """Undocumented and unreadable uses, one report per key rather than per line."""
    findings: list[Finding] = []
    seen: dict[tuple[str, str], Finding] = {}

    for usage in usages:
        if usage.kind in (KIND_INDEXEDDB, KIND_CACHE):
            api = "IndexedDB" if usage.kind == KIND_INDEXEDDB else "Cache Storage"
            named = f" '{usage.name}'" if usage.name else ""
            findings.append(
                Finding(
                    RULE_API,
                    usage.path,
                    usage.line,
                    f"{api} in use{named}",
                    name=usage.name,
                    snippet=usage.snippet,
                    detail=(
                        "the policy's table cannot express this; add it to the prose on the policy page, "
                        f"then opt this line out with `cookie-inventory: allow {RULE_API} -- <reason>`"
                    ),
                )
            )
            continue

        if usage.name is None:
            findings.append(
                Finding(
                    RULE_DYNAMIC,
                    usage.path,
                    usage.line,
                    f"{usage.kind} key whose name is not a literal ({usage.api})",
                    snippet=usage.snippet,
                    detail=(
                        "name it on the same line as the call, or opt out with "
                        f"`cookie-inventory: allow {RULE_DYNAMIC} -- <reason>`"
                    ),
                )
            )
            continue

        if (usage.kind, usage.name) in policy.inventory:
            continue

        existing = seen.get((usage.kind, usage.name))
        if existing is not None:
            existing.count += 1
            continue

        same_name = [kind for kind, listed in policy.inventory if listed == usage.name]
        if same_name:
            detail = (
                f"the policy lists it as {same_name[0]}; align the table row or the code"
            )
            rule = RULE_KIND
        elif usage.kind == KIND_COOKIE and usage.name in policy.documented_cookies:
            detail = "the policy documents this cookie for the dashboard, not for this site"
            rule = RULE_UNDOCUMENTED
        elif usage.kind == KIND_COOKIE:
            detail = f"add a row to the {MARKER_ATTR} table in {POLICY_NAME} with Cookie in the stored-in cell"
            rule = RULE_UNDOCUMENTED
        else:
            detail = (
                f"add a row to the {MARKER_ATTR} table in {POLICY_NAME} with {usage.kind} in the stored-in cell"
            )
            rule = RULE_UNDOCUMENTED

        finding = Finding(rule, usage.path, usage.line, usage_label(usage), name=usage.name, snippet=usage.snippet, detail=detail)
        seen[(usage.kind, usage.name)] = finding
        findings.append(finding)

    return findings


def stale_findings(usages: list[Usage], policy: Policy) -> list[Finding]:
    """Rows the policy lists that nothing in the site touches any more."""
    used = {(usage.kind, usage.name) for usage in usages}
    findings: list[Finding] = []
    for (kind, name), line in sorted(policy.inventory.items()):
        if (kind, name) in used:
            continue
        findings.append(
            Finding(
                RULE_STALE,
                policy.path,
                line,
                f"'{name}' is listed as {kind}, but the site never touches it",
                name=name,
                detail=f"drop the row, or point the code back at it; this page claims it is in use",
            )
        )
    return findings


def dashboard_files(dashboard: Path) -> list[Path]:
    return [
        path
        for path in sorted(dashboard.rglob("*"))
        if path.is_file()
        and not any(part in SKIP_DIRS for part in path.parts)
        and not any(marker in path.name for marker in TEMP_NAME_MARKERS)
        and path.suffix.lower() in (".py", ".js", ".html", ".css")
    ]


def scan_dashboard_cookies(evidence: Evidence, documented_cookies: set[str]) -> list[Finding]:
    """The dashboard half: one session cookie, and no other cookie it does not document."""
    findings: list[Finding] = []
    dashboard = evidence.root

    for path, text in evidence.texts:
        for match in SET_COOKIE_RE.finditer(text):
            name = match.group("name")
            if name in EXPECTED_DASHBOARD_COOKIES:
                continue
            findings.append(
                Finding(
                    RULE_DASHBOARD,
                    path,
                    text.count("\n", 0, match.start()) + 1,
                    f"the dashboard sets a cookie '{name}' the policy does not know about",
                    name=name,
                    detail=(
                        "add it to EXPECTED_DASHBOARD_COOKIES here and to the Cookie table on both "
                        f"{POLICY_NAME} pages"
                    ),
                )
            )
        for match in SESSION_COOKIE_NAME_RE.finditer(text):
            name = match.group("name")
            if name in EXPECTED_DASHBOARD_COOKIES:
                continue
            findings.append(
                Finding(
                    RULE_DASHBOARD,
                    path,
                    text.count("\n", 0, match.start()) + 1,
                    f"the dashboard renames its session cookie to '{name}'",
                    name=name,
                    detail=f"the policy page names the cookie; update both it and EXPECTED_DASHBOARD_COOKIES",
                )
            )

    for name in sorted(EXPECTED_DASHBOARD_COOKIES):
        if name not in documented_cookies:
            findings.append(
                Finding(
                    RULE_DASHBOARD,
                    dashboard,
                    1,
                    f"'{name}' is checked here but never documented on the policy page",
                    name=name,
                    detail=f"add a Cookie row for it to the table on the site's {POLICY_NAME}",
                )
            )

    return findings


def dashboard_policy_findings(dashboard: Path) -> tuple[Policy, list[Finding]]:
    """The dashboard's own page, and the cookies it lists against the ones it sets.

    Only the cookie rows are compared. The dashboard's storage keys are per-guild
    by construction -- `seanbot_embed_draft_backup_<guild>` and friends -- so its
    page describes them by category and this reader does not pretend otherwise.
    """
    path = dashboard / DASHBOARD_POLICY
    if not path.is_file():
        finding = Finding(
            RULE_DASHBOARD,
            path,
            1,
            f"the dashboard has no cookie policy page at {DASHBOARD_POLICY.as_posix()}",
            detail="the checker reads that page's inventory table, so it has to exist",
        )
        return Policy(path, {}, None, set(), []), [finding]

    policy = parse_policy(path)
    findings = list(policy.findings)
    documented = {name for kind, name in policy.inventory if kind == KIND_COOKIE}

    for name in sorted(EXPECTED_DASHBOARD_COOKIES - documented):
        findings.append(
            Finding(
                RULE_DASHBOARD,
                path,
                policy.inventory_line or 1,
                f"the dashboard sets a '{name}' cookie but its own page does not list it",
                name=name,
                detail="add a Cookie row to the inventory table on the dashboard's cookie page",
            )
        )

    for (kind, name), line in sorted(policy.inventory.items()):
        if kind != KIND_COOKIE or name in EXPECTED_DASHBOARD_COOKIES:
            continue
        findings.append(
            Finding(
                RULE_DASHBOARD,
                path,
                line,
                f"the dashboard's page lists a cookie '{name}' that the dashboard never sets",
                name=name,
                detail="drop the row, or add the name to EXPECTED_DASHBOARD_COOKIES if the app really sets it",
            )
        )

    return policy, findings


def dashboard_storage_findings(
    evidence: Evidence,
    policy_text: str,
    policy: Policy,
    policy_path: Path,
) -> tuple[list[Finding], dict[str, tuple[Path, int, str]]]:
    """Which browser-storage APIs the panel uses, and whether its page says so.

    The panel's markup and scripts are read for the same calls the site's are,
    with its own page left out: that page names these APIs in prose, and it must
    not be allowed to count itself as the code that uses them. IndexedDB and
    Cache Storage are reported rather than matched against the page, because the
    inventory table cannot express either. Python files are not read here at all:
    nothing a browser runs lives in one, and the panel's own tooling discusses
    these APIs in prose.

    Returns the findings and the APIs the panel does use, which the run prints.
    """
    findings: list[Finding] = []
    used: dict[str, tuple[Path, int, str]] = {}
    uninventoried: dict[str, list[Usage]] = {}

    for path, text in evidence.texts:
        # Only what a browser runs. A storage API named in a Python docstring or
        # a test's expected markup is prose about the panel, not the panel.
        if path == policy_path or path.suffix.lower() not in SOURCE_SUFFIXES:
            continue
        for usage in scan_text(text, path):
            if usage.kind in (KIND_INDEXEDDB, KIND_CACHE):
                uninventoried.setdefault(usage.kind, []).append(usage)
                continue
            used.setdefault(usage.kind, (usage.path, usage.line, usage.snippet))

    # The dashboard's cookie is set by the server rather than by a script, so the
    # app's own session cookie is what puts that API in use.
    if EXPECTED_DASHBOARD_COOKIES:
        used.setdefault(KIND_COOKIE, (evidence.root, 1, ""))

    for kind, usages in sorted(uninventoried.items()):
        first = usages[0]
        api = "IndexedDB" if kind == KIND_INDEXEDDB else "Cache Storage"
        finding = Finding(
            RULE_API,
            first.path,
            first.line,
            f"the dashboard uses {api}, which its page cannot list",
            name=kind,
            snippet=first.snippet,
            detail=(
                "describe it in the prose of the dashboard's cookie page, or opt the line out with "
                "`cookie-inventory: allow uninventoried-api -- <reason>`"
            ),
        )
        finding.count = len(usages)
        findings.append(finding)

    if not policy_text:
        return findings, used

    prose, _, _ = normalize_with_lines(policy_text)
    for kind in sorted(used):
        named = DASHBOARD_STORAGE_LABELS.get(kind)
        if named is None or named[0].search(prose):
            continue
        findings.append(
            Finding(
                RULE_STORAGE,
                policy_path,
                policy.inventory_line or 1,
                f"the dashboard uses {named[1]}, but its policy page never names it",
                name=named[1],
                detail="say which storage the panel uses, in its own words, on that page",
            )
        )

    return findings, used


def declared_allowances(line: str) -> tuple[set[str], set[str]]:
    """(rules, names) declared by markers on this line."""
    rules: set[str] = set()
    names: set[str] = set()
    for match in MARKER_RE.finditer(line):
        for token in re.split(r"[\s,]+", match.group("body").strip()):
            cleaned = token.strip().strip("`'\"").lower()
            if not cleaned:
                continue
            if cleaned in RULE_NAMES:
                rules.add(cleaned)
            else:
                names.add(cleaned)
    return rules, names


def apply_markers(findings: list[Finding]) -> tuple[list[Finding], list[Finding]]:
    """Mark exempted findings and report markers that name nothing recognised."""
    markers: list[Finding] = []
    for finding in findings:
        rules, names = declared_allowances(finding.snippet)
        if finding.rule in rules or (finding.name and finding.name.lower() in names):
            finding.exempted = True

    for finding in findings:
        if not MARKER_RE.search(finding.snippet):
            continue
        rules, names = declared_allowances(finding.snippet)
        if rules or (finding.name and finding.name.lower() in names):
            continue
        markers.append(
            Finding(
                RULE_MARKER,
                finding.path,
                finding.line,
                "allow marker names nothing",
                snippet=finding.snippet,
                detail="name a rule ("
                + ", ".join(RULE_NAMES)
                + ") or the key on that line, as in `cookie-inventory: allow dynamic-name -- <reason>`",
            )
        )
    return findings, markers


def normalize_fragment(line: str) -> str:
    """One source line as prose: markup out, entities decoded, case folded."""
    return re.sub(r"\s+", " ", html.unescape(TAG_RE.sub(" ", line))).strip().lower()


def normalize_with_lines(text: str) -> tuple[str, list[int], list[int]]:
    """(prose, starts, lines) for the page's sentences.

    A sentence on this page wraps across source lines and carries `<strong>` in
    the middle, so phrases are matched against the prose rather than the markup,
    and `starts` / `lines` map a hit back to the line a reader can go fix.
    """
    chunks: list[str] = []
    starts: list[int] = []
    numbers: list[int] = []
    offset = 0
    for number, line in enumerate(text.splitlines(), start=1):
        piece = normalize_fragment(line)
        if not piece:
            continue
        if chunks:
            chunks.append(" ")
            offset += 1
        starts.append(offset)
        numbers.append(number)
        chunks.append(piece)
        offset += len(piece)
    return "".join(chunks), starts, numbers


def line_for_offset(offset: int, starts: list[int], numbers: list[int]) -> int:
    line = numbers[0] if numbers else 1
    for start, number in zip(starts, numbers):
        if start > offset:
            break
        line = number
    return line


def line_text(text: str, number: int) -> str:
    lines = text.splitlines()
    if 1 <= number <= len(lines):
        return lines[number - 1].strip()
    return ""


def failed_fact(
    claim: Claim,
    fact: Fact,
    evidence: Evidence,
    subject: str,
    policy: Policy,
    line: int,
    snippet: str,
    skip: Path | None = None,
) -> Finding:
    """A setting a sentence depends on that the code no longer provides.

    The current value is quoted back when one exists somewhere other than the
    policy page, because that line is what a reader has to go and change.
    """
    hit = evidence.locate(fact.report, skip=skip)
    detail = f"{claim.why}, and that claim expects: {fact.label}"
    if hit is not None:
        path, hit_line, text = hit
        return Finding(
            RULE_CLAIM,
            path,
            hit_line,
            f"{subject} no longer matches this sentence: {fact.label}",
            snippet=text,
            detail=f"{detail}. The code reads: {text}",
        )
    return Finding(
        RULE_CLAIM,
        policy.path,
        line,
        f"{subject} no longer has: {fact.label}",
        snippet=snippet,
        detail=f"{detail}. Nothing in that checkout provides it now.",
    )


def forbidden_finding(claim: Claim, fact: Fact, hit: tuple[Path, int, str], subject: str) -> Finding:
    """Something a sentence promises is absent, found in the code."""
    path, line, text = hit
    return Finding(
        RULE_CLAIM,
        path,
        line,
        f"{subject} contains {fact.label}",
        snippet=text,
        detail=f"{claim.why}, so this cannot be here. The code reads: {text}",
    )


def claim_findings(
    claims: tuple[Claim, ...],
    policy_text: str,
    policy: Policy,
    site: Evidence | None,
    dashboard: Evidence | None,
    site_skip: Path | None = None,
    dashboard_skip: Path | None = None,
) -> list[Finding]:
    """The sentences that make a promise, checked against the settings that keep them.

    The two evidence trees are optional so the same reader can serve the site's
    page and the dashboard's. `site_skip` and `dashboard_skip` name the page
    being read, so a sentence is never proved by its own prose.
    """
    prose, starts, numbers = normalize_with_lines(policy_text)
    findings: list[Finding] = []

    for claim in claims:
        match = claim.phrase.search(prose)
        if match is None:
            findings.append(
                Finding(
                    RULE_CLAIM,
                    policy.path,
                    1,
                    f"the page no longer says: {claim.phrase.pattern}",
                    detail=(
                        f"{claim.why}, and this checker cannot verify a sentence it cannot find; "
                        f"if the reword was deliberate, update that claim in {Path(__file__).name}"
                    ),
                )
            )
            continue

        line = line_for_offset(match.start(), starts, numbers)
        snippet = line_text(policy_text, line)

        if claim.forbids_inventory_kind is not None:
            for (kind, name), row_line in sorted(policy.inventory.items()):
                if kind != claim.forbids_inventory_kind:
                    continue
                findings.append(
                    Finding(
                        RULE_CLAIM,
                        policy.path,
                        row_line,
                        f"the inventory lists {kind} '{name}' while the same page says {claim.why}",
                        name=name,
                        snippet=line_text(policy_text, row_line),
                        detail="drop the row or change the sentence, then update that claim",
                    )
                )

        if site is not None:
            for fact in claim.site_facts:
                if not site.has(fact.pattern, skip=site_skip):
                    findings.append(
                        failed_fact(claim, fact, site, "this site", policy, line, snippet, skip=site_skip)
                    )
            for fact in claim.site_forbids:
                hit = site.locate(fact.report, skip=site_skip)
                if hit is not None:
                    findings.append(forbidden_finding(claim, fact, hit, "this site"))

        if dashboard is not None:
            for fact in claim.dashboard_facts:
                if not dashboard.has(fact.pattern, skip=dashboard_skip):
                    findings.append(
                        failed_fact(claim, fact, dashboard, "the dashboard", policy, line, snippet, skip=dashboard_skip)
                    )
            for fact in claim.dashboard_forbids:
                hit = dashboard.locate(fact.report, skip=dashboard_skip)
                if hit is not None:
                    findings.append(forbidden_finding(claim, fact, hit, "the dashboard"))

    return findings


def host_of(url: str) -> str | None:
    """The host a URL points at, lowercased, or None when there is not one."""
    host = urlsplit(url).hostname
    return host.lower().rstrip(".") if host else None


def load_urls(text: str) -> list[tuple[int, str, str]]:
    """(offset, what it is, url) for every external URL a shipped file can load."""
    found: list[tuple[int, str, str]] = []
    consts = ConstStrings(text)

    for match in LOAD_ATTRIBUTE_RE.finditer(text):
        label = f"a {match.group('attr')} attribute"
        for url in URL_RE.finditer(match.group("value")):
            found.append((match.start("value") + url.start(), label, url.group(0)))

    for match in LINK_TAG_RE.finditer(text):
        attrs = {attr.group("name").lower(): attr.group("value") for attr in ATTR_RE.finditer(match.group("attrs"))}
        rels = set(attrs.get("rel", "").lower().split()) & LOAD_RELS
        href = attrs.get("href", "")
        if rels and href.lower().startswith(("http://", "https://")):
            found.append((match.start(), f"a <link rel={sorted(rels)[0]}> tag", href))

    for pattern, label in ((CSS_URL_RE, "a CSS url()"), (CSS_IMPORT_RE, "a CSS @import")):
        for match in pattern.finditer(text):
            if match.group("url").lower().startswith(("http://", "https://")):
                found.append((match.start(), label, match.group("url")))

    for match in JS_LOAD_RE.finditer(text):
        url = match.group("url") or (match.group("url2") or "").strip("'\"`")
        if url.lower().startswith(("http://", "https://")):
            found.append((match.start(), "a fetch call", url))

    # `fetch(ENDPOINT, ...)` with the URL in a const, which is how the shipped
    # site reaches the dashboard for its live server count.
    for match in JS_CONST_LOAD_RE.finditer(text):
        ident = match.group("ident") or match.group("ident2")
        line = text.count("\n", 0, match.start()) + 1
        url = consts.resolve(ident, line) or ""
        if url.lower().startswith(("http://", "https://")):
            found.append((match.start(), "a fetch call to a constant URL", url))

    return found


def media_urls(text: str) -> list[tuple[int, str, str]]:
    """Image URLs in a script, which a page renders later from its own data.

    Only scripts are read this way. Markup's image URLs are covered by the
    attribute rule above, and a `<meta property="og:image">` reference is
    fetched by whichever crawler reads the head, not by the page.
    """
    return [(match.start(), "an image URL in a data file", match.group(0)) for match in MEDIA_URL_RE.finditer(text)]


def self_hosts(site: Path) -> set[str]:
    """The site's own address, read from its CNAME file when there is one."""
    cname = site / SELF_HOST_FILE
    if not cname.is_file():
        return set()
    return {host for host in (host_of(f"//{line.strip()}") for line in read(cname).splitlines()) if host}


def loaded_hosts(site: Evidence, site_root: Path) -> dict[str, list[tuple[Path, int, str, str]]]:
    """Every host the shipped pages reach, and the loads that reach it.

    A reference to the site's own address, read from `CNAME`, is not something
    to document, and neither are loopback addresses.
    """
    skip = self_hosts(site_root) | LOCAL_HOSTS
    hosts: dict[str, list[tuple[Path, int, str, str]]] = {}
    for path, text in site.texts:
        loads = load_urls(text)
        if path.suffix.lower() in JS_SUFFIXES:
            loads = loads + media_urls(text)
        for offset, label, url in loads:
            host = host_of(url)
            if host is None or host in skip:
                continue
            line = text.count("\n", 0, offset) + 1
            hosts.setdefault(host, []).append((path, line, label, line_text(text, line)))
    return hosts


def external_host_findings(policy_text: str, hosts: dict[str, list[tuple[Path, int, str, str]]]) -> list[Finding]:
    """A host the pages reach that the policy page never names, once per host."""
    prose, _, _ = normalize_with_lines(policy_text)
    findings: list[Finding] = []
    for host, loads in sorted(hosts.items()):
        if host in prose:
            continue
        path, line, label, snippet = loads[0]
        finding = Finding(
            RULE_EXTERNAL,
            path,
            line,
            f"the pages load from '{host}' ({label}), which the policy never names",
            name=host,
            snippet=snippet,
            detail=(
                "name the service in section 1.2 of the policy page, or opt out with "
                f"`cookie-inventory: allow {host} -- <reason>` on that line"
            ),
        )
        finding.count = len(loads)
        findings.append(finding)
    return findings


@dataclass
class Result:
    """What one run found, and the counts a reader wants to see."""

    findings: list[Finding]
    notes: list[str]
    files: int
    rows: int
    claims: int
    dashboard_claims: int
    hosts: int
    dashboard_hosts: int
    dashboard_apis: int


def collect(site: Path, dashboard: Path) -> Result:
    """Run every rule over one site checkout and, when present, the dashboard's."""
    policy_path = site / POLICY_NAME
    policy = parse_policy(policy_path)
    policy_text = read(policy_path) if policy_path.is_file() else ""
    usages, site_evidence = scan_site(site)
    files = iter_site_files(site)

    hosts = loaded_hosts(site_evidence, site)

    findings: list[Finding] = list(policy.findings)
    findings.extend(usage_findings(usages, policy))
    findings.extend(stale_findings(usages, policy))

    notes: list[str] = []
    dashboard_evidence: Evidence | None = None
    dashboard_policy_path = dashboard / DASHBOARD_POLICY
    dashboard_claims = 0
    dashboard_hosts = 0
    dashboard_apis = 0
    if dashboard.is_dir():
        dashboard_evidence = Evidence(dashboard, [(path, read(path)) for path in dashboard_files(dashboard)])
        findings.extend(scan_dashboard_cookies(dashboard_evidence, policy.documented_cookies))

        # The dashboard's own page: its cookie rows, its sentences, and the hosts
        # it names. Its storage keys are described by category rather than
        # listed, so they are deliberately not compared one by one.
        dashboard_policy, page_findings = dashboard_policy_findings(dashboard)
        findings.extend(page_findings)
        dashboard_text = read(dashboard_policy_path) if dashboard_policy_path.is_file() else ""

        # Which browser-storage APIs the panel uses, and whether its page names
        # them. The keys themselves stay out of scope; the APIs cannot.
        storage_findings, used_apis = dashboard_storage_findings(
            dashboard_evidence, dashboard_text, dashboard_policy, dashboard_policy_path
        )
        findings.extend(storage_findings)
        dashboard_apis = len(used_apis)

        if dashboard_text:
            dashboard_claims = len(DASHBOARD_CLAIMS)
            findings.extend(
                claim_findings(
                    DASHBOARD_CLAIMS,
                    dashboard_text,
                    dashboard_policy,
                    None,
                    dashboard_evidence,
                    dashboard_skip=dashboard_policy_path,
                )
            )
            panel_hosts = loaded_hosts(dashboard_evidence, dashboard)
            dashboard_hosts = len(panel_hosts)
            findings.extend(external_host_findings(dashboard_text, panel_hosts))
        notes.append(f"dashboard checked at {dashboard}")
    else:
        notes.append(f"dashboard not checked (no checkout at {dashboard})")
        for name in sorted(EXPECTED_DASHBOARD_COOKIES):
            if name not in policy.documented_cookies:
                findings.append(
                    Finding(
                        RULE_DASHBOARD,
                        policy.path,
                        policy.inventory_line or 1,
                        f"'{name}' is expected as a dashboard cookie but is not documented",
                        name=name,
                        detail=f"add a Cookie row for it to the dashboard table in {POLICY_NAME}",
                    )
                )

    if policy_text:
        findings.extend(
            claim_findings(
                CLAIMS,
                policy_text,
                policy,
                site_evidence,
                dashboard_evidence,
                site_skip=policy.path,
                dashboard_skip=dashboard_policy_path if dashboard_evidence is not None else None,
            )
        )
        findings.extend(external_host_findings(policy_text, hosts))

    findings.sort(key=lambda finding: (str(finding.path), finding.line, finding.rule))
    findings, markers = apply_markers(findings)
    findings.extend(markers)
    findings = [finding for finding in findings if not finding.exempted]
    return Result(
        findings,
        notes,
        len(files),
        len(policy.inventory),
        len(CLAIMS),
        dashboard_claims,
        len(hosts),
        dashboard_hosts,
        dashboard_apis,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Fail when the site sets a cookie or a storage key that the cookie policy does not list, "
            "when the pages load from a host it never names, or when a sentence on either policy "
            "page no longer matches the code it describes."
        )
    )
    parser.add_argument("--site", type=Path, default=SITE_ROOT, help="site checkout to scan (default: this repository)")
    parser.add_argument(
        "--dashboard",
        type=Path,
        default=DEFAULT_DASHBOARD,
        help="dashboard checkout for the cookie half (default: ../dashboardv2, skipped when missing)",
    )
    args = parser.parse_args(argv)

    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

    site = args.site.resolve()
    dashboard = args.dashboard.resolve()
    result = collect(site, dashboard)

    print(f"Cookie policy check: {site}")
    print(f"  {result.files} shipped file(s) scanned, {result.rows} row(s) in the {MARKER_ATTR} table of {POLICY_NAME}")
    print(f"  {result.claims} sentence(s) on {POLICY_NAME} checked against the code they describe")
    if result.dashboard_claims:
        print(
            f"  {result.dashboard_claims} sentence(s) on the dashboard's {POLICY_NAME} "
            "checked against the dashboard code"
        )
    print(f"  {result.hosts} host(s) the site pages load from, each of which has to be named on the page")
    if result.dashboard_hosts:
        print(
            f"  {result.dashboard_hosts} host(s) the dashboard loads from, each of which has to be named "
            "on the dashboard's page"
        )
    if result.dashboard_apis:
        print(
            f"  {result.dashboard_apis} browser-storage API(s) the dashboard uses, each of which has to "
            "be named on its page"
        )
    for note in result.notes:
        print(f"  {note}")
    print()

    if not result.findings:
        where = f"{POLICY_NAME} promises" if not result.dashboard_claims else "both policy pages promise"
        print(f"No finding. The keys the site stores, the hosts it calls, and the sentences {where} all hold up.")
        return 0

    by_rule: dict[str, int] = {}
    for finding in result.findings:
        by_rule[finding.rule] = by_rule.get(finding.rule, 0) + 1
    summary = ", ".join(f"{count} {rule}" for rule, count in sorted(by_rule.items()))
    print(f"{len(result.findings)} finding(s): {summary}\n")
    for finding in result.findings:
        print(finding.describe(site, dashboard))
    print()
    print(
        f"Document a key in the {MARKER_ATTR} table of {POLICY_NAME}, name a host in the section that "
        "lists services, name each browser-storage API the dashboard uses on its page, or opt the line "
        "out in place with `cookie-inventory: allow <rule, key or host> -- <reason>`. "
        "A sentence that stopped being true is fixed by changing the page or the code, not by a marker."
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
