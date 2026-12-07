"""Domain base-patch module: v310_wave0 (Shattered Dawn v3.1.0 Wave-0 foundation patches).

Patches 72-78:
  - Patch 72: common/on_actions/DH_on_daily.txt — dirty-flag throttle on update_unemployment_modifier
              (~98% fewer daily force_update_dynamic_modifier rebuilds, zero numerical lag).
  - Patch 73: common/characters/JAP.txt — wrap 5 HOI4 1.20 character-scope advisor on_add blocks in OWNER.
  - Patch 74: common/occupation_laws/occupation_laws.txt — realistic non-core local_manpower penalties.
  - Patch 75: common/national_focus/united_nations_shared.txt — gate allow_branch & add non-overlapping
              offsets for DHGE_USA_act1_new_deal / DHGE_ENG_act1_national_gov / DHGE_FRA_act1_valse.
  - Patch 76: common/scripted_triggers/BUL_scripted_triggers.txt.txt -> BUL_scripted_triggers.txt.
  - Patch 77: bridge 61 verified semantic dead base has_completed_focus IDs + 33 complete/unlock_national_focus
              event sites via v310_focus_bridge_map.json (skipping baseline KEY_DH_FILES).
  - Patch 78: common/characters/{HUN,SPA}.txt — add mark_focus_tree_layout_dirty = yes to Deputy_Leader
              on_add/on_remove OWNER blocks for real-time term-focus pilot unfolding.
"""

from __future__ import annotations

import json
from pathlib import Path

from ._common import (
    _check_braces_balanced,
    _read_text_meta,
    _strip_comments,
    _write_text_meta,
    re,
)

_BRIDGE_MAP_PATH = Path(__file__).resolve().parent / "v310_focus_bridge_map.json"
_BRIDGE_CACHE: dict | None = None

# Baseline un-overridden files in tools/hash_baseline.py that Patch 77 must NOT mutate
_SKIP_BASELINE_RELS = {
    "events/ger_sov_war_events.txt",
    "events/defeat_of_germany_events.txt",
    "events/ger_ss_events.txt",
    "events/ger_victory_in_the_east_events.txt",
    "events/ger_victory_in_the_west_events.txt",
    "common/decisions/ger_balkan_decisions.txt",
    "common/ideas/ger.txt",
    "common/ideas/ger_str.txt",
    "common/ai_strategy/ger.txt",
    "common/scripted_effects/ger_scripted_effects.txt",
    "common/scripted_effects/ger_ss_scripted_effects.txt",
    "common/scripted_triggers/ger_scripted_triggers.txt",
    "common/scripted_triggers/ger_ss_scripted_triggers.txt",
    "common/on_actions/dh_ai_templates_on_actions.txt",
    "common/on_actions/dh_on_weekly.txt",
    "common/on_actions/dh_on_monthly.txt",
    "common/characters/ger.txt",
}


def _load_bridge_map() -> dict:
    global _BRIDGE_CACHE
    if _BRIDGE_CACHE is None:
        _BRIDGE_CACHE = json.loads(_BRIDGE_MAP_PATH.read_text(encoding="utf-8"))
    return _BRIDGE_CACHE


# ---------------------------------------------------------------------------
# Patch 72: DH_on_daily.txt dirty-flag unemployment throttle
# ---------------------------------------------------------------------------

V310_UNEMP_PREV = (
    "\t\t\t# UNEMPLOYMENT IMPACT #\n"
    "\t\t\t# [Shattered Dawn v2.2.0] Skip daily unemployment recalculation on DH_Country_Optimised microstates\n"
    "\t\t\tif = {\n"
    "\t\t\t\tlimit = {\n"
    "\t\t\t\t\tNOT = { has_country_flag = DH_Country_Optimised }\n"
    "\t\t\t\t\tNOT = { check_expr = { value = current_unemployment equals = 0 } }\n"
    "\t\t\t\t}\n"
    "\t\t\t\tupdate_unemployment_modifier = yes\n"
    "\t\t\t}"
)

V310_UNEMP_RAW = (
    "\t\t\t# UNEMPLOYMENT IMPACT #\n"
    "\t\t\tif = {\n"
    "\t\t\t\tlimit = {\n"
    "\t\t\t\t\tNOT = { check_expr = { value = current_unemployment equals = 0 } }\n"
    "\t\t\t\t}\n"
    "\t\t\t\tupdate_unemployment_modifier = yes\n"
    "\t\t\t}"
)

