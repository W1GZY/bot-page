"""Tests for scripts/check_cookie_inventory.py, the cookie policy gate.

The gate makes two claims, and both need pinning: it **fails** when the site starts
storing something the policy page does not list, however that storage is spelled - a
cookie, a `setItem` call, a subscript, a property assignment, a name assembled from a
variable; and it **stays quiet** on everything the site already does - a key read through
a const, `localStorage.clear()`, enumeration, the build tools under `scripts/`, scratch
dotfiles, the dashboard's own session cookie, a navigation link, a canonical or `og:image`
reference, and the site's own address. It reads the hosts the pages reach as **loads
only**, so a `fetch` of a URL held in a constant and an icon URL in a data file both
count, while a link a visitor clicks does not.

A gate that cries wolf gets bypassed, which is worse than no gate at all, so the
false-alarm cases are here next to the detection cases. The fixtures are synthetic and
small so one rule can be read in isolation, and the last class runs the same check over
this real repository, because that is the claim the gate makes.

Run from the repository root or from scripts/:

    py -m unittest discover -s scripts -p "test_check_cookie_inventory.py"
"""

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parent
sys.path.insert(0, str(SCRIPTS_DIR))

import check_cookie_inventory as gate  # noqa: E402

HEADER = "<tr><th>Name</th><th>Stored in</th><th>What it does</th><th>Lasts until</th></tr>"
MARKED_OPEN = '<table class="cookie-table" data-site-inventory>'
PLAIN_OPEN = '<table class="cookie-table">'

HARDENING = """\
app.config.update(
    SESSION_COOKIE_SECURE=True,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax',
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
)
"""

# The sentences the gate reads, kept close to the real page: the host names sit
# in parentheses as they do there, one sentence carries a <strong> mid-phrase
# and one wraps across source lines, because those are the shapes the phrase
# matcher has to survive.
SENTENCES = """<p>This website sets <strong>no cookies at all</strong>.</p>
<p>We use no analytics, advertising, or tracking cookies or pixels.</p>
<p>The site serves its own typefaces, so no font request leaves this origin.</p>
<p>unpkg (unpkg.com) serves the Phosphor icon stylesheets.</p>
<p>Discord (cdn.discordapp.com) serves any community icon a card shows in the Communities section.</p>
<p>The SeanBot dashboard (dashboard-seanbo.vercel.app) answers the request for the live server count.</p>
<p>That request is anonymous: it sends no cookies and no credentials.</p>
<p>It is set as HttpOnly, Secure, and
SameSite=Lax, so page scripts cannot read it.</p>
<p>Eight hours have passed since sign-in, or you sign out.</p>
<p>Like this website, no third-party tracker runs on it.</p>"""

# A minimal shipped site that satisfies the sentences: the three third-party
# requests the page names, the stats endpoint, and one storage key to document.
CHROME = """<!DOCTYPE html>
<html><head>
<link rel="stylesheet" href="global.css">
<link rel="stylesheet" href="https://unpkg.com/@phosphor-icons/web@2.1.1/src/regular/style.css">
<script src="site.js" defer></script>
</head><body><img src="https://cdn.discordapp.com/icons/1/abc.png" alt=""></body></html>
"""

# The site's own stylesheet, which is where the face the sentence promises is
# declared. Its src is relative, so this adds no host to the inventory.
SITE_FONTS_CSS = """@font-face {
  font-family: 'Inter';
  font-style: normal;
  font-weight: 100 900;
  font-display: swap;
  src: url('assets/fonts/inter-latin.woff2') format('woff2');
  unicode-range: U+0000-00FF;
}
"""

SITE_JS = "const STATS_ENDPOINT = 'https://dashboard-seanbo.vercel.app/api/public/stats';\nfetch(STATS_ENDPOINT);\n"

# The card renderer the Discord-icon sentence depends on: it renders whatever
# icon URL a data entry carries, which is how the CDN can be reached at all.
CARDS_JS = "const iconUrl = String(server.icon || '').trim();\n"

# The dashboard's own page reads like the site's: the same marked table, its own
# sentences, and every host the panel loads named in prose.
DASHBOARD_SENTENCES = """<p>It is set as HttpOnly, Secure, and SameSite=Lax.</p>
<p>Eight hours have passed since sign-in, or you sign out.</p>
<p>The dashboard sets no analytics, advertising, or tracking cookies or pixels.</p>
<p>No third-party tracker runs on the dashboard.</p>
<p>Your accent is kept in localStorage and a short-lived note in sessionStorage.</p>
<p>The panel serves its own typefaces, so no font request leaves this origin.</p>
<p>unpkg (unpkg.com) serves the Phosphor icon stylesheets.</p>
<p>cdnjs (cdnjs.cloudflare.com) serves Chart.js for the analytics charts.</p>
<p>jsDelivr (cdn.jsdelivr.net) serves the deck builder's drag-and-drop library.</p>
<p>Discord (cdn.discordapp.com, media.discordapp.net) serves any community icon or emoji a card shows.</p>"""

