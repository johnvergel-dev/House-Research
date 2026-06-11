"""
normalize.py — turn raw, source-specific listing dicts into one clean listings.csv

Usage:
    from normalize import normalize_all, write_csv
    rows = normalize_all(raw_listings)      # raw_listings: list[dict] from any scraper
    write_csv(rows, "listings.csv")

The point: every scraper can be sloppy. It just needs to hand back dicts with
SOME of these loose keys, and this module does the cleaning, parsing,
dedup, and link-generation.

Loose input keys understood (all optional):
    source, url/source_url, title, zone/area, neighborhood/barrio, address,
    price, admin/administracion, bedrooms/habitaciones, bathrooms/banos,
    area_m2/m2/metros, estrato, parking/parqueadero, antiguedad/age,
    acquisition_type (for_sale|prospect), seller_status, contact_name,
    phone/contact_phone, lat, lng, image/image_url, date_found, status, notes
"""

import csv
import re
import hashlib
from datetime import date

from schema import FIELDS, build_maps_url, build_streetview_url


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


def parse_int(value, default=0) -> int:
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


def parse_phone(value) -> str:
    """Keep digits, default Colombia country code 57 for 10-digit cell numbers."""
    if not value:
        return ""
    digits = re.sub(r"[^\d]", "", str(value))
    if len(digits) == 10 and digits.startswith("3"):   # CO mobile
        return "57" + digits
    return digits


