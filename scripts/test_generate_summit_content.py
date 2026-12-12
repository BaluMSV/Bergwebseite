import unittest

from generate_summit_content import extract_descriptions, extract_links, update_links, update_page


class SummitContentTests(unittest.TestCase):
    def test_extracts_quoted_keys_and_escaped_descriptions(self):
        source = '''  const summits = {
    "test-berg": {
      tour: "Weg \\"A\\" & Gipfel",
    },
    wank: {
      tour: "Zum Gipfel.",
    }
  };'''
        self.assertEqual(
            extract_descriptions(source),
            {"test-berg": 'Weg "A" & Gipfel', "wank": "Zum Gipfel."},
        )

    def test_missing_or_duplicate_tour_fails(self):
        for entries in ('name: "Wank",', 'tour: "A",\n      tour: "B",'):
            source = f"  const summits = {{\n    wank: {{\n      {entries}\n    }}\n  }};"
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                extract_descriptions(source)

    def test_update_escapes_text_and_is_idempotent(self):
        source = '<p data-tour>alt</p>\r\n<a href="planung.html">Tour</a>'
        updated = update_page(source, 'Weg <A> & "B"', "test.html")
        self.assertEqual(
            updated,
            '<p data-tour>Weg &lt;A&gt; &amp; "B"</p>\r\n<a href="planung.html">Tour</a>',
        )
        self.assertEqual(update_page(updated, 'Weg <A> & "B"', "test.html"), updated)

    def test_update_rejects_missing_or_multiple_targets(self):
        for source in ("<p></p>", "<p data-tour></p><p data-tour></p>"):
            with self.subTest(source=source), self.assertRaises(ValueError):
                update_page(source, "Text", "test.html")

    def test_links_are_static_escaped_and_idempotent(self):
        source = (
            '<p data-tour>Text</p><a class="plan-link" data-plan="tour" '
            'href="planung.html">Tour planen <span aria-hidden="true">↗</span></a>'
        )
        url = "https://example.com/tour?a=1&b=2"
        result = update_links(source, "test-berg", url, "test.html")
        self.assertIn('href="https://example.com/tour?a=1&amp;b=2"', result)
        self.assertIn('href="planung.html?gipfel=test-berg&amp;art=tour"', result)
        self.assertIn('target="_blank" rel="noopener noreferrer">Details', result)
        self.assertEqual(update_links(result, "test-berg", url, "test.html"), result)

    def test_link_source_validation(self):
        self.assertEqual(
            extract_links('window.outdooractiveLinks = Object.freeze({"wank": "https://example.com/"});'),
            {"wank": "https://example.com/"},
        )
        for value in ('"javascript:alert(1)"', '""', '"https://example.com/", "wank": "https://example.org/"'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                extract_links(f'window.outdooractiveLinks = Object.freeze({{"wank": {value}}});')

    def test_missing_or_duplicate_plan_links_fail(self):
        plan = '<a class="plan-link" data-plan="tour" href="planung.html">Tour planen</a>'
        for source in ("", plan + plan):
            with self.subTest(source=source), self.assertRaises(ValueError):
                update_links(source, "wank", "https://example.com/", "wank.html")


if __name__ == "__main__":
    unittest.main()
