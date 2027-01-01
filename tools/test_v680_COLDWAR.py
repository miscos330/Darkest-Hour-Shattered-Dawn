"""Phase 3 (lane COLDWAR): the strategy hub's cold war tab, and the cold-war decisions it takes over made AI-only.

Spec: docs/反馈/战略中枢设计_20261218.md sections 2.4, 7.1, 7.6 and 8.

    python -X utf8 tools/test_v680_COLDWAR.py
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import unittest
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
MOD = PROJECT_ROOT / "mod"
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import check_mod  # noqa: E402
from _paths import DEFAULT_DH_DIR, DEFAULT_GAME_DIR  # noqa: E402
from _paths import CHECK_WORKTREE_EOL, skip_unless_assets  # noqa: E402
from pdx_parser import children_of, first_scalar, parse_text, walk_nodes  # noqa: E402

try:
    import test_v670_S as style  # noqa: E402
except ImportError:  # the style lane's linter is optional for the structural tests
    style = None

DEC = MOD / "common" / "decisions"
GUI_REL = "interface/DHGE_v680_cw.gui"
SGUI_REL = "common/scripted_guis/DHGE_v680_tab_cw_gui.txt"
EFF_REL = "common/scripted_effects/DHGE_v680_cw_effects.txt"
TRG_REL = "common/scripted_triggers/DHGE_v680_cw_triggers.txt"
LOC_REL = {lang: f"localisation/{lang}/DHGE_v680_cw_l_{lang}.yml" for lang in ("simp_chinese", "english")}
LANE_NEW_FILES = [GUI_REL, SGUI_REL, EFF_REL, TRG_REL, *LOC_REL.values()]

HUB_WINDOW = "DHGE_v680_hub_window"
HUB_DIRTY = "DHGE_v680_hub_dirty"
TAB_WINDOW = "DHGE_v680_cw_tab_window"
TAB_NUMBER = 4

# decision -> (button id, file, political power cost, added flag ("done" = once-only, "cdN" = N-day cooldown, "" = none),
#              fingerprints of the original visible, ai_will_do and complete_effect bodies, taken before the move)
MOVED: dict[str, tuple[str, str, int, str, str, str, str]] = {
    "DHGE_v290_defcon_deescalate_dec": ("defcon_down", "DHGE_v290_cw_decisions.txt", 0, "", "695559eff585bf2a", "0691470e633da780", "1790ecce26a26fdc"),
    "DHGE_v290_defcon_escalate_dec": ("defcon_up", "DHGE_v290_cw_decisions.txt", 0, "", "9e028888ffe1eab7", "4bd47aef2350b8f7", "28251cb57e3ec0ed"),
    "DHGE_v290_treaty_hotline_dec": ("t_hotline", "DHGE_v290_cw_decisions.txt", 60, "done", "4e261952ad42c4a4", "037d2e7a62ba0119", "3e7fdb7f58399462"),
    "DHGE_v290_treaty_ptbt_dec": ("t_ptbt", "DHGE_v290_cw_decisions.txt", 75, "done", "5a50e862c85f47d1", "73360d2379418ac8", "a46d0960fec961af"),
    "DHGE_v290_treaty_salt1_dec": ("t_salt1", "DHGE_v290_cw_decisions.txt", 90, "done", "905ad927f972a46a", "1f1e28a77cd597e9", "a2b4a82f190840b1"),
    "DHGE_v290_treaty_npt_dec": ("t_npt", "DHGE_v290_cw_decisions.txt", 90, "done", "23977c1e0e5fe698", "474f433b8fa67518", "ab78eb220104299d"),
    "DHGE_v290_abrogate_treaties_dec": ("abrogate", "DHGE_v290_cw_decisions.txt", 40, "cd365", "7cf2d2bd45543d9d", "08f80133415684c6", "4d35bdfd0b3ab6d3"),
    "DHGE_act2_hotline_deescalate_dec": ("hotline", "DHGE_act2_decisions.txt", 35, "", "d834dab33c12ec8a", "9bc53179b4f4d581", "86eb54d260dfdc9a"),
    "DHGE_act2_proxy_dispatch_volunteers_dec": ("volunteers", "DHGE_act2_decisions.txt", 30, "", "d834dab33c12ec8a", "c0726df2f09a9564", "752417a9f4452b0e"),
    "DHGE_act2_proxy_covert_sabotage_dec": ("sabotage", "DHGE_act2_decisions.txt", 40, "", "8188e885dc43f6c8", "8377e461f1ffab0d", "4800cc6042038278"),
    "DHGE_act2_proxy_air_support_dec": ("air", "DHGE_act2_decisions.txt", 25, "", "8188e885dc43f6c8", "8377e461f1ffab0d", "2ea1d2fa85932a0e"),
    "DHGE_v290_recall_volunteers_dec": ("recall", "DHGE_v290_cw_decisions.txt", 0, "cd30", "535adb0067daf143", "fe88daab62280dcf", "2995937b879d0cf8"),
    "DHGE_v290_decol_federation_charter_dec": ("charter", "DHGE_v290_cw_decisions.txt", 50, "done", "f785030371e118dd", "681bfa2403a69f4f", "d1929afb07ea79f3"),
    "DHGE_v340_proxy_hotspot_fund": ("hotspot_fund", "DHGE_v340_coldwar_decisions.txt", 25, "cd270", "b218da07085603ec", "7f30896196a25e83", "75f3cca66e841972"),
    "DHGE_v300_launch_marshall_plan": ("launch_marshall", "DHGE_v300_econ_decol_decisions.txt", 40, "done", "a2a4ba448f9aad7e", "5593ee2a0b92f105", "6a6c4f7cafbb961d"),
    "DHGE_v300_join_marshall_plan": ("join_marshall", "DHGE_v300_econ_decol_decisions.txt", 25, "", "712c53a52663e1af", "f54be79288f3d4f8", "8aeb1cc264d4f473"),
    "DHGE_v300_launch_comecon": ("launch_comecon", "DHGE_v300_econ_decol_decisions.txt", 40, "done", "2b4dbbd39e1653f8", "5593ee2a0b92f105", "de5d26b91841d22a"),
    "DHGE_v300_join_comecon": ("join_comecon", "DHGE_v300_econ_decol_decisions.txt", 25, "", "a3b3a19c40495995", "a1a73d4a07bb8612", "1002f74821a34363"),
    "DHGE_v300_launch_ecsc_eec": ("launch_eec", "DHGE_v300_econ_decol_decisions.txt", 50, "done", "84d2ede28faaf05f", "a0ea2128d12b8302", "44f50a634e381c00"),
    "DHGE_v300_join_ecsc_eec": ("join_eec", "DHGE_v300_econ_decol_decisions.txt", 30, "", "39f5581b58a52984", "a74e08eeb0b7528a", "10488b801cd37b3a"),
    "DHGE_v300_launch_bandung_nam": ("launch_nam", "DHGE_v300_econ_decol_decisions.txt", 35, "done", "08e5d7ccad0321f1", "a0ea2128d12b8302", "4b3683d273af9626"),
    "DHGE_v300_join_bandung_nam": ("join_nam", "DHGE_v300_econ_decol_decisions.txt", 20, "", "d67653c7ec2e759b", "f5e5431ee47831dc", "d33f31e0b04e5e7c"),
    "DHGE_v300_launch_opec": ("launch_opec", "DHGE_v300_econ_decol_decisions.txt", 40, "done", "f4e9212bbefbe167", "e8daac9f2909ae17", "afcfc70775cc92a1"),
    "DHGE_v300_join_opec": ("join_opec", "DHGE_v300_econ_decol_decisions.txt", 25, "", "09d4a77ae5ae9bde", "d1820495230b7570", "65517c62d615aacc"),
    "DHGE_v300_launch_aspac_bloc": ("launch_aspac", "DHGE_v300_econ_decol_decisions.txt", 40, "done", "a3700fdae83d3d01", "c2baa57bc794fa51", "09e75f544276621c"),
    "DHGE_v300_join_aspac_bloc": ("join_aspac", "DHGE_v300_econ_decol_decisions.txt", 25, "", "30c1fd58ee6c9d56", "a050f6e27baeec8c", "706692dc805d9939"),
    "DHGE_v300_join_sterling_area": ("join_sterling", "DHGE_v300_econ_decol_decisions.txt", 20, "", "21c7d7b695c40001", "57449745f59d370e", "409da22d93afd723"),
    "DHGE_v300_join_franc_zone": ("join_franc", "DHGE_v300_econ_decol_decisions.txt", 20, "", "00c8cdc3c9487a1b", "57449745f59d370e", "0b4beec1ed47fc18"),
    "DHGE_v300_deepen_econ_sphere": ("deepen", "DHGE_v300_econ_decol_decisions.txt", 50, "cd365", "1c5fbd8f857a1d30", "32bea2b5959450d2", "ae5957962ffffeb7"),
    "DHGE_v340_tech_bridge_1946_dec": ("tech_bridge", "DHGE_v340_coldwar_decisions.txt", 25, "done", "5dfca10bf8056162", "cbd0a604f39547f5", "67d56b127e47e849"),
    "DHGE_v340_space_race_milestone": ("space_milestone", "DHGE_v340_coldwar_decisions.txt", 40, "cd365", "187fb536055aaf02", "be3028a967ccd45b", "f00e040b831099ca"),
    "DHGE_v340_civilian_nuclear_power": ("civ_nuclear", "DHGE_v340_coldwar_decisions.txt", 50, "done", "fb3aa4e6ac4e2bae", "2845c92d56f27bff", "b59a91d4c41e7b29"),
}
# Space race decisions: AI-only, no cold-war-tab button; the ledger's space page has the player buttons.
# decision -> (visible, ai_will_do, complete_effect fingerprints, ledger button)
SPACE: dict[str, tuple[str, str, str, str]] = {
    "DHGE_v290_space_enroll_dec": ("36e3e771ef4e0df4", "227dd45cde40c104", "2cbd553deb97160c", "DHGE_cw_space_enroll_btn"),
    "DHGE_v290_space_posture_safe_dec": ("d3265a67979fd591", "08f80133415684c6", "abc410c317d7122f", "DHGE_cw_posture_safe_btn"),
    "DHGE_v290_space_posture_balanced_dec": ("f8acf53de4772e10", "08f80133415684c6", "ef693b0fe115a5cf", "DHGE_cw_posture_bal_btn"),
    "DHGE_v290_space_posture_aggressive_dec": ("a5cba30cf1b4f15b", "08f80133415684c6", "ef1bc5248abbf2fe", "DHGE_cw_posture_agg_btn"),
    "DHGE_v290_space_fund_stage_dec": ("f13b3ae43f9e3140", "0e6b3c0b50308dcd", "0cc527d1e93a50c7", "DHGE_cw_space_fund_btn"),
    "DHGE_v290_space_launch_dec": ("f13b3ae43f9e3140", "043e0fa64c3fe5e4", "a00e74acd6ade28d", "DHGE_cw_space_launch_btn"),
}
# Original available fingerprints ("" = the decision had no available block).
AVAIL: dict[str, str] = {
    "DHGE_v290_defcon_deescalate_dec": "934fd12d73493a31", "DHGE_v290_defcon_escalate_dec": "bef60af42d9d26ca",
    "DHGE_v290_treaty_hotline_dec": "2c1c7902b7bc63ec", "DHGE_v290_treaty_ptbt_dec": "5a7b942d6368c318",
    "DHGE_v290_treaty_salt1_dec": "6f253e1d2c312e47", "DHGE_v290_treaty_npt_dec": "51f1a0053b845820",
    "DHGE_v290_abrogate_treaties_dec": "7683ea0913abc423", "DHGE_act2_hotline_deescalate_dec": "e7ea6ca0ba695774",
    "DHGE_act2_proxy_dispatch_volunteers_dec": "90ee2f5844b9a7b6", "DHGE_act2_proxy_covert_sabotage_dec": "17d16f36ed67956e",
    "DHGE_act2_proxy_air_support_dec": "9b6b9af804f5cfee", "DHGE_v290_recall_volunteers_dec": "",  # was a copy of visible
    "DHGE_v290_decol_federation_charter_dec": "1263100c8a2f5214", "DHGE_v340_proxy_hotspot_fund": "",
    "DHGE_v300_launch_marshall_plan": "", "DHGE_v300_join_marshall_plan": "", "DHGE_v300_launch_comecon": "",
    "DHGE_v300_join_comecon": "", "DHGE_v300_launch_ecsc_eec": "", "DHGE_v300_join_ecsc_eec": "",
    "DHGE_v300_launch_bandung_nam": "", "DHGE_v300_join_bandung_nam": "", "DHGE_v300_launch_opec": "",
    "DHGE_v300_join_opec": "", "DHGE_v300_launch_aspac_bloc": "", "DHGE_v300_join_aspac_bloc": "",
    "DHGE_v300_join_sterling_area": "", "DHGE_v300_join_franc_zone": "", "DHGE_v300_deepen_econ_sphere": "",
    "DHGE_v340_tech_bridge_1946_dec": "", "DHGE_v340_space_race_milestone": "ce1ab43d610e07ac",
    "DHGE_v340_civilian_nuclear_power": "ce1ab43d610e07ac", "DHGE_v290_space_enroll_dec": "2cec7c1e22f9fb25",
    "DHGE_v290_space_posture_safe_dec": "d499c5737c46cb44", "DHGE_v290_space_posture_balanced_dec": "d499c5737c46cb44",
    "DHGE_v290_space_posture_aggressive_dec": "d499c5737c46cb44", "DHGE_v290_space_fund_stage_dec": "7d4541071e59ddf2",
    "DHGE_v290_space_launch_dec": "a3db48eef0015b31",
}
# Cheap checks put in front of the world scan. Only ones that lose nothing: an AI at war must still recall
# volunteers from a host at peace, so has_war = no does not belong here.
AI_SPEED_GATES = {"DHGE_v290_recall_volunteers_dec": (
    "NOT = { has_country_flag = DHGE_v680_cw_cd_recall }",)}
# Player-only decisions deleted outright; their buttons: MAD on the cold war tab, the limited-WW3 toggle in the ledger.
DELETED = {"DHGE_v290_launch_dynamic_mad_dec": ("sgui", "DHGE_v680_cw_mad_btn"),
           "DHGE_v290_toggle_limited_ww3_dec": ("ledger", "DHGE_act2_cw_ww3_toggle_btn")}
AI_ONLY_CATEGORIES = {"DHGE_v290_cw_command_cat", "DHGE_v290_space_race_cat", "DHGE_v290_arms_control_cat"}
LAUNCHERS = ("DHGE_v680_cw_ledger_btn", "DHGE_v680_cw_proxy_btn", "DHGE_v680_cw_space_btn")
# Arrays a dynamic list of this lane may show, with the producer's upper bound.
BOUNDED_ARRAYS = {"global.SD_superpowers": 5}
SGUI_SUFFIXES = check_mod._V660_SGUI_SUFFIXES


# ---------------------------------------------------------------- helpers
def read(rel: str) -> str:
    raw = (MOD / rel).read_bytes()
    return (raw[3:] if raw.startswith(b"\xef\xbb\xbf") else raw).decode("utf-8")


# The two conditions that keep this content out of the 1950 start. The tests below compare what is left without them.
GATE_1950 = ("NOT = { AND = { has_global_flag = DHGE_s50_world OR = { has_game_rule = { rule = DHGE_M50_MODE option = M50_MANUAL } "
             "has_game_rule = { rule = DHGE_M50_MODE option = M50_AUTO } } } }")


def without_1950_gate(text: str) -> str:
    return text.replace(GATE_1950, "").replace("has_start_date < 1949.12.31", "")


def fp(text: str) -> str:
    text = re.sub(r"#[^\n]*", "", text)
    return hashlib.sha256(" ".join(text.split()).encode()).hexdigest()[:16]


def body(text: str, node) -> str:
    return text[node.value_start + 1:node.value_end - 1]


def kids(node) -> dict:
    return {c.key: c for c in children_of(node)}


def decisions(text: str) -> dict:
    """decision key -> (category key, node), for every decision block of one decisions file."""
    out = {}
    for cat in parse_text(text):
        for d in children_of(cat):
            if isinstance(d.value, list):
                out[d.key] = (cat.key, d)
    return out


def top_blocks(text: str) -> dict:
    return {n.key: n for n in parse_text(text) if isinstance(n.value, list)}


def gui_windows(gui_text: str) -> dict[str, set[str]]:
    """Every containerWindowType name (top-level or nested) -> element names inside it."""
    out: dict[str, set[str]] = {}
    for top in parse_text(gui_text):
        if (top.key or "").lower() != "guitypes":
            continue
        for w in walk_nodes(children_of(top)):
            if (w.key or "").lower() == "containerwindowtype" and isinstance(w.value, list):
                nm = first_scalar(w.value, "name")
                if nm:
                    out[nm] = {first_scalar(x.value, "name") or "" for x in walk_nodes(w.value) if isinstance(x.value, list)}
    return out


def loc_map(text: str) -> dict[str, str]:
    out = {}
    for line in text.splitlines():
        m = check_mod.LOC_KEY_VAL_RE.match(line)
        if m:
            out[m.group(1)] = m.group(2)
    return out


def gui_loc_keys(gui_text: str) -> set[str]:
    return set(re.findall(r'\b(?:text|buttonText|pdx_tooltip)\s*=\s*"([A-Za-z0-9_]+)"', gui_text))


def gui_sprites(gui_text: str) -> set[str]:
    return set(re.findall(r'\b(?:spriteType|quadTextureSprite)\s*=\s*"([A-Za-z0-9_]+)"', re.sub(r"#[^\n]*", "", gui_text)))


def defined_sprites(roots: list[Path]) -> set[str]:
    names: set[str] = set()
    for r in roots:
        iface = r / "interface"
        if iface.is_dir():
            for fp_ in iface.rglob("*.gfx"):
                names.update(re.findall(r'\bname\s*=\s*"?(GFX_[A-Za-z0-9_]+)', fp_.read_text(encoding="utf-8-sig", errors="replace")))
    return names


# ---------------------------------------------------------------- scanners (each has a failing and a passing fixture)
def sgui_problems(sgui_text: str, gui_text: str) -> list[str]:
    """Hub child contract (spec 7.1): window exists, parent is the hub, shared dirty, AI disabled, tab-gated
    visible, every key names an element of the window, every click bumps the hub dirty, and no _visible key
    targets a containerWindowType (the engine ignores those)."""
    probs: list[str] = []
    wins = gui_windows(gui_text)
    for top in parse_text(sgui_text):
        if top.key != "scripted_gui":
            continue
        for g in children_of(top):
            if not isinstance(g.value, list):
                continue
            k = kids(g)
            wn = first_scalar(g.value, "window_name")
            if wn not in wins:
                probs.append(f"{g.key}: window {wn} not in .gui")
                continue
            if first_scalar(g.value, "parent_window_name") != HUB_WINDOW:
                probs.append(f"{g.key}: parent_window_name is not {HUB_WINDOW}")
            if first_scalar(g.value, "dirty") != HUB_DIRTY:
                probs.append(f"{g.key}: dirty is not {HUB_DIRTY}")
            ai = children_of(k["ai_enabled"]) if "ai_enabled" in k else []
            if not (len(ai) == 1 and ai[0].key == "always" and ai[0].value == "no"):
                probs.append(f"{g.key}: ai_enabled is not {{ always = no }}")
            vis = " ".join(body(sgui_text, k["visible"]).split()) if "visible" in k else ""
            for need in ("is_ai = no", "check_variable = { DHGE_v680_hub_open = 1 }",
                         f"check_variable = {{ DHGE_v680_hub_tab = {TAB_NUMBER} }}"):
                if need not in vis:
                    probs.append(f"{g.key}: visible lacks {need}")
            elems = set(wins[wn])
            for dl in children_of(k["dynamic_lists"]) if "dynamic_lists" in k else []:
                elems |= wins.get(first_scalar(children_of(dl), "entry_container") or "", set())
            containers = set(wins)
            for blk in ("triggers", "effects"):
                for e in children_of(k[blk]) if blk in k else []:
                    base = next((e.key[: -len(s)] for s in SGUI_SUFFIXES if e.key.endswith(s)), None)
                    if base is None or base not in elems:
                        probs.append(f"{g.key}: {e.key} names no element of {wn}")
                    if base in containers and e.key.endswith("_visible"):
                        probs.append(f"{g.key}: {e.key} targets a containerWindowType")
                    if blk == "effects" and f"add_to_variable = {{ {HUB_DIRTY} = 1 }}" not in " ".join(body(sgui_text, e).split()):
                        probs.append(f"{g.key}: {e.key} does not bump {HUB_DIRTY}")
    return probs


def sprite_problems(gui_text: str, defined: set[str]) -> list[str]:
    return sorted(f"sprite {s} is not defined" for s in gui_sprites(gui_text) - defined)


def loc_problems(used: set[str], cn: dict[str, str], en: dict[str, str]) -> list[str]:
    probs = [f"{k} missing in simp_chinese" for k in sorted(used - set(cn))]
    probs += [f"{k} missing in english" for k in sorted(used - set(en))]
    probs += [f"{k} only in one language" for k in sorted(set(cn) ^ set(en))]
    for k, v in cn.items():
        if re.search(r"[A-Za-z]{3,}", re.sub(r"\[[^\]]*\]|§.|\$[^$]*\$", "", v)):
            probs.append(f"{k}: English words in the Chinese text")
    for k, v in en.items():
        if re.search(r"[一-鿿]", v):
            probs.append(f"{k}: Chinese in the English text")
    banned = re.compile(r"\bAI\b|Claude|AI[- ]assisted|作者|贡献者|原作者|第二幕|一键|兜底|休眠|\bDIY\b|\bTAGs?\b|[vV]\d+\.\d")
    for lang, m in (("simp_chinese", cn), ("english", en)):
        for k, v in m.items():
            hit = banned.search(re.sub(r"\[[^\]]*\]", "", v))
            if hit:
                probs.append(f"{k} ({lang}): banned word {hit.group(0)}")
            if style is not None:
                viol = style.style_violations(v, "界面") if lang == "simp_chinese" else style.english_violations(v, "界面")
                if viol:
                    probs.append(f"{k} ({lang}): {viol}")
    return probs


def ai_only_problems(dec_text: str, keys: list[str]) -> list[str]:
    """Each named decision exists and its visible block starts with is_ai = yes (a direct child, never is_ai = no)."""
    probs: list[str] = []
    decs = decisions(dec_text)
    for key in keys:
        if key not in decs:
            probs.append(f"{key}: not found")
            continue
        k = kids(decs[key][1])
        vis = children_of(k["visible"]) if "visible" in k else []
        if not vis or vis[0].key != "is_ai" or vis[0].value != "yes":
            probs.append(f"{key}: visible does not start with is_ai = yes")
        if any(n.key == "is_ai" and n.value == "no" for n in walk_nodes(vis)):
            probs.append(f"{key}: visible still checks is_ai = no")
        if "allowed" in k and "is_ai" in body(dec_text, k["allowed"]):
            probs.append(f"{key}: is_ai in allowed (checked once per game)")
    return probs


def cost_problems(sgui_text: str, trg_text: str, costs: dict[str, int]) -> list[str]:
    """Each button checks its cost in the can-trigger, re-checks it in the click and charges exactly that cost."""
    probs: list[str] = []
    trg = top_blocks(trg_text)
    flat = " ".join(sgui_text.split())
    for cid, cost in costs.items():
        m = re.search(rf"DHGE_v680_cw_{cid}_btn_click = \{{ if = \{{ limit = \{{ DHGE_v680_cw_{cid}_can_trigger = yes \}} (.*?) \}} add_to_variable", flat)
        if not m:
            probs.append(f"{cid}: click does not re-check DHGE_v680_cw_{cid}_can_trigger")
            continue
        charged = re.findall(r"add_political_power = -(\d+)", m.group(1))
        if cost and charged != [str(cost)]:
            probs.append(f"{cid}: click charges {charged}, decision costs {cost}")
        if not cost and charged:
            probs.append(f"{cid}: click charges {charged} for a free decision")
        can = trg.get(f"DHGE_v680_cw_{cid}_can_trigger")
        can_txt = " ".join(body(trg_text, can).split()) if can else ""
        if can is None or f"DHGE_v680_cw_{cid}_vis_trigger = yes" not in can_txt:
            probs.append(f"{cid}: can-trigger missing or does not include the visible trigger")
        elif cost and f"has_political_power > {cost - 1}.99" not in can_txt:
            probs.append(f"{cid}: can-trigger does not check {cost} political power")
    return probs


def coverage_problems(gui_text: str, sgui_text: str, cids: list[str]) -> list[str]:
    """Every moved decision has a button in the .gui whose click runs the decision's effect."""
    probs: list[str] = []
    names = set(re.findall(r'\bname\s*=\s*"([A-Za-z0-9_]+)"', gui_text))
    flat = " ".join(sgui_text.split())
    for cid in cids:
        b = f"DHGE_v680_cw_{cid}_btn"
        if b not in names:
            probs.append(f"{cid}: no button {b}")
        clicks = [n for n in walk_nodes(parse_text(sgui_text)) if n.key == f"{b}_click" and isinstance(n.value, list)]
        if not any(f"DHGE_v680_cw_{cid}_effect = yes" in " ".join(body(sgui_text, n).split()) for n in clicks):
            probs.append(f"{cid}: {b}_click does not run DHGE_v680_cw_{cid}_effect")
        for suf, trig in (("_visible", "vis"), ("_click_enabled", "can")):
            if f"{b}{suf} = {{ DHGE_v680_cw_{cid}_{trig}_trigger = yes }}" not in flat:
                probs.append(f"{cid}: {b}{suf} does not use the {trig} trigger")
    return probs


