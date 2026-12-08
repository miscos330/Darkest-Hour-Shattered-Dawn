"""Domain base-patch module: v401_fixes (Shattered Dawn v4.0.1 Live-Test P1/P2/P3 & RK Unlock Patches).

All remaining patches (83, 85, 86) targeted files promoted into mod/ and were retired in v4.6.0-s1.
"""

from __future__ import annotations

from pathlib import Path


def apply_v401_fix_patches(out_mod: Path) -> int:
    return 0


def verify_v401_fix_patches(out_mod: Path) -> list[str]:
    return []


__all__ = [
    "apply_v401_fix_patches",
    "verify_v401_fix_patches",
]
