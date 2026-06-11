# Caza Apartamentos · Bogotá — buying pipeline

A four-stage pipeline to gather apartments **for sale** in Bogotá, normalize them,
and browse/filter them in a local dashboard.

```
 spider ──▶ raw dicts ──▶ normalize.py ──▶ listings.csv ──▶ viewer.html ──▶ you
 (per portal,            (clean+dedup+links,                (filter, map,
  pre-filtered)           price/m², age, status)             call, status)
```

Two acquisition tracks:

1. **For sale** (`acquisition_type=for_sale`) — apartments actively listed for sale
   on a portal. Primary action in the viewer is **Ver / fotos** (open the listing).
2. **Prospect** (`acquisition_type=prospect`) — a building you like that is *not*
   listed. You record it and **call the portería/administración to ask whether any
   owner is open to selling**. Primary action is **Llamar — ¿venden?**. Cold outreach
   is tracked through `seller_status` (`to_contact → open_to_sell | not_selling →
   negotiating`); your daily "who do I still need to call?" list is just
   `seller_status == to_contact`.

## Files
- **viewer.html** — the dashboard. Three views: **Tarjetas** (cards), **Tabla** (dense,
  sortable), and **Mapa** (Leaflet — every geocoded listing plotted over Bogotá). Each
  listing's **$/m² is color-coded vs. the filtered median** (green = "buen $/m²"), so
  value jumps out. Filter by zone, sale price, **max $/m²**, **min m²**, rooms, estrato,
  **source**, parking, acquisition type, seller status, and pipeline status; sort by
  $/m², price, area, etc. Tag any listing with **premade etiquetas** (⭐ favorito,
  visitar ya, buen precio, negociable, remodelar, a financiar, dudas — one click on
  "+ etiqueta ▾") or your own free-text tags, and filter by them in the sidebar.
  Edit each listing's **Estado / ¿Venden? / nota / etiquetas** inline — every edit is
  **auto-saved to the browser (localStorage)** and **re-applied whenever you load a
  CSV**, including a freshly re-scraped one, so closing the tab loses nothing.
  **Exportar CSV** is the portable backup (tags ride along in the CSV).
  Listings whose id was never seen before get a **"Nuevo" badge**, a "Nuevos" stat
  and a **"solo nuevos del último CSV"** filter — after each re-scrape you only
  review what actually appeared. "Borrar memoria del navegador" wipes the saved
  edits/history if you ever want a clean slate. By default the status filter shows
  **Activos (sin descartados)**; pick "Todos" to see discarded ones again. Price
  boxes accept millions shorthand (650 = $650.000.000); map pins are color-coded
  by $/m² value (green = good, red = high).
  Cards link to the original page (photos), Google **Maps**, **Street View**, and
  **Call / WhatsApp**. Ships with sample data; no build step.
  - Open it directly (double-click) and click **Cargar CSV** → `listings.csv`, **or**
    serve the folder (`python -m http.server`) and it auto-loads `listings.csv`.
- **schema.py** — the canonical columns every listing is forced into.
- **normalize.py** — turns messy scraped dicts into one clean `listings.csv`
  (parses `"$560.000.000"` → `560000000`, computes `price_per_m2`, maps antigüedad →
  `age_years`, dedupes, builds Maps/Street-View URLs). Running it regenerates the
  sample `listings.csv`.
- **filters.py** — the discard rules (`FILTERS` dict) + the 3-layer predicates. Edit
  the thresholds (budget `price_max`, zones, min rooms, `max_age_years`) here.
- **spider_scrapling.py** — the scraper. Three portals are wired, each parsing only
  the search page (no per-detail fetch):
  - **FincaRaíz** — reads the page's `__NEXT_DATA__` JSON (most complete: price, m²,
    antigüedad, rooms, baths, estrato, garage, lat/lng).
  - **Ciencuadras** — reads schema.org `ld+json` (price, m², baths, lat/lng); bedrooms
    aren't in its JSON, so that filter just doesn't apply to this source.
  - **Properati** — reads the cards' stable `data-test` hooks (price, beds, baths, m²,
    zone). **OLX Colombia's real estate is Properati's inventory** (and `olx.com.co`
    no longer resolves), so OLX is not a separate source.
  - **manual_listings()** — hand-add finds we don't scrape (Facebook Marketplace /
    Instagram / walk-ins). **Metrocuadrado** is an optional, browser-rendered stub
    (unverified selectors), off by default.
