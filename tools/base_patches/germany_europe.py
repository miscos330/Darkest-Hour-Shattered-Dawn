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


def _patch_anschluss_historical_peace(out_mod: Path) -> int:
    """Keep historical 1938 Anschluss peaceful under AI: clear AI ITA/CZE guarantees & lock AUS accept."""
    fp = out_mod / "events/GER_events.txt"
    if not fp.is_file():
        return 0
    text, _, nl = _read_text_meta(fp)
    new_text = text

    # 11a. GER_Anschluss.1 (AUS scope): clear AI ITA/CZE guarantees under historical focus
    m1 = re.search(r"(?m)^country_event\s*=\s*\{\s*\n\s*id\s*=\s*GER_Anschluss\.1\b", new_text)
    if m1:
        e1_open = new_text.index("{", m1.start())
        e1_close = _find_matching_brace(new_text, e1_open)
        if e1_close > 0:
            eblk = new_text[m1.start() : e1_close + 1]
            if "relation = guarantee" not in _strip_comments(eblk):
                old_h = (
                    "\t\thidden_effect = {\n"
                    "\t\t\tGER = {\n"
                    "\t\t\t\tcountry_event = {\n"
                    "\t\t\t\t\tid = GER_Anschluss.2\n"
                    "\t\t\t\t\thours = 6\n"
                    "\t\t\t\t}\n"
                    "\t\t\t}\n"
                    "\t\t}"
                )
                new_h = (
                    "\t\thidden_effect = {\n"
                    "\t\t\tif = {\n"
                    "\t\t\t\tlimit = {\n"
                    "\t\t\t\t\tis_historical_focus_on = yes\n"
                    "\t\t\t\t\tis_ai = yes\n"
                    "\t\t\t\t}\n"
                    "\t\t\t\tif = {\n"
                    "\t\t\t\t\tlimit = {\n"
                    "\t\t\t\t\t\tITA = {\n"
                    "\t\t\t\t\t\t\tis_ai = yes\n"
                    "\t\t\t\t\t\t\thas_guaranteed = AUS\n"
                    "\t\t\t\t\t\t}\n"
                    "\t\t\t\t\t}\n"
                    "\t\t\t\t\tITA = {\n"
                    "\t\t\t\t\t\tdiplomatic_relation = {\n"
                    "\t\t\t\t\t\t\tcountry = AUS\n"
                    "\t\t\t\t\t\t\trelation = guarantee\n"
                    "\t\t\t\t\t\t\tactive = no\n"
                    "\t\t\t\t\t\t}\n"
                    "\t\t\t\t\t}\n"
                    "\t\t\t\t}\n"
                    "\t\t\t\tif = {\n"
                    "\t\t\t\t\tlimit = {\n"
                    "\t\t\t\t\t\tCZE = {\n"
                    "\t\t\t\t\t\t\tis_ai = yes\n"
                    "\t\t\t\t\t\t\thas_guaranteed = AUS\n"
                    "\t\t\t\t\t\t}\n"
                    "\t\t\t\t\t}\n"
                    "\t\t\t\t\tCZE = {\n"
                    "\t\t\t\t\t\tdiplomatic_relation = {\n"
                    "\t\t\t\t\t\t\tcountry = AUS\n"
                    "\t\t\t\t\t\t\trelation = guarantee\n"
                    "\t\t\t\t\t\t\tactive = no\n"
                    "\t\t\t\t\t\t}\n"
                    "\t\t\t\t\t}\n"
                    "\t\t\t\t}\n"
                    "\t\t\t}\n"
                    "\t\t\tGER = {\n"
                    "\t\t\t\tcountry_event = {\n"
                    "\t\t\t\t\tid = GER_Anschluss.2\n"
                    "\t\t\t\t\thours = 6\n"
                    "\t\t\t\t}\n"
                    "\t\t\t}\n"
                    "\t\t}"
                )
                if old_h in eblk:
                    eblk = eblk.replace(old_h, new_h, 1)
                    new_text = new_text[: m1.start()] + eblk + new_text[e1_close + 1 :]

    # 11b. GER_Anschluss.5 (AUS ultimatum choice): historical AI AUS always accepts peaceful Anschluss
    m5 = re.search(r"(?m)^country_event\s*=\s*\{\s*\n\s*id\s*=\s*GER_Anschluss\.5\b", new_text)
    if m5:
        e5_open = new_text.index("{", m5.start())
        e5_close = _find_matching_brace(new_text, e5_open)
        if e5_close > 0:
            eblk = new_text[m5.start() : e5_close + 1]
            if "is_historical_focus_on" not in _strip_comments(eblk):
                old_5a = (
                    "\t\t\tmodifier = {\n"
                    "\t\t\t\tfactor = 0\n"
                    "\t\t\t\tis_in_faction = yes\n"
                    "\t\t\t}"
                )
                new_5a = (
                    "\t\t\tmodifier = {\n"
                    "\t\t\t\tfactor = 0\n"
                    "\t\t\t\tis_in_faction = yes\n"
                    "\t\t\t\tNOT = {\n"
                    "\t\t\t\t\tAND = {\n"
                    "\t\t\t\t\t\tis_historical_focus_on = yes\n"
                    "\t\t\t\t\t\tis_ai = yes\n"
                    "\t\t\t\t\t\tOR = {\n"
                    "\t\t\t\t\t\t\tGER = { is_ai = yes }\n"
                    "\t\t\t\t\t\t\tGER = { has_army_size = { size > 29 } }\n"
                    "\t\t\t\t\t\t}\n"
                    "\t\t\t\t\t}\n"
                    "\t\t\t\t}\n"
                    "\t\t\t}\n"
                    "\t\t\tmodifier = {\n"
                    "\t\t\t\tadd = 1000\n"
                    "\t\t\t\tis_historical_focus_on = yes\n"
                    "\t\t\t\tis_ai = yes\n"
                    "\t\t\t\tOR = {\n"
                    "\t\t\t\t\tGER = { is_ai = yes }\n"
                    "\t\t\t\t\tGER = { has_army_size = { size > 29 } }\n"
                    "\t\t\t\t}\n"
                    "\t\t\t}"
                )
                old_5b = (
                    "\t\tname = GER_Anschluss.5.B\n"
                    "\t\tai_chance = {\n"
                    "\t\t\tbase = 2"
                )
                new_5b = (
                    "\t\tname = GER_Anschluss.5.B\n"
                    "\t\tai_chance = {\n"
                    "\t\t\tbase = 2\n"
                    "\t\t\tmodifier = {\n"
                    "\t\t\t\tfactor = 0\n"
                    "\t\t\t\tis_historical_focus_on = yes\n"
                    "\t\t\t\tis_ai = yes\n"
                    "\t\t\t\tOR = {\n"
                    "\t\t\t\t\tGER = { is_ai = yes }\n"
                    "\t\t\t\t\tGER = { has_army_size = { size > 29 } }\n"
                    "\t\t\t\t}\n"
                    "\t\t\t}"
                )
                if old_5a in eblk and old_5b in eblk:
                    eblk = eblk.replace(old_5a, new_5a, 1).replace(old_5b, new_5b, 1)
                    new_text = new_text[: m5.start()] + eblk + new_text[e5_close + 1 :]

    if new_text != text:
        _write_text_meta(fp, new_text, force_bom=False, nl=nl)
        return 1
    return 0


