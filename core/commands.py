"""
core/commands.py — implementations behind every apthunt subcommand.

apthunt.py (argparse) stays a thin dispatcher; the real work and all the
printing live here. Functions return process exit codes (0 = ok).
"""

import csv
import json
import secrets
import shutil
import sys
from datetime import date
from pathlib import Path

from core import history, notify
from core.config import (Config, ConfigError, load_config, write_viewer_config,
                         BUILTIN_PORTALS, PortalSpec)
from core.i18n import t
from core.normalize import normalize_all, write_csv
from core.schema import FIELDS

REPO_DIR = Path(__file__).resolve().parent.parent

# Columns of data/manual.csv (loose keys normalize.py understands).
MANUAL_FIELDS = ["source", "source_url", "title", "zone", "neighborhood",
                 "address", "price", "monthly_fee", "bedrooms", "bathrooms",
                 "area_m2", "stratum", "parking", "age_years",
                 "acquisition_type", "contact_name", "contact_phone",
                 "lat", "lng", "image_url", "date_found", "notes", "tags"]


def _load(args) -> Config:
    return load_config(args.config)


def _read_manual(cfg: Config) -> list:
    path = cfg.data_dir() / "manual.csv"
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        rows = [dict(r) for r in csv.DictReader(f)]
    if rows:
        print(f"  + {len(rows)} manual entries from {path}")
    return rows


def _ensure_viewer(msgs: dict):
    """Drop a copy of viewer.html next to the user's data when they run
    apthunt outside a clone (it's a single self-contained file)."""
    if not (Path.cwd() / "viewer.html").exists() and (REPO_DIR / "viewer.html").exists():
        shutil.copy2(REPO_DIR / "viewer.html", Path.cwd() / "viewer.html")
        print(msgs["wiz_viewer_copied"])


def _update_id_migration(cfg: Config, merged_ids: dict):
    """Keep data/id_migration.json cumulative: every id that ever vanished in
    a merge maps to its survivor, so the viewer can re-attach saved edits."""
    merged_ids = {k: v for k, v in merged_ids.items() if k != v}
    if not merged_ids:
        return
    path = cfg.data_dir() / "id_migration.json"
    payload = {"created": date.today().isoformat(), "map": {}}
    if path.exists():
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    payload.setdefault("map", {}).update(merged_ids)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                    encoding="utf-8")


# ======================================================================
# scrape
# ======================================================================

def cmd_scrape(args) -> int:
    cfg = _load(args)
    msgs = t(cfg.locale.language)
    from portals import resolve_portals          # imports stay light until needed

    portals = resolve_portals(cfg, only=args.portal)
    if not portals:
        print(msgs["scrape_none"])
        return 1

    raw = []
    for p in portals:
        print(f"Scraping {p.name} ...")
        try:
            raw += p.run(max_pages=args.max_pages, zone=args.zone,
                         dump_dir=args.dump_html)
        except Exception as e:                   # one portal failing must not kill the run
            print(f"  {p.name} crashed: {e}")
    raw += _read_manual(cfg)

    rows, merged_ids = normalize_all(raw, cfg)
    print(f"Scrape yielded {len(rows)} listings that passed all filters")
    if not rows:
        print(msgs["scrape_zero"])
        return 1

    changes = history.commit(rows, cfg)
    _update_id_migration(cfg, merged_ids)
    write_viewer_config(cfg)

    print("  " + history.summarize(changes, lang=cfg.locale.language))
    rows_by_id = {r["id"]: r for r in rows}
    if notify.send_changes(cfg, changes, rows_by_id):
        print("  ntfy push sent")
    return 0


# ======================================================================
# serve
# ======================================================================

