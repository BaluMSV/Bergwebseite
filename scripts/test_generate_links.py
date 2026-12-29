import unittest

from generate_links import render_station_links, render_summit_links, update_block
from generate_sitemap import is_indexable


class LinkGenerationTests(unittest.TestCase):
    def test_block_is_placed_idempotent_and_removable(self):
        source = "<main>\r\n    <p>Text</p>\r\n  </main>\r\n"
        updated = update_block(source, ["<nav></nav>"], "</main>", "test.html")
        self.assertIn(
            "</p>\r\n    <!-- internal-links:start -->\r\n    <nav></nav>\r\n"
            "    <!-- internal-links:end -->\r\n  </main>",
            updated,
        )
        self.assertEqual(update_block(updated, ["<nav></nav>"], "</main>", "test.html"), updated)
        self.assertEqual(update_block(updated, [], "</main>", "test.html"), source)

    def test_summit_without_station_page_only_links_region(self):
        markup = "\n".join(render_summit_links("Gmund", None, "Tegernsee", "tegernsee-region.html"))
        self.assertIn('href="tegernsee-region.html"', markup)
        self.assertNotIn("Zielbahnhof", markup)

    def test_station_links_omit_empty_groups(self):
        self.assertEqual(render_station_links([], [], []), [])
        markup = "\n".join(render_station_links([("wank.html", "Wank")], [], []))
        self.assertIn('<a href="wank.html">Wank</a>', markup)
        self.assertNotIn("Bahnlinie", markup)

    def test_noindex_pages_are_not_indexable(self):
        self.assertFalse(is_indexable('<meta name="robots" content="noindex">'))
        self.assertTrue(is_indexable('<meta name="viewport" content="width=device-width">'))


if __name__ == "__main__":
    unittest.main()
