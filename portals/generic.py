"""
portals/generic.py — the no-code adapter engines.

Add a new site to your hunt by describing it in config.toml instead of
writing Python (docs/ADDING_A_SITE.md is the walkthrough):

  engine = "next_data"  the site ships <script id="__NEXT_DATA__"> JSON
                        (Next.js sites — very common). You give items_path
                        (dotted path to the listings array) and a field map.
  engine = "jsonld"     the site ships schema.org <script type=
                        "application/ld+json"> Products/RealEstateListings.
                        The standard mapping is built in; field overrides
                        are applied on top if you give any.
  engine = "css"        last resort: CSS selectors over server-rendered
                        cards. items = card selector; each field is a
                        selector with ::text / ::attr(name).

Field map syntax (next_data / jsonld): "a.b.0.c" walks dicts and lists,
"a|b" tries alternatives until one is non-empty, "=x" is the constant x.
"""

import json
import re

from portals.base import BasePortal

# ---------- dotted-path field resolution ----------


def get_path(obj, path: str):
    """Walk 'a.b.0.c' through nested dicts/lists. None when the path breaks."""
    cur = obj
    for part in path.split("."):
        if isinstance(cur, dict):
            cur = cur.get(part)
        elif isinstance(cur, list):
            try:
                cur = cur[int(part)]
            except (ValueError, IndexError):
                return None
        else:
            return None
        if cur is None:
            return None
    return cur


def resolve_field(item, expr: str):
    """'a.b|c.d' = first non-empty wins; '=x' = the constant x."""
    expr = (expr or "").strip()
    if expr.startswith("="):
        return expr[1:]
    for alt in expr.split("|"):
        v = get_path(item, alt.strip())
        if v not in (None, "", []):
            return v
    return ""


# ---------- shared: schema.org JSON-LD product extraction ----------

_LDJSON_RE = re.compile(
    r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', re.S)
_PRODUCT_TYPES = {"Product", "Apartment", "Residence", "SingleFamilyResidence",
                  "RealEstateListing", "House", "Offer"}


def _types(obj):
    t = obj.get("@type")
    return t if isinstance(t, list) else [t]


def ldjson_products(html: str) -> list:
    """Every schema.org Product/Apartment object found in <script ld+json>
    blocks (walks ItemList -> itemListElement -> item). Robust across redesigns."""
    out = []
    for block in _LDJSON_RE.findall(html or ""):
        try:
            data = json.loads(block)
        except json.JSONDecodeError:
            continue
        for obj in (data if isinstance(data, list) else [data]):
            if not isinstance(obj, dict):
                continue
            if "ItemList" in _types(obj):
                for el in obj.get("itemListElement", []):
                    it = el.get("item", el) if isinstance(el, dict) else el
                    if isinstance(it, dict) and _PRODUCT_TYPES.intersection(_types(it)):
                        out.append(it)
            elif _PRODUCT_TYPES.intersection(_types(obj)):
                out.append(obj)
    return out


def map_ld_product(p: dict, zone: str, source: str) -> dict:
    """Standard schema.org mapping: works for any portal that ships JSON-LD."""
    offer = p.get("offers") or {}
    if isinstance(offer, list):
        offer = offer[0] if offer else {}
    item = offer.get("itemOffered") or {}
    geo = item.get("geo") or p.get("geo") or {}
    fs = item.get("floorSize") or p.get("floorSize") or {}
    return {
        "source":     source,
        "url":        p.get("url") or offer.get("url") or "",
        "title":      p.get("name") or item.get("name") or "",
        "zona":       zone,
        "precio":     offer.get("price") or p.get("price") or "",
        "habitaciones": item.get("numberOfBedrooms") or p.get("numberOfBedrooms") or "",
        "banos":      item.get("numberOfBathroomsTotal") or p.get("numberOfBathroomsTotal") or "",
        "m2":         fs.get("value") or "",
        "lat":        geo.get("latitude") or "",
        "lng":        geo.get("longitude") or "",
        "image":      p.get("image") or item.get("image") or "",
        "acquisition_type": "listed",
    }


# ---------- the generic portal ----------


class GenericPortal(BasePortal):
    """Drives the three no-code engines from a [portals.X] config section."""

    def _finish(self, raw: dict) -> dict:
        """Fix relative links and guarantee source/zone keys exist."""
        url = str(raw.get("source_url") or raw.get("url") or "")
        if url and not url.startswith("http") and self.spec.url_prefix:
            url = self.spec.url_prefix.rstrip("/") + "/" + url.lstrip("/")
        raw["source_url"] = url
        raw.pop("url", None)
        raw.setdefault("source", self.spec.name)
        raw.setdefault("acquisition_type", "listed")
        return raw

    def parse(self, html: str, zone: str) -> list:
        engine = self.spec.engine
        if engine == "next_data":
            return self._parse_next_data(html, zone)
        if engine == "jsonld":
            return self._parse_jsonld(html, zone)
        if engine == "css":
            return self._parse_css(html, zone)
        raise ValueError(f"[portals.{self.spec.name}] unknown engine {engine!r}")

    # ----- engine: next_data -----

    def _parse_next_data(self, html: str, zone: str) -> list:
        from portals.fincaraiz import extract_next_data   # same blob format
        data = extract_next_data(html)
        if not data:
            return []
        items = get_path(data, self.spec.items_path)
        if not isinstance(items, list):
            return []
        out = []
        for item in items:
            if not isinstance(item, dict):
                continue
            raw = {"zona": zone}
            for canon, expr in self.spec.fields.items():
                v = resolve_field(item, expr)
                if v not in (None, ""):
                    raw[canon if canon != "url" else "source_url"] = v
            out.append(self._finish(raw))
        return out

    # ----- engine: jsonld -----

    def _parse_jsonld(self, html: str, zone: str) -> list:
        out = []
        for p in ldjson_products(html):
            raw = map_ld_product(p, zone, self.spec.name)
            for canon, expr in self.spec.fields.items():     # optional overrides
                v = resolve_field(p, expr)
                if v not in (None, ""):
                    raw[canon if canon != "url" else "source_url"] = v
            out.append(self._finish(raw))
        return out

    # ----- engine: css -----

    def _parse_css(self, html: str, zone: str) -> list:
        try:
            from scrapling.parser import Selector
        except Exception as e:
            print(f"  the css engine needs Scrapling's parser ({e}); "
                  f"run: pip install \"scrapling[fetchers]\"")
            return []
        if not self.spec.items:
            print(f"  [portals.{self.spec.name}] css engine needs items = \"<card selector>\"")
            return []
        out = []
        for card in Selector(html).css(self.spec.items):
            raw = {"zona": zone}
            for canon, expr in self.spec.fields.items():
                expr = (expr or "").strip()
                if expr.startswith("="):
                    v = expr[1:]
                else:
                    try:
                        got = card.css(expr)
                        v = got.get() if hasattr(got, "get") else (got[0] if got else None)
                    except Exception:
                        v = None
                if v not in (None, ""):
                    raw[canon if canon != "url" else "source_url"] = str(v).strip()
            out.append(self._finish(raw))
        return out
