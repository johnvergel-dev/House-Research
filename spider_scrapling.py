"""
spider_scrapling.py — fetch apartments FOR SALE, pre-filter, feed the buy pipeline.

Flow:
  build_start_urls() (L1: operation=venta, type=apartamento, city=bogota, ZONE in path)
    -> fetch each page with Scrapling
    -> turn the page into loose listing dicts
    -> passes_quick_filter [L2] + passes_detail_filter [L3]
    -> normalize_all -> listings.csv -> viewer.html

Wired sources (each parses the SEARCH page only — no per-detail fetch):

  * FincaRaíz — server-rendered Next.js. We read the __NEXT_DATA__ JSON blob
    (props.pageProps.fetchResult.searchFast.data); every field we need — price, m²,
    antigüedad, rooms, baths, estrato, garage, lat/lng — is already there. Robust
    (no fragile CSS) and polite (one request = ~21 fully-detailed listings).

  * Ciencuadras — server-rendered with schema.org JSON-LD. We read the <script
    type="application/ld+json"> ItemList of Products (price, m², baths, lat/lng, url,
    image). Bedrooms/estrato/antigüedad are not in the JSON-LD, so those are left
    blank (the bedroom filter simply doesn't apply to this source).

  * Properati — server-rendered cards with stable data-test hooks. We read
    data-test="snippet__price|snippet__location|bedrooms-value|full-bathrooms-value|
    area-value" (price, zone text, beds, baths, m²). No coordinates, so Maps/Street
    View fall back to a text search. NOTE: OLX Colombia's real estate IS Properati's
    inventory (and olx.com.co no longer resolves), so OLX is intentionally not a
    separate source.

  * Manual entry — manual_listings() lets you hand-add finds we don't scrape
    (Facebook Marketplace / Instagram / walk-ins). The ToS-safe way to include FB.

  * Metrocuadrado — renders results client-side from an API, so it needs a real
    browser (Scrapling's StealthyFetcher). Its selectors are BEST-EFFORT and
    UNVERIFIED (see fetch_metrocuadrado). OFF by default; confirm the selectors live,
    then pass include_metrocuadrado=True to run().

The FincaRaíz / Ciencuadras / Properati parsing is pure functions (no Scrapling), so
the __main__ smoke test can validate the mapping against a saved page offline.

Install:
    pip install "scrapling[fetchers]"
    scrapling install            # downloads the browsers (needed for StealthyFetcher)

Run:
    python spider_scrapling.py   # writes listings.csv

Politeness / legal: we honor robots.txt, keep volume low, and space requests out.
Respect each site's Terms of Service. Treat scraping as an accelerator; the reliable
backbone is the portals' own saved-search email alerts.

NOTE: Scrapling is imported lazily inside the fetch_* functions so the rest of this
module (URL building, JSON parsing, field mapping, filtering) imports and tests
without Scrapling installed.
"""

import re
import gzip
import json
import time
import urllib.request
import urllib.robotparser as robotparser
from datetime import date
from urllib.parse import urlparse

from filters import (build_search_params, passes_quick_filter,
                     passes_detail_filter, FILTERS)
from normalize import normalize_all, write_csv


# ---------- politeness knobs ----------

# A real browser UA, used both to fetch robots.txt and to match its rules. These
# portals sit behind Cloudflare, which 403s the default Python-urllib UA — and
# urllib's RobotFileParser treats a 403 on robots.txt as "disallow everything",
# which would wrongly block the whole crawl. So we fetch robots.txt ourselves with
# this UA and only enforce rules we could actually read.
BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
POLITE_DELAY = 6                 # seconds between requests
MAX_PAGES_PER_ZONE = 3           # keep volume low; raise once you trust it
ROBOTS_OBEY = True

_robots_cache = {}


def _load_robots(base: str):
    """Fetch + parse base/robots.txt with a browser UA. Returns None if it can't be
    read (Cloudflare block / network error) so the caller fails OPEN for that host —
    we only enforce rules we were actually able to read."""
    url = base + "/robots.txt"
    req = urllib.request.Request(url, headers={
        "User-Agent": BROWSER_UA, "Accept": "text/plain,*/*", "Accept-Encoding": "gzip",
    })
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = resp.read()
        if data[:2] == b"\x1f\x8b":                 # gzip magic number
            data = gzip.decompress(data)
        rp = robotparser.RobotFileParser()
        rp.parse(data.decode("utf-8", "replace").splitlines())
        return rp
    except Exception as e:
        print(f"  note: could not read {url} ({e}); not enforcing robots for this host")
        return None


