"""The conference table of the 1938 plot, days 9-150: scheduler, daily tick, calendar, Mondays, missions, seats.

Game runs the shipped script of every author hour by hour, from 7 October 1:00 on. It keeps flags, variables, ideas,
missions, focuses and events; what the engine does beyond that is only noted. A player answers the windows at random, late
or never.
"""

from __future__ import annotations

import random
import re
import unittest
from collections import Counter
from functools import lru_cache
from pathlib import Path

from tools.pdx_parser import Node, check_brace_balance, parse_file, strip_quotes, walk_nodes

ROOT = Path(__file__).resolve().parent.parent
MOD = ROOT / "mod"
COMMON = MOD / "common"
P = "DHGE_s38_"
EV = P + "ger."
MINE = {
    "effects": COMMON / "scripted_effects/DHGE_s38_table_effects.txt",
    "triggers": COMMON / "scripted_triggers/DHGE_s38_table_triggers.txt",
    "missions": COMMON / "decisions/DHGE_s38_table_missions.txt",
    "events": MOD / "events/DHGE_s38_ger_table.txt",
    "ideas": COMMON / "ideas/DHGE_s38_stage_ideas.txt",
    "texts": COMMON / "scripted_localisation/DHGE_s38_table_core.txt",
}
LOC = {lang: MOD / f"localisation/{lang}/DHGE_s38_table_l_{lang}.yml" for lang in ("simp_chinese", "english")}

PRIORITY = [int(n) for n in (
    "190 56 156 74 86 88 87 65 64 69 70 89 58 81 73 33 46 53 41 60 61 62 63 28 29 122 121 31 131 38 39 40 59 37 44 47 51 "
    "92 54 93 55 30 32 85 34 35 36 42 49 50 82 83 94 95 96 97 98 99 68").split()]
FREE = {190, 56, 156}                          # not counted by the limit of two a day
NEVER_LAPSE = FREE | {33, 46, 53, 86}
CALENDAR = {
    9: {28, 29, 30}, 10: {31}, 11: {32}, 12: {59}, 13: {85}, 15: {34}, 16: {35}, 17: {35}, 19: {36}, 21: {37}, 28: {41}, 31: {42},
    42: {46}, 43: {47}, 55: {49}, 63: {50}, 67: {92}, 80: {53}, 86: {93}, 87: {55}, 90: {56},
}
# Day 17 asks again for a window that was never shown. Day 37 belongs to mission M8, which asks for .44 only when somebody has lied.
CARETAKER = {98: {96}, 110: {97}, 124: {98}, 138: {99}, 150: {56}}
MONDAYS = list(range(12, 90, 7))
SEATS = {60: "gs", 61: "wk3", 62: "ost", 63: "civ"}
FIRST_TICK = 209                                # 7 October 1:00


@lru_cache(maxsize=None)
def parsed(path: Path) -> tuple[Node, ...]:
    return tuple(parse_file(path))


def kids(node: Node | None) -> list[Node]:
    return node.value if node is not None and isinstance(node.value, list) else []


def child(node: Node, key: str) -> Node | None:
    return next((c for c in kids(node) if c.key == key), None)


def word(node: Node | None) -> str | None:
    return strip_quotes(node.value) if node is not None and isinstance(node.value, str) else None


def named(folder: str) -> dict[str, Node]:
    return {n.key: n for f in sorted((COMMON / folder).glob("DHGE_s38_*.txt")) for n in parsed(f)
            if n.key and isinstance(n.value, list)}


EFFECTS = named("scripted_effects")
TRIGGERS = named("scripted_triggers") | {
    n.key: n for n in parsed(COMMON / "scripted_triggers/DHGE_scenario_triggers.txt")
    if n.key and n.key.startswith(P) and isinstance(n.value, list)}
EVENTS = {word(child(n, "id")): n for f in sorted((MOD / "events").glob("DHGE_s38_ger_*.txt"))
          for n in parsed(f) if n.key == "country_event"}
FOCUSES = {word(child(n, "id")): n for n in walk_nodes(parsed(COMMON / "national_focus/DHGE_GER_sep38_focus.txt"))
           if n.key == "focus"  and isinstance(n.value, list)}


