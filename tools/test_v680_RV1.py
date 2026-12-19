"""Phase 3 review (RV1): engine-facing regressions for the strategic hub.

    python -X utf8 tools/test_v680_RV1.py

1. A hub click that charges N political power checks "> N - 0.01" first, so a 25 PP button never runs
   at 24.5 PP and drives the pool negative (the cold war tab checked "> N - 1"). A click that runs
   activate_decision leaves the charge to the decision's own cost: a manual charge on top bills twice.
2. The hub top-bar entry clears every vanilla/DH top-bar control and every other DHGE top_bar window
   at 1366x768, 1600x900, 1920x1080 and 2560x1440. Only scripted GUIs that exist in mod/ count: the
   standalone copy under release_standalone/ still carries the deleted drawer until it is rebuilt.
3. The top-bar entries removed for the hub leave nothing behind that the engine would still load or call.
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

import test_v660_gui_fit as fit  # noqa: E402

HUB_ENTRY = "DHGE_v680_hub_topbar_entry"
SCREENS = ((1366, 768), (1600, 900), (1920, 1080), (2560, 1440))

# Top-bar scripted GUIs deleted for the hub, and names only those entries defined or called.
REMOVED_TOPBAR_WINDOWS = frozenset({
    "DHGE_redux_topbar_entry",
    "DHGE_auto_topbar_entry",
    "DHGE_guides_topbar_entry",
    "DHGE_almanac_topbar_entry",
    "DHGE_ach_topbar_entry",
    "DHGE_twr_topbar_entry",
    "DHGE_tb_drawer_entry",
    "DHGE_tb_drawer_panel",
    "DHGE_tb_classic_toggle_entry",
})
REMOVED_NAMES = ("DHGE_tb_compact", "DHGE_ahext_tbmode_btn", "DHGE_GetTopbarModeText", "DHGE_TB_MODE_COMPACT", "DHGE_TB_MODE_CLASSIC")

PP_CHECK_RE = re.compile(r"\bhas_political_power\s*>\s*(\d+(?:\.\d+)?)")
ACTIVATE_RE = re.compile(r"\bactivate_decision\s*=\s*\w+")
SGUI_RE = re.compile(
    r"^\t(\w+)\s*=\s*\{(?P<body>.*?)^\t\}", re.M | re.S
)


def read(path: Path) -> str:
    raw = path.read_bytes()
    return (raw[3:] if raw.startswith(b"\xef\xbb\xbf") else raw).decode("utf-8")


def strip_comments(text: str) -> str:
    return re.sub(r"#[^\n]*", "", text)


# ------------------------------------------------------------------ scanners
def braced(text: str, start: int) -> str:
    """Body of the {...} block whose opening brace is the first one at or after start."""
    i = text.index("{", start)
    depth = 0
    for j in range(i, len(text)):
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
            if depth == 0:
                return text[i + 1:j]
    raise ValueError("unbalanced braces")


def trigger_bodies(text: str) -> dict[str, str]:
    text = strip_comments(text)
    return {m.group(1): braced(text, m.start()) for m in re.finditer(r"^(\w+)\s*=\s*\{", text, re.M)}


def pp_floor(text: str, triggers: dict[str, str], depth: int = 0) -> float:
    """Highest has_political_power > X reachable from text through scripted triggers (two levels)."""
    best = max((float(v) for v in PP_CHECK_RE.findall(text)), default=-1.0)
    if depth < 2:
        for name in re.findall(r"\b(\w+_trigger)\s*=\s*yes\b", text):
            if name in triggers:
                best = max(best, pp_floor(triggers[name], triggers, depth + 1))
    return best


def pp_charge_problems(sgui_text: str, triggers: dict[str, str]) -> list[str]:
    """A click that charges N political power must first check has_political_power > N - 0.01.

    "> N - 1" lets a 24.5 PP pool pay 25 and go negative; the decision cost it replaces never did.
    """
    probs = []
    text = strip_comments(sgui_text)
    for m in re.finditer(r"\b(\w+_click)\s*=\s*\{", text):
        body = braced(text, m.start())
        charges = [float(v) for v in re.findall(r"\badd_political_power\s*=\s*-(\d+(?:\.\d+)?)", body)]
        if charges and ACTIVATE_RE.search(body):
            probs.append(f"{m.group(1)} charges {max(charges):g} PP on top of activate_decision")
        if not charges:
            continue
        lm = re.search(r"\blimit\s*=\s*\{", body)
        floor = pp_floor(braced(body, lm.start()), triggers) if lm else -1.0
        need = max(charges) - 0.01
        if floor + 1e-9 < need:
            probs.append(f"{m.group(1)} charges {max(charges):g} PP but only checks > {floor:g}")
    return probs


def topbar_windows_in(texts: dict[str, str]) -> dict[str, str]:
    """window_name -> file for every scripted GUI attached to parent_window_token = top_bar."""
    out = {}
    for name, text in texts.items():
        for m in SGUI_RE.finditer(strip_comments(text)):
            body = m.group("body")
            if re.search(r"\bparent_window_token\s*=\s*top_bar\b", body):
                w = re.search(r'\bwindow_name\s*=\s*"?(\w+)"?', body)
                if w:
                    out[w.group(1)] = name
    return out


def dangling_topbar_problems(texts: dict[str, str]) -> list[str]:
    probs = []
    for wname, f in topbar_windows_in(texts).items():
        if wname in REMOVED_TOPBAR_WINDOWS:
            probs.append(f"{f}: removed top-bar window {wname} is still a top_bar scripted GUI")
    for f, text in texts.items():
        body = strip_comments(text)
        for n in REMOVED_NAMES:
            if re.search(rf"\b{re.escape(n)}\b", body):
                probs.append(f"{f}: still references {n}")
    return probs


def overlap_problems(entry: tuple[float, float, float, float], others: list[tuple[str, tuple]], W: int, H: int) -> list[str]:
    probs = []
    x, y, w, h = entry
    if not (x >= 0 and y >= 0 and x + w <= W and y + h <= H):
        probs.append(f"{entry} leaves the {W}x{H} screen")
    for name, r in others:
        if fit.overlap(entry, r):
            probs.append(f"{entry} overlaps {name} {r} at {W}x{H}")
    return probs


# ------------------------------------------------------------------ live helpers
def mod_sgui_texts() -> dict[str, str]:
    return {p.name: read(p) for p in sorted((MOD / "common" / "scripted_guis").glob("*.txt"))}


def mod_topbar_rects(W: int, H: int) -> dict[str, tuple[float, float, float, float]]:
    out = {}
    for wname in topbar_windows_in(mod_sgui_texts()):
        if not wname.startswith("DHGE_"):
            continue
        node = fit._window_node(wname, "interface/dhge_")
        if node is None:
            raise AssertionError(f"no .gui window for top_bar scripted GUI {wname}")
        x, y, w, h, _ = fit._rect(node, W, H)
        out[wname] = (x, y, w, h)
    return out


# ------------------------------------------------------------------ tests
class RV1ScannerFixtures(unittest.TestCase):
    def test_pp_charge_scanner(self) -> None:
        trg = trigger_bodies("x_can_trigger = {\n\thas_political_power > 24.99\n}\n")
        sgui = "e = {\n\tx_btn_click = {\n\t\tif = {\n\t\t\tlimit = { x_can_trigger = yes }\n\t\t\tadd_political_power = -25\n\t\t}\n\t}\n}\n"
        self.assertEqual(pp_charge_problems(sgui, trg), [])
        loose = trigger_bodies("x_can_trigger = {\n\thas_political_power > 24\n}\n")
        self.assertTrue(pp_charge_problems(sgui, loose))
        self.assertTrue(pp_charge_problems(sgui.replace("x_can_trigger = yes", "always = yes"), trg))
        # the click may carry the exact check itself
        self.assertEqual(pp_charge_problems(sgui.replace("x_can_trigger = yes", "x_can_trigger = yes has_political_power > 24.99"), loose), [])
        # activate_decision already charges the decision's cost
        self.assertTrue(pp_charge_problems(sgui.replace("add_political_power = -25", "add_political_power = -25 activate_decision = D"), trg))
        self.assertEqual(pp_charge_problems(sgui.replace("add_political_power = -25", "activate_decision = D"), trg), [])

    def test_dangling_topbar_scanner(self) -> None:
        ok = {
            "a.txt": 'scripted_gui = {\n\tX = {\n\t\twindow_name = "DHGE_v680_hub_topbar_entry"\n\t\tparent_window_token = top_bar\n\t}\n}\n',
        }
        self.assertEqual(dangling_topbar_problems(ok), [])
        bad_win = {"a.txt": ok["a.txt"].replace("DHGE_v680_hub_topbar_entry", "DHGE_guides_topbar_entry")}
        self.assertTrue(dangling_topbar_problems(bad_win))
        bad_ref = {"a.txt": ok["a.txt"], "b.txt": "x = { check_variable = { DHGE_tb_compact = 1 } }\n"}
        self.assertTrue(dangling_topbar_problems(bad_ref))
        commented = {"a.txt": ok["a.txt"], "b.txt": "# DHGE_tb_compact used to live here\n"}
        self.assertEqual(dangling_topbar_problems(commented), [])

    def test_overlap_scanner(self) -> None:
        entry = (806.0, 122.0, 94.0, 31.0)
        self.assertEqual(overlap_problems(entry, [("a", (763.0, 90.0, 416.0, 30.0))], 1366, 768), [])
        self.assertTrue(overlap_problems(entry, [("b", (850.0, 140.0, 40.0, 40.0))], 1366, 768))
        self.assertTrue(overlap_problems((1340.0, 122.0, 94.0, 31.0), [], 1366, 768))


class RV1LiveTree(unittest.TestCase):
    def test_hub_pp_charges_never_drive_the_pool_negative(self) -> None:
        triggers: dict[str, str] = {}
        for p in sorted((MOD / "common" / "scripted_triggers").glob("DHGE_v680_*.txt")):
            triggers.update(trigger_bodies(read(p)))
        files = sorted((MOD / "common" / "scripted_guis").glob("DHGE_v680_*.txt"))
        self.assertEqual(len(files), 4)
        priced = 0
        for p in files:
            text = read(p)
            priced += len(re.findall(r"add_political_power\s*=\s*-\d", text)) + len(ACTIVATE_RE.findall(text))
            with self.subTest(file=p.name):
                self.assertEqual(pp_charge_problems(text, triggers), [])
        self.assertGreater(priced, 100)

    def test_removed_topbar_entries_leave_nothing_behind(self) -> None:
        texts = mod_sgui_texts()
        for sub in ("scripted_effects", "scripted_triggers", "scripted_localisation", "on_actions"):
            for p in sorted((MOD / "common" / sub).glob("*.txt")):
                texts[f"{sub}/{p.name}"] = read(p)
        self.assertEqual(dangling_topbar_problems(texts), [])
        self.assertIn(HUB_ENTRY, topbar_windows_in(mod_sgui_texts()))

    def test_hub_entry_clears_the_top_bar_at_four_sizes(self) -> None:
        # The DH extension panel is the obstacle the hub entry sits next to: without it the scene is incomplete.
        self.assertIn("dh_topbar_extension_panel_window", fit.top_windows("interface/_Topbar.gui"))
        for W, H in SCREENS:
            rects = mod_topbar_rects(W, H)
            entry = rects.pop(HUB_ENTRY)
            others = list(fit.topbar_obstacles(W, H)) + sorted(rects.items())
            with self.subTest(width=W):
                self.assertEqual(overlap_problems(entry, others, W, H), [])


if __name__ == "__main__":
    unittest.main()
