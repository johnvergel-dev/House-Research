"""
core/history.py — snapshots of every scrape + the diff between them.

After each successful scrape:
  * data/listings.csv      is replaced with the current state
  * data/history/{stamp}.csv.gz   keeps a compressed snapshot (pruned to
                                  [output] history_keep)
  * data/changes.json      records what changed vs the previous state:
                           new ids, removed rows, price changes

The diff is what powers the viewer's price-drop badges, the "Removed" list,
and the ntfy push. Identity is the listing id (URL hash), which is price-free
by design — see core/schema.listing_id.
"""

import csv
import gzip
import json
import shutil
from datetime import datetime
from pathlib import Path

from core.schema import FIELDS


def read_csv(path) -> list:
    p = Path(path)
    if not p.exists():
        return []
    opener = gzip.open if p.suffix == ".gz" else open
    with opener(p, "rt", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _price(row) -> int:
    try:
        return int(float(row.get("price") or row.get("price_cop") or 0))
    except (TypeError, ValueError):
        return 0


def diff(prev_rows: list, new_rows: list) -> dict:
    """Compare two row lists by id. Returns the changes.json payload."""
    prev = {r["id"]: r for r in prev_rows if r.get("id")}
    cur = {r["id"]: r for r in new_rows if r.get("id")}

    new_ids = [i for i in cur if i not in prev]
    removed = [{"id": i,
                "title": prev[i].get("title", ""),
                "price": _price(prev[i]),
                "zone": prev[i].get("zone", ""),
                "source_url": prev[i].get("source_url", "")}
               for i in prev if i not in cur]

    price_changes = []
    for i in cur:
        if i not in prev:
            continue
        old, new = _price(prev[i]), _price(cur[i])
        if old and new and old != new:
            price_changes.append({
                "id": i, "old": old, "new": new,
                "pct": round((new - old) / old * 100, 1),
            })

    return {
        "generated": datetime.now().isoformat(timespec="seconds"),
        "first_run": not prev_rows,
        "previous_count": len(prev_rows),
        "current_count": len(new_rows),
        "new": new_ids,
        "removed": removed,
        "price_changes": price_changes,
    }


def snapshot(csv_path, history_dir, stamp: str = None) -> Path:
    """Gzip a copy of csv_path into history_dir/{stamp}.csv.gz."""
    d = Path(history_dir)
    d.mkdir(parents=True, exist_ok=True)
    stamp = stamp or datetime.now().strftime("%Y%m%d-%H%M%S")
    out = d / f"{stamp}.csv.gz"
    n = 2
    while out.exists():                              # same-second scrapes
        out = d / f"{stamp}-{n}.csv.gz"
        n += 1
    with open(csv_path, "rb") as src, gzip.open(out, "wb") as dst:
        shutil.copyfileobj(src, dst)
    return out


def prune(history_dir, keep: int):
    """Delete all but the newest `keep` snapshots."""
    snaps = sorted(Path(history_dir).glob("*.csv.gz"))
    for old in snaps[:-keep] if keep > 0 else []:
        old.unlink(missing_ok=True)


def commit(rows: list, cfg) -> dict:
    """Diff against the current listings.csv, then persist everything.
    Returns the changes dict (already written to data/changes.json)."""
    from core.normalize import write_csv               # avoid an import cycle

    data = cfg.data_dir()
    listings = data / "listings.csv"
    prev_rows = read_csv(listings)

    changes = diff(prev_rows, rows)
    write_csv(rows, listings)
    snapshot(listings, data / "history")
    prune(data / "history", cfg.output.history_keep)

    (data / "changes.json").write_text(
        json.dumps(changes, ensure_ascii=False, indent=2), encoding="utf-8")
    return changes


def summarize(changes: dict, rows_by_id: dict = None, lang: str = "en") -> str:
    """One-paragraph human summary for the terminal."""
    if changes.get("first_run"):
        return ("Primera corrida: linea base de {} avisos guardada."
                if lang == "es" else
                "First run: baseline of {} listings saved.").format(changes["current_count"])
    n, r, p = len(changes["new"]), len(changes["removed"]), len(changes["price_changes"])
    drops = sum(1 for c in changes["price_changes"] if c["new"] < c["old"])
    if lang == "es":
        return (f"{n} nuevos, {r} retirados, {p} cambios de precio "
                f"({drops} bajaron) — total {changes['current_count']}")
    return (f"{n} new, {r} removed, {p} price changes "
            f"({drops} drops) — total {changes['current_count']}")