def cmd_serve(args) -> int:
    import http.server
    import webbrowser

    # Port 8000 is the default on purpose: the browser's localStorage (your
    # statuses/notes/tags) is keyed to the origin, so changing ports "loses" it.
    root = Path.cwd()
    lang = "en"
    try:
        cfg = _load(args)
        lang = cfg.locale.language
    except ConfigError:
        cfg = None
    msgs = t(lang)

    if not (root / "viewer.html").exists():
        print(msgs["serve_no_viewer"].format(root))
        return 1

    handler = lambda *a, **kw: http.server.SimpleHTTPRequestHandler(
        *a, directory=str(root), **kw)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    url = f"http://localhost:{args.port}/viewer.html"
    print(msgs["serve_hint"].format(root, args.port))
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nbye")
    return 0


# ======================================================================
# init (interactive wizard)
# ======================================================================

def _ask(prompt: str, default: str = "") -> str:
    suffix = f" [{default}]" if default != "" else ""
    val = input(f"{prompt}{suffix}: ").strip()
    return val if val else default


def _ask_int(prompt: str, default) -> int:
    while True:
        v = _ask(prompt, str(default) if default is not None else "")
        if v == "":
            return None
        try:
            return int(v.replace(".", "").replace(",", "").replace("_", ""))
        except ValueError:
            print("  ?")


def _ask_bool(prompt: str, default: bool) -> bool:
    v = _ask(prompt, "y" if default else "n").lower()
    return v in ("y", "s", "si", "sí", "yes", "true", "1")


def _toml_str(s: str) -> str:
    return json.dumps(str(s), ensure_ascii=False)


CURRENCY_PRESETS = {
    "1": ("COP", "es-CO", 1_000_000, "57"),
    "2": ("USD", "en-US", 1, "1"),
    "3": ("EUR", "es-ES", 1, ""),
    "4": ("MXN", "es-MX", 1_000_000, "52"),
}


