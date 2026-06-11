"""
portals/metrocuadrado.py — Metrocuadrado (Colombia). EXPERIMENTAL.

Renders its results client-side from an API, so a plain GET returns an empty
shell — it needs a real browser (fetcher = "browser" -> StealthyFetcher,
which requires `scrapling install` once). The CSS selectors below are
BEST-EFFORT and UNVERIFIED (marked VERIFY). Ships disabled.

To finish this source:
  1. Open https://www.metrocuadrado.com/apartamentos/venta/bogota/ in a browser.
  2. DevTools -> Elements: confirm the results-card selector and, inside a
     card, the title / price / rooms / baths / area / link selectors.
  3. Fix the VERIFY selectors, save a rendered page, and validate offline:
       apthunt test-adapter saved.html --portal metrocuadrado
  4. Set enabled = true in config.toml.
"""

from portals.base import BasePortal

HOST = "https://www.metrocuadrado.com"

_OPERATION_PATH = {"sale": "venta", "rent": "arriendo"}


class MetrocuadradoPortal(BasePortal):
    name = "metrocuadrado"

    def __init__(self, spec, cfg):
        super().__init__(spec, cfg)
        spec.fetcher = "browser"                     # client-side rendering

    def zone_searches(self):
        op = _OPERATION_PATH.get(self.cfg.search.operation, "venta")
        city = self.spec.city_slug or "bogota"
        # VERIFY: zone belongs in the path or a query param; city-wide for now
        for display, _slug in (self.cfg.filters.zone_pairs() or [("", "")]):
            yield display, f"{HOST}/apartamentos/{op}/{city}/"

    def parse(self, html: str, zone: str) -> list:
        try:
            from scrapling.parser import Selector
        except Exception as e:
            print(f"  metrocuadrado needs Scrapling's parser ({e})")
            return []

        def get(node, sel):
            try:
                r = node.css(sel)
                v = r.get() if hasattr(r, "get") else (r[0] if r else None)
                return str(v).strip() if v is not None else ""
            except Exception:
                return ""

        out = []
        for c in Selector(html).css("div.card-result"):                 # VERIFY
            href = get(c, "a::attr(href)")
            out.append({
                "source":       "metrocuadrado",
                "url":          href if href.startswith("http") else HOST + href,  # VERIFY
                "title":        get(c, ".card-title::text"),            # VERIFY
                "precio":       get(c, ".price::text"),                 # VERIFY
                "habitaciones": get(c, ".rooms::text"),                 # VERIFY
                "banos":        get(c, ".baths::text"),                 # VERIFY
                "m2":           get(c, ".area::text"),                  # VERIFY
                "zona":         zone,
                "acquisition_type": "listed",
            })
        return out
