"""
core/normalize.py — turn raw, source-specific listing dicts into clean rows.

Usage:
    from core.normalize import normalize_all, write_csv
    rows, merged = normalize_all(raw_listings, cfg)
    write_csv(rows, "data/listings.csv")

The point: every portal parser can be sloppy. It just needs to hand back dicts
with SOME of these loose keys, and this module does the cleaning, parsing,
dedup, and link generation.

Loose input keys understood (all optional, Spanish or English):
    source, url/source_url, title/titulo, zone/area/zona, neighborhood/barrio,
    address/direccion, price/precio (price_cop legacy), monthly_fee/admin/
    administracion (admin_cop legacy), bedrooms/habitaciones/alcobas,
    bathrooms/banos/baños, area_m2/m2/metros, stratum/estrato,
    parking/parqueadero, age_years/antiguedad/age, operation,
    acquisition_type (listed|prospect; for_sale legacy), seller_status,
    contact_name/contacto, phone/contact_phone/telefono, lat, lng,
    image/image_url/imagen, date_found, status, notes/notas, tags
"""

import csv
import re
from datetime import date
from pathlib import Path

from core.schema import FIELDS, listing_id, build_maps_url, build_streetview_url


# ---------- field parsers ----------

def _first(d, *keys, default=""):
    for k in keys:
        if k in d and d[k] not in (None, ""):
            return d[k]
    return default


def parse_money(value) -> int:
    """'COP $560.000.000' / '560,000,000' / '$320.000 admin' -> 560000000 (digits only)"""
    if value in (None, ""):
        return 0
    if isinstance(value, (int, float)):
        return int(value)
    digits = re.sub(r"[^\d]", "", str(value))
    return int(digits) if digits else 0


def parse_int(value, default=0):
    if value in (None, ""):
        return default
    if isinstance(value, (int, float)):
        return int(value)
    m = re.search(r"\d+", str(value))
    return int(m.group()) if m else default


def parse_bool(value) -> int:
    if value in (None, ""):
        return 0
    if isinstance(value, (int, float)):
        return 1 if value else 0
    truthy = {"1", "true", "si", "sí", "yes", "y", "incluido", "permitido",
              "amoblado", "con parqueadero"}
    return 1 if str(value).strip().lower() in truthy else 0


def parse_phone(value, country_code: str = "") -> str:
    """Keep digits; prepend the configured country code to bare 10-digit
    national mobile numbers (so tel:/WhatsApp links work)."""
    if not value:
        return ""
    digits = re.sub(r"[^\d]", "", str(value))
    if (country_code and len(digits) == 10
            and not digits.startswith(country_code)):
        return country_code + digits
    return digits


def parse_age_years(value):
    """
    'Antigüedad: 8 años' -> 8 ; 'Más de 20 años' -> 20 ;
    a construction year like '2015' -> age from current year.
    Returns None if nothing parseable (so we don't discard on missing data).
    """
    if not value:
        return None
    s = str(value)
    m_year = re.search(r"\b(19|20)\d{2}\b", s)
    if m_year:
        return max(0, date.today().year - int(m_year.group()))
    m = re.search(r"\d+", s)
    return int(m.group()) if m else None


# ---------- normalization ----------

