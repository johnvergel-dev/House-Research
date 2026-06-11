import unittest

from core.config import FiltersCfg
from core.filters import passes_detail_filter, passes_quick_filter


def f(**kw):
    base = dict(price_min=0, price_max=800_000_000, min_bedrooms=2,
                min_bathrooms=1, require_parking=False, max_age_years=30,
                exclude_types=["casa", "lote", "oficina"],
                zones=["Chapinero", "Chicó"])
    base.update(kw)
    return FiltersCfg(**base)


class TestQuickFilter(unittest.TestCase):
    def test_passes(self):
        card = {"tipo": "apartamento", "zona": "Chapinero",
                "precio": "$500.000.000", "habitaciones": 2, "banos": 2}
        self.assertTrue(passes_quick_filter(card, f()))

    def test_rejects_type(self):
        self.assertFalse(passes_quick_filter({"tipo": "casa campestre"}, f()))

    def test_zone_accent_insensitive(self):
        # portal prints "chico" without accent; config says "Chicó"
        card = {"tipo": "apto", "zona": "chico", "precio": 100, "habitaciones": 3}
        self.assertTrue(passes_quick_filter(card, f()))

    def test_rejects_price_over_cap(self):
        card = {"tipo": "apto", "zona": "Chapinero", "precio": 900_000_000,
                "habitaciones": 2}
        self.assertFalse(passes_quick_filter(card, f()))

    def test_no_cap_when_zero(self):
        card = {"tipo": "apto", "zona": "Chapinero", "precio": 900_000_000,
                "habitaciones": 2, "banos": 1}
        self.assertTrue(passes_quick_filter(card, f(price_max=0)))

    def test_missing_fields_pass(self):
        # unknowns are never grounds for rejection at L2
        self.assertTrue(passes_quick_filter({"zona": "Chapinero"}, f()))


class TestDetailFilter(unittest.TestCase):
    def test_age_cap(self):
        self.assertFalse(passes_detail_filter({"antiguedad": "35 años"}, f()))
        self.assertTrue(passes_detail_filter({"antiguedad": "10 años"}, f()))
        self.assertTrue(passes_detail_filter({"antiguedad": "35"}, f(max_age_years=None)))

    def test_parking(self):
        self.assertFalse(passes_detail_filter({}, f(require_parking=True)))
        self.assertTrue(passes_detail_filter({"parqueadero": "si"},
                                             f(require_parking=True)))


if __name__ == "__main__":
    unittest.main()
