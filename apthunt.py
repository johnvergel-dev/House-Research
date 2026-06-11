#!/usr/bin/env python3
"""
apthunt — self-hosted home-hunting pipeline.

    apthunt init                     interactive setup -> config.toml
    apthunt scrape                   run the enabled portals -> data/listings.csv
    apthunt serve                    open the viewer at http://localhost:8000
    apthunt diff                     what changed in the last scrape
    apthunt add                      hand-add a listing / prospect
    apthunt test-adapter F --portal X   validate a parser against a saved page
    apthunt demo                     sample data so the viewer works instantly
    apthunt migrate-v1               upgrade a v1 (Bogotá-era) listings.csv
    apthunt notify-test              verify your ntfy.sh push topic

Run any command with -h for its flags. Full guide: docs/GUIDE.md
"""

import argparse
import sys


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="apthunt",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="config.toml",
                    help="path to config.toml (default: ./config.toml)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init", help="interactive setup wizard").add_argument(
        "--force", action="store_true", help="overwrite an existing config.toml")

    sc = sub.add_parser("scrape", help="scrape the enabled portals")
    sc.add_argument("--portal", help="run only this portal (even if disabled)")
    sc.add_argument("--zone", help="run only this zone (display name or slug)")
    sc.add_argument("--max-pages", type=int, dest="max_pages",
                    help="override pages per zone")
    sc.add_argument("--dump-html", dest="dump_html", metavar="DIR",
                    help="save every fetched page to DIR (debug / fixtures)")

    sv = sub.add_parser("serve", help="serve the viewer (http://localhost:8000)")
    sv.add_argument("--port", type=int, default=8000,
                    help="port (default 8000 — changing it detaches the "
                         "browser's saved edits, which live per origin)")

    df = sub.add_parser("diff", help="show changes (last scrape, or between snapshots)")
    df.add_argument("a", nargs="?", help="older snapshot file | latest | previous")
    df.add_argument("b", nargs="?", help="newer snapshot file | latest")

    sub.add_parser("add", help="hand-add a listing or an unlisted prospect")

    ta = sub.add_parser("test-adapter",
                        help="parse a saved HTML file (or URL) with one portal's adapter")
    ta.add_argument("source", help="path to saved .html, or a URL")
    ta.add_argument("--portal", required=True, help="portal name from config")
    ta.add_argument("--zone", help="zone display name to stamp on parsed rows")

    sub.add_parser("demo", help="write sample data so the viewer works instantly") \
       .add_argument("--force", action="store_true",
                     help="overwrite an existing data/listings.csv")

    mg = sub.add_parser("migrate-v1", help="upgrade a v1 listings.csv + config")
    mg.add_argument("--input", default="listings.csv",
                    help="v1 CSV to migrate (default: ./listings.csv)")
    mg.add_argument("--force", action="store_true",
                    help="re-run even if data/listings.csv exists")

    sub.add_parser("notify-test", help="send a test push to your ntfy topic")
    return ap


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):       # Windows console defaults to cp1252
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stdin, "reconfigure") and not sys.stdin.isatty():
        sys.stdin.reconfigure(encoding="utf-8")  # piped wizard answers are UTF-8
    args = build_parser().parse_args(argv)

    from core import commands
    from core.config import ConfigError
    dispatch = {
        "init": commands.cmd_init,
        "scrape": commands.cmd_scrape,
        "serve": commands.cmd_serve,
        "diff": commands.cmd_diff,
        "add": commands.cmd_add,
        "test-adapter": commands.cmd_test_adapter,
        "demo": commands.cmd_demo,
        "migrate-v1": commands.cmd_migrate_v1,
        "notify-test": commands.cmd_notify_test,
    }
    try:
        return dispatch[args.cmd](args) or 0
    except ConfigError as e:
        print(f"config error: {e}")
        return 2
    except KeyboardInterrupt:
        print("\ninterrupted")
        return 130


if __name__ == "__main__":
    sys.exit(main())
