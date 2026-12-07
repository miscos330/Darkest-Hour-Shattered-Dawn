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


# ---------------------------------------------------------------------------
# Patch 27 (v2.4.1): common/ideas/_Economic_Policy.txt
#   Unlock mixed_economy & planned_economy for human SOV by replacing deleted
#   DH base focus SOV_Pragmatic_Approach_to_Target_Figures with date > 1936.1.1.
# ---------------------------------------------------------------------------

V241_SOV_ECON_GATE_OLD = (
    "\t\t\t\t\tOR = {\n"
    "\t\t\t\t\t\tNOT = { original_tag = SOV }\n"
    "\t\t\t\t\t\thas_completed_focus = SOV_Pragmatic_Approach_to_Target_Figures\n"
    "\t\t\t\t\t}"
)

V241_SOV_ECON_GATE_NEW = (
    "\t\t\t\t\t# [Shattered Dawn v2.4.1 Patch 27] Replaced removed focus SOV_Pragmatic_Approach_to_Target_Figures\n"
    "\t\t\t\t\tOR = {\n"
    "\t\t\t\t\t\tNOT = { original_tag = SOV }\n"
    "\t\t\t\t\t\tdate > 1936.1.1\n"
    "\t\t\t\t\t}"
)


def _patch_v241_sov_econ_policy_unlock(out_mod: Path) -> int:
    fp = out_mod / "common/ideas/_Economic_Policy.txt"
    if not fp.is_file():
        return 0
    text, has_bom, nl = _read_text_meta(fp)
    if V241_SOV_ECON_GATE_OLD in text:
        new_text = text.replace(V241_SOV_ECON_GATE_OLD, V241_SOV_ECON_GATE_NEW)
    elif has_bom:
        new_text = text
    else:
        return 0
    assert _check_braces_balanced(new_text), "common/ideas/_Economic_Policy.txt brace balance failed"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v241_sov_econ_policy_unlock(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "common/ideas/_Economic_Policy.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if has_bom:
        errs.append("common/ideas/_Economic_Policy.txt must not have UTF-8 BOM")
    if not _check_braces_balanced(text):
        errs.append("common/ideas/_Economic_Policy.txt has unbalanced braces")
        return errs
    nc = _strip_comments(text)
    if "SOV_Pragmatic_Approach_to_Target_Figures" in nc:
        errs.append(
            "[Patch 27] common/ideas/_Economic_Policy.txt still references removed focus "
            "SOV_Pragmatic_Approach_to_Target_Figures"
        )
    return errs


# ---------------------------------------------------------------------------
# Patch 40 (v3.0.1): events/ITA_events.txt — ITA_Egypt.1 Fall-of-Cairo Guard
# Prevents EGY whole-country Axis flip on single-state Cairo (446) dip;
# requires 446 + 447 (Nile Delta) + 773 (Suez) + 452 (NW Desert) and
# date > 1942.6.1 under historical focus.
# ---------------------------------------------------------------------------
V301_EGY_FLIP_MARKER = "# [Shattered Dawn v3.0.1 Patch 40] EGY Fall-of-Cairo Guard"


def _patch_v301_egy_flip_guard(out_mod: Path) -> int:
    fp = out_mod / "events/ITA_events.txt"
    if not fp.is_file():
        return 0
    text, has_bom, nl = _read_text_meta(fp)
    if V301_EGY_FLIP_MARKER in text:
        if has_bom:
            _write_text_meta(fp, text, force_bom=False, nl=nl)
            return 1
        return 0
    old = (
        "\ttrigger = {\n"
        "\t\ttag = ITA\n"
        "\t\thas_government = fascist\n"
        "\t\thas_war_with = EGY\n"
        "\t\tEGY = { is_subject_of = ENG }\n"
        "\t\t446 = { is_controlled_by_ROOT_or_ally = yes }\n"
        "\t}"
    )
    new = (
        f"\ttrigger = {{ {V301_EGY_FLIP_MARKER}\n"
        "\t\ttag = ITA\n"
        "\t\thas_government = fascist\n"
        "\t\thas_war_with = EGY\n"
        "\t\tEGY = { is_subject_of = ENG }\n"
        "\t\t446 = { is_controlled_by_ROOT_or_ally = yes }\n"
        "\t\t447 = { is_controlled_by_ROOT_or_ally = yes }\n"
        "\t\t773 = { is_controlled_by_ROOT_or_ally = yes }\n"
        "\t\t452 = { is_controlled_by_ROOT_or_ally = yes }\n"
        "\t\tOR = {\n"
        "\t\t\tis_historical_focus_on = no\n"
        "\t\t\tdate > 1942.6.1\n"
        "\t\t}\n"
        "\t}"
    )
    if old not in text:
        return 0
    new_text = text.replace(old, new, 1)
    assert _check_braces_balanced(new_text), "[Patch 40] events/ITA_events.txt brace balance failed"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v301_egy_flip_guard(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "events/ITA_events.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if has_bom:
        errs.append("[Patch 40] events/ITA_events.txt must not have UTF-8 BOM")
    if not _check_braces_balanced(text):
        errs.append("[Patch 40] events/ITA_events.txt has unbalanced braces")
        return errs
    nc = _strip_comments(text)
    m = re.search(r"(?m)^country_event\s*=\s*\{\s*\n\s*id\s*=\s*ITA_Egypt\.1\b", nc)
    if m:
        c_end = _find_matching_brace(nc, nc.index("{", m.start()))
        blk = nc[m.start() : c_end + 1] if c_end > 0 else ""
        for sid in ("446", "447", "773", "452"):
            if f"{sid} = {{ is_controlled_by_ROOT_or_ally = yes }}" not in blk:
                errs.append(f"[Patch 40] ITA_Egypt.1 missing required state control check {sid}")
        if "date > 1942.6.1" not in blk:
            errs.append("[Patch 40] ITA_Egypt.1 missing date > 1942.6.1 historical guard")
    return errs


def _patch_v302_sov_events_and_nuke_test(out_mod: Path) -> int:
    fp = out_mod / "events/SOV_events.txt"
    if not fp.is_file():
        return 0
    text, has_bom, nl = _read_text_meta(fp)
    new_text = text

    for idx in range(1, 12):
        pat = rf"^country_event\s*=\s*\{{\s*\n\s*id\s*=\s*SOV_Generals_Promotions\.{idx}\b"

        def _fix_promo(blk: str) -> str:
            return re.sub(r"(?m)^(\s*)original_tag\s*=\s*SOV\b", r"\1tag = SOV", blk, count=1)

        new_text = _patch_named_block(new_text, pat, _fix_promo)

    roko_old = (
        "\t\t\tSOV_Konstantin_Rokossovsky = {\n"
        "\t\t\t\tset_character_flag = corps_commander_unlocked\n"
        "\t\t\t}"
    )
    roko_new = (
        "\t\t\tif = {\n"
        "\t\t\t\tlimit = { has_character = SOV_Konstantin_Rokossovsky }\n"
        "\t\t\t\tSOV_Konstantin_Rokossovsky = {\n"
        "\t\t\t\t\tset_character_flag = corps_commander_unlocked\n"
        "\t\t\t\t}\n"
        "\t\t\t}"
    )

    def _fix_roko(blk: str) -> str:
        if "has_character = SOV_Konstantin_Rokossovsky" in blk or roko_old not in blk:
            return blk
        return blk.replace(roko_old, roko_new, 1)

    new_text = _patch_named_block(
        new_text,
        r"^country_event\s*=\s*\{\s*\n\s*id\s*=\s*SOV_Generals_Promotions\.7\b",
        _fix_roko,
    )

    semi_old = "\t\tlaunch_nuke = {\n\t\t\tstate = 1785 # Semipalatinsk Test Site"
    semi_new = (
        "\t\t1785 = {\n"
        "\t\t\tset_state_flag = nuclear_test_site\n"
        "\t\t}\n"
        "\t\tlaunch_nuke = {\n"
        "\t\t\tstate = 1785 # Semipalatinsk Test Site"
    )

    def _fix_semi(blk: str) -> str:
        if "nuclear_test_site" in blk or semi_old not in blk:
            return blk
        return blk.replace(semi_old, semi_new, 1)

    new_text = _patch_named_block(
        new_text,
        r"^country_event\s*=\s*\{\s*\n\s*id\s*=\s*SOV_Nuclear_Bomb\.2\b",
        _fix_semi,
    )

    if new_text == text and not has_bom:
        return 0
    assert _check_braces_balanced(new_text), "[Patch 42] events/SOV_events.txt brace balance failed"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v302_sov_events_and_nuke_test(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "events/SOV_events.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if has_bom:
        errs.append("[Patch 42] events/SOV_events.txt must not have UTF-8 BOM")
    if not _check_braces_balanced(text):
        errs.append("[Patch 42] events/SOV_events.txt has unbalanced braces")
        return errs
    nc = _strip_comments(text)
    for idx in range(1, 12):
        m = re.search(rf"(?m)^country_event\s*=\s*\{{\s*\n\s*id\s*=\s*SOV_Generals_Promotions\.{idx}\b", nc)
        if not m:
            continue
        end = _find_matching_brace(nc, nc.index("{", m.start()))
        blk = nc[m.start() : end + 1] if end > 0 else ""
        if re.search(r"\boriginal_tag\s*=\s*SOV\b", blk):
            errs.append(f"[Patch 42] SOV_Generals_Promotions.{idx} still uses original_tag = SOV")
        if idx == 7 and "SOV_Konstantin_Rokossovsky" in blk and "has_character = SOV_Konstantin_Rokossovsky" not in blk:
            errs.append("[Patch 42] SOV_Generals_Promotions.7 missing has_character = SOV_Konstantin_Rokossovsky guard")
    m_nuke = re.search(r"(?m)^country_event\s*=\s*\{\s*\n\s*id\s*=\s*SOV_Nuclear_Bomb\.2\b", nc)
    if m_nuke:
        end = _find_matching_brace(nc, nc.index("{", m_nuke.start()))
        blk = nc[m_nuke.start() : end + 1] if end > 0 else ""
        if "state = 1785" in blk and "nuclear_test_site" not in blk:
            errs.append("[Patch 42] SOV_Nuclear_Bomb.2 missing 1785 nuclear_test_site flag")
    return errs


# ---------------------------------------------------------------------------
# Patch 43 (v3.0.2): events/_Misc_Flavor_events.txt — AtrocityEvents.5.B OR guard
# ---------------------------------------------------------------------------
def _patch_v302_atrocity_5b_or_guard(out_mod: Path) -> int:
    fp = out_mod / "events/_Misc_Flavor_events.txt"
    if not fp.is_file():
        return 0
    text, has_bom, nl = _read_text_meta(fp)
    old = (
        "\toption = {\n"
        "\t\tname = AtrocityEvents.5.B\n"
        "\t\ttrigger = {\n"
        "\t\t\ttag = SOV\n"
        "\t\t\tis_ally_with = SOV\n"
        "\t\t}\n"
        "\t}"
    )
    new = (
        "\toption = {\n"
        "\t\tname = AtrocityEvents.5.B\n"
        "\t\ttrigger = {\n"
        "\t\t\tOR = {\n"
        "\t\t\t\ttag = SOV\n"
        "\t\t\t\tis_ally_with = SOV\n"
        "\t\t\t}\n"
        "\t\t}\n"
        "\t}"
    )
    new_text = text.replace(old, new, 1) if old in text else text
    if new_text == text and not has_bom:
        return 0
    assert _check_braces_balanced(new_text), "[Patch 43] events/_Misc_Flavor_events.txt brace balance failed"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v302_atrocity_5b_or_guard(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "events/_Misc_Flavor_events.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if has_bom:
        errs.append("[Patch 43] events/_Misc_Flavor_events.txt must not have UTF-8 BOM")
    if not _check_braces_balanced(text):
        errs.append("[Patch 43] events/_Misc_Flavor_events.txt has unbalanced braces")
        return errs
    nc = _strip_comments(text)
    if re.search(
        r"name\s*=\s*AtrocityEvents\.5\.B\s+trigger\s*=\s*\{\s*tag\s*=\s*SOV\s+is_ally_with\s*=\s*SOV\s*\}",
        nc,
        re.S,
    ):
        errs.append("[Patch 43] AtrocityEvents.5.B trigger missing OR = { tag = SOV is_ally_with = SOV }")
    return errs


# ---------------------------------------------------------------------------
# Patch 49 (v3.0.2): common/decisions/SOV_decisions.txt
#   (a) Spec A: guard SOV_Launch_Operatsiya_Sochuvstviye vs Allied PER
#   (b) Spec H: SOV_Occupy_Lithuania add missing LIT state claims (11/189/965 + cond 188)
# ---------------------------------------------------------------------------
def _patch_v302_sov_decisions_persia_and_lit_claims(out_mod: Path) -> int:
    fp = out_mod / "common/decisions/SOV_decisions.txt"
    if not fp.is_file():
        return 0
    text, has_bom, nl = _read_text_meta(fp)
    new_text = text

    per_va_old = (
        "\t\tvisible = {\n"
        "\t\t\toriginal_tag = SOV\n"
        "\t\t\tcountry_exists = PER\n"
        "\t\t\tENG = {\n"
        "\t\t\t\thas_capitulated = no\n"
        "\t\t\t\tis_subject = no\n"
        "\t\t\t}\n"
        "\t\t}\n"
        "\t\tavailable = {\n"
        "\t\t\thas_war_with = GER\n"
        "\t\t\tIRQ = {\n"
        "\t\t\t\tis_subject_of = ENG\n"
        "\t\t\t}\n"
        "\t\t}"
    )
    per_va_new = (
        "\t\tvisible = {\n"
        "\t\t\toriginal_tag = SOV\n"
        "\t\t\tcountry_exists = PER\n"
        "\t\t\tNOT = { has_global_flag = Invasion_of_Persia }\n"
        "\t\t\tPER = {\n"
        "\t\t\t\tNOT = { is_in_faction_with = ENG }\n"
        "\t\t\t\tNOT = { is_in_faction_with = USA }\n"
        "\t\t\t\tNOT = { is_subject_of = ENG }\n"
        "\t\t\t\tNOT = { is_subject_of = USA }\n"
        "\t\t\t}\n"
        "\t\t\tENG = {\n"
        "\t\t\t\thas_capitulated = no\n"
        "\t\t\t\tis_subject = no\n"
        "\t\t\t}\n"
        "\t\t}\n"
        "\t\tavailable = {\n"
        "\t\t\thas_war_with = GER\n"
        "\t\t\tNOT = { has_war_with = ENG }\n"
        "\t\t\tIRQ = {\n"
        "\t\t\t\tis_subject_of = ENG\n"
        "\t\t\t}\n"
        "\t\t\tPER = {\n"
        "\t\t\t\tNOT = { is_in_faction_with = ENG }\n"
        "\t\t\t\tNOT = { is_in_faction_with = USA }\n"
        "\t\t\t\tNOT = { is_subject_of = ENG }\n"
        "\t\t\t\tNOT = { is_subject_of = USA }\n"
        "\t\t\t}\n"
        "\t\t}"
    )
    per_rem_old = (
        "\t\tremove_effect = {\n"
        "\t\t\tset_global_flag = Invasion_of_Persia\n"
        "\t\t\tdeclare_war_on = {\n"
        "\t\t\t\ttarget = PER\n"
        "\t\t\t\ttype = take_state\n"
        "\t\t\t\tgenerator = {\n"
        "\t\t\t\t\t419\n"
        "\t\t\t\t\t895\n"
        "\t\t\t\t\t420\n"
        "\t\t\t\t\t416\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t\tENG = {\n"
        "\t\t\t\tdeclare_war_on = {\n"
        "\t\t\t\t\ttarget = PER\n"
        "\t\t\t\t\ttype = take_state\n"
        "\t\t\t\t\tgenerator = {\n"
        "\t\t\t\t\t\t413\n"
        "\t\t\t\t\t\t1545\n"
        "\t\t\t\t\t\t412\n"
        "\t\t\t\t\t}\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}"
    )
    per_rem_new = (
        "\t\tremove_effect = {\n"
        "\t\t\tif = {\n"
        "\t\t\t\tlimit = {\n"
        "\t\t\t\t\tcountry_exists = PER\n"
        "\t\t\t\t\tNOT = { has_war_with = ENG }\n"
        "\t\t\t\t\tPER = {\n"
        "\t\t\t\t\t\tNOT = { is_in_faction_with = ENG }\n"
        "\t\t\t\t\t\tNOT = { is_in_faction_with = USA }\n"
        "\t\t\t\t\t\tNOT = { is_subject_of = ENG }\n"
        "\t\t\t\t\t\tNOT = { is_subject_of = USA }\n"
        "\t\t\t\t\t}\n"
        "\t\t\t\t}\n"
        "\t\t\t\tset_global_flag = Invasion_of_Persia\n"
        "\t\t\t\tdeclare_war_on = {\n"
        "\t\t\t\t\ttarget = PER\n"
        "\t\t\t\t\ttype = take_state\n"
        "\t\t\t\t\tgenerator = {\n"
        "\t\t\t\t\t\t419\n"
        "\t\t\t\t\t\t895\n"
        "\t\t\t\t\t\t420\n"
        "\t\t\t\t\t\t416\n"
        "\t\t\t\t\t}\n"
        "\t\t\t\t}\n"
        "\t\t\t\tENG = {\n"
        "\t\t\t\t\tdeclare_war_on = {\n"
        "\t\t\t\t\t\ttarget = PER\n"
        "\t\t\t\t\t\ttype = take_state\n"
        "\t\t\t\t\t\tgenerator = {\n"
        "\t\t\t\t\t\t\t413\n"
        "\t\t\t\t\t\t\t1545\n"
        "\t\t\t\t\t\t\t412\n"
        "\t\t\t\t\t\t}\n"
        "\t\t\t\t\t}\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}"
    )

    def _fix_per(blk: str) -> str:
        if per_va_old in blk:
            blk = blk.replace(per_va_old, per_va_new, 1)
        if per_rem_old in blk:
            blk = blk.replace(per_rem_old, per_rem_new, 1)
        return blk

    new_text = _patch_named_block(new_text, r"^\tSOV_Launch_Operatsiya_Sochuvstviye\s*=\s*\{", _fix_per)

    lit_old = (
        "\t\tcomplete_effect = {\n"
        "\t\t\tLIT = {\n"
        "\t\t\t\tcountry_event = {\n"
        "\t\t\t\t\tdays = 1\n"
        "\t\t\t\t\tid = SOV_Lithuania.3\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}\n"
        "\t}"
    )
    lit_new = (
        "\t\tcomplete_effect = {\n"
        "\t\t\tLIT = {\n"
        "\t\t\t\tcountry_event = {\n"
        "\t\t\t\t\tdays = 1\n"
        "\t\t\t\t\tid = SOV_Lithuania.3\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t\thidden_effect = {\n"
        "\t\t\t\tadd_state_claim = 11\n"
        "\t\t\t\tadd_state_claim = 189\n"
        "\t\t\t\tadd_state_claim = 965\n"
        "\t\t\t\tif = {\n"
        "\t\t\t\t\tlimit = { 188 = { is_owned_by = LIT } }\n"
        "\t\t\t\t\tadd_state_claim = 188\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}\n"
        "\t}"
    )
    new_text = _patch_named_block(
        new_text,
        r"^\tSOV_Occupy_Lithuania\s*=\s*\{",
        lambda blk: blk if "add_state_claim = 11" in blk else blk.replace(lit_old, lit_new, 1),
    )

    if new_text == text and not has_bom:
        return 0
    assert _check_braces_balanced(new_text), "[Patch 49] common/decisions/SOV_decisions.txt brace balance failed"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v302_sov_decisions_persia_and_lit_claims(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "common/decisions/SOV_decisions.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if has_bom:
        errs.append("[Patch 49] common/decisions/SOV_decisions.txt must not have UTF-8 BOM")
    if not _check_braces_balanced(text):
        errs.append("[Patch 49] common/decisions/SOV_decisions.txt has unbalanced braces")
        return errs
    nc = _strip_comments(text)
    m_per = re.search(r"(?m)^\tSOV_Launch_Operatsiya_Sochuvstviye\s*=\s*\{", nc)
    if m_per:
        end = _find_matching_brace(nc, nc.index("{", m_per.start()))
        blk = nc[m_per.start() : end + 1] if end > 0 else ""
        if "is_in_faction_with = ENG" not in blk or "is_subject_of = USA" not in blk:
            errs.append("[Patch 49] SOV_Launch_Operatsiya_Sochuvstviye missing Allied PER guard")
    m_lit = re.search(r"(?m)^\tSOV_Occupy_Lithuania\s*=\s*\{", nc)
    if m_lit:
        end = _find_matching_brace(nc, nc.index("{", m_lit.start()))
        blk = nc[m_lit.start() : end + 1] if end > 0 else ""
        for sid in ("11", "189", "965"):
            if f"add_state_claim = {sid}" not in blk:
                errs.append(f"[Patch 49] SOV_Occupy_Lithuania missing add_state_claim = {sid}")
    return errs


# ---------------------------------------------------------------------------
# Patch 67 (v3.0.3): Axis timeline timing patches
#   - events/SOV_events.txt: SOV_Molotov_Ribbentrop.1 date > 1939.9.16
#   - common/decisions/ITA_decisions.txt: ITA_Demand_Islands_from_Greece unified tree & date > 1940.10.8
#   (NOTE: GER_focus.txt is FROZEN and intentionally NOT patched here.)
# ---------------------------------------------------------------------------

V303_SOV_MR1_OLD = (
    "\ttrigger = {\n"
    "\t\toriginal_tag = SOV\n"
    "\t\thas_global_flag = Molotov_Ribbentrop_Signed\n"
    "\t\tPOL = {\n"
    "\t\t\tsurrender_progress > 0.3\n"
    "\t\t}\n"
    "\t}"
)
V303_SOV_MR1_NEW = (
    "\ttrigger = {\n"
    "\t\toriginal_tag = SOV\n"
    "\t\thas_global_flag = Molotov_Ribbentrop_Signed\n"
    "\t\tPOL = {\n"
    "\t\t\texists = yes\n"
    "\t\t\thas_capitulated = no\n"
    "\t\t\tNOT = { has_war_with = SOV }\n"
    "\t\t\tOR = {\n"
    "\t\t\t\tAND = {\n"
    "\t\t\t\t\tis_historical_focus_on = no\n"
    "\t\t\t\t\tsurrender_progress > 0.3\n"
    "\t\t\t\t}\n"
    "\t\t\t\tAND = {\n"
    "\t\t\t\t\tdate > 1939.9.16\n"
    "\t\t\t\t\thas_war_with = GER\n"
    "\t\t\t\t}\n"
    "\t\t\t\tsurrender_progress > 0.85\n"
    "\t\t\t}\n"
    "\t\t}\n"
    "\t}"
)
V303_ITA_GRE_OLD = (
    "\tITA_Demand_Islands_from_Greece = {\n"
    "\t\ticon = GFX_decision_ITA_Ultimatum_To_Greece\n"
    "\t\tfire_only_once = yes\n"
    "\t\tvisible = {\n"
    "\t\t\thas_completed_focus = ITA_Expand_Our_Influence\n"
    "\t\t\thas_government = fascist\n"
    "\t\t}\n"
    "\t\tavailable = {\n"
    "\t\t\tALB = { is_subject_of = ROOT }\n"
    "\t\t\tcountry_exists = GRE\n"
    "\t\t\tGRE = {\n"
    "\t\t\t\tis_subject = no\n"
    "\t\t\t\thas_war = no\n"
    "\t\t\t\tNOT = {\n"
    "\t\t\t\t\tis_in_faction_with = ITA\n"
    "\t\t\t\t}\n"
    "\t\t\t}\n"
    "\t\t}\n"
    "\t\tcost = 20\n"
    "\t\tdays_remove = 10\n"
    "\t\tcomplete_effect = {\n"
    "\t\t\tset_country_flag = ITA_Invasion_of_Greece\n"
    "\t\t}\n"
    "\t\tremove_effect = {\n"
    "\t\t\tcountry_event = {\n"
    "\t\t\t\tid = ITA_Invasion_of_Greece.1\n"
    "\t\t\t\tdays = 1\n"
    "\t\t\t}\n"
    "\t\t}\n"
    "\t\tai_will_do = {\n"
    "\t\t\tbase = 0\n"
    "\t\t\tmodifier = {\n"
    "\t\t\t\tadd = 500\n"
    "\t\t\t\tdate > 1940.10.28\n"
    "\t\t\t\tOR = {\n"
    "\t\t\t\t\tALB = { is_subject_of = ROOT }\n"
    "\t\t\t\t\tALB = {\n"
    "\t\t\t\t\t\texists = no\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t}\n"
    "\t\t\t\tNOT = {\n"
    "\t\t\t\t\thas_war_with = FRA\n"
    "\t\t\t\t}\n"
    "\t\t\t}\n"
    "\t\t}\n"
    "\t}"
)
V303_ITA_GRE_NEW = (
    "\tITA_Demand_Islands_from_Greece = {\n"
    "\t\ticon = GFX_decision_ITA_Ultimatum_To_Greece\n"
    "\t\tfire_only_once = yes\n"
    "\t\tvisible = {\n"
    "\t\t\tOR = {\n"
    "\t\t\t\thas_completed_focus = ITA_Expand_Our_Influence\n"
    "\t\t\t\thas_completed_focus = DHGE_ITA_pact_of_steel_cavallero\n"
    "\t\t\t\thas_completed_focus = DHGE_ITA_parallel_war_greece_egypt\n"
    "\t\t\t}\n"
    "\t\t\thas_government = fascist\n"
    "\t\t}\n"
    "\t\tavailable = {\n"
    "\t\t\tOR = {\n"
    "\t\t\t\tALB = { is_subject_of = ROOT }\n"
    "\t\t\t\tcontrols_state = 44\n"
    "\t\t\t}\n"
    "\t\t\tcountry_exists = GRE\n"
    "\t\t\tGRE = {\n"
    "\t\t\t\tis_subject = no\n"
    "\t\t\t\thas_war = no\n"
    "\t\t\t\tNOT = {\n"
    "\t\t\t\t\tis_in_faction_with = ITA\n"
    "\t\t\t\t}\n"
    "\t\t\t}\n"
    "\t\t}\n"
    "\t\tcost = 20\n"
    "\t\tdays_remove = 10\n"
    "\t\tcomplete_effect = {\n"
    "\t\t\tset_country_flag = ITA_Invasion_of_Greece\n"
    "\t\t}\n"
    "\t\tremove_effect = {\n"
    "\t\t\tcountry_event = {\n"
    "\t\t\t\tid = ITA_Invasion_of_Greece.1\n"
    "\t\t\t\tdays = 1\n"
    "\t\t\t}\n"
    "\t\t}\n"
    "\t\tai_will_do = {\n"
    "\t\t\tbase = 0\n"
    "\t\t\tmodifier = {\n"
    "\t\t\t\tadd = 500\n"
    "\t\t\t\tdate > 1940.10.8\n"
    "\t\t\t\tNOT = { has_global_flag = ITA_Historical_Invasion_of_Greece }\n"
    "\t\t\t\tNOT = { has_global_flag = DHGE_v303_ita_gre_scheduled }\n"
    "\t\t\t\tOR = {\n"
    "\t\t\t\t\tALB = { is_subject_of = ROOT }\n"
    "\t\t\t\t\tcontrols_state = 44\n"
    "\t\t\t\t\tALB = {\n"
    "\t\t\t\t\t\texists = no\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t}\n"
    "\t\t\t\tNOT = {\n"
    "\t\t\t\t\thas_war_with = FRA\n"
    "\t\t\t\t}\n"
    "\t\t\t}\n"
    "\t\t}\n"
    "\t}"
)


def _patch_v303_axis_sov_pol_and_ita_gre_timing(out_mod: Path) -> int:
    changed = 0
    sov_fp = out_mod / "events/SOV_events.txt"
    if sov_fp.is_file():
        text, has_bom, nl = _read_text_meta(sov_fp)
        if V303_SOV_MR1_OLD in text:
            new_text = text.replace(V303_SOV_MR1_OLD, V303_SOV_MR1_NEW, 1)
            assert _check_braces_balanced(new_text), "[Patch 67] events/SOV_events.txt brace balance failed"
            _write_text_meta(sov_fp, new_text, force_bom=False, nl=nl)
            changed += 1
        elif has_bom:
            _write_text_meta(sov_fp, text, force_bom=False, nl=nl)
            changed += 1

    ita_fp = out_mod / "common/decisions/ITA_decisions.txt"
    if ita_fp.is_file():
        text, has_bom, nl = _read_text_meta(ita_fp)
        if V303_ITA_GRE_OLD in text:
            new_text = text.replace(V303_ITA_GRE_OLD, V303_ITA_GRE_NEW, 1)
            assert _check_braces_balanced(new_text), "[Patch 67] common/decisions/ITA_decisions.txt brace balance failed"
            _write_text_meta(ita_fp, new_text, force_bom=False, nl=nl)
            changed += 1
        elif has_bom:
            _write_text_meta(ita_fp, text, force_bom=False, nl=nl)
            changed += 1
    return changed


def _verify_v303_axis_sov_pol_and_ita_gre_timing(out_mod: Path) -> list[str]:
    errs: list[str] = []
    sov_fp = out_mod / "events/SOV_events.txt"
    if sov_fp.is_file():
        text, has_bom, _ = _read_text_meta(sov_fp)
        if has_bom:
            errs.append("[Patch 67] events/SOV_events.txt must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append("[Patch 67] events/SOV_events.txt has unbalanced braces")
        else:
            sp = _locate_event_span(text, "SOV_Molotov_Ribbentrop.1")
            if sp is not None and "date > 1939.9.16" not in _strip_comments(text[sp[0] : sp[1] + 1]):
                errs.append("[Patch 67] SOV_Molotov_Ribbentrop.1 missing date > 1939.9.16 gate")
    ita_fp = out_mod / "common/decisions/ITA_decisions.txt"
    if ita_fp.is_file():
        text, has_bom, _ = _read_text_meta(ita_fp)
        if has_bom:
            errs.append("[Patch 67] common/decisions/ITA_decisions.txt must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append("[Patch 67] common/decisions/ITA_decisions.txt has unbalanced braces")
        elif V303_ITA_GRE_OLD in text:
            errs.append("[Patch 67] ITA_Demand_Islands_from_Greece still has legacy focus/date > 1940.10.28 gate")
    return errs
