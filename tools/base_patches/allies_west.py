"""Domain base-patch module: allies_west (split from tools/dh_base_patch_specs.py in v3.1.0)."""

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



def _patch_scw_faction_lock(out_mod: Path) -> int:
    """Fix DH SPA_La_Guerra_Civil self-cancelling NOT={A B} bug and close the 2-day SCW faction gap."""
    patched = 0

    # 11c. common/ideas/SPA.txt
    fp_idea = out_mod / "common/ideas/SPA.txt"
    if fp_idea.is_file():
        text, _, nl = _read_text_meta(fp_idea)
        old_idea = (
            "\t\tSPA_La_Guerra_Civil = {\n"
            "\t\t\tpicture = SPA_Spanish_Civil_War\n"
            "\t\t\tcancel = {\n"
            "\t\t\t\tNOT = {\n"
            "\t\t\t\t\thas_war_with = SPA\n"
            "\t\t\t\t\thas_war_with = SPN\n"
            "\t\t\t\t}\n"
            "\t\t\t}\n"
            "\t\t\tmodifier = {\n"
            "\t\t\t\twar_support_factor = 0.20\n"
            "\t\t\t\tproduction_speed_buildings_factor = -0.15\n"
            "\t\t\t\tindustrial_capacity_factory = -0.15\n"
            "\t\t\t\tproduction_factory_max_efficiency_factor = -0.15\n"
            "\t\t\t\tresearch_speed_factor = 0.1\n"
            "\t\t\t}\n"
            "\t\t\trule = {\n"
            "\t\t\t\tcan_join_factions = no\n"
            "\t\t\t}\n"
            "\t\t}"
        )
        new_idea = (
            "\t\tSPA_La_Guerra_Civil = {\n"
            "\t\t\tpicture = SPA_Spanish_Civil_War\n"
            "\t\t\tcancel = {\n"
            "\t\t\t\tNOT = {\n"
            "\t\t\t\t\tany_enemy_country = {\n"
            "\t\t\t\t\t\toriginal_tag = SPA\n"
            "\t\t\t\t\t}\n"
            "\t\t\t\t}\n"
            "\t\t\t}\n"
            "\t\t\tmodifier = {\n"
            "\t\t\t\twar_support_factor = 0.20\n"
            "\t\t\t\tproduction_speed_buildings_factor = -0.15\n"
            "\t\t\t\tindustrial_capacity_factory = -0.15\n"
            "\t\t\t\tproduction_factory_max_efficiency_factor = -0.15\n"
            "\t\t\t\tresearch_speed_factor = 0.1\n"
            "\t\t\t\tai_get_ally_desire_factor = -10000\n"
            "\t\t\t}\n"
            "\t\t\trule = {\n"
            "\t\t\t\tcan_join_factions = no\n"
            "\t\t\t\tcan_create_factions = no\n"
            "\t\t\t}\n"
            "\t\t}"
        )
        if old_idea in text:
            _write_text_meta(fp_idea, text.replace(old_idea, new_idea, 1), force_bom=False, nl=nl)
            patched += 1

    # 11d. events/SPA_events.txt
    fp_ev = out_mod / "events/SPA_events.txt"
    if fp_ev.is_file():
        text, _, nl = _read_text_meta(fp_ev)
        new_text = text
        m1 = re.search(r"(?m)^country_event\s*=\s*\{\s*\n\s*id\s*=\s*SPA_Civil_War_Outbreak\.1\b", new_text)
        if m1:
            e1_open = new_text.index("{", m1.start())
            e1_close = _find_matching_brace(new_text, e1_open)
            if e1_close > 0:
                eblk = new_text[m1.start() : e1_close + 1]
                if "leave_faction = yes" not in _strip_comments(eblk):
                    old_war = (
                        "\t\t\tSPN = {\n"
                        "\t\t\t\tset_province_controller = 14875\n"
                        "\t\t\t\tdeclare_war_on = {\n"
                        "\t\t\t\t\ttarget = SPA\n"
                        "\t\t\t\t\ttype = civil_war\n"
                        "\t\t\t\t}\n"
                        "\t\t\t}"
                    )
                    new_war = (
                        old_war
                        + "\n\t\t\tSPA = {"
                        + "\n\t\t\t\tif = { limit = { is_in_faction = yes } leave_faction = yes }"
                        + "\n\t\t\t\tadd_ideas = SPA_La_Guerra_Civil"
                        + "\n\t\t\t}"
                        + "\n\t\t\tSPN = {"
                        + "\n\t\t\t\tif = { limit = { is_in_faction = yes } leave_faction = yes }"
                        + "\n\t\t\t\tadd_ideas = SPA_La_Guerra_Civil"
                        + "\n\t\t\t}"
                    )
                    if old_war in eblk:
                        eblk = eblk.replace(old_war, new_war, 1)
                        new_text = new_text[: m1.start()] + eblk + new_text[e1_close + 1 :]
        if new_text != text:
            _write_text_meta(fp_ev, new_text, force_bom=False, nl=nl)
            patched += 1

    return patched