def normalize_one(raw: dict, cfg) -> dict:
    zone = _first(raw, "zone", "area", "zona")
    neighborhood = _first(raw, "neighborhood", "barrio")
    address = _first(raw, "address", "direccion")
    lat = raw.get("lat", "")
    lng = raw.get("lng", "")

    price = parse_money(_first(raw, "price", "precio", "price_cop"))
    area = parse_int(_first(raw, "area_m2", "m2", "metros", "area"))

    # listed vs prospect. Accept it directly (legacy for_sale included), or
    # infer from a legacy walk-in / presential dict so older entries keep working.
    acq = str(_first(raw, "acquisition_type", default="")).strip().lower()
    if acq == "for_sale":
        acq = "listed"
    if not acq:
        lt = str(_first(raw, "listing_type")).strip().lower()
        acq = "prospect" if lt in ("presential", "prospect", "walk_in") else "listed"

    # Prospects start life as "to_contact" (the daily call list); listings "unknown".
    seller = (str(_first(raw, "seller_status", default="")).strip().lower()
              or ("to_contact" if acq == "prospect" else "unknown"))

    age = parse_age_years(_first(raw, "age_years", "antiguedad", "antigüedad", "age"))

    row = {
        "source":       _first(raw, "source", default="unknown"),
        "source_url":   _first(raw, "source_url", "url"),
        "title":        _first(raw, "title", "titulo"),
        "zone":         zone,
        "neighborhood": neighborhood,
        "address":      address,
        "price":        price if price else "",              # blank for prospects
        "price_per_m2": round(price / area) if (price and area) else "",
        "monthly_fee":  parse_money(_first(raw, "monthly_fee", "admin_cop",
                                           "admin", "administracion")),
        "bedrooms":     parse_int(_first(raw, "bedrooms", "habitaciones", "alcobas")),
        "bathrooms":    parse_int(_first(raw, "bathrooms", "banos", "baños")),
        "area_m2":      area,
        "stratum":      parse_int(_first(raw, "stratum", "estrato"), default=0),
        "parking":      parse_bool(_first(raw, "parking", "parqueadero")),
        "age_years":    age if age is not None else "",
        "operation":    (str(_first(raw, "operation", default="")).strip().lower()
                         or cfg.search.operation),
        "acquisition_type": acq,
        "seller_status":    seller,
        "contact_name": _first(raw, "contact_name", "contacto"),
        "contact_phone": parse_phone(_first(raw, "contact_phone", "phone", "telefono"),
                                     cfg.locale.phone_country_code),
        "lat":          lat,
        "lng":          lng,
        "image_url":    _first(raw, "image_url", "image", "imagen"),
        "date_found":   _first(raw, "date_found", default=date.today().isoformat()),
        "status":       _first(raw, "status", default="new"),
        "notes":        _first(raw, "notes", "notas"),
        "tags":         _first(raw, "tags", default=""),
    }

    row["maps_url"] = build_maps_url(address, zone, cfg.search.city, lat, lng)
    row["streetview_url"] = build_streetview_url(address, zone, cfg.search.city, lat, lng)
    row["id"] = listing_id(row)
    return row


def _also_on(row: dict, other_source: str):
    if other_source and other_source not in (row.get("notes") or ""):
        row["notes"] = ((row.get("notes") or "") +
                        f" | also on {other_source}").strip(" |")


# Fields worth backfilling onto the kept row when two portals list the same
# property and one of them knows more. User-owned fields (status/notes/tags)
# and identity fields are deliberately NOT in this list.
_FILLABLE = ["neighborhood", "monthly_fee", "bedrooms", "bathrooms", "stratum",
             "parking", "age_years", "lat", "lng", "image_url",
             "contact_name", "contact_phone", "price"]


def _richness(row: dict) -> int:
    return sum(1 for k in FIELDS if row.get(k) not in ("", 0, None))


def _fuzzy_key(row: dict) -> str:
    return (f"{row['zone']}|{row['address']}|{row['area_m2']}|"
            f"{row['bedrooms']}").lower()


def normalize_all(raw_listings, cfg):
    """
    Normalize + dedup. Returns (rows, merged_ids) where merged_ids maps every
    dropped duplicate's id -> the surviving row's id (the viewer uses this to
    keep your saved edits attached after a merge).

    Pass 1 — identical id (same canonical URL, or same fuzzy fallback key):
             keep the first, note the extra source.
    Pass 2 — same property listed on different portals (different URLs):
             group on zone|address|area|bedrooms when an address is present,
             keep the richest row, backfill its blanks, note the extra source.
    """
    by_id, merged_ids = {}, {}
    for raw in raw_listings:
        row = normalize_one(raw, cfg)
        if row["id"] in by_id:
            existing = by_id[row["id"]]
            if row["source"] != existing["source"]:
                _also_on(existing, row["source"])
            continue
        by_id[row["id"]] = row

    groups = {}
    for row in by_id.values():
        key = _fuzzy_key(row) if row["address"] else f"__solo__{row['id']}"
        groups.setdefault(key, []).append(row)

    out = []
    for rows in groups.values():
        keeper = max(rows, key=_richness)            # ties -> first (dict order)
        for other in rows:
            if other is keeper:
                continue
            merged_ids[other["id"]] = keeper["id"]
            _also_on(keeper, other["source"])
            for k in _FILLABLE:
                if keeper.get(k) in ("", 0, None) and other.get(k) not in ("", 0, None):
                    keeper[k] = other[k]
        # refresh derived fields in case the backfill added price/area/coords
        price, area = parse_money(keeper["price"]), parse_int(keeper["area_m2"])
        keeper["price_per_m2"] = round(price / area) if (price and area) else ""
        keeper["maps_url"] = build_maps_url(keeper["address"], keeper["zone"],
                                            cfg.search.city, keeper["lat"], keeper["lng"])
        keeper["streetview_url"] = build_streetview_url(keeper["address"], keeper["zone"],
                                                        cfg.search.city, keeper["lat"], keeper["lng"])
        out.append(keeper)
    return out, merged_ids


def write_csv(rows, path="data/listings.csv") -> str:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        for r in rows:
            writer.writerow({k: r.get(k, "") for k in FIELDS})
    print(f"Wrote {len(rows)} listings -> {path}")
    return str(path)
