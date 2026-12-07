"""Domain base-patch module: core_engine (split from tools/dh_base_patch_specs.py in v3.1.0)."""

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

ENG_ILLEGAL_APOSTROPHE_KEYS = (
    "ENG_Subsidise_Kier's_Concrete_Engineering:",
    "ENG_Subsidise_Kier's_Concrete_Engineering_desc:",
    "ENG_Finance_the_General_Electric_Company's_Research:",
    "ENG_Finance_the_General_Electric_Company's_Research_desc:",
)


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
