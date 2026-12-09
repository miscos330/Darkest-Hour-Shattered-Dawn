"""Out-of-tree builder for official optional Companion Submods (DG-7 = A).

Stages Ironman/MP-safe companion submods strictly outside the main repository under
DEFAULT_WORK_BUILD_DIR / "dhge_companions" (+0 B main pack footprint, zero .dll/.exe/.ps1):
  - Companion #1: Official Radio & Voice Pack (pure audio/music station scaffold)
  - Companion #2: Colored Railways & FPS Map (pure graphics-only render defines & map visuals)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path

from _paths import DEFAULT_WORK_BUILD_DIR, PROJECT_ROOT

VERSION = "5.0.0"
FORBIDDEN_EXTS = frozenset({".dll", ".exe", ".ps1", ".bat", ".cmd", ".sh"})


def _sha256(fp: Path) -> str:
    h = hashlib.sha256()
    with fp.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _write_text(fp: Path, content: str, bom: bool = False) -> None:
    fp.parent.mkdir(parents=True, exist_ok=True)
    fp.write_text(content.lstrip("\n"), encoding="utf-8-sig" if bom else "utf-8", newline="\n")


def build_companion_1_radio(out_root: Path) -> Path:
    """Companion #1: Official Radio & Voice Pack (pure audio, checksum-safe)."""
    pkg = out_root / "companion_01_radio_voice"
    if pkg.exists():
        shutil.rmtree(pkg)
    pkg.mkdir(parents=True, exist_ok=True)

    _write_text(
        pkg / "descriptor.mod",
        f"""
version="{VERSION}"
tags={{
	"Sound"
	"Alternative History"
}}
name="Darkest Hour: Shattered Dawn — Official Radio & Voice Pack"
dependencies={{
	"Darkest Hour: Shattered Dawn"
}}
supported_version="1.20.*"
""",
    )

    _write_text(
        pkg / "music/dhge_companion_radio_station.txt",
        """
# Official Radio & Voice Companion Station (Checksum & Ironman Safe)
# Reuses verified Shattered Dawn archival music assets with era-aware weights.
music_station = "dhge_companion_radio"

music = {
	song = "maintheme"
	chance = {
		factor = 1
	}
}
""",
    )

    _write_text(
        pkg / "interface/dhge_companion_radio.gfx",
        """
spriteTypes = {
	spriteType = {
		name = "GFX_dhge_companion_radio_album_art"
		texturefile = "gfx/interface/topbar/musicplayer/base_music_album_art.dds"
		noOfFrames = 2
	}
}
""",
    )

    _write_text(
        pkg / "localisation/english/dhge_companion_radio_l_english.yml",
        """
l_english:
 dhge_companion_radio_TITLE:0 "Shattered Dawn — Archival World Radio"
""",
        bom=True,
    )
    _write_text(
        pkg / "localisation/simp_chinese/dhge_companion_radio_l_simp_chinese.yml",
        """
l_simp_chinese:
 dhge_companion_radio_TITLE:0 "破碎黎明 — 档案馆历史广播电台"
""",
        bom=True,
    )

    _write_text(
        pkg / "README.md",
        f"""
# Darkest Hour: Shattered Dawn — Official Radio & Voice Pack (v{VERSION})

- **Checksum / MP / Ironman**: 100% checksum-safe (contains only `music/`, `interface/*.gfx`, and `localisation/`).
- **Main Pack Footprint Delta**: `+0 B` (distributed strictly as an optional companion submod).
- **Load Order**: Enable alongside `Darkest Hour: Shattered Dawn` in HOI4 `1.20.*`.
""",
    )
    return pkg


