# Contributing

Thanks for helping other people find a home with less scrolling. 🏠

## The most valuable contribution: a portal for your city

You don't need to write Python. Wire your local portal as a **no-code
adapter** following [docs/ADDING_A_SITE.md](docs/ADDING_A_SITE.md), then PR
the `[portals.X]` block as a file in `examples/` (set `enabled = false`,
strip anything personal, and note the month it last worked). If the portal
truly needs custom logic, a builtin in `portals/` is welcome too — keep
`parse()` pure (no network) so it's testable offline.

## Dev setup

```bash
git clone … && cd apthunt
pip install -e .
python -m unittest discover -s tests -v
```

CI runs exactly that on Ubuntu + Windows, Python 3.10 and 3.12, fully
offline. PRs must keep it green.

## Ground rules

- **Politeness is a feature.** Nothing gets merged that bypasses
  robots.txt, lowers default delays, raises default page counts, or
  hammers detail pages.
- **Fixtures carry no personal data.** Trim captured HTML to a handful of
  listings and scrub anything private before committing to
  `tests/fixtures/`.
- **The schema is a contract.** New columns go to `core/schema.py` +
  `normalize` + the viewer in one PR. Changing `listing_id` semantics
  requires a migration path (see `core/migrate_v1.py` for the pattern).
- **One file viewer.** `viewer.html` stays self-contained (CDN allowed for
  Leaflet only). New UI strings go into BOTH `I18N.es` and `I18N.en`.
- **CLI strings** likewise land in both languages in `core/i18n.py`.
- Match the codebase's voice: small modules, docstrings that explain *why*,
  stdlib over dependencies.

## PR checklist

- [ ] `python -m unittest discover -s tests` passes
- [ ] new behavior has a test (offline, deterministic)
- [ ] docs updated (`README`, `docs/`, or `config.example.toml` comments)
- [ ] i18n: viewer/CLI strings exist in `es` and `en`
- [ ] no personal data in fixtures or examples