V310_UNEMP_NEW = (
    "\t\t\t# UNEMPLOYMENT IMPACT #\n"
    "\t\t\t# [Shattered Dawn v3.1.0] Dirty-flag throttle: rebuild unemployment modifier only when value/factor changes\n"
    "\t\t\tif = {\n"
    "\t\t\t\tlimit = {\n"
    "\t\t\t\t\tOR = {\n"
    "\t\t\t\t\t\tNOT = { has_variable = DHGE_last_unemp_val }\n"
    "\t\t\t\t\t\tNOT = { check_variable = { current_unemployment = DHGE_last_unemp_val } }\n"
    "\t\t\t\t\t\tNOT = { check_variable = { unemployment_value_modifier = DHGE_last_unemp_mod } }\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t\tNOT = { has_country_flag = DH_Country_Optimised }\n"
    "\t\t\t\t\tNOT = { check_expr = { value = current_unemployment equals = 0 } }\n"
    "\t\t\t\t}\n"
    "\t\t\t\tupdate_unemployment_modifier = yes\n"
    "\t\t\t\tset_variable = { DHGE_last_unemp_val = current_unemployment }\n"
    "\t\t\t\tset_variable = { DHGE_last_unemp_mod = unemployment_value_modifier }\n"
    "\t\t\t}"
)


def _patch_v310_dh_on_daily_unemployment_dirty_flag(out_mod: Path) -> int:
    fp = out_mod / "common/on_actions/DH_on_daily.txt"
    if not fp.is_file():
        return 0
    text, _, nl = _read_text_meta(fp)
    if "DHGE_last_unemp_val" in text:
        return 0
    new_text = text
    if V310_UNEMP_PREV in new_text:
        new_text = new_text.replace(V310_UNEMP_PREV, V310_UNEMP_NEW, 1)
    elif V310_UNEMP_RAW in new_text:
        new_text = new_text.replace(V310_UNEMP_RAW, V310_UNEMP_NEW, 1)
    if new_text == text:
        return 0
    assert _check_braces_balanced(new_text), "[Patch 72] DH_on_daily.txt unbalanced braces"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v310_dh_on_daily_unemployment_dirty_flag(out_mod: Path) -> list[str]:
    fp = out_mod / "common/on_actions/DH_on_daily.txt"
    if not fp.is_file():
        return []
    text, has_bom, _ = _read_text_meta(fp)
    errs: list[str] = []
    if has_bom:
        errs.append("[Patch 72] common/on_actions/DH_on_daily.txt must not have BOM")
    if not _check_braces_balanced(text):
        errs.append("[Patch 72] common/on_actions/DH_on_daily.txt unbalanced braces")
    if "update_unemployment_modifier = yes" in _strip_comments(text) and "DHGE_last_unemp_val" not in text:
        errs.append("[Patch 72] DH_on_daily.txt missing DHGE_last_unemp_val dirty-flag throttle")
    return errs


# ---------------------------------------------------------------------------
# Patch 73: common/characters/JAP.txt — wrap 5 advisor on_add blocks in OWNER
# ---------------------------------------------------------------------------

_JAP_OWNER_SPECS = (
    ("8", "JAP_add_toseiha_popularity_large"),
    ("7", "JAP_add_kodoha_popularity_large"),
    ("8", "JAP_add_toseiha_popularity_small"),
    ("9", "JAP_add_kantaiha_popularity_small"),
    ("10", "JAP_add_joyakuha_popularity_small"),
)


def _jap_on_add_old(fid: str, eff: str) -> str:
    return (
        "\t\t\ton_add = {\n"
        "\t\t\t\tif = {\n"
        "\t\t\t\t\tlimit = {\n"
        "\t\t\t\t\t\tset_temp_variable = {\n"
        f"\t\t\t\t\t\t\tfaction_id = {fid}\n"
        "\t\t\t\t\t\t}\n"
        "\t\t\t\t\t\thas_active_faction = yes\n"
        "\t\t\t\t\t}\n"
        f"\t\t\t\t\t{eff} = yes\n"
        "\t\t\t\t}\n"
        "\t\t\t}"
    )


