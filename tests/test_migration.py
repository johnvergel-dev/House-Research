import argparse
import csv
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from core.migrate_v1 import migrate

FIXTURE = Path(__file__).parent / "fixtures" / "v1_listings_sample.csv"


def run_migration(tmp: Path, force=False) -> int:
    args = argparse.Namespace(input=str(tmp / "listings.csv"),
                              config=str(tmp / "config.toml"), force=force)
    return migrate(args)


class TestMigration(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.tmp = Path(self.tmpdir.name)
        shutil.copy(FIXTURE, self.tmp / "listings.csv")

    def tearDown(self):
        self.tmpdir.cleanup()

    def read_out(self):
        with open(self.tmp / "data" / "listings.csv", newline="",
                  encoding="utf-8") as f:
            return list(csv.DictReader(f))

    def test_end_to_end(self):
        self.assertEqual(run_migration(self.tmp), 0)
        rows = self.read_out()
        # 5 v1 rows, two share a URL (price-change ghost) -> 4 v2 rows
        self.assertEqual(len(rows), 4)
        head = rows[0].keys()
        for col in ("price", "monthly_fee", "stratum", "operation", "tags"):
            self.assertIn(col, head)
        for gone in ("price_cop", "admin_cop", "estrato"):
            self.assertNotIn(gone, head)
        self.assertTrue(all(r["operation"] == "sale" for r in rows))
        self.assertTrue(all(r["acquisition_type"] in ("listed", "prospect")
                            for r in rows))

        mig = json.loads((self.tmp / "data" / "id_migration.json")
                         .read_text(encoding="utf-8"))["map"]
        self.assertEqual(len(mig), 5)                 # every old id mapped
        # the URL-duplicated pair must map to the SAME survivor
        self.assertEqual(mig["oldid0000002"], mig["oldid0000003"])
        # prospect (no URL) got a fuzzy id and is still present
        prospect = [r for r in rows if r["acquisition_type"] == "prospect"]
        self.assertEqual(len(prospect), 1)
        self.assertEqual(mig["oldid0000005"], prospect[0]["id"])

        # baseline snapshot seeded, dated from the data
        snaps = list((self.tmp / "data" / "history").glob("*.csv.gz"))
        self.assertEqual(len(snaps), 1)
        self.assertIn("20260607", snaps[0].name)

        # config written with the v1 values
        cfg_text = (self.tmp / "config.toml").read_text(encoding="utf-8")
        self.assertIn("800_000_000", cfg_text)
        self.assertIn("Chapinero", cfg_text)

    def test_refuses_rerun_without_force(self):
        self.assertEqual(run_migration(self.tmp), 0)
        self.assertEqual(run_migration(self.tmp), 1)

    def test_deterministic(self):
        run_migration(self.tmp)
        first = (self.tmp / "data" / "id_migration.json").read_text(encoding="utf-8")
        run_migration(self.tmp, force=True)
        second = (self.tmp / "data" / "id_migration.json").read_text(encoding="utf-8")
        self.assertEqual(json.loads(first)["map"], json.loads(second)["map"])


if __name__ == "__main__":
    unittest.main()
