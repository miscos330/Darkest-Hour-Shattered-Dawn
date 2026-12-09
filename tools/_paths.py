"""Centralized environment-overridable path discovery for DHGE build/QA tools.

Eliminates hardcoded machine-specific drive letters across tools/*.py while keeping
seamless automatic discovery on standard Windows/Linux Steam installations.
"""

from __future__ import annotations

import os
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = TOOLS_DIR.parent


def _find_steam_library() -> Path:
    env = os.environ.get("STEAM_LIBRARY_DIR")
    if env:
        return Path(env)
    for drive in ("D", "C", "E", "F"):
        for sub in ("SteamLibrary", "Program Files (x86)/Steam", "Steam"):
            cand = Path(f"{drive}:/{sub}")
            if (cand / "steamapps").is_dir():
                return cand
    return Path.home() / ".local/share/Steam"


STEAM_LIBRARY = _find_steam_library()


def resolve_hoi4_game_dir() -> Path:
    env = os.environ.get("HOI4_GAME_DIR")
    if env:
        return Path(env)
    return STEAM_LIBRARY / "steamapps/common/Hearts of Iron IV"


def resolve_workshop_item(item_id: str, env_var: str) -> Path:
    env = os.environ.get(env_var)
    if env:
        return Path(env)
    return STEAM_LIBRARY / "steamapps/workshop/content/394360" / item_id


def resolve_work_dir() -> Path:
    env = os.environ.get("DHGE_WORK_DIR")
    if env:
        return Path(env)
    cand = PROJECT_ROOT.parent.parent / "Work"
    if cand.is_dir():
        return cand
    return PROJECT_ROOT / "_work"


DEFAULT_GAME_DIR = resolve_hoi4_game_dir()
DEFAULT_DH_DIR = resolve_workshop_item("3607150697", "DH_WORKSHOP_BASE")
DEFAULT_DH_CN_DIR = resolve_workshop_item("2844183697", "DH_WORKSHOP_CN")
DEFAULT_PERF_ADDON_ZIP = resolve_workshop_item("3851878014", "DHGE_PERF_ADDON_DIR") / "HOI4 性能加速插件.zip"
DEFAULT_WORK_BUILD_DIR = resolve_work_dir() / "_build"
