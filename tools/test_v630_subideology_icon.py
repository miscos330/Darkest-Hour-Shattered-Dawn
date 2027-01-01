"""v6.3.0: leader sub-ideology badge on the politics tab and the selected-country (diplomacy) view.

Checks that every leader ideology in common/ideologies/00_ideologies.txt resolves through
DHGE_GetSubideologyIcon / _Name / _Desc to a registered 66x68 sprite and to EN + CN text,
that both scripted GUI windows are live, and that the badge windows sit where the layout
analysis put them (no overlap with portraits or other politics-tab widgets).

    python -X utf8 tools/test_v630_subideology_icon.py
"""

from __future__ import annotations

import re
import struct
import sys
import unittest
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from _paths import DEFAULT_DH_DIR, DEFAULT_GAME_DIR, HAS_GAME, skip_unless_worktree_eol  # noqa: E402

MOD = PROJECT_ROOT / "mod"
STANDALONE_BASE = PROJECT_ROOT / "release_standalone" / "ShatteredDawn"
IDEOLOGIES = MOD / "common" / "ideologies" / "00_ideologies.txt"
SLOC = MOD / "common" / "scripted_localisation" / "DHGE_v630_subideology_icon_loc.txt"
SGUI = MOD / "common" / "scripted_guis" / "_Subideologies_scripted_gui.txt"
GUI = MOD / "interface" / "_Subideologies.gui"
POLITICS_GUI = MOD / "interface" / "countrypoliticsview.gui"
DIPLO_GUI = MOD / "interface" / "countrydiplomacyview.gui"
COALITION_GUI = MOD / "interface" / "DHGE_coalition.gui"
LOC = {
    "english": MOD / "localisation" / "english" / "DHGE_v630_subideology_l_english.yml",
    "simp_chinese": MOD / "localisation" / "simp_chinese" / "DHGE_v630_subideology_l_simp_chinese.yml",
}
BADGE_SIZE = (66, 68)
DEFINED_TEXTS = ("DHGE_GetSubideologyIcon", "DHGE_GetSubideologyName", "DHGE_GetSubideologyDesc")
# Groups added in v7.1.0. Their <group>_noun texts are adjectives ("Conservative Democratic"), so the badge name uses the plain key.
PLAIN_NAME_GROUPS = ("conservative", "despotism_group", "esoteric_nazism", "national_socialism_group", "social_democrat")


def _strip_comments(text: str) -> str:
    return re.sub(r"#[^\n]*", "", text)


def _block(text: str, open_idx: int) -> str:
    """Body of the brace block whose '{' is at or after open_idx."""
    start = text.index("{", open_idx)
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[start + 1 : i]
    raise ValueError("unbalanced braces")


def leader_ideologies() -> dict[str, str]:
    """sub-ideology -> ideology group, in file order."""
    text = _strip_comments(IDEOLOGIES.read_text(encoding="utf-8-sig"))
    tokens = re.findall(r"[{}=]|[^\s{}=]+", text)
    out: dict[str, str] = {}
    path: list[str] = []
    for i, tok in enumerate(tokens):
        if tok == "{":
            path.append(tokens[i - 2] if i >= 2 and tokens[i - 1] == "=" else "")
        elif tok == "}":
            path.pop()
        elif (
            len(path) == 3
            and path[0] == "ideologies"
            and path[2] == "types"
            and tokens[i + 1 : i + 3] == ["=", "{"]
        ):
            out[tok] = path[1]
    return out


def defined_text_entries(text: str, name: str) -> list[tuple[str, str, str]]:
    """[(trigger_name, trigger_value, localization_key)] of one defined_text."""
    text = _strip_comments(text)
    m = re.search(r"defined_text\s*=\s*\{\s*name\s*=\s*" + re.escape(name) + r"\b", text)
    if not m:
        return []
    body = _block(text, m.start())
    entries = []
    for tm in re.finditer(r"\btext\s*=\s*\{", body):
        tb = _block(body, tm.start())
        trig = re.search(r"trigger\s*=\s*\{\s*(\w+)\s*=\s*(\w+)\s*\}", tb)
        key = re.search(r"localization_key\s*=\s*\"?(\w+)\"?", tb)
        entries.append((trig.group(1) if trig else "", trig.group(2) if trig else "", key.group(1) if key else ""))
    return entries


