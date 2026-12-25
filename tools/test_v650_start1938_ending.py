"""Endings of the 1938 plot (.56 .156 .190 .96-.99, M12, thresholds, handover), played by a small interpreter."""

from __future__ import annotations

import itertools
import random
import re
import unittest
from pathlib import Path

from tools.pdx_parser import Node, parse_file, strip_quotes, walk_nodes

MOD = Path(__file__).resolve().parents[1] / "mod"
LANGS = ("simp_chinese", "english")
P = "DHGE_s38_"
E = "DHGE_s38_ger."
WINDOWS = ("56", "156", "190", "96", "97", "98", "99")
TOO_LATE = P + "week_too_late"
OPTIONS = {  # the order of the options is the order of the defaults
    "56": "abcefg", "156": "a", "190": "a", "96": "abc", "97": "abc", "98": "abc", "99": "abce",
}
NUMBERS = {
    "simp_chinese": {
        "外国信用": "credit", "边境紧张": "border", "第三军区信任": "seat_wk3", "总参谋部信任": "seat_gs",
        "奥斯特的人信任": "seat_ost", "文官信任": "seat_civ", "债务": "debt", "服从": "obey",
    },
    "english": {
        "foreign credit": "credit", "border tension": "border", "third military district trust": "seat_wk3",
        "general staff trust": "seat_gs", "trust of oster's people": "seat_ost", "civilian trust": "seat_civ",
        "debt": "debt", "obedience": "obey",
    },
}
# Effects of the engine and of other files that are only written down.
SEEN = {
    "add_ideas", "remove_ideas", "add_timed_idea", "activate_mission", "remove_mission", "country_event", "promote_character",
    "add_country_leader_role", "deactivate_advisor", "set_portraits", "set_popularities", "set_politics", "set_party_name",
    "load_focus_tree", "unlock_national_focus", "uncomplete_national_focus", "mark_focus_tree_layout_dirty", "set_power_balance",
    "remove_active_faction", "remove_possible_reserve_or_militia_effect", "DHGE_v650_refresh_character_tokens_effect",
    "DHGE_refresh_coalition_strip_effect", "DHGE_mil_recruit_characters_effect", "DHGE_wei_recruit_characters_effect",
    P + "refresh_effect", P + "seat_check_effect", P + "table_advance_effect", P + "table_close_effect",
}


def children(node: Node) -> list[Node]:
    return node.value if isinstance(node.value, list) else []


def scalar(node: Node) -> str:
    return strip_quotes(node.value)


def field(nodes: list[Node], key: str) -> str:
    return next(scalar(c) for c in nodes if c.key == key)


def loc(lang: str, name: str) -> dict[str, str]:
    raw = (MOD / f"localisation/{lang}/DHGE_s38_{name}_l_{lang}.yml").read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf"), f"{lang}: no BOM"
    rows = re.findall(r'^ ([\w.]+):0 "(.*)"$', raw.decode("utf-8-sig").replace("\r\n", "\n"), re.M)
    assert len(dict(rows)) == len(rows), f"{lang}: duplicate key"
    return dict(rows)


def table(folder: str, pattern: str = "DHGE_s38_*.txt") -> dict[str, list[Node]]:
    return {n.key: n.value for fp in sorted((MOD / "common" / folder).glob(pattern))
            for n in parse_file(fp) if isinstance(n.value, list)}


LOC = {lang: loc(lang, "ending") for lang in LANGS}
# Words of other files that stand on these pages.
OTHERS = {lang: loc(lang, "week") | loc(lang, "crisis") | loc(lang, "table_ui") | loc(lang, "table") for lang in LANGS}
EVENT = {field(e.value, "id").removeprefix(E): e.value
         for e in parse_file(MOD / "events/DHGE_s38_ger_ending.txt") if e.key == "country_event"}
EFFECT = table("scripted_effects")
TRIGGER = table("scripted_triggers", "DHGE_scenario_triggers.txt") | table("scripted_triggers")
OWN_TEXT, TEXT = {}, {}
for name in ("week", "crisis", "table_ui", "table_core", "ending"):
    for d in parse_file(MOD / f"common/scripted_localisation/DHGE_s38_{name}.txt"):
        TEXT[field(d.value, "name")] = [c.value for c in d.value if c.key == "text"]
        if name == "ending":
            OWN_TEXT[field(d.value, "name")] = TEXT[field(d.value, "name")]


