"""
core/config.py — load and validate config.toml, the single place a user
describes THEIR hunt: city, zones, budget, portals, locale, alerts.

Design notes:
  * TOML, not Python: shared city configs are plain data, safe to copy from
    strangers (no code execution), and they keep comments.
  * Read via stdlib tomllib on Python 3.11+, the tiny `tomli` package on 3.10.
  * Everything has a sane default, so `Config.default()` also powers tests and
    the demo command without any file on disk.
"""

import json
import unicodedata
from dataclasses import dataclass, field, asdict
from pathlib import Path

try:
    import tomllib                       # Python 3.11+
except ModuleNotFoundError:              # Python 3.10 -> pip installs tomli
    import tomli as tomllib


class ConfigError(Exception):
    """Raised with a human-readable, fix-it-yourself message."""


# Portal names shipped in portals/ — anything else in [portals.*] must declare
# a no-code engine. portals/__init__.py asserts its REGISTRY matches this set.
BUILTIN_PORTALS = {"fincaraiz", "ciencuadras", "properati", "metrocuadrado"}
GENERIC_ENGINES = {"next_data", "jsonld", "css"}
OPERATIONS = {"sale", "rent"}


def zone_slug(zone: str, overrides: dict | None = None) -> str:
    """
    'Chicó' -> 'chico', 'Fontibón' -> 'fontibon': lowercase, strip accents,
    spaces to dashes. [filters.zone_slugs] overrides win when a portal's URL
    slug disagrees with the automatic one.
    """
    if overrides and zone in overrides:
        return overrides[zone]
    z = (zone or "").strip().lower()
    z = "".join(c for c in unicodedata.normalize("NFD", z)
                if unicodedata.category(c) != "Mn")
    return z.replace(" ", "-")


# ---------- config sections ----------

@dataclass
class AppCfg:
    name: str = "apthunt"                # viewer brand / page title


@dataclass
class SearchCfg:
    operation: str = "sale"              # sale | rent
    property_types: list = field(default_factory=lambda: ["apartment"])
    city: str = ""                       # appended to Google Maps fallback queries


@dataclass
class FiltersCfg:
    price_min: int = 0
    price_max: int = 0                   # 0 = no cap
    min_bedrooms: int = 0
    min_bathrooms: int = 0
    require_parking: bool = False
    max_age_years: int | None = None     # omit in TOML to ignore building age
    exclude_types: list = field(default_factory=list)
    zones: list = field(default_factory=list)          # display names
    zone_slugs: dict = field(default_factory=dict)     # display -> slug overrides

    def zone_pairs(self) -> list:
        """Unique (display_name, url_slug) pairs, first occurrence wins."""
        seen, out = set(), []
        for z in self.zones:
            slug = zone_slug(z, self.zone_slugs)
            if slug and slug not in seen:
                seen.add(slug)
                out.append((z, slug))
        return out

    def zone_terms(self) -> set:
        """Lowercase substrings that identify a wanted zone in portal text
        (both the display name and the accent-stripped slug)."""
        terms = set()
        for display, slug in self.zone_pairs():
            terms.add(display.strip().lower())
            terms.add(slug.replace("-", " "))
            terms.add(slug)
        return terms


@dataclass
class LocaleCfg:
    language: str = "en"                 # viewer + CLI default: en | es
    currency: str = "USD"
    locale: str = "en-US"                # Intl.NumberFormat locale
    price_shorthand_multiplier: int = 1  # 1_000_000 => typing "650" means 650M
    phone_country_code: str = ""         # prepended to bare mobile numbers


@dataclass
class MapCfg:
    center: list | None = None           # [lat, lng]; omit -> viewer auto-fits
    zoom: int | None = None


@dataclass
class Poi:
    name: str
    lat: float
    lng: float


@dataclass
class NotifyCfg:
    ntfy_topic: str = ""                 # empty = push disabled
    server: str = "https://ntfy.sh"
    notify_on: list = field(default_factory=lambda: ["new", "price_drop"])


