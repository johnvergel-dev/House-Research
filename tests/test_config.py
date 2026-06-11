import tempfile
import unittest
from pathlib import Path

from core.config import ConfigError, load_config, zone_slug

REPO = Path(__file__).resolve().parent.parent


def write_cfg(body: str) -> str:
    f = tempfile.NamedTemporaryFile("w", suffix=".toml", delete=False,
                                    encoding="utf-8")
    f.write(body)
    f.close()
    return f.name


class TestExampleConfig(unittest.TestCase):
    def test_example_loads(self):
        """config.example.toml is documentation — it must always parse."""
        cfg = load_config(REPO / "config.example.toml")
        self.assertEqual(cfg.search.operation, "sale")
        self.assertEqual({s.name for s in cfg.enabled_portals()},
                         {"fincaraiz", "ciencuadras", "properati"})
        self.assertIn(("Chicó", "chico"), cfg.filters.zone_pairs())
        self.assertIn("chicó", cfg.filters.zone_terms())
        self.assertTrue(cfg.tag_presets)


class TestZoneSlug(unittest.TestCase):
    def test_accent_strip(self):
        self.assertEqual(zone_slug("Fontibón"), "fontibon")
        self.assertEqual(zone_slug("Chicó"), "chico")
        self.assertEqual(zone_slug("La Soledad"), "la-soledad")

    def test_override(self):
        self.assertEqual(zone_slug("Chicó", {"Chicó": "chico-bogota"}),
                         "chico-bogota")


class TestValidation(unittest.TestCase):
    def test_missing_file(self):
        with self.assertRaises(ConfigError):
            load_config("definitely-not-here.toml")

    def test_bad_operation(self):
        p = write_cfg('[search]\noperation = "lease"\n')
        with self.assertRaises(ConfigError) as cm:
            load_config(p)
        self.assertIn("operation", str(cm.exception))

    def test_unknown_key_reported(self):
        p = write_cfg('[filters]\nprice_maxx = 5\n')
        with self.assertRaises(ConfigError) as cm:
            load_config(p)
        self.assertIn("price_maxx", str(cm.exception))

    def test_custom_portal_needs_engine(self):
        p = write_cfg('[portals.mysite]\nenabled = true\n')
        with self.assertRaises(ConfigError) as cm:
            load_config(p)
        self.assertIn("engine", str(cm.exception))

    def test_price_max_placeholder_needs_budget(self):
        p = write_cfg(
            '[portals.x]\nenabled = true\nengine = "jsonld"\n'
            'search_url = "https://a.b/s?max={price_max}"\n')
        with self.assertRaises(ConfigError) as cm:
            load_config(p)
        self.assertIn("price_max", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