# The files those sentences describe: every host above, reached the way the real
# dashboard reaches it.
DASHBOARD_CHROME = """<link rel="stylesheet" href="static/css/fonts.css">
<script src="https://unpkg.com/@phosphor-icons/web@2.1.1"></script>
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/sortablejs@1.15.2/x.css">
<link rel="preconnect" href="https://media.discordapp.net">
<img src="https://cdn.discordapp.com/embed/avatars/0.png" alt="">
"""

# The dashboard's stylesheet, declaring both faces it promises to serve.
DASHBOARD_FONTS_CSS = """@font-face {
  font-family: 'Inter';
  font-style: normal;
  font-weight: 100 900;
  font-display: swap;
  src: url('../fonts/inter-latin.woff2') format('woff2');
}
@font-face {
  font-family: 'Plus Jakarta Sans';
  font-style: normal;
  font-weight: 200 800;
  font-display: swap;
  src: url('../fonts/plus-jakarta-sans-latin.woff2') format('woff2');
}
"""


def row(name, kind):
    return f"<tr><td><code>{name}</code></td><td>{kind}</td><td>what</td><td>how long</td></tr>"


def policy_page(rows=(), dashboard_rows=True, sentences=SENTENCES):
    """A policy page shaped like the real one: prose, a marked table, then the dashboard table."""
    site = "\n".join(row(name, kind) for name, kind in rows)
    dashboard = row("session", "Cookie (strictly necessary)") if dashboard_rows else ""
    return f"""<!DOCTYPE html>
<html><body>
{sentences}
{MARKED_OPEN}
{HEADER}
{site}
</table>
{PLAIN_OPEN}
{HEADER}
{dashboard}
</table>
</body></html>
"""


def dashboard_policy_page(rows=(('session', 'Cookie (strictly necessary)'),), sentences=DASHBOARD_SENTENCES):
    """The dashboard's own page, shaped the same way: prose then one marked table."""
    listed = "\n".join(row(name, kind) for name, kind in rows)
    return f"""<!DOCTYPE html>
<html><body>
{sentences}
{MARKED_OPEN}
{HEADER}
{listed}
</table>
</body></html>
"""