class Game:
    """Germany from the first tick on. Unset variables are 0. Scopes of other countries and states are not entered."""

    def __init__(self, outcome="alive", receipts=(2, 2, 2, 2, 2, 2, 2, 1, 1), m2="success", war=False, seed=0, wait=None,
                 flags=(), **numbers):
        self.random = random.Random(seed)
        self.wait = wait or (lambda event_id: 0)
        self.vars: dict[str, float] = {P + f"r{n}": r for n, r in enumerate(receipts, 1)}
        self.vars |= {P + k: v for k, v in dict(
            obey=55, credit=55, border=50, seat_gs=60, seat_wk3=60, seat_ost=55, seat_civ=50, gor_stage=1, ss_stage=1,
            at=25, due=25, agenda=2).items()}
        self.vars |= {"DHGE_ger_mefo_debt": 72.0} | {P + k: v for k, v in numbers.items()}
        self.temp: dict[str, float] = {}
        self.flags = {P + f: (0, None) for f in (f"outcome_{outcome}", f"m2_{m2}", "m2_closed", *flags)}
        self.world = {P + "coup_succeeded", P + "call_missed"} | ({P + "cze_war"} if war else set())
        self.war, self.pp, self.stability = war, 100.0, 0.5
        self.ideas: set[str] = {P + "obey_mid"}
        self.missions: dict[str, int] = {}
        self.modifiers: set[str] = set()
        self.done: set[str] = set()
        self.working: str | None = None
        self.hour, self.now, self.booked = FIRST_TICK, False, 0
        self.queue: list[tuple[int, int, str]] = [(FIRST_TICK, 0, EV + "910")]
        self.screen: dict[str, int] = {}        # window -> hour of the answer
        self.opened: list[tuple[int, int]] = []  # (day, number)
        self.answers: list[tuple[int, str]] = []
        self.lines: list[str] = []
        self.missing: set[str] = set()
        self.unknown: Counter = Counter()
        self.tips: list[str] = []

    # -- reading

    @property
    def day(self) -> int:
        return (self.hour + 7) // 24            # day 9 begins at hour 208

    def number(self, name: str) -> float:
        try:
            return float(name)
        except ValueError:
            pass
        if name == "global.num_days":
            return 1000 + self.day
        return self.temp.get(name, self.vars.get(name, 0.0))

    def __getitem__(self, name: str) -> float:
        return self.vars.get(P + name, 0.0)

    def has(self, name: str) -> bool:
        return self.flag(P + name)

    def flag(self, name: str) -> bool:
        if name not in self.flags:
            return False
        end = self.flags[name][1]
        return end is None or self.hour < end

    def met(self, nodes) -> bool:
        return all(self.one(n) for n in nodes if n.key != "tooltip")

    def one(self, n: Node) -> bool:
        k, v = n.key, n.value
        if k in ("AND", "custom_trigger_tooltip", "hidden_trigger", "limit"):
            return self.met(v)
        if k == "OR":
            return any(self.one(x) for x in v)
        if k == "NOT":
            return not any(self.one(x) for x in v)
        if k == "count_triggers":
            return sum(self.one(x) for x in v if x.key != "amount") >= int(word(child(n, "amount")))
        if k == "CZE":                          # asked only whether it still stands
            return all((x.key, word(x)) == ("has_capitulated", "no") for x in v)
        if k == "check_variable":
            (test,) = v
            a, b = self.number(test.key), self.number(test.value)
            return {"<": a < b, ">": a > b, "=": a == b}[test.op]
        if k == "has_country_flag":
            if isinstance(v, str):
                return self.flag(v)
            name, days = word(child(n, "flag")), child(n, "days")
            age = self.hour - self.flags.get(name, (self.hour, None))[0]
            return self.flag(name) and {">": age > 24 * int(days.value), "<": age < 24 * int(days.value)}[days.op]
        if k == "focus_progress":
            return word(child(n, "focus")) == self.working
        if k == "has_dynamic_modifier":
            return word(child(n, "modifier")) in self.modifiers
        if isinstance(v, str):
            v = strip_quotes(v)
            simple = {
                "always": lambda: v == "yes", "is_ai": lambda: v == "no", "original_tag": lambda: v == "GER",
                "tag": lambda: v == "GER", "has_global_flag": lambda: v in self.world, "has_idea": lambda: v in self.ideas,
                "has_war_with": lambda: self.war and v == "CZE", "has_completed_focus": lambda: v in self.done,
                "has_active_mission": lambda: v in self.missions, "has_character": lambda: True, "country_exists": lambda: True,
                "has_political_power": lambda: {">": self.pp > float(v), "<": self.pp < float(v)}[n.op],
            }
            if k in simple:
                return simple[k]()
            if k == "DHGE_start_1938":
                return v == "yes"
            if k in TRIGGERS:
                return self.met(TRIGGERS[k].value) == (v == "yes")
        if k and k.startswith("DHGE_s38"):
            self.missing.add(k)
        self.unknown[k] += 1
        return False

    # -- doing

    def run(self, nodes) -> None:
        taken = False
        for n in nodes:
            if n.key in ("if", "else_if", "else"):
                if n.key == "if":
                    taken = False
                if not taken and self.met([x for x in n.value if x.key == "limit"]):
                    taken = True
                    self.run([x for x in n.value if x.key != "limit"])
            else:
                self.do(n)

    def call(self, name: str) -> None:
        self.do(Node(P + name + "_effect", "=", "yes", 0, 0, 0, 0, 0))

    def do(self, n: Node) -> None:
        k, v = n.key, n.value
        found = re.fullmatch(r"(set|add_to|subtract_from|multiply|divide)(_temp)?_variable", k or "")
        if found:
            (c,) = v
            store = self.temp if found[2] else self.vars
            new = self.number(c.value)
            old = store.get(c.key, 0.0) if found[2] is None else self.number(c.key)
            store[c.key] = {"set": new, "add_to": old + new, "subtract_from": old - new, "multiply": old * new,
                            "divide": old / (new or 1)}[found[1]]
        elif k in ("clamp_variable", "clamp_temp_variable"):
            name = word(child(n, "var"))
            store = self.temp if "temp" in k else self.vars
            low, high = (child(n, x) for x in ("min", "max"))
            value = self.number(name)
            value = max(value, self.number(low.value)) if low else value
            store[name] = min(value, self.number(high.value)) if high else value
        elif k == "set_country_flag":
            name, days = (v, None) if isinstance(v, str) else (word(child(n, "flag")), word(child(n, "days")))
            self.flags[name] = (self.hour, self.hour + 24 * int(days) if days else None)
        elif k == "clr_country_flag":
            self.flags.pop(v, None)
        elif k == "set_global_flag":
            self.world.add(v)
        elif k in ("add_ideas", "remove_ideas"):
            for name in [v] if isinstance(v, str) else [x.value or x.key for x in v]:
                (self.ideas.add if k == "add_ideas" else self.ideas.discard)(name)
        elif k == "add_timed_idea":
            self.ideas.add(word(child(n, "idea")))
        elif k == "swap_ideas":
            self.ideas.discard(word(child(n, "remove_idea")))
            self.ideas.add(word(child(n, "add_idea")))
        elif k == "activate_mission":
            assert v not in self.missions, f"day {self.day}: {v} runs already"
            self.missions[v] = self.day
        elif k == "remove_mission":
            assert v in self.missions, f"day {self.day}: {v} does not run"
            del self.missions[v]
        elif k in ("add_dynamic_modifier", "remove_dynamic_modifier"):
            (self.modifiers.add if k[0] == "a" else self.modifiers.discard)(word(child(n, "modifier")))
        elif k == "add_political_power":
            self.pp += float(v)
        elif k == "add_stability":
            self.stability += float(v)
        elif k in ("hidden_effect", "immediate"):
            self.run(v)
        elif k == "custom_effect_tooltip":
            self.tips.append(v if isinstance(v, str) else "")
        elif k == "log":
            self.lines.append(re.sub(r"\[\?(\w+)[^\]]*\]", lambda m: f"{self.number(m[1]):g}", strip_quotes(v)))
        elif k == "random_list":
            choices = [c for c in v if c.key not in ("seed", "log")]
            weights = [self.number(c.key) for c in choices]
            assert min(weights) >= 0 and sum(weights) > 0, (n.line, weights)
            self.run(self.random.choices(choices, weights)[0].value)
        elif k == "country_event":
            self.book(v if isinstance(v, str) else word(child(n, "id")),
                      sum(int(word(child(n, u)) or 0) * f for u, f in (("days", 24), ("hours", 1)) if child(n, u)))
        elif k in EFFECTS and v == "yes":
            self.run(EFFECTS[k].value)
        else:
            if k and k.startswith("DHGE_s38") and v == "yes":
                self.missing.add(k)
            if k == "white_peace" or isinstance(v, list) and any(x.key == "white_peace" for x in walk_nodes(v)):
                self.war = False
            self.unknown[k] += 1

    def book(self, name: str, hours: int) -> None:
        self.booked += 1
        self.queue.append((self.hour + max(0, hours - self.now), self.booked, name))

    # -- the game around the script

    def fire(self, name: str) -> None:
        event = EVENTS[name]
        trigger = child(event, "trigger")
        if trigger is not None and not self.met(trigger.value):
            return
        self.now = True
        self.run([c for c in kids(event) if c.key == "immediate"])
        self.now = False
        if word(child(event, "hidden")) == "yes":
            return
        number = int(name.removeprefix(EV))
        assert not self.screen, f"day {self.day}: {name} opens over {self.screen}"
        self.opened.append((self.day, number))
        self.screen[name] = self.hour + min(self.wait(number), 48)

    def options(self, name: str) -> list[Node]:
        return [o for o in kids(EVENTS[name]) if o.key == "option" and self.met(kids(child(o, "trigger")))]

    def answer(self, name: str, letter: str | None = None) -> None:
        late = self.hour - self.opened[-1][0] * 24 >= 41
        allowed = self.options(name)
        assert allowed, f"day {self.day}: {name} cannot be left"
        del self.screen[name]
        if letter:
            option = next(o for o in allowed if word(child(o, "name")) == f"{name}.{letter}")
        else:
            option = allowed[0] if late else self.random.choice(allowed)
        self.answers.append((self.day, word(child(option, "name"))))
        self.run([c for c in option.value if c.key not in ("name", "trigger", "ai_chance", "highlight_states_trigger")])

    def pause(self) -> None:
        """Everything that falls into the present hour, windows answered at once included."""
        for _step in range(60):
            due = sorted(q for q in self.queue if q[0] <= self.hour)
            ready = [name for name, at in self.screen.items() if at <= self.hour]
            if due:
                self.queue.remove(due[0])
                self.fire(due[0][2])
            elif ready:
                self.answer(ready[0])
            else:
                return
        raise AssertionError(f"day {self.day} does not end")

    def until(self, day: int, hour: int = 2, each=lambda game: None) -> "Game":
        end = day * 24 - 8 + hour
        while self.hour <= end:
            each(self)
            self.pause()
            self.hour += 1
        return self

    def finish(self, focus: str) -> None:
        name = "DHGE_GER_s38_" + focus
        self.done.add(name)
        self.run(child(FOCUSES[name], "completion_reward").value)


