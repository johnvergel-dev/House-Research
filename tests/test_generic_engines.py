import json
import unittest

from core.config import Config, PortalSpec
from portals.generic import GenericPortal, get_path, ldjson_products, resolve_field

try:
    from scrapling.parser import Selector  # noqa: F401
    HAS_SCRAPLING = True
except Exception:
    HAS_SCRAPLING = False


class TestPathTools(unittest.TestCase):
    def test_get_path(self):
        obj = {"a": {"b": [{"c": 7}]}}
        self.assertEqual(get_path(obj, "a.b.0.c"), 7)
        self.assertIsNone(get_path(obj, "a.b.9.c"))
        self.assertIsNone(get_path(obj, "a.x"))

    def test_resolve_field(self):
        item = {"x": "", "y": 5}
        self.assertEqual(resolve_field(item, "x|y"), 5)
        self.assertEqual(resolve_field(item, "=apartamento"), "apartamento")
        self.assertEqual(resolve_field(item, "missing"), "")


def nextdata_page(items):
    blob = {"props": {"pageProps": {"results": {"items": items}}}}
    return ('<html><script id="__NEXT_DATA__" type="application/json">'
            + json.dumps(blob) + "</script></html>")


class TestNextDataEngine(unittest.TestCase):
    def portal(self):
        spec = PortalSpec(name="x", engine="next_data",
                          search_url="https://e.x/s/{zone}",
                          items_path="props.pageProps.results.items",
                          url_prefix="https://e.x",
                          fields={"title": "title", "price": "price.amount",
                                  "area_m2": "m2", "bedrooms": "bedrooms|rooms",
                                  "source_url": "link", "tipo": "=apartamento"})
        return GenericPortal(spec, Config.default())

    def test_parse(self):
        html = nextdata_page([{"title": "Piso", "price": {"amount": 1000},
                               "m2": 50, "rooms": 3, "link": "/p/1"}])
        items = self.portal().parse(html, "Centro")
        self.assertEqual(len(items), 1)
        it = items[0]
        self.assertEqual(it["price"], 1000)
        self.assertEqual(it["bedrooms"], 3)                  # via "|" fallback
        self.assertEqual(it["source_url"], "https://e.x/p/1")  # prefixed
        self.assertEqual(it["tipo"], "apartamento")          # "=" constant
        self.assertEqual(it["zona"], "Centro")

    def test_bad_page(self):
        self.assertEqual(self.portal().parse("<html>no data</html>", "Z"), [])


class TestJsonLdEngine(unittest.TestCase):
    def test_itemlist_walk_and_overrides(self):
        ld = {"@type": "ItemList", "itemListElement": [{"item": {
            "@type": "Product", "name": "Apto - Bogotá/GALERIAS",
            "url": "https://s.x/p/1",
            "offers": {"price": 480, "itemOffered": {
                "numberOfBathroomsTotal": 2, "floorSize": {"value": 75},
                "geo": {"latitude": 4.63, "longitude": -74.07}}}}}]}
        html = '<script type="application/ld+json">' + json.dumps(ld) + "</script>"
        self.assertEqual(len(ldjson_products(html)), 1)
        spec = PortalSpec(name="ld", engine="jsonld", search_url="https://s.x/s")
        items = GenericPortal(spec, Config.default()).parse(html, "Teusaquillo")
        self.assertEqual(items[0]["precio"], 480)
        self.assertEqual(items[0]["m2"], 75)
        self.assertEqual(items[0]["source_url"], "https://s.x/p/1")


@unittest.skipUnless(HAS_SCRAPLING, "scrapling parser not installed")
class TestCssEngine(unittest.TestCase):
    def test_parse(self):
        html = ('<div class="res"><h2 class="t">Casa A</h2>'
                '<span class="p">$300.000</span><a class="lk" href="/c/3">v</a></div>'
                '<div class="res"><h2 class="t">Casa B</h2>'
                '<span class="p">$400.000</span><a class="lk" href="/c/4">v</a></div>')
        spec = PortalSpec(name="css", engine="css", search_url="https://x/s",
                          items="div.res", url_prefix="https://x",
                          fields={"title": "h2.t::text", "precio": "span.p::text",
                                  "source_url": "a.lk::attr(href)"})
        items = GenericPortal(spec, Config.default()).parse(html, "Suba")
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0]["title"], "Casa A")
        self.assertEqual(items[1]["source_url"], "https://x/c/4")


if __name__ == "__main__":
    unittest.main()