def vanilla_name_problems(rel_paths: list[str], vanilla: set[str]) -> list[str]:
    return [f"{r} shadows a vanilla file" for r in rel_paths if r.lower() in vanilla]


def dynamic_list_problems(sgui_text: str, gui_text: str, bounded: dict[str, int]) -> list[str]:
    """Dynamic lists read only arrays with a known upper bound, and the gridbox holds that many slots in one row."""
    probs: list[str] = []
    grids = {}
    for n in walk_nodes(parse_text(gui_text)):
        if (n.key or "").lower() == "gridboxtype" and isinstance(n.value, list):
            grids[first_scalar(n.value, "name")] = n
    for top in parse_text(sgui_text):
        for g in children_of(top):
            for dl in children_of(kids(g)["dynamic_lists"]) if isinstance(g.value, list) and "dynamic_lists" in kids(g) else []:
                arr = first_scalar(children_of(dl), "array")
                if arr not in bounded:
                    probs.append(f"{dl.key}: array {arr} has no known bound")
                    continue
                grid = grids.get(dl.key)
                if grid is None:
                    probs.append(f"{dl.key}: no gridBoxType of that name")
                    continue
                gk = {c.key: c for c in grid.value}
                slots = int(first_scalar(grid.value, "max_slots_horizontal") or 0)
                sw = int(first_scalar(children_of(gk["slotsize"]), "width") or 0) if "slotsize" in gk else 0
                gw = int(first_scalar(children_of(gk["size"]), "width") or 0) if "size" in gk else 0
                if slots < bounded[arr] or sw * bounded[arr] > gw:
                    probs.append(f"{dl.key}: gridbox does not fit {bounded[arr]} entries in one row")
    return probs


