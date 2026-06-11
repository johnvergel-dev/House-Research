# config.toml — full reference

Every key, its type, default, and what it does. The worked example is
[`config.example.toml`](../config.example.toml); the wizard (`apthunt init`)
writes a starter for you. Unknown keys are reported as errors (typo guard).

## [app]

| key | type | default | meaning |
|---|---|---|---|
| `name` | str | `"apthunt"` | Viewer brand + browser tab title. |

## [search]

| key | type | default | meaning |
|---|---|---|---|
| `operation` | `"sale"` \| `"rent"` | `"sale"` | Drives portal URLs (venta/arriendo) and viewer labels. |
| `property_types` | list[str] | `["apartment"]` | What you're hunting, in the portals' own vocabulary; the first entry feeds builtin URL paths. |
| `city` | str | `""` | Appended to Google Maps / Street View fallback queries for listings without coordinates. |

## [filters]

| key | type | default | meaning |
|---|---|---|---|
| `price_min` | int | `0` | Lower price bound (L2). |
| `price_max` | int | `0` | Upper bound; `0` = no cap. Also fills `{price_max}` in URL templates. |
| `min_bedrooms` | int | `0` | Reject cards with fewer (only when the card states a number). |
| `min_bathrooms` | int | `0` | Same for bathrooms. |
| `require_parking` | bool | `false` | L3 reject when no parking. |
| `max_age_years` | int | *absent* | L3 reject when older. **Omit the key** to ignore building age. |
| `exclude_types` | list[str] | `[]` | Substrings that disqualify a card by its type/title (e.g. `"casa"`, `"oficina"`). |
| `zones` | list[str] | `[]` | Display names of wanted zones. Empty = city-wide (builtins fall back to a city search). |
| `[filters.zone_slugs]` | table | `{}` | Per-zone URL-slug overrides when a portal disagrees with the automatic accent-stripped slug. |

## [locale]

| key | type | default | meaning |
|---|---|---|---|
| `language` | `"en"` \| `"es"` | `"en"` | Default language for CLI + viewer (viewer users can toggle anytime). |
| `currency` | str | `"USD"` | ISO 4217 code; drives Intl price formatting in the viewer. |
| `locale` | str | `"en-US"` | Number-formatting locale (es-CO → `$ 560.000.000`). |
| `price_shorthand_multiplier` | int | `1` | When > 1, small numbers typed in viewer price boxes are multiplied (1_000_000 → "650" means 650M). Use `1` for EUR/USD markets. |
| `phone_country_code` | str | `""` | Prepended to bare 10-digit mobile numbers so `tel:` / WhatsApp links work. `""` disables. |

## [map] (optional section)

| key | type | default | meaning |
|---|---|---|---|
| `center` | [lat, lng] | *absent* | Initial map view. Omit and the map auto-fits your listings. |
| `zoom` | int | `12` | Initial zoom when `center` is set. |

## [[pois]] (repeatable)

| key | type | meaning |
|---|---|---|
| `name` | str | Label shown on chips/filter/map. |
| `lat`, `lng` | float | Coordinates. (Google Maps: right-click → first menu item copies them.) |

Each POI adds a straight-line-km chip per listing, a max-km filter, a
distance sort, and a ⭐ map marker. Computed in the viewer — edit POIs and
just reload.

## [notify]

| key | type | default | meaning |
|---|---|---|---|
| `ntfy_topic` | str | `""` | ntfy.sh topic; empty = push disabled. Long + random — the name is the secret. |
| `server` | str | `"https://ntfy.sh"` | Self-hosted ntfy? Point here. |
| `notify_on` | list | `["new", "price_drop"]` | Which diff events push: `new`, `price_drop`, `removed`. |

## [output]

| key | type | default | meaning |
|---|---|---|---|
| `data_dir` | str | `"data"` | Where listings.csv, history/, changes.json, viewer_config.json live. Relative to config.toml. |
| `history_keep` | int | `60` | Snapshots retained in `data/history/`. |

## [tags.presets] (optional table)

`"tag name" = "#hexcolor"` pairs → the one-click tag dropdown in the
viewer. Omit the section for the built-in set (Spanish or English follows
the viewer language).

## [portals.NAME]

Builtins (`fincaraiz`, `ciencuadras`, `properati`, `metrocuadrado`) need at
most:

| key | type | default | meaning |
|---|---|---|---|
| `enabled` | bool | `false` | On/off switch. `scrape --portal X` overrides it for one run. |
| `city_slug` | str | portal-specific | The city as it appears in that portal's URLs. |
| `max_pages` | int | `1` (fincaraiz example uses 3) | Pages per zone. Keep low. |
| `delay` | float | `6.0` | Seconds between requests. Don't lower it. |

Custom (no-code) portals additionally:

| key | type | meaning |
|---|---|---|
| `engine` | `"next_data"` \| `"jsonld"` \| `"css"` | Which parser drives it. |
| `search_url` | str | Template with `{zone}` `{page}` `{price_min}` `{price_max}` `{min_bedrooms}`. |
| `pagination` | `"none"` \| `"suffix"` \| `"param"` | How page ≥ 2 URLs are built. |
| `page_suffix` | str | e.g. `"/pagina{page}"` (pagination = suffix). |
| `page_param` | str | e.g. `"page"` (pagination = param). |
| `fetcher` | `"http"` \| `"browser"` | `browser` = headless browser (needs `scrapling install`), for client-rendered sites. |
| `items_path` | str | next_data: dotted path to the listings array. |
| `items` | str | css: the repeated card selector. |
| `url_prefix` | str | Prepended to relative listing links. |
| `[portals.NAME.fields]` | table | canonical field → dotted path (next_data/jsonld) or CSS selector with `::text`/`::attr()` (css). `"a\|b"` = first non-empty; `"=x"` = constant. |

Mappable canonical fields: `title, price, monthly_fee, area_m2, bedrooms,
bathrooms, stratum, age_years, zone, neighborhood, address, source_url,
lat, lng, image_url, contact_phone, tipo`.

Full walkthrough: [ADDING_A_SITE.md](ADDING_A_SITE.md).
