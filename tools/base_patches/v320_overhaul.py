"""Domain base-patch module: v320_overhaul (Shattered Dawn v3.2.0 Economy/Cabinet 2.0 patches).

Patches 79-80:
  - Patch 79: history/countries/POL - Poland.txt — recruit 3 historical v3.2.0 Cabinet 2.0 Minister advisors.
  - Patch 80: common/characters/{FRA,ENG,JAP,USA}.txt — add mark_focus_tree_layout_dirty = yes inside
              Deputy_Leader OWNER on_add/on_remove blocks for Wave-1 term-limited focus refresh.
"""

from __future__ import annotations

from pathlib import Path

from ._common import _check_braces_balanced, _read_text_meta, _write_text_meta

_POL_MINISTERS = (
    "DHGE_v320_POL_kwiatkowski",
    "DHGE_v320_POL_ulrych",
    "DHGE_v320_POL_poniatowski",
)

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


def _patch_v320_pol_cabinet_ministers(out_mod: Path) -> int:
    fp = out_mod / "history/countries/POL - Poland.txt"
    if not fp.is_file():
        return 0
    text, _, nl = _read_text_meta(fp)
    adds = [f"recruit_character = {c}" for c in _POL_MINISTERS if f"recruit_character = {c}" not in text]
    if not adds:
        return 0
    new_text = text.rstrip() + "\n\n# [Shattered Dawn v3.2.0] Cabinet 2.0 Historical Ministers\n" + "\n".join(adds) + "\n"
    assert _check_braces_balanced(new_text), "[Patch 79] POL - Poland.txt unbalanced braces"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v320_pol_cabinet_ministers(out_mod: Path) -> list[str]:
    fp = out_mod / "history/countries/POL - Poland.txt"
    if not fp.is_file():
        return []
    text, _, _ = _read_text_meta(fp)
    missing = [c for c in _POL_MINISTERS if f"recruit_character = {c}" not in text]
    return [f"[Patch 79] POL - Poland.txt missing {missing}"] if missing else []


def _patch_v320_wave1_deputy_layout_dirty(out_mod: Path) -> int:
    changed = 0
    for tag in ("FRA", "ENG", "JAP", "USA"):
        fp = out_mod / f"common/characters/{tag}.txt"
        if not fp.is_file():
            continue
        text, _, nl = _read_text_meta(fp)
        new_text = text.replace(_DEP_ADD_OLD, _DEP_ADD_NEW).replace(_DEP_REM_OLD, _DEP_REM_NEW)
        if new_text == text:
            continue
        assert _check_braces_balanced(new_text), f"[Patch 80] {tag}.txt unbalanced braces"
        _write_text_meta(fp, new_text, force_bom=False, nl=nl)
        changed += 1
    return changed


def _verify_v320_wave1_deputy_layout_dirty(out_mod: Path) -> list[str]:
    errs: list[str] = []
    for tag in ("FRA", "ENG", "JAP", "USA"):
        fp = out_mod / f"common/characters/{tag}.txt"
        if not fp.is_file():
            continue
        text, _, _ = _read_text_meta(fp)
        if _DEP_ADD_OLD in text or _DEP_REM_OLD in text:
            errs.append(f"[Patch 80] common/characters/{tag}.txt missing mark_focus_tree_layout_dirty")
    return errs


def apply_v320_overhaul_patches(out_mod: Path) -> int:
    total = 0
    total += _patch_v320_pol_cabinet_ministers(out_mod)
    total += _patch_v320_wave1_deputy_layout_dirty(out_mod)
    return total


def verify_v320_overhaul_patches(out_mod: Path) -> list[str]:
    errs: list[str] = []
    errs.extend(_verify_v320_pol_cabinet_ministers(out_mod))
    errs.extend(_verify_v320_wave1_deputy_layout_dirty(out_mod))
    return errs