def _jap_on_add_new(fid: str, eff: str) -> str:
    return (
        "\t\t\ton_add = {\n"
        "\t\t\t\tOWNER = {\n"
        "\t\t\t\t\tif = {\n"
        "\t\t\t\t\t\tlimit = {\n"
        "\t\t\t\t\t\t\tset_temp_variable = {\n"
        f"\t\t\t\t\t\t\t\tfaction_id = {fid}\n"
        "\t\t\t\t\t\t\t}\n"
        "\t\t\t\t\t\t\thas_active_faction = yes\n"
        "\t\t\t\t\t\t}\n"
        f"\t\t\t\t\t\t{eff} = yes\n"
        "\t\t\t\t\t}\n"
        "\t\t\t\t}\n"
        "\t\t\t}"
    )


def _patch_v310_jap_advisor_owner_scope(out_mod: Path) -> int:
    fp = out_mod / "common/characters/JAP.txt"
    if not fp.is_file():
        return 0
    text, _, nl = _read_text_meta(fp)
    new_text = text
    for fid, eff in _JAP_OWNER_SPECS:
        old = _jap_on_add_old(fid, eff)
        new = _jap_on_add_new(fid, eff)
        while old in new_text:
            new_text = new_text.replace(old, new, 1)
    if new_text == text:
        return 0
    assert _check_braces_balanced(new_text), "[Patch 73] common/characters/JAP.txt unbalanced braces"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v310_jap_advisor_owner_scope(out_mod: Path) -> list[str]:
    fp = out_mod / "common/characters/JAP.txt"
    if not fp.is_file():
        return []
    text, _, _ = _read_text_meta(fp)
    errs: list[str] = []
    if not _check_braces_balanced(text):
        errs.append("[Patch 73] common/characters/JAP.txt unbalanced braces")
    for fid, eff in _JAP_OWNER_SPECS:
        if _jap_on_add_old(fid, eff) in text:
            errs.append(f"[Patch 73] common/characters/JAP.txt unguarded on_add for {eff} (faction_id={fid})")
    return errs


# ---------------------------------------------------------------------------
# Patch 74: common/occupation_laws/occupation_laws.txt — non-core manpower realism
# ---------------------------------------------------------------------------

_OCC_LAW_REPLACEMENTS = (
    (
        "local_police_force_garrison",
        "\t\tresistance_damage_to_garrison\t= -0.5\n"
        "\t\tlocal_factories \t\t\t\t= 0.00\n"
        "\t\tlocal_resources \t\t\t\t= 0.00\n"
        "\t}",
        "\t\tresistance_damage_to_garrison\t= -0.5\n"
        "\t\tlocal_factories \t\t\t\t= 0.00\n"
        "\t\tlocal_resources \t\t\t\t= 0.00\n"
        "\t\tlocal_manpower \t\t\t\t\t= -0.15 # [v3.1.0]\n"
        "\t}",
    ),
    (
        "secret_police_oversight",
        "\t\tlocal_factories \t\t\t\t= 0.05\n"
        "\t\tlocal_resources \t\t\t\t= 0.05\n"
        "\t\tenemy_operative_detection_chance_over_occupied_tag = 1",
        "\t\tlocal_factories \t\t\t\t= 0.05\n"
        "\t\tlocal_resources \t\t\t\t= 0.05\n"
        "\t\tlocal_manpower \t\t\t\t\t= -0.25 # [v3.1.0]\n"
        "\t\tenemy_operative_detection_chance_over_occupied_tag = 1",
    ),
    (
        "military_governor_occupation",
        "\t\tlocal_resources \t\t\t= 0.10\n"
        "\t\tlocal_manpower \t\t\t\t= 0.08\n"
        "\t}",
        "\t\tlocal_resources \t\t\t= 0.10\n"
        "\t\tlocal_manpower \t\t\t\t= -0.35 # [v3.1.0]\n"
        "\t}",
    ),
    (
        "martial_law_occupation",
        "\t\t#local_factories \t\t\t\t= 0.0\n"
        "\t\tlocal_resources \t\t\t\t= 0.1\n"
        "\t}",
        "\t\t#local_factories \t\t\t\t= 0.0\n"
        "\t\tlocal_resources \t\t\t\t= 0.1\n"
        "\t\tlocal_manpower \t\t\t\t\t= -0.50 # [v3.1.0]\n"
        "\t}",
    ),
    (
        "forced_labor_occupation",
        "\t\tlocal_resources \t\t\t\t\t= 0.40\n"
        "\t\tlocal_factories \t\t\t\t\t= 0.05\n"
        "\t\trepair_speed_infrastructure_factor \t= 0.25",
        "\t\tlocal_resources \t\t\t\t\t= 0.40\n"
        "\t\tlocal_factories \t\t\t\t\t= 0.05\n"
        "\t\tlocal_manpower \t\t\t\t\t\t= -0.65 # [v3.1.0]\n"
        "\t\trepair_speed_infrastructure_factor \t= 0.25",
    ),
    (
        "harsh_quotas_occupation",
        "\t\tlocal_factories \t\t\t\t= 0.25\n"
        "\t\tlocal_resources \t\t\t\t= 0.05\n\n"
        "\t\trepair_speed_arms_factory_factor = 0.25",
        "\t\tlocal_factories \t\t\t\t= 0.25\n"
        "\t\tlocal_resources \t\t\t\t= 0.05\n"
        "\t\tlocal_manpower \t\t\t\t\t= -0.65 # [v3.1.0]\n\n"
        "\t\trepair_speed_arms_factory_factor = 0.25",
    ),
    (
        "brutally_oppressive_occupation",
        "\t\tlocal_resources \t\t\t\t= 0.10\n"
        "\t\tresistance_decay \t\t\t\t= 1.0\n"
        "\t}",
        "\t\tlocal_resources \t\t\t\t= 0.10\n"
        "\t\tlocal_manpower \t\t\t\t\t= -0.85 # [v3.1.0]\n"
        "\t\tresistance_decay \t\t\t\t= 1.0\n"
        "\t}",
    ),
)