def cmd_init(args) -> int:
    target = Path(args.config)
    lang = ""
    while lang not in ("1", "2"):
        lang = input("Language / Idioma:  1) English  2) Español : ").strip()
    lang = "en" if lang == "1" else "es"
    msgs = t(lang)

    if target.exists() and not args.force:
        print(msgs["wiz_exists"].format(target))
        return 1

    print("\n" + msgs["wiz_welcome"] + "\n")
    city = _ask(msgs["wiz_city"], "Bogotá, Colombia" if lang == "es" else "")
    operation = "rent" if _ask(msgs["wiz_operation"], "1") == "2" else "sale"
    ptype = _ask(msgs["wiz_ptype"], "apartamento" if lang == "es" else "apartment")

    cur = _ask(msgs["wiz_currency"], "1" if lang == "es" else "2")
    if cur in CURRENCY_PRESETS:
        currency, locale, multiplier, phone_cc = CURRENCY_PRESETS[cur]
    else:
        currency = _ask(msgs["wiz_currency_code"], "USD").upper()
        locale = _ask(msgs["wiz_locale"], "en-US")
        multiplier = 1_000_000 if _ask(msgs["wiz_multiplier"], "2") == "1" else 1
        phone_cc = _ask(msgs["wiz_phone_cc"], "")

    price_max = _ask_int(msgs["wiz_price_max"], None) or 0
    beds = _ask_int(msgs["wiz_beds"], 0) or 0
    baths = _ask_int(msgs["wiz_baths"], 0) or 0
    parking = _ask_bool(msgs["wiz_parking"], False)
    max_age = _ask_int(msgs["wiz_age"], None)
    zones = [z.strip() for z in _ask(msgs["wiz_zones"], "").split(",") if z.strip()]

    looks_co = any(x in city.lower() for x in ("colombia", "bogot"))
    builtins_on = _ask_bool(msgs["wiz_builtins"], looks_co)
    fr_slug = cc_slug = "bogota"
    prop_slug = "bogota-d-c-colombia"
    if builtins_on:
        fr_slug = _ask(msgs["wiz_city_slug"].format("FincaRaíz"), "bogota")
        cc_slug = _ask(msgs["wiz_city_slug"].format("Ciencuadras"), fr_slug)
        prop_slug = _ask(msgs["wiz_city_slug"].format("Properati"), "bogota-d-c-colombia")
    else:
        print(msgs["wiz_builtins_no"])

    pois = []
    while True:
        name = _ask(msgs["wiz_poi"], "")
        if not name:
            break
        try:
            lat = float(_ask(msgs["wiz_poi_lat"].format(name), ""))
            lng = float(_ask(msgs["wiz_poi_lng"].format(name), ""))
        except ValueError:
            print("  ?")
            continue
        pois.append((name, lat, lng))

    suggestion = f"apthunt-{secrets.token_hex(3)}"
    ntfy = _ask(msgs["wiz_ntfy"].format(suggestion), "")

    lines = [
        "# apthunt config — generated by `apthunt init`. Every key: docs/CONFIG.md",
        "",
        "[app]",
        f'name = "apthunt"',
        "",
        "[search]",
        f'operation = "{operation}"',
        f"property_types = [{_toml_str(ptype)}]",
        f"city = {_toml_str(city)}",
        "",
        "[filters]",
        "price_min = 0",
        f"price_max = {price_max}" + ("" if price_max else "      # 0 = no cap"),
        f"min_bedrooms = {beds}",
        f"min_bathrooms = {baths}",
        f"require_parking = {'true' if parking else 'false'}",
    ]
    if max_age is not None:
        lines.append(f"max_age_years = {max_age}")
    lines += [
        'exclude_types = ["casa", "house", "lote", "local", "oficina"]',
        "zones = [" + ", ".join(_toml_str(z) for z in zones) + "]",
        "",
        "[locale]",
        f'language = "{lang}"',
        f'currency = "{currency}"',
        f'locale = "{locale}"',
        f"price_shorthand_multiplier = {multiplier}",
        f"phone_country_code = {_toml_str(phone_cc)}",
    ]
    for name, lat, lng in pois:
        lines += ["", "[[pois]]", f"name = {_toml_str(name)}",
                  f"lat = {lat}", f"lng = {lng}"]
    lines += [
        "",
        "[notify]",
        f"ntfy_topic = {_toml_str(ntfy)}",
        'server = "https://ntfy.sh"',
        'notify_on = ["new", "price_drop"]',
        "",
        "[output]",
        'data_dir = "data"',
        "history_keep = 60",
        "",
        "[portals.fincaraiz]",
        f"enabled = {'true' if builtins_on else 'false'}",
        f"city_slug = {_toml_str(fr_slug)}",
        "max_pages = 3",
        "delay = 6",
        "",
        "[portals.ciencuadras]",
        f"enabled = {'true' if builtins_on else 'false'}",
        f"city_slug = {_toml_str(cc_slug)}",
        "delay = 6",
        "",
        "[portals.properati]",
        f"enabled = {'true' if builtins_on else 'false'}",
        f"city_slug = {_toml_str(prop_slug)}",
        "delay = 6",
        "",
        "[portals.metrocuadrado]",
        "enabled = false      # experimental",
        "",
        "# Add any other site without code — copy a template from examples/",
        "# and read docs/ADDING_A_SITE.md" + (".es.md" if lang == "es" else ""),
        "",
    ]
    target.write_text("\n".join(lines), encoding="utf-8")

    cfg = load_config(target)                      # validates what we just wrote
    cfg.data_dir().mkdir(parents=True, exist_ok=True)
    write_viewer_config(cfg)
    _ensure_viewer(msgs)
    print(msgs["wiz_done"].format(target))
    return 0


# ======================================================================
# add (manual / prospect entry)
# ======================================================================

