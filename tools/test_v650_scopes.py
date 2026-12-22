"""P1: keep the ownership, occupation, allied-core and AI predicates distinct."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pdx_parser import children_of, first_scalar, get_nodes, parse_file, walk_nodes

COMMON = Path(__file__).resolve().parents[1] / "mod/common"


def one(node, key):
    match, = get_nodes(children_of(node), key)
    return match


def decisions(file):
    return {d.key: d for category in parse_file(COMMON / "decisions" / file)
            for d in children_of(category) if isinstance(d.value, list)}


class StrategicScopeTests(unittest.TestCase):
    def test_building_slots_are_owned_and_fully_controlled(self):
        items = decisions("GENERIC_decisions.txt")
        for name in ("infrastructure_building_slot", "war_building_slot"):
            for feature in ("visible", "available"):
                branch = one(items[name], feature)
                if name == "war_building_slot":
                    self.assertEqual(children_of(branch)[0].key, "has_war")
                    self.assertEqual(one(branch, "has_war").value, "yes")
                states = one(branch, "any_owned_state")
                self.assertEqual(one(states, "is_owned_by").value, "ROOT")
                self.assertEqual(one(states, "is_fully_controlled_by").value, "ROOT")
                self.assertEqual(one(one(states, "NOT"), "has_state_flag").value, name + "_flag")

    def test_occupation_filter_does_not_require_ownership(self):
        items = decisions("DHGE_global_puppet_handover_decisions.txt")
        targets = ("JAP_to_NCG", "JAP_to_NRG", "JAP_to_WJW", "JAP_to_MEN",
                   "GER_to_eastern_RKs", "GER_to_western_RKs", "GER_to_balkan_allies",
                   "ITA_to_balkan_subjects", "SOV_to_eastern_bloc")
        for tag in targets:
            branch = one(items["DHGE_HANDOVER_" + tag], "available")
            states = one(branch, "any_controlled_state")
            self.assertEqual(one(states, "is_controlled_by").value, "ROOT")
            self.assertFalse(get_nodes(children_of(states), "is_owned_by"))
            if tag in targets[:3]:
                tip = one(states, "custom_trigger_tooltip")
                self.assertLess(one(states, "OR").line, tip.line)
                self.assertEqual(one(tip, "tooltip").value, "DHGE_HANDOVER_NOT_FRONTLINE_TT")
                self.assertEqual(one(one(one(one(tip, "NOT"), "any_neighbor_state"), "controller"),
                                     "has_war_with").value, "ROOT")

    def test_regional_probes_keep_subjects_and_allied_control(self):
        items = decisions("GER_decisions.txt")
        for suffix, tags in (("Volunteer_SS_from_Scandinavia", "NOR DEN SWE"),
                             ("Volunteer_SS_of_Berber", "MOR ALG TUN LBA MRT"),
                             ("Division_of_Arabians_for_SS", "SYR IRQ SAU JOR"),
                             ("Division_of_Cossacks_for_SS", "ARM AZR GEO")):
            for check in ("visible", "available"):
                conditions = one(items["GER_Recruit_" + suffix], check)
                group, = [n for n in get_nodes(children_of(conditions), "OR")
                          if get_nodes(children_of(n), "any_state")]
                probe = one(group, "any_state")
                self.assertEqual(one(probe, "is_controlled_by_ROOT_or_ally").value, "yes")
                cores = children_of(one(probe, "OR"))
                self.assertEqual([(n.key, n.value) for n in cores], [("is_core_of", tag) for tag in tags.split()])
                for tag in tags.split():
                    self.assertEqual(one(one(group, tag), "is_subject_of").value, "GER")

    def test_local_gates_before_country_search(self):
        items = decisions("SOV_decisions.txt")
        targets = "the_Netherlands Belgium Luxembourg Denmark Norway Sweden France Britain Ireland Spain Portugal Italy"
        for suffix in targets.split():
            chk = children_of(one(items["SOV_Liberation_of_" + suffix], "visible"))
            gate = one(chk[-1], "any_country")
            self.assertTrue(get_nodes(chk[:-1], "owns_state"))
            self.assertEqual(chk[-1].key, "NOT")
            self.assertEqual(one(gate, "is_subject_of").value, "SOV")
            self.assertTrue(first_scalar(children_of(gate), "original_tag"))
        actions = parse_file(COMMON / "on_actions/00_on_actions.txt")[0]
        hook = one(one(actions, "on_state_control_changed"), "effect")
        gate, = [n for n in walk_nodes([hook]) if n.key == "limit" and get_nodes(children_of(n), "any_country")
                 and first_scalar(children_of(one(n, "any_country")), "has_cosmetic_tag") == "PPR"]
        self.assertEqual([n.key for n in children_of(gate)], ["OR", "FROM.FROM", "any_country"])

    def test_ai_strategy_boundaries(self):
        defaults = parse_file(COMMON / "ai_strategy/_DH_Default.txt")
        gate = one(next(n for n in defaults if n.key == "DEFAULT_Avoid_Endgame_Wars"), "enable")
        self.assertEqual([n.key for n in children_of(gate)], ["date", "OR", "NOT"])
        self.assertEqual((one(gate, "date").op, one(gate, "date").value), (">", "1944.1.1"))
        self.assertEqual(one(one(one(gate, "NOT"), "any_country"), "has_country_flag").value, "WW3_Possible")
        wars = parse_file(COMMON / "ai_strategy/_Xinjiang_Wars.txt")
        gate = one(next(n for n in wars if n.key == "SOV_Support_XIJ"), "enable")
        self.assertLess(one(gate, "XIJ").line, one(gate, "OR").line)
        self.assertEqual(one(one(gate, "OR"), "date").value, "1934.1.1")
        states = one(one(gate, "OR"), "any_state")
        self.assertLess(one(states, "is_controlled_by").line, one(states, "any_neighbor_state").line)

    def test_underground_resistance_is_still_conditional(self):
        actions = parse_file(COMMON / "on_actions/DHGE_v304_on_actions.txt")[0]
        hooks = one(one(actions, "on_monthly"), "effect")
        arms = {first_scalar(children_of(f), "flag"): n for n in walk_nodes([hooks]) if n.key == "if"
                for f in get_nodes(children_of(n), "set_global_flag") if isinstance(f.value, list)}
        for name in ("DHGE_v480_naj_guerrilla_cd", "DHGE_v481_prc_guerrilla_cd"):
            arm = arms[name]
            self.assertEqual(one(one(arm, "set_global_flag"), "days").value, "180")
            self.assertFalse(get_nodes(children_of(arm), "every_state"))
            if "naj" in name:
                targets = [n for n in children_of(arm) if (n.key or "").isdigit()]
                self.assertEqual({n.key for n in targets}, {"717", "916", "981"})
                rules = [one(n, "if") for n in targets]
            else:
                rules = [x for x in walk_nodes([arm]) if x.key == "every_core_state"]
                self.assertEqual(len(rules), 1)
                self.assertIn(rules[0], [k for n in get_nodes(children_of(arm), "PRC") for k in children_of(n)])
            for rule in rules:
                self.assertEqual(one(one(rule, "limit"), "has_resistance").value, "yes")
                self.assertEqual(one(rule, "add_resistance").value, "10")
