# apthunt

**Self-hosted home-hunting pipeline.** Scrape the listing portals of *your*
city politely, normalize everything into one clean CSV, and browse it in a
beautiful local dashboard — with price-drop tracking, commute distances,
push alerts, and zero subscriptions, accounts, or paid APIs.

*Lee esto en español: [README.es.md](README.es.md)*

> Born from a real apartment hunt in Bogotá; generalized so it works for any
> city, any currency, buying or renting.

<!-- screenshot: run `apthunt demo && apthunt serve`, take a capture, save as docs/screenshot.png -->
<!-- ![viewer](docs/screenshot.png) -->

## Why

Portal sites want you scrolling. You want a spreadsheet brain: *everything in
my budget, in my zones, by price per m², with my notes on top, and tell me
when something new or cheaper appears.* apthunt is that brain:

```
 portals ──▶ raw dicts ──▶ normalize ──▶ data/listings.csv ──▶ viewer.html ──▶ you
 (each one          (clean + dedupe + price/m²        (filter, map, tag,
  pre-filtered)      + history diff + alerts)          call, track)
```

## Features

- **Any city.** Everything site- and city-specific lives in `config.toml`:
  zones, budget, currency, locale, portals. Colombia's FincaRaíz,
  Ciencuadras and Properati are built in; **any other site can be added
  with ~15 lines of config, no code** ([docs/ADDING_A_SITE.md](docs/ADDING_A_SITE.md)).