class GateTestCase(unittest.TestCase):
    """Shared plumbing: write a synthetic site and dashboard, run the gate on it."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.site = self.root / "site"
        self.dashboard = self.root / "dashboardv2"
        self.site.mkdir(parents=True, exist_ok=True)
        # Every fixture site carries the chrome the sentences describe, so a
        # test fails on the thing it is about and not on the surrounding page.
        self.write("page.html", CHROME)
        self.write("global.css", SITE_FONTS_CSS)
        self.write("site.js", SITE_JS)
        self.write("cards.js", CARDS_JS)
        self.write("CNAME", "seanbot.test\n")
        # The dashboard checkout gets the same treatment: its page, the loads it
        # describes and the hardening its sentences depend on. A test that is
        # about the site therefore starts from a clean dashboard, and one that
        # is about the dashboard replaces just the piece it is testing.
        self.write_dashboard(str(gate.DASHBOARD_POLICY), dashboard_policy_page())
        self.write_dashboard("templates/base.html", DASHBOARD_CHROME)
        self.write_dashboard("static/css/fonts.css", DASHBOARD_FONTS_CSS)
        self.write_dashboard("index.py", HARDENING)

    def write(self, relative, text):
        path = self.site / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def write_dashboard(self, relative, text):
        path = self.dashboard / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def run_gate(self, dashboard=None):
        """Return (exit code, combined output)."""
        out = io.StringIO()
        args = ["--site", str(self.site), "--dashboard", str(dashboard or self.dashboard)]
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = gate.main(args)
        return code, out.getvalue()


class DetectionTests(GateTestCase):
    """The gate fails on the things it names."""

    def test_new_storage_key_is_reported(self):
        self.write("cookies.html", policy_page([("themeKey", "localStorage")]))
        self.write("app.js", "localStorage.setItem('brandNew', '1');\n")
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn(gate.RULE_UNDOCUMENTED, output)
        self.assertIn("localStorage key 'brandNew'", output)
        self.assertIn("app.js:1", output)

    def test_new_cookie_is_reported(self):
        self.write("cookies.html", policy_page([("themeKey", "localStorage")]))
        self.write("app.js", "document.cookie = 'tracker=1; path=/';\n")
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn("cookie 'tracker'", output)

    def test_kind_mismatch_names_both_kinds(self):
        self.write("cookies.html", policy_page([("sharedKey", "localStorage")]))
        self.write("app.js", "sessionStorage.setItem('sharedKey', '1');\n")
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn(gate.RULE_KIND, output)
        self.assertIn("the policy lists it as localStorage", output)

    def test_stale_row_is_reported(self):
        self.write("cookies.html", policy_page([("removedKey", "localStorage")]))
        self.write("app.js", "console.log('nothing stored here');\n")
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn(gate.RULE_STALE, output)
        self.assertIn("'removedKey' is listed as localStorage", output)

    def test_dynamic_name_is_reported(self):
        self.write("cookies.html", policy_page())
        self.write("app.js", "localStorage.setItem(draftKey(), '1');\n")
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn(gate.RULE_DYNAMIC, output)

    def test_template_name_is_reported(self):
        self.write("cookies.html", policy_page())
        self.write("app.js", "sessionStorage.setItem(`draft_${guild}`, '1');\n")
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn(gate.RULE_DYNAMIC, output)

    def test_cookie_name_from_parts_is_reported(self):
        self.write("cookies.html", policy_page())
        self.write("app.js", "document.cookie = 'prefix_' + suffix + '=1';\n")
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn(gate.RULE_DYNAMIC, output)

    def test_subscript_and_property_forms_are_caught(self):
        self.write("cookies.html", policy_page())
        self.write("app.js", "localStorage['alpha'] = 1;\nwindow.sessionStorage.beta = 2;\n")
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn("'alpha'", output)
        self.assertIn("'beta'", output)

    def test_indexeddb_is_reported(self):
        self.write("cookies.html", policy_page())
        self.write("app.js", "indexedDB.open('seanbot', 1);\n")
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn(gate.RULE_API, output)
        self.assertIn("IndexedDB", output)

    def test_cache_storage_is_reported(self):
        self.write("cookies.html", policy_page())
        self.write("app.js", "caches.open('v1').then(() => {});\n")
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn(gate.RULE_API, output)

    def test_missing_inventory_table_fails(self):
        self.write("cookies.html", f"<html><body>{PLAIN_OPEN}{HEADER}</table></body></html>")
        self.write("app.js", "console.log('quiet');\n")
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn(f"no {gate.MARKER_ATTR} table found", output)

    def test_missing_policy_page_fails(self):
        self.write("app.js", "console.log('quiet');\n")
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn("cookies.html is missing", output)

    def test_unreadable_kind_cell_fails(self):
        self.write("cookies.html", policy_page([("oddRow", "Somewhere else")]))
        self.write("app.js", "console.log('quiet');\n")
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn("has no readable stored-in cell", output)

    def test_marker_naming_nothing_is_reported(self):
        self.write("cookies.html", policy_page())
        self.write("app.js", "localStorage.setItem(key, '1'); // cookie-inventory: allow mystery-thing -- because\n")
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn(gate.RULE_MARKER, output)
        self.assertIn("allow marker names nothing", output)

    def test_repeated_misses_collapse_into_one_finding(self):
        self.write("cookies.html", policy_page())
        self.write(
            "app.js",
            "localStorage.setItem('repeat', '1');\n"
            "console.log(localStorage.getItem('repeat'));\n"
            "localStorage.removeItem('repeat');\n",
        )
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertEqual(output.count("localStorage key 'repeat'"), 1)
        self.assertIn("x3", output)


class ConstResolutionTests(unittest.TestCase):
    """The const lookup that turns `setItem(CACHE_KEY, ...)` into a real key.

    index.js declares `const CACHE_KEY` once per section, so the lookup has to
    care which declaration a call sits under. Crediting both sections to the
    first one made the real site's second key look unused and its first look
    over-used, which is a false alarm in both directions at once.
    """

    TEXT = (
        "const CACHE_KEY = 'deckKey';\n"
        "sessionStorage.setItem(CACHE_KEY, '1');\n"
        "const CACHE_KEY = 'statsKey';\n"
        "sessionStorage.setItem(CACHE_KEY, '1');\n"
    )

    def test_the_declaration_nearest_above_the_use_wins(self):
        consts = gate.ConstStrings(self.TEXT)
        self.assertEqual(consts.resolve("CACHE_KEY", 2), "deckKey")
        self.assertEqual(consts.resolve("CACHE_KEY", 4), "statsKey")

    def test_a_use_above_every_declaration_falls_back_to_the_first(self):
        consts = gate.ConstStrings(
            "sessionStorage.setItem(CACHE_KEY, '1');\n"
            "const CACHE_KEY = 'deckKey';\n"
        )
        self.assertEqual(consts.resolve("CACHE_KEY", 1), "deckKey")

    def test_an_unknown_name_resolves_to_nothing(self):
        self.assertIsNone(gate.ConstStrings(self.TEXT).resolve("OTHER_KEY", 4))

    def test_a_built_up_literal_is_not_a_constant(self):
        self.assertIsNone(gate.ConstStrings("const KEYS = 'head' + 'er';\n").resolve("KEYS", 1))


class QuietTests(GateTestCase):
    """The gate stays quiet on everything the site already does."""

    def test_documented_keys_pass(self):
        self.write(
            "cookies.html",
            policy_page([("themeKey", "localStorage"), ("statsKey", "sessionStorage")]),
        )
        self.write(
            "app.js",
            "localStorage.setItem('themeKey', 'gold');\n"
            "const stats = sessionStorage.getItem('statsKey');\n"
            "sessionStorage.removeItem('statsKey');\n",
        )
        code, output = self.run_gate()
        self.assertEqual(code, 0, output)

    def test_a_key_read_through_a_const_resolves(self):
        """The live site stores its stats key this way; flagging it would be a false alarm."""
        self.write("cookies.html", policy_page([("seanbot.publicStats", "sessionStorage")]))
        self.write(
            "app.js",
            "const CACHE_KEY = 'seanbot.publicStats';\n"
            "sessionStorage.setItem(CACHE_KEY, JSON.stringify({ servers: 1 }));\n",
        )
        code, output = self.run_gate()
        self.assertEqual(code, 0, output)

    def test_two_sections_may_each_declare_their_own_const_key(self):
        """The live site's index.js does exactly this: one CACHE_KEY per section."""
        self.write(
            "cookies.html",
            policy_page([("deckKey", "sessionStorage"), ("statsKey", "sessionStorage")]),
        )
        self.write(
            "app.js",
            "const CACHE_KEY = 'deckKey';\n"
            "sessionStorage.setItem(CACHE_KEY, '1');\n"
            "const CACHE_KEY = 'statsKey';\n"
            "sessionStorage.setItem(CACHE_KEY, '1');\n",
        )
        code, output = self.run_gate()
        self.assertEqual(code, 0, output)

    def test_a_second_section_does_not_make_the_first_key_look_stale(self):
        self.write("cookies.html", policy_page([("statsKey", "sessionStorage")]))
        self.write(
            "app.js",
            "const CACHE_KEY = 'deckKey';\n"
            "sessionStorage.setItem(CACHE_KEY, '1');\n"
            "const CACHE_KEY = 'statsKey';\n"
            "sessionStorage.setItem(CACHE_KEY, '1');\n",
        )
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn("sessionStorage key 'deckKey'", output)
        self.assertNotIn("statsKey", output)

    def test_a_built_up_const_does_not_resolve_to_a_wrong_name(self):
        self.write("cookies.html", policy_page([("head", "localStorage")]))
        self.write("app.js", "const KEYS = 'head' + 'er';\nlocalStorage.setItem(KEYS, '1');\n")
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn(gate.RULE_DYNAMIC, output)

    def test_clear_length_and_enumeration_are_not_findings(self):
        self.write("cookies.html", policy_page())
        self.write(
            "app.js",
            "localStorage.clear();\n"
            "console.log(localStorage.length, localStorage.key(0));\n"
            "Object.keys(sessionStorage).forEach((k) => console.log(k));\n",
        )
        code, output = self.run_gate()
        self.assertEqual(code, 0, output)

    def test_only_shipped_files_are_scanned(self):
        """Build tools, dependency trees, scratch dotfiles and prose are not the site."""
        self.write("cookies.html", policy_page())
        self.write("scripts/build_icons.mjs", "localStorage.setItem('buildOnly', '1');\n")
        self.write(".banner-preview.html", "<script>localStorage.setItem('scratch', '1');</script>\n")
        self.write("notes.md", "call localStorage.setItem('docOnly', '1')\n")
        self.write("node_modules/leftover/index.js", "localStorage.setItem('vendored', '1');\n")
        code, output = self.run_gate()
        self.assertEqual(code, 0, output)

    def test_a_shipped_subdirectory_is_scanned(self):
        """Pages serves any subdirectory, so a key there is still the site's."""
        self.write("cookies.html", policy_page())
        self.write("assets/app.js", "localStorage.setItem('assetTree', '1');\n")
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn("'assetTree'", output)

    def test_a_marker_exempts_the_line_it_sits_on(self):
        self.write("cookies.html", policy_page())
        self.write(
            "app.js",
            "localStorage.setItem(draftKey(), '1'); // cookie-inventory: allow dynamic-name -- built from the guild ID\n"
            "caches.open('v1'); // cookie-inventory: allow uninventoried-api -- holds no personal data\n",
        )
        code, output = self.run_gate()
        self.assertEqual(code, 0, output)

    def test_a_marker_can_name_a_key(self):
        self.write("cookies.html", policy_page())
        self.write("app.js", "localStorage.setItem('betaOnly', '1'); // cookie-inventory: allow betaOnly -- behind a flag\n")
        code, output = self.run_gate()
        self.assertEqual(code, 0, output)

    def test_a_marker_does_not_cover_the_next_line(self):
        self.write("cookies.html", policy_page())
        self.write(
            "app.js",
            "// cookie-inventory: allow dynamic-name -- the key is built from the guild ID\n"
            "localStorage.setItem('notExempt', '1');\n",
        )
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn("'notExempt'", output)


