"""Russian route flags in the summits and the crown accord.

A reader of a retired route flag must also accept its successor, every flag read in the two files must be written
somewhere, and the conditions themselves are worked out for the combinations of coup, tsar and Edward.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / "mod"
ACCORD = "common/decisions/DHGE_med_world_decisions.txt"
SUMMIT = "common/on_actions/DHGE_global_blocs_on_actions.txt"
GATE_1950 = "common/scripted_triggers/p8_core.txt"
# retired name -> the name written since v2.0.0
SUCCESSOR = {"DHGE_SOV_tsar_active": "DHGE_sov_white_path_tsar", "DHGE_SOV_trotsky_active": "DHGE_sov_path_trotsky"}
TOKEN = re.compile(r'#[^\n]*|"[^"]*"|[{}=<>]|[^\s{}=<>#"]+')
WRITE = re.compile(r"\bset_(?:country|global)_flag\s*=\s*(?:\{[^{}]*?\bflag\s*=\s*)?([\w@.:]+)")


def parse(text):
    """[(key, operator, value)]; value is a string or a list, a bare word has operator None."""
    tokens = [t for t in TOKEN.findall(text.lstrip("\ufeff")) if t[0] != "#"]
    stack, items, i = [], [], 0
    while i < len(tokens):
        t = tokens[i]
        if t == "}":
            items, i = stack.pop(), i + 1
        elif i + 2 < len(tokens) and tokens[i + 1] in "=<>":
            if tokens[i + 2] == "{":
                block = []
                items.append((t, "=", block))
                stack.append(items)
                items = block
            else:
                items.append((t, tokens[i + 1], tokens[i + 2]))
            i += 3
        else:
            items.append((t, None, None))
            i += 1
    assert not stack, "unbalanced braces"
    return items


def load(name):
    return parse((MOD / name).read_text(encoding="utf-8-sig"))


def blocks(items, key=None):
    yield key, items
    for k, _, v in items:
        if isinstance(v, list):
            yield from blocks(v, k)


def flags(items):
    return {v for k, _, v in items if k in ("has_country_flag", "has_global_flag") and isinstance(v, str)}


def find(items, *path):
    for key in path:
        items = next(v for k, _, v in items if k == key)
    return items


def scripts():
    for folder in ("common", "events", "history"):
        yield from sorted((MOD / folder).rglob("*.txt"))


class World:
    """Just enough of the game to work out the conditions of the two files."""

    def __init__(self, start=(1933, 1, 1), coup38=False, globals_=(), rule_1950="M50_AUTO", **countries):
        self.start, self.coup38 = start, coup38
        self.rules = {"DHGE_M50_MODE": rule_1950}
        self.globals = set(globals_)
        self.flags = {t: set(countries.get(t, ())) for t in ("GER", "SOV", "ENG", "FRA", "ITA", "USA", "JAP")}
        self.events = []

    def test(self, items, tag):
        return all(self.one(k, op, v, tag) for k, op, v in items)

    def one(self, k, op, v, tag):
        if k in ("AND", "limit", "hidden_trigger"):
            return self.test(v, tag)
        if k == "OR":
            return any(self.one(*item, tag) for item in v)
        if k == "NOT":
            return not any(self.one(*item, tag) for item in v)
        if k in self.flags:
            return self.test(v, k)
        if k == "has_country_flag":
            return v in self.flags[tag]
        if k == "has_global_flag":
            return v in self.globals
        if k == "tag":
            return v == tag
        if k == "DHGE_s38_coup_done":
            return self.coup38
        if k == "p8_enabled":
            return self.test(find(load(GATE_1950), k), tag) == (v == "yes")
        if k == "has_game_rule":
            return self.rules[find(v, "rule")] == find(v, "option")
        if k == "has_start_date":
            day = tuple(map(int, v.split(".")))
            return self.start < day if op == "<" else self.start > day
        if k == "has_political_power":
            return True
        if k in ("has_idea", "has_war_with"):
            return False
        raise AssertionError(f"unknown trigger {k}")

    def run(self, items, tag):
        for k, _, v in items:
            if k == "if":
                if self.test(find(v, "limit"), tag):
                    self.run([x for x in v if x[0] != "limit"], tag)
            elif k in self.flags:
                self.run(v, k)
            elif k == "set_global_flag":
                self.globals.add(v)
            elif k == "country_event":
                self.events.append((tag, find(v, "id")))
            elif k not in ("set_variable", "DHGE_fire_super_event_effect"):
                raise AssertionError(f"unknown effect {k}")


COUP, TSAR, OLD = "DHGE_mil_coup_active", "DHGE_sov_white_path_tsar", "DHGE_SOV_tsar_active"
EDWARD, RED, TROTSKY = "DHGE_ENG_edward_active", "DHGE_red_revolution_active", "DHGE_sov_path_trotsky"


class RouteFlagTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = {p: p.read_text(encoding="utf-8-sig", errors="replace") for p in scripts()}
        cls.written = set()
        for text in cls.text.values():
            cls.written |= set(WRITE.findall(re.sub(r"#[^\n]*", "", text)))
        cls.summit = find(load(SUMMIT), "on_actions", "on_monthly_GER", "effect")
        cls.accord = find(load(ACCORD), "DHGE_world_redux_cat", "DHGE_WORLD_proclaim_royal_accord")

    def test_readers_of_a_retired_name_accept_the_new_one(self):
        bad = []
        for path, text in self.text.items():
            if not any(old in text for old in SUCCESSOR):
                continue
            for key, block in blocks(parse(text)):
                for old, new in SUCCESSOR.items():
                    if old in flags(block) and not (key == "OR" and new in flags(block)):
                        bad.append(f"{path.relative_to(MOD).as_posix()}: {old}")
        self.assertEqual(bad, [])

    def test_the_two_files_always_accept_both_names(self):
        for name in (ACCORD, SUMMIT):
            for key, block in blocks(load(name)):
                for pair in SUCCESSOR.items():
                    if flags(block) & set(pair):
                        self.assertTrue(key == "OR" and flags(block) >= set(pair), f"{name}: only one of {pair}")

    def test_every_flag_read_in_the_two_files_is_written(self):
        for name in (ACCORD, SUMMIT):
            for key, block in blocks(load(name)):
                for flag in flags(block) - self.written:
                    new = SUCCESSOR.get(flag)
                    self.assertTrue(key == "OR" and new in flags(block) and new in self.written,
                                    f"{name}: {flag} is written nowhere")

    def months(self, world, count=1):
        for _ in range(count):
            world.run(self.summit, "GER")
        return sorted(world.events)

    def signs(self, world):
        visible, available = find(self.accord, "visible"), find(self.accord, "available")
        return {t: (world.test(visible, t), world.test(available, t)) for t in ("GER", "SOV", "ENG")}

    def test_the_gate_of_the_1950_start(self):
        for start, rule, wanted in (((1933, 1, 1), "M50_AUTO", False), ((1938, 9, 28), "M50_AUTO", False),
                                    ((1946, 1, 1), "M50_AUTO", False), ((1950, 1, 1), "M50_AUTO", True),
                                    ((1950, 1, 1), "M50_MANUAL", True), ((1950, 1, 1), "M50_OFF", False)):
            with self.subTest(start=start, rule=rule):
                self.assertEqual(World(start=start, rule_1950=rule).test([("p8_enabled", "=", "yes")], "GER"), wanted)

    def test_summit_of_three_crowns(self):
        ev = "DHGE_gb.1"
        cases = {
            "coup + tsar": (World(GER=[COUP], SOV=[TSAR]), ["GER", "SOV"]),
            "coup + tsar, flag of an old save": (World(GER=[COUP], SOV=[OLD]), ["GER", "SOV"]),
            "coup + tsar, both flags": (World(GER=[COUP], SOV=[TSAR, OLD]), ["GER", "SOV"]),
            "coup + Edward": (World(GER=[COUP], ENG=[EDWARD]), ["ENG", "GER"]),
            "coup + tsar + Edward": (World(GER=[COUP], SOV=[TSAR], ENG=[EDWARD]), ["ENG", "GER", "SOV"]),
            "coup alone": (World(GER=[COUP]), []),
            "tsar alone": (World(SOV=[TSAR]), []),
            "coup + Denikin": (World(GER=[COUP], SOV=["DHGE_sov_white_path_denikin"]), []),
            "coup + prepared tsar": (World(GER=[COUP], SOV=["DHGE_SOV_white_active", "DHGE_unlock_SOV_tsar"]), []),
            "already met": (World(GER=[COUP], SOV=[TSAR], globals_=["DHGE_gb_three_crowns_fired"]), []),
        }
        for name, (world, who) in cases.items():
            with self.subTest(name):
                self.assertEqual(self.months(world, 3), [(t, ev) for t in who])

    def test_summit_of_the_communes(self):
        """Russia under Trotsky makes the summit possible and is invited to it."""
        for name, flag in (("new", TROTSKY), ("old save", "DHGE_SOV_trotsky_active")):
            with self.subTest(name):
                self.assertEqual(self.months(World(GER=[RED], SOV=[flag]), 3), [("GER", "DHGE_gb.2"), ("SOV", "DHGE_gb.2")])
        self.assertEqual(self.months(World(GER=[RED], SOV=["DHGE_sov_path_bukharin"])), [])

    def test_crown_accord(self):
        yes, seen, no = (True, True), (True, False), (False, False)
        cases = {
            "coup + tsar": (World(GER=[COUP], SOV=[TSAR]), dict(GER=yes, SOV=yes, ENG=(False, True))),
            "coup + tsar, flag of an old save": (World(GER=[COUP], SOV=[OLD]), dict(GER=yes, SOV=yes, ENG=(False, True))),
            "coup + Edward": (World(GER=[COUP], ENG=[EDWARD]), dict(GER=yes, SOV=(False, True), ENG=yes)),
            "tsar alone": (World(SOV=[TSAR]), dict(GER=(False, True), SOV=seen, ENG=(False, True))),
            "coup + Denikin": (World(GER=[COUP], SOV=["DHGE_sov_white_path_denikin"]),
                               dict(GER=seen, SOV=(False, True), ENG=(False, True))),
            "neither": (World(), dict(GER=no, SOV=no, ENG=no)),
        }
        for name, (world, want) in cases.items():
            with self.subTest(name):
                self.assertEqual(self.signs(world), want)
        for name, world in {
            "1938 coup": World(start=(1938, 9, 28), coup38=True, GER=[COUP], SOV=[TSAR]),
            "second act": World(GER=[COUP], SOV=[TSAR], globals_=["DHGE_act2_active"]),
            "1946 start": World(start=(1946, 1, 1), GER=[COUP], SOV=[TSAR]),
        }.items():
            with self.subTest(name):
                self.assertFalse(any(v for v, _ in self.signs(world).values()))


if __name__ == "__main__":
    unittest.main()
