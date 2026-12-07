"""Idempotent post-merge base-layer patches for Darkest Hour: Shattered Dawn (v3.0.3).

Called automatically by ``tools/build_standalone_release.py``:
  - ``apply_all_base_patches(out_mod: Path) -> int``
  - ``verify_all_base_patches(out_mod: Path) -> list[str]``

Design invariants:
  1. 100% idempotent: a second call to ``apply_all_base_patches(out_mod)`` makes
     zero file writes and returns ``0``.
  2. Silently skips any target file/directory absent from ``out_mod`` so minimal
     synthetic fixtures in ``tools/test_tools.py`` stay green.
  3. Preserves original encoding/BOM (``.yml`` UTF-8 with BOM; ``.txt``/``.gui``/
     ``.gfx`` UTF-8 without BOM) and line endings (CRLF vs LF).
"""

from __future__ import annotations

import re
from pathlib import Path

UTF8_BOM = b"\xef\xbb\xbf"

FALLBACK_MINISTER_SPRITE = "GFX_idea_Generic_Minister"

# Verified against Vanilla HOI4 1.20 dlc031 (_BfB) & dlc054 (TTBE) vs error_startup_ger.log (33/33 errors)
DLC_ENTITY_ZERO_STUBS = (
    "_BfB_units_artillery.asset",
    "TTBE_meshes_special_forces.gfx",
    "TTBE_units_artillery.asset",
    "TTBE_units_cavalry.asset",
    "TTBE_units_special_forces.asset",
    "TTBE_units_vehicles.asset",
)

BROKEN_DLC_MUSIC_FILES = (
    "music/bba_songs_bonus.txt",
    "music/lar_preorder_songs.txt",
    "music/sabatonsoundtrack.txt",
)

DISABLED_MUSIC_STUB = "# Disabled missing DLC music manifest (Shattered Dawn v2.1.0)\n"

POWER_GRID_TECHS = (
    "Basic_Electrification",
    "Centralized_Power_Grid",
    "Grid_Modernization",
    "Distributed_Power_Generation",
    "Resilient_Power_Networks",
    "Integrated_Power_Engineering",
)

MAN_DYNAMIC_ADVISOR_CHARS = (
    "MAN_Zheng_Xiaoxu",
    "MAN_Zhang_Jinghui",
    "MAN_Yu_Zhishan",
)

CHI_DYNAMIC_ADVISOR_CHARS = (
    "CHI_Chen_Cheng",
    "CHI_He_Yingqin",
    "CHI_Chen_Shaokun",
    "CHI_Dai_Li",
)

MAN_BROKEN_SMALL_SPRITES = (
    "GFX_idea_Aisin_Gioro_Xiqia",
    "GFX_idea_Masayuki_Yokoyama",
)

ENG_ILLEGAL_APOSTROPHE_KEYS = (
    "ENG_Subsidise_Kier's_Concrete_Engineering:",
    "ENG_Subsidise_Kier's_Concrete_Engineering_desc:",
    "ENG_Finance_the_General_Electric_Company's_Research:",
    "ENG_Finance_the_General_Electric_Company's_Research_desc:",
)


# ---------------------------------------------------------------------------
# Encoding- and newline-preserving I/O helpers
# ---------------------------------------------------------------------------

def _read_text_meta(fp: Path) -> tuple[str, bool, str]:
    """Return (text_lf, has_bom, newline_seq)."""
    raw = fp.read_bytes()
    has_bom = raw.startswith(UTF8_BOM)
    body = raw[len(UTF8_BOM) :] if has_bom else raw
    nl = "\r\n" if b"\r\n" in body else "\n"
    text = body.decode("utf-8", errors="replace").replace("\r\n", "\n")
    return text, has_bom, nl


def _write_text_meta(fp: Path, text_lf: str, *, force_bom: bool, nl: str) -> None:
    payload = text_lf.replace("\n", nl).encode("utf-8")
    if force_bom:
        payload = UTF8_BOM + payload
    fp.write_bytes(payload)


