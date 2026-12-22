"""Main menu anchors, native controls, and Chinese/English layout."""

import unittest

from tools.test_v660_gui_fit import box, elem, fit_report, load_loc, skip_unless_assets

GUI = "interface/frontendmainview.gui"
PANELS = {
    "mainmenu_panel_bottom": ("single_player_button", "multi_player_button", "career_profile_button",
                              "friends_button", "settings_button", "exit_button"),
    "mainmenu_single_player": ("sp_continue_button", "sp_new_button", "sp_load_button",
                               "sp_tutorial_button", "sp_back_button"),
}
TEXT = ("dhge_menu_series", "dhge_menu_title", "dhge_menu_dates", "dhge_menu_saves", "dh_version_label")


class MainMenu(unittest.TestCase):
    def test_visible_column_and_native_actions(self):
        x, y, width, height, title = box(GUI, "mainmenu_panel_upperleft")
        self.assertEqual(title["orientation"].lower(), "center_left")
        self.assertGreaterEqual(y, -360)
        self.assertTrue(0 <= x and x + width <= 1280)
        for panel, controls in PANELS.items():
            left, top, w, h, parent = box(GUI, panel)
            self.assertEqual(parent["orientation"].lower(), "center_left")
            self.assertEqual(left, x)
            self.assertLessEqual(y + height, top)
            self.assertLessEqual(top + h, 360)
            self.assertLessEqual(left + w, 1280)
            last = 0
            for name in controls:
                self.assertEqual(elem(GUI, name)["chain"][-1], panel)
                bx, by, bw, bh, button = box(GUI, name)
                self.assertNotEqual(button.get("hide"), "yes")
                self.assertTrue(button.get("text") or button.get("buttontext"))
                self.assertGreaterEqual(by, last, name)
                self.assertTrue(0 < bw <= w - bx and 0 < bh <= h - by, name)
                last = by + bh
            footer = "dh_version_label" if panel == "mainmenu_panel_bottom" else "dhge_menu_saves"
            self.assertLessEqual(last, box(GUI, footer)[1])
        self.assertEqual(elem(GUI, "sp_back_button")["kv"]["shortcut"], "ESCAPE")

    def test_localized_title_and_save_notice(self):
        for lang in ("simp_chinese", "english"):
            loc = load_loc(lang)
            for name in TEXT:
                self.assertTrue(loc[elem(GUI, name)["kv"]["text"]].strip(), name)
        self.assertEqual(elem(GUI, "dh_version_label")["kv"]["text"], "DHGE_MENU_VERSION")

    @skip_unless_assets(game=True, standalone=True)
    def test_menu_text_fits_both_languages(self):
        for name in TEXT:
            self.assertEqual(fit_report(GUI, name), [], name)
