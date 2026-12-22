"""Legacy demolition effects must not hit absent buildings or cancel other rewards."""
from pathlib import Path
import unittest

from tools.pdx_parser import children_of, first_scalar, get_nodes, parse_file, walk_nodes


COMMON = Path(__file__).resolve().parents[1] / "mod/common"


def block(path, key):
    node, = get_nodes(walk_nodes(parse_file(COMMON / path)), key)
    return node


def one(node, key):
    child, = get_nodes(children_of(node), key)
    return child


def field(node, key):
    return first_scalar(children_of(node), key)


class LegacyDamage(unittest.TestCase):
    def checked_hit(self, branch, amount="1", province=None):
        hit = one(branch, "damage_building")
        target = field(hit, "type")
        self.assertEqual(field(hit, "province"), province)
        self.assertEqual(field(hit, "damage"), amount)
        limit = one(branch, "limit")
        if province:
            limit = one(limit, "1026")
        if target in ("naval_base", "bunker"):
            gate = one(limit, "any_province_building_level")
            where = one(gate, "province")
            if province:
                self.assertEqual(field(where, "id"), province)
            else:
                self.assertEqual(field(where, "all_provinces"), "yes")
        else:
            gate = one(limit, "non_damaged_building_level")
        self.assertEqual(field(gate, "building"), target)
        level = one(gate, "level")
        self.assertEqual((level.op, level.value), (">", "0"))
        return target

    def test_landing_only_hits_present_buildings(self):
        key = "SF_marine_demoliton_effect"
        invasion = block("on_actions/00_on_actions.txt", "on_naval_invasion")
        self.assertEqual(first_scalar(walk_nodes([invasion]), key), "yes")
        effect = block("scripted_effects/00_scripted_effects.txt", key)
        self.assertEqual([n.key for n in children_of(effect)], ["if"] * 6 + ["set_state_flag"])
        self.assertEqual([self.checked_hit(n) for n in get_nodes(children_of(effect), "if")],
                         ["radar_station", "naval_base", "dockyard", "nuclear_reactor", "rocket_site", "fuel_silo"])
        flag = one(effect, "set_state_flag")
        self.assertEqual((field(flag, "flag"), field(flag, "days")), ("marines_commando_effect", "30"))

    def test_flooding_stages_keep_independent_industry_checks(self):
        key = "DHGE_v650p3_flood_factories"
        effect = block("scripted_effects/00_scripted_effects.txt", key)
        self.assertEqual([self.checked_hit(n) for n in children_of(effect)], ["industrial_complex", "arms_factory"])
        mission = block("decisions/ITA_decisions.txt", "ITA_Imminent_Flooding")
        timeout = one(mission, "timeout_effect")
        self.assertFalse(get_nodes(walk_nodes([timeout]), "damage_building"))
        for state in ("2", "857"):
            states = get_nodes(walk_nodes([timeout]), state)
            self.assertEqual([field(n, key) for n in states], ["yes"] * 5)
            self.assertEqual([field(n, "add_extra_state_shared_building_slots") for n in states],
                             [None, "-2", "-2", "-1", "-1"])

    def test_jubilee_only_hits_dieppe_bunker(self):
        success = block("scripted_effects/_War_Room_Operations_scripted_effects.txt",
                        "war_room_operation_decision_remove_effect_operation_overlord_decision_operation_jubilee")
        branch = one(one(success, "random_list"), "operation_jubilee_success_chance")
        self.assertEqual(field(branch, "set_global_flag"), "Operation_Jubilee_Success")
        self.assertEqual(field(branch, "navy_experience"), "50")
        self.assertEqual(field(branch, "army_experience"), "10")
        self.assertEqual(self.checked_hit(one(branch, "if"), amount="10", province="485"), "bunker")

    def test_red_vanguard_preserves_attempt_budget(self):
        action = block("decisions/SOV_decisions.txt", "SOV_RV_Target_Infrastructure")
        loop, = get_nodes(walk_nodes([one(action, "remove_effect")]), "for_each_scope_loop")
        attempt = one(loop, "if")
        self.assertEqual(field(one(one(attempt, "limit"), "check_expr"), "less_than"), "4")
        self.assertEqual(field(one(attempt, "add_to_temp_variable"), "loop_counter"), "1")
        self.assertEqual(self.checked_hit(one(attempt, "if")), "infrastructure")
