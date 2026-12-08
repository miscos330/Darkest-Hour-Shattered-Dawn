"""Domain base-patch module: germany_europe (split from tools/dh_base_patch_specs.py in v3.1.0)."""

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


def _patch_bormann_act2_available(out_mod: Path) -> int:
    """Allow GER_Martin_Bormann_Deputy in Act II (jumpstart or post-load_focus_tree where GER_Chancellor_Hitler is absent)."""
    fp = out_mod / "common/characters/GER.txt"
    if not fp.is_file():
        return 0
    text, _, nl = _read_text_meta(fp)
    m = re.search(r"(?m)^([ \t]*GER_Martin_Bormann\s*=\s*\{)", text)
    if not m:
        return 0
    c_open = text.index("{", m.start())
    c_close = _find_matching_brace(text, c_open)
    if c_close < 0:
        return 0
    blk = text[m.start() : c_close + 1]
    if "DHGE_act2_jumpstart" in blk:
        return 0
    old = (
        "\t\t\tavailable = {\n"
        "\t\t\t\thas_completed_focus = GER_Chancellor_Hitler\n"
        "\t\t\t\tF_Minister_Allowed = yes\n"
        "\t\t\t}"
    )
    new = (
        "\t\t\tavailable = {\n"
        "\t\t\t\tOR = {\n"
        "\t\t\t\t\thas_completed_focus = GER_Chancellor_Hitler\n"
        "\t\t\t\t\thas_global_flag = DHGE_act2_active\n"
        "\t\t\t\t\thas_global_flag = DHGE_act2_jumpstart\n"
        "\t\t\t\t}\n"
        "\t\t\t\tF_Minister_Allowed = yes\n"
        "\t\t\t}"
    )
    if old not in blk:
        return 0
    new_blk = blk.replace(old, new, 1)
    new_text = text[: m.start()] + new_blk + text[c_close + 1 :]
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_bormann_act2_available(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "common/characters/GER.txt"
    if fp.is_file():
        text, has_bom, _ = _read_text_meta(fp)
        if has_bom:
            errs.append("common/characters/GER.txt must not have UTF-8 BOM")
        m = re.search(r"(?m)^([ \t]*GER_Martin_Bormann\s*=\s*\{)", text)
        if m:
            c_open = text.index("{", m.start())
            c_close = _find_matching_brace(text, c_open)
            if c_close > 0 and "DHGE_act2_jumpstart" not in text[m.start() : c_close + 1]:
                errs.append("Unpatched common/characters/GER.txt: GER_Martin_Bormann_Deputy lacks DHGE_act2_jumpstart available branch")
    return errs


# ---------------------------------------------------------------------------
# Patch 14 (v2.1.0 Europe & Act-II E1-E5):
#   - E1: GER_Anschluss.6 adds GER cores on all 12 verified Austrian states
#   - E2: operation_barbarossa_decision_launch_operation date > 1941.6.15 & add = 1000
#   - E3: YUG_Capitulation.1 transfers CRO/SER/MNT/MAC states BEFORE set_autonomy
#   - E4: ITA_Invite_Spain_to_the_Latin_Axis guards dynamic tag_alias SPN
#   - E5: USA_Operation_Husky.0 hoists Operation_Torch_Successful & country_exists = FFL
# ---------------------------------------------------------------------------

_AUS_CORE_STATES_1933: tuple[int, ...] = (4, 152, 153, 774, 973, 974, 977, 1197, 1201, 1416, 1651, 1732)


# Patch 14 retired in v4.6.0-s1 (events/ & decisions/ promoted to mod/)


def _patch_v221_europe_barbarossa_and_greece(out_mod: Path) -> int:
    patched = 0

    # --- 18a (E-1): common/decisions/_War_Room_Operations_decisions.txt ---
    fp_wr = out_mod / "common/decisions/_War_Room_Operations_decisions.txt"
    if fp_wr.is_file():
        text, _, nl = _read_text_meta(fp_wr)
        new_text = _upgrade_barbarossa_launch_ai(text)

        cat7_span = _locate_named_block(new_text, "war_room_operation_category_7", indent_pattern="")
        if cat7_span is not None:
            c7_s, c7_e = cat7_span
            cat7 = new_text[c7_s : c7_e + 1]
            dec_matches = list(re.finditer(r"(?m)^\t(operation_barbarossa_decision_[A-Za-z0-9_]+)\s*=\s*\{", cat7))
            for dm in reversed(dec_matches):
                d_name = dm.group(1)
                if d_name == "operation_barbarossa_decision_launch_operation":
                    continue
                d_open = cat7.index("{", dm.start())
                d_close = _find_matching_brace(cat7, d_open)
                if d_close < 0:
                    continue
                dblk = cat7[dm.start() : d_close + 1]
                ai_m = re.search(r"\bai_will_do\s*=\s*\{", dblk)
                if not ai_m:
                    continue
                ai_open = dblk.index("{", ai_m.start())
                ai_close = _find_matching_brace(dblk, ai_open)
                if ai_close < 0:
                    continue
                ai_blk = dblk[ai_m.start() : ai_close + 1]
                new_ai = ai_blk
                if d_name == "operation_barbarossa_decision_ready_the_reich_and_heer_for_a_protracted_war":
                    new_ai = new_ai.replace("date > 1941.8.1", "date > 1941.4.20")
                elif d_name in (
                    "operation_barbarossa_decision_begin_preparations_for_unternehmen_otto",
                    "operation_barbarossa_decision_initiate_aufbau_ost",
                ):
                    new_ai = re.sub(r"\bfactor\s*=\s*600\b", "factor = 2000", new_ai)
                    new_ai = new_ai.replace("date > 1941.8.1", "date > 1941.5.15")
                else:
                    new_ai = new_ai.replace("date > 1941.8.1", "date > 1941.5.15")
                if new_ai != ai_blk:
                    new_dblk = dblk[: ai_m.start()] + new_ai + dblk[ai_close + 1 :]
                    cat7 = cat7[: dm.start()] + new_dblk + cat7[d_close + 1 :]
            new_text = new_text[:c7_s] + cat7 + new_text[c7_e + 1 :]

        if new_text != text:
            _write_text_meta(fp_wr, new_text, force_bom=False, nl=nl)
            patched += 1

    # --- 18c (E-3): events/ITA_events.txt (ITA_Invasion_of_Greece.4 guard) ---
    fp_ita = out_mod / "events/ITA_events.txt"
    if fp_ita.is_file():
        text, _, nl = _read_text_meta(fp_ita)

        def _ita_gre4(blk: str) -> str:
            if "DHGE_greece_tripartite_partition_done" in _strip_comments(blk):
                return blk
            old_tr = (
                "\ttrigger = {\n"
                "\t\ttag = ITA\n"
                "\t\thas_government = fascist\n"
                "\t\tis_in_faction_with = GER\n"
                "\t\thas_global_flag = ITA_Historical_Invasion_of_Greece"
            )
            new_tr = (
                "\ttrigger = {\n"
                "\t\ttag = ITA\n"
                "\t\thas_government = fascist\n"
                "\t\tis_in_faction_with = GER\n"
                "\t\thas_global_flag = ITA_Historical_Invasion_of_Greece\n"
                "\t\tNOT = { has_global_flag = DHGE_greece_tripartite_partition_done }"
            )
            if old_tr in blk:
                return blk.replace(old_tr, new_tr, 1)
            return blk

        new_text = _transform_event_block(text, "ITA_Invasion_of_Greece.4", _ita_gre4)
        if new_text != text:
            _write_text_meta(fp_ita, new_text, force_bom=False, nl=nl)
            patched += 1

    # --- 18d (Patch 18-C, v2.2.2): common/scripted_triggers/_War_Room_Operations_scripted_triggers.txt ---
    fp_trig = out_mod / "common/scripted_triggers/_War_Room_Operations_scripted_triggers.txt"
    if fp_trig.is_file():
        text, _, nl = _read_text_meta(fp_trig)
        sym = "war_room_operation_decision_available_trigger_operation_barbarossa_decision_initiate_aufbau_ost"
        span = _locate_named_block(text, sym, indent_pattern="")
        if span is not None:
            s, e = span
            blk = text[s : e + 1]
            if "is_ai = yes" not in _strip_comments(blk):
                old_blk = (
                    f"{sym} = {{\n"
                    "\thas_not_launched_war_room_operation = yes\n"
                    "\thas_political_power > 49\n"
                    "\tset_temp_variable = { amount_of_money_to_check = 200 }\n"
                    "\thas_specific_amount_of_money_with_inflation_included = yes\n"
                    "}"
                )
                new_blk = (
                    f"{sym} = {{\n"
                    "\thas_not_launched_war_room_operation = yes\n"
                    "\thas_political_power > 49\n"
                    "\tOR = {\n"
                    "\t\tis_ai = yes\n"
                    "\t\tAND = {\n"
                    "\t\t\tset_temp_variable = { amount_of_money_to_check = 200 }\n"
                    "\t\t\thas_specific_amount_of_money_with_inflation_included = yes\n"
                    "\t\t}\n"
                    "\t}\n"
                    "}"
                )
                if blk == old_blk:
                    new_text = text[:s] + new_blk + text[e + 1 :]
                    _write_text_meta(fp_trig, new_text, force_bom=False, nl=nl)
                    patched += 1

    return patched


def _verify_v221_europe_barbarossa_and_greece(out_mod: Path) -> list[str]:
    errs: list[str] = []

    # 18a. _War_Room_Operations_decisions.txt
    fp_wr = out_mod / "common/decisions/_War_Room_Operations_decisions.txt"
    if fp_wr.is_file():
        text, has_bom, _ = _read_text_meta(fp_wr)
        if has_bom:
            errs.append("common/decisions/_War_Room_Operations_decisions.txt must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append("common/decisions/_War_Room_Operations_decisions.txt has unbalanced braces")
        nc = _strip_comments(text)
        launch_span = _locate_named_block(nc, "operation_barbarossa_decision_launch_operation")
        if launch_span is not None:
            lblk = nc[launch_span[0] : launch_span[1] + 1]
            if "add = 2500" not in lblk or "date > 1941.6.15" not in lblk or "date > 1941.8.1" in lblk:
                errs.append(
                    "Unpatched _War_Room_Operations_decisions.txt: operation_barbarossa_decision_launch_operation missing add = 2500 / date > 1941.6.15"
                )
        cat7_span = _locate_named_block(nc, "war_room_operation_category_7", indent_pattern="")
        if cat7_span is not None:
            cat7 = nc[cat7_span[0] : cat7_span[1] + 1]
            if "date > 1941.8.1" in cat7:
                errs.append(
                    "Unpatched _War_Room_Operations_decisions.txt: war_room_operation_category_7 still has active 'date > 1941.8.1'"
                )
            pro_span = _locate_named_block(
                cat7, "operation_barbarossa_decision_ready_the_reich_and_heer_for_a_protracted_war"
            )
            if pro_span is not None and "date > 1941.4.20" not in cat7[pro_span[0] : pro_span[1] + 1]:
                errs.append(
                    "Unpatched _War_Room_Operations_decisions.txt: protracted_war prep decision missing 'date > 1941.4.20'"
                )
            for req_dec in (
                "operation_barbarossa_decision_begin_preparations_for_unternehmen_otto",
                "operation_barbarossa_decision_initiate_aufbau_ost",
            ):
                r_span = _locate_named_block(cat7, req_dec)
                if r_span is not None and "factor = 2000" not in cat7[r_span[0] : r_span[1] + 1]:
                    errs.append(
                        f"Unpatched _War_Room_Operations_decisions.txt: {req_dec} missing 'factor = 2000'"
                    )

    # 18c. events/ITA_events.txt
    fp_ita = out_mod / "events/ITA_events.txt"
    if fp_ita.is_file():
        text, has_bom, _ = _read_text_meta(fp_ita)
        if has_bom:
            errs.append("events/ITA_events.txt must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append("events/ITA_events.txt has unbalanced braces")
        span = _locate_event_span(text, "ITA_Invasion_of_Greece.4")
        if span is not None:
            blk = _strip_comments(text[span[0] : span[1] + 1])
            if "DHGE_greece_tripartite_partition_done" not in blk:
                errs.append(
                    "Unpatched events/ITA_events.txt: ITA_Invasion_of_Greece.4 missing DHGE_greece_tripartite_partition_done guard"
                )

    # 18d (Patch 18-C, v2.2.2). common/scripted_triggers/_War_Room_Operations_scripted_triggers.txt
    fp_trig = out_mod / "common/scripted_triggers/_War_Room_Operations_scripted_triggers.txt"
    if fp_trig.is_file():
        text, has_bom, _ = _read_text_meta(fp_trig)
        if has_bom:
            errs.append("common/scripted_triggers/_War_Room_Operations_scripted_triggers.txt must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append("common/scripted_triggers/_War_Room_Operations_scripted_triggers.txt has unbalanced braces")
        nc = _strip_comments(text)
        sym = "war_room_operation_decision_available_trigger_operation_barbarossa_decision_initiate_aufbau_ost"
        span = _locate_named_block(nc, sym, indent_pattern="")
        if span is not None:
            blk = nc[span[0] : span[1] + 1]
            if (
                "is_ai = yes" not in blk
                or "has_specific_amount_of_money_with_inflation_included = yes" not in blk
            ):
                errs.append(
                    "Unpatched _War_Room_Operations_scripted_triggers.txt: initiate_aufbau_ost missing OR = { is_ai = yes ... } money guard"
                )

    return errs


# ---------------------------------------------------------------------------
# Patch 54 (v3.0.2): history/units/GER_SS_Waffen_Mech.txt — heavy_armor_company support
# ---------------------------------------------------------------------------
def _patch_v302_ger_ss_heavy_armor_company(out_mod: Path) -> int:
    fp = out_mod / "history/units/GER_SS_Waffen_Mech.txt"
    if not fp.is_file():
        return 0
    text, has_bom, nl = _read_text_meta(fp)
    old = (
        "\tsupport = {\n"
        "\t\tsignal_company = { x = 0 y = 0 }\n"
        "\t\tengineer = { x = 0 y = 1 }\n"
        "\t\tfield_hospital = { x = 0 y = 2 }\n"
        "\t\tlogistics_company = { x = 0 y = 3 }\n"
        "\t\tmaintenance_company = { x = 0 y = 4 }\n"
        "\t\tarmored_car_recon = { x = 1 y = 0 }\n"
        "\t}"
    )
    new = (
        "\tsupport = {\n"
        "\t\tsignal_company = { x = 0 y = 0 }\n"
        "\t\tengineer = { x = 0 y = 1 }\n"
        "\t\tfield_hospital = { x = 0 y = 2 }\n"
        "\t\tlogistics_company = { x = 0 y = 3 }\n"
        "\t\tmaintenance_company = { x = 0 y = 4 }\n"
        "\t\tarmored_car_recon = { x = 1 y = 0 }\n"
        "\t\theavy_armor_company = { x = 1 y = 1 }\n"
        "\t}"
    )
    new_text = text.replace(old, new, 1) if ("heavy_armor_company" not in text and old in text) else text
    if new_text == text and not has_bom:
        return 0
    assert _check_braces_balanced(new_text), "[Patch 54] GER_SS_Waffen_Mech.txt brace balance failed"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v302_ger_ss_heavy_armor_company(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "history/units/GER_SS_Waffen_Mech.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if has_bom:
        errs.append("[Patch 54] history/units/GER_SS_Waffen_Mech.txt must not have UTF-8 BOM")
    if not _check_braces_balanced(text):
        errs.append("[Patch 54] history/units/GER_SS_Waffen_Mech.txt has unbalanced braces")
        return errs
    nc = _strip_comments(text)
    if "armored_car_recon = { x = 1 y = 0 }" in nc and "heavy_armor_company = { x = 1 y = 1 }" not in nc:
        errs.append("[Patch 54] GER_SS_Waffen_Mech.txt missing heavy_armor_company = { x = 1 y = 1 }")
    return errs


# Patch 57 retired in v4.6.0-s1 (map/adjacency_rules.txt promoted to mod/)