def _patch_v310_occupation_laws_manpower(out_mod: Path) -> int:
    fp = out_mod / "common/occupation_laws/occupation_laws.txt"
    if not fp.is_file():
        return 0
    text, _, nl = _read_text_meta(fp)
    new_text = text
    for _law, old, new in _OCC_LAW_REPLACEMENTS:
        if old in new_text:
            new_text = new_text.replace(old, new, 1)
    if new_text == text:
        return 0
    assert _check_braces_balanced(new_text), "[Patch 74] occupation_laws.txt unbalanced braces"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v310_occupation_laws_manpower(out_mod: Path) -> list[str]:
    fp = out_mod / "common/occupation_laws/occupation_laws.txt"
    if not fp.is_file():
        return []
    text, _, _ = _read_text_meta(fp)
    errs: list[str] = []
    if not _check_braces_balanced(text):
        errs.append("[Patch 74] occupation_laws.txt unbalanced braces")
    for law, old, _new in _OCC_LAW_REPLACEMENTS:
        if old in text:
            errs.append(f"[Patch 74] occupation_laws.txt missing v3.1.0 local_manpower in {law}")
    return errs


# ---------------------------------------------------------------------------
# Patch 75: common/national_focus/united_nations_shared.txt — allow_branch & DHGE offsets
# ---------------------------------------------------------------------------

_UN_ALLOW_OLD = (
    "\tallow_branch = {\n"
    "\t\tNOT = { has_global_flag = World_War_3_Soviet_Victory_Total }\n"
    "\t}"
)
_UN_ALLOW_NEW = (
    "\tallow_branch = {\n"
    "\t\tNOT = { has_global_flag = World_War_3_Soviet_Victory_Total }\n"
    "\t\tOR = {\n"
    "\t\t\tdate > 1944.6.1\n"
    "\t\t\thas_global_flag = UN_Assembled\n"
    "\t\t\thas_global_flag = DHGE_act2_started\n"
    "\t\t\tAssembly_UN_Available = yes\n"
    "\t\t}\n"
    "\t}"
)
_UN_OFFSET_OLD = (
    "\toffset = {\n"
    "\t\tx = 9\n"
    "\t\ty = 8\n"
    "\t\ttrigger = { has_focus_tree = FRA_Democracy }\n"
    "\t}"
)
_UN_OFFSET_NEW = (
    "\toffset = {\n"
    "\t\tx = 9\n"
    "\t\ty = 8\n"
    "\t\ttrigger = { has_focus_tree = FRA_Democracy }\n"
    "\t}\n"
    "\t# [Shattered Dawn v3.1.0] Non-overlapping offsets (UN span x=1..21, disjoint from FORMEPI x=22..32)\n"
    "\toffset = {\n"
    "\t\tx = 0\n"
    "\t\ty = 28\n"
    "\t\ttrigger = { has_focus_tree = DHGE_USA_act1_new_deal }\n"
    "\t}\n"
    "\toffset = {\n"
    "\t\tx = 0\n"
    "\t\ty = 32\n"
    "\t\ttrigger = { has_focus_tree = DHGE_ENG_act1_national_gov }\n"
    "\t}\n"
    "\toffset = {\n"
    "\t\tx = 0\n"
    "\t\ty = 30\n"
    "\t\ttrigger = { has_focus_tree = DHGE_FRA_act1_valse }\n"
    "\t}"
)


