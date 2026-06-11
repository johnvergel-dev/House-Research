import tempfile
import unittest
from pathlib import Path

from core import history
from core.config import Config


def row(i, price, **kw):
    base = {"id": f"id{i:09d}", "title": f"Listing {i}", "price": price,
            "zone": "Z", "source_url": f"https://x.co/{i}", "area_m2": 50,
            "bedrooms": 2, "source": "test"}
    base.update(kw)
    return base


class TestDiff(unittest.TestCase):
    def test_new_removed_price(self):
        prev = [row(1, 100), row(2, 200), row(3, 300)]
        cur = [row(1, 100), row(2, 180), row(4, 400)]
        ch = history.diff(prev, cur)
        self.assertEqual(ch["new"], ["id000000004"])
        self.assertEqual([r["id"] for r in ch["removed"]], ["id000000003"])
        self.assertEqual(ch["price_changes"],
                         [{"id": "id000000002", "old": 200, "new": 180, "pct": -10.0}])

    def test_blank_price_transitions_ignored(self):
        ch = history.diff([row(1, "")], [row(1, 500)])
        self.assertEqual(ch["price_changes"], [])

    def test_first_run(self):
        ch = history.diff([], [row(1, 100)])
        self.assertTrue(ch["first_run"])
        self.assertEqual(ch["new"], ["id000000001"])


class TestCommitAndPrune(unittest.TestCase):
    def test_commit_writes_everything(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Config.default()
            cfg.base_dir = Path(tmp)
            ch1 = history.commit([row(1, 100), row(2, 200)], cfg)
            self.assertTrue(ch1["first_run"])
            ch2 = history.commit([row(1, 90), row(2, 200)], cfg)
            self.assertEqual(ch2["price_changes"][0]["pct"], -10.0)
            data = Path(tmp) / "data"
            self.assertTrue((data / "listings.csv").exists())
            self.assertTrue((data / "changes.json").exists())
            self.assertEqual(len(list((data / "history").glob("*.csv.gz"))), 2)
            # reread roundtrip
            rows = history.read_csv(data / "listings.csv")
            self.assertEqual(len(rows), 2)

    def test_prune(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp)
            src = data / "x.csv"
            src.write_text("id\n1\n", encoding="utf-8")
            for i in range(5):
                history.snapshot(src, data / "history", stamp=f"2026010{i}-000000")
            history.prune(data / "history", keep=2)
            left = sorted(p.name for p in (data / "history").glob("*.csv.gz"))
            self.assertEqual(left, ["20260103-000000.csv.gz", "20260104-000000.csv.gz"])


if __name__ == "__main__":
    unittest.main()
