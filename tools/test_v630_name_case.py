"""v6.3.0: scripted trigger/effect names must be referenced with the exact case they are defined with.

The vanilla engine matches these names case-insensitively, so a reference like
`is_United_Nations_Faction_Member` (defined as `Is_United_Nations_Faction_Member`) passes in a
plain game. The HOI4 perf accelerator replaces the name lookup with a case-sensitive one, and
then every such reference fails as an unknown trigger and evaluates false. Keeping the case exact
makes the mod behave the same with and without the accelerator.

The scan uses the merged standalone package when it is present (DH base + mod), else mod/ alone
(CI checkouts have no package).
"""
from __future__ import annotations

import re
import unittest
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "release_standalone" / "ShatteredDawn"
MOD = ROOT / "mod"

DEF_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_@.]*)\s*=\s*\{", re.M)
USE_RE = re.compile(r"(?<![A-Za-z0-9_@.:])([A-Za-z_][A-Za-z0-9_]*)\s*=")
COMMENT_RE = re.compile(r"#[^\n]*")
# Objects of another kind whose own name differs from a scripted trigger only in case: file -> the line that defines it.
# The game never looks up an AI strategy by the name of a trigger.
OTHER_DEFINITIONS = {"common/ai_strategy/p9war.txt": "P9WAR_press = {"}


def _read(p: Path) -> str:
    return p.read_text(encoding="utf-8-sig", errors="replace")


def scan_root() -> Path:
    return PACKAGE if (PACKAGE / "common" / "scripted_triggers").is_dir() else MOD


def definitions(root: Path) -> set[str]:
    names: set[str] = set()
    for kind in ("scripted_triggers", "scripted_effects"):
        d = root / "common" / kind
        if not d.is_dir():
            continue
        for fp in sorted(d.glob("*.txt")):
            names.update(DEF_RE.findall(_read(fp)))
    return names


def case_mismatches(root: Path) -> dict[str, set[str]]:
    """Map 'wrong-case name -> files' for references that match a definition only case-insensitively."""
    defs = definitions(root)
    by_lower: dict[str, set[str]] = defaultdict(set)
    for n in defs:
        by_lower[n.lower()].add(n)
    bad: dict[str, set[str]] = defaultdict(set)
    for fp in root.rglob("*.txt"):
        text = COMMENT_RE.sub("", _read(fp))
        own = OTHER_DEFINITIONS.get(fp.relative_to(root).as_posix())
        if own is not None:
            text = re.sub(rf"(?m)^{re.escape(own)}[ \t]*$", "", text, count=1)
        for name in USE_RE.findall(text):
            if name in defs:
                continue
            if name.lower() in by_lower:
                bad[name].add(fp.relative_to(root).as_posix())
    return bad


class ScriptNameCase(unittest.TestCase):
    def test_no_case_only_mismatch(self) -> None:
        root = scan_root()
        bad = case_mismatches(root)
        self.assertEqual(
            {k: sorted(v)[:5] for k, v in bad.items()}, {},
            f"names referenced with a different case than defined (scan root {root})",
        )

    def test_un_member_trigger_case_fixed(self) -> None:
        # The 14 references that broke under the accelerator on 2026-12-19.
        files = [
            "common/ai_strategy/_WW3.txt",
            "common/on_actions/00_on_actions.txt",
            "common/scripted_effects/_UN_scripted_effects.txt",
            "events/_UN_events.txt",
        ]
        for rel in files:
            text = _read(MOD / rel)
            self.assertNotRegex(text, r"(?<![A-Za-z0-9_])is_United_Nations_Faction_Member\b", rel)
            self.assertIn("Is_United_Nations_Faction_Member", text, rel)

    def test_detector_catches_a_planted_mismatch(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "common" / "scripted_triggers").mkdir(parents=True)
            (root / "common" / "scripted_triggers" / "t.txt").write_text(
                "Is_Foo = {\n\talways = yes\n}\n", encoding="utf-8")
            (root / "events").mkdir()
            (root / "events" / "e.txt").write_text(
                "x = {\n\ttrigger = { is_Foo = yes }\n\t# is_Bar = yes\n\tIs_Foo = yes\n}\n", encoding="utf-8")
            bad = case_mismatches(root)
            self.assertEqual(set(bad), {"is_Foo"})


if __name__ == "__main__":
    unittest.main()