class Game:
    """One Germany. Unset variables are 0; an unknown trigger or effect is an error, never ignored."""

    def __init__(self, flags=(), **numbers):
        self.flags = {P + f for f in flags if f != "coup_done"}
        self.world = {P + "coup_succeeded"} if "coup_done" in flags else set()
        self.vars = {"DHGE_ger_mefo_debt" if k == "debt" else P + k: v for k, v in numbers.items()}
        self.temp: dict[str, float] = {}
        self.ideas, self.missions, self.focuses = set(), set(), set()
        self.leader, self.leaders = "GER_Erwin_von_Witzleben", {"GER_Erwin_von_Witzleben"}
        self.trace: list[tuple[str, object]] = []
        self.tips: list[str] = []

    def copy(self) -> "Game":
        new = Game()
        for k in ("flags", "world", "ideas", "missions", "focuses", "leaders"):
            setattr(new, k, set(getattr(self, k)))
        new.vars, new.leader = dict(self.vars), self.leader
        return new

    def get(self, name: str) -> float:
        try:
            return float(name)
        except ValueError:
            return self.temp.get(name, self.vars.get(name, 0))

    def true(self, nodes: list[Node]) -> bool:
        return all(self.one(n) for n in nodes)

    def one(self, n: Node) -> bool:
        k = n.key
        if k == "NOT":
            return not any(self.one(c) for c in n.value)
        if k == "OR":
            return any(self.one(c) for c in n.value)
        if k in ("AND", "limit"):
            return self.true(n.value)
        if k == "count_triggers":
            return sum(self.one(c) for c in n.value if c.key != "amount") >= int(field(n.value, "amount"))
        if k == "check_variable":
            (c,) = n.value
            a, b = self.get(c.key), self.get(c.value)
            return {"=": a == b, ">": a > b, "<": a < b}[c.op]
        if k in ("has_country_flag", "has_global_flag"):
            return n.value in (self.flags if k == "has_country_flag" else self.world)
        if k == "has_idea":
            return n.value in self.ideas
        if k == "has_active_mission":
            return n.value in self.missions
        if k == "has_completed_focus":
            return n.value in self.focuses
        if k == "has_character":
            return True
        if k == "has_power_balance":
            return False
        if k == "original_tag":
            return n.value == "GER"
        if k == "DHGE_start_1938":
            return n.value == "yes"
        if k.startswith("GER_"):
            (c,) = n.value
            return {"is_country_leader": self.leader == k, "can_be_country_leader": k in self.leaders}[c.key]
        if k in TRIGGER and n.value in ("yes", "no"):
            return self.true(TRIGGER[k]) == (n.value == "yes")
        raise AssertionError(f"line {n.line}: trigger {k}")

    def run(self, nodes: list[Node]) -> None:
        taken = False
        for n in nodes:
            k = n.key
            if k in ("if", "else_if", "else"):
                if k == "if":
                    taken = False
                if not taken and all(self.true(c.value) for c in n.value if c.key == "limit"):
                    taken = True
                    self.run([c for c in n.value if c.key != "limit"])
            elif k in ("name", "trigger", "log"):
                pass
            elif k == "hidden_effect":
                self.run(n.value)
            elif k == "custom_effect_tooltip":
                self.tips.append(scalar(n))
            elif k in ("set_variable", "add_to_variable", "multiply_variable", "set_temp_variable", "multiply_temp_variable"):
                (c,) = n.value
                store = self.temp if "temp" in k else self.vars
                old, new = self.get(c.key), self.get(c.value)
                store[c.key] = {"s": new, "a": old + new, "m": old * new}[k[0]]
            elif k == "clamp_variable":
                name = field(n.value, "var")
                self.vars[name] = min(max(self.get(name), self.get(field(n.value, "min"))), self.get(field(n.value, "max")))
            elif k == "round_variable":
                self.vars[n.value] = int(self.get(n.value) + 0.5)
            elif k == "set_country_flag":
                self.flags.add(n.value)
            elif k == "clr_country_flag":
                self.flags.discard(n.value)
            elif k == "set_global_flag":
                self.world.add(n.value)
            elif k in SEEN:
                self.trace.append((k, n.value))
                self.engine(k, n.value)
            elif k in EFFECT:
                self.run(EFFECT[k])
            else:
                raise AssertionError(f"line {n.line}: effect {k}")

    def engine(self, k: str, value) -> None:
        if k == "add_ideas":
            self.ideas.add(value)
        elif k == "add_timed_idea":
            self.ideas.add(field(value, "idea"))
        elif k == "remove_ideas":
            self.ideas.discard(value)
        elif k == "activate_mission":
            self.missions.add(value)
        elif k == "remove_mission":
            self.missions.discard(value)
        elif k == "uncomplete_national_focus":
            self.focuses.discard(field(value, "focus"))
        elif k in ("promote_character", "add_country_leader_role"):
            self.leader = field(value, "character")
            self.leaders.add(self.leader)
        elif k == P + "table_close_effect":
            self.vars[P + "open"] = 0
        elif k == P + "refresh_effect":
            for name in ("obey", "credit", "border", "seat_gs", "seat_wk3", "seat_ost", "seat_civ"):
                self.vars[P + name] = min(max(self.get(P + name), 0), 100)

    def names(self, effect: str) -> list:
        return [v for k, v in self.trace if k == effect]

    def numbers(self) -> dict[str, float]:
        return {k: self.get("DHGE_ger_mefo_debt" if k == "debt" else P + k) for k in NUMBERS["english"].values()}

    def options(self, event: str) -> dict[str, list[Node]]:
        out = {}
        for o in (c.value for c in EVENT[event] if c.key == "option"):
            if all(self.true(c.value) for c in o if c.key == "trigger"):
                out[field(o, "name")] = o
        return out

    def open(self, event: str) -> "Game":
        self.vars[P + "open"] = 1000 + int(event)
        for n in EVENT[event]:
            if n.key == "immediate":
                self.run(n.value)
        return self

    def choose(self, event: str, letter: str) -> "Game":
        self.run(self.options(event)[E + event + "." + letter])
        return self

    def pick(self, name: str) -> str:
        for text in TEXT[name]:
            if all(self.true(c.value) for c in text if c.key == "trigger"):
                return field(text, "localization_key")
        raise AssertionError(f"{name}: no text")

    def render(self, key: str, lang: str, used: set | None = None) -> str:
        def part(m):
            choice = self.pick(m[1])
            if used is not None:
                used.add((m[1], choice))
            return self.render(choice, lang, used) if choice else ""

        text = re.sub(r"\[(?:This|Root)\.(\w+)\]", part, (LOC[lang] | OTHERS[lang])[key])
        return re.sub(r"\[\?(\w+)\|0\]", lambda m: f"{self.get(m[1]):.0f}", text).replace("\\n", "\n")


