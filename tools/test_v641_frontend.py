"""Regression cases from the three RC1 bookmark screens, guide and 1950 map."""
import json
import re
import unittest

from PIL import Image
from tools.test_v660_gui_fit import BASE, MOD, box, elem, fit_report, load_loc, skip_unless_assets

GUI = "interface/frontendgamesetupview.gui"


def effective_files(folder):
    files = {p.name.lower(): p for root in (BASE, MOD) for p in (root / folder).glob("*.txt")}
    return files.values()


class BookmarkRows(unittest.TestCase):
    def test_two_bound_rows_per_scenario(self):
        for file, expected in {
            "1933": "GER SOV CHI JAP USA ENG FRA ITA --- PRC SPA POL MAN CAN RAJ TUR BRA",
            "DHGE_1938": "GER CZE POL ENG FRA SOV ITA HUN --- USA JAP CHI SPA ROM YUG LIT DNZ",
            "DHGE_1946": "USA SOV ENG FRA CHI PRC JAP UOZ --- EGR POL ITA RAJ KOR DPR VIN EGY",
            "DHGE_1950": "GER JAP USA OBG ITA SOV WJW GND --- OMK ENG CHI RBR RMO RZA SAF TMK",
        }.items():
            text = (MOD / f"common/bookmarks/{file}.txt").read_text(encoding="utf-8-sig")
            self.assertNotRegex(text, r"\bminor\s*=\s*yes")
            self.assertIn("sort_unplayed_first = no", text)
            self.assertEqual(re.findall(r'(?m)^\s*"?([A-Z]{3}|---)"?\s*=\s*\{', text), expected.split())
            self.assertEqual(len(re.findall(r"(?m)^\s*history\s*=", text)), len(expected.split()))

    def test_scenarios_are_listed_by_date_in_any_order_the_game_may_use(self):
        files = sorted((MOD / "common/bookmarks").glob("*.txt"), key=lambda p: p.name.lower())
        dates = [tuple(map(int, re.search(r"(?m)^\s*date\s*=\s*([\d.]+)", p.read_text(encoding="utf-8-sig"))[1].split(".")))
                 for p in files]
        self.assertEqual(dates, sorted(dates))
        self.assertIn((1938, 9, 28, 8), dates)

    @skip_unless_assets(standalone=True)
    def test_1938_ideas_focuses_and_texts_exist(self):
        text = (MOD / "common/bookmarks/DHGE_1938.txt").read_text(encoding="utf-8-sig")
        for kind, folder, pattern in (("ideas", "ideas", r"(?m)^\s*(\w+)\s*=\s*\{"),
                                      ("focuses", "national_focus", r"(?m)^\s*id\s*=\s*(\w+)")):
            known = set()
            for path in effective_files(f"common/{folder}"):
                known.update(re.findall(pattern, path.read_text(encoding="utf-8-sig")))
            shown = " ".join(re.findall(rf"\b{kind}\s*=\s*\{{([^}}]*)\}}", text)).split()
            self.assertTrue(shown)
            self.assertEqual([x for x in shown if x not in known], [])
        for lang in ("simp_chinese", "english"):
            loc = load_loc(lang)
            for key in re.findall(r"history = (\w+)", text):
                self.assertTrue(loc[key].strip(), key)
                self.assertEqual(fit_report(GUI, "history", text=key), [], key)

    def test_cells_fit_grid_and_do_not_cover_dossier(self):
        x, y, width, height, _ = box(GUI, "countries")
        grid = elem(GUI, "countries_grid")
        self.assertEqual(grid["chain"][-1], "countries")
        cfg = grid["kv"]
        self.assertEqual((cfg["max_slots_horizontal"], cfg["max_slots_vertical"], cfg["add_horizontal"]),
                         ("9", "2", "yes"))
        dx, dy = (int(cfg["slotsize"][k]) for k in ("width", "height"))
        self.assertLessEqual(dx * 9, width)
        self.assertLessEqual(dy * 2, height)
        self.assertLessEqual(y + height, box(GUI, "history_title")[1])
        self.assertEqual(elem(GUI, "country_name")["chain"][-1], "country_entry")
        nx, ny, nw, nh, _ = box(GUI, "country_name")
        self.assertGreaterEqual(nh, 40)
        with Image.open(MOD / "gfx/interface/DHGE_frontend/DHGE_country_card_frame.png") as im:
            self.assertTrue(nx + nw <= im.width / 2 <= dx)
            self.assertTrue(ny + nh <= im.height <= dy)
        ax, ay, _, _, _ = box(GUI, "dhge_other_atlas_overlay")
        with Image.open(MOD / "gfx/interface/DHGE_frontend/DHGE_other_countries_card.png") as im:
            self.assertTrue(x + 8 * dx <= ax < ax + im.width <= x + 9 * dx)
            self.assertLessEqual(ay + im.height, y + ny)
        for panel in ("countries_medium", "countries_mini", "more_countries"):
            left, _, w, _, _ = box(GUI, panel)
            self.assertLess(left + w, 0, panel)

    def test_map_names_and_release_decisions_agree(self):
        tags = json.loads((MOD.parent / "tools/puppet_registry.json").read_text(encoding="utf-8"))["tags"]
        loc = load_loc("simp_chinese")
        for tag, regime, cn in (("NVS", "authoritarian", "西伯利亚工业联邦"), ("TMK", "democratic", "中西伯利亚共和国")):
            for name in (tag, tag + "_" + regime):
                self.assertEqual(loc[name], cn)
                self.assertEqual(loc[name + "_DEF"], cn)
            self.assertEqual(tags[tag]["cn"], cn)
            self.assertIn(cn, loc["DHGE_v410_univ_rel_" + tag])

    @skip_unless_assets(game=True, standalone=True)
    def test_research_label_and_guide_readability(self):
        self.assertEqual(fit_report("interface/countrytechnologyview.gui", "limited_research_bonus_text"), [])
        gui = (MOD / "interface/DHGE_guides_ui.gui").read_text(encoding="utf-8-sig")
        self.assertRegex(gui, r'name\s*=\s*"DHGE_guide_body_scroll_bg"\s+quadTextureSprite\s*=\s*"GFX_DHGE_d_cabinet_slot"')