def calendar(day: int, **state) -> set[int]:
    """What the calendar alone asks for on that day."""
    flags = state.pop("flags", ())
    g = Game(flags=("table_open", *flags), day=day, m7_day=85, **state)
    before = set(g.flags)
    g.hour = day * 24 - 7
    g.call("table_calendar")
    return {int(f.removeprefix(P + "want_")) for f in set(g.flags) - before if f.startswith(P + "want_")}


class TestScheduler(unittest.TestCase):
    def chain(self) -> list[int]:
        nodes = walk_nodes(EFFECTS[P + "table_pick_effect"].value)
        flags = [word(child(n, "limit").value[0]) for n in nodes if n.key in ("if", "else_if") and child(n, "limit")
                 and child(n, "limit").value[0].key == "has_country_flag"]
        return [int(f.removeprefix(P + "want_")) for f in flags]

    def test_priority(self):
        self.assertEqual(self.chain(), PRIORITY)

    def test_every_request_has_an_event_a_condition_and_a_default(self):
        self.assertEqual([n for n in PRIORITY if f"{EV}{n}" not in EVENTS], [], "event")
        self.assertEqual([n for n in PRIORITY if f"{P}ok_{n}_trigger" not in TRIGGERS], [], "ok trigger")
        self.assertEqual([n for n in PRIORITY if f"{P}default_{n}_effect" not in EFFECTS], [], "default")
        asked = {n.value for f in [*(COMMON / "scripted_effects").glob("DHGE_s38_*.txt"), *(MOD / "events").glob("DHGE_s38_*.txt")]
                 for n in walk_nodes(parsed(f)) if n.key == "set_country_flag" and isinstance(n.value, str)
                 and n.value.startswith(P + "want_")}
        self.assertEqual(asked - {f"{P}want_{n}" for n in PRIORITY}, set(), "asked for, but not in the chain")

    def test_windows_follow_the_contract(self):
        """Each answer asks whether its window is still the open one; the last answer is for a window that is not."""
        for n in PRIORITY:
            event = EVENTS.get(f"{EV}{n}")
            if event is None:
                continue                         # reported by the test above
            options = [o for o in kids(event) if o.key == "option"]
            with self.subTest(event=n):
                self.assertEqual(word(child(event, "timeout_days")), "2")
                self.assertEqual(word(child(options[-1], "name")), P + "week_too_late")
                for o in options[:-1]:
                    tests = [c.value[0] for c in walk_nodes(kids(child(o, "trigger"))) if c.key == "check_variable"]
                    self.assertIn((P + "open", "=", str(1000 + n)), [(t.key, t.op, t.value) for t in tests])
                    self.assertTrue(any(x.key in (P + "table_close_effect", P + "crisis_close_effect")
                                        for x in walk_nodes(o.value)), word(child(o, "name")))

    def test_nothing_opens_when_the_table_does_not_run(self):
        for flags, numbers in (((), {}), (("table_open", "table_closed"), {}), (("table_open",), {"open": 1031}),
                               (("table_open",), {"at": 24})):
            g = Game(flags=("want_35", *flags), **numbers)
            g.call("table_advance")
            self.assertEqual(g.queue[1:], [], (flags, numbers))
            self.assertTrue(g.has("want_35"))

    def test_two_a_day_and_the_pages_at_the_end(self):
        g = Game(flags=("table_open", "want_35", "want_36", "want_50", "want_56"), day=90)
        g.call("table_advance")
        self.assertEqual(g["open"], 1056)
        g.vars[P + "shown_today"] = 2
        g.vars[P + "open"] = 0
        g.queue.clear()
        g.call("table_advance")
        self.assertEqual(g["open"], 0)
        g.flags[P + "want_190"] = g.flags[P + "end_war"] = (0, None)
        g.call("table_advance")
        self.assertEqual(g["open"], 1190)

    def test_requests_whose_time_has_passed(self):
        """Two are dropped in one go, the third one opens."""
        g = Game(flags=("table_open", "want_37", "want_44", "want_50"), a_37=1, a_44=1, day=63)
        g.call("table_advance")
        self.assertEqual((g["open"], g["shown_today"]), (1050, 1))
        self.assertFalse(g.has("want_37") or g.has("want_44") or g.has("want_50"))
        self.assertTrue(g.has("had_50") and not g.has("had_37"))

    def test_lapse(self):
        for n, days in ((49, 6), (30, 3), (32, 2), (55, 2)):
            g = Game(flags=("table_open", f"want_{n}"))
            for day in range(20, 20 + days):
                g.vars[P + "day"] = day
                g.call("table_lapse")
                self.assertTrue(g.has(f"want_{n}"), (n, day))
            g.vars[P + "day"] = 20 + days
            g.call("table_lapse")
            self.assertFalse(g.has(f"want_{n}"))
            self.assertTrue(g.has(f"had_{n}"))
            self.assertEqual(g[f"a_{n}"], 1)
        for n in NEVER_LAPSE - {156, 190}:
            g = Game(flags=("table_open", f"want_{n}"), day=60)
            for g.vars[P + "day"] in (60, 70, 80):
                g.call("table_lapse")
            self.assertEqual(g[f"a_{n}"], 0)