def mil(**k) -> Game:
    flags = {"coup_done", "route_military"} | set(k.pop("flags", ()))
    return Game(flags, **(dict(day=90, oath=2, obey=60, credit=50, seat_gs=50, seat_wk3=45, seat_ost=45, seat_civ=45, debt=70) | k))


def rep(**k) -> Game:
    flags = {"coup_done", "route_republic"} | set(k.pop("flags", ()))
    return Game(flags, **(dict(day=90, oath=1, obey=40, credit=60, seat_gs=45, seat_wk3=45, seat_ost=45, seat_civ=55, debt=70) | k))


def late(**k) -> Game:
    """Day 150, neither side has what it needs."""
    g = Game({"coup_done", "caretaker"} | set(k.pop("flags", ())),
             **(dict(day=150, oath=2, obey=55, credit=50, seat_gs=40, seat_wk3=45, seat_ost=45, seat_civ=40, debt=70) | k))
    g.missions.add(P + "m_enough_ministers")
    g.ideas.add(P + "caretaker_spirit")
    return g


def said(tips: list[str], lang: str) -> dict[str, int]:
    names, out = NUMBERS[lang], {}
    for n, v in re.findall(rf"({'|'.join(names)}) ([+-]\d+)(?!%)", " ".join(LOC[lang][t] for t in tips).lower()):
        out[names[n]] = out.get(names[n], 0) + int(v)
    return out


def states(event: str):
    """Random plots that let the window come."""
    rng = random.Random(1938 + int(event))
    flags = ("promised_transfer", "named_vote_day", "name_pledged", "m7_lost", "m11_won", "drawer_done", "vienna_office_shut",
             "goring_yes", "sudeten_transferred", "vote_booked", "vote_held", "withdrawal_signed", "brought_back", "shots_examined",
             "f_open_gate", "f_every_name", "f_officers_testify", "promise_east", "promise_orders", "promise_immunity",
             "gs_left", "ost_left")
    codes = {"a_28": 3, "a_82": 2, "a_51": 3, "a_92": 3, "a_36": 3, "a_32": 3, "a_30": 3, "a_121": 3, "goring_end": 4, "a_41": 3, "a_49": 3,
             "oath": 3, "offer": 3, "retained": 5, "a_69": 3}
    for _ in range(1500):
        on = {f for f in flags if rng.random() < 0.3} | {"coup_done", rng.choice(("route_republic", "route_military", "x"))}
        on |= {rng.choice(("law_repealed", "law_suspended", "x"))} | {f"outcome_{rng.choice(('alive', 'killed', 'escaped'))}"}
        n = {k: rng.randint(0, v) for k, v in codes.items()}
        n["a_51" if rng.random() < 0.5 else "a_92"] = 0
        if rng.random() < 0.6:
            n["offer"] = 1
            n["a_41"] = 3
        n |= {k: rng.randint(20, 85) for k in ("obey", "credit", "border", "seat_gs", "seat_wk3", "seat_ost", "seat_civ", "debt")}
        n["credit"] = rng.randint(35, 85)
        n |= {f"r{i}": rng.randint(0, 3) for i in range(2, 10)} | {"ss_stage": rng.randint(0, 3)}
        day = {"96": 98, "97": 110, "98": 124, "99": 138}.get(event) or rng.choice((90, 150))
        if day > 90:
            on.add("caretaker")
        if n["offer"] == 3:
            on.add("godesberg_once")
        g = Game(on, day=day, **n)
        if rng.random() < 0.4:
            g.world.add(P + "cze_signed")
        if event == "190":
            g.flags.add(P + rng.choice(("end_civil_war", "end_reichenau", "end_goring", "end_hitler_free", "end_war")))
            g.flags.add(P + rng.choice(("m2_split", "m2_waiting", "m2_success")))
        if event == "156":
            g.flags.discard(P + "had_156")
            g.open("56")
            g.run(next(iter(g.options("56").values())))
            if g.get(P + "open") != 1156:
                continue
        yield g


