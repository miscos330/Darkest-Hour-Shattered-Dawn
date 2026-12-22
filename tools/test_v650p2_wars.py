"""P1 regressions: 1941 ENG/ECU and premature JAP/XIJ war creation."""
from pathlib import Path
import unittest

from tools.pdx_parser import children_of, first_scalar, get_nodes, parse_file, walk_nodes


MOD = Path(__file__).resolve().parents[1] / "mod"


def one(n, key):
    match, = get_nodes(children_of(n), key)
    return match


def values(n, key):
    return [m.value for m in walk_nodes(children_of(n)) if m.key == key]


class WarGuards(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gates = {n.key: n for n in parse_file(MOD / "common/scripted_triggers/DHGE_v650p2_wars.txt")}
        cls.events = {first_scalar(children_of(n), "id"): n
                      for src in ("DHGE_v650p2_war_guard", "PRU_events")
                      for n in parse_file(MOD / f"events/{src}.txt") if n.key == "country_event"}

    def test_no_inline_peace(self):
        hooks = {"on_declare_war", "on_war_relation_added"}
        seen = set()
        for path in (MOD / "common/on_actions").glob("*.txt"):
            if not any(key in path.read_text("utf-8-sig") for key in hooks):
                continue
            for n in walk_nodes(parse_file(path)):
                if n.key in hooks:
                    seen.add(n.key)
                    self.assertEqual(values(n, "white_peace"), [], (path, n.line))
        self.assertEqual(seen, hooks)

    def test_queue_and_revalidate_same_pair(self):
        actions, = parse_file(MOD / "common/on_actions/DHGE_v301_asia_on_actions.txt")
        hook = one(actions, "on_war_relation_added")
        sender, = [n for n in walk_nodes([hook]) if n.key == "FROM"
                   and any(first_scalar(children_of(e), "id") == "DHGE_war_guard.1"
                           for e in get_nodes(children_of(n), "country_event"))]
        self.assertEqual(one(one(sender, "country_event"), "hours").value, "1")
        self.assertEqual(one(one(sender, "set_country_flag"), "flag").value, "DHGE_p2_pending_@ROOT")
        self.assertIn("DHGE_p2_pending_@FROM", values(hook, "has_country_flag"))
        self.assertIn("DHGE_p2_pending_@ROOT", values(hook, "has_country_flag"))
        self.assertEqual(values(hook, "DHGE_p2_review_war_pair"), ["yes"])
        event = self.events["DHGE_war_guard.1"]
        branch = one(one(event, "immediate"), "if")
        limit = one(branch, "limit")
        self.assertEqual(one(limit, "has_country_flag").value, "DHGE_p2_pending_@FROM")
        self.assertEqual(one(limit, "has_war_with").value, "FROM")
        self.assertEqual(one(limit, "DHGE_p2_review_war_pair").value, "yes")
        self.assertEqual(one(one(branch, "FROM"), "white_peace").value, "ROOT")
        self.assertEqual(values(event, "white_peace"), ["ROOT"])
        self.assertFalse(values(event, "every_enemy_country") or values(event, "every_country"))

    def test_zarumilla_pairs(self):
        # Evaluate only the local-intervention predicate against both callback orientations.
        def eligible(a, b, player=None, goal=None, war=True, active=True):
            def check(node, tag):
                k, v = node.key, node.value
                if k == "OR":
                    return any(check(c, tag) for c in v)
                if k == "NOT":
                    child, = v
                    return not check(child, tag)
                if k in ("PRU", "ECU", "FROM"):
                    return all(check(c, b if k == "FROM" else k) for c in v)
                if k in ("AND", "DHGE_p2_zarumilla_intervention", "DHGE_p2_local_party") and isinstance(v, list):
                    return all(check(c, tag) for c in v)
                if k == "DHGE_p2_local_party":
                    return check(self.gates[k], tag) == (v == "yes")
                if k == "tag":
                    return tag == v
                if k == "date":
                    self.assertEqual(node.op, "<")
                    return (1941, 7, 6) < tuple(map(int, v.split(".")))
                if k == "has_war_with_wargoal_against":
                    target = {"ROOT": a, "FROM": b}[one(node, "target").value]
                    return goal == (tag, target)
                if k == "has_global_flag":
                    return active
                if k == "has_country_flag":
                    return tag in ("PRU", "ECU") and v == "DHGE_ecu_pru_local_war"
                if k == "is_ai":
                    return (tag != player) == (v == "yes")
                if k == "exists":
                    return v == "yes"
                if k == "has_war_with":
                    return war and (tag, v) == ("PRU", "ECU")
                self.fail(k)
            return check(self.gates["DHGE_p2_zarumilla_intervention"], a)

        for a, b in (("ENG", "ECU"), ("ECU", "ENG"), ("PRU", "USA"), ("USA", "PRU")):
            self.assertTrue(eligible(a, b))
            self.assertFalse(eligible(a, b, player="ECU"))
            self.assertFalse(eligible(a, b, goal=(a, b)))
            self.assertFalse(eligible(a, b, goal=(b, a)))
            self.assertFalse(eligible(a, b, war=False))
            self.assertFalse(eligible(a, b, active=False))
        for pair in (("PRU", "ECU"), ("ECU", "PRU"), ("ENG", "GER")):
            self.assertFalse(eligible(*pair))

    def test_players_and_later_bookmarks(self):
        for key in ("DHGE_p2_review_war_pair", "DHGE_p2_west_window"):
            gate = self.gates[key]
            self.assertEqual(one(gate, "is_ai").value, "yes")
            self.assertEqual(one(one(gate, "FROM"), "is_ai").value, "yes")
            self.assertEqual(one(gate, "DHGE_act1_live").value, "yes")
            self.assertIn("DHGE_act2_active", values(gate, "has_global_flag"))

    def test_no_duplicate_border_war_or_stale_victory(self):
        start = self.events["PRU_Ecuador_War.1"]
        self.assertIn("DHGE_v520_zarumilla_fired", values(self.gates["DHGE_p2_pru_ecu_eligible"], "has_global_flag"))
        self.assertEqual(one(one(start, "immediate"), "set_global_flag").value, "DHGE_v650_pru_ecu_crisis_fired")
        self.assertEqual(len(values(start, "DHGE_p2_pru_ecu_eligible")), 3)
        timer, = [n for n in walk_nodes([start]) if n.key == "country_event"
                  and first_scalar(children_of(n), "id") == "DHGE_war_guard.4"]
        self.assertEqual(one(timer, "days").value, "45")
        self.assertEqual(values(self.events["DHGE_war_guard.4"], "DHGE_p2_end_local_war"), ["yes"])
        for number in (4, 7):
            event = self.events[f"PRU_Ecuador_War.{number}"]
            branch = one(one(event, "option"), "if")
            self.assertEqual(one(one(branch, "limit"), "has_war_with").value, "ECU")
            self.assertEqual(values(branch, "DHGE_p2_release_local_locks"), ["yes"])

    def test_japan_xij_exceptions(self):
        strategy, = parse_file(MOD / "common/ai_strategy/DHGE_v650p2_wars.txt")
        self.assertEqual(one(strategy, "abort_when_not_enabled").value, "yes")
        self.assertEqual(one(one(strategy, "ai_strategy"), "id").value, "XIJ")
        enabled = one(strategy, "enable")
        self.assertEqual(one(one(enabled, "XIJ"), "DHGE_p2_soviet_side").value, "yes")
        for n in (enabled, self.gates["DHGE_p2_north_pair"]):
            self.assertEqual(one(n, "DHGE_p2_north_guard").value, "yes")
        north = self.gates["DHGE_p2_north_guard"]
        self.assertIn("DHGE_jap_sov_intentional_war", values(north, "has_global_flag"))
        self.assertIn("DHGE_ai_stance_JAP_strike_north", values(north, "has_country_flag"))
        self.assertIn("DHGE_SOV_operation_august_storm", values(north, "has_completed_focus"))
