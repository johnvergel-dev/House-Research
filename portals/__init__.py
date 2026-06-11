"""
portals/ — one module per listing site, all behind the same tiny interface.

A portal is either:
  * a BUILTIN (a Python class in this package, registered below), or
  * a NO-CODE adapter: a [portals.X] config section with engine =
    next_data | jsonld | css, handled by GenericPortal.

`apthunt scrape --portal X` resolves X here.
"""

from core.config import BUILTIN_PORTALS, Config, ConfigError

from portals.fincaraiz import FincaraizPortal
from portals.ciencuadras import CiencuadrasPortal
from portals.properati import ProperatiPortal
from portals.metrocuadrado import MetrocuadradoPortal
from portals.generic import GenericPortal

REGISTRY = {
    "fincaraiz": FincaraizPortal,
    "ciencuadras": CiencuadrasPortal,
    "properati": ProperatiPortal,
    "metrocuadrado": MetrocuadradoPortal,
}

# Keep config validation and the registry honest with each other.
assert set(REGISTRY) == BUILTIN_PORTALS, "REGISTRY and core.config.BUILTIN_PORTALS diverged"


def resolve_portals(cfg: Config, only: str = None) -> list:
    """Instantiate the portals a scrape should run. `only` (from --portal X)
    selects a single one and overrides enabled=false with a note."""
    if only:
        if only not in cfg.portals:
            known = ", ".join(sorted(cfg.portals)) or "(none)"
            raise ConfigError(f"No [portals.{only}] section in config. Known: {known}")
        spec = cfg.portals[only]
        if not spec.enabled:
            print(f"  note: [portals.{only}] is disabled in config; running it anyway (--portal)")
        specs = [spec]
    else:
        specs = cfg.enabled_portals()

    out = []
    for spec in specs:
        cls = REGISTRY.get(spec.name, GenericPortal)
        out.append(cls(spec, cfg))
    return out
