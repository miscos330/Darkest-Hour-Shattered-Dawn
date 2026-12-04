"""Idempotent post-merge base-layer patches for Darkest Hour: Shattered Dawn (v2.1.0).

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
# Patch 1: common/on_actions/DH_on_daily.txt (disable dead on_daily_FRA)
# ---------------------------------------------------------------------------

def _patch_dh_on_daily(out_mod: Path) -> int:
    fp = out_mod / "common/on_actions/DH_on_daily.txt"
    if not fp.is_file():
        return 0
    text, _, nl = _read_text_meta(fp)
    m = re.search(r"(?m)^([ \t]*on_daily_FRA\s*=\s*\{)", text)
    if not m:
        return 0
    end_idx = _find_matching_brace(text, text.index("{", m.start()))
    if end_idx < 0:
        return 0
    block = text[m.start() : end_idx + 1]
    commented = (
        "\t# [Shattered Dawn v2.1.0] Disabled dead on_daily_FRA (references superseded FRA_focus.txt)\n"
        + _comment_lines_block(block)
    )
    new_text = text[: m.start()] + commented + text[end_idx + 1 :]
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
# Patch 5: 15 Tech-Tree Load Errors
#   - Industry_And_Resources.txt: hide folder={} on the 6 unwired Power Grid techs
#     (keeps tech IDs alive for 53 history/countries files & DHGE_auto_research!)
#   - LAND_Special_Forces.txt: remove duplicate Static_Line path in Transport_Plane_1926
#   - interface/countrytechtreeview.gui: comment out dead wmd_folder_tab widget
# ---------------------------------------------------------------------------

def _patch_tech_tree_errors(out_mod: Path) -> int:
    patched = 0

    # 5a. common/technologies/Industry_And_Resources.txt
    fp = out_mod / "common/technologies/Industry_And_Resources.txt"
    if fp.is_file():
        text, _, nl = _read_text_meta(fp)
        new_text = text
        for tech_id in POWER_GRID_TECHS:
            m = re.search(rf"(?m)^([ \t]*{re.escape(tech_id)}\s*=\s*\{{)", new_text)
            if not m:
                continue
            blk_open = new_text.index("{", m.start())
            blk_close = _find_matching_brace(new_text, blk_open)
            if blk_close < 0:
                continue
            blk = new_text[m.start() : blk_close + 1]
            # Find active (uncommented) folder = { ... } block inside this tech
            fm = re.search(r"(?m)^([ \t]*folder\s*=\s*\{)", blk)
            if not fm:
                continue
            f_open = blk.index("{", fm.start())
            f_close = _find_matching_brace(blk, f_open)
            if f_close < 0:
                continue
            f_blk = blk[fm.start() : f_close + 1]
            f_commented = (
                "\t\t# [Shattered Dawn v2.1.0] Unwired Power Grid tech kept hidden (no industry_folder gridbox)\n"
                + _comment_lines_block(f_blk)
            )
            new_blk = blk[: fm.start()] + f_commented + blk[f_close + 1 :]
            new_text = new_text[: m.start()] + new_blk + new_text[blk_close + 1 :]
        if new_text != text:
            _write_text_meta(fp, new_text, force_bom=False, nl=nl)
            patched += 1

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
                errs.append(f"Industry_And_Resources.txt missing hidden tech definition '{tech_id}'")
                continue
            blk_close = _find_matching_brace(nc, nc.index("{", m.start()))
            if blk_close > 0:
                blk = nc[m.start() : blk_close + 1]
                if re.search(r"\bfolder\s*=\s*\{", blk):
                    errs.append(f"Unpatched Industry_And_Resources.txt: unwired tech '{tech_id}' still has active folder={{}}")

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

# Verified by binary pdxmesh [locator + [skeleton audit across all *aircraft*.asset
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


def _patch_aircraft_missing_nodes(out_mod: Path) -> int:
    """Remove all 18 verified missing pdxmesh locator references across DH_aircraft*.asset."""
    patched = 0
    for rel, rules in AIRCRAFT_MISSING_NODE_RULES.items():
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, _, nl = _read_text_meta(fp)
        new_text = text
        for ename, missing_nodes in rules.items():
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
            if eblk != orig_blk:
                new_text = new_text[: m.start()] + eblk + new_text[e_close + 1 :]
        if new_text != text:
            _write_text_meta(fp, new_text, force_bom=False, nl=nl)
            patched += 1
    return patched


def _verify_aircraft_missing_nodes(out_mod: Path) -> list[str]:
    errs: list[str] = []
    for rel, rules in AIRCRAFT_MISSING_NODE_RULES.items():
        fp = out_mod / rel
        if not fp.is_file():
            continue
        text, _, _ = _read_text_meta(fp)
        for ename, missing_nodes in rules.items():
            m = re.search(
                rf'(?m)^entity\s*=\s*\{{\s*\n[ \t]*name\s*=\s*"{re.escape(ename)}"',
                text,
            )
            if not m:
                continue
            e_open = text.index("{", m.start())
            e_close = _find_matching_brace(text, e_open)
            if e_close < 0:
                continue
            eblk = text[m.start() : e_close + 1]
            for node_name in missing_nodes:
                if re.search(rf'node\s*=\s*"{re.escape(node_name)}"', eblk):
                    errs.append(f"Unpatched {rel}: {ename} still references missing node=\"{node_name}\"")
    return errs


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
# Public API (called by tools/build_standalone_release.py)
# ---------------------------------------------------------------------------

def apply_all_base_patches(out_mod: Path) -> int:
    """Apply all v2.1.0+ DH-base surgical patches idempotently. Returns count of modified/created files."""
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
    total += _patch_aircraft_missing_nodes(out_mod)
    total += _patch_spa_zh_ideas(out_mod)
    return total


def verify_all_base_patches(out_mod: Path) -> list[str]:
    """Verify every applicable v2.1.1+ DH-base patch is intact. Returns list of error messages (empty = PASS)."""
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
    errs.extend(_verify_aircraft_missing_nodes(out_mod))
    errs.extend(_verify_spa_zh_ideas(out_mod))
    return errs