def parse_age_years(value):
    """
    'Antigüedad: 8 años' -> 8 ; 'Más de 20 años' -> 20 ;
    a construction year like '2015' -> age from current year.
    Returns None if nothing parseable (so we don't discard / store on missing data).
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

def normalize_one(raw: dict) -> dict:
    zone = _first(raw, "zone", "area", "zona")
    neighborhood = _first(raw, "neighborhood", "barrio")
    address = _first(raw, "address", "direccion")
    lat = raw.get("lat", "")
    lng = raw.get("lng", "")

    price = parse_money(_first(raw, "price_cop", "price", "precio"))
    area = parse_int(_first(raw, "area_m2", "m2", "metros", "area"))

    # for_sale vs prospect. Accept it directly, or infer from a legacy
    # walk-in / presential dict so older entries keep working.
    acq = str(_first(raw, "acquisition_type", default="")).strip().lower()
    if not acq:
        lt = str(_first(raw, "listing_type")).strip().lower()
        acq = "prospect" if lt in ("presential", "prospect", "walk_in") else "for_sale"

    # Prospects start life as "to_contact" (the daily call list); sale listings "unknown".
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
        "price_cop":    price if price else "",                 # blank for prospects
        "price_per_m2": round(price / area) if (price and area) else "",
        "admin_cop":    parse_money(_first(raw, "admin_cop", "admin", "administracion")),
        "bedrooms":     parse_int(_first(raw, "bedrooms", "habitaciones", "alcobas")),
        "bathrooms":    parse_int(_first(raw, "bathrooms", "banos", "baños")),
        "area_m2":      area,
        "estrato":      parse_int(_first(raw, "estrato"), default=0),
        "parking":      parse_bool(_first(raw, "parking", "parqueadero")),
        "age_years":    age if age is not None else "",
        "acquisition_type": acq,
        "seller_status":    seller,
        "contact_name": _first(raw, "contact_name", "contacto"),
        "contact_phone": parse_phone(_first(raw, "contact_phone", "phone", "telefono")),
        "lat":          lat,
        "lng":          lng,
        "image_url":    _first(raw, "image_url", "image", "imagen"),
        "date_found":   _first(raw, "date_found", default=date.today().isoformat()),
        "status":       _first(raw, "status", default="new"),
        "notes":        _first(raw, "notes", "notas"),
        "tags":         _first(raw, "tags", default=""),
    }

    row["maps_url"] = build_maps_url(address, zone, lat, lng)
    row["streetview_url"] = build_streetview_url(address, zone, lat, lng)

    # Stable id for dedup + status tracking across re-scrapes.
    key = f"{row['zone']}|{row['address']}|{row['area_m2']}|{row['bedrooms']}|{row['price_cop']}".lower()
    row["id"] = hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]
    return row


def normalize_all(raw_listings) -> list:
    """Normalize + dedup. Same id from two sources -> keep first, note the dup."""
    seen = {}
    for raw in raw_listings:
        row = normalize_one(raw)
        if row["id"] in seen:
            existing = seen[row["id"]]
            if row["source"] not in existing["notes"]:
                existing["notes"] = (existing["notes"] +
                                     f" | also on {row['source']}").strip(" |")
            continue
        seen[row["id"]] = row
    return list(seen.values())


def write_csv(rows, path="listings.csv"):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        for r in rows:
            writer.writerow({k: r.get(k, "") for k in FIELDS})
    print(f"Wrote {len(rows)} listings -> {path}")
    return path


if __name__ == "__main__":
    # Buy-oriented sample data. Running `python normalize.py` regenerates
    # listings.csv; paste that same CSV into viewer.html's SAMPLE constant.
    # Mostly `for_sale` listings across the target zones + a couple of
    # `prospect` buildings (not listed — call portería to ask if an owner sells).
    DEMO = [
        # ---------- for_sale ----------
        {"source": "fincaraiz", "url": "https://www.fincaraiz.com.co/v1",
         "title": "Apartamento remodelado cerca al Parque", "zona": "Chapinero",
         "barrio": "La Soledad", "direccion": "Cra 24 # 39-45", "precio": "$560.000.000",
         "administracion": "$320.000", "habitaciones": "2", "banos": "2", "m2": "68",
         "estrato": 4, "parqueadero": "si", "antiguedad": "12 años", "telefono": "301 234 5678",
         "image": "https://picsum.photos/seed/1/400/260", "lat": 4.6312, "lng": -74.0712},

        {"source": "metrocuadrado", "url": "https://www.metrocuadrado.com/v2",
         "title": "Apartamento amplio en Galerías", "zona": "Teusaquillo",
         "barrio": "Galerías", "direccion": "Calle 53 # 24-10", "precio": "$480.000.000",
         "administracion": "$290.000", "habitaciones": "2", "banos": "2", "m2": "75",
         "estrato": 4, "parqueadero": "no", "antiguedad": "2001", "telefono": "310 999 8877",
         "image": "https://picsum.photos/seed/2/400/260", "lat": 4.6385, "lng": -74.0782},

        {"source": "ciencuadras", "url": "https://www.ciencuadras.com/v3",
         "title": "Amplio 3 alcobas con vista", "zona": "Chicó", "barrio": "Chicó Norte",
         "direccion": "Cra 13 # 93-20", "precio": "$1.250.000.000", "administracion": "$780.000",
         "habitaciones": "3", "banos": "3", "m2": "120", "estrato": 6, "parqueadero": "si",
         "antiguedad": "8 años", "telefono": "315 555 1234",
         "image": "https://picsum.photos/seed/3/400/260", "lat": 4.6762, "lng": -74.048},

        {"source": "fincaraiz", "url": "https://www.fincaraiz.com.co/v4",
         "title": "Acogedor en Cedritos", "zona": "Usaquén", "barrio": "Cedritos",
         "direccion": "Calle 140 # 12-30", "precio": "$430.000.000", "administracion": "$250.000",
         "habitaciones": "2", "banos": "2", "m2": "72", "estrato": 4, "parqueadero": "si",
         "antiguedad": "18 años", "telefono": "300 111 2233",
         "image": "https://picsum.photos/seed/4/400/260", "lat": 4.728, "lng": -74.036},

        {"source": "metrocuadrado", "url": "https://www.metrocuadrado.com/v5",
         "title": "Clásico en Quinta Camacho", "zona": "Chapinero", "barrio": "Quinta Camacho",
         "direccion": "Cra 9 # 70-30", "precio": "$720.000.000", "administracion": "$410.000",
         "habitaciones": "3", "banos": "2", "m2": "95", "estrato": 5, "parqueadero": "si",
         "antiguedad": "30 años", "telefono": "320 123 4567",
         "image": "https://picsum.photos/seed/5/400/260", "lat": 4.6498, "lng": -74.0612},

        {"source": "fincaraiz", "url": "https://www.fincaraiz.com.co/v6",
         "title": "Penthouse Rosales", "zona": "Chicó", "barrio": "Rosales",
         "direccion": "Cra 5 # 71-40", "precio": "$1.850.000.000", "administracion": "$1.300.000",
         "habitaciones": "3", "banos": "4", "m2": "180", "estrato": 6, "parqueadero": "si",
         "antiguedad": "15 años", "telefono": "316 777 8899",
         "image": "https://picsum.photos/seed/8/400/260", "lat": 4.652, "lng": -74.056},

        {"source": "olx", "url": "https://www.olx.com.co/v7",
         "title": "Para remodelar en La Magdalena", "zona": "Teusaquillo",
         "barrio": "La Magdalena", "direccion": "Calle 39 # 19-25", "precio": "$360.000.000",
         "administracion": "$220.000", "habitaciones": "2", "banos": "1", "m2": "58",
         "estrato": 4, "parqueadero": "no", "antiguedad": "35 años", "telefono": "313 444 5566",
         "image": "https://picsum.photos/seed/10/400/260", "lat": 4.628, "lng": -74.075},

        {"source": "ciencuadras", "url": "https://www.ciencuadras.com/v8",
         "title": "Moderno en Santa Bárbara", "zona": "Usaquén", "barrio": "Santa Bárbara",
         "direccion": "Calle 116 # 15-40", "precio": "$690.000.000", "administracion": "$380.000",
         "habitaciones": "2", "banos": "2", "m2": "88", "estrato": 5, "parqueadero": "si",
         "antiguedad": "2020", "telefono": "302 333 4455",
         "image": "https://picsum.photos/seed/12/400/260", "lat": 4.692, "lng": -74.034},

        # ---------- prospect (not listed; call portería to ask if an owner sells) ----------
        {"source": "walk_in", "acquisition_type": "prospect",
         "title": "Edificio Quinta Camacho (portería)", "zona": "Chapinero",
         "barrio": "Quinta Camacho", "direccion": "Cra 9 # 71-22", "habitaciones": "2",
         "banos": "2", "m2": "80", "estrato": 5, "parqueadero": "si", "antiguedad": "28 años",
         "telefono": "+57 601 444 5566", "lat": 4.6499, "lng": -74.0615,
         "notas": "No está listado. Llamar a portería L-V para preguntar si algún propietario vende."},

        {"source": "walk_in", "acquisition_type": "prospect",
         "title": "Conjunto Parque de la 93 (portería)", "zona": "Chicó",
         "barrio": "Chicó Norte", "direccion": "Cra 14 # 93-50", "habitaciones": "3",
         "banos": "3", "m2": "110", "estrato": 6, "parqueadero": "si", "antiguedad": "20 años",
         "telefono": "+57 601 777 8899", "lat": 4.6768, "lng": -74.0485,
         "notas": "Edificio que me gusta; preguntar en administración por propietarios interesados."},
    ]
    for r in DEMO:
        r.setdefault("date_found", "2026-06-07")
    write_csv(normalize_all(DEMO), "listings.csv")