def robots_allows(url: str) -> bool:
    """True if robots.txt permits fetching url (or if robots.txt couldn't be read)."""
    base = "{0.scheme}://{0.netloc}".format(urlparse(url))
    if base not in _robots_cache:
        _robots_cache[base] = _load_robots(base)
    rp = _robots_cache[base]
    return True if rp is None else rp.can_fetch(BROWSER_UA, url)


def _fetch_html(url: str):
    """GET a URL with Scrapling's browser-grade Fetcher; return HTML text or None.
    Defensive about Scrapling's call signature / response attributes (versions vary)."""
    try:
        from scrapling.fetchers import Fetcher
    except Exception as e:
        print(f"  scrapling not importable ({e}); run:  pip install \"scrapling[fetchers]\"")
        return None
    page = None
    for kwargs in ({"stealthy_headers": True}, {}):
        try:
            page = Fetcher.get(url, **kwargs)
            break
        except TypeError:
            continue                                # older/newer signature -> retry plain
        except Exception as e:
            print(f"  fetch failed {url}: {e}")
            return None
    if page is None:
        return None
    status = getattr(page, "status", None)
    if status not in (None, 200):
        print(f"  HTTP {status} on {url}")
        return None
    return getattr(page, "html_content", None) or str(page) or None


# ======================================================================
# FincaRaíz — parse the __NEXT_DATA__ JSON (no per-detail fetch needed)
# ======================================================================

FR_HOST = "https://www.fincaraiz.com.co"

# FincaRaíz "Antigüedad" filter codes -> representative age in years (bucket upper
# bound, so we never under-count for the max_age_years filter).
#   1 = Para estrenar | 2 = 1 a 8 | 3 = 9 a 15 | 4 = 16 a 30 | 5 = más de 30
FR_ANTIQUITY_YEARS = {1: 0, 2: 8, 3: 15, 4: 30, 5: 40}

# Map our allowed_zones (with/without accents, duplicated) onto clean URL slugs and
# back onto the proper display name we store in the CSV `zone` column.
ZONE_TITLE = {"chapinero": "Chapinero", "teusaquillo": "Teusaquillo",
              "chico": "Chicó", "usaquen": "Usaquén",
              "suba": "Suba", "toberin": "Toberín", "cedritos": "Cedritos",
              "cantalejo": "Cantalejo", "modelia": "Modelia",
              "hayuelos": "Hayuelos", "fontibon": "Fontibón"}


def _zone_slug(zone: str) -> str:
    z = (zone or "").strip().lower()
    for a, b in (("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u")):
        z = z.replace(a, b)
    return z.replace(" ", "-")


def zone_slugs() -> list:
    """Unique (display_name, slug) pairs from FILTERS['allowed_zones']."""
    seen, out = set(), []
    for z in FILTERS["allowed_zones"]:
        slug = _zone_slug(z)
        if slug in seen:
            continue
        seen.add(slug)
        out.append((ZONE_TITLE.get(slug, slug.title()), slug))
    return out


def build_start_urls() -> list:
    """
    L1: push operation (venta), property type (apartamentos), city (bogota) and the
    ZONE straight into FincaRaíz's path. Price / rooms are enforced in L2/L3 because
    every listing's full detail already rides along in the search JSON.
    Returns (display_zone, base_url) pairs.
    """
    return [(zona, f"{FR_HOST}/venta/apartamentos/bogota/{slug}")
            for zona, slug in zone_slugs()]


