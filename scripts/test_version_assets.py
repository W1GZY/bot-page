"""Tests for scripts/version_assets.py, the asset-cache gate.

A stylesheet, a screenshot and a font all keep their URL for ever, so a browser
may answer with the copy it already holds and a page that changed a moment ago
can be read with last week's rules, or shown last month's screenshot. The gate
stamps each local asset reference with the hash of the file it names, which moves
the URL exactly when the file moves. A font is stamped inside the stylesheet that
declares it, so a font change moves the stylesheet, and that moves the pages.

This suite pins both halves. That the gate **misses** nothing: an edited image, a
version belonging to another file, a hand-typed one, a reference whose file is
gone, a query nobody manages, a type it does not version, and a stylesheet pulled
in from a stylesheet. And that it **cries wolf** on nothing: another host, a data
URI, a fragment, a page link, a script tag, a meta carrying prose, an anchor to a
type it does not version, and the real site, which the last class scans end to
end and restamps byte for byte.

Run from the bot-page directory or from scripts/:

    py -m unittest discover -s scripts -p "test_version_assets.py" -v
"""

import contextlib
import hashlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
SITE_ROOT = SCRIPTS_DIR.parent

sys.path.insert(0, str(SCRIPTS_DIR))

import version_assets as gate  # noqa: E402

GLOBAL_CSS = "body { color: #333; }\n"
FACE_CSS = (
    "@font-face {\n"
    "  font-family: 'Inter';\n"
    "  src: url('assets/fonts/inter.woff2') format('woff2');\n"
    "}\n"
)
BRAND_CSS = ".brand { color: gold; }\n"
PNG = b"\x89PNG\r\n\x1a\n fake image bytes \r\n"
ICON_SVG = b"<svg xmlns='http://www.w3.org/2000/svg'></svg>\n"

ASSETS = {
    "assets/shot.png": PNG,
    "assets/logo.png": PNG + b"logo",
    "favicon.svg": ICON_SVG,
    "assets/fonts/inter.woff2": b"wOF2 fake font",
}

# A script pulls in a file no page names: index.js builds the dataset loader
# from this table, so the src it injects is a string here and nowhere else.
# Most of a script's strings are prose, keys and media types.
APP_JS = (
    "const tabDataSources = {\n"
    "    docs: { src: 'docs-data.js', loaded: docsDataLoaded }\n"
    "};\n"
    "const MEDIA = 'text/css';\n"
    "const ELSEWHERE = 'https://cdn.example/vendor.js';\n"
    "const ABSENT = 'assets/absent.js';\n"
)
SCRIPTS = {"app.js": APP_JS, "docs-data.js": "const docsData = [];\n"}


def page(*, sheet: str = "global.css", body: str = "") -> str:
    """A page carrying one of everything the gate has an opinion about."""
    return (
        "<!doctype html>\n"
        '<html lang="en">\n'
        "    <head>\n"
        '        <meta name="viewport" content="width=device-width, initial-scale=1.0">\n'
        f'        <link rel="stylesheet" href="{sheet}">\n'
        '        <link rel="icon" href="/favicon.svg" type="image/svg+xml">\n'
        '        <meta property="og:image" content="https://sean.bot.nu/assets/logo.png">\n'
        '        <meta name="description" content="Anti-raid, tickets and the rest.">\n'
        "    </head>\n"
        "    <body>\n"
        '        <img src="assets/shot.png" alt="A screenshot">\n'
        '        <img data-src="assets/shot.png" alt="A deferred screenshot">\n'
        '        <img srcset="assets/shot.png 1x, assets/logo.png 2x" alt="Two candidates">\n'
        f"{body}"
        '        <a href="tos.html">Terms</a>\n'
        '        <script src="app.js"></script>\n'
        "    </body>\n"
        "</html>\n"
    )


@contextlib.contextmanager
def site_tree(
    pages=None, sheets=None, scripts=None, assets=None, newline="\n", cname="sean.bot.nu"
):
    """A throwaway site: its pages, its stylesheets, its scripts and their files."""
    sheets = {"global.css": GLOBAL_CSS, "brand.css": BRAND_CSS} if sheets is None else dict(sheets)
    scripts = dict(SCRIPTS) if scripts is None else dict(scripts)
    pages = {"index.html": page()} if pages is None else dict(pages)
    assets = dict(ASSETS) if assets is None else dict(assets)
    with tempfile.TemporaryDirectory() as tmp:
        site = Path(tmp)
        for name, data in assets.items():
            target = site / name
            target.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(data, str):
                target.write_text(data.replace("\n", newline), encoding="utf-8", newline="")
            else:
                target.write_bytes(data)
        for name, text in {**sheets, **scripts}.items():
            (site / name).write_text(text.replace("\n", newline), encoding="utf-8", newline="")
        for name, text in pages.items():
            (site / name).write_text(text.replace("\n", newline), encoding="utf-8", newline="")
        if cname is not None:
            (site / gate.CNAME).write_text(cname, encoding="utf-8", newline="")
        yield site