class DashboardTests(GateTestCase):
    """The dashboard half of the promise."""

    def test_undocumented_dashboard_cookie_fails(self):
        self.write("cookies.html", policy_page())
        self.write_dashboard("index.py", HARDENING + "\n@app.route('/x')\ndef x():\n    resp.set_cookie('track', '1')\n")
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn(gate.RULE_DASHBOARD, output)
        self.assertIn("sets a cookie 'track'", output)

    def test_renamed_session_cookie_fails(self):
        forms = (
            "SESSION_COOKIE_NAME = 'sid'",
            "app.config['SESSION_COOKIE_NAME'] = 'sid'",
            "app.config.update(SESSION_COOKIE_NAME='sid')",
        )
        for form in forms:
            with self.subTest(form=form):
                self.write("cookies.html", policy_page())
                self.write_dashboard("index.py", HARDENING + "\n" + form + "\n")
                code, output = self.run_gate()
                self.assertEqual(code, 1)
                self.assertIn("renames its session cookie to 'sid'", output)

    def test_renaming_it_to_the_same_name_passes(self):
        """Naming Flask's default explicitly is not a change."""
        self.write("cookies.html", policy_page())
        self.write_dashboard("index.py", HARDENING + "\napp.config['SESSION_COOKIE_NAME'] = 'session'\n")
        code, output = self.run_gate()
        self.assertEqual(code, 0, output)

    def test_missing_hardening_fails(self):
        self.write("cookies.html", policy_page())
        self.write_dashboard("index.py", "app.config.update(DEBUG=False)\n")
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn("SESSION_COOKIE_HTTPONLY", output)
        self.assertIn(gate.RULE_CLAIM, output)

    def test_documented_session_cookie_passes(self):
        self.write("cookies.html", policy_page())
        self.write_dashboard("index.py", HARDENING)
        code, output = self.run_gate()
        self.assertEqual(code, 0, output)
        self.assertIn("dashboard checked", output)

    def test_missing_checkout_is_skipped_not_failed(self):
        self.write("cookies.html", policy_page())
        code, output = self.run_gate(dashboard=self.root / "no-such-checkout")
        self.assertEqual(code, 0, output)
        self.assertIn("dashboard not checked", output)

    def test_a_skipped_checkout_still_demands_documentation(self):
        self.write("cookies.html", policy_page(dashboard_rows=False))
        code, output = self.run_gate(dashboard=self.root / "no-such-checkout")
        self.assertEqual(code, 1)
        self.assertIn("'session'", output)
        self.assertIn("is expected as a dashboard cookie", output)


