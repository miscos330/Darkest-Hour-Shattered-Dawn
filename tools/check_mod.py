"""Offline static validator for DH Germany Expanded (DHGE).

Checks path collisions, encoding/BOM, forbidden public words, brace balance,
controlled GER_focus.txt receipt integrity, ID uniqueness across Mod + DH,
focus graph integrity, GFX/event/idea/scripted references, DHGE_ prefix &
docs/DH_hooks.md whitelist compliance, EN/CN localisation parity, and
performance guardrails (no on_daily hooks).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
DEFAULT_GAME_DIR = Path(r"D:\SteamLibrary\steamapps\common\Hearts of Iron IV")
DEFAULT_DH_DIR = Path(r"D:\SteamLibrary\steamapps\workshop\content\394360\3607150697")
DEFAULT_DH_CN_DIR = Path(r"D:\SteamLibrary\steamapps\workshop\content\394360\2844183697")
MAX_SAFE_FOCUS_X = 46

if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from pdx_parser import (
    Node,
    check_brace_balance,
    children_of,
    first_scalar,
    get_nodes,
    parse_file,
    parse_text,
    strip_quotes,
    walk_nodes,
)

PREFIX = "DHGE_"
ALLOWED_REPLACE_LOC_PATHS = {
    "localisation/english/replace/zzz_dhge_frontend_replace_l_english.yml",
    "localisation/simp_chinese/replace/zzz_dhge_frontend_replace_l_simp_chinese.yml",
}
ALLOWED_COLLISION_PATHS = {
    "descriptor.mod",
    "thumbnail.png",
    "common/bookmarks/1933.txt",
    "common/national_focus/ger_focus.txt",
    "common/ai_strategy_plans/ger.txt",
    "interface/frontendmainviewbg.gfx",
    "interface/frontendgamesetupview.gui",
    "interface/frontendgamesetupview.gfx",
    "history/countries/ger - germany.txt",
    "history/countries/sov - soviet union.txt",
    "history/countries/prc - comchina.txt",
    "history/countries/chi - china.txt",
    "history/countries/fra - france.txt",
    "history/countries/eng - britain.txt",
    "history/countries/usa - usa.txt",
    "history/countries/jap - japan.txt",
    "history/countries/ita - italy.txt",
    "history/countries/spa - spain.txt",
    "interface/frontendmainview.gui",
    "interface/ingamemenu.gui",
    "common/scripted_guis/_how_to_play_window_scripted_gui.txt",
    "common/scripted_guis/_features_window_scripted_gui.txt",
    "common/scripted_guis/_welcome_screen_scripted_gui.txt",
    "common/script_constants/dh_ai_constants.txt",
    "common/ai_templates/_dh_generic.txt",
    "common/ai_templates/dh_armor.txt",
    "common/ai_templates/dh_infantry.txt",
    "common/ai_templates/dh_motorized_mechanized.txt",
    "common/scripted_guis/_dh_ingame_version.txt",
    "events/yul_events.txt",
    "events/sino_japanese_conflict_events.txt",
    "history/countries/kor - korea.txt",
    "gfx/interface/logo_game.dds",
    "gfx/interface/pause_menu/pause_menu_bg.png",
    "gfx/interface/pause_menu/pause_menu_button.png",
    "gfx/interface/mainmenu/selected.dds",
    "gfx/interface/musicplayer_dh_logo.dds",
    "gfx/interface/bookmark_entry_bg.dds",
    "gfx/interface/country_selection_bg.dds",
    "gfx/interface/country_selection_minor_entry.dds",
    "gfx/interface/lobby_lower_right_sidepanel_bg.dds",
    "gfx/interface/menu_top_date_bg.dds",
    "gfx/interface/minor_portrait_overlay.dds",
    "gfx/interface/play_button.dds",
    "gfx/interface/play_button_ready.dds",
    "gfx/interface/select_date_1933.dds",
    "gfx/interface/select_date_bg.dds",
    "gfx/interface/tiles/tiled_frontend_left_bar.dds",
    "gfx/interface/tiles/tiled_frontend_lower_bar.dds",
    "gfx/interface/tiles/tiled_frontend_right_bar.dds",
    "gfx/interface/tiles/tiled_frontend_upper_bar.dds",
} | ALLOWED_REPLACE_LOC_PATHS
EVENT_TYPES = {
    "country_event",
    "news_event",
    "state_event",
    "unit_leader_event",
    "operative_leader_event",
}
FLAG_WRITE_KEYS = {
    "set_country_flag",
    "clr_country_flag",
    "modify_country_flag",
    "set_global_flag",
    "clr_global_flag",
    "modify_global_flag",
    "set_state_flag",
    "clr_state_flag",
}
VAR_WRITE_KEYS = {
    "set_variable",
    "set_temp_variable",
    "add_to_variable",
    "add_to_temp_variable",
    "subtract_from_variable",
    "subtract_from_temp_variable",
    "multiply_variable",
    "multiply_temp_variable",
    "divide_variable",
    "divide_temp_variable",
    "clamp_variable",
    "clamp_temp_variable",
    "clear_variable",
}
FORBIDDEN_PATTERNS = [
    (re.compile(r"原作者"), "原作者"),
    (re.compile(r"作者"), "作者"),
    (re.compile(r"贡献者"), "贡献者"),
    (re.compile(r"\bauthor\b", re.IGNORECASE), "author"),
    (re.compile(r"\bcontributor\b", re.IGNORECASE), "contributor"),
    (re.compile(r"\bclaude\b", re.IGNORECASE), "Claude"),
    (re.compile(r"\bgemini\b", re.IGNORECASE), "Gemini"),
    (re.compile(r"\bcodex\b", re.IGNORECASE), "Codex"),
]
GFX_RE = re.compile(r"\bGFX_[A-Za-z0-9_]+\b")
LOC_KEY_RE = re.compile(r'^\s*([A-Za-z0-9_.\-]+)\s*:\d*\s*"')
SCOPE_ITER_PREFIXES = ("any_", "all_", "every_", "random_")
BUILTIN_SCOPE_ITERATORS: frozenset[str] = frozenset(
    {
        # Triggers (HOI4 1.19 documentation/triggers_documentation.md)
        "all_active_scientist", "all_allied_country", "all_army_leader", "all_character",
        "all_claimant", "all_collection_elements", "all_controlled_state", "all_core_state",
        "all_country", "all_country_of", "all_country_with_original_tag", "all_enemy_country",
        "all_guaranteed_country", "all_military_industrial_organization", "all_navy_leader",
        "all_neighbor_country", "all_neighbor_state", "all_occupied_country", "all_of",
        "all_of_scopes", "all_operative_leader", "all_other_country", "all_owned_state",
        "all_purchase_contracts", "all_scientists", "all_state", "all_subject_countries",
        "all_unit_leader", "any_active_scientist", "any_allied_country", "any_army_leader",
        "any_character", "any_claim", "any_collection_element", "any_controlled_state",
        "any_core_state", "any_country", "any_country_division", "any_country_of",
        "any_country_with_core", "any_country_with_original_tag",
        "any_country_with_original_tag_of", "any_enemy_country", "any_guaranteed_country",
        "any_home_area_neighbor_country", "any_military_industrial_organization",
        "any_navy_leader", "any_neighbor_country", "any_neighbor_state",
        "any_occupied_country", "any_of", "any_of_scopes", "any_operative_leader",
        "any_other_country", "any_other_country_of", "any_other_country_with_original_tag_of",
        "any_owned_state", "any_province_building_level", "any_purchase_contract",
        "any_scientist", "any_state", "any_state_division", "any_state_in", "any_state_of",
        "any_subject_country", "any_unit_leader", "any_war_score",
        # Effects (HOI4 1.19 documentation/effects_documentation.md)
        "every_active_scientist", "every_allied_country", "every_army_leader", "every_character",
        "every_collection_element", "every_controlled_state", "every_core_state", "every_country",
        "every_country_division", "every_country_with_original_tag", "every_enemy_country",
        "every_faction_member", "every_military_industrial_organization", "every_navy_leader",
        "every_neighbor_country", "every_neighbor_state", "every_occupied_country",
        "every_operative", "every_other_country", "every_owned_state", "every_possible_country",
        "every_purchase_contract", "every_scientist", "every_state", "every_state_division",
        "every_subject_country", "every_unit_leader", "random_active_scientist",
        "random_allied_country", "random_army_leader", "random_character",
        "random_controlled_state", "random_core_state", "random_country",
        "random_country_division", "random_country_with_original_tag", "random_enemy_country",
        "random_list", "random_military_industrial_organization", "random_navy_leader",
        "random_neighbor_country", "random_neighbor_state", "random_occupied_country",
        "random_operative", "random_other_country", "random_owned_controlled_state",
        "random_owned_state", "random_purchase_contract", "random_scientist",
        "random_scope_in_array", "random_state", "random_state_division",
        "random_subject_country", "random_unit_leader",
    }
)


def load_valid_scope_iterators(game_dir: Path | None) -> set[str]:
    """Load official any_/all_/every_/random_ block keys from HOI4 docs, falling back to builtin list."""
    found: set[str] = set()
    if game_dir:
        doc_dir = game_dir / "documentation"
        for name in ("triggers_documentation.md", "effects_documentation.md"):
            fp = doc_dir / name
            if fp.is_file():
                txt = fp.read_text(encoding="utf-8", errors="replace")
                found.update(re.findall(r"^\*\s+\[((?:any|all|every|random)_[A-Za-z0-9_]+)\]", txt, re.M))
    return found if found else set(BUILTIN_SCOPE_ITERATORS)


def rel_posix(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def load_hooks_whitelist(hooks_path: Path) -> dict[str, str]:
    """Parse first two columns of markdown tables in docs/DH_hooks.md."""
    whitelist: dict[str, str] = {}
    if not hooks_path.is_file():
        return whitelist
    for line in hooks_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        parts = [p.strip() for p in line.strip("|").split("|")]
        if len(parts) < 2:
            continue
        ident = parts[0].strip("` ")
        kind = parts[1].strip("` ")
        if not ident or ident in ("标识", "---") or set(ident) <= {"-", ":"}:
            continue
        whitelist[ident] = kind
    return whitelist


def index_root_symbols(root: Path, exclude_relpaths: set[str] | None = None) -> dict[str, set[str]]:
    excl = {p.lower() for p in (exclude_relpaths or set())}
    idx: dict[str, set[str]] = {
        "focuses": set(),
        "events": set(),
        "ideas": set(),
        "decisions": set(),
        "decision_categories": set(),
        "scripted_effects": set(),
        "scripted_triggers": set(),
        "gfx": set(),
    }
    if not root.is_dir():
        return idx

    def iter_txt(sub: str, recursive: bool = False) -> list[Path]:
        d = root / Path(sub)
        if not d.is_dir():
            return []
        files = sorted(d.rglob("*.txt") if recursive else d.glob("*.txt"))
        return [f for f in files if rel_posix(f, root).lower() not in excl]

    # Focuses
    for fp in iter_txt("common/national_focus"):
        nodes = parse_file(fp)
        for n in nodes:
            if n.key in ("shared_focus", "joint_focus") and isinstance(n.value, list):
                fid = first_scalar(children_of(n), "id")
                if fid:
                    idx["focuses"].add(fid)
            elif n.key == "focus_tree" and isinstance(n.value, list):
                for f in get_nodes(children_of(n), "focus"):
                    fid = first_scalar(children_of(f), "id")
                    if fid:
                        idx["focuses"].add(fid)

    # Events
    for fp in iter_txt("events", recursive=True):
        nodes = parse_file(fp)
        for n in nodes:
            if n.key in EVENT_TYPES and isinstance(n.value, list):
                eid = first_scalar(children_of(n), "id")
                if eid:
                    idx["events"].add(eid)

    # Ideas
    for fp in iter_txt("common/ideas"):
        nodes = parse_file(fp)
        for ideas_block in get_nodes(nodes, "ideas"):
            for cat in children_of(ideas_block):
                if not isinstance(cat.value, list):
                    continue
                for idea in children_of(cat):
                    if idea.key and isinstance(idea.value, list):
                        idx["ideas"].add(idea.key)

    # Character advisor idea_tokens also act as valid idea IDs in HOI4
    for fp in iter_txt("common/characters"):
        for n in walk_nodes(parse_file(fp)):
            if n.key == "idea_token" and isinstance(n.value, str):
                idx["ideas"].add(strip_quotes(n.value))

    # Decisions & categories
    for fp in iter_txt("common/decisions"):
        nodes = parse_file(fp)
        for cat in nodes:
            if cat.key and isinstance(cat.value, list):
                for dec in children_of(cat):
                    if dec.key and isinstance(dec.value, list):
                        idx["decisions"].add(dec.key)

    for fp in iter_txt("common/decisions/categories"):
        nodes = parse_file(fp)
        for cat in nodes:
            if cat.key and isinstance(cat.value, list):
                idx["decision_categories"].add(cat.key)

    # Scripted effects & triggers
    for fp in iter_txt("common/scripted_effects"):
        for n in parse_file(fp):
            if n.key and isinstance(n.value, list):
                idx["scripted_effects"].add(n.key)

    for fp in iter_txt("common/scripted_triggers"):
        for n in parse_file(fp):
            if n.key and isinstance(n.value, list):
                idx["scripted_triggers"].add(n.key)

    # GFX sprite names
    iface_dir = root / "interface"
    if iface_dir.is_dir():
        for fp in sorted(iface_dir.rglob("*.gfx")):
            if rel_posix(fp, root).lower() in excl:
                continue
            raw = fp.read_text(encoding="utf-8", errors="replace")
            for m in re.finditer(r'name\s*=\s*"([^"]+)"', raw):
                idx["gfx"].add(m.group(1))

    return idx


def parse_loc_file(path: Path) -> tuple[str | None, dict[str, int]]:
    raw = path.read_bytes()
    text = raw[3:].decode("utf-8") if raw.startswith(b"\xef\xbb\xbf") else raw.decode("utf-8")
    lang: str | None = None
    keys: dict[str, int] = {}
    for lineno, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if lang is None and stripped.startswith("l_") and stripped.endswith(":"):
            lang = stripped[:-1]
            continue
        m = LOC_KEY_RE.match(line)
        if m:
            keys[m.group(1)] = lineno
    return lang, keys


def extract_written_name(node: Node) -> str | None:
    if isinstance(node.value, str):
        return strip_quotes(node.value)
    if isinstance(node.value, list):
        kids = children_of(node)
        for explicit in ("flag", "var"):
            v = first_scalar(kids, explicit)
            if v:
                return v
        # Shorthand form: set_temp_variable = { money_to_gain = -200 }
        for k in kids:
            if k.key and k.op == "=" and k.key not in ("days", "value", "tooltip", "min", "max"):
                return strip_quotes(k.key)
    return None


def index_gfx_only(root: Path | None) -> set[str]:
    sprites: set[str] = set()
    if not root or not (root / "interface").is_dir():
        return sprites
    for fp in sorted((root / "interface").rglob("*.gfx")):
        raw = fp.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r'name\s*=\s*"([^"]+)"', raw):
            sprites.add(m.group(1))
    return sprites


def index_focus_positions(root: Path, exclude_relpaths: set[str] | None = None) -> dict[str, tuple[int, str | None]]:
    """Map focus_id -> (x, relative_position_id) for resolving absolute x coordinates."""
    excl = {p.lower() for p in (exclude_relpaths or set())}
    pos: dict[str, tuple[int, str | None]] = {}
    nf_dir = root / "common" / "national_focus"
    if not nf_dir.is_dir():
        return pos
    for fp in sorted(nf_dir.glob("*.txt")):
        if rel_posix(fp, root).lower() in excl:
            continue
        for n in parse_file(fp):
            targets: list[Node] = []
            if n.key in ("shared_focus", "joint_focus") and isinstance(n.value, list):
                targets.append(n)
            elif n.key == "focus_tree" and isinstance(n.value, list):
                targets.extend(get_nodes(children_of(n), "focus"))
            for f in targets:
                kids = children_of(f)
                fid = first_scalar(kids, "id")
                x_raw = first_scalar(kids, "x")
                rel_id = first_scalar(kids, "relative_position_id")
                if fid and x_raw is not None:
                    try:
                        pos[fid] = (int(float(x_raw)), rel_id)
                    except ValueError:
                        pass
    return pos


def resolve_abs_x(fid: str, pos_map: dict[str, tuple[int, str | None]]) -> int | None:
    seen: set[str] = set()
    cur: str | None = fid
    total = 0
    while cur is not None:
        if cur in seen or cur not in pos_map:
            return None
        seen.add(cur)
        x_val, rel_id = pos_map[cur]
        total += x_val
        cur = rel_id
    return total


def check_mod(
    mod_dir: Path,
    dh_dir: Path,
    dh_cn_dir: Path | None = None,
    hooks_path: Path | None = None,
    receipt_path: Path | None = None,
    game_dir: Path | None = None,
    ai_receipt_path: Path | None = None,
) -> dict:
    errors: list[str] = []
    warnings: list[str] = []

    if not mod_dir.is_dir():
        return {"ok": False, "errors": [f"Mod directory does not exist: {mod_dir}"], "warnings": [], "stats": {}}

    hooks = load_hooks_whitelist(hooks_path) if hooks_path else {}

    # 1. Path collision check
    mod_files = [p for p in sorted(mod_dir.rglob("*")) if p.is_file()]
    dh_paths = {rel_posix(p, dh_dir).lower() for p in dh_dir.rglob("*") if p.is_file()} if dh_dir.is_dir() else set()
    dh_cn_paths = (
        {rel_posix(p, dh_cn_dir).lower() for p in dh_cn_dir.rglob("*") if p.is_file()}
        if dh_cn_dir and dh_cn_dir.is_dir()
        else set()
    )

    for fp in mod_files:
        rel = rel_posix(fp, mod_dir)
        rel_l = rel.lower()
        if rel_l in dh_paths and rel_l not in ALLOWED_COLLISION_PATHS:
            errors.append(f"[collision] {rel} collides with Darkest Hour file")
        if rel_l in dh_cn_paths and rel_l not in ALLOWED_COLLISION_PATHS:
            errors.append(f"[collision] {rel} collides with Darkest Hour CN file")

    # 2. descriptor.mod check
    desc_path = mod_dir / "descriptor.mod"
    if not desc_path.is_file():
        errors.append("[descriptor] Missing mod/descriptor.mod")
    else:
        raw_desc = desc_path.read_bytes()
        if raw_desc.startswith(b"\xef\xbb\xbf"):
            errors.append("[bom] mod/descriptor.mod must be UTF-8 without BOM")
        try:
            desc_text = raw_desc.decode("utf-8")
        except UnicodeDecodeError as exc:
            errors.append(f"[encoding] mod/descriptor.mod is not valid UTF-8: {exc}")
            desc_text = ""
        if re.search(r"^\s*replace_path\s*=", desc_text, re.MULTILINE):
            errors.append("[descriptor] replace_path is forbidden in descriptor.mod")
        for pat, label in FORBIDDEN_PATTERNS:
            if pat.search(desc_text):
                errors.append(f"[public-text] Forbidden word '{label}' found in mod/descriptor.mod")

    # 3. Receipt check for controlled overrides (GER_focus.txt & ai_strategy_plans/GER.txt)
    ger_focus_mod = mod_dir / "common" / "national_focus" / "GER_focus.txt"
    if ger_focus_mod.is_file() and receipt_path and receipt_path.is_file():
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        actual_hash = hashlib.sha256(ger_focus_mod.read_bytes()).hexdigest()
        expected_hash = receipt.get("output_sha256", "").lower()
        if actual_hash != expected_hash:
            errors.append(
                f"[receipt] mod/common/national_focus/GER_focus.txt SHA-256 ({actual_hash}) "
                f"does not match build receipt ({expected_hash}); regenerate via build_focus_override.py"
            )

    ger_ai_mod = mod_dir / "common" / "ai_strategy_plans" / "GER.txt"
    if ger_ai_mod.is_file():
        if not ai_receipt_path or not ai_receipt_path.is_file():
            errors.append(
                "[receipt] mod/common/ai_strategy_plans/GER.txt exists without a matching ai_plan_build_receipt.json; "
                "generate via build_ai_plan_override.py"
            )
        else:
            ai_receipt = json.loads(ai_receipt_path.read_text(encoding="utf-8"))
            actual_ai_hash = hashlib.sha256(ger_ai_mod.read_bytes()).hexdigest()
            expected_ai_hash = ai_receipt.get("output_sha256", "").lower()
            if actual_ai_hash != expected_ai_hash:
                errors.append(
                    f"[receipt] mod/common/ai_strategy_plans/GER.txt SHA-256 ({actual_ai_hash}) "
                    f"does not match build receipt ({expected_ai_hash}); regenerate via build_ai_plan_override.py"
                )

    # 4. Encoding, BOM, filename prefix, brace balance, no replace/ loc
    for fp in mod_files:
        rel = rel_posix(fp, mod_dir)
        rel_l = rel.lower()
        raw = fp.read_bytes()
        has_bom = raw.startswith(b"\xef\xbb\xbf")

        if fp.suffix.lower() in (".txt", ".gfx", ".gui", ".mod") or (
            fp.suffix.lower() == ".lua" and rel_l.startswith("common/defines/")
        ):
            if has_bom:
                errors.append(f"[bom] {rel} must be UTF-8 without BOM")
            try:
                text = raw.decode("utf-8")
            except UnicodeDecodeError as exc:
                errors.append(f"[encoding] {rel} is not valid UTF-8: {exc}")
                continue
            if fp.suffix.lower() in (".txt", ".gfx", ".gui"):
                ok, b_errs = check_brace_balance(text)
                if not ok:
                    for be in b_errs:
                        errors.append(f"[braces] {rel}: {be}")

        elif fp.suffix.lower() == ".yml" and rel_l.startswith("localisation/"):
            if "/replace/" in f"/{rel_l}" and rel_l not in ALLOWED_REPLACE_LOC_PATHS:
                errors.append(f"[loc] {rel} must not be inside a replace/ directory")
            if not has_bom:
                errors.append(f"[bom] {rel} must be UTF-8 with BOM")
            try:
                text = (raw[3:] if has_bom else raw).decode("utf-8")
            except UnicodeDecodeError as exc:
                errors.append(f"[encoding] {rel} is not valid UTF-8: {exc}")
                continue
            for pat, label in FORBIDDEN_PATTERNS:
                if pat.search(text):
                    errors.append(f"[public-text] Forbidden word '{label}' found in {rel}")
            if re.search(r"Darkest Hour Redux|DH Germany Expanded|至暗时刻[：·]德国扩展", text, re.IGNORECASE):
                errors.append(f"[brand-name] Disallowed/retired public brand in {rel}; use 'Darkest Hour: Shattered Dawn' / '至暗时刻：破碎黎明'")
            if re.search(r"(kaiserredux|\bkaiserreich\b|\bkx\b|\bkr\b|\btno\b|kx)", text, re.IGNORECASE):
                errors.append(f"[third-party-mod-ref] Third-party mod reference (KX/KR/TNO/Kaiserredux/Kaiserreich) found in {rel}")
            for lineno, line in enumerate(text.splitlines(), 1):
                m_val = re.match(r'^\s*[A-Za-z0-9_.\-]+\s*:\d*\s*"((?:[^"\\]|\\.)*)"', line)
                if m_val and re.search(r"@(?![A-Z][A-Z0-9]{2}\b)", m_val.group(1)):
                    warnings.append(
                        f"[loc-at] {rel} (line {lineno}): '@' not followed by a 3-char country tag is parsed as a "
                        "flag icon in HOI4 and swallows the next 3 characters; use another separator"
                    )

        # Filename prefix & zero third-party mod reference rule for new files
        if rel_l not in ALLOWED_COLLISION_PATHS:
            if re.search(r"kx|kaiserredux|kaiserreich", fp.name, re.IGNORECASE):
                errors.append(f"[third-party-mod-ref] Filename {rel} must not contain third-party mod references")
            if fp.suffix.lower() in (".txt", ".gfx") or (
                fp.suffix.lower() == ".lua" and rel_l.startswith("common/defines/")
            ):
                raw_tp = fp.read_text(encoding="utf-8-sig", errors="replace")
                if re.search(r"(kaiserredux|\bkaiserreich\b|\bkx\b|\bkr\b|\btno\b|kx)", raw_tp, re.IGNORECASE):
                    errors.append(f"[third-party-mod-ref] Third-party mod reference found in {rel}")
            is_custom_tag_history = (
                rel_l.startswith("history/countries/")
                and bool(re.match(r"^[A-Z0-9]{3}\s*-\s*.+\.txt$", fp.name))
            )
            if (
                fp.suffix.lower() in (".txt", ".gfx", ".gui", ".yml")
                or (fp.suffix.lower() == ".lua" and rel_l.startswith("common/defines/"))
            ) and not fp.name.startswith(PREFIX) and not is_custom_tag_history:
                errors.append(f"[prefix] New file {rel} must start with '{PREFIX}'")

    # 5. Build DH + Vanilla GFX + Mod symbol index
    dh_idx_all = index_root_symbols(dh_dir)
    dh_idx_without_ger_focus = index_root_symbols(dh_dir, exclude_relpaths={"common/national_focus/ger_focus.txt"})
    mod_idx_new = index_root_symbols(mod_dir, exclude_relpaths={"common/national_focus/ger_focus.txt"})
    mod_idx_all = index_root_symbols(mod_dir)
    vanilla_gfx = index_gfx_only(game_dir)

    combined_focuses = dh_idx_without_ger_focus["focuses"] | mod_idx_all["focuses"]
    if not ger_focus_mod.is_file():
        combined_focuses |= dh_idx_all["focuses"]
    combined_events = dh_idx_all["events"] | mod_idx_new["events"]
    combined_ideas = dh_idx_all["ideas"] | mod_idx_new["ideas"]
    combined_gfx = vanilla_gfx | dh_idx_all["gfx"] | mod_idx_new["gfx"]
    combined_effects = dh_idx_all["scripted_effects"] | mod_idx_new["scripted_effects"]
    combined_triggers = dh_idx_all["scripted_triggers"] | mod_idx_new["scripted_triggers"]
    valid_scope_iterators = load_valid_scope_iterators(game_dir)

    # Index DH valid subunits and sprite textures (for [subunit] & [focus-icon-type] checks)
    valid_subunits: set[str] = set()
    if (dh_dir / "common" / "units").is_dir():
        for uf in (dh_dir / "common" / "units").glob("*.txt"):
            for m_su in re.finditer(r"^\t([a-z][a-z0-9_]+)\s*=\s*\{", uf.read_text(encoding="utf-8", errors="ignore"), re.M):
                valid_subunits.add(m_su.group(1))
    sprite_textures: dict[str, str] = {}
    for base_d in (dh_dir, mod_dir):
        if (base_d / "interface").is_dir():
            for gf in (base_d / "interface").rglob("*.gfx"):
                gtxt = gf.read_text(encoding="utf-8", errors="ignore")
                for m_sp in re.finditer(r"spriteType\s*=\s*\{(.*?)\}", gtxt, re.S):
                    blk = m_sp.group(1)
                    mn = re.search(r'name\s*=\s*"([^"]+)"', blk)
                    mt = re.search(r'texturefile\s*=\s*"([^"]+)"', blk, re.I)
                    if mn and mt:
                        tex_rel = mt.group(1).replace("\\", "/")
                        sprite_textures[mn.group(1)] = tex_rel
                        if base_d == mod_dir:
                            tex_exists = (
                                (mod_dir / tex_rel).is_file()
                                or (dh_dir / tex_rel).is_file()
                                or (game_dir is not None and (game_dir / tex_rel).is_file())
                            )
                            if not tex_exists:
                                errors.append(
                                    f"[gfx-tex] {rel_posix(gf, mod_dir)}: sprite '{mn.group(1)}' textureFile '{tex_rel}' not found in mod, DH, or vanilla"
                                )

    focus_pos_map = index_focus_positions(dh_dir, exclude_relpaths={"common/national_focus/ger_focus.txt"})
    if not ger_focus_mod.is_file():
        focus_pos_map.update(index_focus_positions(dh_dir))
    focus_pos_map.update(index_focus_positions(mod_dir))

    # 6. Duplicate IDs + Prefix checks across Mod new files
    seen_local: dict[str, dict[str, str]] = {
        "focuses": {},
        "events": {},
        "ideas": {},
        "decisions": {},
        "decision_categories": {},
        "scripted_effects": {},
        "scripted_triggers": {},
    }

    def register_new_id(kind: str, ident: str, rel: str, dh_set: set[str]) -> None:
        ident_l = ident.lower()
        if ident_l in seen_local[kind]:
            errors.append(f"[duplicate] {kind} '{ident}' duplicated (case-insensitive) in {rel} and {seen_local[kind][ident_l]}")
        else:
            seen_local[kind][ident_l] = rel
        if ident in dh_set:
            errors.append(f"[duplicate] {kind} '{ident}' in {rel} collides with Darkest Hour")
        if not ident.startswith(PREFIX) and ident not in hooks:
            errors.append(f"[prefix] {kind} '{ident}' in {rel} lacks '{PREFIX}' prefix and is not in DH_hooks.md")

    new_focus_ids: set[str] = set()
    focus_nodes_to_validate: list[tuple[str, Node, bool]] = []  # (rel, focus_node, is_override_file)

    for fp in sorted((mod_dir / "common" / "national_focus").glob("*.txt")) if (mod_dir / "common" / "national_focus").is_dir() else []:
        rel = rel_posix(fp, mod_dir)
        is_override = rel.lower() == "common/national_focus/ger_focus.txt"
        nodes = parse_file(fp)
        for n in nodes:
            if n.key in ("shared_focus", "joint_focus") and isinstance(n.value, list):
                fid = first_scalar(children_of(n), "id")
                if fid:
                    if not is_override:
                        register_new_id("focuses", fid, rel, dh_idx_all["focuses"])
                        new_focus_ids.add(fid)
                    focus_nodes_to_validate.append((rel, n, is_override))
            elif n.key == "focus_tree" and isinstance(n.value, list):
                for sf_ref in get_nodes(children_of(n), "shared_focus"):
                    sf_id = strip_quotes(sf_ref.value) if isinstance(sf_ref.value, str) else None
                    if sf_id and sf_id not in combined_focuses:
                        errors.append(f"[focus-ref] {rel}: shared_focus '{sf_id}' is not defined")
                for f in get_nodes(children_of(n), "focus"):
                    fid = first_scalar(children_of(f), "id")
                    if fid:
                        if not is_override:
                            register_new_id("focuses", fid, rel, dh_idx_all["focuses"])
                            new_focus_ids.add(fid)
                        focus_nodes_to_validate.append((rel, f, is_override))

    # Validate focus links & icons
    for rel, fnode, is_override in focus_nodes_to_validate:
        kids = children_of(fnode)
        fid = first_scalar(kids, "id") or "<unknown>"
        for pre in get_nodes(kids, "prerequisite"):
            for fn in get_nodes(children_of(pre), "focus"):
                target = strip_quotes(fn.value) if isinstance(fn.value, str) else None
                if target and target not in combined_focuses:
                    errors.append(f"[focus-ref] {rel} ({fid}): prerequisite focus '{target}' not found")
        for mx in get_nodes(kids, "mutually_exclusive"):
            for fn in get_nodes(children_of(mx), "focus"):
                target = strip_quotes(fn.value) if isinstance(fn.value, str) else None
                if target and target not in combined_focuses:
                    errors.append(f"[focus-ref] {rel} ({fid}): mutually_exclusive focus '{target}' not found")
        rel_pos = first_scalar(kids, "relative_position_id")
        if rel_pos and rel_pos not in combined_focuses:
            errors.append(f"[focus-ref] {rel} ({fid}): relative_position_id '{rel_pos}' not found")

        if not is_override:
            abs_x = resolve_abs_x(fid, focus_pos_map)
            if abs_x is not None and abs_x > MAX_SAFE_FOCUS_X:
                errors.append(
                    f"[focus-layout] {rel} ({fid}): resolved x={abs_x} exceeds DH safe clickable limit {MAX_SAFE_FOCUS_X} (M0-4 P4)"
                )
            for icon_node in get_nodes(kids, "icon"):
                if isinstance(icon_node.value, str):
                    icon_val = strip_quotes(icon_node.value)
                    if icon_val.startswith("GFX_") and icon_val not in combined_gfx:
                        errors.append(f"[gfx-ref] {rel} ({fid}): icon '{icon_val}' not defined in DH or mod")
                    elif icon_val in sprite_textures:
                        tex = sprite_textures[icon_val]
                        if "/goals/" not in tex.lower() or "animated_test" in icon_val.lower():
                            errors.append(
                                f"[focus-icon-type] {rel} ({fid}): icon '{icon_val}' points to non-goal texture '{tex}'"
                            )
                    elif icon_val.endswith("_medium"):
                        errors.append(
                            f"[focus-icon-type] {rel} ({fid}): icon '{icon_val}' is an equipment _medium sprite, not a goal icon"
                        )
                elif isinstance(icon_node.value, list):
                    icon_val = first_scalar(children_of(icon_node), "value")
                    if icon_val and icon_val.startswith("GFX_") and icon_val not in combined_gfx:
                        errors.append(f"[gfx-ref] {rel} ({fid}): icon '{icon_val}' not defined in DH or mod")

    # Events in mod (allowlisted DH override files skip DH-namespace/collision duplication checks)
    ev_dir = mod_dir / "events"
    if ev_dir.is_dir():
        for fp in sorted(ev_dir.rglob("*.txt")):
            rel = rel_posix(fp, mod_dir)
            is_ev_override = rel.lower() in ALLOWED_COLLISION_PATHS
            for n in parse_file(fp):
                if n.key == "add_namespace" and isinstance(n.value, str):
                    ns = strip_quotes(n.value)
                    if not is_ev_override and not ns.startswith(PREFIX) and ns not in hooks:
                        errors.append(f"[prefix] Event namespace '{ns}' in {rel} must start with '{PREFIX}'")
                elif n.key in EVENT_TYPES and isinstance(n.value, list):
                    eid = first_scalar(children_of(n), "id")
                    if eid and not is_ev_override:
                        register_new_id("events", eid, rel, dh_idx_all["events"])

    # Ideas in mod
    ideas_dir = mod_dir / "common" / "ideas"
    if ideas_dir.is_dir():
        for fp in sorted(ideas_dir.glob("*.txt")):
            rel = rel_posix(fp, mod_dir)
            for ib in get_nodes(parse_file(fp), "ideas"):
                for cat in children_of(ib):
                    if not isinstance(cat.value, list):
                        continue
                    for idea in children_of(cat):
                        if idea.key and isinstance(idea.value, list):
                            register_new_id("ideas", idea.key, rel, dh_idx_all["ideas"])

    # Decisions & categories in mod
    dec_dir = mod_dir / "common" / "decisions"
    if dec_dir.is_dir():
        for fp in sorted(dec_dir.glob("*.txt")):
            rel = rel_posix(fp, mod_dir)
            for cat in parse_file(fp):
                if cat.key and isinstance(cat.value, list):
                    for dec in children_of(cat):
                        if dec.key and isinstance(dec.value, list):
                            register_new_id("decisions", dec.key, rel, dh_idx_all["decisions"])

    cat_dir = dec_dir / "categories"
    if cat_dir.is_dir():
        for fp in sorted(cat_dir.glob("*.txt")):
            rel = rel_posix(fp, mod_dir)
            for cat in parse_file(fp):
                if cat.key and isinstance(cat.value, list):
                    register_new_id("decision_categories", cat.key, rel, dh_idx_all["decision_categories"])

    # Scripted effects & triggers in mod
    for sub, kind in (
        ("common/scripted_effects", "scripted_effects"),
        ("common/scripted_triggers", "scripted_triggers"),
    ):
        d = mod_dir / Path(sub)
        if d.is_dir():
            for fp in sorted(d.glob("*.txt")):
                rel = rel_posix(fp, mod_dir)
                for n in parse_file(fp):
                    if n.key and isinstance(n.value, list):
                        register_new_id(kind, n.key, rel, dh_idx_all[kind])

    # Performance check on on_actions
    oa_dir = mod_dir / "common" / "on_actions"
    if oa_dir.is_dir():
        for fp in sorted(oa_dir.glob("*.txt")):
            rel = rel_posix(fp, mod_dir)
            for oa in get_nodes(parse_file(fp), "on_actions"):
                for hook_node in children_of(oa):
                    if hook_node.key and (hook_node.key == "on_daily" or hook_node.key.startswith("on_daily_")):
                        errors.append(f"[perf] {rel}: '{hook_node.key}' is forbidden; use on_weekly or on_monthly")

    # Character small-portrait historical identity check (forbid borrowing another person's face)
    char_dir = mod_dir / "common" / "characters"
    if char_dir.is_dir():
        char_stop = {"dhge", "sa", "mil", "wei", "red", "fin", "sov", "prc", "chi", "fra", "eng", "usa", "jap", "ita", "spa", "rep", "advisor", "chief", "flieger"}
        for fp in sorted(char_dir.glob("*.txt")):
            rel = rel_posix(fp, mod_dir)
            for cb in get_nodes(parse_file(fp), "characters"):
                for ch in children_of(cb):
                    if not ch.key or not isinstance(ch.value, list):
                        continue
                    toks = [t for t in ch.key.lower().split("_") if t and t not in char_stop]
                    surname = toks[-1] if toks else ""
                    for pblk in get_nodes(children_of(ch), "portraits"):
                        for psub in children_of(pblk):
                            if psub.key in ("civilian", "army", "navy") and isinstance(psub.value, list):
                                if not first_scalar(children_of(psub), "small"):
                                    errors.append(
                                        f"[char-block-small] {rel}: character '{ch.key}.{psub.key}' missing 'small' portrait (triggers '_small' runtime error in HOI4 1.20)"
                                    )
                        for sub in walk_nodes(children_of(pblk)):
                            if sub.key == "small" and isinstance(sub.value, str):
                                sp = strip_quotes(sub.value)
                                if sp.startswith(f"GFX_DHGE_idea_{ch.key}") or sp == "GFX_idea_Generic_Minister":
                                    continue
                                if surname and surname not in sp.lower():
                                    warnings.append(
                                        f"[char-small-face] {rel}: character '{ch.key}' uses small portrait '{sp}' whose name does not match surname '{surname}'"
                                    )

    # 7. Deep reference & flag/var prefix checks for all non-override script & GUI files in mod/
    for fp in mod_files:
        rel = rel_posix(fp, mod_dir)
        rel_l = rel.lower()
        if fp.suffix.lower() == ".gui":
            gui_raw = re.sub(r"#[^\n]*", "", fp.read_text(encoding="utf-8", errors="replace"))
            if re.search(r"Darkest Hour Redux|DH Germany Expanded|至暗时刻[：·]德国扩展", gui_raw, re.IGNORECASE):
                errors.append(f"[brand-name] Disallowed/retired public brand in {rel}")
            if re.search(r"(kaiserredux|\bkaiserreich\b|\bkx\b|\bkr\b|\btno\b|kx)", fp.read_text(encoding="utf-8", errors="replace"), re.IGNORECASE):
                errors.append(f"[third-party-mod-ref] Third-party mod reference found in {rel}")
            for sp in sorted(set(re.findall(r'spriteType\s*=\s*"(GFX_[^"]+)"', gui_raw))):
                if sp not in combined_gfx:
                    errors.append(f"[gfx-ref] {rel}: GUI sprite '{sp}' not defined in vanilla, DH, or mod")
            continue
        if fp.suffix.lower() != ".txt" or rel_l in ALLOWED_COLLISION_PATHS:
            if rel_l == "common/ai_strategy_plans/ger.txt":
                for plan_node in parse_file(fp):
                    for nf in get_nodes(children_of(plan_node), "ai_national_focuses"):
                        for item in children_of(nf):
                            if item.key and item.op is None and item.key.startswith(PREFIX) and item.key not in combined_focuses:
                                errors.append(f"[focus-ref] {rel}: AI plan focus '{item.key}' is not defined")
            continue
        raw_text = fp.read_text(encoding="utf-8", errors="replace")
        # Forbid unsupported >= / <= operators outside comments and string literals,
        # and warn on state-scope variable comparisons with '> 0' (HOI4 stores state IDs as negative tokens).
        state_gt_short_re = re.compile(r"check_variable\s*=\s*\{\s*([A-Za-z0-9_]*_state)\s*>\s*0(?:\.0+)?\s*\}")
        state_gt_long_re = re.compile(
            r"check_variable\s*=\s*\{[^{}]*\bvar\s*=\s*([A-Za-z0-9_]*_state)\b[^{}]*\bvalue\s*=\s*0(?:\.0+)?\b[^{}]*\bcompare\s*=\s*greater_than\b"
        )
        for lineno, line in enumerate(raw_text.splitlines(), 1):
            no_cmt = line.split("#", 1)[0]
            if "create_unit" in no_cmt and "division" in no_cmt:
                m_div = re.search(r'division\s*=\s*"(.*)"\s*(?:owner|allow_spawning|prioritize_location|\})', no_cmt)
                if m_div:
                    inner = m_div.group(1)
                    if re.search(r'(?<!\\)"', inner):
                        errors.append(
                            f"[create-unit-quote] {rel} (line {lineno}): unescaped double quote inside create_unit division string"
                        )
            code_part = re.sub(r'"(?:\\.|[^"\\])*"', '""', no_cmt)
            if ">=" in code_part or "<=" in code_part:
                errors.append(
                    f"[syntax] {rel} (line {lineno}): unsupported operator '>=' or '<=' in Clausewitz script; "
                    "use long form check_variable = { var = X value = Y compare = greater_than_or_equals|less_than_or_equals }"
                )
            m_st = state_gt_short_re.search(code_part) or state_gt_long_re.search(code_part)
            if m_st:
                warnings.append(
                    f"[state-var] {rel} (line {lineno}): '{m_st.group(1)} > 0' will fail because HOI4 state scope "
                    "variables are stored as negative fixed-point tokens; use NOT = { check_variable = { "
                    f"{m_st.group(1)} = 0 }} }} instead"
                )
        # Strip comments before GFX scan
        no_comments = re.sub(r"#[^\n]*", "", raw_text)
        if rel_l.startswith("common/national_focus/") and re.search(r"^\s*default\s*=\s*yes\b", no_comments, re.M):
            errors.append(
                f"[focus-default] {rel}: custom focus tree must use 'default = no' (conflicts with DH generic_focus default = yes)"
            )
        for m_eq in re.finditer(
            r"add_equipment_to_stockpile\s*=\s*\{[^}]*?\btype\s*=\s*(infantry_equipment|artillery_equipment|anti_air_equipment|support_equipment|motorized_equipment|convoy)\b",
            no_comments,
        ):
            errors.append(
                f"[equip-archetype] {rel}: add_equipment_to_stockpile uses bare archetype '{m_eq.group(1)}'; use a concrete DH equipment variant"
            )
        for gfx in sorted(set(GFX_RE.findall(no_comments))):
            if gfx not in combined_gfx:
                errors.append(f"[gfx-ref] {rel}: '{gfx}' not defined in DH or mod")

        nodes = parse_text(raw_text)
        if rel_l.startswith("common/scripted_guis/"):
            for sg_root in get_nodes(nodes, "scripted_gui"):
                for sg_def in children_of(sg_root):
                    for eff_block in get_nodes(children_of(sg_def), "effects"):
                        for desc in walk_nodes(children_of(eff_block)):
                            if desc.key == "log":
                                errors.append(
                                    f"[gui-log] {rel} (line {desc.line}): 'log' inside scripted_gui effects breaks "
                                    "button click execution in HOI4; move diagnostics to a scripted_effect or on_action"
                                )
        for n in walk_nodes(nodes):
            if not n.key:
                continue
            # Validate any_/all_/every_/random_ block iterators against HOI4 docs
            if (
                isinstance(n.value, list)
                and n.key.startswith(SCOPE_ITER_PREFIXES)
                and not n.key.startswith(PREFIX)
                and n.key not in valid_scope_iterators
            ):
                errors.append(
                    f"[scope] {rel} (line {n.line}): '{n.key}' is not a valid HOI4 scope iterator "
                    "(verify against documentation/triggers_documentation.md & effects_documentation.md)"
                )
            # Forbid wrong parameter autonomous_state inside set_autonomy (must be autonomy_state)
            if n.key == "set_autonomy" and isinstance(n.value, list):
                for ch in children_of(n):
                    if ch.key == "autonomous_state":
                        errors.append(
                            f"[set-autonomy] {rel} (line {ch.line}): use 'autonomy_state' instead of 'autonomous_state' inside set_autonomy"
                        )
            # Forbid runtime recruit_character outside history/
            if n.key == "recruit_character" and not rel_l.startswith("history/"):
                errors.append(
                    f"[recruit-runtime] {rel} (line {n.line}): recruit_character must only run in history/ files (otherwise fails after save/reload)"
                )
            # Forbid any_character = { is_character = ... } spam pattern
            if n.key == "any_character" and isinstance(n.value, list):
                for ch in children_of(n):
                    if ch.key == "is_character":
                        errors.append(
                            f"[is-character] {rel} (line {ch.line}): avoid 'any_character = {{ is_character = ... }}'; use 'has_character =' instead"
                        )
            # Validate division_template subunits against DH common/units/
            if n.key == "division_template" and isinstance(n.value, list) and valid_subunits:
                for grp_k in ("regiments", "support", "regimental_support"):
                    for grp in get_nodes(children_of(n), grp_k):
                        for unit_node in children_of(grp):
                            if unit_node.key and unit_node.key not in valid_subunits:
                                errors.append(
                                    f"[subunit] {rel} (line {unit_node.line}): invalid DH subunit '{unit_node.key}' inside division_template.{grp_k}"
                                )
            # Fired events
            if n.key in EVENT_TYPES:
                if isinstance(n.value, str):
                    ev_id = strip_quotes(n.value)
                    if "." in ev_id and ev_id not in combined_events:
                        errors.append(f"[event-ref] {rel}: event '{ev_id}' not defined in DH or mod")
                elif isinstance(n.value, list):
                    ev_id = first_scalar(children_of(n), "id")
                    if ev_id and "." in ev_id and ev_id not in combined_events:
                        errors.append(f"[event-ref] {rel}: event '{ev_id}' not defined in DH or mod")

            # Ideas referenced
            if n.key in ("add_ideas", "remove_ideas", "has_idea"):
                if isinstance(n.value, str):
                    iid = strip_quotes(n.value)
                    if iid not in combined_ideas:
                        errors.append(f"[idea-ref] {rel}: idea '{iid}' not defined in DH or mod")
                elif isinstance(n.value, list):
                    for child in children_of(n):
                        if child.key and child.op is None and child.key not in combined_ideas:
                            errors.append(f"[idea-ref] {rel}: idea '{child.key}' not defined in DH or mod")
            elif n.key == "swap_ideas" and isinstance(n.value, list):
                for sub_k in ("add_idea", "remove_idea"):
                    iid = first_scalar(children_of(n), sub_k)
                    if iid and iid not in combined_ideas:
                        errors.append(f"[idea-ref] {rel}: swap_ideas {sub_k} '{iid}' not defined in DH or mod")

            # Scripted effect / trigger calls with DHGE_ prefix
            if n.key.startswith(PREFIX) and n.op == "=" and isinstance(n.value, str) and strip_quotes(n.value) in ("yes", "no"):
                if n.key not in combined_effects and n.key not in combined_triggers:
                    # Ignore variable assignments inside variable blocks? Those are under set_variable etc.
                    # Only flag if it clearly looks like a scripted_effect / scripted_trigger invocation
                    if n.key.endswith("_effect") or n.key.endswith("_trigger"):
                        errors.append(f"[scripted-ref] {rel}: '{n.key}' not defined in scripted_effects/triggers")

            # Flag / variable write prefix check
            if n.key in FLAG_WRITE_KEYS or n.key in VAR_WRITE_KEYS:
                target = extract_written_name(n)
                if (
                    target
                    and not target.startswith(PREFIX)
                    and not target.startswith(f"global.{PREFIX}")
                    and not target.startswith("var:")
                    and target not in hooks
                ):
                    errors.append(
                        f"[prefix] {rel} (line {n.line}): {n.key} target '{target}' lacks '{PREFIX}' prefix "
                        f"and is not registered in docs/DH_hooks.md"
                    )

    # Verify registered DH scripted_effects / scripted_triggers actually exist in DH
    for ident, kind in hooks.items():
        if kind == "scripted_effect" and dh_dir.is_dir() and ident not in dh_idx_all["scripted_effects"]:
            warnings.append(f"[hooks] Registered scripted_effect '{ident}' not found in DH common/scripted_effects/")
        elif kind == "scripted_trigger" and dh_dir.is_dir() and ident not in dh_idx_all["scripted_triggers"]:
            warnings.append(f"[hooks] Registered scripted_trigger '{ident}' not found in DH common/scripted_triggers/")

    # 7b. Permanent HOI4 1.20 / DH guardrails: bookmark refs, 1.20 idea modifiers, DH tech categories
    if (mod_dir / "common" / "bookmarks").is_dir():
        for bfp in sorted((mod_dir / "common" / "bookmarks").glob("*.txt")):
            brel = rel_posix(bfp, mod_dir)
            for bn in walk_nodes(parse_file(bfp)):
                if bn.key == "focuses" and isinstance(bn.value, list):
                    for ch in children_of(bn):
                        if ch.key and ch.op is None and ch.key not in combined_focuses:
                            errors.append(f"[bookmark-ref] {brel} (line {ch.line}): invalid focus '{ch.key}'")
                elif bn.key == "ideas" and isinstance(bn.value, list):
                    for ch in children_of(bn):
                        if ch.key and ch.op is None and ch.key not in combined_ideas:
                            errors.append(f"[bookmark-ref] {brel} (line {ch.line}): invalid idea '{ch.key}'")

    valid_120_mods: set[str] = set()
    if game_dir and (game_dir / "documentation" / "modifiers_documentation.md").is_file():
        md_raw = (game_dir / "documentation" / "modifiers_documentation.md").read_text(encoding="utf-8", errors="ignore")
        valid_120_mods.update(re.findall(r"^\*\s+\[([a-z0-9_]+)\]\(#", md_raw, re.M))
        # Also accept DH custom modifier_definitions and unit/ideology dynamic modifiers
        if (dh_dir / "common" / "modifier_definitions").is_dir():
            for mfp in (dh_dir / "common" / "modifier_definitions").glob("*.txt"):
                for mn in parse_file(mfp):
                    if mn.key:
                        valid_120_mods.add(mn.key)
        if (dh_dir / "common" / "ideologies").is_dir():
            for ifp in (dh_dir / "common" / "ideologies").glob("*.txt"):
                for idos in get_nodes(parse_file(ifp), "ideologies"):
                    for grp in children_of(idos):
                        if grp.key:
                            valid_120_mods.update({f"{grp.key}_drift", f"{grp.key}_acceptance"})
        for broot in (dh_dir / "common" / "buildings", game_dir / "common" / "buildings"):
            if broot.is_dir():
                for bfp in broot.glob("*.txt"):
                    for bblk in get_nodes(parse_file(bfp), "buildings"):
                        for b in children_of(bblk):
                            if b.key:
                                valid_120_mods.update({
                                    f"production_speed_{b.key}_factor",
                                    f"state_production_speed_{b.key}_factor",
                                    f"local_building_slots_factor",
                                })
    if valid_120_mods and (mod_dir / "common" / "ideas").is_dir():
        for ifp in sorted((mod_dir / "common" / "ideas").glob("*.txt")):
            irel = rel_posix(ifp, mod_dir)
            for mn in walk_nodes(parse_file(ifp)):
                if mn.key == "modifier" and isinstance(mn.value, list):
                    for ch in children_of(mn):
                        if ch.key and ch.op == "=" and not isinstance(ch.value, list):
                            if ch.key not in valid_120_mods and not ch.key.startswith("custom_modifier"):
                                errors.append(f"[modifier-120] {irel} (line {ch.line}): unknown HOI4 1.20 modifier '{ch.key}'")

    valid_tech_cats: set[str] = set()
    if (dh_dir / "common" / "technology_tags").is_dir():
        for tfp in (dh_dir / "common" / "technology_tags").glob("*.txt"):
            for tn in walk_nodes(parse_file(tfp)):
                if tn.key == "technology_categories" and isinstance(tn.value, list):
                    for ch in children_of(tn):
                        if ch.key:
                            valid_tech_cats.add(ch.key)
    if valid_tech_cats:
        for sfp in mod_files:
            if sfp.suffix.lower() != ".txt":
                continue
            srel = rel_posix(sfp, mod_dir)
            if srel.lower().startswith("history/") or srel.lower() in ("common/national_focus/ger_focus.txt", "common/ai_strategy_plans/ger.txt", "events/yul_events.txt", "events/sino_japanese_conflict_events.txt"):
                continue
            for tn in walk_nodes(parse_file(sfp)):
                if tn.key == "add_tech_bonus" and isinstance(tn.value, list):
                    for ch in get_nodes(children_of(tn), "category"):
                        cval = strip_quotes(ch.value) if isinstance(ch.value, str) else None
                        if cval and cval not in valid_tech_cats:
                            errors.append(f"[tech-cat] {srel} (line {ch.line}): unknown DH technology category '{cval}'")

    # 7b. v3.0.1 Regression Guards (exp triggers, dynamic equipment tokens, duplicate naval goals, CJK menu font)
    _EXP_TRIGGER_KEYS = {
        "available", "bypass", "allow_branch", "limit", "trigger", "visible",
        "cancel_trigger", "enable", "abort", "allowed", "potential",
        "highlight_states_trigger", "ai_target_trigger", "ai_mission_desire_trigger", "triggers",
    }
    _EXP_EFFECT_KEYS = {
        "completion_reward", "complete_effect", "remove_effect", "timeout_effect",
        "immediate", "option", "effect", "on_add", "on_remove", "cancel_effect",
        "select_effect", "on_complete", "startup_effect",
    }
    _EXP_WEIGHT_PARENTS = {"ai_will_do", "mean_time_to_happen", "ai_chance", "weight"}
    _BANNED_DYN_EQ_RE = re.compile(
        r"\b(num_equipment(?:_in_armies)?@(?:fighter_equipment|Attacker_equipment|medium_tank_aa_equipment))\b"
    )
    _ANY_DYN_EQ_RE = re.compile(r"\bnum_equipment(?:_in_armies)?@([A-Za-z0-9_]+)\b")

    valid_eq_tokens: set[str] = set()
    eq_roots = [dh_dir / "common" / "units" / "equipment"]
    if game_dir:
        eq_roots.append(game_dir / "common" / "units" / "equipment")
    for eq_root in eq_roots:
        if eq_root.is_dir():
            for efp in eq_root.glob("*.txt"):
                try:
                    for eqblk in get_nodes(parse_file(efp), "equipments"):
                        for eq_node in children_of(eqblk):
                            if eq_node.key:
                                valid_eq_tokens.add(eq_node.key)
                except Exception:
                    pass
    if valid_eq_tokens:
        valid_eq_tokens.update({"convoy", "train_equipment"})

    def _walk_exp_triggers(nodes: list, srel_path: str, in_trigger: bool = False, parent_key: str | None = None) -> None:
        for nd in nodes:
            if isinstance(nd.value, list):
                if nd.key in _EXP_TRIGGER_KEYS or (nd.key == "modifier" and parent_key in _EXP_WEIGHT_PARENTS):
                    next_trig = True
                elif nd.key in _EXP_EFFECT_KEYS:
                    next_trig = False
                else:
                    next_trig = in_trigger
                _walk_exp_triggers(nd.value, srel_path, next_trig, nd.key)
            elif in_trigger and nd.key in ("army_experience", "navy_experience", "air_experience"):
                errors.append(
                    f"[exp-trigger] {srel_path} (line {nd.line}): bare '{nd.key}' inside trigger block; use 'has_{nd.key}'"
                )

    for sfp in mod_files:
        if sfp.suffix.lower() != ".txt":
            continue
        srel = rel_posix(sfp, mod_dir)
        srel_l = srel.lower()
        if not (srel_l.startswith("common/") or srel_l.startswith("events/")):
            continue
        if srel_l in ("common/national_focus/ger_focus.txt", "common/ai_strategy_plans/ger.txt", "events/yul_events.txt", "events/sino_japanese_conflict_events.txt"):
            continue
        _walk_exp_triggers(parse_file(sfp), srel)
        raw_lines = sfp.read_text(encoding="utf-8", errors="ignore").splitlines()
        for lno, raw_ln in enumerate(raw_lines, 1):
            code_ln = raw_ln.split("#", 1)[0]
            for bm in _BANNED_DYN_EQ_RE.finditer(code_ln):
                errors.append(
                    f"[dyn-token-oos] {srel} (line {lno}): invalid dynamic equipment token '{bm.group(1)}'"
                )
            if valid_eq_tokens:
                for am in _ANY_DYN_EQ_RE.finditer(code_ln):
                    tok = am.group(1)
                    if tok not in valid_eq_tokens and tok not in ("fighter_equipment", "Attacker_equipment", "medium_tank_aa_equipment"):
                        errors.append(
                            f"[dyn-token-oos] {srel} (line {lno}): unknown equipment token '{tok}' in num_equipment@{tok}"
                        )

    dh_naval_goal_dir = dh_dir / "common" / "ai_navy" / "goals"
    mod_naval_goal_dir = mod_dir / "common" / "ai_navy" / "goals"
    if dh_naval_goal_dir.is_dir() and mod_naval_goal_dir.is_dir():
        dh_naval_files = {p.name.lower() for p in dh_naval_goal_dir.glob("*.txt")}
        dh_naval_obj_types: set[str] = set()
        for gfp in dh_naval_goal_dir.glob("*.txt"):
            for gn in walk_nodes(parse_file(gfp)):
                if gn.key == "objective_type" and isinstance(gn.value, str):
                    dh_naval_obj_types.add(strip_quotes(gn.value))
        for mfp in sorted(mod_naval_goal_dir.glob("*.txt")):
            if mfp.name.lower() in dh_naval_files:
                continue
            mrel = rel_posix(mfp, mod_dir)
            for gn in walk_nodes(parse_file(mfp)):
                if gn.key == "objective_type" and isinstance(gn.value, str):
                    oval = strip_quotes(gn.value)
                    if oval in dh_naval_obj_types:
                        errors.append(
                            f"[naval-goal-dup] {mrel} (line {gn.line}): duplicate objective_type '{oval}' already defined in DH ai_navy/goals"
                        )

    fe_gui = mod_dir / "interface" / "frontendmainview.gui"
    if fe_gui.is_file():
        for gn in walk_nodes(parse_file(fe_gui)):
            if gn.key == "instantTextBoxType" and isinstance(gn.value, list):
                kids = children_of(gn)
                gname = strip_quotes(first_scalar(kids, "name") or "")
                gtext = strip_quotes(first_scalar(kids, "text") or "")
                gfont = strip_quotes(first_scalar(kids, "font") or "")
                if gname == "dh_version_label" or gtext == "DHGE_MENU_VERSION":
                    if re.match(r"^(?:Bebas_Neue|Tempo_Std)", gfont, re.I):
                        errors.append(
                            f"[cjk-font] interface/frontendmainview.gui (line {gn.line}): Latin-only font '{gfont}' on '{gname}' cannot render CJK glyphs"
                        )

    # 7c. v3.0.2 Regression Guards: forbid create_import (HOI4 1.20 CCreateImportEffect NULL-deref CTD) and click_to_front in DHGE_*.gui
    for sfp in mod_files:
        srel = rel_posix(sfp, mod_dir)
        srel_l = srel.lower()
        if sfp.suffix.lower() == ".txt" and (srel_l.startswith("common/") or srel_l.startswith("events/")):
            if srel_l in ("common/national_focus/ger_focus.txt", "common/ai_strategy_plans/ger.txt", "events/yul_events.txt", "events/sino_japanese_conflict_events.txt"):
                continue
            for lno, raw_ln in enumerate(sfp.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                code_ln = raw_ln.split("#", 1)[0]
                if re.search(r"\bcreate_import\s*=", code_ln):
                    errors.append(
                        f"[create-import-ctd] {srel} (line {lno}): create_import causes CCreateImportEffect NULL-deref CTD in HOI4 1.20; use DHGE_dyn_auto_trade dynamic modifier"
                    )
        elif sfp.suffix.lower() == ".gui" and srel_l.startswith("interface/dhge_"):
            for lno, raw_ln in enumerate(sfp.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                code_ln = raw_ln.split("#", 1)[0]
                if re.search(r"\bclick_to_front\s*=\s*yes\b", code_ln):
                    errors.append(
                        f"[click-to-front] {srel} (line {lno}): click_to_front = yes in custom DHGE GUI traps ESC / pause menu focus"
                    )

    # 7d. v3.0.3 Regression Guard: Track A non-China AI templates must block all 41 DH country_lock_all_division_template TAGs
    ai_tpl_fp = mod_dir / "common" / "ai_templates" / "DHGE_ai_templates.txt"
    if ai_tpl_fp.is_file():
        required_locked_tags = {
            "GER", "ENG", "FRA", "POL", "JAP", "ITA", "USA", "SOV", "FIN",
            "MEX", "GUA", "HON", "ELS", "NIC", "COS", "PAN", "CUB", "HAI", "DOM",
            "COL", "VEN", "BRA", "URG", "ECU", "PRU", "BOL", "PAR", "CHL", "ARG",
            "RNR", "RND", "RBF", "RKS", "GGP", "ROS", "RUK", "RMO", "RKA", "RTU", "RUR", "RSB",
        }
        tpl_nodes = parse_file(ai_tpl_fp)
        for blk in tpl_nodes:
            if not blk.key or blk.key == "DHGE_Infantry_China":
                continue
            blocked_nodes = [c for c in children_of(blk) if c.key == "blocked_for"]
            if not blocked_nodes:
                errors.append(
                    f"[ai-tpl-lock] common/ai_templates/DHGE_ai_templates.txt ({blk.key}): missing blocked_for for DH locked TAGs"
                )
                continue
            blocked_tags = {
                str(t.value or t.key or "").upper()
                for t in children_of(blocked_nodes[0])
                if (t.value or t.key)
            }
            missing_tags = sorted(required_locked_tags - blocked_tags)
            if missing_tags:
                errors.append(
                    f"[ai-tpl-lock] common/ai_templates/DHGE_ai_templates.txt ({blk.key}): missing {len(missing_tags)} DH locked TAG(s) in blocked_for: {missing_tags[:8]}"
                )

    # 7d. Focus-tree v3.0.3 permanent regression guards (DH cost>=15, 0 flat GFX_DHGE_goal_* placeholders, Historical Mode lock on multi-fork trees)
    ger_alt_tree_ids = {
        "DHGE_GER_brown_revolution",
        "DHGE_GER_military_empire",
        "DHGE_GER_weimar_republic",
        "DHGE_GER_red_germany",
        "DHGE_GER_final_struggle",
    }
    nf_dir = mod_dir / "common" / "national_focus"
    if nf_dir.is_dir():
        for nf_fp in sorted(nf_dir.glob("DHGE_*.txt")):
            if nf_fp.name == "DHGE_titlebar_styles.txt":
                continue
            nf_txt = nf_fp.read_text(encoding="utf-8-sig", errors="replace")
            if re.search(r"\bicon\s*=\s*GFX_DHGE_goal_", nf_txt):
                errors.append(
                    f"[focus-icon-art] common/national_focus/{nf_fp.name}: uses flat placeholder GFX_DHGE_goal_* icon; use verified DH native goal sprites"
                )
            for tnode in parse_file(nf_fp):
                if tnode.key != "focus_tree":
                    continue
                tid = first_scalar(children_of(tnode), "id") or nf_fp.stem
                f_nodes = [c for c in children_of(tnode) if c.key == "focus"]
                tiny_fids = []
                has_y1_fork = False
                for fn in f_nodes:
                    fkids = children_of(fn)
                    fid = first_scalar(fkids, "id") or "?"
                    cv = first_scalar(fkids, "cost")
                    if cv and cv.isdigit() and int(cv) <= 14:
                        tiny_fids.append(f"{fid}(cost={cv})")
                    yv = first_scalar(fkids, "y")
                    if yv == "1" and any(c.key == "mutually_exclusive" for c in fkids):
                        has_y1_fork = True
                if tiny_fids:
                    errors.append(
                        f"[focus-cost-guard] common/national_focus/{nf_fp.name} ({tid}): {len(tiny_fids)} focus(es) have cost<=14 (DH FOCUS_POINT_DAYS=1): {tiny_fids[:6]}"
                    )
                if has_y1_fork and tid not in ger_alt_tree_ids and "is_historical_focus_on" not in nf_txt:
                    errors.append(
                        f"[hist-path-guard] common/national_focus/{nf_fp.name} ({tid}): multi-branch political tree lacks is_historical_focus_on AI lock"
                    )

    # 7e. v3.0.4 Regression Guard: Every mod country idea must resolve to a real GFX_idea_* sprite (0 question marks)
    ideas_dir = mod_dir / "common" / "ideas"
    if ideas_dir.is_dir():
        for idea_fp in sorted(ideas_dir.glob("*.txt")):
            irel = rel_posix(idea_fp, mod_dir)
            for root_n in parse_file(idea_fp):
                if root_n.key != "ideas":
                    continue
                for sec_n in get_nodes(children_of(root_n), "country"):
                    for idea_n in children_of(sec_n):
                        if not idea_n.key or not isinstance(idea_n.value, list):
                            continue
                        pic_val = first_scalar(children_of(idea_n), "picture")
                        if pic_val and pic_val.startswith("GFX_idea_"):
                            errors.append(
                                f"[idea-icon-guard] {irel} ({idea_n.key}): double-prefixed picture '{pic_val}'; omit 'GFX_idea_' prefix"
                            )
                            continue
                        sprite_key = f"GFX_idea_{pic_val or idea_n.key}"
                        if sprite_key not in combined_gfx:
                            errors.append(
                                f"[idea-icon-guard] {irel} ({idea_n.key}): missing icon sprite '{sprite_key}' in Vanilla/DH/Mod"
                            )

    # 7f. v3.0.4 Regression Guard: AI templates must never mix mot_recon + recon or exceed 5 support companies
    ai_tpl_dir = mod_dir / "common" / "ai_templates"
    if ai_tpl_dir.is_dir():
        for tpl_fp in sorted(ai_tpl_dir.glob("*.txt")):
            trel = rel_posix(tpl_fp, mod_dir)
            for nd in walk_nodes(parse_file(tpl_fp)):
                if nd.key == "support" and isinstance(nd.value, list):
                    sup_keys = [c.key for c in children_of(nd) if c.key]
                    if "mot_recon" in sup_keys and "recon" in sup_keys:
                        errors.append(
                            f"[ai-tpl-dup-recon] {trel} (line {nd.line}): illegal duplicate mot_recon + recon in same support block"
                        )
                    if len(sup_keys) > 5:
                        errors.append(
                            f"[ai-tpl-sup-cap] {trel} (line {nd.line}): support block has {len(sup_keys)} > 5 companies"
                        )

    # 7g. v1.0.0 Permanent Release Regression Guards:
    #   (1) [ai-tpl-available-for-guard]: overridden DH ai_templates must never shrink DH's available_for whitelist
    #   (2) [sgui-dirty-guard]: interactive player_context scripted_guis with dirty=<var> must mutate <var> in effects
    #   (3) [frontend-weblink-guard]: zero DH Fandom Wiki / DH social web_links in interface/*.gui
    #   (4) [icon-flat-guard]: every mod/gfx/interface/ideas/DHGE_idea_*.png must have >= 900 unique RGB colors
    #   (5) [loc-stale-guard]: zero DHSD / v2.0 / v3.0 / 10 Majors / 164 国策 stale text in mod/localisation/
    if ai_tpl_dir.is_dir():
        dh_tpl_dir = dh_dir / "common" / "ai_templates"
        for tpl_fp in sorted(ai_tpl_dir.glob("*.txt")):
            dh_orig = dh_tpl_dir / tpl_fp.name
            if not dh_orig.is_file():
                continue
            dh_avail: dict[str, set[str]] = {}
            for blk in parse_file(dh_orig):
                if not blk.key or not isinstance(blk.value, list):
                    continue
                av_nodes = get_nodes(children_of(blk), "available_for")
                if av_nodes:
                    dh_avail[blk.key] = {
                        str(c.value or c.key or "").upper()
                        for an in av_nodes
                        for c in children_of(an)
                        if (c.value or c.key)
                    }
            mod_avail: dict[str, set[str]] = {}
            for blk in parse_file(tpl_fp):
                if not blk.key or not isinstance(blk.value, list):
                    continue
                av_nodes = get_nodes(children_of(blk), "available_for")
                if av_nodes:
                    mod_avail[blk.key] = {
                        str(c.value or c.key or "").upper()
                        for an in av_nodes
                        for c in children_of(an)
                        if (c.value or c.key)
                    }
            for blk_name, orig_tags in dh_avail.items():
                if blk_name not in mod_avail:
                    errors.append(
                        f"[ai-tpl-available-for-guard] common/ai_templates/{tpl_fp.name} ({blk_name}): "
                        f"dropped DH original available_for whitelist ({sorted(orig_tags)[:8]})"
                    )
                else:
                    dropped = sorted(orig_tags - mod_avail[blk_name])
                    if dropped:
                        errors.append(
                            f"[ai-tpl-available-for-guard] common/ai_templates/{tpl_fp.name} ({blk_name}): "
                            f"shrank DH available_for whitelist, missing {dropped[:8]}"
                        )

    sgui_dir = mod_dir / "common" / "scripted_guis"
    if sgui_dir.is_dir():
        for sg_fp in sorted(sgui_dir.glob("DHGE_*.txt")):
            sg_rel = rel_posix(sg_fp, mod_dir)
            for root_n in parse_file(sg_fp):
                if root_n.key != "scripted_gui":
                    continue
                for win_n in children_of(root_n):
                    if not win_n.key or not isinstance(win_n.value, list):
                        continue
                    wkids = children_of(win_n)
                    ctx = first_scalar(wkids, "context_type")
                    dirty_var = first_scalar(wkids, "dirty")
                    eff_nodes = get_nodes(wkids, "effects")
                    if ctx == "player_context" and dirty_var and eff_nodes:
                        has_click = any(
                            c.key and c.key.endswith("_click")
                            for en in eff_nodes
                            for c in children_of(en)
                        )
                        if has_click:
                            mutated = False
                            for en in eff_nodes:
                                for sub in walk_nodes(children_of(en)):
                                    if sub.key in ("add_to_variable", "set_variable") and isinstance(sub.value, list):
                                        if any(c.key == dirty_var for c in children_of(sub)):
                                            mutated = True
                                            break
                                if mutated:
                                    break
                            if not mutated:
                                errors.append(
                                    f"[sgui-dirty-guard] {sg_rel} ({win_n.key}): uses dirty = {dirty_var} "
                                    f"with clickable effects but never mutates {dirty_var} inside effects"
                                )

    gui_dir = mod_dir / "interface"
    dh_weblink_re = re.compile(
        r"wikia\.nocookie\.net|darkest-hour-hoi-iv|reddit\.com/r/DHmod|@darkesthourhoi4|"
        r"open\.spotify\.com/artist/3NOXLFPXjQI8wycztr9QH8|discord\.gg/EvTZfaEyrE",
        re.IGNORECASE,
    )
    if gui_dir.is_dir():
        for gfp in sorted(gui_dir.glob("*.gui")):
            gtxt = gfp.read_text(encoding="utf-8-sig", errors="replace")
            m_wl = dh_weblink_re.search(gtxt)
            if m_wl:
                errors.append(
                    f"[frontend-weblink-guard] interface/{gfp.name}: forbidden DH external link '{m_wl.group(0)}'"
                )

    ideas_gfx_dir = mod_dir / "gfx" / "interface" / "ideas"
    if ideas_gfx_dir.is_dir():
        try:
            from PIL import Image as _PilImage
        except Exception:
            _PilImage = None
        if _PilImage is not None:
            flat_icons: list[str] = []
            for pfp in sorted(ideas_gfx_dir.glob("DHGE_idea_*.png")):
                try:
                    with _PilImage.open(pfp) as im:
                        rgb = im.convert("RGB")
                        cols = rgb.getcolors(maxcolors=4096)
                        if cols is not None and len(cols) < 900:
                            flat_icons.append(f"{pfp.name}({len(cols)}c)")
                except Exception as exc:
                    errors.append(f"[icon-flat-guard] gfx/interface/ideas/{pfp.name}: unreadable PNG ({exc})")
            if flat_icons:
                errors.append(
                    f"[icon-flat-guard] {len(flat_icons)} spirit icon(s) below 900 unique RGB colors (flat placeholder): {flat_icons[:8]}"
                )

    stale_loc_re = re.compile(
        r"\bDHSD\b|\bv2\.0\b|\bv3\.0(?:\.\d+)?\b|\b10 Majors\b|十大主要|十大国|164\s*国策",
        re.IGNORECASE,
    )
    loc_root = mod_dir / "localisation"
    if loc_root.is_dir():
        for lfp in sorted(loc_root.rglob("*.yml")):
            lrel = rel_posix(lfp, mod_dir)
            ltxt = lfp.read_text(encoding="utf-8-sig", errors="replace")
            m_st = stale_loc_re.search(ltxt)
            if m_st:
                errors.append(
                    f"[loc-stale-guard] {lrel}: stale version/brand marker '{m_st.group(0)}' found"
                )


    # 7b. [tag-collision-guard] Verify custom static TAGs never collide with DH tags/aliases & NEA is never in dominions
    dh_reserved_tags: set[str] = set()
    for tag_sub in ("common/country_tags", "common/country_tag_aliases"):
        d_dir = dh_dir / tag_sub
        if d_dir.is_dir():
            for tfp in sorted(d_dir.glob("*.txt")):
                ttxt = tfp.read_text(encoding="utf-8-sig", errors="ignore")
                for m in re.finditer(r"^\s*([A-Z0-9]{3})\s*=", ttxt, re.M):
                    dh_reserved_tags.add(m.group(1))
    mod_tag_dir = mod_dir / "common" / "country_tags"
    if mod_tag_dir.is_dir():
        for tfp in sorted(mod_tag_dir.glob("*.txt")):
            ttxt = tfp.read_text(encoding="utf-8-sig", errors="ignore")
            for m in re.finditer(r"^\s*([A-Z0-9]{3})\s*=", ttxt, re.M):
                tcode = m.group(1)
                if tcode in dh_reserved_tags:
                    errors.append(
                        f"[tag-collision-guard] {rel_posix(tfp, mod_dir)} defines TAG '{tcode}' which collides with DH country_tags or country_tag_aliases"
                    )
    for dom_rel in (
        "common/national_focus/DHGE_dominions_focus.txt",
        "common/decisions/categories/DHGE_phase4_categories.txt",
    ):
        dfp = mod_dir / dom_rel
        if dfp.is_file():
            dtxt = dfp.read_text(encoding="utf-8-sig", errors="ignore")
            if re.search(r"\btag\s*=\s*NEA\b", dtxt):
                errors.append(
                    f"[tag-collision-guard] {dom_rel} binds 'tag = NEA' (DH Northeastern Army China, NOT Newfoundland!)"
                )

    # 8. Localisation parity & focus coverage
    en_keys: set[str] = set()
    cn_keys: set[str] = set()
    loc_dir = mod_dir / "localisation"
    if (loc_dir / "english").is_dir():
        for fp in sorted((loc_dir / "english").rglob("*_l_english.yml")):
            lang, keys = parse_loc_file(fp)
            if lang != "l_english":
                errors.append(f"[loc] {rel_posix(fp, mod_dir)} missing 'l_english:' header")
            en_keys |= set(keys)
    if (loc_dir / "simp_chinese").is_dir():
        for fp in sorted((loc_dir / "simp_chinese").rglob("*_l_simp_chinese.yml")):
            lang, keys = parse_loc_file(fp)
            if lang != "l_simp_chinese":
                errors.append(f"[loc] {rel_posix(fp, mod_dir)} missing 'l_simp_chinese:' header")
            cn_keys |= set(keys)

    only_en = sorted(en_keys - cn_keys)
    only_cn = sorted(cn_keys - en_keys)
    if only_en:
        errors.append(f"[loc] Keys in English but missing in simp_chinese ({len(only_en)}): {only_en[:10]}")
    if only_cn:
        errors.append(f"[loc] Keys in simp_chinese but missing in English ({len(only_cn)}): {only_cn[:10]}")

    for fid in sorted(new_focus_ids):
        for req_key in (fid, f"{fid}_desc"):
            if req_key not in en_keys:
                errors.append(f"[loc] New focus '{fid}' missing English key '{req_key}'")
            if req_key not in cn_keys:
                errors.append(f"[loc] New focus '{fid}' missing simp_chinese key '{req_key}'")

    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "stats": {
            "mod_files_scanned": len(mod_files),
            "dh_focuses_indexed": len(dh_idx_all["focuses"]),
            "dh_events_indexed": len(dh_idx_all["events"]),
            "dh_ideas_indexed": len(dh_idx_all["ideas"]),
            "dh_gfx_indexed": len(dh_idx_all["gfx"]),
            "vanilla_gfx_indexed": len(vanilla_gfx),
            "mod_new_focuses": len(new_focus_ids),
            "loc_en_keys": len(en_keys),
            "loc_cn_keys": len(cn_keys),
            "hooks_registered": len(hooks),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run offline static checks for DH Germany Expanded.")
    parser.add_argument("--mod-dir", type=Path, default=PROJECT_ROOT / "mod")
    parser.add_argument("--game-dir", type=Path, default=DEFAULT_GAME_DIR)
    parser.add_argument("--dh-dir", type=Path, default=DEFAULT_DH_DIR)
    parser.add_argument("--dh-cn-dir", type=Path, default=DEFAULT_DH_CN_DIR)
    parser.add_argument("--hooks", type=Path, default=PROJECT_ROOT / "docs" / "DH_hooks.md")
    parser.add_argument("--receipt", type=Path, default=PROJECT_ROOT / "baseline" / "focus_build_receipt.json")
    parser.add_argument("--ai-receipt", type=Path, default=PROJECT_ROOT / "baseline" / "ai_plan_build_receipt.json")
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()

    result = check_mod(
        mod_dir=args.mod_dir,
        dh_dir=args.dh_dir,
        dh_cn_dir=args.dh_cn_dir,
        hooks_path=args.hooks,
        receipt_path=args.receipt,
        game_dir=args.game_dir,
        ai_receipt_path=args.ai_receipt,
    )

    if args.as_json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        s = result["stats"]
        print(
            f"[STATS] mod_files={s.get('mod_files_scanned', 0)}, "
            f"dh_focuses={s.get('dh_focuses_indexed', 0)}, dh_events={s.get('dh_events_indexed', 0)}, "
            f"dh_ideas={s.get('dh_ideas_indexed', 0)}, dh_gfx={s.get('dh_gfx_indexed', 0)}, "
            f"new_focuses={s.get('mod_new_focuses', 0)}, loc_en={s.get('loc_en_keys', 0)}, "
            f"loc_cn={s.get('loc_cn_keys', 0)}, hooks={s.get('hooks_registered', 0)}"
        )
        for w in result["warnings"]:
            print(f"[WARN] {w}")
        for e in result["errors"]:
            print(f"[ERROR] {e}")
        print(f"[RESULT] {'PASS' if result['ok'] else 'FAIL'} (errors={len(result['errors'])}, warnings={len(result['warnings'])})")

    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
