"""
Canonical schema for the apartment-BUYING pipeline.

Every scraper produces messy, source-specific dicts. The normalizer maps them
ALL onto these columns, so the viewer only ever sees one consistent format.

Two acquisition tracks share these columns:
  * for_sale -> an apartment actively listed for sale on a portal / social media.
  * prospect -> a building we like that is NOT listed; we call the portería/admin
                to ask whether an owner is open to selling (cold outreach).

Keep this file as the single source of truth. If you add a column here,
add it to normalize.py and viewer.html too.
"""

from urllib.parse import quote_plus

# The canonical column order written to listings.csv
FIELDS = [
    "id",             # stable hash, used for dedup + status tracking
    "source",         # fincaraiz | metrocuadrado | ciencuadras | olx | facebook | walk_in | ...
    "source_url",     # link back to the original page (for photos / full detail)
    "title",          # short headline
    "zone",           # broad area, e.g. "Chapinero" (used for the main filter)
    "neighborhood",   # finer barrio, e.g. "La Soledad"
    "address",        # street address if known
    "price_cop",      # asking SALE price, integer COP ("" when a prospect has no price yet)
    "price_per_m2",   # computed = round(price_cop / area_m2); "" if either is missing
    "admin_cop",      # monthly administration fee, integer COP (0 if unknown/included)
    "bedrooms",       # integer
    "bathrooms",      # integer
    "area_m2",        # integer
    "estrato",        # 1-6, affects utility cost
    "parking",        # 1 / 0
    "age_years",      # building antigüedad in years ("" if unknown) — we filter on this
    "acquisition_type",  # for_sale | prospect
    "seller_status",     # unknown | to_contact | open_to_sell | not_selling | negotiating
    "contact_name",
    "contact_phone",  # digits, with country code if known
    "lat",            # float or "" if unknown
    "lng",            # float or "" if unknown
    "maps_url",       # auto-generated
    "streetview_url", # auto-generated
    "image_url",      # a thumbnail if the source gave one
    "date_found",     # ISO date
    "status",         # new | to_visit | visited | offer | discarded  (you edit this in the viewer)
    "notes",
    "tags",           # comma-separated labels you assign in the viewer (auto-colored, filterable)
]


def build_maps_url(address: str, zone: str, lat=None, lng=None) -> str:
    """Prefer coordinates; fall back to a text search."""
    if lat not in (None, "") and lng not in (None, ""):
        return f"https://www.google.com/maps/search/?api=1&query={lat},{lng}"
    query = ", ".join(p for p in [address, zone, "Bogotá, Colombia"] if p)
    return f"https://www.google.com/maps/search/?api=1&query={quote_plus(query)}"


def build_streetview_url(address: str, zone: str, lat=None, lng=None) -> str:
    """
    Coordinates give a real Street View pano. Without them we open a map search
    so you can drop the pegman yourself.
    """
    if lat not in (None, "") and lng not in (None, ""):
        return (f"https://www.google.com/maps/@?api=1&map_action=pano"
                f"&viewpoint={lat},{lng}")
    query = ", ".join(p for p in [address, zone, "Bogotá, Colombia"] if p)
    return f"https://www.google.com/maps/search/?api=1&query={quote_plus(query)}"