class TestWindows(unittest.TestCase):
    def test_shape(self):
        self.assertEqual(set(EVENT), set(WINDOWS))
        for event, nodes in EVENT.items():
            self.assertEqual((field(nodes, "is_triggered_only"), field(nodes, "timeout_days")), ("yes", "2"))
            self.assertNotIn("trigger", {n.key for n in nodes})
            names = [field(c.value, "name") for c in nodes if c.key == "option"]
            self.assertEqual(names, [f"{E}{event}.{x}" for x in OPTIONS[event]] + [TOO_LATE])

    def test_an_old_window_can_do_nothing(self):
        for event in WINDOWS:
            for g in itertools.islice(states(event), 40):
                g.trace.clear()
                for now in (0, 26, 999, 1000 + int(event) + 1):
                    g.vars[P + "open"] = now
                    options = g.options(event)
                    self.assertEqual(list(options), [TOO_LATE])
                    before = g.copy()
                    g.run(options[TOO_LATE])
                    self.assertEqual((g.vars, g.flags, g.trace), (before.vars, before.flags, []))

    def test_every_answer_closes_the_window_once(self):
        for event in WINDOWS:
            for g0 in itertools.islice(states(event), 300):
                g0.open(event)
                names = list(g0.options(event))
                self.assertTrue(names and TOO_LATE not in names, (event, g0.vars, g0.flags))
                for name in names:
                    g = g0.copy()
                    g.run(g.options(event)[name])
                    self.assertEqual(len(g.names(P + "table_close_effect")), 1, name)
                    self.assertEqual(g.get(f"{P}a_{event}"), OPTIONS[event].index(name[-1]) + 1)

    def test_silence_is_the_first_option(self):
        for event in WINDOWS:
            for g0 in itertools.islice(states(event), 300):
                a, b = g0.copy().open(event), g0.copy().open(event)
                a.run(next(iter(a.options(event).values())))
                b.run(EFFECT[f"{P}default_{event}_effect"])
                for g in (a, b):  # the daily tick closes the window when it settles
                    if event == "156" or g.get(P + "open") != 1156:
                        g.vars[P + "open"] = 0
                self.assertEqual((a.vars, a.flags, a.leader), (b.vars, b.flags, b.leader), event)

    def test_effect_lines_name_every_number_that_changes(self):
        seen = set()
        for event in WINDOWS:
            for g0 in states(event):
                g0 = g0.open(event)
                for name in g0.options(event):
                    g = g0.copy()
                    before = g.numbers()
                    g.run(g.options(event)[name])
                    moved = {k: v - before[k] for k, v in g.numbers().items() if v != before[k]}
                    for lang in LANGS:
                        self.assertEqual(said(g.tips, lang), moved, (name, lang, g.tips))
                    seen.update(g.tips)
        tips = {k for k in LOC["english"] if k.endswith("_tt")}
        self.assertEqual(seen, tips)


class TestEmptyChairs(unittest.TestCase):
    def test_who_has_left_asks_for_nothing(self):
        for event, all_, gs, ost, both in (("96", "abc", "bc", "ab", "b"), ("99", "abce", "bce", "abc", "bc")):
            for flags, letters in (((), all_), (("gs_left",), gs), (("ost_left",), ost), (("gs_left", "ost_left"), both)):
                g = late(flags=set(flags)).open(event)
                self.assertEqual("".join(o[-1] for o in g.options(event)), letters, (event, flags))
                for lang, names in (("simp_chinese", ("总参谋部", "奥斯特")), ("english", ("General Staff", "Oster"))):
                    text = g.render(f"{E}{event}.d", lang)
                    self.assertEqual(names[0] in text, "gs_left" not in flags, text)
                    self.assertEqual(names[1] in text, "ost_left" not in flags or event == "96", text)


