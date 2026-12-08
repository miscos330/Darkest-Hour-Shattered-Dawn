"""Domain base-patch module: puppet_unification (Shattered Dawn v4.1.0 Global Puppet De-Confliction).

Patches 87-91 harmonize legacy base Darkest Hour puppet/occupation decisions & events with the
unified data-driven global puppet engine (`tools/puppet_registry.json`), preventing dynamic tag
collisions (AZH/BMJ/PHJ/ROA/HLS/EGL/PKWN), duplicate decision buttons, and D01..D50 slot exhaustion.

All patches inject `allowed = { always = no }` or non-destructive trigger guards so every existing
verifier marker from Patches 1..86 remains intact, and every patch is strictly idempotent under
both full builds and `--preserve-base` incremental builds.
"""

from __future__ import annotations

import re
from pathlib import Path

from ._common import _check_braces_balanced, _patch_named_block, _read_text_meta, _write_text_meta

# Patch 87: Disable 7 still-active colliding vanilla DH JAP puppet decisions
_P87_MARKER = "# [v4.1.0 Patch 87] superseded by unified global puppet registry"
_P87_IDS = (
    "JAP_Azad_Hind",
    "JAP_State_of_Burma",
    "JAP_A_Collaborationist_Malaya",
    "JAP_Execute_Operation_Meigo",
    "JAP_Republic_of_Indonesia",
    "JAP_Second_Philippine_Republic",
    "JAP_Reinstate_the_Kingdom_of_Hawaii",
)

# Patch 88: Disable 12 duplicate vanilla DH GER RK formation decisions (keep GER_Expand_Moskowien_to_Urals)
_P88_MARKER = "# [v4.1.0 Patch 88] superseded by unified global puppet registry"
_P88_IDS = (
    "GER_Form_RK_Norwegen",
    "GER_Form_RK_Niederlande",
    "GER_Form_RK_Belgien_Nordfrankreich",
    "GER_Form_RK_Schweden",
    "GER_Form_the_Generalgouvernement",
    "GER_Form_RK_Ostland",
    "GER_Form_RK_Ukraine",
    "GER_Form_RK_Moskowien",
    "GER_Form_RK_Kaukasien",
    "GER_Form_RK_Turkestan",
    "GER_Form_RK_Ural",
    "GER_Form_RK_Sibirien",
)

# Patch 89: Disable colliding GER Lokot (ROA), ITA (MNT/TUN/EGY), USA (GUY); harmonize ENG Cyrenaica & UN trizone
_P89_MARKER = "# [v4.1.0 Patch 89] harmonized with unified global puppet registry"
_P89_DISABLE_MAP = {
    "common/decisions/GER_decisions.txt": ("GER_Form_Lokot_Autonomy",),
    "common/decisions/ITA_decisions.txt": (
        "ITA_Create_the_Governorate_of_Montenegro",
        "ITA_Establish_the_Crown_of_Tunisia",
        "ITA_Establish_the_Crown_of_Egypt",
    ),
    "common/decisions/USA_decisions.txt": ("USA_Insular_Government_of_Guyana",),
}

# Patch 90: Guard base dynamic-country events so static puppets take priority
_P90_ITA_MARKER = "# [v4.1.0 Patch 90] skip dynamic HLS when static IGR/RBL exists"
_P90_ENG_MARKER = "# [v4.1.0 Patch 90] skip dynamic EGL when static RBR exists"
_P90_SOV_MARKER = "# [v4.1.0 Patch 90] prefer static POL/KUR/AZS before dynamic tags"

# Patch 91: Tag Allied/UN decolonization with DHGE_colony_freed_by_allies
_P91_MARKER = "# [v4.1.0 Patch 91] mark decolonized tags as freed"
_P92_MARKER = "# [v4.2.0 Patch 92] guard AI Medium Tank Division spawn with Light/Inf fallback"
_P93_MARKER = "# [v4.2.0 Patch 93] wire Art-Batch B portrait for KOR_Song_Jin_woo"
_P93_SMALL_MARKER = "# [v4.3.0 Patch 93b] wire Art-Batch D-1 small card for KOR_Song_Jin_woo"
_P94_MARKER = "# [v4.2.0 Patch 94] recruit Art-Batch B historical characters"
_P95_MARKER = "# [v4.3.0 Patch 95] wire Art-Batch D-1 cabinet small portraits"
_P96_MARKER = "# [v4.3.0 Patch 96] keep VIC neutral & non-empty in GER_Fall_Anton"
_P97_MARKER = "# [v4.4.0 Patch 97] wire Art-Batch C-1 civilian large portrait for GER_Hjalmar_Schacht"
_P98_MARKER = "# [v4.4.0 Patch 98] wire Art-Batch C-2 civilian large portrait for ENG_Ernest_Bevin"
_P99_MARKER = "# [v4.4.0 Patch 99] wire Art-Batch C-3 civilian large portraits for ITA_Dino_Grandi & JAP_Ugaki_Kazushige"

