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


# ---------------------------------------------------------------------------
# Patch 2: common/on_actions/DH_on_startup.txt (disable DataCollection.1)
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Patch 3: common/scripted_guis/_Diplomatic_action_scripted_gui.txt
# ---------------------------------------------------------------------------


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


# ---------------------------------------------------------------------------
# Patch 12 (v2.0.1): SCW residual NOT guards + HOI4 1.20 factions/manifests +
#   base tag typos, duplicate formables & cosmetic tag collisions
# ---------------------------------------------------------------------------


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


# ---------------------------------------------------------------------------
# Patch 25 (v2.4.1 + v2.8.0): common/script_enums.txt
#   Register all 25 v2.4.0 + 29 v2.8.0 (54 total) additive equipment archetypes
#   & tiers in script_enum_equipment_bonus_type to eliminate startup warnings.
# ---------------------------------------------------------------------------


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