def read(path: Path) -> str:
    """A file's text, without translating line endings."""
    with path.open("r", encoding="utf-8", newline="") as handle:
        return handle.read()


def run(*argv: str) -> tuple[int, str]:
    """Call main() and capture what it printed."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = gate.main(list(argv))
    return code, out.getvalue()


def stamp(site: Path) -> str:
    """Run the gate over a site and return what it printed."""
    code, printed = run("--site", str(site))
    assert code == 0, printed
    return printed


def stamped_value(html: str, needle: str) -> str:
    """The href or src the page ended up carrying for a reference."""
    for quote in ('"', "'"):
        start = html.find(f"{quote}{needle}")
        if start >= 0:
            end = html.find(quote, start + 1)
            return html[start + 1 : end]
    raise AssertionError(f"no reference to {needle} in the page")


class ReadingTests(unittest.TestCase):
    """Finding the file a reference names, before anything is written."""

    def test_a_path_keeps_its_shape_and_gains_a_version(self):
        with site_tree() as site:
            marker = gate.digest(site / "assets/shot.png")
        self.assertEqual(gate.reference_parts("a.png?v=1#x"), ("a.png", "v=1", "x"))
        self.assertEqual(gate.reference_parts("a.png"), ("a.png", "", ""))
        self.assertTrue(marker and len(marker) == gate.DIGEST_LENGTH)

    def test_each_shape_of_local_reference_is_found(self):
        with site_tree() as site:
            for reference in (
                "assets/shot.png",
                "/assets/shot.png",
                "https://sean.bot.nu/assets/shot.png",
            ):
                base, _q, _f = gate.reference_parts(reference)
                self.assertEqual(
                    gate.local_file(base, site, "sean.bot.nu"),
                    site / "assets" / "shot.png",
                    reference,
                )

    def test_another_host_is_not_ours(self):
        with site_tree() as site:
            self.assertIsNone(
                gate.local_file("https://cdn.example/x.png", site, "sean.bot.nu")
            )
            self.assertIsNone(gate.local_file("//cdn.example/x.png", site, "sean.bot.nu"))

    def test_a_data_uri_and_a_fragment_are_not_files(self):
        with site_tree() as site:
            for reference in ("data:image/png;base64,AAA", "#showcase", ""):
                self.assertIsNone(gate.local_file(reference, site, "sean.bot.nu"))

    def test_the_host_is_read_from_the_cname(self):
        with site_tree(cname="example.test") as site:
            self.assertEqual(gate.site_host(site), "example.test")
        with site_tree(cname=None) as site:
            self.assertIsNone(gate.site_host(site))

    def test_our_own_host_is_only_ours_when_a_cname_names_it(self):
        """A missing CNAME means no absolute reference is claimed as ours."""
        with site_tree(cname=None) as site:
            self.assertIsNone(
                gate.local_file("https://sean.bot.nu/assets/shot.png", site, None)
            )

    def test_the_digest_is_eight_hex_characters_of_the_file(self):
        with site_tree() as site:
            self.assertEqual(
                gate.digest(site / "assets/shot.png"),
                hashlib.sha256(PNG).hexdigest()[:8],
            )

    def test_a_different_file_is_a_different_version(self):
        with site_tree() as site:
            self.assertNotEqual(
                gate.digest(site / "assets/shot.png"), gate.digest(site / "assets/logo.png")
            )

    def test_one_byte_changes_the_version(self):
        with site_tree() as site:
            before = gate.digest(site / "assets/logo.png")
            (site / "assets/logo.png").write_bytes(PNG + b"logo!")
            self.assertNotEqual(gate.digest(site / "assets/logo.png"), before)

    def test_an_image_is_hashed_as_it_lies(self):
        """A PNG is never newline-converted, so its own bytes are its identity."""
        with site_tree() as site:
            self.assertIn(b"\r\n", PNG)
            self.assertEqual(gate.digest(site / "assets/shot.png"), hashlib.sha256(PNG).hexdigest()[:8])

    def test_a_text_asset_is_hashed_with_its_line_endings_normalised(self):
        with site_tree() as lf, site_tree(newline="\r\n") as crlf:
            self.assertEqual(
                gate.digest(lf / "favicon.svg"), gate.digest(crlf / "favicon.svg")
            )

    def test_a_file_that_is_not_there_has_no_version(self):
        with site_tree() as site:
            self.assertIsNone(gate.digest(site / "assets/absent.png"))


class StampingTests(unittest.TestCase):
    """What the gate writes, and what it refuses to."""

    def test_an_image_is_stamped_with_its_file_hash(self):
        with site_tree() as site:
            stamp(site)
            text = read(site / "index.html")
            wanted = gate.digest(site / "assets/shot.png")
        self.assertIn(f'src="assets/shot.png?v={wanted}"', text)

    def test_every_reference_to_the_same_file_gets_the_same_version(self):
        with site_tree() as site:
            stamp(site)
            text = read(site / "index.html")
        self.assertEqual(text.count("assets/shot.png?v="), 3)

    def test_a_deferred_screenshot_is_stamped(self):
        with site_tree() as site:
            stamp(site)
            text = read(site / "index.html")
            wanted = gate.digest(site / "assets/shot.png")
        self.assertIn(f'data-src="assets/shot.png?v={wanted}"', text)

    def test_a_srcset_candidate_keeps_its_descriptor(self):
        with site_tree() as site:
            stamp(site)
            text = read(site / "index.html")
            shot = gate.digest(site / "assets/shot.png")
            logo = gate.digest(site / "assets/logo.png")
        self.assertIn(f"assets/shot.png?v={shot} 1x, assets/logo.png?v={logo} 2x", text)

    def test_an_icon_link_is_stamped(self):
        with site_tree() as site:
            stamp(site)
            text = read(site / "index.html")
            wanted = gate.digest(site / "favicon.svg")
        self.assertIn(f'href="/favicon.svg?v={wanted}"', text)

    def test_an_og_image_on_our_own_host_is_stamped(self):
        with site_tree() as site:
            stamp(site)
            text = read(site / "index.html")
            wanted = gate.digest(site / "assets/logo.png")
        self.assertIn(f"https://sean.bot.nu/assets/logo.png?v={wanted}", text)

    def test_a_font_is_stamped_inside_the_stylesheet(self):
        with site_tree(sheets={"global.css": FACE_CSS}) as site:
            stamp(site)
            text = read(site / "global.css")
            wanted = gate.digest(site / "assets/fonts/inter.woff2")
        self.assertIn(f"url('assets/fonts/inter.woff2?v={wanted}')", text)

    def test_a_font_change_moves_the_stylesheet_and_the_pages(self):
        """The chain: the font moves the stylesheet, the stylesheet moves the page."""
        with site_tree(sheets={"global.css": FACE_CSS}) as site:
            stamp(site)
            before = stamped_value(read(site / "index.html"), "global.css")
            (site / "assets/fonts/inter.woff2").write_bytes(b"wOF2 a different font")
            stamp(site)
            after = stamped_value(read(site / "index.html"), "global.css")
        self.assertNotEqual(before, after)

    def test_a_stylesheet_is_still_versioned(self):
        with site_tree() as site:
            stamp(site)
            text = read(site / "index.html")
            wanted = gate.digest(site / "global.css")
        self.assertIn(f'href="global.css?v={wanted}"', text)

    def test_a_page_link_is_left_alone(self):
        with site_tree() as site:
            stamp(site)
            text = read(site / "index.html")
        self.assertIn('href="tos.html"', text)

    def test_a_script_tag_is_stamped(self):
        with site_tree() as site:
            stamp(site)
            text = read(site / "index.html")
            wanted = gate.digest(site / "app.js")
        self.assertIn(f'src="app.js?v={wanted}"', text)

    def test_a_dataset_named_in_a_script_is_stamped(self):
        """The src index.js injects is a string, and a page never names it."""
        with site_tree() as site:
            stamp(site)
            text = read(site / "app.js")
            wanted = gate.digest(site / "docs-data.js")
        self.assertIn(f"src: 'docs-data.js?v={wanted}'", text)

    def test_a_dataset_change_moves_the_script_and_then_the_page(self):
        """The second chain: the dataset moves index.js, and index.js the page."""
        with site_tree() as site:
            stamp(site)
            before = stamped_value(read(site / "index.html"), "app.js")
            (site / "docs-data.js").write_text("const docsData = [1];\n", encoding="utf-8")
            stamp(site)
            after = stamped_value(read(site / "index.html"), "app.js")
        self.assertNotEqual(before, after)

    def test_a_stale_dataset_is_reported_where_the_script_names_it(self):
        with site_tree() as site:
            stamp(site)
            (site / "docs-data.js").write_text("const docsData = [2];\n", encoding="utf-8")
            code, printed = run("--site", str(site), "--check")
            wanted = gate.digest(site / "docs-data.js")
        self.assertEqual(code, 1)
        self.assertIn("app.js:2", printed)
        self.assertIn(f"v={wanted}", printed)

    def test_a_string_that_is_not_a_local_file_is_left_alone(self):
        with site_tree() as site:
            stamp(site)
            text = read(site / "app.js")
        self.assertIn("const MEDIA = 'text/css';", text)
        self.assertIn("const ELSEWHERE = 'https://cdn.example/vendor.js';", text)

    def test_a_missing_file_named_in_a_script_is_not_reported(self):
        """A script's strings are mostly not filenames, so nothing is refused."""
        with site_tree() as site:
            stamp(site)
            text = read(site / "app.js")
        self.assertIn("const ABSENT = 'assets/absent.js';", text)

    def test_a_meta_that_carries_prose_is_left_alone(self):
        with site_tree() as site:
            stamp(site)
            text = read(site / "index.html")
        self.assertIn('content="width=device-width, initial-scale=1.0"', text)
        self.assertIn('content="Anti-raid, tickets and the rest."', text)

    def test_an_image_that_is_gone_is_refused_not_invented(self):
        with site_tree(
            pages={"index.html": page(body='        <img src="assets/gone.png" alt="">')}
        ) as site:
            before = read(site / "index.html")
            code, printed = run("--site", str(site))
            after = read(site / "index.html")
        self.assertEqual(code, 1)
        self.assertIn("not in this site", printed)
        self.assertIn("nothing was written", printed)
        self.assertEqual(before, after)

    def test_a_type_the_script_does_not_version_is_reported(self):
        with site_tree(
            pages={"index.html": page(body='        <img src="assets/art.psd" alt="">')}
        ) as site:
            code, printed = run("--site", str(site))
        self.assertEqual(code, 1)
        self.assertIn("a .psd file this script does not version", printed)

    def test_an_anchor_to_that_same_type_is_not_reported(self):
        """A download link is not an asset, so an unknown type is not a comment."""
        with site_tree(
            pages={"index.html": page(body='        <a href="assets/art.psd">Art</a>')}
        ) as site:
            code, _printed = run("--site", str(site))
            self.assertEqual(code, 0)

    def test_a_query_the_gate_does_not_manage_is_refused(self):
        with site_tree(
            pages={"index.html": page(body='        <img src="assets/shot.png?raw=1" alt="">')}
        ) as site:
            code, printed = run("--site", str(site))
            text = read(site / "index.html")
        self.assertEqual(code, 1)
        self.assertIn("carries only", printed)
        self.assertIn("raw=1", text)

    def test_a_hand_typed_version_is_replaced_by_the_real_one(self):
        html = page().replace('src="assets/shot.png"', 'src="assets/shot.png?v=deadbeef"')
        with site_tree(pages={"index.html": html}) as site:
            stamp(site)
            text = read(site / "index.html")
            wanted = gate.digest(site / "assets/shot.png")
        self.assertIn(f"assets/shot.png?v={wanted}", text)
        self.assertNotIn("deadbeef", text)

    def test_a_version_belonging_to_another_file_is_replaced(self):
        with site_tree() as site:
            logo = gate.digest(site / "assets/logo.png")
            (site / "index.html").write_text(
                page().replace('src="assets/shot.png"', f'src="assets/shot.png?v={logo}"'),
                encoding="utf-8",
                newline="",
            )
            code, printed = run("--site", str(site), "--check")
        self.assertEqual(code, 1)
        self.assertIn("assets/shot.png", printed)

    def test_a_stylesheet_pulled_in_from_a_stylesheet_is_reported(self):
        """The one shape this cannot stamp, because it is not linked from a page."""
        sheets = {"global.css": "@import url('brand.css');\n"}
        with site_tree(sheets=sheets) as site:
            code, printed = run("--site", str(site))
        self.assertEqual(code, 1)
        self.assertIn("stamped where a page links it", printed)

    def test_a_hidden_page_is_a_scratch_copy_not_a_page(self):
        pages = {"index.html": page(), ".preview.html": page()}
        with site_tree(pages=pages) as site:
            stamp(site)
            hidden = read(site / ".preview.html")
            printed = run("--site", str(site))[1]
        self.assertNotIn("?v=", hidden)
        self.assertIn("OK", printed)

    def test_a_crlf_page_keeps_its_line_endings(self):
        with site_tree(newline="\r\n") as site:
            stamp(site)
            data = (site / "index.html").read_bytes()
        self.assertIn(b"\r\n", data)
        self.assertEqual(data.replace(b"\r\n", b"").count(b"\n"), 0)

    def test_stamping_twice_changes_nothing(self):
        with site_tree() as site:
            stamp(site)
            once = read(site / "index.html")
            code, printed = run("--site", str(site))
            after = read(site / "index.html")
        self.assertEqual((code, after), (0, once))
        self.assertIn("OK", printed)

    def test_every_page_stylesheet_and_script_is_stamped(self):
        pages = {"one.html": page(), "two.html": page(sheet="brand.css")}
        sheets = {"global.css": FACE_CSS, "brand.css": BRAND_CSS}
        with site_tree(pages=pages, sheets=sheets) as site:
            printed = stamp(site)
            stamped = [read(site / name) for name in (*pages, "app.js", "global.css")]
        self.assertIn("4 file(s)", printed)
        self.assertTrue(all("?v=" in text for text in stamped))

    def test_a_directory_with_no_pages_is_not_a_failure(self):
        with site_tree() as site:
            empty = site / "empty"
            empty.mkdir()
            code, printed = run("--site", str(empty))
        self.assertEqual(code, 0)
        self.assertIn("nothing was checked", printed)

    def test_check_exits_non_zero_and_says_how_to_fix_it(self):
        with site_tree() as site:
            code, printed = run("--site", str(site), "--check")
        self.assertEqual(code, 1)
        self.assertIn("run scripts/version_assets.py", printed)

    def test_check_writes_nothing(self):
        with site_tree() as site:
            before = read(site / "index.html")
            run("--site", str(site), "--check")
            self.assertEqual(before, read(site / "index.html"))

    def test_the_check_helper_reports_the_same_findings(self):
        with site_tree() as site:
            self.assertTrue(gate.check(site))
            stamp(site)
            self.assertEqual(gate.check(site), [])


