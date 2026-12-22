"""Exercise the real lease and dispatch script with a finite supply of mock topics."""
from collections import defaultdict
from pathlib import Path
import operator
import unittest

from tools.pdx_parser import children_of, get_nodes, parse_file, walk_nodes

COMMON = Path(__file__).resolve().parents[1] / "mod/common"
AR = "DHGE_ar_"
LEASED = AR + "leased_slots"
SLOTS = [AR + f"s{i}_tech_id" for i in (1, 2, 3, 4, "b")]


def one(n, key):
    child, = get_nodes(children_of(n), key)
    return child


class Research(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.effects = {e.key: e for e in parse_file(COMMON / "scripted_effects/DHGE_auto_research_effects.txt")}
        cls.can_fill, = parse_file(COMMON / "scripted_triggers/DHGE_v660a_research.txt")

    def test_calendar(self):
        calendar, = get_nodes(parse_file(COMMON / "scripted_effects/DHGE_auto_sense_effects.txt"),
                              "DHGE_auto_update_cur_year_effect")
        for year in range(1933, 1982):
            for branch in children_of(calendar):
                if branch.key != "else":
                    date = one(one(branch, "limit"), "date")
                    self.assertEqual(date.op, ">")
                    if (year, 1, 1) <= tuple(map(int, date.value.split("."))):
                        continue
                self.assertEqual(one(one(branch, "set_variable"), "DHGE_auto_cur_year").value, str(year))
                break
            else:
                self.fail(year)
        picker = self.effects[AR + "pick_next_for_slot_v3"]
        changes = [n for n in walk_nodes([picker]) if n.key == AR + "yr_cap"]
        self.assertEqual([n.value for n in changes], ["DHGE_auto_cur_year"])
        ahead, = [n for n in children_of(picker) if get_nodes(children_of(n), AR + "pick_ahead1")]
        self.assertEqual([c.value for c in walk_nodes([one(ahead, "limit")]) if c.key == AR + "ahead_mode"], ["1"])

    def test_exclusions_before_payment(self):
        for i, slot in enumerate(SLOTS):
            effect = self.effects[AR + "dispatch_" + ("obsolete" if i == 4 else f"slot{i + 1}") + "_effect"]
            exclusions = [n for n in walk_nodes([effect]) if n.key in {AR + f"x{x}" for x in range(1, 5)}]
            self.assertEqual({n.value for n in exclusions}, set(SLOTS) - {slot})
            pick = next(n for n in walk_nodes([effect]) if n.key.startswith(AR + "pick_"))
            self.assertLess(max(n.line for n in exclusions), pick.line)
        pay, = [n for n in walk_nodes([effect]) if n.key == "if" and get_nodes(children_of(n), "set_variable")]
        self.assertEqual(one(one(one(pay, "limit"), "check_variable"), AR + "pid").op, ">")
        self.assertIn("money_to_gain", [n.key for n in walk_nodes([pay])])

    def check(self, n):
        if n.key == "NOT":
            expr, = children_of(n)
            return not self.check(expr)
        if n.key == AR + "can_fill_slot" and n is not self.can_fill:
            return self.check(self.can_fill)
        if n.key in ("limit", "OR", "AND") or n is self.can_fill:
            return (any if n.key == "OR" else all)(self.check(c) for c in children_of(n))
        if n.key == "check_variable":
            n, = children_of(n)
        return {"<": operator.lt, ">": operator.gt, "=": operator.eq}[n.op](self.v[n.key], self.value(n.value))

    def value(self, text):
        return int(text) if text.isdigit() else self.v[text]

    def run_block(self, node):
        for n in children_of(node):
            k = n.key
            if k in ("limit", "log", "DHGE_auto_update_cur_year_effect"):
                continue
            if k == "if":
                taken = self.check(one(n, "limit"))
                if taken:
                    self.run_block(n)
            elif k == "else":
                if not taken:
                    self.run_block(n)
            elif k == "while_loop_effect":
                for _ in range(5):
                    if not self.check(one(n, "limit")):
                        break
                    self.run_block(n)
                else:
                    self.fail("lease return loop")
            elif k == "add_research_slot":
                self.v["amount_research_slots"] += int(n.value)
                self.assertGreaterEqual(self.v["amount_research_slots"], 0)
            elif k == "clamp_temp_variable":
                key = one(n, "var").value
                self.v[key] = min(int(one(n, "max").value), max(self.v[key], int(one(n, "min").value)))
            elif k == AR + "pick_next_for_slot_v3":
                excluded = {self.v[AR + f"x{x}"] for x in range(1, 5)}
                self.v[AR + "pid"] = next((x for x in self.pool if x not in excluded), 0)
            elif k in self.effects:
                self.run_block(self.effects[k])
            else:
                field, = children_of(n)
                value = self.value(field.value)
                if k in ("set_variable", "set_temp_variable"):
                    self.v[field.key] = value
                elif k in ("add_to_variable", "add_to_temp_variable", "subtract_from_variable", "subtract_from_temp_variable"):
                    self.v[field.key] += -value if k.startswith("subtract") else value
                else:
                    self.fail(k)

    def dispatch(self, mode, target):
        self.v[AR + "mode"] = mode
        self.v[AR + "target_slots"] = target
        self.run_block(self.effects[AR + "sync_leased_slots_effect"])
        self.run_block(self.effects[AR + "fill_slots_effect"])
        active = [self.v[k] for k in SLOTS[:4] if self.v[k]]
        self.assertEqual(len(active), self.v[LEASED])
        self.assertEqual(len(set(active)), len(active))
        self.assertNotIn(self.v[SLOTS[4]], active)

    def test_slot_limits_and_stop(self):
        for total in range(7):
            for topics in range(6):
                for target in (1, 2, 4):
                    self.pool = range(1, topics + 1)
                    self.v = defaultdict(int, amount_research_slots=total)
                    self.dispatch(1, target)
                    count = min(topics, target, max(total - int(target != 4), 0))
                    self.assertEqual(self.v[LEASED], count)
                    self.assertEqual(self.v["amount_research_slots"], total - count)
                    self.dispatch(1, target)
                    self.assertEqual(self.v[LEASED], count)
                    self.dispatch(0, target)
                    self.assertEqual(self.v["amount_research_slots"], total)

    def test_hole_and_downsize(self):
        self.pool = range(1, 6)
        self.v = defaultdict(int, amount_research_slots=4)
        self.v[SLOTS[4]] = 1
        self.dispatch(3, 4)
        self.assertEqual([self.v[k] for k in SLOTS], [2, 3, 4, 5, 1])
        self.v[AR + "s3_prog"] = 27
        self.v[SLOTS[0]] = 0
        self.pool = []
        self.v[AR + "busy"] -= 1
        self.run_block(self.effects[AR + "fill_slots_effect"])
        self.assertEqual(self.v["amount_research_slots"], 1)
        self.dispatch(3, 2)
        self.assertEqual([self.v[k] for k in SLOTS], [0, 3, 4, 0, 1])
        self.assertEqual(self.v[AR + "s3_prog"], 27)
        self.dispatch(2, 2)
        self.assertEqual(self.v["amount_research_slots"], 4)
        self.assertEqual(self.v[SLOTS[4]], 1)

    def test_no_empty_paths(self):
        for name in ("LAND_Infantry", "LAND_Support_Companies"):
            for n in walk_nodes(parse_file(COMMON / f"technologies/{name}.txt")):
                if n.key == "path":
                    self.assertTrue(one(n, "leads_to_tech").value)