_P94_RECRUIT_MAP: dict[str, tuple[str, ...]] = {
    "history/countries/LEB - Lebanon.txt": (
        "DHGE_v420_LEB_Henri_Ponsot",
        "DHGE_v420_LEB_Damien_de_Martel",
        "DHGE_v420_LEB_Charles_Debbas",
    ),
    "history/countries/DJI - Djibouti.txt": (
        "DHGE_v420_DJI_Chapon_Baissac",
    ),
    "history/countries/ALB - Albania.txt": (
        "DHGE_v420_ALB_Rexhep_Mitrovica",
        "DHGE_v420_ALB_Mustafa_Merlika_Kruja",
        "DHGE_v420_ALB_Ibrahim_Bicakciu",
    ),
    "history/countries/BLR - Belarus.txt": (
        "DHGE_v420_BLR_Wilhelm_Kube",
    ),
}


def _inject_allowed_always_no(blk: str, marker: str) -> str:
    if marker in blk:
        return blk
    # If block already has allowed = { ... }, disable inside it; otherwise insert right after header line
    m_al = re.search(r"(?m)^\t\tallowed\s*=\s*\{", blk)
    if m_al:
        p = m_al.end()
        return blk[:p] + f"\n\t\t\t{marker}\n\t\t\talways = no" + blk[p:]
    nl_pos = blk.find("\n")
    if nl_pos == -1:
        return blk
    return blk[: nl_pos + 1] + f"\t\tallowed = {{ always = no }} {marker}\n" + blk[nl_pos + 1 :]


def _patch_disable_decision_list(out_mod: Path, rel: str, ids: tuple[str, ...], marker: str, label: str) -> int:
    fp = out_mod / rel
    if not fp.is_file():
        return 0
    text, _, nl = _read_text_meta(fp)
    new_text = text
    for did in ids:
        new_text = _patch_named_block(
            new_text,
            rf"^\t{re.escape(did)}\s*=\s*\{{",
            lambda blk, mk=marker: _inject_allowed_always_no(blk, mk),
        )
    if new_text == text:
        return 0
    assert _check_braces_balanced(new_text), f"[{label}] {rel} unbalanced braces"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_disable_decision_list(out_mod: Path, rel: str, ids: tuple[str, ...], marker: str, label: str) -> list[str]:
    fp = out_mod / rel
    if not fp.is_file():
        return []
    text, _, _ = _read_text_meta(fp)
    errs: list[str] = []
    for did in ids:
        m = re.search(rf"(?m)^\t{re.escape(did)}\s*=\s*\{{", text)
        if not m:
            continue
        seg = text[m.start() : m.start() + 800]
        if marker not in seg:
            errs.append(f"[{label}] {rel}: decision '{did}' missing disable marker")
    return errs


def _patch_v410_harmonize_eng_un(out_mod: Path) -> int:
    changed = 0
    # ENG_Emirate_of_Cyrenaica: set DHGE_colony_freed_by_allies on LBA
    eng_fp = out_mod / "common/decisions/ENG_decisions.txt"
    if eng_fp.is_file():
        txt, _, nl = _read_text_meta(eng_fp)
        def _tag_cyr(blk: str) -> str:
            if _P89_MARKER in blk:
                return blk
            return blk.replace(
                "complete_effect = {",
                f"complete_effect = {{\n\t\t\t{_P89_MARKER}\n\t\t\tLBA = {{ set_country_flag = DHGE_colony_freed_by_allies }}",
                1,
            )
        nt = _patch_named_block(txt, r"^\tENG_Emirate_of_Cyrenaica\s*=\s*\{", _tag_cyr)
        if nt != txt:
            assert _check_braces_balanced(nt), "[Patch 89] ENG_decisions.txt unbalanced braces"
            _write_text_meta(eng_fp, nt, force_bom=False, nl=nl)
            changed += 1

    # UN_Merge_the_Occupation_Zones: share DHGE_german_trizone_merged global flag
    un_fp = out_mod / "common/decisions/_UN_decisions.txt"
    if un_fp.is_file():
        txt, _, nl = _read_text_meta(un_fp)
        def _guard_un(blk: str) -> str:
            if "DHGE_german_trizone_merged" in blk:
                return blk
            b2 = blk.replace(
                "available = {",
                f"available = {{\n\t\t\t{_P89_MARKER}\n\t\t\tNOT = {{ has_global_flag = DHGE_german_trizone_merged }}",
                1,
            )
            if "remove_effect = {" in b2:
                b2 = b2.replace(
                    "remove_effect = {",
                    "remove_effect = {\n\t\t\tset_global_flag = DHGE_german_trizone_merged",
                    1,
                )
            elif "complete_effect = {" in b2:
                b2 = b2.replace(
                    "complete_effect = {",
                    "complete_effect = {\n\t\t\tset_global_flag = DHGE_german_trizone_merged",
                    1,
                )
            return b2
        nt = _patch_named_block(txt, r"^\tUN_Merge_the_Occupation_Zones\s*=\s*\{", _guard_un)
        if nt != txt:
            assert _check_braces_balanced(nt), "[Patch 89] _UN_decisions.txt unbalanced braces"
            _write_text_meta(un_fp, nt, force_bom=False, nl=nl)
            changed += 1
    return changed


