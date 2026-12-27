from pathlib import Path
import unittest
from audit import inspect_html

URL = "https://example.com/"


class Pages(unittest.TestCase):
    def test_fixture(self):
        p = inspect_html(Path("examples/landing.html").read_text(), URL)
        self.assertEqual(p["canonical"], [URL+"tea/"])
        self.assertEqual(p["json_ld_types"], ["Product"])
        self.assertEqual(p["hreflang"], [["fr", URL+"fr/the/"]])
        self.assertEqual(p["review"], ["heading_level_skipped","check_noindex_scope","image_missing_alt"])
        self.assertEqual(p["links"], dict(same_host=1,other_host=1,other=0,nofollow=1))

    def test_svg(self):
        p = inspect_html("<title>Blog</title><svg><title>Logo</title></svg>", URL)
        self.assertEqual(p["titles"], ["Blog"])

    def test_duplicates_and_bot(self):
        p = inspect_html("<h1>1</h1><h1>2</h1>", URL, ["googlebot: noindex"])
        self.assertIn("check_noindex_scope", p["review"])
        self.assertIn("review_h1", p["review"])

    def test_ld_error(self):
        p = inspect_html('<script type="application/ld+json">{broken}</script>', URL)
        self.assertIn("invalid_json_ld", p["review"])

    def test_base(self):
        p = inspect_html('<base href="/x/"><a href="y">Y</a><img alt="">', URL)
        self.assertEqual(p["link_examples"], [URL+"x/y"])
        self.assertEqual(p["images"]["missing_alt"], 0)

    def test_size(self):
        with self.assertRaises(ValueError):
            inspect_html("a"*1_048_577, URL)
