"""Offline checks for the German national focus view and guide."""
from pathlib import Path
import re
import unittest


MOD = Path(__file__).resolve().parents[1] / "mod"


def read(path):
    return (MOD / path).read_text(encoding="utf-8-sig")


class GermanyFocusView(unittest.TestCase):
    def test_native_navigation(self):
        tree = read("common/national_focus/GER_focus.txt")
        shortcuts = re.findall(r"shortcut\s*=\s*\{\s*name\s*=\s*(\w+)\s+target\s*=\s*(\w+)\s*\}", tree)
        self.assertEqual([target for _, target in shortcuts], [
            "GER_Chancellor_Hitler", "GER_The_Economic_Recovery_Policy",
            "GER_Reichswehr", "GER_Reichsmarine", "GER_Reichsluftfahrtministerium",
        ])
        gui = read("interface/nationalfocusview.gui")
        item = gui.split('name = "focus_tree_shortcut_item"')[1].split('name = "focus_tree_filter_show_rest"')[0]
        for widget in ("focus_button", "shortcut_button", "name"):
            self.assertIn(f'name = "{widget}"', item)
        for key, target in shortcuts:
            self.assertRegex(tree, rf"\bfocus\s*=\s*\{{\s*id\s*=\s*{target}\b")
            for lang in ("english", "simp_chinese"):
                loc = read(f"localisation/{lang}/GER_l_{lang}.yml")
                self.assertRegex(loc, rf'(?m)^\s*{key}:0 "[^"]+"$')

    def test_cabinet_art(self):
        tree = read("common/national_focus/GER_focus.txt")
        icons = dict(re.findall(r"id = DHGE_GER_v35_ic_(\w+)(?:\s+allow_branch = \{[^}]*\})?\s+icon = (GFX_\w+)", tree))
        self.assertEqual(icons["goebbels_1"], "GFX_DHGE_GT_P_GER_A_Loudspeaker_in_Every_House")
        self.assertEqual(icons["schacht_3"], "GFX_DHGE_GT_E_GENERIC_Gold")
        self.assertFalse([i for i in icons.values() if i.endswith("GENERIC_Parliament")])
        sprites = read("interface/DHGE_v670_ger_goals.gfx")
        shine = sprites
        for icon in set(icons.values()):
            path = re.search(rf'name = "{icon}"\s+texturefile = "([^"]+)"', sprites, re.I)
            self.assertIsNotNone(path, icon)
            self.assertTrue((MOD / path[1]).is_file(), path[1])
            self.assertIn(f'"{icon}_shine"', shine)

    def test_weimar_modes_and_progress(self):
        routing = read("common/scripted_localisation/DHGE_v250_ui_loc.txt")
        step = routing.split("name = DHGE_Step_GER_3_1")[1].split("defined_text")[0]
        self.assertIn("has_country_flag = DHGE_rt_GER_wei_active", step)
        self.assertNotIn("date >", step)
        legacy = 'DHGE_rt_legacy = yes } localization_key = "DHGE_ROUTE_GER_3_LEGACY"'
        self.assertLess(routing.index(legacy), routing.index('localization_key = "DHGE_ROUTE_GER_3"'))
        for lang in ("english", "simp_chinese"):
            loc = read(f"localisation/{lang}/DHGE_v250_ui_l_{lang}.yml")
            page = loc.split(" DHGE_ROUTE_GER_3:0 ")[1].splitlines()[0]
            for number in (25, 55, 90, 40, 69, 70):
                self.assertRegex(page, rf"(?<!\d){number}(?!\d)")
            self.assertIn("15", loc.split(" DHGE_ROUTE_GER_3_LEGACY:0 ")[1].splitlines()[0])


if __name__ == "__main__":
    unittest.main()