def _patch_v410_dynamic_event_guards(out_mod: Path) -> int:
    changed = 0
    # 1. ITA_Invasion_of_Greece.4 — do not spawn dynamic HLS when static IGR or RBL already exists
    ita_fp = out_mod / "events/ITA_events.txt"
    if ita_fp.is_file():
        txt, _, nl = _read_text_meta(ita_fp)
        old_ita = "\t\tNOT = { has_global_flag = DHGE_greece_tripartite_partition_done }"
        if _P90_ITA_MARKER not in txt and old_ita in txt:
            nt = txt.replace(
                old_ita,
                f"{old_ita}\n\t\t{_P90_ITA_MARKER}\n\t\tNOT = {{ country_exists = IGR }}\n\t\tNOT = {{ country_exists = RBL }}",
                1,
            )
            assert _check_braces_balanced(nt), "[Patch 90] ITA_events.txt unbalanced braces"
            _write_text_meta(ita_fp, nt, force_bom=False, nl=nl)
            changed += 1

    # 2. Third_Versailles.2 — do not spawn dynamic EGL option if static RBR already exists
    vw_fp = out_mod / "events/GER_Victory_in_the_West_events.txt"
    if vw_fp.is_file():
        txt, _, nl = _read_text_meta(vw_fp)
        def _guard_tv2(blk: str) -> str:
            if _P90_ENG_MARKER in blk:
                return blk
            old_s = "\t\t\tcreate_dynamic_country = {\n\t\t\t\toriginal_tag = ENG\n\t\t\t\tset_cosmetic_tag = EGL\n\t\t\t}"
            if old_s not in blk:
                return blk
            return blk.replace(
                "\toption = {\n\t\tname = Third_Versailles.2.a\n",
                f"\toption = {{\n\t\tname = Third_Versailles.2.a\n\t\t{_P90_ENG_MARKER}\n\t\ttrigger = {{ NOT = {{ country_exists = RBR }} }}\n",
                1,
            )
        nt = _patch_named_block(txt, r"^country_event\s*=\s*\{\s*\n\s*id\s*=\s*Third_Versailles\.2\b", _guard_tv2)
        if nt != txt:
            assert _check_braces_balanced(nt), "[Patch 90] GER_Victory_in_the_West_events.txt unbalanced braces"
            _write_text_meta(vw_fp, nt, force_bom=False, nl=nl)
            changed += 1

    # 3. SOV_Liberation_of_Europe.2 — skip dynamic PKWN if POL is already a SOV subject
    sov_fp = out_mod / "events/SOV_events.txt"
    if sov_fp.is_file():
        txt, _, nl = _read_text_meta(sov_fp)
        def _guard_sov2(blk: str) -> str:
            if _P90_SOV_MARKER in blk:
                return blk
            if "trigger = {" in blk:
                return blk.replace(
                    "trigger = {",
                    f"trigger = {{\n\t\t{_P90_SOV_MARKER}\n\t\tNOT = {{ POL = {{ is_subject_of = SOV }} }}",
                    1,
                )
            return blk.replace(
                "is_triggered_only = yes",
                f"is_triggered_only = yes\n\n\ttrigger = {{\n\t\t{_P90_SOV_MARKER}\n\t\tNOT = {{ POL = {{ is_subject_of = SOV }} }}\n\t}}",
                1,
            )
        nt = _patch_named_block(txt, r"^country_event\s*=\s*\{\s*\n\s*id\s*=\s*SOV_Liberation_of_Europe\.2\b", _guard_sov2)
        if nt != txt:
            assert _check_braces_balanced(nt), "[Patch 90] SOV_events.txt unbalanced braces"
            _write_text_meta(sov_fp, nt, force_bom=False, nl=nl)
            changed += 1

    return changed


