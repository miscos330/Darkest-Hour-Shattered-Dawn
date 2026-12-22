"""Every focus in the world shows a domain-coloured medallion (requested 2026-12-22, after the German trees were approved)."""
import glob
import os
import re
import unittest

MOD = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mod")
TINTED = re.compile(r"gfx/interface/goals/(DHGE_tint/[PEALND]_[^/]+|DHGE_ger_tint/[^/]+)\.png$")
SPRITE = re.compile(r"spriteType\s*=\s*\{(?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*\}", re.I)


def read(path):
    with open(path, encoding="utf-8-sig") as f:
        return re.sub(r"#[^\n]*", "", f.read())


def sprites():
    out = {}
    for path in sorted(glob.glob(os.path.join(MOD, "interface", "**", "*.gfx"), recursive=True)):
        for block in SPRITE.finditer(read(path)):
            name = re.search(r'name\s*=\s*"([^"]+)"', block[0])
            texture = re.search(r'texturefile\s*=\s*"([^"]+)"', block[0], re.I)
            if name and texture:
                out[name[1]] = re.sub("/+", "/", texture[1])
    return out


def focuses():
    paths = glob.glob(os.path.join(MOD, "common", "national_focus", "*.txt")) + [os.path.join(MOD, "common", "continuous_focus", "generic.txt")]
    for path in sorted(paths):
        text = read(path)
        for m in re.finditer(r"\b(?:shared_|joint_)?focus\s*=\s*\{", text):
            depth, end = 1, m.end()
            while depth:
                depth += (text[end] == "{") - (text[end] == "}")
                end += 1
            block = text[m.end():end]
            fid = re.search(r"\bid\s*=\s*([\w.\-]+)", block)
            icon = re.search(r'\bicon\s*=\s*"?([\w\-]+)', block)
            if fid and icon:
                yield os.path.basename(path), fid[1], icon[1]


class WorldFocusIcons(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sprites = sprites()
        cls.focuses = list(focuses())

    def shown(self, fid, icon):
        # The game prefers a sprite named after the focus id over the icon line.
        return "GFX_" + fid if "GFX_" + fid in self.sprites else icon

    def test_every_focus_shows_a_tinted_medallion(self):
        self.assertGreater(len(self.focuses), 14000)
        bad = [(f, i, self.sprites.get(self.shown(i, ic))) for f, i, ic in self.focuses if not TINTED.search(self.sprites.get(self.shown(i, ic)) or "")]
        self.assertEqual(bad[:10], [], f"{len(bad)} focuses without a tinted medallion")

    def test_shine_uses_the_same_picture(self):
        names = {self.shown(i, ic) for _, i, ic in self.focuses}
        bad = [n for n in sorted(names) if self.sprites.get(n + "_shine") != self.sprites.get(n)]
        self.assertEqual(bad[:10], [])

    def test_pictures_exist(self):
        used = {self.sprites[self.shown(i, ic)] for _, i, ic in self.focuses}
        self.assertEqual([p for p in sorted(used) if not os.path.isfile(os.path.join(MOD, p))][:10], [])


if __name__ == "__main__":
    unittest.main()
