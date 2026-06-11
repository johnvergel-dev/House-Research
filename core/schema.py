"""
Canonical schema for the home-hunting pipeline.

Every scraper produces messy, source-specific dicts. The normalizer maps them
ALL onto these columns, so the viewer only ever sees one consistent format.

Two acquisition tracks share these columns:
  * listed   -> a home actively listed on a portal / social media.
  * prospect -> a building you like that is NOT listed; you contact the
                doorman/administrator to ask whether an owner would sell/rent
                (cold outreach).

Keep this file as the single source of truth. If you add a column here,
add it to normalize.py and viewer.html too.
"""

import hashlib
from urllib.parse import quote_plus, urlparse, urlunparse, parse_qsl, urlencode

# The canonical column order written to listings.csv
FIELDS = [
    "id",             # stable hash, used for dedup + status tracking (see listing_id)
    "source",         # portal name | facebook | walk_in | manual | ...
    "source_url",     # link back to the original page (for photos / full detail)
    "title",          # short headline
    "zone",           # broad area, e.g. "Chapinero" (used for the main filter)
    "neighborhood",   # finer neighborhood, e.g. "La Soledad"
    "address",        # street address if known
    "price",          # asking price (sale total or monthly rent), integer in your currency
    "price_per_m2",   # computed = round(price / area_m2); "" if either is missing
    "monthly_fee",    # HOA / administración / service charge, integer (0 if unknown)
    "bedrooms",       # integer
    "bathrooms",      # integer
    "area_m2",        # integer
    "stratum",        # optional socioeconomic stratum (1-6 in Colombia); 0/"" elsewhere
    "parking",        # 1 / 0
    "age_years",      # building age in years ("" if unknown) — filterable
    "operation",      # sale | rent
    "acquisition_type",  # listed | prospect
    "seller_status",     # unknown | to_contact | open_to_sell | not_selling | negotiating
    "contact_name",
    "contact_phone",  # digits, with country code if known
    "lat",            # float or "" if unknown
    "lng",            # float or "" if unknown
    "maps_url",       # auto-generated
    "streetview_url", # auto-generated
    "image_url",      # a thumbnail if the source gave one
    "date_found",     # ISO date
    "status",         # new | to_visit | visited | offer | discarded  (edited in the viewer)
    "notes",
    "tags",           # comma-separated labels you assign in the viewer
]

# Query params that are tracking noise, never listing identity.
_TRACKING_PARAMS = {"fbclid", "gclid", "msclkid", "mc_cid", "mc_eid"}


def _is_tracking_param(key: str) -> bool:
    k = key.lower()
    return k.startswith("utm_") or k in _TRACKING_PARAMS


def canonical_url(url: str) -> str:
    """
    Normalize a listing URL so the same listing always hashes to the same id:
    lowercase scheme/host, drop the #fragment and tracking params, strip a
    trailing slash. Meaningful query params (listing ids etc.) are kept.
    """
    try:
        p = urlparse((url or "").strip())
    except ValueError:
        return (url or "").strip()
    query = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True)
             if not _is_tracking_param(k)]
    return urlunparse((
        (p.scheme or "https").lower(),
        p.netloc.lower(),
        p.path.rstrip("/") or "/",
        p.params,
        urlencode(query),
        "",                                       # fragment dropped
    ))


def listing_id(row: dict) -> str:
    """
    Stable 12-char id for dedup + status tracking across re-scrapes.

    Primary: hash of the canonical listing URL — survives price changes, so the
    history differ can detect price drops on the same listing.
    Fallback (manual entries / prospects without a URL): hash of
    zone|address|area|bedrooms. Price is deliberately NOT part of identity.
    """
    url = str(row.get("source_url") or "").strip()
    if url:
        key = canonical_url(url)
    else:
        key = (f"{row.get('zone', '')}|{row.get('address', '')}|"
               f"{row.get('area_m2', '')}|{row.get('bedrooms', '')}").lower()
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]


def build_maps_url(address: str, zone: str, city: str = "", lat=None, lng=None) -> str:
    """Prefer coordinates; fall back to a text search (address, zone, city)."""
    if lat not in (None, "") and lng not in (None, ""):
        return f"https://www.google.com/maps/search/?api=1&query={lat},{lng}"
    query = ", ".join(p for p in [address, zone, city] if p)
    return f"https://www.google.com/maps/search/?api=1&query={quote_plus(query)}"


def build_streetview_url(address: str, zone: str, city: str = "", lat=None, lng=None) -> str:
    """
    Coordinates give a real Street View pano. Without them we open a map search
    so you can drop the pegman yourself.
    """
    if lat not in (None, "") and lng not in (None, ""):
        return (f"https://www.google.com/maps/@?api=1&map_action=pano"
                f"&viewpoint={lat},{lng}")
    query = ", ".join(p for p in [address, zone, city] if p)
    return f"https://www.google.com/maps/search/?api=1&query={quote_plus(query)}"