- **Price-drop tracking.** Every scrape is snapshotted and diffed: new
  listings, removed listings, and price changes get badges in the viewer
  and (optionally) a **free push notification** to your phone via
  [ntfy.sh](https://ntfy.sh) — no signup, no API key.
- **A real dashboard, one file.** `viewer.html` runs locally: cards, dense
  table, and a Leaflet map with pins colored by price/m² value. Filter by
  zone, price (with millions shorthand), $/m², area, rooms, age, source,
  tags. Inline statuses, notes and one-click preset tags — autosaved in
  your browser and re-applied after every re-scrape. English/Spanish toggle.
- **Commute scoring.** Define points of interest (work, family, gym) and
  every listing shows straight-line km to each — sortable and filterable.
  No API keys.
- **Cold-outreach prospects.** Love a building that isn't for sale? Track it
  as a *prospect*, call the doorman, and manage the
  `to_contact → open_to_sell → negotiating` funnel next to real listings.
- **Polite by design.** robots.txt respected, slow request rates, low page
  counts, no detail-page hammering (one search page ≈ 21 fully-detailed
  listings on FincaRaíz). See [Ethics](#ethics--fair-use).
- **No lock-in.** Plain CSV + a self-contained HTML file. Your data never
  leaves your machine (except the alerts you opt into).

## Quickstart

```bash
git clone https://github.com/johnvergel-dev/House-Research.git apthunt
cd apthunt
pip install -e .          # installs scrapling + the `apthunt` command

apthunt init              # interactive setup (English/Spanish) -> config.toml
apthunt scrape            # first run builds your baseline -> data/listings.csv
apthunt serve             # opens http://localhost:8000/viewer.html
```

No config yet and just want to see it? `apthunt demo && apthunt serve`.

> Python ≥ 3.10. The optional `metrocuadrado` portal and the no-code
> `fetcher = "browser"` mode additionally need `scrapling install` once
> (downloads a headless browser).

## Commands

| Command | What it does |
|---|---|
| `apthunt init` | Interactive wizard → writes `config.toml` (bilingual) |
| `apthunt scrape` | Run enabled portals → normalize → dedupe → diff → alert. Flags: `--portal X` `--zone Y` `--max-pages N` `--dump-html DIR` |
| `apthunt serve` | Serve the folder + open the viewer (port 8000 by default — keep it: your in-browser edits are tied to the origin) |
| `apthunt diff` | What changed in the last scrape; `apthunt diff <snapA> <snapB>` compares any two snapshots |
| `apthunt add` | Hand-add a listing or an unlisted *prospect* (the ToS-safe way to fold in Facebook/Instagram finds) |
| `apthunt test-adapter F --portal X` | Parse a saved HTML file (or URL) with one adapter: counts, sample rows, field coverage |
| `apthunt demo` | Write sample data so the viewer works instantly |
| `apthunt notify-test` | Send a test push to your ntfy topic |
| `apthunt migrate-v1` | Upgrade a v1 (Bogotá-era) `listings.csv` + browser edits |

Every command accepts `--config PATH` (default `./config.toml`) and `-h`.

## Configure

Copy [`config.example.toml`](config.example.toml) to `config.toml` (or let
`apthunt init` write it) and edit. The example is a fully worked Bogotá
setup; every key is documented in [docs/CONFIG.md](docs/CONFIG.md). The short
version:

```toml
[search]   operation = "sale"            # or "rent"
           city = "Bogotá, Colombia"
[filters]  price_max = 800_000_000
           zones = ["Chapinero", "Teusaquillo", "Chicó"]
[locale]   language = "es"  currency = "COP"  locale = "es-CO"
[[pois]]   name = "Office"  lat = 4.6585  lng = -74.0935
[notify]   ntfy_topic = "apthunt-yourname-x7k2"
[portals.fincaraiz]  enabled = true  city_slug = "bogota"
```

`config.toml` and `data/` are **gitignored** — your budget, notes and scraped
data stay on your machine.

## Add your city's portal (no code)

Most listing sites ship their data in one of three machine-readable forms.
apthunt has an engine for each:

| Engine | When | You provide |
|---|---|---|
| `next_data` | Site is Next.js (very common) — view-source shows `<script id="__NEXT_DATA__">` | a dotted path to the listings array + a field map |
| `jsonld` | view-source shows `<script type="application/ld+json">` with Products | usually just the search URL |
| `css` | last resort: server-rendered cards | a card selector + per-field selectors |

The 15-minute walkthrough (DevTools screenshots-in-words, validation with
`apthunt test-adapter`, going-live etiquette):
**[docs/ADDING_A_SITE.md](docs/ADDING_A_SITE.md)**. Working templates live in
[`examples/`](examples/). If you build an adapter config for your city,
please PR it into `examples/` so the next person starts from yours.

## Track changes, get alerts

Every scrape snapshots the CSV into `data/history/` and writes
`data/changes.json`. The viewer shows **Nuevo/New badges**, **price-drop
pills with the old price struck through**, and a **Removed** panel.
`apthunt diff` prints the same in the terminal.

For push alerts: install the [ntfy](https://ntfy.sh) app, pick a long random
topic name, put it in `[notify] ntfy_topic`, and run `apthunt notify-test`.
Schedule scrapes with Task Scheduler / cron —
recipes in [docs/SCHEDULING.md](docs/SCHEDULING.md).

## Ethics & fair use

- apthunt **respects robots.txt**, spaces requests ~6 s apart, and fetches a
  handful of search pages per run — a fraction of what one human browsing
  session causes.
- Many portals forbid scraping in their ToS. **You** are responsible for
  staying within the terms of the sites you enable. Keep volumes low; treat
  this as a personal accelerator, not a data-mining rig, and keep the
  portals' own saved-search email alerts as your reliable backbone.
- Scraped data is for **your own house hunt**. Don't republish it.

## Project layout

```
apthunt.py          CLI entry
core/               schema, config, filters, normalize, fetch, history, notify
portals/            adapters: fincaraiz, ciencuadras, properati, metrocuadrado,
                    generic (the 3 no-code engines), base (shared driver)
viewer.html         the whole dashboard, one self-contained file
config.example.toml worked example (Bogotá)
examples/           no-code adapter templates
docs/               guide, adding-a-site, scheduling, config reference
tests/              offline unit tests + fixtures (CI runs them on 3.10/3.12)
data/               YOUR data (gitignored): listings.csv, history/, changes.json
```

## FAQ

**Does it need a server?** No. `apthunt serve` runs Python's built-in
http.server on localhost so the viewer can auto-load your CSV. You can also
just double-click `viewer.html` and use the *Load CSV* button.

**Where are my notes/tags saved?** In your browser's localStorage, keyed by
listing id, re-applied on every load. *Export CSV* bakes them into a file
whenever you want a portable backup.

**Renting, not buying?** `operation = "rent"` — same pipeline, labels adapt.

**Imperial units / sqft?** Not yet — see the roadmap.

## Roadmap

- `watch` mode (built-in interval re-scrape) — today: [docs/SCHEDULING.md](docs/SCHEDULING.md)
- Area unit configuration (m² / sqft)
- More built-in portals, contributed per city (`examples/` first)
- Optional Telegram channel for alerts (ntfy covers most cases free)

## Contributing

PRs welcome — adapters for new cities are the most valuable thing you can
contribute. See [CONTRIBUTING.md](CONTRIBUTING.md). Run the tests with
`python -m unittest discover -s tests`.

## License

[MIT](LICENSE). Hunt well. 🏠
