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


# What this machine has. CI runners have only the git checkout: no game install, no Darkest Hour
# workshop base, and no release_standalone/ (git-ignored, built locally). Tests that read those
# skip themselves there instead of failing.
STANDALONE_DIR = PROJECT_ROOT / "release_standalone" / "ShatteredDawn"
HAS_GAME = (DEFAULT_GAME_DIR / "interface").is_dir()
HAS_DH = DEFAULT_DH_DIR.is_dir()
HAS_STANDALONE = (STANDALONE_DIR / "map" / "definition.csv").is_file()
# docs/receipts/ is git-ignored: build receipts exist only where the releases were built.
RECEIPTS_DIR = Path(os.environ.get("DHGE_MAIN_REPO_DIR", str(PROJECT_ROOT))) / "docs" / "receipts"
HAS_RECEIPTS = RECEIPTS_DIR.is_dir()
# On a CI checkout git rewrites line endings (core.autocrlf), so CRLF/LF checks on the working
# tree only mean something on the machine where the files are edited.
CHECK_WORKTREE_EOL = os.environ.get("GITHUB_ACTIONS") != "true"


def skip_unless_assets(*, game: bool = False, standalone: bool = False, dh: bool = False, receipts: bool = False):
    """unittest.skipUnless for tests that need local-only assets (game, standalone package, DH base, receipts).

    Ask only for what the test reads. The Darkest Hour files normally come from release_standalone; the
    workshop copy (dh=True) is absent on the build machine too, so dh=True skips there as well."""
    import unittest

    missing = [name for name, need, have in (("game install", game, HAS_GAME),
                                              ("release_standalone", standalone, HAS_STANDALONE),
                                              ("Darkest Hour base", dh, HAS_DH),
                                              ("docs/receipts", receipts, HAS_RECEIPTS)) if need and not have]
    return unittest.skipUnless(not missing, "needs " + ", ".join(missing))


def skip_unless_worktree_eol():
    import unittest

    return unittest.skipUnless(CHECK_WORKTREE_EOL, "line endings are set by git on CI checkouts")