def zone_page_url(base: str, n: int) -> str:
    return base if n <= 1 else f"{base}/pagina{n}"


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
    admin = (item.get("commonExpenses") or {}).get("amount") or 0
    stratum = item.get("stratum")
    estrato = stratum if isinstance(stratum, int) and 1 <= stratum <= 6 else ""
    garage = item.get("garage") or 0
    age = _fr_age_years(item)
    link = item.get("link") or ""
    return {
        "source":       "fincaraiz",
        "url":          (FR_HOST + link) if link.startswith("/") else link,
        "title":        item.get("title") or "",
        "tipo":         (item.get("property_type") or {}).get("name") or "Apartamento",
        "zona":         searched_zone,               # zone already enforced by L1 URL
        "barrio":       _loc_name(item, "neighbourhood") or _loc_main_name(item),
        "direccion":    item.get("address") or "",
        "precio":       price if price else "",
        "administracion": admin,
        "habitaciones": item.get("bedrooms") or item.get("rooms") or "",
        "banos":        item.get("bathrooms") or "",
        "m2":           item.get("m2") or "",
        "estrato":      estrato,
        "parqueadero":  1 if garage else 0,
        "antiguedad":   "" if age is None else str(age),
        "lat":          item.get("latitude") or "",
        "lng":          item.get("longitude") or "",
        "image":        item.get("img") or "",
        "acquisition_type": "for_sale",
    }


def fincaraiz_items(html: str, searched_zone: str) -> list:
    """Raw page HTML -> list of loose listing dicts (pre-filter)."""
    data = extract_next_data(html)
    if not data:
        return []
    try:
        units = data["props"]["pageProps"]["fetchResult"]["searchFast"]["data"]
    except (KeyError, TypeError):
        return []
    return [map_fincaraiz_item(it, searched_zone)
            for it in units if isinstance(it, dict)]


def fetch_fincaraiz(max_pages=MAX_PAGES_PER_ZONE, delay=POLITE_DELAY) -> list:
    kept = []
    for zona, base in build_start_urls():
        for n in range(1, max_pages + 1):
            url = zone_page_url(base, n)
            if ROBOTS_OBEY and not robots_allows(url):
                print(f"  robots.txt disallows {url} — skipping zone")
                break
            time.sleep(delay)
            html = _fetch_html(url)
            if not html:
                break
            items = fincaraiz_items(html, zona)
            if not items:
                break                               # ran past the last page
            survivors = [it for it in items
                         if passes_quick_filter(it) and passes_detail_filter(it)]
            print(f"  fincaraiz {zona} p{n}: {len(items)} listings -> {len(survivors)} kept")
            kept.extend(survivors)
    return kept


# ======================================================================
# Shared: schema.org JSON-LD product extraction
# ======================================================================

_LDJSON_RE = re.compile(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', re.S)
_PRODUCT_TYPES = {"Product", "Apartment", "Residence", "SingleFamilyResidence",
                  "RealEstateListing"}


def _types(obj):
    t = obj.get("@type")
    return t if isinstance(t, list) else [t]


def ldjson_products(html: str) -> list:
    """Every schema.org Product/Apartment object found in <script ld+json> blocks
    (walks ItemList → itemListElement → item). Robust across redesigns."""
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


# ======================================================================
# Ciencuadras — parse the schema.org JSON-LD ItemList
# ======================================================================

CC_HOST = "https://www.ciencuadras.com"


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
        "acquisition_type": "for_sale",
        # bedrooms / estrato / antigüedad are not in Ciencuadras' JSON-LD -> left blank
    }


def ciencuadras_items(html: str, searched_zone: str) -> list:
    return [map_ciencuadras_product(p, searched_zone) for p in ldjson_products(html)]


def fetch_ciencuadras(delay=POLITE_DELAY) -> list:
    kept = []
    for zona, slug in zone_slugs():
        url = f"{CC_HOST}/venta/bogota/{slug}/apartamento"
        if ROBOTS_OBEY and not robots_allows(url):
            print(f"  robots.txt disallows {url} — skipping")
            continue
        time.sleep(delay)
        html = _fetch_html(url)
        if not html:
            continue
        items = ciencuadras_items(html, zona)
        survivors = [it for it in items
                     if passes_quick_filter(it) and passes_detail_filter(it)]
        print(f"  ciencuadras {zona}: {len(items)} listings -> {len(survivors)} kept")
        kept.extend(survivors)
    return kept


# ======================================================================
# Properati — parse the server-rendered cards via stable data-test hooks
#   (OLX Colombia's real estate is this same inventory.)
# ======================================================================

PROP_HOST = "https://www.properati.com.co"
_PROP_TITLE_RE = re.compile(
    r'<a\s+href="([^"]+)"[^>]*data-test="snippet__title"[^>]*>([^<]*)</a>', re.S)


