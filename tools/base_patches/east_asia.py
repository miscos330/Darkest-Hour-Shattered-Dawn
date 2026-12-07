"""Domain base-patch module: east_asia (split from tools/dh_base_patch_specs.py in v3.1.0)."""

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



def _patch_chi_executive_yuan_title(out_mod: Path) -> int:
    """Display '行政院长' / 'President of the Executive Yuan' for CHI Premier (e.g., 1932–1935 Wang Jingwei) without altering other nations."""
    fp = out_mod / "common/scripted_localisation/_Leader_Titles_scripted_localisation.txt"
    if not fp.is_file():
        return 0
    text, _, nl = _read_text_meta(fp)
    if "DHGE_POSITION_Executive_Yuan" in text:
        return 0
    new_text = text

    old_one = (
        "\t### Premier\n"
        "\ttext = {\n"
        "\t\ttrigger = {\n"
        "\t\t\thas_country_leader_with_trait = POSITION_Premier\n"
        "\t\t}\n"
        "\t\tlocalization_key = POSITION_Premier\n"
        "\t}"
    )
    new_one = (
        "\t### President of the Executive Yuan (Republic of China)\n"
        "\ttext = {\n"
        "\t\ttrigger = {\n"
        "\t\t\toriginal_tag = CHI\n"
        "\t\t\thas_country_leader_with_trait = POSITION_Premier\n"
        "\t\t}\n"
        "\t\tlocalization_key = DHGE_POSITION_Executive_Yuan\n"
        "\t}\n"
        + old_one
    )
    old_two = (
        "\t### Premier\n"
        "\ttext = {\n"
        "\t\ttrigger = {\n"
        "\t\t\thas_idea_with_trait = POSITION_Premier\n"
        "\t\t}\n"
        "\t\tlocalization_key = POSITION_Premier\n"
        "\t}"
    )
    new_two = (
        "\t### President of the Executive Yuan (Republic of China)\n"
        "\ttext = {\n"
        "\t\ttrigger = {\n"
        "\t\t\toriginal_tag = CHI\n"
        "\t\t\thas_idea_with_trait = POSITION_Premier\n"
        "\t\t}\n"
        "\t\tlocalization_key = DHGE_POSITION_Executive_Yuan\n"
        "\t}\n"
        + old_two
    )

    if old_one in new_text:
        new_text = new_text.replace(old_one, new_one, 1)
    if old_two in new_text:
        new_text = new_text.replace(old_two, new_two, 1)
    if new_text != text:
        _write_text_meta(fp, new_text, force_bom=False, nl=nl)
        return 1
    return 0