- **listings.csv** — sample output (replace with your real scraped data).

## How to run
```bash
pip install "scrapling[fetchers]"
scrapling install                 # downloads browsers (needed for StealthyFetcher)
# 1) set your budget + zones in filters.py
# 2) scrape (FincaRaíz + Ciencuadras + Properati, all target zones):
python spider_scrapling.py        # writes listings.csv
# 3) open viewer.html, click "Cargar CSV", choose listings.csv
```
Add your own Facebook Marketplace / Instagram finds by hand in `manual_listings()` —
that's the ToS-safe way to fold in sources we don't scrape; they get normalized
alongside everything else.
Browse. Change each card's **Estado** (`new / por visitar / visitado / oferta /
descartado`) and, for prospects, **¿Venden?** (`seller_status`). Edits save themselves
to the browser as you make them and re-apply on every CSV load; **Exportar CSV** when
you want a portable copy (e.g. to share or to keep outside the browser).

Want sample data without scraping? Just run `python normalize.py` — it regenerates
`listings.csv` from a built-in buy demo (a few `for_sale` rows + a couple of
`prospect` buildings).

## Filters (filters.py)
`FILTERS` drives all three layers:
- **L1 — search URL**: operation=venta, type=apartamento, city=bogota, and the **zone**
  are pushed into each portal's query so it returns only matches.
- **L2 — results card**: reject on type / zone / price / rooms before any detail work.
- **L3 — detail**: reject on `max_age_years` (antigüedad) and `require_parking`.

Key knobs: `price_max` (your purchase budget in COP), `allowed_zones`, `min_bedrooms`,
`min_bathrooms`, `max_age_years`, `exclude_types` (casa, lote, local…).

## Canonical columns (schema.py)
`id, source, source_url, title, zone, neighborhood, address, price_cop,
price_per_m2, admin_cop, bedrooms, bathrooms, area_m2, estrato, parking, age_years,
acquisition_type, seller_status, contact_name, contact_phone, lat, lng, maps_url,
streetview_url, image_url, date_found, status, notes`

`price_per_m2` is computed; for prospects with no price yet, `price_cop`/`price_per_m2`
are left blank and the viewer shows **"Precio a consultar"**.

## Adding / finishing a source (spider_scrapling.py)
Each source is a small pure parser (no Scrapling) + a thin `fetch_*` wrapper, so the
mapping is testable offline against a saved page:
```bash
python spider_scrapling.py saved_page.html fincaraiz     # or ciencuadras | properati
```
- **FincaRaíz** — `fincaraiz_items()` parses the `__NEXT_DATA__` JSON; the richest source.
- **Ciencuadras** — `ciencuadras_items()` parses schema.org `ld+json` via the shared
  `ldjson_products()` helper (reusable for any portal that ships JSON-LD).
- **Properati** — `parse_properati_cards()` reads the cards' `data-test` hooks.
- Each `map_*` produces the loose keys `normalize.py` understands (precio, m2,
  habitaciones, banos, estrato, parqueadero, antiguedad, lat/lng, …), so adapters can
  be sloppy. To add a portal: write one parser + one `fetch_*`, add it to `run()`.
- Pagination is JS-driven on these portals, so the spider fetches page 1 per query —
  enough for a daily slice; extend per-source if you want deeper coverage.
- **Metrocuadrado** renders client-side, so it needs `StealthyFetcher` and its CSS
  selectors are marked `# VERIFY`. Confirm them in DevTools, then run with
  `run(include_metrocuadrado=True)`.

## Honest limits
- Several Bogotá portals forbid scraping in their ToS and run anti-bot defenses.
  The spider checks robots.txt and rate-limits, but **you** are responsible for
  staying within each site's terms. Keep the portals' own **saved-search email/price
  alerts** as the reliable backbone; treat the scraper as an accelerator you maintain.
- Selectors / page structures change — expect to re-verify a source occasionally
  (FincaRaíz's JSON path is more durable than CSS, but not immune).
- For real Street View panoramas, the spider captures `lat`/`lng` when the page exposes
  them (FincaRaíz does). Without coordinates, the Street View button opens a map search
  so you drop the pegman yourself.