class RealSiteTests(unittest.TestCase):
    """The site in this repository, which the gate has to leave alone."""

    def test_the_real_site_is_current(self):
        self.assertEqual(gate.check(SITE_ROOT), [])

    def test_every_page_and_stylesheet_stamps_to_itself(self):
        """Running the gate over the site cannot change a byte of it."""
        files = gate.pages(SITE_ROOT) + gate.stylesheets(SITE_ROOT)
        self.assertTrue(files)
        host = gate.site_host(SITE_ROOT)
        cache = {}
        for path in gate.stylesheets(SITE_ROOT):
            text = read(path)
            stamped, problems, stale = gate.stamp_css(text, SITE_ROOT, host, path.name, cache)
            self.assertEqual((problems, stale, stamped), ([], [], text), path.name)
            cache[path.resolve()] = gate.digest_text(stamped, path.suffix)
        for page in gate.pages(SITE_ROOT):
            text = read(page)
            stamped, problems, stale = gate.stamp_html(text, SITE_ROOT, host, page.name, cache)
            self.assertEqual((problems, stale, stamped), ([], [], text), page.name)

    def test_the_screenshots_are_versioned(self):
        text = read(SITE_ROOT / "index.html")
        for name in (
            "timezone_analytics.webp",
            "antiraid_dashboard.webp",
            "voice_analytics.webp",
            "emoji_analytics.webp",
            "embed_builder.webp",
        ):
            self.assertIn(f"data-src=\"assets/{name}?v=", text, name)

    def test_the_font_preload_matches_the_face_it_caches(self):
        """One URL, so the preload and the @font-face share a cache entry."""
        preloaded = stamped_value(read(SITE_ROOT / "index.html"), "assets/fonts/inter-latin.woff2")
        declared = stamped_value(read(SITE_ROOT / "global.css"), "assets/fonts/inter-latin.woff2")
        self.assertEqual(preloaded, declared)
        self.assertIn("?v=", declared)

    def test_the_browser_tab_icon_is_versioned(self):
        text = read(SITE_ROOT / "404.html")
        self.assertIn('href="/favicon.svg?v=', text)

    def test_the_landing_page_stylesheet_is_versioned(self):
        text = read(SITE_ROOT / "index.html")
        wanted = gate.digest(SITE_ROOT / "index.css")
        self.assertIn(f'href="index.css?v={wanted}"', text)


if __name__ == "__main__":
    unittest.main()
