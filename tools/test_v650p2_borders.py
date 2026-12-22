"""P2-07: the 1935 MAN probe at 1588 must not start or claim success without divisions."""
from pathlib import Path
import unittest

from tools.pdx_parser import children_of, first_scalar, get_nodes, parse_file, walk_nodes

MOD = Path(__file__).resolve().parents[1] / "mod"
PAIRS = (
    ("halaha", 1, 1, "a", "MAN", "1588", "MON", "1266"),
    ("pol_lit", 14, 15, "b", "POL", "805", "LIT", "11"),
    ("zaolzie", 19, 20, "b", "POL", "766", "CZE", "72"),
    ("zarumilla", 23, 23, "a", "PRU", "1478", "ECU", "1477"),
    ("beitashan", 29, 29, "a", "MON", "917", "OWNER", "866"),
)


def one(node, key):
    match, = get_nodes(children_of(node), key)
    return match


def value(node, key):
    return first_scalar(children_of(node), key)


class BorderWars(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.events = {value(n, "id"): n for n in parse_file(MOD / "events/DHGE_v520_historical_skirmishes_events.txt")
                      if n.key == "country_event"}
        cls.conditions = {n.key: n for n in parse_file(MOD / "common/scripted_triggers/DHGE_v650p2_skirmishes.txt")}
        pulse, = parse_file(MOD / "common/scripted_effects/DHGE_v520_skirmishes_effects.txt")
        cls.dispatch = get_nodes(children_of(one(pulse, "if")), "if")

    def test_border_local_troops_and_state_ownership(self):
        for name, _, _, _, atk, a, defender, b in PAIRS:
            with self.subTest(name=name):
                live = self.conditions[f"DHGE_v520_{name}_valid"]
                ready = self.conditions[f"DHGE_v520_{name}_ready"]
                self.assertEqual(value(ready, live.key), "yes")
                for tag, state, opposite in ((atk, a, b), (defender, b, a)):
                    state_gate = one(live, state)
                    self.assertEqual(value(state_gate, "has_border_war"), "no")
                    if tag == "OWNER":
                        self.assertEqual(value(state_gate, "is_controlled_by"), "OWNER")
                        owner = one(state_gate, "OWNER")
                        self.assertEqual([n.value for n in children_of(one(owner, "OR"))], ["CHI", "XIJ"])
                        country = one(one(ready, state), tag)
                    else:
                        self.assertEqual(value(state_gate, "is_owned_and_controlled_by"), tag)
                        country = one(ready, tag)
                    troops = one(country, "divisions_in_border_state")
                    self.assertEqual((value(troops, "state"), value(troops, "border_state")), (state, opposite))
                    size = one(troops, "size")
                    self.assertEqual((size.op, size.value), (">", "0"))

    def test_dispatch_delayed_choices_and_confirmed_starts(self):
        self.assertEqual(sum(n.key == "start_border_war" for n in walk_nodes(self.events.values())), len(PAIRS))
        for name, start, index, choice, atk, a, defender, b in PAIRS:
            with self.subTest(name=name):
                live = f"DHGE_v520_{name}_valid"
                ready = f"DHGE_v520_{name}_ready"
                call, = [c for c in self.dispatch if value(c, "set_global_flag") == f"DHGE_v520_{name}_fired"]
                gate = one(call, "limit")
                self.assertEqual(value(gate, ready if index == 23 else live), "yes")
                self.assertEqual(value(one(one(call, atk), "country_event"), "id"), f"DHGE_skirmish.{start}")
                for num in {start, index}:
                    self.assertEqual(value(one(self.events[f"DHGE_skirmish.{num}"], "trigger"), live), "yes")
                options = get_nodes(children_of(self.events[f"DHGE_skirmish.{index}"]), "option")
                war, = [opt for opt in options if value(opt, "name").endswith("." + choice)]
                peace, = [opt for opt in options if opt is not war]
                self.assertFalse(get_nodes(children_of(peace), "trigger"))
                self.assertEqual(value(one(one(peace, "if"), "limit"), live), "yes")
                self.assertEqual(value(one(war, "trigger"), ready), "yes")
                invoke = one(war, "if")
                self.assertEqual(value(one(invoke, "limit"), ready), "yes")
                fight = one(one(invoke, "POL") if atk == "POL" else invoke, "start_border_war")
                confirm = one(invoke, "if")
                self.assertLess(fight.end, confirm.start)
                pair = one(one(confirm, "limit"), "has_border_war_between")
                self.assertEqual((value(pair, "attacker"), value(pair, "defender")), (a, b))
                for role, state in (("attacker", a), ("defender", b)):
                    self.assertEqual(value(one(fight, role), "state"), state)
                    self.assertEqual(value(one(fight, role), "overlord_fights"), "no")
                rewards = {"log", "add_timed_idea", "set_border_war_data", "add_war_support"}
                for n in walk_nodes([war]):
                    if n.key in rewards:
                        self.assertTrue(confirm.start < n.start < confirm.end)

    def test_zarumilla_reserves_neither_an_empty_nor_a_formal_front(self):
        gate = self.conditions["DHGE_v520_zarumilla_valid"]
        flags = {value(n, "has_global_flag") for n in get_nodes(children_of(gate), "NOT")}
        self.assertTrue({"DHGE_v650_pru_ecu_crisis_fired", "DHGE_v430_zarumilla_started",
                         "DHGE_v430_zarumilla_war_active"} <= flags)
        for tag in ("PRU", "ECU"):
            neg = get_nodes(children_of(one(gate, tag)), "NOT")
            self.assertIn("DHGE_ecu_pru_local_war", {value(n, "has_country_flag") for n in neg})
        self.assertIn("ECU", {value(n, "has_war_with") for n in get_nodes(children_of(one(gate, "PRU")), "NOT")})

    def test_victory_cannot_take_a_third_partys_land(self):
        for number, state, owner in ((21, "72", "CZE"), (24, "1737", "ECU")):
            gate = one(one(self.events[f"DHGE_skirmish.{number}"], "option"), "if")
            self.assertEqual(value(one(one(gate, "limit"), state), "is_owned_by"), owner)
            self.assertIsNotNone(value(one(gate, state), "transfer_state_to"))
