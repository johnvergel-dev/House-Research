"""
core/notify.py — free push alerts via https://ntfy.sh (no signup, no key).

Enable by setting [notify] ntfy_topic in config.toml and installing the ntfy
app (or opening https://ntfy.sh/YOUR-TOPIC in any browser). The topic name is
the only secret: pick something long and random — anyone who knows it can
read your alerts. `apthunt notify-test` verifies the pipe end to end.

Plain stdlib urllib; nothing is sent unless a topic is configured AND a
watched event actually happened.
"""

import urllib.request


def _ascii(s: str) -> str:
    """HTTP headers must be latin-1-safe; fold the title to plain ASCII."""
    return s.encode("ascii", "ignore").decode("ascii")


def _money(n) -> str:
    try:
        n = int(n)
    except (TypeError, ValueError):
        return "?"
    if abs(n) >= 10_000_000:
        return f"${n / 1_000_000:,.0f}M"
    return f"${n:,}"


def send(cfg, title: str, body: str, tags: str = "house") -> bool:
    """POST one message to the configured topic. True if accepted."""
    topic = (cfg.notify.ntfy_topic or "").strip()
    if not topic:
        return False
    url = f"{cfg.notify.server.rstrip('/')}/{topic}"
    req = urllib.request.Request(
        url, data=body.encode("utf-8"), method="POST",
        headers={"Title": _ascii(title), "Tags": tags, "Priority": "default"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return 200 <= resp.status < 300
    except Exception as e:
        print(f"  ntfy push failed ({e}) — check [notify] in config.toml")
        return False


def send_changes(cfg, changes: dict, rows_by_id: dict) -> bool:
    """Build and send the scrape summary push. Honors [notify] notify_on."""
    if changes.get("first_run"):
        return False
    watch = set(cfg.notify.notify_on)

    drops = [c for c in changes["price_changes"] if c["new"] < c["old"]]
    events = []
    if "price_drop" in watch:
        for c in sorted(drops, key=lambda c: c["pct"]):
            row = rows_by_id.get(c["id"], {})
            events.append(
                f"DROP {c['pct']}%  {_money(c['old'])} -> {_money(c['new'])}  "
                f"{row.get('title', '')[:48]} ({row.get('zone', '')})\n"
                f"{row.get('source_url', '')}")
    if "new" in watch:
        for i in changes["new"]:
            row = rows_by_id.get(i, {})
            specs = " ".join(x for x in [
                f"{row.get('bedrooms')}hab" if row.get("bedrooms") else "",
                f"{row.get('area_m2')}m2" if row.get("area_m2") else ""] if x)
            events.append(
                f"NEW  {_money(row.get('price'))}  {specs}  "
                f"{row.get('title', '')[:48]} ({row.get('zone', '')})\n"
                f"{row.get('source_url', '')}")
    if "removed" in watch:
        for r in changes["removed"]:
            events.append(f"GONE {_money(r.get('price'))}  {r.get('title', '')[:48]} "
                          f"({r.get('zone', '')})")
    if not events:
        return False

    parts = []
    if "new" in watch and changes["new"]:
        parts.append(f"{len(changes['new'])} new")
    if "price_drop" in watch and drops:
        parts.append(f"{len(drops)} price drop{'s' if len(drops) != 1 else ''}")
    if "removed" in watch and changes["removed"]:
        parts.append(f"{len(changes['removed'])} removed")
    title = f"{cfg.app.name}: " + ", ".join(parts)

    body = "\n\n".join(events[:5])
    if len(events) > 5:
        body += f"\n\n(+{len(events) - 5} more)"
    return send(cfg, title, body)
