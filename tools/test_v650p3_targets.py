"""P3 state decisions must not hide a valid target when prefiltering countries."""
from pathlib import Path
import unittest

from tools.pdx_parser import children_of, first_scalar, get_nodes, parse_file, walk_nodes

DECISIONS = Path(__file__).resolve().parents[1] / "mod/common/decisions"


def shape(n):
    if isinstance(n.value, str):
        return n.key, n.op, n.value
    terms = tuple(shape(x) for x in children_of(n))
    if n.key == "hidden_trigger" and len(terms) == 1:
        return terms[0]
    if n.key == "OR" and len(set(terms)) == 1:
        return terms[0]
    return n.key, n.op, terms


class CountryFilters(unittest.TestCase):
    def check_file(self, filename, expected):
        decisions = [d for category in parse_file(DECISIONS / filename) for d in children_of(category)
                     if first_scalar(children_of(d), "state_target") == "yes"]
        self.assertEqual(len(decisions), expected)
        for decision in decisions:
            with self.subTest(decision=decision.key):
                nodes = children_of(decision)
                gate, = get_nodes(nodes, "target_root_trigger")
                target, = get_nodes(nodes, "target_trigger")
                visible, = get_nodes(nodes, "visible")
                self.assertTrue(get_nodes(children_of(target), "FROM"))
                self.assertLess(gate.line, target.line)
                self.assertTrue(children_of(gate))
                for n in walk_nodes(children_of(gate)):
                    self.assertNotIn(n.key, ("FROM", "PREV", "any_owned_state", "any_state"))
                    self.assertNotIn(n.value, ("FROM", "PREV"))
                # Root visibility is a conjunction. Never extract just one arm of an OR.
                required = [shape(n) for n in children_of(visible) if n.key not in ("FROM", "any_owned_state")]
                self.assertEqual([shape(n) for n in children_of(gate)], required)

    def test_chinese_economy_and_reconstruction(self):
        self.check_file("CHI_decisions.txt", 12)

    def test_regional_recruitment(self):
        self.check_file("_Agent_recruitment_decisions.txt", 8)
