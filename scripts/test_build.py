import json
import re
import unittest

from build import (
    BuildError,
    build,
    load_data,
    nearby_summits,
    parse_js_data,
    render_sitemap,
    replace_block,
    set_head,
    update_lastmod,
    ROOT,
)


def read_sources():
    return {path.name: path.read_text(encoding="utf-8") for path in ROOT.glob("*.html")}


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
        pages = {"index.html": "", "a.html": "", "b.html": '<meta name="robots" content="noindex">'}
        sitemap = render_sitemap(update_lastmod(pages, {}, "2026-01-01"))
        self.assertIn("<loc>https://bahnberge.de/</loc>", sitemap)
        self.assertIn("a.html", sitemap)
        self.assertNotIn("b.html", sitemap)

    def test_lastmod_changes_only_with_content(self):
        first = update_lastmod({"a.html": "alt", "b.html": "gleich"}, {}, "2026-01-01")
        second = update_lastmod({"a.html": "neu", "b.html": "gleich"}, first, "2026-02-02")
        self.assertEqual(second["a.html"]["date"], "2026-02-02")
        self.assertEqual(second["b.html"]["date"], "2026-01-01")
        self.assertIn("<lastmod>2026-02-02</lastmod>", render_sitemap(second))


class SiteTests(unittest.TestCase):
    def test_new_summit_gets_page_and_links_from_data_alone(self):
        data = load_data()
        data["summits"].append({**data["summits"][0], "name": "Testberg", "page": "testberg.html"})
        pages = build(data, read_sources())
        self.assertIn("<h1 class=\"summit-title\">Testberg</h1>", pages["testberg.html"])
        self.assertIn('href="testberg.html"', pages["garmisch.html"])
        self.assertIn('href="testberg.html"', pages["estergebirge.html"])

    def test_nearby_summits_prefer_same_station_then_distance(self):
        def summit(page, station, latitude):
            return {"page": page, "station": station, "coordinates": [latitude, 11.0]}

        start = summit("start.html", "A", 47.0)
        others = [
            summit("far.html", "B", 48.0),
            summit("same.html", "A", 49.0),
            summit("mid.html", "B", 47.5),
            summit("near.html", "B", 47.1),
        ]
        self.assertEqual(
            [other["page"] for other in nearby_summits(start, [start, *others])],
            ["same.html", "near.html", "mid.html"],
        )

    def test_summit_breadcrumbs_elevation_gain_and_home_links(self):
        data = load_data()
        first, second = data["summits"][:2]
        first["distance"] = "ca. 5 km · Höhenmeter im Aufstieg: nicht angegeben"
        second["distance"] = "ca. 7 km · 850 hm im Aufstieg"
        pages = build(data, read_sources())

        self.assertIn("<strong>ca. 5 km</strong>", pages[first["page"]])
        self.assertIn("850 hm im Aufstieg", pages[second["page"]])
        payload = re.search(r'<script type="application/ld\+json">(.*?)</script>', pages["wank.html"])
        self.assertEqual(
            [item["item"] for item in json.loads(payload.group(1))["itemListElement"]],
            [f"https://bahnberge.de/{path}" for path in ("", "wanderregionen.html", "estergebirge.html", "wank.html")],
        )
        self.assertFalse([name for name, page in pages.items() if 'href="index.html"' in page])
        self.assertEqual(build(data, pages), pages)
    def test_home_lists_all_regions_and_only_featured_summits_below_text(self):
        data = load_data()
        for summit in data["summits"]:
            summit["featured"] = summit["page"] == "wank.html"
        home = build(data, read_sources())["index.html"]

        block = home.split("<!-- home-links:start -->")[1].split("<!-- home-links:end -->")[0]
        self.assertEqual(
            set(re.findall(r'href="([^"]+)"', block)),
            {"wank.html", *(region["page"] for region in data["regions"])},
        )
        self.assertLess(home.index('class="info-section"'), home.index("<!-- home-links:start -->"))

    def test_summit_facts_link_station_page_and_hiking_region_once(self):
        pages = build(load_data(), read_sources())
        wallberg = pages["wallberg.html"]
        self.assertIn('<span>Zielbahnhof</span><strong><a href="tegernsee.html">Tegernsee</a></strong>', wallberg)
        self.assertIn('<span>Wanderregion</span><strong><a href="tegernsee-region.html">Tegernsee</a></strong>', wallberg)
        self.assertEqual(wallberg.count('href="tegernsee.html"'), 1)
        self.assertIn("<span>Zielbahnhof</span><strong>Benediktbeuern</strong>", pages["benediktenwand.html"])

    def test_open_graph_uses_escaped_title_and_page_address(self):
        data = load_data()
        data["summits"][0]["name"] = 'Wank "A" & B'
        page = build(data, read_sources())["wank.html"]
        self.assertIn(
            '<meta property="og:title" content="Wank &quot;A&quot; &amp; B (1.780 m): Wanderung mit dem Zug">', page
        )
        self.assertIn('<meta property="og:url" content="https://bahnberge.de/wank.html">', page)


if __name__ == "__main__":
    unittest.main()