class TestCalendar(unittest.TestCase):
    def test_every_day(self):
        for day in range(9, 160):
            self.assertEqual(calendar(day), CALENDAR.get(day, {92} if 67 <= day else set()) | (
                {92} if day > 66 else set()), day)

    def test_only_the_caretaker_months(self):
        for day in range(91, 160):
            self.assertEqual(calendar(day, flags=("caretaker", "court_called")), CARETAKER.get(day, set()), day)

    def test_variants(self):
        self.assertEqual(calendar(10, offer=1), {131})
        self.assertEqual([calendar(d, flags=("halder_acting",)) for d in (16, 17)], [{37}, {35}])
        self.assertEqual(calendar(17, flags=("had_35",)), set())
        self.assertEqual(calendar(21, flags=("had_37",)), set())
        self.assertEqual([calendar(d, flags=("drawer_done",)) for d in (28, 31)], [set(), {42}])
        self.assertEqual(calendar(31, flags=("had_42",)), set())
        self.assertEqual(calendar(86, flags=("court_called", "had_92"), gor_stage=0), set())
        self.assertEqual([calendar(d, war=True, flags=("court_called",)) for d in (9, 16, 23)],
                         [{28, 29, 30, 74}, {35, 74}, {74}])

    def test_the_trial_is_waited_for(self):
        def ask(day, outcome="alive", done=False, working=False):
            g = Game(outcome=outcome, flags=("table_open",), day=day)
            g.done |= {"DHGE_GER_s38_open_trial"} if done else set()
            g.working = "DHGE_GER_s38_open_trial" if working else None
            g.call("table_calendar")
            return g.has("want_51"), g.has("want_92")
        self.assertEqual(ask(66, done=True), (False, False))
        self.assertEqual(ask(67, done=True), (True, False))
        self.assertEqual(ask(67), (False, True))
        self.assertEqual(ask(67, working=True), (False, False))
        self.assertEqual(ask(70, done=True), (True, False))
        self.assertEqual(ask(77, working=True), (False, True))
        self.assertEqual(ask(67, outcome="killed", working=True), (False, True))


class TestClock(unittest.TestCase):
    def test_a_tick_every_night_at_one(self):
        g = Game()
        ticks = []
        fire = g.fire
        g.fire = lambda name: (ticks.append((g.day, (g.hour + 8) % 24)) if name == EV + "910" else None, fire(name))[1]
        g.until(30)
        self.assertEqual(ticks, [(d, 1) for d in range(9, 31)])

    def test_day_numbers(self):
        g = Game().until(60)
        self.assertEqual((g["day0"], g["day"], g["left"]), (1000, 60, 30))
        g.flags[P + "caretaker"] = (0, None)
        g.until(61)
        self.assertEqual(g["left"], 89)

    def test_no_clock_without_a_coup(self):
        event = EVENTS[EV + "910"]
        text = MINE["events"].read_text(encoding="utf-8")
        self.assertIn("DHGE_s38_coup_done = yes", text)
        g = Game()
        g.world.clear()
        g.flags.clear()
        self.assertFalse(g.met(child(event, "trigger").value))
        g.world = {P + "call_missed", P + "coup_succeeded"}
        self.assertTrue(g.met(child(event, "trigger").value))

    def test_after_the_end_it_runs_once_more(self):
        g = Game(gor_stage=2, credit=20, obey=60, wait=lambda n: 99, flags=("promised_transfer",)).until(20)
        self.assertIn(P + "air_grounded", g.ideas)
        self.assertTrue(g.missions)
        g.flags[P + "table_closed"] = (g.hour, None)
        g.screen.clear()
        g.until(23)
        self.assertNotIn(P + "air_grounded", g.ideas)
        self.assertFalse({m for m in g.missions if m in MISSIONS})
        self.assertNotIn(EV + "910", [q[2] for q in g.queue])


MISSIONS = {n.key: n for n in kids(parsed(MINE["missions"])[0])}


