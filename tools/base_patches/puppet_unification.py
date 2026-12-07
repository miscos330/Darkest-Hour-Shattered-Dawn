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
            return blk.replace(
                "trigger = {",
                f"trigger = {{\n\t\t{_P90_SOV_MARKER}\n\t\tNOT = {{ POL = {{ is_subject_of = SOV }} }}",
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


def apply_puppet_unification_patches(out_mod: Path) -> int:
    total = 0
    total += _patch_disable_decision_list(out_mod, "common/decisions/JAP_decisions.txt", _P87_IDS, _P87_MARKER, "Patch 87")
    total += _patch_disable_decision_list(out_mod, "common/decisions/_Occupation_GER_decisions.txt", _P88_IDS, _P88_MARKER, "Patch 88")
    for rel, ids in _P89_DISABLE_MAP.items():
        total += _patch_disable_decision_list(out_mod, rel, ids, _P89_MARKER, "Patch 89")
    total += _patch_v410_harmonize_eng_un(out_mod)
    total += _patch_v410_dynamic_event_guards(out_mod)
    total += _patch_v410_decolonization_flags(out_mod)
    return total


def verify_puppet_unification_patches(out_mod: Path) -> list[str]:
    errs: list[str] = []
    errs.extend(_verify_disable_decision_list(out_mod, "common/decisions/JAP_decisions.txt", _P87_IDS, _P87_MARKER, "Patch 87"))
    errs.extend(_verify_disable_decision_list(out_mod, "common/decisions/_Occupation_GER_decisions.txt", _P88_IDS, _P88_MARKER, "Patch 88"))
    for rel, ids in _P89_DISABLE_MAP.items():
        errs.extend(_verify_disable_decision_list(out_mod, rel, ids, _P89_MARKER, "Patch 89"))
    ita_fp = out_mod / "events/ITA_events.txt"
    if ita_fp.is_file() and _P90_ITA_MARKER not in _read_text_meta(ita_fp)[0]:
        errs.append("[Patch 90] ITA_events.txt missing static IGR/RBL guard on ITA_Invasion_of_Greece.4")
    return errs


__all__ = [
    "apply_puppet_unification_patches",
    "verify_puppet_unification_patches",
]