def cmd_add(args) -> int:
    cfg = _load(args)
    msgs = t(cfg.locale.language)

    prospect = _ask_bool(msgs["add_prospect"], False)
    row = {
        "source": "walk_in" if prospect else "manual",
        "source_url": "" if prospect else _ask(msgs["add_url"], ""),
        "title": _ask(msgs["add_title"], ""),
        "zone": _ask(msgs["add_zone"], ""),
        "address": _ask(msgs["add_address"], ""),
        "price": _ask(msgs["add_price"], ""),
        "bedrooms": _ask(msgs["add_beds"], ""),
        "bathrooms": _ask(msgs["add_baths"], ""),
        "area_m2": _ask(msgs["add_area"], ""),
        "contact_phone": _ask(msgs["add_phone"], ""),
        "notes": _ask(msgs["add_notes"], ""),
        "acquisition_type": "prospect" if prospect else "listed",
        "date_found": date.today().isoformat(),
    }
    path = cfg.data_dir() / "manual.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    new_file = not path.exists()
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=MANUAL_FIELDS, extrasaction="ignore")
        if new_file:
            w.writeheader()
        w.writerow({k: row.get(k, "") for k in MANUAL_FIELDS})
    print(msgs["add_done"].format(path))
    return 0


# ======================================================================
# test-adapter (offline parser check)
# ======================================================================

def cmd_test_adapter(args) -> int:
    cfg = _load(args)
    from portals import REGISTRY
    from portals.generic import GenericPortal
    from core.filters import passes_quick_filter, passes_detail_filter

    spec = cfg.portals.get(args.portal)
    if spec is None:
        if args.portal in BUILTIN_PORTALS:
            spec = PortalSpec(name=args.portal, enabled=True)
        else:
            print(f"No [portals.{args.portal}] section in {args.config}.")
            return 1
    portal = REGISTRY.get(args.portal, GenericPortal)(spec, cfg)

    if args.source.startswith(("http://", "https://")):
        from core import fetch
        html = fetch.fetch_html(args.source)
        if not html:
            return 1
    else:
        html = Path(args.source).read_text(encoding="utf-8")

    zone = args.zone or (cfg.filters.zones[0] if cfg.filters.zones else "")
    items = portal.parse(html, zone)
    survivors = [it for it in items
                 if passes_quick_filter(it, cfg.filters)
                 and passes_detail_filter(it, cfg.filters)]
    rows, _ = normalize_all(survivors, cfg)

    print(f"[{args.portal}] parsed {len(items)} listings, "
          f"{len(survivors)} passed filters, {len(rows)} after dedupe\n")
    for r in rows[:5]:
        print(f"  {r['title'][:38]:38}  {str(r['price'] or '-'):>12}  "
              f"{str(r['price_per_m2'] or '-'):>9}/m2  "
              f"{r['bedrooms']}bd/{r['bathrooms']}ba  {r['zone']}")
    if rows:
        print("\n  field coverage (non-empty), key fields:")
        for k in ["title", "price", "area_m2", "bedrooms", "bathrooms",
                  "stratum", "age_years", "lat", "lng", "image_url", "source_url"]:
            n = sum(1 for r in rows if r.get(k) not in ("", 0, None))
            bar = "#" * round(20 * n / len(rows))
            print(f"    {k:12} {bar:20} {n}/{len(rows)}")
    return 0


# ======================================================================
# demo
# ======================================================================

def cmd_demo(args) -> int:
    try:
        cfg = _load(args)
    except ConfigError:
        cfg = Config.default()
        cfg.search.city = "Bogotá, Colombia"
        cfg.search.operation = "sale"
        cfg.locale.language, cfg.locale.currency = "es", "COP"
        cfg.locale.locale, cfg.locale.price_shorthand_multiplier = "es-CO", 1_000_000
    msgs = t(cfg.locale.language)

    out = cfg.data_dir() / "listings.csv"
    if out.exists() and not args.force:
        print(msgs["demo_exists"].format(out))
        return 1

    rows, _ = normalize_all(_demo_raw(), cfg)
    write_csv(rows, out)
    write_viewer_config(cfg)
    _ensure_viewer(msgs)
    print(msgs["demo_done"])
    return 0