def _patch_v310_united_nations_shared_mount(out_mod: Path) -> int:
    fp = out_mod / "common/national_focus/united_nations_shared.txt"
    if not fp.is_file():
        return 0
    text, _, nl = _read_text_meta(fp)
    new_text = text
    if _UN_ALLOW_OLD in new_text:
        new_text = new_text.replace(_UN_ALLOW_OLD, _UN_ALLOW_NEW, 1)
    if _UN_OFFSET_OLD in new_text and "DHGE_USA_act1_new_deal" not in new_text:
        new_text = new_text.replace(_UN_OFFSET_OLD, _UN_OFFSET_NEW, 1)
    if new_text == text:
        return 0
    assert _check_braces_balanced(new_text), "[Patch 75] united_nations_shared.txt unbalanced braces"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v310_united_nations_shared_mount(out_mod: Path) -> list[str]:
    fp = out_mod / "common/national_focus/united_nations_shared.txt"
    if not fp.is_file():
        return []
    text, _, _ = _read_text_meta(fp)
    errs: list[str] = []
    if not _check_braces_balanced(text):
        errs.append("[Patch 75] united_nations_shared.txt unbalanced braces")
    if _UN_ALLOW_OLD in text:
        errs.append("[Patch 75] united_nations_shared.txt missing v3.1.0 date/flag allow_branch gate")
    if "DHGE_USA_act1_new_deal" not in text or "DHGE_ENG_act1_national_gov" not in text or "DHGE_FRA_act1_valse" not in text:
        errs.append("[Patch 75] united_nations_shared.txt missing DHGE USA/ENG/FRA offset blocks")
    return errs


# ---------------------------------------------------------------------------
# Patch 76: Fix double-suffix BUL_scripted_triggers.txt.txt
# ---------------------------------------------------------------------------

def _patch_v310_bul_scripted_triggers_rename(out_mod: Path) -> int:
    bad = out_mod / "common/scripted_triggers/BUL_scripted_triggers.txt.txt"
    good = out_mod / "common/scripted_triggers/BUL_scripted_triggers.txt"
    if not bad.is_file():
        return 0
    raw, _, nl = _read_text_meta(bad)
    assert _check_braces_balanced(raw), "[Patch 76] BUL_scripted_triggers.txt.txt unbalanced braces"
    if not good.is_file():
        _write_text_meta(good, raw, force_bom=False, nl=nl)
    bad.unlink()
    return 1


def _verify_v310_bul_scripted_triggers_rename(out_mod: Path) -> list[str]:
    bad = out_mod / "common/scripted_triggers/BUL_scripted_triggers.txt.txt"
    if bad.is_file():
        return ["[Patch 76] Double-suffix common/scripted_triggers/BUL_scripted_triggers.txt.txt still present"]
    return []


# ---------------------------------------------------------------------------
# Patch 77: Bridge verified dead base major focus IDs & event completions
# ---------------------------------------------------------------------------

_BRIDGE_SUBDIRS = (
    "common/decisions",
    "common/characters",
    "common/ideas",
    "common/on_actions",
    "common/ai_strategy",
    "common/scripted_triggers",
    "common/scripted_effects",
    "common/units/names_divisions",
    "events",
)

_RE_HCF = re.compile(r"\bhas_completed_focus\s*=\s*([A-Za-z0-9_]+)\b")
_RE_CNF = re.compile(r"\b(complete_national_focus|unlock_national_focus)\s*=\s*([A-Za-z0-9_]+)\b")


