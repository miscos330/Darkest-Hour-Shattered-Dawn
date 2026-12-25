"""Conditional events of the 1938 plot (.58 .64 .65 .68 .69 .70 .73 .81 .89 .93 .94 .95) and M9 M10 M11, played by a small
interpreter over the script."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from tools.pdx_parser import Node, parse_file, strip_quotes, walk_nodes

MOD = Path(__file__).resolve().parents[1] / "mod"
COMMON = MOD / "common"
MINE = {
    "events": MOD / "events/DHGE_s38_ger_crisis.txt",
    "effects": COMMON / "scripted_effects/DHGE_s38_crisis_effects.txt",
    "triggers": COMMON / "scripted_triggers/DHGE_s38_crisis_triggers.txt",
    "texts": COMMON / "scripted_localisation/DHGE_s38_crisis.txt",
    "missions": COMMON / "decisions/DHGE_s38_crisis_missions.txt",
    "category": COMMON / "decisions/categories/DHGE_s38_austerity_cat.txt",
    "modifiers": COMMON / "dynamic_modifiers/DHGE_s38_crisis.txt",
}
LANGS = ("simp_chinese", "english")
P = "DHGE_s38_"
E = "DHGE_s38_ger."
NUMBERS_OF = (58, 64, 65, 68, 69, 70, 73, 81, 89, 93, 94, 95)
TOO_LATE = "DHGE_s38_week_too_late"
COMMANDS = range(2, 10)
DEBT = "DHGE_ger_mefo_debt"
# Effects of other parts that only need to be seen here.
STUBS = {P + n for n in ("refresh_effect", "table_close_effect", "board_update_effect", "regiment_check_effect")}
NUMBERS = {
    "simp_chinese": {
        "外国信用": "credit", "边境紧张": "border", "第三军区信任": "seat_wk3", "总参谋部信任": "seat_gs",
        "奥斯特的人信任": "seat_ost", "债务": "debt", "服从": "obey",
    },
    "english": {
        "foreign credit": "credit", "border tension": "border", "third military district trust": "seat_wk3",
        "general staff trust": "seat_gs", "trust of oster's people": "seat_ost", "debt": "debt", "obedience": "obey",
    },
}


def scalar(node: Node) -> str:
    return strip_quotes(node.value)


def field(nodes: list[Node], key: str):
    return next(n.value for n in nodes if n.key == key)


def loc(lang: str) -> dict[str, str]:
    raw = (MOD / f"localisation/{lang}/DHGE_s38_crisis_l_{lang}.yml").read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf"), f"{lang}: no BOM"
    lines = [x for x in raw.decode("utf-8-sig").splitlines()[1:] if x.strip()]
    rows = [re.fullmatch(r' ([\w.]+):0 "([^"]*)"', x) for x in lines]
    assert all(rows), f"{lang}: {[x for x, r in zip(lines, rows) if not r][:2]}"
    out = {r[1]: r[2] for r in rows}
    assert len(out) == len(rows), f"{lang}: duplicate key"
    return out


def blocks(folder: str) -> dict[str, list[Node]]:
    return {n.key: n.value for fp in sorted((COMMON / folder).glob("DHGE_s38_*.txt"))
            for n in parse_file(fp) if isinstance(n.value, list)}


LOC = {lang: loc(lang) for lang in LANGS}
EVENT = {int(strip_quotes(field(e.value, "id")).removeprefix(E)): e.value for e in parse_file(MINE["events"]) if e.key == "country_event"}
TEXT = {strip_quotes(field(d.value, "name")): [c.value for c in d.value if c.key == "text"] for d in parse_file(MINE["texts"])}
EFFECT = blocks("scripted_effects")
TRIGGER = blocks("scripted_triggers")
CATEGORY = {c.key: {d.key: d.value for d in c.value} for c in parse_file(MINE["missions"])}
OWN_EFFECTS = [n.key for n in parse_file(MINE["effects"])]


class Game:
    """One Germany. Unset variables are 0; an unknown trigger or effect is an error, never ignored."""

    def __init__(self, flags=(), hits=(), **numbers):
        self.flags = {P + f for f in ("coup_done", *flags)}
        self.vars = {P + k: float(v) for k, v in numbers.items()}
        self.temp: dict[str, float] = {}
        self.ideas: set[str] = set()
        self.modifiers: set[str] = set()
        self.missions: set[str] = set()
        self.focuses: set[str] = set()
        self.expiry: dict[str, float] = {}
        self.stability = 0
        self.war = self.signed = False
        self.factories: set[str] = set()
        self.booked: list[tuple[str, str]] = []
        self.trace: list[str] = []
        self.tips: list[str] = []
        self.hits = list(hits)  # results of the coming throws, True = the chance came true
        self.weights: list[float] = []

    def get(self, name: str) -> float:
        try:
            return float(name)
        except ValueError:
            return self.temp.get(name, self.vars.get(name, 0.0))

    def __getitem__(self, name: str) -> float:
        return self.get(P + name)

    def has(self, flag: str) -> bool:
        return P + flag in self.flags

    def ok(self, name: str) -> bool:
        return self.true(TRIGGER[f"{P}{name}_trigger"])

    def do(self, name: str, **temp) -> "Game":
        self.temp = {P + k: v for k, v in temp.items()}
        self.run(EFFECT[f"{P}{name}_effect"])
        return self

    def day(self, number: int) -> "Game":
        self.vars[P + "day"] = number
        for flag, end in list(self.expiry.items()):
            if number >= end:
                self.flags.discard(flag)
                del self.expiry[flag]
        return self.do("conditions")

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
        if k == "check_variable":
            (c,) = n.value
            a, b = self.get(c.key), self.get(c.value)
            return {"=": a == b, ">": a > b, "<": a < b}[c.op]
        if k == "has_country_flag":
            return n.value in self.flags
        if k == "has_idea":
            return n.value in self.ideas
        if k == "has_active_mission":
            return n.value in self.missions
        if k == "has_completed_focus":
            return n.value in self.focuses
        if k == "has_dynamic_modifier":
            return field(n.value, "modifier") in self.modifiers
        if k == "has_war_with":
            return self.war
        if k == "has_global_flag":
            assert n.value == P + "cze_signed"
            return self.signed
        if (k, n.value) in ((P + "plot_line", "yes"), (P + "coup_done", "yes"), ("original_tag", "GER"), ("is_ai", "no")):
            return True
        if k in TRIGGER and n.value == "yes":
            return self.true(TRIGGER[k])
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
            elif k in ("name", "trigger", "log", "mark_focus_tree_layout_dirty", "force_update_dynamic_modifier", "seed"):
                pass
            elif k == "hidden_effect":
                self.run(n.value)
            elif k == "custom_effect_tooltip":
                self.tips.append(scalar(n))
            elif re.fullmatch(r"(set|add_to|subtract_from|multiply)_(temp_)?variable", k):
                (c,) = n.value
                store = self.temp if "temp" in k else self.vars
                old, new = self.get(c.key), self.get(c.value)
                store[c.key] = {"set": new, "add": old + new, "sub": old - new, "mul": old * new}[k[:3]]
            elif k in ("clamp_variable", "clamp_temp_variable"):
                store = self.temp if "temp" in k else self.vars
                name = field(n.value, "var")
                store[name] = min(max(self.get(name), self.get(field(n.value, "min"))), self.get(field(n.value, "max")))
            elif k == "set_country_flag":
                if isinstance(n.value, str):
                    self.flags.add(n.value)
                else:
                    name = field(n.value, "flag")
                    self.flags.add(name)
                    self.expiry[name] = self["day"] + float(field(n.value, "days"))
            elif k == "clr_country_flag":
                self.flags.discard(n.value)
            elif k == "add_stability":
                self.stability += round(float(n.value) * 100)
            elif k == "add_ideas":
                assert n.value not in self.ideas
                self.ideas.add(n.value)
            elif k == "add_timed_idea":
                self.ideas.add(field(n.value, "idea"))
            elif k == "remove_ideas":
                self.ideas.remove(n.value)
            elif k in ("add_dynamic_modifier", "remove_dynamic_modifier"):
                (self.modifiers.add if k[0] == "a" else self.modifiers.remove)(field(n.value, "modifier"))
            elif k == "activate_mission":
                assert n.value not in self.missions
                self.missions.add(n.value)
            elif k == "remove_mission":
                self.missions.remove(n.value)
            elif k == "country_event":
                self.booked.append((field(n.value, "id"), next((c.value for c in n.value if c.key == "days"), "0")))
            elif k == "every_owned_state":
                self.factories |= {c.value for c in walk_nodes(n.value) if c.key == "state"}
            elif k == "random_country_division":
                self.trace.append("tired")
            elif k == "random_list":
                yes, no = [c for c in n.value if c.key != "seed"]
                weights = [self.get(yes.key), self.get(no.key)]
                assert min(weights) >= 5 and sum(weights) == 100, weights
                self.weights.append(weights[0])
                self.run((yes if self.hits.pop(0) else no).value)
            elif k == P + "debt_effect":
                self.vars[DEBT] = self.get(DEBT) + self.temp[P + "debt_change"]
                self.trace.append(f"debt {self.temp[P + 'debt_change']:.0f} reason {self.temp[P + 'debt_reason']:.0f}")
            elif k in STUBS:
                self.trace.append(k.removeprefix(P))
            elif k in EFFECT:
                self.run(EFFECT[k])
            else:
                raise AssertionError(f"line {n.line}: effect {k}")

    def options(self, event: int) -> dict[str, list[Node]]:
        out = {}
        for o in (c.value for c in EVENT[event] if c.key == "option"):
            if all(self.true(c.value) for c in o if c.key == "trigger"):
                out[strip_quotes(field(o, "name"))] = o
        return out

    def answer(self, event: int, letter: str) -> "Game":
        self.temp = {}
        self.run(self.options(event)[f"{E}{event}.{letter}"])
        return self

    def numbers(self) -> dict[str, float]:
        return {k: self.get(DEBT if k == "debt" else P + k) for k in NUMBERS["english"].values()}

    def pick(self, name: str) -> str:
        for text in TEXT[name]:
            if all(self.true(c.value) for c in text if c.key == "trigger"):
                return strip_quotes(field(text, "localization_key"))
        raise AssertionError(f"{name}: no text")

    def render(self, key: str, lang: str, used: set | None = None) -> str:
        def part(m):
            choice = self.pick(m[1])
            if used is not None:
                used.add((m[1], choice))
            return self.render(choice, lang, used) if choice else ""

        text = re.sub(r"\[This\.(\w+)\]", part, LOC[lang][key])
        return re.sub(r"\[\?(\w+)\|0\]", lambda m: f"{self.get(m[1]):.0f}", text).replace("\\n", "\n")


def window(n: int, flags=(), hits=(), **numbers) -> Game:
    base = dict(open=1000 + n, day=30, agenda=2, obey=50, credit=40, border=40, seat_gs=50, seat_wk3=60, seat_ost=50, seat_civ=50)
    g = Game(flags, hits, **(base | numbers))
    g.vars[DEBT] = 80.0
    return g


GONE = ((), ("gs_left",), ("ost_left",), ("gs_left", "ost_left"))


# every state in which a window can open: (event, builder)
def cases() -> list[tuple[int, callable]]:
    out = []

    def add(n, flags=(), **numbers):
        out.append((n, lambda hits=(), f=tuple(flags), v=numbers: window(n, f, hits, **v)))

    for r5 in (0, 2, 3):
        add(58, ["outcome_alive"], m9_result=1, m9_tries=1, r5=r5)
        add(58, ["outcome_escaped", "m9_on"], m9_result=2, m9_tries=1, r5=r5)
    add(58, ["outcome_escaped"], m9_result=3, m9_tries=2)
    for gone in GONE[1:]:  # Halder has resigned, Oster has left, or both
        for result in (1, 2, 3, 4):
            add(58, ["outcome_alive", *gone], m9_result=result, m9_tries=1)
        add(64, gone, obey=30)
        add(64, gone, obey=45, a_37=2)
        add(65, ["radio_yes", *gone], gor_stage=4)
        add(68, gone, bleed_n=1, border=75)
        add(69, gone, ss_stage=3)
        add(70, ["outcome_alive", "after_hide", *gone], ss_stage=2, rescue=1)
        add(81, gone, m10_result=1)
        add(81, ["m10_lost", "stand_4", *gone], m10_result=2, m10_count=1)
        add(89, gone, gor_stage=3, r8=2)
        add(93, gone, gor_stage=2, day=86)
    add(58, ["outcome_escaped"], m9_result=4, m9_tries=0)
    add(58, ["outcome_escaped"], m9_result=4, m9_tries=1)
    add(64, obey=30)
    add(64, obey=30, seat_wk3=50)
    add(64, ["reichenau_refused"], obey=30)
    add(64, obey=45, a_37=2)
    add(65, ["radio_yes"], gor_stage=4)
    add(65, ["radio_yes"], gor_stage=4, seat_wk3=50)
    add(65, gor_stage=4)
    for scene in (1, 2, 3, 5):
        add(68, bleed_n=scene, border=75)
    add(69, ss_stage=3)
    add(69, ss_stage=0)  # a focus has dissolved the SS while the window was open
    for place in ("hide", "photo", "doctor"):
        add(70, ["outcome_alive", "after_" + place], ss_stage=2, rescue=1)
    add(70, ["outcome_alive", "after_hide"], ss_stage=2, agenda=0)
    add(73, ["m7_lost", "cabinet_schacht"])
    add(73, ["m7_lost"])
    add(73, ["m7_lost", "no_strikes"])
    add(81, m10_result=1)
    add(81, ["m10_lost", *(f"stand_{n}" for n in COMMANDS)], m10_result=2, m10_count=8)
    add(81, ["m10_lost", "stand_4"], m10_result=2, m10_count=1, day=100)
    add(81, ["m10_lost", "stand_3"], m10_result=2, m10_count=1)
    add(89, gor_stage=3, r8=2)
    add(89, gor_stage=3, r8=2, hunt_due=33)
    add(89, ["gor_talked"], gor_stage=3, agenda=0)
    add(93, gor_stage=2, day=86)
    for a_73 in (1, 2):
        add(94, ["m11_won"], a_73=a_73)
        add(94, ["m11_won", "table_closed"], a_73=a_73, open=0, day=170)
    add(95, ["m11_lost", "table_closed"], open=0, day=205)
    return out


CASES = cases()


def said(tips: list[str], lang: str) -> dict[str, int]:
    """Numbers an option promises for certain. What hangs on a throw comes after the word for "if not"."""
    text = " ".join(re.split(r"抓不住|If not", LOC[lang][t])[0] for t in tips).lower()
    names = NUMBERS[lang]
    return {names[n]: int(v) for n, v in re.findall(rf"({'|'.join(names)}) ([+-]\d+)(?!%)", text)}


class TestWindows(unittest.TestCase):
    def test_all_events_wait_for_the_scheduler(self):
        self.assertEqual(set(EVENT), {*NUMBERS_OF, 935})
        for n in NUMBERS_OF:
            fields = {c.key: c.value for c in EVENT[n]}
            self.assertEqual((fields["is_triggered_only"], fields["timeout_days"]), ("yes", "2"))
            self.assertNotIn("trigger", fields)
            self.assertIn(f"{P}ok_{n}_trigger", TRIGGER)
            self.assertIn(f"{P}default_{n}_effect", EFFECT)

    def test_an_old_window_can_do_nothing(self):
        for n, build in CASES:
            g = build()
            if g.has("table_closed"):
                continue
            g.vars[P + "open"] = 1028
            self.assertEqual(list(g.options(n)), [TOO_LATE], n)

    def test_first_option_is_the_default_and_every_answer_closes_once(self):
        for n, build in CASES:
            names = list(build().options(n))
            self.assertTrue(names)
            self.assertNotIn(TOO_LATE, names)
            for i, name in enumerate(names):
                for hit in (True, False):
                    g = build([hit])
                    closed = g.has("table_closed")
                    g.answer(n, name.rsplit(".", 1)[1])
                    self.assertGreater(g[f"a_{n}"], 0, name)
                    self.assertEqual(g.trace.count("table_close_effect"), 0 if closed else 1, name)
                    if i == 0:
                        self.assertEqual(g["agenda"], build()["agenda"], name)
                        self.assertNotIn("agenda", str(field(build().options(n)[name], "trigger")))
                        h = build([hit]).do(f"default_{n}")
                        self.assertEqual((h.vars, h.flags, h.ideas, h.stability), (g.vars, g.flags, g.ideas, g.stability), name)

    def test_agenda_point_is_said_and_taken(self):
        for n, build in CASES:
            for name, option in build().options(n).items():
                g = build([True])
                before = g["agenda"]
                g.run(option)
                pays = before != g["agenda"]
                self.assertEqual(pays, any("议程点" in LOC["simp_chinese"][t] for t in g.tips), name)
                self.assertEqual(pays, any("agenda point" in LOC["english"][t] for t in g.tips), name)

    def test_effect_lines_name_every_number_that_changes(self):
        seen = set()
        for n, build in CASES:
            for name in build().options(n):
                for hit in (True, False):
                    for council in (False, True):
                        g = build([hit])
                        if council:
                            g.ideas.add(P + "works_council")
                        before = g.numbers()
                        g.answer(n, name.rsplit(".", 1)[1])
                        moved = {k: v - before[k] for k, v in g.numbers().items() if v != before[k]}
                        if name.endswith("93.b") and not hit:
                            self.assertEqual(moved, {"obey": -3})
                            moved = {}
                        for lang in LANGS:
                            self.assertEqual(said(g.tips, lang), moved, (name, lang, g.tips))
                            for tip in g.tips:
                                stab = [int(x) for x in re.findall(r"(?:稳定度|[Ss]tability) ([+-]\d+)%", LOC[lang][tip])]
                                # the strike's 3 % are in its spirit
                                spirit = -3 if P + "unpaid_wages" in g.ideas else 0
                                self.assertEqual(sum(stab), g.stability + spirit, (name, lang))
                        seen.update(g.tips)
        self.assertEqual(seen, {k for k in LOC["english"] if re.search(r"ger\.\d+\.\w+_tt$", k)})


class TestMunich(unittest.TestCase):
    def start(self, hits=(), **numbers) -> Game:
        g = Game(["outcome_escaped", "m2_success"], hits, obey=50, **numbers)
        return g.day(9)

    def test_caught_on_the_first_try(self):
        g = self.start([True], r5=2)
        self.assertEqual((g["m9_end"], g.missions), (29, {P + "m_munich"}))
        g.do("d_munich")
        self.assertEqual(g["m9_due"], 14)
        self.assertFalse(g.ok("can_munich"))
        for day in range(10, 14):
            g.day(day)
        self.assertEqual((g["m9_result"], g["m9_left"]), (0, 1))
        g.day(14)
        self.assertEqual(g.weights, [85])
        self.assertTrue(g.has("outcome_alive") and g.has("want_58") and g.ok("ok_58") and g.has("m9_won"))
        self.assertFalse(g.has("outcome_escaped") or g.missions)
        g.do("default_58")
        for day in range(15, 60):
            g.day(day)
        self.assertFalse(g.has("m9_on") or g.has("want_190"))

    def test_two_tries_then_the_last_page(self):
        g = self.start([False, False], ss_stage=0)
        g.do("d_munich")
        for day in range(10, 15):
            g.day(day)
        self.assertEqual((g["m9_result"], g["m9_next"], g.trace.count("tired")), (2, 21, 1))
        g.do("default_58")
        g.day(20)
        self.assertFalse(g.ok("can_munich"))
        g.day(21)
        self.assertTrue(g.ok("can_munich"))
        g.do("d_munich")
        for day in range(22, 27):
            g.day(day)
        self.assertEqual(g.weights, [60, 50])
        self.assertEqual(g["m9_result"], 3)
        self.assertFalse(g.missions)
        self.assertEqual(list(window(58, m9_result=3).options(58)), [E + "58.end"])
        g.do("default_58")
        self.assertTrue(g.has("end_hitler_free") and g.has("want_190"))

    def test_nobody_goes(self):
        g = self.start()
        for day in range(10, 29):
            g.day(day)
        self.assertFalse(g.has("want_58"))
        g.day(29)
        self.assertEqual((g["m9_result"], g.has("m9_lost")), (4, True))

    def test_men_sent_on_the_last_day_still_arrive(self):
        g = self.start([True])
        for day in range(10, 29):
            g.day(day)
        g.do("d_munich")
        for day in range(29, 34):
            g.day(day)
        self.assertEqual(g["m9_result"], 1)

    def test_chance_stays_in_its_limits(self):
        for r5 in range(4):
            for ss in range(5):
                for tries in (0, 1):
                    for word in ((), ("word_ss",)):
                        g = Game(word, r5=r5, ss_stage=ss, m9_tries=tries).do("munich_chance")
                        self.assertTrue(10 <= g["m9_chance"] <= 85)

    def test_a_freed_prisoner_is_settled_before_day_90(self):
        last = max(d for d in range(9, 90) if window(70, ["outcome_alive"], day=d, ss_stage=2).ok("ok_70"))
        g = window(70, ["outcome_alive", "m2_success"], [True, True], day=last + 2, ss_stage=2)
        g.answer(70, "c")
        self.assertTrue(g.has("outcome_escaped") and g.has("m9_on"))
        self.assertLess(g["m9_end"] - 1 + 5, 90)
        g.day(last + 3)
        self.assertFalse(g.has("want_190"))

    def test_split_army(self):
        for flags in (["m2_split"], ["m2_waiting", "outcome_escaped"]):
            g = Game(flags).day(9)
            self.assertTrue(g.has("end_civil_war") and g.has("want_190"))
            self.assertFalse(g.missions)


class TestMutiny(unittest.TestCase):
    def start(self, hits=(), **numbers) -> Game:
        g = Game(["m2_waiting", "outcome_killed"], hits, **(dict(r3=3, r6=3, obey=50, seat_gs=50, border=30, r4=1) | numbers))
        return g.day(9)

    def test_thirty_days_and_again_for_a_newcomer(self):
        g = self.start()
        self.assertEqual((g["m10_count"], g["m10_end"], g.missions), (2, 39, {P + "m_mutiny"}))
        for day in range(10, 28):
            g.day(day)
        self.assertEqual(g["m10_end"], 39)
        g.vars[P + "r4"] = 3
        g.flags.add(P + "mutiny_4")
        g.day(28)
        self.assertEqual((g["m10_count"], g["m10_end"]), (3, 58))
        for day in range(29, 59):
            g.day(day)
        self.assertEqual((g["m10_result"], g.missions, g.has("want_81")), (2, set(), True))
        g.vars[P + "open"] = 1081
        self.assertEqual(list(g.options(81)), [E + "81.b"])
        g.answer(81, "b")
        self.assertEqual(g["obey"], 40)
        self.assertTrue({"66", "53", "4"} <= g.factories)
        self.assertNotIn("52", g.factories)
        self.assertFalse(any(g.has(f"stand_{n}") or g.has(f"mutiny_{n}") for n in COMMANDS))
        g.day(59)
        self.assertFalse(g.missions)

    def test_promises_win_it(self):
        g = self.start()
        for n in (3, 6):
            g.do("set_receipt", which=n, new=2)
        self.assertFalse(g.has("mutiny_3"))
        g.day(10)
        self.assertEqual((g["m10_result"], g.has("m10_won")), (1, True))
        # the same command once more
        g.do("default_81")
        g.vars[P + "r3"] = 3
        g.flags.add(P + "mutiny_3")
        g.day(28)
        self.assertEqual((g.has("m10_on"), g["m10_end"]), (True, 58))

    def test_replace_once(self):
        for hit, receipt, obey, note in ((True, 2, 60, 1), (False, 3, 45, 2)):
            g = self.start([hit], sel=3)
            self.assertTrue(g.ok("can_replace"))
            g.do("d_replace")
            self.assertEqual((g["seat_gs"], g["replace_due"]), (45, 19))
            self.assertFalse(g.ok("can_replace") or g.ok("can_cut") or g.ok("can_promise_mutiny"))
            for day in range(10, 20):
                g.day(day)
            self.assertEqual(g.weights, [70])
            self.assertEqual((g["r3"], g["obey"], g["mut_note"], g["mut_note_cmd"]), (receipt, obey, note, 3))
            self.assertFalse(g.ok("can_replace") or g.ok("can_promise_mutiny"))
            self.assertEqual(g.ok("can_cut"), not hit)

    def test_cut_twice(self):
        g = self.start([False, False], sel=6)
        for start in (9, 19):
            self.assertTrue(g.ok("can_cut"))
            g.do("d_cut")
            for day in range(start + 1, start + 11):
                g.day(day)
        self.assertEqual((g["border"], g["cut_6"], len(g.weights)), (40, 2, 2))
        self.assertFalse(g.ok("can_cut"))
        self.assertTrue(g.ok("can_promise_mutiny"))

    def test_no_answer_can_come_after_the_end(self):
        g = self.start(sel=3)
        for day in range(10, 40):
            g.day(day)
            if g.ok("can_cut"):
                self.assertLessEqual(day + 10, g["m10_end"])
        self.assertEqual(g["m10_result"], 2)


class TestAusterity(unittest.TestCase):
    def test_won_while_the_table_stands(self):
        for letter, output in (("a", 0), ("b", -0.15)):
            g = window(73, ["m7_lost"], day=86).answer(73, letter)
            self.assertIn(("DHGE_s38_ger.935", "120"), g.booked)
            self.assertIn(P + "austerity", g.ideas)
            self.assertAlmostEqual(g["output"], output)
            self.assertFalse(g.ok("ok_73"))
            g.do("d_tighten")
            self.assertAlmostEqual(g["output"], output - 0.03)
            g.vars[DEBT] = 59
            g.do("conditions")
            self.assertTrue(g.has("m11_won") and g.has("want_94") and g.ok("ok_94"))
            self.assertFalse(g.ideas or g.modifiers or g.missions or g["output"])
            g.do("default_94")
            self.assertFalse(g.ok("ok_94"))
            g.do("austerity_deadline")
            self.assertFalse(g.has("m11_lost"))

    def test_goes_on_under_the_next_tree(self):
        g = window(73, ["m7_lost"], day=86).answer(73, "a")
        g.flags.add(P + "table_closed")
        obey = g["obey"]
        g.do("d_tighten")
        self.assertEqual((g["obey"], g.stability, g.has("tight_rest")), (obey, -2, True))
        done = field(CATEGORY[P + "austerity_cat"][P + "m_austerity"], "complete_effect")
        g.vars[DEBT] = 59
        g.missions.clear()  # the engine has ended it
        g.run(done)
        self.assertIn((E + "94", "0"), g.booked)
        self.assertFalse(g.ideas or g.modifiers)

    def test_lost(self):
        g = window(73, ["m7_lost"], day=86).answer(73, "b")
        g.flags.add(P + "table_closed")
        g.vars[DEBT] = 60
        g.run(field(EVENT[935], "immediate"))
        self.assertIn((E + "95", "0"), g.booked)
        g.answer(95, "a")
        self.assertEqual((g.ideas, g.modifiers, g.stability), ({P + "loans_closed"}, {P + "tight_money"}, -5))
        self.assertAlmostEqual(g["output"], -0.1)

    def test_outputs_in_the_lines_are_those_of_the_spirits(self):
        ideas = {n.key: n.value for n in walk_nodes(parse_file(COMMON / "ideas/DHGE_s38_table_ideas.txt"))
                 if n.key.startswith(P) and isinstance(n.value, list)}

        def loss(name, what="industrial_capacity_factory"):
            return round(float(field(field(ideas[P + name], "modifier"), what)) * 100)

        want = {"73.a": [loss("unpaid_wages")], "73.a_council": [], "73.a_no_strike": [], "73.b": [-15], "95.a": [-10]}
        for key, numbers in want.items():
            for lang, word in (("simp_chinese", "军工产出"), ("english", "[Mm]ilitary factory output")):
                self.assertEqual([int(x) for x in re.findall(word + r" (-\d+)%", LOC[lang][f"{E}{key}_tt"])], numbers, key)
        for name in ("austerity", "loans_closed"):  # DHGE_s38_tight_money counts what these two cost in output
            self.assertNotIn("industrial_capacity_factory", {n.key for n in field(ideas[P + name], "modifier")})
        self.assertEqual(loss("austerity", "production_speed_buildings_factor"), -5)
        self.assertEqual(loss("unpaid_wages", "stability_factor"), -3)
        self.assertEqual(loss("loans_closed", "trade_opinion_factor"), -15)


class TestRequests(unittest.TestCase):
    def test_border_blood_every_fourteen_days(self):
        g = Game(border=70, obey=50)
        days = []
        for day in range(9, 60):
            g.day(day)
            if g.has("want_68"):
                days.append(day)
                g.flags.discard(P + "want_68")
        self.assertEqual(days, [9, 23, 37, 51])
        self.assertEqual(g["bleed_n"], 4)
        for change in ("war", "signed"):
            g = Game(border=90, obey=50)
            setattr(g, change, True)
            self.assertFalse(g.day(9).has("want_68"))
        self.assertFalse(Game(border=69, obey=50).day(9).has("want_68"))

    def test_reichenau(self):
        for day, flags, numbers, comes in (
            (21, (), dict(obey=30), False), (22, (), dict(obey=30), True), (22, (), dict(obey=35), False),
            (22, (), dict(obey=49, a_37=2), True), (22, (), dict(obey=50, a_37=2), False),
            (22, ("outcome_escaped",), dict(obey=30), False),
        ):
            self.assertEqual(Game(flags, **numbers).day(day).has("want_64"), comes, (day, flags, numbers))
        g = window(64, obey=30)
        self.assertEqual(set(g.options(64)), {E + "64.a", E + "64.b"})
        g.answer(64, "b")
        g.vars[P + "obey"] = 20
        g.flags.discard(P + "want_64")
        self.assertFalse(g.day(57).has("want_64"))
        g.day(58)
        self.assertTrue(g.has("want_64"))
        g.vars[P + "open"] = 1064
        self.assertEqual(set(g.options(64)), {E + "64.a"})

    def test_hostages_and_rescue_once(self):
        g = Game(["outcome_alive"], obey=50, ss_stage=3).day(20)
        self.assertTrue(g.has("want_69") and g.has("want_70"))
        for n in (69, 70):
            g.flags -= {f"{P}want_{n}"}
            g.flags |= {f"{P}had_{n}"}
        g.day(21)
        self.assertFalse(g.has("want_69") or g.has("want_70"))
        self.assertFalse(Game(["outcome_killed"], obey=50, ss_stage=2).day(20).has("want_70"))
        self.assertFalse(Game(["outcome_alive"], obey=50, ss_stage=1).day(20).has("want_70"))

    def test_rescue_chance_is_known_before_the_answer(self):
        for rescue, chance in ((0, 20), (1, 30), (2, 40), (7, 50)):
            g = window(70, ["outcome_alive"], [False], ss_stage=2, rescue=rescue)
            g.run(field(EVENT[70], "immediate"))
            self.assertEqual(g["rescue_chance"], chance)
            self.assertEqual(g.answer(70, "c").weights, [chance])

    def test_goering_comes_nearer(self):
        g = Game(gor_stage=3, obey=50).day(20)
        self.assertTrue(g.has("want_89"))
        g.flags.discard(P + "want_89")
        g.do("default_89")
        self.assertFalse(g.day(21).has("want_89"))
        g.vars[P + "gor_stage"] = 2
        g.day(22)
        g.vars[P + "gor_stage"] = 3
        self.assertTrue(g.day(23).has("want_89"))
        g = window(89, hits=[False], gor_stage=3).answer(89, "c")
        self.assertTrue(g["gor_stage"] == 4 and g.has("want_65") and g.ok("ok_65"))
        self.assertEqual(g.weights, [35])
        g = window(89, hits=[True], gor_stage=3).answer(89, "c")
        self.assertTrue(g["gor_stage"] == 0 and g.has("goring_yes"))
        for city, letter in (((["radio_yes"], 51), "a"), (([], 90), "b"), ((["radio_yes"], 50), "b")):
            g = window(65, city[0], seat_wk3=city[1], gor_stage=4)
            self.assertEqual(list(g.options(65)), [E + "65." + letter])
            g.answer(65, letter)
            self.assertTrue(g.has("end_goring") and g.has("want_190"))

    def test_hunts(self):
        g = Game((), [False, False, True], gor_stage=1, obey=50)
        g.day(10)
        for start in (10, 17, 24):
            self.assertTrue(g.ok("can_hunt"))
            g.do("d_hunt")
            for day in range(start + 1, start + 8):
                g.day(day)
        self.assertEqual(g.weights, [25, 40, 55])
        self.assertTrue(g["gor_stage"] == 0 and g.has("goring_yes") and g["hunt_note"] == 1)
        self.assertFalse(g.ok("can_hunt"))
        self.assertFalse(Game(gor_stage=2, day=79).ok("can_hunt"))

    def test_talks_call_the_hunters_back(self):
        """.89b promises 14 days without a further step, so a hunt already under way cannot fail inside them."""
        g = window(89, gor_stage=3, day=20, hunt_due=23).answer(89, "b")
        self.assertIn(E + "89.b_recall_tt", g.tips)
        for day in range(21, 34):
            g.day(day)
        self.assertEqual((g["gor_stage"], g["hunts"], g.weights), (3, 0, []))
        self.assertNotIn(E + "89.b_recall_tt", window(89, gor_stage=3, day=20).answer(89, "b").tips)
        # one that is ordered later keeps the risk the decision names
        g = window(89, hits=[False], gor_stage=3, day=20).answer(89, "b").do("d_hunt")
        for day in range(31, 34):
            g.day(day)
        self.assertEqual(g["gor_stage"], 4)

    def test_no_strike_after_the_focus(self):
        g = window(73, ["m7_lost", "no_strikes"]).answer(73, "a")
        self.assertEqual((g.tips, g.ideas), ([E + "73.a_no_strike_tt"], {P + "austerity"}))
        self.assertIn(P + "unpaid_wages", window(73, ["m7_lost"]).answer(73, "a").ideas)

    def test_a_dissolved_ss_does_not_come_back(self):
        g = window(69, ss_stage=0).answer(69, "c")
        self.assertEqual((g["ss_stage"], g.stability, g.tips), (0, 0, [E + "69.c_gone_tt"]))
        g = window(69, ss_stage=3).answer(69, "c")
        self.assertEqual((g["ss_stage"], g.stability, g.tips), (4, -5, [E + "69.c_tt"]))

    def test_nothing_new_once_the_end_is_named(self):
        for flag in ("table_closed", "want_190", "had_190", "end_war", "end_reichenau"):
            g = Game([flag, "outcome_alive"], obey=10, border=99, gor_stage=4, ss_stage=3)
            before = set(g.flags)
            self.assertEqual(g.day(30).flags, before, flag)

    def test_every_effect_is_called_or_offered(self):
        offered = {P + x for x in ("conditions_effect", "d_munich_effect", "d_hunt_effect",
                                   "d_replace_effect", "d_cut_effect", "d_tighten_effect")}
        offered |= {f"{P}default_{n}_effect" for n in NUMBERS_OF}
        called = {n.key for key in ("events", "effects", "missions") for n in walk_nodes(parse_file(MINE[key])) if n.value == "yes"}
        self.assertEqual(set(OWN_EFFECTS) - called - offered, set())


class TestTexts(unittest.TestCase):
    def test_every_window_reads_well(self):
        for lang in LANGS:
            used = set()
            for n, build in CASES:
                g = build()
                text = g.render(f"{E}{n}.d", lang, used)
                where = (n, lang, text)
                self.assertNotRegex(text, r"[\[\]]|\n\n|^\n|\n$|  | \n|。。|\.\.", where)
                if lang == "simp_chinese":
                    self.assertTrue(90 < len(text) < 300, (len(text), where))
                    self.assertLess(sum(-(-len(p) // 34) for p in text.split("\n")), 17, where)
            wanted = {(name, strip_quotes(field(t, "localization_key"))) for name, texts in TEXT.items()
                      if re.match(P + r"c\d", name) for t in texts}
            self.assertEqual(wanted - used, set())

    def test_missions_show_their_state(self):
        for lang in LANGS:
            used = set()
            for flags, numbers in (
                (["m9_on"], dict(m9_due=14, m9_left=3)), (["m9_on"], dict(day=9, m9_end=29)),
                (["m9_on"], dict(day=9, m9_next=12, m9_tries=1, m9_end=29)), (["m9_on"], dict(m9_tries=2)),
            ):
                self.assertNotRegex(Game(flags, **numbers).render(P + "m_munich_tt", lang, used), r"[\[\]]")
            g = Game()
            self.assertNotIn("\n", g.render(P + "m_mutiny_tt", lang, used))
            for note in (1, 2, 3, 4):
                for n in (*COMMANDS, 1):
                    g = Game([f"mutiny_{x}" for x in COMMANDS] + ["no_promise_4"], mut_note=note, mut_note_cmd=n,
                             replace_cmd=2, **{f"cut_due_{x}": 20 for x in COMMANDS if x not in (2, 4, 5)})
                    text = g.render(P + "m_mutiny_tt", lang, used)
                    self.assertEqual(text.count("\n"), 10)
            for n in COMMANDS:
                for flags, numbers in (([], {}), (["no_promise_%d" % n], {}), ([], {f"cut_due_{n}": 5}), ([], {"replace_cmd": n})):
                    Game([f"mutiny_{n}", *flags], **numbers).render(P + "m_mutiny_tt", lang, used)
            wanted = {(name, strip_quotes(field(t, "localization_key"))) for name, texts in TEXT.items()
                      if re.match(P + r"m(9|ut)_", name) for t in texts}
            self.assertEqual(wanted - used, set())

    def test_keys(self):
        self.assertEqual(set(LOC["simp_chinese"]), set(LOC["english"]))
        asked = {scalar(n) for nodes in EVENT.values() for n in walk_nodes(nodes)
                 if n.key in ("title", "desc", "name", "custom_effect_tooltip")} - {TOO_LATE, TOO_LATE + "_tt"}
        asked |= {strip_quotes(field(t, "localization_key")) for texts in TEXT.values() for t in texts} - {""}
        asked |= {scalar(n) for c in CATEGORY.values() for d in c.values() for n in walk_nodes(d)
                  if n.key in ("tooltip", "custom_effect_tooltip")}
        for name in (*(d for c in CATEGORY.values() for d in c), P + "austerity_cat", *(m.key for m in parse_file(MINE["modifiers"]))):
            asked |= {name, name + "_desc"}
        self.assertEqual(asked, set(LOC["english"]))
        for key in LOC["english"]:
            parts = [sorted(re.findall(r"\[[^\]]+\]", LOC[lang][key])) for lang in LANGS]
            self.assertEqual(parts[0], parts[1], key)
        for lang in LANGS:
            names = {m for text in LOC[lang].values() for m in re.findall(r"\[This\.(\w+)\]", text)}
            self.assertLessEqual(names - {P + "ost_gone", P + "gs_gone", P + "e56_head"}, set(TEXT))  # of the table and the ending

    def test_no_line_promises_what_the_handover_does_not_do(self):
        """Every way out leads to the army's government under Beck or Witzleben; there is no war to play."""
        for key in ("58.end_tt", "64.a_tt", "64.a_only_tt", "65.a_tt", "65.b_tt"):
            self.assertIn("由军队接管政府", LOC["simp_chinese"][E + key])
            self.assertIn("the army takes over the government", LOC["english"][E + key])
        for lang, words in (("simp_chinese", "接着是内战|赖歇瑙接管|政府归他"), ("english", "civil war follows|Reichenau takes over|government is his")):
            for key, text in LOC[lang].items():
                self.assertNotRegex(text, words, key)

    def test_words(self):
        for key, text in LOC["simp_chinese"].items():
            self.assertNotRegex(text, r"不是[^。]*而是|不仅|\d月|维茨勒本|1941|\$", key)
            if re.search(r"ger\.\d+\.[a-z]+$", key) and not key.endswith((".d", ".t")):
                self.assertLessEqual(len(text), 22, key)
        for key, text in LOC["english"].items():
            self.assertNotRegex(text, r"[\u4e00-\u9fff]|TODO|placeholder|\$", key)

    def test_files(self):
        for path in MINE.values():
            raw = path.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), path)
            text = re.sub(r"#.*", "", raw.decode("utf-8"))
            self.assertEqual(text.count("{"), text.count("}"), path)
            self.assertNotRegex(text, r"[<>]=|meta_effect|mean_time_to_happen|on_daily|recruit_character", path)
        for n in walk_nodes(parse_file(MINE["effects"])):
            if n.key == "set_temp_variable":
                self.assertTrue(n.value[0].key.startswith("DHGE_"))


if __name__ == "__main__":
    unittest.main()