def _patch_v410_decolonization_flags(out_mod: Path) -> int:
    fp = out_mod / "common/on_actions/DH_on_monthly.txt"
    if not fp.is_file():
        return 0
    txt, _, nl = _read_text_meta(fp)
    if _P91_MARKER in txt or "end_puppet = PREV" not in txt:
        return 0
    nt = txt.replace(
        "end_puppet = PREV",
        f"{_P91_MARKER}\n\t\t\t\tPREV = {{ set_country_flag = DHGE_colony_freed_by_allies }}\n\t\t\t\tend_puppet = PREV",
        1,
    )
    if nt == txt:
        return 0
    assert _check_braces_balanced(nt), "[Patch 91] DH_on_monthly.txt unbalanced braces"
    _write_text_meta(fp, nt, force_bom=False, nl=nl)
    return 1


def _patch_v420_ai_tank_template_fallback(out_mod: Path) -> int:
    """Patch 92: Guard AI Medium Tank Division spawns in events/_AI_Balancing.txt with Light Tank / Infantry fallbacks."""
    fp = out_mod / "events/_AI_Balancing.txt"
    if not fp.is_file():
        return 0
    txt, _, nl = _read_text_meta(fp)
    if _P92_MARKER in txt:
        return 0
    needle = r'division_template = \"AI Medium Tank Division\"'
    lit_needle = r'division_template = \"AI Light Tank Division\"'
    inf_needle = r'division_template = \"AI Infantry Division\"'
    lines = txt.splitlines()
    out_lines: list[str] = []
    i = 0
    changed = 0
    while i < len(lines):
        ln = lines[i]
        m = re.match(r"^([ \t]+)create_unit\s*=\s*\{\s*$", ln)
        if m:
            indent = m.group(1)
            blk = [ln]
            depth = ln.count("{") - ln.count("}")
            i += 1
            while i < len(lines) and depth > 0:
                code = lines[i].split("#", 1)[0]
                depth += code.count("{") - code.count("}")
                blk.append(lines[i])
                i += 1
            btxt = "\n".join(blk)
            if needle in btxt and _P92_MARKER not in btxt:
                changed += 1
                m_own = re.search(r"\bowner\s*=\s*([A-Z0-9_]{3}|ROOT|PREV|FROM)\b", btxt)
                own_scope = m_own.group(1) if m_own else "ROOT"
                med_ind = btxt
                lit_ind = btxt.replace(needle, lit_needle)
                inf_ind = btxt.replace(needle, inf_needle)
                wrapped = (
                    f"{indent}{_P92_MARKER}\n"
                    f"{indent}if = {{\n"
                    f'{indent}\tlimit = {{ {own_scope} = {{ has_template = "AI Medium Tank Division" }} }}\n'
                    + "\n".join("\t" + x for x in med_ind.splitlines())
                    + f"\n{indent}}}\n"
                    f"{indent}else_if = {{\n"
                    f'{indent}\tlimit = {{ {own_scope} = {{ has_template = "AI Light Tank Division" }} }}\n'
                    + "\n".join("\t" + x for x in lit_ind.splitlines())
                    + f"\n{indent}}}\n"
                    f"{indent}else_if = {{\n"
                    f'{indent}\tlimit = {{ {own_scope} = {{ has_template = "AI Infantry Division" }} }}\n'
                    + "\n".join("\t" + x for x in inf_ind.splitlines())
                    + f"\n{indent}}}"
                )
                out_lines.extend(wrapped.splitlines())
            else:
                out_lines.extend(blk)
        else:
            out_lines.append(ln)
            i += 1
    if not changed:
        return 0
    nt = nl.join(out_lines) + nl
    assert _check_braces_balanced(nt), "[Patch 92] events/_AI_Balancing.txt unbalanced braces"
    _write_text_meta(fp, nt, force_bom=False, nl=nl)
    return 1


def _patch_v420_kor_song_portrait(out_mod: Path) -> int:
    """Patch 93: Wire Art-Batch B large + D-1 small portrait onto base DH common/characters/KOR.txt (KOR_Song_Jin_woo)."""
    fp = out_mod / "common/characters/KOR.txt"
    if not fp.is_file():
        return 0
    txt, _, nl = _read_text_meta(fp)
    if _P93_MARKER in txt and _P93_SMALL_MARKER in txt:
        return 0
    def _rep_song(blk: str) -> str:
        nblk = blk
        if _P93_MARKER not in nblk and "GFX_P_Vacant" in nblk:
            nblk = nblk.replace('large = "GFX_P_Vacant"', f'large = "GFX_portrait_KOR_Song_Jin_woo" {_P93_MARKER}', 1)
        if _P93_SMALL_MARKER not in nblk:
            if re.search(r'\bsmall\s*=\s*"GFX_(?:idea_Generic_Minister|P_Vacant)"', nblk):
                nblk = re.sub(
                    r'small\s*=\s*"GFX_(?:idea_Generic_Minister|P_Vacant)"',
                    f'small = "GFX_idea_Song_Jin_woo" {_P93_SMALL_MARKER}',
                    nblk,
                )
            elif "small =" not in nblk:
                nblk = re.sub(
                    r'(large\s*=\s*"GFX_portrait_KOR_Song_Jin_woo"[^\r\n]*)',
                    rf'\1\n\t\t\t\tsmall = "GFX_idea_Song_Jin_woo" {_P93_SMALL_MARKER}',
                    nblk,
                    count=1,
                )
        return nblk
    nt = _patch_named_block(txt, r"^\tKOR_Song_Jin_woo\s*=\s*\{", _rep_song)
    if nt == txt:
        return 0
    assert _check_braces_balanced(nt), "[Patch 93] common/characters/KOR.txt unbalanced braces"
    _write_text_meta(fp, nt, force_bom=False, nl=nl)
    return 1


