"""Verify the new early exits still cover both directions and the historical exceptions."""
from pathlib import Path
import unittest

from tools.pdx_parser import children_of, get_nodes, parse_file, walk_nodes
from tools.test_v650p3_theater import eligible, one

COMMON = Path(__file__).resolve().parents[1] / "mod/common"


def actions(name):
    return parse_file(COMMON / f"on_actions/{name}.txt")[0]


def gate(name):
    hook = one(actions(name), "on_war_relation_added")
    return one(one(one(hook, "effect"), "if"), "limit")


class Callbacks(unittest.TestCase):
    def test_europe(self):
        name = "DHGE_v301_europe_on_actions"
        limit = gate(name)
        allowed = one(limit, "OR")
        self.assertEqual(one(allowed, "is_historical_focus_on").value, "yes")
        for who in ("ROOT", "FROM"):
            self.assertEqual(one(one(allowed, who), "original_tag").value, "SOV")
        branch = one(one(one(actions(name), "on_war_relation_added"), "effect"), "if")
        # A future nonhistorical exception must be covered by the same gate.
        other = [one(b, "limit") for b in get_nodes(children_of(branch), "if")
                 if not get_nodes(children_of(one(b, "limit")), "is_historical_focus_on")]
        self.assertEqual(len(other), 2)
        for condition in other:
            alternatives = children_of(one(condition, "OR"))
            self.assertEqual(len(alternatives), 2)
            for test in alternatives:
                self.assertIn("SOV", [one(one(test, side), "original_tag").value for side in ("ROOT", "FROM")])

    def test_dmz(self):
        name = "DHGE_dmz_engine_on_actions"
        guard = gate(name)
        for a, b in (("CHI", "JAP"), ("JAP", "USA"), ("JAP", "ENG"), ("FIN", "SOV")):
            for left, right in ((a, b), (b, a)):
                self.assertTrue(eligible(guard, left, right, (1941, 7, 6)))
                self.assertFalse(eligible(guard, left, right, (1941, 7, 6), live=False))
        self.assertTrue(eligible(guard, "CHI", "PRC", (1937, 7, 6)))
        self.assertFalse(eligible(guard, "CHI", "PRC", (1937, 7, 7)))
        hook = one(actions(name), "on_war_relation_added")
        nodes = list(walk_nodes([hook]))
        self.assertFalse(get_nodes(nodes, "every_state"))
        zones = []
        for n in nodes:
            if not (n.key or "").isdigit():
                continue
            for branch in get_nodes(children_of(n), "if"):
                for effect in get_nodes(children_of(branch), "remove_dynamic_modifier"):
                    if one(effect, "modifier").value == "DHGE_state_treaty_dmz_enforced":
                        check = one(one(branch, "limit"), "has_dynamic_modifier")
                        self.assertEqual(one(check, "modifier").value, one(effect, "modifier").value)
                        zones.append(int(n.key))
        self.assertCountEqual(zones, [868, 609, 608, 1559, 611, 612])

    def test_home_front(self):
        weekly = one(actions("DHGE_v450_base_mtth_on_actions"), "on_weekly")
        limits = [n for n in walk_nodes([weekly]) if n.key == "limit" and get_nodes(children_of(n), "any_country")]
        self.assertEqual(len(limits), 3)
        for limit, threshold in zip(limits, ("0.15", "0.3", "0.5")):
            countries = one(limit, "any_country")
            for key, value in (("difficulty", "2"), ("surrender_progress", threshold)):
                test = one(limit, key)
                self.assertEqual((test.op, test.value), (">", value))
                self.assertLess(test.start, countries.start)
            self.assertEqual(one(countries, "is_ai").value, "no")
            self.assertEqual(one(countries, "is_major").value, "yes")
            self.assertEqual(one(countries, "has_war_with").value, "GER")
            self.assertEqual(children_of(countries)[-1].key, "any_controlled_state")

    def test_invasion_and_closed_panels(self):
        hook = one(actions("00_on_actions"), "on_naval_invasion")
        branch, = [n for n in walk_nodes([hook]) if n.key == "if"
                   and get_nodes(children_of(n), "SF_marine_demoliton_effect")]
        limit = one(branch, "limit")
        invader = one(limit, "ROOT")
        self.assertLess(one(limit, "NOT").start, invader.start)
        self.assertLess(one(limit, "OWNER").start, invader.start)
        self.assertLess(one(invader, "has_mastery_level").start, one(invader, "divisions_in_state").start)
        panels = []
        for f in ("DHGE_redux_gui", "DHGE_startup_gui"):
            for n in walk_nodes(parse_file(COMMON / f"scripted_guis/{f}.txt")):
                if n.key == "visible" and get_nodes(children_of(n), "any_country"):
                    self.assertEqual(children_of(n)[-1].key, "any_country")
                    self.assertTrue(get_nodes(children_of(n), "check_variable"))
                    panels.append(n)
        self.assertEqual(len(panels), 3)
