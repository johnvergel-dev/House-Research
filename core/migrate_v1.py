"""
core/migrate_v1.py — upgrade a v1 (Bogotá-era) setup to v2 in one command.

What changes between v1 and v2:
  * columns:   price_cop -> price, admin_cop -> monthly_fee, estrato -> stratum,
               acquisition_type for_sale -> listed, new operation column,
               (v1 CSVs scraped before tags shipped lack the tags column)
  * identity:  v1 ids hashed zone|address|area|bedrooms|PRICE — so a price
               change forged a "new" listing. v2 hashes the canonical URL
               (fuzzy key without price as fallback).

This command:
  1. reads the v1 listings.csv (default ./listings.csv),
  2. rewrites every row in v2 form with a fresh id,
  3. writes data/listings.csv + a cumulative data/id_migration.json
     (old id -> new id) that the viewer uses ONCE per old id to carry your
     browser-saved statuses/notes/tags over — nothing is lost,
  4. seeds data/history/ with the migrated CSV as snapshot zero, so your very
     next scrape diffs against your real baseline,
  5. writes a config.toml mirroring the old filters.py defaults (skipped if
     you already have one).

Idempotent: refuses to run twice unless --force. Your original CSVs are
never modified.
"""

import csv
import gzip
import json
import shutil
from datetime import date
from pathlib import Path

from core.config import Config, load_config, write_viewer_config, ConfigError
from core.history import snapshot
from core.normalize import write_csv, parse_money, parse_int
from core.schema import listing_id, build_maps_url, build_streetview_url

# The exact values the v1 filters.py shipped with — reproduced so the user's
# migrated config behaves identically to their old pipeline.
V1_CONFIG_TOML = """\
# apthunt config — written by `apthunt migrate-v1` from your v1 filters.py.
# Every key explained in docs/CONFIG.md

[app]
name = "Caza Apartamentos"

[search]
operation = "sale"
property_types = ["apartamento"]
city = "Bogotá, Colombia"

[filters]
price_min = 0
price_max = 800_000_000
min_bedrooms = 2
min_bathrooms = 1
require_parking = false
max_age_years = 30
exclude_types = ["casa", "house", "casa campestre", "lote", "local", "oficina"]
zones = [
    "Chapinero", "Teusaquillo", "Chicó", "Usaquén",
    "Suba", "Toberín", "Cedritos", "Cantalejo",
    "Modelia", "Hayuelos", "Fontibón",
]

[locale]
language = "es"
currency = "COP"
locale = "es-CO"
price_shorthand_multiplier = 1_000_000
phone_country_code = "57"

[map]
center = [4.66, -74.07]
zoom = 12

[notify]
ntfy_topic = ""
server = "https://ntfy.sh"
notify_on = ["new", "price_drop"]

[output]
data_dir = "data"
history_keep = 60

[portals.fincaraiz]
enabled = true
city_slug = "bogota"
max_pages = 3
delay = 6

[portals.ciencuadras]
enabled = true
city_slug = "bogota"
delay = 6

[portals.properati]
enabled = true
city_slug = "bogota-d-c-colombia"
delay = 6

[portals.metrocuadrado]
enabled = false
"""

_RENAMES = {"price_cop": "price", "admin_cop": "monthly_fee", "estrato": "stratum"}


def upgrade_row(v1: dict, cfg: Config) -> dict:
    """One v1 CSV row -> v2 row with a fresh id. Pure; unit-tested."""
    row = dict(v1)
    for old, new in _RENAMES.items():
        if old in row:
            row[new] = row.pop(old)
    if row.get("acquisition_type") == "for_sale":
        row["acquisition_type"] = "listed"
    row.setdefault("operation", cfg.search.operation)
    row.setdefault("tags", "")
    # regenerate the derived link columns with the configured city
    row["maps_url"] = build_maps_url(row.get("address", ""), row.get("zone", ""),
                                     cfg.search.city, row.get("lat"), row.get("lng"))
    row["streetview_url"] = build_streetview_url(row.get("address", ""), row.get("zone", ""),
                                                 cfg.search.city, row.get("lat"), row.get("lng"))
    row["id"] = listing_id(row)
    return row


def migrate(args) -> int:
    src = Path(args.input)
    if not src.exists():
        print(f"{src} not found — nothing to migrate. "
              f"(--input points at your v1 listings.csv)")
        return 1

    # config first: reuse an existing config.toml, else write the v1-equivalent
    cfg_path = Path(args.config)
    wrote_config = False
    if not cfg_path.exists():
        cfg_path.write_text(V1_CONFIG_TOML, encoding="utf-8")
        wrote_config = True
    cfg = load_config(cfg_path)

    out = cfg.data_dir() / "listings.csv"
    if out.exists() and not args.force:
        print(f"{out} already exists — looks migrated. Use --force to redo it.")
        return 1

    with open(src, newline="", encoding="utf-8") as f:
        v1_rows = list(csv.DictReader(f))
    if not v1_rows:
        print(f"{src} is empty — nothing to migrate.")
        return 1

    rows, id_map, merges = [], {}, 0
    seen_new = {}
    for v1 in v1_rows:
        old_id = v1.get("id", "")
        row = upgrade_row(v1, cfg)
        if row["id"] in seen_new:                  # two v1 rows collapse in v2
            merges += 1                            # (e.g. same URL at two prices)
            keeper = seen_new[row["id"]]
            for k, v in row.items():               # keep the richer value set
                if keeper.get(k) in ("", 0, None) and v not in ("", 0, None):
                    keeper[k] = v
        else:
            seen_new[row["id"]] = row
            rows.append(row)
        if old_id:
            id_map[old_id] = row["id"]

    # recompute price_per_m2 after any merges
    for r in rows:
        price, area = parse_money(r.get("price")), parse_int(r.get("area_m2"))
        r["price_per_m2"] = round(price / area) if (price and area) else ""

    write_csv(rows, out)

    mig_path = cfg.data_dir() / "id_migration.json"
    payload = {"created": date.today().isoformat(), "map": {}}
    if mig_path.exists():
        try:
            payload = json.loads(mig_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    payload.setdefault("map", {}).update(
        {old: new for old, new in id_map.items() if old != new})
    mig_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                        encoding="utf-8")

    hist = cfg.data_dir() / "history"
    if not any(hist.glob("*.csv.gz")):
        # date the baseline snapshot from the data itself (newest date_found)
        stamp = max((r.get("date_found", "") for r in rows), default="")
        stamp = (stamp.replace("-", "") + "-000000") if stamp else None
        snapshot(out, hist, stamp)

    write_viewer_config(cfg)

    changed = sum(1 for old, new in id_map.items() if old != new)
    print(f"\nMigrated {len(v1_rows)} v1 rows -> {len(rows)} v2 rows "
          f"({merges} merged)")
    print(f"ids changed: {changed}/{len(id_map)}; sample:")
    for old, new in list(id_map.items())[:3]:
        print(f"  {old} -> {new}")
    if wrote_config:
        print(f"Wrote {cfg_path} (your old filters.py values).")
    print(f"Wrote {out}, {mig_path.name}, baseline snapshot in data/history/.")
    print("\nNext: `python apthunt.py serve` and open the viewer once — it will "
          "re-attach your saved statuses/notes/tags to the new ids automatically.")
    return 0