class DashboardPageTests(GateTestCase):
    """The dashboard's own page, checked against the dashboard's own code."""

    def test_the_dashboard_page_passes(self):
        self.write("cookies.html", policy_page())
        code, output = self.run_gate()
        self.assertEqual(code, 0, output)
        self.assertIn("on the dashboard's cookies.html", output)

    def test_a_missing_dashboard_page_is_reported(self):
        self.write("cookies.html", policy_page())
        (self.dashboard / gate.DASHBOARD_POLICY).unlink()
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn("no cookie policy page at templates/cookies.html", output)

    def test_a_missing_session_row_is_reported(self):
        self.write("cookies.html", policy_page())
        self.write_dashboard(str(gate.DASHBOARD_POLICY), dashboard_policy_page(rows=()))
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn("but its own page does not list it", output)

    def test_a_row_for_a_cookie_that_is_never_set_is_reported(self):
        self.write("cookies.html", policy_page())
        self.write_dashboard(
            str(gate.DASHBOARD_POLICY),
            dashboard_policy_page(rows=(("session", "Cookie (strictly necessary)"), ("legacy", "Cookie"))),
        )
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn("'legacy' that the dashboard never sets", output)

    def test_a_reworded_dashboard_page_is_reported(self):
        self.write("cookies.html", policy_page())
        self.write_dashboard(
            str(gate.DASHBOARD_POLICY),
            dashboard_policy_page(sentences="<p>Nothing to see here.</p>"),
        )
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn("the page no longer says", output)

    def test_the_dashboard_page_flags_a_turned_off_setting(self):
        self.write("cookies.html", policy_page())
        self.write_dashboard(
            "index.py",
            HARDENING.replace("SESSION_COOKIE_HTTPONLY=True", "SESSION_COOKIE_HTTPONLY=False"),
        )
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn("the dashboard page promises a hardened session cookie", output)

    def test_a_dropped_dashboard_face_is_reported(self):
        """Deleting the @font-face rules breaks the sentence that promises them."""
        self.write("cookies.html", policy_page())
        self.write_dashboard("static/css/fonts.css", "/* no faces here */\n")
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn("the panel still declares its own Inter face", output)

    def test_a_font_cdn_returning_to_the_dashboard_is_reported(self):
        """The hosts the sentence removed are forbidden, not merely unlisted."""
        self.write("cookies.html", policy_page())
        self.write_dashboard(
            "templates/base.html",
            DASHBOARD_CHROME
            + '<link href="https://fonts.googleapis.com/css2?family=Inter&display=swap" rel="stylesheet">\n',
        )
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn("the dashboard contains a third-party font host", output)

    def test_an_unnamed_dashboard_host_is_reported(self):
        self.write("cookies.html", policy_page())
        self.write_dashboard("templates/extra.html", '<script src="https://cdn.example.net/plugin.js"></script>\n')
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn(gate.RULE_EXTERNAL, output)
        self.assertIn("the pages load from 'cdn.example.net'", output)

    def test_the_dashboard_storage_keys_are_not_listed_one_by_one(self):
        """The panel names its slots per guild, so its page describes them by
        category; flagging each one would demand an inventory it cannot keep."""
        self.write("cookies.html", policy_page())
        self.write_dashboard(
            "templates/deckbuilder.html",
            "<script>localStorage.setItem('w101_fast_mode', 'true');</script>\n",
        )
        code, output = self.run_gate()
        self.assertEqual(code, 0, output)

    def test_an_api_the_page_never_names_is_reported(self):
        """The keys are out of scope; the APIs the panel uses are not."""
        self.write("cookies.html", policy_page())
        self.write_dashboard(
            "templates/base.html",
            DASHBOARD_CHROME + "<script>sessionStorage.setItem('note', '1');</script>\n",
        )
        self.write_dashboard(
            str(gate.DASHBOARD_POLICY),
            dashboard_policy_page(sentences=DASHBOARD_SENTENCES.replace("sessionStorage", "temporary storage")),
        )
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn(gate.RULE_STORAGE, output)
        self.assertIn("uses sessionStorage, but its policy page never names it", output)

    def test_dashboard_indexeddb_use_is_reported(self):
        self.write("cookies.html", policy_page())
        self.write_dashboard(
            "templates/base.html",
            DASHBOARD_CHROME + "<script>indexedDB.open('seanbot', 1);</script>\n",
        )
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn(gate.RULE_API, output)
        self.assertIn("the dashboard uses IndexedDB", output)

    def test_dashboard_cache_storage_use_is_reported(self):
        self.write("cookies.html", policy_page())
        self.write_dashboard(
            "templates/base.html",
            DASHBOARD_CHROME + "<script>caches.open('v1');</script>\n",
        )
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn(gate.RULE_API, output)
        self.assertIn("the dashboard uses Cache Storage", output)

    def test_a_python_note_about_a_storage_api_is_not_a_use(self):
        """A test's expected markup, or a tool's prose, is not the panel."""
        self.write("cookies.html", policy_page())
        self.write_dashboard(
            "tests/test_storage.py",
            'EXPECTED = "<script>indexedDB.open(\'x\', 1);</script>"\n'
            'NOTE = "we avoid IndexedDB and caches.open here"\n',
        )
        code, output = self.run_gate()
        self.assertEqual(code, 0, output)

    def test_a_marker_can_exempt_a_dashboard_storage_api(self):
        self.write("cookies.html", policy_page())
        self.write_dashboard(
            "templates/base.html",
            DASHBOARD_CHROME
            + "<script>caches.open('v1');</script>"
            "<!-- cookie-inventory: allow uninventoried-api -- holds no personal data -->\n",
        )
        code, output = self.run_gate()
        self.assertEqual(code, 0, output)