def _match_allowed_zone(text: str) -> str:
    """Return the clean display name of whichever target zone appears in a breadcrumb."""
    t = (text or "").lower()
    for zona, slug in zone_slugs():
        if slug in t or zona.lower() in t:
            return zona
    return ""


def parse_properati_cards(html: str) -> list:
    """Server-rendered Properati cards -> loose dicts (pre-filter)."""
    out = []
    matches = list(_PROP_TITLE_RE.finditer(html or ""))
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
            "url":          url if url.startswith("http") else PROP_HOST + url,
            "title":        m.group(2).strip(),
            "tipo":         "apartamento",
            "zona":         _match_allowed_zone(loc),   # clean zone if a target matched
            "ubicacion":    loc,                        # full breadcrumb (L2 zone fallback)
            "barrio":       loc.split(",")[0].strip() if loc else "",
            "precio":       field("snippet__price"),    # "Desde $ 258.999.999" -> digits
            "habitaciones": field("bedrooms-value"),    # "2 habitaciones"
            "banos":        field("full-bathrooms-value"),
            "m2":           field("area-value"),        # "Desde  30 m²"
            "acquisition_type": "for_sale",
        })
    return out


def fetch_properati(delay=POLITE_DELAY) -> list:
    # L1: price cap goes in the path (precio:-MAX). Zone is enforced in L2 because
    # Properati's location slugs aren't the same as our zone names.
    url = f"{PROP_HOST}/s/bogota-d-c-colombia/apartamento/venta/precio:-{FILTERS['price_max']}"
    if ROBOTS_OBEY and not robots_allows(url):
        print(f"  robots.txt disallows {url} — skipping properati")
        return []
    time.sleep(delay)
    html = _fetch_html(url)
    if not html:
        return []
    items = parse_properati_cards(html)
    survivors = [it for it in items
                 if passes_quick_filter(it) and passes_detail_filter(it)]
    print(f"  properati: {len(items)} listings -> {len(survivors)} kept "
          f"(zone-filtered to {[z for z, _ in zone_slugs()]})")
    return survivors


# ======================================================================
# Manual entry — hand-added finds we don't scrape (Facebook / Instagram / walk-ins)
# ======================================================================

def manual_listings() -> list:
    """
    Hand-entered finds. This is the ToS-safe way to include sources we don't (and
    shouldn't) scrape — e.g. Facebook Marketplace or Instagram: when you spot a good
    one while browsing normally, drop a few fields here and it flows through the same
    normalize pipeline. Use the loose Spanish/English keys normalize understands
    (precio, m2, habitaciones, banos, estrato, parqueadero, antiguedad, telefono,
    direccion, barrio, lat, lng, image, notas, url, source).

    Default acquisition_type is for_sale; set it to "prospect" for an unlisted
    building you'll call the portería about.
    """
    return [
        # {"source": "facebook", "url": "https://www.facebook.com/marketplace/item/XXXX",
        #  "title": "Apto 2H Chapinero", "zona": "Chapinero", "barrio": "La Soledad",
        #  "precio": "520000000", "m2": 70, "habitaciones": 2, "banos": 2,
        #  "antiguedad": "10 años", "telefono": "3001234567", "notas": "Visto en Marketplace"},
        #
        # {"source": "instagram", "url": "https://www.instagram.com/p/XXXX",
        #  "title": "Penthouse Chicó", "zona": "Chicó", "precio": "1200000000",
        #  "m2": 130, "habitaciones": 3, "banos": 3, "notas": "Cuenta inmobiliaria @x"},
        #
        # {"source": "walk_in", "acquisition_type": "prospect",
        #  "title": "Edificio sobre la Cra 7", "zona": "Chapinero",
        #  "direccion": "Cra 7 # 60-xx", "telefono": "+57 601 000 0000",
        #  "notas": "Preguntar en portería si algún propietario vende"},
    ]


# ======================================================================
# Metrocuadrado — BEST-EFFORT, UNVERIFIED (JS-rendered; needs a browser)
# ======================================================================

MC_HOST = "https://www.metrocuadrado.com"


