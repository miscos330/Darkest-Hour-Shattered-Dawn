"""Lock the approved domain colours of the German focus trees (approved in game on 2026-12-22)."""
import re
import unittest
from pathlib import Path

MOD = Path(__file__).resolve().parents[1] / "mod"
TREES = ("GER_focus.txt", "DHGE_hist_focus.txt")
FOCUS = re.compile(r"\bid\s*=\s*(\w+)\b(?:(?!\bid\s*=).)*?\bicon\s*=\s*(GFX_DHGE_GT_\w+)", re.S)
SPRITE = re.compile(r'name\s*=\s*"(GFX_[^"]+)"\s*texturefile\s*=\s*"([^"]+)"', re.I)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


class GermanFocusIcons(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.icons = {i: s for name in TREES for i, s in FOCUS.findall(read(MOD / "common/national_focus" / name))}
        cls.sprites = {}
        for gfx in sorted((MOD / "interface").rglob("*.gfx")):
            for name, texture in SPRITE.findall(read(gfx)):
                cls.sprites.setdefault(name, []).append(texture)

    def test_all_focuses_are_tinted(self):
        self.assertEqual(len(self.icons), 324)
        for focus, icon in self.icons.items():
            for name in (icon, icon + "_shine"):
                textures = self.sprites.get(name, [])
                self.assertEqual(len(textures), 1, name)
                self.assertTrue((MOD / textures[0]).is_file(), textures[0])

    def test_sprite_named_after_the_focus_shows_the_same_art(self):
        # The game shows GFX_<focus id> instead of the icon line when that sprite exists, and logs nothing.
        for focus, icon in self.icons.items():
            for suffix in ("", "_shine"):
                same_name = self.sprites.get(f"GFX_{focus}{suffix}")
                if same_name:
                    self.assertEqual(set(same_name), set(self.sprites[icon + suffix]), focus + suffix)

    def test_other_trees_keep_the_original_art(self):
        aliases = [n for n in self.sprites if n.startswith("GFX_DHGE_ORIG_")]
        self.assertEqual(len(aliases), 104)
        for name in aliases:
            self.assertNotIn("DHGE_ger_tint", self.sprites[name][0], name)
        tinted = {"GFX_" + focus for focus in self.icons if "GFX_" + focus in self.sprites}
        for path in sorted((MOD / "common/national_focus").glob("*.txt")):
            if path.name not in TREES:
                self.assertFalse(tinted & set(re.findall(r"\bGFX_\w+", read(path))), path.name)


if __name__ == "__main__":
    unittest.main()