def _patch_v420_recruit_batch_b_chars(out_mod: Path) -> int:
    """Patch 94: Recruit Art-Batch B historical characters in history/countries/*.txt."""
    patched = 0
    for rel, cids in _P94_RECRUIT_MAP.items():
        fp = out_mod / rel
        if not fp.is_file():
            continue
        txt, _, nl = _read_text_meta(fp)
        if _P94_MARKER in txt:
            continue
        missing = [cid for cid in cids if not re.search(rf"\brecruit_character\s*=\s*{re.escape(cid)}\b", txt)]
        if not missing:
            continue
        block = nl.join([_P94_MARKER, *[f"recruit_character = {cid}" for cid in missing]])
        nt = txt.rstrip() + nl + nl + block + nl
        assert _check_braces_balanced(nt), f"[Patch 94] {rel} unbalanced braces"
        _write_text_meta(fp, nt, force_bom=False, nl=nl)
        patched += 1
    return patched


def _patch_v430_batch_d_base_cards(out_mod: Path) -> int:
    """Patch 95: Wire Art-Batch D-1 cabinet small portraits onto base DH common/characters/*.txt."""
    import json as _json

    map_fp = Path(__file__).resolve().parent / "v430_batch_d_base_cards.json"
    if not map_fp.is_file():
        return 0
    card_map: dict[str, list[list[str]]] = _json.loads(map_fp.read_text(encoding="utf-8"))
    patched = 0
    for rel, pairs in card_map.items():
        fp = out_mod / rel
        if not fp.is_file():
            continue
        txt, _, nl = _read_text_meta(fp)
        if _P95_MARKER in txt:
            continue
        nt = txt
        for cid, new_sp in pairs:
            def _rep_card(blk: str, sp: str = new_sp) -> str:
                if f'small = "{sp}"' in blk:
                    return blk
                if re.search(r'\bsmall\s*=\s*"[^"]+"', blk):
                    return re.sub(r'(\bsmall\s*=\s*)"[^"]+"', rf'\1"{sp}"', blk)
                return re.sub(r'(\blarge\s*=\s*"[^"]+")', rf'\1{nl}\t\t\t\tsmall = "{sp}"', blk, count=1)
            nt = _patch_named_block(nt, rf"^\t{re.escape(cid)}\s*=\s*\{{", _rep_card)
        nt = nt.rstrip() + nl + nl + _P95_MARKER + nl
        assert _check_braces_balanced(nt), f"[Patch 95] {rel} unbalanced braces"
        _write_text_meta(fp, nt, force_bom=False, nl=nl)
        patched += 1
    return patched


