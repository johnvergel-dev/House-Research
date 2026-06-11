"""
portals/properati.py — Properati (Colombia).

Server-rendered cards with stable data-test hooks: we read
data-test="snippet__price|snippet__location|bedrooms-value|
full-bathrooms-value|area-value" (price, zone text, beds, baths, m²).
No coordinates, so Maps/Street View fall back to a text search.
NOTE: OLX Colombia's real estate IS Properati's inventory (and olx.com.co
no longer resolves), so OLX is intentionally not a separate source.
"""

import re

from portals.base import BasePortal

HOST = "https://www.properati.com.co"

_OPERATION_PATH = {"sale": "venta", "rent": "arriendo"}

_TITLE_RE = re.compile(
    r'<a\s+href="([^"]+)"[^>]*data-test="snippet__title"[^>]*>([^<]*)</a>', re.S)


def parse_properati_cards(html: str, zone_pairs=None) -> list:
    """Server-rendered Properati cards -> loose dicts (pre-filter).
    zone_pairs: [(display, slug)] used to map breadcrumb text onto a clean
    zone display name (the L1 URL is city-wide, not zone-segmented)."""
    zone_pairs = zone_pairs or []

    def match_zone(text: str) -> str:
        t = (text or "").lower()
        for display, slug in zone_pairs:
            if slug in t or display.lower() in t:
                return display
        return ""

    out = []
    matches = list(_TITLE_RE.finditer(html or ""))
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else min(len(html), m.end() + 3000)
        seg = html[m.end():end]

        def field(test, s=seg):
            mm = re.search(r'data-test="' + test + r'"[^>]*>([^<]*)<', s)
            return mm.group(1).strip() if mm else ""

        url = m.group(1)
        loc = field("snippet__location")
        out.append({
            "source":       "properati",
            "url":          url if url.startswith("http") else HOST + url,
            "title":        m.group(2).strip(),
            "tipo":         "apartamento",
            "zona":         match_zone(loc),            # clean zone if a target matched
            "ubicacion":    loc,                        # full breadcrumb (L2 zone fallback)
            "barrio":       loc.split(",")[0].strip() if loc else "",
            "precio":       field("snippet__price"),    # "Desde $ 258.999.999" -> digits
            "habitaciones": field("bedrooms-value"),    # "2 habitaciones"
            "banos":        field("full-bathrooms-value"),
            "m2":           field("area-value"),        # "Desde  30 m²"
            "acquisition_type": "listed",
        })
    return out


class ProperatiPortal(BasePortal):
    name = "properati"

    def zone_searches(self):
        # L1: price cap goes in the path (precio:-MAX). Zone is enforced in L2
        # because Properati's location slugs aren't the same as our zone names.
        op = _OPERATION_PATH.get(self.cfg.search.operation, "venta")
        ptype = (self.cfg.search.property_types or ["apartamento"])[0].lower()
        city = self.spec.city_slug or "bogota-d-c-colombia"
        url = f"{HOST}/s/{city}/{ptype}/{op}"
        if self.cfg.filters.price_max:
            url += f"/precio:-{self.cfg.filters.price_max}"
        yield "", url

    def parse(self, html: str, zone: str) -> list:
        return parse_properati_cards(html, self.cfg.filters.zone_pairs())