def gfx_roots() -> list[Path]:
    """vanilla < DH base < mod. The DH base is the Workshop item or, without it, the merged standalone tree."""
    base = DEFAULT_DH_DIR if DEFAULT_DH_DIR.is_dir() else STANDALONE_BASE
    return [r for r in (DEFAULT_GAME_DIR, base, MOD) if r.is_dir()]


def sprite_table(roots: list[Path]) -> dict[str, str]:
    tex: dict[str, str] = {}
    for root in roots:
        iface = root / "interface"
        if not iface.is_dir():
            continue
        for fp in sorted(iface.rglob("*.gfx")):
            raw = _strip_comments(fp.read_text(encoding="utf-8", errors="replace"))
            for m in re.finditer(r"spriteType\s*=\s*\{", raw):
                body = _block(raw, m.start())
                nm = re.search(r'\bname\s*=\s*"([^"]+)"', body)
                tf = re.search(r'\btexturefile\s*=\s*"([^"]+)"', body, re.I)
                if nm and tf:
                    tex[nm.group(1)] = tf.group(1).replace("\\", "/").replace("//", "/")
    return tex


def find_texture(rel: str, roots: list[Path]) -> Path | None:
    stem = rel.rsplit(".", 1)[0]
    for root in reversed(roots):
        for cand in (rel, stem + ".dds"):
            p = root / cand
            if p.is_file():
                return p
    return None


def dds_size(path: Path) -> tuple[int, int]:
    head = path.read_bytes()[:20]
    height, width = struct.unpack("<II", head[12:20])
    return width, height


def loc_keys(lang: str) -> dict[str, str]:
    keys: dict[str, str] = {}
    for root in (STANDALONE_BASE, MOD):
        ldir = root / "localisation"
        if not ldir.is_dir():
            continue
        for fp in ldir.rglob(f"*_l_{lang}.yml"):
            for line in fp.read_text(encoding="utf-8-sig", errors="replace").splitlines():
                m = re.match(r'^\s+([A-Za-z0-9_.\-]+):\d*\s*"(.*)"', line)
                if m:
                    keys[m.group(1)] = m.group(2)
    return keys


def gui_window(text: str, name: str) -> str:
    m = re.search(r'containerWindowType\s*=\s*\{\s*name\s*=\s*"' + re.escape(name) + '"', text)
    if not m:
        raise AssertionError(f"window {name} not found")
    return _block(text, m.start())


def element(text: str, name: str) -> str:
    m = re.search(r'(?:iconType|instantTextboxType|containerWindowType|buttonType)\s*=\s*\{\s*name\s*=\s*"' + re.escape(name) + '"', text)
    if not m:
        raise AssertionError(f"element {name} not found")
    return _block(text, m.start())


def pos_of(body: str) -> tuple[int, int]:
    m = re.search(r"position\s*=\s*\{\s*x\s*=\s*(-?\d+)\s*y\s*=\s*(-?\d+)\s*\}", body)
    assert m, body[:200]
    return int(m.group(1)), int(m.group(2))


def size_of(body: str) -> tuple[int, int]:
    m = re.search(r"size\s*=\s*\{\s*width\s*=\s*(\d+)\s*height\s*=\s*(\d+)\s*\}", body)
    assert m, body[:200]
    return int(m.group(1)), int(m.group(2))


def scale_of(body: str) -> float:
    m = re.search(r"\bscale\s*=\s*([\d.]+)", body)
    return float(m.group(1)) if m else 1.0