@dataclass
class OutputCfg:
    data_dir: str = "data"
    history_keep: int = 60               # snapshots to retain


@dataclass
class PortalSpec:
    """One [portals.X] section, defaults resolved. Builtins only need
    `enabled` (+ city_slug); no-code portals describe the whole adapter."""
    name: str = ""
    enabled: bool = False
    engine: str = "builtin"              # builtin | next_data | jsonld | css
    search_url: str = ""                 # custom portals; {zone} {page} {price_max} ...
    pagination: str = "none"             # none | suffix | param
    page_suffix: str = ""                # e.g. "/pagina{page}"
    page_param: str = ""                 # e.g. "page"
    max_pages: int = 1
    delay: float = 6.0                   # seconds between requests
    fetcher: str = "http"                # http | browser (browser = StealthyFetcher)
    items_path: str = ""                 # next_data: dotted path to the items list
    items: str = ""                      # css: card container selector
    fields: dict = field(default_factory=dict)   # canonical -> dotted path / selector
    url_prefix: str = ""                 # prepended to relative listing links
    city_slug: str = ""                  # builtins: city part of their search URL


@dataclass
class Config:
    app: AppCfg = field(default_factory=AppCfg)
    search: SearchCfg = field(default_factory=SearchCfg)
    filters: FiltersCfg = field(default_factory=FiltersCfg)
    locale: LocaleCfg = field(default_factory=LocaleCfg)
    map: MapCfg = field(default_factory=MapCfg)
    pois: list = field(default_factory=list)
    notify: NotifyCfg = field(default_factory=NotifyCfg)
    output: OutputCfg = field(default_factory=OutputCfg)
    portals: dict = field(default_factory=dict)        # name -> PortalSpec
    tag_presets: dict = field(default_factory=dict)    # tag -> hex color
    base_dir: Path = field(default_factory=Path.cwd)   # config file's folder

    @classmethod
    def default(cls) -> "Config":
        return cls()

    def data_dir(self) -> Path:
        """data/ resolved next to the config file (creates it lazily)."""
        p = Path(self.output.data_dir)
        return p if p.is_absolute() else self.base_dir / p

    def enabled_portals(self) -> list:
        return [s for s in self.portals.values() if s.enabled]


# ---------- loading ----------

def _section(raw: dict, key: str, cls, errors: list):
    """Build a section dataclass from raw[key], ignoring unknown keys but
    reporting them (typos are the #1 config bug)."""
    data = raw.get(key, {}) or {}
    if not isinstance(data, dict):
        errors.append(f"[{key}] must be a table, got {type(data).__name__}")
        return cls()
    known = {f.name for f in cls.__dataclass_fields__.values()} if hasattr(cls, "__dataclass_fields__") else set()
    unknown = set(data) - known
    if unknown:
        errors.append(f"[{key}] unknown key(s): {', '.join(sorted(unknown))}")
    return cls(**{k: v for k, v in data.items() if k in known})


def _parse_portals(raw: dict, errors: list) -> dict:
    portals = {}
    for name, body in (raw.get("portals", {}) or {}).items():
        if not isinstance(body, dict):
            errors.append(f"[portals.{name}] must be a table")
            continue
        known = set(PortalSpec.__dataclass_fields__)
        unknown = set(body) - known
        if unknown:
            errors.append(f"[portals.{name}] unknown key(s): {', '.join(sorted(unknown))}")
        spec = PortalSpec(name=name,
                          **{k: v for k, v in body.items() if k in known and k != "name"})
        if name in BUILTIN_PORTALS:
            spec.engine = "builtin"
        else:
            if spec.engine not in GENERIC_ENGINES:
                errors.append(
                    f"[portals.{name}] is not a built-in portal, so it needs "
                    f"engine = one of {sorted(GENERIC_ENGINES)} (see docs/ADDING_A_SITE.md)")
            if not spec.search_url:
                errors.append(f"[portals.{name}] needs a search_url template")
            elif spec.pagination == "suffix" and "{page}" not in spec.page_suffix:
                errors.append(f"[portals.{name}] pagination='suffix' needs page_suffix containing {{page}}")
            elif spec.pagination == "param" and not spec.page_param:
                errors.append(f"[portals.{name}] pagination='param' needs page_param")
        portals[name] = spec
    return portals


