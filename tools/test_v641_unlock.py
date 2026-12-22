"""The live cabinets own the six political unlocks. Japan has just one budget system."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_mod as cm

MOD = cm.PROJECT_ROOT / "mod"
ROUTES = (
    ("ENG", "back_edward", "edward_backed", "edward_crown", "EDWARD_CROWN"),
    ("ENG", "cable_street_escalate", "buf_escalated", "mosley_buf", "MOSLEY_BUF"),
    ("ENG", "cripps_socialist_front", "labour_radicalized", "union_britain", "UNION_BRITAIN"),
    ("FRA", "back_action_francaise", "af_armed", "action_francaise", "ACTION_FRANCAISE"),
    ("FRA", "back_croix_de_feu", "cdf_mobilized", "marshal_order", "MARSHAL_ORDER"),
    ("FRA", "back_commune_strike", "commune_armed", "paris_commune", "PARIS_COMMUNE"),
)


def block(node, key):
    result, = cm._v660_block(node, key)
    return result


def value(node, key):
    return cm.first_scalar(cm.children_of(node), key)


class ActiveRoutes(unittest.TestCase):
    def test_cabinet_or_event_can_unlock_each_branch(self):
        events = (MOD / "events/DHGE_v220_fra_eng_events.txt").read_text(encoding="utf-8-sig")
        prep = (MOD / "common/decisions/DHGE_path_triggers_decisions.txt").read_text(encoding="utf-8-sig")
        for tag, tree_id in (("ENG", "act1_national_gov"), ("FRA", "act1_valse")):
            self.assertNotIn(f"DHGE_prep_{tag}_", prep)
            tree = f"DHGE_{tag}_{tree_id}"
            roots = cm.parse_file(MOD / f"common/national_focus/DHGE_{tag.lower()}_focus.txt")
            root, = (r for r in roots if r.key == "focus_tree" and value(r, "id") == tree)
            focuses = {value(n, "id"): n for n in cm._v660_block(root, "focus")}
            cats = cm.parse_file(MOD / f"common/decisions/DHGE_{tag.lower()}_v12_decisions.txt")
            actions = {n.key: n for cat in cats for n in cm.children_of(cat)}
            for country, action, flag, target, rule in ROUTES:
                if country != tag:
                    continue
                with self.subTest(target=target):
                    expected = f"DHGE_{tag}_{flag}"
                    choice = actions[f"DHGE_{tag}_dec_{action}"]
                    self.assertEqual(value(choice, "cost"), "40")
                    self.assertEqual(value(choice, "days_remove"), "21")
                    self.assertEqual(value(block(choice, "remove_effect"), "set_country_flag"), expected)
                    self.assertIn("set_country_flag = " + expected, events)
                    node = focuses[f"DHGE_{tag}_{target}"]
                    gate = block(block(node, "available"), "OR")
                    self.assertEqual(value(gate, "has_country_flag"), expected)
                    ai = block(gate, "AND")
                    self.assertEqual(value(ai, "is_ai"), "yes")
                    self.assertEqual(value(block(block(ai, "OR"), "has_game_rule"), "option"), rule)
                    visible = block(choice, "visible")
                    self.assertEqual(value(visible, "DHGE_act1_live"), "yes")
                    self.assertEqual(value(visible, "has_focus_tree"), tree)
                    if action == "back_edward":
                        self.assertEqual(value(visible, "has_country_flag"), "DHGE_ENG_act1_abdication_live")
                    else:
                        self.assertIn(value(visible, "has_completed_focus"), focuses)
                    locks = cm._v660_block(visible, "NOT")
                    self.assertIn(expected, {value(n, "has_country_flag") for n in locks})
                    closed = {value(n, "focus") for n in cm._v660_block(node, "mutually_exclusive")}
                    closed.add(value(node, "id"))
                    self.assertEqual({value(n, "has_completed_focus") for n in locks} - {None}, closed)

    def test_japan_keeps_budget_and_industrial_orders_separate(self):
        folder = MOD / "common/decisions"
        cat = cm.parse_file(folder / "categories/DHGE_phase_c_categories.txt")[0]
        self.assertEqual(value(block(cat, "allowed"), "original_tag"), "JAP")
        gate = block(cat, "visible")
        self.assertEqual(value(gate, "DHGE_act1_live"), "yes")
        self.assertEqual(value(gate, "has_country_flag"), "DHGE_JAP_sd_active")
        self.assertEqual(value(gate, "has_focus_tree"), "DHGE_JAP_act1_national_unity")
        setup = (MOD / "common/on_actions/DHGE_v3_startup_split_on_actions.txt").read_text(encoding="utf-8-sig")
        self.assertIn("set_country_flag = DHGE_JAP_sd_active", setup)
        self.assertIn("tree = DHGE_JAP_act1_national_unity", setup)
        orders = cm.parse_file(folder / "DHGE_phase_c_decisions.txt")[0]
        self.assertEqual(orders.key, cat.key)
        self.assertEqual({n.key for n in cm.children_of(orders)},
                         {"DHGE_JAP_manchuria_rail_push", "DHGE_JAP_zaibatsu_war_bonds"})
        for order in cm.children_of(orders):
            state = block(block(order, "available"), "any_owned_state")
            self.assertEqual(value(state, "is_core_of"), "ROOT")
            self.assertEqual(value(state, "is_controlled_by"), "ROOT")
            reward = block(block(order, "remove_effect"), "random_owned_controlled_state")
            self.assertEqual(value(block(reward, "limit"), "is_core_of"), "ROOT")
        budget = cm.parse_file(folder / "DHGE_bop_v3_west_decisions.txt")[0]
        self.assertEqual(budget.key, "DHGE_bop_JAP_cat")
        for key, meter in (("army_est", "army_share"), ("navy_est", "navy_share"), ("liaison", "cabinet_cohesion")):
            action = block(budget, "DHGE_bop_v3_JAP_dec_" + key)
            self.assertEqual(value(block(action, "allowed"), "original_tag"), "JAP")
            effects = block(action, "complete_effect")
            self.assertTrue(any(value(v, "DHGE_v3_jap_" + meter) for v in cm._v660_block(effects, "add_to_variable")))
