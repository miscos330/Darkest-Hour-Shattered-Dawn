"""Phase 3 lane SHELL: Dashboard hub (top-bar button, hub frame, Automation and Library tabs).

    python -X utf8 tools/test_v680_SHELL.py

Fixture tests prove each scanner fails a bad input and passes a good one; live-tree tests run the same
scanners on the hub files. Nothing here starts the game: placement, z-order and ESC behaviour need a live test.
"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
MOD = PROJECT_ROOT / "mod"
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import check_mod  # noqa: E402,F401  (same import set as the other lane tests; keeps the gate importable)
from _paths import DEFAULT_DH_DIR, DEFAULT_GAME_DIR  # noqa: E402
from _paths import CHECK_WORKTREE_EOL, skip_unless_assets  # noqa: E402
from pdx_parser import children_of, first_scalar, parse_text, strip_quotes, walk_nodes  # noqa: E402

try:
    import test_v670_S as style  # noqa: E402
except ImportError:  # the style linter is optional for the structural tests
    style = None

HUB_WINDOW = "DHGE_v680_hub_window"
HUB_DIRTY = "DHGE_v680_hub_dirty"
SGUI_REL = "common/scripted_guis/DHGE_v680_hub_gui.txt"
GUI_REL = "interface/DHGE_v680_hub.gui"
EFF_REL = "common/scripted_effects/DHGE_v680_hub_effects.txt"
TRG_REL = "common/scripted_triggers/DHGE_v680_hub_triggers.txt"
EVT_REL = "events/DHGE_v680_hub_events.txt"
LOC_CN_REL = "localisation/simp_chinese/DHGE_v680_hub_l_simp_chinese.yml"
LOC_EN_REL = "localisation/english/DHGE_v680_hub_l_english.yml"
# Files this lane created or edited under interface/ (spec 7.2); none may carry a vanilla file name.
LANE_INTERFACE_FILES = ("DHGE_v680_hub.gui", "DHGE_v470_autohub_ext.gui")
# Top-bar entries whose scripted_gui blocks were deleted (their .gui containers stay, unused).
REMOVED_TOPBAR_WINDOWS = (
    "DHGE_redux_topbar_entry", "DHGE_auto_topbar_entry", "DHGE_tb_drawer_entry", "DHGE_tb_classic_toggle_entry",
    "DHGE_tb_drawer_panel", "DHGE_almanac_topbar_entry", "DHGE_guides_topbar_entry", "DHGE_twr_topbar_entry",
    "DHGE_ach_topbar_entry",
)
LOC_LINE_RE = re.compile(r'^\s*([A-Za-z0-9_.\-]+):\d*\s*"(.*)"\s*(?:#.*)?$')
LOC_REF_RE = re.compile(r'\b(?:buttonText|text|pdx_tooltip)\s*=\s*"([A-Za-z0-9_.\-]+)"')
SPRITE_REF_RE = re.compile(r'\b(?:spriteType|quadTextureSprite)\s*=\s*"([A-Za-z0-9_]+)"')
BANNED_PUBLIC_RE = re.compile(r"作者|贡献者|\bauthor\b|\bcontributor\b|AI-assisted|第二幕|一键|兜底|休眠|DIY|\bTAG\b", re.I)

# The two decision files the Library tab replaces, as they stood before this lane (2026-12-18).
ORIGINAL_DECISIONS = {
    "chr": r"""# Darkest Hour: Shattered Dawn (v3.8.0) — World Chronicle Decisions
DHGE_v380_chronicle_cat = {
	DHGE_v380_chr_olympics_1936 = {
		icon = generic_political_discourse
		available = { date > 1936.8.1 }
		visible = { is_ai = no }
		fire_only_once = yes
		cost = 0
		ai_will_do = { factor = 0 }
		complete_effect = { add_stability = 0.02 add_political_power = 20 }
	}
	DHGE_v380_chr_worldfair_1939 = {
		icon = generic_political_discourse
		visible = {
			is_ai = no
			has_start_date < 1941.1.1
			date < 1941.1.1
		}
		available = {
			date > 1939.4.1
			date < 1941.1.1
		}
		fire_only_once = yes
		cost = 0
		ai_will_do = { factor = 0 }
		complete_effect = { add_stability = 0.02 set_temp_variable = { money_to_gain = 150 } add_money_with_tooltip_effect = yes }
	}
	DHGE_v380_chr_olympics_1948 = {
		icon = generic_political_discourse
		available = { date > 1948.7.1 }
		visible = { is_ai = no }
		fire_only_once = yes
		cost = 0
		ai_will_do = { factor = 0 }
		complete_effect = { add_stability = 0.02 add_political_power = 25 }
	}
	DHGE_v380_chr_olympics_1952 = {
		icon = generic_political_discourse
		available = { date > 1952.7.1 }
		visible = { is_ai = no }
		fire_only_once = yes
		cost = 0
		ai_will_do = { factor = 0 }
		complete_effect = { add_stability = 0.02 add_political_power = 25 }
	}
	DHGE_v380_chr_olympics_1956 = {
		icon = generic_political_discourse
		available = { date > 1956.11.1 }
		visible = { is_ai = no }
		fire_only_once = yes
		cost = 0
		ai_will_do = { factor = 0 }
		complete_effect = { add_stability = 0.02 add_political_power = 25 }
	}
	DHGE_v380_chr_worldfair_1958 = {
		icon = generic_political_discourse
		available = { date > 1958.4.1 }
		visible = { is_ai = no }
		fire_only_once = yes
		cost = 0
		ai_will_do = { factor = 0 }
		complete_effect = { add_stability = 0.02 set_temp_variable = { money_to_gain = 200 } add_money_with_tooltip_effect = yes }
	}
	DHGE_v380_chr_olympics_1960 = {
		icon = generic_political_discourse
		available = { date > 1960.8.1 }
		visible = { is_ai = no }
		fire_only_once = yes
		cost = 0
		ai_will_do = { factor = 0 }
		complete_effect = { add_stability = 0.02 add_political_power = 25 }
	}
	DHGE_v380_chr_olympics_1964 = {
		icon = generic_political_discourse
		available = { date > 1964.10.1 }
		visible = { is_ai = no }
		fire_only_once = yes
		cost = 0
		ai_will_do = { factor = 0 }
		complete_effect = { add_stability = 0.03 add_political_power = 30 }
	}
	DHGE_v380_chr_city_memorial = {
		icon = generic_political_discourse
		available = { date > 1945.5.1 }
		visible = { is_ai = no }
		fire_only_once = yes
		cost = 0
		ai_will_do = { factor = 0 }
		complete_effect = { add_stability = 0.03 add_war_support = 0.02 }
	}
	DHGE_v380_chr_review_1945 = {
		icon = generic_political_discourse
		available = { date > 1945.1.1 }
		visible = { is_ai = no }
		fire_only_once = yes
		cost = 0
		ai_will_do = { factor = 0 }
		complete_effect = { country_event = { id = DHGE_v380_reg.101 } }
	}
	DHGE_v380_chr_review_1965 = {
		icon = generic_political_discourse
		available = { date > 1964.1.1 }
		visible = { is_ai = no }
		fire_only_once = yes
		cost = 0
		ai_will_do = { factor = 0 }
		complete_effect = { country_event = { id = DHGE_v380_reg.102 } }
	}
}
""",
    "arc": r"""# Darkest Hour: Shattered Dawn (v4.0.0) — Documentary Archive Entries (ZERO positive buffs)
