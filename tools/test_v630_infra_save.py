"""v6.3.0 old-save notice: static checks for the save-generation marker and its banner.

The marker (global.DHGE_save_generation) is set only by on_startup, so a save made before the marker
existed never has it; the player-only scripted GUI shows a one-time banner on such a save.

Run: python -X utf8 tools/test_v630_infra_save.py
"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from _paths import HAS_GAME, resolve_hoi4_game_dir, skip_unless_assets, skip_unless_worktree_eol  # noqa: E402
from pdx_parser import check_brace_balance, children_of, first_scalar, get_nodes, parse_file, strip_quotes, walk_nodes  # noqa: E402

REPO = SCRIPT_DIR.parent
MOD = REPO / "mod"
VANILLA = resolve_hoi4_game_dir()

ON_ACTIONS = MOD / "common/on_actions/DHGE_v630_save_marker_on_actions.txt"
SGUI = MOD / "common/scripted_guis/DHGE_v630_save_notice_gui.txt"
GUI = MOD / "interface/DHGE_v630_save_notice.gui"
LOC = {
    "english": MOD / "localisation/english/DHGE_v630_save_notice_l_english.yml",
    "simp_chinese": MOD / "localisation/simp_chinese/DHGE_v630_save_notice_l_simp_chinese.yml",
}
WINDOW = "DHGE_v630_save_notice_window"
MARKER = "global.DHGE_save_generation"
DISMISS_FLAG = "DHGE_v630_save_notice_dismissed"
DIRTY = "global.DHGE_v630_save_notice_dirty"
SCREENS = ((1366, 768), (1600, 900), (1920, 1080), (2560, 1440))
_LOC_RX = re.compile(r'^\s+([A-Za-z0-9_.\-]+):\d*\s+"(.*)"\s*$')
_FORBIDDEN_WORDS = re.compile(r"\b(TNO|KR|KX)\b|\bAI\b|ChatGPT|Claude|Gemini|LLM", re.IGNORECASE)


def _sgui_window():
    for root in parse_file(SGUI):
        if root.key == "scripted_gui":
            for w in children_of(root):
                if w.key == WINDOW:
                    return w
    raise AssertionError(f"{SGUI.name}: no {WINDOW}")


def _gui_window():
    for top in parse_file(GUI):
        if top.key and top.key.lower() == "guitypes":
            for c in children_of(top):
                if c.key == "containerWindowType" and strip_quotes(first_scalar(children_of(c), "name")) == WINDOW:
                    return c
    raise AssertionError(f"{GUI.name}: no containerWindowType {WINDOW}")


def _loc(lang: str) -> dict[str, str]:
    raw = LOC[lang].read_bytes()
    if not raw.startswith(b"\xef\xbb\xbf"):
        raise AssertionError(f"{LOC[lang].name} must start with a UTF-8 BOM")
    text = raw.decode("utf-8-sig")
    lines = text.splitlines()
    if lines[0].strip() != f"l_{lang}:":
        raise AssertionError(f"{LOC[lang].name}: header must be l_{lang}:")
    out = {}
    for ln in lines[1:]:
        m = _LOC_RX.match(ln)
        if m:
            out[m.group(1)] = m.group(2)
    return out


def _gui_text_keys() -> set[str]:
    keys = set()
    for n in walk_nodes(parse_file(GUI)):
        if n.key in ("text", "buttonText", "pdx_tooltip") and isinstance(n.value, str):
            keys.add(strip_quotes(n.value))
    return keys


def _gui_sprites() -> set[str]:
    out = set()
    for n in walk_nodes(parse_file(GUI)):
        if n.key in ("spriteType", "quadTextureSprite") and isinstance(n.value, str):
            out.add(strip_quotes(n.value))
    return out


def _defined_sprites(names: set[str]) -> dict[str, Path]:
    found: dict[str, Path] = {}
    roots = [MOD / "interface"]
    if HAS_GAME:
        roots.append(VANILLA / "interface")
    for root in roots:
        for p in sorted(root.rglob("*.gfx")):
            txt = p.read_text(encoding="utf-8-sig", errors="replace")
            for nm in names - found.keys():
                if re.search(r'name\s*=\s*"?' + re.escape(nm) + r'"?\s', txt):
                    found[nm] = p
            if found.keys() >= names:
                return found
    return found


def _ymd(s: str) -> tuple[int, int, int]:
    parts = [int(x) for x in s.split(".")[:3]]
    return parts[0], parts[1], parts[2]


class Parse(unittest.TestCase):
    def test_files_parse(self) -> None:
        for p in (ON_ACTIONS, SGUI, GUI):
            with self.subTest(file=p.name):
                ok, errs = check_brace_balance(p.read_text(encoding="utf-8-sig"))
                self.assertTrue(ok, errs)
                self.assertTrue(parse_file(p))

    def test_script_files_are_ascii_without_bom(self) -> None:
        for p in (ON_ACTIONS, SGUI, GUI):
            raw = p.read_bytes()
            with self.subTest(file=p.name):
                self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
                raw.decode("ascii")

    @skip_unless_worktree_eol()
    def test_script_files_are_lf(self) -> None:
        for p in (ON_ACTIONS, SGUI, GUI):
            with self.subTest(file=p.name):
                self.assertNotIn(b"\r\n", p.read_bytes(), "neighbouring files use LF")


class Marker(unittest.TestCase):
    def test_on_startup_sets_marker_then_bumps_dirty(self) -> None:
        nodes = parse_file(ON_ACTIONS)
        hooks = [h for oa in get_nodes(nodes, "on_actions") for h in children_of(oa)]
        self.assertEqual([h.key for h in hooks], ["on_startup"], "only on_startup; zero on_daily")
        effects = [c for e in get_nodes(children_of(hooks[0]), "effect") for c in children_of(e)]
        got = [(n.key, {c.key: c.value for c in children_of(n)}) for n in effects]
        self.assertEqual(got, [("set_variable", {MARKER: "2"}), ("add_to_variable", {DIRTY: "1"})])

    def test_marker_is_only_written_here(self) -> None:
        writers = []
        for sub in ("common", "events", "history"):
            for p in (MOD / sub).rglob("*.txt"):
                if p == ON_ACTIONS:
                    continue
                if "DHGE_save_generation" in p.read_text(encoding="utf-8-sig", errors="replace"):
                    writers.append(p.relative_to(MOD).as_posix())
        allowed = {SGUI.relative_to(MOD).as_posix()}
        self.assertEqual(set(writers) - allowed, set(), "another file touches the save marker")


class NoticeGui(unittest.TestCase):
    def test_player_only_top_bar_window(self) -> None:
        kids = children_of(_sgui_window())
        self.assertEqual(first_scalar(kids, "context_type"), "player_context")
        self.assertEqual(strip_quotes(first_scalar(kids, "window_name")), WINDOW)
        self.assertEqual(first_scalar(kids, "parent_window_token"), "top_bar")
        ai = get_nodes(kids, "ai_enabled")
        self.assertTrue(ai and first_scalar(children_of(ai[0]), "always") == "no")
        vis = children_of(get_nodes(kids, "visible")[0])
        self.assertEqual(first_scalar(vis, "is_ai"), "no")

    def test_parent_window_exists(self) -> None:
        # top_bar is the engine token for the topbar window; the mod's topbar.gui must keep it full-screen,
        # because the banner is centred against that frame.
        tops = {}
        for top in parse_file(MOD / "interface/topbar.gui"):
            if top.key and top.key.lower() == "guitypes":
                for c in children_of(top):
                    if c.key == "containerWindowType":
                        tops[strip_quotes(first_scalar(children_of(c), "name"))] = c
        self.assertIn("topbar", tops)
        size = {c.key: c.value for c in children_of(get_nodes(children_of(tops["topbar"]), "size")[0])}
        self.assertEqual(size, {"width": "100%%", "height": "100%%"})
        other = 0
        for p in (MOD / "common/scripted_guis").glob("*.txt"):
            if p != SGUI and re.search(r"parent_window_token\s*=\s*top_bar\b", p.read_text(encoding="utf-8-sig", errors="replace")):
                other += 1
        self.assertGreater(other, 0, "no other scripted GUI uses the top_bar token")

    def test_visible_checks_marker_and_dismiss_flag(self) -> None:
        vis = get_nodes(children_of(_sgui_window()), "visible")[0]
        nots = [n for n in children_of(vis) if n.key == "NOT"]
        flags = [first_scalar(children_of(n), "has_global_flag") for n in nots]
        self.assertIn(DISMISS_FLAG, flags)
        cvs = [c for n in nots for c in children_of(n) if c.key == "check_variable"]
        self.assertEqual(len(cvs), 1)
        kv = {c.key: c.value for c in children_of(cvs[0])}
        self.assertEqual(kv, {"var": MARKER, "value": "2", "compare": "greater_than_or_equals"})

    def test_every_click_dismisses_and_matches_a_button(self) -> None:
        effects = children_of(get_nodes(children_of(_sgui_window()), "effects")[0])
        clicks = {e.key for e in effects}
        buttons = {
            strip_quotes(first_scalar(children_of(n), "name"))
            for n in walk_nodes(parse_file(GUI))
            if n.key == "buttonType"
        }
        self.assertEqual(clicks, {b + "_click" for b in buttons})
        self.assertEqual(first_scalar(children_of(_sgui_window()), "dirty"), DIRTY)
        for e in effects:
            with self.subTest(effect=e.key):
                self.assertEqual(first_scalar(children_of(e), "set_global_flag"), DISMISS_FLAG)
                bumps = [c for c in children_of(e) if c.key == "add_to_variable"]
                self.assertEqual([{k.key: k.value for k in children_of(b)} for b in bumps], [{DIRTY: "1"}])

    def test_start_day_grace_covers_every_bookmark(self) -> None:
        """Each bookmark start date falls in exactly one OR branch, whose date threshold is its first day."""
        vis = get_nodes(children_of(_sgui_window()), "visible")[0]
        ors = [n for n in children_of(vis) if n.key == "OR"]
        self.assertEqual(len(ors), 1)
        branches = []
        for a in children_of(ors[0]):
            lo, hi, after = (0, 0, 0), (9999, 12, 31), None
            for c in children_of(a):
                if c.key == "has_start_date" and c.op == ">":
                    lo = _ymd(c.value)
                elif c.key == "has_start_date" and c.op == "<":
                    hi = _ymd(c.value)
                elif c.key == "date" and c.op == ">":
                    after = _ymd(c.value)
            branches.append((lo, hi, after))
        dates = []
        for p in (MOD / "common/bookmarks").glob("*.txt"):
            dates += [_ymd(m) for m in re.findall(r"^\s*date\s*=\s*(\d+\.\d+\.\d+)", p.read_text(encoding="utf-8-sig"), re.M)]
        self.assertTrue(dates)
        for d in set(dates):
            hits = [b for b in branches if b[0] < d < b[1]]
            with self.subTest(bookmark=d):
                self.assertEqual(len(hits), 1)
                after = hits[0][2]
                self.assertIsNotNone(after)
                self.assertTrue(d < after <= (d[0], d[1], d[2] + 1), f"grace ends {after}, start {d}")


class Localisation(unittest.TestCase):
    def test_every_gui_key_in_both_languages(self) -> None:
        keys = _gui_text_keys()
        self.assertTrue(keys)
        for lang in LOC:
            loc = _loc(lang)
            with self.subTest(lang=lang):
                self.assertEqual(keys - loc.keys(), set())
                self.assertEqual(loc.keys() - keys, set(), "unused keys")
                for k, v in loc.items():
                    self.assertTrue(v.strip(), k)
                    self.assertIsNone(_FORBIDDEN_WORDS.search(v), f"{k}: {v}")

    def test_chinese_is_chinese(self) -> None:
        for k, v in _loc("simp_chinese").items():
            with self.subTest(key=k):
                self.assertRegex(v, r"[一-鿿]")


class Sprites(unittest.TestCase):
    def test_sprites_exist(self) -> None:
        names = _gui_sprites()
        self.assertTrue(names)
        found = _defined_sprites(names)
        missing = names - found.keys()
        if missing and not HAS_GAME:
            self.skipTest(f"game install missing; cannot look up {sorted(missing)}")
        self.assertEqual(missing, set())


@skip_unless_assets(game=True, standalone=True)
class Layout(unittest.TestCase):
    """Uses the top-bar scene and text measurer of test_v660_gui_fit."""

    @classmethod
    def setUpClass(cls) -> None:
        import test_v660_gui_fit as fit

        cls.fit = fit

    def _rect(self, W: int, H: int):
        x, y, w, h, _ = self.fit._rect(_gui_window(), W, H)
        return x, y, w, h

    def test_on_screen_and_clear_of_top_bar(self) -> None:
        for W, H in SCREENS:
            r = self._rect(W, H)
            with self.subTest(screen=(W, H)):
                self.assertTrue(r[0] >= 0 and r[1] >= 0 and r[0] + r[2] <= W and r[1] + r[3] <= H, r)
            for path, ob in self.fit.topbar_obstacles(W, H):
                with self.subTest(screen=(W, H), obstacle=path):
                    self.assertFalse(self.fit.overlap(r, ob), f"{r} vs {ob}")
            for win in self.fit.dhge_topbar_windows(W, H):
                if win["name"] == WINDOW:
                    continue
                with self.subTest(screen=(W, H), window=win["name"]):
                    self.assertFalse(self.fit.overlap(r, win["rect"]), f"{r} vs {win['rect']}")

    def test_children_inside_window(self) -> None:
        win = _gui_window()
        _, _, ww, wh = self._rect(1920, 1080)
        rects: list = []
        self.fit.subtree_rects(win, ww, wh, 0, 0, WINDOW, rects)
        for path, _typ, x, y, w, h in rects:
            with self.subTest(element=path):
                self.assertIsNotNone(w)
                self.assertTrue(x >= 0 and y >= 0 and x + w <= ww and y + h <= wh, (x, y, w, h))

    def test_text_fits(self) -> None:
        rel = "interface/" + GUI.name
        for name in ("DHGE_v630_sn_title", "DHGE_v630_sn_body"):
            with self.subTest(element=name):
                self.assertEqual(self.fit.fit_report(rel, name), [])


if __name__ == "__main__":
    unittest.main()
