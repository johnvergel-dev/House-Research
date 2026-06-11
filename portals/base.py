"""
portals/base.py — the adapter interface every portal implements.

A portal only has to answer two questions:
  1. zone_searches() — which search URLs do I hit? (one per zone, usually)
  2. parse(html, zone) — given a page, which loose listing dicts are on it?

parse() must stay PURE (regex/json/css only, no network), so every adapter is
testable offline against a saved HTML file via `apthunt test-adapter`.
BasePortal.run() is the shared driver: robots check -> polite delay -> fetch
(http or browser) -> parse -> L2/L3 filters -> stop pagination on empty page.
"""

from core import fetch
from core.config import Config, PortalSpec, zone_slug
from core.filters import passes_quick_filter, passes_detail_filter


class BasePortal:
    name = ""

    def __init__(self, spec: PortalSpec, cfg: Config):
        self.spec = spec
        self.cfg = cfg
        self.name = spec.name or self.name

    # ---------- URLs ----------

    def _fill(self, template: str, slug: str) -> str:
        f = self.cfg.filters
        return (template
                .replace("{zone}", slug)
                .replace("{price_min}", str(f.price_min))
                .replace("{price_max}", str(f.price_max or ""))
                .replace("{min_bedrooms}", str(f.min_bedrooms)))

    def zone_searches(self):
        """Yield (zone_display, base_url) pairs. Default: expand the config
        search_url template — once per zone if it contains {zone}, else once."""
        if "{zone}" in self.spec.search_url:
            for display, slug in self.cfg.filters.zone_pairs():
                yield display, self._fill(self.spec.search_url, slug)
        else:
            yield "", self._fill(self.spec.search_url, "")

    def page_url(self, base: str, page: int) -> str:
        if page <= 1:
            return base
        if self.spec.pagination == "suffix":
            return base + self.spec.page_suffix.replace("{page}", str(page))
        if self.spec.pagination == "param":
            sep = "&" if "?" in base else "?"
            return f"{base}{sep}{self.spec.page_param}={page}"
        return base

    # ---------- parsing (override me) ----------

    def parse(self, html: str, zone: str) -> list:
        """Page HTML -> list of loose listing dicts (pre-filter). PURE."""
        raise NotImplementedError

    # ---------- shared driver ----------

    def run(self, max_pages: int = None, zone: str = None, dump_dir=None) -> list:
        f = self.cfg.filters
        cap = max_pages or self.spec.max_pages or 1
        if self.spec.pagination == "none":
            cap = 1
        kept = []
        for display, base in self.zone_searches():
            if zone and zone.strip().lower() not in (display.lower(), zone_slug(display)):
                continue
            for page in range(1, cap + 1):
                url = self.page_url(base, page)
                if not fetch.robots_allows(url):
                    print(f"  robots.txt disallows {url} — skipping zone")
                    break
                fetch.polite_sleep(self.spec.delay)
                html = (fetch.fetch_browser(url) if self.spec.fetcher == "browser"
                        else fetch.fetch_html(url))
                if not html:
                    break
                if dump_dir:
                    fetch.dump(html, dump_dir,
                               f"{self.name}-{fetch.slugify(display)}-p{page}.html")
                items = self.parse(html, display)
                if not items:
                    break                            # ran past the last page
                survivors = [it for it in items
                             if passes_quick_filter(it, f) and passes_detail_filter(it, f)]
                print(f"  {self.name} {display or 'all'} p{page}: "
                      f"{len(items)} listings -> {len(survivors)} kept")
                kept.extend(survivors)
        return kept
