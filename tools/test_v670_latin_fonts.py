"""The accented letters of the story windows (tools/build_latin_ext_font.py): complete, black, and not for Chinese."""

from __future__ import annotations

import re
import struct
import unittest
from pathlib import Path

MOD = Path(__file__).resolve().parents[1] / "mod"
GFX = MOD / "interface/_Fonts.gfx"
SHEETS = {"Typewriter_14": "DHGE_latin_ext_16", "Typewriter_18": "DHGE_latin_ext_18"}
FILES = {"Typewriter_14": ["DHGE_latin_ext_16", "kkklx_16", "Typewriter_14"], "Typewriter_18": ["DHGE_latin_ext_18", "kkklx_18", "Typewriter_18"]}
LANGUAGES = {"l_english", "l_braz_por", "l_french", "l_german", "l_polish", "l_russian", "l_spanish"}  # not the CJK ones
NOT_IN_THE_FACE = set("ǐǵơư")  # Liberation Sans has none of them; neither had the old fonts
NARROW = {"DHGE_latin_ext_16": 12, "DHGE_latin_ext_18": 18}


def glyphs(name):
    text = (MOD / f"gfx/fonts/{name}.fnt").read_text(encoding="ascii")
    return [{k: int(v) for k, v in re.findall(r"(\w+)=(-?\d+)", line)} for line in text.splitlines() if line.startswith("char id")]


class LatinFonts(unittest.TestCase):
    def test_every_accented_letter_of_the_english_texts_is_there(self):
        used = set()
        for path in (MOD / "localisation/english").rglob("*.yml"):
            used |= {c for c in path.read_text(encoding="utf-8-sig") if 0xC0 <= ord(c) < 0x250 and c.isalpha()}
        self.assertIn("ü", used)
        for name in SHEETS.values():
            self.assertEqual(used - {chr(g["id"]) for g in glyphs(name)} - NOT_IN_THE_FACE, set(), name)

    def test_the_new_letters_come_first_and_only_where_the_text_is_not_chinese(self):
        blocks = re.findall(r'bitmapfont_override = \{\s*name = "(\w+)"\s*fontfiles = \{([^}]*)\}\s*languages = \{([^}]*)\}', GFX.read_text(encoding="utf-8"))
        self.assertEqual({b[0] for b in blocks}, set(SHEETS))
        for name, files, languages in blocks:
            self.assertEqual(re.findall(r'"gfx/fonts/(\w+)"', files), FILES[name])
            self.assertEqual(set(re.findall(r"l_\w+", languages)), LANGUAGES)

    def test_letters_and_quotes_are_as_wide_as_letters(self):
        for name in SHEETS.values():
            wide = {chr(g["id"]): g for g in glyphs(name)}
            for ch in "üöäéíß’‘“”„–ďľť":
                self.assertIn(ch, wide, name)
                self.assertLess(wide[ch]["xadvance"], NARROW[name], f"{name} {ch}")

    def test_the_font_file_names_its_sheet_and_the_letters_stand_on_the_line(self):
        for name in SHEETS.values():
            text = (MOD / f"gfx/fonts/{name}.fnt").read_text(encoding="ascii")
            self.assertIn(f'page id=0 file="{name}.dds"', text)
            line = int(re.search(r"lineHeight=(\d+)", text).group(1))
            foot = {chr(g["id"]): g["yoffset"] + g["height"] for g in glyphs(name)}
            for ch in "üöäéšž":
                self.assertTrue(line * 0.8 <= foot[ch] <= line, f"{name} {ch}: {foot[ch]} of {line}")

    def test_sheets_are_black_ink_and_every_letter_lies_on_the_sheet(self):
        for name in SHEETS.values():
            data = (MOD / f"gfx/fonts/{name}.dds").read_bytes()
            height, width = struct.unpack_from("<2I", data, 12)
            self.assertEqual(len(data), 128 + width * height * 4)
            pixels = data[128:]
            self.assertFalse(any(pixels[0::4]) or any(pixels[1::4]) or any(pixels[2::4]), name)
            for g in glyphs(name):
                self.assertTrue(g["x"] + g["width"] <= width and g["y"] + g["height"] <= height, g)
                rows = (pixels[(y * width + g["x"]) * 4 + 3:(y * width + g["x"] + g["width"]) * 4 + 3:4] for y in range(g["y"], g["y"] + g["height"]))
                self.assertTrue(any(any(r) for r in rows), f"{name}: {chr(g['id'])} is empty")


if __name__ == "__main__":
    unittest.main()