class TestJudgement(unittest.TestCase):
    def letters(self, g: Game) -> str:
        return "".join(o[-1] for o in g.open("56").options("56"))

    def test_each_condition_of_the_military_way(self):
        self.assertEqual(self.letters(mil()), "ac")
        self.assertEqual(self.letters(mil(oath=3)), "ac")
        for bad in (dict(obey=59), dict(seat_gs=49), dict(oath=1), dict(oath=0), dict(flags={"gs_left"})):
            self.assertEqual(self.letters(mil(**bad)), "c", bad)
        self.assertEqual(self.letters(mil(obey=55, flags={"name_pledged"})), "ac")
        g = mil()
        g.flags.discard(P + "route_military")
        self.assertEqual(self.letters(g), "c")

    def test_each_condition_of_the_republic(self):
        self.assertEqual(self.letters(rep()), "bc")
        for bad in (dict(obey=39), dict(credit=59), dict(seat_civ=54), dict(oath=2), dict(flags={"godesberg_once"}), dict(a_41=1), dict(a_41=2),
                    dict(flags={"m7_lost"}), dict(flags={"civ_left"})):
            self.assertEqual(self.letters(rep(**bad)), "c", bad)
        self.assertEqual(self.letters(rep(a_41=1, flags={"brought_back"})), "bc")
        self.assertEqual(self.letters(rep(flags={"m7_lost", "m11_won"})), "bc")
        self.assertEqual(self.letters(rep(obey=35, flags={"name_pledged"})), "bc")

    def test_the_ministers_make_it_ten_easier(self):
        seats = dict(day=150, seat_gs=40, seat_wk3=40, seat_ost=40, seat_civ=20)
        self.assertEqual(self.letters(mil(flags={"caretaker"}, **seats)), "a")
        self.assertEqual(self.letters(rep(flags={"caretaker"}, **(seats | dict(seat_civ=45, seat_ost=20)))), "b")
        g = late(seat_gs=39, seat_wk3=40, seat_ost=40, seat_civ=39).open("56")
        self.assertIn(P + "m12_lost", g.flags)
        self.assertEqual(g.missions, set())
        g = late(seat_gs=80, seat_wk3=40, seat_ost=80, seat_civ=0, flags={"ost_left"}).open("56")
        self.assertIn(P + "m12_lost", g.flags)

    def test_the_last_day_goes_by_the_highest_seat(self):
        for seats, obey, wanted in (
                ((60, 50, 40, 40), 49, "g"), ((60, 50, 40, 40), 50, "e"), ((50, 60, 40, 40), 30, "e"), ((40, 50, 30, 60), 30, "f"),
                ((40, 50, 90, 60), 30, "f"), ((40, 60, 90, 50), 30, "e"), ((50, 50, 50, 50), 30, "g"), ((40, 50, 40, 50), 30, "e")):
            names = ("seat_gs", "seat_wk3", "seat_ost", "seat_civ")
            self.assertEqual(self.letters(late(obey=obey, **dict(zip(names, seats)))), wanted, (seats, obey))

    def test_there_is_always_exactly_one_way_out_on_the_last_day(self):
        for g in states("56"):
            letters = self.letters(g)
            if P + "caretaker" in g.flags:
                self.assertEqual(len(letters), 1, letters)
            else:
                self.assertEqual(letters[-1], "c")

    def test_the_caretaker_months(self):
        for pledged, loss in ((False, 10), (True, 15)):
            g = mil(obey=30, credit_gain=33, flags={"name_pledged"} if pledged else ()).open("56").choose("56", "c")
            self.assertEqual(g.get(P + "seat_gs"), 50 - loss)
            self.assertEqual((g.get(P + "credit"), g.get(P + "credit_gain")), (50, 18))
            self.assertEqual((g.ideas, g.missions), ({P + "caretaker_spirit"}, {P + "m_enough_ministers"}))
            self.assertFalse(g.names("country_event"))
            self.assertFalse(g.true(TRIGGER[P + "ok_56_trigger"]))
            g.vars[P + "day"] = 150
            self.assertTrue(g.true(TRIGGER[P + "ok_56_trigger"]))

    def test_beck_leaves_when_nobody_names_a_day(self):
        for flags, stays in ((set(), False), ({"promised_transfer"}, True)):
            g = mil(a_28=1, flags=flags)
            g.leader = "GER_Ludwig_Beck"
            g.leaders.add(g.leader)
            g.open("56")
            self.assertEqual(g.leader == "GER_Ludwig_Beck", stays)
            self.assertEqual("钥匙" in g.render(E + "56.d", "simp_chinese"), not stays)
            self.assertIn("Beck" if stays else "Witzleben", g.render(E + "56.a_tt", "english"))
            g.choose("56", "a")
            self.assertEqual(g.leader == "GER_Ludwig_Beck", stays)

    def test_another_way(self):
        g = rep(flags={"name_pledged"})
        g.focuses = {"DHGE_GER_s38_election_law", "DHGE_GER_s38_state_name"}
        g.run(EFFECT[P + "d_switch_effect"])
        self.assertEqual((g.focuses, g.get(P + "seat_civ"), g.get(P + "credit"), g.get(P + "need_obey_rep")), (set(), 45, 55, 40))
        self.assertFalse(g.flags & {P + "route_republic", P + "name_pledged"})