class TestFirstDay(unittest.TestCase):
    def day_nine(self, **kw) -> Game:
        g = Game(**kw)
        g.pause()
        return g

    def test_success(self):
        g = self.day_nine(calls=1)
        self.assertEqual((g["calls"], g["day"], g["page"], g["next_monday"]), (0, 9, 1, 12))
        self.assertEqual([n for _d, n in g.opened], [28, 29])
        self.assertIn(P + "m_ten_days", g.missions)
        self.assertTrue(g.has("table_open") and not g.has("m9_on") and not g.has("m10_on"))

    def test_open_only_once(self):
        g = self.day_nine()
        before = dict(g.vars)
        g.call("open_table")
        self.assertEqual(g.vars, before)

    def test_split_or_free_without_success(self):
        for kw in (dict(m2="split", receipts=(2, 3, 3, 3, 2, 2, 2, 1, 1)),
                   dict(outcome="escaped", m2="waiting", receipts=(2, 2, 2, 1, 1, 1, 1, 1, 1))):
            g = Game(wait=lambda n: 5, **kw)
            g.pause()
            self.assertEqual([n for _d, n in g.opened], [190], kw)
            self.assertTrue(g.has("end_civil_war"))
            self.assertFalse(set(g.missions) & set(MISSIONS))

    def test_free_with_success(self):
        g = self.day_nine(outcome="escaped")
        self.assertTrue(g.has("m9_on"))
        self.assertFalse(g.has("want_190"))

    def test_waiting(self):
        g = self.day_nine(m2="waiting", receipts=(2, 3, 2, 2, 1, 1, 1, 1, 3), obey=50)
        self.assertEqual([n for n in range(2, 10) if g.has(f"mutiny_{n}")], [2, 9])
        self.assertTrue(g.has("m10_on"))


class TestMonday(unittest.TestCase):
    def monday(self, day=12, **kw) -> Game:
        flags = kw.pop("flags", ())
        g = Game(flags=("table_open", *flags), day=day, next_drift=19, agenda=0, **kw)
        g.call("monday")
        return g

    def test_dates(self):
        g = Game(wait=lambda n: 99, obey=75, ss_stage=0, gor_stage=0).until(90)
        days = [int(re.search(r"day=(\d+)", l)[1]) for l in g.lines if "monday" in l]
        self.assertEqual(days, [d for d in MONDAYS if d <= max(days)])
        self.assertGreaterEqual(len(days), 10)

    def test_agenda(self):
        self.assertEqual(self.monday()["agenda"], 2)

    def test_goring(self):
        for stage, obey, credit, wanted in (
            (1, 44, 50, 2), (1, 45, 30, 1), (1, 50, 29, 2), (3, 30, 50, 4), (4, 30, 10, 4), (0, 10, 10, 0),
            (2, 60, 50, 1), (3, 60, 50, 2), (1, 70, 70, 1), (4, 70, 70, 4), (2, 60, 29, 2), (2, 50, 50, 2)):
            g = self.monday(gor_stage=stage, obey=obey, credit=credit)
            self.assertEqual(g["gor_stage"], wanted, (stage, obey, credit))
            self.assertEqual(g["obey"], obey - 2 * (stage == 2 and wanted == 1))

    def test_goring_waits(self):
        g = self.monday(obey=30, flags=("gor_frozen",))
        self.assertEqual(g["gor_stage"], 1)
        g = self.monday(obey=30, flags=("gor_skip",))
        self.assertEqual((g["gor_stage"], g.has("gor_skip")), (1, False))

    def test_a_failed_hunt_does_not_skip_the_answer(self):
        """The hunt comes back on a Monday or the day after it: he stands at stage 3 and .89 is asked for."""
        for start in (12, 13):
            g = Game(flags=("table_open",), wait=lambda n: 99, day=start, next_monday=19, next_drift=19, m7_day=85,
                     gor_stage=2, obey=40, credit=50, ss_stage=0)
            g.random.choices = lambda choices, weights: [choices[-1]]  # every throw misses
            g.call("d_hunt")
            self.assertEqual(g["hunt_due"], start + 7)
            for day in range(start + 1, start + 8):
                g.vars[P + "day"] = day
                g.call("conditions")
                if day == 19:  # as in DHGE_s38_table_day_effect: the hunt first, then the settlement
                    g.vars[P + "next_monday"] = 26
                    g.call("monday")
            self.assertEqual((g["gor_stage"], g["hunts"], g["hunt_note"]), (3, 1, 2 if start == 12 else 3), start)
            self.assertTrue(g.has("want_89") and g.met(TRIGGERS[P + "ok_89_trigger"].value))
            self.assertFalse(g.has("want_65") or g.has("gor_skip"))
        # The decision says so in both languages.
        for lang, said in (("english", "unless he is still waiting for an answer to his letter"), ("simp_chinese", "他的信还没答复时不进")):
            text = (MOD / f"localisation/{lang}/DHGE_s38_table_ui_l_{lang}.yml").read_text(encoding="utf-8-sig")
            self.assertRegex(text, rf'(?m)^ DHGE_s38_d_hunt_goring_tt:0 ".*{said}"$')

    def test_ss(self):
        for stage, flags, wanted in ((1, (), 2), (3, (), 4), (4, (), 4), (0, (), 0), (2, ("barracks_isolated",), 2)):
            g = self.monday(ss_stage=stage, flags=flags)
            self.assertEqual(g["ss_stage"], wanted)
            self.assertFalse(g.has("barracks_isolated"))
            self.assertEqual(P + "ss_in_the_open" in g.ideas, wanted == 4)

    def test_the_emergency_wears_off(self):
        g = Game(flags=("table_open",), obey=80, next_drift=19, gor_stage=0, border=20)
        seen = {}
        for day in MONDAYS:
            g.vars[P + "day"] = day
            old = g["obey"]
            g.call("monday")
            seen[day] = g["obey"] - old
        self.assertEqual([d for d, change in seen.items() if change], [19, 33, 47, 61, 75, 89])
        self.assertEqual({c for c in seen.values() if c}, {-3})
        self.assertEqual(self.monday(day=19, obey=59, gor_stage=0)["obey"], 59)


