"""
core/filters.py — your discard rules, driven by [filters] in config.toml.

Three layers (see where each rule is applied):
  L1  search-URL            -> each portal bakes operation/type/city/zone/price
                               into its URL template (fetch fewer pages)
  L2  results-card reject   -> passes_quick_filter()  (skip detail work)
  L3  detail reject         -> passes_detail_filter() (drop before saving)

The predicates take a loose dict of raw strings (whatever a portal parser
scraped, Spanish or English keys) and return True = keep, False = discard.
"""

from core.config import FiltersCfg
from core.normalize import parse_money, parse_int, parse_bool, parse_age_years


def _norm(s) -> str:
    return (str(s) if s is not None else "").strip().lower()


# ---------- L2: cheap reject from the results card ----------

def passes_quick_filter(card: dict, f: FiltersCfg) -> bool:
    ptype = _norm(card.get("tipo") or card.get("type") or card.get("title"))
    if any(x in ptype for x in f.exclude_types):
        return False

    zone = _norm(card.get("zona") or card.get("zone") or card.get("ubicacion"))
    if f.zones and zone and not any(term in zone for term in f.zone_terms()):
        return False

    price = parse_money(card.get("precio") or card.get("price"))
    if price:
        if price < f.price_min:
            return False
        if f.price_max and price > f.price_max:
            return False

    beds = parse_int(card.get("habitaciones") or card.get("bedrooms"), default=None)
    if beds is not None and beds < f.min_bedrooms:
        return False

    baths = parse_int(card.get("banos") or card.get("bathrooms"), default=None)
    if baths is not None and baths < f.min_bathrooms:
        return False

    return True


# ---------- L3: final reject after the detail data is in ----------

def passes_detail_filter(detail: dict, f: FiltersCfg) -> bool:
    if f.require_parking and not parse_bool(detail.get("parqueadero") or detail.get("parking")):
        return False
    if f.max_age_years is not None:
        age = parse_age_years(detail.get("antiguedad") or detail.get("age"))
        if age is not None and age > f.max_age_years:
            return False
    return True
