"""Identity is the contract everything else leans on: localStorage edits,
history diffs and the v1 migration all key off listing_id. Golden values
here must NEVER change without a migration plan."""

import unittest

from core.schema import canonical_url, listing_id


class TestCanonicalUrl(unittest.TestCase):
    def test_strips_tracking_and_fragment(self):
        a = canonical_url("https://www.Site.co/Apto-1?utm_source=mail&utm_x=1&fbclid=Z#fotos")
        b = canonical_url("https://www.site.co/Apto-1")
        self.assertEqual(a, b)

    def test_keeps_meaningful_query(self):
        a = canonical_url("https://site.co/detail?id=99&utm_medium=x")
        self.assertIn("id=99", a)
        self.assertNotIn("utm", a)

    def test_trailing_slash_and_case(self):
        self.assertEqual(canonical_url("HTTPS://WWW.X.CO/a/b/"),
                         canonical_url("https://www.x.co/a/b"))

    def test_path_case_preserved(self):
        # URL paths are case-sensitive; only scheme/host fold
        self.assertNotEqual(canonical_url("https://x.co/AB"),
                            canonical_url("https://x.co/ab"))


class TestListingId(unittest.TestCase):
    def test_golden_url_id(self):
        row = {"source_url": "https://www.fincaraiz.com.co/apto-123"}
        self.assertEqual(listing_id(row), "c551ee52591b")

    def test_price_change_keeps_id(self):
        a = {"source_url": "https://x.co/1", "price": 100}
        b = {"source_url": "https://x.co/1", "price": 90}
        self.assertEqual(listing_id(a), listing_id(b))

    def test_fallback_without_url_ignores_price(self):
        a = {"zone": "Chapinero", "address": "Cra 9 # 71-22",
             "area_m2": 80, "bedrooms": 2, "price": 500}
        b = dict(a, price=450)
        self.assertEqual(listing_id(a), listing_id(b))
        self.assertEqual(listing_id(a), listing_id(
            {k: v for k, v in a.items() if k != "price"}))

    def test_golden_fallback_id(self):
        row = {"zone": "Chapinero", "address": "Cra 9 # 71-22",
               "area_m2": 80, "bedrooms": 2}
        self.assertEqual(listing_id(row), "b5286e9d9bb5")


if __name__ == "__main__":
    unittest.main()
