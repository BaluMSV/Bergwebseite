import unittest

from build import (
    BuildError,
    build,
    load_data,
    parse_js_data,
    render_sitemap,
    replace_block,
    set_head,
    ROOT,
)


class DataTests(unittest.TestCase):
    def test_parses_comments_bare_keys_trailing_commas_and_urls(self):
        source = """// Kommentar
window.BahnbergeData.items = [
  { name: "A // kein Kommentar", /* Block */ link: "https://example.com/", },
];
window.BahnbergeData.other = 1;"""
        self.assertEqual(
            parse_js_data(source, "items"),
            [{"name": "A // kein Kommentar", "link": "https://example.com/"}],
        )

    def test_unknown_station_or_region_aborts(self):
        for field, value in (("station", "Tegernse"), ("region", "Tegernse")):
            data = load_data()
            data["summits"][0][field] = value
            with self.subTest(field=field), self.assertRaisesRegex(BuildError, "Tegernse"):
                build(data, {})


class HtmlTests(unittest.TestCase):
    def test_block_is_placed_idempotent_and_removable(self):
        source = "<main>\n    <p>Text</p>\n  </main>\n"
        updated = replace_block(source, "x", ["<nav></nav>"], "</main>", "test.html")
        self.assertIn("</p>\n    <!-- x:start -->\n    <nav></nav>\n    <!-- x:end -->\n  </main>", updated)
        self.assertEqual(replace_block(updated, "x", ["<nav></nav>"], "</main>", "test.html"), updated)
        self.assertEqual(replace_block(updated, "x", [], "</main>", "test.html"), source)

    def test_head_tags_are_added_once_and_escaped(self):
        source = '  <meta name="viewport" content="x">\n  <title>Alt</title>\n'
        updated = set_head(source, 'A & "B"', 'C "D"', "https://bahnberge.de/a.html")
        self.assertIn('<title>A &amp; "B"</title>', updated)
        self.assertIn('content="C &quot;D&quot;"', updated)
        self.assertEqual(set_head(updated, 'A & "B"', 'C "D"', "https://bahnberge.de/a.html"), updated)

    def test_noindex_pages_are_left_out_of_sitemap(self):
        sitemap = render_sitemap(
            {"index.html": "", "a.html": "", "b.html": '<meta name="robots" content="noindex">'}
        )
        self.assertIn("<loc>https://bahnberge.de/</loc>", sitemap)
        self.assertIn("a.html", sitemap)
        self.assertNotIn("b.html", sitemap)


class SiteTests(unittest.TestCase):
    def test_new_summit_gets_page_and_links_from_data_alone(self):
        data = load_data()
        data["summits"].append({**data["summits"][0], "name": "Testberg", "page": "testberg.html"})
        sources = {path.name: path.read_text(encoding="utf-8") for path in ROOT.glob("*.html")}
        pages = build(data, sources)
        self.assertIn("<h1 class=\"summit-title\">Testberg</h1>", pages["testberg.html"])
        self.assertIn('href="testberg.html"', pages["garmisch.html"])
        self.assertIn('href="testberg.html"', pages["estergebirge.html"])


if __name__ == "__main__":
    unittest.main()