class ClaimTests(GateTestCase):
    """The sentences on the page, checked against the settings behind them."""

    def test_every_claim_names_a_setting(self):
        """A claim with nothing to verify would be a silent no-op in the gate."""
        for claim in gate.CLAIMS + gate.DASHBOARD_CLAIMS:
            with self.subTest(claim=claim.phrase.pattern):
                self.assertTrue(
                    claim.site_facts
                    or claim.site_forbids
                    or claim.dashboard_facts
                    or claim.dashboard_forbids
                    or claim.forbids_inventory_kind,
                    "a claim must say what makes it true",
                )

    def test_a_reworded_page_is_reported_not_ignored(self):
        self.write("cookies.html", policy_page(sentences="<p>Nothing to see here.</p>"))
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn("the page no longer says", output)

    def test_a_flag_turned_off_is_quoted_back(self):
        self.write("cookies.html", policy_page())
        self.write_dashboard(
            "index.py", HARDENING.replace("SESSION_COOKIE_HTTPONLY=True", "SESSION_COOKIE_HTTPONLY=False")
        )
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn(gate.RULE_CLAIM, output)
        self.assertIn("SESSION_COOKIE_HTTPONLY is still set to True", output)
        self.assertIn("SESSION_COOKIE_HTTPONLY=False", output)

    def test_a_changed_session_lifetime_is_reported(self):
        self.write("cookies.html", policy_page())
        self.write_dashboard("index.py", HARDENING.replace("timedelta(hours=8)", "timedelta(hours=12)"))
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn("PERMANENT_SESSION_LIFETIME", output)
        self.assertIn("timedelta(hours=12)", output)

    def test_a_flipped_samesite_value_is_reported(self):
        self.write("cookies.html", policy_page())
        self.write_dashboard("index.py", HARDENING.replace("SESSION_COOKIE_SAMESITE='Lax'", "SESSION_COOKIE_SAMESITE='Strict'"))
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn("SESSION_COOKIE_SAMESITE", output)

    def test_a_tracker_snippet_on_the_site_is_reported(self):
        self.write("cookies.html", policy_page())
        self.write("track.js", "s.src = 'https://www.googletagmanager.com/gtag/js?id=G-1';\n")
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn("analytics or tracking snippet", output)

    def test_a_dashboard_tracker_is_reported(self):
        self.write("cookies.html", policy_page())
        self.write_dashboard("index.py", HARDENING + "\nSNIPPET = 'https://plausible.io/js/script.js'\n")
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn("the dashboard contains an analytics or tracking snippet", output)

    def test_a_credentialed_fetch_is_reported(self):
        self.write("cookies.html", policy_page())
        self.write(
            "site.js",
            "fetch('https://dashboard-seanbo.vercel.app/api/public/stats', { credentials: 'include' });\n",
        )
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn("credentialed cross-site fetch", output)

    def test_cors_credentials_on_the_dashboard_is_reported(self):
        self.write("cookies.html", policy_page())
        self.write_dashboard("public.py", HARDENING + "\nheaders = {'Access-Control-Allow-Credentials': 'true'}\n")
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn("CORS header", output)

    def test_a_dropped_self_hosted_face_is_reported(self):
        """Restore the face or reword the sentence; either way it cannot pass silently."""
        self.write("cookies.html", policy_page())
        self.write("global.css", "/* no faces here */\n")
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn("a stylesheet still declares the face", output)

    def test_a_font_cdn_returning_to_the_site_is_reported(self):
        """The site used to load Inter from a font CDN. The sentence now forbids
        that outright, so even naming the host in prose would not satisfy it."""
        self.write("cookies.html", policy_page())
        self.write(
            "page.html",
            CHROME
            + '<link href="https://fonts.gstatic.com/s/inter/v20/abc.woff2" rel="preload" as="font" crossorigin>\n',
        )
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn("this site contains a third-party font host", output)

    def test_a_documented_site_cookie_contradicts_the_sentence(self):
        self.write("cookies.html", policy_page([("sessn", "Cookie (strictly necessary)")]))
        self.write("cookie.js", "document.cookie = 'sessn=1';\n")
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn("the inventory lists cookie 'sessn'", output)

    def test_claims_are_not_read_when_the_page_is_missing(self):
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn("cookies.html is missing", output)
        self.assertNotIn("the page no longer says", output)


