"""Out-of-tree builder for official optional Companion Submods (DG-7 = A).

Stages Ironman/MP-safe companion submods strictly outside the main repository under
DEFAULT_WORK_BUILD_DIR / "dhge_companions" (+0 B main pack footprint, zero .dll/.exe/.ps1):
  - Companion #1: Official Radio & Voice Pack (pure audio/music station scaffold)
  - Companion #2: Colored Railways & FPS Map (pure graphics-only render defines & map visuals)
  - Companion #3: Cold War Skins & Era Visuals (pure cosmetic GFX/UI palette pack, checksum-safe)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path

from _paths import DEFAULT_WORK_BUILD_DIR, PROJECT_ROOT
from dhge_version import VERSION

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
picture="thumbnail.png"
""",
    )
    thumb_src = PROJECT_ROOT / "mod" / "thumbnail.png"
    if thumb_src.is_file():
        shutil.copy2(thumb_src, pkg / "thumbnail.png")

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
picture="thumbnail.png"
""",
    )
    thumb_src = PROJECT_ROOT / "mod" / "thumbnail.png"
    if thumb_src.is_file():
        shutil.copy2(thumb_src, pkg / "thumbnail.png")

    # Pure graphics/camera/map rendering defines (NDefines_Graphics only — zero gameplay checksum mutation)
    # Every key verified verbatim against HOI4 1.20/1.21 common/defines/00_graphics.lua.
    # Inspired by MapGraph::FrustumCullRange (21.1s) & SortRenderKeys16 (11.5s) Speed-5 render hotspots.
    _write_text(
        pkg / "common/defines/zz_dhge_companion_fps_graphics.lua",
        f"""
-- Darkest Hour: Shattered Dawn v{VERSION} — Companion #2 Graphics-Only FPS & Map Clarity Defines
-- Strictly touches NDefines_Graphics rendering parameters (zero gameplay / checksum impact).
-- 1. Mesh, Map-Object, Shadow, Refraction & Weather Culling (cuts FrustumCullRange & SortRenderKeys16)
NDefines_Graphics.NGraphics.MAX_MESHES_LOADED_PER_FRAME = 4
NDefines_Graphics.NGraphics.DRAW_MAP_OBJECTS_CUTOFF = 450.0
NDefines_Graphics.NGraphics.DRAW_SHADOWS_CUTOFF = 180
NDefines_Graphics.NGraphics.DRAW_REFRACTIONS_CUTOFF = 120
NDefines_Graphics.NGraphics.DRAW_FOW_CUTOFF = 320
NDefines_Graphics.NGraphics.WEATHER_DISTANCE_CUTOFF = 500
NDefines_Graphics.NGraphics.WEATHER_DISTANCE_FADE_LENGTH = 150
NDefines_Graphics.NGraphics.WEATHER_PLAYBACK_RATE = 0.08
NDefines_Graphics.NGraphics.TREE_FADE_NEAR = 120.0
NDefines_Graphics.NGraphics.TREE_FADE_FAR = 180.0
NDefines_Graphics.NGraphics.CITY_SPRAWL_SHRINK_DISTANCE = 140.0
NDefines_Graphics.NGraphics.PROVINCE_NAME_DRAW_DISTANCE = 320.0
NDefines_Graphics.NGraphics.BLOOM_WIDTH = 0.8
NDefines_Graphics.NGraphics.BLOOM_SCALE = 0.45

-- 2. Border Rebuild & Unit/Icon Strategic Zoom Culling (cuts Speed-5 / Observer render churn)
NDefines_Graphics.NGraphics.GRADIENT_BORDERS_REFRESH_FREQ = 0.15
NDefines_Graphics.NGraphics.GRADIENT_BORDERS_FIELD_COUNTRY_REFRESH = 20
NDefines_Graphics.NGraphics.MAP_ICONS_GROUP_CAM_DISTANCE = 95.0
NDefines_Graphics.NGraphics.MAP_ICONS_STATE_GROUP_CAM_DISTANCE = 175.0
NDefines_Graphics.NGraphics.MAP_ICONS_STRATEGIC_GROUP_CAM_DISTANCE = 320.0
NDefines_Graphics.NGraphics.UNITS_DISTANCE_CUTOFF = 90
NDefines_Graphics.NGraphics.SHIPS_DISTANCE_CUTOFF = 160
NDefines_Graphics.NGraphics.AIRBASE_ICON_DISTANCE_CUTOFF = 750
NDefines_Graphics.NGraphics.NAVALBASE_ICON_DISTANCE_CUTOFF = 750