def _demo_raw() -> list:
    """Sample data so the viewer works straight after cloning. Bogotá-flavored
    (it is the project's worked example) but harmless anywhere."""
    demo = [
        {"source": "fincaraiz", "url": "https://www.fincaraiz.com.co/v1",
         "title": "Apartamento remodelado cerca al Parque", "zona": "Chapinero",
         "barrio": "La Soledad", "direccion": "Cra 24 # 39-45", "precio": "$560.000.000",
         "administracion": "$320.000", "habitaciones": "2", "banos": "2", "m2": "68",
         "estrato": 4, "parqueadero": "si", "antiguedad": "12 años", "telefono": "301 234 5678",
         "image": "https://picsum.photos/seed/1/400/260", "lat": 4.6312, "lng": -74.0712},
        {"source": "metrocuadrado", "url": "https://www.metrocuadrado.com/v2",
         "title": "Apartamento amplio en Galerías", "zona": "Teusaquillo",
         "barrio": "Galerías", "direccion": "Calle 53 # 24-10", "precio": "$480.000.000",
         "administracion": "$290.000", "habitaciones": "2", "banos": "2", "m2": "75",
         "estrato": 4, "parqueadero": "no", "antiguedad": "2001", "telefono": "310 999 8877",
         "image": "https://picsum.photos/seed/2/400/260", "lat": 4.6385, "lng": -74.0782},
        {"source": "ciencuadras", "url": "https://www.ciencuadras.com/v3",
         "title": "Amplio 3 alcobas con vista", "zona": "Chicó", "barrio": "Chicó Norte",
         "direccion": "Cra 13 # 93-20", "precio": "$1.250.000.000", "administracion": "$780.000",
         "habitaciones": "3", "banos": "3", "m2": "120", "estrato": 6, "parqueadero": "si",
         "antiguedad": "8 años", "telefono": "315 555 1234",
         "image": "https://picsum.photos/seed/3/400/260", "lat": 4.6762, "lng": -74.048},
        {"source": "fincaraiz", "url": "https://www.fincaraiz.com.co/v4",
         "title": "Acogedor en Cedritos", "zona": "Usaquén", "barrio": "Cedritos",
         "direccion": "Calle 140 # 12-30", "precio": "$430.000.000", "administracion": "$250.000",
         "habitaciones": "2", "banos": "2", "m2": "72", "estrato": 4, "parqueadero": "si",
         "antiguedad": "18 años", "telefono": "300 111 2233",
         "image": "https://picsum.photos/seed/4/400/260", "lat": 4.728, "lng": -74.036},
        {"source": "manual", "url": "https://www.olx.example/v7",
         "title": "Para remodelar en La Magdalena", "zona": "Teusaquillo",
         "barrio": "La Magdalena", "direccion": "Calle 39 # 19-25", "precio": "$360.000.000",
         "administracion": "$220.000", "habitaciones": "2", "banos": "1", "m2": "58",
         "estrato": 4, "parqueadero": "no", "antiguedad": "35 años", "telefono": "313 444 5566",
         "image": "https://picsum.photos/seed/10/400/260", "lat": 4.628, "lng": -74.075},
        {"source": "walk_in", "acquisition_type": "prospect",
         "title": "Edificio Quinta Camacho (portería)", "zona": "Chapinero",
         "barrio": "Quinta Camacho", "direccion": "Cra 9 # 71-22", "habitaciones": "2",
         "banos": "2", "m2": "80", "estrato": 5, "parqueadero": "si", "antiguedad": "28 años",
         "telefono": "+57 601 444 5566", "lat": 4.6499, "lng": -74.0615,
         "notas": "No está listado. Llamar a portería L-V para preguntar si algún propietario vende."},
        {"source": "walk_in", "acquisition_type": "prospect",
         "title": "Conjunto Parque de la 93 (portería)", "zona": "Chicó",
         "barrio": "Chicó Norte", "direccion": "Cra 14 # 93-50", "habitaciones": "3",
         "banos": "3", "m2": "110", "estrato": 6, "parqueadero": "si", "antiguedad": "20 años",
         "telefono": "+57 601 777 8899", "lat": 4.6768, "lng": -74.0485,
         "notas": "Edificio que me gusta; preguntar en administración por propietarios interesados."},
    ]
    for r in demo:
        r.setdefault("date_found", "2026-06-07")
    return demo


