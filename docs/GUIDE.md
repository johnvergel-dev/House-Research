# apthunt — User Guide

*En español: [GUIDE.es.md](GUIDE.es.md)*

Everything from install to daily routine. For the config key reference see
[CONFIG.md](CONFIG.md); for adding a new portal see
[ADDING_A_SITE.md](ADDING_A_SITE.md).

## 1. Install

```bash
git clone https://github.com/johnvergel-dev/House-Research.git apthunt
cd apthunt
pip install -e .
```

That gives you the `apthunt` command (equivalently: `python apthunt.py …`).
Requirements: Python ≥ 3.10. The only runtime dependency is
[Scrapling](https://github.com/D4Vinci/Scrapling) (fetching) — parsing,
the viewer and the tests are dependency-free.

Only if you enable a `fetcher = "browser"` portal (e.g. `metrocuadrado`):

```bash
scrapling install        # one-time headless browser download
```

## 2. Initialize

```bash
apthunt init
```

The wizard asks (English or Spanish — first question picks the language):

1. **City** — used for Google Maps / Street View fallback searches.
2. **Buy or rent**, and the **property type** in your portals' wording.
3. **Currency preset** (COP / USD / EUR / MXN / other) — sets number locale,
   the millions shorthand, and the phone country code in one go.
4. **Budget and minimums** — max price, bedrooms, bathrooms, parking, max
   building age.
5. **Zones** — the neighborhoods you actually want, comma-separated. URL
   slugs are derived automatically (`Chicó` → `chico`); override odd ones
   later with `[filters.zone_slugs]`.
6. **Portals** — toggle the Colombian builtins; for other cities skip them
   and add a no-code adapter afterwards.
7. **Points of interest** — optional lat/lng pairs for commute distances.
   (Tip: right-click any spot in Google Maps → the coordinates are the
   first menu entry.)
8. **ntfy topic** — optional push alerts; leave blank to disable.

Result: a commented `config.toml` you can keep editing by hand. It is
gitignored — your search criteria are yours.

## 3. Scrape

```bash
apthunt scrape
```

What happens, in order:

1. Each enabled portal builds its search URLs (one per zone), checks
   **robots.txt**, sleeps `delay` seconds between requests, and parses the
   results page. No detail pages are fetched.
2. Cards pass through your filters: type exclusions, zone, price range,
   minimum rooms (L2), then parking / building age (L3).
3. `data/manual.csv` (your hand-added finds, see §6) is merged in.
4. Everything is normalized into the canonical schema, deduplicated (same
   URL = same listing; same zone+address+area+bedrooms across portals =
   same property, richest row wins and blanks are backfilled).
5. The previous CSV is diffed: **new / removed / price changes** →
   `data/changes.json`, a gzip snapshot lands in `data/history/`, and the
   summary prints. If you configured ntfy, the push goes out now.

Useful flags while tuning:

```bash
apthunt scrape --portal fincaraiz          # one portal only (even if disabled)
apthunt scrape --zone Chapinero            # one zone only
apthunt scrape --max-pages 1               # quicker test run
apthunt scrape --dump-html data/debug      # save raw pages (debug / fixtures)
```

**First run note:** the first scrape is your baseline — everything is "new",
so no alert is sent for it.

## 4. Browse (the viewer)

```bash
apthunt serve            # http://localhost:8000/viewer.html
```

> Keep the default port. Your statuses/notes/tags live in the browser's
> localStorage, which is tied to `localhost:8000`. Changing ports "hides"
> them (they're not lost — serve on 8000 again and they're back).

Three views — **Cards**, **Table** (sortable columns), **Map** (pins
colored by price/m² vs. the filtered median: green = good value, red =
expensive). The EN/ES button in the top bar switches language any time.

Things worth knowing:

- **Price boxes use shorthand** when your currency is configured with
  `price_shorthand_multiplier = 1_000_000`: typing `650` means 650 million.
- **$/m² medians** recompute over whatever your current filters show, so
  "good value" always means *within what you're considering*.
- **Statuses** (`new / to visit / visited / offer / discarded`) drive your
  pipeline; the default filter hides discarded ones.
- **Tags**: one-click presets (⭐ favorito, visitar ya, …, configurable via
  `[tags.presets]`) plus free-text ones; filter by any of them. Colors are
  deterministic.
- **Notes** are per-listing free text.
- Everything above **autosaves to localStorage** as you edit and re-applies
  on every CSV load — re-scraping never costs you your work. **Export CSV**
  downloads the annotated CSV whenever you want a portable backup.
- **New badges**: ids this browser has never seen get "New" + a counter +
  an "only new" filter — after each scrape you review only what appeared.
- **Price drops** show the old price struck through plus a green ↓pct pill
  (gray ↑ for raises). **Removed** opens a panel with delisted rows and
  their last price.
- **Commute chips** (when you configured POIs) show straight-line km per
  POI; there's a max-km filter and a distance sort. ⭐ markers on the map.

Without a server (double-click `viewer.html`): everything works the same,
you just load the CSV with the **Load CSV** button.

## 5. Track changes over time

```bash
apthunt diff                          # last scrape's changes, detailed
apthunt diff previous latest          # same, explicit
apthunt diff 20260607-000000.csv.gz latest    # any two snapshots
```

`data/history/` keeps the newest `history_keep` snapshots (default 60).
That's your price history — nothing is ever silently lost.

## 6. Manual finds & prospects

Two kinds of homes never come from a scraper:

- **Listings you spot socially** (Facebook Marketplace, Instagram, a
  forwarded WhatsApp). Scraping those platforms violates their ToS; adding
  what you saw by hand does not:

  ```bash
  apthunt add        # answer the prompts; lands in data/manual.csv
  ```

- **Prospects** — a building you love that is NOT for sale. Answer "yes" to
  the prospect question, and it enters the pipeline with a **Call —
  selling?** button and a seller-status funnel
  (`to contact → open to sell / not selling → negotiating`). The viewer's
  "To call" stat is your standing call list.

Manual entries are merged into every scrape (and **bypass your filters** —
you added them on purpose).

## 7. Alerts on your phone

1. Install the **ntfy** app (Android/iOS) or keep `https://ntfy.sh/<topic>`
   open in a tab.
2. Pick a topic name that is long and random (it's effectively a password):
   `apthunt-ana-k93jx2`.
3. `config.toml` → `[notify] ntfy_topic = "apthunt-ana-k93jx2"`.
4. `apthunt notify-test` → your phone pings.

Each scrape then pushes a summary like:

```
apthunt: 2 new, 1 price drop
DROP -4.6%  $650M -> $620M  Apartamento Quinta Camacho (Chapinero)
https://...
NEW  $480M  2hab 75m2  Galerías (Teusaquillo)
https://...
```

`notify_on` controls which events push: `new`, `price_drop`, `removed`.

To scrape on a schedule (the alerts' natural companion), see
[SCHEDULING.md](SCHEDULING.md).

## 8. Data files reference

| File | What | Committed? |
|---|---|---|
| `config.toml` | your search definition | no (gitignored) |
| `data/listings.csv` | current state, canonical schema | no |
| `data/history/*.csv.gz` | one snapshot per scrape | no |
| `data/changes.json` | last diff (viewer badges, `diff` command) | no |
| `data/viewer_config.json` | viewer settings generated from config.toml | no |
| `data/manual.csv` | your hand-added finds | no |
| `data/id_migration.json` | old→new id map (viewer edit remap) | no |

The canonical CSV columns are defined in `core/schema.py` (one place).

## 9. Backups & the localStorage caveat

Your **annotations** (statuses/notes/tags) live in the browser, not in the
CSV — that's what lets a re-scrape regenerate the CSV without touching your
work. Two consequences:

- **Backup** = press **Export CSV** now and then (it bakes annotations in).
- A different browser, a different machine, private windows, or another
  port = a different localStorage. Export on one side, load on the other.

"Wipe browser memory" in the sidebar clears annotations + new-listing
history for a fresh start (with a confirmation).

## 10. Troubleshooting

| Symptom | Likely cause / fix |
|---|---|
| `fetch failed` / `HTTP 403` on every URL | Portal is blocking the basic fetcher. Try once more later; check the URL by hand in a browser; consider `fetcher = "browser"` + `scrapling install`. |
| `robots.txt disallows …` | The portal asks not to fetch that path. apthunt obeys; the zone is skipped. Use the portal's own alerts for it. |
| `0 listings — leaving the existing CSV untouched` | All fetches failed or every card was filtered out. Run with `--portal X --zone Y --max-pages 1 --dump-html data/debug` and inspect the saved HTML, then `apthunt test-adapter`. |
| Scrape works but a portal's fields are empty | The site changed its markup. Re-validate with `test-adapter` on a fresh `--dump-html` capture; for no-code portals adjust the paths in config. |
| Viewer is empty under `file://` | That's normal — fetch is blocked on file URLs. Use **Load CSV** or `apthunt serve`. |
| My edits vanished | Almost always: different origin (port/browser/profile). Serve on port 8000 with the same browser. Worst case, re-load your last **Export CSV**. |
| Console shows mojibake (Ñ, ó) | `chcp 65001` or use Windows Terminal; apthunt already prints UTF-8. |
