"""Every focus title style (text_icon) must be defined; an undefined one is only visible in the game."""

import tempfile
import unittest
from pathlib import Path

from tools import check_mod as cm

MOD = Path(__file__).resolve().parent.parent / "mod"
STYLES = "style = {\n\tname = known\n\tavailable = GFX_a\n}\n"
FOCUS = "%s = {\n\tid = F_one\n\ttext_icon = %s\n}\n"


class TestFocusTitlebarStyles(unittest.TestCase):
    def errors(self, text: str) -> list[str]:
        with tempfile.TemporaryDirectory() as td:
            nf = Path(td) / "common/national_focus"
            nf.mkdir(parents=True)
            (nf / "x_titlebar_styles.txt").write_text(STYLES, encoding="utf-8")
            (nf / "x_focus.txt").write_text(text, encoding="utf-8")
            return cm.check_v650_focus_titlebar_styles(Path(td))

    def test_defined_style_passes(self):
        self.assertEqual(self.errors("focus_tree = {\n" + FOCUS % ("focus", '"known"') + "}\n"), [])

    def test_undefined_style_is_reported_in_every_kind_of_focus(self):
        for text in ("focus_tree = {\n" + FOCUS % ("focus", "missing") + "}\n", FOCUS % ("shared_focus", "missing"), FOCUS % ("joint_focus", "missing")):
            with self.subTest(text=text):
                self.assertRegex(self.errors(text)[0], r"x_focus\.txt:\d+: F_one uses undefined style 'missing'")

    def test_the_mod(self):
        self.assertEqual(cm.check_v650_focus_titlebar_styles(MOD), [])

    def test_check_mod_runs_it(self):
        self.assertIn("errors.extend(check_v650_focus_titlebar_styles(mod_dir, dh_dir))", Path(cm.__file__).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