# ======================================================================
# diff
# ======================================================================

def _resolve_snapshot(cfg, token: str) -> Path:
    hist = sorted((cfg.data_dir() / "history").glob("*.csv.gz"))
    if not hist:
        raise FileNotFoundError("no snapshots in data/history yet")
    if token == "latest":
        return hist[-1]
    if token == "previous":
        return hist[-2] if len(hist) > 1 else hist[-1]
    p = cfg.data_dir() / "history" / token
    if not p.exists():
        raise FileNotFoundError(f"{p} not found; snapshots: "
                                + ", ".join(h.name for h in hist[-5:]))
    return p


def _print_changes(changes: dict, rows_by_id: dict):
    print(f"new: {len(changes['new'])}   removed: {len(changes['removed'])}   "
          f"price changes: {len(changes['price_changes'])}")
    for c in sorted(changes["price_changes"], key=lambda c: c["pct"]):
        row = rows_by_id.get(c["id"], {})
        arrow = "v" if c["new"] < c["old"] else "^"
        print(f"  {arrow} {c['pct']:+.1f}%  {c['old']:,} -> {c['new']:,}  "
              f"{row.get('title', c['id'])[:48]} ({row.get('zone', '')})")
    for i in changes["new"][:15]:
        row = rows_by_id.get(i, {})
        print(f"  + {str(row.get('price') or '-'):>12}  {row.get('title', i)[:48]} "
              f"({row.get('zone', '')})")
    if len(changes["new"]) > 15:
        print(f"  + ... {len(changes['new']) - 15} more new")
    for r in changes["removed"][:10]:
        print(f"  - {r.get('title', r['id'])[:48]} ({r.get('zone', '')})")
    if len(changes["removed"]) > 10:
        print(f"  - ... {len(changes['removed']) - 10} more removed")


def cmd_diff(args) -> int:
    cfg = _load(args)
    if args.a and args.b:
        try:
            prev = history.read_csv(_resolve_snapshot(cfg, args.a))
            cur = history.read_csv(_resolve_snapshot(cfg, args.b))
        except FileNotFoundError as e:
            print(e)
            return 1
        changes = history.diff(prev, cur)
        rows_by_id = {r["id"]: r for r in cur}
    else:
        path = cfg.data_dir() / "changes.json"
        if not path.exists():
            print(f"No {path} yet — run a scrape first.")
            return 1
        changes = json.loads(path.read_text(encoding="utf-8"))
        rows_by_id = {r["id"]: r for r in history.read_csv(cfg.data_dir() / "listings.csv")}
    print(history.summarize(changes, lang=cfg.locale.language))
    _print_changes(changes, rows_by_id)
    return 0


# ======================================================================
# notify-test / migrate
# ======================================================================

def cmd_notify_test(args) -> int:
    cfg = _load(args)
    msgs = t(cfg.locale.language)
    if not cfg.notify.ntfy_topic:
        print(msgs["notify_off"])
        return 1
    ok = notify.send(cfg, f"{cfg.app.name}: test",
                     "If you can read this, scrape alerts will reach you. \U0001F3E0")
    print(msgs["notify_ok"].format(cfg.notify.ntfy_topic) if ok else msgs["notify_fail"])
    return 0 if ok else 1


def cmd_migrate_v1(args) -> int:
    from core.migrate_v1 import migrate
    return migrate(args)
