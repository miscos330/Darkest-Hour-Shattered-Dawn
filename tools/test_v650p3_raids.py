"""Raid targets can lose their buildings between launch and resolution."""
from pathlib import Path
import unittest

from tools.build_v540_content import build_raids
from tools.pdx_parser import children_of, first_scalar, get_nodes, parse_file, walk_nodes


RAIDS = Path(__file__).resolve().parents[1] / "mod/common/raids"


class RaidDamage(unittest.TestCase):
    def test_recheck_each_building_at_resolution(self):
        total = ports = 0
        for path in sorted(RAIDS.glob("DHGE_*.txt")):
            nodes = parse_file(path)
            effects = [n for n in walk_nodes(nodes) if n.key == "damage_building"]
            guarded = []
            for scope in walk_nodes(nodes):
                if scope.key != "var:target_state":
                    continue
                for branch in get_nodes(children_of(scope), "if"):
                    for effect in get_nodes(children_of(branch), "damage_building"):
                        target = first_scalar(children_of(effect), "type")
                        limit, = get_nodes(children_of(branch), "limit")
                        check, = children_of(limit)
                        self.assertEqual((check.key, check.op, check.value), (target, ">", "0"),
                                         (path.name, effect.line))
                        guarded.append(effect.start)
                        if target == "naval_base":
                            self.assertEqual(first_scalar(children_of(effect), "province"),
                                             "var:ROOT.target_province")
                            ports += 1
            self.assertCountEqual(guarded, [n.start for n in effects], path.name)
            total += len(effects)
        self.assertEqual((total, ports), (147, 10))

    def test_generated_regional_raids(self):
        self.assertEqual(build_raids({}, {}), (RAIDS / "DHGE_v540_regional_raids.txt").read_text("utf-8"))