def _transform_focus_bridge_line(
    line: str,
    semantic: dict[str, str],
    event_ids: dict[str, str],
    base_trees: dict[str, list[str]],
) -> str:
    # Split off trailing comment so comments are never mutated
    if "#" in line:
        code, comment = line.split("#", 1)
        cmt_part = "#" + comment
    else:
        code, cmt_part = line, ""

    # Skip already-bridged lines (strict idempotency marker in code)
    if "DHGE_bf_" in code:
        return line

    # 1. Guard complete_national_focus / unlock_national_focus for overridden base IDs
    if "complete_national_focus" in code or "unlock_national_focus" in code:
        def _rep_cnf(m: re.Match[str]) -> str:
            cmd, bid = m.group(1), m.group(2)
            if bid not in event_ids:
                return m.group(0)
            tag = event_ids[bid]
            btrees = base_trees.get(tag, [])
            if len(btrees) == 1:
                cond = f"has_focus_tree = {btrees[0]}"
            else:
                cond = "OR = { " + " ".join(f"has_focus_tree = {t}" for t in btrees) + " }"
            return f"if = {{ limit = {{ {cond} }} {cmd} = {bid} }} else = {{ set_country_flag = DHGE_bf_{bid} }}"

        if "has_focus_tree =" not in code:
            code = _RE_CNF.sub(_rep_cnf, code)

    # 2. Bridge has_completed_focus for verified semantic matches & event-completed IDs
    if "has_completed_focus" in code:
        def _rep_hcf(m: re.Match[str]) -> str:
            bid = m.group(1)
            did = semantic.get(bid)
            is_ev = bid in event_ids
            if not did and not is_ev:
                return m.group(0)
            # Idempotency check if already inside an inline OR with target did
            if did and f"has_completed_focus = {did}" in code:
                return m.group(0)
            parts = [f"has_completed_focus = {bid}"]
            if did:
                parts.append(f"has_completed_focus = {did}")
            if is_ev:
                parts.append(f"has_country_flag = DHGE_bf_{bid}")
            return "OR = { " + " ".join(parts) + " }"

        code = _RE_HCF.sub(_rep_hcf, code)

    return code + cmt_part


def _iter_bridge_target_files(out_mod: Path) -> list[Path]:
    files: list[Path] = []
    for sub in _BRIDGE_SUBDIRS:
        sd = out_mod / sub
        if not sd.is_dir():
            continue
        for fp in sorted(sd.rglob("*.txt")):
            name = fp.name
            if name.startswith("DHGE_") or name.startswith("zzz_DHGE_"):
                continue
            rel_l = fp.relative_to(out_mod).as_posix().lower()
            if rel_l in _SKIP_BASELINE_RELS:
                continue
            files.append(fp)
    return files


def _patch_v310_dead_base_focus_bridges(out_mod: Path) -> int:
    bmap = _load_bridge_map()
    semantic: dict[str, str] = bmap["semantic_has_completed_focus_bridge"]
    event_ids: dict[str, str] = bmap["event_complete_base_ids"]
    base_trees: dict[str, list[str]] = bmap["base_trees_by_tag"]
    target_keys = set(semantic.keys()) | set(event_ids.keys())

    changed_files = 0
    for fp in _iter_bridge_target_files(out_mod):
        text, has_bom, nl = _read_text_meta(fp)
        if "has_completed_focus" not in text and "national_focus" not in text:
            continue
        if not any(k in text for k in target_keys):
            continue
        old_lines = text.split("\n")
        new_lines = [
            _transform_focus_bridge_line(ln, semantic, event_ids, base_trees)
            for ln in old_lines
        ]
        new_text = "\n".join(new_lines)
        if new_text == text:
            continue
        assert _check_braces_balanced(new_text), f"[Patch 77] Unbalanced braces in {fp.relative_to(out_mod).as_posix()}"
        _write_text_meta(fp, new_text, force_bom=has_bom, nl=nl)
        changed_files += 1
    return changed_files


def _verify_v310_dead_base_focus_bridges(out_mod: Path) -> list[str]:
    bmap = _load_bridge_map()
    semantic: dict[str, str] = bmap["semantic_has_completed_focus_bridge"]
    event_ids: dict[str, str] = bmap["event_complete_base_ids"]
    base_trees: dict[str, list[str]] = bmap["base_trees_by_tag"]
    target_keys = set(semantic.keys()) | set(event_ids.keys())

    errs: list[str] = []
    for fp in _iter_bridge_target_files(out_mod):
        text, _, _ = _read_text_meta(fp)
        if "has_completed_focus" not in text and "national_focus" not in text:
            continue
        if not any(k in text for k in target_keys):
            continue
        rel = fp.relative_to(out_mod).as_posix()
        if not _check_braces_balanced(text):
            errs.append(f"[Patch 77] Unbalanced braces in {rel}")
            continue
        for i, ln in enumerate(text.split("\n"), 1):
            if _transform_focus_bridge_line(ln, semantic, event_ids, base_trees) != ln:
                errs.append(f"[Patch 77] Unbridged dead base focus ref at {rel}:{i}")
                break
    return errs