def scripted_ref_problems(texts: list[str], defined: set[str]) -> list[str]:
    called = set()
    for t in texts:
        called |= set(re.findall(r"\b(DHGE_[A-Za-z0-9_]+_(?:effect|trigger))\s*=\s*yes\b", re.sub(r"#[^\n]*", "", t)))
    return sorted(f"{c} is not defined" for c in called - defined)


def defined_scripted() -> set[str]:
    out: set[str] = set()
    for sub in ("scripted_effects", "scripted_triggers"):
        for p in (MOD / "common" / sub).glob("*.txt"):
            out |= set(re.findall(r"(?m)^(DHGE_[A-Za-z0-9_]+)\s*=\s*\{", p.read_text(encoding="utf-8-sig", errors="replace")))
    return out


# ---------------------------------------------------------------- fixtures
# decision category -> (gate id, category file): the category's visible block must gate the button too
CW_CATEGORY_GATES = {
    "DHGE_act2_coldwar_cat": ("act2", "categories/DHGE_act2_cat.txt"),
    "DHGE_v290_cw_command_cat": ("command", "categories/DHGE_v290_cw_categories.txt"),
    "DHGE_v290_arms_control_cat": ("arms", "categories/DHGE_v290_cw_categories.txt"),
    "DHGE_v300_econ_spheres_cat": ("econ", "categories/DHGE_v300_econ_decol_categories.txt"),
    "DHGE_v340_coldwar_cat": ("v340", "categories/DHGE_v340_coldwar_cat.txt"),
}
GATE_LINE = re.compile(r"^[ \t]*DHGE_v680_cw_cat_\w+_trigger = yes[ \t]*\r?\n", re.M)