class TestHandover(unittest.TestCase):
    def shares(self, g: Game) -> dict[str, int]:
        (value,) = g.names("set_popularities")
        return {c.key: int(c.value) for c in value}

    def test_the_order_of_every_ending(self):
        cases = {"a": mil(), "b": rep(), "e": late(), "f": late(seat_civ=60), "1": mil(flags={"end_war"})}
        for letter, g in cases.items():
            event = "190" if letter == "1" else "56"
            g.open(event).choose(event, "a" if letter == "1" else letter)
            military = letter in "ae1"
            tree = "DHGE_GER_military_empire" if military else "DHGE_GER_weimar_republic"
            with self.subTest(letter):
                self.assertEqual(self.shares(g).keys(), {"authoritarian", "fascist", "democratic", "socialist", "communist"})
                self.assertEqual(sum(self.shares(g).values()), 100)
                self.assertEqual([field(t, "tree") for t in g.names("load_focus_tree")], [tree])
                self.assertEqual({field(t, "keep_completed") for t in g.names("load_focus_tree")}, {"yes"})
                order = [k for k, _ in g.trace]
                self.assertLess(order.index("set_popularities"), order.index("load_focus_tree"))
                self.assertLess(order.index("load_focus_tree"), order.index("unlock_national_focus"))
                self.assertTrue({P + "table_closed", "DHGE_route_locked"} <= g.flags)
                self.assertEqual((g.ideas & {P + "caretaker_spirit"}, g.missions), (set(), set()))
                self.assertEqual(len(g.names("set_power_balance")), 1)
                self.assertEqual(g.leader, "GER_Erwin_von_Witzleben" if military else "GER_Carl_Friedrich_Goerdeler")
                self.assertEqual("DHGE_mil_coup_active" in g.flags, military)
                self.assertEqual("DHGE_wei_republic_active" in g.flags, not military)
                events = g.names("country_event")
                votes = [v for v in events if isinstance(v, list) and field(v, "id") == E + "973"]
                self.assertEqual(len(events) - len(votes), 0 if letter == "1" else 1)
                self.assertEqual([field(v, "days") for v in votes], {"b": ["270"], "f": ["365"]}.get(letter, []))
                again = g.copy()
                again.run(EFFECT[P + "handover_military_effect"])
                again.run(EFFECT[P + "handover_republic_effect"])
                self.assertEqual(again.trace, [])

    def test_the_spirits_of_the_table_do_not_stay(self):
        spirits = {P + n for n in ("obey_low", "obey_mid", "obey_high", "credit_low")}
        for event, letter, g in (("56", "a", mil()), ("56", "b", rep()), ("56", "e", late()), ("56", "f", late(seat_civ=60)),
                                 ("190", "a", mil(flags={"end_war"}))):
            g.ideas |= spirits
            g.open(event).choose(event, letter)
            self.assertEqual(g.ideas & spirits, set(), (event, letter))
            after = [k for k, _ in g.trace][[v for _, v in g.trace].index(P + "credit_low"):]
            self.assertNotIn(P + "refresh_effect", after, (event, letter))

    def test_start_values_fall_with_the_way_taken(self):
        g = mil(obey=72, seat_gs=66, seat_ost=20).open("56").choose("56", "a")
        self.assertEqual([g.get(f"DHGE_mil_bal_{k}") for k in ("okh", "crown", "junker")], [72, 25, 66])
        g = rep(credit=71, seat_civ=60).open("56").choose("56", "b")
        self.assertEqual((g.get("DHGE_wei_coalition_support"), g.get("DHGE_wei_extremism")), (66, 40))
        normal = self.shares(mil().open("56").choose("56", "a"))
        weak = self.shares(late(seat_civ=39, seat_gs=39).open("56").choose("56", "e"))
        lowest = self.shares(mil(flags={"end_war"}).open("190").choose("190", "a"))
        for a, b in ((normal, weak), (weak, lowest)):
            self.assertGreater(a["authoritarian"], b["authoritarian"])
            self.assertLess(a["fascist"], b["fascist"])

    def test_broken_dates_cost_once(self):
        g = mil(flags={"promised_transfer", "named_vote_day"}).open("56").choose("56", "a")
        self.assertEqual(g.get(P + "credit"), 20)
        g = rep(credit=70, flags={"promised_transfer", "named_vote_day"}).open("56").choose("56", "b")
        self.assertEqual(g.get(P + "credit"), 70)

    def test_reichenau_leads_to_the_page_190(self):
        g = late(seat_gs=70, obey=30).open("56").choose("56", "g")
        self.assertTrue({P + "want_190", P + "end_reichenau"} <= g.flags)
        self.assertFalse(g.names("load_focus_tree") or g.names("country_event"))
        self.assertTrue(g.true(TRIGGER[P + "ok_190_trigger"]))
        g.open("190").choose("190", "a")
        self.assertEqual(len(g.names("load_focus_tree")), 1)

    def test_the_marks_exist_and_can_be_marked_in_this_order(self):
        for way, file in (("military", "DHGE_mil_focus.txt"), ("republic", "DHGE_wei_focus.txt")):
            tree = next(n.value for n in parse_file(MOD / "common/national_focus" / file) if n.key == "focus_tree")
            focuses = {field(n.value, "id"): n.value for n in tree if n.key == "focus"}
            marks = [n.value for n in walk_nodes(EFFECT[f"{P}handover_{way}_effect"]) if n.key == "unlock_national_focus"]
            self.assertEqual(len(marks), len(set(marks)))
            done: set[str] = set()
            for mark in marks:
                for group in (c.value for c in focuses[mark] if c.key == "prerequisite"):
                    self.assertTrue({c.value for c in group} & done, mark)
                gates = [c for n in focuses[mark] if n.key == "allow_branch" for c in walk_nodes(n.value)]
                self.assertFalse([c for c in gates if c.value == P + "coup_done" or c.key == P + "coup_done"], mark)
                done.add(mark)


