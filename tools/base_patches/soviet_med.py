"""Domain base-patch module: soviet_med (split from tools/dh_base_patch_specs.py in v3.1.0)."""

from __future__ import annotations

from ._common import (
    re,
    Path,
    UTF8_BOM,
    FALLBACK_MINISTER_SPRITE,
    _read_text_meta,
    _write_text_meta,
    _find_matching_brace,
    _strip_comments,
    _check_braces_balanced,
    _comment_lines_block,
    _inject_small_into_char_block,
    _collect_dynamic_advisor_targets,
    _BARBAROSSA_LAUNCH_AI_V221,
    _BARBAROSSA_LAUNCH_AI_RAW,
    _BARBAROSSA_LAUNCH_AI_V210_WITH_CMT,
    _BARBAROSSA_LAUNCH_AI_V210_BARE,
    _upgrade_barbarossa_launch_ai,
    _locate_event_span,
    _transform_event_block,
    _locate_named_block,
    _replace_named_block,
    _gui_widget_depth1_text,
    _patch_named_block,
    _v303_guard_sov_rb,
    _v303_wrap_leader_role,
    _v304_wrap_leader_role,
)



def _patch_sov_aircraft_crash_node(out_mod: Path) -> int:
    """Remove missing node=\"root\" from SOV_Fighter_Bomber_equipment_1933_entity crash event.

    Binary inspection of SOV_MiG3.mesh (and all 7 sibling meshes cloned from the 1933 entity:
    I15/I16/Yak7/MiG9/MiG15/MiG19/Il2) confirms none define a 'root' locator ('[locator' is
    the pdxmesh section header; MiG3 only defines gun1/gun2). Omitting node attaches the
    crash explosion to the entity origin, matching bomb/explode states.
    """
    fp = out_mod / "gfx/entities/DH_aircraft_SOV.asset"
    if not fp.is_file():
        return 0
    text, _, nl = _read_text_meta(fp)
    old = 'event = { time = 0 node = "root"\tparticle = "explosion_particle" keep_particle = yes sound = { soundeffect = "airplane_crash" } }'
    new = 'event = { time = 0 particle = "explosion_particle" keep_particle = yes sound = { soundeffect = "airplane_crash" } }'
    if old not in text:
        return 0
    _write_text_meta(fp, text.replace(old, new, 1), force_bom=False, nl=nl)
    return 1


def _verify_sov_aircraft_crash_node(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "gfx/entities/DH_aircraft_SOV.asset"
    if fp.is_file():
        text, _, _ = _read_text_meta(fp)
        if 'node = "root"' in text:
            errs.append("Unpatched gfx/entities/DH_aircraft_SOV.asset: crash state still references missing node=\"root\"")
    return errs


# ---------------------------------------------------------------------------
# Patch 26 (v2.4.1): history/units/SOV_antitank.txt
#   Fix malformed 'location = XXX # Narofominsk' -> verified province 6348
#   (Naro-Fominsk, state 219-Moskva) and ensure UTF-8 without BOM.
# ---------------------------------------------------------------------------

V241_SOV_AT_LOC_OLD = "\t\tlocation = XXX # Narofominsk"
V241_SOV_AT_LOC_NEW = "\t\tlocation = 6348 # Narofominsk"


def _patch_v241_sov_antitank_oob(out_mod: Path) -> int:
    fp = out_mod / "history/units/SOV_antitank.txt"
    if not fp.is_file():
        return 0
    text, has_bom, nl = _read_text_meta(fp)
    if V241_SOV_AT_LOC_OLD in text:
        new_text = text.replace(V241_SOV_AT_LOC_OLD, V241_SOV_AT_LOC_NEW, 1)
    elif has_bom:
        new_text = text
    else:
        return 0
    assert _check_braces_balanced(new_text), "history/units/SOV_antitank.txt brace balance failed"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v241_sov_antitank_oob(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "history/units/SOV_antitank.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if has_bom:
        errs.append("history/units/SOV_antitank.txt must not have UTF-8 BOM")
    if not _check_braces_balanced(text):
        errs.append("history/units/SOV_antitank.txt has unbalanced braces")
        return errs
    nc = _strip_comments(text)
    if "location = XXX" in nc:
        errs.append("[Patch 26] history/units/SOV_antitank.txt still contains 'location = XXX'")
    elif "location = 6348" not in nc:
        errs.append("[Patch 26] history/units/SOV_antitank.txt missing verified 'location = 6348'")
    return errs


# Wave-2 Soviet/Med patches retired in v4.6.0-s1 (events/ & decisions/ promoted to mod/)