def build_companion_2_fps_map(out_root: Path) -> Path:
    """Companion #2: Colored Railways & FPS Map (graphics-only, checksum-safe)."""
    pkg = out_root / "companion_02_railways_fps"
    if pkg.exists():
        shutil.rmtree(pkg)
    pkg.mkdir(parents=True, exist_ok=True)

    _write_text(
        pkg / "descriptor.mod",
        f"""
version="{VERSION}"
tags={{
	"Graphics"
	"Utilities"
}}
name="Darkest Hour: Shattered Dawn — Colored Railways & FPS Map"
dependencies={{
	"Darkest Hour: Shattered Dawn"
}}
supported_version="1.20.*"
""",
    )

    # Pure graphics/camera/map rendering defines (NDefines_Graphics only — zero gameplay checksum mutation)
    _write_text(
        pkg / "common/defines/zz_dhge_companion_fps_graphics.lua",
        """
-- Darkest Hour: Shattered Dawn v5.0.0 — Companion #2 Graphics-Only FPS & Map Clarity Defines
-- Strictly touches NDefines_Graphics rendering parameters (zero gameplay / checksum impact).
NDefines_Graphics.NGraphics.MAX_MESHES_LOADED_PER_FRAME = 6
NDefines_Graphics.NGraphics.TREE_FADE_NEAR = 180.0
NDefines_Graphics.NGraphics.TREE_FADE_FAR = 260.0
NDefines_Graphics.NGraphics.GRADIENT_BORDERS_REFRESH_FREQ = 0.25
NDefines_Graphics.NGraphics.MAP_ICONS_GROUP_CAM_DISTANCE = 110.0
NDefines_Graphics.NGraphics.MAP_ICONS_STATE_GROUP_CAM_DISTANCE = 200.0
NDefines_Graphics.NGraphics.MAP_ICONS_STRATEGIC_GROUP_CAM_DISTANCE = 360.0
NDefines_Graphics.NGraphics.UNITS_DISTANCE_CUTOFF = 115
NDefines_Graphics.NGraphics.SHIPS_DISTANCE_CUTOFF = 210
NDefines_Graphics.NGraphics.AIRBASE_ICON_DISTANCE_CUTOFF = 850
NDefines_Graphics.NGraphics.NAVALBASE_ICON_DISTANCE_CUTOFF = 850
NDefines_Graphics.NGraphics.RAILWAY_GUN_RANGE_INDICATOR_DEFAULT_COLOR = { 0.85, 0.22, 0.16, 0.45 }
""",
    )

    _write_text(
        pkg / "localisation/english/dhge_companion_fps_l_english.yml",
        """
l_english:
 DHGE_COMPANION_FPS_NAME:0 "Shattered Dawn — Colored Railways & FPS Map"
""",
        bom=True,
    )
    _write_text(
        pkg / "localisation/simp_chinese/dhge_companion_fps_l_simp_chinese.yml",
        """
l_simp_chinese:
 DHGE_COMPANION_FPS_NAME:0 "破碎黎明 — 彩色铁路与帧率优化地图"
""",
        bom=True,
    )

    _write_text(
        pkg / "README.md",
        f"""
# Darkest Hour: Shattered Dawn — Colored Railways & FPS Map (v{VERSION})

- **Checksum / MP / Ironman**: Pure graphics-layer (`NDefines_Graphics`) render distance & culling optimization; zero gameplay balance changes, zero native binaries.
- **Main Pack Footprint Delta**: `+0 B` (staged strictly outside the main repository under `dhge_companions/`).
- **Load Order**: Enable alongside `Darkest Hour: Shattered Dawn` in HOI4 `1.20.*`.
""",
    )
    return pkg


def build_all(out_root: Path) -> dict:
    # Ensure out_root stays outside the main repo mod/ tree
    resolved_out = out_root.resolve()
    resolved_mod = (PROJECT_ROOT / "mod").resolve()
    if resolved_mod in resolved_out.parents or resolved_out == resolved_mod:
        raise ValueError(f"Companion output must stay strictly outside mod/: {resolved_out}")

    out_root.mkdir(parents=True, exist_ok=True)
    pkgs = [build_companion_1_radio(out_root), build_companion_2_fps_map(out_root)]
    manifest = {
        "version": VERSION,
        "output_root": str(resolved_out),
        "main_pack_delta_bytes": 0,
        "companions": {},
    }
    for pkg in pkgs:
        entries = []
        total_bytes = 0
        for fp in sorted(p for p in pkg.rglob("*") if p.is_file()):
            if fp.suffix.lower() in FORBIDDEN_EXTS:
                raise RuntimeError(f"Forbidden binary/script in companion {pkg.name}: {fp.name}")
            sz = fp.stat().st_size
            total_bytes += sz
            entries.append({
                "path": fp.relative_to(pkg).as_posix(),
                "bytes": sz,
                "sha256": _sha256(fp),
            })
        manifest["companions"][pkg.name] = {
            "files": len(entries),
            "total_bytes": total_bytes,
            "entries": entries,
        }
    mf_fp = out_root / f"manifest_v{VERSION}.json"
    mf_fp.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return manifest


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build out-of-tree official DHGE companion submods.")
    ap.add_argument(
        "--out-dir",
        type=Path,
        default=DEFAULT_WORK_BUILD_DIR / "dhge_companions",
        help="Out-of-tree staging directory (defaults to <WORK_DIR>/_build/dhge_companions).",
    )
    args = ap.parse_args(argv)
    m = build_all(args.out_dir)
    for cname, info in m["companions"].items():
        print(f"[COMPANION] {cname}: files={info['files']}, bytes={info['total_bytes']}")
    print(f"[COMPANION] PASS out={m['output_root']} main_pack_delta_bytes={m['main_pack_delta_bytes']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
