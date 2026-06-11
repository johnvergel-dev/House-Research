# Adding your city's portal — no code required

*En español: [ADDING_A_SITE.es.md](ADDING_A_SITE.es.md)*

apthunt ships Colombian portals, but the whole point of the no-code engines
is that **you can wire up the listing sites of your own city in about 15
minutes**, entirely from `config.toml`. This is the walkthrough.

## 0. The decision tree

Open your portal's **search results page** (a real search: city + a zone +
for-sale/rent) in the browser, then `Ctrl+U` (view source) and check, in
this order:

1. `Ctrl+F` for `__NEXT_DATA__` → found? Use **engine = "next_data"** (best).
2. `Ctrl+F` for `application/ld+json` → found, and the JSON inside mentions
   `Product`, `RealEstateListing`, `ItemList` or prices? Use
   **engine = "jsonld"** (easiest).
3. Neither, but the listings' HTML is right there in the source (you can
   find a price by searching for it)? Use **engine = "css"** (most fragile).
4. None of the above (view-source is an empty JS shell)? The site renders
   client-side: add `fetcher = "browser"` (needs `scrapling install` once)
   and use the `css` engine on the rendered DOM — or skip the site and rely
   on its email alerts.

## 1. Capture a page to work against

Don't iterate against the live site. Save the search page once:

- Browser: `Ctrl+S` → "Webpage, HTML only" → `mysite.html`, **or**
- if a basic fetch works: `apthunt scrape --portal mysite --max-pages 1
  --dump-html data/debug` after step 2.

You'll validate every config tweak offline against this file:

```bash
apthunt test-adapter mysite.html --portal mysite
```

It prints how many listings parsed, a 5-row sample, and a per-field
coverage bar — your feedback loop.

## 2. Describe the search URL

Do a couple of real searches on the portal and watch the address bar. You
need a template with placeholders:

```toml
[portals.mysite]
enabled = false                       # keep off until test-adapter passes
engine = "next_data"                  # decided in step 0
search_url = "https://portal.example/sale/{zone}?max={price_max}"
```

Available placeholders: `{zone}` (your zone's URL slug), `{page}`,
`{price_min}`, `{price_max}`, `{min_bedrooms}`. No `{zone}` in the URL?
Fine — the search runs once city-wide and your zone filter prunes it.

Pagination, if you want more than page 1:

```toml
pagination = "suffix"                 # page 2 -> search_url + "/pagina2"
page_suffix = "/pagina{page}"
# or:
pagination = "param"                  # page 2 -> ...&page=2
page_param = "page"
```

## 3a. Engine `next_data`: find the items array and map fields

In view-source, copy the JSON inside
`<script id="__NEXT_DATA__" …>…</script>` into any JSON viewer (browser
DevTools console: `JSON.parse(document.getElementById('__NEXT_DATA__').textContent)`
right on the page is even easier). Walk it until you find **the array of
listings** — usually under something like
`props.pageProps.searchResult.listings`. That's your `items_path`:

```toml
items_path = "props.pageProps.searchResult.listings"
url_prefix = "https://portal.example"   # if listing links are relative
```

Now expand ONE item and map its fields:

```toml
[portals.mysite.fields]
title = "title|name"            # "a|b" = try a, then b (first non-empty)
price = "price.amount"          # dots walk objects; numbers index lists
area_m2 = "surface.value|m2"
bedrooms = "bedrooms|rooms"
bathrooms = "bathrooms"
source_url = "link"
neighborhood = "location.neighborhood.name"
lat = "location.lat"
lng = "location.lon"
image_url = "pictures.0.url"
tipo = "=apartment"             # "=x" = constant
```

Canonical field names you can map: `title, price, monthly_fee, area_m2,
bedrooms, bathrooms, stratum, age_years, zone, neighborhood, address,
source_url, lat, lng, image_url, contact_phone, tipo`. Anything you can't
find just stays blank — the pipeline tolerates gaps (and the cross-portal
merge often fills them from another source).

## 3b. Engine `jsonld`: usually nothing to map

```toml
[portals.mysite]
enabled = false
engine = "jsonld"
search_url = "https://portal.example/rent/{zone}"
delay = 6
```

The standard schema.org mapping (name, url, offers.price,
itemOffered.floorSize/geo/bathrooms, image) is built in. If the portal puts
something non-standard in its JSON-LD, add a `[portals.mysite.fields]`
table with dotted paths into the raw product object — they override the
defaults.

## 3c. Engine `css`: selectors as a last resort

Find the repeated card container in DevTools (right-click a listing →
Inspect). Then per-field selectors, with `::text` / `::attr(name)`:

```toml
items = "article.listing-card"
[portals.mysite.fields]
title = "h2.card-title::text"
price = "span.price::text"           # "$ 1.234.567" is fine — digits extracted
source_url = "a.card-link::attr(href)"
```

Prefer attributes that look stable (`data-test=…`, `data-qa=…`, semantic
class names) over generated ones (`css-1x2y3z`).

## 4. Validate offline, then go live

```bash
apthunt test-adapter mysite.html --portal mysite
#  [mysite] parsed 24 listings, 19 passed filters, 19 after dedupe
#    ... sample rows ...
#    field coverage: price ████████████ 19/19   lat ░░ 0/19 ...
```

Iterate on the config until counts and coverage look right. Then:

```toml
enabled = true
max_pages = 2          # start low
delay = 6              # seconds between requests — don't lower it
```

```bash
apthunt scrape --portal mysite --max-pages 1    # first live run, gently
```

## 5. Etiquette & legality (read this one)

- **robots.txt is enforced** — if the portal disallows the path, apthunt
  skips it. Don't work around that; use the portal's own email alerts.
- Keep `delay` ≥ 6 s and `max_pages` low. One run should look like one
  curious human, not a crawler.
- Many portals prohibit scraping in their Terms of Service. Enabling a
  portal is **your** decision and responsibility, in your jurisdiction.
- Scrape for your personal search. Don't redistribute the data, don't
  build a product on it.
- If a site offers an official API or data feed — use that instead.

## 6. Share it

If you wired up a portal for your city, copy the `[portals.X]` block into a
file under `examples/` (secrets out, `enabled = false`) and open a PR —
the next hunter in your city will start from your 15 minutes instead of
their own. Mention roughly when it last worked; portals drift.
