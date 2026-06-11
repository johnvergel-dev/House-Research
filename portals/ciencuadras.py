"""
portals/ciencuadras.py — Ciencuadras (Colombia).

Server-rendered with schema.org JSON-LD: we read the <script
type="application/ld+json"> ItemList of Products (price, m², baths, lat/lng,
url, image). Bedrooms/stratum/age are not in the JSON-LD, so those are left
blank — the bedroom filter simply doesn't apply to this source, and the
cross-portal merge backfills them when FincaRaíz has the same listing.
"""

from portals.base import BasePortal
from portals.generic import ldjson_products

HOST = "https://www.ciencuadras.com"

_OPERATION_PATH = {"sale": "venta", "rent": "arriendo"}


def map_ciencuadras_product(p: dict, searched_zone: str) -> dict:
    offer = p.get("offers") or {}
    item = offer.get("itemOffered") or {}
    geo = item.get("geo") or {}
    fs = item.get("floorSize") or {}
    name = p.get("name") or ""                      # "Apartamento en venta - Bogotá/LA SOLEDAD"
    barrio = name.split("/")[-1].strip() if "/" in name else ""
    return {
        "source":       "ciencuadras",
        "url":          p.get("url") or offer.get("url") or "",
        "title":        name,
        "tipo":         "apartamento",
        "zona":         searched_zone,              # zone already enforced by the L1 URL
        "barrio":       barrio,
        "precio":       offer.get("price") or "",
        "banos":        item.get("numberOfBathroomsTotal") or "",
        "m2":           fs.get("value") or "",
        "lat":          geo.get("latitude") or "",
        "lng":          geo.get("longitude") or "",
        "image":        p.get("image") or item.get("image") or "",
        "acquisition_type": "listed",
        # bedrooms / stratum / age are not in Ciencuadras' JSON-LD -> left blank
    }


class CiencuadrasPortal(BasePortal):
    name = "ciencuadras"

    def zone_searches(self):
        op = _OPERATION_PATH.get(self.cfg.search.operation, "venta")
        ptype = (self.cfg.search.property_types or ["apartamento"])[0].lower()
        city = self.spec.city_slug or "bogota"
        pairs = self.cfg.filters.zone_pairs()
        if not pairs:                                # no zones -> city-wide search
            yield "", f"{HOST}/{op}/{city}/{ptype}"
            return
        for display, slug in pairs:
            yield display, f"{HOST}/{op}/{city}/{slug}/{ptype}"

    def parse(self, html: str, zone: str) -> list:
        return [map_ciencuadras_product(p, zone) for p in ldjson_products(html)]