class TestMissions(unittest.TestCase):
    def test_bars_end_after_the_hour_that_settles_them(self):
        days = {k.removeprefix(P + "m_"): word(child(n, "days_mission_timeout")) for k, n in MISSIONS.items()}
        self.assertEqual(days, {"ten_days": "5", "midnight_29": "19", "november_nine": "14",
                                "year_end_bill": P + "m7_time", "lie_expires": P + "m8_time"})

    def test_ten_days(self):
        for formed in (False, True):
            g = Game(wait=lambda n: 99).until(11)
            if formed:
                g.finish("halder_list")
            g.until(14, 11)
            self.assertFalse(g.has("m3_won") or g.has("m3_lost"))
            g.until(14, 13)
            self.assertEqual((g.has("m3_won"), g.has("m3_lost")), (formed, not formed))
            self.assertNotIn(P + "m_ten_days", g.missions)
            self.assertTrue(g.has("want_33") or g.has("had_33"))

    def test_midnight(self):
        g = Game().until(12)
        self.assertIn(P + "m_midnight_29", g.missions)
        g.finish("drawer")
        g.until(13)
        self.assertTrue(g.has("m5_won"))
        self.assertNotIn(P + "m_midnight_29", g.missions)
        g.until(32)
        self.assertEqual([d for d, n in g.opened if n == 42], [31])
        self.assertNotIn(41, [n for _d, n in g.opened])
        g = Game(wait=lambda n: 99).until(33)
        self.assertEqual([n for _d, n in g.opened if n in (41, 42)], [41, 42])
        self.assertTrue(g.has("m5_won") or g.has("m5_lost"))

    def test_the_office_closed_while_the_letter_waits(self):
        """The letter was asked for on day 28 and has not been answered yet: its answer settles M5, not the focus."""
        for answer, won in ((2, False), (3, True)):
            g = Game(flags=("table_open", "drawer_done", "want_41"), day=29)
            g.missions[P + "m_midnight_29"] = 12
            g.call("table_calendar")
            self.assertFalse(g.has("m5_won") or g.has("m5_lost"))
            self.assertTrue(g.met(TRIGGERS[P + "ok_41_trigger"].value))
            g.vars[P + "a_41"] = answer
            g.call("settle_m5")
            self.assertEqual((g.has("m5_won"), g.has("m5_lost")), (won, not won))

    def test_ninth_of_november(self):
        for obey, ss, gau, won in ((45, 0, 0, 1), (45, 2, 2, 1), (44, 0, 2, 0), (60, 1, 1, 0)):
            g = Game(flags=("table_open",), obey=obey, ss_stage=ss, gau_shut=gau, day=42, m7_day=85)
            g.missions[P + "m_november_nine"] = 28
            g.call("table_calendar")
            self.assertEqual((g.has("m6_won"), g.has("m6_lost")), (bool(won), not won))
            self.assertEqual(g["obey"], obey + 5 * won)
            self.assertEqual(P + "martial_law" in g.ideas, not won)

    def test_a_sealed_berlin_counts_as_one_office(self):
        for flags, gau, won in ((("after_seal",), 1, True), (("after_seal",), 0, False), ((), 1, False), ((), 2, True)):
            g = Game(flags=("table_open", *flags), obey=45, ss_stage=2, gau_shut=gau)
            self.assertEqual(g.met(TRIGGERS[P + "m6_ready_trigger"].value), won, (flags, gau))
        # The seal helps the mission only: a quiet night takes two offices, and the texts say so.
        for gau, quiet in ((1, False), (2, True)):
            g = Game(flags=("table_open", "after_seal", "m6_won"), gau_shut=gau)
            self.assertEqual(g.met(TRIGGERS[P + "ok_47_trigger"].value), not quiet, gau)
        for lang, words in (("simp_chinese", "不到两处"), ("english", "fewer than two")):
            self.assertIn(words, texts(lang)[P + "m6_sealed_yes"])
        for lang in LOC:
            self.assertIn(f"[This.{P}m6_sealed]", texts(lang)[P + "m_november_nine_tt"])

    def bill(self, debt, day=85, **kw) -> Game:
        g = Game(flags=("table_open", *kw.pop("flags", ())), day=day, m7_day=85, **kw)
        g.vars["DHGE_ger_mefo_debt"] = debt
        g.call("m7_check")
        return g

    def test_year_end_bill(self):
        self.assertTrue(self.bill(65.9).has("m7_won"))
        g = self.bill(66)
        self.assertTrue(g.has("m7_lost") and g.has("want_73"))
        self.assertFalse(self.bill(60, day=84).has("m7_won"))
        for day, waits in ((85, True), (86, True), (87, False)):
            self.assertEqual(self.bill(70, day=day, flags=("want_54",)).has("m7_lost"), not waits)

    def test_a_lie(self):
        g = Game(flags=("word_ill",), wait=lambda n: 99).until(9)
        self.assertEqual((P + "m_lie_expires" in g.missions, g["m8_time"]), (True, 28))
        g.flags[P + "confessed"] = (0, None)
        g.until(10)
        self.assertTrue(g.has("m8_won"))
        self.assertNotIn(P + "m_lie_expires", g.missions)
        g = Game(flags=("word_ss",), lie_short=7).until(29)
        self.assertFalse(g.has("m8_lost"))
        g.until(30)
        self.assertTrue(g.has("m8_lost") and (g.has("want_44") or g.has("had_44")))
        self.assertNotIn(P + "m_lie_expires", Game().until(10).missions)

    def test_who_lied(self):
        lied = lambda outcome="alive", a=0, flags=(): Game(outcome=outcome, flags=flags, a_59=a).met(TRIGGERS[P + "lied"].value)
        self.assertTrue(lied(flags=("word_ill",)))
        self.assertTrue(lied(flags=("word_ill",), a=3))
        self.assertFalse(lied(flags=("word_ill",), a=4))
        self.assertFalse(lied(flags=("word_ill",), outcome="escaped"))
        self.assertFalse(lied(flags=("word_ill", "munich_caught")), "the whole country heard him speak in Munich")
        self.assertTrue(lied(flags=("word_ss", "munich_caught")))
        self.assertTrue(lied(flags=("after_blame",), outcome="killed"))
        self.assertFalse(lied(flags=("word_ss", "confessed")))
        self.assertFalse(lied())