def _patch_v430_case_anton_safe_vassal(out_mod: Path) -> int:
    """Patch 96: Keep Vichy neutral & prevent 0-division SOV capitulation in GER_Fall_Anton."""
    fp = out_mod / "common/decisions/GER_decisions.txt"
    if not fp.is_file():
        return 0
    txt, _, nl = _read_text_meta(fp)
    if _P96_MARKER in txt:
        return 0

    def _rep_anton(blk: str) -> str:
        if _P96_MARKER in blk:
            return blk
        nblk = blk
        old_aut = (
            "\t\t\tset_autonomy = {\n"
            "\t\t\t\ttarget = VIC\n"
            "\t\t\t\tautonomy_state = AUTONOMY_Marionettenstaat\n"
            "\t\t\t\tend_wars = no\n"
            "\t\t\t}"
        )
        new_aut = (
            f"\t\t\t{_P96_MARKER}\n"
            "\t\t\tVIC = {\n"
            "\t\t\t\tif = { limit = { is_in_faction = yes } leave_faction = yes }\n"
            "\t\t\t\tevery_enemy_country = { white_peace = PREV }\n"
            "\t\t\t\tset_rule = { can_decline_call_to_war = yes }\n"
            "\t\t\t}\n"
            "\t\t\tset_autonomy = {\n"
            "\t\t\t\ttarget = VIC\n"
            "\t\t\t\tautonomy_state = AUTONOMY_Marionettenstaat\n"
            "\t\t\t\tend_wars = yes\n"
            "\t\t\t}"
        )
        assert old_aut in nblk, "[Patch 96] Unexpected set_autonomy layout in GER_Fall_Anton"
        nblk = nblk.replace(old_aut, new_aut, 1)
        old_del = (
            "\t\t\tVIC = {\n"
            "\t\t\t\tdelete_unit = {\n"
            "\t\t\t\t\tdisband = yes # Refunds equipment & manpower\n"
            "\t\t\t\t}"
        )
        new_del = (
            old_del
            + "\n\t\t\t\thidden_effect = {\n"
            "\t\t\t\t\tif = {\n"
            '\t\t\t\t\t\tlimit = { NOT = { has_template = "Garde Mobile" } }\n'
            '\t\t\t\t\t\tdivision_template = { name = "Garde Mobile" is_locked = no regiments = { infantry = { x = 0 y = 0 } infantry = { x = 0 y = 1 } infantry = { x = 1 y = 0 } infantry = { x = 1 y = 1 } } }\n'
            "\t\t\t\t\t}\n"
            '\t\t\t\t\tcapital_scope = { create_unit = { division = "name = \\"1re Garde Mobile\\" division_template = \\"Garde Mobile\\" start_experience_factor = 0.1 start_equipment_factor = 0.6" owner = VIC } }\n'
            "\t\t\t\t}"
        )
        assert old_del in nblk, "[Patch 96] Unexpected delete_unit layout in GER_Fall_Anton"
        nblk = nblk.replace(old_del, new_del, 1)
        return nblk

    nt = _patch_named_block(txt, r"^\tGER_Fall_Anton\s*=\s*\{", _rep_anton)
    if nt == txt:
        return 0
    assert _check_braces_balanced(nt), "[Patch 96] common/decisions/GER_decisions.txt unbalanced braces"
    _write_text_meta(fp, nt, force_bom=False, nl=nl)
    return 1


def _patch_v440_ger_schacht_large_portrait(out_mod: Path) -> int:
    """Patch 97: Add Art-Batch C-1 civilian large portrait to base GER_Hjalmar_Schacht without touching army.small."""
    fp = out_mod / "common/characters/GER.txt"
    if not fp.is_file():
        return 0
    txt, _, nl = _read_text_meta(fp)
    if _P97_MARKER in txt:
        return 0

    def _rep_schacht(blk: str) -> str:
        if "civilian =" in blk or "GFX_portrait_GER_Hjalmar_Schacht" in blk:
            return blk
        m_p = re.search(r"(?m)^(\t\tportraits\s*=\s*\{\s*\r?\n)", blk)
        assert m_p, "[Patch 97] Expected portraits = { block inside GER_Hjalmar_Schacht"
        ins = (
            f"\t\t\tcivilian = {{ {_P97_MARKER}\n"
            '\t\t\t\tlarge = "GFX_portrait_GER_Hjalmar_Schacht"\n'
            "\t\t\t}\n"
        )
        return blk[: m_p.end()] + ins + blk[m_p.end() :]

    nt = _patch_named_block(txt, r"^\tGER_Hjalmar_Schacht\s*=\s*\{", _rep_schacht)
    if nt == txt:
        return 0
    assert _check_braces_balanced(nt), "[Patch 97] common/characters/GER.txt unbalanced braces"
    _write_text_meta(fp, nt, force_bom=False, nl=nl)
    return 1


def _patch_v440_eng_bevin_large_portrait(out_mod: Path) -> int:
    """Patch 98: Add Art-Batch C-2 civilian large portrait to base ENG_Ernest_Bevin without touching army.small."""
    fp = out_mod / "common/characters/ENG.txt"
    if not fp.is_file():
        return 0
    txt, _, nl = _read_text_meta(fp)
    if _P98_MARKER in txt:
        return 0

    def _rep_bevin(blk: str) -> str:
        if "civilian =" in blk or "GFX_portrait_ENG_Ernest_Bevin" in blk:
            return blk
        m_p = re.search(r"(?m)^(\t\tportraits\s*=\s*\{\s*\r?\n)", blk)
        assert m_p, "[Patch 98] Expected portraits = { block inside ENG_Ernest_Bevin"
        ins = (
            f"\t\t\tcivilian = {{ {_P98_MARKER}\n"
            '\t\t\t\tlarge = "GFX_portrait_ENG_Ernest_Bevin"\n'
            "\t\t\t}\n"
        )
        return blk[: m_p.end()] + ins + blk[m_p.end() :]

    nt = _patch_named_block(txt, r"^\tENG_Ernest_Bevin\s*=\s*\{", _rep_bevin)
    if nt == txt:
        return 0
    assert _check_braces_balanced(nt), "[Patch 98] common/characters/ENG.txt unbalanced braces"
    _write_text_meta(fp, nt, force_bom=False, nl=nl)
    return 1