class ExternalHostTests(GateTestCase):
    """Every host the pages reach has to be named on the policy page."""

    def test_an_unnamed_host_is_reported(self):
        self.write("cookies.html", policy_page())
        self.write("plugin.html", '<script src="https://cdn.jsdelivr.net/npm/x.js"></script>\n')
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn(gate.RULE_EXTERNAL, output)
        self.assertIn("the pages load from 'cdn.jsdelivr.net'", output)

    def test_a_named_host_passes(self):
        self.write(
            "cookies.html",
            policy_page(sentences=SENTENCES + "\n<p>jsDelivr (cdn.jsdelivr.net) serves one script.</p>"),
        )
        self.write("plugin.html", '<script src="https://cdn.jsdelivr.net/npm/x.js"></script>\n')
        code, output = self.run_gate()
        self.assertEqual(code, 0, output)

    def test_a_stylesheet_is_a_load(self):
        self.write("cookies.html", policy_page())
        self.write("theme.html", '<link rel="stylesheet" href="https://cdn.example.org/a.css">\n')
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn("cdn.example.org", output)

    def test_a_link_tag_with_href_first_is_still_a_load(self):
        """Attribute order varies in this site's own pages."""
        self.write("cookies.html", policy_page())
        self.write("theme.html", '<link href="https://cdn.example.org/a.css" rel="stylesheet">\n')
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn("cdn.example.org", output)

    def test_a_navigation_is_not_a_load(self):
        self.write("cookies.html", policy_page())
        self.write(
            "links.html",
            '<a href="https://top.gg/bot/123">Vote</a>\n'
            '<link rel="canonical" href="https://elsewhere.example/page">\n'
            '<meta property="og:image" content="https://thumbnail.example/x.png">\n',
        )
        code, output = self.run_gate()
        self.assertEqual(code, 0, output)

    def test_structured_data_is_not_a_load(self):
        self.write("cookies.html", policy_page())
        self.write(
            "meta.html",
            '<script type="application/ld+json">{"@context": "https://schema.org"}</script>\n',
        )
        code, output = self.run_gate()
        self.assertEqual(code, 0, output)

    def test_a_fetch_of_a_constant_url_is_a_load(self):
        """How the shipped site reaches the dashboard for its server count."""
        self.write("cookies.html", policy_page())
        self.write("site.js", "const API = 'https://api.example.org/stats';\nfetch(API);\n")
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn("api.example.org", output)
        self.assertIn("a constant URL", output)

    def test_a_data_file_image_host_is_reported(self):
        """A CDN can be reached by a rendered image the markup never names."""
        self.write("cookies.html", policy_page())
        self.write("cards-data.js", "const cards = [{ icon: 'https://cdn.example.net/icons/1/a.png' }];\n")
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn("cdn.example.net", output)

    def test_the_sites_own_host_is_not_something_to_name(self):
        self.write("cookies.html", policy_page())
        self.write("selfref.html", '<img src="https://seanbot.test/assets/logo.png" alt="">\n')
        code, output = self.run_gate()
        self.assertEqual(code, 0, output)

    def test_a_marker_can_exempt_a_host(self):
        self.write("cookies.html", policy_page())
        self.write(
            "plugin.html",
            '<script src="https://cdn.jsdelivr.net/x.js"></script>'
            "<!-- cookie-inventory: allow cdn.jsdelivr.net -- pinned for one release -->\n",
        )
        code, output = self.run_gate()
        self.assertEqual(code, 0, output)

    def test_one_finding_per_host(self):
        self.write("cookies.html", policy_page())
        self.write(
            "many.html",
            '\n'.join(f'<img src="https://cdn.example.org/{n}.png" alt="">' for n in range(1, 4)) + "\n",
        )
        code, output = self.run_gate()
        self.assertEqual(code, 1)
        self.assertEqual(output.count("cdn.example.org'"), 1)
        self.assertIn("x3", output)


