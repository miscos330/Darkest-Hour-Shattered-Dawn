"""Literal token dispatch must not combine one operation's payment with another's reward."""
import sys
import unittest
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_mod as cm


SWITCH = """
    if = { limit = { check_variable = { decision_id = token:charge } } add_political_power = -40 }
    else_if = { limit = { check_variable = { decision_id = token:grant } } add_political_power = 100 }
    else_if = { limit = { check_variable = { decision_id = token:profit } }
        add_political_power = -25 add_political_power = 32 }
"""


def flow(value="token:grant", body=SWITCH, before_call="", helpers=""):
    effects = cm.parse_text(f"dispatch = {{ {body} }} {helpers}")
    idx = SimpleNamespace(scripted_effects={n.key: n for n in effects})
    caller = f"set_temp_variable = {{ decision_id = {value} }} {before_call} dispatch = yes"
    return cm._pp_self_flow(idx, cm.parse_text(caller), frozenset())


class Dispatch(unittest.TestCase):
    def test_only_selected_arm_charges_or_pays(self):
        self.assertEqual(flow("token:grant"), (100, False))
        self.assertEqual(flow("token:charge"), (-40, True))
        self.assertEqual(flow("token:profit"), (7, True))

    def test_common_setup_and_settlement_are_not_lost(self):
        body = "add_political_power = -10 " + SWITCH + " add_political_power = 5"
        self.assertEqual(flow(body=body), (95, True))
        self.assertEqual(flow("token:charge", body), (-45, True))
        self.assertEqual(flow("token:charge", SWITCH + " add_political_power = 60"), (20, True))

    def test_dynamic_unmatched_or_invalid_comparisons_stay_conservative(self):
        for value in ("id_from_event", "token:unknown", "token:$parameter$", "token:grant extra = 1"):
            with self.subTest(value=value):
                self.assertEqual(flow(value), (100, True))
        for body in (
            SWITCH.replace("token:profit", "token:charge"),
            SWITCH.replace("decision_id = token:charge", "decision_id != token:charge"),
            SWITCH.replace("token:grant", "token:grant other = 1"),
            SWITCH.replace("check_variable", "NOT"),
            SWITCH.replace("limit = {", "limit = { always = no "),
            SWITCH + " else = { add_political_power = 99 }",
        ):
            with self.subTest(body=body):
                self.assertEqual(flow(body=body), (100, True))

    def test_reassignment_and_unresolved_helpers_disable_narrowing(self):
        write = "set_temp_variable = { decision_id = token:profit }"
        self.assertEqual(flow(before_call=write), (7, True))  # Last assignment is literal and adjacent.
        self.assertEqual(flow(before_call="clear_temp_variable = decision_id"), (100, True))
        self.assertEqual(flow(body=write + SWITCH), (100, True))
        for helper in (write, "unknown = yes", "prepare = yes", "hidden_effect = { " + write + " }"):
            self.assertEqual(flow(body="prepare = yes " + SWITCH, helpers=f"prepare = {{ {helper} }}"), (100, True))
        self.assertEqual(flow(body="prepare = yes " + SWITCH,
                              helpers="prepare = { set_temp_variable = { days = 10 } }"), (100, False))

    def test_native_war_room_decisions_keep_both_phases_separate(self):
        idx = cm._V660Index(cm.PROJECT_ROOT / "mod")
        effects = idx.scripted_effects
        by_phase = Counter()
        for fp, _, decision in idx.decisions:
            if fp.name != "_War_Room_Operations_decisions.txt":
                continue
            phases = []
            for key in ("complete", "remove"):
                call = f"execute_{key}_effect_war_room_operation_decision"
                for block in cm._v660_block(decision, f"{key}_effect"):
                    actions = cm.children_of(block)
                    if not cm.get_nodes(actions, call):
                        continue
                    self.assertEqual(cm._pp_decision_token(actions[-2]), "token:" + decision.key)
                    self.assertEqual(actions[-1].key, call)
                    body = cm.children_of(effects[call])
                    self.assertIsNot(cm._pp_dispatch_body(idx, actions[-2], body), body, decision.key)
                    phases.append(cm._pp_self_flow(idx, actions, frozenset()))
            if phases:
                self.assertEqual(len(phases), 2, decision.key)
                gain = sum(g for g, _ in phases)
                charged = any(c for _, c in phases)
                self.assertFalse(gain > 0 and charged, decision.key)
                by_phase[(gain > 0, phases[0][1], phases[1][1])] += 1
        self.assertEqual(by_phase, {(False, False, False): 67, (False, True, False): 29,
                                    (False, False, True): 4, (True, False, False): 8})

