"""Nothing may lie under the continuous-focus box: it is drawn over the tree and hides focuses that appear later."""

import tempfile
import unittest
from pathlib import Path

from tools import check_mod as cm

MOD = Path(__file__).resolve().parent.parent / "mod"


def focus(fid: str, x: int, y: int, extra: str = "", kind: str = "focus") -> str:
    return f"{kind} = {{\n id = {fid}\n x = {x}\n y = {y}\n {extra}\n}}\n"


class TestContinuousFocusBox(unittest.TestCase):
    def errors(self, body: str, outside: str = "", boxes: int = 1) -> list[str]:
        """The box is at (50, 1550) and ends at (828, 1940): columns 0 to 8 and rows 11 to 14 touch it."""
        with tempfile.TemporaryDirectory() as td:
            nf = Path(td) / "common/national_focus"
            nf.mkdir(parents=True)
            box = " continuous_focus_position = { x = 50 y = 1550 }\n" * boxes
            (nf / "x_focus.txt").write_text(f"focus_tree = {{\n id = T\n{box}{body}}}\n{outside}", encoding="utf-8")
            return cm.check_continuous_focus_box(Path(td))

    def test_free_box_passes(self):
        self.assertEqual(self.errors(focus("A", 9, 12) + focus("B", 4, 10) + focus("C", 4, 15)), [])

    def test_covered_focus_is_reported(self):
        self.assertRegex(self.errors(focus("A", 4, 12))[0], r"x_focus\.txt:3: T: the box at \(50, 1550\) covers A$")

    def test_clipped_edge_is_reported(self):
        """Seen in game: column 8 loses the left edge of its plate."""
        self.assertIn("covers A", self.errors(focus("A", 8, 12))[0])

    def test_relative_positions_and_offsets_count(self):
        root = focus("R", 20, 2)
        self.assertIn("covers A", self.errors(root + focus("A", -16, 10, "relative_position_id = R"))[0])
        moved = focus("A", 20, 12, "offset = { x = -16 y = 0 trigger = { always = yes } }")
        self.assertIn("covers A", self.errors(moved)[0])
        child = focus("B", 0, 1, "relative_position_id = A")
        self.assertIn("covers A, B", self.errors(moved + child)[0])

    def test_mounted_branches_count(self):
        for kind in ("shared_focus", "joint_focus"):
            outside = focus("S", 20, 12, kind=kind) + focus("S2", 4, 13, "prerequisite = { focus = S }", kind)
            with self.subTest(kind=kind):
                self.assertIn("covers S2", self.errors("shared_focus = S\n", outside)[0])
                self.assertEqual(self.errors("", outside), [])

    def test_inlay_window_is_reported(self):
        inlay = "inlay_window = {{ id = W position = {{ x = 160 y = {} }} }}\n"
        self.assertIn("covers W", self.errors(inlay.format(1400))[0])
        self.assertEqual(self.errors(inlay.format(1300)), [])

    def test_window_that_moves_under_the_box_is_reported(self):
        inlay = "inlay_window = { id = W position = { X = 3000 y = 100 } override_position = { x = 160 y = 1600 trigger = { always = yes } } }\n"
        self.assertIn("covers W", self.errors(inlay)[0])

    def test_upper_case_coordinates_count(self):
        self.assertIn("covers A", self.errors("focus = { id = A X = 4 Y = 12 }\n")[0])

    def test_unreadable_coordinates_are_reported_without_a_crash(self):
        for x in ("@c", '"abc"', "4,5"):
            with self.subTest(x=x):
                self.assertRegex(self.errors(focus("A", x, 2))[0], r"x_focus\.txt:\d+: x is not a plain number")

    def test_a_second_box_is_reported(self):
        self.assertIn("T has 2 continuous_focus_position lines", self.errors(focus("A", 20, 2), boxes=2)[0])

    def test_every_tree_of_the_mod_places_its_box(self):
        """Without the line the check above has nothing to look at."""
        for path in sorted((MOD / "common/national_focus").glob("*.txt")):
            for tree in (n for n in cm.parse_file(path) if n.key == "focus_tree"):
                with self.subTest(file=path.name):
                    self.assertEqual(len(cm.get_nodes(cm.children_of(tree), "continuous_focus_position")), 1)

    def test_the_mod(self):
        self.assertEqual(cm.check_continuous_focus_box(MOD), [])

    def test_check_mod_runs_it(self):
        self.assertIn("errors.extend(check_continuous_focus_box(mod_dir))", Path(cm.__file__).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
