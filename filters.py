"""
filters.py — your discard rules, in one place.

Three layers (see where each field lives):
  L1  search-URL params   -> build_search_params()   (fetch fewer pages)
  L2  results-card reject  -> passes_quick_filter()   (skip detail fetch)
  L3  detail-page reject   -> passes_detail_filter()  (drop before saving)

Edit FILTERS to taste. The predicates take a loose dict of raw strings
(whatever your spider scraped) and return True = keep, False = discard.
"""

from normalize import parse_money, parse_int, parse_bool, parse_age_years  # reuse the same parsers

FILTERS = {
    "allowed_zones":   ["chapinero", "teusaquillo", "chico", "chicó", "usaquen", "usaquén",
                        # north
                        "suba", "toberin", "toberín", "cedritos", "cantalejo",
                        # west / Av. El Dorado corridor
                        "modelia", "hayuelos", "fontibon", "fontibón"],
    "exclude_types":   ["casa", "house", "casa campestre", "lote", "local", "oficina"],
    "price_min":       0,
    "price_max":       800_000_000,      # COP total sale price (your purchase budget)
    "min_bedrooms":    2,
    "min_bathrooms":   1,
    "require_parking": False,            # L3 (usually detail page)
    "max_age_years":   30,               # antigüedad; None to ignore. L3
}


def _norm(s: str) -> str:
    return (s or "").strip().lower()


# ---------- L1: search URL parameters ----------

def build_search_params() -> dict:
    """
    Generic param dict. Map these onto each portal's real query keys inside
    the spider's url builder (every site names them differently).
    """
    return {
        "operacion": "venta",            # buying, not renting
        "tipo": "apartamento",
        "precio_min": FILTERS["price_min"],
        "precio_max": FILTERS["price_max"],
        "habitaciones_min": FILTERS["min_bedrooms"],
        "banos_min": FILTERS["min_bathrooms"],
        "zonas": FILTERS["allowed_zones"],
    }


# ---------- L2: cheap reject from the results card ----------

def passes_quick_filter(card: dict) -> bool:
    f = FILTERS
    ptype = _norm(card.get("tipo") or card.get("type") or card.get("title"))
    if any(x in ptype for x in f["exclude_types"]):
        return False

    zone = _norm(card.get("zona") or card.get("zone") or card.get("ubicacion"))
    if f["allowed_zones"] and zone and not any(z in zone for z in f["allowed_zones"]):
        return False

    price = parse_money(card.get("precio") or card.get("price"))
    if price and not (f["price_min"] <= price <= f["price_max"]):
        return False

    beds = parse_int(card.get("habitaciones") or card.get("bedrooms"), default=None)
    if beds is not None and beds < f["min_bedrooms"]:
        return False

    baths = parse_int(card.get("banos") or card.get("bathrooms"), default=None)
    if baths is not None and baths < f["min_bathrooms"]:
        return False

    return True


# ---------- L3: final reject after the detail fetch ----------

def passes_detail_filter(detail: dict) -> bool:
    f = FILTERS
    if f["require_parking"] and not parse_bool(detail.get("parqueadero") or detail.get("parking")):
        return False
    if f["max_age_years"] is not None:
        age = parse_age_years(detail.get("antiguedad") or detail.get("age"))
        if age is not None and age > f["max_age_years"]:
            return False
    return True