def _verify_scw_faction_lock(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp_idea = out_mod / "common/ideas/SPA.txt"
    if fp_idea.is_file():
        text, has_bom, _ = _read_text_meta(fp_idea)
        if has_bom:
            errs.append("common/ideas/SPA.txt must not have UTF-8 BOM")
        nc = _strip_comments(text)
        if "any_enemy_country" not in nc or "can_create_factions = no" not in nc:
            errs.append("Unpatched common/ideas/SPA.txt: SPA_La_Guerra_Civil missing any_enemy_country cancel / faction lock")
    fp_ev = out_mod / "events/SPA_events.txt"
    if fp_ev.is_file():
        text, has_bom, _ = _read_text_meta(fp_ev)
        if has_bom:
            errs.append("events/SPA_events.txt must not have UTF-8 BOM")
        m1 = re.search(r"(?m)^country_event\s*=\s*\{\s*\n\s*id\s*=\s*SPA_Civil_War_Outbreak\.1\b", _strip_comments(text))
        if m1:
            nc = _strip_comments(text)
            e1_close = _find_matching_brace(nc, nc.index("{", m1.start()))
            if e1_close > 0:
                blk1 = nc[m1.start() : e1_close + 1]
                if "leave_faction = yes" not in blk1 or "add_ideas = SPA_La_Guerra_Civil" not in blk1:
                    errs.append("Unpatched events/SPA_events.txt: SPA_Civil_War_Outbreak.1 missing immediate SCW faction lock")
    return errs

_SCW_RESIDUAL_NOT_RE = re.compile(
    r"NOT\s*=\s*\{\s*has_war_with\s*=\s*SPA\s+has_war_with\s*=\s*SPN\s*\}"
)


def _patch_scw_residual_not_guards(out_mod: Path) -> int:
    """Fix remaining NOT = { has_war_with = SPA has_war_with = SPN } guards in SPA.txt & ITA_decisions.txt."""
    patched = 0

    # 12a-1. common/ideas/SPA.txt (SPA_Disorganised_Command_Structure)
    fp_spa = out_mod / "common/ideas/SPA.txt"
    if fp_spa.is_file():
        text, _, nl = _read_text_meta(fp_spa)
        old_spa = (
            "\t\t\tcancel = {\n"
            "\t\t\t\tNOT = {\n"
            "\t\t\t\t\thas_war_with = SPA\n"
            "\t\t\t\t\thas_war_with = SPN\n"
            "\t\t\t\t}\n"
            "\t\t\t}"
        )
        new_spa = (
            "\t\t\tcancel = {\n"
            "\t\t\t\tNOT = {\n"
            "\t\t\t\t\tany_enemy_country = {\n"
            "\t\t\t\t\t\toriginal_tag = SPA\n"
            "\t\t\t\t\t}\n"
            "\t\t\t\t}\n"
            "\t\t\t}"
        )
        if old_spa in text:
            _write_text_meta(fp_spa, text.replace(old_spa, new_spa), force_bom=False, nl=nl)
            patched += 1

    # 12a-2. common/decisions/ITA_decisions.txt (all Italian SCW intervention decisions, L2893-L3288)
    fp_ita = out_mod / "common/decisions/ITA_decisions.txt"
    if fp_ita.is_file():
        text, _, nl = _read_text_meta(fp_ita)
        old_ita = (
            "\t\t\tNOT = {\n"
            "\t\t\t\thas_war_with = SPA\n"
            "\t\t\t\thas_war_with = SPN\n"
            "\t\t\t}"
        )
        new_ita = (
            "\t\t\tNOT = {\n"
            "\t\t\t\tany_enemy_country = {\n"
            "\t\t\t\t\toriginal_tag = SPA\n"
            "\t\t\t\t}\n"
            "\t\t\t}"
        )
        if old_ita in text:
            _write_text_meta(fp_ita, text.replace(old_ita, new_ita), force_bom=False, nl=nl)
            patched += 1

    return patched


def _verify_scw_residual_not_guards(out_mod: Path) -> list[str]:
    errs: list[str] = []
    for rel in ("common/ideas/SPA.txt", "common/decisions/ITA_decisions.txt"):
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, _ = _read_text_meta(fp)
        if has_bom:
            errs.append(f"{rel} must not have UTF-8 BOM")
        if _SCW_RESIDUAL_NOT_RE.search(_strip_comments(text)):
            errs.append(
                f"Unpatched {rel}: residual NOT = {{ has_war_with = SPA has_war_with = SPN }} still present"
            )
    return errs


def _patch_v220_colonial_events(out_mod: Path) -> int:
    patched = 0

    # --- 17a. events/FRA_events.txt (4 hunks) ---
    fp_fra = out_mod / "events/FRA_events.txt"
    if fp_fra.is_file():
        text, _, nl = _read_text_meta(fp_fra)
        new_text = text

        def _fra_fp8(blk: str) -> str:
            if "[DHGE-v220-col]" in blk:
                return blk
            return re.sub(
                r"([ \t]*)every_owned_state\s*=\s*\{\s*\n"
                r"[ \t]*limit\s*=\s*\{\s*\n"
                r"[ \t]*is_core_of\s*=\s*ALG\s*\n"
                r"[ \t]*\}\s*\n"
                r"[ \t]*add_dynamic_modifier\s*=\s*\{\s*modifier\s*=\s*FRA_Integrated_Algeria\s*\}\s*\n"
                r"[ \t]*\}",
                (
                    r"\1# [DHGE-v220-col] Support ALG as colonial subject of FRA\n"
                    r"\1every_state = {\n"
                    r"\1\tlimit = {\n"
                    r"\1\t\tis_core_of = ALG\n"
                    r"\1\t\tOR = {\n"
                    r"\1\t\t\tis_owned_by = ROOT\n"
                    r"\1\t\t\tOWNER = { is_subject_of = ROOT }\n"
                    r"\1\t\t}\n"
                    r"\1\t}\n"
                    r"\1\tadd_dynamic_modifier = { modifier = FRA_Integrated_Algeria }\n"
                    r"\1}"
                ),
                blk,
                count=1,
            )

        def _fra_hatay1(blk: str) -> str:
            if "[DHGE-v220-col]" in blk:
                return blk
            return re.sub(
                r"(?m)^([ \t]*)owns_state\s*=\s*803[ \t]*$",
                (
                    r"\1# [DHGE-v220-col] Support SYR holding 803 as French subject\n"
                    r"\1OR = {\n"
                    r"\1\towns_state = 803\n"
                    r"\1\tSYR = { is_subject_of = FRA owns_state = 803 }\n"
                    r"\1}"
                ),
                blk,
                count=1,
            )

        def _fra_ac3(blk: str) -> str:
            if "[DHGE-v220-col]" in blk:
                return blk
            return re.sub(
                r"([ \t]*)annex_country\s*=\s*\{\s*\n"
                r"[ \t]*target\s*=\s*ALG\s*\n"
                r"[ \t]*transfer_troops\s*=\s*yes\s*\n"
                r"[ \t]*\}\s*\n"
                r"[ \t]*set_capital\s*=\s*\{\s*state\s*=\s*459\s*\}",
                (
                    r"\1# [DHGE-v220-col] Guard ALG annex for CPU-Saver compatibility\n"
                    r"\1if = {\n"
                    r"\1\tlimit = { country_exists = ALG }\n"
                    r"\1\tannex_country = {\n"
                    r"\1\t\ttarget = ALG\n"
                    r"\1\t\ttransfer_troops = yes\n"
                    r"\1\t}\n"
                    r"\1}\n"
                    r"\1if = {\n"
                    r"\1\tlimit = { owns_state = 459 }\n"
                    r"\1\tset_capital = { state = 459 }\n"
                    r"\1}"
                ),
                blk,
                count=1,
            )

        def _fra_torch4(blk: str) -> str:
            if "[DHGE-v220-col]" in blk:
                return blk
            return re.sub(
                r"([ \t]*)set_capital\s*=\s*\{\s*\n"
                r"[ \t]*state\s*=\s*459[^\n]*\n"
                r"[ \t]*\}",
                (
                    r"\1# [DHGE-v220-col] Ensure FFL owns 459 before moving capital to Algiers\n"
                    r"\1if = {\n"
                    r"\1\tlimit = { ALG = { exists = yes OR = { is_subject_of = VIC is_subject_of = FFL } } }\n"
                    r"\1\tannex_country = { target = ALG transfer_troops = yes }\n"
                    r"\1}\n"
                    r"\1if = {\n"
                    r"\1\tlimit = { owns_state = 459 }\n"
                    r"\1\tset_capital = { state = 459 }\n"
                    r"\1}"
                ),
                blk,
                count=1,
            )

        new_text = _transform_event_block(new_text, "FRA_Front_Populaire_1936.8", _fra_fp8)
        new_text = _transform_event_block(new_text, "FRA_Hatay.1", _fra_hatay1)
        new_text = _transform_event_block(new_text, "FRA_Africa_Commission.3", _fra_ac3)
        new_text = _transform_event_block(new_text, "FFL_Operation_Torch.4", _fra_torch4)
        if new_text != text:
            _write_text_meta(fp_fra, new_text, force_bom=False, nl=nl)
            patched += 1

    # --- 17b. events/ITA_events.txt (5 hunks) ---
    fp_ita = out_mod / "events/ITA_events.txt"
    if fp_ita.is_file():
        text, _, nl = _read_text_meta(fp_ita)
        new_text = text

        def _ita_eth33(blk: str) -> str:
            if "[DHGE-v220-col]" in blk:
                return blk
            return re.sub(
                r"([ \t]*)every_owned_state\s*=\s*\{\s*\n"
                r"[ \t]*limit\s*=\s*\{\s*\n"
                r"[ \t]*is_core_of\s*=\s*SOM[ \t]*\n"
                r"[ \t]*\}",
                (
                    r"\1# [DHGE-v220-col] Support SOM as Italian Governatorato subject\n"
                    r"\1every_state = {\n"
                    r"\1\tlimit = {\n"
                    r"\1\t\tis_core_of = SOM\n"
                    r"\1\t\tOR = {\n"
                    r"\1\t\t\tis_owned_by = ROOT\n"
                    r"\1\t\t\tOWNER = { is_subject_of = ROOT }\n"
                    r"\1\t\t}\n"
                    r"\1\t}"
                ),
                blk,
                count=1,
            )

        def _ita_col4(blk: str) -> str:
            if "[DHGE-v220-col]" in blk:
                return blk
            return re.sub(
                r"([ \t]*)every_owned_state\s*=\s*\{\s*\n"
                r"[ \t]*limit\s*=\s*\{\s*\n"
                r"[ \t]*is_core_of\s*=\s*LBA[ \t]*\n"
                r"[ \t]*impassable\s*=\s*no[ \t]*\n"
                r"[ \t]*\}\s*\n"
                r"[ \t]*add_compliance\s*=\s*10[ \t]*\n"
                r"[ \t]*\}",
                (
                    r"\1# [DHGE-v220-col] Support LBA as Italian Governatorato subject\n"
                    r"\1every_state = {\n"
                    r"\1\tlimit = {\n"
                    r"\1\t\tis_core_of = LBA\n"
                    r"\1\t\timpassable = no\n"
                    r"\1\t\tOR = {\n"
                    r"\1\t\t\tis_owned_by = ROOT\n"
                    r"\1\t\t\tOWNER = { is_subject_of = ROOT }\n"
                    r"\1\t\t}\n"
                    r"\1\t}\n"
                    r"\1\tadd_compliance = 10\n"
                    r"\1}\n"
                    r"\1if = {\n"
                    r"\1\tlimit = { LBA = { is_subject_of = ROOT } }\n"
                    r"\1\tLBA = { add_stability = 0.05 }\n"
                    r"\1}"
                ),
                blk,
                count=1,
            )

        def _ita_col5(blk: str) -> str:
            if "[DHGE-v220-col]" in blk:
                return blk
            return re.sub(
                r"([ \t]*)if\s*=\s*\{\s*\n"
                r"[ \t]*limit\s*=\s*\{\s*\n"
                r"[ \t]*is_owned_by\s*=\s*ITA[ \t]*\n"
                r"[ \t]*\}\s*\n"
                r"[ \t]*transfer_state_to\s*=\s*AOI",
                (
                    r"\1if = {\n"
                    r"\1\tlimit = {\n"
                    r"\1\t\t# [DHGE-v220-col] Merge ERI & SOM subjects into AOI on Ethiopia victory\n"
                    r"\1\t\tOR = {\n"
                    r"\1\t\t\tis_owned_by = ITA\n"
                    r"\1\t\t\tis_owned_by = ERI\n"
                    r"\1\t\t\tis_owned_by = SOM\n"
                    r"\1\t\t}\n"
                    r"\1\t\tOWNER = {\n"
                    r"\1\t\t\tOR = {\n"
                    r"\1\t\t\t\ttag = ITA\n"
                    r"\1\t\t\t\tis_subject_of = ITA\n"
                    r"\1\t\t\t}\n"
                    r"\1\t\t}\n"
                    r"\1\t}\n"
                    r"\1\ttransfer_state_to = AOI"
                ),
                blk,
                count=1,
            )

        def _ita_lib1(blk: str) -> str:
            if "[DHGE-v220-col]" in blk:
                return blk
            blk2 = re.sub(
                r"([ \t]*)ENG\s*=\s*\{\s*\n"
                r"[ \t]*owns_state\s*=\s*853[ \t]*\n"
                r"[ \t]*\}",
                (
                    r"\1# [DHGE-v220-col] Support SUD holding 853 as British subject\n"
                    r"\1OR = {\n"
                    r"\1\tENG = { owns_state = 853 }\n"
                    r"\1\tSUD = { is_subject_of = ENG owns_state = 853 }\n"
                    r"\1}"
                ),
                blk,
                count=1,
            )
            blk2 = re.sub(
                r"(?m)^([ \t]*)transfer_state\s*=\s*853[ \t]*$",
                (
                    r"\1# [DHGE-v220-col] Route Sarra (853) to LBA when active as ITA subject\n"
                    r"\1if = {\n"
                    r"\1\tlimit = { LBA = { exists = yes is_subject_of = ITA } }\n"
                    r"\1\tLBA = { transfer_state = 853 }\n"
                    r"\1}\n"
                    r"\1else = {\n"
                    r"\1\ttransfer_state = 853\n"
                    r"\1}"
                ),
                blk2,
                count=1,
            )
            return blk2

        def _ita_lib2(blk: str) -> str:
            if "[DHGE-v220-col]" in blk:
                return blk
            blk2 = re.sub(
                r"([ \t]*)FRA\s*=\s*\{\s*\n"
                r"[ \t]*owns_state\s*=\s*854[ \t]*\n"
                r"[ \t]*\}",
                (
                    r"\1# [DHGE-v220-col] Support AEF holding 854 as French subject\n"
                    r"\1OR = {\n"
                    r"\1\tFRA = { owns_state = 854 }\n"
                    r"\1\tAEF = { is_subject_of = FRA owns_state = 854 }\n"
                    r"\1}"
                ),
                blk,
                count=1,
            )
            blk2 = re.sub(
                r"(?m)^([ \t]*)transfer_state\s*=\s*854[ \t]*$",
                (
                    r"\1# [DHGE-v220-col] Route Aouzou (854) to LBA when active as ITA subject\n"
                    r"\1if = {\n"
                    r"\1\tlimit = { LBA = { exists = yes is_subject_of = ITA } }\n"
                    r"\1\tLBA = { transfer_state = 854 }\n"
                    r"\1}\n"
                    r"\1else = {\n"
                    r"\1\ttransfer_state = 854\n"
                    r"\1}"
                ),
                blk2,
                count=1,
            )
            return blk2

        new_text = _transform_event_block(new_text, "ITA_Ethiopian_War.33", _ita_eth33)
        new_text = _transform_event_block(new_text, "ITA_Colonial.4", _ita_col4)
        new_text = _transform_event_block(new_text, "ITA_Colonial.5", _ita_col5)
        new_text = _transform_event_block(new_text, "ITA_Libyan_Concessions.1", _ita_lib1)
        new_text = _transform_event_block(new_text, "ITA_Libyan_Concessions.2", _ita_lib2)
        if new_text != text:
            _write_text_meta(fp_ita, new_text, force_bom=False, nl=nl)
            patched += 1

    # --- 17c. events/_UN_events.txt (2 hunks: PGR & ADN parity) ---
    fp_un = out_mod / "events/_UN_events.txt"
    if fp_un.is_file():
        text, _, nl = _read_text_meta(fp_un)
        new_text = text
        if "[DHGE-v220-col]" not in new_text:
            # Both UN decolonization OR blocks list BHR / KUW / QAT / UAE sequentially
            new_text = re.sub(
                r"(?m)^([ \t]*tag\s*=\s*BHR[ \t]*\n"
                r"[ \t]*tag\s*=\s*KUW[ \t]*\n"
                r"[ \t]*tag\s*=\s*QAT[ \t]*\n"
                r"([ \t]*)tag\s*=\s*UAE[ \t]*)$",
                (
                    r"\1\n"
                    r"\2# [DHGE-v220-col] Consolidated Gulf (PGR) & Aden (ADN) UN parity\n"
                    r"\2tag = PGR\n"
                    r"\2tag = ADN"
                ),
                new_text,
            )
        if new_text != text:
            _write_text_meta(fp_un, new_text, force_bom=False, nl=nl)
            patched += 1

    # --- 17d. events/JAP_events.txt (2 hunks: JAP_Surrender.1 & JAP_Surrender.2) ---
    fp_jap = out_mod / "events/JAP_events.txt"
    if fp_jap.is_file():
        text, _, nl = _read_text_meta(fp_jap)
        new_text = text

        def _jap_surr1(blk: str) -> str:
            if "[DHGE-v220-col]" in blk:
                return blk
            return re.sub(
                r"(?m)^([ \t]*)# Kuril Islands and Sakhalin[ \t]*$",
                (
                    r"\1# [DHGE-v220-col] Resolve Japanese colonial subjects (TWG, KWT, NYO) on surrender\n"
                    r"\1hidden_effect = {\n"
                    r"\1\tif = {\n"
                    r"\1\t\tlimit = { TWG = { exists = yes is_subject_of = JAP } CHI = { exists = yes } }\n"
                    r"\1\t\tCHI = { annex_country = { target = TWG transfer_troops = no } }\n"
                    r"\1\t}\n"
                    r"\1\tif = {\n"
                    r"\1\t\tlimit = { KWT = { exists = yes is_subject_of = JAP } CHI = { exists = yes } }\n"
                    r"\1\t\tCHI = { transfer_state = 745 }\n"
                    r"\1\t}\n"
                    r"\1\tif = {\n"
                    r"\1\t\tlimit = { NYO = { exists = yes is_subject_of = JAP } USA = { exists = yes has_war_with = JAP } }\n"
                    r"\1\t\tUSA = { set_autonomy = { target = NYO autonomy_state = DHGE_AUTONOMY_UN_Trusteeship end_wars = no end_civil_wars = no } }\n"
                    r"\1\t}\n"
                    r"\1}\n"
                    r"\1# Kuril Islands and Sakhalin"
                ),
                blk,
                count=1,
            )

        def _jap_surr2(blk: str) -> str:
            if "[DHGE-v220-col]" in blk:
                return blk
            return re.sub(
                r"([ \t]*if\s*=\s*\{\s*\n"
                r"[ \t]*limit\s*=\s*\{\s*\n"
                r"[ \t]*SWK\s*=\s*\{\s*is_subject_of\s*=\s*ROOT\s*\}\s*\n"
                r"[ \t]*\}\s*\n"
                r"[ \t]*country_event\s*=\s*\{\s*id\s*=\s*SWK_Dissolution\.1[^\n]*\}\s*\n"
                r"([ \t]*)\})",
                (
                    r"\1\n"
                    r"\2# [DHGE-v220-col] Restore BNB if seized by JAP before surrender\n"
                    r"\2if = {\n"
                    r"\2\tlimit = { BNB = { exists = yes is_subject_of = JAP } }\n"
                    r"\2\tset_autonomy = { target = BNB autonomy_state = AUTONOMY_Protectorate end_wars = no end_civil_wars = no }\n"
                    r"\2}"
                ),
                blk,
                count=1,
            )

        new_text = _transform_event_block(new_text, "JAP_Surrender.1", _jap_surr1)
        new_text = _transform_event_block(new_text, "JAP_Surrender.2", _jap_surr2)
        if new_text != text:
            _write_text_meta(fp_jap, new_text, force_bom=False, nl=nl)
            patched += 1

    # --- 17e. events/ENG_events.txt (1 hunk: ENG_Indian_Reform.2 BRM guard) ---
    fp_eng = out_mod / "events/ENG_events.txt"
    if fp_eng.is_file():
        text, _, nl = _read_text_meta(fp_eng)
        new_text = text

        def _eng_ind2(blk: str) -> str:
            if "[DHGE-v220-col]" in blk:
                return blk
            return re.sub(
                r"([ \t]*)set_autonomy\s*=\s*\{\s*\n"
                r"[ \t]*target\s*=\s*BRM\s*\n"
                r"[ \t]*autonomy_state\s*=\s*AUTONOMY_Colony\s*\n"
                r"[ \t]*\}\s*\n"
                r"[ \t]*BRM\s*=\s*\{\s*\n"
                r"[ \t]*every_core_state\s*=\s*\{\s*\n"
                r"[ \t]*limit\s*=\s*\{\s*\n"
                r"[ \t]*is_owned_by\s*=\s*RAJ\s*\n"
                r"[ \t]*\}\s*\n"
                r"[ \t]*transfer_state_to\s*=\s*BRM\s*\n"
                r"[ \t]*\}\s*\n"
                r"[ \t]*\}",
                (
                    r"\1# [DHGE-v220-col] Guard Burma separation when already split by DHGE_col.1\n"
                    r"\1if = {\n"
                    r"\1\tlimit = { BRM = { exists = no } }\n"
                    r"\1\tBRM = {\n"
                    r"\1\t\tevery_core_state = {\n"
                    r"\1\t\t\tlimit = {\n"
                    r"\1\t\t\t\tis_owned_by = RAJ\n"
                    r"\1\t\t\t}\n"
                    r"\1\t\t\ttransfer_state_to = BRM\n"
                    r"\1\t\t}\n"
                    r"\1\t}\n"
                    r"\1\tset_autonomy = {\n"
                    r"\1\t\ttarget = BRM\n"
                    r"\1\t\tautonomy_state = AUTONOMY_Colony\n"
                    r"\1\t}\n"
                    r"\1}"
                ),
                blk,
                count=1,
            )

        new_text = _transform_event_block(new_text, "ENG_Indian_Reform.2", _eng_ind2)
        if new_text != text:
            _write_text_meta(fp_eng, new_text, force_bom=False, nl=nl)
            patched += 1

    return patched


def _verify_v220_colonial_events(out_mod: Path) -> list[str]:
    errs: list[str] = []

    def _ev_nc(text: str, event_id: str) -> str | None:
        span = _locate_event_span(text, event_id)
        if span is None:
            return None
        return _strip_comments(text[span[0] : span[1] + 1])

    # 17a. events/FRA_events.txt
    fp_fra = out_mod / "events/FRA_events.txt"
    if fp_fra.is_file():
        text, has_bom, _ = _read_text_meta(fp_fra)
        if has_bom:
            errs.append("events/FRA_events.txt must not have UTF-8 BOM")
        b = _ev_nc(text, "FRA_Front_Populaire_1936.8")
        if b is not None and "OWNER = { is_subject_of = ROOT }" not in b:
            errs.append("Unpatched FRA_events.txt: FRA_Front_Populaire_1936.8 missing ALG subject scope")
        b = _ev_nc(text, "FRA_Hatay.1")
        if b is not None and "SYR = { is_subject_of = FRA owns_state = 803 }" not in b:
            errs.append("Unpatched FRA_events.txt: FRA_Hatay.1 missing SYR 803 subject trigger")
        b = _ev_nc(text, "FRA_Africa_Commission.3")
        if b is not None and "country_exists = ALG" not in b:
            errs.append("Unpatched FRA_events.txt: FRA_Africa_Commission.3 missing country_exists = ALG guard")
        b = _ev_nc(text, "FFL_Operation_Torch.4")
        if b is not None and "owns_state = 459" not in b:
            errs.append("Unpatched FRA_events.txt: FFL_Operation_Torch.4 missing ALG/459 capital guard")

    # 17b. events/ITA_events.txt
    fp_ita = out_mod / "events/ITA_events.txt"
    if fp_ita.is_file():
        text, has_bom, _ = _read_text_meta(fp_ita)
        if has_bom:
            errs.append("events/ITA_events.txt must not have UTF-8 BOM")
        b = _ev_nc(text, "ITA_Ethiopian_War.33")
        if b is not None and "OWNER = { is_subject_of = ROOT }" not in b:
            errs.append("Unpatched ITA_events.txt: ITA_Ethiopian_War.33 missing SOM subject scope")
        b = _ev_nc(text, "ITA_Colonial.4")
        if b is not None and "OWNER = { is_subject_of = ROOT }" not in b:
            errs.append("Unpatched ITA_events.txt: ITA_Colonial.4 missing LBA subject scope")
        b = _ev_nc(text, "ITA_Colonial.5")
        if b is not None and ("is_owned_by = ERI" not in b or "is_owned_by = SOM" not in b):
            errs.append("Unpatched ITA_events.txt: ITA_Colonial.5 missing ERI/SOM AOI merge")
        b = _ev_nc(text, "ITA_Libyan_Concessions.1")
        if b is not None and ("SUD = { is_subject_of = ENG owns_state = 853 }" not in b or "LBA = { transfer_state = 853 }" not in b):
            errs.append("Unpatched ITA_events.txt: ITA_Libyan_Concessions.1 missing SUD/LBA 853 support")
        b = _ev_nc(text, "ITA_Libyan_Concessions.2")
        if b is not None and ("AEF = { is_subject_of = FRA owns_state = 854 }" not in b or "LBA = { transfer_state = 854 }" not in b):
            errs.append("Unpatched ITA_events.txt: ITA_Libyan_Concessions.2 missing AEF/LBA 854 support")

    # 17c. events/_UN_events.txt
    fp_un = out_mod / "events/_UN_events.txt"
    if fp_un.is_file():
        text, has_bom, _ = _read_text_meta(fp_un)
        if has_bom:
            errs.append("events/_UN_events.txt must not have UTF-8 BOM")
        nc = _strip_comments(text)
        bhr_blocks = len(re.findall(r"tag\s*=\s*BHR\s+tag\s*=\s*KUW\s+tag\s*=\s*QAT\s+tag\s*=\s*UAE", nc))
        if bhr_blocks > 0:
            pgr_cnt = len(re.findall(r"\btag\s*=\s*PGR\b", nc))
            adn_cnt = len(re.findall(r"\btag\s*=\s*ADN\b", nc))
            if pgr_cnt < bhr_blocks or adn_cnt < bhr_blocks:
                errs.append(
                    f"Unpatched events/_UN_events.txt: expected >= {bhr_blocks} PGR/ADN entries, found PGR={pgr_cnt}, ADN={adn_cnt}"
                )

    # 17d. events/JAP_events.txt
    fp_jap = out_mod / "events/JAP_events.txt"
    if fp_jap.is_file():
        text, has_bom, _ = _read_text_meta(fp_jap)
        if has_bom:
            errs.append("events/JAP_events.txt must not have UTF-8 BOM")
        b = _ev_nc(text, "JAP_Surrender.1")
        if b is not None and "# Kuril Islands and Sakhalin" in text:
            if "target = TWG" not in b or "transfer_state = 745" not in b or "target = NYO" not in b:
                errs.append("Unpatched JAP_events.txt: JAP_Surrender.1 missing TWG/KWT/NYO surrender resolution")
        b = _ev_nc(text, "JAP_Surrender.2")
        if b is not None and "SWK_Dissolution.1" in b and "target = BNB" not in b:
            errs.append("Unpatched JAP_events.txt: JAP_Surrender.2 missing BNB restoration guard")

    # 17e. events/ENG_events.txt
    fp_eng = out_mod / "events/ENG_events.txt"
    if fp_eng.is_file():
        text, has_bom, _ = _read_text_meta(fp_eng)
        if has_bom:
            errs.append("events/ENG_events.txt must not have UTF-8 BOM")
        b = _ev_nc(text, "ENG_Indian_Reform.2")
        if b is not None and "BRM = { exists = no }" not in b:
            errs.append("Unpatched ENG_events.txt: ENG_Indian_Reform.2 missing BRM = { exists = no } guard")

    return errs


# ---------------------------------------------------------------------------
# Patch 31 (v2.5.0): Case mismatches (ITA/SAF), duplicate recall_volunteers,
#   and legacy ship_hull_carrier ref in _navy_policies.txt.
# ---------------------------------------------------------------------------

V250_RECALL_OLD = (
    "\t\tallowed = {\n"
    "\t\t\tROOT = { is_ai = no }\n"
    "\t\t}\n"
    "\t\tvisible = {\n"
    "\t\t\talways = yes\n"
    "\t\t}"
)
V250_RECALL_V250_PATCHED = (
    "\t\tallowed = {\n"
    "\t\t\t# [Shattered Dawn v2.5.0 Patch 31] Superseded by DHGE_diplo_recall_volunteers (DHGE_v220_diplo_actions.txt)\n"
    "\t\t\talways = no\n"
    "\t\t}\n"
    "\t\tvisible = {\n"
    "\t\t\talways = yes\n"
    "\t\t}"
)
V250_RECALL_NEW = (
    "\t\tallowed = {\n"
    "\t\t\t# [Shattered Dawn v3.0.3 Patch 31] Superseded by engine native recall & DHGE_diplo_recall_volunteers\n"
    "\t\t\talways = no\n"
    "\t\t}\n"
    "\t\tvisible = {\n"
    "\t\t\t# [Shattered Dawn v3.0.3 Patch 31] Must also hide visible = no so HOI4 1.20 does not draw duplicate row\n"
    "\t\t\talways = no\n"
    "\t\t}"
)

V250_NAVY_CARRIER_OLD = "\t\tship_hull_carrier = {\n\t\t\tcarrier_size = 1\n\t\t}"
V250_NAVY_CARRIER_NEW = (
    "\t\t# [Shattered Dawn v2.5.0 Patch 31] Replace vanilla MtG ship_hull_carrier with verified DH carrier archetypes\n"
    "\t\tCV_equipment = {\n"
    "\t\t\tcarrier_size = 1\n"
    "\t\t}\n"
    "\t\tCVL_equipment = {\n"
    "\t\t\tcarrier_size = 1\n"
    "\t\t}\n"
    "\t\tCVE_equipment = {\n"
    "\t\t\tcarrier_size = 1\n"
    "\t\t}"
)

V250_CASE_FIX_SPECS = (
    (
        "history/countries/ITA - Italy.txt",
        "recruit_character = ITA_Alcide_de_Gasperi",
        "recruit_character = ITA_Alcide_De_Gasperi",
    ),
    (
        "history/countries/SAF - South Africa.txt",
        "recruit_character = SAF_Johannes_van_Rensburg",
        "recruit_character = SAF_Johannes_Van_Rensburg",
    ),
)


def _patch_v250_case_recall_and_navy_policy(out_mod: Path) -> int:
    changed = 0
    for rel, old_s, new_s in V250_CASE_FIX_SPECS:
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, nl = _read_text_meta(fp)
        if old_s in text:
            new_text = text.replace(old_s, new_s, 1)
            assert _check_braces_balanced(new_text), f"{rel} brace balance failed"
            _write_text_meta(fp, new_text, force_bom=False, nl=nl)
            changed += 1
        elif has_bom and new_s in text:
            _write_text_meta(fp, text, force_bom=False, nl=nl)
            changed += 1

    rec_fp = out_mod / "common/scripted_diplomatic_actions/recall_volunteers_diplomatic_action.txt"
    if rec_fp.is_file():
        text, has_bom, nl = _read_text_meta(rec_fp)
        if V250_RECALL_OLD in text:
            new_text = text.replace(V250_RECALL_OLD, V250_RECALL_NEW, 1)
            assert _check_braces_balanced(new_text), "recall_volunteers_diplomatic_action.txt brace balance failed"
            _write_text_meta(rec_fp, new_text, force_bom=False, nl=nl)
            changed += 1
        elif V250_RECALL_V250_PATCHED in text:
            new_text = text.replace(V250_RECALL_V250_PATCHED, V250_RECALL_NEW, 1)
            assert _check_braces_balanced(new_text), "recall_volunteers_diplomatic_action.txt brace balance failed"
            _write_text_meta(rec_fp, new_text, force_bom=False, nl=nl)
            changed += 1
        elif has_bom:
            _write_text_meta(rec_fp, text, force_bom=False, nl=nl)
            changed += 1

    nav_fp = out_mod / "common/military_industrial_organization/policies/_navy_policies.txt"
    if nav_fp.is_file():
        text, has_bom, nl = _read_text_meta(nav_fp)
        if V250_NAVY_CARRIER_OLD in text:
            new_text = text.replace(V250_NAVY_CARRIER_OLD, V250_NAVY_CARRIER_NEW, 1)
            assert _check_braces_balanced(new_text), "_navy_policies.txt brace balance failed"
            _write_text_meta(nav_fp, new_text, force_bom=False, nl=nl)
            changed += 1
        elif has_bom:
            _write_text_meta(nav_fp, text, force_bom=False, nl=nl)
            changed += 1

    return changed


def _verify_v250_case_recall_and_navy_policy(out_mod: Path) -> list[str]:
    errs: list[str] = []
    for rel, old_s, new_s in V250_CASE_FIX_SPECS:
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, _ = _read_text_meta(fp)
        if has_bom:
            errs.append(f"[Patch 31] {rel} must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append(f"[Patch 31] {rel} has unbalanced braces")
            continue
        nc = _strip_comments(text)
        if old_s in nc:
            errs.append(f"[Patch 31] {rel} still contains case-mismatched '{old_s}' (expected '{new_s}')")

    rec_fp = out_mod / "common/scripted_diplomatic_actions/recall_volunteers_diplomatic_action.txt"
    if rec_fp.is_file():
        text, has_bom, _ = _read_text_meta(rec_fp)
        if has_bom:
            errs.append("[Patch 31] recall_volunteers_diplomatic_action.txt must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append("[Patch 31] recall_volunteers_diplomatic_action.txt has unbalanced braces")
        else:
            nc = _strip_comments(text)
            if "recall_volunteers" in nc:
                if not re.search(r"\ballowed\s*=\s*\{\s*always\s*=\s*no\s*\}", nc):
                    errs.append(
                        "[Patch 31] recall_volunteers_diplomatic_action.txt must disable duplicate recall_volunteers with allowed = { always = no }"
                    )
                if not re.search(r"\bvisible\s*=\s*\{\s*always\s*=\s*no\s*\}", nc):
                    errs.append(
                        "[Patch 31] recall_volunteers_diplomatic_action.txt must hide duplicate recall_volunteers with visible = { always = no }"
                    )

    nav_fp = out_mod / "common/military_industrial_organization/policies/_navy_policies.txt"
    if nav_fp.is_file():
        text, has_bom, _ = _read_text_meta(nav_fp)
        if has_bom:
            errs.append("[Patch 31] _navy_policies.txt must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append("[Patch 31] _navy_policies.txt has unbalanced braces")
        else:
            nc = _strip_comments(text)
            if "ship_hull_carrier" in nc:
                errs.append(
                    "[Patch 31] _navy_policies.txt still references non-DH archetype 'ship_hull_carrier'"
                )
            elif "mio_policy_navy_space_efficient_design" in nc and "CV_equipment" not in nc:
                errs.append(
                    "[Patch 31] _navy_policies.txt missing verified DH carrier archetype 'CV_equipment'"
                )
    return errs


# ---------------------------------------------------------------------------
# Patch 51 (v3.0.2): Spec D — Vichy GER_Fall_Anton gate & FRA_Capitulation_of_France.2 neutrality
# ---------------------------------------------------------------------------
def _patch_v302_vichy_case_anton_and_neutrality(out_mod: Path) -> int:
    changed = 0
    dec_fp = out_mod / "common/decisions/GER_decisions.txt"
    if dec_fp.is_file():
        text, has_bom, nl = _read_text_meta(dec_fp)
        anton_old = (
            "\t\tavailable = {\n"
            "\t\t\tany_country = {\n"
            "\t\t\t\thas_cosmetic_tag = VIC\n"
            "\t\t\t\tis_neighbor_of = GER\n"
            "\t\t\t}\n"
            "\t\t\t459 = {\n"
            "\t\t\t\tcontroller = {\n"
            "\t\t\t\t\thas_war_with = GER\n"
            "\t\t\t\t}\n"
            "\t\t\t}\n"
            "\t\t}\n"
            "\t\tfire_only_once = yes\n"
            "\t\tdays_remove = 9\n"
            "\t\tremove_effect = {\n"
            "\t\t\tcustom_effect_tooltip = GER_Fall_Anton.tt_update\n"
            "\t\t\thidden_effect = {\n"
            "\t\t\t\tnews_event = {\n"
            "\t\t\t\t\tid = FRA_Case_Anton.1\n"
            "\t\t\t\t\thours = 6\n"
            "\t\t\t\t}\n"
            "\t\t\t}\n"
            "\t\t\tset_autonomy = {\n"
            "\t\t\t\ttarget = VIC\n"
            "\t\t\t\tautonomy_state = AUTONOMY_Marionettenstaat\n"
            "\t\t\t\tend_wars = no\n"
            "\t\t\t}"
        )
        anton_new = (
            "\t\tavailable = {\n"
            "\t\t\tany_country = {\n"
            "\t\t\t\thas_cosmetic_tag = VIC\n"
            "\t\t\t\tis_neighbor_of = GER\n"
            "\t\t\t}\n"
            "\t\t\tOR = {\n"
            "\t\t\t\tdate > 1942.11.1\n"
            "\t\t\t\thas_global_flag = DHGE_case_anton_triggered\n"
            "\t\t\t\tAND = {\n"
            "\t\t\t\t\tis_ai = no\n"
            "\t\t\t\t\tis_historical_focus_on = no\n"
            "\t\t\t\t}\n"
            "\t\t\t}\n"
            "\t\t\tOR = {\n"
            "\t\t\t\tdate > 1942.11.11\n"
            "\t\t\t\t459 = {\n"
            "\t\t\t\t\tcontroller = {\n"
            "\t\t\t\t\t\tOR = {\n"
            "\t\t\t\t\t\t\toriginal_tag = ENG\n"
            "\t\t\t\t\t\t\toriginal_tag = USA\n"
            "\t\t\t\t\t\t}\n"
            "\t\t\t\t\t\thas_war_with = GER\n"
            "\t\t\t\t\t}\n"
            "\t\t\t\t}\n"
            "\t\t\t}\n"
            "\t\t}\n"
            "\t\tfire_only_once = yes\n"
            "\t\tdays_remove = 9\n"
            "\t\tremove_effect = {\n"
            "\t\t\tset_global_flag = DHGE_case_anton_triggered\n"
            "\t\t\tcustom_effect_tooltip = GER_Fall_Anton.tt_update\n"
            "\t\t\thidden_effect = {\n"
            "\t\t\t\tnews_event = {\n"
            "\t\t\t\t\tid = FRA_Case_Anton.1\n"
            "\t\t\t\t\thours = 6\n"
            "\t\t\t\t}\n"
            "\t\t\t}\n"
            "\t\t\tset_autonomy = {\n"
            "\t\t\t\ttarget = VIC\n"
            "\t\t\t\tautonomy_state = AUTONOMY_Marionettenstaat\n"
            "\t\t\t\tend_wars = no\n"
            "\t\t\t}"
        )
        new_text = _patch_named_block(
            text,
            r"^\tGER_Fall_Anton\s*=\s*\{",
            lambda blk: blk if "DHGE_case_anton_triggered" in blk else blk.replace(anton_old, anton_new, 1),
        )
        if new_text != text or has_bom:
            assert _check_braces_balanced(new_text), "[Patch 51] common/decisions/GER_decisions.txt brace balance failed"
            _write_text_meta(dec_fp, new_text, force_bom=False, nl=nl)
            changed += 1

    fra_fp = out_mod / "events/FRA_events.txt"
    if fra_fp.is_file():
        text, has_bom, nl = _read_text_meta(fra_fp)
        rule_old = (
            "\t\t\t\tset_rule = {\n"
            "\t\t\t\t\tcan_join_factions = no\n"
            "\t\t\t\t\tcan_create_factions = no\n"
            "\t\t\t\t\tcan_guarantee_other_ideologies = no\n"
            "\t\t\t\t}"
        )
        rule_new = (
            "\t\t\t\tset_rule = {\n"
            "\t\t\t\t\tcan_join_factions = no\n"
            "\t\t\t\t\tcan_create_factions = no\n"
            "\t\t\t\t\tcan_guarantee_other_ideologies = no\n"
            "\t\t\t\t\tcan_not_declare_war = yes\n"
            "\t\t\t\t}"
        )
        new_text = _patch_named_block(
            text,
            r"^country_event\s*=\s*\{\s*\n\s*id\s*=\s*FRA_Capitulation_of_France\.2\b",
            lambda blk: blk if "can_not_declare_war = yes" in blk else blk.replace(rule_old, rule_new, 1),
        )
        if new_text != text or has_bom:
            assert _check_braces_balanced(new_text), "[Patch 51] events/FRA_events.txt brace balance failed"
            _write_text_meta(fra_fp, new_text, force_bom=False, nl=nl)
            changed += 1
    return changed


def _verify_v302_vichy_case_anton_and_neutrality(out_mod: Path) -> list[str]:
    errs: list[str] = []
    dec_fp = out_mod / "common/decisions/GER_decisions.txt"
    if dec_fp.is_file():
        text, has_bom, _ = _read_text_meta(dec_fp)
        if has_bom:
            errs.append("[Patch 51] common/decisions/GER_decisions.txt must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append("[Patch 51] common/decisions/GER_decisions.txt has unbalanced braces")
        else:
            nc = _strip_comments(text)
            m = re.search(r"(?m)^\tGER_Fall_Anton\s*=\s*\{", nc)
            if m:
                end = _find_matching_brace(nc, nc.index("{", m.start()))
                blk = nc[m.start() : end + 1] if end > 0 else ""
                if "date > 1942.11.1" not in blk or "DHGE_case_anton_triggered" not in blk:
                    errs.append("[Patch 51] GER_Fall_Anton missing 1942.11.1 / Torch gate")

    fra_fp = out_mod / "events/FRA_events.txt"
    if fra_fp.is_file():
        text, has_bom, _ = _read_text_meta(fra_fp)
        if has_bom:
            errs.append("[Patch 51] events/FRA_events.txt must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append("[Patch 51] events/FRA_events.txt has unbalanced braces")
        else:
            nc = _strip_comments(text)
            m = re.search(r"(?m)^country_event\s*=\s*\{\s*\n\s*id\s*=\s*FRA_Capitulation_of_France\.2\b", nc)
            if m:
                end = _find_matching_brace(nc, nc.index("{", m.start()))
                blk = nc[m.start() : end + 1] if end > 0 else ""
                if "can_guarantee_other_ideologies = no" in blk and "can_not_declare_war = yes" not in blk:
                    errs.append("[Patch 51] FRA_Capitulation_of_France.2 missing can_not_declare_war = yes")
    return errs


# ---------------------------------------------------------------------------
# Patch 55 (v3.0.2): events/USA_events.txt — mark Trinity test site (1076) nuclear_test_site
# ---------------------------------------------------------------------------
def _patch_v302_usa_trinity_test_site(out_mod: Path) -> int:
    fp = out_mod / "events/USA_events.txt"
    if not fp.is_file():
        return 0
    text, has_bom, nl = _read_text_meta(fp)
    old = "\t\t1076 = {\n\t\t\tset_state_name = STATE_1076_3 # Trinity Site\n\t\t}"
    new = (
        "\t\t1076 = {\n"
        "\t\t\tset_state_name = STATE_1076_3 # Trinity Site\n"
        "\t\t\tset_state_flag = nuclear_test_site\n"
        "\t\t}"
    )
    new_text = _patch_named_block(
        text,
        r"^country_event\s*=\s*\{\s*\n\s*id\s*=\s*USA_Trinity_Test\.1\b",
        lambda blk: blk if "nuclear_test_site" in blk else blk.replace(old, new, 1),
    )
    if new_text == text and not has_bom:
        return 0
    assert _check_braces_balanced(new_text), "[Patch 55] events/USA_events.txt brace balance failed"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v302_usa_trinity_test_site(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "events/USA_events.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if has_bom:
        errs.append("[Patch 55] events/USA_events.txt must not have UTF-8 BOM")
    if not _check_braces_balanced(text):
        errs.append("[Patch 55] events/USA_events.txt has unbalanced braces")
        return errs
    nc = _strip_comments(text)
    m = re.search(r"(?m)^country_event\s*=\s*\{\s*\n\s*id\s*=\s*USA_Trinity_Test\.1\b", nc)
    if m:
        end = _find_matching_brace(nc, nc.index("{", m.start()))
        blk = nc[m.start() : end + 1] if end > 0 else ""
        if "STATE_1076_3" in blk and "nuclear_test_site" not in blk:
            errs.append("[Patch 55] USA_Trinity_Test.1 missing 1076 nuclear_test_site flag")
    return errs


# ---------------------------------------------------------------------------
# Patch 58 (v3.0.3): events/FRA_events.txt — Vichy 11-colony neutrality sweep,
#   Alsace-Moselle (28/1169) -> GER, northern/western occupied zone -> MBF,
#   safe FFL capital + direct DHGE_col.10 dispatch, Mordacq advisor guard.
#   Runs AFTER Patch 51.
# ---------------------------------------------------------------------------

V303_FRA_HUNK_2A_OLD = (
    "\t\t\t\t#Peace with the Axis\n"
    "\t\t\t\tevery_enemy_country = {\n"
    "\t\t\t\t\twhite_peace = PREV\n"
    "\t\t\t\t}\n"
    "\t\t\t\tset_rule = {\n"
    "\t\t\t\t\tcan_join_factions = no\n"
    "\t\t\t\t\tcan_create_factions = no\n"
    "\t\t\t\t\tcan_guarantee_other_ideologies = no\n"
    "\t\t\t\t\tcan_not_declare_war = yes\n"
    "\t\t\t\t}\n"
    "\t\t\t\tadd_opinion_modifier = {\n"
    "\t\t\t\t\ttarget = GER\n"
    "\t\t\t\t\tmodifier = huge_increase\n"
    "\t\t\t\t}\n"
    "\t\t\t\t# VIC setup\n"
    "\t\t\t\tset_cosmetic_tag = VIC\n"
    "\t\t\t\tleave_faction = yes\n"
    "\t\t\t\tset_capital = {"
)
V303_FRA_HUNK_2A_NEW = (
    "\t\t\t\t# v3.0.3: Neutralize every French subject / colonial tag (leave Allies + white peace Axis)\n"
    "\t\t\t\tevery_subject_country = {\n"
    "\t\t\t\t\tlimit = {\n"
    "\t\t\t\t\t\tNOT = { is_subject_of = JAP }\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t\tevery_enemy_country = {\n"
    "\t\t\t\t\t\twhite_peace = PREV\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t\tif = {\n"
    "\t\t\t\t\t\tlimit = { is_in_faction = yes }\n"
    "\t\t\t\t\t\tleave_faction = yes\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t\tset_country_flag = DHGE_col_aligned_vichy\n"
    "\t\t\t\t\tset_country_flag = DHGE_vichy_neutral_colony\n"
    "\t\t\t\t\tset_rule = {\n"
    "\t\t\t\t\t\tcan_join_factions = no\n"
    "\t\t\t\t\t\tcan_create_factions = no\n"
    "\t\t\t\t\t\tcan_guarantee_other_ideologies = no\n"
    "\t\t\t\t\t\tcan_not_declare_war = yes\n"
    "\t\t\t\t\t\tcan_decline_call_to_war = yes\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t}\n"
    "\t\t\t\tevery_country = {\n"
    "\t\t\t\t\tlimit = {\n"
    "\t\t\t\t\t\texists = yes\n"
    "\t\t\t\t\t\tOR = {\n"
    "\t\t\t\t\t\t\ttag = ALG\n"
    "\t\t\t\t\t\t\ttag = TUN\n"
    "\t\t\t\t\t\t\ttag = MOR\n"
    "\t\t\t\t\t\t\ttag = AOF\n"
    "\t\t\t\t\t\t\ttag = AEF\n"
    "\t\t\t\t\t\t\ttag = SYR\n"
    "\t\t\t\t\t\t\ttag = LEB\n"
    "\t\t\t\t\t\t\ttag = MAD\n"
    "\t\t\t\t\t\t\ttag = DJI\n"
    "\t\t\t\t\t\t\ttag = FWI\n"
    "\t\t\t\t\t\t\ttag = VIN\n"
    "\t\t\t\t\t\t}\n"
    "\t\t\t\t\t\tNOT = { has_country_flag = DHGE_vichy_neutral_colony }\n"
    "\t\t\t\t\t\tNOT = { is_subject_of = JAP }\n"
    "\t\t\t\t\t\tNOT = { is_subject_of = ENG }\n"
    "\t\t\t\t\t\tNOT = { is_subject_of = GER }\n"
    "\t\t\t\t\t\tNOT = { is_subject_of = ITA }\n"
    "\t\t\t\t\t\tNOT = { is_subject_of = USA }\n"
    "\t\t\t\t\t\tNOT = { is_subject_of = SOV }\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t\tevery_enemy_country = {\n"
    "\t\t\t\t\t\twhite_peace = PREV\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t\tif = {\n"
    "\t\t\t\t\t\tlimit = { is_in_faction = yes }\n"
    "\t\t\t\t\t\tleave_faction = yes\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t\tset_country_flag = DHGE_col_aligned_vichy\n"
    "\t\t\t\t\tset_country_flag = DHGE_vichy_neutral_colony\n"
    "\t\t\t\t\tset_rule = {\n"
    "\t\t\t\t\t\tcan_join_factions = no\n"
    "\t\t\t\t\t\tcan_create_factions = no\n"
    "\t\t\t\t\t\tcan_guarantee_other_ideologies = no\n"
    "\t\t\t\t\t\tcan_not_declare_war = yes\n"
    "\t\t\t\t\t\tcan_decline_call_to_war = yes\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t}\n"
    '\t\t\t\tlog = "DHGE_VICHY_COLONIES_NEUTRALIZED date=[GetDateText]"\n'
    + V303_FRA_HUNK_2A_OLD
)

V303_FRA_HUNK_2B_OLD = (
    "\t\t\t\t# Territory\n"
    "\t\t\t\tevery_owned_state = {\n"
    "\t\t\t\t\tlimit = {\n"
    "\t\t\t\t\t\tOR = {\n"
    "\t\t\t\t\t\t\tstate = 763\n"
    "\t\t\t\t\t\t\tstate = 19\n"
    "\t\t\t\t\t\t\tstate = 23\n"
    "\t\t\t\t\t\t\tstate = 30\n"
    "\t\t\t\t\t\t\tstate = 14\n"
    "\t\t\t\t\t\t\tstate = 15\n"
    "\t\t\t\t\t\t\tstate = 24\n"
    "\t\t\t\t\t\t\tstate = 16\n"
    "\t\t\t\t\t\t\tstate = 1026\n"
    "\t\t\t\t\t\t\tstate = 27\n"
    "\t\t\t\t\t\t\tstate = 18\n"
    "\t\t\t\t\t\t\tstate = 17\n"
    "\t\t\t\t\t\t\tstate = 847\n"
    "\t\t\t\t\t\t\tstate = 28\n"
    "\t\t\t\t\t\t\tstate = 1169\n"
    "\t\t\t\t\t\t\tstate = 1023\n"
    "\t\t\t\t\t\t\tstate = 762\n"
    "\t\t\t\t\t\t\tstate = 1022\n"
    "\t\t\t\t\t\t\tstate = 29\n"
    "\t\t\t\t\t\t\tstate = 1027\n"
    "\t\t\t\t\t\t\tstate = 1028\n"
    "\t\t\t\t\t\t\tstate = 824\n"
    "\t\t\t\t\t\t}\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t\ttransfer_state_to = FFL\n"
    "\t\t\t\t\tset_state_controller_to = GER\n"
    "\t\t\t\t}\n"
    "\t\t\t\tevery_owned_state = {\n"
    "\t\t\t\t\tlimit = {\n"
    "\t\t\t\t\t\tOR = {\n"
    "\t\t\t\t\t\t\tregion = 466\n"
    "\t\t\t\t\t\t\tregion = 302\n"
    "\t\t\t\t\t\t\tregion = 183\n"
    "\t\t\t\t\t\t\tregion = 304 \n"
    "\t\t\t\t\t\t\tregion = 303\n"
    "\t\t\t\t\t\t\tregion = 31\n"
    "\t\t\t\t\t\t\tstate = 1369\n"
    "\t\t\t\t\t\t\tstate = 728\n"
    "\t\t\t\t\t\t\tstate = 635\n"
    "\t\t\t\t\t\t}\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t\ttransfer_state_to = FFL\n"
    "\t\t\t\t}\n"
    "\t\t\t\tif = {\n"
    "\t\t\t\t\tlimit = {\n"
    "\t\t\t\t\t\tcountry_exists = RBF\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t\tRBF = { set_state_controller = 762 }\n"
    "\t\t\t\t}"
)
V303_FRA_HUNK_2B_NEW = (
    "\t\t\t\t# Territory — v3.0.3: Alsace-Moselle (28, 1169) de-facto annexed to GER\n"
    "\t\t\t\tevery_owned_state = {\n"
    "\t\t\t\t\tlimit = {\n"
    "\t\t\t\t\t\tOR = {\n"
    "\t\t\t\t\t\t\tstate = 28\n"
    "\t\t\t\t\t\t\tstate = 1169\n"
    "\t\t\t\t\t\t}\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t\tadd_claim_by = GER\n"
    "\t\t\t\t\ttransfer_state_to = GER\n"
    "\t\t\t\t}\n"
    "\t\t\t\t# Northern & western occupied French zone -> MBF (Militärbefehlshaber in Frankreich)\n"
    "\t\t\t\tevery_owned_state = {\n"
    "\t\t\t\t\tlimit = {\n"
    "\t\t\t\t\t\tOR = {\n"
    "\t\t\t\t\t\t\tstate = 763\n"
    "\t\t\t\t\t\t\tstate = 19\n"
    "\t\t\t\t\t\t\tstate = 23\n"
    "\t\t\t\t\t\t\tstate = 30\n"
    "\t\t\t\t\t\t\tstate = 14\n"
    "\t\t\t\t\t\t\tstate = 15\n"
    "\t\t\t\t\t\t\tstate = 24\n"
    "\t\t\t\t\t\t\tstate = 16\n"
    "\t\t\t\t\t\t\tstate = 1026\n"
    "\t\t\t\t\t\t\tstate = 27\n"
    "\t\t\t\t\t\t\tstate = 18\n"
    "\t\t\t\t\t\t\tstate = 17\n"
    "\t\t\t\t\t\t\tstate = 847\n"
    "\t\t\t\t\t\t\tstate = 1023\n"
    "\t\t\t\t\t\t\tstate = 762\n"
    "\t\t\t\t\t\t\tstate = 1022\n"
    "\t\t\t\t\t\t\tstate = 29\n"
    "\t\t\t\t\t\t\tstate = 1027\n"
    "\t\t\t\t\t\t\tstate = 1028\n"
    "\t\t\t\t\t\t\tstate = 824\n"
    "\t\t\t\t\t\t}\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t\ttransfer_state_to = MBF\n"
    "\t\t\t\t}\n"
    "\t\t\t\tGER = {\n"
    "\t\t\t\t\tset_autonomy = {\n"
    "\t\t\t\t\t\ttarget = MBF\n"
    "\t\t\t\t\t\tautonomous_state = AUTONOMY_Militarverwaltung\n"
    "\t\t\t\t\t\tend_wars = yes\n"
    "\t\t\t\t\t\tend_civil_wars = no\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t}\n"
    "\t\t\t\tMBF = {\n"
    "\t\t\t\t\tinherit_technology = GER\n"
    "\t\t\t\t\tif = {\n"
    "\t\t\t\t\t\tlimit = { owns_state = 1027 }\n"
    "\t\t\t\t\t\tset_capital = { state = 1027 remember_old_capital = no }\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t\tset_country_flag = DHGE_nonbelligerent_occ_admin\n"
    "\t\t\t\t\tset_country_flag = DHGE_autonomy_locked\n"
    "\t\t\t\t\tset_rule = {\n"
    "\t\t\t\t\t\tcan_not_declare_war = yes\n"
    "\t\t\t\t\t\tcan_decline_call_to_war = yes\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t\tMBF = { set_occupation_law = secret_police_oversight }\n"
    "\t\t\t\t\tgive_military_access = GER\n"
    "\t\t\t\t\tif = {\n"
    "\t\t\t\t\t\tlimit = { has_character = DHGE_MBF_Otto_von_Stulpnagel }\n"
    "\t\t\t\t\t\tpromote_character = DHGE_MBF_Otto_von_Stulpnagel\n"
    "\t\t\t\t\t}\n"
    '\t\t\t\t\tlog = "DHGE_RK_CREATED tag=MBF date=[GetDateText]"\n'
    "\t\t\t\t}\n"
    "\t\t\t\tevery_owned_state = {\n"
    "\t\t\t\t\tlimit = {\n"
    "\t\t\t\t\t\tOR = {\n"
    "\t\t\t\t\t\t\tregion = 466\n"
    "\t\t\t\t\t\t\tregion = 302\n"
    "\t\t\t\t\t\t\tregion = 183\n"
    "\t\t\t\t\t\t\tregion = 304 \n"
    "\t\t\t\t\t\t\tregion = 303\n"
    "\t\t\t\t\t\t\tregion = 31\n"
    "\t\t\t\t\t\t\tstate = 1369\n"
    "\t\t\t\t\t\t\tstate = 728\n"
    "\t\t\t\t\t\t\tstate = 635\n"
    "\t\t\t\t\t\t}\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t\ttransfer_state_to = FFL\n"
    "\t\t\t\t}\n"
    "\t\t\t\tif = {\n"
    "\t\t\t\t\tlimit = {\n"
    "\t\t\t\t\t\tcountry_exists = RBF\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t\tRBF = { transfer_state = 762 }\n"
    "\t\t\t\t}"
)

V303_FRA_HUNK_2C_OLD = (
    "\t\t\t\tset_capital = {\n"
    "\t\t\t\t\tstate = 790\n"
    "\t\t\t\t}\n"
    "\t\t\t\tadd_to_war = {\n"
    "\t\t\t\t\ttargeted_alliance = ENG\n"
    "\t\t\t\t\tenemy = GER\n"
    "\t\t\t\t}\n"
    "\t\t\t\tadd_country_leader_role = {\n"
    "\t\t\t\t\tcharacter = FRA_Charles_de_Gaulle\n"
    "\t\t\t\t\tpromote_leader = yes\n"
    "\t\t\t\t\tcountry_leader = {\n"
    "\t\t\t\t\t\tideology = social_conservatism\n"
    "\t\t\t\t\t\ttraits = {\n"
    "\t\t\t\t\t\t\tPOSITION_Chairman\n"
    "\t\t\t\t\t\t\tSUBIDEOLOGY_Social_Conservatism\n"
    "\t\t\t\t\t\t}\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t}\n"
    "\t\t\t}\n"
    "\t\t}"
)
V303_FRA_HUNK_2C_NEW = (
    "\t\t\t\tif = {\n"
    "\t\t\t\t\tlimit = { owns_state = 790 }\n"
    "\t\t\t\t\tset_capital = { state = 790 }\n"
    "\t\t\t\t}\n"
    "\t\t\t\telse_if = {\n"
    "\t\t\t\t\tlimit = { owns_state = 635 }\n"
    "\t\t\t\t\tset_capital = { state = 635 }\n"
    "\t\t\t\t}\n"
    "\t\t\t\telse_if = {\n"
    "\t\t\t\t\tlimit = { owns_state = 320 }\n"
    "\t\t\t\t\tset_capital = { state = 320 }\n"
    "\t\t\t\t}\n"
    "\t\t\t\tadd_to_war = {\n"
    "\t\t\t\t\ttargeted_alliance = ENG\n"
    "\t\t\t\t\tenemy = GER\n"
    "\t\t\t\t}\n"
    "\t\t\t\tadd_country_leader_role = {\n"
    "\t\t\t\t\tcharacter = FRA_Charles_de_Gaulle\n"
    "\t\t\t\t\tpromote_leader = yes\n"
    "\t\t\t\t\tcountry_leader = {\n"
    "\t\t\t\t\t\tideology = social_conservatism\n"
    "\t\t\t\t\t\ttraits = {\n"
    "\t\t\t\t\t\t\tPOSITION_Chairman\n"
    "\t\t\t\t\t\t\tSUBIDEOLOGY_Social_Conservatism\n"
    "\t\t\t\t\t\t}\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t}\n"
    "\t\t\t\tif = {\n"
    "\t\t\t\t\tlimit = { NOT = { has_global_flag = DHGE_v220_french_empire_split_done } }\n"
    "\t\t\t\t\tset_global_flag = DHGE_v220_french_empire_split_done\n"
    "\t\t\t\t\tcountry_event = { id = DHGE_col.10 days = 2 }\n"
    "\t\t\t\t}\n"
    "\t\t\t}\n"
    "\t\t}"
)
V303_FRA_MORDACQ_OLD = "\t\tadd_ideas = FRA_Henri_Mordacq_CoStaff"
V303_FRA_MORDACQ_NEW = (
    "\t\tif = {\n"
    "\t\t\tlimit = { has_character = FRA_Henri_Mordacq }\n"
    "\t\t\tadd_ideas = FRA_Henri_Mordacq_CoStaff\n"
    "\t\t}"
)


def _patch_v303_vichy_neutrality_and_mbf(out_mod: Path) -> int:
    fp = out_mod / "events/FRA_events.txt"
    if not fp.is_file():
        return 0
    text, has_bom, nl = _read_text_meta(fp)
    new_text = text
    if "DHGE_VICHY_COLONIES_NEUTRALIZED" not in new_text and V303_FRA_HUNK_2A_OLD in new_text:
        new_text = new_text.replace(V303_FRA_HUNK_2A_OLD, V303_FRA_HUNK_2A_NEW, 1)
    if V303_FRA_HUNK_2B_OLD in new_text:
        new_text = new_text.replace(V303_FRA_HUNK_2B_OLD, V303_FRA_HUNK_2B_NEW, 1)
    if V303_FRA_HUNK_2C_OLD in new_text:
        new_text = new_text.replace(V303_FRA_HUNK_2C_OLD, V303_FRA_HUNK_2C_NEW, 1)
    if "limit = { has_character = FRA_Henri_Mordacq }" not in new_text and V303_FRA_MORDACQ_OLD in new_text:
        new_text = new_text.replace(V303_FRA_MORDACQ_OLD, V303_FRA_MORDACQ_NEW, 1)
    if new_text == text and not has_bom:
        return 0
    assert _check_braces_balanced(new_text), "[Patch 58] events/FRA_events.txt brace balance failed"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v303_vichy_neutrality_and_mbf(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "events/FRA_events.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if has_bom:
        errs.append("[Patch 58] events/FRA_events.txt must not have UTF-8 BOM")
    if not _check_braces_balanced(text):
        errs.append("[Patch 58] events/FRA_events.txt has unbalanced braces")
        return errs
    span = _locate_event_span(text, "FRA_Capitulation_of_France.2")
    if span is not None:
        blk = _strip_comments(text[span[0] : span[1] + 1])
        if "set_cosmetic_tag = VIC" in blk:
            for tok in (
                "DHGE_VICHY_COLONIES_NEUTRALIZED",
                "DHGE_vichy_neutral_colony",
                "transfer_state_to = MBF",
                "AUTONOMY_Militarverwaltung",
                "MBF = { set_occupation_law = secret_police_oversight }",
                "DHGE_RK_CREATED tag=MBF",
                "DHGE_col.10",
            ):
                if tok not in blk:
                    errs.append(f"[Patch 58] FRA_Capitulation_of_France.2 missing '{tok}'")
    return errs


# ---------------------------------------------------------------------------
# Patch 59 (v3.0.3): common/decisions/GER_decisions.txt — GER_Fall_Anton
#   allow VIC bordering MBF as well as GER. Runs AFTER Patch 51.
# ---------------------------------------------------------------------------

V303_GER_ANTON_OLD = (
    "\t\tavailable = {\n"
    "\t\t\tany_country = {\n"
    "\t\t\t\thas_cosmetic_tag = VIC\n"
    "\t\t\t\tis_neighbor_of = GER\n"
    "\t\t\t}"
)
V303_GER_ANTON_NEW = (
    "\t\tavailable = {\n"
    "\t\t\tany_country = {\n"
    "\t\t\t\thas_cosmetic_tag = VIC\n"
    "\t\t\t\tOR = {\n"
    "\t\t\t\t\tis_neighbor_of = GER\n"
    "\t\t\t\t\tis_neighbor_of = MBF\n"
    "\t\t\t\t}\n"
    "\t\t\t}"
)


def _patch_v303_fall_anton_mbf_neighbor(out_mod: Path) -> int:
    fp = out_mod / "common/decisions/GER_decisions.txt"
    if not fp.is_file():
        return 0
    text, has_bom, nl = _read_text_meta(fp)
    if V303_GER_ANTON_OLD not in text:
        if has_bom:
            _write_text_meta(fp, text, force_bom=False, nl=nl)
            return 1
        return 0
    new_text = text.replace(V303_GER_ANTON_OLD, V303_GER_ANTON_NEW, 1)
    assert _check_braces_balanced(new_text), "[Patch 59] common/decisions/GER_decisions.txt brace balance failed"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v303_fall_anton_mbf_neighbor(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "common/decisions/GER_decisions.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if has_bom:
        errs.append("[Patch 59] common/decisions/GER_decisions.txt must not have UTF-8 BOM")
    if not _check_braces_balanced(text):
        errs.append("[Patch 59] common/decisions/GER_decisions.txt has unbalanced braces")
        return errs
    nc = _strip_comments(text)
    m = re.search(r"(?m)^\tGER_Fall_Anton\s*=\s*\{", nc)
    if m:
        end = _find_matching_brace(nc, nc.index("{", m.start()))
        blk = nc[m.start() : end + 1] if end > 0 else ""
        if "is_neighbor_of = GER" in blk and "is_neighbor_of = MBF" not in blk:
            errs.append("[Patch 59] GER_Fall_Anton missing is_neighbor_of = MBF")
    return errs


# ---------------------------------------------------------------------------
# Patch 64 (v3.0.3): events/PRU_events.txt — keep ECU-PRU 1941 war bilateral
# ---------------------------------------------------------------------------

V303_PRU_PAIRS = (
    (
        "\t\thidden_effect = {\n"
        "\t\t\tset_country_flag = PRU_Ecuador_War\n"
        "\t\t\tECU = {\n"
        "\t\t\t\tdeclare_war_on = {\n"
        "\t\t\t\t\ttarget = PRU\n"
        "\t\t\t\t\ttype = take_state\n"
        "\t\t\t\t\tgenerator = {\n"
        "\t\t\t\t\t\t1736\n"
        "\t\t\t\t\t}\n"
        "\t\t\t\t}\n"
        "\t\t\t\tcountry_event = {\n"
        "\t\t\t\t\tid = PRU_Ecuador_War.2\n"
        "\t\t\t\t\tdays = 1\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
        "\t\thidden_effect = {\n"
        "\t\t\tset_country_flag = PRU_Ecuador_War\n"
        "\t\t\tif = {\n"
        "\t\t\t\tlimit = { is_in_faction = no }\n"
        "\t\t\t\tset_country_flag = DHGE_ecu_pru_local_war\n"
        "\t\t\t\tset_rule = { can_join_factions = no }\n"
        "\t\t\t}\n"
        "\t\t\tECU = {\n"
        "\t\t\t\tif = {\n"
        "\t\t\t\t\tlimit = { is_in_faction = no }\n"
        "\t\t\t\t\tset_country_flag = DHGE_ecu_pru_local_war\n"
        "\t\t\t\t\tset_rule = { can_join_factions = no }\n"
        "\t\t\t\t}\n"
        "\t\t\t\tdeclare_war_on = {\n"
        "\t\t\t\t\ttarget = PRU\n"
        "\t\t\t\t\ttype = take_state\n"
        "\t\t\t\t\tgenerator = {\n"
        "\t\t\t\t\t\t1736\n"
        "\t\t\t\t\t}\n"
        "\t\t\t\t}\n"
        "\t\t\t\tcountry_event = {\n"
        "\t\t\t\t\tid = PRU_Ecuador_War.2\n"
        "\t\t\t\t\tdays = 1\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
    (
        "\t\thidden_effect = {\n"
        "\t\t\tclr_country_flag = PRU_Ecuador_War\n"
        "\t\t\tset_country_flag = PRU_End_Ecuador_War\n"
        "\t\t\twhite_peace = ECU\n"
        "\t\t\tECU = {\n"
        "\t\t\t\tcountry_event = {\n"
        "\t\t\t\t\tid = PRU_Ecuador_War.5\n"
        "\t\t\t\t\tdays = 1\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
        "\t\thidden_effect = {\n"
        "\t\t\tclr_country_flag = PRU_Ecuador_War\n"
        "\t\t\tclr_country_flag = DHGE_ecu_pru_local_war\n"
        "\t\t\tset_rule = { can_join_factions = yes }\n"
        "\t\t\tset_country_flag = PRU_End_Ecuador_War\n"
        "\t\t\twhite_peace = ECU\n"
        "\t\t\tECU = {\n"
        "\t\t\t\tclr_country_flag = DHGE_ecu_pru_local_war\n"
        "\t\t\t\tset_rule = { can_join_factions = yes }\n"
        "\t\t\t\tcountry_event = {\n"
        "\t\t\t\t\tid = PRU_Ecuador_War.5\n"
        "\t\t\t\t\tdays = 1\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
    (
        "\t\thidden_effect = {\n"
        "\t\t\twhite_peace = ECU\n"
        "\t\t\tclr_country_flag = PRU_Ecuador_War\n"
        "\t\t\tset_country_flag = PRU_End_Ecuador_War\n"
        "\t\t\tECU = {\n"
        "\t\t\t\tcountry_event = {\n"
        "\t\t\t\t\tid = PRU_Ecuador_War.8\n"
        "\t\t\t\t\tdays = 1\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
        "\t\thidden_effect = {\n"
        "\t\t\twhite_peace = ECU\n"
        "\t\t\tclr_country_flag = PRU_Ecuador_War\n"
        "\t\t\tclr_country_flag = DHGE_ecu_pru_local_war\n"
        "\t\t\tset_rule = { can_join_factions = yes }\n"
        "\t\t\tset_country_flag = PRU_End_Ecuador_War\n"
        "\t\t\tECU = {\n"
        "\t\t\t\tclr_country_flag = DHGE_ecu_pru_local_war\n"
        "\t\t\t\tset_rule = { can_join_factions = yes }\n"
        "\t\t\t\tcountry_event = {\n"
        "\t\t\t\t\tid = PRU_Ecuador_War.8\n"
        "\t\t\t\t\tdays = 1\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
)


def _patch_v303_ecu_pru_bilateral_war(out_mod: Path) -> int:
    fp = out_mod / "events/PRU_events.txt"
    if not fp.is_file():
        return 0
    text, has_bom, nl = _read_text_meta(fp)
    new_text = text
    for old_s, new_s in V303_PRU_PAIRS:
        if old_s in new_text:
            new_text = new_text.replace(old_s, new_s, 1)
    if new_text == text and not has_bom:
        return 0
    assert _check_braces_balanced(new_text), "[Patch 64] events/PRU_events.txt brace balance failed"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v303_ecu_pru_bilateral_war(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "events/PRU_events.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if has_bom:
        errs.append("[Patch 64] events/PRU_events.txt must not have UTF-8 BOM")
    if not _check_braces_balanced(text):
        errs.append("[Patch 64] events/PRU_events.txt has unbalanced braces")
        return errs
    for idx, (old_s, _) in enumerate(V303_PRU_PAIRS, 1):
        if old_s in text:
            errs.append(f"[Patch 64] events/PRU_events.txt unpatched PRU_Ecuador_War hunk #{idx}")
    return errs