class TestOldTrees(unittest.TestCase):
    HIDDEN = {
        "DHGE_mil_focus.txt": "v230_audit_mefo_ledgers hohenzollern_return victoria_salic_reform lettow_weltpolitik bohemia_crown_settlement "
                              "danzig_for_guarantee nordic_baltic_anchor v230_kaiser_compact v230_operation_ostmarsch mitteleuropa_alliance "
                              "global_weltpolitik_axis v3_post_01",
        "DHGE_wei_focus.txt": "papen_presidential_republic confront_fascist_italy contain_stalinist_threat paneuropa_union v230_rev_republic "
                              "v230_eastern_border_revision v230_anti_comintern_bulwark v3_post_01",
    }

    def test_goals_of_1933_are_hidden_after_the_plot(self):
        for file, names in self.HIDDEN.items():
            tree = next(n.value for n in parse_file(MOD / "common/national_focus" / file) if n.key == "focus_tree")
            focuses = {field(n.value, "id"): n.value for n in tree if n.key == "focus"}
            for name in names.split():
                branch = next(n.value for n in focuses[f"{file[:9]}{name}"] if n.key == "allow_branch")
                self.assertIn(P + "coup_done", {n.key for n in walk_nodes(branch)}, name)

    def test_the_trees_say_their_old_words_in_the_other_starts(self):
        old = Game()
        texts = {scalar(n) for file in self.HIDDEN for n in walk_nodes(parse_file(MOD / "common/national_focus" / file))
                 if n.key == "text" and isinstance(n.value, str) and P in n.value}
        self.assertEqual(len(texts), 11)
        ids = {field(f.value, "text"): field(f.value, "id") for file in self.HIDDEN for t in parse_file(MOD / "common/national_focus" / file)
               for f in children(t) if f.key == "focus" and any(c.key == "text" for c in f.value)}
        known = "".join(fp.read_text(encoding="utf-8-sig") for fp in (MOD / "localisation/simp_chinese").rglob("*.yml"))
        for text in texts:
            for part in ("", "_desc"):
                name = f"{text}{part}_loc"
                self.assertEqual(LOC["english"][text + part], f"[Root.{name}]")
                self.assertEqual(old.pick(name), ids[text] + part)
                self.assertRegex(known, rf"\n {ids[text]}{part}:")
                self.assertEqual(Game({"coup_done"}).pick(name), f"{text}{part}_1938")

    def test_the_copied_spirits_have_the_old_numbers(self):
        def ideas(file):
            return {n.key: {c.key: c.value for c in m.value} for n in walk_nodes(parse_file(MOD / "common/ideas" / file))
                    for m in children(n) if m.key == "modifier"}

        new = ideas("DHGE_s38_ending_ideas.txt")
        old = ideas("DHGE_mil_ideas.txt") | ideas("DHGE_wei_ideas.txt")
        for a, b in (("junta_supremacy", "mil_junta_supremacy"), ("old_acquaintance", "mil_dynastic_prestige"),
                     ("iron_front_mandate", "wei_iron_front_mandate")):
            self.assertEqual({k: float(v) for k, v in new[P + a].items()}, {k: float(v) for k, v in old["DHGE_" + b].items()})
        self.assertEqual(new[P + "coal_week"], {"industrial_capacity_factory": "-0.05"})
        self.assertTrue({k + s for k in new for s in ("", "_desc")} <= set(LOC["english"]))