def category_gate_problems(trg_text: str, cid_to_gate: dict[str, str]) -> list[str]:
    """Each button's visible trigger starts with the gate of the category its decision sat in (review RV2: without
    it the tab offered DEFCON escalation and arms treaties to any country in 1936)."""
    probs: list[str] = []
    trg = top_blocks(trg_text)
    for cid, gate in cid_to_gate.items():
        vis = trg.get(f"DHGE_v680_cw_{cid}_vis_trigger")
        if vis is None:
            probs.append(f"{cid}: no visible trigger")
            continue
        kids_ = children_of(vis)
        if not kids_ or (kids_[0].key, kids_[0].value) != (f"DHGE_v680_cw_cat_{gate}_trigger", "yes"):
            probs.append(f"{cid}: visible trigger does not start with DHGE_v680_cw_cat_{gate}_trigger = yes")
        if f"DHGE_v680_cw_cat_{gate}_trigger" not in trg:
            probs.append(f"{cid}: gate DHGE_v680_cw_cat_{gate}_trigger is not defined")
    return probs


GOOD_GUI = """guiTypes = {
	containerWindowType = {
		name = "W"
		buttonType = { name = "W_btn" spriteType = "GFX_ok" buttonText = "K_BTN" pdx_tooltip = "K_TT" }
		gridBoxType = { name = "W_grid" size = { width = 500 height = 30 } slotsize = { width = 100 height = 30 } max_slots_horizontal = 5 }
	}
	containerWindowType = { name = "W_entry" iconType = { name = "W_flag" quadTextureSprite = "GFX_flag" } }
}
"""
GOOD_SGUI = """scripted_gui = {
	G = {
		context_type = player_context
		window_name = "W"
		parent_window_name = "DHGE_v680_hub_window"
		dirty = DHGE_v680_hub_dirty
		visible = { is_ai = no check_variable = { DHGE_v680_hub_open = 1 } check_variable = { DHGE_v680_hub_tab = 4 } }
		dynamic_lists = { W_grid = { array = global.SD_superpowers value = v change_scope = yes entry_container = W_entry } }
		triggers = {
			DHGE_v680_cw_x_btn_visible = { DHGE_v680_cw_x_vis_trigger = yes }
			DHGE_v680_cw_x_btn_click_enabled = { DHGE_v680_cw_x_can_trigger = yes }
		}
		effects = {
			DHGE_v680_cw_x_btn_click = {
				if = {
					limit = { DHGE_v680_cw_x_can_trigger = yes }
					add_political_power = -25
					DHGE_v680_cw_x_effect = yes
				}
				add_to_variable = { DHGE_v680_hub_dirty = 1 }
			}
		}
		ai_enabled = { always = no }
	}
}
"""
GOOD_TRG = """DHGE_v680_cw_x_vis_trigger = { always = yes }
DHGE_v680_cw_x_can_trigger = {
	DHGE_v680_cw_x_vis_trigger = yes
	has_political_power > 24.99
}
"""