def fetch_metrocuadrado(max_pages=1, delay=POLITE_DELAY) -> list:
    """
    BEST-EFFORT / UNVERIFIED. Metrocuadrado loads its results client-side from an
    API, so a plain GET returns an empty shell — it needs StealthyFetcher (a real
    browser). The CSS selectors below are GUESSES marked `# VERIFY`.

    To finish this source:
      1. Open https://www.metrocuadrado.com/apartamentos/venta/bogota/ in a browser.
      2. DevTools -> Elements: confirm the results-card selector and, inside a card,
         the title / price / rooms / baths / area / detail-link selectors.
      3. Replace each `# VERIFY` selector below, then call run(include_metrocuadrado=True).
    """
    from scrapling.fetchers import StealthyFetcher
    kept = []
    for zona, _slug in zone_slugs():
        url = f"{MC_HOST}/apartamentos/venta/bogota/"        # VERIFY: zone in path/query
        if ROBOTS_OBEY and not robots_allows(url):
            print(f"  robots.txt disallows {url} — skipping")
            continue
        time.sleep(delay)
        try:
            page = StealthyFetcher.fetch(url, headless=True, network_idle=True)
        except Exception as e:
            print(f"  metrocuadrado fetch failed: {e}")
            continue
        cards = page.css("div.card-result")                  # VERIFY
        for c in cards:
            raw = {
                "source":       "metrocuadrado",
                "url":          MC_HOST + (c.css_first("a::attr(href)").get() or ""),  # VERIFY
                "title":        c.css_first(".card-title::text").get(""),              # VERIFY
                "precio":       c.css_first(".price::text").get(""),                   # VERIFY
                "habitaciones": c.css_first(".rooms::text").get(""),                   # VERIFY
                "banos":        c.css_first(".baths::text").get(""),                   # VERIFY
                "m2":           c.css_first(".area::text").get(""),                    # VERIFY
                "zona":         zona,
                "acquisition_type": "for_sale",
            }
            if passes_quick_filter(raw):
                kept.append(raw)
        print(f"  metrocuadrado {zona}: {len(cards)} cards (VERIFY selectors if 0)")
    return kept


# ---------- runner ----------

def run(out="listings.csv", include_metrocuadrado=False):
    raw = []
    for name, fn in [("fincaraiz", fetch_fincaraiz),
                     ("ciencuadras", fetch_ciencuadras),
                     ("properati", fetch_properati)]:
        print(f"Scraping {name} ...")
        try:
            raw += fn()
        except Exception as e:                      # one portal failing must not kill the run
            print(f"  {name} crashed: {e}")
    if include_metrocuadrado:
        print("Scraping metrocuadrado ...")
        try:
            raw += fetch_metrocuadrado()
        except Exception as e:
            print(f"  metrocuadrado crashed: {e}")
    raw += manual_listings()
    rows = normalize_all(raw)
    print(f"Spider yielded {len(rows)} listings that passed all filters")
    if not rows:
        print(f"  0 listings — leaving existing {out} untouched (nothing overwritten).")
        print("  If every source printed 'fetch failed' / 'HTTP ...', confirm Scrapling "
              "is installed and try one URL by hand to see the real error.")
        return out
    return write_csv(rows, out)


if __name__ == "__main__":
    import sys

    # Offline smoke test: `python spider_scrapling.py <saved_page.html> [source]`
    # (source = fincaraiz | ciencuadras | properati, default fincaraiz) parses + maps
    # + filters + normalizes a saved page WITHOUT the network or Scrapling, so you can
    # validate each source's mapping. With no argument it runs the live crawl.
    if len(sys.argv) > 1:
        source = sys.argv[2] if len(sys.argv) > 2 else "fincaraiz"
        with open(sys.argv[1], encoding="utf-8") as f:
            html = f.read()
        parser = {
            "fincaraiz":   lambda h: fincaraiz_items(h, "Chapinero"),
            "ciencuadras": lambda h: ciencuadras_items(h, "Chapinero"),
            "properati":   parse_properati_cards,
        }[source]
        items = parser(html)
        survivors = [it for it in items
                     if passes_quick_filter(it) and passes_detail_filter(it)]
        print(f"[{source}] parsed {len(items)} listings, {len(survivors)} passed filters")
        for r in normalize_all(survivors)[:5]:
            print(f"  {r['title'][:38]:38}  {str(r['price_cop'] or '—'):>11}  "
                  f"{str(r['price_per_m2'] or '—'):>9}/m²  "
                  f"{r['bedrooms']}h/{r['bathrooms']}b  {r['zone']}")
    else:
        run()