def _verify_chi_executive_yuan_title(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "common/scripted_localisation/_Leader_Titles_scripted_localisation.txt"
    if fp.is_file():
        text, has_bom, _ = _read_text_meta(fp)
        if has_bom:
            errs.append("_Leader_Titles_scripted_localisation.txt must not have UTF-8 BOM")
        if text.count("DHGE_POSITION_Executive_Yuan") < 2:
            errs.append("Unpatched _Leader_Titles_scripted_localisation.txt: missing CHI DHGE_POSITION_Executive_Yuan title branch")
    return errs


# ---------------------------------------------------------------------------
# Patch 13 (v2.1.0 East Asia U2): Disable 3 duplicate DH China collab decisions
#   + guard JAP_decisions.txt L1710 RNG scope (fixes 182x Invalid Scope)
# ---------------------------------------------------------------------------

_JAP_COLLAB_DISABLED_DECISIONS: tuple[tuple[str, str], ...] = (
    (
        "JAP_Establish_the_Provisional_Government_of_ROC",
        "DHGE v2.1.0 U2: superseded by static NCG event DHGE_chi_detail.20",
    ),
    (
        "JAP_Establish_the_Reformed_Government_of_ROC",
        "DHGE v2.1.0 U2: superseded by static NRG event DHGE_chi_detail.21 (eliminates D02 duplicate)",
    ),
    (
        "JAP_Establish_the_Reorganized_Government_of_ROC",
        "DHGE v2.1.0 U2: superseded by static WJW event DHGE_chi_detail.22",
    ),
)

_JAP_RNG_SCOPE_OLD = (
    "\t\t\t\tRNG = {\n"
    "\t\t\t\t\tif = {\n"
    "\t\t\t\t\t\tlimit = {\n"
    "\t\t\t\t\t\t\thas_character = CHI_Zhou_Fohai\n"
    "\t\t\t\t\t\t}\n"
    "\t\t\t\t\t\tactivate_advisor = CHI_Zhou_Fohai_Deputy\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t\tset_politics = {\n"
    "\t\t\t\t\t\truling_party = fascist\n"
    "\t\t\t\t\t\telections_allowed = no\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t\tadd_popularity = {\n"
    "\t\t\t\t\t\tideology = fascist\n"
    "\t\t\t\t\t\tpopularity = 0.5\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t}"
)

_JAP_RNG_SCOPE_NEW = (
    "\t\t\t\tif = {\n"
    "\t\t\t\t\tlimit = {\n"
    "\t\t\t\t\t\tcountry_exists = RNG\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t\tRNG = {\n"
    "\t\t\t\t\t\tif = {\n"
    "\t\t\t\t\t\t\tlimit = {\n"
    "\t\t\t\t\t\t\t\thas_character = CHI_Zhou_Fohai\n"
    "\t\t\t\t\t\t\t}\n"
    "\t\t\t\t\t\t\tactivate_advisor = CHI_Zhou_Fohai_Deputy\n"
    "\t\t\t\t\t\t}\n"
    "\t\t\t\t\t\tset_politics = {\n"
    "\t\t\t\t\t\t\truling_party = fascist\n"
    "\t\t\t\t\t\t\telections_allowed = no\n"
    "\t\t\t\t\t\t}\n"
    "\t\t\t\t\t\tadd_popularity = {\n"
    "\t\t\t\t\t\t\tideology = fascist\n"
    "\t\t\t\t\t\t\tpopularity = 0.5\n"
    "\t\t\t\t\t\t}\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t}"
)


def _patch_jap_collab_decisions_and_rng_scope(out_mod: Path) -> int:
    fp = out_mod / "common/decisions/JAP_decisions.txt"
    if not fp.is_file():
        return 0
    text, _, nl = _read_text_meta(fp)
    new_text = text

    for dec_id, comment in _JAP_COLLAB_DISABLED_DECISIONS:
        old_blk = (
            f"\t{dec_id} = {{\n"
            f"\t\ticon = eng_trade_unions_support\n"
            f"\t\tfire_only_once = yes\n"
            f"\t\tvisible = {{"
        )
        new_blk = (
            f"\t{dec_id} = {{\n"
            f"\t\ticon = eng_trade_unions_support\n"
            f"\t\tfire_only_once = yes\n"
            f"\t\tallowed = {{ always = no }} # {comment}\n"
            f"\t\tvisible = {{"
        )
        if old_blk in new_text:
            new_text = new_text.replace(old_blk, new_blk, 1)

    if _JAP_RNG_SCOPE_NEW not in new_text and _JAP_RNG_SCOPE_OLD in new_text:
        new_text = new_text.replace(_JAP_RNG_SCOPE_OLD, _JAP_RNG_SCOPE_NEW, 1)

    if new_text == text:
        return 0
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_jap_collab_decisions_and_rng_scope(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "common/decisions/JAP_decisions.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if has_bom:
        errs.append("common/decisions/JAP_decisions.txt must not have UTF-8 BOM")
    nc = _strip_comments(text)
    for dec_id, _ in _JAP_COLLAB_DISABLED_DECISIONS:
        m = re.search(rf"\b{dec_id}\s*=\s*\{{(.{{0,240}})", nc, re.S)
        if m and not re.search(r"\ballowed\s*=\s*\{\s*always\s*=\s*no\s*\}", m.group(1)):
            errs.append(f"Unpatched common/decisions/JAP_decisions.txt: {dec_id} missing allowed = {{ always = no }}")
    if "CHI_Zhou_Fohai" in nc and not re.search(
        r"country_exists\s*=\s*RNG\s*\}\s*RNG\s*=\s*\{\s*if\s*=\s*\{\s*limit\s*=\s*\{\s*has_character\s*=\s*CHI_Zhou_Fohai\b",
        nc,
        re.S,
    ):
        errs.append("Unpatched common/decisions/JAP_decisions.txt: L1710 RNG scope missing country_exists = RNG guard")
    return errs


# ---------------------------------------------------------------------------
# Patch 19 (v2.2.1 -> v2.2.2 East Asia — CHI Survival, PRC Long March, JAP SEA & Naval):
#   - 19a (Patch A): events/Sino_Japanese_Conflict_events.txt (SJW_Japanese_Victory.1)
#   - 19b (Patch B): events/PRC_events.txt (Long March telemetry + safe 901 guard)
#   - 19c-v2: common/ai_strategy/JAP.txt (613 ally check, unblock simultaneous SEA,
#       ratio > 0.25, clear MAL/DEI invade penalties, execute_order = yes on PHI front,
#       add 364/377 naval_dominance, defer Protect_Our_Expansion / Stop_Invading /
#       Protect_Home{_Less} until 1942.9.1 & lower island buffer ratios)
#   - 19d-v2: common/ai_navy/{taskforce,fleet,goals}/*JAP*.txt (1.20 naval dominance,
#       strip submarines from strike/invasion support, fit JAP OOB, raise dominance goal)
#   - 19e (Patch E): events/JAP_events.txt (JAP_Indochina.2 VIN autonomy + log)
# ---------------------------------------------------------------------------

def _patch_v221_eastasia_fixes(out_mod: Path) -> int:
    patched = 0

    # --- 19a (Patch A): events/Sino_Japanese_Conflict_events.txt ---
    fp_sjw = out_mod / "events/Sino_Japanese_Conflict_events.txt"
    if fp_sjw.is_file():
        text, _, nl = _read_text_meta(fp_sjw)

        def _sjw_vic1(blk: str) -> str:
            nc = _strip_comments(blk)
            if "date > 1943.1.1" in nc and "surrender_progress > 0.88" in nc:
                return blk
            old_tr = (
                "\ttrigger = {\n"
                "\t\ttag = JAP\n"
                "\t\thas_war_with = CHI\n"
                "\t\tCHI = { is_faction_leader = yes }\n"
                "\t\t# Shattered Dawn RC3: Normal surrender if BOTH Chongqing (605) & Chengdu (863) fall and CHI reaches 80% surrender (no 1945 last-tile deadlock!)\n"
                "\t\t605 = { is_controlled_by_ROOT_or_ally = yes } # Chongqing\n"
                "\t\t863 = { is_controlled_by_ROOT_or_ally = yes } # Chengdu\n"
                "\t\tOR = {\n"
                "\t\t\tCHI = { surrender_progress > 0.80 }\n"
                "\t\t\t325 = { is_controlled_by_ROOT_or_ally = yes } # Kunming\n"
                "\t\t}\n"
                "\t}"
            )
            new_tr = (
                "\ttrigger = {\n"
                "\t\ttag = JAP\n"
                "\t\thas_war_with = CHI\n"
                "\t\tCHI = { is_faction_leader = yes }\n"
                "\t\t# Shattered Dawn v2.2.1: Require Chongqing (605) + Chengdu (863) AND either Kunming (325) or post-1943 collapse for AI historical mode (players still win cleanly at 80%!)\n"
                "\t\t605 = { is_controlled_by_ROOT_or_ally = yes } # Chongqing\n"
                "\t\t863 = { is_controlled_by_ROOT_or_ally = yes } # Chengdu\n"
                "\t\tOR = {\n"
                "\t\t\t325 = { is_controlled_by_ROOT_or_ally = yes } # Kunming\n"
                "\t\t\tAND = {\n"
                "\t\t\t\tCHI = { surrender_progress > 0.80 }\n"
                "\t\t\t\tOR = {\n"
                "\t\t\t\t\tis_ai = no\n"
                "\t\t\t\t\tis_historical_focus_on = no\n"
                "\t\t\t\t\tAND = {\n"
                "\t\t\t\t\t\tdate > 1943.1.1\n"
                "\t\t\t\t\t\tCHI = { surrender_progress > 0.88 }\n"
                "\t\t\t\t\t}\n"
                "\t\t\t\t}\n"
                "\t\t\t}\n"
                "\t\t}\n"
                "\t}"
            )
            if old_tr in blk:
                return blk.replace(old_tr, new_tr, 1)
            return blk

        new_text = _transform_event_block(text, "SJW_Japanese_Victory.1", _sjw_vic1)
        if new_text != text:
            _write_text_meta(fp_sjw, new_text, force_bom=False, nl=nl)
            patched += 1

    # --- 19b (Patch B): events/PRC_events.txt ---
    fp_prc = out_mod / "events/PRC_events.txt"
    if fp_prc.is_file():
        text, _, nl = _read_text_meta(fp_prc)
        new_text = text

        def _prc_lm1(blk: str) -> str:
            if "DHGE_PRC_LONG_MARCH" in _strip_comments(blk):
                return blk
            old_b1 = (
                "\toption = {\n"
                "\t\tname = PRC_CSR_The_Long_March.1.A\n"
                "\t\tset_country_flag = DHGE_prc_long_march_handled"
            )
            new_b1 = (
                "\toption = {\n"
                "\t\tname = PRC_CSR_The_Long_March.1.A\n"
                "\t\tset_country_flag = DHGE_prc_long_march_handled\n"
                '\t\tlog = "DHGE_PRC_LONG_MARCH event=PRC_CSR_The_Long_March.1 action=depart_jiangxi date=[GetDateText]"'
            )
            if old_b1 in blk:
                return blk.replace(old_b1, new_b1, 1)
            return blk

        def _prc_lm2(blk: str) -> str:
            if "DHGE_PRC_LONG_MARCH" in _strip_comments(blk):
                return blk
            old_b2 = (
                "\t\t\t\tset_capital = { state = 622 }\n"
                "\t\t\t}\n"
                "\t\t\tSCP = {\n"
                "\t\t\t\ttransfer_state = 901\n"
                "\t\t\t}"
            )
            new_b2 = (
                "\t\t\t\tset_capital = { state = 622 }\n"
                "\t\t\t}\n"
                "\t\t\tif = {\n"
                "\t\t\t\tlimit = { PRC = { owns_state = 622 } 901 = { is_owned_by = PRC } country_exists = SCP }\n"
                "\t\t\t\tSCP = {\n"
                "\t\t\t\t\ttransfer_state = 901\n"
                "\t\t\t\t}\n"
                "\t\t\t}\n"
                '\t\t\tlog = "DHGE_PRC_LONG_MARCH event=PRC_CSR_The_Long_March.2 action=arrive_yanan_622 date=[GetDateText]"'
            )
            if old_b2 in blk:
                return blk.replace(old_b2, new_b2, 1)
            return blk

        new_text = _transform_event_block(new_text, "PRC_CSR_The_Long_March.1", _prc_lm1)
        new_text = _transform_event_block(new_text, "PRC_CSR_The_Long_March.2", _prc_lm2)
        if new_text != text:
            _write_text_meta(fp_prc, new_text, force_bom=False, nl=nl)
            patched += 1

    # --- 19c-v2: common/ai_strategy/JAP.txt (idempotent on raw DH and v2.2.1) ---
    fp_jap_ai = out_mod / "common/ai_strategy/JAP.txt"
    if fp_jap_ai.is_file():
        text, _, nl = _read_text_meta(fp_jap_ai)
        new_text = text

        # Hunk C1: JAP_Hold_Up_in_China (613 ally control)
        span = _locate_named_block(new_text, "JAP_Hold_Up_in_China", indent_pattern="")
        if span is not None:
            s, e = span
            blk = new_text[s : e + 1]
            old_c1 = "\t\t\t\t613 = { # Nanjing\n\t\t\t\t\tis_controlled_by = JAP\n\t\t\t\t}"
            new_c1 = "\t\t\t\t613 = { # Nanjing\n\t\t\t\t\tis_controlled_by_ROOT_or_ally = yes\n\t\t\t\t}"
            if old_c1 in blk:
                new_text = new_text[:s] + blk.replace(old_c1, new_c1, 1) + new_text[e + 1 :]

        # Hunk C2 (1.1): JAP_Invade_Philippines (remove invade = -200, execute_order = yes, add 364/377 dominance)
        span = _locate_named_block(new_text, "JAP_Invade_Philippines", indent_pattern="")
        if span is not None:
            s, e = span
            blk = new_text[s : e + 1]
            new_blk = blk
            old_c2 = (
                "\tai_strategy = {\n"
                "\t\ttype = invade\n"
                "\t\tid = MAL\n"
                "\t\tvalue = -200\n"
                "\t}\n"
                "\tai_strategy = {\n"
                "\t\ttype = invade\n"
                "\t\tid = SWK\n"
                "\t\tvalue = -200\n"
                "\t}\n"
                "\tai_strategy = {\n"
                "\t\ttype = invade\n"
                "\t\tid = BRU\n"
                "\t\tvalue = -200\n"
                "\t}\n"
                "\tai_strategy = {\n"
                "\t\ttype = invade\n"
                "\t\tid = DEI\n"
                "\t\tvalue = -200\n"
                "\t}"
            )
            new_c2 = (
                "\tai_strategy = {\n"
                "\t\ttype = invade\n"
                "\t\tid = MAL\n"
                "\t\tvalue = 0\n"
                "\t}\n"
                "\tai_strategy = {\n"
                "\t\ttype = invade\n"
                "\t\tid = SWK\n"
                "\t\tvalue = 0\n"
                "\t}\n"
                "\tai_strategy = {\n"
                "\t\ttype = invade\n"
                "\t\tid = BRU\n"
                "\t\tvalue = 0\n"
                "\t}\n"
                "\tai_strategy = {\n"
                "\t\ttype = invade\n"
                "\t\tid = DEI\n"
                "\t\tvalue = 0\n"
                "\t}"
            )
            if old_c2 in new_blk:
                new_blk = new_blk.replace(old_c2, new_c2, 1)
            old_phi_fc = (
                "\tai_strategy = {\n"
                "\t\ttype = front_control\n"
                "\t\ttag = PHI\n"
                "\t\tordertype = front\n"
                "\t\texecution_type = rush_weak\n"
                "\t\texecute_order = no\n"
                "\t\tmanual_attack = yes\n"
                "\t}"
            )
            new_phi_fc = (
                "\tai_strategy = {\n"
                "\t\ttype = front_control\n"
                "\t\ttag = PHI\n"
                "\t\tordertype = front\n"
                "\t\texecution_type = rush_weak\n"
                "\t\texecute_order = yes\n"
                "\t\tmanual_attack = yes\n"
                "\t}"
            )
            if old_phi_fc in new_blk:
                new_blk = new_blk.replace(old_phi_fc, new_phi_fc, 1)
            if not re.search(r"\bid\s*=\s*364\b", _strip_comments(new_blk)):
                ins_dom = (
                    "\tai_strategy = {\n"
                    "\t\ttype = naval_dominance\n"
                    "\t\tid = 364 # Natuna Sea\n"
                    "\t\tvalue = 75\n"
                    "\t}\n"
                    "\tai_strategy = {\n"
                    "\t\ttype = naval_dominance\n"
                    "\t\tid = 377 # Ryukyu Arc\n"
                    "\t\tvalue = 75\n"
                    "\t}"
                )
                new_blk = re.sub(
                    r"(\tai_strategy\s*=\s*\{\n\t\ttype\s*=\s*naval_dominance\n\t\tid\s*=\s*486[^\n]*\n\t\tvalue\s*=\s*\d+\n\t\})",
                    lambda m: m.group(1) + "\n" + ins_dom,
                    new_blk,
                    count=1,
                )
            if new_blk != blk:
                new_text = new_text[:s] + new_blk + new_text[e + 1 :]

        # Hunk C3a (1.2): JAP_Invade_South_Asia (remove PHI prereq, ratio > 0.25, clear MAL invade -200)
        span = _locate_named_block(new_text, "JAP_Invade_South_Asia", indent_pattern="")
        if span is not None:
            s, e = span
            blk = new_text[s : e + 1]
            new_blk = blk
            old_c3a = (
                "\tenable = {\n"
                "\t\thas_war_with = DEI\n"
                "\t\thas_war_with = ENG\n"
                "\t\tOR = {\n"
                "\t\t\tNOT = { has_war_with = PHI }\n"
                "\t\t\tAND = {\n"
                "\t\t\t\t623 = { is_controlled_by_ROOT_or_ally = yes }\n"
                "\t\t\t\t327 = { is_controlled_by_ROOT_or_ally = yes }\n"
                "\t\t\t\t627 = { is_controlled_by_ROOT_or_ally = yes }\n"
                "\t\t\t}\n"
                "\t\t}\n"
                "\t\tnaval_strength_ratio = {\n"
                "\t\t\ttag = USA\n"
                "\t\t\tratio > 0.5\n"
                "\t\t}\n"
                "\t}"
            )
            new_c3a = (
                "\tenable = {\n"
                "\t\thas_war_with = DEI\n"
                "\t\thas_war_with = ENG\n"
                "\t\t# [Shattered Dawn v2.2.2] Unblock simultaneous Dec 1941 SEA invasions alongside Philippines\n"
                "\t\tnaval_strength_ratio = {\n"
                "\t\t\ttag = USA\n"
                "\t\t\tratio > 0.25\n"
                "\t\t}\n"
                "\t}"
            )
            if old_c3a in new_blk:
                new_blk = new_blk.replace(old_c3a, new_c3a, 1)
            else:
                en_span = _locate_named_block(new_blk, "enable")
                if en_span is not None:
                    es, ee = en_span
                    eblk = new_blk[es : ee + 1]
                    eblk2 = re.sub(
                        r"(naval_strength_ratio\s*=\s*\{\s*tag\s*=\s*USA\s+ratio\s*>\s*)(?:0\.5|0\.35)\b",
                        r"\g<1>0.25",
                        eblk,
                        count=1,
                    )
                    if eblk2 != eblk:
                        new_blk = new_blk[:es] + eblk2 + new_blk[ee + 1 :]
            old_mal = "\tai_strategy = {\n\t\ttype = invade\n\t\tid = MAL\n\t\tvalue = -200\n\t}"
            new_mal = "\tai_strategy = {\n\t\ttype = invade\n\t\tid = MAL\n\t\tvalue = 0\n\t}"
            if old_mal in new_blk:
                new_blk = new_blk.replace(old_mal, new_mal, 1)
            if new_blk != blk:
                new_text = new_text[:s] + new_blk + new_text[e + 1 :]

        # Hunk C3b (1.2): JAP_Invade_South_East_Asia (remove PHI prereq, ratio > 0.25, clear DEI invade -100)
        span = _locate_named_block(new_text, "JAP_Invade_South_East_Asia", indent_pattern="")
        if span is not None:
            s, e = span
            blk = new_text[s : e + 1]
            new_blk = blk
            old_c3b = (
                "\tenable = {\n"
                "\t\thas_war_with = DEI\n"
                "\t\thas_war_with = ENG\n"
                "\t\tOR = {\n"
                "\t\t\tis_ally_with = VIN\n"
                "\t\t\tis_ally_with = SIA\n"
                "\t\t}\n"
                "\t\tOR = {\n"
                "\t\t\tNOT = { has_war_with = PHI }\n"
                "\t\t\tPHI = {\n"
                "\t\t\t\tsurrender_progress > 0.5\n"
                "\t\t\t}\n"
                "\t\t}\n"
                "\t\tnaval_strength_ratio = {\n"
                "\t\t\ttag = USA\n"
                "\t\t\tratio > 0.5\n"
                "\t\t}\n"
                "\t}"
            )
            new_c3b = (
                "\tenable = {\n"
                "\t\thas_war_with = DEI\n"
                "\t\thas_war_with = ENG\n"
                "\t\tOR = {\n"
                "\t\t\tis_ally_with = VIN\n"
                "\t\t\tis_ally_with = SIA\n"
                "\t\t}\n"
                "\t\t# [Shattered Dawn v2.2.2] Unblock simultaneous Dec 1941 SEA invasions alongside Philippines\n"
                "\t\tnaval_strength_ratio = {\n"
                "\t\t\ttag = USA\n"
                "\t\t\tratio > 0.25\n"
                "\t\t}\n"
                "\t}"
            )
            if old_c3b in new_blk:
                new_blk = new_blk.replace(old_c3b, new_c3b, 1)
            else:
                en_span = _locate_named_block(new_blk, "enable")
                if en_span is not None:
                    es, ee = en_span
                    eblk = new_blk[es : ee + 1]
                    eblk2 = re.sub(
                        r"(naval_strength_ratio\s*=\s*\{\s*tag\s*=\s*USA\s+ratio\s*>\s*)(?:0\.5|0\.35)\b",
                        r"\g<1>0.25",
                        eblk,
                        count=1,
                    )
                    if eblk2 != eblk:
                        new_blk = new_blk[:es] + eblk2 + new_blk[ee + 1 :]
            old_dei = "\tai_strategy = {\n\t\ttype = invade\n\t\tid = DEI\n\t\tvalue = -100\n\t}"
            new_dei = "\tai_strategy = {\n\t\ttype = invade\n\t\tid = DEI\n\t\tvalue = 0\n\t}"
            if old_dei in new_blk:
                new_blk = new_blk.replace(old_dei, new_dei, 1)
            if new_blk != blk:
                new_text = new_text[:s] + new_blk + new_text[e + 1 :]

        # Hunk C4 (1.3): lower naval_strength_ratio vs USA from 0.5 -> 0.25 on 5 SEA conquer/air blocks
        for sname in (
            "JAP_Conquer_Borneo",
            "JAP_Conquer_Malaysia_Singapore",
            "JAP_Conquer_South_Asia",
            "JAP_Conquer_South_East_Asia",
            "JAP_Southern_Air",
        ):
            span = _locate_named_block(new_text, sname, indent_pattern="")
            if span is not None:
                s, e = span
                blk = new_text[s : e + 1]
                en_span = _locate_named_block(blk, "enable")
                if en_span is not None:
                    es, ee = en_span
                    eblk = blk[es : ee + 1]
                    eblk2 = re.sub(
                        r"(naval_strength_ratio\s*=\s*\{\s*tag\s*=\s*USA\s+ratio\s*>\s*)0\.5\b",
                        r"\g<1>0.25",
                        eblk,
                        count=1,
                    )
                    if eblk2 != eblk:
                        new_text = new_text[:s] + blk[:es] + eblk2 + blk[ee + 1 :] + new_text[e + 1 :]

        # Hunk C5 (1.4): JAP_Protect_Our_Expansion (stop 50% army paralysis on 1942-01-01)
        span = _locate_named_block(new_text, "JAP_Protect_Our_Expansion", indent_pattern="")
        if span is not None:
            s, e = span
            blk = new_text[s : e + 1]
            new_blk = blk.replace("date > 1942.1.1", "date > 1942.9.1")
            new_blk = re.sub(r"\bratio\s*=\s*0\.5\b", "ratio = 0.15", new_blk, count=1)
            new_blk = new_blk.replace("subtract_fronts_from_need = no", "subtract_fronts_from_need = yes")
            if new_blk != blk:
                new_text = new_text[:s] + new_blk + new_text[e + 1 :]

        # Hunk C6 (1.5): JAP_If_USA_Gets_Too_Strong_Stop_Invading (protect Dec 1941 - Aug 1942 Southern Ops)
        span = _locate_named_block(new_text, "JAP_If_USA_Gets_Too_Strong_Stop_Invading", indent_pattern="")
        if span is not None:
            s, e = span
            blk = new_text[s : e + 1]
            if "date > 1942.9.1" not in _strip_comments(blk):
                old_en = "\tenable = {\n\t\thas_war_with = USA"
                new_en = "\tenable = {\n\t\tdate > 1942.9.1\n\t\thas_war_with = USA"
                if old_en in blk:
                    new_text = new_text[:s] + blk.replace(old_en, new_en, 1) + new_text[e + 1 :]

        # Hunk C7 (1.6): JAP_Protect_Home & JAP_Protect_Home_Less (defer buffer & strike force recall until 1942.9.1)
        old_home_or = (
            "\t\tOR = {\n"
            "\t\t\tdate > 1941.10.1\n"
            "\t\t\thas_war_with = USA\n"
            "\t\t}"
        )
        new_home_gate = (
            "\t\tdate > 1942.9.1\n"
            "\t\thas_war_with = USA"
        )
        span = _locate_named_block(new_text, "JAP_Protect_Home", indent_pattern="")
        if span is not None:
            s, e = span
            blk = new_text[s : e + 1]
            new_blk = blk.replace(old_home_or, new_home_gate, 1)
            new_blk = re.sub(r"\bratio\s*=\s*0\.3\b", "ratio = 0.12", new_blk, count=1)
            new_blk = re.sub(
                r"(type\s*=\s*garrison\s+value\s*=\s*)60\b",
                r"\g<1>25",
                new_blk,
                count=1,
            )
            if new_blk != blk:
                new_text = new_text[:s] + new_blk + new_text[e + 1 :]

        span = _locate_named_block(new_text, "JAP_Protect_Home_Less", indent_pattern="")
        if span is not None:
            s, e = span
            blk = new_text[s : e + 1]
            new_blk = blk.replace(old_home_or, new_home_gate, 1)
            new_blk = re.sub(r"\bratio\s*=\s*0\.2\b", "ratio = 0.10", new_blk, count=1)
            if new_blk != blk:
                new_text = new_text[:s] + new_blk + new_text[e + 1 :]

        if new_text != text:
            _write_text_meta(fp_jap_ai, new_text, force_bom=False, nl=nl)
            patched += 1

    # --- 19d-1 (Patch 19d-v2): common/ai_navy/taskforce/JAP_taskforce_templates.txt ---
    fp_tf = out_mod / "common/ai_navy/taskforce/JAP_taskforce_templates.txt"
    if fp_tf.is_file():
        text, _, nl = _read_text_meta(fp_tf)
        new_text = text

        new_strike = (
            "JAP_Naval_Strike = {\n"
            "\tallowed = { original_tag = JAP }\n"
            "\tai_will_do = { factor = 5 }\n"
            "\tkeep_updated = yes\n"
            "\n"
            "\tmission = { naval_strike }\n"
            "\n"
            "\tmin_composition = {\n"
            "\t\tbattleship = { amount = 1 }\n"
            "\t\tdestroyer = { amount = 4 }\n"
            "\t}\n"
            "\toptimal_composition = {\n"
            "\t\tcarrier = { amount = 2 }\n"
            "\t\tbattleship = { amount = 2 }\n"
            "\t\tbattle_cruiser = { amount = 1 }\n"
            "\t\theavy_cruiser = { amount = 2 }\n"
            "\t\tlight_cruiser = { amount = 2 }\n"
            "\t\tdestroyer = { amount = 12 }\n"
            "\t}\n"
            "}"
        )
        new_patrol = (
            "JAP_Naval_Patrol = {\n"
            "\tallowed = { original_tag = JAP }\n"
            "\tai_will_do = { factor = 10 }\n"
            "\n"
            "\tmission = { naval_patrol }\n"
            "\n"
            "\tmin_composition = {\n"
            "\t\tdestroyer = { amount = 2 }\n"
            "\t}\n"
            "\toptimal_composition = {\n"
            "\t\tlight_cruiser = { amount = 1 }\n"
            "\t\tdestroyer = { amount = 3 }\n"
            "\t}\n"
            "}"
        )
        new_patrol_dom = (
            "JAP_Patrol_Dominance = {\n"
            "\tallowed = { original_tag = JAP }\n"
            "\tai_will_do = { factor = 10 }\n"
            "\n"
            "\tmission = { naval_patrol }\n"
            "\n"
            "\tmin_composition = {\n"
            "\t\theavy_cruiser = { amount = 1 }\n"
            "\t\tdestroyer = { amount = 2 }\n"
            "\t}\n"
            "\toptimal_composition = {\n"
            "\t\theavy_cruiser = { amount = 2 }\n"
            "\t\tdestroyer = { amount = 6 }\n"
            "\t}\n"
            "}"
        )
        new_inv_sup = (
            "JAP_Naval_Invasion_Support = {\n"
            "\tallowed = { original_tag = JAP }\n"
            "\tai_will_do = { factor = 5 }\n"
            "\n"
            "\tmission = { naval_invasion_support }\n"
            "\n"
            "\tmin_composition = {\n"
            "\t\theavy_cruiser = { amount = 1 }\n"
            "\t\tdestroyer = { amount = 2 }\n"
            "\t}\n"
            "\toptimal_composition = {\n"
            "\t\tbattleship = { amount = 1 }\n"
            "\t\theavy_cruiser = { amount = 2 }\n"
            "\t\tdestroyer = { amount = 6 }\n"
            "\t}\n"
            "}"
        )
        new_raiding = (
            "JAP_Convoy_Raiding = {\n"
            "\tallowed = { original_tag = JAP }\n"
            "\tai_will_do = { factor = 1 }\n"
            "\n"
            "\tmission = { convoy_raiding }\n"
            "\n"
            "\tmin_composition = {\n"
            "\t\tsubmarine = { amount = 2 }\n"
            "\t}\n"
            "\toptimal_composition = {\n"
            "\t\tsubmarine = { amount = 6 }\n"
            "\t}\n"
            "}"
        )

        new_text = _replace_named_block(new_text, "JAP_Naval_Strike", new_strike)
        if _locate_named_block(new_text, "JAP_Patrol_Dominance", indent_pattern="") is not None:
            new_text = _replace_named_block(new_text, "JAP_Naval_Patrol", new_patrol)
            new_text = _replace_named_block(new_text, "JAP_Patrol_Dominance", new_patrol_dom)
        else:
            new_text = _replace_named_block(new_text, "JAP_Naval_Patrol", new_patrol + "\n\n" + new_patrol_dom)
        new_text = _replace_named_block(new_text, "JAP_Naval_Invasion_Support", new_inv_sup)
        new_text = _replace_named_block(new_text, "JAP_Convoy_Raiding", new_raiding)

        if new_text != text:
            _write_text_meta(fp_tf, new_text, force_bom=False, nl=nl)
            patched += 1

    # --- 19d-2 (Patch 19d-v2): common/ai_navy/fleet/JAP_fleet_templates.txt ---
    fp_fl = out_mod / "common/ai_navy/fleet/JAP_fleet_templates.txt"
    if fp_fl.is_file():
        text, _, nl = _read_text_meta(fp_fl)
        new_text = text

        fleet_replacements = (
            (
                "JAP_dominance_fleet_1",
                "JAP_dominance_fleet_1 = {\n"
                "\trequired_taskforces = {\n"
                "\t\tJAP_Naval_Strike = 1\n"
                "\t\tJAP_Patrol_Dominance = 2\n"
                "\t\tJAP_Naval_Patrol = 6\n"
                "\t\tJAP_Naval_Invasion_Support = 1\n"
                "\t}\n"
                "\toptional_taskforces = {\n"
                "\t\tJAP_Naval_Strike = 1\n"
                "\t\tJAP_Patrol_Dominance = 2\n"
                "\t\tJAP_Naval_Patrol = 4\n"
                "\t\tJAP_Naval_Invasion_Support = 1\n"
                "\t}\n"
                "}",
            ),
            (
                "JAP_raiding_fleet_2",
                "JAP_raiding_fleet_2 = {\n"
                "\trequired_taskforces = {\n"
                "\t\tJAP_Convoy_Raiding = 2\n"
                "\t}\n"
                "\toptional_taskforces = {\n"
                "\t\tJAP_Convoy_Raiding = 2\n"
                "\t}\n"
                "}",
            ),
            (
                "JAP_escort_fleet_3",
                "JAP_escort_fleet_3 = {\n"
                "\trequired_taskforces = {\n"
                "\t\tJAP_Convoy_Escort = 2\n"
                "\t}\n"
                "\toptional_taskforces = {\n"
                "\t\tJAP_Convoy_Escort = 2\n"
                "\t}\n"
                "}",
            ),
            (
                "JAP_minelaying_fleet_4",
                "JAP_minelaying_fleet_4 = {\n"
                "\toptional_taskforces = {\n"
                "\t\tJAP_Mines_Planting = 1\n"
                "\t}\n"
                "}",
            ),
        )
        for fkey, fblk in fleet_replacements:
            new_text = _replace_named_block(new_text, fkey, fblk)

        if new_text != text:
            _write_text_meta(fp_fl, new_text, force_bom=False, nl=nl)
            patched += 1

    # --- 19d-3 (Patch 19d-v2): common/ai_navy/goals/goals_JAP.txt ---
    fp_goals = out_mod / "common/ai_navy/goals/goals_JAP.txt"
    if fp_goals.is_file():
        text, _, nl = _read_text_meta(fp_goals)
        new_text = text

        span = _locate_named_block(new_text, "JAP_naval_invasion_support", indent_pattern="")
        if span is not None:
            s, e = span
            blk = new_text[s : e + 1]
            new_blk = re.sub(r"\bmin_priority\s*=\s*50\b", "min_priority = 45", blk, count=1)
            new_blk = re.sub(r"\bmax_priority\s*=\s*100\b", "max_priority = 85", new_blk, count=1)
            if new_blk != blk:
                new_text = new_text[:s] + new_blk + new_text[e + 1 :]

        span = _locate_named_block(new_text, "JAP_naval_dominance", indent_pattern="")
        if span is not None:
            s, e = span
            blk = new_text[s : e + 1]
            new_blk = re.sub(r"\bmin_priority\s*=\s*30\b", "min_priority = 60", blk, count=1)
            new_blk = re.sub(r"\bmax_priority\s*=\s*60\b", "max_priority = 100", new_blk, count=1)
            if new_blk != blk:
                new_text = new_text[:s] + new_blk + new_text[e + 1 :]

        if new_text != text:
            _write_text_meta(fp_goals, new_text, force_bom=False, nl=nl)
            patched += 1

    # --- 19e (Patch E): events/JAP_events.txt (JAP_Indochina.2) ---
    fp_jap = out_mod / "events/JAP_events.txt"
    if fp_jap.is_file():
        text, _, nl = _read_text_meta(fp_jap)

        def _jap_indo2(blk: str) -> str:
            if "DHGE_JAP_INDOCHINA_OCCUPIED" in _strip_comments(blk):
                return blk
            old_e = (
                "\toption = {\n"
                "\t\tname = JAP_Indochina.2.A\n"
                "\t\tJAP = {\n"
                "\t\t\tset_autonomy = {\n"
                "\t\t\t\ttarget = FRI\n"
                "\t\t\t\tautonomy_state = AUTONOMY_Imperial_Associate\n"
                "\t\t\t}\n"
                "\t\t}"
            )
            new_e = (
                "\toption = {\n"
                "\t\tname = JAP_Indochina.2.A\n"
                "\t\tJAP = {\n"
                "\t\t\tif = {\n"
                "\t\t\t\tlimit = { country_exists = VIN }\n"
                "\t\t\t\tset_autonomy = {\n"
                "\t\t\t\t\ttarget = VIN\n"
                "\t\t\t\t\tautonomy_state = DHGE_AUTONOMY_JAP_Military_Admin\n"
                "\t\t\t\t\tend_wars = no\n"
                "\t\t\t\t}\n"
                "\t\t\t\tdiplomatic_relation = { country = VIN relation = military_access active = yes }\n"
                "\t\t\t\tdiplomatic_relation = { country = VIN relation = docking_rights active = yes }\n"
                "\t\t\t\tVIN = {\n"
                "\t\t\t\t\tdiplomatic_relation = { country = JAP relation = military_access active = yes }\n"
                "\t\t\t\t\tdiplomatic_relation = { country = JAP relation = docking_rights active = yes }\n"
                "\t\t\t\t}\n"
                "\t\t\t}\n"
                "\t\t\telse = {\n"
                "\t\t\t\tset_autonomy = {\n"
                "\t\t\t\t\ttarget = FRI\n"
                "\t\t\t\t\tautonomy_state = AUTONOMY_Imperial_Associate\n"
                "\t\t\t\t}\n"
                "\t\t\t}\n"
                "\t\t\tset_country_flag = DHGE_jap_indochina_done\n"
                "\t\t\tset_global_flag = DHGE_jap_indochina_occupied\n"
                '\t\t\tlog = "DHGE_JAP_INDOCHINA_OCCUPIED src=JAP_Indochina.2 date=[GetDateText]"\n'
                "\t\t}"
            )
            if old_e in blk:
                return blk.replace(old_e, new_e, 1)
            return blk

        new_text = _transform_event_block(text, "JAP_Indochina.2", _jap_indo2)
        if new_text != text:
            _write_text_meta(fp_jap, new_text, force_bom=False, nl=nl)
            patched += 1

    return patched


def _verify_v221_eastasia_fixes(out_mod: Path) -> list[str]:
    errs: list[str] = []

    # 19a. events/Sino_Japanese_Conflict_events.txt
    fp_sjw = out_mod / "events/Sino_Japanese_Conflict_events.txt"
    if fp_sjw.is_file():
        text, has_bom, _ = _read_text_meta(fp_sjw)
        if has_bom:
            errs.append("events/Sino_Japanese_Conflict_events.txt must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append("events/Sino_Japanese_Conflict_events.txt has unbalanced braces")
        span = _locate_event_span(text, "SJW_Japanese_Victory.1")
        if span is not None:
            blk = _strip_comments(text[span[0] : span[1] + 1])
            if "date > 1943.1.1" not in blk or "surrender_progress > 0.88" not in blk:
                errs.append(
                    "Unpatched events/Sino_Japanese_Conflict_events.txt: SJW_Japanese_Victory.1 missing v2.2.1 post-1943/Kunming collapse guard"
                )

    # 19b. events/PRC_events.txt
    fp_prc = out_mod / "events/PRC_events.txt"
    if fp_prc.is_file():
        text, has_bom, _ = _read_text_meta(fp_prc)
        if has_bom:
            errs.append("events/PRC_events.txt must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append("events/PRC_events.txt has unbalanced braces")
        span1 = _locate_event_span(text, "PRC_CSR_The_Long_March.1")
        if span1 is not None and "action=depart_jiangxi" not in _strip_comments(text[span1[0] : span1[1] + 1]):
            errs.append("Unpatched events/PRC_events.txt: PRC_CSR_The_Long_March.1 missing DHGE_PRC_LONG_MARCH telemetry log")
        span2 = _locate_event_span(text, "PRC_CSR_The_Long_March.2")
        if span2 is not None:
            b2 = _strip_comments(text[span2[0] : span2[1] + 1])
            if "owns_state = 622" not in b2 or "action=arrive_yanan_622" not in b2:
                errs.append("Unpatched events/PRC_events.txt: PRC_CSR_The_Long_March.2 missing safe 901 guard / telemetry log")

    # 19c-v2. common/ai_strategy/JAP.txt
    fp_jap_ai = out_mod / "common/ai_strategy/JAP.txt"
    if fp_jap_ai.is_file():
        text, has_bom, _ = _read_text_meta(fp_jap_ai)
        if has_bom:
            errs.append("common/ai_strategy/JAP.txt must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append("common/ai_strategy/JAP.txt has unbalanced braces")
        nc = _strip_comments(text)
        span = _locate_named_block(nc, "JAP_Hold_Up_in_China", indent_pattern="")
        if span is not None:
            blk = nc[span[0] : span[1] + 1]
            if re.search(r"\b613\s*=\s*\{\s*is_controlled_by\s*=\s*JAP\b", blk):
                errs.append("Unpatched common/ai_strategy/JAP.txt: JAP_Hold_Up_in_China still checks 613 is_controlled_by = JAP")
        span = _locate_named_block(nc, "JAP_Invade_Philippines", indent_pattern="")
        if span is not None:
            blk = nc[span[0] : span[1] + 1]
            if re.search(r"type\s*=\s*invade\s+id\s*=\s*(?:MAL|SWK|BRU|DEI)\s+value\s*=\s*-200\b", blk):
                errs.append("Unpatched common/ai_strategy/JAP.txt: JAP_Invade_Philippines still blocks MAL/SWK/BRU/DEI with invade = -200")
            if re.search(r"\bexecute_order\s*=\s*no\b", blk):
                errs.append("Unpatched common/ai_strategy/JAP.txt: JAP_Invade_Philippines still has execute_order = no")
            if re.search(r"\bid\s*=\s*486\b", blk) and (
                not re.search(r"\bid\s*=\s*364\b", blk) or not re.search(r"\bid\s*=\s*377\b", blk)
            ):
                errs.append("Unpatched common/ai_strategy/JAP.txt: JAP_Invade_Philippines missing id = 364 / 377 naval_dominance")
        for sname in ("JAP_Invade_South_Asia", "JAP_Invade_South_East_Asia"):
            span = _locate_named_block(nc, sname, indent_pattern="")
            if span is not None:
                blk = nc[span[0] : span[1] + 1]
                en_span = _locate_named_block(blk, "enable")
                if en_span is not None:
                    eblk = blk[en_span[0] : en_span[1] + 1]
                    if "has_war_with = PHI" in eblk or "ratio > 0.25" not in eblk:
                        errs.append(f"Unpatched common/ai_strategy/JAP.txt: {sname} still gated on PHI or ratio != 0.25")
                if sname == "JAP_Invade_South_Asia" and re.search(
                    r"type\s*=\s*invade\s+id\s*=\s*MAL\s+value\s*=\s*-200\b", blk
                ):
                    errs.append("Unpatched common/ai_strategy/JAP.txt: JAP_Invade_South_Asia still applies invade MAL = -200")
                if sname == "JAP_Invade_South_East_Asia" and re.search(
                    r"type\s*=\s*invade\s+id\s*=\s*DEI\s+value\s*=\s*-100\b", blk
                ):
                    errs.append("Unpatched common/ai_strategy/JAP.txt: JAP_Invade_South_East_Asia still applies invade DEI = -100")
        for sname in (
            "JAP_Conquer_Borneo",
            "JAP_Conquer_Malaysia_Singapore",
            "JAP_Conquer_South_Asia",
            "JAP_Conquer_South_East_Asia",
            "JAP_Southern_Air",
        ):
            span = _locate_named_block(nc, sname, indent_pattern="")
            if span is not None:
                blk = nc[span[0] : span[1] + 1]
                en_span = _locate_named_block(blk, "enable")
                if en_span is not None:
                    eblk = blk[en_span[0] : en_span[1] + 1]
                    if re.search(r"naval_strength_ratio\s*=\s*\{\s*tag\s*=\s*USA\s+ratio\s*>\s*0\.5\b", eblk):
                        errs.append(f"Unpatched common/ai_strategy/JAP.txt: {sname} still requires ratio > 0.5 vs USA")
        span = _locate_named_block(nc, "JAP_Protect_Our_Expansion", indent_pattern="")
        if span is not None:
            blk = nc[span[0] : span[1] + 1]
            if (
                "date > 1942.9.1" not in blk
                or not re.search(r"\bratio\s*=\s*0\.15\b", blk)
                or "subtract_fronts_from_need = yes" not in blk
            ):
                errs.append(
                    "Unpatched common/ai_strategy/JAP.txt: JAP_Protect_Our_Expansion missing 1942.9.1 / ratio=0.15 / subtract_fronts_from_need=yes"
                )
        span = _locate_named_block(nc, "JAP_If_USA_Gets_Too_Strong_Stop_Invading", indent_pattern="")
        if span is not None:
            blk = nc[span[0] : span[1] + 1]
            if "date > 1942.9.1" not in blk:
                errs.append(
                    "Unpatched common/ai_strategy/JAP.txt: JAP_If_USA_Gets_Too_Strong_Stop_Invading missing date > 1942.9.1"
                )
        span = _locate_named_block(nc, "JAP_Protect_Home", indent_pattern="")
        if span is not None:
            blk = nc[span[0] : span[1] + 1]
            if (
                "date > 1942.9.1" not in blk
                or not re.search(r"\bratio\s*=\s*0\.12\b", blk)
                or re.search(r"type\s*=\s*garrison\s+value\s*=\s*60\b", blk)
            ):
                errs.append("Unpatched common/ai_strategy/JAP.txt: JAP_Protect_Home missing 1942.9.1 / ratio=0.12 / garrison=25")
        span = _locate_named_block(nc, "JAP_Protect_Home_Less", indent_pattern="")
        if span is not None:
            blk = nc[span[0] : span[1] + 1]
            if "date > 1942.9.1" not in blk or not re.search(r"\bratio\s*=\s*0\.10\b", blk):
                errs.append("Unpatched common/ai_strategy/JAP.txt: JAP_Protect_Home_Less missing 1942.9.1 / ratio=0.10")

    # 19d-1. common/ai_navy/taskforce/JAP_taskforce_templates.txt
    fp_tf = out_mod / "common/ai_navy/taskforce/JAP_taskforce_templates.txt"
    if fp_tf.is_file():
        text, has_bom, _ = _read_text_meta(fp_tf)
        if has_bom:
            errs.append("common/ai_navy/taskforce/JAP_taskforce_templates.txt must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append("common/ai_navy/taskforce/JAP_taskforce_templates.txt has unbalanced braces")
        nc = _strip_comments(text)
        if "JAP_Patrol_Dominance" not in nc:
            errs.append("Unpatched JAP_taskforce_templates.txt: missing JAP_Patrol_Dominance template")
        pat_span = _locate_named_block(nc, "JAP_Naval_Patrol", indent_pattern="")
        if pat_span is not None and "factor = 10" not in nc[pat_span[0] : pat_span[1] + 1]:
            errs.append("Unpatched JAP_taskforce_templates.txt: JAP_Naval_Patrol missing ai_will_do factor = 10")
        st_span = _locate_named_block(nc, "JAP_Naval_Strike", indent_pattern="")
        if st_span is not None and "submarine" in nc[st_span[0] : st_span[1] + 1]:
            errs.append("Unpatched JAP_taskforce_templates.txt: JAP_Naval_Strike still contains submarine")
        inv_span = _locate_named_block(nc, "JAP_Naval_Invasion_Support", indent_pattern="")
        if inv_span is not None:
            iblk = nc[inv_span[0] : inv_span[1] + 1]
            if "submarine" in iblk or "carrier" in iblk:
                errs.append("Unpatched JAP_taskforce_templates.txt: JAP_Naval_Invasion_Support still contains submarine or carrier")
        raid_span = _locate_named_block(nc, "JAP_Convoy_Raiding", indent_pattern="")
        if raid_span is not None:
            rblk = nc[raid_span[0] : raid_span[1] + 1]
            if "light_cruiser" in rblk or "destroyer" in rblk:
                errs.append("Unpatched JAP_taskforce_templates.txt: JAP_Convoy_Raiding still contains light_cruiser or destroyer")

    # 19d-2. common/ai_navy/fleet/JAP_fleet_templates.txt
    fp_fl = out_mod / "common/ai_navy/fleet/JAP_fleet_templates.txt"
    if fp_fl.is_file():
        text, has_bom, _ = _read_text_meta(fp_fl)
        if has_bom:
            errs.append("common/ai_navy/fleet/JAP_fleet_templates.txt must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append("common/ai_navy/fleet/JAP_fleet_templates.txt has unbalanced braces")
        nc = _strip_comments(text)
        fl_span = _locate_named_block(nc, "JAP_dominance_fleet_1", indent_pattern="")
        if fl_span is not None:
            fblk = nc[fl_span[0] : fl_span[1] + 1]
            if (
                "JAP_Patrol_Dominance = 2" not in fblk
                or "JAP_Naval_Patrol = 6" not in fblk
                or "JAP_Naval_Invasion_Support = 1" not in fblk
            ):
                errs.append("Unpatched JAP_fleet_templates.txt: JAP_dominance_fleet_1 missing 1.20 patrol parity")
        for aux_key in ("JAP_raiding_fleet_2", "JAP_escort_fleet_3", "JAP_minelaying_fleet_4"):
            aux_span = _locate_named_block(nc, aux_key, indent_pattern="")
            if aux_span is not None:
                ablk = nc[aux_span[0] : aux_span[1] + 1]
                if "JAP_Naval_Strike" in ablk or "JAP_Naval_Invasion_Support" in ablk:
                    errs.append(f"Unpatched JAP_fleet_templates.txt: {aux_key} still leaks JAP_Naval_Strike/Invasion_Support")

    # 19d-3. common/ai_navy/goals/goals_JAP.txt
    fp_goals = out_mod / "common/ai_navy/goals/goals_JAP.txt"
    if fp_goals.is_file():
        text, has_bom, _ = _read_text_meta(fp_goals)
        if has_bom:
            errs.append("common/ai_navy/goals/goals_JAP.txt must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append("common/ai_navy/goals/goals_JAP.txt has unbalanced braces")
        nc = _strip_comments(text)
        dom_span = _locate_named_block(nc, "JAP_naval_dominance", indent_pattern="")
        if dom_span is not None:
            dblk = nc[dom_span[0] : dom_span[1] + 1]
            if not re.search(r"\bmin_priority\s*=\s*60\b", dblk) or not re.search(r"\bmax_priority\s*=\s*100\b", dblk):
                errs.append("Unpatched goals_JAP.txt: JAP_naval_dominance missing min_priority=60 / max_priority=100")
        inv_span = _locate_named_block(nc, "JAP_naval_invasion_support", indent_pattern="")
        if inv_span is not None:
            iblk = nc[inv_span[0] : inv_span[1] + 1]
            if not re.search(r"\bmin_priority\s*=\s*45\b", iblk) or not re.search(r"\bmax_priority\s*=\s*85\b", iblk):
                errs.append("Unpatched goals_JAP.txt: JAP_naval_invasion_support missing min_priority=45 / max_priority=85")

    # 19e. events/JAP_events.txt
    fp_jap = out_mod / "events/JAP_events.txt"
    if fp_jap.is_file():
        text, has_bom, _ = _read_text_meta(fp_jap)
        if has_bom:
            errs.append("events/JAP_events.txt must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append("events/JAP_events.txt has unbalanced braces")
        span = _locate_event_span(text, "JAP_Indochina.2")
        if span is not None:
            blk = _strip_comments(text[span[0] : span[1] + 1])
            if "DHGE_AUTONOMY_JAP_Military_Admin" not in blk or "DHGE_JAP_INDOCHINA_OCCUPIED" not in blk:
                errs.append(
                    "Unpatched events/JAP_events.txt: JAP_Indochina.2 missing VIN Military_Admin upgrade / DHGE_JAP_INDOCHINA_OCCUPIED log"
                )

    return errs


# ---------------------------------------------------------------------------
# Patch 37 (v3.0.1): events/ETS_events.txt + history/units/ETS_1933.txt
# Narrow Feb 1933 Khotan uprising (ETS.1) to Hotan (831) + Kunlun (1072),
# removing premature transfers of 830/1701/1700, and relocate "Kyrgyz Militia"
# from province 1766 (830-Kizilsu) to province 8042 (831-Hotan).
# ---------------------------------------------------------------------------
V301_ETS_PATCH_MARKER = "# [Shattered Dawn v3.0.1 Patch 37]"


def _patch_v301_ets_khotan_scope(out_mod: Path) -> int:
    changed = 0
    ets_ev = out_mod / "events/ETS_events.txt"
    if ets_ev.is_file():
        text, has_bom, nl = _read_text_meta(ets_ev)
        old_ev = (
            "\t\t\tETS = {\n"
            "\t\t\t\ttransfer_state = 831\n"
            "\t\t\t\ttransfer_state = 1072\n"
            "\t\t\t\ttransfer_state = 830\n"
            "\t\t\t\ttransfer_state = 1701\n"
            "\t\t\t\ttransfer_state = 1700\n"
            "\t\t\t\tdeclare_war_on = {"
        )
        new_ev = (
            "\t\t\tETS = {\n"
            f"\t\t\t\t{V301_ETS_PATCH_MARKER} Narrow Feb 1933 Khotan uprising to Hotan (831) + linked Kunlun (1072)\n"
            "\t\t\t\ttransfer_state = 831\n"
            "\t\t\t\ttransfer_state = 1072\n"
            "\t\t\t\tdeclare_war_on = {"
        )
        if V301_ETS_PATCH_MARKER not in text and old_ev in text:
            new_text = text.replace(old_ev, new_ev, 1)
            assert _check_braces_balanced(new_text), "[Patch 37] events/ETS_events.txt brace balance failed"
            _write_text_meta(ets_ev, new_text, force_bom=False, nl=nl)
            changed += 1
        elif has_bom and V301_ETS_PATCH_MARKER in text:
            _write_text_meta(ets_ev, text, force_bom=False, nl=nl)
            changed += 1

    ets_oob = out_mod / "history/units/ETS_1933.txt"
    if ets_oob.is_file():
        text, has_bom, nl = _read_text_meta(ets_oob)
        old_oob = (
            '\tdivision = {\n'
            '\t\tname = "Kyrgyz Militia"\n'
            '\t\tlocation = 1766\n'
            '\t\tdivision_template = "Militia"'
        )
        new_oob = (
            '\tdivision = {\n'
            '\t\tname = "Kyrgyz Militia"\n'
            f'\t\tlocation = 8042 {V301_ETS_PATCH_MARKER} Relocated from 1766 (830-Kizilsu) into 831-Hotan\n'
            '\t\tdivision_template = "Militia"'
        )
        if V301_ETS_PATCH_MARKER not in text and old_oob in text:
            new_text = text.replace(old_oob, new_oob, 1)
            assert _check_braces_balanced(new_text), "[Patch 37] history/units/ETS_1933.txt brace balance failed"
            _write_text_meta(ets_oob, new_text, force_bom=False, nl=nl)
            changed += 1
        elif has_bom and V301_ETS_PATCH_MARKER in text:
            _write_text_meta(ets_oob, text, force_bom=False, nl=nl)
            changed += 1

    return changed


def _verify_v301_ets_khotan_scope(out_mod: Path) -> list[str]:
    errs: list[str] = []
    ets_ev = out_mod / "events/ETS_events.txt"
    if ets_ev.is_file():
        text, has_bom, _ = _read_text_meta(ets_ev)
        if has_bom:
            errs.append("[Patch 37] events/ETS_events.txt must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append("[Patch 37] events/ETS_events.txt has unbalanced braces")
        else:
            nc = _strip_comments(text)
            m = re.search(r"(?m)^country_event\s*=\s*\{\s*\n\s*id\s*=\s*ETS\.1\b", nc)
            if m:
                c_end = _find_matching_brace(nc, nc.index("{", m.start()))
                blk = nc[m.start() : c_end + 1] if c_end > 0 else ""
                for keep_id in ("831", "1072"):
                    if not re.search(rf"\btransfer_state\s*=\s*{keep_id}\b", blk):
                        errs.append(f"[Patch 37] ETS.1 missing transfer_state = {keep_id}")
                for drop_id in ("830", "1701", "1700"):
                    if re.search(rf"\btransfer_state\s*=\s*{drop_id}\b", blk):
                        errs.append(f"[Patch 37] ETS.1 still has premature transfer_state = {drop_id}")

    ets_oob = out_mod / "history/units/ETS_1933.txt"
    if ets_oob.is_file():
        text, has_bom, _ = _read_text_meta(ets_oob)
        if has_bom:
            errs.append("[Patch 37] history/units/ETS_1933.txt must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append("[Patch 37] history/units/ETS_1933.txt has unbalanced braces")
        else:
            nc = _strip_comments(text)
            if '"Kyrgyz Militia"' in nc:
                m = re.search(r'name\s*=\s*"Kyrgyz Militia"\s*\n\s*location\s*=\s*(\d+)', nc)
                if not m or m.group(1) != "8042":
                    got = m.group(1) if m else "MISSING"
                    errs.append(f"[Patch 37] ETS_1933.txt Kyrgyz Militia location expected 8042, got {got}")
    return errs


# ---------------------------------------------------------------------------
# Patch 46 (v3.0.2): common/decisions/MEN_decisions.txt — delay MEN_ASSEMBLY to 1939.8.31
# ---------------------------------------------------------------------------
def _patch_v302_men_assembly_date_guard(out_mod: Path) -> int:
    fp = out_mod / "common/decisions/MEN_decisions.txt"
    if not fp.is_file():
        return 0
    text, has_bom, nl = _read_text_meta(fp)
    old = "\t\t\tmodifier = {\n\t\t\t\tfactor = 0\n\t\t\t\tdate < 1936.6.6\n\t\t\t}"
    new = "\t\t\tmodifier = {\n\t\t\t\tfactor = 0\n\t\t\t\tdate < 1939.8.31\n\t\t\t}"
    new_text = _patch_named_block(
        text,
        r"^\tMEN_Second_Assembly_Of_The_Mongols\s*=\s*\{",
        lambda blk: blk.replace(old, new, 1) if old in blk else blk,
    )
    if new_text == text and not has_bom:
        return 0
    assert _check_braces_balanced(new_text), "[Patch 46] MEN_decisions.txt brace balance failed"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v302_men_assembly_date_guard(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "common/decisions/MEN_decisions.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if has_bom:
        errs.append("[Patch 46] common/decisions/MEN_decisions.txt must not have UTF-8 BOM")
    if not _check_braces_balanced(text):
        errs.append("[Patch 46] common/decisions/MEN_decisions.txt has unbalanced braces")
        return errs
    nc = _strip_comments(text)
    m = re.search(r"(?m)^\tMEN_Second_Assembly_Of_The_Mongols\s*=\s*\{", nc)
    if m:
        end = _find_matching_brace(nc, nc.index("{", m.start()))
        blk = nc[m.start() : end + 1] if end > 0 else ""
        if "date < 1936.6.6" in blk or "date < 1939.8.31" not in blk:
            errs.append("[Patch 46] MEN_Second_Assembly_Of_The_Mongols missing date < 1939.8.31 guard")
    return errs


# ---------------------------------------------------------------------------
# Patch 47 (v3.0.2): Unify Sarawak CN name (沙捞越 -> 砂拉越) preserving UTF-8 BOM & LF
# ---------------------------------------------------------------------------
V302_SARAWAK_CN_FILES: tuple[str, ...] = (
    "localisation/simp_chinese/state_names_l_simp_chinese.yml",
    "localisation/simp_chinese/countries_l_simp_chinese.yml",
    "localisation/simp_chinese/SWK_l_simp_chinese.yml",
)


def _patch_v302_sarawak_cn_unification(out_mod: Path) -> int:
    changed = 0
    for rel in V302_SARAWAK_CN_FILES:
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, nl = _read_text_meta(fp)
        if "沙捞越" not in text:
            if not has_bom:
                _write_text_meta(fp, text, force_bom=True, nl=nl)
                changed += 1
            continue
        new_text = text.replace("沙捞越", "砂拉越")
        _write_text_meta(fp, new_text, force_bom=True, nl=nl)
        changed += 1
    return changed


def _verify_v302_sarawak_cn_unification(out_mod: Path) -> list[str]:
    errs: list[str] = []
    for rel in V302_SARAWAK_CN_FILES:
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, _ = _read_text_meta(fp)
        if not has_bom:
            errs.append(f"[Patch 47] {rel} missing UTF-8 BOM")
        if "沙捞越" in text:
            errs.append(f"[Patch 47] {rel} still contains legacy '沙捞越'")
    return errs


# ---------------------------------------------------------------------------
# Patch 56 (v3.0.2): common/national_focus/JAP_focus.txt — JAP_Hakko_Ichiu post-1940 AI weight
# ---------------------------------------------------------------------------
def _patch_v302_jap_hakko_ichiu_ai_weight(out_mod: Path) -> int:
    fp = out_mod / "common/national_focus/JAP_focus.txt"
    if not fp.is_file():
        return 0
    text, has_bom, nl = _read_text_meta(fp)
    old = "\t\tai_will_do = {\n\t\t\tbase = 3\n\t\t}"
    new = (
        "\t\tai_will_do = {\n"
        "\t\t\tbase = 3\n"
        "\t\t\tmodifier = {\n"
        "\t\t\t\tadd = 40\n"
        "\t\t\t\tdate > 1940.6.1\n"
        "\t\t\t\tis_historical_focus_on = yes\n"
        "\t\t\t}\n"
        "\t\t}"
    )
    new_text = _patch_named_block(
        text,
        r"^\tfocus\s*=\s*\{\s*\n\s*id\s*=\s*JAP_Hakko_Ichiu\b",
        lambda blk: blk if "add = 40" in blk else blk.replace(old, new, 1),
    )
    if new_text == text and not has_bom:
        return 0
    assert _check_braces_balanced(new_text), "[Patch 56] common/national_focus/JAP_focus.txt brace balance failed"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v302_jap_hakko_ichiu_ai_weight(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "common/national_focus/JAP_focus.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if has_bom:
        errs.append("[Patch 56] common/national_focus/JAP_focus.txt must not have UTF-8 BOM")
    if not _check_braces_balanced(text):
        errs.append("[Patch 56] common/national_focus/JAP_focus.txt has unbalanced braces")
        return errs
    nc = _strip_comments(text)
    m = re.search(r"(?m)^\tfocus\s*=\s*\{\s*\n\s*id\s*=\s*JAP_Hakko_Ichiu\b", nc)
    if m:
        end = _find_matching_brace(nc, nc.index("{", m.start()))
        blk = nc[m.start() : end + 1] if end > 0 else ""
        if "base = 3" in blk and "date > 1940.6.1" not in blk:
            errs.append("[Patch 56] JAP_Hakko_Ichiu missing post-1940.6.1 add = 40 AI weight")
    return errs


# ---------------------------------------------------------------------------
# Patch 65 (v3.0.3): events/JAP_events.txt — JAP_Indochina.2 VIN/FRI clean peace
#   (leave_faction + white_peace Axis/non-JAP + end_wars = yes). Fixes P0 JAP-GER war!
#   Runs AFTER Patch 19e.
# ---------------------------------------------------------------------------

V303_JAP_INDO2_OLD = (
    "\toption = {\n"
    "\t\tname = JAP_Indochina.2.A\n"
    "\t\tJAP = {\n"
    "\t\t\tif = {\n"
    "\t\t\t\tlimit = { country_exists = VIN }\n"
    "\t\t\t\tset_autonomy = {\n"
    "\t\t\t\t\ttarget = VIN\n"
    "\t\t\t\t\tautonomy_state = DHGE_AUTONOMY_JAP_Military_Admin\n"
    "\t\t\t\t\tend_wars = no\n"
    "\t\t\t\t}\n"
    "\t\t\t\tdiplomatic_relation = { country = VIN relation = military_access active = yes }\n"
    "\t\t\t\tdiplomatic_relation = { country = VIN relation = docking_rights active = yes }\n"
    "\t\t\t\tVIN = {\n"
    "\t\t\t\t\tdiplomatic_relation = { country = JAP relation = military_access active = yes }\n"
    "\t\t\t\t\tdiplomatic_relation = { country = JAP relation = docking_rights active = yes }\n"
    "\t\t\t\t}\n"
    "\t\t\t}\n"
    "\t\t\telse = {\n"
    "\t\t\t\tset_autonomy = {\n"
    "\t\t\t\t\ttarget = FRI\n"
    "\t\t\t\t\tautonomy_state = AUTONOMY_Imperial_Associate\n"
    "\t\t\t\t}\n"
    "\t\t\t}\n"
    "\t\t\tset_country_flag = DHGE_jap_indochina_done\n"
    "\t\t\tset_global_flag = DHGE_jap_indochina_occupied\n"
    '\t\t\tlog = "DHGE_JAP_INDOCHINA_OCCUPIED src=JAP_Indochina.2 date=[GetDateText]"\n'
    "\t\t}"
)
V303_JAP_INDO2_NEW = (
    "\toption = {\n"
    "\t\tname = JAP_Indochina.2.A\n"
    "\t\tJAP = {\n"
    "\t\t\tif = {\n"
    "\t\t\t\tlimit = { country_exists = VIN }\n"
    "\t\t\t\tVIN = {\n"
    "\t\t\t\t\tif = {\n"
    "\t\t\t\t\t\tlimit = {\n"
    "\t\t\t\t\t\t\tis_in_faction = yes\n"
    "\t\t\t\t\t\t\tNOT = { is_in_faction_with = JAP }\n"
    "\t\t\t\t\t\t}\n"
    "\t\t\t\t\t\tleave_faction = yes\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t\tif = { limit = { has_war_with = GER } white_peace = GER }\n"
    "\t\t\t\t\tif = { limit = { has_war_with = ITA } white_peace = ITA }\n"
    "\t\t\t\t\tevery_enemy_country = {\n"
    "\t\t\t\t\t\tlimit = {\n"
    "\t\t\t\t\t\t\tOR = {\n"
    "\t\t\t\t\t\t\t\toriginal_tag = GER\n"
    "\t\t\t\t\t\t\t\toriginal_tag = ITA\n"
    "\t\t\t\t\t\t\t\tis_in_faction_with = GER\n"
    "\t\t\t\t\t\t\t\tis_in_faction_with = ITA\n"
    "\t\t\t\t\t\t\t\tis_subject_of = GER\n"
    "\t\t\t\t\t\t\t\tis_subject_of = ITA\n"
    "\t\t\t\t\t\t\t\tNOT = { has_war_with = JAP }\n"
    "\t\t\t\t\t\t\t}\n"
    "\t\t\t\t\t\t}\n"
    "\t\t\t\t\t\twhite_peace = VIN\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t}\n"
    "\t\t\t\tset_autonomy = {\n"
    "\t\t\t\t\ttarget = VIN\n"
    "\t\t\t\t\tautonomy_state = DHGE_AUTONOMY_JAP_Military_Admin\n"
    "\t\t\t\t\tend_wars = yes\n"
    "\t\t\t\t\tend_civil_wars = no\n"
    "\t\t\t\t}\n"
    "\t\t\t\tdiplomatic_relation = { country = VIN relation = military_access active = yes }\n"
    "\t\t\t\tdiplomatic_relation = { country = VIN relation = docking_rights active = yes }\n"
    "\t\t\t\tVIN = {\n"
    "\t\t\t\t\tdiplomatic_relation = { country = JAP relation = military_access active = yes }\n"
    "\t\t\t\t\tdiplomatic_relation = { country = JAP relation = docking_rights active = yes }\n"
    "\t\t\t\t}\n"
    "\t\t\t}\n"
    "\t\t\telse = {\n"
    "\t\t\t\tFRI = {\n"
    "\t\t\t\t\tif = {\n"
    "\t\t\t\t\t\tlimit = {\n"
    "\t\t\t\t\t\t\tis_in_faction = yes\n"
    "\t\t\t\t\t\t\tNOT = { is_in_faction_with = JAP }\n"
    "\t\t\t\t\t\t}\n"
    "\t\t\t\t\t\tleave_faction = yes\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t\tevery_enemy_country = {\n"
    "\t\t\t\t\t\tlimit = {\n"
    "\t\t\t\t\t\t\tOR = {\n"
    "\t\t\t\t\t\t\t\toriginal_tag = GER\n"
    "\t\t\t\t\t\t\t\toriginal_tag = ITA\n"
    "\t\t\t\t\t\t\t\tis_in_faction_with = GER\n"
    "\t\t\t\t\t\t\t\tis_in_faction_with = ITA\n"
    "\t\t\t\t\t\t\t\tNOT = { has_war_with = JAP }\n"
    "\t\t\t\t\t\t\t}\n"
    "\t\t\t\t\t\t}\n"
    "\t\t\t\t\t\twhite_peace = FRI\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t}\n"
    "\t\t\t\tset_autonomy = {\n"
    "\t\t\t\t\ttarget = FRI\n"
    "\t\t\t\t\tautonomy_state = AUTONOMY_Imperial_Associate\n"
    "\t\t\t\t\tend_wars = yes\n"
    "\t\t\t\t\tend_civil_wars = no\n"
    "\t\t\t\t}\n"
    "\t\t\t}\n"
    "\t\t\tset_country_flag = DHGE_jap_indochina_done\n"
    "\t\t\tset_global_flag = DHGE_jap_indochina_occupied\n"
    '\t\t\tlog = "DHGE_JAP_INDOCHINA_OCCUPIED src=JAP_Indochina.2 date=[GetDateText]"\n'
    "\t\t}"
)


def _patch_v303_jap_indochina_vin_clean_peace(out_mod: Path) -> int:
    fp = out_mod / "events/JAP_events.txt"
    if not fp.is_file():
        return 0
    text, has_bom, nl = _read_text_meta(fp)
    if V303_JAP_INDO2_OLD not in text:
        if has_bom:
            _write_text_meta(fp, text, force_bom=False, nl=nl)
            return 1
        return 0
    new_text = text.replace(V303_JAP_INDO2_OLD, V303_JAP_INDO2_NEW, 1)
    assert _check_braces_balanced(new_text), "[Patch 65] events/JAP_events.txt brace balance failed"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v303_jap_indochina_vin_clean_peace(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "events/JAP_events.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if has_bom:
        errs.append("[Patch 65] events/JAP_events.txt must not have UTF-8 BOM")
    if not _check_braces_balanced(text):
        errs.append("[Patch 65] events/JAP_events.txt has unbalanced braces")
        return errs
    sp = _locate_event_span(text, "JAP_Indochina.2")
    if sp is not None:
        blk = _strip_comments(text[sp[0] : sp[1] + 1])
        if "DHGE_AUTONOMY_JAP_Military_Admin" in blk:
            if "end_wars = yes" not in blk or "white_peace = VIN" not in blk or "leave_faction = yes" not in blk:
                errs.append("[Patch 65] JAP_Indochina.2 missing VIN clean peace (leave_faction/white_peace/end_wars = yes)")
    return errs


# ---------------------------------------------------------------------------
# Patch 66 (v3.0.3): events/CHI_events.txt — CHI_Fujian.2 isolation ideas
# ---------------------------------------------------------------------------

V303_CHI_FUJ_OLD = (
    "\t\tFUJ = { load_oob = FUJ_1933 }\n"
    "\t\tdeclare_war_on = {\n"
    "\t\t\ttarget = FUJ\n"
    "\t\t\ttype = annex_everything\n"
    "\t\t}"
)
V303_CHI_FUJ_NEW = (
    "\t\tFUJ = {\n"
    "\t\t\tload_oob = FUJ_1933\n"
    "\t\t\tif = {\n"
    "\t\t\t\tlimit = { is_ai = yes is_historical_focus_on = yes NOT = { has_idea = DHGE_v303_FUJ_isolated_revolt } }\n"
    "\t\t\t\tadd_ideas = DHGE_v303_FUJ_isolated_revolt\n"
    "\t\t\t}\n"
    "\t\t}\n"
    "\t\tif = {\n"
    "\t\t\tlimit = { is_ai = yes is_historical_focus_on = yes NOT = { has_idea = DHGE_v303_CHI_fujian_suppression } }\n"
    "\t\t\tadd_ideas = DHGE_v303_CHI_fujian_suppression\n"
    "\t\t}\n"
    "\t\tdeclare_war_on = {\n"
    "\t\t\ttarget = FUJ\n"
    "\t\t\ttype = annex_everything\n"
    "\t\t}"
)


def _patch_v303_chi_fujian_isolation(out_mod: Path) -> int:
    fp = out_mod / "events/CHI_events.txt"
    if not fp.is_file():
        return 0
    text, has_bom, nl = _read_text_meta(fp)
    if V303_CHI_FUJ_OLD not in text:
        if has_bom:
            _write_text_meta(fp, text, force_bom=False, nl=nl)
            return 1
        return 0
    new_text = text.replace(V303_CHI_FUJ_OLD, V303_CHI_FUJ_NEW, 1)
    assert _check_braces_balanced(new_text), "[Patch 66] events/CHI_events.txt brace balance failed"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v303_chi_fujian_isolation(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "events/CHI_events.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if has_bom:
        errs.append("[Patch 66] events/CHI_events.txt must not have UTF-8 BOM")
    if not _check_braces_balanced(text):
        errs.append("[Patch 66] events/CHI_events.txt has unbalanced braces")
        return errs
    if V303_CHI_FUJ_OLD in text:
        errs.append("[Patch 66] CHI_Fujian.2 missing DHGE_v303_FUJ_isolated_revolt / DHGE_v303_CHI_fujian_suppression")
    return errs