class RealSiteTests(unittest.TestCase):
    """The claim the gate makes: this repository's site matches its policy page."""

    def test_this_repository_passes(self):
        out = io.StringIO()
        args = ["--site", str(REPO_ROOT), "--dashboard", str(REPO_ROOT / "no-such-checkout")]
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = gate.main(args)
        self.assertEqual(code, 0, out.getvalue())

    def test_this_repository_and_dashboard_pass(self):
        if not gate.DEFAULT_DASHBOARD.is_dir():
            self.skipTest(f"no sibling dashboard checkout at {gate.DEFAULT_DASHBOARD}")
        out = io.StringIO()
        args = ["--site", str(REPO_ROOT)]
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = gate.main(args)
        self.assertEqual(code, 0, out.getvalue())

    def test_the_real_page_still_makes_every_claim(self):
        text = (REPO_ROOT / gate.POLICY_NAME).read_text(encoding="utf-8")
        prose, _, _ = gate.normalize_with_lines(text)
        missing = [claim.phrase.pattern for claim in gate.CLAIMS if not claim.phrase.search(prose)]
        self.assertEqual(missing, [], f"add the sentence back, or drop the claim for it, in {gate.POLICY_NAME}")

    def test_the_policy_page_lists_the_keys_the_site_uses(self):
        policy = gate.parse_policy(REPO_ROOT / gate.POLICY_NAME)
        self.assertEqual(policy.findings, [])
        self.assertEqual(
            set(policy.inventory),
            {
                ("localStorage", "seanbotAccent"),
                ("localStorage", "seanbotPalette"),
                ("sessionStorage", "seanbot.publicStats"),
                ("sessionStorage", "seanbot.publicServers"),
            },
        )

    def test_the_real_dashboard_page_still_makes_every_claim(self):
        if not gate.DEFAULT_DASHBOARD.is_dir():
            self.skipTest(f"no sibling dashboard checkout at {gate.DEFAULT_DASHBOARD}")
        path = gate.DEFAULT_DASHBOARD / gate.DASHBOARD_POLICY
        prose, _, _ = gate.normalize_with_lines(path.read_text(encoding="utf-8"))
        missing = [claim.phrase.pattern for claim in gate.DASHBOARD_CLAIMS if not claim.phrase.search(prose)]
        self.assertEqual(
            missing,
            [],
            "add the sentence back, or drop the claim for it, in the dashboard's cookies.html",
        )

    def test_the_dashboard_page_lists_the_cookie_the_dashboard_sets(self):
        if not gate.DEFAULT_DASHBOARD.is_dir():
            self.skipTest(f"no sibling dashboard checkout at {gate.DEFAULT_DASHBOARD}")
        policy = gate.parse_policy(gate.DEFAULT_DASHBOARD / gate.DASHBOARD_POLICY)
        self.assertEqual(policy.findings, [])
        self.assertEqual(
            {name for kind, name in policy.inventory if kind == gate.KIND_COOKIE},
            {"session"},
        )

    def test_the_real_dashboard_page_names_the_storage_the_panel_uses(self):
        """Not vacuous: the panel really is read, and its page names each API."""
        if not gate.DEFAULT_DASHBOARD.is_dir():
            self.skipTest(f"no sibling dashboard checkout at {gate.DEFAULT_DASHBOARD}")
        path = gate.DEFAULT_DASHBOARD / gate.DASHBOARD_POLICY
        evidence = gate.Evidence(
            gate.DEFAULT_DASHBOARD,
            [(item, gate.read(item)) for item in gate.dashboard_files(gate.DEFAULT_DASHBOARD)],
        )
        findings, used = gate.dashboard_storage_findings(evidence, gate.read(path), gate.parse_policy(path), path)
        self.assertEqual(findings, [], "\n".join(finding.describe(gate.DEFAULT_DASHBOARD) for finding in findings))
        self.assertTrue(
            {gate.KIND_COOKIE, gate.KIND_LOCAL_STORAGE, gate.KIND_SESSION_STORAGE} <= set(used),
            f"the scan found only {sorted(used)}; it is meant to read the panel's own storage calls",
        )


if __name__ == "__main__":
    unittest.main()
