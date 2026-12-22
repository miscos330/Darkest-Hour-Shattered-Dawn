"""Replay theater eligibility and simultaneous additions of multiple opponents."""
from pathlib import Path
import operator
import unittest

from tools.pdx_parser import children_of, first_scalar, get_nodes, parse_file

PATH = Path(__file__).resolve().parents[1] / "mod/common/on_actions/DHGE_v241_theater_pacing.txt"
DEFENSE = "DHGE_v241_SIA_chao_phraya_defense"
CAP = "DHGE_v301_SIA_defensive_cap"


def one(n, key):
    child, = get_nodes(children_of(n), key)
    return child


def eligible(node, root, other, date, *, ideas=(), enemies=(), malaya=True, ai=True, live=True):
    """Subset of the live script used by the top-level gate and the SIA branch."""
    def check(n, country):
        k, v = n.key, n.value
        if k in ("ROOT", "FROM", "SIA", "MAL"):
            return all(check(x, {"ROOT": root, "FROM": other}.get(k, k)) for x in v)
        if k in ("limit", "AND", "OR", "NOT"):
            result = (any if k == "OR" else all)(check(x, country) for x in v)
            return not result if k == "NOT" else result
        if k == "date":
            return {"<": operator.lt, ">": operator.gt}[n.op](date, tuple(map(int, v.split("."))))
        if k == "original_tag":
            return country == v
        if k == "DHGE_act1_live":
            return live == (v == "yes")
        if country == "MAL" and k == "has_capitulated":
            return malaya == (v == "no")
        if country == "SIA":
            if k == "has_idea":
                return v in ideas
            if k == "has_war_with":
                return v in enemies
            return {"is_ai": "yes" if ai else "no", "exists": "yes",
                    "has_capitulated": "no", "is_in_faction_with": "JAP"}[k] == v
        raise AssertionError((country, k))

    return check(node, root)


def war_gate(path):
    actions, = parse_file(path)
    branch = one(one(one(actions, "on_war_relation_added"), "effect"), "if")
    siam, = [b for b in get_nodes(children_of(branch), "if") if get_nodes(children_of(b), "SIA")]
    return one(branch, "limit"), siam


class Theater(unittest.TestCase):
    def test_all_war_theaters_and_dates(self):
        gate, _ = war_gate(PATH)
        for party, opponent, date in (
            ("AOI", "ENG", (1940, 6, 1)), ("GRE", "ITA", (1940, 10, 1)),
            ("GRE", "GER", (1945, 6, 1)), ("SOM", "ETH", (1935, 10, 1)),
            ("SPA", "SPA", (1936, 7, 1)), ("RIF", "SPA", (1938, 9, 30)),
            ("SIA", "MAL", (1941, 12, 25)), ("RAJ", "GER", (1940, 2, 1)),
            ("NEP", "JAP", (1942, 1, 1)), ("SLI", "JAP", (1942, 1, 1)),
            ("PRC", "JAP", (1937, 7, 7)), ("GXC", "JAP", (1938, 1, 1)),
        ):
            self.assertTrue(eligible(gate, party, opponent, date))
            self.assertTrue(eligible(gate, opponent, party, date))
            self.assertFalse(eligible(gate, party, opponent, date, live=False))
        self.assertFalse(eligible(gate, "RIF", "SPA", (1938, 10, 1)))
        self.assertFalse(eligible(gate, "USA", "ENG", (1941, 12, 25)))

    def test_siam_only_runs_when_an_idea_can_change(self):
        _, siam = war_gate(PATH)
        gate = one(siam, "limit")
        effect = one(siam, "SIA")
        self.assertIn("DHGE_V241_SIA_DEFENSE_ACTIVATED", first_scalar(children_of(effect), "log"))
        ideas = set()

        def fire(**kw):
            def match(n):
                root, other = ("MAL", "SIA") if n is gate else ("SIA", "MAL")
                return eligible(n, root, other, (1941, 12, 25), ideas=ideas, **kw)
            if not match(gate):
                return False
            before = ideas.copy()
            for action in get_nodes(children_of(effect), "if"):
                if match(one(action, "limit")):
                    ideas.add(one(action, "add_ideas").value)
            self.assertNotEqual(before, ideas)
            return True

        self.assertFalse(fire(enemies={"CHI"}))
        self.assertFalse(fire(enemies={"MAL"}, ai=False))
        self.assertEqual(sum(fire(enemies={"MAL"}) for _ in range(49)), 1)
        self.assertEqual(ideas, {DEFENSE, CAP})
        ideas.remove(CAP)
        self.assertFalse(fire(enemies={"ENG"}, malaya=False))
        self.assertTrue(fire(enemies={"RAJ"}))
        ideas.remove(DEFENSE)
        self.assertTrue(fire(enemies={"BRM"}))
        self.assertEqual(ideas, {DEFENSE, CAP})

    def test_malaya_checks_before_diplomacy(self):
        actions, = parse_file(PATH)
        branch = one(one(one(actions, "on_state_control_changed"), "effect"), "if")
        gate = one(branch, "limit")
        states = one(gate, "FROM.FROM")
        self.assertEqual({n.value for n in children_of(one(states, "OR"))}, {"336", "1009", "1011", "1007", "1319"})
        self.assertLess(one(gate, "date").line, states.line)
        self.assertLess(states.line, one(gate, "JAP").line)
        self.assertEqual(one(one(branch, "JAP"), "set_state_controller").value, "FROM.FROM")