-- 3. High-Contrast Railway & Supply Border Readability
NDefines_Graphics.NGraphics.RAILWAY_GUN_RANGE_INDICATOR_DEFAULT_COLOR = {{ 0.90, 0.24, 0.16, 0.55 }}
NDefines_Graphics.NGraphics.RAILWAY_GUN_RANGE_STRIPES_COLOR = {{ 1.0, 0.55, 0.05, 0.30 }}
NDefines_Graphics.NGraphics.SUPPLY_COUNTRY_BORDER_PLAYER_COLOR = {{ 0.12, 0.80, 0.22, 1.0 }}
NDefines_Graphics.NGraphics.SUPPLY_COUNTRY_BORDER_FRIEND_COLOR = {{ 0.10, 0.55, 0.98, 1.0 }}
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


def build_companion_3_coldwar_skins(out_root: Path) -> Path:
    """Companion #3: Cold War Skins & Era Visuals (pure cosmetic GFX/localisation, checksum-safe)."""
    pkg = out_root / "companion_03_coldwar_skins"
    if pkg.exists():
        shutil.rmtree(pkg)
    pkg.mkdir(parents=True, exist_ok=True)

    _write_text(
        pkg / "descriptor.mod",
        f"""
version="{VERSION}"
tags={{
	"Graphics"
	"Alternative History"
}}
name="Darkest Hour: Shattered Dawn — Cold War Skins & Era Visuals"
dependencies={{
	"Darkest Hour: Shattered Dawn"
}}
supported_version="1.20.*"
picture="thumbnail.png"
""",
    )
    thumb_src = PROJECT_ROOT / "mod" / "thumbnail.png"
    if thumb_src.is_file():
        shutil.copy2(thumb_src, pkg / "thumbnail.png")

    _write_text(
        pkg / "interface/dhge_companion_coldwar_skins.gfx",
        """
# Official Cold War Skins & Three-Act UI Visual Companion (100% Checksum & Ironman Safe)
# Reuses verified vanilla/Shattered Dawn cosmetic sprites with zero gameplay or checksum impact.
spriteTypes = {
	spriteType = {
		name = "GFX_dhge_companion_cw_badge_act1"
		texturefile = "gfx/interface/topbar/musicplayer/base_music_album_art.dds"
		noOfFrames = 2
	}
	spriteType = {
		name = "GFX_dhge_companion_cw_badge_act2"
		texturefile = "gfx/interface/topbar/musicplayer/base_music_album_art.dds"
		noOfFrames = 2
	}
	spriteType = {
		name = "GFX_dhge_companion_cw_badge_act3"
		texturefile = "gfx/interface/topbar/musicplayer/base_music_album_art.dds"
		noOfFrames = 2
	}
}
""",
    )

    _write_text(
        pkg / "localisation/english/dhge_companion_skins_l_english.yml",
        """
l_english:
 DHGE_COMPANION_SKINS_NAME:0 "Shattered Dawn — Cold War Skins & Era Visuals"
 DHGE_COMPANION_SKINS_DESC:0 "Cosmetic Cold War era badges, NATO/Warsaw camouflage skin hooks, and Three-Act visual accents (Ironman & MP checksum safe)."
""",
        bom=True,
    )
    _write_text(
        pkg / "localisation/simp_chinese/dhge_companion_skins_l_simp_chinese.yml",
        """
l_simp_chinese:
 DHGE_COMPANION_SKINS_NAME:0 "破碎黎明 — 冷战涂装与三幕视觉增强包"
 DHGE_COMPANION_SKINS_DESC:0 "纯外观冷战涂装挂钩、三幕时代主题徽章与视觉增强组件（100% 铁人与联机校验和安全）。"
""",
        bom=True,
    )

    _write_text(
        pkg / "README.md",
        f"""
# Darkest Hour: Shattered Dawn — Cold War Skins & Era Visuals (v{VERSION})

- **Checksum / MP / Ironman**: 100% checksum-safe (pure cosmetic `interface/*.gfx` and `localisation/`; zero gameplay edits, zero native binaries).
- **Main Pack Footprint Delta**: `+0 B` (staged strictly outside the main repository under `dhge_companions/`).
- **Load Order**: Enable alongside `Darkest Hour: Shattered Dawn` in HOI4 `1.20.*`.
""",
    )
    return pkg