class TestTexts(unittest.TestCase):
    def test_every_state_reads_well_and_every_line_is_reached(self):
        for lang in LANGS:
            used = set()
            for event in WINDOWS:
                for g in states(event):
                    g = g.open(event)
                    for key in (f"{E}{event}.t", f"{E}{event}.d"):
                        text = g.render(key, lang, used)
                        where = (lang, event, text)
                        self.assertNotRegex(text, r"[\[\]]|\n\n|^\n|\n$|^ |  | \n|\n |。。|\.\.|[.。][A-Z]", where)
                        if lang == "simp_chinese":
                            self.assertLess(sum(-(-len(p) // 36) for p in text.split("\n")), 20, where)
                            self.assertLess(len(text), {"56": 330, "156": 430, "190": 330}.get(event, 201), where)
                    for o in g.options(event).values():
                        for tip in (scalar(n) for n in walk_nodes(o) if n.key == "custom_effect_tooltip"):
                            g.render(tip, lang, used)
            wanted = {(name, field(t, "localization_key")) for name, texts in OWN_TEXT.items() if "_ft_" not in name for t in texts}
            self.assertEqual(wanted - used, set())

    def test_a_barred_republic_on_the_last_day(self):
        """The civilians' seat still gives a cabinet by decree, so only the election is called off, and only for now: .56.f puts it off for a year."""
        for bar, reason in ((dict(flags={"godesberg_once"}), "godesberg"), (dict(a_41=1), "expelled"), (dict(flags={"m7_lost"}), "bill")):
            for civ, suffix in ((60, "_150"), (40, "")):
                g = late(seat_civ=civ, **bar).open("56")
                self.assertEqual(g.pick(P + "e56_shut"), f"{P}e56_shut_{reason}{suffix}")
                self.assertEqual(E + "56.f" in g.options("56"), civ == 60)
                if suffix:
                    self.assertIn("No election can be held for now", g.render(P + f"e56_shut_{reason}_150", "english", set()))
                    self.assertIn("选举现在办不成", g.render(P + f"e56_shut_{reason}_150", "simp_chinese", set()))
            self.assertEqual(rep(**bar).pick(P + "e56_shut"), f"{P}e56_shut_{reason}")

    def test_the_reason_fits_the_receipts(self):
        for flags, key in (({"m2_split"}, "civil_war"), ({"m2_waiting", "outcome_escaped"}, "civil_war_few")):
            self.assertEqual(Game({"end_civil_war"} | flags).pick(P + "n_reason"), f"{P}n_reason_{key}")

    def test_last_page_at_its_longest(self):
        """Every sentence at its longest at once: still inside the frame of 19 lines."""
        words = LOC["simp_chinese"] | OTHERS["simp_chinese"]

        def longest(m):
            keys = [field(t, "localization_key") for t in TEXT[m[1]]]
            return max((re.sub(r"\[This\.(\w+)\]", longest, words[k]) for k in keys if k), key=len)
        text = re.sub(r"\[This\.(\w+)\]", longest, words[E + "156.d"])
        self.assertLess(sum(-(-len(p) // 36) for p in text.split("\\n")), 20)

    def test_keys(self):
        self.assertEqual(set(LOC["simp_chinese"]), set(LOC["english"]))
        asked = {scalar(n) for nodes in EVENT.values() for n in walk_nodes(nodes)
                 if n.key in ("title", "desc", "name", "custom_effect_tooltip")} - {TOO_LATE, TOO_LATE + "_tt"}
        asked |= {field(t, "localization_key") for texts in OWN_TEXT.values() for t in texts} - {""}
        asked |= {n.value.strip('"') for fp in (MOD / "events").glob("DHGE_*.txt") for n in walk_nodes(parse_file(fp))
                  if n.key in ("text", "name") and isinstance(n.value, str) and P + "ft_" in n.value}
        own = {k for k in asked if k.startswith(P) or k.startswith(E)}
        self.assertEqual(own - set(LOC["english"]), set())
        rest = set(LOC["english"]) - own
        self.assertEqual({k for k in rest if not re.fullmatch(
            P + r"(ft_\w+?(_desc)?|party_provisional(_long)?|m_enough_ministers(_desc|_need)?|"
            r"(junta_supremacy|old_acquaintance|iron_front_mandate|coal_week)(_desc)?)", k)}, set())
        for key in LOC["english"]:
            parts = [sorted(re.findall(r"\[[^\]]+\]", LOC[lang][key])) for lang in LANGS]
            self.assertEqual(parts[0], parts[1], key)
            for name in re.findall(r"\[(?:This|Root)\.(\w+)\]", LOC["english"][key]):
                self.assertIn(name, TEXT)

    def test_words(self):
        for key, text in LOC["simp_chinese"].items():
            self.assertNotRegex(text, r"不是[^。]*而是|不仅|\d{2,}月|维茨勒本|\$", key)
            if re.fullmatch(re.escape(E) + r"\d+\.[abcefg]", key):
                self.assertLessEqual(len(text), 22, key)
        for key, text in LOC["english"].items():
            self.assertNotRegex(text, r"[\u4e00-\u9fff]|TODO|placeholder|\$", key)

    def test_files(self):
        for path in ("events/DHGE_s38_ger_ending.txt", "common/scripted_effects/DHGE_s38_ending_effects.txt",
                     "common/scripted_triggers/DHGE_s38_ending_triggers.txt", "common/scripted_localisation/DHGE_s38_ending.txt",
                     "common/decisions/DHGE_s38_ending_missions.txt", "common/ideas/DHGE_s38_ending_ideas.txt"):
            raw = (MOD / path).read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), path)
            text = re.sub(r"#.*", "", raw.decode("utf-8"))
            self.assertEqual(text.count("{"), text.count("}"), path)
            self.assertNotRegex(text, r"meta_effect|mean_time_to_happen|on_daily|>=|<=", path)


class TestOptionNames(unittest.TestCase):
    def test_no_option_name_is_a_block(self) -> None:
        from tools.check_mod import check_v650_option_name_scalar
        self.assertEqual(check_v650_option_name_scalar(MOD), [])

    def test_the_check_finds_a_block(self) -> None:
        import tempfile
        from tools.check_mod import check_v650_option_name_scalar
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "events").mkdir()
            (Path(td) / "events" / "x.txt").write_text(
                "country_event = {\n\tid = x.1\n\ttitle = { text = a trigger = { always = yes } }\n"
                "\toption = {\n\t\tname = { text = b trigger = { always = yes } }\n\t}\n}\n", encoding="utf-8")
            self.assertEqual(len(check_v650_option_name_scalar(Path(td))), 1)


class TestUndrawableGlyphs(unittest.TestCase):
    def test_no_text_uses_the_ideographic_zero(self) -> None:
        from tools.check_mod import check_v650_undrawable_glyphs
        self.assertEqual(check_v650_undrawable_glyphs(MOD), [])

    def test_the_check_finds_one(self) -> None:
        import tempfile
        from tools.check_mod import check_v650_undrawable_glyphs
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "localisation").mkdir()
            (Path(td) / "localisation" / "x_l_simp_chinese.yml").write_text(
                'l_simp_chinese:\n x.d:0 "一九一\u3007年"\n', encoding="utf-8-sig")
            self.assertEqual(len(check_v650_undrawable_glyphs(Path(td))), 1)


if __name__ == "__main__":
    unittest.main()