class ScannerFixtures(unittest.TestCase):
    def _gui(self, btn: str = "DHGE_v680_cw_x_btn") -> str:
        return GOOD_GUI.replace('"W_btn"', f'"{btn}"')

    def test_sgui_contract_scanner(self):
        self.assertEqual(sgui_problems(GOOD_SGUI, self._gui()), [])
        for bad, why in (
            (GOOD_SGUI.replace('window_name = "W"', 'window_name = "Nope"'), "not in .gui"),
            (GOOD_SGUI.replace("DHGE_v680_hub_window", "other_window"), "parent_window_name"),
            (GOOD_SGUI.replace("dirty = DHGE_v680_hub_dirty", "dirty = X"), "dirty is not"),
            (GOOD_SGUI.replace("ai_enabled = { always = no }", "ai_enabled = { always = yes }"), "ai_enabled"),
            (GOOD_SGUI.replace("DHGE_v680_hub_tab = 4", "DHGE_v680_hub_tab = 3"), "visible lacks"),
            (GOOD_SGUI.replace("\t\t\t\tadd_to_variable = { DHGE_v680_hub_dirty = 1 }\n", ""), "does not bump"),
            (GOOD_SGUI.replace("DHGE_v680_cw_x_btn_visible", "W_visible"), "containerWindowType"),
            (GOOD_SGUI.replace("DHGE_v680_cw_x_btn_visible", "ghost_btn_visible"), "names no element"),
        ):
            with self.subTest(why=why):
                self.assertTrue(any(why in p for p in sgui_problems(bad, self._gui())), why)

    def test_sprite_scanner(self):
        self.assertEqual(sprite_problems(GOOD_GUI, {"GFX_ok", "GFX_flag"}), [])
        self.assertEqual(sprite_problems(GOOD_GUI, {"GFX_ok"}), ["sprite GFX_flag is not defined"])

    def test_loc_scanner(self):
        cn = {"K_BTN": "降低戒备", "K_TT": "全球戒备降低一级。\\n花费：政治点数35。"}
        en = {"K_BTN": "Lower Alert", "K_TT": "Lowers the global alert by one level.\\nCost: 35 political power."}
        self.assertEqual(loc_problems({"K_BTN", "K_TT"}, cn, en), [])
        self.assertTrue(loc_problems({"K_BTN", "K_TT", "K_X"}, cn, en))
        self.assertTrue(loc_problems({"K_BTN"}, dict(cn, K_BTN="439国联合行动"), en))
        self.assertTrue(loc_problems({"K_BTN"}, cn, dict(en, K_BTN="Act II fallback")))
        self.assertTrue(loc_problems({"K_BTN"}, dict(cn, K_BTN="一键降低 DEFCON"), en))
        self.assertTrue(loc_problems({"K_BTN"}, cn, dict(en, K_BTN="降低")))

    def test_ai_only_scanner(self):
        good = "C = {\n\tD = {\n\t\tvisible = {\n\t\t\tis_ai = yes\n\t\t\ttag = USA\n\t\t}\n\t}\n}\n"
        self.assertEqual(ai_only_problems(good, ["D"]), [])
        self.assertTrue(ai_only_problems(good.replace("is_ai = yes\n\t\t\t", ""), ["D"]))
        self.assertTrue(ai_only_problems(good.replace("tag = USA", "is_ai = no"), ["D"]))
        self.assertTrue(ai_only_problems(good.replace("visible = {", "allowed = { is_ai = yes }\n\t\tvisible = {"), ["D"]))
        self.assertTrue(ai_only_problems(good, ["E"]))

    def test_cost_scanner(self):
        self.assertEqual(cost_problems(GOOD_SGUI, GOOD_TRG, {"x": 25}), [])
        self.assertTrue(cost_problems(GOOD_SGUI, GOOD_TRG, {"x": 30}))
        self.assertTrue(cost_problems(GOOD_SGUI.replace("limit = { DHGE_v680_cw_x_can_trigger = yes }", "limit = { always = yes }"), GOOD_TRG, {"x": 25}))
        self.assertTrue(cost_problems(GOOD_SGUI, GOOD_TRG.replace("has_political_power > 24.99", "always = yes"), {"x": 25}))
        # A cost-1 threshold lets 24.5 PP pass and the 25 PP charge drives the pool negative.
        self.assertTrue(cost_problems(GOOD_SGUI, GOOD_TRG.replace("has_political_power > 24.99", "has_political_power > 24"), {"x": 25}))
        self.assertTrue(cost_problems(GOOD_SGUI, GOOD_TRG, {"x": 0}))

    def test_coverage_scanner(self):
        self.assertEqual(coverage_problems(self._gui(), GOOD_SGUI, ["x"]), [])
        self.assertTrue(coverage_problems(GOOD_GUI, GOOD_SGUI, ["x"]))
        self.assertTrue(coverage_problems(self._gui(), GOOD_SGUI.replace("DHGE_v680_cw_x_effect = yes", "always = yes"), ["x"]))
        self.assertTrue(coverage_problems(self._gui(), GOOD_SGUI.replace("DHGE_v680_cw_x_vis_trigger", "DHGE_v680_cw_y_vis_trigger"), ["x"]))

    def test_vanilla_name_scanner(self):
        self.assertEqual(vanilla_name_problems(["interface/DHGE_v680_cw.gui"], {"interface/topbar.gui"}), [])
        self.assertTrue(vanilla_name_problems(["interface/topbar.gui"], {"interface/topbar.gui"}))

    def test_dynamic_list_scanner(self):
        self.assertEqual(dynamic_list_problems(GOOD_SGUI, GOOD_GUI, BOUNDED_ARRAYS), [])
        self.assertTrue(dynamic_list_problems(GOOD_SGUI.replace("global.SD_superpowers", "global.countries"), GOOD_GUI, BOUNDED_ARRAYS))
        self.assertTrue(dynamic_list_problems(GOOD_SGUI, GOOD_GUI.replace("max_slots_horizontal = 5", "max_slots_horizontal = 3"), BOUNDED_ARRAYS))
        self.assertTrue(dynamic_list_problems(GOOD_SGUI, GOOD_GUI.replace("width = 500", "width = 300"), BOUNDED_ARRAYS))

    def test_scripted_ref_scanner(self):
        self.assertEqual(scripted_ref_problems(["DHGE_a_effect = yes"], {"DHGE_a_effect"}), [])
        self.assertEqual(scripted_ref_problems(["DHGE_b_trigger = yes"], set()), ["DHGE_b_trigger is not defined"])

    def test_category_gate_scanner(self):
        good = "DHGE_v680_cw_cat_arms_trigger = { always = yes }\nDHGE_v680_cw_x_vis_trigger = {\n\tDHGE_v680_cw_cat_arms_trigger = yes\n\tis_major = yes\n}\n"
        self.assertEqual(category_gate_problems(good, {"x": "arms"}), [])
        bad = "DHGE_v680_cw_cat_arms_trigger = { always = yes }\nDHGE_v680_cw_x_vis_trigger = {\n\tis_major = yes\n}\n"
        self.assertTrue(category_gate_problems(bad, {"x": "arms"}))
        self.assertTrue(category_gate_problems(good, {"x": "econ"}), "wrong category gate")