DHGE_v400_archives_cat = {
	DHGE_v400_dec_read_civilian_record = {
		icon = generic_political_discourse
		available = { date > 1944.1.1 }
		visible = { is_ai = no NOT = { has_global_flag = DHGE_v400_doc_occupation_logged } }
		fire_only_once = yes
		cost = 0
		ai_will_do = { factor = 0 }
		complete_effect = { country_event = { id = DHGE_v400_doc.1 } }
	}
	DHGE_v400_dec_convene_nuremberg = {
		icon = generic_political_discourse
		available = { date > 1945.10.1 NOT = { GER = { has_government = fascist controls_state = 1057 } } }
		visible = { is_ai = no NOT = { has_global_flag = DHGE_v400_doc_nuremberg_done } NOT = { has_global_flag = DHGE_v630_1950_bookmark_active } }
		fire_only_once = yes
		cost = 0
		ai_will_do = { factor = 0 }
		complete_effect = { country_event = { id = DHGE_v400_doc.2 } }
	}
	DHGE_v400_dec_convene_tokyo = {
		icon = generic_political_discourse
		available = { date > 1946.4.1 NOT = { JAP = { has_government = fascist controls_state = 613 } } }
		visible = { is_ai = no NOT = { has_global_flag = DHGE_v400_doc_tokyo_done } NOT = { has_global_flag = DHGE_v630_1950_bookmark_active } }
		fire_only_once = yes
		cost = 0
		ai_will_do = { factor = 0 }
		complete_effect = { country_event = { id = DHGE_v400_doc.3 } }
	}
	DHGE_v400_dec_geneva_record = {
		icon = generic_political_discourse
		available = { date > 1948.12.1 }
		visible = { is_ai = no NOT = { has_global_flag = DHGE_v400_doc_geneva_done } NOT = { has_global_flag = DHGE_v630_1950_bookmark_active } }
		fire_only_once = yes
		cost = 0
		ai_will_do = { factor = 0 }
		complete_effect = { country_event = { id = DHGE_v400_doc.4 } }
	}
}
""",
}
ORIGINAL_ARCHIVES_CATEGORY_VISIBLE = (
    "NOT = { has_game_rule = { rule = DHGE_rule_historical_archives option = DISABLED } }",
    "date > 1944.1.1",
)


# ------------------------------------------------------------------ helpers
def read(rel: str) -> str:
    raw = (MOD / rel).read_bytes()
    return (raw[3:] if raw.startswith(b"\xef\xbb\xbf") else raw).decode("utf-8")


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def _braced(text: str, start: int) -> str | None:
    depth = 0
    for j in range(start, len(text)):
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
            if depth == 0:
                return text[start + 1:j]
    return None


def block(text: str, key: str) -> str | None:
    """Body of the first line-anchored `key = { ... }` (brace-matched)."""
    m = re.search(rf"(?m)^\s*{re.escape(key)}\s*=\s*\{{", text)
    return _braced(text, m.end() - 1) if m else None


def inner(text: str, key: str) -> str:
    """Body of the first `key = { ... }` anywhere in text, or ''."""
    m = re.search(rf"\b{re.escape(key)}\s*=\s*\{{", text)
    return (_braced(text, m.end() - 1) or "") if m else ""


def statements(body: str) -> list[str]:
    """Top-level statements of a block body, whitespace-normalised."""
    out, depth, cur = [], 0, []
    toks = re.findall(r"\{|\}|[<>]|=|[^\s{}<>=]+", body)
    i = 0
    while i < len(toks):
        tok = toks[i]
        cur.append(tok)
        if tok == "{":
            depth += 1
        elif tok == "}":
            depth -= 1
        nxt = toks[i + 1] if i + 1 < len(toks) else None
        if depth == 0 and tok not in ("=", "<", ">") and nxt not in ("=", "<", ">") and len(cur) > 1:
            out.append(" ".join(cur))
            cur = []
        i += 1
    if cur:
        out.append(" ".join(cur))
    return out


def gui_windows(gui_text: str) -> dict[str, dict]:
    """Top-level containerWindowType name -> {'elements': every element name inside, 'kinds': name -> widget type}."""
    out = {}
    for top in parse_text(gui_text):
        if (top.key or "").lower() != "guitypes":
            continue
        for c in children_of(top):
            if (c.key or "").lower() != "containerwindowtype" or not isinstance(c.value, list):
                continue
            nm = strip_quotes(first_scalar(children_of(c), "name") or "")
            elems = {strip_quotes(x.value) for x in walk_nodes(children_of(c)) if x.key == "name" and isinstance(x.value, str)}
            kinds = {strip_quotes(first_scalar(children_of(x), "name") or ""): (x.key or "").lower()
                     for x in walk_nodes(children_of(c)) if isinstance(x.value, list)}
            out[nm] = {"elements": elems, "kinds": kinds}
    return out


def sgui_blocks(sgui_text: str) -> dict[str, dict]:
    out = {}
    for top in parse_text(sgui_text):
        if top.key != "scripted_gui":
            continue
        for g in children_of(top):
            if isinstance(g.value, list):
                out[g.key] = {c.key: c for c in g.value if c.key}
    return out


def flat(node) -> str:
    """A parsed block flattened back to one normalised line (enough for substring checks)."""
    parts = []
    for c in children_of(node) if isinstance(node.value, list) else []:
        op = getattr(c, "op", None) or "="
        if isinstance(c.value, list):
            parts.append(f"{c.key} {op} {{ {flat(c)} }}" if c.key else f"{{ {flat(c)} }}")
        elif c.key:
            parts.append(f"{c.key} {op} {c.value}")
        else:
            parts.append(str(c.value))
    return norm(" ".join(parts))


def kids_map(kids: dict, blk: str) -> dict[str, str]:
    return {e.key: flat(e) for e in children_of(kids[blk]) if e.key} if blk in kids else {}


def load_loc(rel: str) -> dict[str, str]:
    return {m.group(1): m.group(2) for ln in read(rel).splitlines() if (m := LOC_LINE_RE.match(ln))}


# ------------------------------------------------------------------ scanners
def sgui_window_problems(sgui_text: str, gui_text: str) -> list[str]:
    """(a) every window_name is a top-level .gui window; tab pages hang off the hub, share its dirty and check
    is_ai / hub_open / hub_tab; every GUI has ai_enabled = { always = no }; every _click bumps the hub dirty;
    every _click/_visible key names an element of its window; no dynamic lists."""
    wins = gui_windows(gui_text)
    out = []
    for key, kids in sgui_blocks(sgui_text).items():
        wn = strip_quotes(str(kids["window_name"].value)) if "window_name" in kids else None
        if not wn or wn not in wins:
            out.append(f"{key}: window {wn} not in .gui")
        if "dirty" not in kids or strip_quotes(str(kids["dirty"].value)) != HUB_DIRTY:
            out.append(f"{key}: dirty is not {HUB_DIRTY}")
        ai = children_of(kids["ai_enabled"]) if "ai_enabled" in kids else []
        if not (len(ai) == 1 and ai[0].key == "always" and strip_quotes(str(ai[0].value)) == "no"):
            out.append(f"{key}: ai_enabled is not always = no")
        if "parent_window_name" in kids:
            if strip_quotes(str(kids["parent_window_name"].value)) != HUB_WINDOW:
                out.append(f"{key}: parent_window_name is not {HUB_WINDOW}")
            vis = flat(kids["visible"]) if "visible" in kids else ""
            if "is_ai = no" not in vis or "DHGE_v680_hub_open = 1" not in vis or "DHGE_v680_hub_tab =" not in vis:
                out.append(f"{key}: tab page visible must check is_ai, hub_open and hub_tab")
        elif "parent_window_token" not in kids and wn != HUB_WINDOW:
            out.append(f"{key}: neither a tab page, the hub, nor a top-bar entry")
        if "dynamic_lists" in kids:
            out.append(f"{key}: dynamic list in a SHELL page")
        for name, body in kids_map(kids, "effects").items():
            if name.endswith("_click") and f"add_to_variable = {{ {HUB_DIRTY} = 1 }}" not in body:
                out.append(f"{key}: {name} does not add to {HUB_DIRTY}")
        if wn in wins:
            elems = wins[wn]["elements"]
            for blk in ("effects", "triggers"):
                for name in kids_map(kids, blk):
                    base = next((name[: -len(s)] for s in ("_click_enabled", "_click", "_visible") if name.endswith(s)), None)
                    if base is not None and base not in elems:
                        out.append(f"{key}: {name} names no element of {wn}")
    return out


def container_visible_problems(sgui_text: str, gui_text: str) -> list[str]:
    """(spec 8.2) no `_visible` trigger may target a containerWindowType: the engine ignores it."""
    containers = {n for w in gui_windows(gui_text).values() for n, k in w["kinds"].items() if k == "containerwindowtype"}
    containers |= set(gui_windows(gui_text))
    out = []
    for key, kids in sgui_blocks(sgui_text).items():
        for name in kids_map(kids, "triggers"):
            if name.endswith("_visible") and name[: -len("_visible")] in containers:
                out.append(f"{key}: {name} targets a containerWindowType")
    return out


def defined_sprites(roots: list[Path]) -> set[str]:
    names: set[str] = set()
    rx = re.compile(r'(?i)\bname\s*=\s*"?(GFX_[A-Za-z0-9_]+)"?')
    for root in roots:
        d = root / "interface"
        if d.is_dir():
            for fp in d.rglob("*.gfx"):
                names.update(rx.findall(fp.read_text(encoding="utf-8-sig", errors="replace")))
    return names


def undefined_sprites(gui_text: str, defined: set[str]) -> list[str]:
    """(b) every spriteType / quadTextureSprite in the .gui is defined in a mod, DH or vanilla .gfx."""
    return sorted({s for s in SPRITE_REF_RE.findall(gui_text) if s not in defined})


def loc_problems(keys: set[str], cn: dict[str, str], en: dict[str, str]) -> list[str]:
    """(c) every key in both languages, interface style (line <= 30, <= 3 lines), English rules, banned words,
    and the same number of lines in both languages."""
    out = []
    for k in sorted(keys):
        if k not in cn:
            out.append(f"{k}: missing simp_chinese")
        if k not in en:
            out.append(f"{k}: missing english")
        if k in cn and style is not None:
            out += [f"{k}: {v}" for v in style.style_violations(cn[k], "界面")]
        if k in en and style is not None:
            out += [f"{k}: en {v}" for v in style.english_violations(en[k], "界面")]
        for lang, d in (("cn", cn), ("en", en)):
            if k in d and BANNED_PUBLIC_RE.search(d[k]):
                out.append(f"{k}: {lang} banned word {BANNED_PUBLIC_RE.search(d[k]).group(0)}")
            if k in d and re.search(r"\bv\d+\.\d", d[k]):
                out.append(f"{k}: {lang} version number")
        if k in cn and k in en and cn[k].count("\\n") != en[k].count("\\n"):
            out.append(f"{k}: Chinese and English line counts differ")
    return out


def loc_file_problems(raw: bytes) -> list[str]:
    out = []
    if not raw.startswith(b"\xef\xbb\xbf"):
        out.append("no UTF-8 BOM")
    if b"\r\n" in raw:
        out.append("CRLF line endings")
    return out


def decision_blocks(text: str) -> dict[str, str]:
    """Decision name -> body for every decision of every category block in a decisions file."""
    out = {}
    for cat in re.finditer(r"(?m)^(\w+)\s*=\s*\{", text):
        body = _braced(text, cat.end() - 1) or ""
        for d in re.finditer(r"(?m)^\t(\w+)\s*=\s*\{", body):
            out[d.group(1)] = _braced(body, d.end() - 1) or ""
    return out


ARC_IDS = {
    "DHGE_v400_dec_read_civilian_record": "civilian", "DHGE_v400_dec_convene_nuremberg": "nuremberg",
    "DHGE_v400_dec_convene_tokyo": "tokyo", "DHGE_v400_dec_geneva_record": "geneva",
}


# v6.3.0: the Olympics / World's Fair entries no longer hand out free PP or money; each fires a choice event
# (tools/test_v630_games.py covers the events themselves).
V630_GAMES_EVENTS = {
    "DHGE_v380_chr_olympics_1936": "DHGE_v630_games.1", "DHGE_v380_chr_worldfair_1939": "DHGE_v630_games.2",
    "DHGE_v380_chr_olympics_1948": "DHGE_v630_games.3", "DHGE_v380_chr_olympics_1952": "DHGE_v630_games.4",
    "DHGE_v380_chr_olympics_1956": "DHGE_v630_games.5", "DHGE_v380_chr_worldfair_1958": "DHGE_v630_games.6",
    "DHGE_v380_chr_olympics_1960": "DHGE_v630_games.7", "DHGE_v380_chr_olympics_1964": "DHGE_v630_games.8",
}


def hub_base(name: str, kind: str) -> str:
    x = name.split("_", 3)[3] if kind == "chr" else ARC_IDS.get(name, name)
    return f"DHGE_v680_hub_{kind}_{x}"


def removal_problems(original: str, kind: str, live_decisions: str, triggers: str, effects: str,
                     redesigned: dict[str, str] | None = None) -> list[str]:
    """(d) a decision moved to the Library tab was player-only (visible is_ai = no, ai_will_do factor 0), so deleting
    it changes nothing for the AI; it is gone from the decision files; its visible/available live on in the hub
    triggers, its complete_effect in the hub effect, and fire_only_once in a _done country flag.
    Entries in `redesigned` (decision -> event id) replaced their free reward with a choice event on purpose; for
    those the hub effect must fire that event instead of carrying the old complete_effect."""
    out = []
    for name, body in decision_blocks(original).items():
        base = hub_base(name, kind)
        vis = statements(inner(body, "visible"))
        if "is_ai = no" not in vis:
            out.append(f"{name}: was visible to the AI, so it cannot simply be removed")
        if norm(inner(body, "ai_will_do")) != "factor = 0":
            out.append(f"{name}: the AI weighted it, so it cannot simply be removed")
        if re.search(rf"(?m)^\s*{re.escape(name)}\s*=\s*\{{", live_decisions):
            out.append(f"{name}: still a decision")
        shown, full = norm(block(triggers, f"{base}_shown_trigger") or ""), norm(block(triggers, f"{base}_trigger") or "")
        if not shown or not full:
            out.append(f"{name}: no {base}_shown_trigger / _trigger")
            continue
        for s in vis:
            if s != "is_ai = no" and s not in shown:
                out.append(f"{name}: visible condition '{s}' missing from {base}_shown_trigger")
        for s in statements(inner(body, "available")):
            if s not in full:
                out.append(f"{name}: available condition '{s}' missing from {base}_trigger")
        if f"{base}_shown_trigger = yes" not in full:
            out.append(f"{name}: {base}_trigger does not include the shown trigger")
        eff = norm(block(effects, f"{base}_effect") or "")
        if name in (redesigned or {}):
            if f"country_event = {{ id = {redesigned[name]} }}" not in eff:
                out.append(f"{name}: {base}_effect does not fire its v6.3.0 choice event {redesigned[name]}")
        else:
            for s in statements(inner(body, "complete_effect")):
                if s not in eff:
                    out.append(f"{name}: effect '{s}' missing from {base}_effect")
        if "fire_only_once = yes" in norm(body):
            if f"set_country_flag = {base}_done" not in eff or f"NOT = {{ has_country_flag = {base}_done }}" not in shown:
                out.append(f"{name}: fire_only_once not carried by {base}_done")
        if kind == "arc":
            section = norm(block(triggers, "DHGE_v680_hub_arc_section_trigger") or "")
            for s in ORIGINAL_ARCHIVES_CATEGORY_VISIBLE:
                if s not in section or "DHGE_v680_hub_arc_section_trigger = yes" not in shown:
                    out.append(f"{name}: category condition '{s}' lost")
    return out


def button_problems(original: str, kind: str, sgui_text: str, gui_text: str) -> list[str]:
    """(e) every moved decision has a Library-tab button whose click re-checks the trigger before calling the
    effect, and whose _visible / _click_enabled use the shown / full trigger."""
    docs = sgui_blocks(sgui_text).get("DHGE_v680_hub_docs_tab_gui")
    if docs is None:
        return ["no Library tab scripted GUI"]
    elems = gui_windows(gui_text).get("DHGE_v680_docs_tab_window", {}).get("elements", set())
    eff, trg = kids_map(docs, "effects"), kids_map(docs, "triggers")
    out = []
    for name in decision_blocks(original):
        base = hub_base(name, kind)
        btn = f"{base}_btn"
        if btn not in elems:
            out.append(f"{name}: no button {btn} in the Library tab")
        click = eff.get(f"{btn}_click", "")
        if f"limit = {{ {base}_trigger = yes }} {base}_effect = yes" not in click:
            out.append(f"{name}: {btn}_click does not guard and call {base}_effect")
        if trg.get(f"{btn}_visible") != f"{base}_shown_trigger = yes":
            out.append(f"{name}: {btn}_visible is not {base}_shown_trigger")
        if trg.get(f"{btn}_click_enabled") != f"{base}_trigger = yes":
            out.append(f"{name}: {btn}_click_enabled is not {base}_trigger")
    return out


def vanilla_named(files: list[str], vanilla_names: set[str]) -> list[str]:
    """(f) no lane interface file may carry the name of a vanilla interface file."""
    return sorted(f for f in files if f.lower() in vanilla_names)


def vanilla_interface_names() -> set[str]:
    d = Path(DEFAULT_GAME_DIR) / "interface"
    return {p.name.lower() for p in d.rglob("*") if p.suffix.lower() in (".gui", ".gfx")} if d.is_dir() else set()


def buttons_without_tooltip(gui_text: str) -> list[str]:
    """Every buttonType carries a pdx_tooltip (house rule, test_tools test_v400_all_dhge_gui_buttons_have_tooltips)."""
    out = []
    for m in re.finditer(r"buttonType\s*=\s*\{", gui_text):
        body = _braced(gui_text, m.end() - 1) or ""
        nm = re.search(r'name\s*=\s*"([^"]+)"', body)
        if nm and "pdx_tooltip" not in body:
            out.append(nm.group(1))
    return out


def topbar_problems(sgui_texts: dict[str, str], gui_text: str) -> list[str]:
    """None of the old DHGE top-bar entries keeps a scripted GUI; the hub entry sits in the old Dashboard slot."""
    out = []
    for rel, txt in sgui_texts.items():
        for kids in sgui_blocks(txt).values():
            wn = strip_quotes(str(kids["window_name"].value)) if "window_name" in kids else ""
            if "parent_window_token" in kids and wn in REMOVED_TOPBAR_WINDOWS:
                out.append(f"{rel}: {wn} still has a top-bar scripted GUI")
    m = re.search(r'name = "DHGE_v680_hub_topbar_entry"\s*position = \{ x = (\d+) y = (\d+) \}\s*'
                  r'size = \{ width = (\d+) height = (\d+) \}', gui_text)
    if not m or tuple(map(int, m.groups())) != (806, 122, 94, 31):
        out.append("hub entry is not at (806,122) 94x31")
    return out


# ------------------------------------------------------------------ fixtures
GOOD_GUI = """guiTypes = {
	containerWindowType = { name = "DHGE_v680_hub_window" size = { width = 760 height = 600 }
		buttonType = { name = "DHGE_v680_hub_close_btn" spriteType = "GFX_closebutton" } }
	containerWindowType = { name = "DHGE_v680_docs_tab_window"
		buttonType = { name = "DHGE_v680_hub_chr_x_btn" quadTextureSprite = "GFX_DHGE_d_cabinet_btn" }
		containerWindowType = { name = "DHGE_v680_docs_inner" } }
}"""
GOOD_SGUI = """scripted_gui = {
	DHGE_v680_hub_gui = {
		context_type = player_context
		window_name = "DHGE_v680_hub_window"
		dirty = DHGE_v680_hub_dirty
		visible = { is_ai = no check_variable = { DHGE_v680_hub_open = 1 } }
		effects = { DHGE_v680_hub_close_btn_click = { set_variable = { DHGE_v680_hub_open = 0 } add_to_variable = { DHGE_v680_hub_dirty = 1 } } }
		ai_enabled = { always = no }
	}
	DHGE_v680_hub_docs_tab_gui = {
		context_type = player_context
		window_name = "DHGE_v680_docs_tab_window"
		parent_window_name = "DHGE_v680_hub_window"
		dirty = DHGE_v680_hub_dirty
		visible = { is_ai = no check_variable = { DHGE_v680_hub_open = 1 } check_variable = { DHGE_v680_hub_tab = 6 } }
		effects = {
			DHGE_v680_hub_chr_x_btn_click = {
				if = { limit = { DHGE_v680_hub_chr_x_trigger = yes } DHGE_v680_hub_chr_x_effect = yes }
				add_to_variable = { DHGE_v680_hub_dirty = 1 }
			}
		}
		triggers = {
			DHGE_v680_hub_chr_x_btn_visible = { DHGE_v680_hub_chr_x_shown_trigger = yes }
			DHGE_v680_hub_chr_x_btn_click_enabled = { DHGE_v680_hub_chr_x_trigger = yes }
		}
		ai_enabled = { always = no }
	}
}"""
GOOD_ORIGINAL = """DHGE_v380_chronicle_cat = {
	DHGE_v380_chr_x = {
		available = { date > 1936.8.1 }
		visible = { is_ai = no }
		fire_only_once = yes
		cost = 0
		ai_will_do = { factor = 0 }
		complete_effect = { add_stability = 0.02 add_political_power = 20 }
	}
}"""
GOOD_TRIGGERS = """DHGE_v680_hub_chr_x_shown_trigger = {
	NOT = { has_country_flag = DHGE_v680_hub_chr_x_done }
}
DHGE_v680_hub_chr_x_trigger = {
	DHGE_v680_hub_chr_x_shown_trigger = yes
	date > 1936.8.1
}"""
GOOD_EFFECTS = """DHGE_v680_hub_chr_x_effect = {
	set_country_flag = DHGE_v680_hub_chr_x_done
	add_stability = 0.02
	add_political_power = 20
}"""


class ShellScannerFixtures(unittest.TestCase):
    def test_sgui_window_scanner(self):
        self.assertEqual(sgui_window_problems(GOOD_SGUI, GOOD_GUI), [])
        for bad in (
            GOOD_SGUI.replace('window_name = "DHGE_v680_docs_tab_window"', 'window_name = "DHGE_v680_nowhere"'),
            GOOD_SGUI.replace('parent_window_name = "DHGE_v680_hub_window"', 'parent_window_name = "DHGE_auto_hub_window"'),
            GOOD_SGUI.replace("}\n\t\t\t\tadd_to_variable = { DHGE_v680_hub_dirty = 1 }", "}"),
            GOOD_SGUI.replace("ai_enabled = { always = no }", "ai_enabled = { always = yes }", 1),
            GOOD_SGUI.replace("check_variable = { DHGE_v680_hub_tab = 6 }", ""),
            GOOD_SGUI.replace("dirty = DHGE_v680_hub_dirty\n\t\tvisible = { is_ai = no check_variable = { DHGE_v680_hub_open = 1 } check",
                              "dirty = DHGE_other_dirty\n\t\tvisible = { is_ai = no check_variable = { DHGE_v680_hub_open = 1 } check"),
            GOOD_SGUI.replace("DHGE_v680_hub_chr_x_btn_visible", "DHGE_v680_hub_chr_y_btn_visible"),
        ):
            self.assertTrue(sgui_window_problems(bad, GOOD_GUI), bad)

    def test_container_visible_scanner(self):
        self.assertEqual(container_visible_problems(GOOD_SGUI, GOOD_GUI), [])
        bad = GOOD_SGUI.replace("DHGE_v680_hub_chr_x_btn_visible", "DHGE_v680_docs_inner_visible")
        self.assertTrue(container_visible_problems(bad, GOOD_GUI))

    def test_sprite_scanner(self):
        self.assertEqual(undefined_sprites(GOOD_GUI, {"GFX_closebutton", "GFX_DHGE_d_cabinet_btn"}), [])
        self.assertEqual(undefined_sprites(GOOD_GUI, {"GFX_closebutton"}), ["GFX_DHGE_d_cabinet_btn"])

    def test_loc_scanner(self):
        cn = {"K": "关闭「破碎黎明」。", "K_TT": "打开总览。\\n稳定度+2%。"}
        en = {"K": 'Close the \\"Dashboard\\".', "K_TT": "Open the overview.\\nStability +2%."}
        self.assertEqual(loc_problems({"K", "K_TT"}, cn, en), [])
        self.assertTrue(loc_problems({"K", "K_MISSING"}, cn, en))
        self.assertTrue(loc_problems({"K"}, {"K": "一键打开全部439国的v6.2.0面板"}, en))
        self.assertTrue(loc_problems({"K_TT"}, cn, {"K_TT": "Open the overview."}))  # line counts differ
        self.assertEqual(loc_file_problems(b"\xef\xbb\xbfl_english:\n"), [])
        self.assertEqual(loc_file_problems(b"l_english:\r\n"), ["no UTF-8 BOM", "CRLF line endings"])

    def test_removal_scanner(self):
        self.assertEqual(removal_problems(GOOD_ORIGINAL, "chr", "", GOOD_TRIGGERS, GOOD_EFFECTS), [])
        for args in (
            ("\tDHGE_v380_chr_x = {\n", GOOD_TRIGGERS, GOOD_EFFECTS),
            ("", GOOD_TRIGGERS.replace("date > 1936.8.1", ""), GOOD_EFFECTS),
            ("", GOOD_TRIGGERS, GOOD_EFFECTS.replace("add_political_power = 20", "")),
            ("", GOOD_TRIGGERS, GOOD_EFFECTS.replace("set_country_flag = DHGE_v680_hub_chr_x_done", "")),
            ("", GOOD_TRIGGERS.replace("NOT = { has_country_flag = DHGE_v680_hub_chr_x_done }", ""), GOOD_EFFECTS),
        ):
            self.assertTrue(removal_problems(GOOD_ORIGINAL, "chr", *args), args)
        ai_used = GOOD_ORIGINAL.replace("visible = { is_ai = no }", "visible = { always = yes }")
        self.assertTrue(removal_problems(ai_used, "chr", "", GOOD_TRIGGERS, GOOD_EFFECTS))
        ai_weighted = GOOD_ORIGINAL.replace("ai_will_do = { factor = 0 }", "ai_will_do = { factor = 5 }")
        self.assertTrue(removal_problems(ai_weighted, "chr", "", GOOD_TRIGGERS, GOOD_EFFECTS))

    def test_button_scanner(self):
        self.assertEqual(button_problems(GOOD_ORIGINAL, "chr", GOOD_SGUI, GOOD_GUI), [])
        for sgui, gui in (
            (GOOD_SGUI, GOOD_GUI.replace("DHGE_v680_hub_chr_x_btn", "other_btn")),
            (GOOD_SGUI.replace("limit = { DHGE_v680_hub_chr_x_trigger = yes }", "limit = { always = yes }"), GOOD_GUI),
            (GOOD_SGUI.replace("_btn_click_enabled = { DHGE_v680_hub_chr_x_trigger", "_btn_click_enabled = { DHGE_v680_hub_chr_x_shown_trigger"), GOOD_GUI),
            (GOOD_SGUI.replace("_btn_visible = { DHGE_v680_hub_chr_x_shown_trigger", "_btn_visible = { always"), GOOD_GUI),
        ):
            self.assertTrue(button_problems(GOOD_ORIGINAL, "chr", sgui, gui))

    def test_vanilla_name_scanner(self):
        self.assertEqual(vanilla_named(["DHGE_v680_hub.gui"], {"topbar.gui", "popupwindow.gui"}), [])
        self.assertEqual(vanilla_named(["TopBar.gui", "DHGE_v680_hub.gui"], {"topbar.gui"}), ["TopBar.gui"])

    def test_tooltip_scanner(self):
        good = 'buttonType = { name = "a_btn" pdx_tooltip = "A_TT" }'
        self.assertEqual(buttons_without_tooltip(good), [])
        self.assertEqual(buttons_without_tooltip(good + ' buttonType = { name = "b_btn" }'), ["b_btn"])

    def test_topbar_scanner(self):
        gui = 'name = "DHGE_v680_hub_topbar_entry"\n\t\tposition = { x = 806 y = 122 }\n\t\tsize = { width = 94 height = 31 }'
        self.assertEqual(topbar_problems({}, gui), [])
        self.assertTrue(topbar_problems({}, gui.replace("x = 806", "x = 903")))
        old = 'scripted_gui = { DHGE_x = { window_name = "DHGE_redux_topbar_entry" parent_window_token = top_bar } }'
        self.assertTrue(topbar_problems({"a.txt": old}, gui))

    def test_statement_splitter(self):
        self.assertEqual(statements(" is_ai = no NOT = { has_global_flag = A } date > 1944.1.1 "),
                         ["is_ai = no", "NOT = { has_global_flag = A }", "date > 1944.1.1"])
        self.assertEqual(statements("country_event = { id = X.1 }"), ["country_event = { id = X.1 }"])


class ShellLiveTree(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sgui = read(SGUI_REL)
        cls.gui = read(GUI_REL)
        cls.eff = read(EFF_REL)
        cls.trg = read(TRG_REL)
        cls.cn = load_loc(LOC_CN_REL)
        cls.en = load_loc(LOC_EN_REL)
        cls.all_cn, cls.all_en = {}, {}
        for lang, d in (("simp_chinese", cls.all_cn), ("english", cls.all_en)):
            for fp in sorted((MOD / "localisation" / lang).rglob("*.yml")):
                for ln in fp.read_text(encoding="utf-8-sig", errors="replace").splitlines():
                    m = LOC_LINE_RE.match(ln)
                    if m:
                        d[m.group(1)] = m.group(2)
        cls.decisions = "\n".join(p.read_text(encoding="utf-8-sig", errors="replace")
                                  for p in (MOD / "common" / "decisions").rglob("*.txt"))

    def test_a_windows_exist_and_tab_pages_follow_the_contract(self):
        self.assertEqual(sgui_window_problems(self.sgui, self.gui), [])
        blocks = sgui_blocks(self.sgui)
        self.assertEqual(set(blocks), {"DHGE_v680_hub_topbar_gui", "DHGE_v680_hub_gui", "DHGE_v680_hub_auto_tab_gui",
                                       "DHGE_v680_hub_docs_tab_gui"})
        tabs = {strip_quotes(str(k["window_name"].value)): flat(k["visible"]) for k in blocks.values() if "parent_window_name" in k}
        self.assertEqual(set(tabs), {"DHGE_v680_auto_tab_window", "DHGE_v680_docs_tab_window"})
        self.assertIn("DHGE_v680_hub_tab = 5", tabs["DHGE_v680_auto_tab_window"])
        self.assertIn("DHGE_v680_hub_tab = 6", tabs["DHGE_v680_docs_tab_window"])
        for w in tabs:
            self.assertRegex(self.gui, rf'name = "{w}"\s*position = \{{ x = 16 y = 96 \}}\s*size = \{{ width = 728 height = 488 \}}', w)
        self.assertRegex(self.gui, r'name = "DHGE_v680_hub_window"\s*position = \{ x = 0 y = 0 \}\s*size = \{ width = 760 height = 600 \}')
        top = blocks["DHGE_v680_hub_topbar_gui"]
        self.assertEqual(strip_quotes(str(top["parent_window_token"].value)), "top_bar")
        self.assertEqual(flat(top["visible"]), "is_ai = no")

    def test_a_tab_buttons_and_highlights(self):
        hub = sgui_blocks(self.sgui)["DHGE_v680_hub_gui"]
        eff, trg = kids_map(hub, "effects"), kids_map(hub, "triggers")
        for n in range(1, 7):
            self.assertIn(f"set_variable = {{ DHGE_v680_hub_tab = {n} }} DHGE_v680_hub_enter_tab_effect = yes",
                          eff[f"DHGE_v680_hub_tab{n}_btn_click"])
            self.assertEqual(trg[f"DHGE_v680_hub_tab{n}_hl_visible"], f"check_variable = {{ DHGE_v680_hub_tab = {n} }}")
            self.assertRegex(self.gui, rf'name = "DHGE_v680_hub_tab{n}_btn"\s*position = \{{ x = {16 + (n - 1) * 121} y = 56 \}}')

    def test_a_every_button_has_a_tooltip(self):
        self.assertEqual(buttons_without_tooltip(self.gui), [])

    def test_a_containers_have_no_visible_trigger(self):
        self.assertEqual(container_visible_problems(self.sgui, self.gui), [])

    def test_a_scripted_refs_defined(self):
        defined = set(re.findall(r"(?m)^(DHGE_v680_hub_\w+)\s*=\s*\{", self.eff + "\n" + self.trg))
        called = set(re.findall(r"\b(DHGE_v680_hub_\w+_(?:effect|trigger))\s*=\s*yes", self.sgui + self.eff + self.trg))
        self.assertEqual(sorted(called - defined), [])
        others = set(re.findall(r"\b(DHGE_\w+_(?:effect|trigger)|DHGE_v260_almanac_refresh_active_tab)\s*=\s*yes", self.eff)) - defined
        tree = "\n".join(p.read_text(encoding="utf-8-sig", errors="replace")
                         for sub in ("scripted_effects", "scripted_triggers") for p in (MOD / "common" / sub).glob("*.txt"))
        for name in sorted(others):
            self.assertRegex(tree, rf"(?m)^{re.escape(name)}\s*=\s*\{{", name)
        for eid in ("DHGE_v380_reg.101", "DHGE_v380_reg.102", "DHGE_v400_doc.1", "DHGE_v400_doc.2", "DHGE_v400_doc.3", "DHGE_v400_doc.4"):
            self.assertIn(f"id = {eid}", self.eff)
            events = "\n".join(p.read_text(encoding="utf-8-sig", errors="replace") for p in (MOD / "events").glob("DHGE_v[34]*.txt"))
            self.assertRegex(events, rf"(?m)^\s*id = {re.escape(eid)}\s*$", eid)

    def test_a_no_other_lane_effects_called(self):
        # Integration wired one cross-lane call: entering tab 3 rebuilds the subjects list. Nothing else may leak in.
        wired = "DHGE_v680_pup_open_effect = yes"
        self.assertEqual(self.eff.count(wired), 1)
        for lane in ("DHGE_v680_pol_", "DHGE_v680_fin_", "DHGE_v680_pup_", "DHGE_v680_cw_"):
            self.assertNotIn(lane, self.sgui + self.eff.replace(wired, "") + self.trg, lane)

    @skip_unless_assets(game=True)
    def test_b_sprites_defined(self):
        defined = defined_sprites([Path(DEFAULT_GAME_DIR), Path(DEFAULT_DH_DIR), MOD])
        self.assertIn("GFX_closebutton", defined, "vanilla .gfx not found; set STEAM_LIBRARY_DIR")
        self.assertEqual(undefined_sprites(self.gui, defined), [])

    def test_c_loc_keys_both_languages_and_style(self):
        used = set(LOC_REF_RE.findall(self.gui))
        self.assertGreater(len(used), 40)
        self.assertEqual(sorted(k for k in used if k not in self.all_cn or k not in self.all_en), [])
        self.assertEqual(sorted(self.cn), sorted(self.en), "hub loc files must hold the same keys")
        self.assertEqual(loc_problems(set(self.cn), self.cn, self.en), [])
        self.assertEqual(loc_problems({"DHGE_AUTO_OPEN_BTN_TT", "DHGE_HUB_OPEN_EXT_TT", "DHGE_AHEXT_TAB8_TT"},
                                      self.all_cn, self.all_en), [])
        for rel in (LOC_CN_REL, LOC_EN_REL):
            self.assertEqual(loc_file_problems((MOD / rel).read_bytes()), [], rel)
        self.assertEqual(self.cn["DHGE_V680_HUB_BTN"], "破碎黎明")
        self.assertEqual(self.en["DHGE_V680_HUB_BTN"], "Dashboard")

    def test_c_rewritten_text_names_the_real_buttons(self):
        hub, guide, auto = self.all_cn["DHGE_V680_HUB_BTN"], self.all_cn["DHGE_GUIDES_TOPBAR_BTN"], self.all_cn["DHGE_V680_HUB_TAB5"]
        for k in ("DHGE_SW_BRIEF_OTHER", "DHGE_SW_ACT2_BRIEF_OTHER", "DHGE_SW_ACT2_BRIEF_OTHER_YALTA"):
            self.assertIn(f"顶栏「{hub}」，再点「{guide}」", self.all_cn[k], k)
            self.assertNotIn("右上角", self.all_cn[k], k)
            self.assertNotIn("in the top right", self.all_en[k], k)
            self.assertIn('\\"Dashboard\\" on the top bar, then \\"? Guide\\"', self.all_en[k], k)
            if style is not None:
                self.assertEqual(style.style_violations(self.all_cn[k], "简报"), [], k)
                self.assertEqual(style.english_violations(self.all_en[k], "简报"), [], k)
        for k in ("DHGE_LOADING_TIP_21", "DHGE_LOADING_TIP_22"):
            self.assertIn(f"「{hub}」", self.all_cn[k], k)
            if style is not None:
                self.assertEqual(style.style_violations(self.all_cn[k], "介绍"), [], k)
                self.assertEqual(style.english_violations(self.all_en[k], "介绍"), [], k)
        self.assertIn(f"「{auto}」", self.all_cn["DHGE_LOADING_TIP_22"])
        self.assertIn(f"「{hub}」，再点「{guide}」", self.all_cn["DHGE_GUIDE_STATUS_PAGE"])
        for s in (1, 2):
            for n in (5, 10, 15):
                k = f"DHGE_ac_s{s}_civ{n}_desc"
                self.assertIn(f"「{hub}」的「{auto}」页", self.all_cn[k], k)
                if style is not None:
                    self.assertEqual(style.style_violations(self.all_cn[k], "决议描述"), [], k)
        stale = re.compile(r"顶栏布局|经典顶栏|菜单 \+|右上角自动化面板|topbar Auto Hub|Classic Topbar|top bar to reopen|topbar layout")
        for k, v in list(self.all_cn.items()) + list(self.all_en.items()):
            if k.startswith(("DHGE_TB_", "DHGE_TBD_")):
                continue  # labels of the unused drawer .gui, kept so that file still resolves
            self.assertIsNone(stale.search(v), k)
        for k in ("DHGE_AHEXT_TBMODE_BTN", "DHGE_AHEXT_TBMODE_TT", "DHGE_TB_MODE_COMPACT", "DHGE_TB_MODE_CLASSIC"):
            self.assertNotIn(k, self.all_cn)
            self.assertNotIn(k, self.all_en)

    def test_d_moved_decisions_were_player_only_and_are_gone(self):
        self.assertEqual(len(decision_blocks(ORIGINAL_DECISIONS["chr"])), 11)
        self.assertEqual(len(decision_blocks(ORIGINAL_DECISIONS["arc"])), 4)
        for kind, original in ORIGINAL_DECISIONS.items():
            with self.subTest(kind=kind):
                self.assertEqual(removal_problems(original, kind, self.decisions, self.trg, self.eff, V630_GAMES_EVENTS), [])
        cats = "\n".join(p.read_text(encoding="utf-8-sig") for p in (MOD / "common/decisions/categories").glob("*.txt"))
        for cat in ("DHGE_v380_chronicle_cat", "DHGE_v400_archives_cat"):
            self.assertNotRegex(cats, rf"(?m)^{cat}\s*=", cat)
            self.assertNotIn(cat, self.decisions)

    def test_e_button_for_every_moved_decision(self):
        for kind, original in ORIGINAL_DECISIONS.items():
            with self.subTest(kind=kind):
                self.assertEqual(button_problems(original, kind, self.sgui, self.gui), [])

    @skip_unless_assets(game=True)
    def test_f_no_vanilla_named_interface_file(self):
        names = vanilla_interface_names()
        self.assertIn("topbar.gui", names, "vanilla interface folder not found; set STEAM_LIBRARY_DIR")
        self.assertEqual(vanilla_named(list(LANE_INTERFACE_FILES), names), [])

    def test_f_lane_files_are_dhge_named(self):
        self.assertTrue(all(f.startswith("DHGE_") for f in LANE_INTERFACE_FILES))
        self.assertTrue(Path(GUI_REL).name.startswith("DHGE_v680_"))
        self.assertNotIn("click_to_front", re.sub(r"#[^\n]*", "", self.gui))

    def test_topbar_has_only_the_hub_entry(self):
        sguis = {p.name: p.read_text(encoding="utf-8-sig", errors="replace") for p in (MOD / "common/scripted_guis").glob("*.txt")}
        self.assertEqual(topbar_problems(sguis, self.gui), [])
        self.assertFalse((MOD / "common/scripted_guis/DHGE_v470_topbar_drawer_gui.txt").exists())
        tree = "\n".join(p.read_text(encoding="utf-8-sig", errors="replace") for p in (MOD / "common").rglob("*.txt"))
        self.assertNotIn("DHGE_tb_compact", tree)
        self.assertNotIn("DHGE_GetTopbarModeText", tree)
        self.assertNotIn("DHGE_ahext_tbmode_btn", read("interface/DHGE_v470_autohub_ext.gui"))

    def test_launchers_close_the_hub_first(self):
        for name in ("guides", "almanac", "ach", "twr", "dashboard", "auto", "ahext"):
            body = norm(block(self.eff, f"DHGE_v680_hub_open_{name}_effect") or "")
            self.assertTrue(body.startswith("set_variable = { DHGE_v680_hub_open = 0 }"), name)
            self.assertIn(f"add_to_variable = {{ {HUB_DIRTY} = 1 }}", body, name)

    def test_hub_opens_on_a_valid_tab_and_never_ticks(self):
        body = norm(block(self.eff, "DHGE_v680_hub_toggle_effect") or "")
        self.assertIn("NOT = { has_variable = DHGE_v680_hub_tab }", body)
        self.assertIn("set_variable = { DHGE_v680_hub_tab = 1 }", body)
        self.assertIn("DHGE_v680_hub_enter_tab_effect = yes", body)
        # The enter-tab hook runs only from clicks: nothing outside the hub GUI and its own effects calls it.
        callers = [p.name for p in (MOD / "common").rglob("*.txt")
                   if "DHGE_v680_hub_enter_tab_effect = yes" in p.read_text(encoding="utf-8-sig", errors="replace")]
        self.assertEqual(sorted(callers), ["DHGE_v680_hub_effects.txt", "DHGE_v680_hub_gui.txt"])

    def test_daily_pulse_refreshes_only_while_open(self):
        # Buttons share one dirty counter that only clicks bumped, so states went stale while the hub stayed open.
        events = read(EVT_REL)
        ev_raw = block(events, "country_event") or ""
        ev = norm(ev_raw)
        self.assertIn("id = DHGE_v680_hub.1", ev)
        self.assertIn("hidden = yes", ev)
        self.assertIn("is_triggered_only = yes", ev)
        self.assertNotIn("mean_time_to_happen", ev)
        imm_raw = inner(ev_raw, "immediate")
        live = norm(inner(imm_raw, "if"))
        self.assertIn("check_variable = { DHGE_v680_hub_open = 1 }", live)
        self.assertIn("is_ai = no", live)
        self.assertIn(f"add_to_variable = {{ {HUB_DIRTY} = 1 }}", live)
        self.assertIn("country_event = { id = DHGE_v680_hub.1 days = 1 }", live)
        self.assertIn("clr_country_flag = DHGE_v680_hub_pulse", norm(inner(imm_raw, "else")))
        # Opening starts at most one chain per country.
        toggle = norm(block(self.eff, "DHGE_v680_hub_toggle_effect") or "")
        self.assertIn("NOT = { has_country_flag = DHGE_v680_hub_pulse }", toggle)
        self.assertIn("set_country_flag = DHGE_v680_hub_pulse", toggle)
        self.assertEqual(toggle.count("country_event = { id = DHGE_v680_hub.1 days = 1 }"), 1)
        # Nothing else schedules the pulse, and no on_action drives it.
        schedulers = [p.relative_to(MOD).as_posix() for p in MOD.rglob("*.txt")
                      if "DHGE_v680_hub.1" in p.read_text(encoding="utf-8-sig", errors="replace")]
        self.assertEqual(sorted(schedulers), [EFF_REL, EVT_REL])

    def test_only_the_hub_close_button_takes_escape(self):
        # Esc shortcuts on always-visible windows once swallowed the pause menu; the hub window exists only while open.
        code = re.sub(r"#[^\n]*", "", self.gui)
        self.assertEqual(code.count('shortcut = "ESCAPE"'), 1)
        buttons = [_braced(code, m.end() - 1) or "" for m in re.finditer(r"\bbuttonType\s*=\s*\{", code)]
        close = norm(next((b for b in buttons if 'name = "DHGE_v680_hub_close_btn"' in b), ""))
        self.assertIn('name = "DHGE_v680_hub_close_btn"', close)
        self.assertIn('shortcut = "ESCAPE"', close)
        self.assertIn("set_variable = { DHGE_v680_hub_open = 0 }",
                      norm(block(self.sgui, "DHGE_v680_hub_close_btn_click") or ""))
        others = [p.name for p in (MOD / "interface").glob("DHGE*.gui")
                  if p.name != Path(GUI_REL).name
                  and 'shortcut = "ESCAPE"' in re.sub(r"#[^\n]*", "", p.read_text(encoding="utf-8-sig", errors="replace"))]
        # The opening film of the 1938 start is open only while its flag is set (test_v670_start1938_cg).
        self.assertEqual(others, ["DHGE_s38_cg.gui"])

    def test_script_files_keep_house_format(self):
        for rel in (SGUI_REL, GUI_REL, EFF_REL, TRG_REL, EVT_REL):
            raw = (MOD / rel).read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), rel)
            if CHECK_WORKTREE_EOL:  # a CI checkout has the line endings git gave it, not the edited ones
                self.assertEqual(raw.count(b"\n"), raw.count(b"\r\n"), rel)
            self.assertNotRegex(raw.decode("utf-8"), r"[<>]=", rel)
        self.assertIsNone(re.search(r"[一-鿿]", read(GUI_REL)))


if __name__ == "__main__":
    unittest.main()
