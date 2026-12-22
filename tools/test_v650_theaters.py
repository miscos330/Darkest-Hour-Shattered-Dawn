"""Guard recurring theater work without changing the monthly host or state effects."""
from itertools import product
from pathlib import Path
import unittest

from tools.pdx_parser import children_of, first_scalar, get_nodes, parse_file, walk_nodes

OA = Path(__file__).resolve().parents[1] / "mod/common/on_actions"
HOSTS = ("USA", "SOV", "GER", "ENG", "JAP")


def child(node, key):
    hit, = get_nodes(children_of(node), key)
    return hit


def monthly(name):
    root, = parse_file(OA / f"DHGE_{name}_on_actions.txt")
    return child(child(root, "on_monthly"), "effect")


class TheaterPulse(unittest.TestCase):
    def test_host_fallback(self):
        for file in ("v301_europe", "v302_autowar_sov"):
            first = child(monthly(file), "if")
            pulse = child(first, "if") if file == "v302_autowar_sov" else first
            limit = child(pulse, "limit")
            owned = child(child(limit, "check_variable"), "num_owned_states")
            self.assertEqual((owned.op, owned.value), (">", "0"))
            choice = child(limit, "OR")
            lookups = [n for n in walk_nodes([choice]) if n.key in HOSTS]
            self.assertEqual([n.key for n in lookups], list(HOSTS))
            for node in lookups:
                unavailable = child(node, "OR")
                self.assertEqual(child(unavailable, "exists").value, "no")
                land = child(child(unavailable, "check_variable"), "num_owned_states")
                self.assertEqual((land.op, land.value), ("<", "1"))

            def eligible(node):
                if node.key in HOSTS:
                    return node.key in missing
                if node.key == "original_tag":
                    return node.value == candidate
                self.assertIn(node.key, ("AND", "OR"))
                op = all if node.key == "AND" else any
                return op(eligible(c) for c in children_of(node))

            for flags in product((False, True), repeat=len(HOSTS)):
                missing = {tag for tag, absent in zip(HOSTS, flags) if absent}
                for candidate in (*HOSTS, "BRA"):
                    # A civil-war splinter can have the original tag of an absent country.
                    allowed = all(flags[:HOSTS.index(candidate)]) if candidate in HOSTS else all(flags)
                    self.assertEqual(eligible(choice), allowed, (file, flags, candidate))

    def test_lock_and_scope(self):
        for file, lock in (("v301_asia", "DHGE_v301_asia_month_lock"),
                           ("v302_autowar_sov", "DHGE_v302_autowar_month_lock"),
                           ("v301_europe", "DHGE_v301_eu_month_lock")):
            entry = child(monthly(file), "if")
            neg = children_of(child(entry, "limit"))[0]
            self.assertEqual(neg.key, "NOT")
            self.assertEqual(child(neg, "has_global_flag").value, lock)
            pulse = child(entry, "if") if file == "v302_autowar_sov" else entry
            self.assertEqual(child(child(pulse, "set_global_flag"), "flag").value, lock)
            self.assertEqual(child(child(pulse, "set_global_flag"), "days").value, "25")
            if file != "v301_europe":
                self.assertEqual(child(child(pulse, "limit"), "DHGE_act1_live").value, "yes")

    def test_empty_scans_and_live_disband_threshold(self):
        def guard(file, iterator):
            gate, = (n for n in walk_nodes([monthly(file)]) if n.key == "if" and get_nodes(children_of(n), iterator))
            return child(gate, "limit"), child(gate, iterator)

        guard_limit, loop = guard("v302_autowar_sov", "every_owned_state")
        prev = child(child(loop, "limit"), "PREV")
        for scope in (guard_limit, prev):
            count = child(scope, "num_divisions")
            self.assertEqual((count.op, count.value), (">", "8"))
        self.assertEqual(child(child(prev, "divisions_in_state"), "state").value, "PREV")
        self.assertEqual(child(child(child(loop, "PREV"), "delete_unit"), "state").value, "PREV")
        guard_limit, loop = guard("v301_europe", "every_state")
        test, = [n for n in walk_nodes(get_nodes(children_of(guard_limit), "LBA")) if n.key == "any_controlled_state"]
        self.assertEqual(first_scalar(children_of(test), "always"), "yes")
        self.assertEqual(child(child(loop, "limit"), "is_controlled_by").value, "LBA")
        self.assertEqual(child(child(loop, "owner"), "set_state_controller").value, "PREV")