def overlaps(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> bool:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah


class SubideologyIconLoc(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.ideos = leader_ideologies()
        cls.groups = sorted(set(cls.ideos.values()))
        cls.sloc = SLOC.read_text(encoding="utf-8")

    def test_ideology_list_parsed(self) -> None:
        self.assertEqual(len(self.ideos), 105, "00_ideologies.txt changed: update the v6.3.0 badge scripted loc")
        self.assertEqual(self.groups, sorted(("authoritarian", "communist", "democratic", "fascist", "socialist") + PLAIN_NAME_GROUPS))

    def test_every_leader_ideology_has_one_entry_per_defined_text(self) -> None:
        expect = {
            "DHGE_GetSubideologyIcon": (lambda s: f"GFX_ideology_{s}", lambda g: f"GFX_ideology_{g}_group"),
            "DHGE_GetSubideologyName": (lambda s: s, lambda g: g if g in PLAIN_NAME_GROUPS else f"{g}_noun"),
            "DHGE_GetSubideologyDesc": (lambda s: f"{s}_desc", lambda g: "DHGE_v630_SUBIDEOLOGY_GROUP_DESC"),
        }
        for name, (sub_key, group_key) in expect.items():
            with self.subTest(defined_text=name):
                entries = defined_text_entries(self.sloc, name)
                leader = [(v, k) for t, v, k in entries if t == "has_country_leader_ideology"]
                gov = [(v, k) for t, v, k in entries if t == "has_government"]
                self.assertEqual(len(entries), len(leader) + len(gov), f"{name}: unexpected trigger type")
                self.assertEqual(sorted(v for v, _ in leader), sorted(self.ideos), f"{name}: leader coverage")
                self.assertEqual(len(leader), len(set(v for v, _ in leader)), f"{name}: duplicate entry")
                for v, k in leader:
                    self.assertEqual(k, sub_key(v), f"{name}: {v}")
                self.assertEqual(sorted(v for v, _ in gov), self.groups, f"{name}: group fallback coverage")
                for v, k in gov:
                    self.assertEqual(k, group_key(v), f"{name}: {v}")
                # A group fallback must come after every leader entry of its own group, or it would shadow them.
                # Another group's fallback cannot: the country leader belongs to the ruling ideology group.
                at = {v: i for i, (_, v, _) in enumerate(entries)}
                self.assertEqual([v for v, g in self.ideos.items() if at[v] > at[g]], [], f"{name}: shadowed by the group fallback")

    def test_defined_text_names_unique_in_mod(self) -> None:
        seen: dict[str, list[str]] = {}
        for fp in (MOD / "common" / "scripted_localisation").glob("*.txt"):
            for m in re.finditer(r"(?m)^\s*name\s*=\s*(\w+)", _strip_comments(fp.read_text(encoding="utf-8-sig", errors="replace"))):
                if m.group(1) in DEFINED_TEXTS:
                    seen.setdefault(m.group(1), []).append(fp.name)
        for name in DEFINED_TEXTS:
            self.assertEqual(seen.get(name), [SLOC.name], name)

    def test_every_badge_sprite_registered_and_66x68(self) -> None:
        roots = gfx_roots()
        sprites = sprite_table(roots)
        have_base = DEFAULT_DH_DIR.is_dir() or STANDALONE_BASE.is_dir()
        names = [k for _, _, k in defined_text_entries(self.sloc, "DHGE_GetSubideologyIcon")]
        self.assertEqual(len(names), 105 + 10)
        missing, bad_size, no_texture = [], [], []
        for n in names + ["GFX_ideology_unknown"]:
            if n not in sprites:
                missing.append(n)
                continue
            tex = find_texture(sprites[n], roots)
            if tex is None:
                if have_base:
                    no_texture.append(f"{n} -> {sprites[n]}")
                continue
            if tex.suffix.lower() == ".dds" and dds_size(tex) != BADGE_SIZE:
                bad_size.append(f"{n}: {dds_size(tex)}")
        self.assertEqual(missing, [], "unregistered sprites")
        self.assertEqual(no_texture, [], "texture file not found")
        self.assertEqual(bad_size, [], "badge sprite is not 66x68")
        # The diplomacy-view backdrop the badge window reuses is a vanilla sprite.
        if HAS_GAME:
            self.assertIn("GFX_diplo_upper_win_bg", sprites)

    def test_name_and_desc_keys_exist_in_both_languages(self) -> None:
        keys = {}
        for name in ("DHGE_GetSubideologyName", "DHGE_GetSubideologyDesc"):
            keys[name] = [k for _, _, k in defined_text_entries(self.sloc, name)]
        for lang in LOC:
            have = loc_keys(lang)
            with self.subTest(lang=lang):
                missing = sorted({k for ks in keys.values() for k in ks if k not in have})
                self.assertEqual(missing, [])
                for k in ("DHGE_v630_SUBIDEOLOGY_TT", "DHGE_v630_SUBIDEOLOGY_GROUP_DESC"):
                    self.assertIn(k, have)
                self.assertIn("[This.DHGE_GetSubideologyName]", have["DHGE_v630_SUBIDEOLOGY_TT"])
                self.assertIn("[This.DHGE_GetSubideologyDesc]", have["DHGE_v630_SUBIDEOLOGY_TT"])

    def test_loc_files_format_and_wording(self) -> None:
        for lang, fp in LOC.items():
            raw = fp.read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), f"{fp.name}: BOM")
            text = raw.decode("utf-8-sig")
            self.assertTrue(text.startswith(f"l_{lang}:\n"), fp.name)
            for bad in (r"\bTNO\b", r"\bKR\b", r"\bKX\b", r"\bAI\b", "人工智能", r"\bGPT\b", r"\bClaude\b", r"\bGemini\b"):
                self.assertIsNone(re.search(bad, text), f"{fp.name}: {bad}")
            if lang == "simp_chinese":
                body = "\n".join(line for line in text.splitlines()[1:])
                self.assertRegex(body, r"[一-鿿]", "CN file has no Chinese text")


