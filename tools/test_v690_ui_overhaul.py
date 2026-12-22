#!/usr/bin/env python3
"""Offline gate tests for UI Overhaul Phase 1 (v6.9.0 "1930s State Archive").

Verifies:
  - Exact dimensions, formats, deterministic build, and < 1.0 MB byte budget of all 73 UI assets
  - Original backup archive & SHA-256 manifest integrity for all 33 modified textures
  - Full sprite resolution from DHGE_v690_ui_theme_loc.txt -> DHGE_v690_ui_theme.gfx -> disk PNGs
  - Zero bounding-box overlap in countrypoliticsview and DHGE_v680_hub_window
  - Zero-polling dirty guard, ai_enabled = { always = no }, strict parent-load sort order
  - Darkest Hour-only ideology triggers & unconditional fallbacks
  - Strict UTF-8 no-BOM (scripts/GUI/GFX) and single UTF-8 BOM + LF + style compliance (loc)

Run:
  python -B -X utf8 -m unittest tools/test_v690_ui_overhaul.py -v
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import unittest
from pathlib import Path
from PIL import Image

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
MOD = REPO_ROOT / "mod"
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import build_v690_ui_overhaul as builder  # noqa: E402
import check_mod  # noqa: E402
import test_v660_gui_fit as gui_fit  # noqa: E402
import test_v670_S as style  # noqa: E402
import test_v670_loc_cleanup as loc_cleanup  # noqa: E402
from pdx_parser import children_of, parse_text, strip_quotes  # noqa: E402

GFX_PATH = MOD / "interface" / "DHGE_v690_ui_theme.gfx"
GUI_PATH = MOD / "interface" / "DHGE_v690_ui_theme.gui"
SLOC_PATH = MOD / "common" / "scripted_localisation" / "DHGE_v690_ui_theme_loc.txt"
SGUI_PATH = MOD / "common" / "scripted_guis" / "DHGE_v690_ui_theme_gui.txt"
ON_ACT_PATH = MOD / "common" / "on_actions" / "DHGE_v690_ui_theme_on_actions.txt"
LOC_CN_PATH = MOD / "localisation" / "simp_chinese" / "DHGE_v690_ui_theme_l_simp_chinese.yml"
LOC_EN_PATH = MOD / "localisation" / "english" / "DHGE_v690_ui_theme_l_english.yml"
BACKUP_DIR = REPO_ROOT / "work" / "v690_ui_overhaul" / "backup"
BACKUP_MANIFEST = REPO_ROOT / "work" / "v690_ui_overhaul" / "backup_sha256.json"
ROLLBACK_DOC = REPO_ROOT / "work" / "v690_ui_overhaul" / "ROLLBACK.md"

DH_IDEOLOGIES = {"fascist", "authoritarian", "democratic", "socialist", "communist"}
VANILLA_FORBIDDEN_IDEOLOGIES = {"fascism", "communism", "neutrality"}


def _strip_comments(text: str) -> str:
    return re.sub(r"#[^\n]*", "", text)


def _overlaps(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> bool:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah


class V690ArtAndBudgetTests(unittest.TestCase):
    def test_all_73_assets_exist_exact_dims_and_under_budget(self) -> None:
        specs = builder.build_asset_specs()
        self.assertEqual(len(specs), 73)
        total_bytes = 0
        for spec in specs:
            with self.subTest(asset=spec.rel_path):
                self.assertTrue(spec.path.is_file(), f"Missing {spec.rel_path}")
                raw = spec.path.read_bytes()
                total_bytes += len(raw)
                with Image.open(spec.path) as im:
                    self.assertEqual(im.size, spec.size)
                    self.assertEqual(im.format, spec.fmt)
        self.assertLess(total_bytes, 1_000_000, f"Total art footprint {total_bytes} >= 1.0 MB")

    def test_builder_check_mode_zero_drift(self) -> None:
        self.assertEqual(builder.run_check(), 0)

    def test_locked_dimensions_and_forbidden_files_preserved(self) -> None:
        with Image.open(MOD / "gfx/interface/DHGE_redux/DHGE_redux_topbar_btn.png") as im:
            self.assertEqual(im.size, (94, 31))
        with Image.open(MOD / "gfx/interface/DHGE_redux/DHGE_startup_panel_bg.png") as im:
            self.assertEqual(im.size, (720, 580))
        # Builder script must not hardcode drive letters
        src = (SCRIPT_DIR / "build_v690_ui_overhaul.py").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"[A-Za-z]:\\", src), "Hardcoded Windows drive letter in builder")

    def test_backups_and_rollback_manifest_intact(self) -> None:
        self.assertTrue(BACKUP_MANIFEST.is_file(), "Missing backup_sha256.json")
        self.assertTrue(ROLLBACK_DOC.is_file(), "Missing ROLLBACK.md")
        manifest = json.loads(BACKUP_MANIFEST.read_text(encoding="utf-8"))
        files = manifest["files"]
        self.assertEqual(len(files), 33)
        for rel, meta in files.items():
            bak = BACKUP_DIR / rel
            cur = REPO_ROOT / rel
            self.assertTrue(bak.is_file(), f"Missing backup: {rel}")
            self.assertTrue(cur.is_file(), f"Missing live file: {rel}")
            self.assertEqual(hashlib.sha256(bak.read_bytes()).hexdigest(), meta["sha256"], rel)
            with Image.open(cur) as im:
                self.assertEqual(im.size, (meta["width"], meta["height"]), f"Dim changed: {rel}")


class V690ThemeScriptAndResolutionTests(unittest.TestCase):
    def test_all_scripted_loc_sprites_registered_and_on_disk(self) -> None:
        gfx_txt = _strip_comments(GFX_PATH.read_text(encoding="utf-8"))
        sprites: dict[str, str] = {}
        for m in re.finditer(
            r'spriteType\s*=\s*\{\s*name\s*=\s*"([^"]+)"\s*textureFile\s*=\s*"([^"]+)"\s*\}',
            gfx_txt,
            re.I,
        ):
            sprites[m.group(1)] = m.group(2)
        self.assertEqual(len(sprites), 40)

        sloc_txt = _strip_comments(SLOC_PATH.read_text(encoding="utf-8"))
        refs = re.findall(r"localization_key\s*=\s*(GFX_DHGE_theme_[A-Za-z0-9_]+)", sloc_txt)
        self.assertGreaterEqual(len(set(refs)), 40)
        for sp in sorted(set(refs)):
            self.assertIn(sp, sprites, f"Unregistered sprite {sp}")
            tex = MOD / sprites[sp]
            self.assertTrue(tex.is_file(), f"Missing texture {tex}")
            expected_size = (268, 32) if "_pol_" in sp else (236, 28)
            with Image.open(tex) as im:
                self.assertEqual(im.size, expected_size, sp)

    def test_dh_ideologies_only_and_unconditional_fallbacks(self) -> None:
        sloc_txt = _strip_comments(SLOC_PATH.read_text(encoding="utf-8"))
        govs = set(re.findall(r"has_government\s*=\s*(\w+)", sloc_txt))
        self.assertTrue(govs.issubset(DH_IDEOLOGIES), f"Non-DH ideologies found: {govs - DH_IDEOLOGIES}")
        self.assertEqual(govs, DH_IDEOLOGIES, "All 5 DH ideology groups must be covered")
        for forbidden in VANILLA_FORBIDDEN_IDEOLOGIES:
            self.assertNotRegex(sloc_txt, rf"\bhas_government\s*=\s*{forbidden}\b")

        # Verify both defined_text blocks end with an unconditional fallback text = { localization_key = ... }
        nodes = [n for n in parse_text(sloc_txt) if n.key == "defined_text"]
        self.assertEqual(len(nodes), 2)
        for n in nodes:
            kids = children_of(n)
            name = strip_quotes(next(c.value for c in kids if c.key == "name"))
            texts = [c for c in kids if c.key == "text"]
            self.assertGreaterEqual(len(texts), 20, name)
            last_keys = {c.key for c in children_of(texts[-1])}
            self.assertNotIn("trigger", last_keys, f"{name}: final fallback must be unconditional")
            self.assertIn("localization_key", last_keys, f"{name}: final fallback missing localization_key")

    def test_sgui_zero_polling_dirty_and_parent_order(self) -> None:
        # Strict file sort order after DHGE_v680_hub_gui.txt
        self.assertLess("DHGE_v680_hub_gui.txt".lower(), SGUI_PATH.name.lower())
        self.assertLess("DHGE_v680_hub_gui.txt".upper(), SGUI_PATH.name.upper())
        self.assertEqual(check_mod.check_v680_sgui_parent_order(MOD), [])

        sgui_txt = _strip_comments(SGUI_PATH.read_text(encoding="utf-8"))
        nodes = [n for n in parse_text(sgui_txt) if n.key == "scripted_gui"]
        self.assertEqual(len(nodes), 1)
        blocks = {g.key: {c.key: c for c in children_of(g)} for g in children_of(nodes[0])}
        self.assertEqual(set(blocks), {"DHGE_v690_pol_theme_sgui", "DHGE_v690_hub_theme_sgui"})

        for name, kids in blocks.items():
            with self.subTest(sgui=name):
                self.assertEqual(strip_quotes(str(kids["context_type"].value)), "player_context")
                self.assertEqual(strip_quotes(str(kids["dirty"].value)), "DHGE_v690_ui_theme_dirty")
                ai = children_of(kids["ai_enabled"])
                self.assertEqual(len(ai), 1)
                self.assertEqual(ai[0].key, "always")
                self.assertEqual(strip_quotes(str(ai[0].value)), "no")

        self.assertEqual(strip_quotes(str(blocks["DHGE_v690_pol_theme_sgui"]["parent_window_token"].value)), "politics_tab")
        self.assertEqual(strip_quotes(str(blocks["DHGE_v690_hub_theme_sgui"]["parent_window_name"].value)), "DHGE_v680_hub_window")

        # On-actions must be strictly event-driven (zero polling)
        oa_txt = _strip_comments(ON_ACT_PATH.read_text(encoding="utf-8"))
        for hook in ("on_startup", "on_ruling_party_change", "on_join_faction", "on_leave_faction"):
            self.assertRegex(oa_txt, rf"\b{hook}\s*=\s*\{{", f"Missing {hook}")
        for forbidden in ("on_daily", "on_weekly", "on_monthly"):
            self.assertNotIn(forbidden, oa_txt, f"Forbidden polling hook {forbidden}")
        self.assertIn("DHGE_v690_ui_theme_dirty", oa_txt)


class V690GeometryAndEncodingTests(unittest.TestCase):
    def test_zero_overlap_politics_tab_and_hub_window(self) -> None:
        gui_txt = _strip_comments(GUI_PATH.read_text(encoding="utf-8"))
        self.assertNotIn('shortcut = "ESCAPE"', gui_txt)
        self.assertNotIn("click_to_front", gui_txt)
        self.assertIsNone(re.search(r"[\u4e00-\u9fff]", gui_txt))

        wins = gui_fit.top_windows("interface/DHGE_v690_ui_theme.gui")
        self.assertEqual(set(wins), {"DHGE_v690_pol_theme_bar", "DHGE_v690_hub_theme_bar"})

        # Politics theme bar (218, 8, 268, 32)
        px, py, pw, ph, _ = gui_fit._rect(wins["DHGE_v690_pol_theme_bar"], 580, 900)
        pol_bar = (px, py, pw, ph)
        self.assertEqual(pol_bar, (218.0, 8.0, 268.0, 32.0))
        pol_icon = gui_fit.elem("interface/DHGE_v690_ui_theme.gui", "DHGE_v690_pol_banner_icon")["kv"]
        self.assertEqual(pol_icon.get("alwaystransparent"), "yes")

        # Measure real neighbors in countrypoliticsview, _Subideologies.gui, DHGE_coalition.gui
        cpv = gui_fit.top_windows("interface/countrypoliticsview.gui")["countrypoliticsview"]
        cpv_rects = []
        gui_fit.subtree_rects(cpv, 580, 900, 0, 0, "cpv", cpv_rects)
        by_name = {r[0]: (r[2], r[3], r[4], r[5]) for r in cpv_rects if r[4] and r[5]}

        sub_win = gui_fit.top_windows("interface/_Subideologies.gui")["subideology_icons_window"]
        sx, sy, sw, sh, _ = gui_fit._rect(sub_win, 580, 900)
        coal_win = gui_fit.top_windows("interface/DHGE_coalition.gui")["DHGE_coalition_strip_container"]
        cx, cy, cw, ch, _ = gui_fit._rect(coal_win, 580, 900)

        pol_obstacles = {
            "political_title_rendered": (25.0, 4.0, 165.0, 36.0),  # "Political" / "政治" rendered text
            "close_button": by_name["cpv/close_button"],
            "pol_faction_icon": by_name["cpv/pol_faction_icon"],
            "ruling_party_ideology": by_name["cpv/ruling_party_info/ideology"],
            "subideology_icons_window": (sx, sy, sw, sh),
            "DHGE_coalition_strip_container": (cx, cy, cw, ch),
        }
        for label, rect in pol_obstacles.items():
            with self.subTest(pol_obstacle=label):
                self.assertFalse(_overlaps(pol_bar, rect), f"pol_bar {pol_bar} overlaps {label} {rect}")

        # Hub theme bar (312, 12, 236, 28) inside 760x600 hub window
        hx, hy, hw, hh, _ = gui_fit._rect(wins["DHGE_v690_hub_theme_bar"], 760, 600)
        hub_bar = (hx, hy, hw, hh)
        self.assertEqual(hub_bar, (312.0, 12.0, 236.0, 28.0))
        hub_icon = gui_fit.elem("interface/DHGE_v690_ui_theme.gui", "DHGE_v690_hub_banner_icon")["kv"]
        self.assertEqual(hub_icon.get("alwaystransparent"), "yes")

        hub = gui_fit.top_windows("interface/DHGE_v680_hub.gui")["DHGE_v680_hub_window"]
        h_rects = []
        gui_fit.subtree_rects(hub, 760, 600, 0, 0, "hub", h_rects)
        h_by_name = {r[0]: (r[2], r[3], r[4], r[5]) for r in h_rects if r[4] and r[5]}

        hub_obstacles = {
            "DHGE_v680_hub_title_rendered": (22.0, 12.0, 140.0, 28.0),  # "破碎黎明" (80px) / "Dashboard" (99px)
            "DHGE_v680_hub_guide_btn": h_by_name["hub/DHGE_v680_hub_guide_btn"],
            "DHGE_v680_hub_close_btn": h_by_name["hub/DHGE_v680_hub_close_btn"],
            **{f"tab{i}_btn": h_by_name[f"hub/DHGE_v680_hub_tab{i}_btn"] for i in range(1, 7)},
        }
        for label, rect in hub_obstacles.items():
            with self.subTest(hub_obstacle=label):
                self.assertFalse(_overlaps(hub_bar, rect), f"hub_bar {hub_bar} overlaps {label} {rect}")
        self.assertTrue(0 <= hx and hx + hw <= 760 and 0 <= hy and hy + hh <= 600)

    def test_encoding_bom_and_loc_style_compliance(self) -> None:
        # Script/GUI/GFX: UTF-8 no BOM
        for p in (GFX_PATH, GUI_PATH, SLOC_PATH, SGUI_PATH, ON_ACT_PATH):
            raw = p.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"Unexpected BOM in {p.name}")
            raw.decode("utf-8")

        # Loc: single UTF-8 BOM, LF line endings, symmetric keys, passes test_v670_S & test_v670_loc_cleanup
        for p in (LOC_CN_PATH, LOC_EN_PATH):
            raw = p.read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), f"Missing BOM in {p.name}")
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf\xef\xbb\xbf"), f"Double BOM in {p.name}")
            self.assertNotIn(b"\r\n", raw, f"CRLF in {p.name}")

        cn = loc_cleanup.parse_paradox_yml(LOC_CN_PATH)
        en = loc_cleanup.parse_paradox_yml(LOC_EN_PATH)
        self.assertEqual(set(cn), set(en))
        self.assertGreaterEqual(len(cn), 20)
        for k in sorted(cn):
            self.assertEqual(style.style_violations(cn[k], "界面"), [], f"CN style: {k}")
            self.assertEqual(style.english_violations(en[k], "界面"), [], f"EN style: {k}")
            self.assertEqual(cn[k].count("\\n"), en[k].count("\\n"), k)


if __name__ == "__main__":
    unittest.main(verbosity=2)