# ---------------------------------------------------------------- live tree
class LiveColdWarTab(unittest.TestCase):
    gui = read(GUI_REL)
    sgui = read(SGUI_REL)
    eff = read(EFF_REL)
    trg = read(TRG_REL)

    # (a) windows exist, hub contract
    def test_a_windows_and_hub_contract(self):
        self.assertEqual(sgui_problems(self.sgui, self.gui), [])
        tops = [first_scalar(c.value, "name") for top in parse_text(self.gui) for c in children_of(top) if isinstance(c.value, list)]
        self.assertEqual(tops, [TAB_WINDOW, "DHGE_v680_cw_sp_entry"])
        win = next(c for top in parse_text(self.gui) for c in children_of(top) if first_scalar(c.value, "name") == TAB_WINDOW)
        k = kids(win)
        self.assertEqual((first_scalar(children_of(k["position"]), "x"), first_scalar(children_of(k["position"]), "y")), ("16", "96"))
        self.assertEqual((first_scalar(children_of(k["size"]), "width"), first_scalar(children_of(k["size"]), "height")), ("728", "488"))
        self.assertNotIn("click_to_front", re.sub(r"#[^\n]*", "", self.gui))
        self.assertIsNone(re.search(r"[一-鿿]", self.gui))
        self.assertIsNone(re.search(r"meta_effect|meta_trigger|update_daily", re.sub(r"#[^\n]*", "", self.sgui)))

    def test_a_everything_fits_the_content_area(self):
        win = next(c for top in parse_text(self.gui) for c in children_of(top) if first_scalar(c.value, "name") == TAB_WINDOW)
        for n in children_of(win):
            if not isinstance(n.value, list) or "position" not in kids(n):
                continue
            pos = kids(n)["position"]
            x, y = int(first_scalar(children_of(pos), "x")), int(first_scalar(children_of(pos), "y"))
            w = h = 0
            if "size" in kids(n):
                w, h = int(first_scalar(children_of(kids(n)["size"]), "width")), int(first_scalar(children_of(kids(n)["size"]), "height"))
            elif first_scalar(n.value, "spriteType") == "GFX_sort_button_140x29":
                w, h = 140, 29
            elif first_scalar(n.value, "maxWidth"):
                w, h = int(first_scalar(n.value, "maxWidth")), int(first_scalar(n.value, "maxHeight"))
            with self.subTest(element=first_scalar(n.value, "name")):
                self.assertLessEqual(x + w, 728)
                self.assertLessEqual(y + h, 488)

    def test_a_buttons_do_not_overlap_unless_mutually_exclusive(self):
        spots: dict[tuple[str, str], list[str]] = {}
        for n in walk_nodes(parse_text(self.gui)):
            if (n.key or "").lower() == "buttontype":
                p = kids(n)["position"]
                spots.setdefault((first_scalar(children_of(p), "x"), first_scalar(children_of(p), "y")), []).append(first_scalar(n.value, "name"))
        shared = sorted(sorted(v) for v in spots.values() if len(v) > 1)
        # Only a bloc's launch and join share a slot: launch needs the bloc not founded yet, join needs it founded.
        for pair in shared:
            ids = [re.sub(r"^DHGE_v680_cw_(launch|join)_(.*)_btn$", r"\2", b) for b in pair]
            self.assertEqual(len(pair), 2, pair)
            self.assertEqual(ids[0], ids[1], pair)
            self.assertEqual({b.split("_")[3] for b in pair}, {"launch", "join"}, pair)
        self.assertEqual(len(shared), 6)  # marshall, comecon, eec, nam, opec, aspac

    def test_a_launchers_close_the_hub_first(self):
        effects = kids(next(c for top in parse_text(self.sgui) for c in children_of(top)))["effects"]
        for b in LAUNCHERS:
            blk = next(e for e in children_of(effects) if e.key == f"{b}_click")
            first = children_of(blk)[0]
            with self.subTest(button=b):
                self.assertEqual((first.key, " ".join(body(self.sgui, first).split())), ("set_variable", "DHGE_v680_hub_open = 0"))
        self.assertIn("set_variable = { DHGE_act2_cw_tab = 3 }", self.sgui)  # the space launcher opens the ledger's space page

    def test_a_no_rebuild_outside_explicit_clicks(self):
        # Array writes happen only inside click effects (proxy launcher rebuilds the proxy list, as the drawer did).
        k = kids(next(c for top in parse_text(self.sgui) for c in children_of(top)))
        for blk in ("triggers",):
            self.assertNotRegex(body(self.sgui, k[blk]), r"add_to_array|clear_array|rebuild")
        self.assertNotRegex(self.eff, r"\b(?:add_to_array|clear_array|resize_array)\b")

    def test_a_dynamic_list_bounded(self):
        self.assertEqual(dynamic_list_problems(self.sgui, self.gui, BOUNDED_ARRAYS), [])
        producer = read("common/scripted_effects/DHGE_v290_cw_engines_effects.txt")
        blk = producer.split("DHGE_v290_recalc_superpowers_effect = {", 1)[1].split("set_variable = { global.DHGE_sp_count", 1)[0]
        loop = re.search(r"for_loop_effect = \{\s*start = (\d+)\s*end = (\d+)", blk)
        self.assertIsNotNone(loop)
        self.assertEqual(int(loop.group(2)) - int(loop.group(1)), BOUNDED_ARRAYS["global.SD_superpowers"])
        self.assertIn("clear_array = global.SD_superpowers", blk)

    # (b) sprites
    def test_b_sprites_defined(self):
        roots = [MOD] + [r for r in (DEFAULT_GAME_DIR, DEFAULT_DH_DIR) if r.is_dir()]
        if DEFAULT_GAME_DIR.is_dir():
            self.assertEqual(sprite_problems(self.gui, defined_sprites(roots)), [])
        self.assertFalse((MOD / "interface" / "DHGE_v680_cw.gfx").exists(), "this lane reuses existing sprites only")

    # (c) loc
    def test_c_loc_both_languages_and_style(self):
        cn = loc_map(read(LOC_REL["simp_chinese"]))
        en = loc_map(read(LOC_REL["english"]))
        used = gui_loc_keys(self.gui)
        self.assertEqual(loc_problems(used, cn, en), [])
        self.assertEqual(set(cn), used, "every lane loc key is used by the tab")
        self.assertEqual(list(cn), list(en), "keys line up in both files")
        for lang, rel in LOC_REL.items():
            raw = (MOD / rel).read_bytes()
            with self.subTest(lang=lang):
                self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
                self.assertNotIn(b"\r", raw)
                self.assertTrue(raw[3:].decode("utf-8").startswith(f"l_{lang}:\n"))
        # Scripted loc and variables the texts read exist.
        sloc = " ".join(p.read_text(encoding="utf-8-sig", errors="replace") for p in (MOD / "common/scripted_localisation").glob("*.txt"))
        for name in set(re.findall(r"\[(DHGE_Get[A-Za-z0-9_]+)\]", " ".join(cn.values()) + " ".join(en.values()))):
            self.assertRegex(sloc, rf"name = {name}\b")

    @skip_unless_assets(game=True)
    def test_c_button_labels_fit(self):
        font = check_mod._V660Font([r for r in (MOD, DEFAULT_DH_DIR, DEFAULT_GAME_DIR) if r.is_dir()], "hoi_16mbs")
        for lang in LOC_REL:
            for k, v in loc_map(read(LOC_REL[lang])).items():
                if k.endswith("_BTN"):
                    with self.subTest(key=k, lang=lang):
                        self.assertLessEqual(font.width(check_mod._v660_plain(v, {})), 130)

    # (d) moved decisions: AI-only, AI behaviour unchanged
    def test_d_moved_decisions_ai_only_and_unchanged_for_ai(self):
        by_file: dict[str, list[str]] = {}
        for key, (_cid, f, *_rest) in MOVED.items():
            by_file.setdefault(f, []).append(key)
        by_file.setdefault("DHGE_v290_cw_decisions.txt", []).extend(SPACE)
        eff = top_blocks(self.eff)
        trg = top_blocks(self.trg)
        for f, keys in by_file.items():
            text = without_1950_gate(read(f"common/decisions/{f}").replace("\r\n", "\n"))
            self.assertEqual(ai_only_problems(text, keys), [], f)
            decs = decisions(text)
            for key in keys:
                k = kids(decs[key][1])
                vis_rest = body(text, k["visible"]).replace("is_ai = yes", "", 1)
                for gate in AI_SPEED_GATES.get(key, ()):
                    self.assertEqual(vis_rest.count(gate), 1, key)
                    vis_rest = vis_rest.replace(gate, "", 1)
                av_text = body(text, k["available"]) if "available" in k else ""
                with self.subTest(decision=key):
                    if key in SPACE:
                        v, a, e, _btn = SPACE[key]
                        self.assertEqual(fp(vis_rest), v)
                        self.assertEqual(fp(body(text, k["ai_will_do"])), a)
                        self.assertEqual(fp(body(text, k["complete_effect"])), e)
                        self.assertEqual(fp(av_text) if av_text else "", AVAIL[key])
                        continue
                    cid, _f, cost, flag, v, a, e = MOVED[key]
                    self.assertEqual(fp(vis_rest), v, "visible changed beyond is_ai = yes")
                    self.assertEqual(fp(body(text, k["ai_will_do"])), a, "ai_will_do changed")
                    self.assertEqual(int(k["cost"].value), cost)
                    self.assertEqual(" ".join(body(text, k["complete_effect"]).split()), f"DHGE_v680_cw_{cid}_effect = yes")
                    # the effect is the old complete_effect, plus the cooldown/once flag
                    eb = body(self.eff, eff[f"DHGE_v680_cw_{cid}_effect"])
                    guard = ""
                    if flag == "done":
                        line = f"set_country_flag = DHGE_v680_cw_done_{cid}"
                        guard = f"NOT = {{ has_country_flag = DHGE_v680_cw_done_{cid} }}"
                    elif flag.startswith("cd"):
                        line = f"set_country_flag = {{ flag = DHGE_v680_cw_cd_{cid} days = {flag[2:]} value = 1 }}"
                        guard = f"NOT = {{ has_country_flag = DHGE_v680_cw_cd_{cid} }}"
                    if guard:
                        self.assertEqual(eb.strip().splitlines()[-1].strip(), line)
                        eb = eb.rstrip()[: eb.rstrip().rfind("\n")]
                        self.assertEqual(" ".join(av_text.split()[:7]), guard, "decision shares the button's flag")
                        av_text = av_text.replace(guard, "", 1)
                    self.assertEqual(fp(eb), e, "effect is not the old complete_effect")
                    self.assertEqual(fp(av_text) if av_text.strip() else "", AVAIL[key], "available changed beyond the flag")
                    # the button's visible trigger is the decision's visible without is_ai (no drift between the two)
                    self.assertEqual(fp(GATE_LINE.sub("", body(self.trg, trg[f"DHGE_v680_cw_{cid}_vis_trigger"]), count=1)), v)
                    # fire_only_once / days_re_enable stay on the decision
                    if flag == "done":
                        self.assertEqual(first_scalar(children_of(decs[key][1]), "fire_only_once"), "yes")
                    elif flag.startswith("cd"):
                        self.assertEqual(first_scalar(children_of(decs[key][1]), "days_re_enable"), flag[2:])

    def test_d_buttons_keep_the_category_gate(self):
        cid_to_gate: dict[str, str] = {}
        for key, (cid, f, *_rest) in MOVED.items():
            cat = decisions(read(f"common/decisions/{f}").replace("\r\n", "\n"))[key][0]
            self.assertIn(cat, CW_CATEGORY_GATES, f"{key}: category {cat} has no gate")
            cid_to_gate[cid] = CW_CATEGORY_GATES[cat][0]
        cid_to_gate["mad"] = "arms"  # the deleted MAD decision sat in the arms control category
        self.assertEqual(category_gate_problems(self.trg, cid_to_gate), [])
        # each gate is the category's visible block (minus is_ai = yes on the AI-only categories)
        trg = top_blocks(self.trg)
        for cat, (gate, rel) in CW_CATEGORY_GATES.items():
            text = read(f"common/decisions/{rel}").replace("\r\n", "\n")
            vis = without_1950_gate(body(text, kids(top_blocks(text)[cat])["visible"]))
            vis = re.sub(r"^\s*is_ai = yes[ \t]*\n", "", vis, count=1, flags=re.M)
            with self.subTest(category=cat):
                self.assertEqual(fp(body(self.trg, trg[f"DHGE_v680_cw_cat_{gate}_trigger"])), fp(vis))

    def test_d_deleted_decisions_and_ai_only_categories(self):
        for p in DEC.glob("*.txt"):
            for key in DELETED:
                self.assertNotRegex(read(f"common/decisions/{p.name}"), rf"(?m)^\s*{key}\s*=", p.name)
        cats = top_blocks(without_1950_gate(read("common/decisions/categories/DHGE_v290_cw_categories.txt")))
        for key in AI_ONLY_CATEGORIES:
            vis = children_of(kids(cats[key])["visible"])
            with self.subTest(category=key):
                self.assertEqual((vis[0].key, vis[0].value), ("is_ai", "yes"))
                self.assertFalse(any(n.key == "is_ai" and n.value == "no" for n in walk_nodes(vis)))
        # Every decision left in those categories is AI-only too.
        v290 = read("common/decisions/DHGE_v290_cw_decisions.txt")
        left = [k for k, (cat, _n) in decisions(v290).items() if cat in AI_ONLY_CATEGORIES]
        self.assertEqual(ai_only_problems(v290, left), [])
        self.assertEqual(len(left), 15)

    def test_d_decision_files_keep_encoding(self):
        for f in {m[1] for m in MOVED.values()}:
            raw = (DEC / f).read_bytes()
            with self.subTest(file=f):
                self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
                if CHECK_WORKTREE_EOL:
                    self.assertEqual(raw.count(b"\n"), raw.count(b"\r\n"))
        cat = (DEC / "categories" / "DHGE_v290_cw_categories.txt").read_bytes()
        if CHECK_WORKTREE_EOL:
            self.assertNotIn(b"\r\n", cat)
        for rel in (GUI_REL, SGUI_REL, EFF_REL, TRG_REL):
            raw = (MOD / rel).read_bytes()
            with self.subTest(file=rel):
                self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
                if CHECK_WORKTREE_EOL:
                    self.assertEqual(raw.count(b"\n"), raw.count(b"\r\n"))

    # (e) a button for every moved human-facing decision
    def test_e_button_for_every_moved_decision(self):
        cids = [m[0] for m in MOVED.values()]
        self.assertEqual(coverage_problems(self.gui, self.sgui, cids + ["mad"]), [])
        self.assertEqual(cost_problems(self.sgui, self.trg, {m[0]: m[2] for m in MOVED.values()} | {"mad": 0}), [])
        ledger = read("common/scripted_guis/DHGE_act2_coldwar_gui.txt")
        ledger_gui = read("interface/DHGE_act2_coldwar_gui.gui")
        for key, (*_fps, btn) in SPACE.items():
            with self.subTest(decision=key):
                self.assertIn(f"{btn}_click = {{", ledger)
                self.assertIn(f'name = "{btn}"', ledger_gui)
        kind, btn = DELETED["DHGE_v290_toggle_limited_ww3_dec"]
        self.assertIn(f"{btn}_click = {{", ledger)
        self.assertIn(f'name = "{btn}"', ledger_gui)
        # MAD keeps the deleted decision's conditions and cost.
        mad = " ".join(body(self.trg, top_blocks(self.trg)["DHGE_v680_cw_mad_can_trigger"]).split())
        for need in ("has_global_flag = DHGE_defcon_1_mad_authorized", "check_variable = { global.DHGE_defcon_level = 1 }", "command_power > 49"):
            self.assertIn(need, mad)
        mad_vis = " ".join(body(self.trg, top_blocks(self.trg)["DHGE_v680_cw_mad_vis_trigger"]).split())
        for need in ("has_war = yes", "num_of_nukes > 0", "NOT = { has_global_flag = DHGE_v290_mad_exchange_occurred }"):
            self.assertIn(need, mad_vis)
        self.assertIn("add_command_power = -50", body(self.eff, top_blocks(self.eff)["DHGE_v680_cw_mad_effect"]))

    def test_e_every_scripted_ref_defined(self):
        self.assertEqual(scripted_ref_problems([self.sgui, self.eff, self.trg], defined_scripted()), [])
        self.assertEqual(scripted_ref_problems([read(f"common/decisions/{m[1]}") for m in MOVED.values()], defined_scripted()), [])

    # (f) no vanilla-named interface file
    def test_f_no_vanilla_named_interface_file(self):
        lane_iface = sorted(p.relative_to(MOD).as_posix() for p in (MOD / "interface").glob("DHGE_v680_cw*"))
        self.assertEqual(lane_iface, [GUI_REL])
        vanilla: set[str] = set()
        if (DEFAULT_GAME_DIR / "interface").is_dir():
            vanilla = {p.relative_to(DEFAULT_GAME_DIR).as_posix().lower() for p in (DEFAULT_GAME_DIR / "interface").rglob("*")}
        self.assertEqual(vanilla_name_problems(LANE_NEW_FILES, vanilla), [])
        # No new vanilla shadow appeared anywhere in mod/interface (the baseline lists the inherited ones).
        base = json.loads((PROJECT_ROOT / "baseline/v660_quality_baselines.json").read_text(encoding="utf-8"))
        allowed = set(base["metrics"]["gui_vanilla_overrides"]["items"])
        shadows = {p.relative_to(MOD).as_posix() for p in (MOD / "interface").rglob("*.gui") if p.relative_to(MOD).as_posix().lower() in vanilla}
        self.assertEqual(sorted(shadows - allowed), [])

    # (g) no paid decision or hub button on these tabs hands back more political power than it charges
    def test_g_no_pp_refund_above_cost(self):
        fixed = {
            "decision DHGE_v300_launch_marshall_plan", "decision DHGE_v300_launch_comecon",
            "decision DHGE_v300_launch_bandung_nam", "decision DHGE_v300_launch_aspac_bloc",
            "decision DHGE_v340_space_race_milestone", "decision DHGE_v340_proxy_hotspot_fund",
            "decision DHGE_v320_allied_treasury_lend_lease", "decision DHGE_v470_settle_lend_lease_dec",
            "decision DHGE_v360_dec_usa_business_plot",
        }
        items = set(check_mod._v660_pp_refund_items(check_mod._V660Index(MOD)))
        self.assertEqual(sorted(items & fixed), [])
        hub = sorted(i for i in items if i.startswith("button DHGE_v680_"))
        self.assertEqual(hub, [])
        base = json.loads((PROJECT_ROOT / "baseline/v660_quality_baselines.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(set(base["metrics"]["pp_refund_exceeds_cost"]["items"]) & fixed), [])
        # The Yalta partitions pay a named beneficiary, which can also be the country that takes the decision.
        # The decision path sets a flag around the shared effect; focus and event callers keep the full grant.
        flag = "DHGE_v300_partition_by_decision"
        decs = read("common/decisions/DHGE_v300_econ_decol_decisions.txt")
        for eff in ("DHGE_v300_merge_bizone_effect", "DHGE_v300_return_saar_to_wgr_effect", "DHGE_v300_settle_trieste_effect"):
            self.assertIn(f"set_country_flag = {flag} {eff} = yes clr_country_flag = {flag}", " ".join(decs.split()), eff)
        yalta = " ".join(read("common/scripted_effects/DHGE_v300_yalta_jumpstart_effects.txt").split())
        gated = dict(re.findall(rf"limit = {{ has_country_flag = {flag} }} (\w+) = {{ add_political_power = (\d+) }}", yalta))
        for tag, cost in (("UOZ", 25), ("WGR", 30), ("ITA", 25)):
            self.assertIn(tag, gated, f"{tag} grant is not gated on the decision path")
            self.assertLess(int(gated[tag]), cost, f"{tag} gets {gated[tag]} PP from a {cost} PP partition decision")
        self.assertIn("FRA = { add_political_power = 25 }", yalta)  # FRA is paid 25 against a 30 PP Saar decision


if __name__ == "__main__":
    unittest.main(verbosity=1)