def _verify_anschluss_historical_peace(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "events/GER_events.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if has_bom:
        errs.append("events/GER_events.txt must not have UTF-8 BOM")
    nc = _strip_comments(text)
    m1 = re.search(r"(?m)^country_event\s*=\s*\{\s*\n\s*id\s*=\s*GER_Anschluss\.1\b", nc)
    if m1:
        e1_close = _find_matching_brace(nc, nc.index("{", m1.start()))
        if e1_close > 0 and "relation = guarantee" not in nc[m1.start() : e1_close + 1]:
            errs.append("Unpatched events/GER_events.txt: GER_Anschluss.1 missing AI guarantee revocation")
    m5 = re.search(r"(?m)^country_event\s*=\s*\{\s*\n\s*id\s*=\s*GER_Anschluss\.5\b", nc)
    if m5:
        e5_close = _find_matching_brace(nc, nc.index("{", m5.start()))
        if e5_close > 0:
            blk5 = nc[m5.start() : e5_close + 1]
            if blk5.count("is_historical_focus_on = yes") < 3:
                errs.append("Unpatched events/GER_events.txt: GER_Anschluss.5 missing historical peaceful accept lock")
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


def _patch_v210_europe_and_act2_fixes(out_mod: Path) -> int:
    patched = 0

    # E1: events/GER_events.txt (GER_Anschluss.6 — grant GER cores on all 12 Austrian states before annex_country)
    fp_ger = out_mod / "events/GER_events.txt"
    if fp_ger.is_file():
        text, _, nl = _read_text_meta(fp_ger)
        m_ans = re.search(r"(?m)^news_event\s*=\s*\{\s*\n\s*id\s*=\s*GER_Anschluss\.6\b", text)
        if m_ans:
            e_open = text.index("{", m_ans.start())
            e_close = _find_matching_brace(text, e_open)
            if e_close > 0:
                eblk = text[m_ans.start() : e_close + 1]
                if "add_core_of = GER" not in _strip_comments(eblk):
                    old_ans = (
                        "\t\tAUS = {\n"
                        "\t\t\tremove_state_claim = 39\n"
                        "\t\t}\n"
                        "\t\tannex_country = {\n"
                        "\t\t\ttarget = AUS\n"
                        "\t\t\ttransfer_troops = no\n"
                        "\t\t}"
                    )
                    state_lines = "".join(f"\t\t\t\t\tstate = {sid}\n" for sid in _AUS_CORE_STATES_1933)
                    new_ans = (
                        "\t\tAUS = {\n"
                        "\t\t\tremove_state_claim = 39\n"
                        "\t\t}\n"
                        "\t\t# [Shattered Dawn v2.1.0 U4] Grant German cores on all 12 historical Austrian states (matching DHGE_aus.50.b)\n"
                        "\t\tevery_state = {\n"
                        "\t\t\tlimit = {\n"
                        "\t\t\t\tOR = {\n"
                        "\t\t\t\t\tis_owned_by = AUS\n"
                        f"{state_lines}"
                        "\t\t\t\t}\n"
                        "\t\t\t\tNOT = { state = 39 }\n"
                        "\t\t\t}\n"
                        "\t\t\tadd_core_of = GER\n"
                        "\t\t}\n"
                        "\t\tannex_country = {\n"
                        "\t\t\ttarget = AUS\n"
                        "\t\t\ttransfer_troops = no\n"
                        "\t\t}"
                    )
                    if old_ans in eblk:
                        new_text = text[: m_ans.start()] + eblk.replace(old_ans, new_ans, 1) + text[e_close + 1 :]
                        _write_text_meta(fp_ger, new_text, force_bom=False, nl=nl)
                        patched += 1

    # E2: common/decisions/_War_Room_Operations_decisions.txt (operation_barbarossa_decision_launch_operation)
    fp_wr = out_mod / "common/decisions/_War_Room_Operations_decisions.txt"
    if fp_wr.is_file():
        text, _, nl = _read_text_meta(fp_wr)
        new_text = _upgrade_barbarossa_launch_ai(text)
        if new_text != text:
            _write_text_meta(fp_wr, new_text, force_bom=False, nl=nl)
            patched += 1

    # E3: events/YUG_events.txt (YUG_Capitulation.1 — transfer MNT/MAC/CRO/SER states BEFORE set_autonomy)
    fp_yug = out_mod / "events/YUG_events.txt"
    if fp_yug.is_file():
        text, _, nl = _read_text_meta(fp_yug)
        m_yug = re.search(r"(?m)^country_event\s*=\s*\{\s*\n\s*id\s*=\s*YUG_Capitulation\.1\b", text)
        if m_yug:
            e_open = text.index("{", m_yug.start())
            e_close = _find_matching_brace(text, e_open)
            if e_close > 0:
                eblk = text[m_yug.start() : e_close + 1]
                new_eblk = eblk
                yug_swaps = (
                    (
                        "\t\t\t\t\tset_autonomy = {\n"
                        "\t\t\t\t\t\ttarget = MNT\n"
                        "\t\t\t\t\t\tautonomy_state = AUTONOMY_Marionettenstaat\n"
                        "\t\t\t\t\t}\n"
                        "\t\t\t\t\tMNT = {\n"
                        "\t\t\t\t\t\tevery_core_state = {\n"
                        "\t\t\t\t\t\t\tlimit = {\n"
                        "\t\t\t\t\t\t\t\tis_owned_by = YUG\n"
                        "\t\t\t\t\t\t\t}\n"
                        "\t\t\t\t\t\t\ttransfer_state_to = MNT\n"
                        "\t\t\t\t\t\t}\n"
                        "\t\t\t\t\t}",
                        "\t\t\t\t\tMNT = {\n"
                        "\t\t\t\t\t\tevery_core_state = {\n"
                        "\t\t\t\t\t\t\tlimit = {\n"
                        "\t\t\t\t\t\t\t\tis_owned_by = YUG\n"
                        "\t\t\t\t\t\t\t}\n"
                        "\t\t\t\t\t\t\ttransfer_state_to = MNT\n"
                        "\t\t\t\t\t\t}\n"
                        "\t\t\t\t\t}\n"
                        "\t\t\t\t\tset_autonomy = {\n"
                        "\t\t\t\t\t\ttarget = MNT\n"
                        "\t\t\t\t\t\tautonomy_state = AUTONOMY_Marionettenstaat\n"
                        "\t\t\t\t\t}",
                    ),
                    (
                        "\t\t\t\t\tset_autonomy = {\n"
                        "\t\t\t\t\t\ttarget = MAC\n"
                        "\t\t\t\t\t\tautonomy_state = AUTONOMY_Marionettenstaat\n"
                        "\t\t\t\t\t}\n"
                        "\t\t\t\t\tMAC = {\n"
                        "\t\t\t\t\t\tevery_core_state = {\n"
                        "\t\t\t\t\t\t\tlimit = {\n"
                        "\t\t\t\t\t\t\t\tis_owned_by = YUG\n"
                        "\t\t\t\t\t\t\t}\n"
                        "\t\t\t\t\t\t\ttransfer_state_to = MAC\n"
                        "\t\t\t\t\t\t}\n"
                        "\t\t\t\t\t}",
                        "\t\t\t\t\tMAC = {\n"
                        "\t\t\t\t\t\tevery_core_state = {\n"
                        "\t\t\t\t\t\t\tlimit = {\n"
                        "\t\t\t\t\t\t\t\tis_owned_by = YUG\n"
                        "\t\t\t\t\t\t\t}\n"
                        "\t\t\t\t\t\t\ttransfer_state_to = MAC\n"
                        "\t\t\t\t\t\t}\n"
                        "\t\t\t\t\t}\n"
                        "\t\t\t\t\tset_autonomy = {\n"
                        "\t\t\t\t\t\ttarget = MAC\n"
                        "\t\t\t\t\t\tautonomy_state = AUTONOMY_Marionettenstaat\n"
                        "\t\t\t\t\t}",
                    ),
                    (
                        "\t\t\t\t# Croatia\n"
                        "\t\t\t\tset_autonomy = {\n"
                        "\t\t\t\t\ttarget = CRO\n"
                        "\t\t\t\t\tautonomy_state = AUTONOMY_Marionettenstaat\n"
                        "\t\t\t\t}\n"
                        "\t\t\t\tevery_state = {\n"
                        "\t\t\t\t\tlimit = {\n"
                        "\t\t\t\t\t\tis_owned_by = YUG\n"
                        "\t\t\t\t\t\tOR = {\n"
                        "\t\t\t\t\t\t\tis_core_of = CRO\n"
                        "\t\t\t\t\t\t\tis_core_of = BOS\n"
                        "\t\t\t\t\t\t\tstate = 819\n"
                        "\t\t\t\t\t\t}\n"
                        "\t\t\t\t\t}\n"
                        "\t\t\t\t\ttransfer_state_to = CRO\n"
                        "\t\t\t\t}\n"
                        "\t\t\t\t# Serbia\n"
                        "\t\t\t\tset_autonomy = {\n"
                        "\t\t\t\t\ttarget = SER\n"
                        "\t\t\t\t\tautonomy_state = AUTONOMY_Militarverwaltung\n"
                        "\t\t\t\t}\n"
                        "\t\t\t\tSER = {\n"
                        "\t\t\t\t\ttransfer_state = 107 # Contested tags need at least 1 state\n"
                        "\t\t\t\t\tevery_core_state = {\n"
                        "\t\t\t\t\t\tlimit = {\n"
                        "\t\t\t\t\t\t\tis_owned_by = YUG\n"
                        "\t\t\t\t\t\t}\n"
                        "\t\t\t\t\t\tset_state_controller_to = SER\n"
                        "\t\t\t\t\t\tadd_contested_owner = SER\n"
                        "\t\t\t\t\t}\n"
                        "\t\t\t\t}",
                        "\t\t\t\t# [Shattered Dawn v2.1.0] Transfer CRO/SER territory BEFORE set_autonomy (fixes 0-state loser=SER winner=LUX capitulation)\n"
                        "\t\t\t\t# Croatia\n"
                        "\t\t\t\tevery_state = {\n"
                        "\t\t\t\t\tlimit = {\n"
                        "\t\t\t\t\t\tis_owned_by = YUG\n"
                        "\t\t\t\t\t\tOR = {\n"
                        "\t\t\t\t\t\t\tis_core_of = CRO\n"
                        "\t\t\t\t\t\t\tis_core_of = BOS\n"
                        "\t\t\t\t\t\t\tstate = 819\n"
                        "\t\t\t\t\t\t}\n"
                        "\t\t\t\t\t}\n"
                        "\t\t\t\t\ttransfer_state_to = CRO\n"
                        "\t\t\t\t}\n"
                        "\t\t\t\tset_autonomy = {\n"
                        "\t\t\t\t\ttarget = CRO\n"
                        "\t\t\t\t\tautonomy_state = AUTONOMY_Marionettenstaat\n"
                        "\t\t\t\t}\n"
                        "\t\t\t\t# Serbia\n"
                        "\t\t\t\tSER = {\n"
                        "\t\t\t\t\ttransfer_state = 107 # Contested tags need at least 1 state\n"
                        "\t\t\t\t\t107 = { set_state_controller_to = SER }\n"
                        "\t\t\t\t\tevery_core_state = {\n"
                        "\t\t\t\t\t\tlimit = {\n"
                        "\t\t\t\t\t\t\tis_owned_by = YUG\n"
                        "\t\t\t\t\t\t}\n"
                        "\t\t\t\t\t\tset_state_controller_to = SER\n"
                        "\t\t\t\t\t\tadd_contested_owner = SER\n"
                        "\t\t\t\t\t}\n"
                        "\t\t\t\t}\n"
                        "\t\t\t\tset_autonomy = {\n"
                        "\t\t\t\t\ttarget = SER\n"
                        "\t\t\t\t\tautonomy_state = AUTONOMY_Militarverwaltung\n"
                        "\t\t\t\t}",
                    ),
                    (
                        "\t\t\t\t# Croatia\n"
                        "\t\t\t\tset_autonomy = {\n"
                        "\t\t\t\t\ttarget = CRO\n"
                        "\t\t\t\t\tautonomy_state = AUTONOMY_Marionettenstaat\n"
                        "\t\t\t\t}\n"
                        "\t\t\t\tevery_state = {\n"
                        "\t\t\t\t\tlimit = {\n"
                        "\t\t\t\t\t\tis_owned_by = YUG\n"
                        "\t\t\t\t\t\tOR = {\n"
                        "\t\t\t\t\t\t\tis_core_of = CRO\n"
                        "\t\t\t\t\t\t\tis_core_of = BOS\n"
                        "\t\t\t\t\t\t\tstate = 819\n"
                        "\t\t\t\t\t\t}\n"
                        "\t\t\t\t\t}\n"
                        "\t\t\t\t\ttransfer_state_to = CRO\n"
                        "\t\t\t\t}\n"
                        "\t\t\t\t# Serbia\n"
                        "\t\t\t\tset_autonomy = {\n"
                        "\t\t\t\t\ttarget = SER\n"
                        "\t\t\t\t\tautonomy_state = AUTONOMY_Militarverwaltung\n"
                        "\t\t\t\t}\n"
                        "\t\t\t\tSER = {\n"
                        "\t\t\t\t\tevery_core_state = {\n"
                        "\t\t\t\t\t\tlimit = {\n"
                        "\t\t\t\t\t\t\tis_owned_by = YUG\n"
                        "\t\t\t\t\t\t}\n"
                        "\t\t\t\t\t\ttransfer_state_to = SER\n"
                        "\t\t\t\t\t}\n"
                        "\t\t\t\t}",
                        "\t\t\t\t# [Shattered Dawn v2.1.0] Transfer CRO/SER territory BEFORE set_autonomy (non-Allies branch)\n"
                        "\t\t\t\t# Croatia\n"
                        "\t\t\t\tevery_state = {\n"
                        "\t\t\t\t\tlimit = {\n"
                        "\t\t\t\t\t\tis_owned_by = YUG\n"
                        "\t\t\t\t\t\tOR = {\n"
                        "\t\t\t\t\t\t\tis_core_of = CRO\n"
                        "\t\t\t\t\t\t\tis_core_of = BOS\n"
                        "\t\t\t\t\t\t\tstate = 819\n"
                        "\t\t\t\t\t\t}\n"
                        "\t\t\t\t\t}\n"
                        "\t\t\t\t\ttransfer_state_to = CRO\n"
                        "\t\t\t\t}\n"
                        "\t\t\t\tset_autonomy = {\n"
                        "\t\t\t\t\ttarget = CRO\n"
                        "\t\t\t\t\tautonomy_state = AUTONOMY_Marionettenstaat\n"
                        "\t\t\t\t}\n"
                        "\t\t\t\t# Serbia\n"
                        "\t\t\t\tSER = {\n"
                        "\t\t\t\t\tevery_core_state = {\n"
                        "\t\t\t\t\t\tlimit = {\n"
                        "\t\t\t\t\t\t\tis_owned_by = YUG\n"
                        "\t\t\t\t\t\t}\n"
                        "\t\t\t\t\t\ttransfer_state_to = SER\n"
                        "\t\t\t\t\t}\n"
                        "\t\t\t\t}\n"
                        "\t\t\t\tset_autonomy = {\n"
                        "\t\t\t\t\ttarget = SER\n"
                        "\t\t\t\t\tautonomy_state = AUTONOMY_Militarverwaltung\n"
                        "\t\t\t\t}",
                    ),
                )
                for old_s, new_s in yug_swaps:
                    if old_s in new_eblk:
                        new_eblk = new_eblk.replace(old_s, new_s)
                if new_eblk != eblk:
                    new_text = text[: m_yug.start()] + new_eblk + text[e_close + 1 :]
                    _write_text_meta(fp_yug, new_text, force_bom=False, nl=nl)
                    patched += 1

    # E4: common/decisions/ITA_decisions.txt (ITA_Invite_Spain_to_the_Latin_Axis — guard dynamic tag_alias SPN)
    fp_ita = out_mod / "common/decisions/ITA_decisions.txt"
    if fp_ita.is_file():
        text, _, nl = _read_text_meta(fp_ita)
        m_ita = re.search(r"(?m)^[ \t]*ITA_Invite_Spain_to_the_Latin_Axis\s*=\s*\{", text)
        if m_ita:
            d_open = text.index("{", m_ita.start())
            d_close = _find_matching_brace(text, d_open)
            if d_close > 0:
                dblk = text[m_ita.start() : d_close + 1]
                old_spn = (
                    "\t\tavailable = {\n"
                    "\t\t\tis_faction_leader = yes\n"
                    "\t\t\tNOT = {\n"
                    "\t\t\t\tSPN = {\n"
                    "\t\t\t\t\tis_in_faction = yes\n"
                    "\t\t\t\t}\n"
                    "\t\t\t}\n"
                    "\t\t\tSPN = {\n"
                    "\t\t\t\tis_subject = no\n"
                    "\t\t\t}\n"
                    "\t\t}\n"
                    "\t\tcost = 30\n"
                    "\t\tdays_remove = 10\n"
                    "\t\tremove_effect = {\n"
                    "\t\t\tSPN = {\n"
                    "\t\t\t\tcountry_event = {\n"
                    "\t\t\t\t\tid = ITA_Political_Tree.10\n"
                    "\t\t\t\t}\n"
                    "\t\t\t}\n"
                    "\t\t}"
                )
                new_spn = (
                    "\t\tavailable = {\n"
                    "\t\t\tis_faction_leader = yes\n"
                    "\t\t\t# [Shattered Dawn v2.1.0] Guard dynamic tag_alias SPN before scoping (fixes 200x Act-II Invalid Scope)\n"
                    "\t\t\tcountry_exists = SPN\n"
                    "\t\t\tNOT = {\n"
                    "\t\t\t\tSPN = {\n"
                    "\t\t\t\t\tis_in_faction = yes\n"
                    "\t\t\t\t}\n"
                    "\t\t\t}\n"
                    "\t\t\tSPN = {\n"
                    "\t\t\t\tis_subject = no\n"
                    "\t\t\t}\n"
                    "\t\t}\n"
                    "\t\tcost = 30\n"
                    "\t\tdays_remove = 10\n"
                    "\t\tremove_effect = {\n"
                    "\t\t\tif = {\n"
                    "\t\t\t\tlimit = { country_exists = SPN }\n"
                    "\t\t\t\tSPN = {\n"
                    "\t\t\t\t\tcountry_event = {\n"
                    "\t\t\t\t\t\tid = ITA_Political_Tree.10\n"
                    "\t\t\t\t\t}\n"
                    "\t\t\t\t}\n"
                    "\t\t\t}\n"
                    "\t\t}"
                )
                if old_spn in dblk:
                    new_text = text[: m_ita.start()] + dblk.replace(old_spn, new_spn, 1) + text[d_close + 1 :]
                    _write_text_meta(fp_ita, new_text, force_bom=False, nl=nl)
                    patched += 1

    # E5: events/USA_events.txt (USA_Operation_Husky.0 — hoist Operation_Torch_Successful + country_exists = FFL)
    fp_usa = out_mod / "events/USA_events.txt"
    if fp_usa.is_file():
        text, _, nl = _read_text_meta(fp_usa)
        m_usa = re.search(r"(?m)^country_event\s*=\s*\{\s*\n\s*id\s*=\s*USA_Operation_Husky\.0\b", text)
        if m_usa:
            e_open = text.index("{", m_usa.start())
            e_close = _find_matching_brace(text, e_open)
            if e_close > 0:
                eblk = text[m_usa.start() : e_close + 1]
                old_trig = (
                    "\ttrigger = {\n"
                    "\t\tOR = {\n"
                    "\t\t\ttag = USA\n"
                    "\t\t\ttag = ENG\n"
                    "\t\t\ttag = FFL\n"
                    "\t\t}\n"
                    "\t\tUSA = {\n"
                    "\t\t\tis_in_faction_with = ENG\n"
                    "\t\t}\n"
                    "\t\tFFL = {\n"
                    "\t\t\tis_in_faction_with = ENG\n"
                    "\t\t}\n"
                    "\t\tis_faction_leader = yes\n"
                    "\t\thas_war_with = GER\n"
                    "\t\thas_war_with = ITA\n"
                    "\t\thas_global_flag = Operation_Torch_Successful\n"
                    "\t}"
                )
                new_trig = (
                    "\ttrigger = {\n"
                    "\t\t# [Shattered Dawn v2.1.0] Short-circuit on Operation_Torch_Successful & guard tag_alias FFL (fixes 46x Act-II Invalid Scope)\n"
                    "\t\thas_global_flag = Operation_Torch_Successful\n"
                    "\t\tis_faction_leader = yes\n"
                    "\t\thas_war_with = GER\n"
                    "\t\thas_war_with = ITA\n"
                    "\t\tcountry_exists = FFL\n"
                    "\t\tOR = {\n"
                    "\t\t\ttag = USA\n"
                    "\t\t\ttag = ENG\n"
                    "\t\t\ttag = FFL\n"
                    "\t\t}\n"
                    "\t\tUSA = {\n"
                    "\t\t\tis_in_faction_with = ENG\n"
                    "\t\t}\n"
                    "\t\tFFL = {\n"
                    "\t\t\tis_in_faction_with = ENG\n"
                    "\t\t}\n"
                    "\t}"
                )
                if old_trig in eblk:
                    new_text = text[: m_usa.start()] + eblk.replace(old_trig, new_trig, 1) + text[e_close + 1 :]
                    _write_text_meta(fp_usa, new_text, force_bom=False, nl=nl)
                    patched += 1

    return patched


def _verify_v210_europe_and_act2_fixes(out_mod: Path) -> list[str]:
    errs: list[str] = []

    # E1: GER_Anschluss.6
    fp_ger = out_mod / "events/GER_events.txt"
    if fp_ger.is_file():
        text, has_bom, _ = _read_text_meta(fp_ger)
        if has_bom:
            errs.append("events/GER_events.txt must not have UTF-8 BOM")
        nc = _strip_comments(text)
        m_ans = re.search(r"(?m)^news_event\s*=\s*\{\s*\n\s*id\s*=\s*GER_Anschluss\.6\b", nc)
        if m_ans:
            e_close = _find_matching_brace(nc, nc.index("{", m_ans.start()))
            if e_close > 0:
                eblk = nc[m_ans.start() : e_close + 1]
                ann_idx = eblk.find("annex_country")
                core_idx = eblk.find("add_core_of = GER")
                if ann_idx < 0 or core_idx < 0 or core_idx > ann_idx:
                    errs.append("Unpatched events/GER_events.txt: GER_Anschluss.6 missing add_core_of = GER before annex_country")
                else:
                    pre_ann = eblk[:ann_idx]
                    missing_st = [str(sid) for sid in _AUS_CORE_STATES_1933 if not re.search(rf"\bstate\s*=\s*{sid}\b", pre_ann)]
                    if missing_st:
                        errs.append(f"Unpatched events/GER_events.txt: GER_Anschluss.6 missing Austrian core states: {', '.join(missing_st)}")

    # E2: _War_Room_Operations_decisions.txt
    fp_wr = out_mod / "common/decisions/_War_Room_Operations_decisions.txt"
    if fp_wr.is_file():
        text, has_bom, _ = _read_text_meta(fp_wr)
        if has_bom:
            errs.append("common/decisions/_War_Room_Operations_decisions.txt must not have UTF-8 BOM")
        nc = _strip_comments(text)
        m_bar = re.search(r"(?m)^[ \t]*operation_barbarossa_decision_launch_operation\s*=\s*\{", nc)
        if m_bar:
            b_close = _find_matching_brace(nc, nc.index("{", m_bar.start()))
            if b_close > 0:
                blk = nc[m_bar.start() : b_close + 1]
                if "date > 1941.8.1" in blk or "date > 1941.6.15" not in blk or "add = 2500" not in blk:
                    errs.append(
                        "Unpatched _War_Room_Operations_decisions.txt: operation_barbarossa_decision_launch_operation missing June 1941 / add = 2500"
                    )

    # E3: events/YUG_events.txt
    fp_yug = out_mod / "events/YUG_events.txt"
    if fp_yug.is_file():
        text, has_bom, _ = _read_text_meta(fp_yug)
        if has_bom:
            errs.append("events/YUG_events.txt must not have UTF-8 BOM")
        nc = _strip_comments(text)
        m_yug = re.search(r"(?m)^country_event\s*=\s*\{\s*\n\s*id\s*=\s*YUG_Capitulation\.1\b", nc)
        if m_yug:
            e_close = _find_matching_brace(nc, nc.index("{", m_yug.start()))
            if e_close > 0:
                eblk = nc[m_yug.start() : e_close + 1]
                if re.search(r"set_autonomy\s*=\s*\{\s*target\s*=\s*CRO\b[^{}]*\}\s*every_state\s*=\s*\{", eblk, re.S):
                    errs.append("Unpatched events/YUG_events.txt: YUG_Capitulation.1 still calls set_autonomy(CRO) before state transfer")
                if re.search(r"set_autonomy\s*=\s*\{\s*target\s*=\s*SER\b[^{}]*\}\s*SER\s*=\s*\{", eblk, re.S):
                    errs.append("Unpatched events/YUG_events.txt: YUG_Capitulation.1 still calls set_autonomy(SER) before state transfer")
                if re.search(r"set_autonomy\s*=\s*\{\s*target\s*=\s*MNT\b[^{}]*\}\s*MNT\s*=\s*\{", eblk, re.S):
                    errs.append("Unpatched events/YUG_events.txt: YUG_Capitulation.1 still calls set_autonomy(MNT) before state transfer")
                if re.search(r"set_autonomy\s*=\s*\{\s*target\s*=\s*MAC\b[^{}]*\}\s*MAC\s*=\s*\{", eblk, re.S):
                    errs.append("Unpatched events/YUG_events.txt: YUG_Capitulation.1 still calls set_autonomy(MAC) before state transfer")

    # E4: common/decisions/ITA_decisions.txt
    fp_ita = out_mod / "common/decisions/ITA_decisions.txt"
    if fp_ita.is_file():
        text, has_bom, _ = _read_text_meta(fp_ita)
        if has_bom:
            errs.append("common/decisions/ITA_decisions.txt must not have UTF-8 BOM")
        nc = _strip_comments(text)
        m_ita = re.search(r"(?m)^[ \t]*ITA_Invite_Spain_to_the_Latin_Axis\s*=\s*\{", nc)
        if m_ita:
            d_close = _find_matching_brace(nc, nc.index("{", m_ita.start()))
            if d_close > 0:
                dblk = nc[m_ita.start() : d_close + 1]
                m_av = re.search(r"\bavailable\s*=\s*\{", dblk)
                if m_av:
                    av_close = _find_matching_brace(dblk, dblk.index("{", m_av.start()))
                    if av_close > 0:
                        av_blk = dblk[m_av.start() : av_close + 1]
                        guard_i = av_blk.find("country_exists = SPN")
                        spn_i = av_blk.find("SPN = {")
                        if guard_i < 0 or (spn_i >= 0 and guard_i > spn_i):
                            errs.append(
                                "Unpatched common/decisions/ITA_decisions.txt: ITA_Invite_Spain_to_the_Latin_Axis missing country_exists = SPN before SPN = {"
                            )

    # E5: events/USA_events.txt
    fp_usa = out_mod / "events/USA_events.txt"
    if fp_usa.is_file():
        text, has_bom, _ = _read_text_meta(fp_usa)
        if has_bom:
            errs.append("events/USA_events.txt must not have UTF-8 BOM")
        nc = _strip_comments(text)
        m_usa = re.search(r"(?m)^country_event\s*=\s*\{\s*\n\s*id\s*=\s*USA_Operation_Husky\.0\b", nc)
        if m_usa:
            e_close = _find_matching_brace(nc, nc.index("{", m_usa.start()))
            if e_close > 0:
                eblk = nc[m_usa.start() : e_close + 1]
                m_tr = re.search(r"\btrigger\s*=\s*\{", eblk)
                if m_tr:
                    tr_close = _find_matching_brace(eblk, eblk.index("{", m_tr.start()))
                    if tr_close > 0:
                        tr_blk = eblk[m_tr.start() : tr_close + 1]
                        torch_i = tr_blk.find("has_global_flag = Operation_Torch_Successful")
                        ffl_guard_i = tr_blk.find("country_exists = FFL")
                        ffl_scope_i = tr_blk.find("FFL = {")
                        if (
                            torch_i < 0
                            or ffl_guard_i < 0
                            or (ffl_scope_i >= 0 and (torch_i > ffl_scope_i or ffl_guard_i > ffl_scope_i))
                        ):
                            errs.append(
                                "Unpatched events/USA_events.txt: USA_Operation_Husky.0 missing hoisted Operation_Torch_Successful / country_exists = FFL before FFL = {"
                            )

    return errs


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

    # --- 18b (E-2): common/scripted_effects/_War_Room_Operations_scripted_effects.txt ---
    fp_eff = out_mod / "common/scripted_effects/_War_Room_Operations_scripted_effects.txt"
    if fp_eff.is_file():
        text, _, nl = _read_text_meta(fp_eff)
        sym = "war_room_operation_decision_complete_effect_operation_barbarossa_decision_launch_operation"
        span = _locate_named_block(text, sym, indent_pattern="")
        if span is not None:
            s, e = span
            blk = text[s : e + 1]
            if "DHGE_WAR_ROOM_BARBAROSSA_LAUNCH" not in _strip_comments(blk):
                old_hdr = (
                    f"{sym} = {{\n"
                    "\tshow_complete_effect_war_room_operation_decision_general_tooltip = yes\n"
                    "\tlaunch_war_room_operation = yes\n"
                    "\tset_global_flag = Barbarossa_Initiated"
                )
                new_hdr = (
                    f"{sym} = {{\n"
                    "\tshow_complete_effect_war_room_operation_decision_general_tooltip = yes\n"
                    "\tlaunch_war_room_operation = yes\n"
                    "\tset_global_flag = Barbarossa_Initiated\n"
                    '\tlog = "DHGE_WAR_ROOM_BARBAROSSA_LAUNCH date=[GetDateText]"'
                )
                if old_hdr in blk:
                    new_text = text[:s] + blk.replace(old_hdr, new_hdr, 1) + text[e + 1 :]
                    _write_text_meta(fp_eff, new_text, force_bom=False, nl=nl)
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

    # 18b. _War_Room_Operations_scripted_effects.txt
    fp_eff = out_mod / "common/scripted_effects/_War_Room_Operations_scripted_effects.txt"
    if fp_eff.is_file():
        text, has_bom, _ = _read_text_meta(fp_eff)
        if has_bom:
            errs.append("common/scripted_effects/_War_Room_Operations_scripted_effects.txt must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append("common/scripted_effects/_War_Room_Operations_scripted_effects.txt has unbalanced braces")
        nc = _strip_comments(text)
        sym = "war_room_operation_decision_complete_effect_operation_barbarossa_decision_launch_operation"
        span = _locate_named_block(nc, sym, indent_pattern="")
        if span is not None and "DHGE_WAR_ROOM_BARBAROSSA_LAUNCH" not in nc[span[0] : span[1] + 1]:
            errs.append(
                "Unpatched _War_Room_Operations_scripted_effects.txt: missing DHGE_WAR_ROOM_BARBAROSSA_LAUNCH telemetry log"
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
# Patch 41 (v3.0.1): events/BUL_events.txt — BUL_September_Coup.1 Guard
# Prevents premature 1942-11 Bulgaria defection unless non-historical,
# date > 1944.1.1, or Sofia (state 48) is controlled by SOV / Comintern.
# ---------------------------------------------------------------------------
V301_BUL_COUP_MARKER = "# [Shattered Dawn v3.0.1 Patch 41] BUL Coup Guard"


def _patch_v301_bul_coup_guard(out_mod: Path) -> int:
    fp = out_mod / "events/BUL_events.txt"
    if not fp.is_file():
        return 0
    text, has_bom, nl = _read_text_meta(fp)
    if V301_BUL_COUP_MARKER in text:
        if has_bom:
            _write_text_meta(fp, text, force_bom=False, nl=nl)
            return 1
        return 0
    old = (
        "\t\tSOV = {\n"
        "\t\t\thas_war_with = BUL\n"
        "\t\t\thas_war_with = GER\n"
        "\t\t}"
    )
    new = (
        f"\t\tSOV = {{ {V301_BUL_COUP_MARKER}\n"
        "\t\t\thas_war_with = BUL\n"
        "\t\t\thas_war_with = GER\n"
        "\t\t}\n"
        "\t\tOR = {\n"
        "\t\t\tis_historical_focus_on = no\n"
        "\t\t\tdate > 1944.1.1\n"
        "\t\t\t48 = { controller = { OR = { tag = SOV is_in_faction_with = SOV } } }\n"
        "\t\t}"
    )
    if old not in text:
        return 0
    new_text = text.replace(old, new, 1)
    assert _check_braces_balanced(new_text), "[Patch 41] events/BUL_events.txt brace balance failed"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v301_bul_coup_guard(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "events/BUL_events.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if has_bom:
        errs.append("[Patch 41] events/BUL_events.txt must not have UTF-8 BOM")
    if not _check_braces_balanced(text):
        errs.append("[Patch 41] events/BUL_events.txt has unbalanced braces")
        return errs
    nc = _strip_comments(text)
    m = re.search(r"(?m)^country_event\s*=\s*\{\s*\n\s*id\s*=\s*BUL_September_Coup\.1\b", nc)
    if m:
        c_end = _find_matching_brace(nc, nc.index("{", m.start()))
        blk = nc[m.start() : c_end + 1] if c_end > 0 else ""
        if "date > 1944.1.1" not in blk:
            errs.append("[Patch 41] BUL_September_Coup.1 missing date > 1944.1.1 historical guard")
        if "48 = {" not in blk:
            errs.append("[Patch 41] BUL_September_Coup.1 missing Sofia (48) fallback check")
    return errs


# ---------------------------------------------------------------------------
# Patch 48 (v3.0.2): events/GER_events.txt (merged single-pass)
#   (a) GER_Reichskanzler_Hitler.5/.6: guard GER_Kurt_von_Schleicher_Deputy with is_character_slot
#   (b) GER_Fall_Weserubung.2/.3: DEN independent non-belligerent protectorate (Spec C)
#   (c) GER_Danube.1/.3: HUN & BUL non-belligerent Tripartite Pact (Spec G1)
# ---------------------------------------------------------------------------
def _patch_v302_ger_events_schleicher_weserubung_danube(out_mod: Path) -> int:
    fp = out_mod / "events/GER_events.txt"
    if not fp.is_file():
        return 0
    text, has_bom, nl = _read_text_meta(fp)
    new_text = text

    # (a) Schleicher Deputy advisor guards
    sch_guard = (
        "if = { limit = { has_character = GER_Kurt_von_Schleicher "
        "GER_Kurt_von_Schleicher = { is_character_slot = Deputy_Leader is_hired_as_advisor = yes } } "
        "deactivate_advisor = GER_Kurt_von_Schleicher_Deputy }"
    )
    new_text = _patch_named_block(
        new_text,
        r"^country_event\s*=\s*\{\s*\n\s*id\s*=\s*GER_Reichskanzler_Hitler\.5\b",
        lambda blk: blk if "is_character_slot = Deputy_Leader" in blk else blk.replace(
            "\t\tdeactivate_advisor = GER_Kurt_von_Schleicher_Deputy",
            f"\t\t{sch_guard}",
            1,
        ),
    )
    sch6_old = (
        "\t\t\tremove_ideas = {\n"
        "\t\t\t\tGER_Kurt_von_Schleicher_Deputy\n"
        "\t\t\t\tGER_Franz_Bracht_MoS\n"
        "\t\t\t\tGER_Hermann_Warmbold_AM\n"
        "\t\t\t}"
    )
    sch6_new = (
        f"\t\t\t{sch_guard}\n"
        "\t\t\tremove_ideas = {\n"
        "\t\t\t\tGER_Franz_Bracht_MoS\n"
        "\t\t\t\tGER_Hermann_Warmbold_AM\n"
        "\t\t\t}"
    )
    new_text = _patch_named_block(
        new_text,
        r"^country_event\s*=\s*\{\s*\n\s*id\s*=\s*GER_Reichskanzler_Hitler\.6\b",
        lambda blk: blk if "is_character_slot = Deputy_Leader" in blk else blk.replace(sch6_old, sch6_new, 1),
    )

    # (b) Spec C (v4.0.3 user ruling): GER_Fall_Weserubung.2 & .3 — Denmark becomes a REAL German subject in ALL modes!
    wes2_old = (
        "\toption = {\n"
        "\t\tname = GER_Fall_Weserubung.2.A\n"
        "\t\tset_autonomy = {\n"
        "\t\t\ttarget = DEN\n"
        "\t\t\tautonomy_state = AUTONOMY_Mitstreiter\n"
        "\t\t\tend_wars = yes\n"
        "\t\t}"
    )
    wes2_legacy_v302 = (
        "\toption = {\n"
        "\t\tname = GER_Fall_Weserubung.2.A\n"
        "\t\tif = {\n"
        "\t\t\tlimit = { is_historical_focus_on = yes }\n"
        "\t\t\tDEN = {\n"
        "\t\t\t\tif = {\n"
        "\t\t\t\t\tlimit = { is_in_faction = yes }\n"
        "\t\t\t\t\tleave_faction = yes\n"
        "\t\t\t\t}\n"
        "\t\t\t\tevery_enemy_country = {\n"
        "\t\t\t\t\twhite_peace = DEN\n"
        "\t\t\t\t}\n"
        "\t\t\t\tset_country_flag = DHGE_den_protectorate\n"
        "\t\t\t\tgive_military_access = GER\n"
        "\t\t\t\tdiplomatic_relation = {\n"
        "\t\t\t\t\tcountry = GER\n"
        "\t\t\t\t\trelation = non_aggression_pact\n"
        "\t\t\t\t\tactive = yes\n"
        "\t\t\t\t}\n"
        "\t\t\t\tif = {\n"
        "\t\t\t\t\tlimit = { owns_state = 99 }\n"
        "\t\t\t\t\tgive_resource_rights = { receiver = GER state = 99 }\n"
        "\t\t\t\t}\n"
        "\t\t\t\tset_rule = {\n"
        "\t\t\t\t\tcan_join_factions = no\n"
        "\t\t\t\t\tcan_create_factions = no\n"
        "\t\t\t\t\tcan_not_declare_war = yes\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t\tGER = {\n"
        "\t\t\t\tgive_military_access = DEN\n"
        "\t\t\t}\n"
        "\t\t}\n"
        "\t\telse = {\n"
        "\t\t\tset_autonomy = {\n"
        "\t\t\t\ttarget = DEN\n"
        "\t\t\t\tautonomy_state = AUTONOMY_Mitstreiter\n"
        "\t\t\t\tend_wars = yes\n"
        "\t\t\t}\n"
        "\t\t}"
    )
    wes2_new = (
        "\toption = {\n"
        "\t\tname = GER_Fall_Weserubung.2.A\n"
        "\t\t# [v4.0.3] DEN becomes a true German subject (Model Protectorate) in both historical & alt modes\n"
        "\t\tDEN = {\n"
        "\t\t\tif = {\n"
        "\t\t\t\tlimit = { is_in_faction = yes }\n"
        "\t\t\t\tleave_faction = yes\n"
        "\t\t\t}\n"
        "\t\t}\n"
        "\t\tset_autonomy = {\n"
        "\t\t\ttarget = DEN\n"
        "\t\t\tautonomy_state = AUTONOMY_Mitstreiter\n"
        "\t\t\tend_wars = yes\n"
        "\t\t}\n"
        "\t\tDEN = {\n"
        "\t\t\tset_country_flag = DHGE_den_protectorate\n"
        "\t\t\tset_country_flag = DHGE_v401_axis_puppet\n"
        "\t\t\tset_cosmetic_tag = DHGE_GER_DEN_PROT\n"
        "\t\t\tgive_military_access = GER\n"
        "\t\t\tif = {\n"
        "\t\t\t\tlimit = { owns_state = 99 }\n"
        "\t\t\t\tgive_resource_rights = { receiver = GER state = 99 }\n"
        "\t\t\t}\n"
        "\t\t}\n"
        "\t\tGER = {\n"
        "\t\t\tgive_military_access = DEN\n"
        "\t\t}\n"
        "\t\tlog = \"DHGE_DEN_VASSALIZED overlord=GER tag=DEN autonomy=AUTONOMY_Mitstreiter date=[GetDateText]\""
    )

    def _fix_wes2(blk: str) -> str:
        if "DHGE_DEN_VASSALIZED" in blk:
            return blk
        if wes2_legacy_v302 in blk:
            return blk.replace(wes2_legacy_v302, wes2_new, 1)
        if wes2_old in blk:
            return blk.replace(wes2_old, wes2_new, 1)
        return blk

    new_text = _patch_named_block(
        new_text,
        r"^country_event\s*=\s*\{\s*\n\s*id\s*=\s*GER_Fall_Weserubung\.2\b",
        _fix_wes2,
    )

    wes3_trig_old = (
        "\t\tDEN = {\n"
        "\t\t\tis_subject_of = GER\n"
        "\t\t\thas_idea = DEN_Samarbejdspolitikken\n"
        "\t\t}"
    )
    wes3_trig_new = (
        "\t\tDEN = {\n"
        "\t\t\tOR = {\n"
        "\t\t\t\tis_subject_of = GER\n"
        "\t\t\t\thas_country_flag = DHGE_den_protectorate\n"
        "\t\t\t}\n"
        "\t\t\thas_idea = DEN_Samarbejdspolitikken\n"
        "\t\t}"
    )
    wes3_eff_old = (
        "\t\tend_puppet = DEN\n"
        "\t\tDEN = {\n"
        "\t\t\tleave_faction = yes\n"
        "\t\t\tdelete_unit = {\n"
        "\t\t\t\tdisband = yes\n"
        "\t\t\t}"
    )
    wes3_eff_new = (
        "\t\tset_global_flag = DHGE_operation_safari_triggered\n"
        "\t\tif = {\n"
        "\t\t\tlimit = { DEN = { is_subject_of = GER } }\n"
        "\t\t\tend_puppet = DEN\n"
        "\t\t}\n"
        "\t\tDEN = {\n"
        "\t\t\tclr_country_flag = DHGE_den_protectorate\n"
        "\t\t\tset_rule = {\n"
        "\t\t\t\tcan_join_factions = yes\n"
        "\t\t\t\tcan_create_factions = yes\n"
        "\t\t\t\tcan_not_declare_war = no\n"
        "\t\t\t}\n"
        "\t\t\tif = {\n"
        "\t\t\t\tlimit = { has_non_aggression_pact_with = GER }\n"
        "\t\t\t\tdiplomatic_relation = { country = GER relation = non_aggression_pact active = no }\n"
        "\t\t\t}\n"
        "\t\t\tif = {\n"
        "\t\t\t\tlimit = { GER = { has_military_access_to = DEN } }\n"
        "\t\t\t\tdiplomatic_relation = { country = GER relation = military_access active = no }\n"
        "\t\t\t}\n"
        "\t\t\tif = {\n"
        "\t\t\t\tlimit = { is_in_faction = yes }\n"
        "\t\t\t\tleave_faction = yes\n"
        "\t\t\t}\n"
        "\t\t\tdelete_unit = {\n"
        "\t\t\t\tdisband = yes\n"
        "\t\t\t}"
    )

    def _fix_wes3(blk: str) -> str:
        if "has_country_flag = DHGE_den_protectorate" not in blk and wes3_trig_old in blk:
            blk = blk.replace(wes3_trig_old, wes3_trig_new, 1)
        if "DHGE_operation_safari_triggered" not in blk and wes3_eff_old in blk:
            blk = blk.replace(wes3_eff_old, wes3_eff_new, 1)
        return blk

    new_text = _patch_named_block(
        new_text,
        r"^country_event\s*=\s*\{\s*\n\s*id\s*=\s*GER_Fall_Weserubung\.3\b",
        _fix_wes3,
    )

    # (c) Spec G1: GER_Danube.1 (HUN) & GER_Danube.3 (BUL) Tripartite Pact
    dan1_old = "\t\tGER = {\n\t\t\tadd_to_faction = HUN\n\t\t}"
    dan1_new = (
        "\t\tif = {\n"
        "\t\t\tlimit = {\n"
        "\t\t\t\tis_historical_focus_on = yes\n"
        "\t\t\t\tdate < 1941.12.1\n"
        "\t\t\t}\n"
        "\t\t\tHUN = {\n"
        "\t\t\t\tset_country_flag = DHGE_tripartite_pact_member\n"
        "\t\t\t\tset_rule = { can_join_factions = no }\n"
        "\t\t\t\tgive_military_access = GER\n"
        "\t\t\t\tif = {\n"
        "\t\t\t\t\tlimit = { NOT = { has_non_aggression_pact_with = GER } }\n"
        "\t\t\t\t\tdiplomatic_relation = { country = GER relation = non_aggression_pact active = yes }\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t\tGER = { give_military_access = HUN }\n"
        "\t\t}\n"
        "\t\telse = {\n"
        "\t\t\tGER = {\n"
        "\t\t\t\tadd_to_faction = HUN\n"
        "\t\t\t}\n"
        "\t\t}"
    )
    new_text = _patch_named_block(
        new_text,
        r"^country_event\s*=\s*\{\s*\n\s*id\s*=\s*GER_Danube\.1\b",
        lambda blk: blk if "DHGE_tripartite_pact_member" in blk else blk.replace(dan1_old, dan1_new, 1),
    )

    dan3_old = "\t\tGER = {\n\t\t\tadd_to_faction = BUL\n\t\t}"
    dan3_new = (
        "\t\tif = {\n"
        "\t\t\tlimit = {\n"
        "\t\t\t\tis_historical_focus_on = yes\n"
        "\t\t\t\tdate < 1944.9.1\n"
        "\t\t\t}\n"
        "\t\t\tBUL = {\n"
        "\t\t\t\tset_country_flag = DHGE_tripartite_pact_member\n"
        "\t\t\t\tset_rule = { can_join_factions = no }\n"
        "\t\t\t\tgive_military_access = GER\n"
        "\t\t\t\tif = {\n"
        "\t\t\t\t\tlimit = { NOT = { has_non_aggression_pact_with = GER } }\n"
        "\t\t\t\t\tdiplomatic_relation = { country = GER relation = non_aggression_pact active = yes }\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t\tGER = { give_military_access = BUL }\n"
        "\t\t}\n"
        "\t\telse = {\n"
        "\t\t\tGER = {\n"
        "\t\t\t\tadd_to_faction = BUL\n"
        "\t\t\t}\n"
        "\t\t}"
    )
    new_text = _patch_named_block(
        new_text,
        r"^country_event\s*=\s*\{\s*\n\s*id\s*=\s*GER_Danube\.3\b",
        lambda blk: blk if "DHGE_tripartite_pact_member" in blk else blk.replace(dan3_old, dan3_new, 1),
    )

    if new_text == text and not has_bom:
        return 0
    assert _check_braces_balanced(new_text), "[Patch 48] events/GER_events.txt brace balance failed"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v302_ger_events_schleicher_weserubung_danube(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "events/GER_events.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if has_bom:
        errs.append("[Patch 48] events/GER_events.txt must not have UTF-8 BOM")
    if not _check_braces_balanced(text):
        errs.append("[Patch 48] events/GER_events.txt has unbalanced braces")
        return errs
    nc = _strip_comments(text)
    checks = (
        ("GER_Reichskanzler_Hitler.5", "GER_Kurt_von_Schleicher_Deputy", "is_character_slot = Deputy_Leader"),
        ("GER_Reichskanzler_Hitler.6", "GER_Kurt_von_Schleicher_Deputy", "is_character_slot = Deputy_Leader"),
        ("GER_Fall_Weserubung.2", "AUTONOMY_Mitstreiter", "DHGE_DEN_VASSALIZED"),
        ("GER_Fall_Weserubung.3", "DEN_Samarbejdspolitikken", "DHGE_operation_safari_triggered"),
        ("GER_Danube.1", "add_to_faction = HUN", "DHGE_tripartite_pact_member"),
        ("GER_Danube.3", "add_to_faction = BUL", "DHGE_tripartite_pact_member"),
    )
    for ev_id, sentinel, req in checks:
        m = re.search(rf"(?m)^country_event\s*=\s*\{{\s*\n\s*id\s*=\s*{re.escape(ev_id)}\b", nc)
        if not m:
            continue
        end = _find_matching_brace(nc, nc.index("{", m.start()))
        blk = nc[m.start() : end + 1] if end > 0 else ""
        if sentinel in blk and req not in blk:
            errs.append(f"[Patch 48] {ev_id} missing '{req}'")
    return errs


# ---------------------------------------------------------------------------
# Patch 50 (v3.0.2): Pre-1946 War Room WW3 gates (Spec B) & Barbarossa/Groza loops (Spec E)
# ---------------------------------------------------------------------------
def _patch_v302_war_room_pre1946_and_barbarossa_loops(out_mod: Path) -> int:
    changed = 0

    # Spec B: _War_Room_Operations_scripted_triggers.txt
    trig_fp = out_mod / "common/scripted_triggers/_War_Room_Operations_scripted_triggers.txt"
    if trig_fp.is_file():
        text, has_bom, nl = _read_text_meta(trig_fp)
        new_text = text
        gate = (
            "\tOR = {\n"
            "\t\tis_ai = no\n"
            "\t\tis_historical_focus_on = no\n"
            "\t\thas_global_flag = DHGE_act2_sandbox_war_unlocked\n"
            "\t\tdate > 1946.1.1\n"
            "\t}\n"
            "}"
        )
        rd_old = (
            "war_room_operation_decision_available_trigger_operation_red_dawn_decision_launch_operation = {\n"
            "\thas_not_launched_war_room_operation = yes\n"
            "\tis_not_any_war_room_operation_decision_in_progress = yes\n"
            "\thas_not_pending_war_room_events = yes\n"
            "\tis_war_room_operation_progress_phase_1_active = yes\n"
            "\thas_war = no\n"
            "}"
        )
        if rd_old in new_text:
            new_text = new_text.replace(rd_old, rd_old[:-1] + gate, 1)
        un_old = (
            "war_room_operation_decision_available_trigger_operation_unthinkable_decision_launch_operation = {\n"
            "\thas_not_launched_war_room_operation = yes\n"
            "\tis_not_any_war_room_operation_decision_in_progress = yes\n"
            "\thas_not_pending_war_room_events = yes\n"
            "\tis_war_room_operation_progress_phase_1_active = yes\n"
            "\tcustom_trigger_tooltip = {\n"
            "\t\ttooltip = UN_ASC_PROMISE_MAKING_COMPLETE_TT\n"
            "\t\thas_global_flag = un_asc_promise_making_complete\n"
            "\t}\n"
            "\thas_war = no\n"
            "\tNOT = { has_global_flag = Red_Dawn_Initiated }\n"
            "}"
        )
        if un_old in new_text:
            new_text = new_text.replace(un_old, un_old[:-1] + gate, 1)
        if new_text != text or has_bom:
            assert _check_braces_balanced(new_text), "[Patch 50] _War_Room_Operations_scripted_triggers.txt brace balance failed"
            _write_text_meta(trig_fp, new_text, force_bom=False, nl=nl)
            changed += 1

    # Spec E1: common/on_actions/00_on_actions.txt
    oa_fp = out_mod / "common/on_actions/00_on_actions.txt"
    if oa_fp.is_file():
        text, has_bom, nl = _read_text_meta(oa_fp)
        oa_old = (
            "\t\t\t\t\tevery_country = {\n"
            "\t\t\t\t\t\tlimit = {\n"
            "\t\t\t\t\t\t\tis_in_faction_with = GER\n"
            "\t\t\t\t\t\t\tNOT = { tag = DEN }\n"
            "\t\t\t\t\t\t}\n"
            "\t\t\t\t\t\tadd_to_war = {\n"
            "\t\t\t\t\t\t\ttargeted_alliance = GER\n"
            "\t\t\t\t\t\t\tenemy = SOV\n"
            "\t\t\t\t\t\t}\n"
            "\t\t\t\t\t}"
        )
        oa_new = (
            "\t\t\t\t\tevery_country = {\n"
            "\t\t\t\t\t\tlimit = {\n"
            "\t\t\t\t\t\t\tis_in_faction_with = GER\n"
            "\t\t\t\t\t\t\tNOT = { tag = DEN }\n"
            "\t\t\t\t\t\t\tNOT = { tag = BUL }\n"
            "\t\t\t\t\t\t\tNOT = { tag = FIN }\n"
            "\t\t\t\t\t\t\tNOT = { has_cosmetic_tag = VIC }\n"
            "\t\t\t\t\t\t\tNOT = { tag = PBM }\n"
            "\t\t\t\t\t\t\tNOT = { tag = GGP }\n"
            "\t\t\t\t\t\t\tNOT = { tag = RNR }\n"
            "\t\t\t\t\t\t\tNOT = { tag = RND }\n"
            "\t\t\t\t\t\t\tNOT = { tag = RBF }\n"
            "\t\t\t\t\t\t\tNOT = { tag = ROS }\n"
            "\t\t\t\t\t\t\tNOT = { tag = RUK }\n"
            "\t\t\t\t\t\t\tNOT = { tag = RMO }\n"
            "\t\t\t\t\t\t\tNOT = { tag = RKA }\n"
            "\t\t\t\t\t\t}\n"
            "\t\t\t\t\t\tadd_to_war = {\n"
            "\t\t\t\t\t\t\ttargeted_alliance = GER\n"
            "\t\t\t\t\t\t\tenemy = SOV\n"
            "\t\t\t\t\t\t}\n"
            "\t\t\t\t\t}"
        )
        new_text = text.replace(oa_old, oa_new, 1) if oa_old in text else text
        if new_text != text or has_bom:
            assert _check_braces_balanced(new_text), "[Patch 50] 00_on_actions.txt brace balance failed"
            _write_text_meta(oa_fp, new_text, force_bom=False, nl=nl)
            changed += 1

    # Spec E2: common/scripted_effects/_War_Room_Operations_scripted_effects.txt
    eff_fp = out_mod / "common/scripted_effects/_War_Room_Operations_scripted_effects.txt"
    if eff_fp.is_file():
        text, has_bom, nl = _read_text_meta(eff_fp)
        new_text = text
        groza_old = (
            "\thidden_effect = {\n"
            "\t\tGER = {\n"
            "\t\t\tevery_subject_country = {\n"
            "\t\t\t\tadd_to_war = {\n"
            "\t\t\t\t\ttargeted_alliance = GER\n"
            "\t\t\t\t\tenemy = SOV\n"
            "\t\t\t\t}\n"
            "\t\t\t}\n"
            "\t\t}\n"
            "\t}"
        )
        groza_new = (
            "\thidden_effect = {\n"
            "\t\tGER = {\n"
            "\t\t\tevery_subject_country = {\n"
            "\t\t\t\tlimit = {\n"
            "\t\t\t\t\tNOT = { tag = DEN }\n"
            "\t\t\t\t\tNOT = { tag = BUL }\n"
            "\t\t\t\t\tNOT = { has_cosmetic_tag = VIC }\n"
            "\t\t\t\t\tNOT = { tag = PBM }\n"
            "\t\t\t\t\tNOT = { tag = GGP }\n"
            "\t\t\t\t\tNOT = { tag = RNR }\n"
            "\t\t\t\t\tNOT = { tag = RND }\n"
            "\t\t\t\t\tNOT = { tag = RBF }\n"
            "\t\t\t\t\tNOT = { tag = ROS }\n"
            "\t\t\t\t\tNOT = { tag = RUK }\n"
            "\t\t\t\t\tNOT = { tag = RMO }\n"
            "\t\t\t\t\tNOT = { tag = RKA }\n"
            "\t\t\t\t}\n"
            "\t\t\t\tadd_to_war = {\n"
            "\t\t\t\t\ttargeted_alliance = GER\n"
            "\t\t\t\t\tenemy = SOV\n"
            "\t\t\t\t}\n"
            "\t\t\t}\n"
            "\t\t}\n"
            "\t}"
        )
        if groza_old in new_text:
            new_text = new_text.replace(groza_old, groza_new, 1)

        barb_old = (
            "\t\tevery_country = {\n"
            "\t\t\tlimit = {\n"
            "\t\t\t\tis_ally_with = GER\n"
            "\t\t\t\tNOT = { tag = DEN }\n"
            "\t\t\t\tNOT = { tag = SOV }\n"
            "\t\t\t}\n"
            "\t\t\tadd_to_war = {\n"
            "\t\t\t\ttargeted_alliance = PREV\n"
            "\t\t\t\tenemy = SOV\n"
            "\t\t\t}\n"
            "\t\t}\n"
            "\t\tevery_state = {\n"
            "\t\t\tlimit = {\n"
            "\t\t\t\tis_owned_by = SOV\n"
            "\t\t\t\tis_on_continent = europe\n"
            "\t\t\t\tNOT = {\n"
            "\t\t\t\t\tis_core_of = FIN\n"
            "\t\t\t\t\tis_core_of = ROM\n"
            "\t\t\t\t\tregion = 227\n"
            "\t\t\t\t\tregion = 459\n"
            "\t\t\t\t\tregion = 263\n"
            "\t\t\t\t}\n"
            "\t\t\t}\n"
            "\t\t\tadd_claim_by = GER\n"
            "\t\t}\n"
            "\t\tif = {\n"
            "\t\t\tlimit = {\n"
            "\t\t\t\thas_military_access_to = FIN\n"
            "\t\t\t}\n"
            "\t\t\tadd_to_faction = FIN\n"
            "\t\t}\n"
            "\t\tremove_ideas = GER_SOV_Trade_Agreement_Idea"
        )
        barb_new = (
            "\t\tevery_country = {\n"
            "\t\t\tlimit = {\n"
            "\t\t\t\tis_ally_with = GER\n"
            "\t\t\t\tNOT = { tag = DEN }\n"
            "\t\t\t\tNOT = { tag = SOV }\n"
            "\t\t\t\tNOT = { tag = BUL }\n"
            "\t\t\t\tNOT = { tag = FIN }\n"
            "\t\t\t\tNOT = { has_cosmetic_tag = VIC }\n"
            "\t\t\t\tNOT = { tag = PBM }\n"
            "\t\t\t\tNOT = { tag = GGP }\n"
            "\t\t\t\tNOT = { tag = RNR }\n"
            "\t\t\t\tNOT = { tag = RND }\n"
            "\t\t\t\tNOT = { tag = RBF }\n"
            "\t\t\t\tNOT = { tag = ROS }\n"
            "\t\t\t\tNOT = { tag = RUK }\n"
            "\t\t\t\tNOT = { tag = RMO }\n"
            "\t\t\t\tNOT = { tag = RKA }\n"
            "\t\t\t}\n"
            "\t\t\tadd_to_war = {\n"
            "\t\t\t\ttargeted_alliance = PREV\n"
            "\t\t\t\tenemy = SOV\n"
            "\t\t\t}\n"
            "\t\t}\n"
            "\t\tevery_state = {\n"
            "\t\t\tlimit = {\n"
            "\t\t\t\tis_owned_by = SOV\n"
            "\t\t\t\tis_on_continent = europe\n"
            "\t\t\t\tNOT = {\n"
            "\t\t\t\t\tis_core_of = FIN\n"
            "\t\t\t\t\tis_core_of = ROM\n"
            "\t\t\t\t\tregion = 227\n"
            "\t\t\t\t\tregion = 459\n"
            "\t\t\t\t\tregion = 263\n"
            "\t\t\t\t}\n"
            "\t\t\t}\n"
            "\t\t\tadd_claim_by = GER\n"
            "\t\t}\n"
            "\t\tif = {\n"
            "\t\t\tlimit = {\n"
            "\t\t\t\thas_military_access_to = FIN\n"
            "\t\t\t}\n"
            "\t\t\tif = {\n"
            "\t\t\t\tlimit = { is_historical_focus_on = yes }\n"
            "\t\t\t\tFIN = {\n"
            "\t\t\t\t\tset_country_flag = DHGE_FIN_cobelligerent\n"
            "\t\t\t\t\tset_rule = { can_join_factions = no }\n"
            "\t\t\t\t\tif = {\n"
            "\t\t\t\t\t\tlimit = { NOT = { has_non_aggression_pact_with = GER } }\n"
            "\t\t\t\t\t\tdiplomatic_relation = { country = GER relation = non_aggression_pact active = yes }\n"
            "\t\t\t\t\t}\n"
            "\t\t\t\t}\n"
            "\t\t\t\tgive_military_access = FIN\n"
            "\t\t\t}\n"
            "\t\t\telse = {\n"
            "\t\t\t\tadd_to_faction = FIN\n"
            "\t\t\t}\n"
            "\t\t}\n"
            "\t\tremove_ideas = GER_SOV_Trade_Agreement_Idea"
        )
        if barb_old in new_text:
            new_text = new_text.replace(barb_old, barb_new, 1)

        if new_text != text or has_bom:
            assert _check_braces_balanced(new_text), "[Patch 50] _War_Room_Operations_scripted_effects.txt brace balance failed"
            _write_text_meta(eff_fp, new_text, force_bom=False, nl=nl)
            changed += 1

    return changed


def _verify_v302_war_room_pre1946_and_barbarossa_loops(out_mod: Path) -> list[str]:
    errs: list[str] = []
    trig_fp = out_mod / "common/scripted_triggers/_War_Room_Operations_scripted_triggers.txt"
    if trig_fp.is_file():
        text, has_bom, _ = _read_text_meta(trig_fp)
        if has_bom:
            errs.append("[Patch 50] _War_Room_Operations_scripted_triggers.txt must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append("[Patch 50] _War_Room_Operations_scripted_triggers.txt has unbalanced braces")
        else:
            nc = _strip_comments(text)
            for key in (
                "war_room_operation_decision_available_trigger_operation_red_dawn_decision_launch_operation",
                "war_room_operation_decision_available_trigger_operation_unthinkable_decision_launch_operation",
            ):
                m = re.search(rf"(?m)^{key}\s*=\s*\{{", nc)
                if m:
                    end = _find_matching_brace(nc, nc.index("{", m.start()))
                    blk = nc[m.start() : end + 1] if end > 0 else ""
                    if "date > 1946.1.1" not in blk:
                        errs.append(f"[Patch 50] {key} missing date > 1946.1.1 AI gate")

    oa_fp = out_mod / "common/on_actions/00_on_actions.txt"
    if oa_fp.is_file():
        text, has_bom, _ = _read_text_meta(oa_fp)
        if has_bom:
            errs.append("[Patch 50] common/on_actions/00_on_actions.txt must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append("[Patch 50] common/on_actions/00_on_actions.txt has unbalanced braces")
        else:
            nc = _strip_comments(text)
            if re.search(
                r"is_in_faction_with\s*=\s*GER\s+NOT\s*=\s*\{\s*tag\s*=\s*DEN\s*\}\s*\}\s*add_to_war\s*=\s*\{\s*targeted_alliance\s*=\s*GER\s+enemy\s*=\s*SOV",
                nc,
                re.S,
            ):
                errs.append("[Patch 50] 00_on_actions.txt Barbarossa loop still missing BUL/FIN/VIC/RK exclusions")

    eff_fp = out_mod / "common/scripted_effects/_War_Room_Operations_scripted_effects.txt"
    if eff_fp.is_file():
        text, has_bom, _ = _read_text_meta(eff_fp)
        if has_bom:
            errs.append("[Patch 50] _War_Room_Operations_scripted_effects.txt must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append("[Patch 50] _War_Room_Operations_scripted_effects.txt has unbalanced braces")
        else:
            nc = _strip_comments(text)
            if "GER_SOV_Trade_Agreement_Idea" in nc and "has_military_access_to = FIN" in nc:
                if "DHGE_FIN_cobelligerent" not in nc:
                    errs.append("[Patch 50] _War_Room_Operations_scripted_effects.txt missing DHGE_FIN_cobelligerent gate")
            if re.search(
                r"every_subject_country\s*=\s*\{\s*add_to_war\s*=\s*\{\s*targeted_alliance\s*=\s*GER\s+enemy\s*=\s*SOV",
                nc,
                re.S,
            ):
                errs.append("[Patch 50] _War_Room_Operations_scripted_effects.txt Groza subject loop missing limit exclusions")
    return errs


# ---------------------------------------------------------------------------
# Patch 52 (v3.0.2): FIN co-belligerent Continuation War (Spec F),
#                    BUL September Coup Tripartite support (Spec G2),
#                    01_GER_Marionettenstaat can_decline_call_to_war = yes (Spec I1)
# ---------------------------------------------------------------------------
def _patch_v302_fin_bul_cobelligerent_and_marionettenstaat(out_mod: Path) -> int:
    changed = 0

    fin_fp = out_mod / "events/FIN_events.txt"
    if fin_fp.is_file():
        text, has_bom, nl = _read_text_meta(fin_fp)
        new_text = text
        fin1_old = (
            "\ttrigger = {\n"
            "\t\ttag = FIN\n"
            "\t\thas_country_flag = FIN_Lost_Winter_War\n"
            "\t\tis_in_faction_with = GER\n"
            "\t\tGER = {\n"
            "\t\t\thas_war_with = SOV\n"
            "\t\t}\n"
            "\t}\n"
            "\n"
            "\toption = {\n"
            "\t\tname = FIN_Continuation_War.1.A\n"
            "\t\tadd_to_war = {\n"
            "\t\t\ttargeted_alliance = GER\n"
            "\t\t\tenemy = SOV\n"
            "\t\t}"
        )
        fin1_new = (
            "\ttrigger = {\n"
            "\t\ttag = FIN\n"
            "\t\thas_country_flag = FIN_Lost_Winter_War\n"
            "\t\tOR = {\n"
            "\t\t\tis_in_faction_with = GER\n"
            "\t\t\thas_country_flag = DHGE_FIN_cobelligerent\n"
            "\t\t}\n"
            "\t\tGER = {\n"
            "\t\t\thas_war_with = SOV\n"
            "\t\t}\n"
            "\t}\n"
            "\n"
            "\toption = {\n"
            "\t\tname = FIN_Continuation_War.1.A\n"
            "\t\tif = {\n"
            "\t\t\tlimit = {\n"
            "\t\t\t\thas_country_flag = DHGE_FIN_cobelligerent\n"
            "\t\t\t\tNOT = { is_in_faction_with = GER }\n"
            "\t\t\t}\n"
            "\t\t\tdeclare_war_on = {\n"
            "\t\t\t\ttarget = SOV\n"
            "\t\t\t\ttype = take_claimed_state\n"
            "\t\t\t}\n"
            "\t\t}\n"
            "\t\telse = {\n"
            "\t\t\tadd_to_war = {\n"
            "\t\t\t\ttargeted_alliance = GER\n"
            "\t\t\t\tenemy = SOV\n"
            "\t\t\t}\n"
            "\t\t}"
        )
        new_text = _patch_named_block(
            new_text,
            r"^country_event\s*=\s*\{\s*\n\s*id\s*=\s*FIN_Continuation_War\.1\b",
            lambda blk: blk if "DHGE_FIN_cobelligerent" in blk else blk.replace(fin1_old, fin1_new, 1),
        )

        arm1_new = (
            "\t\tOR = {\n"
            "\t\t\tis_in_faction_with = GER\n"
            "\t\t\thas_country_flag = DHGE_FIN_cobelligerent\n"
            "\t\t}"
        )
        new_text = _patch_named_block(
            new_text,
            r"^country_event\s*=\s*\{\s*\n\s*id\s*=\s*FIN_Moscow_Armistice\.1\b",
            lambda blk: blk if "DHGE_FIN_cobelligerent" in blk else re.sub(
                r"(?m)^\t\tis_in_faction_with = GER[ \t]*$",
                arm1_new,
                blk,
                count=1,
            ),
        )

        arm2_old = (
            "\t\tFIN = {\n"
            "\t\t\tleave_faction = yes\n"
            "\t\t\tevery_enemy_country = {\n"
            "\t\t\t\twhite_peace = FIN\n"
            "\t\t\t}"
        )
        arm2_new = (
            "\t\tFIN = {\n"
            "\t\t\tif = {\n"
            "\t\t\t\tlimit = { is_in_faction = yes }\n"
            "\t\t\t\tleave_faction = yes\n"
            "\t\t\t}\n"
            "\t\t\tclr_country_flag = DHGE_FIN_cobelligerent\n"
            "\t\t\tset_rule = { can_join_factions = yes }\n"
            "\t\t\tif = {\n"
            "\t\t\t\tlimit = { has_non_aggression_pact_with = GER }\n"
            "\t\t\t\tdiplomatic_relation = { country = GER relation = non_aggression_pact active = no }\n"
            "\t\t\t}\n"
            "\t\t\tif = {\n"
            "\t\t\t\tlimit = { GER = { has_military_access_to = FIN } }\n"
            "\t\t\t\tdiplomatic_relation = { country = GER relation = military_access active = no }\n"
            "\t\t\t}\n"
            "\t\t\tevery_enemy_country = {\n"
            "\t\t\t\twhite_peace = FIN\n"
            "\t\t\t}"
        )
        new_text = _patch_named_block(
            new_text,
            r"^country_event\s*=\s*\{\s*\n\s*id\s*=\s*FIN_Moscow_Armistice\.2\b",
            lambda blk: blk if "DHGE_FIN_cobelligerent" in blk else blk.replace(arm2_old, arm2_new, 1),
        )
        if new_text != text or has_bom:
            assert _check_braces_balanced(new_text), "[Patch 52] events/FIN_events.txt brace balance failed"
            _write_text_meta(fin_fp, new_text, force_bom=False, nl=nl)
            changed += 1

    bul_fp = out_mod / "events/BUL_events.txt"
    if bul_fp.is_file():
        text, has_bom, nl = _read_text_meta(bul_fp)
        new_text = text
        bul1_old = "\t\tis_in_faction_with = GER"
        bul1_new = (
            "\t\tOR = {\n"
            "\t\t\tis_in_faction_with = GER\n"
            "\t\t\thas_country_flag = DHGE_tripartite_pact_member\n"
            "\t\t}"
        )
        new_text = _patch_named_block(
            new_text,
            r"^country_event\s*=\s*\{\s*\n\s*id\s*=\s*BUL_September_Coup\.1\b",
            lambda blk: blk if "DHGE_tripartite_pact_member" in blk else blk.replace(bul1_old, bul1_new, 1),
        )
        bul2_old = (
            "\t\t\tdrop_cosmetic_tag = yes\n"
            "\t\t\tleave_faction = yes\n"
            "\t\t\tevery_enemy_country = {\n"
            "\t\t\t\twhite_peace = BUL\n"
            "\t\t\t}"
        )
        bul2_new = (
            "\t\t\tdrop_cosmetic_tag = yes\n"
            "\t\t\tclr_country_flag = DHGE_tripartite_pact_member\n"
            "\t\t\tset_rule = { can_join_factions = yes }\n"
            "\t\t\tif = {\n"
            "\t\t\t\tlimit = { is_in_faction = yes }\n"
            "\t\t\t\tleave_faction = yes\n"
            "\t\t\t}\n"
            "\t\t\tevery_enemy_country = {\n"
            "\t\t\t\twhite_peace = BUL\n"
            "\t\t\t}"
        )
        new_text = _patch_named_block(
            new_text,
            r"^country_event\s*=\s*\{\s*\n\s*id\s*=\s*BUL_September_Coup\.2\b",
            lambda blk: blk if "DHGE_tripartite_pact_member" in blk else blk.replace(bul2_old, bul2_new, 1),
        )
        if new_text != text or has_bom:
            assert _check_braces_balanced(new_text), "[Patch 52] events/BUL_events.txt brace balance failed"
            _write_text_meta(bul_fp, new_text, force_bom=False, nl=nl)
            changed += 1

    mar_fp = out_mod / "common/autonomous_states/01_GER_Marionettenstaat.txt"
    if mar_fp.is_file():
        text, has_bom, nl = _read_text_meta(mar_fp)
        new_text = text.replace("can_decline_call_to_war = no", "can_decline_call_to_war = yes", 1)
        if new_text != text or has_bom:
            assert _check_braces_balanced(new_text), "[Patch 52] 01_GER_Marionettenstaat.txt brace balance failed"
            _write_text_meta(mar_fp, new_text, force_bom=False, nl=nl)
            changed += 1
    return changed


def _verify_v302_fin_bul_cobelligerent_and_marionettenstaat(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fin_fp = out_mod / "events/FIN_events.txt"
    if fin_fp.is_file():
        text, has_bom, _ = _read_text_meta(fin_fp)
        if has_bom:
            errs.append("[Patch 52] events/FIN_events.txt must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append("[Patch 52] events/FIN_events.txt has unbalanced braces")
        else:
            nc = _strip_comments(text)
            for ev_id, sent in (
                ("FIN_Continuation_War.1", "FIN_Lost_Winter_War"),
                ("FIN_Moscow_Armistice.1", "is_in_faction_with = GER"),
                ("FIN_Moscow_Armistice.2", "leave_faction = yes"),
            ):
                m = re.search(rf"(?m)^country_event\s*=\s*\{{\s*\n\s*id\s*=\s*{re.escape(ev_id)}\b", nc)
                if m:
                    end = _find_matching_brace(nc, nc.index("{", m.start()))
                    blk = nc[m.start() : end + 1] if end > 0 else ""
                    if sent in blk and "DHGE_FIN_cobelligerent" not in blk:
                        errs.append(f"[Patch 52] {ev_id} missing DHGE_FIN_cobelligerent")

    bul_fp = out_mod / "events/BUL_events.txt"
    if bul_fp.is_file():
        text, has_bom, _ = _read_text_meta(bul_fp)
        if has_bom:
            errs.append("[Patch 52] events/BUL_events.txt must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append("[Patch 52] events/BUL_events.txt has unbalanced braces")
        else:
            nc = _strip_comments(text)
            for ev_id, sent in (
                ("BUL_September_Coup.1", "is_in_faction_with = GER"),
                ("BUL_September_Coup.2", "drop_cosmetic_tag = yes"),
            ):
                m = re.search(rf"(?m)^country_event\s*=\s*\{{\s*\n\s*id\s*=\s*{re.escape(ev_id)}\b", nc)
                if m:
                    end = _find_matching_brace(nc, nc.index("{", m.start()))
                    blk = nc[m.start() : end + 1] if end > 0 else ""
                    if sent in blk and "DHGE_tripartite_pact_member" not in blk:
                        errs.append(f"[Patch 52] {ev_id} missing DHGE_tripartite_pact_member")

    mar_fp = out_mod / "common/autonomous_states/01_GER_Marionettenstaat.txt"
    if mar_fp.is_file():
        text, has_bom, _ = _read_text_meta(mar_fp)
        if has_bom:
            errs.append("[Patch 52] 01_GER_Marionettenstaat.txt must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append("[Patch 52] 01_GER_Marionettenstaat.txt has unbalanced braces")
        elif "can_decline_call_to_war = no" in _strip_comments(text):
            errs.append("[Patch 52] 01_GER_Marionettenstaat.txt still has can_decline_call_to_war = no")
    return errs


# ---------------------------------------------------------------------------
# Patch 53 (v3.0.2): common/decisions/_Occupation_GER_decisions.txt
#   Historical formation & controlled-only transfers for RBF (capital 7->6 fix), ROS, RUK
# ---------------------------------------------------------------------------
V302_GER_RKS_MARKER = "# DHGE_v302_ger_rks_patched"
_V302_ROS_STATES = (
    "13", "11", "96", "206", "191", "190", "189", "95", "805",
    "970", "969", "968", "972", "971", "966", "967", "965", "1448",
)
_V302_RUK_AVAIL_STATES = (
    "94", "93", "199", "201", "194", "202", "203", "197", "198", "200", "226", "259", "1331", "1499",
)
_V302_RUK_STATES = (
    "94", "93", "199", "201", "202", "194", "203", "197", "198", "200", "226", "259", "1331",
)


def _patch_v302_ger_rks_formation(out_mod: Path) -> int:
    fp = out_mod / "common/decisions/_Occupation_GER_decisions.txt"
    if not fp.is_file():
        return 0
    text, has_bom, nl = _read_text_meta(fp)
    if V302_GER_RKS_MARKER in text:
        if has_bom:
            _write_text_meta(fp, text, force_bom=False, nl=nl)
            return 1
        return 0

    new_text = text

    # 1A: RBF (GER_Form_RK_Belgien_Nordfrankreich)
    rbf_ctrl_old = (
        "\t\t\t\t\t\t\tNOT = {\n"
        "\t\t\t\t\t\t\t\tstate = 8\n"
        "\t\t\t\t\t\t\t\tstate = 802\n"
        "\t\t\t\t\t\t\t}\n"
        "\t\t\t\t\t\t}\n"
        "\t\t\t\t\t\tadd_contested_owner = RBF"
    )
    rbf_ctrl_new = (
        "\t\t\t\t\t\t\tNOT = {\n"
        "\t\t\t\t\t\t\t\tstate = 8\n"
        "\t\t\t\t\t\t\t\tstate = 802\n"
        "\t\t\t\t\t\t\t}\n"
        "\t\t\t\t\t\t\tis_controlled_by_ROOT_or_ally = yes\n"
        "\t\t\t\t\t\t}\n"
        "\t\t\t\t\t\tadd_contested_owner = RBF"
    )
    rbf_unit_old = (
        "\t\t\t\t\t7 = {\n"
        "\t\t\t\t\t\tcreate_unit = {\n"
        '\t\t\t\t\t\t\tdivision = "name = \\"Polizei-Regiment\\" division_template = \\"SS-Einsatzgruppen\\" start_equipment_factor = 1.0 start_experience_factor = 0.2"\n'
        "\t\t\t\t\t\t\towner = RBF\n"
        "\t\t\t\t\t\t\tcount = 3\n"
        "\t\t\t\t\t\t}\n"
        "\t\t\t\t\t}\n"
        "\t\t\t\t\tcountry_lock_all_division_template = yes"
    )
    rbf_unit_new = (
        f"\t\t\t\t\t{V302_GER_RKS_MARKER}\n"
        "\t\t\t\t\tset_country_flag = DHGE_nonbelligerent_occ_admin\n"
        "\t\t\t\t\t6 = {\n"
        "\t\t\t\t\t\tcreate_unit = {\n"
        '\t\t\t\t\t\t\tdivision = "name = \\"Polizei-Regiment\\" division_template = \\"SS-Einsatzgruppen\\" start_equipment_factor = 1.0 start_experience_factor = 0.2"\n'
        "\t\t\t\t\t\t\towner = RBF\n"
        "\t\t\t\t\t\t\tcount = 3\n"
        "\t\t\t\t\t\t}\n"
        "\t\t\t\t\t}\n"
        "\t\t\t\t\tcountry_lock_all_division_template = yes\n"
        '\t\t\t\t\tlog = "DHGE_RK_CREATED tag=RBF date=[GetDateText]"'
    )
    rbf_ai_old = (
        "\t\tai_will_do = {\n"
        "\t\t\tfactor = 0\n"
        "\t\t\tmodifier = {\n"
        "\t\t\t\t126 = { # London\n"
        "\t\t\t\t\tCONTROLLER = {\n"
        "\t\t\t\t\t\tNOT = { has_war_with = GER }\n"
        "\t\t\t\t\t}\n"
        "\t\t\t\t}\n"
        "\t\t\t\tadd = 100\n"
        "\t\t\t}\n"
        "\t\t}"
    )
    rbf_ai_new = (
        "\t\tai_will_do = {\n"
        "\t\t\tfactor = 0\n"
        "\t\t\tmodifier = {\n"
        "\t\t\t\tadd = 120\n"
        "\t\t\t\t6 = { is_controlled_by_ROOT_or_ally = yes }\n"
        "\t\t\t\t762 = { is_controlled_by_ROOT_or_ally = yes }\n"
        "\t\t\t\tOR = {\n"
        "\t\t\t\t\tdate > 1944.7.1\n"
        "\t\t\t\t\tAND = {\n"
        "\t\t\t\t\t\tdate > 1941.1.1\n"
        "\t\t\t\t\t\thas_global_flag = Fall_of_France\n"
        "\t\t\t\t\t}\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t\tmodifier = {\n"
        "\t\t\t\t126 = { # London\n"
        "\t\t\t\t\tCONTROLLER = {\n"
        "\t\t\t\t\t\tNOT = { has_war_with = GER }\n"
        "\t\t\t\t\t}\n"
        "\t\t\t\t}\n"
        "\t\t\t\tadd = 100\n"
        "\t\t\t}\n"
        "\t\t}"
    )

    def _fix_rbf(blk: str) -> str:
        if rbf_ctrl_old in blk:
            blk = blk.replace(rbf_ctrl_old, rbf_ctrl_new, 1)
        if rbf_unit_old in blk:
            blk = blk.replace(rbf_unit_old, rbf_unit_new, 1)
        if rbf_ai_old in blk:
            blk = blk.replace(rbf_ai_old, rbf_ai_new, 1)
        return blk

    new_text = _patch_named_block(new_text, r"^\tGER_Form_RK_Belgien_Nordfrankreich\s*=\s*\{", _fix_rbf)

    # 1B: ROS (GER_Form_RK_Ostland)
    ros_avail_old = (
        "\t\tavailable = {\n"
        + "".join(f"\t\t\tcontrols_state = {s}\n" for s in ("13", "12") + _V302_ROS_STATES[1:])
        + "\t\t}\n"
        "\t\tcost = 50\n"
        "\t\tai_will_do = {\n"
        "\t\t\tfactor = 1\n"
        "\t\t\tmodifier = {\n"
        "\t\t\t\tfactor = 2000\n"
        "\t\t\t\thas_global_flag = GER_Victory_in_the_East\n"
        "\t\t\t}\n"
        "\t\t}"
    )
    ros_avail_new = (
        "\t\tavailable = {\n"
        "\t\t\tdate > 1941.7.20\n"
        "\t\t\tcontrols_state = 12 # Riga (capital)\n"
        "\t\t\tcount_triggers = {\n"
        "\t\t\t\tamount = 2\n"
        "\t\t\t\tcontrols_state = 805 # Wilno / Vilnius\n"
        "\t\t\t\tcontrols_state = 206 # Minsk\n"
        "\t\t\t\tcontrols_state = 13  # Harju / Tallinn\n"
        "\t\t\t}\n"
        "\t\t}\n"
        "\t\tcost = 50\n"
        "\t\tfire_only_once = yes\n"
        "\t\tai_will_do = {\n"
        "\t\t\tfactor = 150\n"
        "\t\t\tmodifier = {\n"
        "\t\t\t\tfactor = 10\n"
        "\t\t\t\thas_global_flag = GER_Victory_in_the_East\n"
        "\t\t\t}\n"
        "\t\t}"
    )
    ros_eff_old = (
        "\t\t\t\tROS = {\n"
        "\t\t\t\t\tinherit_technology = SOV\n"
        "\t\t\t\t\ttransfer_state = 12 # Entirely contested tags must still own their capital for the game to work\n"
        "\t\t\t\t\tadd_state_claim = 12\n"
        "\t\t\t\t\tGER = { remove_state_claim = 12 }\n"
        + "".join(
            f"\t\t\t\t\t{s} = {{\n"
            "\t\t\t\t\t\tadd_contested_owner = ROS\n"
            "\t\t\t\t\t\tset_state_controller_to = ROS\n"
            "\t\t\t\t\t\tadd_claim_by = ROS\n"
            "\t\t\t\t\t\tremove_claim_by = GER\n"
            "\t\t\t\t\t}\n"
            for s in _V302_ROS_STATES
        )
        + "\t\t\t\t\tROS = {\n"
        "\t\t\t\t\t\tevery_controlled_state = { # Remove contested if Germany already owns states\n"
        "\t\t\t\t\t\t\tlimit = {\n"
        "\t\t\t\t\t\t\t\tis_owned_by_ROOT_or_ally = yes\n"
        "\t\t\t\t\t\t\t}\n"
        "\t\t\t\t\t\t\ttransfer_state_to = ROS\n"
        "\t\t\t\t\t\t}\n"
        "\t\t\t\t\t\tset_occupation_law = secret_police_oversight #It works\n"
        "\t\t\t\t\t}\n"
        "\t\t\t\t}"
    )
    ros_eff_new = (
        "\t\t\t\tROS = {\n"
        "\t\t\t\t\tset_country_flag = DHGE_nonbelligerent_occ_admin\n"
        "\t\t\t\t\tinherit_technology = SOV\n"
        "\t\t\t\t\ttransfer_state = 12 # Entirely contested tags must still own their capital for the game to work\n"
        "\t\t\t\t\tadd_state_claim = 12\n"
        "\t\t\t\t\tGER = { remove_state_claim = 12 }\n"
        "\t\t\t\t\tevery_state = {\n"
        "\t\t\t\t\t\tlimit = {\n"
        "\t\t\t\t\t\t\tis_controlled_by = GER\n"
        "\t\t\t\t\t\t\tOR = {\n"
        + "".join(f"\t\t\t\t\t\t\t\tstate = {s}\n" for s in _V302_ROS_STATES)
        + "\t\t\t\t\t\t\t}\n"
        "\t\t\t\t\t\t}\n"
        "\t\t\t\t\t\tadd_contested_owner = ROS\n"
        "\t\t\t\t\t\tset_state_controller_to = ROS\n"
        "\t\t\t\t\t\tadd_claim_by = ROS\n"
        "\t\t\t\t\t\tremove_claim_by = GER\n"
        "\t\t\t\t\t}\n"
        "\t\t\t\t\tevery_controlled_state = { # Remove contested if Germany already owns states\n"
        "\t\t\t\t\t\tlimit = {\n"
        "\t\t\t\t\t\t\tis_owned_by_ROOT_or_ally = yes\n"
        "\t\t\t\t\t\t}\n"
        "\t\t\t\t\t\ttransfer_state_to = ROS\n"
        "\t\t\t\t\t}\n"
        "\t\t\t\t\tset_occupation_law = secret_police_oversight #It works\n"
        '\t\t\t\t\tlog = "DHGE_RK_CREATED tag=ROS date=[GetDateText]"\n'
        "\t\t\t\t}"
    )

    def _fix_ros(blk: str) -> str:
        if ros_avail_old in blk:
            blk = blk.replace(ros_avail_old, ros_avail_new, 1)
        if ros_eff_old in blk:
            blk = blk.replace(ros_eff_old, ros_eff_new, 1)
        return blk

    new_text = _patch_named_block(new_text, r"^\tGER_Form_RK_Ostland\s*=\s*\{", _fix_ros)

    # 1C: RUK (GER_Form_RK_Ukraine)
    ruk_avail_old = (
        "\t\tavailable = {\n"
        + "".join(f"\t\t\tcontrols_state = {s}\n" for s in _V302_RUK_AVAIL_STATES)
        + "\t\t}\n"
        "\t\tcost = 50\n"
        "\t\tai_will_do = {\n"
        "\t\t\tfactor = 1\n"
        "\t\t\tmodifier = {\n"
        "\t\t\t\tfactor = 2000\n"
        "\t\t\t\thas_global_flag = GER_Victory_in_the_East\n"
        "\t\t\t}\n"
        "\t\t}"
    )
    ruk_avail_new = (
        "\t\tavailable = {\n"
        "\t\t\tdate > 1941.8.25\n"
        "\t\t\tcontrols_state = 1499 # Rivne (capital)\n"
        "\t\t\tcount_triggers = {\n"
        "\t\t\t\tamount = 1\n"
        "\t\t\t\tcontrols_state = 201 # Zhytomyr\n"
        "\t\t\t\tcontrols_state = 202 # Kiev\n"
        "\t\t\t}\n"
        "\t\t}\n"
        "\t\tcost = 50\n"
        "\t\tfire_only_once = yes\n"
        "\t\tai_will_do = {\n"
        "\t\t\tfactor = 150\n"
        "\t\t\tmodifier = {\n"
        "\t\t\t\tfactor = 10\n"
        "\t\t\t\thas_global_flag = GER_Victory_in_the_East\n"
        "\t\t\t}\n"
        "\t\t}"
    )
    ruk_states_old = "".join(
        f"\t\t\t\t{s} = {{\n"
        "\t\t\t\t\tadd_contested_owner = RUK\n"
        "\t\t\t\t\tset_state_controller_to = RUK\n"
        "\t\t\t\t\tadd_claim_by = RUK\n"
        "\t\t\t\t\tremove_claim_by = GER\n"
        "\t\t\t\t}\n"
        for s in _V302_RUK_STATES
    )
    ruk_states_new = (
        "\t\t\t\tevery_state = {\n"
        "\t\t\t\t\tlimit = {\n"
        "\t\t\t\t\t\tis_controlled_by = GER\n"
        "\t\t\t\t\t\tOR = {\n"
        + "".join(f"\t\t\t\t\t\t\tstate = {s}\n" for s in _V302_RUK_STATES)
        + "\t\t\t\t\t\t}\n"
        "\t\t\t\t\t}\n"
        "\t\t\t\t\tadd_contested_owner = RUK\n"
        "\t\t\t\t\tset_state_controller_to = RUK\n"
        "\t\t\t\t\tadd_claim_by = RUK\n"
        "\t\t\t\t\tremove_claim_by = GER\n"
        "\t\t\t\t}\n"
    )
    ruk_tag_old = (
        "\t\t\t\tRUK = {\n"
        "\t\t\t\t\tinherit_technology = SOV\n"
        "\t\t\t\t\tset_occupation_law = secret_police_oversight #It works"
    )
    ruk_tag_new = (
        "\t\t\t\tRUK = {\n"
        "\t\t\t\t\tset_country_flag = DHGE_nonbelligerent_occ_admin\n"
        "\t\t\t\t\tinherit_technology = SOV\n"
        "\t\t\t\t\tset_occupation_law = secret_police_oversight #It works\n"
        '\t\t\t\t\tlog = "DHGE_RK_CREATED tag=RUK date=[GetDateText]"'
    )
    ruk_unit_old = (
        "\t\t\t\t\t202 = {\n"
        "\t\t\t\t\t\tcreate_unit = {\n"
        '\t\t\t\t\t\t\tdivision = "name = \\"Polizei-Regiment\\" division_template = \\"SS-Einsatzgruppen\\" start_equipment_factor = 1.0 start_experience_factor = 0.2"\n'
        "\t\t\t\t\t\t\towner = RUK\n"
        "\t\t\t\t\t\t\tcount = 4\n"
        "\t\t\t\t\t\t}\n"
        "\t\t\t\t\t}"
    )
    ruk_unit_new = (
        "\t\t\t\t\tif = {\n"
        "\t\t\t\t\t\tlimit = { 202 = { is_controlled_by = RUK } }\n"
        "\t\t\t\t\t\t202 = {\n"
        "\t\t\t\t\t\t\tcreate_unit = {\n"
        '\t\t\t\t\t\t\t\tdivision = "name = \\"Polizei-Regiment\\" division_template = \\"SS-Einsatzgruppen\\" start_equipment_factor = 1.0 start_experience_factor = 0.2"\n'
        "\t\t\t\t\t\t\t\towner = RUK\n"
        "\t\t\t\t\t\t\t\tcount = 4\n"
        "\t\t\t\t\t\t\t}\n"
        "\t\t\t\t\t\t}\n"
        "\t\t\t\t\t}\n"
        "\t\t\t\t\telse = {\n"
        "\t\t\t\t\t\t1499 = {\n"
        "\t\t\t\t\t\t\tcreate_unit = {\n"
        '\t\t\t\t\t\t\t\tdivision = "name = \\"Polizei-Regiment\\" division_template = \\"SS-Einsatzgruppen\\" start_equipment_factor = 1.0 start_experience_factor = 0.2"\n'
        "\t\t\t\t\t\t\t\towner = RUK\n"
        "\t\t\t\t\t\t\t\tcount = 4\n"
        "\t\t\t\t\t\t\t}\n"
        "\t\t\t\t\t\t}\n"
        "\t\t\t\t\t}"
    )

    def _fix_ruk(blk: str) -> str:
        if ruk_avail_old in blk:
            blk = blk.replace(ruk_avail_old, ruk_avail_new, 1)
        if ruk_states_old in blk:
            blk = blk.replace(ruk_states_old, ruk_states_new, 1)
        if ruk_tag_old in blk:
            blk = blk.replace(ruk_tag_old, ruk_tag_new, 1)
        if ruk_unit_old in blk:
            blk = blk.replace(ruk_unit_old, ruk_unit_new, 1)
        return blk

    new_text = _patch_named_block(new_text, r"^\tGER_Form_RK_Ukraine\s*=\s*\{", _fix_ruk)

    if new_text == text and not has_bom:
        return 0
    assert _check_braces_balanced(new_text), "[Patch 53] _Occupation_GER_decisions.txt brace balance failed"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v302_ger_rks_formation(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "common/decisions/_Occupation_GER_decisions.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if has_bom:
        errs.append("[Patch 53] _Occupation_GER_decisions.txt must not have UTF-8 BOM")
    if not _check_braces_balanced(text):
        errs.append("[Patch 53] _Occupation_GER_decisions.txt has unbalanced braces")
        return errs
    if "GER_Form_RK_Belgien_Nordfrankreich" in text and V302_GER_RKS_MARKER not in text:
        errs.append("[Patch 53] _Occupation_GER_decisions.txt missing # DHGE_v302_ger_rks_patched marker")
    nc = _strip_comments(text)
    if "GER_Form_RK_Belgien_Nordfrankreich" in nc:
        for tok in ("DHGE_RK_CREATED tag=RBF", "add = 120"):
            if tok not in nc:
                errs.append(f"[Patch 53] _Occupation_GER_decisions.txt RBF missing '{tok}'")
        m = re.search(r"(?m)^\tGER_Form_RK_Belgien_Nordfrankreich\s*=\s*\{", nc)
        if m:
            end = _find_matching_brace(nc, nc.index("{", m.start()))
            blk = nc[m.start() : end + 1] if end > 0 else ""
            if "7 = {" in blk and "owner = RBF" in blk:
                errs.append("[Patch 53] RBF still spawns units in state 7 (Holland) instead of 6 (Brussels)")
    if "GER_Form_RK_Ostland" in nc:
        for tok in ("DHGE_RK_CREATED tag=ROS", "date > 1941.7.20", "factor = 150", "is_controlled_by = GER"):
            if tok not in nc:
                errs.append(f"[Patch 53] _Occupation_GER_decisions.txt ROS missing '{tok}'")
    if "GER_Form_RK_Ukraine" in nc:
        for tok in ("DHGE_RK_CREATED tag=RUK", "date > 1941.8.25", "202 = { is_controlled_by = RUK }"):
            if tok not in nc:
                errs.append(f"[Patch 53] _Occupation_GER_decisions.txt RUK missing '{tok}'")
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


# ---------------------------------------------------------------------------
# Patch 57 (v3.0.3): map/adjacency_rules.txt — Danish Straits overlord guard
#   Fixes 2,990 runtime error.log lines when DEN is independent protectorate
#   (DHGE_den_protectorate, is_subject = no).
# ---------------------------------------------------------------------------

V303_DEN_STRAITS_PAIRS = (
    (
        "\t\tDEN = {\n"
        "\t\t\tcontrols_province = 3325\n"
        "\t\t\tcontrols_province = 15450\n"
        "\t\t\thas_idea = DEN_Samarbejdspolitikken \n"
        "\t\t\toverlord = {\n"
        "\t\t\t\thas_war_with = ROOT \n"
        "\t\t\t}\n"
        "\t\t}",
        "\t\tDEN = {\n"
        "\t\t\tcontrols_province = 3325\n"
        "\t\t\tcontrols_province = 15450\n"
        "\t\t\thas_idea = DEN_Samarbejdspolitikken\n"
        "\t\t\tOR = {\n"
        "\t\t\t\tAND = {\n"
        "\t\t\t\t\tis_subject = yes\n"
        "\t\t\t\t\toverlord = {\n"
        "\t\t\t\t\t\thas_war_with = ROOT\n"
        "\t\t\t\t\t}\n"
        "\t\t\t\t}\n"
        "\t\t\t\tAND = {\n"
        "\t\t\t\t\thas_country_flag = DHGE_den_protectorate\n"
        "\t\t\t\t\tGER = {\n"
        "\t\t\t\t\t\thas_war_with = ROOT\n"
        "\t\t\t\t\t}\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
    (
        "\t\tDEN = {\n"
        "\t\t\tcontrols_province = 3277\n"
        "\t\t\tcontrols_province = 15075\n"
        "\t\t\thas_idea = DEN_Samarbejdspolitikken \n"
        "\t\t\toverlord = {\n"
        "\t\t\t\thas_war_with = ROOT \n"
        "\t\t\t}\n"
        "\t\t}",
        "\t\tDEN = {\n"
        "\t\t\tcontrols_province = 3277\n"
        "\t\t\tcontrols_province = 15075\n"
        "\t\t\thas_idea = DEN_Samarbejdspolitikken\n"
        "\t\t\tOR = {\n"
        "\t\t\t\tAND = {\n"
        "\t\t\t\t\tis_subject = yes\n"
        "\t\t\t\t\toverlord = {\n"
        "\t\t\t\t\t\thas_war_with = ROOT\n"
        "\t\t\t\t\t}\n"
        "\t\t\t\t}\n"
        "\t\t\t\tAND = {\n"
        "\t\t\t\t\thas_country_flag = DHGE_den_protectorate\n"
        "\t\t\t\t\tGER = {\n"
        "\t\t\t\t\t\thas_war_with = ROOT\n"
        "\t\t\t\t\t}\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
)


def _patch_v303_danish_straits_overlord_guard(out_mod: Path) -> int:
    fp = out_mod / "map/adjacency_rules.txt"
    if not fp.is_file():
        return 0
    text, has_bom, nl = _read_text_meta(fp)
    new_text = text
    for old_s, new_s in V303_DEN_STRAITS_PAIRS:
        if old_s in new_text:
            new_text = new_text.replace(old_s, new_s, 1)
    if new_text == text and not has_bom:
        return 0
    assert _check_braces_balanced(new_text), "[Patch 57] map/adjacency_rules.txt brace balance failed"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v303_danish_straits_overlord_guard(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "map/adjacency_rules.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if has_bom:
        errs.append("[Patch 57] map/adjacency_rules.txt must not have UTF-8 BOM")
    if not _check_braces_balanced(text):
        errs.append("[Patch 57] map/adjacency_rules.txt has unbalanced braces")
        return errs
    nc = _strip_comments(text)
    if "DEN_Samarbejdspolitikken" in nc:
        if nc.count("DHGE_den_protectorate") < 2 or nc.count("is_subject = yes") < 2:
            errs.append("[Patch 57] map/adjacency_rules.txt missing is_subject/DHGE_den_protectorate guards on Danish Straits")
        for old_s, _ in V303_DEN_STRAITS_PAIRS:
            if old_s in text:
                errs.append("[Patch 57] map/adjacency_rules.txt still contains unguarded DEN overlord block")
                break
    return errs


# ---------------------------------------------------------------------------
# Patch 60 (v3.0.3): common/decisions/_Occupation_GER_decisions.txt
#   Merged UI Patch D (double-scope set_occupation_law on 6 RKs) +
#   Vichy V303-V4 (RBF DHGE_RBF_MIL_ADMIN cosmetic tag + DHGE_RK_CREATED logs
#   and DHGE_nonbelligerent_occ_admin flag on 9 remaining RKs).
#   Runs AFTER Patch 53.
# ---------------------------------------------------------------------------

V303_OCC_GER_PAIRS = (
    # Patch D: double-scope set_occupation_law (THIS == PREV == <RK>)
    (
        "\t\t\t\t\t\ttransfer_state_to = RNR\n\t\t\t\t\t}\n\t\t\t\t\tset_occupation_law = secret_police_oversight",
        "\t\t\t\t\t\ttransfer_state_to = RNR\n\t\t\t\t\t}\n\t\t\t\t\tRNR = { set_occupation_law = secret_police_oversight }",
    ),
    (
        "\t\t\t\t\t\ttransfer_state_to = RND\n\t\t\t\t\t}\n\t\t\t\t\tset_occupation_law = secret_police_oversight",
        "\t\t\t\t\t\ttransfer_state_to = RND\n\t\t\t\t\t}\n\t\t\t\t\tRND = { set_occupation_law = secret_police_oversight }",
    ),
    (
        "\t\t\t\t\t\ttransfer_state_to = RBF\n\t\t\t\t\t}\n\t\t\t\t\tset_occupation_law = secret_police_oversight",
        "\t\t\t\t\t\ttransfer_state_to = RBF\n\t\t\t\t\t}\n\t\t\t\t\tRBF = { set_occupation_law = secret_police_oversight }",
    ),
    (
        "\t\t\t\t\t\ttransfer_state_to = RKS\n\t\t\t\t\t}\n\t\t\t\t\tset_occupation_law = secret_police_oversight",
        "\t\t\t\t\t\ttransfer_state_to = RKS\n\t\t\t\t\t}\n\t\t\t\t\tRKS = { set_occupation_law = secret_police_oversight }",
    ),
    (
        "\t\t\t\t\t\ttransfer_state_to = ROS\n\t\t\t\t\t}\n\t\t\t\t\tset_occupation_law = secret_police_oversight #It works",
        "\t\t\t\t\t\ttransfer_state_to = ROS\n\t\t\t\t\t}\n\t\t\t\t\tROS = { set_occupation_law = secret_police_oversight } #It works",
    ),
    (
        "\t\t\t\t\t\t\ttransfer_state_to = ROS\n\t\t\t\t\t\t}\n\t\t\t\t\t\tset_occupation_law = secret_police_oversight #It works",
        "\t\t\t\t\t\t\ttransfer_state_to = ROS\n\t\t\t\t\t\t}\n\t\t\t\t\t\tROS = { set_occupation_law = secret_police_oversight } #It works",
    ),
    (
        "\t\t\t\t\tinherit_technology = SOV\n\t\t\t\t\tset_occupation_law = secret_police_oversight #It works",
        "\t\t\t\t\tinherit_technology = SOV\n\t\t\t\t\tRUK = { set_occupation_law = secret_police_oversight } #It works",
    ),
    # V303-V4: RBF pre-1944-07-18 Military Admin cosmetic tag + 9 RK telemetry logs
    (
        "\t\t\t\tset_autonomy = {\n"
        "\t\t\t\t\ttarget = RNR\n"
        "\t\t\t\t\tautonomous_state = AUTONOMY_Reichskommissariat\n"
        "\t\t\t\t}\n"
        "\t\t\t\tRNR = {\n"
        "\t\t\t\t\tinherit_technology = NOR\n"
        "\t\t\t\t\ttransfer_state = 110 # Entirely contested tags must still own their capital for the game to work",
        "\t\t\t\tset_autonomy = {\n"
        "\t\t\t\t\ttarget = RNR\n"
        "\t\t\t\t\tautonomous_state = AUTONOMY_Reichskommissariat\n"
        "\t\t\t\t}\n"
        "\t\t\t\tRNR = {\n"
        "\t\t\t\t\tset_country_flag = DHGE_nonbelligerent_occ_admin\n"
        "\t\t\t\t\tinherit_technology = NOR\n"
        "\t\t\t\t\ttransfer_state = 110 # Entirely contested tags must still own their capital for the game to work\n"
        '\t\t\t\t\tlog = "DHGE_RK_CREATED tag=RNR date=[GetDateText]"',
    ),
    (
        "\t\t\t\tset_autonomy = {\n"
        "\t\t\t\t\ttarget = RND\n"
        "\t\t\t\t\tautonomous_state = AUTONOMY_Reichskommissariat\n"
        "\t\t\t\t}\n"
        "\t\t\t\tRND = {\n"
        "\t\t\t\t\tinherit_technology = HOL\n"
        "\t\t\t\t\ttransfer_state = 7 # Entirely contested tags must still own their capital for the game to work",
        "\t\t\t\tset_autonomy = {\n"
        "\t\t\t\t\ttarget = RND\n"
        "\t\t\t\t\tautonomous_state = AUTONOMY_Reichskommissariat\n"
        "\t\t\t\t}\n"
        "\t\t\t\tRND = {\n"
        "\t\t\t\t\tset_country_flag = DHGE_nonbelligerent_occ_admin\n"
        "\t\t\t\t\tinherit_technology = HOL\n"
        "\t\t\t\t\ttransfer_state = 7 # Entirely contested tags must still own their capital for the game to work\n"
        '\t\t\t\t\tlog = "DHGE_RK_CREATED tag=RND date=[GetDateText]"',
    ),
    (
        "\t\t\t\t\t# DHGE_v302_ger_rks_patched\n"
        "\t\t\t\t\tset_country_flag = DHGE_nonbelligerent_occ_admin\n"
        "\t\t\t\t\t6 = {\n"
        "\t\t\t\t\t\tcreate_unit = {\n"
        '\t\t\t\t\t\t\tdivision = "name = \\"Polizei-Regiment\\" division_template = \\"SS-Einsatzgruppen\\" start_equipment_factor = 1.0 start_experience_factor = 0.2"\n'
        "\t\t\t\t\t\t\towner = RBF\n"
        "\t\t\t\t\t\t\tcount = 3\n"
        "\t\t\t\t\t\t}\n"
        "\t\t\t\t\t}\n"
        "\t\t\t\t\tcountry_lock_all_division_template = yes\n"
        '\t\t\t\t\tlog = "DHGE_RK_CREATED tag=RBF date=[GetDateText]"',
        "\t\t\t\t\t# DHGE_v302_ger_rks_patched\n"
        "\t\t\t\t\tset_country_flag = DHGE_nonbelligerent_occ_admin\n"
        "\t\t\t\t\tif = {\n"
        "\t\t\t\t\t\tlimit = { date < 1944.7.18 }\n"
        "\t\t\t\t\t\tset_cosmetic_tag = DHGE_RBF_MIL_ADMIN\n"
        "\t\t\t\t\t\tset_country_flag = DHGE_rbf_mil_admin\n"
        "\t\t\t\t\t}\n"
        "\t\t\t\t\t6 = {\n"
        "\t\t\t\t\t\tcreate_unit = {\n"
        '\t\t\t\t\t\t\tdivision = "name = \\"Polizei-Regiment\\" division_template = \\"SS-Einsatzgruppen\\" start_equipment_factor = 1.0 start_experience_factor = 0.2"\n'
        "\t\t\t\t\t\t\towner = RBF\n"
        "\t\t\t\t\t\t\tcount = 3\n"
        "\t\t\t\t\t\t}\n"
        "\t\t\t\t\t}\n"
        "\t\t\t\t\tcountry_lock_all_division_template = yes\n"
        '\t\t\t\t\tlog = "DHGE_RK_CREATED tag=RBF date=[GetDateText]"',
    ),
    (
        "\t\t\t\tset_autonomy = {\n"
        "\t\t\t\t\ttarget = GGP\n"
        "\t\t\t\t\tautonomous_state = AUTONOMY_Reichskommissariat\n"
        "\t\t\t\t}\n"
        "\t\t\t\tGGP = {\n"
        "\t\t\t\t\ttransfer_state = 88 # Entirely contested tags must still own their capital for the game to work\n"
        "\t\t\t\t\tadd_state_claim = 88",
        "\t\t\t\tset_autonomy = {\n"
        "\t\t\t\t\ttarget = GGP\n"
        "\t\t\t\t\tautonomous_state = AUTONOMY_Reichskommissariat\n"
        "\t\t\t\t}\n"
        "\t\t\t\tGGP = {\n"
        "\t\t\t\t\tset_country_flag = DHGE_nonbelligerent_occ_admin\n"
        "\t\t\t\t\ttransfer_state = 88 # Entirely contested tags must still own their capital for the game to work\n"
        "\t\t\t\t\tadd_state_claim = 88\n"
        '\t\t\t\t\tlog = "DHGE_RK_CREATED tag=GGP date=[GetDateText]"',
    ),
    (
        "\t\t\t\tset_autonomy = {\n"
        "\t\t\t\t\ttarget = RMO\n"
        "\t\t\t\t\tautonomous_state = AUTONOMY_Reichskommissariat\n"
        "\t\t\t\t}\n"
        "\t\t\t\tRMO = {\n"
        "\t\t\t\t\tinherit_technology = SOV\n"
        "\t\t\t\t\ttransfer_state = 1330",
        "\t\t\t\tset_autonomy = {\n"
        "\t\t\t\t\ttarget = RMO\n"
        "\t\t\t\t\tautonomous_state = AUTONOMY_Reichskommissariat\n"
        "\t\t\t\t}\n"
        "\t\t\t\tRMO = {\n"
        "\t\t\t\t\tset_country_flag = DHGE_nonbelligerent_occ_admin\n"
        "\t\t\t\t\tinherit_technology = SOV\n"
        "\t\t\t\t\ttransfer_state = 1330\n"
        '\t\t\t\t\tlog = "DHGE_RK_CREATED tag=RMO date=[GetDateText]"',
    ),
    (
        "\t\t\t\tset_autonomy = {\n"
        "\t\t\t\t\ttarget = RKA\n"
        "\t\t\t\t\tautonomous_state = AUTONOMY_Reichskommissariat\n"
        "\t\t\t\t}\n"
        "\t\t\t\tRKA = {\n"
        "\t\t\t\t\tinherit_technology = SOV\n"
        "\t\t\t\t\tevery_state = {",
        "\t\t\t\tset_autonomy = {\n"
        "\t\t\t\t\ttarget = RKA\n"
        "\t\t\t\t\tautonomous_state = AUTONOMY_Reichskommissariat\n"
        "\t\t\t\t}\n"
        "\t\t\t\tRKA = {\n"
        "\t\t\t\t\tset_country_flag = DHGE_nonbelligerent_occ_admin\n"
        "\t\t\t\t\tinherit_technology = SOV\n"
        '\t\t\t\t\tlog = "DHGE_RK_CREATED tag=RKA date=[GetDateText]"\n'
        "\t\t\t\t\tevery_state = {",
    ),
    (
        "\t\t\t\tset_autonomy = {\n"
        "\t\t\t\t\ttarget = RTU\n"
        "\t\t\t\t\tautonomous_state = AUTONOMY_Reichskommissariat\n"
        "\t\t\t\t}\n"
        "\t\t\t\tRTU = {\n"
        "\t\t\t\t\ttransfer_state = 407\n"
        "\t\t\t\t\ttransfer_state = 406",
        "\t\t\t\tset_autonomy = {\n"
        "\t\t\t\t\ttarget = RTU\n"
        "\t\t\t\t\tautonomous_state = AUTONOMY_Reichskommissariat\n"
        "\t\t\t\t}\n"
        "\t\t\t\tRTU = {\n"
        "\t\t\t\t\tset_country_flag = DHGE_nonbelligerent_occ_admin\n"
        "\t\t\t\t\ttransfer_state = 407\n"
        "\t\t\t\t\ttransfer_state = 406\n"
        '\t\t\t\t\tlog = "DHGE_RK_CREATED tag=RTU date=[GetDateText]"',
    ),
    (
        "\t\t\t\tset_autonomy = {\n"
        "\t\t\t\t\ttarget = RUR\n"
        "\t\t\t\t\tautonomous_state = AUTONOMY_Reichskommissariat\n"
        "\t\t\t\t}\n"
        "\t\t\t\tRUR = {\n"
        "\t\t\t\t\ttransfer_state = 579\n"
        "\t\t\t\t\ttransfer_state = 577",
        "\t\t\t\tset_autonomy = {\n"
        "\t\t\t\t\ttarget = RUR\n"
        "\t\t\t\t\tautonomous_state = AUTONOMY_Reichskommissariat\n"
        "\t\t\t\t}\n"
        "\t\t\t\tRUR = {\n"
        "\t\t\t\t\tset_country_flag = DHGE_nonbelligerent_occ_admin\n"
        "\t\t\t\t\ttransfer_state = 579\n"
        "\t\t\t\t\ttransfer_state = 577\n"
        '\t\t\t\t\tlog = "DHGE_RK_CREATED tag=RUR date=[GetDateText]"',
    ),
    (
        "\t\t\t\tset_autonomy = {\n"
        "\t\t\t\t\ttarget = RSB\n"
        "\t\t\t\t\tautonomous_state = AUTONOMY_Reichskommissariat\n"
        "\t\t\t\t}\n"
        "\t\t\t\tRSB = {\n"
        "\t\t\t\t\ttransfer_state = 567\n"
        "\t\t\t\t\ttransfer_state = 576",
        "\t\t\t\tset_autonomy = {\n"
        "\t\t\t\t\ttarget = RSB\n"
        "\t\t\t\t\tautonomous_state = AUTONOMY_Reichskommissariat\n"
        "\t\t\t\t}\n"
        "\t\t\t\tRSB = {\n"
        "\t\t\t\t\tset_country_flag = DHGE_nonbelligerent_occ_admin\n"
        "\t\t\t\t\ttransfer_state = 567\n"
        "\t\t\t\t\ttransfer_state = 576\n"
        '\t\t\t\t\tlog = "DHGE_RK_CREATED tag=RSB date=[GetDateText]"',
    ),
)
V303_OCC_RKS_OLD = (
    "\t\t\t\tset_autonomy = {\n"
    "\t\t\t\t\ttarget = RKS\n"
    "\t\t\t\t\tautonomous_state = AUTONOMY_Reichskommissariat\n"
    "\t\t\t\t}"
)
V303_OCC_RKS_NEW = (
    V303_OCC_RKS_OLD
    + "\n\t\t\t\tRKS = {\n"
    + "\t\t\t\t\tset_country_flag = DHGE_nonbelligerent_occ_admin\n"
    + '\t\t\t\t\tlog = "DHGE_RK_CREATED tag=RKS date=[GetDateText]"\n'
    + "\t\t\t\t}"
)


def _patch_v303_ger_rks_occ_law_and_telemetry(out_mod: Path) -> int:
    fp = out_mod / "common/decisions/_Occupation_GER_decisions.txt"
    if not fp.is_file():
        return 0
    text, has_bom, nl = _read_text_meta(fp)
    new_text = text
    for old_s, new_s in V303_OCC_GER_PAIRS:
        if old_s in new_text:
            new_text = new_text.replace(old_s, new_s, 1)
    if "DHGE_RK_CREATED tag=RKS" not in new_text and V303_OCC_RKS_OLD in new_text:
        new_text = new_text.replace(V303_OCC_RKS_OLD, V303_OCC_RKS_NEW, 1)
    if new_text == text and not has_bom:
        return 0
    assert _check_braces_balanced(new_text), "[Patch 60] _Occupation_GER_decisions.txt brace balance failed"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v303_ger_rks_occ_law_and_telemetry(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "common/decisions/_Occupation_GER_decisions.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if has_bom:
        errs.append("[Patch 60] _Occupation_GER_decisions.txt must not have UTF-8 BOM")
    if not _check_braces_balanced(text):
        errs.append("[Patch 60] _Occupation_GER_decisions.txt has unbalanced braces")
        return errs
    nc = _strip_comments(text)
    if "GER_Form_RK_Norwegen" in nc:
        for rk in ("RNR", "RND", "RBF", "RKS", "ROS", "RUK"):
            if f"{rk} = {{ set_occupation_law = secret_police_oversight }}" not in nc:
                errs.append(f"[Patch 60] _Occupation_GER_decisions.txt missing double-scoped set_occupation_law for {rk}")
        if "DHGE_RBF_MIL_ADMIN" not in nc:
            errs.append("[Patch 60] _Occupation_GER_decisions.txt RBF missing DHGE_RBF_MIL_ADMIN cosmetic tag")
        for rk in ("RNR", "RND", "RBF", "RKS", "GGP", "ROS", "RUK", "RMO", "RKA", "RTU", "RUR", "RSB"):
            if f"DHGE_RK_CREATED tag={rk}" not in nc:
                errs.append(f"[Patch 60] _Occupation_GER_decisions.txt missing DHGE_RK_CREATED log for {rk}")
    return errs


# ---------------------------------------------------------------------------
# Patch 61 (v3.0.3): Exclude MBF from Barbarossa & Groza add_to_war loops
#   (00_on_actions.txt & _War_Room_Operations_scripted_effects.txt).
#   Preserves NOT = { tag = RBF }! Runs AFTER Patch 50.
# ---------------------------------------------------------------------------

V303_LOOP_OA_OLD = (
    "\t\t\t\t\t\t\tNOT = { has_cosmetic_tag = VIC }\n"
    "\t\t\t\t\t\t\tNOT = { tag = PBM }\n"
    "\t\t\t\t\t\t\tNOT = { tag = GGP }\n"
    "\t\t\t\t\t\t\tNOT = { tag = RNR }\n"
    "\t\t\t\t\t\t\tNOT = { tag = RND }\n"
    "\t\t\t\t\t\t\tNOT = { tag = RBF }"
)
V303_LOOP_OA_NEW = (
    "\t\t\t\t\t\t\tNOT = { has_cosmetic_tag = VIC }\n"
    "\t\t\t\t\t\t\tNOT = { tag = PBM }\n"
    "\t\t\t\t\t\t\tNOT = { tag = MBF }\n"
    "\t\t\t\t\t\t\tNOT = { tag = GGP }\n"
    "\t\t\t\t\t\t\tNOT = { tag = RNR }\n"
    "\t\t\t\t\t\t\tNOT = { tag = RND }\n"
    "\t\t\t\t\t\t\tNOT = { tag = RBF }"
)
V303_LOOP_WR_PAIRS = (
    (
        "\t\t\t\t\tNOT = { has_cosmetic_tag = VIC }\n"
        "\t\t\t\t\tNOT = { tag = PBM }\n"
        "\t\t\t\t\tNOT = { tag = GGP }\n"
        "\t\t\t\t\tNOT = { tag = RNR }\n"
        "\t\t\t\t\tNOT = { tag = RND }\n"
        "\t\t\t\t\tNOT = { tag = RBF }",
        "\t\t\t\t\tNOT = { has_cosmetic_tag = VIC }\n"
        "\t\t\t\t\tNOT = { tag = PBM }\n"
        "\t\t\t\t\tNOT = { tag = MBF }\n"
        "\t\t\t\t\tNOT = { tag = GGP }\n"
        "\t\t\t\t\tNOT = { tag = RNR }\n"
        "\t\t\t\t\tNOT = { tag = RND }\n"
        "\t\t\t\t\tNOT = { tag = RBF }",
    ),
    (
        "\t\t\t\tNOT = { has_cosmetic_tag = VIC }\n"
        "\t\t\t\tNOT = { tag = PBM }\n"
        "\t\t\t\tNOT = { tag = GGP }\n"
        "\t\t\t\tNOT = { tag = RNR }\n"
        "\t\t\t\tNOT = { tag = RND }\n"
        "\t\t\t\tNOT = { tag = RBF }",
        "\t\t\t\tNOT = { has_cosmetic_tag = VIC }\n"
        "\t\t\t\tNOT = { tag = PBM }\n"
        "\t\t\t\tNOT = { tag = MBF }\n"
        "\t\t\t\tNOT = { tag = GGP }\n"
        "\t\t\t\tNOT = { tag = RNR }\n"
        "\t\t\t\tNOT = { tag = RND }\n"
        "\t\t\t\tNOT = { tag = RBF }",
    ),
)


def _patch_v303_mbf_barbarossa_groza_exclusions(out_mod: Path) -> int:
    changed = 0
    oa_fp = out_mod / "common/on_actions/00_on_actions.txt"
    if oa_fp.is_file():
        text, has_bom, nl = _read_text_meta(oa_fp)
        if V303_LOOP_OA_OLD in text:
            new_text = text.replace(V303_LOOP_OA_OLD, V303_LOOP_OA_NEW, 1)
            assert _check_braces_balanced(new_text), "[Patch 61] 00_on_actions.txt brace balance failed"
            _write_text_meta(oa_fp, new_text, force_bom=False, nl=nl)
            changed += 1
        elif has_bom:
            _write_text_meta(oa_fp, text, force_bom=False, nl=nl)
            changed += 1

    wr_fp = out_mod / "common/scripted_effects/_War_Room_Operations_scripted_effects.txt"
    if wr_fp.is_file():
        text, has_bom, nl = _read_text_meta(wr_fp)
        new_text = text
        for old_s, new_s in V303_LOOP_WR_PAIRS:
            if old_s in new_text:
                new_text = new_text.replace(old_s, new_s, 1)
        if new_text != text or has_bom:
            assert _check_braces_balanced(new_text), "[Patch 61] _War_Room_Operations_scripted_effects.txt brace balance failed"
            _write_text_meta(wr_fp, new_text, force_bom=False, nl=nl)
            changed += 1
    return changed


def _verify_v303_mbf_barbarossa_groza_exclusions(out_mod: Path) -> list[str]:
    errs: list[str] = []
    oa_fp = out_mod / "common/on_actions/00_on_actions.txt"
    if oa_fp.is_file():
        text, has_bom, _ = _read_text_meta(oa_fp)
        if has_bom:
            errs.append("[Patch 61] 00_on_actions.txt must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append("[Patch 61] 00_on_actions.txt has unbalanced braces")
        elif V303_LOOP_OA_OLD in text:
            errs.append("[Patch 61] 00_on_actions.txt Barbarossa loop missing NOT = { tag = MBF }")
        elif "NOT = { tag = MBF }" in text and "NOT = { tag = RBF }" not in text:
            errs.append("[Patch 61] 00_on_actions.txt lost NOT = { tag = RBF }")
    wr_fp = out_mod / "common/scripted_effects/_War_Room_Operations_scripted_effects.txt"
    if wr_fp.is_file():
        text, has_bom, _ = _read_text_meta(wr_fp)
        if has_bom:
            errs.append("[Patch 61] _War_Room_Operations_scripted_effects.txt must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append("[Patch 61] _War_Room_Operations_scripted_effects.txt has unbalanced braces")
        else:
            for old_s, _ in V303_LOOP_WR_PAIRS:
                if old_s in text:
                    errs.append("[Patch 61] _War_Room_Operations_scripted_effects.txt loop missing NOT = { tag = MBF }")
                    break
            if text.count("NOT = { tag = MBF }") >= 2 and text.count("NOT = { tag = RBF }") < 2:
                errs.append("[Patch 61] _War_Room_Operations_scripted_effects.txt lost NOT = { tag = RBF }")
    return errs


# ---------------------------------------------------------------------------
# Patch 62 (v3.0.3): events/FIN_events.txt — FIN_Winter_War.12 peace logs +
#   FIN_Continuation_War.1 claims-first, take_state & DHGE_FIN_CONTINUATION_WAR.
#   Preserves Patch 52 verifier tokens (FIN_Lost_Winter_War, DHGE_FIN_cobelligerent).
# ---------------------------------------------------------------------------

V303_FIN_WW12_OLD = (
    "\t\tFIN = {\n"
    "\t\t\tset_country_flag = FIN_Lost_Winter_War\n"
    "\t\t\tclr_country_flag = FIN_Winter_War_Ultimatum\n"
    "\t\t}\n"
    "\t\tset_global_flag = FIN_Lost_Winter_War_Historical\n"
    "\t}\n"
    "\t# A Humiliating Loss\n"
    "\toption = {\n"
    "\t\tname = FIN_Winter_War.12.B\n"
    "\t\ttrigger = {\n"
    "\t\t\tOR = {\n"
    "\t\t\t\tNOT = { controls_state = 146 }\n"
    "\t\t\t\tNOT = { controls_state = 1130 }\n"
    "\t\t\t}\n"
    "\t\t}\n"
    "\t\twhite_peace = FIN\n"
    "\t\tFIN = {\n"
    "\t\t\tclr_country_flag = FIN_Winter_War_Ultimatum\n"
    "\t\t}\n"
    "\t\tset_global_flag = FIN_Won_Winter_War\n"
    "\t}"
)
V303_FIN_WW12_NEW = (
    "\t\tFIN = {\n"
    "\t\t\tset_country_flag = FIN_Lost_Winter_War\n"
    "\t\t\tclr_country_flag = FIN_Winter_War_Ultimatum\n"
    "\t\t}\n"
    "\t\tset_global_flag = FIN_Lost_Winter_War_Historical\n"
    '\t\tlog = "DHGE_FIN_WINTER_WAR_PEACE outcome=bitter_peace date=[GetDateText]"\n'
    "\t}\n"
    "\t# A Humiliating Loss\n"
    "\toption = {\n"
    "\t\tname = FIN_Winter_War.12.B\n"
    "\t\ttrigger = {\n"
    "\t\t\tOR = {\n"
    "\t\t\t\tNOT = { controls_state = 146 }\n"
    "\t\t\t\tNOT = { controls_state = 1130 }\n"
    "\t\t\t}\n"
    "\t\t}\n"
    "\t\twhite_peace = FIN\n"
    "\t\tFIN = {\n"
    "\t\t\tclr_country_flag = FIN_Winter_War_Ultimatum\n"
    "\t\t}\n"
    "\t\tset_global_flag = FIN_Won_Winter_War\n"
    '\t\tlog = "DHGE_FIN_WINTER_WAR_PEACE outcome=fin_hold date=[GetDateText]"\n'
    "\t}"
)
V303_FIN_CW1_OLD = (
    "\ttrigger = {\n"
    "\t\ttag = FIN\n"
    "\t\thas_country_flag = FIN_Lost_Winter_War\n"
    "\t\tOR = {\n"
    "\t\t\tis_in_faction_with = GER\n"
    "\t\t\thas_country_flag = DHGE_FIN_cobelligerent\n"
    "\t\t}\n"
    "\t\tGER = {\n"
    "\t\t\thas_war_with = SOV\n"
    "\t\t}\n"
    "\t}\n\n"
    "\toption = {\n"
    "\t\tname = FIN_Continuation_War.1.A\n"
    "\t\tif = {\n"
    "\t\t\tlimit = {\n"
    "\t\t\t\thas_country_flag = DHGE_FIN_cobelligerent\n"
    "\t\t\t\tNOT = { is_in_faction_with = GER }\n"
    "\t\t\t}\n"
    "\t\t\tdeclare_war_on = {\n"
    "\t\t\t\ttarget = SOV\n"
    "\t\t\t\ttype = take_claimed_state\n"
    "\t\t\t}\n"
    "\t\t}\n"
    "\t\telse = {\n"
    "\t\t\tadd_to_war = {\n"
    "\t\t\t\ttargeted_alliance = GER\n"
    "\t\t\t\tenemy = SOV\n"
    "\t\t\t}\n"
    "\t\t}\n"
    "\t\tevery_state = {\n"
    "\t\t\tlimit = {\n"
    "\t\t\t\tis_owned_by = SOV\n"
    "\t\t\t\tNOT = { is_core_of = FIN }\n"
    "\t\t\t\tOR = {\n"
    "\t\t\t\t\tregion = 263\n"
    "\t\t\t\t\tregion = 459\n"
    "\t\t\t\t}\n"
    "\t\t\t}\n"
    "\t\t\tadd_claim_by = FIN\n"
    "\t\t}\n"
    "\t\thidden_effect = {"
)
V303_FIN_CW1_NEW = (
    "\ttrigger = {\n"
    "\t\ttag = FIN\n"
    "\t\tNOT = { has_war_with = SOV }\n"
    "\t\tNOT = { has_global_flag = DHGE_v303_fin_continuation_war_fired }\n"
    "\t\thas_country_flag = FIN_Lost_Winter_War\n"
    "\t\tOR = {\n"
    "\t\t\tis_in_faction_with = GER\n"
    "\t\t\thas_country_flag = DHGE_FIN_cobelligerent\n"
    "\t\t}\n"
    "\t\tGER = {\n"
    "\t\t\thas_war_with = SOV\n"
    "\t\t}\n"
    "\t}\n\n"
    "\toption = {\n"
    "\t\tname = FIN_Continuation_War.1.A\n"
    "\t\tset_global_flag = DHGE_v303_fin_continuation_war_fired\n"
    "\t\tevery_state = {\n"
    "\t\t\tlimit = {\n"
    "\t\t\t\tis_owned_by = SOV\n"
    "\t\t\t\tNOT = { is_core_of = FIN }\n"
    "\t\t\t\tOR = {\n"
    "\t\t\t\t\tregion = 263\n"
    "\t\t\t\t\tregion = 459\n"
    "\t\t\t\t\tstate = 215\n"
    "\t\t\t\t\tstate = 216\n"
    "\t\t\t\t}\n"
    "\t\t\t}\n"
    "\t\t\tadd_claim_by = FIN\n"
    "\t\t}\n"
    "\t\tif = {\n"
    "\t\t\tlimit = {\n"
    "\t\t\t\thas_country_flag = DHGE_FIN_cobelligerent\n"
    "\t\t\t\tNOT = { is_in_faction_with = GER }\n"
    "\t\t\t}\n"
    "\t\t\tgive_military_access = GER\n"
    "\t\t\tGER = { give_military_access = FIN }\n"
    "\t\t\tif = {\n"
    "\t\t\t\tlimit = { 146 = { is_owned_by = SOV } }\n"
    "\t\t\t\tdeclare_war_on = {\n"
    "\t\t\t\t\ttarget = SOV\n"
    "\t\t\t\t\ttype = take_state\n"
    "\t\t\t\t\tgenerator = { 146 216 }\n"
    "\t\t\t\t}\n"
    "\t\t\t}\n"
    "\t\t\telse = {\n"
    "\t\t\t\tdeclare_war_on = {\n"
    "\t\t\t\t\ttarget = SOV\n"
    "\t\t\t\t\ttype = take_state\n"
    "\t\t\t\t\tgenerator = { 216 215 }\n"
    "\t\t\t\t}\n"
    "\t\t\t}\n"
    '\t\t\tlog = "DHGE_FIN_CONTINUATION_WAR mode=event_separate date=[GetDateText]"\n'
    "\t\t}\n"
    "\t\telse = {\n"
    "\t\t\tadd_to_war = {\n"
    "\t\t\t\ttargeted_alliance = GER\n"
    "\t\t\t\tenemy = SOV\n"
    "\t\t\t}\n"
    '\t\t\tlog = "DHGE_FIN_CONTINUATION_WAR mode=event_faction date=[GetDateText]"\n'
    "\t\t}\n"
    "\t\thidden_effect = {"
)


def _patch_v303_fin_winter_and_continuation_war(out_mod: Path) -> int:
    fp = out_mod / "events/FIN_events.txt"
    if not fp.is_file():
        return 0
    text, has_bom, nl = _read_text_meta(fp)
    new_text = text
    if V303_FIN_WW12_OLD in new_text:
        new_text = new_text.replace(V303_FIN_WW12_OLD, V303_FIN_WW12_NEW, 1)
    if V303_FIN_CW1_OLD in new_text:
        new_text = new_text.replace(V303_FIN_CW1_OLD, V303_FIN_CW1_NEW, 1)
    if new_text == text and not has_bom:
        return 0
    assert _check_braces_balanced(new_text), "[Patch 62] events/FIN_events.txt brace balance failed"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v303_fin_winter_and_continuation_war(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "events/FIN_events.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if has_bom:
        errs.append("[Patch 62] events/FIN_events.txt must not have UTF-8 BOM")
    if not _check_braces_balanced(text):
        errs.append("[Patch 62] events/FIN_events.txt has unbalanced braces")
        return errs
    sp12 = _locate_event_span(text, "FIN_Winter_War.12")
    if sp12 is not None and "FIN_Winter_War.12.B" in text[sp12[0] : sp12[1] + 1]:
        if "DHGE_FIN_WINTER_WAR_PEACE" not in text[sp12[0] : sp12[1] + 1]:
            errs.append("[Patch 62] FIN_Winter_War.12 missing DHGE_FIN_WINTER_WAR_PEACE telemetry")
    sp1 = _locate_event_span(text, "FIN_Continuation_War.1")
    if sp1 is not None:
        blk = _strip_comments(text[sp1[0] : sp1[1] + 1])
        if "FIN_Continuation_War.1.A" in blk:
            if "DHGE_FIN_CONTINUATION_WAR" not in blk or "type = take_state" not in blk:
                errs.append("[Patch 62] FIN_Continuation_War.1 missing take_state / DHGE_FIN_CONTINUATION_WAR")
            elif blk.find("add_claim_by = FIN") > blk.find("declare_war_on"):
                errs.append("[Patch 62] FIN_Continuation_War.1 must add claims before declare_war_on")
    return errs


# ---------------------------------------------------------------------------
# Patch 63 (v3.0.3): events/GER_events.txt — PBM/SLO creation non-belligerency
#   flags & can_decline_call_to_war = yes rules (paths A & B). After Patch 48.
# ---------------------------------------------------------------------------

V303_GER_PBM_SLO_PAIRS = (
    (
        "\t\tset_autonomy = {\n"
        "\t\t\ttarget = PBM\n"
        "\t\t\tautonomous_state = AUTONOMY_Reichsprotectorate\n"
        "\t\t}\n"
        "\t\tPBM = {\n"
        "\t\t\thidden_effect = {\n"
        "\t\t\t\tinherit_technology = CZE\n"
        "\t\t\t\tload_oob = PBM_1939\n"
        "\t\t\t}",
        "\t\tset_autonomy = {\n"
        "\t\t\ttarget = PBM\n"
        "\t\t\tautonomous_state = AUTONOMY_Reichsprotectorate\n"
        "\t\t}\n"
        "\t\tPBM = {\n"
        "\t\t\thidden_effect = {\n"
        "\t\t\t\tset_country_flag = DHGE_nonbelligerent_occ_admin\n"
        "\t\t\t\tset_rule = {\n"
        "\t\t\t\t\tcan_not_declare_war = yes\n"
        "\t\t\t\t\tcan_decline_call_to_war = yes\n"
        "\t\t\t\t}\n"
        "\t\t\t\tinherit_technology = CZE\n"
        "\t\t\t\tload_oob = PBM_1939\n"
        "\t\t\t}",
    ),
    (
        "\t\tset_autonomy = {\n"
        "\t\t\ttarget = SLO\n"
        "\t\t\tautonomous_state = AUTONOMY_Satellite\n"
        "\t\t}\n"
        "\t}",
        "\t\tset_autonomy = {\n"
        "\t\t\ttarget = SLO\n"
        "\t\t\tautonomous_state = AUTONOMY_Satellite\n"
        "\t\t}\n"
        "\t\tSLO = {\n"
        "\t\t\thidden_effect = {\n"
        "\t\t\t\tset_rule = { can_decline_call_to_war = yes }\n"
        "\t\t\t}\n"
        "\t\t}\n"
        "\t}",
    ),
    (
        "\t\tset_autonomy = {\n"
        "\t\t\ttarget = PBM\n"
        "\t\t\tautonomous_state = AUTONOMY_Reichsprotectorate\n"
        "\t\t}\n"
        "\t\thidden_effect = {\n"
        "\t\t\tload_oob = GER_PBM\n"
        "\t\t}",
        "\t\tset_autonomy = {\n"
        "\t\t\ttarget = PBM\n"
        "\t\t\tautonomous_state = AUTONOMY_Reichsprotectorate\n"
        "\t\t}\n"
        "\t\thidden_effect = {\n"
        "\t\t\tPBM = {\n"
        "\t\t\t\tset_country_flag = DHGE_nonbelligerent_occ_admin\n"
        "\t\t\t\tset_rule = {\n"
        "\t\t\t\t\tcan_not_declare_war = yes\n"
        "\t\t\t\t\tcan_decline_call_to_war = yes\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t\tload_oob = GER_PBM\n"
        "\t\t}",
    ),
    (
        "\t\tset_autonomy = {\n"
        "\t\t\ttarget = SLO\n"
        "\t\t\tautonomous_state = AUTONOMY_Satellite\n"
        "\t\t}\n"
        "\t\t# Spoils of War - adjusted for Slovakia",
        "\t\tset_autonomy = {\n"
        "\t\t\ttarget = SLO\n"
        "\t\t\tautonomous_state = AUTONOMY_Satellite\n"
        "\t\t}\n"
        "\t\thidden_effect = {\n"
        "\t\t\tSLO = {\n"
        "\t\t\t\tset_rule = { can_decline_call_to_war = yes }\n"
        "\t\t\t}\n"
        "\t\t}\n"
        "\t\t# Spoils of War - adjusted for Slovakia",
    ),
)


def _patch_v303_ger_pbm_slo_nonbelligerent_rules(out_mod: Path) -> int:
    fp = out_mod / "events/GER_events.txt"
    if not fp.is_file():
        return 0
    text, has_bom, nl = _read_text_meta(fp)
    new_text = text
    for old_s, new_s in V303_GER_PBM_SLO_PAIRS:
        if old_s in new_text:
            new_text = new_text.replace(old_s, new_s, 1)
    if new_text == text and not has_bom:
        return 0
    assert _check_braces_balanced(new_text), "[Patch 63] events/GER_events.txt brace balance failed"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v303_ger_pbm_slo_nonbelligerent_rules(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "events/GER_events.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if has_bom:
        errs.append("[Patch 63] events/GER_events.txt must not have UTF-8 BOM")
    if not _check_braces_balanced(text):
        errs.append("[Patch 63] events/GER_events.txt has unbalanced braces")
        return errs
    for idx, (old_s, _) in enumerate(V303_GER_PBM_SLO_PAIRS, 1):
        if old_s in text:
            errs.append(f"[Patch 63] events/GER_events.txt unpatched PBM/SLO hunk #{idx}")
    return errs
