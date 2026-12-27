"""Decisions that defuse a timed crisis: no purchase that comes too late, no result after the crisis is over."""
import os
import sys
import unittest
from pathlib import Path

REPO = Path(os.environ.get("DHGE_REPO") or Path(__file__).resolve().parents[1])
sys.path.insert(0, str(REPO))

from tools.pdx_parser import children_of, first_scalar, get_nodes, parse_file, walk_nodes  # noqa: E402

MOD = Path(os.environ.get("DHGE_MOD") or REPO / "mod")
CRISES = "common/decisions/DHGE_v20_crises_decisions.txt"


def block(nodes, key):
    found = get_nodes(nodes, key)
    return children_of(found[0]) if len(found) == 1 else []


def steps():
    """(decision, its nodes, the timed mission of the same file it needs) for every decision that takes days."""
    items = {n.key: children_of(n) for cat in parse_file(MOD / CRISES) for n in children_of(cat)}
    missions = {k for k, nodes in items.items() if get_nodes(nodes, "days_mission_timeout")}
    for name, nodes in items.items():
        for need in get_nodes(block(nodes, "visible"), "has_active_mission"):
            if need.value in missions and get_nodes(nodes, "days_remove"):
                yield name, nodes, need.value


class TestCrisisStepsEndInTime(unittest.TestCase):
    def test_all_steps_are_found(self):
        found = list(steps())
        self.assertEqual(len(found), 24)
        self.assertEqual(len({mission for _, _, mission in found}), 24)

    def test_enough_days_are_left_at_purchase(self):
        for name, nodes, mission in steps():
            with self.subTest(name):
                days = first_scalar(nodes, "days_remove")
                tip = block(block(nodes, "available"), "custom_trigger_tooltip")
                self.assertEqual(first_scalar(tip, "tooltip"), f"DHGE_rt_time_{days}_tt")
                check = [(n.key, n.op, n.value) for n in block(tip, "check_variable")]
                self.assertEqual(check, [(f"days_mission_timeout@{mission}", ">", days)])

    def test_nothing_is_settled_after_the_mission(self):
        for name, nodes, mission in steps():
            with self.subTest(name):
                effect = block(nodes, "remove_effect")
                self.assertEqual([n.key for n in effect], ["if"])
                inner = children_of(effect[0]) if effect else []
                self.assertEqual([(n.key, n.value) for n in block(inner, "limit")], [("has_active_mission", mission)])
                self.assertEqual([(n.key, n.value) for n in inner if n.key != "limit"],
                                 [("set_country_flag", f"{mission}_defused")])

    def test_the_flag_still_ends_the_mission(self):
        items = {n.key: children_of(n) for cat in parse_file(MOD / CRISES) for n in children_of(cat)}
        for name, _, mission in steps():
            with self.subTest(name):
                self.assertEqual([(n.key, n.value) for n in block(items[mission], "available")],
                                 [("has_country_flag", f"{mission}_defused")])

    def test_tooltips_and_tokens_exist(self):
        listed = set()
        for path in (MOD / "common/synchronized_dynamic_tokens").glob("*.txt"):
            listed |= set(path.read_text(encoding="utf-8-sig").split())
        used = [n.key.partition("@")[2] for _, nodes, _ in steps() for n in walk_nodes(nodes)
                if (n.key or "").startswith("days_mission_timeout@")]
        self.assertEqual(len(used), 24)
        self.assertEqual(set(used) - listed, set())
        for lang in ("english", "simp_chinese"):
            text = (MOD / f"localisation/{lang}/DHGE_rt_l_{lang}.yml").read_text(encoding="utf-8-sig")
            for days in {first_scalar(nodes, "days_remove") for _, nodes, _ in steps()}:
                self.assertIn(f"\n DHGE_rt_time_{days}_tt:", text)


if __name__ == "__main__":
    unittest.main()
