"""Frontend bindings, native sprite strip geometry and localized text."""
from pathlib import Path
import re
import unittest

from PIL import Image

from tools.build_v640_frontend import year_card
from tools.test_v660_gui_fit import MOD, box, elem, fit_report, load_loc, skip_unless_assets

GUI = "interface/frontendgamesetupview.gui"
SKIN = MOD / "gfx/interface/DHGE_frontend"
YEARS = (1933, 1938, 1946, 1950)


class Frontend(unittest.TestCase):
    def test_panels_and_interactive_frames(self):
        for name, file in (("scenario", "select_date"), ("interesting_countries", "country_selection")):
            x, y, w, h, cfg = box(GUI, f"gamesetup_{name}_window")
            self.assertEqual((x, y, cfg["orientation"].lower()), (0, 0, "center"))
            self.assertLessEqual(w, 1280)
            self.assertLessEqual(h, 720)
            with Image.open(SKIN / f"DHGE_{file}_bg.png") as im:
                self.assertEqual(im.size, (w, h))
        for file, entry in (("country_card_frame", "country_entry"), ("minor_card_frame", "country_entry_mini"),
                            ("minor_card_frame", "country_entry_medium"), ("bookmark_entry_bg", "bookmark_entry")):
            _, _, w, h, _ = box(GUI, entry)
            with Image.open(SKIN / f"DHGE_{file}.png") as im:
                self.assertLessEqual(im.width // 2, w)
                self.assertLessEqual(im.height, h)
                self.assertNotEqual(im.getpixel((0, 0)), im.getpixel((im.width // 2, 0)))
        self.assertEqual(elem(GUI, "dhge_other_atlas_overlay")["kv"]["alwaystransparent"], "yes")

    def test_all_bookmarks_fit_without_scrolling(self):
        files = [p for p in (MOD / "common/bookmarks").glob("*.txt") if "bookmark = {" in p.read_text(encoding="utf-8-sig")]
        self.assertEqual(len(files), len(YEARS))
        _, y, w, h, _ = box(GUI, "bookmarks")
        _, top, _, _, grid = box(GUI, "bookmarks_grid")
        row = int(grid["slotsize"]["height"])
        with Image.open(SKIN / "DHGE_bookmark_entry_bg.png") as im:
            frame = 2 + im.height  # the entry draws its frame 2 px down
        self.assertLessEqual(int(grid["slotsize"]["width"]), w)
        self.assertLessEqual(frame, row)
        self.assertLessEqual(top + len(YEARS) * row, h)
        # The backdrop draws its rules at y 66 and 392; the list stays between them, clear of the back button.
        self.assertGreater(y, 66)
        self.assertLess(y + h, 392)

    def test_lobby_shortcuts_and_back(self):
        for button, key in (("scenario_button", "c"), ("interesting_countries_button", "i"),
                            ("randomize_country_button", "r")):
            x, y, _, _, data = box(GUI, button)
            self.assertEqual(data["shortcut"], key)
            self.assertLess(max(abs(x), abs(y)), 500)
        screen = (MOD / GUI).read_text(encoding="utf-8-sig").split('name = "gamesetup_interesting_countries_window"')[1]
        screen = screen.split('name = "gamesetup_important_message_window"')[0]
        self.assertRegex(screen, r'(?s)name = "back_button".+?shortcut = "ESCAPE"')
        self.assertRegex(screen, r'(?s)name = "select_button".+?shortcut = "RETURN"')
        self.assertNotIn("DHGE_FE_MINOR_NAME_", screen)

    def test_bookmark_years_and_localization(self):
        ids = set(re.findall(r'"(DHGE_FE_\w+)"', (MOD / GUI).read_text(encoding="utf-8-sig")))
        for year in YEARS:
            name = "1933" if year == 1933 else f"DHGE_{year}"
            src = (MOD / f"common/bookmarks/{name}.txt").read_text(encoding="utf-8-sig")
            self.assertIn(f"picture = GFX_DHGE_select_date_{year}", src)
            with Image.open(MOD / f"gfx/interface/DHGE_select_date_{year}.dds") as card:
                self.assertEqual(card.size, (260, 72))
                card.load()
                # Right part only: the year itself depends on the fonts of the machine that built the card.
                art = (160, 0, 260, 72)
                self.assertEqual(card.crop(art).tobytes(), year_card(year).crop(art).tobytes())
            ids.update(f"DHGE_BOOKMARK_{year}_{suffix}" for suffix in ("NAME", "DESC"))
        for lang in ("simp_chinese", "english"):
            loc = load_loc(lang)
            for key in ids:
                self.assertTrue(loc[key].strip(), key)

    @skip_unless_assets(game=True, standalone=True)
    def test_language_fit(self):
        for name in ("dhge_steps", "dhge_dispatch", "dhge_cs_subtitle", "dhge_cs_map_hint",
                     "dhge_ideas", "dhge_focuses", "history_title"):
            self.assertEqual(fit_report(GUI, name), [], name)
        for year in YEARS:
            for field in ("name", "desc"):
                node = "bookmark_title" if field == "name" else "bookmark_desc"
                key = f"DHGE_BOOKMARK_{year}_{field.upper()}"
                self.assertEqual(fit_report(GUI, node, text=key), [], key)
