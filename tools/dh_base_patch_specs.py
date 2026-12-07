"""Backward-compatible facade for modularized DH base patch specs (tools/base_patches/).

Since v3.1.0, the 7 domain modules live under ``tools/base_patches/``:
  - ``_common.py``         shared helpers & constants
  - ``core_engine.py``     startup, daily loop, tech, economy, map modes, production, runtime guards
  - ``characters_loc.py``  portraits, colonial governors, leader role guards, localization patches
  - ``germany_europe.py``  GER, RKs, War Room, Danube, Weserubung, FIN, BUL, Europe pacing
  - ``allies_west.py``     SCW, FRA/Vichy/MBF, Fall Anton, colonies, USA, LATAM
  - ``soviet_med.py``      SOV, EGY, ITA-GRE, atrocity guards
  - ``east_asia.py``       JAP, CHI, ETS, MEN, SEA/Indochina/Fujian
  - ``v310_wave0.py``      v3.1.0 Wave-0 foundation patches
"""

from __future__ import annotations

try:
    from . import base_patches as _bp
except ImportError:
    import base_patches as _bp  # type: ignore[no-redef]

for _k, _v in vars(_bp).items():
    if _k not in {"__name__", "__doc__", "__package__", "__loader__", "__spec__", "__path__", "__file__", "__cached__"}:
        globals()[_k] = _v

del _k, _v, _bp
