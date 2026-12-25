"""Replay deadline, cancellation and delayed crisis guards in the actual four-stage scripts."""
from pathlib import Path
import operator
import unittest

from tools import build_v670_routes as rt
from tools.pdx_parser import children_of, first_scalar, get_nodes, parse_file, parse_text, walk_nodes

MOD = Path(__file__).resolve().parents[1] / "mod"


def one(n, key):
    item, = get_nodes(children_of(n), key)
    return item


class TimedRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.triggers = {n.key: n for n in parse_file(MOD / rt.OUT_TRIGGERS)}
        cls.effects = {n.key: n for n in parse_file(MOD / rt.OUT_EFFECTS)}
        cls.actions = {n.key: n for cat in parse_file(MOD / rt.OUT_DECISIONS) for n in children_of(cat)}
        cls.events = {first_scalar(children_of(n), "id"): n for n in parse_file(MOD / rt.OUT_EVENTS)
                      if n.key == "country_event"}

    def match(self, n):
        k, v = n.key, n.value
        if k in ("OR", "AND", "limit", "available", "custom_trigger_tooltip") or isinstance(v, list) and k in self.triggers:
            return (any if k == "OR" else all)(self.match(x) for x in v)
        if k == "tooltip":
            return True
        if k == "NOT":
            child, = v
            return not self.match(child)
        if k == "DHGE_rt_four_stage":
            return self.four_stage
        if k in self.triggers:
            return self.match(self.triggers[k])
        if k == "check_variable":
            n, = v
            k, v = n.key, n.value
        if n.op == "=":
            return self.values.get(k) == v or (k, v) in self.flags
        return {"<": operator.lt, ">": operator.gt}[n.op](self.values[k], float(v))

    def setup_route(self, r):
        key = "DHGE_rt_" + r["rid"]
        self.four_stage = True
        self.flags = {("has_country_flag", "DHGE_rt_busy"), ("has_country_flag", key + "_active")}
        self.values = {"original_tag": r["tag"] or r["tags"][0], "has_active_mission": key + "_mission",
                       "has_manpower": 50000, "command_power": 50, "num_of_controlled_states": 20,
                       r["support_var"]: 75}
        return key

    def test_no_preparation_for_a_council_that_is_already_there(self):
        """Both events that found the Wang Jingwei government turn the north into the council in the same step."""
        def asks(prep, wanted):
            return any((n.key, n.value) == wanted for line in prep[3] for n in walk_nodes(parse_text(line)))
        for prep in rt.SINGLE_PREPS:
            with self.subTest(prep[0]):
                self.assertFalse(asks(prep, ("country_exists", "WJW"))
                                 and asks(prep, ("has_global_flag", "DHGE_NCG_reorganized_ncpc")))
        self.assertNotIn("DHGE_rt_JAP_ncpc_prep", rt.emit_prep_decisions() + rt.emit_loc("cn") + rt.emit_loc("en"))
        for name, number in (("DHGE_china_collab_events", "DHGE_china_collab.19"), ("DHGE_china_detail_events", "DHGE_chi_detail.22")):
            event = next(n for n in parse_file(MOD / f"events/{name}.txt") if isinstance(n.value, list)
                         and first_scalar(children_of(n), "id") == number)
            flags = {n.value for n in walk_nodes([event]) if n.key == "set_global_flag"}
            self.assertLessEqual({"DHGE_WJW_established", "DHGE_NCG_reorganized_ncpc"}, flags)

    def test_live_step_timing_and_costs(self):
        for r in rt.ALL_ROUTES:
            for step in r["steps"]:
                key = self.setup_route(r)
                name = f"{key}_step{step['sid']}"
                decision = self.actions[name]
                days = int(one(decision, "days_remove").value)
                remaining = "days_mission_timeout@" + key + "_mission"
                available = one(decision, "available")
                branch = one(one(decision, "remove_effect"), "if")
                limit = one(branch, "limit")
                with self.subTest(step=name):
                    self.assertEqual(days, step["days"])
                    self.assertEqual(int(one(decision, "cost").value), step["cost"])
                    self.values[remaining] = days
                    self.assertFalse(self.match(available))
                    self.values[remaining] += 1
                    self.assertTrue(self.match(available))
                    self.assertTrue(self.match(limit))
                    self.assertEqual(one(branch, "set_country_flag").value, name)
                    gains = {children_of(n)[0].key: int(children_of(n)[0].value)
                             for n in get_nodes(children_of(one(branch, "hidden_effect")), "add_to_variable")}
                    self.assertEqual(gains, {r["support_var"]: step["support"], rt.opp_var(r): step["opp"]})
                    self.flags.add(("has_country_flag", name))
                    self.assertFalse(self.match(limit))
                    self.flags.remove(("has_country_flag", name))
                    if step["available"]:
                        self.values.update(has_manpower=0, command_power=0)
                        self.assertFalse(self.match(limit))
                        self.values.update(has_manpower=50000, command_power=50)
                    self.values["has_active_mission"] = "different_mission"
                    self.assertFalse(self.match(limit))

    def test_cleanup_and_reentry(self):
        for r in rt.ALL_ROUTES:
            key = self.setup_route(r)
            end = self.effects[key + "_end_attempt_effect"]
            removed = set()
            for branch in get_nodes(children_of(end), "if"):
                decision = one(one(branch, "limit"), "has_decision").value
                self.assertEqual(one(branch, "remove_decision").value, decision)
                removed.add(decision)
            self.assertEqual(removed, {f"{key}_step{s['sid']}" for s in r["steps"]})
            for outcome in ("timeout", "give_up", "peaceful", "forced", "cancel"):
                branch = self.effects[f"{key}_{outcome}_effect"]
                self.assertEqual(one(branch, key + "_end_attempt_effect").value, "yes")
                if outcome in ("timeout", "give_up"):
                    self.assertEqual(any(n.value == key + "_cooldown" for n in walk_nodes([branch])), r["retry"])
            self.assertNotIn("add_political_power", {n.key for n in walk_nodes([end])})

    def test_crisis_rechecks_current_route_and_threshold(self):
        for r in rt.ALL_ROUTES:
            key = self.setup_route(r)
            options = get_nodes(children_of(self.events[rt.ev(r, 1)]), "option")
            valid = [one(one(o, "if"), "limit") for o in options]
            with self.subTest(route=key):
                for support, expected in ((39, [False, False, True]), (40, [False, True, True]),
                                          (69, [False, True, True]), (70, [True, False, True])):
                    self.values[r["support_var"]] = support
                    self.assertEqual([self.match(n) for n in valid], expected)
                self.values["original_tag"] = "ZZZ"
                self.assertFalse(any(map(self.match, valid)))
                self.setup_route(r)
                self.four_stage = False
                self.assertFalse(any(map(self.match, valid)))
                self.setup_route(r)
                for condition in r["cancel"]:
                    term, = parse_text(condition)
                    self.flags.add((term.key, term.value))
                    self.assertFalse(any(map(self.match, valid)))
                    self.flags.remove((term.key, term.value))
                for o in options:
                    stale = one(o, "else_if")
                    self.assertEqual(one(stale, key + "_cancel_effect").value, "yes")
                    self.flags.discard(("has_country_flag", key + "_active"))
                    self.assertFalse(self.match(one(stale, "limit")))
                    self.assertFalse(any(map(self.match, valid)))