class TestUndecided(unittest.TestCase):
    def noon(self, obey, seed) -> Game:
        g = Game(flags=("table_open", "m10_first"), receipts=(2, 0, 1, 2, 3, 0, 1, 2, 2), obey=obey, day=28, seed=seed)
        g.call("table_noon_28")
        return g

    def test_everybody_answers(self):
        for seed in range(12):
            g = self.noon(50, seed)
            receipts = [int(g[f"r{n}"]) for n in range(1, 10)]
            self.assertTrue(set(receipts) <= {2, 3}, receipts)
            self.assertEqual([receipts[i] for i in (0, 3, 4, 7, 8)], [2, 2, 3, 2, 2])
            fresh = [n for n in (2, 3, 6, 7) if g[f"r{n}"] == 3]
            self.assertEqual([n for n in range(2, 10) if g.has(f"mutiny_{n}")], fresh)
            self.assertEqual(g.has("m10_on"), bool(fresh))

    def test_chance(self):
        self.assertEqual([self.noon(o, 0)["dice_obey"] for o in (49, 50)], [50, 65])


class TestSeats(unittest.TestCase):
    def window(self, n, letter, **numbers) -> Game:
        g = Game(flags=("table_open", *numbers.pop("flags", ())), wait=lambda n: 5,
                 **({"seat_" + SEATS[n]: 10, "day": 30, "m7_day": 85} | numbers))
        g.queue.clear()
        g.call("seat_check")
        self.assertEqual({f for f in g.flags if "want" in f}, {f"{P}want_{n}"})
        g.call("table_advance")
        g.pause()
        g.answer(f"{EV}{n}", letter)
        return g

    def test_once(self):
        g = Game(flags=("table_open", "low_gs"), seat_gs=5)
        g.call("seat_check")
        self.assertFalse(g.has("want_60"))

    def test_one_seat_a_day_and_none_on_day_90(self):
        g = Game(flags=("table_open",), seat_gs=5, seat_wk3=5, seat_ost=5, seat_civ=5, day=88)
        asked = []
        for g.vars[P + "day"] in (88, 88, 89, 90, 91, 92, 93):
            before = set(g.flags)
            g.call("seat_check")
            asked.append(sorted(int(f[-2:]) for f in set(g.flags) - before if "want" in f))
        self.assertEqual(asked, [[60], [], [61], [], [62], [63], []])

    def test_empty_chairs_neither_ask_nor_pay(self):
        g = Game(flags=("table_open", "ost_left", "gs_left"), seat_gs=0, seat_ost=0, seat_civ=10, day=30)
        g.call("seat_check")
        self.assertEqual({f for f in g.flags if "want" in f}, {P + "want_63"})
        g.vars |= {P + "seat_gs": 90, P + "seat_ost": 90, P + "leaver": 4}
        g.call("find_payer")
        self.assertEqual(g["payer"], 2)

    def test_let_go(self):
        g = self.window(60, "a")
        self.assertEqual((g["seat_gs"], g.has("gs_left"), g["a_37"]), (0, True, 4))
        g.vars[P + "seat_gs"] = 30
        g.call("table_close")
        self.assertEqual(g["seat_gs"], 0)
        g = self.window(61, "a")
        self.assertEqual((g["credit"], round(g.stability, 2)), (52, 0.47))
        self.assertEqual(self.window(62, "a")["credit"], 43)
        g = self.window(63, "a", day=50)
        self.assertEqual((g["m7_day"], g["m7_wait"]), (65, 15))
        g = self.window(63, "a", day=70)
        self.assertEqual(g["m7_day"], 73)
        g = self.window(63, "a", day=88, flags=("m7_won",))
        self.assertEqual((g["m7_day"], g.pp), (85, 50))

    def test_keep(self):
        for n, payer in ((60, "wk3"), (61, "gs"), (62, "gs"), (63, "gs")):
            g = self.window(n, "b")
            self.assertEqual(g["seat_" + SEATS[n]], 25)
            self.assertEqual(g["seat_" + payer], 55)
            self.assertEqual(g["agenda"], 1)
        with self.assertRaises(StopIteration):
            self.window(60, "b", agenda=0)


class TestWholeStory(unittest.TestCase):
    """150 days with a player who answers at random. The focuses are finished on a few fixed days."""

    PLAN = {11: "cabinet", 12: "schacht_desk", 15: "september_paper", 22: "commission", 26: "drawer", 30: "skulls_off",
            45: "third_line", 52: "suspend", 58: "martial_again", 60: "say_it", 65: "open_trial", 82: "to_london"}

    def play(self, seed, focuses=True, **kw) -> Game:
        waits = random.Random(seed + 100)
        kw.setdefault("wait", lambda n: waits.choice((0, 0, 3, 9, 30, 99)))
        g = Game(seed=seed, **kw)

        def each(game):
            if focuses and (game.hour + 8) % 24 == 20 and not game.has("table_closed"):
                focus = self.PLAN.get(game.day)
                if focus and (focus != "say_it" or game.met(TRIGGERS[P + "lied"].value) and not game.has("m8_lost")):
                    game.finish(focus)

        g.until(153, each=each)
        return g

    def stories(self):
        for seed in range(4):
            yield seed, dict()
        yield 4, dict(outcome="escaped")
        yield 5, dict(outcome="killed", flags=("after_blame",))
        yield 6, dict(war=True, focuses=False)
        yield 7, dict(m2="waiting", receipts=(2, 3, 2, 2, 1, 1, 0, 0, 3), obey=40, flags=("word_ill",))
        yield 8, dict(obey=25, credit=21, border=74, focuses=False, seat_civ=22, seat_gs=24)
        yield 9, dict(obey=75, credit=70, border=20, flags=("word_ss",))
        yield 10, dict(m2="split", receipts=(2, 3, 3, 3, 2, 2, 2, 1, 1))
        yield 11, dict(obey=60, credit=40, focuses=False)
        yield 12, dict(wait=lambda n: 99, obey=70, credit=60)
        yield 13, dict(wait=lambda n: 0, war=True, credit=65, border=40)

    def test_stories(self):
        for seed, kw in self.stories():
            with self.subTest(seed=seed, **{k: str(v) for k, v in kw.items()}):
                g = self.play(seed, **kw)
                shown = [(d, n) for d, n in g.opened if n not in FREE]
                per_day = Counter(d for d, _n in shown)
                self.assertLessEqual(max(per_day.values(), default=0), 2, per_day)
                self.assertEqual(g.missing, set())
                once = Counter(n for _d, n in shown)
                self.assertEqual({n for n, c in once.items() if c > 1} - {53, 58, 64, 68, 74, 81, 88, 89}, set())
                self.assertFalse([a for _d, a in g.answers if a == P + "week_too_late"])
                self.assertFalse([l for l in g.lines if "ERROR" in l])
                self.assertTrue(g.has("table_closed"), "the story has no end")
                self.assertFalse(set(g.missions) & set(MISSIONS))
                self.assertFalse({f for f in g.flags if re.fullmatch(P + r"want_(190|56|156)", f)})