def _patch_v440_c3_ita_jap_large_portraits(out_mod: Path) -> int:
    """Patch 99: Add Art-Batch C-3 civilian large portraits to base ITA_Dino_Grandi & JAP_Ugaki_Kazushige without touching army.small."""
    changed = 0
    targets = (
        ("common/characters/ITA.txt", r"^\tITA_Dino_Grandi\s*=\s*\{", "GFX_portrait_ITA_Dino_Grandi"),
        ("common/characters/JAP.txt", r"^\tJAP_Ugaki_Kazushige\s*=\s*\{", "GFX_portrait_JAP_Ugaki_Kazushige"),
    )
    for rel, hdr_re, sprite in targets:
        fp = out_mod / rel
        if not fp.is_file():
            continue
        txt, _, nl = _read_text_meta(fp)
        if _P99_MARKER in txt:
            continue

        def _rep(blk: str, _spr: str = sprite, _rel: str = rel) -> str:
            if "civilian =" in blk or _spr in blk:
                return blk
            m_p = re.search(r"(?m)^(\t\tportraits\s*=\s*\{\s*\r?\n)", blk)
            assert m_p, f"[Patch 99] Expected portraits = {{ block inside {_rel}"
            ins = (
                f"\t\t\tcivilian = {{ {_P99_MARKER}\n"
                f'\t\t\t\tlarge = "{_spr}"\n'
                "\t\t\t}\n"
            )
            return blk[: m_p.end()] + ins + blk[m_p.end() :]

        nt = _patch_named_block(txt, hdr_re, _rep)
        if nt == txt:
            continue
        assert _check_braces_balanced(nt), f"[Patch 99] {rel} unbalanced braces"
        _write_text_meta(fp, nt, force_bom=False, nl=nl)
        changed += 1
    return changed


def apply_puppet_unification_patches(out_mod: Path) -> int:
    total = 0
    total += _patch_disable_decision_list(out_mod, "common/decisions/JAP_decisions.txt", _P87_IDS, _P87_MARKER, "Patch 87")
    total += _patch_disable_decision_list(out_mod, "common/decisions/_Occupation_GER_decisions.txt", _P88_IDS, _P88_MARKER, "Patch 88")
    for rel, ids in _P89_DISABLE_MAP.items():
        total += _patch_disable_decision_list(out_mod, rel, ids, _P89_MARKER, "Patch 89")
    total += _patch_v410_harmonize_eng_un(out_mod)
    total += _patch_v410_dynamic_event_guards(out_mod)
    total += _patch_v410_decolonization_flags(out_mod)
    total += _patch_v420_ai_tank_template_fallback(out_mod)
    total += _patch_v420_kor_song_portrait(out_mod)
    total += _patch_v420_recruit_batch_b_chars(out_mod)
    total += _patch_v430_batch_d_base_cards(out_mod)
    total += _patch_v430_case_anton_safe_vassal(out_mod)
    total += _patch_v440_ger_schacht_large_portrait(out_mod)
    total += _patch_v440_eng_bevin_large_portrait(out_mod)
    total += _patch_v440_c3_ita_jap_large_portraits(out_mod)
    return total