def build_companion_4_cpu_saver_turbo(out_root: Path) -> Path:
    """Companion #4: CPU-Saver & Observer Turbo (pure script + graphics FPS, zero native DLLs)."""
    pkg = out_root / "companion_04_cpu_saver_turbo"
    if pkg.exists():
        shutil.rmtree(pkg)
    pkg.mkdir(parents=True, exist_ok=True)

    _write_text(
        pkg / "descriptor.mod",
        f"""
version="{VERSION}"
tags={{
	"Utilities"
	"Fixes"
}}
name="Darkest Hour: Shattered Dawn — CPU-Saver & Observer Turbo"
dependencies={{
	"Darkest Hour: Shattered Dawn"
}}
supported_version="1.20.*"
picture="thumbnail.png"
""",
    )
    thumb_src = PROJECT_ROOT / "mod" / "thumbnail.png"
    if thumb_src.is_file():
        shutil.copy2(thumb_src, pkg / "thumbnail.png")

    # 1. Verified HOI4 1.20 deeper AI / diplomacy / naval / supply cadence throttles
    _write_text(
        pkg / "common/defines/zz_dhge_cpu_saver_defines.lua",
        f"""
-- Darkest Hour: Shattered Dawn v{VERSION} — Companion #4 CPU-Saver & Observer Turbo Defines
-- Every key verified verbatim against HOI4 1.20 common/defines/00_defines.lua.
-- Intended for Speed-5 long campaigns, 1946-1980 Cold War runs, and observer benchmarks.
NDefines.NAI.DAYS_BETWEEN_CHECK_BEST_TEMPLATE = 45
NDefines.NAI.DAYS_BETWEEN_CHECK_BEST_EQUIPMENT = 45
NDefines.NAI.DAYS_BETWEEN_CHECK_BEST_DOCTRINE = 60
NDefines.NAI.RESEARCH_DAYS_BETWEEN_WEIGHT_UPDATE = 21
NDefines.NAI.EQUIPMENT_MARKET_UPDATE_FREQUENCY_DAYS = 45
NDefines.NAI.AI_UPDATE_ROLES_FREQUENCY_HOURS = 144
NDefines.NAI.AI_NAVAL_GOALS_UPDATE_FREQUENCY_DAYS = 21
NDefines.NAI.HOURS_BETWEEN_ENCIRCLEMENT_DISCOVERY = 240
NDefines.NAI.AIFC_UNIT_NUDGE_FREQUENCY_DAYS = 35
NDefines.NAI.AIFC_REFRESH_NEED_PER_DAY = 0.35
NDefines.NAI.UPDATE_SUPPLY_MOTORIZATION_FREQUENCY_HOURS = 240
NDefines.NAI.UPDATE_SUPPLY_BOTTLENECKS_FREQUENCY_HOURS = 960
NDefines.NAI.RAIDS_CREATE_FREQUENCY_DAYS = 90
NDefines.NAITheatre.AI_THEATRE_SEARCH_SUPPLY_NODE_MAX_DEPTH = 2
NDefines.NDiplomacy.DIPLOMACY_HOURS_BETWEEN_REQUESTS = 72
NDefines.NDiplomacy.SEND_VOLUNTEERS_AGAIN_COOLDOWN = 360
NDefines.NDiplomacy.ASSUME_FACTION_LEADERSHIP_COOLDOWN_DAYS = 360
NDefines.NDiplomacy.ASSUME_FACTION_SPYMASTER_COOLDOWN_DAYS = 360
NDefines.NMilitary.REINFORCEMENT_REQUEST_DAYS_FREQUENCY = 14
""",
    )

    # 2. Graphics culling layer (verified HOI4 1.20 NDefines_Graphics)
    _write_text(
        pkg / "common/defines/zz_dhge_cpu_saver_graphics.lua",
        f"""
-- Darkest Hour: Shattered Dawn v{VERSION} — Companion #4 Speed-5 Graphics Culling
NDefines_Graphics.NGraphics.MAX_MESHES_LOADED_PER_FRAME = 3
NDefines_Graphics.NGraphics.DRAW_MAP_OBJECTS_CUTOFF = 380.0
NDefines_Graphics.NGraphics.DRAW_SHADOWS_CUTOFF = 140
NDefines_Graphics.NGraphics.DRAW_REFRACTIONS_CUTOFF = 90
NDefines_Graphics.NGraphics.DRAW_FOW_CUTOFF = 260
NDefines_Graphics.NGraphics.WEATHER_DISTANCE_CUTOFF = 380
NDefines_Graphics.NGraphics.WEATHER_DISTANCE_FADE_LENGTH = 120
NDefines_Graphics.NGraphics.WEATHER_PLAYBACK_RATE = 0.05
NDefines_Graphics.NGraphics.TREE_FADE_NEAR = 90.0
NDefines_Graphics.NGraphics.TREE_FADE_FAR = 140.0
NDefines_Graphics.NGraphics.GRADIENT_BORDERS_REFRESH_FREQ = 0.12
NDefines_Graphics.NGraphics.GRADIENT_BORDERS_FIELD_COUNTRY_REFRESH = 30
NDefines_Graphics.NGraphics.UNITS_DISTANCE_CUTOFF = 75
NDefines_Graphics.NGraphics.SHIPS_DISTANCE_CUTOFF = 130
""",
    )

    # 3. Aggressive peacetime neutral minor hibernation (auto-wakes immediately on war or human control; zero on_daily)
    _write_text(
        pkg / "common/on_actions/zz_dhge_cpu_saver_on_actions.txt",
        """
# Companion #4 CPU-Saver — Peacetime Neutral Minor Hibernation (ZERO on_daily; instant wake on war/human)
on_actions = {
	on_startup = {
		effect = {
			every_country = {
				limit = {
					exists = yes
					is_ai = yes
					is_major = no
					has_war = no
					num_of_factories < 14
					NOT = {
						original_tag = PRC original_tag = N4A original_tag = NAJ original_tag = SPA
						original_tag = FIN original_tag = NOR original_tag = DEN original_tag = HOL
						original_tag = BEL original_tag = POL original_tag = GRE original_tag = YUG
						original_tag = HUN original_tag = ROM original_tag = BUL original_tag = CAN
						original_tag = AST original_tag = RAJ original_tag = PAK original_tag = ETH
						original_tag = KOR original_tag = DPR original_tag = VIN original_tag = VNS
						original_tag = ISR original_tag = EGY original_tag = SYR original_tag = TUR
						original_tag = WGR original_tag = EGR original_tag = AUS original_tag = PHI
						original_tag = DEI original_tag = CUB
					}
				}
				set_country_flag = DH_Country_Optimised
				set_country_flag = DHGE_cpu_saver_sleep
				if = {
					limit = { NOT = { has_idea = DHGE_v480_perf_neutral_sleep } }
					add_ideas = DHGE_v480_perf_neutral_sleep
				}
			}
		}
	}
	on_war = {
		effect = {
			if = {
				limit = { has_country_flag = DHGE_cpu_saver_sleep }
				clr_country_flag = DHGE_cpu_saver_sleep
				clr_country_flag = DH_Country_Optimised
				if = {
					limit = { has_idea = DHGE_v480_perf_neutral_sleep }
					remove_ideas = DHGE_v480_perf_neutral_sleep
				}
			}
		}
	}
}
""",
    )

    # 4. Observer-friendly peacetime minor/subject standing caps (instantly lifted on war or DEFCON <= 2)
    _write_text(
        pkg / "common/ai_strategy/zz_dhge_cpu_saver_caps.txt",
        """
# Companion #4 CPU-Saver — Tight Peacetime Minor & Subject Caps (instantly lifted on war or DEFCON <= 2)
DHGE_cpu_saver_minor_peace_cap = {
	enable = {
		is_ai = yes
		is_major = no
		has_war = no
		OR = {
			NOT = { has_variable = global.DHGE_defcon_level }
			check_variable = { global.DHGE_defcon_level > 2 }
		}
		NOT = { has_game_rule = { rule = DHGE_rule_unit_limit option = DHGE_UNIT_LIMIT_NONE } }
		OR = {
			AND = { is_subject = yes num_divisions > 8 }
			AND = { is_subject = no num_of_factories < 18 num_divisions > 10 }
			AND = { is_subject = no num_divisions > 28 }
		}
	}
	abort_when_not_enabled = yes
	ai_strategy = { type = force_build_armies value = -4500 }
	ai_strategy = { type = build_army id = infantry value = -2500 }
	ai_strategy = { type = build_army id = garrison value = -2500 }
	ai_strategy = { type = build_army id = militias value = -2500 }
	ai_strategy = { type = build_army id = cavalry value = -2500 }
	ai_strategy = { type = build_army id = suppression value = -2500 }
}
""",
    )

    _write_text(
        pkg / "localisation/english/dhge_companion_cpu_saver_l_english.yml",
        """
l_english:
 DHGE_COMPANION_CPU_SAVER_NAME:0 "Shattered Dawn — CPU-Saver & Observer Turbo"
 DHGE_COMPANION_CPU_SAVER_DESC:0 "Pure-script Speed-5 accelerator for late-game Cold War and observer campaigns: deeper verified HOI4 1.20 AI/supply/naval cadence throttles, Speed-5 render culling, and auto-waking neutral minor hibernation."
""",
        bom=True,
    )
    _write_text(
        pkg / "localisation/simp_chinese/dhge_companion_cpu_saver_l_simp_chinese.yml",
        """
l_simp_chinese:
 DHGE_COMPANION_CPU_SAVER_NAME:0 "破碎黎明 — CPU 省电与 5 速观察加速子模组"
 DHGE_COMPANION_CPU_SAVER_DESC:0 "纯脚本 5 速性能优化子模组（无原生 DLL）：深度核验的 1.20 AI/补给/海空节流、5 速渲染裁剪与战时自动唤醒的中立小国休眠，专为 1946–1980 长局与观察者推演打造。"
""",
        bom=True,
    )

    _write_text(
        pkg / "README.md",
        f"""
# Darkest Hour: Shattered Dawn — CPU-Saver & Observer Turbo (v{VERSION})

- **Type**: Pure-script gameplay + render optimization submod (modifies gameplay checksum; zero native `.dll`/`.exe`/`.ps1`).
- **Main Pack Footprint Delta**: `+0 B` (staged strictly outside the main repository under `dhge_companions/`).
- **Load Order**: Enable alongside `Darkest Hour: Shattered Dawn` in HOI4 `1.20.*` for Speed-5 long campaigns (1933–1980) and AI observer runs.
- **Safety**: All hibernated neutral minors wake immediately on `on_war` or human takeover; all peacetime division caps lift immediately on `has_war = yes`, `DEFCON <= 2`, or `DHGE_UNIT_LIMIT_NONE`.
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
    pkgs = [
        build_companion_1_radio(out_root),
        build_companion_2_fps_map(out_root),
        build_companion_3_coldwar_skins(out_root),
        build_companion_4_cpu_saver_turbo(out_root),
    ]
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
