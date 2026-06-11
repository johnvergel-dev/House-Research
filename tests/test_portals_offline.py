"""Portal parsers are pure functions — these tests run them offline.

Synthetic fixtures pin the field mapping. If a real captured page exists in
tests/fixtures/ (added from --dump-html runs), it is parsed too: that catches
portal redesigns the moment fixtures are refreshed."""

import json
import unittest
from pathlib import Path

from core.config import Config, PortalSpec
from portals.ciencuadras import CiencuadrasPortal, map_ciencuadras_product
from portals.fincaraiz import FincaraizPortal, extract_next_data
from portals.properati import parse_properati_cards

FIXTURES = Path(__file__).parent / "fixtures"


def fincaraiz_page(items):
    blob = {"props": {"pageProps": {"fetchResult": {"searchFast": {"data": items}}}}}
    return ('<html><script id="__NEXT_DATA__" type="application/json">'
            + json.dumps(blob) + "</script></html>")


def fr_portal():
    cfg = Config.default()
    cfg.filters.zones = ["Chapinero"]
    return FincaraizPortal(PortalSpec(name="fincaraiz", enabled=True,
                                      city_slug="bogota"), cfg)


class TestFincaraiz(unittest.TestCase):
    ITEM = {"title": "Apto prueba", "link": "/apartamento-en-venta/x-123",
            "price": {"amount": 560000000}, "commonExpenses": {"amount": 320000},
            "bedrooms": 2, "bathrooms": 2, "m2": 68, "stratum": 4, "garage": 1,
            "antiquity": 3, "latitude": 4.63, "longitude": -74.07,
            "img": "https://img.x/1.jpg",
            "locations": {"neighbourhood": [{"name": "La Soledad"}]},
            "property_type": {"name": "Apartamento"}}

    def test_mapping(self):
        items = fr_portal().parse(fincaraiz_page([self.ITEM]), "Chapinero")
        self.assertEqual(len(items), 1)
        it = items[0]
        self.assertEqual(it["precio"], 560000000)
        self.assertEqual(it["monthly_fee"], 320000)
        self.assertEqual(it["estrato"], 4)
        self.assertEqual(it["antiguedad"], "15")          # antiquity code 3 -> 15y
        self.assertEqual(it["barrio"], "La Soledad")
        self.assertTrue(it["url"].startswith("https://www.fincaraiz.com.co/"))
        self.assertEqual(it["zona"], "Chapinero")

    def test_no_next_data(self):
        self.assertIsNone(extract_next_data("<html></html>"))
        self.assertEqual(fr_portal().parse("<html></html>", "Z"), [])

    def test_pagination_and_url(self):
        p = fr_portal()
        zone, base = next(iter(p.zone_searches()))
        self.assertEqual(base, "https://www.fincaraiz.com.co/venta/apartamentos/bogota/chapinero")
        self.assertEqual(p.page_url(base, 2), base + "/pagina2")
        self.assertEqual(p.page_url(base, 1), base)


class TestCiencuadras(unittest.TestCase):
    def test_mapping(self):
        p = {"name": "Apartamento en venta - Bogotá/LA SOLEDAD",
             "url": "https://www.ciencuadras.com/p/1",
             "offers": {"price": 480000000, "itemOffered": {
                 "numberOfBathroomsTotal": 2, "floorSize": {"value": 75},
                 "geo": {"latitude": 4.63, "longitude": -74.07}}}}
        it = map_ciencuadras_product(p, "Teusaquillo")
        self.assertEqual(it["precio"], 480000000)
        self.assertEqual(it["barrio"], "LA SOLEDAD")
        self.assertEqual(it["m2"], 75)
        self.assertEqual(it["zona"], "Teusaquillo")


class TestProperati(unittest.TestCase):
    HTML = ('<a href="/detalle/1" data-test="snippet__title">Apto en Chapinero</a>'
            '<div data-test="snippet__price">$ 558.999.999</div>'
            '<div data-test="snippet__location">Chapinero, Bogotá</div>'
            '<span data-test="bedrooms-value">2 habitaciones</span>'
            '<span data-test="full-bathrooms-value">2</span>'
            '<span data-test="area-value">62 m²</span>')

    def test_mapping(self):
        items = parse_properati_cards(self.HTML, [("Chapinero", "chapinero")])
        self.assertEqual(len(items), 1)
        it = items[0]
        self.assertEqual(it["zona"], "Chapinero")
        self.assertEqual(it["url"], "https://www.properati.com.co/detalle/1")
        self.assertIn("558.999.999", it["precio"])
        self.assertIn("2", it["habitaciones"])


def _real_fixture_case(name, parse, min_items=1):
    path = FIXTURES / name

    @unittest.skipUnless(path.exists(), f"{name} not captured yet")
    def test(self):
        html = path.read_text(encoding="utf-8")
        items = parse(html)
        self.assertGreaterEqual(len(items), min_items,
                                f"{name}: portal markup may have changed")
        with_price = sum(1 for i in items if i.get("precio"))
        self.assertGreater(with_price, 0, f"{name}: no prices parsed")
    return test


class TestRealFixtures(unittest.TestCase):
    """Auto-skip until real pages are captured via scrape --dump-html."""
    test_fincaraiz = _real_fixture_case(
        "fincaraiz_search.html", lambda h: fr_portal().parse(h, "Chapinero"))
    test_ciencuadras = _real_fixture_case(
        "ciencuadras_search.html",
        lambda h: CiencuadrasPortal(PortalSpec(name="ciencuadras", enabled=True),
                                    Config.default()).parse(h, "Chapinero"))
    test_properati = _real_fixture_case(
        "properati_search.html",
        lambda h: parse_properati_cards(h, [("Chapinero", "chapinero")]))


if __name__ == "__main__":
    unittest.main()