def verify_puppet_unification_patches(out_mod: Path) -> list[str]:
    errs: list[str] = []
    errs.extend(_verify_disable_decision_list(out_mod, "common/decisions/JAP_decisions.txt", _P87_IDS, _P87_MARKER, "Patch 87"))
    errs.extend(_verify_disable_decision_list(out_mod, "common/decisions/_Occupation_GER_decisions.txt", _P88_IDS, _P88_MARKER, "Patch 88"))
    for rel, ids in _P89_DISABLE_MAP.items():
        errs.extend(_verify_disable_decision_list(out_mod, rel, ids, _P89_MARKER, "Patch 89"))
    eng_cyr_fp = out_mod / "common/decisions/ENG_decisions.txt"
    if eng_cyr_fp.is_file():
        eng_cyr_txt = _read_text_meta(eng_cyr_fp)[0]
        m_cyr = re.search(r"(?m)^\tENG_Emirate_of_Cyrenaica\s*=\s*\{", eng_cyr_txt)
        if m_cyr and _P89_MARKER not in eng_cyr_txt[m_cyr.start() : m_cyr.start() + 1500]:
            errs.append("[Patch 89b] ENG_decisions.txt missing Cyrenaica marker")
    un_fp = out_mod / "common/decisions/_UN_decisions.txt"
    if un_fp.is_file():
        un_txt = _read_text_meta(un_fp)[0]
        m_un = re.search(r"(?m)^\tUN_Merge_the_Occupation_Zones\s*=\s*\{", un_txt)
        if m_un and "DHGE_german_trizone_merged" not in un_txt[m_un.start() : m_un.start() + 1500]:
            errs.append("[Patch 89b] _UN_decisions.txt missing DHGE_german_trizone_merged guard")
    ita_fp = out_mod / "events/ITA_events.txt"
    if ita_fp.is_file() and _P90_ITA_MARKER not in _read_text_meta(ita_fp)[0]:
        errs.append("[Patch 90] ITA_events.txt missing static IGR/RBL guard on ITA_Invasion_of_Greece.4")
    vw_fp = out_mod / "events/GER_Victory_in_the_West_events.txt"
    if vw_fp.is_file():
        vw_txt = _read_text_meta(vw_fp)[0]
        if "Third_Versailles.2" in vw_txt and _P90_ENG_MARKER not in vw_txt:
            errs.append("[Patch 90.2] events/GER_Victory_in_the_West_events.txt missing static RBR guard on Third_Versailles.2")
    sov_fp = out_mod / "events/SOV_events.txt"
    if sov_fp.is_file():
        sov_txt = _read_text_meta(sov_fp)[0]
        if "SOV_Liberation_of_Europe.2" in sov_txt and _P90_SOV_MARKER not in sov_txt:
            errs.append("[Patch 90.3] events/SOV_events.txt missing static POL guard on SOV_Liberation_of_Europe.2")
    mon_fp = out_mod / "common/on_actions/DH_on_monthly.txt"
    if mon_fp.is_file():
        mon_txt = _read_text_meta(mon_fp)[0]
        if "end_puppet = PREV" in mon_txt and _P91_MARKER not in mon_txt:
            errs.append("[Patch 91] common/on_actions/DH_on_monthly.txt missing decolonization flag marker")
    ai_fp = out_mod / "events/_AI_Balancing.txt"
    if ai_fp.is_file() and _P92_MARKER not in _read_text_meta(ai_fp)[0]:
        errs.append("[Patch 92] events/_AI_Balancing.txt missing AI Medium Tank Division fallback guard")
    kor_fp = out_mod / "common/characters/KOR.txt"
    if kor_fp.is_file():
        ktxt = _read_text_meta(kor_fp)[0]
        if _P93_MARKER not in ktxt or _P93_SMALL_MARKER not in ktxt:
            errs.append("[Patch 93] common/characters/KOR.txt missing KOR_Song_Jin_woo large/small portrait")
    for rel, cids in _P94_RECRUIT_MAP.items():
        fp = out_mod / rel
        if fp.is_file():
            ftxt = _read_text_meta(fp)[0]
            if _P94_MARKER not in ftxt:
                errs.append(f"[Patch 94] {rel} missing Art-Batch B recruit marker")
            for cid in cids:
                if not re.search(rf"\brecruit_character\s*=\s*{re.escape(cid)}\b", ftxt):
                    errs.append(f"[Patch 94] {rel} missing recruit_character = {cid}")
    import json as _json
    map_fp = Path(__file__).resolve().parent / "v430_batch_d_base_cards.json"
    if map_fp.is_file():
        for rel in _json.loads(map_fp.read_text(encoding="utf-8")):
            fp = out_mod / rel
            if fp.is_file() and _P95_MARKER not in _read_text_meta(fp)[0]:
                errs.append(f"[Patch 95] {rel} missing Art-Batch D-1 base card marker")
    ger_dec = out_mod / "common/decisions/GER_decisions.txt"
    if ger_dec.is_file() and _P96_MARKER not in _read_text_meta(ger_dec)[0]:
        errs.append("[Patch 96] common/decisions/GER_decisions.txt missing GER_Fall_Anton safe vassal guard")
    ger_chr = out_mod / "common/characters/GER.txt"
    if ger_chr.is_file() and _P97_MARKER not in _read_text_meta(ger_chr)[0]:
        errs.append("[Patch 97] common/characters/GER.txt missing GER_Hjalmar_Schacht civilian large portrait")
    eng_chr = out_mod / "common/characters/ENG.txt"
    if eng_chr.is_file() and _P98_MARKER not in _read_text_meta(eng_chr)[0]:
        errs.append("[Patch 98] common/characters/ENG.txt missing ENG_Ernest_Bevin civilian large portrait")
    for rel, cname in (
        ("common/characters/ITA.txt", "ITA_Dino_Grandi"),
        ("common/characters/JAP.txt", "JAP_Ugaki_Kazushige"),
    ):
        c_chr = out_mod / rel
        if c_chr.is_file() and _P99_MARKER not in _read_text_meta(c_chr)[0]:
            errs.append(f"[Patch 99] {rel} missing {cname} civilian large portrait")
    return errs


__all__ = [
    "apply_puppet_unification_patches",
    "verify_puppet_unification_patches",
]
