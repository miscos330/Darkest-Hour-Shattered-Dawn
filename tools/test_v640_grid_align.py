"""DHGE list grids need an explicit alignment: without one the engine centres the first column (v2.2-v6.3 bug)."""
import re
import unittest
from pathlib import Path

INTERFACE = Path(__file__).resolve().parents[1] / "mod" / "interface"


def grids(text):
    text = re.sub(r"#[^\n]*", "", text)
    for m in re.finditer(r"gridbox(?:type)?\s*=\s*\{", text, re.I):
        i, depth = m.end(), 1
        while depth:
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            i += 1
        yield text[m.start():i]


class GridAlignment(unittest.TestCase):
    def test_every_dhge_grid_names_its_alignment(self):
        found, bad = 0, []
        for path in sorted(INTERFACE.glob("DHGE_*.gui")):
            for block in grids(path.read_text(encoding="utf-8-sig")):
                found += 1
                if not re.search(r"\bformat\s*=", block):
                    bad.append((path.name, re.search(r'name\s*=\s*"?(\w+)', block)[1]))
        self.assertGreater(found, 3)
        self.assertEqual(bad, [])

    def test_parliament_draws_all_seats(self):
        text = (INTERFACE / "DHGE_parliament.gui").read_text(encoding="utf-8-sig")
        seat = next(b for b in grids(text) if "DHGE_parl_seat_grid" in b)
        self.assertNotIn("max_slots_vertical", seat)


if __name__ == "__main__":
    unittest.main()