class TestFiles(unittest.TestCase):
    def test_syntax(self):
        for path in MINE.values():
            raw = path.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), path.name)
            text = raw.decode("utf-8")
            self.assertEqual(text.count("{"), text.count("}"), path.name)
            self.assertTrue(check_brace_balance(text)[0], path.name)
            for bad in ("meta_effect", "mean_time_to_happen", "on_daily", ">=", "<="):
                self.assertNotIn(bad, text, path.name)

    def test_names(self):
        """Everything this part calls exists, and everything it writes begins with the prefix."""
        for path in MINE.values():
            for n in walk_nodes(parsed(path)):
                if n.key and n.key.startswith(P) and n.value in ("yes", "no"):
                    self.assertTrue(n.key in EFFECTS or n.key in TRIGGERS, f"{path.name}:{n.line} {n.key}")
                if n.key == "set_country_flag" or n.key == "clr_country_flag":
                    self.assertTrue(n.value.startswith(P), n.value)
                if re.fullmatch(r"(set|add_to|subtract_from)(_temp|_from_temp|_to_temp)?_variable", n.key or ""):
                    self.assertTrue(n.value[0].key.startswith(P), n.value[0].key)

    def test_commands(self):
        """Only commands whose effect the simulation knows."""
        g = Game()
        for path in (MINE["effects"], MINE["events"]):
            allowed = set(EFFECTS) | {
                "if", "else_if", "else", "log", "country_event", "random_list", "add_ideas", "remove_ideas",
                "add_timed_idea", "activate_mission", "remove_mission", "add_political_power", "add_stability",
                "deactivate_advisor", "set_country_flag", "clr_country_flag", "hidden_effect", "custom_effect_tooltip"}

            def look(nodes):
                for n in nodes:
                    if n.key in ("limit", "trigger", "name", "id", "title", "desc", "picture", "hidden", "seed",
                                 "is_triggered_only", "timeout_days", "add_namespace"):
                        continue
                    if n.key in ("if", "else_if", "else", "hidden_effect", "immediate", "option", "random_list",
                                 "country_event") or (n.key or "").startswith(P) and isinstance(n.value, list):
                        if child(n, "id") is None or n.key != "country_event" or child(n, "title") or child(n, "hidden"):
                            look(n.value)
                    elif not re.fullmatch(r"(set|add_to|subtract_from|clamp)(_temp|_from_temp)?_(temp_)?variable", n.key):
                        self.assertIn(n.key, allowed, f"{path.name}:{n.line}")
            look(parsed(path))
        self.assertEqual(g.missing, set())

    def test_first_booking(self):
        init = next(n for n in parsed(COMMON / "scripted_effects/DHGE_s38_state_effects.txt") if n.key == P + "init_effect")
        got = [word(child(n, "hours")) for n in init.value if n.key == "country_event" and word(child(n, "id")) == EV + "910"]
        self.assertEqual(got, [str(FIRST_TICK)])

    def test_index_23(self):
        """The three results of the night each have their window of 5 October."""
        advance = EFFECTS[P + "advance_effect"]
        for outcome, event in (("alive", 25), ("killed", 26), ("escaped", 27)):
            g = Game(outcome=outcome, at=22, due=23, open=0)
            g.queue.clear()
            g.run(advance.value)
            self.assertEqual([q[2] for q in g.queue], [f"{EV}{event}"])
            self.assertEqual(g["open"], 23)

    def test_the_last_page_of_the_week_hands_over(self):
        g = Game(flags=("table_open", "want_28"), at=25)
        g.queue.clear()
        g.call("advance")
        self.assertEqual([q[2] for q in g.queue], [EV + "28"])


def texts(lang: str) -> dict[str, str]:
    raw = LOC[lang].read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf"), lang
    lines = raw.decode("utf-8-sig").splitlines()
    assert lines[0] == f"l_{lang}:"
    out = {}
    for line in lines[1:]:
        if line:
            key, text = re.fullmatch(r' ([\w.]+):0 "(.*)"', line).groups()
            assert key not in out, key
            out[key] = text
    return out


class TestTexts(unittest.TestCase):
    def test_keys(self):
        chinese, english = texts("simp_chinese"), texts("english")
        self.assertEqual(list(chinese), list(english))
        for key in chinese:
            self.assertEqual(*(sorted(re.findall(r"\[[^\]]+\]", t[key])) for t in (chinese, english)), key)
            self.assertNotRegex(english[key], r"[\u4e00-\u9fff]", key)

    def test_every_key_is_used_and_every_name_has_a_text(self):
        chinese = set(texts("simp_chinese"))
        wanted = {word(n) for path in (MINE["events"], MINE["missions"], MINE["texts"]) for n in walk_nodes(parsed(path))
                  if n.key in ("title", "desc", "name", "custom_effect_tooltip", "tooltip", "localization_key")}
        wanted -= {"", P + "week_too_late", P + "week_too_late_tt", *(word(child(n, "name")) for n in parsed(MINE["texts"]))}
        for name in [*MISSIONS, *(i.key for i in walk_nodes(parsed(MINE["ideas"])) if (i.key or "").startswith(P))]:
            wanted |= {name, name + "_desc"}
        self.assertEqual(wanted, chinese)

    def test_style(self):
        for key, text in texts("simp_chinese").items():
            plain = re.sub(r"\[[^\]]+\]", "", text)
            for bad in ("不仅", "维茨勒本", "\\n\\n", "$"):
                self.assertNotIn(bad, plain, key)
            self.assertNotRegex(plain, r"不是[^。]*而是", key)
            if re.fullmatch(r"DHGE_s38_ger\.\d+\.d", key):
                self.assertTrue(100 <= len(plain.replace("\\n", "")) <= 200, (key, len(plain)))
            if re.fullmatch(r"DHGE_s38_ger\.\d+\.[ab]", key):
                self.assertLessEqual(len(plain), 22, key)


if __name__ == "__main__":
    unittest.main()