def load_config(path="config.toml") -> Config:
    p = Path(path)
    if not p.exists():
        raise ConfigError(
            f"No config file at {p.resolve()}.\n"
            f"Run `apthunt init` to create one interactively, or copy "
            f"config.example.toml to config.toml and edit it.")
    try:
        with open(p, "rb") as f:
            raw = tomllib.load(f)
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(f"{p}: invalid TOML — {e}") from e

    errors: list = []
    cfg = Config(
        app=_section(raw, "app", AppCfg, errors),
        search=_section(raw, "search", SearchCfg, errors),
        filters=_section(raw, "filters", FiltersCfg, errors),
        locale=_section(raw, "locale", LocaleCfg, errors),
        map=_section(raw, "map", MapCfg, errors),
        notify=_section(raw, "notify", NotifyCfg, errors),
        output=_section(raw, "output", OutputCfg, errors),
        portals=_parse_portals(raw, errors),
        tag_presets=(raw.get("tags", {}) or {}).get("presets", {}) or {},
        base_dir=p.resolve().parent,
    )

    for i, poi in enumerate(raw.get("pois", []) or []):
        try:
            cfg.pois.append(Poi(name=str(poi["name"]),
                                lat=float(poi["lat"]), lng=float(poi["lng"])))
        except (KeyError, TypeError, ValueError):
            errors.append(f"[[pois]] entry #{i + 1} needs name, lat and lng")

    if cfg.search.operation not in OPERATIONS:
        errors.append(f"[search] operation must be one of {sorted(OPERATIONS)}, "
                      f"got {cfg.search.operation!r}")
    if cfg.map.center is not None and (
            not isinstance(cfg.map.center, list) or len(cfg.map.center) != 2):
        errors.append("[map] center must be [lat, lng]")
    bad_events = set(cfg.notify.notify_on) - {"new", "price_drop", "removed"}
    if bad_events:
        errors.append(f"[notify] notify_on has unknown event(s): {sorted(bad_events)}")
    for spec in cfg.portals.values():
        if spec.fetcher not in ("http", "browser"):
            errors.append(f"[portals.{spec.name}] fetcher must be http or browser")
        if spec.pagination not in ("none", "suffix", "param"):
            errors.append(f"[portals.{spec.name}] pagination must be none, suffix or param")
        if spec.enabled and "{price_max}" in spec.search_url and not cfg.filters.price_max:
            errors.append(f"[portals.{spec.name}] search_url uses {{price_max}} "
                          f"but [filters] price_max is 0 (no cap) — set a budget")
    if cfg.locale.language not in ("en", "es"):
        errors.append(f"[locale] language must be en or es, got {cfg.locale.language!r}")

    if errors:
        raise ConfigError(f"{p} has problems:\n  - " + "\n  - ".join(errors))
    return cfg


# ---------- viewer handoff ----------

def write_viewer_config(cfg: Config, path=None) -> Path:
    """Everything the standalone viewer needs, as data/viewer_config.json.
    Regenerated by scrape/init/migrate so the HTML never hardcodes a city."""
    out = Path(path) if path else cfg.data_dir() / "viewer_config.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "app_name": cfg.app.name,
        "city": cfg.search.city,
        "operation": cfg.search.operation,
        "language": cfg.locale.language,
        "currency": cfg.locale.currency,
        "locale": cfg.locale.locale,
        "shorthand_multiplier": cfg.locale.price_shorthand_multiplier,
        "map_center": cfg.map.center,
        "map_zoom": cfg.map.zoom,
        "pois": [asdict(p) for p in cfg.pois],
        "preset_tags": cfg.tag_presets or None,
    }
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    return out
