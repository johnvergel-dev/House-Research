import unittest

from core.config import Config
from core.normalize import (normalize_all, normalize_one, parse_age_years,
                            parse_bool, parse_money, parse_phone)


def cfg():
    c = Config.default()
    c.search.city = "Bogotá, Colombia"
    c.locale.phone_country_code = "57"
    return c


class TestParsers(unittest.TestCase):
    def test_money(self):
        self.assertEqual(parse_money("COP $560.000.000"), 560000000)
        self.assertEqual(parse_money("560,000,000"), 560000000)
        self.assertEqual(parse_money(560000000), 560000000)
        self.assertEqual(parse_money(""), 0)

    def test_bool(self):
        self.assertEqual(parse_bool("sí"), 1)
        self.assertEqual(parse_bool("con parqueadero"), 1)
        self.assertEqual(parse_bool("no"), 0)

    def test_phone_country_code(self):
        self.assertEqual(parse_phone("301 234 5678", "57"), "573012345678")
        self.assertEqual(parse_phone("57 301 234 5678", "57"), "573012345678")
        self.assertEqual(parse_phone("301 234 5678", ""), "3012345678")

    def test_age(self):
        self.assertEqual(parse_age_years("Antigüedad: 8 años"), 8)
        self.assertIsNone(parse_age_years(""))
        self.assertGreaterEqual(parse_age_years("2015"), 10)


class TestNormalizeOne(unittest.TestCase):
    def test_legacy_spanish_keys_and_renames(self):
        raw = {"source": "fincaraiz", "url": "https://f.co/x",
               "titulo": "Apto", "zona": "Suba", "precio": "$300.000.000",
               "administracion": "$200.000", "habitaciones": "2", "banos": "1",
               "m2": "60", "estrato": 3, "parqueadero": "si",
               "acquisition_type": "for_sale"}
        row = normalize_one(raw, cfg())
        self.assertEqual(row["price"], 300000000)
        self.assertEqual(row["monthly_fee"], 200000)
        self.assertEqual(row["stratum"], 3)
        self.assertEqual(row["acquisition_type"], "listed")   # legacy mapped
        self.assertEqual(row["operation"], "sale")
        self.assertEqual(row["price_per_m2"], 5000000)
        self.assertIn("Bogot", row["maps_url"])

    def test_prospect_defaults(self):
        row = normalize_one({"acquisition_type": "prospect", "zona": "Chicó"}, cfg())
        self.assertEqual(row["seller_status"], "to_contact")
        self.assertEqual(row["price"], "")


class TestNormalizeAll(unittest.TestCase):
    def test_same_url_two_prices_one_row(self):
        a = {"url": "https://f.co/1", "zona": "Suba", "precio": 100, "m2": 50}
        b = {"url": "https://f.co/1", "zona": "Suba", "precio": 90, "m2": 50}
        rows, merged = normalize_all([a, b], cfg())
        self.assertEqual(len(rows), 1)
        self.assertEqual(merged, {})                  # same id -> not a "merge"

    def test_cross_portal_grouping_backfills_and_maps(self):
        a = {"source": "properati", "url": "https://p.co/1", "zona": "Suba",
             "direccion": "Calle 1 # 2-3", "m2": 60, "habitaciones": 2,
             "precio": 200}
        b = {"source": "fincaraiz", "url": "https://f.co/9", "zona": "Suba",
             "direccion": "Calle 1 # 2-3", "m2": 60, "habitaciones": 2,
             "precio": 200, "estrato": 4, "lat": 4.6, "lng": -74.1,
             "banos": 2, "antiguedad": "5"}
        rows, merged = normalize_all([a, b], cfg())
        self.assertEqual(len(rows), 1)
        keeper = rows[0]
        self.assertEqual(keeper["source"], "fincaraiz")        # richer row wins
        self.assertEqual(len(merged), 1)
        self.assertEqual(list(merged.values())[0], keeper["id"])
        self.assertIn("also on properati", keeper["notes"])

    def test_no_blind_merge_without_address(self):
        a = {"url": "https://p.co/1", "zona": "Suba", "m2": 60, "habitaciones": 2}
        b = {"url": "https://f.co/9", "zona": "Suba", "m2": 60, "habitaciones": 2}
        rows, merged = normalize_all([a, b], cfg())
        self.assertEqual(len(rows), 2)                # same specs, no address -> kept apart
        self.assertEqual(merged, {})


if __name__ == "__main__":
    unittest.main()
