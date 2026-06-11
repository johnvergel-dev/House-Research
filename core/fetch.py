"""
core/fetch.py — polite HTTP: robots.txt, rate limiting, Scrapling wrappers.

Politeness is not optional here. Every request goes through robots_allows()
and polite_sleep(); the docs ask users to keep delays high and page counts
low. Scrapling is imported lazily so everything else (parsing, the viewer,
tests) works without it installed.
"""

import gzip
import re
import time
import unicodedata
import urllib.request
import urllib.robotparser as robotparser
from pathlib import Path
from urllib.parse import urlparse

# A real browser UA, used both to fetch robots.txt and to match its rules.
# Many portals sit behind Cloudflare, which 403s the default Python-urllib UA —
# and urllib's RobotFileParser treats a 403 on robots.txt as "disallow
# everything", which would wrongly block the whole crawl. So we fetch
# robots.txt ourselves with this UA and only enforce rules we could read.
BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

_robots_cache = {}


def _load_robots(base: str):
    """Fetch + parse base/robots.txt with a browser UA. Returns None if it
    can't be read (Cloudflare block / network error) so the caller fails OPEN
    for that host — we only enforce rules we were actually able to read."""
    url = base + "/robots.txt"
    req = urllib.request.Request(url, headers={
        "User-Agent": BROWSER_UA, "Accept": "text/plain,*/*", "Accept-Encoding": "gzip",
    })
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = resp.read()
        if data[:2] == b"\x1f\x8b":                 # gzip magic number
            data = gzip.decompress(data)
        rp = robotparser.RobotFileParser()
        rp.parse(data.decode("utf-8", "replace").splitlines())
        return rp
    except Exception as e:
        print(f"  note: could not read {url} ({e}); not enforcing robots for this host")
        return None


def robots_allows(url: str) -> bool:
    """True if robots.txt permits fetching url (or if robots.txt couldn't be read)."""
    base = "{0.scheme}://{0.netloc}".format(urlparse(url))
    if base not in _robots_cache:
        _robots_cache[base] = _load_robots(base)
    rp = _robots_cache[base]
    return True if rp is None else rp.can_fetch(BROWSER_UA, url)


def polite_sleep(seconds: float):
    if seconds and seconds > 0:
        time.sleep(seconds)


def fetch_html(url: str):
    """GET a URL with Scrapling's browser-grade Fetcher; return HTML text or None.
    Defensive about Scrapling's call signature / response attributes (versions vary)."""
    try:
        from scrapling.fetchers import Fetcher
    except Exception as e:
        print(f"  scrapling not importable ({e}); run:  pip install \"scrapling[fetchers]\"")
        return None
    page = None
    for kwargs in ({"stealthy_headers": True}, {}):
        try:
            page = Fetcher.get(url, **kwargs)
            break
        except TypeError:
            continue                                # older/newer signature -> retry plain
        except Exception as e:
            print(f"  fetch failed {url}: {e}")
            return None
    if page is None:
        return None
    status = getattr(page, "status", None)
    if status not in (None, 200):
        print(f"  HTTP {status} on {url}")
        return None
    return getattr(page, "html_content", None) or str(page) or None


def fetch_browser(url: str):
    """GET a URL with a real headless browser (StealthyFetcher) for portals that
    render client-side. Needs `scrapling install` once to download browsers."""
    try:
        from scrapling.fetchers import StealthyFetcher
    except Exception as e:
        print(f"  scrapling not importable ({e}); run:  pip install \"scrapling[fetchers]\"")
        return None
    try:
        page = StealthyFetcher.fetch(url, headless=True, network_idle=True)
    except Exception as e:
        print(f"  browser fetch failed {url}: {e} "
              f"(if browsers are missing, run: scrapling install)")
        return None
    return getattr(page, "html_content", None) or str(page) or None


def slugify(text: str) -> str:
    """Filesystem-safe slug for dump filenames."""
    t = (text or "").strip().lower()
    t = "".join(c for c in unicodedata.normalize("NFD", t)
                if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-") or "all"


def dump(html: str, dump_dir, name: str) -> Path:
    """Save raw HTML for offline adapter debugging / test fixtures."""
    d = Path(dump_dir)
    d.mkdir(parents=True, exist_ok=True)
    path = d / name
    path.write_text(html, encoding="utf-8")
    print(f"  saved {path}")
    return path
