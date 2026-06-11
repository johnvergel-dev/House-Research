"""
portals/fincaraiz.py — FincaRaíz (Colombia), the richest built-in source.

Server-rendered Next.js: we read the page's __NEXT_DATA__ JSON blob
(props.pageProps.fetchResult.searchFast.data); every field we need — price,
m², age, rooms, baths, stratum, garage, lat/lng — is already there. Robust
(no fragile CSS) and polite (one request = ~21 fully-detailed listings).
"""

import json
import re
from datetime import date

from portals.base import BasePortal

HOST = "https://www.fincaraiz.com.co"

# FincaRaíz "Antigüedad" filter codes -> representative age in years (bucket
# upper bound, so we never under-count for the max_age_years filter).
#   1 = Para estrenar | 2 = 1 a 8 | 3 = 9 a 15 | 4 = 16 a 30 | 5 = más de 30
FR_ANTIQUITY_YEARS = {1: 0, 2: 8, 3: 15, 4: 30, 5: 40}

_OPERATION_PATH = {"sale": "venta", "rent": "arriendo"}
_TYPE_PATH = {"apartamento": "apartamentos", "apartment": "apartamentos",
              "casa": "casas", "house": "casas",
              "apartaestudio": "apartaestudios"}


def extract_next_data(html: str):
    """Pull and parse the <script id="__NEXT_DATA__"> JSON blob. None on failure."""
    if not html:
        return None
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(1))
    except json.JSONDecodeError:
        return None


def _loc_name(item, key):
    try:
        return ((item.get("locations") or {}).get(key) or [{}])[0].get("name", "")
    except (AttributeError, IndexError, TypeError):
        return ""


def _loc_main_name(item):
    main = (item.get("locations") or {}).get("location_main") or {}
    return main.get("name", "") if isinstance(main, dict) else ""


def _fr_age_years(item):
    """Prefer a real construction_year; else translate the antiquity bucket code."""
    yr = item.get("construction_year")
    if yr:
        m = re.search(r"(19|20)\d{2}", str(yr))
        if m:
            return max(0, date.today().year - int(m.group()))
    code = item.get("antiquity")
    if isinstance(code, int):
        return FR_ANTIQUITY_YEARS.get(code)
    return None


def map_fincaraiz_item(item: dict, searched_zone: str) -> dict:
    """One FincaRaíz search-JSON unit -> a loose dict normalize.py understands."""
    price = (item.get("price") or {}).get("amount")
    fee = (item.get("commonExpenses") or {}).get("amount") or 0
    stratum = item.get("stratum")
    stratum = stratum if isinstance(stratum, int) and 1 <= stratum <= 6 else ""
    garage = item.get("garage") or 0
    age = _fr_age_years(item)
    link = item.get("link") or ""
    return {
        "source":       "fincaraiz",
        "url":          (HOST + link) if link.startswith("/") else link,
        "title":        item.get("title") or "",
        "tipo":         (item.get("property_type") or {}).get("name") or "Apartamento",
        "zona":         searched_zone,               # zone already enforced by L1 URL
        "barrio":       _loc_name(item, "neighbourhood") or _loc_main_name(item),
        "direccion":    item.get("address") or "",
        "precio":       price if price else "",
        "monthly_fee":  fee,
        "habitaciones": item.get("bedrooms") or item.get("rooms") or "",
        "banos":        item.get("bathrooms") or "",
        "m2":           item.get("m2") or "",
        "estrato":      stratum,
        "parqueadero":  1 if garage else 0,
        "antiguedad":   "" if age is None else str(age),
        "lat":          item.get("latitude") or "",
        "lng":          item.get("longitude") or "",
        "image":        item.get("img") or "",
        "acquisition_type": "listed",
    }


class FincaraizPortal(BasePortal):
    name = "fincaraiz"

    def __init__(self, spec, cfg):
        super().__init__(spec, cfg)
        if spec.pagination == "none":                # builtin defaults
            spec.pagination = "suffix"
            spec.page_suffix = "/pagina{page}"

    def zone_searches(self):
        op = _OPERATION_PATH.get(self.cfg.search.operation, "venta")
        first_type = (self.cfg.search.property_types or ["apartamento"])[0].lower()
        ptype = _TYPE_PATH.get(first_type, "apartamentos")
        city = self.spec.city_slug or "bogota"
        pairs = self.cfg.filters.zone_pairs()
        if not pairs:                                # no zones -> city-wide search
            yield "", f"{HOST}/{op}/{ptype}/{city}"
            return
        for display, slug in pairs:
            yield display, f"{HOST}/{op}/{ptype}/{city}/{slug}"

    def parse(self, html: str, zone: str) -> list:
        data = extract_next_data(html)
        if not data:
            return []
        try:
            units = data["props"]["pageProps"]["fetchResult"]["searchFast"]["data"]
        except (KeyError, TypeError):
            return []
        return [map_fincaraiz_item(it, zone) for it in units if isinstance(it, dict)]
