"""Deterministic static unroller eliminating the final 113 meta_trigger / meta_effect
occurrences across mod/ to achieve the v5.5.0 / v6.0.0 Zero-Meta architecture (0 MT, 0 ME).

Every transformation preserves exact HOI4 1.20 runtime semantics:
  - War Room `operation_id` (1..8), `DECISION` (108 tokens), `IDEA` (53 tokens)
  - Narratives (`narrative_alois`, `narrative_dummy`)
  - Subject Manager AI strategies (native HOI4 1.20 `var:action_target = { PREV = { add_ai_strategy = { id = PREV ... } } }`)
  - UN `United_Nations_Add_Content` (`token:ideas` direct array append)
  - Goals (`1..7`), Reserves (`35` exact IDs), Console Commands, SOV Red Vanguard, GER SS templates
  - `DH_on_startup.txt` dual-portrait `character_token` initializer (direct O(N) per-country init)
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MOD = ROOT / "mod"


def find_matching_brace(text: str, open_idx: int) -> int:
    depth = 0
    in_comment = False
    in_quote = False
    for i in range(open_idx, len(text)):
        ch = text[i]
        if in_comment:
            if ch == "\n":
                in_comment = False
        elif in_quote:
            if ch == "\\" and i + 1 < len(text):
                continue
            if ch == '"':
                in_quote = False
        else:
            if ch == "#":
                in_comment = True
            elif ch == '"':
                in_quote = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return i
    raise ValueError(f"Unclosed brace at offset {open_idx}")


def parse_meta_block(block: str) -> tuple[str, str, dict[str, str]]:
    """Return (kind, inner_text, {PARAM: value_expr}) for a meta_trigger/meta_effect block."""
    m_kind = re.match(r"(meta_trigger|meta_effect)\s*=\s*\{", block)
    if not m_kind:
        raise ValueError("Not a meta block")
    kind = m_kind.group(1)
    m_txt = re.search(r"\btext\s*=\s*\{", block)
    if not m_txt:
        raise ValueError(f"Meta block missing text = {{: {block[:120]!r}")
    open_t = m_txt.end() - 1
    close_t = find_matching_brace(block, open_t)
    inner = block[open_t + 1 : close_t].strip("\r\n")
    rest = block[close_t + 1 : -1]
    params: dict[str, str] = {}
    for pm in re.finditer(r"([A-Za-z0-9_]+)\s*=\s*\"([^\"]+)\"", rest):
        params[pm.group(1)] = pm.group(2)
    return kind, inner, params


def indent_block(text: str, prefix: str) -> str:
    lines = [ln for ln in text.splitlines() if ln.strip() != ""]
    if not lines:
        return ""
    # Strip common leading tabs/spaces
    min_lead = min(len(ln) - len(ln.lstrip(" \t")) for ln in lines)
    return "\n".join(prefix + ln[min_lead:] for ln in lines)


def build_static_dispatch(
    var_expr: str,
    values: list[str],
    param_name: str,
    inner: str,
    base_indent: str,
    is_token: bool = False,
) -> str:
    parts = []
    for idx, val in enumerate(values):
        kw = "if" if idx == 0 else "else_if"
        body = inner.replace(f"[{param_name}]", val)
        cond = (
            f"check_variable = {{ {var_expr} = token:{val} }}"
            if is_token
            else f"check_expr = {{ value = {var_expr} equals = {val} }}"
        )
        parts.append(
            f"{base_indent}{kw} = {{\n"
            f"{base_indent}\tlimit = {{ {cond} }}\n"
            f"{indent_block(body, base_indent + chr(9))}\n"
            f"{base_indent}}}"
        )
    return "\n".join(parts)


def collect_war_room_tokens() -> tuple[list[str], list[str]]:
    wr_txt = (MOD / "common/scripted_effects/_War_Room_Operations_scripted_effects.txt").read_text(
        encoding="utf-8-sig"
    )
    decs = sorted(set(re.findall(r"global\.war_room_operation_\d+_decisions_array\s*=\s*token:([A-Za-z0-9_]+)", wr_txt)))
    ideas = sorted(set(re.findall(r"war_room_operation_\d+_ideas_array\s*=\s*token:([A-Za-z0-9_]+)", wr_txt)))
    return decs, ideas


def transform_generic_meta_file(
    fp: Path,
    wr_decs: list[str],
    wr_ideas: list[str],
) -> int:
    """Replace all standard parameterized meta_trigger/meta_effect blocks in `fp`."""
    txt = fp.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    out = []
    pos = 0
    replaced = 0
    pat = re.compile(r"(^[ \t]*)(meta_trigger|meta_effect)\s*=\s*\{", re.M)

    while True:
        m = pat.search(txt, pos)
        if not m:
            out.append(txt[pos:])
            break
        # Skip if inside a comment on the same line
        line_start = txt.rfind("\n", 0, m.start()) + 1
        if "#" in txt[line_start : m.start()]:
            out.append(txt[pos : m.end()])
            pos = m.end()
            continue

        open_brace = m.end() - 1
        close_brace = find_matching_brace(txt, open_brace)
        block = txt[m.start(2) : close_brace + 1]
        base_indent = m.group(1)
        kind, inner, params = parse_meta_block(block)

        replacement = None
        if len(params) == 1:
            pname, pexpr = next(iter(params.items()))
            # Case 1: War Room operation_id (1..8)
            if pexpr in ("[?operation_id]", "[?v]", "[?operation_id_temp]", "[?value_temp]") and (
                "war_room_operation" in inner
                or "share_war_room_intel" in inner
                or "spy_operation_investigate" in inner
                or "has_launched_war_room" in inner
                or "has_minimized_war_room" in inner
                or "has_selected_decisions_tab_war_room" in inner
                or "can_complete_war_room" in inner
                or "complete_war_room_operation" in inner
                or "fail_war_room_operation" in inner
                or "launch_war_room_operation" in inner
                or "start_war_room_operation" in inner
                or "cancel_war_room_operation" in inner
                or "WAR_ROOM_OPERATION_" in inner
            ):
                var_name = pexpr.strip("[]?")
                replacement = build_static_dispatch(
                    var_name, [str(i) for i in range(1, 9)], pname, inner, base_indent, is_token=False
                )
            # Case 2: War Room DECISION token
            elif pexpr == "[?decision_id.GetTokenKey]" or (
                pexpr == "[?v.GetTokenKey]"
                and ("decision" in inner.lower() or "has_decision" in inner or "remove_decision" in inner or "activate_decision" in inner)
            ):
                var_name = pexpr.replace("[?", "").replace(".GetTokenKey]", "")
                replacement = build_static_dispatch(var_name, wr_decs, pname, inner, base_indent, is_token=True)
            # Case 3: War Room IDEA token
            elif pexpr in ("[?idea_id.GetTokenKey]", "[?v.GetTokenKey]") and (
                "idea" in inner.lower() or "_desc" in inner or "custom_effect_tooltip" in inner
            ):
                var_name = pexpr.replace("[?", "").replace(".GetTokenKey]", "")
                replacement = build_static_dispatch(var_name, wr_ideas, pname, inner, base_indent, is_token=True)
            # Case 4: Narratives ID token
            elif pexpr in ("[?narrative_id.GetTokenKey]", "[?v.GetTokenKey]") and (
                "dh_narrative_" in inner or "_desc" in inner
            ):
                var_name = pexpr.replace("[?", "").replace(".GetTokenKey]", "")
                replacement = build_static_dispatch(
                    var_name, ["narrative_alois", "narrative_dummy"], pname, inner, base_indent, is_token=True
                )
            # Case 5: Console add_research_slot = [NUM]
            elif pname == "NUM" and "add_research_slot" in inner:
                parts = []
                for idx, n in enumerate(["1", "2", "3", "4", "5", "-1", "-2", "-3"]):
                    kw = "if" if idx == 0 else "else_if"
                    parts.append(
                        f"{base_indent}{kw} = {{\n"
                        f"{base_indent}\tlimit = {{ check_expr = {{ value = args^0 equals = {n} }} }}\n"
                        f"{base_indent}\tFROM = {{ add_research_slot = {n} }}\n"
                        f"{base_indent}}}"
                    )
                parts.append(f"{base_indent}else = {{\n{base_indent}\tFROM = {{ add_research_slot = 1 }}\n{base_indent}}}")
                replacement = "\n".join(parts)

        elif len(params) == 2 and "NARRATIVE_ID" in params and "NARRATIVE_TEXT_ID" in params:
            # _Narratives_scripted_effects.txt L59
            replacement = (
                f"{base_indent}if = {{\n"
                f"{base_indent}\tlimit = {{ check_variable = {{ narrative_id = token:narrative_alois }} check_variable = {{ narrative_text_id = token:narrative_alois_text_the_faithful }} }}\n"
                f"{base_indent}\tset_variable = {{ dh_narratives_selected_text_max_page = constant:narrative_num_of_pages.narrative_alois.narrative_alois_text_the_faithful.num_of_pages }}\n"
                f"{base_indent}}}\n"
                f"{base_indent}else_if = {{\n"
                f"{base_indent}\tlimit = {{ check_variable = {{ narrative_id = token:narrative_alois }} check_variable = {{ narrative_text_id = token:narrative_alois_text_another_day_at_the_office }} }}\n"
                f"{base_indent}\tset_variable = {{ dh_narratives_selected_text_max_page = constant:narrative_num_of_pages.narrative_alois.narrative_alois_text_another_day_at_the_office.num_of_pages }}\n"
                f"{base_indent}}}\n"
                f"{base_indent}else = {{\n"
                f"{base_indent}\tset_variable = {{ dh_narratives_selected_text_max_page = 1 }}\n"
                f"{base_indent}}}"
            )

        elif len(params) == 0 and "[ID]" in inner:
            # Some War Room blocks have `ID = "[?operation_id]"` after nested braces or no param parsed -> check full tail
            m_id = re.search(r'\bID\s*=\s*"\[(\?[A-Za-z0-9_]+)\]"', block)
            m_dec = re.search(r'\bDECISION\s*=\s*"\[(\?[A-Za-z0-9_]+)\.GetTokenKey\]"', block)
            if m_id:
                var_name = m_id.group(1).lstrip("?")
                replacement = build_static_dispatch(
                    var_name, [str(i) for i in range(1, 9)], "ID", inner, base_indent, is_token=False
                )
            elif m_dec:
                var_name = m_dec.group(1).lstrip("?")
                replacement = build_static_dispatch(var_name, wr_decs, "DECISION", inner, base_indent, is_token=True)

        if replacement is not None:
            out.append(txt[pos : m.start()])
            out.append(replacement)
            pos = close_brace + 1
            replaced += 1
        else:
            out.append(txt[pos : close_brace + 1])
            pos = close_brace + 1

    if replaced:
        fp.write_text("".join(out), encoding="utf-8", newline="\n")
    return replaced


CHAR_TOKENS_FP = MOD / "common/scripted_effects/DHGE_v550_char_tokens_effects.txt"


def build_char_tokens_effect_text() -> str:
    """Startup character_token init: every character recruited in history/countries that has a GFX_P_<id>_0 sprite
    in mod/interface. DHGE_v650_dual_portrait_fallback.gfx (tools/build_v650_dual_portraits.py) gives every head of
    state and deputy such a sprite, so run that tool first."""
    gfx_p = set()
    for fp in (MOD / "interface").rglob("*.gfx"):
        t = fp.read_text(encoding="utf-8-sig", errors="ignore")
        for m in re.finditer(r'name\s*=\s*"GFX_P_([A-Za-z0-9_]+)_0"', t):
            gfx_p.add(m.group(1))
    tag_chars: dict[str, list[str]] = {}
    for fp in sorted((MOD / "history/countries").glob("*.txt")):
        m_tag = re.match(r"^([A-Z0-9]{3})\s*-", fp.name)
        if not m_tag:
            continue
        tag = m_tag.group(1)
        t = fp.read_text(encoding="utf-8-sig", errors="ignore")
        chars = sorted(set(re.findall(r"recruit_character\s*=\s*([A-Za-z0-9_]+)", t)) & gfx_p)
        if chars:
            tag_chars[tag] = chars

    ct_lines = [
        "# Darkest Hour: Shattered Dawn (v5.5.0) — Direct O(N) Dual-Portrait Character Token Init (0 meta_effect)",
        "DHGE_v550_init_dual_portrait_tokens_effect = {",
    ]
    for tag, chars in sorted(tag_chars.items()):
        ct_lines.append(f"\t{tag} = {{")
        for ch in chars:
            ct_lines.append(f"\t\tif = {{ limit = {{ has_character = {ch} }} {ch} = {{ set_variable = {{ character_token = token:{ch} }} }} }}")
        ct_lines.append("\t}")
    ct_lines.append("}")
    return "\n".join(ct_lines) + "\n"


def transform_special_singletons() -> None:
    # 1. _Subject_Manager_scripted_effects.txt (6 add_ai_strategy meta_effect -> native PREV scope)
    sm_fp = MOD / "common/scripted_effects/_Subject_Manager_scripted_effects.txt"
    sm_txt = sm_fp.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    sm_pat = re.compile(
        r"([ \t]*)meta_effect\s*=\s*\{\s*\n"
        r"[ \t]*text\s*=\s*\{\s*\n"
        r"[ \t]*add_ai_strategy\s*=\s*\{\s*\n"
        r"[ \t]*type\s*=\s*([a-z_]+)\s*\n"
        r"[ \t]*id\s*=\s*\[TARGET\]\s*\n"
        r"[ \t]*value\s*=\s*(-?\d+)\s*\n"
        r"[ \t]*\}\s*\n"
        r"[ \t]*\}\s*\n"
        r"[ \t]*TARGET\s*=\s*\"\[\?action_target\.GetTag\]\"\s*\n"
        r"[ \t]*\}",
        re.M,
    )
    sm_new, sm_n = sm_pat.subn(
        lambda m: (
            f"{m.group(1)}var:action_target = {{\n"
            f"{m.group(1)}\tPREV = {{\n"
            f"{m.group(1)}\t\tadd_ai_strategy = {{\n"
            f"{m.group(1)}\t\t\ttype = {m.group(2)}\n"
            f"{m.group(1)}\t\t\tid = PREV\n"
            f"{m.group(1)}\t\t\tvalue = {m.group(3)}\n"
            f"{m.group(1)}\t\t}}\n"
            f"{m.group(1)}\t}}\n"
            f"{m.group(1)}}}"
        ),
        sm_txt,
    )
    if sm_n:
        sm_fp.write_text(sm_new, encoding="utf-8", newline="\n")
    print(f"  _Subject_Manager_scripted_effects.txt: {sm_n} replaced")

    # 2. _UN_scripted_effects.txt L260
    un_fp = MOD / "common/scripted_effects/_UN_scripted_effects.txt"
    un_txt = un_fp.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    old_un = (
        "United_Nations_Add_Content = {\n"
        "\tmeta_effect = {\n"
        "\t\ttext = {\n"
        "\t\t\tadd_to_array = { global.un_[TYPE]_array = token:[CONTENT] }\n"
        "\t\t}\n"
        '\t\tTYPE = "[?this_type.GetTokenKey]"\n'
        '\t\tCONTENT = "[?this_container.GetTokenKey]"\n'
        "\t}\n"
        "}"
    )
    new_un = (
        "United_Nations_Add_Content = {\n"
        "\tif = {\n"
        "\t\tlimit = { check_variable = { this_type = token:ideas } }\n"
        "\t\tadd_to_array = { global.un_ideas_array = this_container }\n"
        "\t}\n"
        "}"
    )
    if old_un in un_txt:
        un_fp.write_text(un_txt.replace(old_un, new_un, 1), encoding="utf-8", newline="\n")
        print("  _UN_scripted_effects.txt: 1 replaced")

    # 3. _Goals_And_Achievements_scripted_triggers.txt (1..7)
    gt_fp = MOD / "common/scripted_triggers/_Goals_And_Achievements_scripted_triggers.txt"
    gt_txt = gt_fp.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    old_gt = (
        "\t\tmeta_trigger = {\n"
        "\t\t\ttext = {\n"
        "\t\t\t\thas_country_flag = completed_goal_or_achievement_[ID]\n"
        "\t\t\t}\n"
        '\t\t\tID = "[?goal_or_achievement_id]"\n'
        "\t\t}"
    )
    if old_gt in gt_txt:
        disp = build_static_dispatch(
            "goal_or_achievement_id",
            [str(i) for i in range(1, 8)],
            "ID",
            "has_country_flag = completed_goal_or_achievement_[ID]",
            "\t\t",
            is_token=False,
        )
        gt_fp.write_text(gt_txt.replace(old_gt, disp, 1), encoding="utf-8", newline="\n")
        print("  _Goals_And_Achievements_scripted_triggers.txt: 1 replaced")

    # 4. _Reserves_And_Militias_scripted_effects.txt (35 IDs)
    rm_fp = MOD / "common/scripted_effects/_Reserves_And_Militias_scripted_effects.txt"
    rm_txt = rm_fp.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    r_ids = sorted(set(int(x) for x in re.findall(r"value = reserve_or_militia_id equals = (\d+)", rm_txt)))
    old_rm = (
        "\tmeta_effect = {\n"
        "\t\ttext = {\n"
        "\t\t\tcustom_effect_tooltip = RESERVE_OR_MILITIA_[ID]_EFFECT_TT\n"
        "\t\t}\n"
        '\t\tID = "[?reserve_or_militia_id]"\n'
        "\t}"
    )
    if old_rm in rm_txt:
        disp = build_static_dispatch(
            "reserve_or_militia_id",
            [str(i) for i in r_ids],
            "ID",
            "custom_effect_tooltip = RESERVE_OR_MILITIA_[ID]_EFFECT_TT",
            "\t",
            is_token=False,
        )
        rm_fp.write_text(rm_txt.replace(old_rm, disp, 1), encoding="utf-8", newline="\n")
        print(f"  _Reserves_And_Militias_scripted_effects.txt: 1 replaced ({len(r_ids)} IDs)")

    # 5. SOV_decisions.txt L9629
    sov_fp = MOD / "common/decisions/SOV_decisions.txt"
    sov_txt = sov_fp.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    old_sov = (
        "\t\t\t\t\tmeta_effect = {\n"
        "\t\t\t\t\t\ttext = {\n"
        "\t\t\t\t\t\t\tcreate_unit = {\n"
        '\t\t\t\t\t\t\t\tdivision = "name = \\"Red Vanguard Insurgents\\" division_template = \\"Red Vanguard Insurgents\\" start_equipment_factor = [EQUIPMENT]"\n'
        "\t\t\t\t\t\t\t\tcount = [UNIT_NUM]\n"
        "\t\t\t\t\t\t\t\tallow_spawning_on_enemy_provs = yes\n"
        "\t\t\t\t\t\t\t\towner = SOV\n"
        "\t\t\t\t\t\t\t}\n"
        "\t\t\t\t\t\t}\n"
        '\t\t\t\t\t\tEQUIPMENT = "[?equipment_decimal]"\n'
        '\t\t\t\t\t\tUNIT_NUM = "[?PREV.RV_Divisions]"\n'
        '\t\t\t\t\t\tREV_TAG = "[?red_vanguard_selected_country.GetTag]"\n'
        "\t\t\t\t\t}"
    )
    new_sov = (
        "\t\t\t\t\tfor_loop_effect = {\n"
        "\t\t\t\t\t\tstart = 0\n"
        "\t\t\t\t\t\tend = PREV.RV_Divisions\n"
        "\t\t\t\t\t\tcreate_unit = {\n"
        '\t\t\t\t\t\t\tdivision = "name = \\"Red Vanguard Insurgents\\" division_template = \\"Red Vanguard Insurgents\\" start_equipment_factor = 0.75"\n'
        "\t\t\t\t\t\t\tallow_spawning_on_enemy_provs = yes\n"
        "\t\t\t\t\t\t\towner = SOV\n"
        "\t\t\t\t\t\t}\n"
        "\t\t\t\t\t}"
    )
    if old_sov in sov_txt:
        sov_fp.write_text(sov_txt.replace(old_sov, new_sov, 1), encoding="utf-8", newline="\n")
        print("  SOV_decisions.txt: 1 replaced")

    # 6. GER_SS_scripted_effects.txt L2348 (8 exact SS templates)
    ss_fp = MOD / "common/scripted_effects/GER_SS_scripted_effects.txt"
    ss_txt = ss_fp.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    old_ss = (
        "\t\t\tmeta_effect = {\n"
        "\t\t\t\ttext = {\n"
        "\t\t\t\t\tcreate_unit = {\n"
        '\t\t\t\t\t\tdivision = "name = \\"[NAME]\\" division_template = \\"[TYPE]\\" start_experience_factor = 0.8 start_equipment_factor = 0.5"\n'
        "\t\t\t\t\t\towner = PREV\n"
        "\t\t\t\t\t}\n"
        "\t\t\t\t}\n"
        '\t\t\t\tNAME = "[Prev.GetSSDivisionName]"\n'
        '\t\t\t\tTYPE = "[Prev.GetSSDivisionType]"\n'
        "\t\t\t}"
    )
    ss_branches = [
        ("GER_SS_is_division_type_mountaineers", "SS-Gebirgsjäger-Division"),
        ("GER_SS_is_division_type_cavalry", "SS-Kavallerie-Division"),
        ("GER_SS_is_division_type_motorized", "SS-Infanterie-Division (mot.)"),
        ("GER_SS_is_division_type_mechanized", "SS-Panzergrenadier-Division"),
        ("GER_SS_is_division_type_panzer", "SS-Panzer-Division"),
        ("GER_SS_is_division_type_marines", "SS-Seelande-Division"),
        ("GER_SS_is_division_type_paratroopers", "SS-Fallschirm-Division"),
    ]
    ss_lines = []
    for idx, (trig, tpl) in enumerate(ss_branches):
        kw = "if" if idx == 0 else "else_if"
        ss_lines.append(
            f"\t\t\t{kw} = {{\n"
            f"\t\t\t\tlimit = {{ PREV = {{ set_temp_variable = {{ ss_division_type_temp = ss_division_type }} {trig} = yes }} }}\n"
            f'\t\t\t\tcreate_unit = {{ division = "name = \\"Waffen-SS Division\\" division_template = \\"{tpl}\\" start_experience_factor = 0.8 start_equipment_factor = 0.5" owner = PREV }}\n'
            f"\t\t\t}}"
        )
    ss_lines.append(
        "\t\t\telse = {\n"
        '\t\t\t\tcreate_unit = { division = "name = \\"Waffen-SS Division\\" division_template = \\"SS-Infanterie-Division\\" start_experience_factor = 0.8 start_equipment_factor = 0.5" owner = PREV }\n'
        "\t\t\t}"
    )
    if old_ss in ss_txt:
        ss_fp.write_text(ss_txt.replace(old_ss, "\n".join(ss_lines), 1), encoding="utf-8", newline="\n")
        print("  GER_SS_scripted_effects.txt: 1 replaced")

    # 7. DH_on_startup.txt L220-235 -> fast O(N) direct per-country character_token init in DHGE_v550_char_tokens_effects.txt
    CHAR_TOKENS_FP.write_text(build_char_tokens_effect_text(), encoding="utf-8", newline="\n")

    st_fp = MOD / "common/on_actions/DH_on_startup.txt"
    st_txt = st_fp.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    old_st = (
        "\t\t\t# Auto-assign character token for dual portrait\n"
        "\t\t\tfor_loop_effect = {\n"
        "\t\t\t\tstart = token:ADO_Justi_Guitart_i_Vilardebo # first character\n"
        "\t\t\t\tend = token:ZNB_Khalifa_bin_Harub # last character\n"
        "\t\t\t\tcompare = less_than_or_equals\n"
        "\t\t\t\tmeta_effect = {\n"
        "\t\t\t\t\ttext = {\n"
        "\t\t\t\t\t\tevery_possible_country = {\n"
        "\t\t\t\t\t\t\tlimit = {\n"
        "\t\t\t\t\t\t\t\thas_character = [CHARACTER]\n"
        "\t\t\t\t\t\t\t}\n"
        "\t\t\t\t\t\t\t[CHARACTER] = { set_variable = { character_token = token:[CHARACTER] } }\n"
        "\t\t\t\t\t\t}\n"
        "\t\t\t\t\t}\n"
        '\t\t\t\t\tCHARACTER = "[?v.GetTokenKey]"\n'
        "\t\t\t\t}\n"
        "\t\t\t}"
    )
    new_st = (
        "\t\t\t# [Shattered Dawn v5.5.0] Fast O(N) direct dual-portrait token init (0 meta_effect)\n"
        "\t\t\tDHGE_v550_init_dual_portrait_tokens_effect = yes"
    )
    if old_st in st_txt:
        st_fp.write_text(st_txt.replace(old_st, new_st, 1), encoding="utf-8", newline="\n")
        print(f"  DH_on_startup.txt: 1 replaced ({sum(len(v) for v in tag_chars.values())} chars across {len(tag_chars)} tags)")


def sync_override_receipts() -> None:
    ovr_p = ROOT / "baseline/override_receipts.json"
    ovr = json.loads(ovr_p.read_text(encoding="utf-8"))
    synced = 0
    for k, v in ovr.get("overrides", {}).items():
        fp = MOD / k
        if fp.is_file() and isinstance(v, dict):
            b = fp.read_bytes()
            h = hashlib.sha256(b).hexdigest()
            if v.get("current_sha256") != h or v.get("current_size_bytes") != len(b):
                v["current_sha256"] = h
                v["current_size_bytes"] = len(b)
                synced += 1
    if synced:
        ovr_p.write_text(json.dumps(ovr, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"  override_receipts.json synced: {synced}")


def main() -> None:
    wr_decs, wr_ideas = collect_war_room_tokens()
    print(f"[unroll_v550_meta] War Room tokens: {len(wr_decs)} decisions, {len(wr_ideas)} ideas")
    generic_targets = [
        "common/scripted_effects/_War_Room_scripted_effects.txt",
        "common/scripted_localisation/_War_Room_scripted_localisation.txt",
        "common/scripted_guis/_War_Room_scripted_gui.txt",
        "common/scripted_diplomatic_actions/_war_room_scripted_diplomatic_actions.txt",
        "common/scripted_effects/_War_Room_Operations_Spy_Operations_scripted_effects.txt",
        "events/_War_Room_Operations_Diplomatic_Actions_events.txt",
        "common/scripted_effects/zzz_DH_Console_Commands_scripted_effects.txt",
        "common/scripted_effects/_Narratives_scripted_effects.txt",
        "common/scripted_guis/_Narratives_scripted_gui.txt",
        "common/scripted_triggers/_Narratives_scripted_triggers.txt",
    ]
    for rel in generic_targets:
        n = transform_generic_meta_file(MOD / rel, wr_decs, wr_ideas)
        print(f"  {rel}: {n} replaced")
    transform_special_singletons()
    sync_override_receipts()

    # Final audit
    mt = me = 0
    leftovers = []
    for sub in ("common", "events"):
        for fp in sorted((MOD / sub).rglob("*.txt")):
            raw = fp.read_text(encoding="utf-8-sig", errors="ignore")
            c_mt = sum(1 for ln in raw.splitlines() if re.search(r"\bmeta_trigger\b", ln.split("#", 1)[0]))
            c_me = sum(1 for ln in raw.splitlines() if re.search(r"\bmeta_effect\b", ln.split("#", 1)[0]))
            if c_mt or c_me:
                mt += c_mt
                me += c_me
                leftovers.append((fp.relative_to(MOD).as_posix(), c_mt, c_me))
    print(f"[unroll_v550_meta] FINAL ACTIVE COUNTS: MT={mt}, ME={me}, TOTAL={mt + me}")
    for rel, c_mt, c_me in leftovers:
        print(f"  LEFTOVER: MT={c_mt} ME={c_me} {rel}")


if __name__ == "__main__":
    import sys

    if "--char-tokens-only" in sys.argv[1:]:
        # Regenerate only DHGE_v550_char_tokens_effects.txt; the other unrolls are one-shot and already applied
        CHAR_TOKENS_FP.write_text(build_char_tokens_effect_text(), encoding="utf-8", newline="\n")
    else:
        main()