def _find_matching_brace(text: str, open_idx: int) -> int:
    """Find index of matching '}' for '{' at open_idx, ignoring # comments and strings."""
    depth = 0
    in_str = False
    esc = False
    i = open_idx
    n = len(text)
    while i < n:
        ch = text[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == "#":
                nl = text.find("\n", i)
                if nl == -1:
                    return -1
                i = nl
            elif ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return i
        i += 1
    return -1


def _strip_comments(text: str) -> str:
    return re.sub(r"#[^\n]*", "", text)


def _check_braces_balanced(text: str) -> bool:
    """Return True iff '{' and '}' are strictly balanced outside # comments and string literals."""
    depth = 0
    in_str = False
    esc = False
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == "#":
                nl = text.find("\n", i)
                if nl == -1:
                    break
                i = nl
            elif ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth < 0:
                    return False
        i += 1
    return depth == 0 and not in_str


def _comment_lines_block(block: str) -> str:
    out_lines: list[str] = []
    for ln in block.split("\n"):
        if not ln.strip():
            out_lines.append(ln)
        elif ln.lstrip().startswith("#"):
            out_lines.append(ln)
        else:
            lead = ln[: len(ln) - len(ln.lstrip(" \t"))]
            out_lines.append(f"{lead}# {ln[len(lead):]}")
    return "\n".join(out_lines)


# ---------------------------------------------------------------------------
# Patch 1 + Patch 16 (v2.2.0): common/on_actions/DH_on_daily.txt
#   - Patch 1 (v2.1.0): disable dead on_daily_FRA
#   - Patch 16 (v2.2.0): guard update_unemployment_modifier with
#     NOT = { has_country_flag = DH_Country_Optimised }
# ---------------------------------------------------------------------------

UNEMP_OLD_BLOCK = (
    "\t\t\t# UNEMPLOYMENT IMPACT #\n"
    "\t\t\tif = {\n"
    "\t\t\t\tlimit = {\n"
    "\t\t\t\t\tNOT = { check_expr = { value = current_unemployment equals = 0 } }\n"
    "\t\t\t\t}\n"
    "\t\t\t\tupdate_unemployment_modifier = yes\n"
    "\t\t\t}"
)

UNEMP_NEW_BLOCK = (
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


def _patch_dh_on_daily(out_mod: Path) -> int:
    fp = out_mod / "common/on_actions/DH_on_daily.txt"
    if not fp.is_file():
        return 0
    text, _, nl = _read_text_meta(fp)
    new_text = text

    # 1. Existing v2.1.0 patch: disable dead on_daily_FRA
    m = re.search(r"(?m)^([ \t]*on_daily_FRA\s*=\s*\{)", new_text)
    if m:
        end_idx = _find_matching_brace(new_text, new_text.index("{", m.start()))
        if end_idx >= 0:
            block = new_text[m.start() : end_idx + 1]
            commented = (
                "\t# [Shattered Dawn v2.1.0] Disabled dead on_daily_FRA (references superseded FRA_focus.txt)\n"
                + _comment_lines_block(block)
            )
            new_text = new_text[: m.start()] + commented + new_text[end_idx + 1 :]

    # 2. Patch 16 (v2.2.0): guard update_unemployment_modifier with NOT = { has_country_flag = DH_Country_Optimised }
    if UNEMP_OLD_BLOCK in new_text and "has_country_flag = DH_Country_Optimised" not in _strip_comments(new_text):
        new_text = new_text.replace(UNEMP_OLD_BLOCK, UNEMP_NEW_BLOCK, 1)

    if new_text == text:
        return 0
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_dh_on_daily(out_mod: Path) -> list[str]:
    fp = out_mod / "common/on_actions/DH_on_daily.txt"
    if not fp.is_file():
        return []
    text, has_bom, _ = _read_text_meta(fp)
    errs: list[str] = []
    if has_bom:
        errs.append("common/on_actions/DH_on_daily.txt must not have UTF-8 BOM")
    nc = _strip_comments(text)
    if re.search(r"\bon_daily_FRA\s*=\s*\{", nc):
        errs.append("Unpatched common/on_actions/DH_on_daily.txt: active on_daily_FRA still present")
    if not re.search(r"\bon_daily\s*=\s*\{", nc):
        errs.append("Corrupted common/on_actions/DH_on_daily.txt: active DH Money on_daily block missing")
    if "update_unemployment_modifier = yes" in nc:
        if not re.search(
            r"NOT\s*=\s*\{\s*has_country_flag\s*=\s*DH_Country_Optimised\s*\}[\s\S]{0,160}?update_unemployment_modifier\s*=\s*yes",
            nc,
        ):
            errs.append(
                "Unpatched common/on_actions/DH_on_daily.txt: update_unemployment_modifier missing "
                "NOT = { has_country_flag = DH_Country_Optimised } guard"
            )
    return errs


# ---------------------------------------------------------------------------
# Patch 2: common/on_actions/DH_on_startup.txt (disable DataCollection.1)
# ---------------------------------------------------------------------------

def _patch_dh_on_startup(out_mod: Path) -> int:
    fp = out_mod / "common/on_actions/DH_on_startup.txt"
    if not fp.is_file():
        return 0
    text, _, nl = _read_text_meta(fp)
    pat = re.compile(r"(?m)^([ \t]*)(country_event\s*=\s*\{\s*id\s*=\s*DataCollection\.1\b[^\n]*\})")
    if not pat.search(text):
        return 0
    new_text = pat.sub(r"\1# [Shattered Dawn v2.1.0] Disabled debug logger: \2", text)
    if new_text == text:
        return 0
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_dh_on_startup(out_mod: Path) -> list[str]:
    fp = out_mod / "common/on_actions/DH_on_startup.txt"
    if not fp.is_file():
        return []
    text, has_bom, _ = _read_text_meta(fp)
    errs: list[str] = []
    if has_bom:
        errs.append("common/on_actions/DH_on_startup.txt must not have UTF-8 BOM")
    if re.search(r"\bDataCollection\.1\b", _strip_comments(text)):
        errs.append("Unpatched common/on_actions/DH_on_startup.txt: DataCollection.1 debug logger still active")
    return errs


# ---------------------------------------------------------------------------
# Patch 3: common/scripted_guis/_Diplomatic_action_scripted_gui.txt
# ---------------------------------------------------------------------------

def _patch_diplo_action_sgui(out_mod: Path) -> int:
    fp = out_mod / "common/scripted_guis/_Diplomatic_action_scripted_gui.txt"
    if not fp.is_file():
        return 0
    text, _, nl = _read_text_meta(fp)
    pat = re.compile(r"(?m)^([ \t]*)(context_type\s*=\s*diplomatic_action\b[^\n]*)")
    if not pat.search(text):
        return 0
    new_text = pat.sub(r"\1# [Shattered Dawn v2.1.0] Removed invalid context_type: \2", text)
    if new_text == text:
        return 0
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_diplo_action_sgui(out_mod: Path) -> list[str]:
    fp = out_mod / "common/scripted_guis/_Diplomatic_action_scripted_gui.txt"
    if not fp.is_file():
        return []
    text, has_bom, _ = _read_text_meta(fp)
    errs: list[str] = []
    if has_bom:
        errs.append("common/scripted_guis/_Diplomatic_action_scripted_gui.txt must not have UTF-8 BOM")
    if re.search(r"\bcontext_type\s*=\s*diplomatic_action\b", _strip_comments(text)):
        errs.append("Unpatched _Diplomatic_action_scripted_gui.txt: invalid context_type = diplomatic_action still active")
    return errs


# ---------------------------------------------------------------------------
# Patch 4: 6 Broken DH-Base .yml Files (strictly preserve UTF-8 BOM!)
# ---------------------------------------------------------------------------

def _patch_broken_yml_files(out_mod: Path) -> int:
    patched = 0

    # 4a. localisation/english/ENG_l_english.yml
    fp = out_mod / "localisation/english/ENG_l_english.yml"
    if fp.is_file():
        text, _, nl = _read_text_meta(fp)
        new_text = text
        # Escape unescaped inner double quotes on L1814
        bad_quote = 'will "reap the whirlwind," as he puts it."'
        good_quote = 'will \\"reap the whirlwind,\\" as he puts it."'
        if bad_quote in new_text:
            new_text = new_text.replace(bad_quote, good_quote)
        # Comment out the 4 illegal apostrophe keys from superseded DH ENG_focus.txt
        lines = new_text.split("\n")
        for idx, ln in enumerate(lines):
            stripped = ln.lstrip()
            if stripped.startswith("#"):
                continue
            if any(stripped.startswith(k) for k in ENG_ILLEGAL_APOSTROPHE_KEYS):
                lines[idx] = f" # [Shattered Dawn v2.1.0] Disabled illegal apostrophe key: {stripped}"
        new_text = "\n".join(lines)
        if new_text != text:
            _write_text_meta(fp, new_text, force_bom=True, nl=nl)
            patched += 1

    # 4b. localisation/simp_chinese/ENG_l_simp_chinese.yml
    fp = out_mod / "localisation/simp_chinese/ENG_l_simp_chinese.yml"
    if fp.is_file():
        text, _, nl = _read_text_meta(fp)
        lines = text.split("\n")
        changed = False
        for idx, ln in enumerate(lines):
            stripped = ln.lstrip()
            if stripped.startswith("#"):
                continue
            if any(stripped.startswith(k) for k in ENG_ILLEGAL_APOSTROPHE_KEYS):
                lines[idx] = f" # [Shattered Dawn v2.1.0] Disabled illegal apostrophe key: {stripped}"
                changed = True
        if changed:
            _write_text_meta(fp, "\n".join(lines), force_bom=True, nl=nl)
            patched += 1

    # 4c. localisation/english/MAN_l_english.yml (L121 unclosed quote)
    fp = out_mod / "localisation/english/MAN_l_english.yml"
    if fp.is_file():
        text, _, nl = _read_text_meta(fp)
        new_text = re.sub(
            r'(?m)^([ \t]*MAN_Peasent_Army_desc:\d*\s*)"[ \t]*$',
            r'\1""',
            text,
        )
        if new_text != text:
            _write_text_meta(fp, new_text, force_bom=True, nl=nl)
            patched += 1

    # 4d. localisation/english/MEN_l_english.yml (L143 unclosed quote)
    fp = out_mod / "localisation/english/MEN_l_english.yml"
    if fp.is_file():
        text, _, nl = _read_text_meta(fp)
        new_text = re.sub(
            r'(?m)^([ \t]*MEN_Princely_Republic_desc:\d*\s*)"[ \t]*$',
            r'\1""',
            text,
        )
        if new_text != text:
            _write_text_meta(fp, new_text, force_bom=True, nl=nl)
            patched += 1

    # 4e. localisation/english/_UN_l_english.yml (L393 missing closing quote)
    fp = out_mod / "localisation/english/_UN_l_english.yml"
    if fp.is_file():
        text, _, nl = _read_text_meta(fp)
        lines = text.split("\n")
        changed = False
        for idx, ln in enumerate(lines):
            if re.match(r"^[ \t]*UN_War_Exhaustion\.8\.A\.d:\d*\s*\"", ln):
                if not ln.rstrip().endswith('"'):
                    lines[idx] = ln.rstrip() + '"'
                    changed = True
        if changed:
            _write_text_meta(fp, "\n".join(lines), force_bom=True, nl=nl)
            patched += 1

    # 4f. localisation/simp_chinese/_Goals_And_Achievements_GUI_l_simp_chinese.yml (L6 stray \§G)
    fp = out_mod / "localisation/simp_chinese/_Goals_And_Achievements_GUI_l_simp_chinese.yml"
    if fp.is_file():
        text, _, nl = _read_text_meta(fp)
        if "\\§G" in text:
            new_text = text.replace("\\§G", "§G")
            _write_text_meta(fp, new_text, force_bom=True, nl=nl)
            patched += 1

    return patched


def _verify_broken_yml_files(out_mod: Path) -> list[str]:
    errs: list[str] = []

    fp = out_mod / "localisation/english/ENG_l_english.yml"
    if fp.is_file():
        text, has_bom, _ = _read_text_meta(fp)
        if not has_bom:
            errs.append("localisation/english/ENG_l_english.yml missing UTF-8 BOM")
        if 'will "reap the whirlwind," as he puts it."' in text:
            errs.append("Unpatched ENG_l_english.yml: unescaped inner quotes on L1814")
        for ln in text.split("\n"):
            s = ln.lstrip()
            if not s.startswith("#") and any(s.startswith(k) for k in ENG_ILLEGAL_APOSTROPHE_KEYS):
                errs.append(f"Unpatched ENG_l_english.yml: illegal apostrophe key active ({s[:50]})")

    fp = out_mod / "localisation/simp_chinese/ENG_l_simp_chinese.yml"
    if fp.is_file():
        text, has_bom, _ = _read_text_meta(fp)
        if not has_bom:
            errs.append("localisation/simp_chinese/ENG_l_simp_chinese.yml missing UTF-8 BOM")
        for ln in text.split("\n"):
            s = ln.lstrip()
            if not s.startswith("#") and any(s.startswith(k) for k in ENG_ILLEGAL_APOSTROPHE_KEYS):
                errs.append(f"Unpatched ENG_l_simp_chinese.yml: illegal apostrophe key active ({s[:50]})")

    fp = out_mod / "localisation/english/MAN_l_english.yml"
    if fp.is_file():
        text, has_bom, _ = _read_text_meta(fp)
        if not has_bom:
            errs.append("localisation/english/MAN_l_english.yml missing UTF-8 BOM")
        if re.search(r'(?m)^[ \t]*MAN_Peasent_Army_desc:\d*\s*"[ \t]*$', text):
            errs.append("Unpatched MAN_l_english.yml: unclosed quote on MAN_Peasent_Army_desc")

    fp = out_mod / "localisation/english/MEN_l_english.yml"
    if fp.is_file():
        text, has_bom, _ = _read_text_meta(fp)
        if not has_bom:
            errs.append("localisation/english/MEN_l_english.yml missing UTF-8 BOM")
        if re.search(r'(?m)^[ \t]*MEN_Princely_Republic_desc:\d*\s*"[ \t]*$', text):
            errs.append("Unpatched MEN_l_english.yml: unclosed quote on MEN_Princely_Republic_desc")

    fp = out_mod / "localisation/english/_UN_l_english.yml"
    if fp.is_file():
        text, has_bom, _ = _read_text_meta(fp)
        if not has_bom:
            errs.append("localisation/english/_UN_l_english.yml missing UTF-8 BOM")
        for ln in text.split("\n"):
            if re.match(r'^[ \t]*UN_War_Exhaustion\.8\.A\.d:\d*\s*"', ln) and not ln.rstrip().endswith('"'):
                errs.append("Unpatched _UN_l_english.yml: missing closing quote on UN_War_Exhaustion.8.A.d")

    fp = out_mod / "localisation/simp_chinese/_Goals_And_Achievements_GUI_l_simp_chinese.yml"
    if fp.is_file():
        text, has_bom, _ = _read_text_meta(fp)
        if not has_bom:
            errs.append("localisation/simp_chinese/_Goals_And_Achievements_GUI_l_simp_chinese.yml missing UTF-8 BOM")
        if "\\§G" in text:
            errs.append("Unpatched _Goals_And_Achievements_GUI_l_simp_chinese.yml: stray \\§G escape sequence")

    return errs


# ---------------------------------------------------------------------------
# Patch 5: Tech-Tree Load Errors
#   - Industry_And_Resources.txt: v2.1.0 restored all 6 POWER_GRID_TECHS with
#     Basic_Electrification_tree in mod/interface/countrytechtreeview.gui
#     (hide patch retired; verifier now confirms active folder={} + gridbox)
#   - LAND_Special_Forces.txt: remove duplicate Static_Line / Airborne edges
#   - interface/countrytechtreeview.gui: comment out dead wmd_folder_tab widget
# ---------------------------------------------------------------------------

def _patch_tech_tree_errors(out_mod: Path) -> int:
    patched = 0

    # 5a. (Retired in v2.1.0: mod/common/technologies/Industry_And_Resources.txt
    #      and mod/interface/countrytechtreeview.gui now wire Basic_Electrification_tree.)

    # 5b. common/technologies/LAND_Special_Forces.txt
    fp = out_mod / "common/technologies/LAND_Special_Forces.txt"
    if fp.is_file():
        text, _, nl = _read_text_meta(fp)
        new_text = text
        # Remove BOTH duplicate cross-tree edges into Specialized_Units_tree:
        # 1) Transport_Plane_1926 -> Static_Line
        # 2) Air_Supply -> Airborne_Training_School
        for parent_tech, target_tech in (
            ("Transport_Plane_1926", "Static_Line"),
            ("Air_Supply", "Airborne_Training_School"),
        ):
            m = re.search(rf"(?m)^([ \t]*{re.escape(parent_tech)}\s*=\s*\{{)", new_text)
            if not m:
                continue
            blk_open = new_text.index("{", m.start())
            blk_close = _find_matching_brace(new_text, blk_open)
            if blk_close < 0:
                continue
            blk = new_text[m.start() : blk_close + 1]
            pm = re.search(
                rf"(?m)^([ \t]*path\s*=\s*\{{[^{{}}]*leads_to_tech\s*=\s*{re.escape(target_tech)}\b[^{{}}]*\}})",
                blk,
            )
            if pm:
                p_commented = (
                    f"\t\t# [Shattered Dawn v2.1.1] Removed duplicate {target_tech} parent edge (rooted in Specialized_Units)\n"
                    + _comment_lines_block(pm.group(1))
                )
                new_blk = blk[: pm.start()] + p_commented + blk[pm.end() :]
                new_text = new_text[: m.start()] + new_blk + new_text[blk_close + 1 :]
        if new_text != text:
            _write_text_meta(fp, new_text, force_bom=False, nl=nl)
            patched += 1

    # 5c. interface/countrytechtreeview.gui
    fp = out_mod / "interface/countrytechtreeview.gui"
    if fp.is_file():
        text, _, nl = _read_text_meta(fp)
        new_text = text
        # Find active (uncommented) buttonType = { ... name = "wmd_folder_tab" ... } using brace matcher
        for bm in reversed(list(re.finditer(r"(?m)^([ \t]*buttonType\s*=\s*\{)", new_text))):
            b_open = new_text.index("{", bm.start())
            b_close = _find_matching_brace(new_text, b_open)
            if b_close < 0:
                continue
            bblk = new_text[bm.start() : b_close + 1]
            bblk_nc = _strip_comments(bblk)
            if re.search(r'\bname\s*=\s*"wmd_folder_tab"', bblk_nc) and "GFX_techtree_wmd_folder_tab" in bblk_nc:
                commented = (
                    "\t\t\t# [Shattered Dawn v2.1.0] Disabled dead off-screen wmd_folder_tab (missing GFX_techtree_wmd_folder_tab)\n"
                    + _comment_lines_block(bblk)
                )
                new_text = new_text[: bm.start()] + commented + new_text[b_close + 1 :]
        if new_text != text:
            _write_text_meta(fp, new_text, force_bom=False, nl=nl)
            patched += 1

    return patched


def _verify_tech_tree_errors(out_mod: Path) -> list[str]:
    errs: list[str] = []

    fp = out_mod / "common/technologies/Industry_And_Resources.txt"
    if fp.is_file():
        text, has_bom, _ = _read_text_meta(fp)
        if has_bom:
            errs.append("common/technologies/Industry_And_Resources.txt must not have UTF-8 BOM")
        nc = _strip_comments(text)
        for tech_id in POWER_GRID_TECHS:
            m = re.search(rf"(?m)^[ \t]*{re.escape(tech_id)}\s*=\s*\{{", nc)
            if not m:
                errs.append(f"Industry_And_Resources.txt missing restored Power Grid tech '{tech_id}'")
                continue
            blk_close = _find_matching_brace(nc, nc.index("{", m.start()))
            if blk_close > 0:
                blk = nc[m.start() : blk_close + 1]
                if not re.search(r"\bfolder\s*=\s*\{[^{}]*\bname\s*=\s*industry_folder\b", blk, re.S):
                    errs.append(
                        f"Industry_And_Resources.txt: restored Power Grid tech '{tech_id}' missing active folder = {{ name = industry_folder ... }}"
                    )

    fp = out_mod / "common/technologies/LAND_Special_Forces.txt"
    if fp.is_file():
        text, has_bom, _ = _read_text_meta(fp)
        if has_bom:
            errs.append("common/technologies/LAND_Special_Forces.txt must not have UTF-8 BOM")
        nc = _strip_comments(text)
        for parent_tech, target_tech in (
            ("Transport_Plane_1926", "Static_Line"),
            ("Air_Supply", "Airborne_Training_School"),
        ):
            m = re.search(rf"(?m)^[ \t]*{re.escape(parent_tech)}\s*=\s*\{{", nc)
            if m:
                blk_close = _find_matching_brace(nc, nc.index("{", m.start()))
                if blk_close > 0 and re.search(rf"\bleads_to_tech\s*=\s*{re.escape(target_tech)}\b", nc[m.start() : blk_close + 1]):
                    errs.append(f"Unpatched LAND_Special_Forces.txt: duplicate {parent_tech} -> {target_tech} path still active")

    fp = out_mod / "interface/countrytechtreeview.gui"
    if fp.is_file():
        text, has_bom, _ = _read_text_meta(fp)
        if has_bom:
            errs.append("interface/countrytechtreeview.gui must not have UTF-8 BOM")
        nc = _strip_comments(text)
        if "GFX_techtree_wmd_folder_tab" in nc:
            errs.append("Unpatched interface/countrytechtreeview.gui: dead wmd_folder_tab still active")
        if not re.search(r'\bname\s*=\s*"Basic_Electrification_tree"', nc):
            errs.append(
                'interface/countrytechtreeview.gui missing active gridboxtype name = "Basic_Electrification_tree"'
            )

    return errs


# ---------------------------------------------------------------------------
# Patch 6: 3 Broken DLC Music Manifests
# ---------------------------------------------------------------------------

def _patch_broken_dlc_music(out_mod: Path) -> int:
    patched = 0
    for rel in BROKEN_DLC_MUSIC_FILES:
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, _ = _read_text_meta(fp)
        if text == DISABLED_MUSIC_STUB and not has_bom:
            continue
        _write_text_meta(fp, DISABLED_MUSIC_STUB, force_bom=False, nl="\n")
        patched += 1
    return patched


def _verify_broken_dlc_music(out_mod: Path) -> list[str]:
    errs: list[str] = []
    for rel in BROKEN_DLC_MUSIC_FILES:
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, _ = _read_text_meta(fp)
        if has_bom:
            errs.append(f"{rel} must not have UTF-8 BOM")
        if re.search(r"\bsong\s*=", _strip_comments(text)):
            errs.append(f"Unpatched {rel}: missing DLC music track definitions still active")
    return errs


# ---------------------------------------------------------------------------
# Patch 7: Missing State Modifier Sprite (interface/_state_modifiers.gfx)
# ---------------------------------------------------------------------------

def _patch_state_modifiers_gfx(out_mod: Path) -> int:
    fp = out_mod / "interface/_state_modifiers.gfx"
    if not fp.is_file():
        return 0
    text, _, nl = _read_text_meta(fp)
    old_tex = "gfx/interface/state_modifiers/modifiers_inefficient_supply_routes.dds"
    new_tex = "gfx/interface/state_modifiers/modifiers_generic_supply.dds"
    if old_tex not in text:
        return 0
    new_text = text.replace(old_tex, new_tex)
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_state_modifiers_gfx(out_mod: Path) -> list[str]:
    fp = out_mod / "interface/_state_modifiers.gfx"
    if not fp.is_file():
        return []
    text, has_bom, _ = _read_text_meta(fp)
    errs: list[str] = []
    if has_bom:
        errs.append("interface/_state_modifiers.gfx must not have UTF-8 BOM")
    if "modifiers_inefficient_supply_routes.dds" in _strip_comments(text):
        errs.append("Unpatched interface/_state_modifiers.gfx: missing modifiers_inefficient_supply_routes.dds still referenced")
    return errs


# ---------------------------------------------------------------------------
# Patch 8: 33 DLC 3D Entity Attachment Errors (gfx/entities/ 0-byte stubs)
# ---------------------------------------------------------------------------

def _patch_dlc_entity_stubs(out_mod: Path) -> int:
    ent_dir = out_mod / "gfx/entities"
    if not ent_dir.is_dir():
        return 0
    patched = 0
    for fname in DLC_ENTITY_ZERO_STUBS:
        fp = ent_dir / fname
        if fp.is_file() and fp.stat().st_size == 0:
            continue
        fp.write_bytes(b"")
        patched += 1
    return patched


def _verify_dlc_entity_stubs(out_mod: Path) -> list[str]:
    ent_dir = out_mod / "gfx/entities"
    if not ent_dir.is_dir():
        return []
    errs: list[str] = []
    for fname in DLC_ENTITY_ZERO_STUBS:
        fp = ent_dir / fname
        if not fp.is_file() or fp.stat().st_size != 0:
            errs.append(f"Missing or non-empty DLC entity stub: gfx/entities/{fname}")
    return errs


# ---------------------------------------------------------------------------
# Patch 9: common/characters/ Small Portrait Fixes
#   - MAN.txt: small portrait for MAN_Zheng_Xiaoxu, MAN_Zhang_Jinghui, MAN_Yu_Zhishan
#     + fix broken GFX_idea_Aisin_Gioro_Xiqia & GFX_idea_Masayuki_Yokoyama
#   - CHI.txt: small portrait for CHI_Chen_Cheng, CHI_He_Yingqin, CHI_Chen_Shaokun, CHI_Dai_Li
#   - All non-DHGE common/characters/*.txt: inject small = "GFX_idea_Generic_Minister"
#     for any character defining advisor = { ... } lacking small =
# ---------------------------------------------------------------------------

def _inject_small_into_char_block(cblk: str, *, ensure_civilian: bool = False) -> str:
    """Inject small = GFX_idea_Generic_Minister into a character block safely."""
    nc = _strip_comments(cblk)
    has_small = bool(re.search(r"\bsmall\s*=", nc))
    if has_small and not ensure_civilian:
        return cblk

    pm = re.search(r"(?m)^([ \t]*portraits\s*=\s*\{)", cblk)
    if not pm:
        # Character lacks portraits = { ... } completely (e.g. DNZ_Julius_Hoppenrath)
        brace_pos = cblk.find("{")
        if brace_pos < 0:
            return cblk
        insert_str = (
            "\n\t\tportraits = {\n"
            "\t\t\tcivilian = {\n"
            f'\t\t\t\tsmall = "{FALLBACK_MINISTER_SPRITE}"\n'
            "\t\t\t}\n"
            "\t\t}"
        )
        return cblk[: brace_pos + 1] + insert_str + cblk[brace_pos + 1 :]

    p_open = cblk.index("{", pm.start())
    p_close = _find_matching_brace(cblk, p_open)
    if p_close < 0:
        return cblk

    pblk = cblk[p_open : p_close + 1]
    new_pblk = pblk

    # Inject small = into each existing sub-block (civilian / army / navy) that lacks small =
    sub_matches = list(re.finditer(r"(?m)^([ \t]*)(civilian|army|navy)\s*=\s*\{", new_pblk))
    if sub_matches:
        # Process from right to left so offsets stay valid
        has_civ = any(sm.group(2) == "civilian" for sm in sub_matches)
        for sm in reversed(sub_matches):
            s_open = new_pblk.index("{", sm.start())
            s_close = _find_matching_brace(new_pblk, s_open)
            if s_close < 0:
                continue
            sblk = new_pblk[s_open : s_close + 1]
            if not re.search(r"\bsmall\s*=", _strip_comments(sblk)):
                indent = sm.group(1)
                ins = f'\n{indent}\tsmall = "{FALLBACK_MINISTER_SPRITE}"'
                new_pblk = new_pblk[: s_open + 1] + ins + new_pblk[s_open + 1 :]
        if ensure_civilian and not has_civ:
            # Also add civilian = { small = ... } for army/navy chars dynamically granted political advisor roles
            civ_block = (
                "\n\t\t\tcivilian = {\n"
                f'\t\t\t\tsmall = "{FALLBACK_MINISTER_SPRITE}"\n'
                "\t\t\t}"
            )
            new_pblk = new_pblk[:1] + civ_block + new_pblk[1:]
    else:
        # Empty portraits = {}
        civ_block = (
            "\n\t\t\tcivilian = {\n"
            f'\t\t\t\tsmall = "{FALLBACK_MINISTER_SPRITE}"\n'
            "\t\t\t}"
        )
        new_pblk = new_pblk[:1] + civ_block + new_pblk[1:]

    if new_pblk == pblk:
        return cblk
    return cblk[:p_open] + new_pblk + cblk[p_close + 1 :]


def _patch_character_file(fp: Path, forced_chars: set[str], fix_man_sprites: bool) -> bool:
    text, _, nl = _read_text_meta(fp)
    new_text = text

    if fix_man_sprites:
        for bad_sp in MAN_BROKEN_SMALL_SPRITES:
            new_text = new_text.replace(f'"{bad_sp}"', f'"{FALLBACK_MINISTER_SPRITE}"')

    # Iterate top-level character definitions inside characters = { ... } (indented by 1 tab)
    matches = list(re.finditer(r"(?m)^\t([A-Za-z0-9_]+)\s*=\s*\{", new_text))
    for cm in reversed(matches):
        cid = cm.group(1)
        c_open = new_text.index("{", cm.start())
        c_close = _find_matching_brace(new_text, c_open)
        if c_close < 0:
            continue
        cblk = new_text[cm.start() : c_close + 1]
        nc = _strip_comments(cblk)
        is_forced = cid in forced_chars
        has_advisor = bool(re.search(r"\badvisor\s*=\s*\{", nc))
        if not is_forced and not has_advisor:
            continue
        if is_forced:
            updated = _inject_small_into_char_block(cblk, ensure_civilian=True)
        else:
            if re.search(r"\bsmall\s*=", nc):
                continue
            updated = _inject_small_into_char_block(cblk, ensure_civilian=False)
        if updated != cblk:
            new_text = new_text[: cm.start()] + updated + new_text[c_close + 1 :]

    if new_text == text:
        return False
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return True


def _collect_dynamic_advisor_targets(out_mod: Path) -> set[str]:
    """Collect all character IDs targeted by add_advisor_role anywhere in out_mod scripts."""
    targets: set[str] = set()
    scan_dirs = (
        out_mod / "common/national_focus",
        out_mod / "events",
        out_mod / "common/decisions",
        out_mod / "common/scripted_effects",
        out_mod / "common/on_actions",
    )
    for sdir in scan_dirs:
        if not sdir.is_dir():
            continue
        for fp in sdir.rglob("*.txt"):
            txt = fp.read_text(encoding="utf-8-sig", errors="ignore")
            if "add_advisor_role" not in txt:
                continue
            nc = _strip_comments(txt)
            for am in re.finditer(r"\badd_advisor_role\s*=\s*\{", nc):
                a_close = _find_matching_brace(nc, am.end() - 1)
                if a_close < 0:
                    continue
                cm = re.search(r"\bcharacter\s*=\s*([A-Za-z0-9_]+)", nc[am.end() - 1 : a_close + 1])
                if cm:
                    targets.add(cm.group(1))
    return targets


def _patch_characters_small_portraits(out_mod: Path) -> int:
    cdir = out_mod / "common/characters"
    if not cdir.is_dir():
        return 0
    dyn_targets = _collect_dynamic_advisor_targets(out_mod)
    patched = 0
    for fp in sorted(cdir.glob("*.txt")):
        fname_l = fp.name.lower()
        if fname_l.startswith("dhge_"):
            continue
        forced: set[str] = set(dyn_targets)
        fix_man = False
        if fname_l == "man.txt":
            forced |= set(MAN_DYNAMIC_ADVISOR_CHARS)
            fix_man = True
        elif fname_l == "chi.txt":
            forced |= set(CHI_DYNAMIC_ADVISOR_CHARS)
        if _patch_character_file(fp, forced_chars=forced, fix_man_sprites=fix_man):
            patched += 1
    return patched


def _verify_characters_small_portraits(out_mod: Path) -> list[str]:
    cdir = out_mod / "common/characters"
    if not cdir.is_dir():
        return []
    dyn_targets = _collect_dynamic_advisor_targets(out_mod)
    errs: list[str] = []
    for fp in sorted(cdir.glob("*.txt")):
        fname_l = fp.name.lower()
        if fname_l.startswith("dhge_"):
            continue
        text, has_bom, _ = _read_text_meta(fp)
        if has_bom:
            errs.append(f"common/characters/{fp.name} must not have UTF-8 BOM")
        nc = _strip_comments(text)
        if fname_l == "man.txt":
            for bad_sp in MAN_BROKEN_SMALL_SPRITES:
                if bad_sp in nc:
                    errs.append(f"Unpatched common/characters/MAN.txt: undefined sprite '{bad_sp}' still present")
        forced = set(dyn_targets)
        if fname_l == "man.txt":
            forced |= set(MAN_DYNAMIC_ADVISOR_CHARS)
        elif fname_l == "chi.txt":
            forced |= set(CHI_DYNAMIC_ADVISOR_CHARS)
        for cm in re.finditer(r"(?m)^\t([A-Za-z0-9_]+)\s*=\s*\{", nc):
            cid = cm.group(1)
            c_open = nc.index("{", cm.start())
            c_close = _find_matching_brace(nc, c_open)
            if c_close < 0:
                continue
            cblk = nc[cm.start() : c_close + 1]
            if cid in forced or re.search(r"\badvisor\s*=\s*\{", cblk):
                if not re.search(r"\bsmall\s*=", cblk):
                    errs.append(f"Unpatched common/characters/{fp.name}: '{cid}' lacks small portrait")
    return errs


# ---------------------------------------------------------------------------
# Patch 10: Bonus DH Runtime Collisions
#   - common/decisions/JAP_decisions.txt: NOT = { tag = RNG } at L1665
#   - events/GER_events.txt: guard GER_POL_NAP.1 and GER_Stahlpakt.2
# ---------------------------------------------------------------------------

def _patch_bonus_runtime_collisions(out_mod: Path) -> int:
    patched = 0

    # 10a. common/decisions/JAP_decisions.txt (L1661-1669)
    fp = out_mod / "common/decisions/JAP_decisions.txt"
    if fp.is_file():
        text, _, nl = _read_text_meta(fp)
        old_blk = (
            "\t\t\tevery_country = {\n"
            "\t\t\t\tlimit = {\n"
            "\t\t\t\t\tis_ally_with = JAP\n"
            "\t\t\t\t}\n"
            "\t\t\t\tgive_military_access = RNG\n"
            "\t\t\t\tRNG = {\n"
            "\t\t\t\t\tgive_military_access = PREV\n"
            "\t\t\t\t}\n"
            "\t\t\t}"
        )
        new_blk = (
            "\t\t\tevery_country = {\n"
            "\t\t\t\tlimit = {\n"
            "\t\t\t\t\tis_ally_with = JAP\n"
            "\t\t\t\t\tNOT = { tag = RNG }\n"
            "\t\t\t\t}\n"
            "\t\t\t\tgive_military_access = RNG\n"
            "\t\t\t\tRNG = {\n"
            "\t\t\t\t\tgive_military_access = PREV\n"
            "\t\t\t\t}\n"
            "\t\t\t}"
        )
        if old_blk in text:
            _write_text_meta(fp, text.replace(old_blk, new_blk, 1), force_bom=False, nl=nl)
            patched += 1

    # 10b. events/GER_events.txt (GER_POL_NAP.1 + GER_Stahlpakt.2)
    fp = out_mod / "events/GER_events.txt"
    if fp.is_file():
        text, _, nl = _read_text_meta(fp)
        new_text = text

        # Guard GER_POL_NAP.1 diplomatic_relation (ROOT is POL, target is GER)
        m_nap = re.search(r"(?m)^country_event\s*=\s*\{\s*\n\s*id\s*=\s*GER_POL_NAP\.1\b", new_text)
        if m_nap:
            e_open = new_text.index("{", m_nap.start())
            e_close = _find_matching_brace(new_text, e_open)
            if e_close > 0:
                eblk = new_text[m_nap.start() : e_close + 1]
                if "has_non_aggression_pact_with" not in _strip_comments(eblk):
                    old_rel = (
                        "\t\tdiplomatic_relation = {\n"
                        "\t\t\tcountry = GER\n"
                        "\t\t\trelation = non_aggression_pact\n"
                        "\t\t\tactive = yes\n"
                        "\t\t}"
                    )
                    new_rel = (
                        "\t\tif = {\n"
                        "\t\t\tlimit = {\n"
                        "\t\t\t\tNOT = { has_non_aggression_pact_with = GER }\n"
                        "\t\t\t}\n"
                        "\t\t\tdiplomatic_relation = {\n"
                        "\t\t\t\tcountry = GER\n"
                        "\t\t\t\trelation = non_aggression_pact\n"
                        "\t\t\t\tactive = yes\n"
                        "\t\t\t}\n"
                        "\t\t}"
                    )
                    if old_rel in eblk:
                        eblk = eblk.replace(old_rel, new_rel, 1)
                        new_text = new_text[: m_nap.start()] + eblk + new_text[e_close + 1 :]

        # Guard GER_Stahlpakt.2 add_to_faction = ITA (GER scope)
        m_sp = re.search(r"(?m)^news_event\s*=\s*\{\s*\n\s*id\s*=\s*GER_Stahlpakt\.2\b", new_text)
        if m_sp:
            e_open = new_text.index("{", m_sp.start())
            e_close = _find_matching_brace(new_text, e_open)
            if e_close > 0:
                eblk = new_text[m_sp.start() : e_close + 1]
                if "has_war_with = ITA" not in _strip_comments(eblk):
                    old_add = "\t\t\t\tadd_to_faction = ITA"
                    new_add = (
                        "\t\t\t\tif = {\n"
                        "\t\t\t\t\tlimit = {\n"
                        "\t\t\t\t\t\tNOT = { has_war_with = ITA }\n"
                        "\t\t\t\t\t\tITA = {\n"
                        "\t\t\t\t\t\t\texists = yes\n"
                        "\t\t\t\t\t\t\tNOT = { is_in_faction_with = GER }\n"
                        "\t\t\t\t\t\t}\n"
                        "\t\t\t\t\t}\n"
                        "\t\t\t\t\tadd_to_faction = ITA\n"
                        "\t\t\t\t}"
                    )
                    if old_add in eblk:
                        eblk = eblk.replace(old_add, new_add, 1)
                        new_text = new_text[: m_sp.start()] + eblk + new_text[e_close + 1 :]

        # Guard 1933 Weimar GER events from firing during Act II Jumpstart / Cold War
        for ev_id in (
            "GER_Reichskanzler_Hitler.1",
            "GER_Machtergreifung.1",
            "GER_Enabling_Act.0",
            "GER_SA_Purge.1",
            "GER_Death_of_Hindenburg.0",
        ):
            m_ev = re.search(rf"(?m)^country_event\s*=\s*\{{\s*\n\s*id\s*=\s*{re.escape(ev_id)}\b", new_text)
            if not m_ev:
                continue
            e_open = new_text.index("{", m_ev.start())
            e_close = _find_matching_brace(new_text, e_open)
            if e_close < 0:
                continue
            eblk = new_text[m_ev.start() : e_close + 1]
            if "DHGE_act2_jumpstart" in _strip_comments(eblk):
                continue
            m_trig = re.search(r"(?m)^(\ttrigger\s*=\s*\{)", eblk)
            if m_trig:
                ins = (
                    "\n\t\tNOT = { has_global_flag = DHGE_act2_active }"
                    "\n\t\tNOT = { has_global_flag = DHGE_act2_jumpstart }"
                )
                eblk = eblk[: m_trig.end()] + ins + eblk[m_trig.end() :]
            else:
                m_ito = re.search(r"(?m)^(\tis_triggered_only\s*=\s*yes[^\n]*)", eblk)
                if m_ito:
                    ins = (
                        "\n\ttrigger = {"
                        "\n\t\tNOT = { has_global_flag = DHGE_act2_active }"
                        "\n\t\tNOT = { has_global_flag = DHGE_act2_jumpstart }"
                        "\n\t}"
                    )
                    eblk = eblk[: m_ito.end()] + ins + eblk[m_ito.end() :]
            new_text = new_text[: m_ev.start()] + eblk + new_text[e_close + 1 :]

        if new_text != text:
            _write_text_meta(fp, new_text, force_bom=False, nl=nl)
            patched += 1

    return patched


def _verify_bonus_runtime_collisions(out_mod: Path) -> list[str]:
    errs: list[str] = []

    fp = out_mod / "common/decisions/JAP_decisions.txt"
    if fp.is_file():
        text, has_bom, _ = _read_text_meta(fp)
        if has_bom:
            errs.append("common/decisions/JAP_decisions.txt must not have UTF-8 BOM")
        nc = _strip_comments(text)
        if re.search(
            r"every_country\s*=\s*\{\s*limit\s*=\s*\{\s*is_ally_with\s*=\s*JAP\s*\}\s*give_military_access\s*=\s*RNG",
            nc,
        ):
            errs.append("Unpatched common/decisions/JAP_decisions.txt: missing NOT = { tag = RNG } guard on give_military_access")

    fp = out_mod / "events/GER_events.txt"
    if fp.is_file():
        text, has_bom, _ = _read_text_meta(fp)
        if has_bom:
            errs.append("events/GER_events.txt must not have UTF-8 BOM")
        nc = _strip_comments(text)
        m_nap = re.search(r"(?m)^country_event\s*=\s*\{\s*\n\s*id\s*=\s*GER_POL_NAP\.1\b", nc)
        if m_nap:
            e_close = _find_matching_brace(nc, nc.index("{", m_nap.start()))
            if e_close > 0 and "has_non_aggression_pact_with" not in nc[m_nap.start() : e_close + 1]:
                errs.append("Unpatched events/GER_events.txt: GER_POL_NAP.1 lacks has_non_aggression_pact_with guard")
        m_sp = re.search(r"(?m)^news_event\s*=\s*\{\s*\n\s*id\s*=\s*GER_Stahlpakt\.2\b", nc)
        if m_sp:
            e_close = _find_matching_brace(nc, nc.index("{", m_sp.start()))
            if e_close > 0 and "has_war_with = ITA" not in nc[m_sp.start() : e_close + 1]:
                errs.append("Unpatched events/GER_events.txt: GER_Stahlpakt.2 lacks NOT = { has_war_with = ITA } guard")
        for ev_id in (
            "GER_Reichskanzler_Hitler.1",
            "GER_Machtergreifung.1",
            "GER_Enabling_Act.0",
            "GER_SA_Purge.1",
            "GER_Death_of_Hindenburg.0",
        ):
            m_ev = re.search(rf"(?m)^country_event\s*=\s*\{{\s*\n\s*id\s*=\s*{re.escape(ev_id)}\b", nc)
            if m_ev:
                e_close = _find_matching_brace(nc, nc.index("{", m_ev.start()))
                if e_close > 0 and "DHGE_act2_jumpstart" not in nc[m_ev.start() : e_close + 1]:
                    errs.append(f"Unpatched events/GER_events.txt: {ev_id} lacks DHGE_act2_jumpstart guard")

    return errs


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


def _patch_chief_executive_zh_loc(out_mod: Path) -> int:
    """Fix untranslated English 'Chief Executive' directly in DH replace/traits_l_simp_chinese.yml (avoids replace/ load-order collision)."""
    fp = out_mod / "localisation/simp_chinese/replace/traits_l_simp_chinese.yml"
    if not fp.is_file():
        return 0
    text, _, nl = _read_text_meta(fp)
    old = ' POSITION_Chief_Executive: "§WChief Executive§!"'
    new = ' POSITION_Chief_Executive: "§W执政§!"'
    if old in text:
        _write_text_meta(fp, text.replace(old, new, 1), force_bom=True, nl=nl)
        return 1
    return 0


def _verify_chief_executive_zh_loc(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "localisation/simp_chinese/replace/traits_l_simp_chinese.yml"
    if fp.is_file():
        text, has_bom, _ = _read_text_meta(fp)
        if not has_bom:
            errs.append("localisation/simp_chinese/replace/traits_l_simp_chinese.yml missing UTF-8 BOM")
        if 'POSITION_Chief_Executive: "§WChief Executive§!"' in text:
            errs.append("Unpatched traits_l_simp_chinese.yml: POSITION_Chief_Executive still English")
        elif 'POSITION_Chief_Executive: "§W执政§!"' not in text:
            errs.append("traits_l_simp_chinese.yml missing Chinese POSITION_Chief_Executive = 执政")
    return errs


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
# Patch 11 (v2.2.0-rc4): Historical Anschluss peace + SCW faction lock +
#   all 18 missing aircraft attachment nodes + SPA SCW Chinese idea names
# ---------------------------------------------------------------------------

# Verified by full binary pdxmesh [locator + [skeleton + entity locator audit
# across ALL 704 REL/MOD entities (aircraft + tanks/armor + ships + vehicles + buildings)
AIRCRAFT_MISSING_NODE_RULES: dict[str, dict[str, tuple[str, ...]]] = {
    "gfx/entities/DH_aircraft.asset": {
        "jet_plane_entity": ("bomb",),
        "ENG_jet_plane_entity": ("bomb",),
        "GER_jet_plane_entity": ("bomb",),
        "GER_Fighter_equipment_1945_entity": ("bomb",),
        "GER_cv_Attacker_equipment_entity": ("bomb",),
        "GER_Attacker_equipment_entity": ("bomb",),
        "SOV_light_plane_entity": ("root",),
        "SOV_medium_plane_entity": ("engine2",),
        "SOV_heavy_plane_entity": ("bomb", "engine1", "engine2", "engine3", "engine4"),
    },
    "gfx/entities/DH_aircraft_SOV.asset": {
        "SOV_Fighter_Bomber_equipment_1933_entity": ("root", "gun1", "gun2"),
        "SOV_Tactical_Bomber_equipment_1936_entity": ("bomb", "engine1", "engine2"),
        "SOV_Strategic_Bomber_equipment_1940_entity": ("bomb", "engine3", "engine4"),
    },
}

# Strip rules: meshes have NO matching [locator/[skeleton entry (omitting node attaches particle to entity origin)
ENTITY_MISSING_NODE_STRIP_RULES: dict[str, dict[str, tuple[str, ...]]] = {
    **AIRCRAFT_MISSING_NODE_RULES,
    "gfx/entities/DH_armor_GER.asset": {
        # GER_A7V.mesh and all 13 cloned GER tank meshes (PzIII/PzV/PzVI/PzVIB/Leopard/Ru251/E50/E50M/Leopard_1/E75/PzVIII)
        # export 0 [locator entries; fixing GER_heavy_armor_entity resolves all 14 entities (773 live-log errors).
        "GER_heavy_armor_entity": ("exhaust", "left_tracks", "right_tracks", "barrel"),
    },
    # Patch 20 (v2.2.2 — N6 Redline): Maya DAG export bug ('back_mid|head|head' locator / 'back_mid_head' bone, NO 'head')
    "gfx/entities/DH_infantry_DEN.asset": {
        # 20 AAT DLC entities (NOR/SWE/FIN/DEN_snow) clone DEN_infantry_entity using meshes with 'head' (no 'back_mid_head');
        # stripping node="head" resolves DEN_infantry_entity (28 live v2.2.1 errors) without breaking any DLC cloner.
        "DEN_infantry_entity": ("head",),
    },
    "gfx/entities/DH_infantry_ITA.asset": {
        # ITA_bersaglieri/mountaineers/blackshirts/ascari.mesh share the exact same Maya DAG export defect (no 'head');
        # fixing both roots resolves all 12 Italian infantry/mountaineer/militia/garrison entities cleanly.
        "ITA_light_infantry_entity": ("head",),
        "ITA_light_infantry_2_entity": ("head",),
    },
}

# Remap rules: exact locator typos where the target [locator or entity locator={} exists on disk
ENTITY_MISSING_NODE_REMAP_RULES: dict[str, dict[str, tuple[tuple[str, str], ...]]] = {
    "gfx/entities/DH_armor.asset": {
        "SOV_heavy_armor_1941_entity": (
            ("exhaust1", "exhaust_1"),
            ("exhaust2", "exhaust_2"),
        ),
        "commonwealth_gfx_medium_armor_entity": (
            ("exhaust", "left_exhaust"),
        ),
    },
    "gfx/entities/DH_armor_GER.asset": {
        "GER_heavy_armor_1936_entity": (
            ("exhaust", "exhaust_fx"),
            ("left_tracks", "left_tracks_fx"),
            ("right_tracks", "right_tracks_fx"),
        ),
    },
    "gfx/entities/DH_buildings.asset": {
        "building_naval_base_1": (
            ("damage_01", "damage_locator_01"),
            ("damage_02", "damage_locator_02"),
        ),
        "building_naval_base_2": (
            ("damage_01", "damage_locator_01"),
            ("damage_02", "damage_locator_02"),
            ("damage_03", "damage_locator_03"),
        ),
        "building_naval_base_3": (
            ("damage_01", "damage_locator_01"),
            ("damage_02", "damage_locator_02"),
            ("damage_03", "damage_locator_03"),
        ),
    },
}

SPA_ZH_IDEA_REPLACEMENTS: tuple[tuple[str, str], ...] = (
    (' SPA_La_Guerra_Civil: "¡La Guerra Civil!"', ' SPA_La_Guerra_Civil: "西班牙内战！"'),
    (
        ' SPA_La_Guerra_Civil_desc: "Spain is engulfed in a brutal civil war, tearing apart families, communities, and the very fabric of the nation. Every resource is devoted to the struggle—factories converted to produce weapons, fields worked by whoever remains, and entire cities turned into battlegrounds.\\n\\nMorale rises and falls with each victory or defeat, but for both sides, there is no turning back. The war will not end until one vision of Spain triumphs completely, no matter the cost."',
        ' SPA_La_Guerra_Civil_desc: "西班牙正深陷残酷的内战之中，家庭、社区与国家肌理都被撕裂。一切资源皆投入厮杀——工厂转产军械，田野只剩留守者耕作，整座整座的城市化为焦土战场。\\n\\n胜负交替牵动着士气起伏，但对双方而言都已没有退路。无论代价几何，唯有其中一方彻底胜出，这场战争才会画上句号。"',
    ),
    (' SPA_Armed_Masses: "Armed Masses"', ' SPA_Armed_Masses: "武装民众"'),
    (' SPA_Disorganised_Command_Structure: "Disorganised Command Structure"', ' SPA_Disorganised_Command_Structure: "混乱的指挥体系"'),
    (' SPA_Popular_Front: "The Popular Front"', ' SPA_Popular_Front: "人民阵线"'),
    (' SPA_No_Pasaran: "¡No Pasarán!"', ' SPA_No_Pasaran: "绝不让他们通过！"'),
    (' SPA_Soviet_Military_Leadership: "Soviet Military Leadership"', ' SPA_Soviet_Military_Leadership: "苏联军事指挥团"'),
    (' SPA_Soviet_Political_Leadership: "Soviet Political Leadership"', ' SPA_Soviet_Political_Leadership: "苏联政治顾问团"'),
    (' SPA_The_Army_Is_With_Us: "The Army Is With Us"', ' SPA_The_Army_Is_With_Us: "军队与我们同在"'),
    (' SPA_The_Church_Is_With_Us: "The Church Is With Us"', ' SPA_The_Church_Is_With_Us: "教会与我们同在"'),
    (' SPA_Military_Power_Struggles: "Military Power Struggles"', ' SPA_Military_Power_Struggles: "军方权力倾轧"'),
    (' SPA_Civil_War_Scars: "Scars of the Civil War"', ' SPA_Civil_War_Scars: "内战创伤"'),
    (' SPA_Disorganized_Army: "Disorganized Army"', ' SPA_Disorganized_Army: "纪律涣散的军队"'),
    (' SPA_Spanish_Civil_War_Modifier: "Roaring Chaos"', ' SPA_Spanish_Civil_War_Modifier: "内战动荡"'),
    (' SPA_Nationalists_Chosen: "Support the Nationalists"', ' SPA_Nationalists_Chosen: "支持国民军"'),
    (' SPA_Republicans_Chosen: "Support the Republicans"', ' SPA_Republicans_Chosen: "支持共和军"'),
    (
        ' SPA_The_Army_Is_With_Us_desc: "The Army is the most powerful institution of the Spanish State after the triumph of the Nationalists in the Civil War. The officer corps, now a key position in the government, has been united by years of Caudillo-led advocacy and protects the principles that brought victory to the Nationalist cause. But the Army’s obligations have not ended with the Francisco Franco’s victory. The Republican opposition has been defeated, but the country is still deeply divided and requires a continued military presence to maintain stability and to prevent the resumption of old political disputes. So long as the Army remains united behind the Nationalist government, it will continue to serve as both the shield of Spain and the foundation upon which the stability of the new order depends."',
        ' SPA_The_Army_Is_With_Us_desc: "在国民军赢得内战之后，军队成为西班牙国最具权势的支柱机构。在考迪罗多年号召下团结起来的军官团身居政府要津，捍卫着为国民军赢得胜利的各项原则。然而军队的使命并未随着佛朗哥的胜利而终结：共和派反对力量虽已败北，全国仍深陷裂痕，亟需持续的军事威慑来维持秩序、防止旧有政治纷争卷土重来。"',
    ),
    (
        ' SPA_The_Church_Is_With_Us_desc: "The Catholic Church emerged from the Civil War as one of the strongest pillars of the new Spanish State. After years of anti-clerical violence, the clergy openly supports our government, regarding it as the defender of the faith and the restorer of Spain\'s traditional values. Religious orders have returned to education, public life has once again come under Catholic influence, and the Church lends its authority to the legitimacy of our rule. In return, the State safeguards its privileges and protects its place within Spanish society. As long as this alliance endures, the Church will remain a powerful force for national unity and resistance against the godless Bolshevism that once threatened to tear Spain apart."',
        ' SPA_The_Church_Is_With_Us_desc: "天主教会历经内战洗礼后，成为新西班牙国最稳固的柱石之一。在多年反教权动荡之后，神职界公开拥护我国政府，视其为信仰的捍卫者与西班牙传统价值的复兴者。修会重返教育体系，公共生活再度回归天主教影响，而国家亦保障教会的特权与社会地位。"',
    ),
    (
        ' SPA_Civil_War_Scars_desc: "The clamour of guns has ceased, but the scars of the Civil War are everywhere in Spain. Communities are shattered, transport and industrial infrastructure is struggling to recover, and millions of families are still carrying the burden of grief. Political divisions run deep, long-held loyalties and animosities are not easily dispelled. While the Nationalists have succeeded in triumph, as difficult as achieving victory in the conflict will be administering a nation tired of prolonged warfare. Reconstruction requires resources that could otherwise strengthen the army or expand industry, while internal security must remain paramount to prevent unrest from flaring up once again. Spain may have emerged united under a single banner, but true stability will take time. Until the wounds of the Civil War begin to heal, the nation cannot fully devote itself to its ambitions abroad."',
        ' SPA_Civil_War_Scars_desc: "枪炮的轰鸣业已沉寂，但内战的伤痕遍布西班牙全境。基层社区支离破碎，交通与工业基础设施艰难复苏，无数家庭仍背负着丧亲之痛。在战争创伤真正愈合之前，国家难以将全部力量投向海外雄图。"',
    ),
    (
        ' SPA_Disorganized_Army_desc: "The Army is in chaos. The rank and file mutiny and desert in large numbers, and those who remain often refuse to go on the offensive. Meanwhile, the military commanders scheme against each other and the government, eager to use their troops for their own selfish gain. There have even been scattered reports of different units fighting each other in open combat. This chaos has left the Army incapable of doing any real military work, much less defending our great nation. We must reassert discipline in the ranks and bring the generals back into line, by force if necessary, before our nation is picked apart."',
        ' SPA_Disorganized_Army_desc: "军队正陷入一片混乱。士兵哗变与逃兵屡禁不止，留守官兵往往拒绝执行进攻命令；与此同时，将领们彼此倾轧、图谋私利，甚至传出不同部队公开火并的报告。我们必须铁腕整肃军纪，将失控的将领重新纳入指挥体系。"',
    ),
)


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


def _patch_entity_missing_nodes(out_mod: Path) -> int:
    """Fix all verified missing pdxmesh/entity locator references across ALL DH gfx/entities/*.asset."""
    patched = 0
    all_rels = sorted(set(ENTITY_MISSING_NODE_STRIP_RULES) | set(ENTITY_MISSING_NODE_REMAP_RULES))
    for rel in all_rels:
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, _, nl = _read_text_meta(fp)
        new_text = text

        for ename, missing_nodes in ENTITY_MISSING_NODE_STRIP_RULES.get(rel, {}).items():
            m = re.search(
                rf'(?m)^entity\s*=\s*\{{\s*\n[ \t]*name\s*=\s*"{re.escape(ename)}"',
                new_text,
            )
            if not m:
                continue
            e_open = new_text.index("{", m.start())
            e_close = _find_matching_brace(new_text, e_open)
            if e_close < 0:
                continue
            eblk = new_text[m.start() : e_close + 1]
            orig_blk = eblk
            for node_name in missing_nodes:
                eblk = re.sub(rf'node\s*=\s*"{re.escape(node_name)}"[ \t]+', "", eblk)
                eblk = re.sub(rf'[ \t]*node\s*=\s*"{re.escape(node_name)}"(?=\}})', "", eblk)
            if eblk != orig_blk:
                new_text = new_text[: m.start()] + eblk + new_text[e_close + 1 :]

        for ename, remaps in ENTITY_MISSING_NODE_REMAP_RULES.get(rel, {}).items():
            m = re.search(
                rf'(?m)^entity\s*=\s*\{{\s*\n[ \t]*name\s*=\s*"{re.escape(ename)}"',
                new_text,
            )
            if not m:
                continue
            e_open = new_text.index("{", m.start())
            e_close = _find_matching_brace(new_text, e_open)
            if e_close < 0:
                continue
            eblk = new_text[m.start() : e_close + 1]
            orig_blk = eblk
            for old_node, new_node in remaps:
                eblk = re.sub(
                    rf'(node\s*=\s*"){re.escape(old_node)}(")',
                    rf"\g<1>{new_node}\g<2>",
                    eblk,
                )
            if eblk != orig_blk:
                new_text = new_text[: m.start()] + eblk + new_text[e_close + 1 :]

        if new_text != text:
            _write_text_meta(fp, new_text, force_bom=False, nl=nl)
            patched += 1
    return patched


def _verify_entity_missing_nodes(out_mod: Path) -> list[str]:
    errs: list[str] = []
    all_rels = sorted(set(ENTITY_MISSING_NODE_STRIP_RULES) | set(ENTITY_MISSING_NODE_REMAP_RULES))
    for rel in all_rels:
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, _ = _read_text_meta(fp)
        if has_bom:
            errs.append(f"{rel} must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append(f"{rel} has unbalanced braces")
        nc = _strip_comments(text)
        for ename, missing_nodes in ENTITY_MISSING_NODE_STRIP_RULES.get(rel, {}).items():
            m = re.search(
                rf'(?m)^entity\s*=\s*\{{\s*\n[ \t]*name\s*=\s*"{re.escape(ename)}"',
                nc,
            )
            if not m:
                continue
            e_open = nc.index("{", m.start())
            e_close = _find_matching_brace(nc, e_open)
            if e_close < 0:
                continue
            eblk = nc[m.start() : e_close + 1]
            for node_name in missing_nodes:
                if re.search(rf'node\s*=\s*"{re.escape(node_name)}"', eblk):
                    errs.append(f'Unpatched {rel}: {ename} still references missing node="{node_name}"')
        for ename, remaps in ENTITY_MISSING_NODE_REMAP_RULES.get(rel, {}).items():
            m = re.search(
                rf'(?m)^entity\s*=\s*\{{\s*\n[ \t]*name\s*=\s*"{re.escape(ename)}"',
                nc,
            )
            if not m:
                continue
            e_open = nc.index("{", m.start())
            e_close = _find_matching_brace(nc, e_open)
            if e_close < 0:
                continue
            eblk = nc[m.start() : e_close + 1]
            for old_node, new_node in remaps:
                if re.search(rf'node\s*=\s*"{re.escape(old_node)}"', eblk):
                    errs.append(
                        f'Unpatched {rel}: {ename} still references missing node="{old_node}" (expected "{new_node}")'
                    )
    return errs


def _patch_aircraft_missing_nodes(out_mod: Path) -> int:
    return _patch_entity_missing_nodes(out_mod)


def _verify_aircraft_missing_nodes(out_mod: Path) -> list[str]:
    return _verify_entity_missing_nodes(out_mod)


def _patch_spa_zh_ideas(out_mod: Path) -> int:
    """Translate remaining English Spanish Civil War spirit names/descriptions in SPA_l_simp_chinese.yml."""
    fp = out_mod / "localisation/simp_chinese/SPA_l_simp_chinese.yml"
    if not fp.is_file():
        return 0
    text, _, nl = _read_text_meta(fp)
    new_text = text
    for old_ln, new_ln in SPA_ZH_IDEA_REPLACEMENTS:
        if old_ln in new_text:
            new_text = new_text.replace(old_ln, new_ln, 1)
    if new_text != text:
        _write_text_meta(fp, new_text, force_bom=True, nl=nl)
        return 1
    return 0


def _verify_spa_zh_ideas(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "localisation/simp_chinese/SPA_l_simp_chinese.yml"
    if fp.is_file():
        text, has_bom, _ = _read_text_meta(fp)
        if not has_bom:
            errs.append("localisation/simp_chinese/SPA_l_simp_chinese.yml missing UTF-8 BOM")
        for old_ln, _ in SPA_ZH_IDEA_REPLACEMENTS:
            if old_ln in text:
                key = old_ln.strip().split(":", 1)[0]
                errs.append(f"Unpatched SPA_l_simp_chinese.yml: {key} still English")
    return errs


# ---------------------------------------------------------------------------
# Patch 12 (v2.0.1): SCW residual NOT guards + HOI4 1.20 factions/manifests +
#   base tag typos, duplicate formables & cosmetic tag collisions
# ---------------------------------------------------------------------------

FACTION_MANIFEST_TARGETS: tuple[tuple[str, int, int], ...] = (
    ("faction_manifest_defend_democracy", 100, 45),
    ("faction_manifest_establish_the_new_order", 500, 320),
    ("faction_manifest_create_the_third_rome", 250, 110),
    ("faction_manifest_spread_the_revolution", 30, 14),
    ("faction_manifest_asia_for_asiatics", 500, 220),
)

DISABLED_DUPLICATE_BASE_FORMABLES: tuple[str, ...] = (
    "Formable_TRC",
    "Formable_SCN",
    "Formable_BLT",
    "Formable_CLT",
    "Formable_PRB",  # Patch 33 (v2.7.0): superseded by DHGE_dec_form_31 (DHGE_FORM_PERU_BOLIVIA)
)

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


def _patch_factions_120_rules_and_manifests(out_mod: Path) -> int:
    """Fix HOI4 1.20 faction rules, templates, manifesto denominators, and United Front collection."""
    patched = 0

    # 12b-1. common/factions/rules/goverment_in_exile_rules.txt
    fp_gie = out_mod / "common/factions/rules/goverment_in_exile_rules.txt"
    if fp_gie.is_file():
        text, _, nl = _read_text_meta(fp_gie)
        old_gie = "has_faction_template = faction_template_the_little_entente"
        new_gie = "has_faction_template = faction_template_FACTION_Entente"
        if old_gie in text:
            _write_text_meta(fp_gie, text.replace(old_gie, new_gie), force_bom=False, nl=nl)
            patched += 1

    # 12b-2. common/factions/rules/joining_rules.txt
    fp_join = out_mod / "common/factions/rules/joining_rules.txt"
    if fp_join.is_file():
        text, _, nl = _read_text_meta(fp_join)
        old_join = "has_faction_template = faction_template_allies"
        new_join = "has_faction_template = faction_template_FACTION_Entente"
        if old_join in text:
            _write_text_meta(fp_join, text.replace(old_join, new_join), force_bom=False, nl=nl)
            patched += 1

    # 12b-3. common/factions/rules/dismissal_rules.txt (remove duplicate ai_will_do in dismissal_rule_offensive_war)
    fp_dis = out_mod / "common/factions/rules/dismissal_rules.txt"
    if fp_dis.is_file():
        text, _, nl = _read_text_meta(fp_dis)
        m = re.search(r"(?m)^dismissal_rule_offensive_war\s*=\s*\{", text)
        if m:
            b_open = text.index("{", m.start())
            b_close = _find_matching_brace(text, b_open)
            if b_close > 0:
                blk = text[m.start() : b_close + 1]
                old_dup = (
                    "\tdismiss_member_trigger = {\n"
                    "\t\thas_offensive_war_without_friend = FROM\n"
                    "\t}\n"
                    "\tai_will_do = {\n"
                    "\t\tbase = 0\n"
                    "\t}\n"
                    "}"
                )
                new_dup = (
                    "\tdismiss_member_trigger = {\n"
                    "\t\thas_offensive_war_without_friend = FROM\n"
                    "\t}\n"
                    "}"
                )
                if old_dup in blk:
                    new_blk = blk.replace(old_dup, new_dup, 1)
                    new_text = text[: m.start()] + new_blk + text[b_close + 1 :]
                    _write_text_meta(fp_dis, new_text, force_bom=False, nl=nl)
                    patched += 1

    # 12b-4. common/factions/templates/german_factions.txt (remove dismissal_rule_offensive_war)
    fp_ger_fac = out_mod / "common/factions/templates/german_factions.txt"
    if fp_ger_fac.is_file():
        text, _, nl = _read_text_meta(fp_ger_fac)
        new_text = text
        for tpl in ("faction_template_FACTION_Axis_Powers", "faction_template_FACTION_Pacte_Oriental"):
            m = re.search(rf"(?m)^{tpl}\s*=\s*\{{", new_text)
            if not m:
                continue
            b_open = new_text.index("{", m.start())
            b_close = _find_matching_brace(new_text, b_open)
            if b_close < 0:
                continue
            blk = new_text[m.start() : b_close + 1]
            new_blk = re.sub(r"(?m)^[ \t]*dismissal_rule_offensive_war[ \t]*\n", "", blk)
            if new_blk != blk:
                new_text = new_text[: m.start()] + new_blk + new_text[b_close + 1 :]
        if new_text != text:
            _write_text_meta(fp_ger_fac, new_text, force_bom=False, nl=nl)
            patched += 1

    # 12b-5. common/factions/templates/japanese_factions.txt (allow independent Asian/Pacific allies like SIA)
    fp_jap_fac = out_mod / "common/factions/templates/japanese_factions.txt"
    if fp_jap_fac.is_file():
        text, _, nl = _read_text_meta(fp_jap_fac)
        m = re.search(r"(?m)^faction_template_FACTION_Toa_Shin_Chitsujo\s*=\s*\{", text)
        if m:
            b_open = text.index("{", m.start())
            b_close = _find_matching_brace(text, b_open)
            if b_close > 0:
                blk = text[m.start() : b_close + 1]
                if "joining_rule_puppets_only" in blk:
                    new_blk = blk.replace(
                        "joining_rule_puppets_only",
                        "joining_rule_asia_pacific_ocenania_only",
                    )
                    new_text = text[: m.start()] + new_blk + text[b_close + 1 :]
                    _write_text_meta(fp_jap_fac, new_text, force_bom=False, nl=nl)
                    patched += 1

    # 12b-6. common/factions/goals/faction_manifests.txt (recalibrate denominators to 1,815-state / 119-country map)
    fp_man = out_mod / "common/factions/goals/faction_manifests.txt"
    if fp_man.is_file():
        text, _, nl = _read_text_meta(fp_man)
        new_text = text
        for mname, old_val, new_val in FACTION_MANIFEST_TARGETS:
            m = re.search(rf"(?m)^{mname}\s*=\s*\{{", new_text)
            if not m:
                continue
            b_open = new_text.index("{", m.start())
            b_close = _find_matching_brace(new_text, b_open)
            if b_close < 0:
                continue
            blk = new_text[m.start() : b_close + 1]
            new_blk = re.sub(
                rf"(?m)^([ \t]*total_amount\s*=\s*){old_val}\b",
                rf"\g<1>{new_val}",
                blk,
                count=1,
            )
            if new_blk != blk:
                new_text = new_text[: m.start()] + new_blk + new_text[b_close + 1 :]
        if new_text != text:
            _write_text_meta(fp_man, new_text, force_bom=False, nl=nl)
            patched += 1

    # 12b-7. common/collections/collections.txt (count PRC/allied Chinese cores for CHI United Front manifesto)
    fp_col = out_mod / "common/collections/collections.txt"
    if fp_col.is_file():
        text, _, nl = _read_text_meta(fp_col)
        m = re.search(r"(?m)^china_core_states_controlled_by_faction_leader_ideology\s*=\s*\{", text)
        if m:
            b_open = text.index("{", m.start())
            b_close = _find_matching_brace(text, b_open)
            if b_close > 0:
                blk = text[m.start() : b_close + 1]
                old_chk = (
                    "\t\t\tcontroller = {\n"
                    "\t\t\t\tfaction_leader = {\n"
                    "\t\t\t\t\thas_government = PREV\n"
                    "\t\t\t\t}\n"
                    "\t\t\t}"
                )
                new_chk = (
                    "\t\t\tcontroller = {\n"
                    "\t\t\t\tfaction_leader = {\n"
                    "\t\t\t\t\tOR = {\n"
                    "\t\t\t\t\t\ttag = PREV\n"
                    "\t\t\t\t\t\tis_ally_with = PREV\n"
                    "\t\t\t\t\t}\n"
                    "\t\t\t\t}\n"
                    "\t\t\t}"
                )
                if old_chk in blk:
                    new_blk = blk.replace(old_chk, new_chk, 1)
                    new_text = text[: m.start()] + new_blk + text[b_close + 1 :]
                    _write_text_meta(fp_col, new_text, force_bom=False, nl=nl)
                    patched += 1

    return patched


def _verify_factions_120_rules_and_manifests(out_mod: Path) -> list[str]:
    errs: list[str] = []

    fp_gie = out_mod / "common/factions/rules/goverment_in_exile_rules.txt"
    if fp_gie.is_file():
        text, has_bom, _ = _read_text_meta(fp_gie)
        if has_bom:
            errs.append("common/factions/rules/goverment_in_exile_rules.txt must not have UTF-8 BOM")
        nc = _strip_comments(text)
        if "faction_template_the_little_entente" in nc:
            errs.append("Unpatched goverment_in_exile_rules.txt: dangling faction_template_the_little_entente")

    fp_join = out_mod / "common/factions/rules/joining_rules.txt"
    if fp_join.is_file():
        text, has_bom, _ = _read_text_meta(fp_join)
        if has_bom:
            errs.append("common/factions/rules/joining_rules.txt must not have UTF-8 BOM")
        nc = _strip_comments(text)
        if re.search(r"\bfaction_template_allies\b", nc):
            errs.append("Unpatched joining_rules.txt: dangling faction_template_allies")

    fp_dis = out_mod / "common/factions/rules/dismissal_rules.txt"
    if fp_dis.is_file():
        text, has_bom, _ = _read_text_meta(fp_dis)
        if has_bom:
            errs.append("common/factions/rules/dismissal_rules.txt must not have UTF-8 BOM")
        nc = _strip_comments(text)
        m = re.search(r"(?m)^dismissal_rule_offensive_war\s*=\s*\{", nc)
        if m:
            b_close = _find_matching_brace(nc, nc.index("{", m.start()))
            if b_close > 0:
                blk = nc[m.start() : b_close + 1]
                if len(re.findall(r"\bai_will_do\s*=", blk)) != 1:
                    errs.append("Unpatched dismissal_rules.txt: dismissal_rule_offensive_war has duplicate/missing ai_will_do")

    fp_ger_fac = out_mod / "common/factions/templates/german_factions.txt"
    if fp_ger_fac.is_file():
        text, has_bom, _ = _read_text_meta(fp_ger_fac)
        if has_bom:
            errs.append("common/factions/templates/german_factions.txt must not have UTF-8 BOM")
        nc = _strip_comments(text)
        for tpl in ("faction_template_FACTION_Axis_Powers", "faction_template_FACTION_Pacte_Oriental"):
            m = re.search(rf"(?m)^{tpl}\s*=\s*\{{", nc)
            if m:
                b_close = _find_matching_brace(nc, nc.index("{", m.start()))
                if b_close > 0 and "dismissal_rule_offensive_war" in nc[m.start() : b_close + 1]:
                    errs.append(f"Unpatched german_factions.txt: {tpl} still includes dismissal_rule_offensive_war")

    fp_jap_fac = out_mod / "common/factions/templates/japanese_factions.txt"
    if fp_jap_fac.is_file():
        text, has_bom, _ = _read_text_meta(fp_jap_fac)
        if has_bom:
            errs.append("common/factions/templates/japanese_factions.txt must not have UTF-8 BOM")
        nc = _strip_comments(text)
        m = re.search(r"(?m)^faction_template_FACTION_Toa_Shin_Chitsujo\s*=\s*\{", nc)
        if m:
            b_close = _find_matching_brace(nc, nc.index("{", m.start()))
            if b_close > 0:
                blk = nc[m.start() : b_close + 1]
                if "joining_rule_puppets_only" in blk or "joining_rule_asia_pacific_ocenania_only" not in blk:
                    errs.append("Unpatched japanese_factions.txt: Toa_Shin_Chitsujo still uses joining_rule_puppets_only")

    fp_man = out_mod / "common/factions/goals/faction_manifests.txt"
    if fp_man.is_file():
        text, has_bom, _ = _read_text_meta(fp_man)
        if has_bom:
            errs.append("common/factions/goals/faction_manifests.txt must not have UTF-8 BOM")
        nc = _strip_comments(text)
        for mname, _, new_val in FACTION_MANIFEST_TARGETS:
            m = re.search(rf"(?m)^{mname}\s*=\s*\{{", nc)
            if m:
                b_close = _find_matching_brace(nc, nc.index("{", m.start()))
                if b_close > 0:
                    blk = nc[m.start() : b_close + 1]
                    if not re.search(rf"\btotal_amount\s*=\s*{new_val}\b", blk):
                        errs.append(f"Unpatched faction_manifests.txt: {mname} total_amount != {new_val}")

    fp_col = out_mod / "common/collections/collections.txt"
    if fp_col.is_file():
        text, has_bom, _ = _read_text_meta(fp_col)
        if has_bom:
            errs.append("common/collections/collections.txt must not have UTF-8 BOM")
        nc = _strip_comments(text)
        m = re.search(r"(?m)^china_core_states_controlled_by_faction_leader_ideology\s*=\s*\{", nc)
        if m:
            b_close = _find_matching_brace(nc, nc.index("{", m.start()))
            if b_close > 0:
                blk = nc[m.start() : b_close + 1]
                if "has_government = PREV" in blk or "is_ally_with = PREV" not in blk:
                    errs.append(
                        "Unpatched collections.txt: china_core_states_controlled_by_faction_leader_ideology still requires same ideology"
                    )

    return errs


def _patch_base_tag_typos_and_formable_dups(out_mod: Path) -> int:
    """Fix SRL->SLI tag typo, disable 5 DHGE-duplicated base formables, and rename colliding cosmetic tags."""
    patched = 0

    # 12c-1. common/decisions/categories/03_military_decision_categories.txt (tag = SRL -> tag = SLI)
    fp_mil = out_mod / "common/decisions/categories/03_military_decision_categories.txt"
    if fp_mil.is_file():
        text, _, nl = _read_text_meta(fp_mil)
        new_text = re.sub(r"\btag\s*=\s*SRL\b", "tag = SLI", text)
        if new_text != text:
            _write_text_meta(fp_mil, new_text, force_bom=False, nl=nl)
            patched += 1

    # 12c-2. common/decisions/_Formable_Nations_decisions.txt
    fp_form = out_mod / "common/decisions/_Formable_Nations_decisions.txt"
    if fp_form.is_file():
        text, _, nl = _read_text_meta(fp_form)
        new_text = text

        # Disable the 5 DH base formables duplicated by DHGE (also removes duplicate original_tag = AZR in Formable_TRC)
        for dec_id in DISABLED_DUPLICATE_BASE_FORMABLES:
            m = re.search(rf"(?m)^[ \t]*{dec_id}\s*=\s*\{{", new_text)
            if not m:
                continue
            d_open = new_text.index("{", m.start())
            d_close = _find_matching_brace(new_text, d_open)
            if d_close < 0:
                continue
            dblk = new_text[m.start() : d_close + 1]
            ma = re.search(r"(?m)^([ \t]*)allowed\s*=\s*\{", dblk)
            if not ma:
                continue
            a_open = dblk.index("{", ma.start())
            a_close = _find_matching_brace(dblk, a_open)
            if a_close < 0:
                continue
            indent = ma.group(1)
            old_allowed = dblk[ma.start() : a_close + 1]
            new_allowed = f"{indent}allowed = {{ always = no }}"
            if old_allowed != new_allowed:
                new_dblk = dblk[: ma.start()] + new_allowed + dblk[a_close + 1 :]
                new_text = new_text[: m.start()] + new_dblk + new_text[d_close + 1 :]

        # Rename colliding 3-letter cosmetic tags (CAT -> DHGE_FORM_CATALONIA, YUG -> DHGE_FORM_YUGOSLAVIA_REFORMED)
        new_text = re.sub(r"\b(set_cosmetic_tag|has_cosmetic_tag)\s*=\s*CAT\b", r"\1 = DHGE_FORM_CATALONIA", new_text)
        new_text = re.sub(
            r"\b(set_cosmetic_tag|has_cosmetic_tag)\s*=\s*YUG\b",
            r"\1 = DHGE_FORM_YUGOSLAVIA_REFORMED",
            new_text,
        )

        if new_text != text:
            _write_text_meta(fp_form, new_text, force_bom=False, nl=nl)
            patched += 1

    # 12c-3. events/SOV_Soviet_CW_events.txt (set_cosmetic_tag = SOV -> DHGE_GOV_SOV_RESTORED)
    fp_sov = out_mod / "events/SOV_Soviet_CW_events.txt"
    if fp_sov.is_file():
        text, _, nl = _read_text_meta(fp_sov)
        new_text = re.sub(r"\bset_cosmetic_tag\s*=\s*SOV\b", "set_cosmetic_tag = DHGE_GOV_SOV_RESTORED", text)
        if new_text != text:
            _write_text_meta(fp_sov, new_text, force_bom=False, nl=nl)
            patched += 1

    return patched


def _verify_base_tag_typos_and_formable_dups(out_mod: Path) -> list[str]:
    errs: list[str] = []

    fp_mil = out_mod / "common/decisions/categories/03_military_decision_categories.txt"
    if fp_mil.is_file():
        text, has_bom, _ = _read_text_meta(fp_mil)
        if has_bom:
            errs.append("common/decisions/categories/03_military_decision_categories.txt must not have UTF-8 BOM")
        nc = _strip_comments(text)
        if re.search(r"\btag\s*=\s*SRL\b", nc):
            errs.append("Unpatched 03_military_decision_categories.txt: invalid tag = SRL still present")

    fp_form = out_mod / "common/decisions/_Formable_Nations_decisions.txt"
    if fp_form.is_file():
        text, has_bom, _ = _read_text_meta(fp_form)
        if has_bom:
            errs.append("common/decisions/_Formable_Nations_decisions.txt must not have UTF-8 BOM")
        nc = _strip_comments(text)
        for dec_id in DISABLED_DUPLICATE_BASE_FORMABLES:
            m = re.search(rf"(?m)^[ \t]*{dec_id}\s*=\s*\{{", nc)
            if m:
                d_close = _find_matching_brace(nc, nc.index("{", m.start()))
                if d_close > 0:
                    dblk = nc[m.start() : d_close + 1]
                    if not re.search(r"\ballowed\s*=\s*\{\s*always\s*=\s*no\s*\}", dblk):
                        errs.append(f"Unpatched _Formable_Nations_decisions.txt: {dec_id} not disabled via allowed = {{ always = no }}")
                    if dec_id == "Formable_TRC" and len(re.findall(r"\boriginal_tag\s*=\s*AZR\b", dblk)) > 1:
                        errs.append("Unpatched _Formable_Nations_decisions.txt: Formable_TRC still has duplicate original_tag = AZR")
        if re.search(r"\b(set_cosmetic_tag|has_cosmetic_tag)\s*=\s*(CAT|YUG)\b", nc):
            errs.append("Unpatched _Formable_Nations_decisions.txt: colliding cosmetic tag CAT or YUG still present")

    fp_sov = out_mod / "events/SOV_Soviet_CW_events.txt"
    if fp_sov.is_file():
        text, has_bom, _ = _read_text_meta(fp_sov)
        if has_bom:
            errs.append("events/SOV_Soviet_CW_events.txt must not have UTF-8 BOM")
        nc = _strip_comments(text)
        if re.search(r"\bset_cosmetic_tag\s*=\s*SOV\b", nc):
            errs.append("Unpatched events/SOV_Soviet_CW_events.txt: colliding set_cosmetic_tag = SOV still present")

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
# Patch 14 (v2.1.0 Europe & Act-II E1-E5):
#   - E1: GER_Anschluss.6 adds GER cores on all 12 verified Austrian states
#   - E2: operation_barbarossa_decision_launch_operation date > 1941.6.15 & add = 1000
#   - E3: YUG_Capitulation.1 transfers CRO/SER/MNT/MAC states BEFORE set_autonomy
#   - E4: ITA_Invite_Spain_to_the_Latin_Axis guards dynamic tag_alias SPN
#   - E5: USA_Operation_Husky.0 hoists Operation_Torch_Successful & country_exists = FFL
# ---------------------------------------------------------------------------

_AUS_CORE_STATES_1933: tuple[int, ...] = (4, 152, 153, 774, 973, 974, 977, 1197, 1201, 1416, 1651, 1732)

_BARBAROSSA_LAUNCH_AI_V221 = (
    "\t\t# [Shattered Dawn v2.2.1] Autonomous June 1941 Barbarossa War Room launch (prep cutoff at 1941.5.15 prevents pipeline starvation)\n"
    "\t\tai_will_do = {\n"
    "\t\t\tbase = 0\n"
    "\t\t\tmodifier = {\n"
    "\t\t\t\tadd = 2500\n"
    "\t\t\t\tset_temp_variable = { operation_id = 7 }\n"
    "\t\t\t\tis_war_room_operation_progress_phase_4_active = yes\n"
    "\t\t\t\tdate > 1941.6.1\n"
    "\t\t\t\tNOT = { surrender_progress > 0.05 }\n"
    "\t\t\t}\n"
    "\t\t\tmodifier = {\n"
    "\t\t\t\tadd = 2500\n"
    "\t\t\t\tdate > 1941.6.15\n"
    "\t\t\t\tNOT = { surrender_progress > 0.05 }\n"
    "\t\t\t}\n"
    "\t\t}"
)

_BARBAROSSA_LAUNCH_AI_RAW = (
    "\t\tai_will_do = {\n"
    "\t\t\tbase = 0\n"
    "\t\t\tmodifier = {\n"
    "\t\t\t\tadd = 100\n"
    "\t\t\t\tset_temp_variable = { operation_id = 7 }\n"
    "\t\t\t\tis_war_room_operation_progress_phase_4_active = yes\n"
    "\t\t\t\tNOT = { surrender_progress > 0.05 }\n"
    "\t\t\t}\n"
    "\t\t\tmodifier = {\n"
    "\t\t\t\tadd = 100\n"
    "\t\t\t\tdate > 1941.8.1\n"
    "\t\t\t\tNOT = { surrender_progress > 0.05 }\n"
    "\t\t\t}\n"
    "\t\t}"
)

_BARBAROSSA_LAUNCH_AI_V210_WITH_CMT = (
    "\t\t# [Shattered Dawn v2.1.0] Autonomous June 1941 Barbarossa War Room launch (outranks 600-weight prep decisions)\n"
    "\t\tai_will_do = {\n"
    "\t\t\tbase = 0\n"
    "\t\t\tmodifier = {\n"
    "\t\t\t\tadd = 1000\n"
    "\t\t\t\tset_temp_variable = { operation_id = 7 }\n"
    "\t\t\t\tis_war_room_operation_progress_phase_4_active = yes\n"
    "\t\t\t\tdate > 1941.6.1\n"
    "\t\t\t\tNOT = { surrender_progress > 0.05 }\n"
    "\t\t\t}\n"
    "\t\t\tmodifier = {\n"
    "\t\t\t\tadd = 1000\n"
    "\t\t\t\tdate > 1941.6.15\n"
    "\t\t\t\tNOT = { surrender_progress > 0.05 }\n"
    "\t\t\t}\n"
    "\t\t}"
)

_BARBAROSSA_LAUNCH_AI_V210_BARE = (
    "\t\tai_will_do = {\n"
    "\t\t\tbase = 0\n"
    "\t\t\tmodifier = {\n"
    "\t\t\t\tadd = 1000\n"
    "\t\t\t\tset_temp_variable = { operation_id = 7 }\n"
    "\t\t\t\tis_war_room_operation_progress_phase_4_active = yes\n"
    "\t\t\t\tdate > 1941.6.1\n"
    "\t\t\t\tNOT = { surrender_progress > 0.05 }\n"
    "\t\t\t}\n"
    "\t\t\tmodifier = {\n"
    "\t\t\t\tadd = 1000\n"
    "\t\t\t\tdate > 1941.6.15\n"
    "\t\t\t\tNOT = { surrender_progress > 0.05 }\n"
    "\t\t\t}\n"
    "\t\t}"
)


def _upgrade_barbarossa_launch_ai(text: str) -> str:
    """Upgrade operation_barbarossa_decision_launch_operation ai_will_do from base (100) or v2.1.0 (1000) to v2.2.1 (2500)."""
    m_bar = re.search(r"(?m)^[ \t]*operation_barbarossa_decision_launch_operation\s*=\s*\{", text)
    if not m_bar:
        return text
    b_open = text.index("{", m_bar.start())
    b_close = _find_matching_brace(text, b_open)
    if b_close <= 0:
        return text
    blk = text[m_bar.start() : b_close + 1]
    if _BARBAROSSA_LAUNCH_AI_V221 in blk:
        return text
    for old_ai in (
        _BARBAROSSA_LAUNCH_AI_V210_WITH_CMT,
        _BARBAROSSA_LAUNCH_AI_V210_BARE,
        _BARBAROSSA_LAUNCH_AI_RAW,
    ):
        if old_ai in blk:
            return text[: m_bar.start()] + blk.replace(old_ai, _BARBAROSSA_LAUNCH_AI_V221, 1) + text[b_close + 1 :]
    return text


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


# ---------------------------------------------------------------------------
# Patch 15 (v2.1.0 Autonomy Loc): Disambiguate shadowed replace/autonomy_l_*.yml
# ---------------------------------------------------------------------------

_AUTONOMY_REPLACE_LOC_PATCHES: tuple[tuple[str, tuple[tuple[str, str], ...]], ...] = (
    (
        "localisation/simp_chinese/replace/autonomy_l_simp_chinese.yml",
        (
            (' AUTONOMY_Marionettenstaat: "傀儡国"', ' AUTONOMY_Marionettenstaat: "轴心附庸政权"'),
            (' AUTONOMY_Clique: "军阀"', ' AUTONOMY_Clique: "军阀派系"'),
        ),
    ),
    (
        "localisation/english/replace/autonomy_l_english.yml",
        (
            (' AUTONOMY_Clique: "Clique"', ' AUTONOMY_Clique: "Warlord Clique"'),
        ),
    ),
)


def _patch_autonomy_replace_loc(out_mod: Path) -> int:
    """Update shadowed autonomy keys directly in DH replace/autonomy_l_*.yml (preserves UTF-8 BOM)."""
    patched = 0
    for rel, pairs in _AUTONOMY_REPLACE_LOC_PATCHES:
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, _, nl = _read_text_meta(fp)
        new_text = text
        for old_ln, new_ln in pairs:
            if old_ln in new_text:
                new_text = new_text.replace(old_ln, new_ln, 1)
        if new_text != text:
            _write_text_meta(fp, new_text, force_bom=True, nl=nl)
            patched += 1
    return patched


def _verify_autonomy_replace_loc(out_mod: Path) -> list[str]:
    errs: list[str] = []
    for rel, pairs in _AUTONOMY_REPLACE_LOC_PATCHES:
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, _ = _read_text_meta(fp)
        if not has_bom:
            errs.append(f"{rel} missing UTF-8 BOM")
        for old_ln, new_ln in pairs:
            if old_ln in text:
                key = old_ln.strip().split(":", 1)[0]
                errs.append(f"Unpatched {rel}: {key} still shadowed by legacy duplicate string")
            elif new_ln not in text:
                key = new_ln.strip().split(":", 1)[0]
                errs.append(f"{rel}: missing disambiguated value for {key}")
    return errs


# ---------------------------------------------------------------------------
# Patch 17 (v2.2.0 Colonial Split Compatibility):
#   Idempotent adaptation of upstream DH events so 1933 colonial subjects
#   (ALG, SYR, LBA, ERI, SOM, AEF, SUD, PGR, ADN, TWG, KWT, NYO, BNB, BRM)
#   never break historical DH triggers or effects:
#     17a. events/FRA_events.txt (4 hunks: FRA_Front_Populaire_1936.8, FRA_Hatay.1,
#          FRA_Africa_Commission.3, FFL_Operation_Torch.4)
#     17b. events/ITA_events.txt (5 hunks: ITA_Ethiopian_War.33, ITA_Colonial.4,
#          ITA_Colonial.5, ITA_Libyan_Concessions.1, ITA_Libyan_Concessions.2)
#     17c. events/_UN_events.txt (2 hunks: PGR & ADN liberation + UN membership)
#     17d. events/JAP_events.txt (2 hunks: JAP_Surrender.1 TWG/KWT/NYO,
#          JAP_Surrender.2 BNB)
#     17e. events/ENG_events.txt (1 hunk: ENG_Indian_Reform.2 BRM exists guard)
# ---------------------------------------------------------------------------

def _locate_event_span(text: str, event_id: str) -> tuple[int, int] | None:
    """Locate (start_idx, end_idx_inclusive) of top-level country_event/news_event definition by id."""
    pat = re.compile(
        rf"(?m)^(?:country_event|news_event|state_event)\s*=\s*\{{[^\n]*\n[ \t]*id\s*=\s*{re.escape(event_id)}\b"
    )
    m = pat.search(text)
    if not m:
        return None
    open_idx = text.index("{", m.start())
    close_idx = _find_matching_brace(text, open_idx)
    if close_idx < 0:
        return None
    return m.start(), close_idx


def _transform_event_block(text: str, event_id: str, fn) -> str:
    span = _locate_event_span(text, event_id)
    if span is None:
        return text
    s, e = span
    blk = text[s : e + 1]
    new_blk = fn(blk)
    if new_blk == blk:
        return text
    return text[:s] + new_blk + text[e + 1 :]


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
# Patch 18 (v2.2.1 Europe — Barbarossa War Room Launch & Greece Partition Guard):
#   - 18a (E-1): common/decisions/_War_Room_Operations_decisions.txt
#       * war_room_operation_category_7: cut off 33 optional prep decisions at
#         1941.5.15 (1941.4.20 for 50d protracted war), raise mandatory
#         otto & aufbau_ost to factor = 2000, launch_operation to add = 2500.
#   - 18b (E-2): common/scripted_effects/_War_Room_Operations_scripted_effects.txt
#       * log = "DHGE_WAR_ROOM_BARBAROSSA_LAUNCH date=[GetDateText]" on Op 7 launch.
#   - 18c (E-3): events/ITA_events.txt
#       * ITA_Invasion_of_Greece.4 trigger guard NOT = { has_global_flag = DHGE_greece_tripartite_partition_done }.
#   - 18d (Patch 18-C, v2.2.2): common/scripted_triggers/_War_Room_Operations_scripted_triggers.txt
#       * Belt-and-suspenders OR = { is_ai = yes AND = { ... } } money guard on initiate_aufbau_ost (humans unaffected).
# ---------------------------------------------------------------------------

def _locate_named_block(text: str, key: str, *, indent_pattern: str = r"[ \t]*") -> tuple[int, int] | None:
    m = re.search(rf"(?m)^{indent_pattern}{re.escape(key)}\s*=\s*\{{", text)
    if not m:
        return None
    open_idx = text.index("{", m.start())
    close_idx = _find_matching_brace(text, open_idx)
    if close_idx < 0:
        return None
    return m.start(), close_idx


def _replace_named_block(text: str, key: str, replacement: str, *, indent_pattern: str = "") -> str:
    span = _locate_named_block(text, key, indent_pattern=indent_pattern)
    if span is None:
        return text
    s, e = span
    if text[s : e + 1] == replacement:
        return text
    return text[:s] + replacement + text[e + 1 :]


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
# Patch 21 (v2.3.0): common/ideologies/00_ideologies.txt — +47 curated historical sub-ideologies
#   Preserves 41/41 existing DH base sub-ideologies -> 88 total (all added carry
#   can_be_randomly_selected = no; 45 localized in DHGE_v230_laws_mio_l_*.yml,
#   2 reuse existing DH base parties_l_*.yml keys: national_bolshevism, metaxism).
# ---------------------------------------------------------------------------

V230_SUBIDEOLOGY_INSERTIONS: dict[str, tuple[tuple[str, str | None], ...]] = {
    "fascist": (
        ("austro_fascism", "85 72 60"),
        ("national_bolshevism", "110 28 32"),
        ("metaxism", "68 78 96"),
        ("showa_statism", "128 38 38"),
        ("esoteric_militarism", "42 36 48"),
        ("national_syndicalism", "96 48 36"),
        ("corporatist_fascism", "82 68 54"),
        ("ustashism", "64 46 42"),
        ("neo_imperial_militarism", "76 62 48"),
        ("integral_nationalism", "72 56 64"),
    ),
    "authoritarian": (
        ("kemalist_etatism", "155 110 92"),
        ("peronism", "105 142 168"),
        ("nasserism", "130 108 78"),
        ("military_junta", "84 94 58"),
        ("oligarchic_republic", "146 146 154"),
        ("guided_democracy", "124 138 148"),
        ("colonial_technocracy", "136 126 108"),
        ("sanationism", "132 104 104"),
        ("salazarism", "98 112 96"),
        ("paternal_autocracy", "122 114 136"),
    ),
    "democratic": (
        ("new_deal_liberalism", "42 112 204"),
        ("market_liberalism", "218 182 58"),
        ("progressive_democracy", "64 148 214"),
        ("one_nation_conservatism", "28 68 158"),
        ("christian_democracy", "54 96 176"),
        ("gaullism", "32 76 146"),
        ("constitutional_monarchism", "74 88 172"),
        ("agrarian_democracy", "92 152 98"),
        ("nordic_social_democracy", "214 96 112"),
        ("radical_republicanism", "196 122 52"),
        ("welfare_liberalism", "78 138 198"),
    ),
    "socialist": (
        ("agrarian_socialism", "184 92 72"),
        ("fabianism", "198 104 98"),
        ("anarcho_syndicalism", "168 44 44"),
        ("guild_socialism", "194 94 84"),
        ("council_communism", "186 58 62"),
        ("baathism_left", "162 88 64"),
        ("reformist_socialism", "218 106 96"),
        ("popular_frontism", "204 82 88"),
    ),
    "communist": (
        ("titoism", "166 42 46"),
        ("bukharinism", "188 66 52"),
        ("eurocommunism", "196 62 76"),
        ("hoxhaism", "132 18 22"),
        ("khrushchevism", "174 48 38"),
        ("leninism_orthodox", "168 20 20"),
        ("left_communism", "158 32 42"),
        ("guevarism", "172 34 26"),
    ),
}


def _patch_v230_curated_subideologies(out_mod: Path) -> int:
    fp = out_mod / "common/ideologies/00_ideologies.txt"
    if not fp.is_file():
        return 0
    text, _, nl = _read_text_meta(fp)
    orig = text
    for group, entries in V230_SUBIDEOLOGY_INSERTIONS.items():
        m_grp = re.search(rf"(?m)^\t{group}\s*=\s*\{{", text)
        if not m_grp:
            continue
        grp_end = _find_matching_brace(text, m_grp.end() - 1)
        if grp_end < 0:
            continue
        m_types = re.search(r"(?m)^\t\ttypes\s*=\s*\{", text[m_grp.start() : grp_end])
        if not m_types:
            continue
        types_open = m_grp.start() + m_types.end() - 1
        types_close = _find_matching_brace(text, types_open)
        if types_close < 0:
            continue
        types_body = text[types_open:types_close]
        types_body_nc = _strip_comments(types_body)
        add_chunks: list[str] = []
        for sub_id, rgb in entries:
            if re.search(rf"(?m)^\t\t\t{re.escape(sub_id)}\s*=\s*\{{", types_body_nc):
                continue
            if rgb:
                add_chunks.append(
                    f"\t\t\t{sub_id} = {{\n"
                    f"\t\t\t\tcan_be_randomly_selected = no\n"
                    f"\t\t\t\tcolor = {{ {rgb} }}\n"
                    f"\t\t\t}}\n"
                )
            else:
                add_chunks.append(
                    f"\t\t\t{sub_id} = {{\n"
                    f"\t\t\t\tcan_be_randomly_selected = no\n"
                    f"\t\t\t}}\n"
                )
        if add_chunks:
            marker = "\t\t\t# [Shattered Dawn v2.3.0] Curated historical sub-ideologies\n"
            prefix = "" if marker in types_body else marker
            insert_at = text.rfind("\n", types_open, types_close)
            insert_pos = insert_at + 1 if insert_at != -1 else types_close
            text = text[:insert_pos] + prefix + "".join(add_chunks) + text[insert_pos:]
    if text != orig:
        assert _check_braces_balanced(text), "common/ideologies/00_ideologies.txt brace balance failed"
        _write_text_meta(fp, text, force_bom=False, nl=nl)
        return 1
    return 0


def _verify_v230_curated_subideologies(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "common/ideologies/00_ideologies.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if has_bom:
        errs.append("common/ideologies/00_ideologies.txt must not have UTF-8 BOM")
    if not _check_braces_balanced(text):
        errs.append("common/ideologies/00_ideologies.txt has unbalanced braces")
        return errs
    nc = _strip_comments(text)
    for group, entries in V230_SUBIDEOLOGY_INSERTIONS.items():
        m_grp = re.search(rf"(?m)^\t{group}\s*=\s*\{{", nc)
        if not m_grp:
            continue
        grp_end = _find_matching_brace(nc, m_grp.end() - 1)
        if grp_end < 0:
            continue
        m_types = re.search(r"(?m)^\t\ttypes\s*=\s*\{", nc[m_grp.start() : grp_end])
        if not m_types:
            continue
        types_open = m_grp.start() + m_types.end() - 1
        types_close = _find_matching_brace(nc, types_open)
        if types_close < 0:
            continue
        types_body = nc[types_open:types_close]
        missing = [
            sub_id
            for sub_id, _ in entries
            if not re.search(rf"(?m)^\t\t\t{re.escape(sub_id)}\s*=\s*\{{", types_body)
        ]
        if missing:
            errs.append(
                f"Unpatched common/ideologies/00_ideologies.txt: group '{group}' missing {len(missing)} sub-ideologies ({', '.join(missing[:5])})"
            )
    return errs


# ---------------------------------------------------------------------------
# Patch 22 (v2.3.0; tuned v2.5.1): common/scripted_triggers/_money_scripted_triggers.txt
#   Conservative, AI-safe naval & air force money upkeep inside calculate_money_expenses.
#   Preserves v2.2.2 AI money stabilization; AI pays 0 when money <= 600 (v2.5.1 raised from 300),
#   war mult 0.08 (v2.5.1 lowered from 0.12), player upkeep untouched; exempts
#   DH_Country_Optimised and DHGE_colonial_passive_admin.
# ---------------------------------------------------------------------------

V230_NAVAL_AIR_UPKEEP_ANCHOR = (
    "\t# Army Spending Affecting Modifiers:\n"
    "\tcalculate_army_spending_modifiers = yes\n"
)

V230_NAVAL_AIR_UPKEEP_BLOCK = (
    "\n"
    "\t# [Shattered Dawn v2.3.0] Conservative Naval & Air Force Upkeep (AI-spiral guarded)\n"
    "\tset_temp_variable = { expenses_from_our_navy_air_spending = 0 }\n"
    "\thidden_trigger = {\n"
    "\t\tif = {\n"
    "\t\t\tlimit = {\n"
    "\t\t\t\tNOT = { has_country_flag = DH_Country_Optimised }\n"
    "\t\t\t\tNOT = { has_idea = DHGE_colonial_passive_admin }\n"
    "\t\t\t\tOR = {\n"
    "\t\t\t\t\tis_ai = no\n"
    "\t\t\t\t\tcheck_expr = { value = money greater_than = 600 }\n"
    "\t\t\t\t}\n"
    "\t\t\t}\n"
    "\t\t\tset_temp_variable = {\n"
    "\t\t\t\tdhge_naval_upkeep_tmp = {\n"
    "\t\t\t\t\tvalue = num_ships\n"
    "\t\t\t\t\tmultiply = -0.012\n"
    "\t\t\t\t\tmultiply = 7\n"
    "\t\t\t\t\tmin = 0\n"
    "\t\t\t\t}\n"
    "\t\t\t}\n"
    "\t\t\tset_temp_variable = {\n"
    "\t\t\t\tdhge_air_upkeep_tmp = {\n"
    "\t\t\t\t\tvalue = num_deployed_planes\n"
    "\t\t\t\t\tmultiply = -0.0006\n"
    "\t\t\t\t\tmultiply = 7\n"
    "\t\t\t\t\tmin = 0\n"
    "\t\t\t\t}\n"
    "\t\t\t}\n"
    "\t\t\tset_temp_variable = {\n"
    "\t\t\t\texpenses_from_our_navy_air_spending = {\n"
    "\t\t\t\t\tvalue = dhge_naval_upkeep_tmp\n"
    "\t\t\t\t\tadd = dhge_air_upkeep_tmp\n"
    "\t\t\t\t\tmin = 0\n"
    "\t\t\t\t}\n"
    "\t\t\t}\n"
    "\t\t\tif = {\n"
    "\t\t\t\tlimit = { is_ai = yes }\n"
    "\t\t\t\tif = {\n"
    "\t\t\t\t\tlimit = { has_war = yes }\n"
    "\t\t\t\t\tmultiply_temp_variable = { expenses_from_our_navy_air_spending = 0.08 }\n"
    "\t\t\t\t}\n"
    "\t\t\t\telse = {\n"
    "\t\t\t\t\tmultiply_temp_variable = { expenses_from_our_navy_air_spending = 0.20 }\n"
    "\t\t\t\t}\n"
    "\t\t\t\tset_temp_variable = {\n"
    "\t\t\t\t\tdhge_na_floor_tmp = {\n"
    "\t\t\t\t\t\tvalue = total_income_temp\n"
    "\t\t\t\t\t\tmultiply = -0.12\n"
    "\t\t\t\t\t\tmin = 0\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t}\n"
    "\t\t\t\tif = {\n"
    "\t\t\t\t\tlimit = { check_expr = { value = expenses_from_our_navy_air_spending less_than = dhge_na_floor_tmp } }\n"
    "\t\t\t\t\tset_temp_variable = { expenses_from_our_navy_air_spending = dhge_na_floor_tmp }\n"
    "\t\t\t\t}\n"
    "\t\t\t}\n"
    "\t\t\telse = {\n"
    "\t\t\t\tset_temp_variable = {\n"
    "\t\t\t\t\tdhge_na_floor_tmp = {\n"
    "\t\t\t\t\t\tvalue = total_income_temp\n"
    "\t\t\t\t\t\tmultiply = -0.35\n"
    "\t\t\t\t\t\tmax = -45\n"
    "\t\t\t\t\t\tmin = 0\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t}\n"
    "\t\t\t\tif = {\n"
    "\t\t\t\t\tlimit = { check_expr = { value = expenses_from_our_navy_air_spending less_than = dhge_na_floor_tmp } }\n"
    "\t\t\t\t\tset_temp_variable = { expenses_from_our_navy_air_spending = dhge_na_floor_tmp }\n"
    "\t\t\t\t}\n"
    "\t\t\t}\n"
    "\t\t\tadd_to_temp_variable = { total_expenses_temp = expenses_from_our_navy_air_spending }\n"
    "\t\t}\n"
    "\t}\n"
)


V251_NAVAL_AIR_FLOOR_OLD = "\t\t\t\t\tcheck_expr = { value = money greater_than = 300 }\n"
V251_NAVAL_AIR_FLOOR_NEW = "\t\t\t\t\tcheck_expr = { value = money greater_than = 600 }\n"
V251_NAVAL_AIR_WAR_MULT_OLD = "\t\t\t\t\tmultiply_temp_variable = { expenses_from_our_navy_air_spending = 0.12 }\n"
V251_NAVAL_AIR_WAR_MULT_NEW = "\t\t\t\t\tmultiply_temp_variable = { expenses_from_our_navy_air_spending = 0.08 }\n"


def _patch_v230_naval_air_money_upkeep(out_mod: Path) -> int:
    fp = out_mod / "common/scripted_triggers/_money_scripted_triggers.txt"
    if not fp.is_file():
        return 0
    text, _, nl = _read_text_meta(fp)
    if "expenses_from_our_navy_air_spending" in _strip_comments(text):
        new_text = text
        if V251_NAVAL_AIR_FLOOR_OLD in new_text:
            new_text = new_text.replace(V251_NAVAL_AIR_FLOOR_OLD, V251_NAVAL_AIR_FLOOR_NEW, 1)
        if V251_NAVAL_AIR_WAR_MULT_OLD in new_text:
            new_text = new_text.replace(V251_NAVAL_AIR_WAR_MULT_OLD, V251_NAVAL_AIR_WAR_MULT_NEW, 1)
        if new_text == text:
            return 0
        assert _check_braces_balanced(new_text), "_money_scripted_triggers.txt brace balance failed"
        _write_text_meta(fp, new_text, force_bom=False, nl=nl)
        return 1
    if text.count(V230_NAVAL_AIR_UPKEEP_ANCHOR) != 1:
        return 0
    new_text = text.replace(
        V230_NAVAL_AIR_UPKEEP_ANCHOR,
        V230_NAVAL_AIR_UPKEEP_ANCHOR + V230_NAVAL_AIR_UPKEEP_BLOCK,
        1,
    )
    assert _check_braces_balanced(new_text), "_money_scripted_triggers.txt brace balance failed"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v230_naval_air_money_upkeep(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "common/scripted_triggers/_money_scripted_triggers.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if has_bom:
        errs.append("common/scripted_triggers/_money_scripted_triggers.txt must not have UTF-8 BOM")
    if not _check_braces_balanced(text):
        errs.append("common/scripted_triggers/_money_scripted_triggers.txt has unbalanced braces")
        return errs
    nc = _strip_comments(text)
    if "calculate_money_expenses" in nc:
        required_tokens = (
            "expenses_from_our_navy_air_spending",
            "num_ships",
            "num_deployed_planes",
            "DH_Country_Optimised",
            "DHGE_colonial_passive_admin",
            "greater_than = 600",
            "expenses_from_our_navy_air_spending = 0.08",
            "multiply = -0.12",
            "max = -45",
        )
        missing = [tok for tok in required_tokens if tok not in nc]
        if missing:
            errs.append(
                f"Unpatched _money_scripted_triggers.txt: missing naval/air upkeep tokens ({', '.join(missing)})"
            )
    return errs


# ---------------------------------------------------------------------------
# Patch 23 (v2.3.0): common/decisions/_Money_decisions_decisions.txt
#   Append 2 conservative 1933-1962 post-war peacetime fiscal exit decisions
#   (EN/CN localization keys live in DHGE_v230_laws_mio_l_*.yml).
# ---------------------------------------------------------------------------

V230_POSTWAR_FISCAL_DECISIONS: tuple[tuple[str, str], ...] = (
    (
        "DHGE_postwar_debt_retirement_dec",
        "\t# [Shattered Dawn v2.3.0] Post-War Peacetime Debt Retirement\n"
        "\tDHGE_postwar_debt_retirement_dec = {\n"
        "\t\ticon = GFX_decision_GENERIC_Deflation_Measures\n"
        "\t\tcost = 20\n"
        "\t\tdays_re_enable = 180\n"
        "\t\tvisible = {\n"
        "\t\t\thas_war = no\n"
        "\t\t\tcheck_expr = { value = current_loans_sum greater_than_or_equals = 200 }\n"
        "\t\t}\n"
        "\t\tavailable = {\n"
        "\t\t\thas_war = no\n"
        "\t\t\tcheck_expr = { value = current_loans_sum greater_than_or_equals = 200 }\n"
        "\t\t\tcheck_expr = { value = money greater_than_or_equals = 250 }\n"
        "\t\t}\n"
        "\t\tcomplete_effect = {\n"
        "\t\t\tset_temp_variable = { money_to_gain = -200 }\n"
        "\t\t\tadd_money_with_tooltip_effect = yes\n"
        "\t\t\tadd_to_variable = { current_loans_sum = -200 }\n"
        "\t\t\tif = {\n"
        "\t\t\t\tlimit = { check_expr = { value = current_loans_sum less_than = 0 } }\n"
        "\t\t\t\tset_variable = { current_loans_sum = 0 }\n"
        "\t\t\t}\n"
        "\t\t\tset_temp_variable = { inflation_to_gain = -0.015 }\n"
        "\t\t\tadd_inflation_with_tooltip_effect = yes\n"
        "\t\t\tupdate_money_gui_effect = yes\n"
        "\t\t}\n"
        "\t\tai_will_do = {\n"
        "\t\t\tbase = 0\n"
        "\t\t\tmodifier = {\n"
        "\t\t\t\tadd = 20\n"
        "\t\t\t\tcheck_expr = { value = money greater_than = 600 }\n"
        "\t\t\t}\n"
        "\t\t}\n"
        "\t}\n",
    ),
    (
        "DHGE_postwar_demob_dividend_dec",
        "\t# [Shattered Dawn v2.3.0] Post-War Demobilization Dividend (1945-1962)\n"
        "\tDHGE_postwar_demob_dividend_dec = {\n"
        "\t\ticon = GFX_decision_GENERIC_Issue_Currency\n"
        "\t\tcost = 25\n"
        "\t\tdays_re_enable = 365\n"
        "\t\tvisible = {\n"
        "\t\t\thas_war = no\n"
        "\t\t\tdate > 1945.1.1\n"
        "\t\t}\n"
        "\t\tavailable = {\n"
        "\t\t\thas_war = no\n"
        "\t\t\tdate > 1945.1.1\n"
        "\t\t\tOR = {\n"
        "\t\t\t\thas_idea = law_civilian_economy\n"
        "\t\t\t\thas_idea = law_early_mobilisation\n"
        "\t\t\t}\n"
        "\t\t}\n"
        "\t\tcomplete_effect = {\n"
        "\t\t\tset_temp_variable = { money_to_gain = 200 }\n"
        "\t\t\tadd_money_with_tooltip_effect = yes\n"
        "\t\t\tset_temp_variable = { inflation_to_gain = -0.01 }\n"
        "\t\t\tadd_inflation_with_tooltip_effect = yes\n"
        "\t\t\tadd_stability = 0.02\n"
        "\t\t}\n"
        "\t\tai_will_do = {\n"
        "\t\t\tbase = 15\n"
        "\t\t}\n"
        "\t}\n",
    ),
)


def _patch_v230_postwar_fiscal_decisions(out_mod: Path) -> int:
    fp = out_mod / "common/decisions/_Money_decisions_decisions.txt"
    if not fp.is_file():
        return 0
    text, _, nl = _read_text_meta(fp)
    m_cat = re.search(r"(?m)^economy_decisions\s*=\s*\{", text)
    if not m_cat:
        return 0
    cat_open = m_cat.end() - 1
    cat_close = _find_matching_brace(text, cat_open)
    if cat_close < 0:
        return 0
    cat_body_nc = _strip_comments(text[cat_open:cat_close])
    add_chunks = [
        chunk
        for dec_id, chunk in V230_POSTWAR_FISCAL_DECISIONS
        if not re.search(rf"(?m)^\t{re.escape(dec_id)}\s*=\s*\{{", cat_body_nc)
    ]
    if not add_chunks:
        return 0
    insert_at = text.rfind("\n", cat_open, cat_close)
    insert_pos = insert_at + 1 if insert_at != -1 else cat_close
    new_text = text[:insert_pos] + "".join(add_chunks) + text[insert_pos:]
    assert _check_braces_balanced(new_text), "_Money_decisions_decisions.txt brace balance failed"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v230_postwar_fiscal_decisions(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "common/decisions/_Money_decisions_decisions.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if has_bom:
        errs.append("common/decisions/_Money_decisions_decisions.txt must not have UTF-8 BOM")
    if not _check_braces_balanced(text):
        errs.append("common/decisions/_Money_decisions_decisions.txt has unbalanced braces")
        return errs
    nc = _strip_comments(text)
    if re.search(r"(?m)^economy_decisions\s*=\s*\{", nc):
        for dec_id, _ in V230_POSTWAR_FISCAL_DECISIONS:
            if not re.search(rf"(?m)^\t{re.escape(dec_id)}\s*=\s*\{{", nc):
                errs.append(f"Unpatched _Money_decisions_decisions.txt: missing {dec_id}")
    return errs


# ---------------------------------------------------------------------------
# Patch 24 (v2.4.1): common/on_actions/DH_Map_Modes_on_actions.txt
#   Debounce 6x force_update_map_mode (mapmode =) calls on
#   on_state_control_changed (7d DHGE_mm_upd_cd) and on_war (1d DHGE_mm_war_cd)
#   to cut 1942 wartime tick spikes without altering map visuals.
# ---------------------------------------------------------------------------

V241_MM_STATE_OLD = (
    "\ton_state_control_changed = {\n"
    "\t\teffect = {\n"
    "\t\t\tdh_map_mode_update_custom_map_modes_effects = yes\n"
    "\t\t}\n"
    "\t}"
)

V241_MM_STATE_NEW = (
    "\t# [Shattered Dawn v2.4.1 Patch 24] 7-day global debounce on high-frequency wartime state flips\n"
    "\ton_state_control_changed = {\n"
    "\t\teffect = {\n"
    "\t\t\tif = {\n"
    "\t\t\t\tlimit = { NOT = { has_global_flag = DHGE_mm_upd_cd } }\n"
    "\t\t\t\tset_global_flag = { flag = DHGE_mm_upd_cd days = 7 value = 1 }\n"
    "\t\t\t\tdh_map_mode_update_custom_map_modes_effects = yes\n"
    "\t\t\t}\n"
    "\t\t}\n"
    "\t}"
)

V241_MM_WAR_OLD = (
    "\ton_war = {\n"
    "\t\teffect = {\n"
    "\t\t\tdh_map_mode_update_custom_map_modes_effects = yes\n"
    "\t\t}\n"
    "\t}"
)

V241_MM_WAR_NEW = (
    "\t# [Shattered Dawn v2.4.1 Patch 24] 1-day global debounce prevents faction war-join bursts\n"
    "\ton_war = {\n"
    "\t\teffect = {\n"
    "\t\t\tif = {\n"
    "\t\t\t\tlimit = { NOT = { has_global_flag = DHGE_mm_war_cd } }\n"
    "\t\t\t\tset_global_flag = { flag = DHGE_mm_war_cd days = 1 value = 1 }\n"
    "\t\t\t\tdh_map_mode_update_custom_map_modes_effects = yes\n"
    "\t\t\t}\n"
    "\t\t}\n"
    "\t}"
)


def _patch_v241_map_modes_debounce(out_mod: Path) -> int:
    fp = out_mod / "common/on_actions/DH_Map_Modes_on_actions.txt"
    if not fp.is_file():
        return 0
    text, has_bom, nl = _read_text_meta(fp)
    nc = _strip_comments(text)
    if "DHGE_mm_upd_cd" in nc and "DHGE_mm_war_cd" in nc and not has_bom:
        return 0
    new_text = text
    changed = False
    if "DHGE_mm_upd_cd" not in nc and new_text.count(V241_MM_STATE_OLD) == 1:
        new_text = new_text.replace(V241_MM_STATE_OLD, V241_MM_STATE_NEW, 1)
        changed = True
    if "DHGE_mm_war_cd" not in nc and new_text.count(V241_MM_WAR_OLD) == 1:
        new_text = new_text.replace(V241_MM_WAR_OLD, V241_MM_WAR_NEW, 1)
        changed = True
    if not changed and not has_bom:
        return 0
    assert _check_braces_balanced(new_text), "DH_Map_Modes_on_actions.txt brace balance failed"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v241_map_modes_debounce(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "common/on_actions/DH_Map_Modes_on_actions.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if has_bom:
        errs.append("common/on_actions/DH_Map_Modes_on_actions.txt must not have UTF-8 BOM")
    if not _check_braces_balanced(text):
        errs.append("common/on_actions/DH_Map_Modes_on_actions.txt has unbalanced braces")
        return errs
    nc = _strip_comments(text)
    for tok in ("DHGE_mm_upd_cd", "days = 7", "DHGE_mm_war_cd", "days = 1"):
        if tok not in nc:
            errs.append(f"Unpatched DH_Map_Modes_on_actions.txt: missing Patch 24 token '{tok}'")
    if re.search(r"\bmap_mode\s*=", nc):
        errs.append("DH_Map_Modes_on_actions.txt contains forbidden 'map_mode =' (use 'mapmode =')")
    return errs


# ---------------------------------------------------------------------------
# Patch 25 (v2.4.1 + v2.8.0): common/script_enums.txt
#   Register all 25 v2.4.0 + 29 v2.8.0 (54 total) additive equipment archetypes
#   & tiers in script_enum_equipment_bonus_type to eliminate startup warnings.
# ---------------------------------------------------------------------------

V241_SCRIPT_ENUM_EQUIPMENT_TOKENS: tuple[str, ...] = (
    "light_sp_artillery_equipment",
    "light_sp_artillery_equipment_1938",
    "light_sp_artillery_equipment_1942",
    "heavy_sp_artillery_equipment",
    "heavy_sp_artillery_equipment_1942",
    "heavy_sp_artillery_equipment_1945",
    "light_tank_destroyer_equipment",
    "light_tank_destroyer_equipment_1939",
    "light_tank_destroyer_equipment_1942",
    "heavy_tank_destroyer_equipment",
    "heavy_tank_destroyer_equipment_1943",
    "heavy_tank_destroyer_equipment_1945",
    "light_sp_anti_air_equipment",
    "light_sp_anti_air_equipment_1939",
    "light_sp_anti_air_equipment_1943",
    "heavy_sp_anti_air_equipment",
    "heavy_sp_anti_air_equipment_1943",
    "heavy_sp_anti_air_equipment_1945",
    "sam_equipment",
    "sam_equipment_1952",
    "sam_equipment_1956",
    "dhge_ifv_equipment_1955",
    "dhge_mbt_equipment_1950",
    "dhge_mbt_equipment_1956",
    "dhge_ssn_equipment_1956",
)

V280_SCRIPT_ENUM_EQUIPMENT_TOKENS: tuple[str, ...] = (
    "dhge_attack_heli_equipment",
    "dhge_attack_heli_equipment_1962",
    "dhge_small_arms_equipment_1961",
    "dhge_atgm_equipment_1960",
    "sam_equipment_1961",
    "sam_equipment_1964",
    "dhge_heli_equipment_1961",
    "dhge_ifv_equipment_1961",
    "dhge_light_tank_equipment_1962",
    "dhge_mbt_equipment_1958",
    "dhge_mbt_equipment_1961",
    "dhge_mbt_equipment_1964",
    "dhge_fighter_equipment_1958",
    "dhge_fighter_equipment_1961",
    "dhge_fighter_equipment_1964",
    "dhge_interceptor_equipment_1961",
    "dhge_cas_equipment_1961",
    "dhge_cv_fighter_equipment_1961",
    "dhge_strat_bomber_equipment_1961",
    "dhge_tac_bomber_equipment_1961",
    "dhge_nav_bomber_equipment_1961",
    "dhge_transport_plane_equipment_1961",
    "dhge_cruise_missile_1962",
    "dhge_guided_missile_5",
    "dhge_ddg_equipment_1961",
    "dhge_ssn_equipment_1961",
    "dhge_ssbn_equipment_1962",
    "dhge_cgn_equipment_1961",
    "dhge_cvn_equipment_1961",
)

ALL_SCRIPT_ENUM_EQUIPMENT_TOKENS: tuple[str, ...] = (
    V241_SCRIPT_ENUM_EQUIPMENT_TOKENS + V280_SCRIPT_ENUM_EQUIPMENT_TOKENS
)


def _patch_v241_script_enums_equipment(out_mod: Path) -> int:
    fp = out_mod / "common/script_enums.txt"
    if not fp.is_file():
        return 0
    text, has_bom, nl = _read_text_meta(fp)
    m = re.search(r"(?m)^script_enum_equipment_bonus_type\s*=\s*\{", text)
    if not m:
        return 0
    blk_open = text.index("{", m.start())
    blk_close = _find_matching_brace(text, blk_open)
    if blk_close < 0:
        return 0
    blk = text[blk_open : blk_close + 1]
    blk_nc = _strip_comments(blk)
    missing_v241 = [
        tok
        for tok in V241_SCRIPT_ENUM_EQUIPMENT_TOKENS
        if not re.search(rf"\b{re.escape(tok)}\b", blk_nc)
    ]
    missing_v280 = [
        tok
        for tok in V280_SCRIPT_ENUM_EQUIPMENT_TOKENS
        if not re.search(rf"\b{re.escape(tok)}\b", blk_nc)
    ]
    if not missing_v241 and not missing_v280 and not has_bom:
        return 0

    new_text = text
    parts: list[str] = []
    if missing_v241:
        parts.append(
            "\t# [Shattered Dawn v2.4.1 Patch 25] v2.4.0 equipment archetypes & tiers\n"
            + "".join(f"\t{tok}\n" for tok in missing_v241)
            + "\n"
        )
    if missing_v280:
        parts.append(
            "\t# [Shattered Dawn v2.8.0 Patch 25] v2.8.0 late Cold War equipment archetype & tiers\n"
            + "".join(f"\t{tok}\n" for tok in missing_v280)
            + "\n"
        )
    if parts:
        injection = "".join(parts)
        anchor = "\t# Unused (for now)"
        anchor_idx = blk.find(anchor)
        if anchor_idx != -1:
            new_blk = blk[:anchor_idx] + injection + blk[anchor_idx:]
        else:
            new_blk = blk[:-1] + "\n" + injection + "}"
        new_text = text[:blk_open] + new_blk + text[blk_close + 1 :]
    assert _check_braces_balanced(new_text), "common/script_enums.txt brace balance failed"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v241_script_enums_equipment(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "common/script_enums.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if has_bom:
        errs.append("common/script_enums.txt must not have UTF-8 BOM")
    if not _check_braces_balanced(text):
        errs.append("common/script_enums.txt has unbalanced braces")
        return errs
    m = re.search(r"(?m)^script_enum_equipment_bonus_type\s*=\s*\{", text)
    if not m:
        errs.append("[Patch 25] common/script_enums.txt: missing script_enum_equipment_bonus_type block")
        return errs
    blk_open = text.index("{", m.start())
    blk_close = _find_matching_brace(text, blk_open)
    if blk_close < 0:
        errs.append("[Patch 25] common/script_enums.txt: unbalanced script_enum_equipment_bonus_type block")
        return errs
    blk_nc = _strip_comments(text[blk_open : blk_close + 1])
    missing = [
        tok
        for tok in ALL_SCRIPT_ENUM_EQUIPMENT_TOKENS
        if not re.search(rf"\b{re.escape(tok)}\b", blk_nc)
    ]
    if missing:
        errs.append(
            f"[Patch 25] common/script_enums.txt: missing {len(missing)} tokens in script_enum_equipment_bonus_type: "
            f"{', '.join(missing[:8])}"
        )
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
# Patch 28 (v2.5.0 TD-06 + v2.8.0): localisation/*/_Money_l_*.yml
#   Add itemized Navy & Air Upkeep row (expenses_from_our_navy_air_spending)
#   and v2.8.0 Nuclear Arsenal Upkeep row (expenses_from_our_nuclear_upkeep)
#   to MONEY_TOOLTIP. Idempotent on both fresh DH base and already-v2.5.0 files.
# ---------------------------------------------------------------------------

V250_MONEY_TT_SPECS = (
    (
        "localisation/english/_Money_l_english.yml",
        r"Military Spending: [?expenses_from_our_army_spending|2+] £money_icon£ \n   Used Military Factories:",
        (
            r"Military Spending: [?expenses_from_our_army_spending|2+] £money_icon£ "
            r"\n   Navy & Air Upkeep: [?expenses_from_our_navy_air_spending|2+] £money_icon£ "
            r"\n   Used Military Factories:"
        ),
    ),
    (
        "localisation/simp_chinese/_Money_l_simp_chinese.yml",
        r"军事开支：[?expenses_from_our_army_spending|2+]£money_icon£\n已用军用工厂：",
        (
            r"军事开支：[?expenses_from_our_army_spending|2+]£money_icon£"
            r"\n海空军维护开支：[?expenses_from_our_navy_air_spending|2+]£money_icon£"
            r"\n已用军用工厂："
        ),
    ),
)

V280_MONEY_TT_NUCLEAR_SPECS = (
    (
        "localisation/english/_Money_l_english.yml",
        r"Navy & Air Upkeep: [?expenses_from_our_navy_air_spending|2+] £money_icon£ \n   Used Military Factories:",
        (
            r"Navy & Air Upkeep: [?expenses_from_our_navy_air_spending|2+] £money_icon£ "
            r"\n   Nuclear Arsenal Upkeep: [?expenses_from_our_nuclear_upkeep|2+] £money_icon£ "
            r"\n   Used Military Factories:"
        ),
    ),
    (
        "localisation/simp_chinese/_Money_l_simp_chinese.yml",
        r"海空军维护开支：[?expenses_from_our_navy_air_spending|2+]£money_icon£\n已用军用工厂：",
        (
            r"海空军维护开支：[?expenses_from_our_navy_air_spending|2+]£money_icon£"
            r"\n核武库维护开支：[?expenses_from_our_nuclear_upkeep|2+]£money_icon£"
            r"\n已用军用工厂："
        ),
    ),
)


def _patch_v250_money_tooltip_navy_air(out_mod: Path) -> int:
    changed = 0
    nuc_by_rel = {rel: (anc, rep) for rel, anc, rep in V280_MONEY_TT_NUCLEAR_SPECS}
    for rel, anchor, replacement in V250_MONEY_TT_SPECS:
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, nl = _read_text_meta(fp)
        new_text = text
        if "expenses_from_our_navy_air_spending" not in new_text and anchor in new_text:
            new_text = new_text.replace(anchor, replacement, 1)
        nuc_anchor, nuc_replacement = nuc_by_rel[rel]
        if "expenses_from_our_nuclear_upkeep" not in new_text and nuc_anchor in new_text:
            new_text = new_text.replace(nuc_anchor, nuc_replacement, 1)
        if new_text != text or not has_bom:
            _write_text_meta(fp, new_text, force_bom=True, nl=nl)
            changed += 1
    return changed


def _verify_v250_money_tooltip_navy_air(out_mod: Path) -> list[str]:
    errs: list[str] = []
    for rel, _, _ in V250_MONEY_TT_SPECS:
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, _ = _read_text_meta(fp)
        if not has_bom:
            errs.append(f"[Patch 28] {rel}: missing UTF-8 BOM")
        if "MONEY_TOOLTIP:" in text:
            missing_rows = [
                var
                for var in (
                    "expenses_from_our_navy_air_spending",
                    "expenses_from_our_nuclear_upkeep",
                )
                if var not in text
            ]
            if missing_rows:
                errs.append(
                    f"[Patch 28] {rel}: MONEY_TOOLTIP missing itemized {', '.join(missing_rows)} row(s)"
                )
    return errs


# ---------------------------------------------------------------------------
# Patch 29 (v2.5.0, TD-07): common/scripted_effects/_money_scripted_effects.txt
#   Clamp current_loans_sum to [0, 1500000] with signed-wraparound guard inside
#   take_loan_effect (matching the existing money +/-2,000,000 clamp at L35-56).
# ---------------------------------------------------------------------------

V250_LOANS_CLAMP_MARKER = "# [Shattered Dawn v2.5.0 Patch 29]"
V250_LOANS_CLAMP_OLD = (
    "\t\tadd_to_variable = { current_loans_sum = money_to_gain }\n"
    "\t\tadd_money_with_tooltip_effect = yes"
)
V250_LOANS_CLAMP_NEW = (
    "\t\t# [Shattered Dawn v2.5.0 Patch 29] Clamp current_loans_sum to [0, 1500000] against 32-bit fixed-point overflow\n"
    "\t\tset_temp_variable = { current_loans_sum_temp = current_loans_sum }\n"
    "\t\tset_variable = {\n"
    "\t\t\tcurrent_loans_sum = {\n"
    "\t\t\t\tvalue = current_loans_sum\n"
    "\t\t\t\tadd = money_to_gain\n"
    "\t\t\t\tclamp = { min = 0 max = 1500000 }\n"
    "\t\t\t}\n"
    "\t\t}\n"
    "\t\tif = {\n"
    "\t\t\tlimit = {\n"
    "\t\t\t\tcheck_expr = { value = money_to_gain greater_than = 0 }\n"
    "\t\t\t\tcheck_expr = { value = current_loans_sum less_than = current_loans_sum_temp }\n"
    "\t\t\t}\n"
    "\t\t\tset_variable = { current_loans_sum = 1500000 }\n"
    "\t\t}\n"
    "\t\tadd_money_with_tooltip_effect = yes"
)


def _patch_v250_clamp_current_loans_sum(out_mod: Path) -> int:
    fp = out_mod / "common/scripted_effects/_money_scripted_effects.txt"
    if not fp.is_file():
        return 0
    text, has_bom, nl = _read_text_meta(fp)
    if V250_LOANS_CLAMP_MARKER in text:
        if has_bom:
            _write_text_meta(fp, text, force_bom=False, nl=nl)
            return 1
        return 0
    if V250_LOANS_CLAMP_OLD not in text:
        return 0
    new_text = text.replace(V250_LOANS_CLAMP_OLD, V250_LOANS_CLAMP_NEW, 1)
    assert _check_braces_balanced(new_text), "common/scripted_effects/_money_scripted_effects.txt brace balance failed"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v250_clamp_current_loans_sum(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "common/scripted_effects/_money_scripted_effects.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if has_bom:
        errs.append("[Patch 29] common/scripted_effects/_money_scripted_effects.txt must not have UTF-8 BOM")
    if not _check_braces_balanced(text):
        errs.append("[Patch 29] common/scripted_effects/_money_scripted_effects.txt has unbalanced braces")
        return errs
    nc = _strip_comments(text)
    if "take_loan_effect" in nc and "max = 1500000" not in nc:
        errs.append(
            "[Patch 29] common/scripted_effects/_money_scripted_effects.txt missing current_loans_sum [0, 1500000] clamp"
        )
    return errs


# ---------------------------------------------------------------------------
# Patch 30 (v2.5.0): history/countries/*.txt (16 DH-base non-overridden tags)
#   Idempotently inject 37 recruit_character entries (19 scientists + 18 advisors)
#   into history files (required by HOI4 1.20 engine; runtime recruit_character forbidden).
# ---------------------------------------------------------------------------

V250_BASE_COUNTRY_CHARACTERS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "history/countries/POL - Poland.txt",
        "recruit_character = POL_Zygmunt_Berling",
        (
            "DHGE_sci_POL_Marian_Rejewski",
            "DHGE_sci_POL_Zygmunt_Pulawski",
            "DHGE_sci_POL_Stefan_Banach",
            "DHGE_v250_POL_Stanislaw_Sosabowski",
            "DHGE_v250_POL_Zygmunt_Bohusz_Szyszko",
            "DHGE_v250_POL_Stefan_Frankowski",
            "DHGE_v250_POL_Xawery_Czernicki",
            "DHGE_v250_POL_Wlodzimierz_Steyer",
            "DHGE_v250_POL_Stanislaw_Mikolajczyk",
            "DHGE_v250_POL_Edward_Raczynski",
            "DHGE_v250_POL_Stanislaw_Ujejski",
        ),
    ),
    (
        "history/countries/TUR - Turkey.txt",
        "recruit_character = TUR_Sukru_Saracoglu",
        (
            "DHGE_sci_TUR_Nuri_Demirag",
            "DHGE_sci_TUR_Cahit_Arf",
            "DHGE_v250_TUR_Fahrettin_Altay",
            "DHGE_v250_TUR_Kazim_Orbay",
            "DHGE_v250_TUR_Salih_Omurtak",
            "DHGE_v250_TUR_Sukru_Okan",
            "DHGE_v250_TUR_Sadik_Altincan",
            "DHGE_v250_TUR_Ali_Fuat_Cebesoy",
            "DHGE_v250_TUR_Adnan_Menderes",
            "DHGE_v250_TUR_Hasan_Saka",
            "DHGE_v250_TUR_Saffet_Arikan",
            "DHGE_v250_TUR_Sabiha_Gokcen",
        ),
    ),
    (
        "history/countries/CAN - Canada.txt",
        "recruit_character = CAN_Harry_DeWolf",
        ("DHGE_sci_CAN_George_Volkoff",),
    ),
    (
        "history/countries/AST - Australia.txt",
        "recruit_character = AST_Harold_Farncomb",
        ("DHGE_sci_AST_Mark_Oliphant",),
    ),
    (
        "history/countries/SWE - Sweden.txt",
        "recruit_character = SWE_Jens_Stefenson",
        ("DHGE_sci_SWE_Lise_Meitner",),
    ),
    (
        "history/countries/HOL - Holland.txt",
        "recruit_character = HOL_Pieter_Sjoerds_Gerbrandy",
        ("DHGE_sci_HOL_Anthony_Fokker",),
    ),
    (
        "history/countries/BEL - Belgium.txt",
        "recruit_character = BEL_Georges_Timmermans",
        ("DHGE_sci_BEL_Georges_Lemaitre",),
    ),
    (
        "history/countries/SWI - Switzerland.txt",
        "recruit_character = SWI_Ernst_Wetter",
        ("DHGE_sci_SWI_Wolfgang_Pauli",),
    ),
    (
        "history/countries/CZE - Czechia.txt",
        "recruit_character = CZE_Zdenek_Fierlinger",
        ("DHGE_sci_CZE_Georg_Placzek",),
    ),
    (
        "history/countries/HUN - Hungary.txt",
        "recruit_character = HUN_Zoltan_Tildy",
        ("DHGE_sci_HUN_John_von_Neumann",),
    ),
    (
        "history/countries/ROM - Romania.txt",
        "recruit_character = ROM_Petru_Groza",
        ("DHGE_sci_ROM_Henri_Coanda",),
    ),
    (
        "history/countries/FIN - Finland.txt",
        "recruit_character = FIN_Woldemar_Hagglund",
        ("DHGE_sci_FIN_Aimo_Lahti",),
    ),
    (
        "history/countries/YUG - Yugoslavia.txt",
        "recruit_character = YUG_Arso_Jovanovic",
        ("DHGE_sci_YUG_Pavle_Savic",),
    ),
    (
        "history/countries/BRA - Brazil.txt",
        "recruit_character = BRA_Augusto_Rademaker",
        ("DHGE_sci_BRA_Cesar_Lattes",),
    ),
    (
        "history/countries/ARG - Argentina.txt",
        "recruit_character = ARG_Alberto_Teisaire",
        ("DHGE_sci_ARG_Enrique_Gaviola",),
    ),
    (
        "history/countries/RAJ - India.txt",
        "recruit_character = RAJ_Victor_Hope",
        ("DHGE_sci_RAJ_Homi_Bhabha",),
    ),
)

V250_CHAR_PATCH_MARKER = "# [Shattered Dawn v2.5.0 Patch 30] Scientists & Advisors"


def _patch_v250_base_country_characters(out_mod: Path) -> int:
    changed = 0
    for rel, anchor, char_ids in V250_BASE_COUNTRY_CHARACTERS:
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, nl = _read_text_meta(fp)
        missing = [cid for cid in char_ids if not re.search(rf"(?m)^\s*recruit_character\s*=\s*{re.escape(cid)}\b", text)]
        if not missing:
            if has_bom:
                _write_text_meta(fp, text, force_bom=False, nl=nl)
                changed += 1
            continue
        if anchor not in text:
            continue
        inject_lines = [anchor]
        if V250_CHAR_PATCH_MARKER not in text:
            inject_lines.append(V250_CHAR_PATCH_MARKER)
        for cid in missing:
            inject_lines.append(f"recruit_character = {cid}")
        new_text = text.replace(anchor, "\n".join(inject_lines), 1)
        assert _check_braces_balanced(new_text), f"{rel} brace balance failed"
        _write_text_meta(fp, new_text, force_bom=False, nl=nl)
        changed += 1
    return changed


def _verify_v250_base_country_characters(out_mod: Path) -> list[str]:
    errs: list[str] = []
    for rel, anchor, char_ids in V250_BASE_COUNTRY_CHARACTERS:
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, _ = _read_text_meta(fp)
        if has_bom:
            errs.append(f"[Patch 30] {rel} must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append(f"[Patch 30] {rel} has unbalanced braces")
            continue
        nc = _strip_comments(text)
        if anchor in nc:
            missing = [
                cid for cid in char_ids
                if not re.search(rf"(?m)^\s*recruit_character\s*=\s*{re.escape(cid)}\b", nc)
            ]
            if missing:
                errs.append(f"[Patch 30] {rel} missing recruit_character: {missing}")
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
# Patch 32 (v2.5.1): interface/countryconstructionsview.gui & interface/topbar.gui
#   Remove DH base `hide = yes` gates on Special Projects companion widgets:
#   - countryconstructionsview.gui: `possible_facility_constructions` (L402)
#   - topbar.gui: `prototype_rewards_aquired_bg` (L940) & `prototype_rewards_aquired` (L953)
# ---------------------------------------------------------------------------

V251_CCV_FACILITY_OLD = (
    '\t\t\tcontainerWindowType = {\n'
    '\t\t\t\tname = "possible_facility_constructions"\n'
    '\t\t\t\tposition = { x = 0 y = 400 }\n'
    '\t\t\t\tsize = { width = 267 height = 100% }\n'
    '\t\t\t\thide = yes\n'
)
V251_CCV_FACILITY_NEW = (
    '\t\t\tcontainerWindowType = {\n'
    '\t\t\t\tname = "possible_facility_constructions"\n'
    '\t\t\t\tposition = { x = 0 y = 400 }\n'
    '\t\t\t\tsize = { width = 267 height = 100% }\n'
)

V251_TOPBAR_BG_OLD = (
    '\t\t\t\t\ticonType = {\n'
    '\t\t\t\t\t\tname = "prototype_rewards_aquired_bg"\n'
    '\t\t\t\t\t\tspriteType = "GFX_topbar_alert_bg"\n'
    '\t\t\t\t\t\tposition = { x = -29 y = 20}\n'
    '\t\t\t\t\t\talwaystransparent = yes\n'
    '\t\t\t\t\t\tframe = 1\n'
    '\t\t\t\t\t\thide = yes # Delete this line when you want facilities to work\n'
    '\t\t\t\t\t}\n'
)
V251_TOPBAR_BG_NEW = (
    '\t\t\t\t\ticonType = {\n'
    '\t\t\t\t\t\tname = "prototype_rewards_aquired_bg"\n'
    '\t\t\t\t\t\tspriteType = "GFX_topbar_alert_bg"\n'
    '\t\t\t\t\t\tposition = { x = -29 y = 20}\n'
    '\t\t\t\t\t\talwaystransparent = yes\n'
    '\t\t\t\t\t\tframe = 1\n'
    '\t\t\t\t\t}\n'
)

V251_TOPBAR_TXT_OLD = (
    '\t\t\t\t\tinstantTextBoxType = {\n'
    '\t\t\t\t\t\tname = "prototype_rewards_aquired"\n'
    '\t\t\t\t\t\tposition = { x = -31 y = 20 }\n'
    '\t\t\t\t\t\tfont = "hoi_16mbs"\n'
    '\t\t\t\t\t\ttext = "999"\n'
    '\t\t\t\t\t\tformat = center\n'
    '\t\t\t\t\t\talwaystransparent = yes\n'
    '\t\t\t\t\t\tmaxWidth = 20\n'
    '\t\t\t\t\t\tmaxHeight = 24\n'
    '\t\t\t\t\t\tfixedsize = yes\n'
    '\t\t\t\t\t\thide = yes # Delete this line when you want facilities to work\n'
    '\t\t\t\t\t}\n'
)
V251_TOPBAR_TXT_NEW = (
    '\t\t\t\t\tinstantTextBoxType = {\n'
    '\t\t\t\t\t\tname = "prototype_rewards_aquired"\n'
    '\t\t\t\t\t\tposition = { x = -31 y = 20 }\n'
    '\t\t\t\t\t\tfont = "hoi_16mbs"\n'
    '\t\t\t\t\t\ttext = "999"\n'
    '\t\t\t\t\t\tformat = center\n'
    '\t\t\t\t\t\talwaystransparent = yes\n'
    '\t\t\t\t\t\tmaxWidth = 20\n'
    '\t\t\t\t\t\tmaxHeight = 24\n'
    '\t\t\t\t\t\tfixedsize = yes\n'
    '\t\t\t\t\t}\n'
)


def _patch_v251_special_projects_gui_unlock(out_mod: Path) -> int:
    changed = 0
    ccv_fp = out_mod / "interface/countryconstructionsview.gui"
    if ccv_fp.is_file():
        text, has_bom, nl = _read_text_meta(ccv_fp)
        new_text = text
        if V251_CCV_FACILITY_OLD in new_text:
            new_text = new_text.replace(V251_CCV_FACILITY_OLD, V251_CCV_FACILITY_NEW, 1)
        if new_text != text or has_bom:
            assert _check_braces_balanced(new_text), "countryconstructionsview.gui brace balance failed"
            _write_text_meta(ccv_fp, new_text, force_bom=False, nl=nl)
            changed += 1

    tb_fp = out_mod / "interface/topbar.gui"
    if tb_fp.is_file():
        text, has_bom, nl = _read_text_meta(tb_fp)
        new_text = text
        if V251_TOPBAR_BG_OLD in new_text:
            new_text = new_text.replace(V251_TOPBAR_BG_OLD, V251_TOPBAR_BG_NEW, 1)
        if V251_TOPBAR_TXT_OLD in new_text:
            new_text = new_text.replace(V251_TOPBAR_TXT_OLD, V251_TOPBAR_TXT_NEW, 1)
        if new_text != text or has_bom:
            assert _check_braces_balanced(new_text), "topbar.gui brace balance failed"
            _write_text_meta(tb_fp, new_text, force_bom=False, nl=nl)
            changed += 1

    return changed


def _gui_widget_depth1_text(nc: str, widget_name: str) -> str | None:
    """Return depth-1 text (excluding nested {...} children) inside the GUI widget named `widget_name`."""
    m = re.search(rf'name\s*=\s*"{re.escape(widget_name)}"', nc)
    if not m:
        return None
    open_idx = nc.rfind("{", 0, m.start())
    if open_idx == -1:
        return None
    depth = 0
    out: list[str] = []
    for ch in nc[open_idx:]:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                break
        elif depth == 1:
            out.append(ch)
    return "".join(out)


def _verify_v251_special_projects_gui_unlock(out_mod: Path) -> list[str]:
    errs: list[str] = []
    ccv_fp = out_mod / "interface/countryconstructionsview.gui"
    if ccv_fp.is_file():
        text, has_bom, _ = _read_text_meta(ccv_fp)
        if has_bom:
            errs.append("[Patch 32] interface/countryconstructionsview.gui must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append("[Patch 32] interface/countryconstructionsview.gui has unbalanced braces")
        else:
            body = _gui_widget_depth1_text(_strip_comments(text), "possible_facility_constructions")
            if body is not None and re.search(r"\bhide\s*=\s*yes\b", body):
                errs.append(
                    "[Patch 32] interface/countryconstructionsview.gui still has hide = yes on possible_facility_constructions"
                )

    tb_fp = out_mod / "interface/topbar.gui"
    if tb_fp.is_file():
        text, has_bom, _ = _read_text_meta(tb_fp)
        if has_bom:
            errs.append("[Patch 32] interface/topbar.gui must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append("[Patch 32] interface/topbar.gui has unbalanced braces")
        else:
            nc = _strip_comments(text)
            for wname in ("prototype_rewards_aquired_bg", "prototype_rewards_aquired"):
                body = _gui_widget_depth1_text(nc, wname)
                if body is not None and re.search(r"\bhide\s*=\s*yes\b", body):
                    errs.append(f"[Patch 32] interface/topbar.gui still has hide = yes on {wname}")

    return errs


# ---------------------------------------------------------------------------
# Patch 34 (v2.8.0): history/countries/*.txt (17 DH-base non-overridden tags)
#   Idempotently inject 95 recruit_character entries (6 China collab + 89 minor
#   officers/advisors; remaining 32 live in 8 mod/history/countries/*.txt)
#   so all 127 DHGE_v280_* characters are recruited at startup.
# ---------------------------------------------------------------------------

V280_BASE_COUNTRY_CHARACTERS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "history/countries/EHB - East Hebei.txt",
        "recruit_character = EHB_Wang_Kemin",
        (
            "DHGE_v280_EHB_Zhang_Yantian",
            "DHGE_v280_EHB_Li_Yunfeng",
            "DHGE_v280_EHB_Wang_Xitong",
        ),
    ),
    (
        "history/countries/MEN - Mengjiang.txt",
        "recruit_character = MEN_Namnansuren",
        (
            "DHGE_v280_MEN_Jodbajab",
            "DHGE_v280_MEN_Altanochir",
            "DHGE_v280_MEN_Wu_Heling",
        ),
    ),
    (
        "history/countries/PHI - Philippines.txt",
        "recruit_character = PHI_Frank_Murphy",
        (
            "DHGE_v280_PHI_Basilio_Valdes",
            "DHGE_v280_PHI_Mateo_Capinpin",
            "DHGE_v280_PHI_Fidel_Segundo",
            "DHGE_v280_PHI_Guillermo_Francisco",
            "DHGE_v280_PHI_Jose_Andrada",
            "DHGE_v280_PHI_Jesus_Villamor",
        ),
    ),
    (
        "history/countries/SIA - Siam.txt",
        "recruit_character = SIA_Plaek_Phibunsongkhram",
        (
            "DHGE_v280_SIA_Charun_Rattanakun",
            "DHGE_v280_SIA_Phin_Choonhavan",
            "DHGE_v280_SIA_Sarit_Thanarat",
            "DHGE_v280_SIA_Mangkon_Phromyothi",
            "DHGE_v280_SIA_Sindhu_Kamalanavin",
            "DHGE_v280_SIA_Fuen_Ronnaphagrad",
        ),
    ),
    (
        "history/countries/DEI - Dutch East Indies.txt",
        "recruit_character = DEI_Hubertus_van_Mook",
        (
            "DHGE_v280_DEI_Gerardus_Berenschot",
            "DHGE_v280_DEI_Wybrandus_Schilling",
            "DHGE_v280_DEI_Pierre_Pesman",
            "DHGE_v280_DEI_Gustav_Ilgen",
            "DHGE_v280_DEI_Conrad_Helfrich",
            "DHGE_v280_DEI_Ludolph_van_Oyen",
        ),
    ),
    (
        "history/countries/VIN - Vietnam.txt",
        "recruit_character = VIN_Tran_Trong_Kim",
        (
            "DHGE_v280_VIN_Eugene_Mordant",
            "DHGE_v280_VIN_Gabriel_Sabattier",
            "DHGE_v280_VIN_Hoang_Van_Thai",
            "DHGE_v280_VIN_Nguyen_Binh",
            "DHGE_v280_VIN_Vuong_Thua_Vu",
            "DHGE_v280_VIN_Pham_Van_Dong",
        ),
    ),
    (
        "history/countries/MON - Mongolia.txt",
        "recruit_character = MON_Anandyn_Amar",
        (
            "DHGE_v280_MON_Khorloogiin_Choibalsan",
            "DHGE_v280_MON_Gelegdorjiin_Demid",
            "DHGE_v280_MON_Jamjangiin_Lhagvasuren",
            "DHGE_v280_MON_Batyn_Dorj",
            "DHGE_v280_MON_Lodongiin_Dandar",
            "DHGE_v280_MON_Yumjaagiin_Tsedenbal",
        ),
    ),
    (
        "history/countries/TIB - Tibet.txt",
        "recruit_character = TIB_Thubten_Gyatso",
        (
            "DHGE_v280_TIB_Tsarong_Dazang",
            "DHGE_v280_TIB_Ngabo_Ngawang",
            "DHGE_v280_TIB_Trimon_Norbu",
            "DHGE_v280_TIB_Khyung_Ram",
            "DHGE_v280_TIB_Lhalu_Tsewang",
            "DHGE_v280_TIB_Shakabpa_Wangchuk",
        ),
    ),
    (
        "history/countries/PRU - Peru.txt",
        "recruit_character = PRU_Manuel_Prado_Ugarteche",
        (
            "DHGE_v280_PRU_Eloy_Ureta",
            "DHGE_v280_PRU_Manuel_Odria",
            "DHGE_v280_PRU_Luis_Vinatea",
            "DHGE_v280_PRU_Antonio_Silva",
            "DHGE_v280_PRU_Federico_Diaz_Dulanto",
            "DHGE_v280_PRU_Jose_Quinones",
        ),
    ),
    (
        "history/countries/VEN - Venezuela.txt",
        "recruit_character = VEN_Isaias_Medina_Angarita",
        (
            "DHGE_v280_VEN_Eleazar_Lopez_Contreras",
            "DHGE_v280_VEN_Marcos_Perez_Jimenez",
            "DHGE_v280_VEN_Carlos_Delgado_Chalbaud",
            "DHGE_v280_VEN_Luis_Llovera_Paez",
            "DHGE_v280_VEN_Wolfgang_Larrazabal",
            "DHGE_v280_VEN_Arturo_Uslar_Pietri",
        ),
    ),
    (
        "history/countries/COL - Colombia.txt",
        "recruit_character = COL_Gustavo_Rojas_Pinilla",
        (
            "DHGE_v280_COL_Efrain_Rojas",
            "DHGE_v280_COL_Alfredo_Vazquez_Cobo",
            "DHGE_v280_COL_German_Ocampo",
            "DHGE_v280_COL_Alberto_Ruiz_Novoa",
            "DHGE_v280_COL_Ruben_Piedrahita",
            "DHGE_v280_COL_Eduardo_Santos",
        ),
    ),
    (
        "history/countries/CHL - Chile.txt",
        "recruit_character = CHL_Escudero_Oscar_Otarola",
        (
            "DHGE_v280_CHL_Carlos_Fuentes_Rabe",
            "DHGE_v280_CHL_Ariosto_Herrera",
            "DHGE_v280_CHL_Alfredo_Portales",
            "DHGE_v280_CHL_Guillermo_Barrios_Tirado",
            "DHGE_v280_CHL_Olegario_Reyes",
            "DHGE_v280_CHL_Arturo_Merino_Benitez",
        ),
    ),
    (
        "history/countries/EGY - Egypt.txt",
        "recruit_character = EGY_Abdel_Hakim_Amer",
        (
            "DHGE_v280_EGY_Ibrahim_Atallah",
            "DHGE_v280_EGY_Ahmed_Ali_al_Mwawi",
            "DHGE_v280_EGY_Muhammad_Haidar",
            "DHGE_v280_EGY_Saad_el_Shazly",
            "DHGE_v280_EGY_Mahmoud_Hamza",
            "DHGE_v280_EGY_Abdel_Latif_Boghdadi",
        ),
    ),
    (
        "history/countries/SAU - Saudi Arabia.txt",
        "recruit_character = SAU_Saud_al_Saud",
        (
            "DHGE_v280_SAU_Faisal_bin_Abdulaziz",
            "DHGE_v280_SAU_Mansour_bin_Abdulaziz",
            "DHGE_v280_SAU_Khalid_bin_Luway",
            "DHGE_v280_SAU_Saeed_al_Kurdi",
            "DHGE_v280_SAU_Abdullah_bin_Faisal",
            "DHGE_v280_SAU_Abdullah_al_Sulaiman",
        ),
    ),
    (
        "history/countries/POR - Portugal.txt",
        "recruit_character = POR_Jose_Vicente_de_Freitas",
        (
            "DHGE_v280_POR_Anibal_Passos_e_Sousa",
            "DHGE_v280_POR_Julio_Botelho_Moniz",
            "DHGE_v280_POR_Raul_Esteves",
            "DHGE_v280_POR_Jose_Beleza_Ferraz",
            "DHGE_v280_POR_Manuel_Ortigao_Bettencourt",
            "DHGE_v280_POR_Alfredo_Sintra",
        ),
    ),
    (
        "history/countries/DEN - Denmark.txt",
        "recruit_character = DEN_William_Wain_Prior",
        (
            "DHGE_v280_DEN_Ebbe_Gortz",
            "DHGE_v280_DEN_Erik_With",
            "DHGE_v280_DEN_Erik_Moller",
            "DHGE_v280_DEN_Hans_Rolsted",
            "DHGE_v280_DEN_Hjalmar_Rechnitzer",
            "DHGE_v280_DEN_Aage_Vedel",
        ),
    ),
    (
        "history/countries/IRE - Ireland.txt",
        "recruit_character = IRE_Michael_Costello",
        (
            "DHGE_v280_IRE_Michael_Brennan",
            "DHGE_v280_IRE_Hugo_MacNeill",
            "DHGE_v280_IRE_Liam_Archer",
            "DHGE_v280_IRE_Sean_MacEoin",
            "DHGE_v280_IRE_Jeremiah_Muirhead",
        ),
    ),
)

V280_CHAR_PATCH_MARKER = "# [Shattered Dawn v2.8.0 Patch 34] Minor & Collab Characters"


def _patch_v280_base_country_characters(out_mod: Path) -> int:
    changed = 0
    for rel, anchor, char_ids in V280_BASE_COUNTRY_CHARACTERS:
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, nl = _read_text_meta(fp)
        missing = [
            cid
            for cid in char_ids
            if not re.search(rf"(?m)^\s*recruit_character\s*=\s*{re.escape(cid)}\b", text)
        ]
        if not missing:
            if has_bom:
                _write_text_meta(fp, text, force_bom=False, nl=nl)
                changed += 1
            continue
        if anchor not in text:
            continue
        inject_lines = [anchor]
        if V280_CHAR_PATCH_MARKER not in text:
            inject_lines.append(V280_CHAR_PATCH_MARKER)
        for cid in missing:
            inject_lines.append(f"recruit_character = {cid}")
        new_text = text.replace(anchor, "\n".join(inject_lines), 1)
        assert _check_braces_balanced(new_text), f"{rel} brace balance failed"
        _write_text_meta(fp, new_text, force_bom=False, nl=nl)
        changed += 1
    return changed


def _verify_v280_base_country_characters(out_mod: Path) -> list[str]:
    errs: list[str] = []
    for rel, anchor, char_ids in V280_BASE_COUNTRY_CHARACTERS:
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, _ = _read_text_meta(fp)
        if has_bom:
            errs.append(f"[Patch 34] {rel} must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append(f"[Patch 34] {rel} has unbalanced braces")
            continue
        nc = _strip_comments(text)
        if anchor in nc:
            missing = [
                cid
                for cid in char_ids
                if not re.search(rf"(?m)^\s*recruit_character\s*=\s*{re.escape(cid)}\b", nc)
            ]
            if missing:
                errs.append(f"[Patch 34] {rel} missing recruit_character: {missing}")
    return errs


# ---------------------------------------------------------------------------
# Patch 35 (v3.0.0): history/countries/*.txt (9 DH-base non-overridden tags)
# Recruit 13 iconic postwar / Cold War statesmen defined in
# mod/common/characters/DHGE_v300_coldwar_leaders.txt (advisor-only, gated on
# date > 1945.1.1 or DHGE_act2_active so 1933 heads of state stay untouched).
# Runs AFTER Patch 30 (RAJ/POL/YUG) and Patch 34 (EGY) so anchors exist on
# both clean standalone rebuilds and incremental re-runs.
# ---------------------------------------------------------------------------
V300_BASE_COUNTRY_CHARACTERS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "history/countries/RAJ - India.txt",
        "recruit_character = DHGE_sci_RAJ_Homi_Bhabha",
        (
            "DHGE_v300_RAJ_Jawaharlal_Nehru",
            "DHGE_v300_RAJ_Vallabhbhai_Patel",
        ),
    ),
    (
        "history/countries/PAK - Pakistan.txt",
        "recruit_character = PAK_Muhammad_Ali_Jinnah",
        (
            "DHGE_v300_PAK_Muhammad_Ali_Jinnah",
            "DHGE_v300_PAK_Liaquat_Ali_Khan",
        ),
    ),
    (
        "history/countries/ISR - Israel.txt",
        "recruit_character = ISR_Chaim_Weizmann",
        (
            "DHGE_v300_ISR_David_Ben_Gurion",
        ),
    ),
    (
        "history/countries/EGY - Egypt.txt",
        "recruit_character = DHGE_v280_EGY_Abdel_Latif_Boghdadi",
        (
            "DHGE_v300_EGY_Gamal_Abdel_Nasser",
            "DHGE_v300_EGY_Anwar_Sadat",
        ),
    ),
    (
        "history/countries/CUB - Cuba.txt",
        "recruit_character = CUB_Fidel_Castro",
        (
            "DHGE_v300_CUB_Fidel_Castro",
            "DHGE_v300_CUB_Che_Guevara",
        ),
    ),
    (
        "history/countries/COG - Congo-Leopoldville.txt",
        "recruit_character = COG_Pierre_Ryckmans",
        (
            "DHGE_v300_COG_Patrice_Lumumba",
        ),
    ),
    (
        "history/countries/POL - Poland.txt",
        "recruit_character = DHGE_v250_POL_Stanislaw_Ujejski",
        (
            "DHGE_v300_POL_Wladyslaw_Gomulka",
        ),
    ),
    (
        "history/countries/YUG - Yugoslavia.txt",
        "recruit_character = DHGE_sci_YUG_Pavle_Savic",
        (
            "DHGE_v300_YUG_Josip_Broz_Tito",
        ),
    ),
    (
        "history/countries/INS - Indonesia.txt",
        "recruit_character = INS_Sukarno",
        (
            "DHGE_v300_INS_Sukarno",
        ),
    ),
)

V300_CHAR_PATCH_MARKER = "# [Shattered Dawn v3.0.0 Patch 35] Cold War Postwar Characters"


def _patch_v300_base_country_characters(out_mod: Path) -> int:
    changed = 0
    for rel, anchor, char_ids in V300_BASE_COUNTRY_CHARACTERS:
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, nl = _read_text_meta(fp)
        missing = [
            cid
            for cid in char_ids
            if not re.search(rf"(?m)^\s*recruit_character\s*=\s*{re.escape(cid)}\b", text)
        ]
        if not missing:
            if has_bom:
                _write_text_meta(fp, text, force_bom=False, nl=nl)
                changed += 1
            continue
        if anchor not in text:
            continue
        inject_lines = [anchor]
        if V300_CHAR_PATCH_MARKER not in text:
            inject_lines.append(V300_CHAR_PATCH_MARKER)
        for cid in missing:
            inject_lines.append(f"recruit_character = {cid}")
        new_text = text.replace(anchor, "\n".join(inject_lines), 1)
        assert _check_braces_balanced(new_text), f"{rel} brace balance failed"
        _write_text_meta(fp, new_text, force_bom=False, nl=nl)
        changed += 1
    return changed


def _verify_v300_base_country_characters(out_mod: Path) -> list[str]:
    errs: list[str] = []
    for rel, anchor, char_ids in V300_BASE_COUNTRY_CHARACTERS:
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, _ = _read_text_meta(fp)
        if has_bom:
            errs.append(f"[Patch 35] {rel} must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append(f"[Patch 35] {rel} has unbalanced braces")
            continue
        nc = _strip_comments(text)
        if anchor in nc:
            missing = [
                cid
                for cid in char_ids
                if not re.search(rf"(?m)^\s*recruit_character\s*=\s*{re.escape(cid)}\b", nc)
            ]
            if missing:
                errs.append(f"[Patch 35] {rel} missing recruit_character: {missing}")
    return errs


# ---------------------------------------------------------------------------
# Patch 36 (v3.0.1): history/countries/{SOM,ERI}.txt (base-only DH files)
# Recruit historical 1933-1935 Italian colonial governors defined in
# mod/common/characters/DHGE_v301_colonial_governors.txt (replaces random
# 1960s Somali leader Cabdulqaadir Cismaan Guled when SOM/ERI are ITA subjects).
# First-recruited governor (Rava / Astuto) is also explicitly promoted via
# promote_character = { character = ... ideology = fascism } in on_startup.
# ---------------------------------------------------------------------------
V301_COLONIAL_GOVERNORS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "history/countries/SOM - Somalia.txt",
        "# Characters\n#######################",
        (
            "DHGE_v301_SOM_Maurizio_Rava",
            "DHGE_v301_SOM_Rodolfo_Graziani",
        ),
    ),
    (
        "history/countries/ERI - Eritrea.txt",
        "# Characters\n#######################",
        (
            "DHGE_v301_ERI_Riccardo_Astuto",
            "DHGE_v301_ERI_Emilio_De_Bono",
        ),
    ),
    # v3.0.2 extension: 8 historical colonial governors across 4 base-only tags
    (
        "history/countries/SUD - Sudan.txt",
        "# Characters\n#######################",
        (
            "DHGE_v302_SUD_John_Maffey",
            "DHGE_v302_SUD_Stewart_Symes",
        ),
    ),
    (
        "history/countries/PAL - Palestine.txt",
        "# Characters\n#######################",
        (
            "DHGE_v302_PAL_Arthur_Wauchope",
            "DHGE_v302_PAL_Harold_MacMichael",
        ),
    ),
    (
        "history/countries/NGA - Nigeria.txt",
        "# Characters\n#######################",
        (
            "DHGE_v302_NGA_Donald_Cameron",
            "DHGE_v302_NGA_Bernard_Bourdillon",
        ),
    ),
    (
        "history/countries/RIF - Rif.txt",
        "# Characters\n#######################",
        (
            "DHGE_v302_RIF_Luciano_Lopez_Ferrer",
            "DHGE_v302_RIF_Juan_Moles",
        ),
    ),
)

V301_GOV_PATCH_MARKER = "# [Shattered Dawn v3.0.1 Patch 36] 1933-1935 Italian Colonial Governors"


def _patch_v301_colonial_governors(out_mod: Path) -> int:
    changed = 0
    for rel, anchor, char_ids in V301_COLONIAL_GOVERNORS:
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, nl = _read_text_meta(fp)
        missing = [
            cid
            for cid in char_ids
            if not re.search(rf"(?m)^\s*recruit_character\s*=\s*{re.escape(cid)}\b", text)
        ]
        if not missing:
            if has_bom:
                _write_text_meta(fp, text, force_bom=False, nl=nl)
                changed += 1
            continue
        if anchor not in text:
            continue
        inject_lines = [anchor]
        if V301_GOV_PATCH_MARKER not in text:
            inject_lines.append(V301_GOV_PATCH_MARKER)
        for cid in missing:
            inject_lines.append(f"recruit_character = {cid}")
        new_text = text.replace(anchor, "\n".join(inject_lines), 1)
        assert _check_braces_balanced(new_text), f"[Patch 36] {rel} brace balance failed"
        _write_text_meta(fp, new_text, force_bom=False, nl=nl)
        changed += 1
    return changed


def _verify_v301_colonial_governors(out_mod: Path) -> list[str]:
    errs: list[str] = []
    for rel, _anchor, char_ids in V301_COLONIAL_GOVERNORS:
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, _ = _read_text_meta(fp)
        if has_bom:
            errs.append(f"[Patch 36] {rel} must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append(f"[Patch 36] {rel} has unbalanced braces")
            continue
        nc = _strip_comments(text)
        missing = [
            cid
            for cid in char_ids
            if not re.search(rf"(?m)^\s*recruit_character\s*=\s*{re.escape(cid)}\b", nc)
        ]
        if missing:
            errs.append(f"[Patch 36] {rel} missing recruit_character: {missing}")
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
# Patch 38 (v3.0.1): Spy / Collab AI (§4.6) + DHGE_TELEMETRY_OPS + Sync Tokens
# Wires dhge_op_enhanced_collab, dhge_op_ultra_enigma, dhge_op_heavy_water_sabotage,
# operation_steal_tech_army/civilian, and operation_targeted_sabotage_industry into
# update_operation_ai, enables bounded major pre-war boost_ideology/propaganda in
# _Operation_Strategies.txt, and registers all 6 operation dynamic tokens in
# common/synchronized_dynamic_tokens/DH_tokens.txt (zero HOI4 1.20 OOS warnings).
# ---------------------------------------------------------------------------
V301_SPY_OPS_MARKER_EFF = "# [Shattered Dawn v3.0.1 Patch 38] Spy/Collab AI"
V301_SPY_OPS_MARKER_STRAT = "# [Shattered Dawn v3.0.1 Patch 38] Major Pre-War Missions"
V301_SPY_SYNC_TOKENS: tuple[str, ...] = (
    "dhge_op_enhanced_collab",
    "dhge_op_ultra_enigma",
    "dhge_op_heavy_water_sabotage",
    "operation_steal_tech_army",
    "operation_steal_tech_civilian",
    "operation_targeted_sabotage_industry",
)


def _patch_v301_spy_collab_ai(out_mod: Path) -> int:
    changed = 0
    eff_fp = out_mod / "common/scripted_effects/operation_strat_effects.txt"
    if eff_fp.is_file():
        text, has_bom, nl = _read_text_meta(eff_fp)
        if V301_SPY_OPS_MARKER_EFF not in text:
            anchor_sel = (
                "\t\t\t\tadd_to_temp_array = { operation_types = token:operation_boost_resistance }\n"
                "\t\t\t\tadd_to_temp_array = { operation_types_scores = 1000 }\n"
                "\t\t\t}"
            )
            inject_sel = (
                anchor_sel
                + f"\n\t\t\t{V301_SPY_OPS_MARKER_EFF} — include DHGE collab, cryptanalysis, tech-steal & sabotage ops\n"
                "\t\t\tif = {\n"
                "\t\t\t\tlimit = {\n"
                '\t\t\t\t\thas_dlc = "La Resistance"\n'
                "\t\t\t\t\tis_major = yes\n"
                "\t\t\t\t\tnum_of_operatives > 1\n"
                "\t\t\t\t\thas_collaboration = {\n"
                "\t\t\t\t\t\ttarget = var:generic_operation_target\n"
                "\t\t\t\t\t\tvalue < 0.75\n"
                "\t\t\t\t\t}\n"
                "\t\t\t\t\tOR = {\n"
                "\t\t\t\t\t\thas_government = fascist\n"
                "\t\t\t\t\t\thas_government = communist\n"
                "\t\t\t\t\t\thas_government = authoritarian\n"
                "\t\t\t\t\t\thas_war_with = var:generic_operation_target\n"
                "\t\t\t\t\t}\n"
                "\t\t\t\t}\n"
                "\t\t\t\tadd_to_temp_array = { operation_types = token:dhge_op_enhanced_collab }\n"
                "\t\t\t\tadd_to_temp_array = { operation_types_scores = 260 }\n"
                "\t\t\t}\n"
                "\t\t\tif = {\n"
                "\t\t\t\tlimit = {\n"
                '\t\t\t\t\thas_dlc = "La Resistance"\n'
                "\t\t\t\t\tnum_of_operatives > 1\n"
                "\t\t\t\t\thas_done_agency_upgrade = upgrade_form_department\n"
                "\t\t\t\t\thas_tech = Basic_Computing_Machine\n"
                "\t\t\t\t\thas_war_with = var:generic_operation_target\n"
                "\t\t\t\t}\n"
                "\t\t\t\tadd_to_temp_array = { operation_types = token:dhge_op_ultra_enigma }\n"
                "\t\t\t\tadd_to_temp_array = { operation_types_scores = 240 }\n"
                "\t\t\t}\n"
                "\t\t\tif = {\n"
                "\t\t\t\tlimit = {\n"
                '\t\t\t\t\thas_dlc = "La Resistance"\n'
                "\t\t\t\t\tis_major = yes\n"
                "\t\t\t\t\tnum_of_operatives > 1\n"
                "\t\t\t\t\thas_operation_token = {\n"
                "\t\t\t\t\t\ttag = var:generic_operation_target\n"
                "\t\t\t\t\t\ttoken = token_army\n"
                "\t\t\t\t\t}\n"
                "\t\t\t\t}\n"
                "\t\t\t\tadd_to_temp_array = { operation_types = token:operation_steal_tech_army }\n"
                "\t\t\t\tadd_to_temp_array = { operation_types_scores = 280 }\n"
                "\t\t\t}\n"
                "\t\t\tif = {\n"
                "\t\t\t\tlimit = {\n"
                '\t\t\t\t\thas_dlc = "La Resistance"\n'
                "\t\t\t\t\tis_major = yes\n"
                "\t\t\t\t\tnum_of_operatives > 1\n"
                "\t\t\t\t\thas_operation_token = {\n"
                "\t\t\t\t\t\ttag = var:generic_operation_target\n"
                "\t\t\t\t\t\ttoken = token_civilian\n"
                "\t\t\t\t\t}\n"
                "\t\t\t\t}\n"
                "\t\t\t\tadd_to_temp_array = { operation_types = token:operation_steal_tech_civilian }\n"
                "\t\t\t\tadd_to_temp_array = { operation_types_scores = 240 }\n"
                "\t\t\t}\n"
                "\t\t\tif = {\n"
                "\t\t\t\tlimit = {\n"
                '\t\t\t\t\thas_dlc = "La Resistance"\n'
                "\t\t\t\t\tnum_of_operatives > 1\n"
                "\t\t\t\t\thas_war_with = var:generic_operation_target\n"
                "\t\t\t\t\thas_operation_token = {\n"
                "\t\t\t\t\t\ttag = var:generic_operation_target\n"
                "\t\t\t\t\t\ttoken = token_resistance_contacts\n"
                "\t\t\t\t\t}\n"
                "\t\t\t\t}\n"
                "\t\t\t\tadd_to_temp_array = { operation_types = token:operation_targeted_sabotage_industry }\n"
                "\t\t\t\tadd_to_temp_array = { operation_types_scores = 320 }\n"
                "\t\t\t}\n"
                "\t\t\tif = {\n"
                "\t\t\t\tlimit = {\n"
                '\t\t\t\t\thas_dlc = "La Resistance"\n'
                "\t\t\t\t\tis_major = yes\n"
                "\t\t\t\t\tnum_of_operatives > 1\n"
                "\t\t\t\t\tdate > 1941.1.1\n"
                "\t\t\t\t\tvar:generic_operation_target = { has_tech = Atomic_Research_Tech }\n"
                "\t\t\t\t}\n"
                "\t\t\t\tadd_to_temp_array = { operation_types = token:dhge_op_heavy_water_sabotage }\n"
                "\t\t\t\tadd_to_temp_array = { operation_types_scores = 300 }\n"
                "\t\t\t}"
            )
            anchor_log = (
                "\t\t\tif = {\n"
                "\t\t\t\tlimit = { check_expr = { value = v greater_than = 0 } }\n"
                "\t\t\t\tset_variable = { generic_operation_type_to_run = operation_types^i } # used in ai strat generic_operation_ai\n"
                "\t\t\t}"
            )
            inject_log = (
                "\t\t\tif = {\n"
                "\t\t\t\tlimit = { check_expr = { value = v greater_than = 0 } }\n"
                "\t\t\t\tset_variable = { generic_operation_type_to_run = operation_types^i } # used in ai strat generic_operation_ai\n"
                "\t\t\t\tif = {\n"
                "\t\t\t\t\tlimit = {\n"
                "\t\t\t\t\t\tNOT = { has_country_flag = DHGE_ops_log_cd }\n"
                "\t\t\t\t\t\tOR = {\n"
                "\t\t\t\t\t\t\toriginal_tag = GER\n"
                "\t\t\t\t\t\t\toriginal_tag = SOV\n"
                "\t\t\t\t\t\t\toriginal_tag = ENG\n"
                "\t\t\t\t\t\t\toriginal_tag = USA\n"
                "\t\t\t\t\t\t\toriginal_tag = JAP\n"
                "\t\t\t\t\t\t\toriginal_tag = ITA\n"
                "\t\t\t\t\t\t\toriginal_tag = FRA\n"
                "\t\t\t\t\t\t}\n"
                "\t\t\t\t\t}\n"
                "\t\t\t\t\tset_country_flag = { flag = DHGE_ops_log_cd value = 1 days = 90 }\n"
                '\t\t\t\t\tlog = "DHGE_TELEMETRY_OPS actor=[THIS.GetTag] target=[?generic_operation_target.GetTag] op=[?generic_operation_type_to_run.GetTokenKey] ops=[?num_of_operatives|0] date=[GetDateText]"\n'
                "\t\t\t\t}\n"
                "\t\t\t}"
            )
            if anchor_sel in text and anchor_log in text:
                new_text = text.replace(anchor_sel, inject_sel, 1).replace(anchor_log, inject_log, 1)
                assert _check_braces_balanced(new_text), "[Patch 38] operation_strat_effects.txt brace balance failed"
                _write_text_meta(eff_fp, new_text, force_bom=False, nl=nl)
                changed += 1
        elif "DHGE_ops_log_cd" not in text:
            # v3.0.2 --preserve-base upgrade: throttle legacy unthrottled DHGE_TELEMETRY_OPS line
            legacy_log = (
                "\t\t\tif = {\n"
                "\t\t\t\tlimit = { check_expr = { value = v greater_than = 0 } }\n"
                "\t\t\t\tset_variable = { generic_operation_type_to_run = operation_types^i } # used in ai strat generic_operation_ai\n"
                '\t\t\t\tlog = "DHGE_TELEMETRY_OPS actor=[THIS.GetTag] target=[?generic_operation_target.GetTag] op=[?generic_operation_type_to_run.GetTokenKey] ops=[?num_of_operatives|0] date=[GetDateText]"\n'
                "\t\t\t}"
            )
            throttled_log = (
                "\t\t\tif = {\n"
                "\t\t\t\tlimit = { check_expr = { value = v greater_than = 0 } }\n"
                "\t\t\t\tset_variable = { generic_operation_type_to_run = operation_types^i } # used in ai strat generic_operation_ai\n"
                "\t\t\t\tif = {\n"
                "\t\t\t\t\tlimit = {\n"
                "\t\t\t\t\t\tNOT = { has_country_flag = DHGE_ops_log_cd }\n"
                "\t\t\t\t\t\tOR = {\n"
                "\t\t\t\t\t\t\toriginal_tag = GER\n"
                "\t\t\t\t\t\t\toriginal_tag = SOV\n"
                "\t\t\t\t\t\t\toriginal_tag = ENG\n"
                "\t\t\t\t\t\t\toriginal_tag = USA\n"
                "\t\t\t\t\t\t\toriginal_tag = JAP\n"
                "\t\t\t\t\t\t\toriginal_tag = ITA\n"
                "\t\t\t\t\t\t\toriginal_tag = FRA\n"
                "\t\t\t\t\t\t}\n"
                "\t\t\t\t\t}\n"
                "\t\t\t\t\tset_country_flag = { flag = DHGE_ops_log_cd value = 1 days = 90 }\n"
                '\t\t\t\t\tlog = "DHGE_TELEMETRY_OPS actor=[THIS.GetTag] target=[?generic_operation_target.GetTag] op=[?generic_operation_type_to_run.GetTokenKey] ops=[?num_of_operatives|0] date=[GetDateText]"\n'
                "\t\t\t\t}\n"
                "\t\t\t}"
            )
            if legacy_log in text:
                new_text = text.replace(legacy_log, throttled_log, 1)
                assert _check_braces_balanced(new_text), "[Patch 38] operation_strat_effects.txt throttle brace balance failed"
                _write_text_meta(eff_fp, new_text, force_bom=False, nl=nl)
                changed += 1
            elif has_bom:
                _write_text_meta(eff_fp, text, force_bom=False, nl=nl)
                changed += 1
        elif has_bom:
            _write_text_meta(eff_fp, text, force_bom=False, nl=nl)
            changed += 1

    strat_fp = out_mod / "common/ai_strategy/_Operation_Strategies.txt"
    if strat_fp.is_file():
        text, has_bom, nl = _read_text_meta(strat_fp)
        legacy_missions = (
            "\tai_strategy = {\n"
            "\t\ttype = operative_mission\n"
            "\t\tmission = boost_ideology\n"
            "\t\tvalue = 60\n"
            "\t}\n"
            "\tai_strategy = {\n"
            "\t\ttype = operative_mission\n"
            "\t\tmission = propaganda\n"
            "\t\tvalue = 80\n"
            "\t}\n"
        )
        valid_missions = (
            "\tai_strategy = {\n"
            "\t\ttype = operative_mission\n"
            "\t\tmission = quiet_network\n"
            "\t\tvalue = 60\n"
            "\t}\n"
            "\tai_strategy = {\n"
            "\t\ttype = operative_mission\n"
            "\t\tmission = control_trade\n"
            "\t\tvalue = 80\n"
            "\t}\n"
        )
        if V301_SPY_OPS_MARKER_STRAT not in text and "DHGE_v301_major_prewar_operative_missions" not in text:
            anchor_m = (
                "#\tai_strategy = {\n#\t\ttype = operative_mission\n#\t\tmission = boost_ideology\n#\t\tvalue = 100\n#\t}\n"
                "#\tai_strategy = {\n#\t\ttype = operative_mission\n#\t\tmission = propaganda\n#\t\tvalue = 100\n#\t}"
            )
            if anchor_m in text:
                new_text = text.replace(anchor_m, anchor_m + "\n\t" + V301_SPY_OPS_MARKER_STRAT, 1)
                sep = "\n" if new_text.endswith("\n") else "\n\n"
                new_text += (
                    f"{sep}{V301_SPY_OPS_MARKER_STRAT}\n"
                    "DHGE_v301_major_prewar_operative_missions = {\n"
                    "\tenable = {\n"
                    '\t\thas_dlc = "La Resistance"\n'
                    "\t\tis_major = yes\n"
                    "\t\tnum_of_operatives > 2\n"
                    "\t\tdate > 1936.1.1\n"
                    "\t}\n"
                    "\tabort_when_not_enabled = yes\n"
                    + valid_missions
                    + "}\n"
                )
                assert _check_braces_balanced(new_text), "[Patch 38] _Operation_Strategies.txt brace balance failed"
                _write_text_meta(strat_fp, new_text, force_bom=False, nl=nl)
                changed += 1
        elif legacy_missions in text:
            # v3.0.2 --preserve-base upgrade: replace invalid script_enum_operative_mission_type values
            new_text = text.replace(legacy_missions, valid_missions, 1)
            assert _check_braces_balanced(new_text), "[Patch 38] _Operation_Strategies.txt upgrade brace balance failed"
            _write_text_meta(strat_fp, new_text, force_bom=False, nl=nl)
            changed += 1
        elif has_bom:
            _write_text_meta(strat_fp, text, force_bom=False, nl=nl)
            changed += 1

    tok_fp = out_mod / "common/synchronized_dynamic_tokens/DH_tokens.txt"
    if tok_fp.is_file():
        text, has_bom, nl = _read_text_meta(tok_fp)
        existing = {ln.strip() for ln in text.splitlines() if ln.strip()}
        missing = [tok for tok in V301_SPY_SYNC_TOKENS if tok not in existing]
        if missing:
            base = text if text.endswith("\n") or not text else text + "\n"
            new_text = base + "\n".join(missing) + "\n"
            _write_text_meta(tok_fp, new_text, force_bom=False, nl=nl)
            changed += 1
        elif has_bom:
            _write_text_meta(tok_fp, text, force_bom=False, nl=nl)
            changed += 1

    return changed


def _verify_v301_spy_collab_ai(out_mod: Path) -> list[str]:
    errs: list[str] = []
    eff_fp = out_mod / "common/scripted_effects/operation_strat_effects.txt"
    if eff_fp.is_file():
        text, has_bom, _ = _read_text_meta(eff_fp)
        if has_bom:
            errs.append("[Patch 38] common/scripted_effects/operation_strat_effects.txt must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append("[Patch 38] common/scripted_effects/operation_strat_effects.txt has unbalanced braces")
        else:
            nc = _strip_comments(text)
            if "update_operation_ai" in nc:
                for tok in V301_SPY_SYNC_TOKENS:
                    if f"token:{tok}" not in nc:
                        errs.append(f"[Patch 38] operation_strat_effects.txt missing token:{tok}")
                if "DHGE_TELEMETRY_OPS" not in nc:
                    errs.append("[Patch 38] operation_strat_effects.txt missing DHGE_TELEMETRY_OPS telemetry log")
                if "DHGE_ops_log_cd" not in nc:
                    errs.append("[Patch 38] operation_strat_effects.txt missing DHGE_ops_log_cd 90d throttle")

    strat_fp = out_mod / "common/ai_strategy/_Operation_Strategies.txt"
    if strat_fp.is_file():
        text, has_bom, _ = _read_text_meta(strat_fp)
        if has_bom:
            errs.append("[Patch 38] common/ai_strategy/_Operation_Strategies.txt must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append("[Patch 38] common/ai_strategy/_Operation_Strategies.txt has unbalanced braces")
        else:
            nc = _strip_comments(text)
            if "enable_operative_missions" in nc and "DHGE_v301_major_prewar_operative_missions" not in nc:
                errs.append("[Patch 38] _Operation_Strategies.txt missing DHGE_v301_major_prewar_operative_missions")
            if "mission = boost_ideology" in nc:
                errs.append("[Patch 38] _Operation_Strategies.txt still contains invalid mission = boost_ideology")
            if "mission = propaganda" in nc:
                errs.append("[Patch 38] _Operation_Strategies.txt still contains invalid mission = propaganda")

    tok_fp = out_mod / "common/synchronized_dynamic_tokens/DH_tokens.txt"
    if tok_fp.is_file():
        text, has_bom, _ = _read_text_meta(tok_fp)
        if has_bom:
            errs.append("[Patch 38] common/synchronized_dynamic_tokens/DH_tokens.txt must not have UTF-8 BOM")
        existing = {ln.strip() for ln in text.splitlines() if ln.strip()}
        if "operation_infiltrate_civilian" in existing:
            missing = [tok for tok in V301_SPY_SYNC_TOKENS if tok not in existing]
            if missing:
                errs.append(f"[Patch 38] DH_tokens.txt missing synchronized operation tokens: {missing}")
    return errs


# ---------------------------------------------------------------------------
# Patch 39 (v3.0.1): Non-Core Occupied Manpower Realism (§6)
# Reduces compliance_25 recruitable_population (0.005 -> 0.001) and
# compliance_60 recruitable_population_factor (0.2 -> 0.04).
# ---------------------------------------------------------------------------
V301_COMPLIANCE_MP_MARKER = "# [Shattered Dawn v3.0.1 Patch 39] Non-Core Manpower"


def _patch_v301_compliance_manpower(out_mod: Path) -> int:
    fp = out_mod / "common/resistance_compliance_modifiers/compliance_modifiers.txt"
    if not fp.is_file():
        return 0
    text, has_bom, nl = _read_text_meta(fp)
    if V301_COMPLIANCE_MP_MARKER in text:
        if has_bom:
            _write_text_meta(fp, text, force_bom=False, nl=nl)
            return 1
        return 0
    a25 = "\tstate_modifier = {\n\t\trequired_garrison_factor = -0.25\n\t\trecruitable_population = 0.005\n\t}"
    r25 = f"\tstate_modifier = {{ {V301_COMPLIANCE_MP_MARKER}\n\t\trequired_garrison_factor = -0.25\n\t\trecruitable_population = 0.001\n\t}}"
    a60 = "\tstate_modifier = {\n\t\trecruitable_population_factor = 0.2\n\t}"
    r60 = "\tstate_modifier = {\n\t\trecruitable_population_factor = 0.04\n\t}"
    if a25 not in text or a60 not in text:
        return 0
    new_text = text.replace(a25, r25, 1).replace(a60, r60, 1)
    assert _check_braces_balanced(new_text), "[Patch 39] compliance_modifiers.txt brace balance failed"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v301_compliance_manpower(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "common/resistance_compliance_modifiers/compliance_modifiers.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if has_bom:
        errs.append("[Patch 39] compliance_modifiers.txt must not have UTF-8 BOM")
    if not _check_braces_balanced(text):
        errs.append("[Patch 39] compliance_modifiers.txt has unbalanced braces")
        return errs
    nc = _strip_comments(text)
    if "compliance_25" in nc:
        if re.search(r"\brecruitable_population\s*=\s*0\.005\b", nc):
            errs.append("[Patch 39] compliance_modifiers.txt still has recruitable_population = 0.005")
        elif not re.search(r"\brecruitable_population\s*=\s*0\.001\b", nc):
            errs.append("[Patch 39] compliance_modifiers.txt missing recruitable_population = 0.001")
    if "compliance_60" in nc:
        if re.search(r"\brecruitable_population_factor\s*=\s*0\.2\b", nc):
            errs.append("[Patch 39] compliance_modifiers.txt still has recruitable_population_factor = 0.2")
        elif not re.search(r"\brecruitable_population_factor\s*=\s*0\.04\b", nc):
            errs.append("[Patch 39] compliance_modifiers.txt missing recruitable_population_factor = 0.04")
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
# Patch 42 (v3.0.2): events/SOV_events.txt
#   (a) SOV_Generals_Promotions.1..11: original_tag = SOV -> tag = SOV so dynamic
#       collab/civil-war tag D04 cannot steal fire_only_once & emit 32 scope errors.
#   (b) SOV_Generals_Promotions.7: guard Rokossovsky flag with has_character.
#   (c) SOV_Nuclear_Bomb.2: mark state 1785 (Semipalatinsk) nuclear_test_site.
# ---------------------------------------------------------------------------
def _patch_named_block(text: str, header_pattern: str, transform) -> str:
    m = re.search(header_pattern, text, re.M)
    if not m:
        return text
    brace = text.find("{", m.start())
    if brace < 0:
        return text
    end = _find_matching_brace(text, brace)
    if end < 0:
        return text
    old_blk = text[m.start() : end + 1]
    new_blk = transform(old_blk)
    if new_blk == old_blk:
        return text
    return text[: m.start()] + new_blk + text[end + 1 :]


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
# Patch 44 (v3.0.2): history/countries/SWI - Switzerland.txt — 1943-1950 presidents
# ---------------------------------------------------------------------------
V302_SWI_PRESIDENTS: tuple[str, ...] = (
    "SWI_Enrico_Celio",
    "SWI_Walther_Stampfli",
    "SWI_Eduard_von_Steiger",
    "SWI_Karl_Kobelt",
    "SWI_Ernst_Nobs",
    "SWI_Max_Petitpierre",
)
V302_SWI_MARKER = "# [Shattered Dawn v3.0.2] Recruit 1943-1950 Swiss Federal Presidents defined in common/characters/SWI.txt"


def _patch_v302_swi_presidents(out_mod: Path) -> int:
    fp = out_mod / "history/countries/SWI - Switzerland.txt"
    if not fp.is_file():
        return 0
    text, has_bom, nl = _read_text_meta(fp)
    anchor = "recruit_character = SWI_Ernst_Wetter"
    if anchor not in text:
        return 0
    missing = [
        cid for cid in V302_SWI_PRESIDENTS
        if not re.search(rf"(?m)^\s*recruit_character\s*=\s*{re.escape(cid)}\b", text)
    ]
    if not missing and not has_bom:
        return 0
    if missing:
        lines = [anchor]
        if V302_SWI_MARKER not in text:
            lines.append(V302_SWI_MARKER)
        lines.extend(f"recruit_character = {cid}" for cid in missing)
        new_text = text.replace(anchor, "\n".join(lines), 1)
    else:
        new_text = text
    assert _check_braces_balanced(new_text), "[Patch 44] SWI - Switzerland.txt brace balance failed"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v302_swi_presidents(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "history/countries/SWI - Switzerland.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if "SWI_Ernst_Wetter" not in text:
        return errs
    if has_bom:
        errs.append("[Patch 44] history/countries/SWI - Switzerland.txt must not have UTF-8 BOM")
    if not _check_braces_balanced(text):
        errs.append("[Patch 44] history/countries/SWI - Switzerland.txt has unbalanced braces")
        return errs
    nc = _strip_comments(text)
    missing = [
        cid for cid in V302_SWI_PRESIDENTS
        if not re.search(rf"(?m)^\s*recruit_character\s*=\s*{re.escape(cid)}\b", nc)
    ]
    if missing:
        errs.append(f"[Patch 44] SWI - Switzerland.txt missing recruit_character: {missing}")
    return errs


# ---------------------------------------------------------------------------
# Patch 45 (v3.0.2): sound/DH_animation_sound{,effects}.asset — drop missing MN1891_30_fire_5.wav
# ---------------------------------------------------------------------------
def _patch_v302_missing_mosin_wav(out_mod: Path) -> int:
    changed = 0
    sfx_fp = out_mod / "sound/DH_animation_soundeffects.asset"
    if sfx_fp.is_file():
        text, has_bom, nl = _read_text_meta(sfx_fp)
        old_line = "\t\tsound = MN1891_30_fire_5\n"
        new_text = text.replace(old_line, "", 1) if old_line in text else text
        if new_text != text or has_bom:
            assert _check_braces_balanced(new_text), "[Patch 45] DH_animation_soundeffects.asset brace balance failed"
            _write_text_meta(sfx_fp, new_text, force_bom=False, nl=nl)
            changed += 1

    snd_fp = out_mod / "sound/DH_animation_sound.asset"
    if snd_fp.is_file():
        text, has_bom, nl = _read_text_meta(snd_fp)
        old_blk = (
            "sound =\n"
            "{\n"
            '\tname = "MN1891_30_fire_5"\n'
            '\tfile = "animations/firearms/MN1891_30_fire_5.wav"\n'
            "\talways_load = no\n"
            "}\n"
        )
        old_blk_eof = old_blk[:-1]
        if old_blk in text:
            new_text = text.replace(old_blk, "", 1)
        elif old_blk_eof in text:
            new_text = text.replace(old_blk_eof, "", 1)
        else:
            new_text = text
        if new_text != text or has_bom:
            assert _check_braces_balanced(new_text), "[Patch 45] DH_animation_sound.asset brace balance failed"
            _write_text_meta(snd_fp, new_text, force_bom=False, nl=nl)
            changed += 1
    return changed


def _verify_v302_missing_mosin_wav(out_mod: Path) -> list[str]:
    errs: list[str] = []
    for rel in ("sound/DH_animation_soundeffects.asset", "sound/DH_animation_sound.asset"):
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, _ = _read_text_meta(fp)
        if has_bom:
            errs.append(f"[Patch 45] {rel} must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append(f"[Patch 45] {rel} has unbalanced braces")
            continue
        if "MN1891_30_fire_5" in _strip_comments(text):
            errs.append(f"[Patch 45] {rel} still references missing MN1891_30_fire_5")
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

    # (b) Spec C: GER_Fall_Weserubung.2 & .3 (Denmark protectorate)
    wes2_old = (
        "\toption = {\n"
        "\t\tname = GER_Fall_Weserubung.2.A\n"
        "\t\tset_autonomy = {\n"
        "\t\t\ttarget = DEN\n"
        "\t\t\tautonomy_state = AUTONOMY_Mitstreiter\n"
        "\t\t\tend_wars = yes\n"
        "\t\t}"
    )
    wes2_new = (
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
    new_text = _patch_named_block(
        new_text,
        r"^country_event\s*=\s*\{\s*\n\s*id\s*=\s*GER_Fall_Weserubung\.2\b",
        lambda blk: blk if "DHGE_den_protectorate" in blk else blk.replace(wes2_old, wes2_new, 1),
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
        ("GER_Fall_Weserubung.2", "AUTONOMY_Mitstreiter", "DHGE_den_protectorate"),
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


# ---------------------------------------------------------------------------
# Patch 68 (v3.0.3): common/ai_strategy/_DH_Production_Air.txt
#   Remove stray duplicate `enable = { always = yes }` in GENERIC_Factory_Balance_1
#   (slashes strategic_air_enable_mission_command 519x spam).
# ---------------------------------------------------------------------------

V303_PROD_AIR_OLD = (
    "GENERIC_Factory_Balance_1 = {\n"
    "\tenable = {\n"
    "\t\tis_major = yes\n"
    "\t\tnum_of_military_factories < 30\n"
    "\t\tnum_of_military_factories > 14\n"
    "\t}\n"
    "\tenable = { always = yes }\n"
    "\tabort_when_not_enabled = yes\n"
    "\tai_strategy = {\n"
    "\t\ttype = air_factory_balance\n"
    "\t\tvalue = 20\n"
    "\t}\n"
    "}"
)
V303_PROD_AIR_NEW = (
    "GENERIC_Factory_Balance_1 = {\n"
    "\tenable = {\n"
    "\t\tis_major = yes\n"
    "\t\tnum_of_military_factories < 30\n"
    "\t\tnum_of_military_factories > 14\n"
    "\t}\n"
    "\t# [DHGE v3.0.3] Removed stray duplicate `enable = { always = yes }` that gave +20 air_factory_balance to all 150+ minors\n"
    "\tabort_when_not_enabled = yes\n"
    "\tai_strategy = {\n"
    "\t\ttype = air_factory_balance\n"
    "\t\tvalue = 20\n"
    "\t}\n"
    "}"
)


def _patch_v303_production_air_stray_enable(out_mod: Path) -> int:
    fp = out_mod / "common/ai_strategy/_DH_Production_Air.txt"
    if not fp.is_file():
        return 0
    text, has_bom, nl = _read_text_meta(fp)
    if V303_PROD_AIR_OLD not in text:
        if has_bom:
            _write_text_meta(fp, text, force_bom=False, nl=nl)
            return 1
        return 0
    new_text = text.replace(V303_PROD_AIR_OLD, V303_PROD_AIR_NEW, 1)
    assert _check_braces_balanced(new_text), "[Patch 68] _DH_Production_Air.txt brace balance failed"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v303_production_air_stray_enable(out_mod: Path) -> list[str]:
    errs: list[str] = []
    fp = out_mod / "common/ai_strategy/_DH_Production_Air.txt"
    if not fp.is_file():
        return errs
    text, has_bom, _ = _read_text_meta(fp)
    if has_bom:
        errs.append("[Patch 68] _DH_Production_Air.txt must not have UTF-8 BOM")
    if not _check_braces_balanced(text):
        errs.append("[Patch 68] _DH_Production_Air.txt has unbalanced braces")
        return errs
    nc = _strip_comments(text)
    m = re.search(r"(?m)^GENERIC_Factory_Balance_1\s*=\s*\{", nc)
    if m:
        end = _find_matching_brace(nc, nc.index("{", m.start()))
        blk = nc[m.start() : end + 1] if end > 0 else ""
        if re.search(r"\benable\s*=\s*\{\s*always\s*=\s*yes\s*\}", blk):
            errs.append("[Patch 68] GENERIC_Factory_Balance_1 still has stray duplicate enable = { always = yes }")
    return errs


# ---------------------------------------------------------------------------
# Patch 69 (v3.0.3): Runtime error.log loc & script guards (UI Patches A, B, C, E)
#   - A: _DH_Cabinet_and_Laws_l_{english,simp_chinese}.yml texticon space (BOM!)
#   - B: events/_Misc_Flavor_events.txt SHD_Han_Fuju has_character guard
#   - C: _Reserves_And_Militias_scripted_effects.txt 217/219 has_resistance = yes
#   - E: common/decisions/SOV_decisions.txt 32 evacuation remove_building guards
# ---------------------------------------------------------------------------

V303_CABINET_LOC_SPECS = (
    (
        "localisation/english/replace/_DH_Cabinet_and_Laws_l_english.yml",
        ' Minister_of_Security_cost_factor: "£political_advisor_cost_texticonInterior Minister Cost"',
        ' Minister_of_Security_cost_factor: "£political_advisor_cost_texticon Interior Minister Cost"',
    ),
    (
        "localisation/simp_chinese/replace/_DH_Cabinet_and_Laws_l_simp_chinese.yml",
        ' Minister_of_Security_cost_factor: "£political_advisor_cost_texticonInterior 内政部长花费"',
        ' Minister_of_Security_cost_factor: "£political_advisor_cost_texticon 内政部长花费"',
    ),
)
V303_HAN_FUJU_OLD = "\t\t\t\tretire_character = SHD_Han_Fuju"
V303_HAN_FUJU_NEW = (
    "\t\t\t\tif = {\n"
    "\t\t\t\t\tlimit = { has_character = SHD_Han_Fuju }\n"
    "\t\t\t\t\tretire_character = SHD_Han_Fuju\n"
    "\t\t\t\t}"
)
V303_RESERVES_RES_OLD = (
    "\t\t217 = {\n"
    "\t\t\tadd_resistance = 30\n"
    "\t\t}\n"
    "\t\t219 = {\n"
    "\t\t\tadd_resistance = 30\n"
    "\t\t}"
)
V303_RESERVES_RES_NEW = (
    "\t\t217 = {\n"
    "\t\t\tif = {\n"
    "\t\t\t\tlimit = { has_resistance = yes }\n"
    "\t\t\t\tadd_resistance = 30\n"
    "\t\t\t}\n"
    "\t\t}\n"
    "\t\t219 = {\n"
    "\t\t\tif = {\n"
    "\t\t\t\tlimit = { has_resistance = yes }\n"
    "\t\t\t\tadd_resistance = 30\n"
    "\t\t\t}\n"
    "\t\t}"
)
V303_SOV_RB_RE = re.compile(
    r"(?m)^\t\t\t\tremove_building = \{\n"
    r"\t\t\t\t\ttype = (industrial_complex|arms_factory)\n"
    r"\t\t\t\t\tlevel = (\d+)\n"
    r"\t\t\t\t\}"
)


def _v303_guard_sov_rb(m: re.Match[str]) -> str:
    btype, lvl = m.group(1), int(m.group(2))
    return (
        f"\t\t\t\tif = {{\n"
        f"\t\t\t\t\tlimit = {{ {btype} > {lvl - 1} }}\n"
        f"\t\t\t\t\tremove_building = {{\n"
        f"\t\t\t\t\t\ttype = {btype}\n"
        f"\t\t\t\t\t\tlevel = {lvl}\n"
        f"\t\t\t\t\t}}\n"
        f"\t\t\t\t}}"
    )


def _patch_v303_runtime_error_guards(out_mod: Path) -> int:
    changed = 0
    # Patch A: Cabinet & Laws yml (preserve UTF-8 BOM + existing CRLF/LF)
    for rel, old_s, new_s in V303_CABINET_LOC_SPECS:
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, nl = _read_text_meta(fp)
        if old_s in text:
            _write_text_meta(fp, text.replace(old_s, new_s, 1), force_bom=True, nl=nl)
            changed += 1
        elif not has_bom:
            _write_text_meta(fp, text, force_bom=True, nl=nl)
            changed += 1

    # Patch B: _Misc_Flavor_events.txt SHD_Han_Fuju
    mf_fp = out_mod / "events/_Misc_Flavor_events.txt"
    if mf_fp.is_file():
        text, has_bom, nl = _read_text_meta(mf_fp)
        if "limit = { has_character = SHD_Han_Fuju }" not in text and V303_HAN_FUJU_OLD in text:
            new_text = text.replace(V303_HAN_FUJU_OLD, V303_HAN_FUJU_NEW, 1)
            assert _check_braces_balanced(new_text), "[Patch 69] _Misc_Flavor_events.txt brace balance failed"
            _write_text_meta(mf_fp, new_text, force_bom=False, nl=nl)
            changed += 1
        elif has_bom:
            _write_text_meta(mf_fp, text, force_bom=False, nl=nl)
            changed += 1

    # Patch C: _Reserves_And_Militias_scripted_effects.txt
    rm_fp = out_mod / "common/scripted_effects/_Reserves_And_Militias_scripted_effects.txt"
    if rm_fp.is_file():
        text, has_bom, nl = _read_text_meta(rm_fp)
        if V303_RESERVES_RES_OLD in text:
            new_text = text.replace(V303_RESERVES_RES_OLD, V303_RESERVES_RES_NEW, 1)
            assert _check_braces_balanced(new_text), "[Patch 69] _Reserves_And_Militias_scripted_effects.txt brace balance failed"
            _write_text_meta(rm_fp, new_text, force_bom=False, nl=nl)
            changed += 1
        elif has_bom:
            _write_text_meta(rm_fp, text, force_bom=False, nl=nl)
            changed += 1

    # Patch E: SOV_decisions.txt 32 evacuation remove_building guards
    sd_fp = out_mod / "common/decisions/SOV_decisions.txt"
    if sd_fp.is_file():
        text, has_bom, nl = _read_text_meta(sd_fp)
        new_text, n_sub = V303_SOV_RB_RE.subn(_v303_guard_sov_rb, text)
        if n_sub > 0 or has_bom:
            assert _check_braces_balanced(new_text), "[Patch 69] SOV_decisions.txt brace balance failed"
            _write_text_meta(sd_fp, new_text, force_bom=False, nl=nl)
            changed += 1
    return changed


def _verify_v303_runtime_error_guards(out_mod: Path) -> list[str]:
    errs: list[str] = []
    for rel, old_s, _ in V303_CABINET_LOC_SPECS:
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, _ = _read_text_meta(fp)
        if not has_bom:
            errs.append(f"[Patch 69] {rel} must have UTF-8 BOM")
        if old_s in text:
            errs.append(f"[Patch 69] {rel} still missing space after political_advisor_cost_texticon")

    mf_fp = out_mod / "events/_Misc_Flavor_events.txt"
    if mf_fp.is_file():
        text, has_bom, _ = _read_text_meta(mf_fp)
        if has_bom:
            errs.append("[Patch 69] _Misc_Flavor_events.txt must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append("[Patch 69] _Misc_Flavor_events.txt has unbalanced braces")
        elif "retire_character = SHD_Han_Fuju" in text and "has_character = SHD_Han_Fuju" not in text:
            errs.append("[Patch 69] _Misc_Flavor_events.txt missing has_character = SHD_Han_Fuju guard")

    rm_fp = out_mod / "common/scripted_effects/_Reserves_And_Militias_scripted_effects.txt"
    if rm_fp.is_file():
        text, has_bom, _ = _read_text_meta(rm_fp)
        if has_bom:
            errs.append("[Patch 69] _Reserves_And_Militias_scripted_effects.txt must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append("[Patch 69] _Reserves_And_Militias_scripted_effects.txt has unbalanced braces")
        elif V303_RESERVES_RES_OLD in text:
            errs.append("[Patch 69] _Reserves_And_Militias_scripted_effects.txt missing has_resistance = yes guards on 217/219")

    sd_fp = out_mod / "common/decisions/SOV_decisions.txt"
    if sd_fp.is_file():
        text, has_bom, _ = _read_text_meta(sd_fp)
        if has_bom:
            errs.append("[Patch 69] SOV_decisions.txt must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append("[Patch 69] SOV_decisions.txt has unbalanced braces")
        elif V303_SOV_RB_RE.search(text):
            errs.append("[Patch 69] SOV_decisions.txt still has unguarded 4-tab evacuation remove_building blocks")
    return errs


# ---------------------------------------------------------------------------
# Patch 70 (v3.0.3): Wrap 14 duplicate add_country_leader_role sites across
#   9 base event files (UI Patch F: USA, SIA, FRA, JAP, NOR, ENG, PRC, FIN, AST).
#   Strips UTF-8 BOM from events/AST_events.txt.
# ---------------------------------------------------------------------------

V303_LEADER_ROLE_SPECS: tuple[tuple[str, str, str, str, str], ...] = (
    (
        "events/USA_events.txt",
        "USA_Franklin_D_Roosevelt",
        "social_liberalism",
        "",
        "\t\tadd_country_leader_role = {\n"
        "\t\t\tcharacter = USA_Franklin_D_Roosevelt\n"
        "\t\t\tpromote_leader = yes\n"
        "\t\t\tcountry_leader = {\n"
        "\t\t\t\tdesc = USA_Franklin_D_Roosevelt_desc\n"
        "\t\t\t\tideology = social_liberalism\n"
        "\t\t\t\ttraits = { POSITION_President SUBIDEOLOGY_Social_Liberalism }\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
    (
        "events/SIA_events.txt",
        "SIA_Phraya_Phahonphonphayuhasena",
        "social_conservatism",
        "",
        "\t\tadd_country_leader_role = {\n"
        "\t\t\tcharacter = SIA_Phraya_Phahonphonphayuhasena\n"
        "\t\t\tpromote_leader = yes\n"
        "\t\t\tcountry_leader = {\n"
        "\t\t\t\tideology = social_conservatism\n"
        "\t\t\t\ttraits = {\n"
        "\t\t\t\t\tPOSITION_Prime_Minister\n"
        "\t\t\t\t\tSUBIDEOLOGY_Social_Conservatism\n"
        "\t\t\t\t\tL_Old_General\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
    (
        "events/SIA_events.txt",
        "SIA_Plaek_Phibunsongkhram",
        "military_dictatorship",
        "",
        "\t\tadd_country_leader_role = {\n"
        "\t\t\tcharacter = SIA_Plaek_Phibunsongkhram\n"
        "\t\t\tpromote_leader = yes\n"
        "\t\t\tcountry_leader = {\n"
        "\t\t\t\tideology = military_dictatorship\n"
        "\t\t\t\ttraits = {\n"
        "\t\t\t\t\tPOSITION_Prime_Minister\n"
        "\t\t\t\t\tSUBIDEOLOGY_Military_Dictatorship\n"
        "\t\t\t\t\tL_Scheming_General\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
    (
        "events/FRA_events.txt",
        "FRA_Gaston_Doumergue",
        "social_conservatism",
        "",
        "\t\tadd_country_leader_role = {\n"
        "\t\t\tCharacter = FRA_Gaston_Doumergue\n"
        "\t\t\tPromote_leader = yes\n"
        "\t\t\tCountry_leader = {\n"
        "\t\t  \t\tideology = social_conservatism\n"
        "\t\t\t\ttraits = {\n"
        "\t\t\t\t\tPOSITION_President_du_Conseil\n"
        "\t\t\t\t\tL_Gastounet\n"
        "\t\t\t\t\tL_Bad_Health\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
    (
        "events/JAP_events.txt",
        "JAP_Keisuke_Okada",
        "authoritarian_conservatism",
        "",
        "\t\tadd_country_leader_role = {\n"
        "\t\t\tcharacter = JAP_Keisuke_Okada\n"
        "\t\t\tpromote_leader = yes\n"
        "\t\t\tcountry_leader = {\n"
        "\t\t\t\tdesc = JAP_Keisuke_Okada_desc\n"
        "\t\t\t\tideology = authoritarian_conservatism\n"
        "\t\t\t\ttraits = {\n"
        "\t\t\t\t\tPOSITION_Prime_Minister\n"
        "\t\t\t\t\tSUBIDEOLOGY_Authoritarian_Conservatism\n"
        "\t\t\t\t\tL_Old_Admiral\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
    (
        "events/JAP_events.txt",
        "JAP_Fumimaro_Konoe",
        "authoritarian_conservatism",
        "",
        "\t\tadd_country_leader_role = {\n"
        "\t\t\tcharacter = JAP_Fumimaro_Konoe\n"
        "\t\t\tpromote_leader = yes\n"
        "\t\t\tcountry_leader = {\n"
        "\t\t\t\tideology = authoritarian_conservatism\n"
        "\t\t\t\ttraits = {\n"
        "\t\t\t\t\tPOSITION_Prime_Minister\n"
        "\t\t\t\t\tSUBIDEOLOGY_Authoritarian_Conservatism\n"
        "\t\t\t\t\tL_Political_Protege\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
    (
        "events/NOR_events.txt",
        "NOR_Johan_Nygaardsvold",
        "social_democracy",
        "",
        "\t\tadd_country_leader_role = {\n"
        "\t\t\tcharacter = NOR_Johan_Nygaardsvold\n"
        "\t\t\tpromote_leader = yes\n"
        "\t\t\tcountry_leader = {\n"
        "\t\t\t\tideology = social_democracy\n"
        "\t\t\t\ttraits = {\n"
        "\t\t\t\t\tPOSITION_Prime_Minister\n"
        "\t\t\t\t\tSUBIDEOLOGY_Social_Democracy\n"
        "\t\t\t\t\tL_Ambitious_Union_Boss\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
    (
        "events/ENG_events.txt",
        "ENG_Neville_Chamberlain",
        "social_conservatism",
        "",
        "\t\tadd_country_leader_role = {\n"
        "\t\t\tcharacter = ENG_Neville_Chamberlain\n"
        "\t\t\tpromote_leader = yes\n"
        "\t\t\tcountry_leader = {\n"
        "\t\t\t\tideology = social_conservatism\n"
        "\t\t\t\ttraits = {\n"
        "\t\t\t\t\tPOSITION_Prime_Minister\n"
        "\t\t\t\t\tSUBIDEOLOGY_Social_Conservatism\n"
        "\t\t\t\t\tL_The_Pacifier\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
    (
        "events/ENG_events.txt",
        "ENG_Stanley_Baldwin",
        "social_conservatism",
        "",
        "\t\tadd_country_leader_role = {\n"
        "\t\t\tcharacter = ENG_Stanley_Baldwin\n"
        "\t\t\tpromote_leader = yes\n"
        "\t\t\tcountry_leader = {\n"
        "\t\t\t\tdesc = ENG_Stanley_Baldwin_desc\n"
        "\t\t\t\tideology = social_conservatism\n"
        "\t\t\t\ttraits = {\n"
        "\t\t\t\t\tPOSITION_Prime_Minister\n"
        "\t\t\t\t\tSUBIDEOLOGY_Social_Conservatism\n"
        "\t\t\t\t\tL_Naive_Optimist\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
    (
        "events/PRC_events.txt",
        "PRC_Mao_Zedong",
        "maoism",
        "",
        "\t\tadd_country_leader_role = {\n"
        "\t\t\tcharacter = PRC_Mao_Zedong\n"
        "\t\t\tpromote_leader = yes\n"
        "\t\t\tcountry_leader = {\n"
        "\t\t\t\tideology = maoism\n"
        "\t\t\t\ttraits = {\n"
        "\t\t\t\t\tPOSITION_Chairman\n"
        "\t\t\t\t\tSUBIDEOLOGY_Maoism\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
    (
        "events/FIN_events.txt",
        "FIN_Kyosti_Kallio",
        "social_liberalism",
        "",
        "\t\tadd_country_leader_role = {\n"
        "\t\t\tcharacter = FIN_Kyosti_Kallio\n"
        "\t\t\tpromote_leader = yes\n"
        "\t\t\tcountry_leader = {\n"
        "\t\t\t\tideology = social_liberalism\n"
        "\t\t\t\ttraits = {\n"
        "\t\t\t\t\tPOSITION_President\n"
        "\t\t\t\t\tSUBIDEOLOGY_Social_Liberalism\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
    (
        "events/FIN_events.txt",
        "FIN_Risto_Ryti",
        "social_liberalism",
        "",
        "\t\tadd_country_leader_role = {\n"
        "\t\t\tcharacter = FIN_Risto_Ryti\n"
        "\t\t\tpromote_leader = yes\n"
        "\t\t\tcountry_leader = {\n"
        "\t\t\t\tideology = social_liberalism\n"
        "\t\t\t\ttraits = {\n"
        "\t\t\t\t\tPOSITION_President\n"
        "\t\t\t\t\tSUBIDEOLOGY_Social_Liberalism\n"
        "\t\t\t\t\tL_Pragmatic_Statesman\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
    (
        "events/AST_events.txt",
        "AST_Robert_Menzies",
        "social_conservatism",
        "\t\t\t}\n\t\t}\n",
        "\t\tadd_country_leader_role = {\n"
        "\t\t\tcharacter = AST_Robert_Menzies\n"
        "\t\t\tpromote_leader = yes\n"
        "\t\t\tcountry_leader = {\n"
        "\t\t\t\tideology = social_conservatism\n"
        "\t\t\t\ttraits = {\n"
        "\t\t\t\t\tPOSITION_Prime_Minister\n"
        "\t\t\t\t\tSUBIDEOLOGY_Social_Conservatism\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
    (
        "events/AST_events.txt",
        "AST_Robert_Menzies",
        "social_conservatism",
        "\t\t\tname = AST_democratic_party\n\t\t}\n",
        "\t\tadd_country_leader_role = {\n"
        "\t\t\tcharacter = AST_Robert_Menzies\n"
        "\t\t\tpromote_leader = yes\n"
        "\t\t\tcountry_leader = {\n"
        "\t\t\t\tideology = social_conservatism\n"
        "\t\t\t\ttraits = {\n"
        "\t\t\t\t\tPOSITION_Prime_Minister\n"
        "\t\t\t\t\tSUBIDEOLOGY_Social_Conservatism\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
)


def _v303_wrap_leader_role(char: str, subideo: str, prefix: str, block: str) -> str:
    indented = "\n".join("\t" + ln for ln in block.split("\n"))
    guard = (
        f"can_be_country_leader = yes has_ideology = {subideo}"
        if char == "PRC_Mao_Zedong"
        else f"has_ideology = {subideo}"
    )
    return (
        f"{prefix}"
        f"\t\tif = {{\n"
        f"\t\t\tlimit = {{ {char} = {{ {guard} }} }}\n"
        f"\t\t\tpromote_character = {{ character = {char} ideology = {subideo} }}\n"
        f"\t\t}}\n"
        f"\t\telse = {{\n"
        f"{indented}\n"
        f"\t\t}}"
    )


def _patch_v303_duplicate_country_leader_role_guards(out_mod: Path) -> int:
    changed = 0
    by_file: dict[str, list[tuple[str, str, str, str]]] = {}
    for rel, char, subideo, prefix, block in V303_LEADER_ROLE_SPECS:
        by_file.setdefault(rel, []).append((char, subideo, prefix, block))
    for rel, items in by_file.items():
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, nl = _read_text_meta(fp)
        new_text = text
        for char, subideo, prefix, block in items:
            needle = prefix + block
            wrapped = _v303_wrap_leader_role(char, subideo, prefix, block)
            if wrapped in new_text:
                continue
            if needle in new_text:
                new_text = new_text.replace(needle, wrapped, 1)
        if new_text != text or has_bom:
            assert _check_braces_balanced(new_text), f"[Patch 70] {rel} brace balance failed"
            _write_text_meta(fp, new_text, force_bom=False, nl=nl)
            changed += 1
    return changed


def _verify_v303_duplicate_country_leader_role_guards(out_mod: Path) -> list[str]:
    errs: list[str] = []
    by_file: dict[str, list[tuple[str, str, str, str]]] = {}
    for rel, char, subideo, prefix, block in V303_LEADER_ROLE_SPECS:
        by_file.setdefault(rel, []).append((char, subideo, prefix, block))
    for rel, items in by_file.items():
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, _ = _read_text_meta(fp)
        if has_bom:
            errs.append(f"[Patch 70] {rel} must not have UTF-8 BOM")
        if not _check_braces_balanced(text):
            errs.append(f"[Patch 70] {rel} has unbalanced braces")
            continue
        for char, subideo, prefix, block in items:
            if (prefix + block) in text:
                errs.append(f"[Patch 70] {rel} still has unguarded add_country_leader_role for {char} ({subideo})")
    return errs


# ---------------------------------------------------------------------------
# Patch 71 (v3.0.4): Residual runtime error.log guards, FLA portrait casing,
# and GER_Fall_Anton mutex + telemetry log.
# ---------------------------------------------------------------------------
V304_LEADER_ROLE_SPECS: tuple[tuple[str, str, str, str, str, str], ...] = (
    (
        "events/JAP_events.txt",
        "JAP_Hiranuma_Kiichiro",
        "authoritarian_conservatism",
        "\t\t",
        "\t\tname = JAP_Hiranuma_Cabinet.1.A\n\t\tretire_country_leader = yes\n",
        "\t\tadd_country_leader_role = {\n"
        "\t\t\tcharacter = JAP_Hiranuma_Kiichiro\n"
        "\t\t\tpromote_leader = yes\n"
        "\t\t\tcountry_leader = {\n"
        "\t\t\t\tideology = authoritarian_conservatism\n"
        "\t\t\t\ttraits = {\n"
        "\t\t\t\t\tPOSITION_Prime_Minister\n"
        "\t\t\t\t\tSUBIDEOLOGY_Authoritarian_Conservatism\n"
        "\t\t\t\t\tL_Judge\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
    (
        "events/FRA_events.txt",
        "FRA_Paul_Reynaud",
        "social_conservatism",
        "\t\t",
        "\t\tname = FRA_Wartime_Tree.3.A\n",
        "\t\tadd_country_leader_role = {\n"
        "\t\t\tCharacter = FRA_Paul_Reynaud\n"
        "\t\t\tpromote_leader = yes\n"
        "\t\t\tcountry_leader = {\n"
        "\t\t\t\tideology = social_conservatism\n"
        "\t\t\t\ttraits = {\n"
        "\t\t\t\t\tSUBIDEOLOGY_Social_Conservatism\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
    (
        "events/AST_events.txt",
        "AST_John_Curtin",
        "social_democracy",
        "\t\t\t",
        "\t\t\t\tname = AST_democratic_party_ALP \n\t\t\t}\n",
        "\t\t\tadd_country_leader_role = {\n"
        "\t\t\t\tcharacter = AST_John_Curtin\n"
        "\t\t\t\tpromote_leader = yes\n"
        "\t\t\t\tcountry_leader = {\n"
        "\t\t\t   \t \tideology = social_democracy\n"
        "\t\t\t\t\tdesc = AST_John_Curtin_desc\n"
        "\t\t\t\t\ttraits = {\n"
        "\t\t\t\t\t\tPOSITION_Prime_Minister\n"
        "\t\t\t\t\t\tSUBIDEOLOGY_Social_Democracy\n"
        "\t\t\t\t\t}\n"
        "\t\t\t\t}\n"
        "\t\t\t}",
    ),
    (
        "events/AST_events.txt",
        "AST_John_Curtin",
        "social_democracy",
        "\t\t",
        "\t\t\tname = AST_democratic_party_ALP \n\t\t}\n",
        "\t\tadd_country_leader_role = {\n"
        "\t\t\tcharacter = AST_John_Curtin\n"
        "\t\t\tpromote_leader = yes\n"
        "\t\t\tcountry_leader = {\n"
        "\t\t\t\tideology = social_democracy\n"
        "\t\t\t\tdesc = AST_John_Curtin_desc\n"
        "\t\t\t\ttraits = {\n"
        "\t\t\t\t\tPOSITION_Prime_Minister\n"
        "\t\t\t\t\tSUBIDEOLOGY_Social_Democracy\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
    (
        "events/RAJ_events.txt",
        "RAJ_Archibald_Wavell",
        "colonial_administration",
        "\t\t",
        "\t\tname = RAJ_Viceroys.2.A\n\t\tretire_country_leader = yes\n",
        "\t\tadd_country_leader_role = {\n"
        "\t\t\tcharacter = RAJ_Archibald_Wavell\n"
        "\t\t\tpromote_leader = yes\n"
        "\t\t\tcountry_leader = {\n"
        "\t\t\t\tideology = colonial_administration\n"
        "\t\t\t\ttraits = {\n"
        "\t\t\t\t\tPOSITION_Viceroy\n"
        "\t\t\t\t\tSUBIDEOLOGY_Colonial_Administration\n"
        "\t\t\t\t\tL_Resigned_Generalissimo\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}",
    ),
)

_V304_ITA_TSOL_OLD = (
    "\t\t\t\t\t\tset_nationality = HLS\n"
    "\t\t\t\t\t\tadd_country_leader_role = {\n"
    "\t\t\t\t\t\t\tpromote_leader = yes\n"
    "\t\t\t\t\t\t\tcountry_leader = {\n"
    "\t\t\t\t\t\t\t\tideology = fascism\n"
    "\t\t\t\t\t\t\t\ttraits = {\n"
    "\t\t\t\t\t\t\t\t\tPOSITION_Prime_Minister\n"
    "\t\t\t\t\t\t\t\t\tSUBIDEOLOGY_Fascism\n"
    "\t\t\t\t\t\t\t\t\tL_Old_General\n"
    "\t\t\t\t\t\t\t\t}\n"
    "\t\t\t\t\t\t\t}\n"
    "\t\t\t\t\t\t}"
)
_V304_ITA_TSOL_NEW = (
    "\t\t\t\t\t\tset_nationality = HLS\n"
    "\t\t\t\t\t\tif = {\n"
    "\t\t\t\t\t\t\tlimit = { has_ideology = fascism }\n"
    "\t\t\t\t\t\t\tpromote_character = fascism\n"
    "\t\t\t\t\t\t}\n"
    "\t\t\t\t\t\telse = {\n"
    "\t\t\t\t\t\t\tadd_country_leader_role = {\n"
    "\t\t\t\t\t\t\t\tpromote_leader = yes\n"
    "\t\t\t\t\t\t\t\tcountry_leader = {\n"
    "\t\t\t\t\t\t\t\t\tideology = fascism\n"
    "\t\t\t\t\t\t\t\t\ttraits = {\n"
    "\t\t\t\t\t\t\t\t\t\tPOSITION_Prime_Minister\n"
    "\t\t\t\t\t\t\t\t\t\tSUBIDEOLOGY_Fascism\n"
    "\t\t\t\t\t\t\t\t\t\tL_Old_General\n"
    "\t\t\t\t\t\t\t\t\t}\n"
    "\t\t\t\t\t\t\t\t}\n"
    "\t\t\t\t\t\t\t}\n"
    "\t\t\t\t\t\t}"
)

_V304_PHI_QUEZON_OLD = (
    "\t\thidden_effect = {\n"
    "\t\t\tretire_character = PHI_Manuel_L_Quezon\n"
    "\t\t}"
)
_V304_PHI_QUEZON_NEW = (
    "\t\thidden_effect = {\n"
    "\t\t\tif = { limit = { has_character = PHI_Manuel_L_Quezon } retire_character = PHI_Manuel_L_Quezon }\n"
    "\t\t}"
)


def _v304_wrap_leader_role(char: str, subideo: str, indent: str, prefix: str, block: str) -> str:
    indented = "\n".join("\t" + ln for ln in block.split("\n"))
    return (
        f"{prefix}"
        f"{indent}if = {{\n"
        f"{indent}\tlimit = {{ {char} = {{ has_ideology = {subideo} }} }}\n"
        f"{indent}\tpromote_character = {{ character = {char} ideology = {subideo} }}\n"
        f"{indent}}}\n"
        f"{indent}else = {{\n"
        f"{indented}\n"
        f"{indent}}}"
    )


def _patch_v304_live_runtime_and_portrait_fixes(out_mod: Path) -> int:
    changed = 0
    # 1. Country-scope duplicate add_country_leader_role guards (5 sites)
    by_file: dict[str, list[tuple[str, str, str, str, str]]] = {}
    for rel, char, subideo, indent, prefix, block in V304_LEADER_ROLE_SPECS:
        by_file.setdefault(rel, []).append((char, subideo, indent, prefix, block))
    for rel, items in by_file.items():
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, has_bom, nl = _read_text_meta(fp)
        new_text = text
        for char, subideo, indent, prefix, block in items:
            needle = prefix + block
            wrapped = _v304_wrap_leader_role(char, subideo, indent, prefix, block)
            while needle in new_text:
                new_text = new_text.replace(needle, wrapped, 1)
        if new_text != text or has_bom:
            assert _check_braces_balanced(new_text), f"[Patch 71] {rel} brace balance failed"
            _write_text_meta(fp, new_text, force_bom=False, nl=nl)
            changed += 1

    # 2. ITA_events.txt character-scope Tsolakoglou guard
    ita_fp = out_mod / "events/ITA_events.txt"
    if ita_fp.is_file():
        text, has_bom, nl = _read_text_meta(ita_fp)
        if _V304_ITA_TSOL_NEW not in text and _V304_ITA_TSOL_OLD in text:
            new_text = text.replace(_V304_ITA_TSOL_OLD, _V304_ITA_TSOL_NEW, 1)
            assert _check_braces_balanced(new_text), "[Patch 71] events/ITA_events.txt brace balance failed"
            _write_text_meta(ita_fp, new_text, force_bom=False, nl=nl)
            changed += 1

    # 3. PHI_events.txt Quezon double-retire guard
    phi_fp = out_mod / "events/PHI_events.txt"
    if phi_fp.is_file():
        text, has_bom, nl = _read_text_meta(phi_fp)
        if _V304_PHI_QUEZON_NEW not in text and _V304_PHI_QUEZON_OLD in text:
            new_text = text.replace(_V304_PHI_QUEZON_OLD, _V304_PHI_QUEZON_NEW, 1)
            assert _check_braces_balanced(new_text), "[Patch 71] events/PHI_events.txt brace balance failed"
            _write_text_meta(phi_fp, new_text, force_bom=False, nl=nl)
            changed += 1

    # 4. FLA.txt zero-byte lowercase portrait casing fix (GFX_P_FLA_Staf_De_Clercq_0 -> GFX_P_FLA_Staf_de_Clercq_0)
    fla_fp = out_mod / "common/characters/FLA.txt"
    if fla_fp.is_file():
        text, has_bom, nl = _read_text_meta(fla_fp)
        if "GFX_P_FLA_Staf_De_Clercq_0" in text:
            new_text = text.replace("GFX_P_FLA_Staf_De_Clercq_0", "GFX_P_FLA_Staf_de_Clercq_0")
            assert _check_braces_balanced(new_text), "[Patch 71] common/characters/FLA.txt brace balance failed"
            _write_text_meta(fla_fp, new_text, force_bom=False, nl=nl)
            changed += 1

    # 5. GER_decisions.txt GER_Fall_Anton mutex + telemetry log
    dec_fp = out_mod / "common/decisions/GER_decisions.txt"
    if dec_fp.is_file():
        text, has_bom, nl = _read_text_meta(dec_fp)
        def _fix_anton(blk: str) -> str:
            out = blk
            old_or = "\t\t\t\tdate > 1942.11.1\n\t\t\t\thas_global_flag = DHGE_case_anton_triggered\n"
            new_or = "\t\t\t\tdate > 1942.11.1\n"
            if old_or in out:
                out = out.replace(old_or, new_or, 1)
            if "NOT = { has_global_flag = DHGE_case_anton_triggered }" not in out:
                out = out.replace(
                    "\t\tavailable = {\n",
                    "\t\tavailable = {\n\t\t\tNOT = { has_global_flag = DHGE_case_anton_triggered }\n",
                    1,
                )
            if "DHGE_CASE_ANTON_BASE_TRIGGERED" not in out:
                out = out.replace(
                    "\t\t\tset_global_flag = DHGE_case_anton_triggered\n",
                    "\t\t\tset_global_flag = DHGE_case_anton_triggered\n\t\t\tlog = \"DHGE_CASE_ANTON_BASE_TRIGGERED date=[GetDateText]\"\n",
                    1,
                )
            return out
        new_text = _patch_named_block(text, r"^\tGER_Fall_Anton\s*=\s*\{", _fix_anton)
        if new_text != text or has_bom:
            assert _check_braces_balanced(new_text), "[Patch 71] common/decisions/GER_decisions.txt brace balance failed"
            _write_text_meta(dec_fp, new_text, force_bom=False, nl=nl)
            changed += 1

    return changed


def _verify_v304_live_runtime_and_portrait_fixes(out_mod: Path) -> list[str]:
    errs: list[str] = []
    for rel, char, subideo, _indent, prefix, block in V304_LEADER_ROLE_SPECS:
        fp = out_mod / rel
        if fp.is_file():
            text, has_bom, _ = _read_text_meta(fp)
            if has_bom:
                errs.append(f"[Patch 71] {rel} must not have UTF-8 BOM")
            if not _check_braces_balanced(text):
                errs.append(f"[Patch 71] {rel} has unbalanced braces")
            elif (prefix + block) in text:
                errs.append(f"[Patch 71] {rel} still has unguarded add_country_leader_role for {char} ({subideo})")
    ita_fp = out_mod / "events/ITA_events.txt"
    if ita_fp.is_file():
        text, _, _ = _read_text_meta(ita_fp)
        if _V304_ITA_TSOL_OLD in text:
            errs.append("[Patch 71] events/ITA_events.txt still has unguarded Tsolakoglou add_country_leader_role")
    phi_fp = out_mod / "events/PHI_events.txt"
    if phi_fp.is_file():
        text, _, _ = _read_text_meta(phi_fp)
        if _V304_PHI_QUEZON_OLD in text:
            errs.append("[Patch 71] events/PHI_events.txt still has unguarded Quezon retire_character")
    fla_fp = out_mod / "common/characters/FLA.txt"
    if fla_fp.is_file():
        text, _, _ = _read_text_meta(fla_fp)
        if "GFX_P_FLA_Staf_De_Clercq_0" in text:
            errs.append("[Patch 71] common/characters/FLA.txt still uses uppercase De_Clercq")
    dec_fp = out_mod / "common/decisions/GER_decisions.txt"
    if dec_fp.is_file():
        text, _, _ = _read_text_meta(dec_fp)
        nc = _strip_comments(text)
        m = re.search(r"(?m)^\tGER_Fall_Anton\s*=\s*\{", nc)
        if m:
            end = _find_matching_brace(nc, nc.index("{", m.start()))
            blk = nc[m.start() : end + 1] if end > 0 else ""
            if "DHGE_CASE_ANTON_BASE_TRIGGERED" not in blk:
                errs.append("[Patch 71] GER_Fall_Anton missing DHGE_CASE_ANTON_BASE_TRIGGERED log")
            if "NOT = { has_global_flag = DHGE_case_anton_triggered }" not in blk:
                errs.append("[Patch 71] GER_Fall_Anton missing mutex NOT guard")
    return errs


# ---------------------------------------------------------------------------
# Public API (called by tools/build_standalone_release.py)
# ---------------------------------------------------------------------------

def apply_all_base_patches(out_mod: Path) -> int:
    """Apply all v3.0.3 DH-base surgical patches (1..70) idempotently. Returns count of modified/created files."""
    out_mod = Path(out_mod)
    if not out_mod.is_dir():
        return 0
    total = 0
    total += _patch_dh_on_daily(out_mod)
    total += _patch_dh_on_startup(out_mod)
    # NOTE [v2.1.1 P0-4]: Intentionally DO NOT patch _Diplomatic_action_scripted_gui.txt;
    # removing context_type = diplomatic_action causes HOI4 to default to player_context
    # with no visible trigger, pinning the War Room Intel panel permanently over topbar and breaking Esc.
    total += _patch_broken_yml_files(out_mod)
    total += _patch_tech_tree_errors(out_mod)
    total += _patch_broken_dlc_music(out_mod)
    total += _patch_state_modifiers_gfx(out_mod)
    total += _patch_dlc_entity_stubs(out_mod)
    total += _patch_characters_small_portraits(out_mod)
    total += _patch_bonus_runtime_collisions(out_mod)
    total += _patch_chi_executive_yuan_title(out_mod)
    total += _patch_chief_executive_zh_loc(out_mod)
    total += _patch_bormann_act2_available(out_mod)
    total += _patch_sov_aircraft_crash_node(out_mod)
    total += _patch_anschluss_historical_peace(out_mod)
    total += _patch_scw_faction_lock(out_mod)
    total += _patch_entity_missing_nodes(out_mod)
    total += _patch_spa_zh_ideas(out_mod)
    total += _patch_scw_residual_not_guards(out_mod)
    total += _patch_factions_120_rules_and_manifests(out_mod)
    total += _patch_base_tag_typos_and_formable_dups(out_mod)
    total += _patch_jap_collab_decisions_and_rng_scope(out_mod)
    total += _patch_v210_europe_and_act2_fixes(out_mod)
    total += _patch_autonomy_replace_loc(out_mod)
    total += _patch_v220_colonial_events(out_mod)
    total += _patch_v221_europe_barbarossa_and_greece(out_mod)
    total += _patch_v221_eastasia_fixes(out_mod)
    total += _patch_v230_curated_subideologies(out_mod)
    total += _patch_v230_naval_air_money_upkeep(out_mod)
    total += _patch_v230_postwar_fiscal_decisions(out_mod)
    total += _patch_v241_map_modes_debounce(out_mod)
    total += _patch_v241_script_enums_equipment(out_mod)
    total += _patch_v241_sov_antitank_oob(out_mod)
    total += _patch_v241_sov_econ_policy_unlock(out_mod)
    total += _patch_v250_money_tooltip_navy_air(out_mod)
    total += _patch_v250_clamp_current_loans_sum(out_mod)
    total += _patch_v250_base_country_characters(out_mod)
    total += _patch_v250_case_recall_and_navy_policy(out_mod)
    total += _patch_v251_special_projects_gui_unlock(out_mod)
    total += _patch_v280_base_country_characters(out_mod)
    total += _patch_v300_base_country_characters(out_mod)
    total += _patch_v301_colonial_governors(out_mod)
    total += _patch_v301_ets_khotan_scope(out_mod)
    total += _patch_v301_spy_collab_ai(out_mod)
    total += _patch_v301_compliance_manpower(out_mod)
    total += _patch_v301_egy_flip_guard(out_mod)
    total += _patch_v301_bul_coup_guard(out_mod)
    total += _patch_v302_sov_events_and_nuke_test(out_mod)
    total += _patch_v302_atrocity_5b_or_guard(out_mod)
    total += _patch_v302_swi_presidents(out_mod)
    total += _patch_v302_missing_mosin_wav(out_mod)
    total += _patch_v302_men_assembly_date_guard(out_mod)
    total += _patch_v302_sarawak_cn_unification(out_mod)
    total += _patch_v302_ger_events_schleicher_weserubung_danube(out_mod)
    total += _patch_v302_sov_decisions_persia_and_lit_claims(out_mod)
    total += _patch_v302_war_room_pre1946_and_barbarossa_loops(out_mod)
    total += _patch_v302_vichy_case_anton_and_neutrality(out_mod)
    total += _patch_v302_fin_bul_cobelligerent_and_marionettenstaat(out_mod)
    total += _patch_v302_ger_rks_formation(out_mod)
    total += _patch_v302_ger_ss_heavy_armor_company(out_mod)
    total += _patch_v302_usa_trinity_test_site(out_mod)
    total += _patch_v302_jap_hakko_ichiu_ai_weight(out_mod)
    total += _patch_v303_danish_straits_overlord_guard(out_mod)
    total += _patch_v303_vichy_neutrality_and_mbf(out_mod)
    total += _patch_v303_fall_anton_mbf_neighbor(out_mod)
    total += _patch_v303_ger_rks_occ_law_and_telemetry(out_mod)
    total += _patch_v303_mbf_barbarossa_groza_exclusions(out_mod)
    total += _patch_v303_fin_winter_and_continuation_war(out_mod)
    total += _patch_v303_ger_pbm_slo_nonbelligerent_rules(out_mod)
    total += _patch_v303_ecu_pru_bilateral_war(out_mod)
    total += _patch_v303_jap_indochina_vin_clean_peace(out_mod)
    total += _patch_v303_chi_fujian_isolation(out_mod)
    total += _patch_v303_axis_sov_pol_and_ita_gre_timing(out_mod)
    total += _patch_v303_production_air_stray_enable(out_mod)
    total += _patch_v303_runtime_error_guards(out_mod)
    total += _patch_v303_duplicate_country_leader_role_guards(out_mod)
    total += _patch_v304_live_runtime_and_portrait_fixes(out_mod)
    return total


def verify_all_base_patches(out_mod: Path) -> list[str]:
    """Verify every applicable v3.0.3 DH-base patch (1..70) is intact. Returns list of error messages (empty = PASS)."""
    out_mod = Path(out_mod)
    if not out_mod.is_dir():
        return []
    errs: list[str] = []
    errs.extend(_verify_dh_on_daily(out_mod))
    errs.extend(_verify_dh_on_startup(out_mod))
    errs.extend(_verify_broken_yml_files(out_mod))
    errs.extend(_verify_tech_tree_errors(out_mod))
    errs.extend(_verify_broken_dlc_music(out_mod))
    errs.extend(_verify_state_modifiers_gfx(out_mod))
    errs.extend(_verify_dlc_entity_stubs(out_mod))
    errs.extend(_verify_characters_small_portraits(out_mod))
    errs.extend(_verify_bonus_runtime_collisions(out_mod))
    errs.extend(_verify_chi_executive_yuan_title(out_mod))
    errs.extend(_verify_chief_executive_zh_loc(out_mod))
    errs.extend(_verify_bormann_act2_available(out_mod))
    errs.extend(_verify_sov_aircraft_crash_node(out_mod))
    errs.extend(_verify_anschluss_historical_peace(out_mod))
    errs.extend(_verify_scw_faction_lock(out_mod))
    errs.extend(_verify_entity_missing_nodes(out_mod))
    errs.extend(_verify_spa_zh_ideas(out_mod))
    errs.extend(_verify_scw_residual_not_guards(out_mod))
    errs.extend(_verify_factions_120_rules_and_manifests(out_mod))
    errs.extend(_verify_base_tag_typos_and_formable_dups(out_mod))
    errs.extend(_verify_jap_collab_decisions_and_rng_scope(out_mod))
    errs.extend(_verify_v210_europe_and_act2_fixes(out_mod))
    errs.extend(_verify_autonomy_replace_loc(out_mod))
    errs.extend(_verify_v220_colonial_events(out_mod))
    errs.extend(_verify_v221_europe_barbarossa_and_greece(out_mod))
    errs.extend(_verify_v221_eastasia_fixes(out_mod))
    errs.extend(_verify_v230_curated_subideologies(out_mod))
    errs.extend(_verify_v230_naval_air_money_upkeep(out_mod))
    errs.extend(_verify_v230_postwar_fiscal_decisions(out_mod))
    errs.extend(_verify_v241_map_modes_debounce(out_mod))
    errs.extend(_verify_v241_script_enums_equipment(out_mod))
    errs.extend(_verify_v241_sov_antitank_oob(out_mod))
    errs.extend(_verify_v241_sov_econ_policy_unlock(out_mod))
    errs.extend(_verify_v250_money_tooltip_navy_air(out_mod))
    errs.extend(_verify_v250_clamp_current_loans_sum(out_mod))
    errs.extend(_verify_v250_base_country_characters(out_mod))
    errs.extend(_verify_v250_case_recall_and_navy_policy(out_mod))
    errs.extend(_verify_v251_special_projects_gui_unlock(out_mod))
    errs.extend(_verify_v280_base_country_characters(out_mod))
    errs.extend(_verify_v300_base_country_characters(out_mod))
    errs.extend(_verify_v301_colonial_governors(out_mod))
    errs.extend(_verify_v301_ets_khotan_scope(out_mod))
    errs.extend(_verify_v301_spy_collab_ai(out_mod))
    errs.extend(_verify_v301_compliance_manpower(out_mod))
    errs.extend(_verify_v301_egy_flip_guard(out_mod))
    errs.extend(_verify_v301_bul_coup_guard(out_mod))
    errs.extend(_verify_v302_sov_events_and_nuke_test(out_mod))
    errs.extend(_verify_v302_atrocity_5b_or_guard(out_mod))
    errs.extend(_verify_v302_swi_presidents(out_mod))
    errs.extend(_verify_v302_missing_mosin_wav(out_mod))
    errs.extend(_verify_v302_men_assembly_date_guard(out_mod))
    errs.extend(_verify_v302_sarawak_cn_unification(out_mod))
    errs.extend(_verify_v302_ger_events_schleicher_weserubung_danube(out_mod))
    errs.extend(_verify_v302_sov_decisions_persia_and_lit_claims(out_mod))
    errs.extend(_verify_v302_war_room_pre1946_and_barbarossa_loops(out_mod))
    errs.extend(_verify_v302_vichy_case_anton_and_neutrality(out_mod))
    errs.extend(_verify_v302_fin_bul_cobelligerent_and_marionettenstaat(out_mod))
    errs.extend(_verify_v302_ger_rks_formation(out_mod))
    errs.extend(_verify_v302_ger_ss_heavy_armor_company(out_mod))
    errs.extend(_verify_v302_usa_trinity_test_site(out_mod))
    errs.extend(_verify_v302_jap_hakko_ichiu_ai_weight(out_mod))
    errs.extend(_verify_v303_danish_straits_overlord_guard(out_mod))
    errs.extend(_verify_v303_vichy_neutrality_and_mbf(out_mod))
    errs.extend(_verify_v303_fall_anton_mbf_neighbor(out_mod))
    errs.extend(_verify_v303_ger_rks_occ_law_and_telemetry(out_mod))
    errs.extend(_verify_v303_mbf_barbarossa_groza_exclusions(out_mod))
    errs.extend(_verify_v303_fin_winter_and_continuation_war(out_mod))
    errs.extend(_verify_v303_ger_pbm_slo_nonbelligerent_rules(out_mod))
    errs.extend(_verify_v303_ecu_pru_bilateral_war(out_mod))
    errs.extend(_verify_v303_jap_indochina_vin_clean_peace(out_mod))
    errs.extend(_verify_v303_chi_fujian_isolation(out_mod))
    errs.extend(_verify_v303_axis_sov_pol_and_ita_gre_timing(out_mod))
    errs.extend(_verify_v303_production_air_stray_enable(out_mod))
    errs.extend(_verify_v303_runtime_error_guards(out_mod))
    errs.extend(_verify_v303_duplicate_country_leader_role_guards(out_mod))
    errs.extend(_verify_v304_live_runtime_and_portrait_fixes(out_mod))
    return errs