class SubideologyIconGui(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.sgui_raw = SGUI.read_bytes()
        cls.sgui = _strip_comments(cls.sgui_raw.decode("utf-8-sig"))
        cls.gui_raw = GUI.read_bytes()
        cls.gui = _strip_comments(cls.gui_raw.decode("utf-8-sig"))

    def _sgui_window(self, name: str) -> str:
        m = re.search(r"(?m)^\s*" + re.escape(name) + r"\s*=\s*\{", self.sgui)
        self.assertIsNotNone(m, f"{name} is not active in {SGUI.name}")
        return _block(self.sgui, m.start())

    def test_scripted_windows_active(self) -> None:
        for name, ctx, parent in (
            ("subideology_icons_window", "player_context", "politics_tab"),
            ("subideology_icons_diplomacy_window", "selected_country_context", "selected_country_view"),
        ):
            with self.subTest(window=name):
                body = self._sgui_window(name)
                self.assertRegex(body, r"context_type\s*=\s*" + ctx)
                self.assertRegex(body, r'window_name\s*=\s*"' + name + '"')
                self.assertRegex(body, r"parent_window_token\s*=\s*" + parent + r"\b")
                self.assertRegex(body, r"ai_enabled\s*=\s*\{\s*always\s*=\s*no\s*\}")
                self.assertRegex(body, r'subideology_icon\s*=\s*\{\s*image\s*=\s*"\[This\.DHGE_GetSubideologyIcon\]"')
                gui_window(self.gui, name)
        self.assertNotIn("GetSubideologyIcon]", re.sub(r"DHGE_GetSubideologyIcon", "", self.sgui))

    @skip_unless_worktree_eol()
    def test_crlf_kept(self) -> None:
        for fp in (SGUI, GUI, SLOC):
            raw = fp.read_bytes()
            self.assertEqual(raw.count(b"\n"), raw.count(b"\r\n"), f"{fp.name}: mixed line endings")

    def test_politics_badge_replaces_group_emblem_cell(self) -> None:
        # Live test 2026-12-19: at x=450 y=134 the badge covered the party list right of the pie chart.
        # It now sits in the group emblem cell, over a repaint of the panel background.
        win = gui_window(self.gui, "subideology_icons_window")
        x, y = pos_of(win)
        w, h = size_of(win)
        self.assertRegex(win, r"clipping\s*=\s*yes", "the panel repaint must be clipped to the emblem cell")
        pol = _strip_comments(POLITICS_GUI.read_text(encoding="utf-8-sig", errors="replace"))
        fx, fy = pos_of(element(pol, "pol_faction_icon"))
        bgx, bgy = pos_of(element(pol, "pol_view_bg"))
        # v7.1.0 draws the emblem and the badge at 0.78; the badge (x=2 in its window) keeps the emblem's column.
        emblem_scale = scale_of(element(pol, "pol_faction_icon"))
        self.assertEqual((x, y), (fx - 2, fy - 2))
        self.assertEqual(emblem_scale, 0.78)
        self.assertGreaterEqual(x + w, fx + BADGE_SIZE[0] * emblem_scale, "emblem shows right of the repaint")
        # The last 1.04 px of the emblem (its faint lower edge) stay below the repaint.
        self.assertLessEqual(fy + BADGE_SIZE[1] * emblem_scale - (y + h), 1.05, "emblem shows below the repaint")
        cell = element(win, "subideology_cell_bg")
        self.assertRegex(cell, r'spriteType\s*=\s*"GFX_pol_view_bg"')
        self.assertEqual(pos_of(cell), (bgx - x, bgy - y))
        icon = element(win, "subideology_icon")
        self.assertIn("pdx_tooltip", icon)
        self.assertNotIn("alwaystransparent", icon, "tooltip needs a hit-testable icon")
        ix, iy = pos_of(icon)
        self.assertEqual((scale_of(icon), x + ix), (emblem_scale, fx), "badge must sit on the emblem")
        self.assertTrue(0 <= ix and ix + BADGE_SIZE[0] * emblem_scale <= w and 0 <= iy and iy + BADGE_SIZE[1] * emblem_scale <= h)
        badge = (x, y, w, h)
        px, py = pos_of(element(pol, "political_pie_chart"))
        ox, oy = pos_of(element(element(pol, "political_pie_chart"), "pol_view_bg"))
        rx, ry = pos_of(element(pol, "ruling_party_info"))
        tx, ty = pos_of(element(element(pol, "ruling_party_info"), "ideology"))
        lx, ly = pos_of(element(pol, "leader"))
        chart = element(pol, "chart_explanation")
        cx, cy = pos_of(chart)
        gx, gy = pos_of(chart[chart.index('"parties_grid"'):])
        neighbours = {
            "leader portrait": (lx, ly, 156, 210),
            "party pie chart": (px + ox, py + oy, 75, 75),
            "ideology and election text": (rx + tx, ry + ty, 120, 45),
            # the party list sits right of the pie chart (where v6.3.0 first put the badge)
            "party list": (cx + gx, cy + gy, *size_of(chart)),
        }
        for label, rect in neighbours.items():
            self.assertFalse(overlaps(badge, rect), f"badge {badge} overlaps {label} {rect}")

    def test_diplomacy_badge_replaces_group_emblem_cell(self) -> None:
        win = gui_window(self.gui, "subideology_icons_diplomacy_window")
        x, y = pos_of(win)
        w, h = size_of(win)
        self.assertNotRegex(win, r"clipping\s*=\s*no", "the panel repaint must be clipped to the emblem cell")
        icon = element(win, "subideology_icon")
        cell = element(win, "subideology_cell_bg")
        self.assertIn("pdx_tooltip", icon)
        self.assertRegex(cell, r'spriteType\s*=\s*"GFX_diplo_upper_win_bg"')
        self.assertLess(win.index("subideology_cell_bg"), win.index('"subideology_icon"'), "background must be drawn first")

        dip = _strip_comments(DIPLO_GUI.read_text(encoding="utf-8-sig", errors="replace"))
        info = element(dip, "country_info")
        vx, vy = pos_of(element(info, "ideology_icon"))
        bx, by = pos_of(element(info, "diplo_upper_win_bg"))
        nx, _ = pos_of(element(info, "country_name"))
        ix, iy = pos_of(icon)
        cx, cy = pos_of(cell)
        self.assertEqual((x + ix, y + iy), (vx, vy), "badge must sit on the vanilla ideology_icon slot")
        self.assertEqual((x + cx, y + cy), (bx, by), "repainted panel must line up with diplo_upper_win_bg")
        self.assertLessEqual(x, vx)
        self.assertGreaterEqual(x + w, vx + BADGE_SIZE[0])
        self.assertGreaterEqual(y + h, vy + BADGE_SIZE[1])
        self.assertLessEqual(x + w, nx, "repaint would cover the country name")


if __name__ == "__main__":
    unittest.main(verbosity=2)