# ---------------------------------------------------------------------------
# Patch 78: common/characters/{HUN,SPA}.txt — Deputy_Leader layout dirty refresh
# ---------------------------------------------------------------------------

_DEP_ADD_OLD = (
    "\t\t\t\tOWNER = {\n"
    "\t\t\t\t\tset_variable = { incumbent_deputy_var = PREV.id }\n"
    "\t\t\t\t}"
)
_DEP_ADD_NEW = (
    "\t\t\t\tOWNER = {\n"
    "\t\t\t\t\tset_variable = { incumbent_deputy_var = PREV.id }\n"
    "\t\t\t\t\tmark_focus_tree_layout_dirty = yes\n"
    "\t\t\t\t}"
)
_DEP_REM_OLD = (
    "\t\t\t\tOWNER = {\n"
    "\t\t\t\t\tclear_variable = incumbent_deputy_var\n"
    "\t\t\t\t}"
)
_DEP_REM_NEW = (
    "\t\t\t\tOWNER = {\n"
    "\t\t\t\t\tclear_variable = incumbent_deputy_var\n"
    "\t\t\t\t\tmark_focus_tree_layout_dirty = yes\n"
    "\t\t\t\t}"
)


def _patch_v310_hun_spa_deputy_layout_dirty(out_mod: Path) -> int:
    changed = 0
    for rel in ("common/characters/HUN.txt", "common/characters/SPA.txt"):
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, _, nl = _read_text_meta(fp)
        new_text = text.replace(_DEP_ADD_OLD, _DEP_ADD_NEW).replace(_DEP_REM_OLD, _DEP_REM_NEW)
        if new_text == text:
            continue
        assert _check_braces_balanced(new_text), f"[Patch 78] {rel} unbalanced braces"
        _write_text_meta(fp, new_text, force_bom=False, nl=nl)
        changed += 1
    return changed


def _verify_v310_hun_spa_deputy_layout_dirty(out_mod: Path) -> list[str]:
    errs: list[str] = []
    for rel in ("common/characters/HUN.txt", "common/characters/SPA.txt"):
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, _, _ = _read_text_meta(fp)
        if not _check_braces_balanced(text):
            errs.append(f"[Patch 78] {rel} unbalanced braces")
        if _DEP_ADD_OLD in text or _DEP_REM_OLD in text:
            errs.append(f"[Patch 78] {rel} missing mark_focus_tree_layout_dirty in Deputy_Leader OWNER block")
    return errs


def apply_v310_wave0_patches(out_mod: Path) -> int:
    """Apply all v3.1.0 Wave-0 DH-base patches (72-78). Returns count of modified files."""
    total = 0
    total += _patch_v310_dh_on_daily_unemployment_dirty_flag(out_mod)
    total += _patch_v310_jap_advisor_owner_scope(out_mod)
    total += _patch_v310_occupation_laws_manpower(out_mod)
    total += _patch_v310_united_nations_shared_mount(out_mod)
    total += _patch_v310_bul_scripted_triggers_rename(out_mod)
    total += _patch_v310_dead_base_focus_bridges(out_mod)
    total += _patch_v310_hun_spa_deputy_layout_dirty(out_mod)
    return total


def verify_v310_wave0_patches(out_mod: Path) -> list[str]:
    """Verify all v3.1.0 Wave-0 DH-base patches (72-78) are intact."""
    errs: list[str] = []
    errs.extend(_verify_v310_dh_on_daily_unemployment_dirty_flag(out_mod))
    errs.extend(_verify_v310_jap_advisor_owner_scope(out_mod))
    errs.extend(_verify_v310_occupation_laws_manpower(out_mod))
    errs.extend(_verify_v310_united_nations_shared_mount(out_mod))
    errs.extend(_verify_v310_bul_scripted_triggers_rename(out_mod))
    errs.extend(_verify_v310_dead_base_focus_bridges(out_mod))
    errs.extend(_verify_v310_hun_spa_deputy_layout_dirty(out_mod))
    return errs
