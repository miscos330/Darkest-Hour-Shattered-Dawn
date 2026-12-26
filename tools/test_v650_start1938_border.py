"""The clock, the border and the missions of the 1938 plot.

A small interpreter runs the real script (clock events, border effects, start effect with its bookings, decisions) hour by
hour. It is used twice: with a model of the queue rules, where the player and the result are chosen freely, and with the
real windows and dice of the plot, where answers and waiting times are drawn at random.
"""

from __future__ import annotations

import random
import re
import unittest
from collections import Counter
from functools import lru_cache

from tools.pdx_parser import Node, parse_file
from tools.test_v650_guards_1938 import BASE, MOD, OA, OLD_STARTS, S38, find, fold

COMMON = MOD / "common"
EFFECTS = COMMON / "scripted_effects"
CLOCK = MOD / "events/DHGE_s38_ger_clock.txt"
BORDER = EFFECTS / "DHGE_s38_border_effects.txt"
MISSIONS = COMMON / "decisions/DHGE_s38_missions.txt"
STRATEGY = COMMON / "ai_strategy/DHGE_s38_cze_war.txt"
P = "DHGE_s38_"

# Hours from 28 September 8:00.
DEADLINE_NIGHT, DAWN, BORDER_HOUR, NINE = 28, 45, 46, 49
OCT = {day: 76 + 24 * (day - 1) for day in range(1, 7)}  # noon


@lru_cache(maxsize=None)
def parsed(path) -> tuple[Node, ...]:
    return tuple(parse_file(path))


def kids(node: Node) -> list[Node]:
    return node.value if isinstance(node.value, list) else []


def get(node: Node, key: str):
    return next((c.value for c in kids(node) if c.key == key), None)


def body(node: Node, key: str) -> list[Node]:
    return get(node, key) or []


def events(path) -> dict[str, Node]:
    return {get(n, "id"): n for n in parsed(path) if n.key == "country_event"}


def named(path) -> dict[str, Node]:
    return {n.key: n for n in parsed(path) if isinstance(n.value, list)}


class World:
    """Just enough of the game: scopes, flags, variables, dated events. Anything it does not know is an error."""

    # Effects of other owners that do not touch the clock or the border.
    POWER = 50  # enough for every order of the night, so nothing is refused for its price
    FOREIGN = {"log", "custom_effect_tooltip", "add_political_power", "add_stability", "load_focus_tree",
               "complete_national_focus", "mark_focus_tree_layout_dirty", "delete_units",
               "capital_scope"}  # only the losses of the 23rd Division stand in there

    def __init__(self, effects: dict, clock=None, roll=None):
        self.effects = {**named(BORDER), **effects}
        self.triggers = named(COMMON / "scripted_triggers/DHGE_scenario_triggers.txt")
        # .910 opens the conference table on 7 October, which has a test of its own.
        self.events = {**(clock or events(CLOCK)), P + "ger.910": Node("country_event", "=", [], 0, 0, 0, 0, 0)}
        self.roll = roll or (lambda weights: 0)
        self.hour = 0
        self.queue: list[tuple[int, int, str, str]] = []
        self.booked = 0
        self.now = False  # inside an event's immediate block
        self.globals: set[str] = set()
        self.flags: dict[str, set[str]] = {}
        self.vars: dict[str, float] = {}
        self.temp: dict[str, float] = {}
        self.ideas: set[str] = set()
        self.missions: dict[str, int] = {}
        self.guarantees = {("FRA", "CZE"), ("FRA", "POL"), ("ROM", "CZE"), ("ROM", "YUG"), ("YUG", "CZE")}
        self.wars: set[frozenset] = set()
        self.rules: dict[tuple[str, str], str] = {}
        self.dynamic: set[tuple[str, str]] = set()
        self.history: list[tuple[int, str, object]] = []
        self.window = None  # called with (world, id) when a visible event is fired

    # -- helpers
    def note(self, what, value=None):
        self.history.append((self.hour, what, value))

    def happened(self, what) -> list[tuple[int, object]]:
        return [(h, v) for h, w, v in self.history if w == what]

    def number(self, word) -> float:
        try:
            return float(word)
        except ValueError:
            return self.temp.get(word, self.vars.get(word, 0))

    def var(self, name) -> float:
        return self.vars.get(P + name, 0)

    # -- triggers
    def true(self, nodes, scope="GER") -> bool:
        return all(self.test(n, scope) for n in nodes if n.key not in ("limit", "tooltip"))

    def test(self, n: Node, scope: str) -> bool:
        k, v = n.key, n.value
        if k in ("AND", "custom_trigger_tooltip", "hidden_trigger"):
            return self.true(v, scope)
        if k == "NOT":
            return not any(self.test(c, scope) for c in v)
        if k == "OR":
            return any(self.test(c, scope) for c in v)
        if k == "if":
            return not self.true(body(n, "limit"), scope) or self.true(v, scope)
        if k == "always":
            return v == "yes"
        if k == "has_global_flag":
            return v in self.globals
        if k == "has_country_flag":
            return v in self.flags.get(scope, ())
        if k == "check_variable":
            (c,) = v
            a, b = self.number(c.key), self.number(c.value)
            return {"<": a < b, ">": a > b, "=": a == b}[c.op]
        if k in ("tag", "original_tag"):
            return scope == v
        if k == "has_political_power":
            return {"<": self.POWER < float(v), ">": self.POWER > float(v)}[n.op]
        if k == "is_ai":
            return (scope != "GER") == (v == "yes")
        if k == "has_war_with":
            return frozenset((scope, v)) in self.wars
        if k == "has_guaranteed":
            return (scope, v) in self.guarantees
        if k == "country_exists":
            return True
        if k == "has_active_mission":
            return v in self.missions
        if k == "has_idea":
            return v in self.ideas
        if k == "has_dynamic_modifier":
            return (scope, get(n, "modifier")) in self.dynamic
        if k == "has_game_rule":
            return get(n, "option") == "MISSED"  # these games start on the plot line
        if k == "has_start_date":
            return {">": S38 > date(v), "<": S38 < date(v)}[n.op]
        if k in self.triggers:
            return self.true(kids(self.triggers[k]), scope) == (v == "yes")
        if re.fullmatch(r"[A-Z]{3}|\d+", k):
            return self.true(v, k)
        raise AssertionError(f"trigger {k} is not known to the test")

    # -- effects
    def run(self, nodes, scope="GER"):
        done = False
        for n in nodes:
            k, v = n.key, n.value
            if k in ("if", "else_if", "else"):
                if k == "if":
                    done = False
                if not done and (k == "else" or self.true(body(n, "limit"), scope)):
                    done = True
                    self.run([c for c in v if c.key != "limit"], scope)
                    done = True
                continue
            self.effect(n, k, v, scope)

    def effect(self, n: Node, k: str, v, scope: str):
        if k in self.effects:
            what = self.effects[k]
            what(self) if callable(what) else self.run(kids(what), scope)
        elif k == "hidden_effect":
            self.run(v, scope)
        elif k == "random_list":
            arms = [c for c in v if c.key != "seed"]
            weights = [self.number(c.key.removeprefix("temp_var:")) for c in arms]
            assert min(weights) >= 0 and sum(weights) > 0, weights
            self.run(kids(arms[self.roll(weights)]), scope)
        elif k == "country_event":
            self.book(get(n, "id"), int(get(n, "hours") or 0))
        elif k == "set_global_flag":
            self.globals.add(v)
        elif k == "set_country_flag":
            self.flags.setdefault(scope, set()).add(get(n, "flag") if isinstance(v, list) else v)
        elif k == "clr_country_flag":
            self.flags.setdefault(scope, set()).discard(v)
        elif re.fullmatch("(set|add_to|subtract_from|multiply|clamp)_(temp_)?variable", k):
            store = self.temp if "temp" in k else self.vars
            if k.startswith("clamp"):
                name = get(n, "var")
                store[name] = min(max(store.get(name, 0), self.number(get(n, "min"))), self.number(get(n, "max")))
                return
            (c,) = v
            old, new = store.get(c.key, 0), self.number(c.value)
            store[c.key] = {"s": new, "a": old + new, "m": old * new}[k[0]] if not k.startswith("sub") else old - new
        elif k == "activate_mission":
            assert v not in self.missions, f"{v} is running already"
            self.missions[v] = self.hour
            self.note("mission on", v)
        elif k == "remove_mission":
            del self.missions[v]
            self.note("mission off", v)
        elif k == "add_dynamic_modifier":
            self.dynamic.add((scope, get(n, "modifier")))
        elif k == "remove_dynamic_modifier":
            self.dynamic.remove((scope, get(n, "modifier")))
        elif k == "add_timed_idea":
            self.ideas.add(get(n, "idea"))
        elif k == "add_ideas":
            self.ideas.add(v)
        elif k == "remove_ideas":
            self.ideas.remove(v)
        elif k == "diplomatic_relation":
            assert (get(n, "relation"), get(n, "active")) == ("guarantee", "no")
            self.guarantees.remove((scope, get(n, "country")))
        elif k == "declare_war_on":
            target = get(n, "target")
            self.note("war", (scope, target, frozenset(self.guarantees)))
            self.wars.add(frozenset((scope, target)))
            self.rules[target, "can_join_factions"] = "yes"  # 00_on_actions.txt, democratic victim
        elif k == "set_rule":
            for c in v:
                self.rules[scope, c.key] = c.value
        elif re.fullmatch(r"[A-Z]{3}|\d+", k):
            self.run(v, k)
        elif k not in self.FOREIGN:
            raise AssertionError(f"effect {k} is not known to the test")

    # -- time. A delay booked inside an immediate block comes one hour early (probe of 22 December).
    def book(self, event_id: str, hours: int):
        self.booked += 1
        due = self.hour + (max(hours - 1, 0) if self.now else hours)
        if hours == 0:
            self.fire(event_id)
        else:
            self.queue.append((due, self.booked, event_id, "GER"))

    def fire(self, event_id: str):
        node = self.events.get(event_id)
        if node is None:
            self.note("shown", event_id)
            if self.window:
                self.window(self, event_id)
            return
        if not self.true(body(node, "trigger")):
            return
        before, self.now, self.temp = self.now, True, {}
        self.note("ran", event_id)
        self.run(body(node, "immediate"))
        self.now = before

    def pass_hours(self, until: int, each_hour=lambda world: None):
        each_hour(self)
        while self.hour < until:
            self.hour += 1
            while True:
                due = sorted(q for q in self.queue if q[0] <= self.hour)
                if not due:
                    break
                self.queue.remove(due[0])
                self.fire(due[0][2])
            each_hour(self)

    def take(self, name: str):
        """The player presses a decision, if the game would let him."""
        node = find_decision(name)
        ok = (self.true(body(node, "visible")) and self.true(body(node, "available"))
              and self.true(body(node, "custom_cost_trigger")))
        if ok:
            self.run(body(node, "complete_effect"))
        return ok


def date(text: str) -> tuple[int, ...]:
    return tuple(int(x) for x in text.split("."))


def find_decision(name: str) -> Node:
    return next(d for d in kids(named(MISSIONS)["DHGE_s38_board_cat"]) if d.key == name)


# ------------------------------------------------------------------------------ the windows, as the queue rules say

IDS = {5: "5", 6: "105", 12: "111", 13: "15", 14: "16", 15: "116", 16: "18", 17: "17", 18: "19", 19: "20", 20: "21",
       21: "23", 22: "71", 23: "27", 24: "72", 25: "24"}


class Night:
    """The windows of the night for one player. wait(index, hour) = hours he leaves the window open, None = for ever."""

    def __init__(self, wait, outcome="alive", halt="halt", column=False, goring=False, roll=None):
        self.wait, self.outcome, self.halt = wait, outcome, halt
        self.column, self.goring = column, goring
        self.opened: list[tuple[int, int]] = []
        self.click_at: dict[int, int] = {}
        self.world = World({
            P + "advance_effect": self.advance,
            P + "night_defaults_effect": self.night_defaults,
            P + "dawn_defaults_effect": self.dawn_defaults,
            P + "compute_halt_effect": self.compute_halt,
            P + "coup_settle_effect": self.settle,
            P + "abort_effect": self.abort,
            P + "count_receipts_effect": lambda w: w.note("counted", w.var("open")),
            P + "refresh_effect": lambda w: None,
        }, roll=roll)
        # The start effect of the mod books the clock; its other lines are variables.
        start = named(EFFECTS / "DHGE_s38_state_effects.txt")[P + "init_effect"]
        self.world.run(kids(start))

    # one method per foreign effect
    def skipped(self, w, index) -> bool:
        flag = lambda name: P + name in w.flags.get("GER", ())
        return {10: not self.column, 12: True, 16: self.goring, 22: True, 23: self.outcome != "escaped",
                24: not flag("halt_partial")}.get(index, False)

    def advance(self, w):
        while w.var("open") == 0 and w.var("at") < w.var("due"):
            index = int(w.var("at")) + 1
            if self.skipped(w, index):
                w.vars[P + "at"] = index
                continue
            w.vars[P + "open"] = index
            self.opened.append((w.hour, index))
            if index == 11:
                self.roll_four(w)
            wait = self.wait(index, w.hour)
            if wait is not None:
                self.click_at[index] = w.hour + wait
            w.note("window", index)

    def roll_four(self, w):
        w.flags.setdefault("GER", set()).add(P + "outcome_" + self.outcome)
        if self.outcome != "abort":
            early = 1 if w.now else 0  # +2 and +4 hours whoever opens it
            w.book("DHGE_s38_ger.904", 2 + early)
            w.book("DHGE_s38_ger.905", 4 + early)

    def close(self, w, index):
        w.vars[P + "at"], w.vars[P + "open"] = index, 0

    def click(self, w, index):
        self.click_at.pop(index)
        if w.var("open") != index:
            return  # "too late"
        self.close(w, index)
        if index == 1:
            w.globals.add(P + "call_missed")
        if index == 11 and self.outcome == "abort":
            self.abort(w)
        elif index == 11:
            w.book("DHGE_s38_ger.901", 0)
        elif index == 14:
            w.run([Node(P + "start_m2_effect", "=", "yes", 0, 0, 0, 0, 0)])
        self.advance(w)

    def night_defaults(self, w):
        w.note("night defaults", w.var("at"))
        self.close(w, 10)

    def dawn_defaults(self, w):
        w.note("dawn defaults", w.var("at"))
        if w.var("at") < 17:
            self.close(w, 17)

    def compute_halt(self, w):
        assert P + "coup_succeeded" in w.globals, "the halt is computed before the coup is settled"
        w.flags["GER"].add(P + "halt_" + self.halt)
        w.note("halt computed")

    def settle(self, w):
        if P + "coup_succeeded" in w.globals:
            return
        w.globals.add(P + "coup_succeeded")
        w.note("settled")
        w.run([Node(P + "start_m1_effect", "=", "yes", 0, 0, 0, 0, 0)])

    def abort(self, w):
        w.globals.add(P + "plot_aborted")
        w.vars.update({P + "due": 99, P + "at": 99, P + "open": 0})
        w.note("aborted")

    def play(self, until=OCT[6] + 30, each_hour=lambda world: None):
        def hour(w):
            while any(at <= w.hour for at in self.click_at.values()):
                self.click(w, min(i for i, at in self.click_at.items() if at <= w.hour))
            each_hour(w)
        self.world.pass_hours(until, hour)
        return self.world


def never(_index, _hour):
    return None


def at_once(_index, _hour):
    return 0


class TestClock(unittest.TestCase):
    def test_every_hour_of_the_contract_is_booked_once(self):
        w = Night(never).world
        got = {q[2].rpartition(".")[2]: q[0] for q in w.queue if not q[2].endswith(".901")}
        self.assertEqual(got, {
            "900": 3, "902": 18, "903": 20, "909": 28, "906": 33, "907": 35, "908": 40, "917": 45, "919": 46, "920": 49,
            "921": 76, "922": 100, "923": 124, "924": 148, "925": 172, "926": 196, "910": 209})
        self.assertTrue(set(q[2] for q in w.queue) <= set(w.events))

    def test_player_who_clicks_nothing(self):
        n = Night(never)
        w = n.play()
        # .2 opens at 11:00, the four o'clock window at the noon deadline, .19 at 6:00; he still answers none of them.
        self.assertEqual(n.opened, [(0, 1), (3, 2), (DEADLINE_NIGHT, 11), (BORDER_HOUR, 18)])
        self.assertIn(P + "call_missed", w.globals)
        self.assertEqual([h for h, _ in w.happened("night defaults")], [DEADLINE_NIGHT])
        self.assertEqual([h for h, _ in w.happened("settled")], [DAWN])
        order = [x for _h, x, _v in w.history if x in ("dawn defaults", "settled", "halt computed")]
        self.assertEqual(order, ["dawn defaults", "settled", "halt computed"])
        self.assertEqual([h for h, _ in w.happened("counted")], [OCT[6]])
        self.assertEqual(w.var("due"), 25)
        self.assertEqual(w.missions, {})

    def test_player_who_clicks_everything_at_once(self):
        n = Night(at_once, column=True)
        w = n.play()
        self.assertEqual(n.opened, [(0, i) for i in range(1, 10)] + [
            (18, 10), (20, 11), (22, 13), (24, 14), (33, 15), (35, 16), (40, 17), (46, 18), (49, 19),
            (OCT[1], 20), (OCT[2], 21), (OCT[5] + 24, 25)])
        self.assertEqual(w.happened("night defaults"), [])
        self.assertEqual([h for h, _ in w.happened("settled")], [20])

    def test_partial_stop_and_escape_open_their_own_windows(self):
        opened = Night(at_once, "escaped", "partial")
        opened.play()
        self.assertIn((OCT[4], 23), opened.opened)
        self.assertIn((OCT[5], 24), opened.opened)

    def test_late_four_oclock_window(self):
        # He leaves .8 open until 10:00 in the morning, six hours after the tick, then answers at once.
        n = Night(lambda i, h: 26 - h if i == 9 else 0)
        n.play()
        self.assertEqual([x for x in n.opened if 11 <= x[1] <= 18],
                         [(26, 11), (28, 13), (30, 14), (33, 15), (35, 16), (40, 17), (46, 18)])

    def test_four_oclock_opened_by_the_deadline_and_answered_in_the_evening(self):
        n = Night(lambda i, h: None if i == 9 else 11 if i == 11 else 0)
        n.play()
        # 28 + 11 = 39: everything due by then follows in one go, in order.
        self.assertEqual([x for x in n.opened if x[1] >= 11][:7],
                         [(28, 11), (39, 13), (39, 14), (39, 15), (39, 16), (40, 17), (46, 18)])

    def test_night_deadline_leaves_an_open_four_oclock_window_alone(self):
        for at_eleven in (lambda i, h: None if i == 11 else 0, at_once):
            w = Night(at_eleven).play()
            self.assertEqual(w.happened("night defaults"), [])

    def test_due_never_falls(self):
        for wait in (never, at_once, lambda i, h: 5):
            seen = []
            Night(wait).play(each_hour=lambda w: seen.append(w.var("due")))
            self.assertEqual(seen, sorted(seen))

    def test_receipts_are_counted_before_the_last_window(self):
        w = Night(at_once).play()
        order = [(x, v) for h, x, v in w.history if h == OCT[6] and x in ("counted", "window")]
        self.assertEqual(order, [("counted", 0), ("window", 25)])

    def test_calm_days_are_seen_and_the_count_is_none(self):
        """The refresh fires the super event when the queue is idle; no window may open in that hour."""
        n = Night(at_once)
        w = n.world

        def refresh(w):
            if w.var("open") == 0 and w.var("at") == w.var("due"):
                w.note("calm")
        w.effects[P + "refresh_effect"] = refresh
        w.effects[P + "count_receipts_effect"] = lambda w: (w.note("counted", w.var("due")), refresh(w))
        n.play()
        calm = {h for h, _v in w.happened("calm")}
        self.assertLessEqual({OCT[4], OCT[5]}, calm)
        self.assertNotIn(OCT[6], calm)
        self.assertEqual(w.happened("counted"), [(OCT[6], 25)])
        self.assertEqual([x for x in n.opened if x[0] == OCT[6]], [(OCT[6], 25)])

    def test_every_tick_redraws_the_board(self):
        for due in (24, 5):  # raised or not: a skipped window changes the board too
            w = World({P + "advance_effect": lambda w: None})
            w.vars, w.temp = {P + "due": 23, P + "dirty": 7}, {P + "due_new": due}
            w.run(kids(w.effects[P + "raise_due_effect"]))
            self.assertEqual((w.var("due"), w.var("dirty")), (max(due, 23), 8))

    def test_agenda_is_filled_up_and_not_added(self):
        for left, after in ((0, 2), (1, 2), (2, 2)):
            n = Night(at_once)
            n.play(NINE - 1)
            self.assertEqual(n.world.var("agenda"), 0)
            n.play(NINE)
            self.assertEqual(n.world.var("agenda"), 2)
            n.world.vars[P + "agenda"] = left
            n.play(OCT[3])
            self.assertEqual(n.world.var("agenda"), after)


class TestBorder(unittest.TestCase):
    PLAYERS = {"nothing": never, "everything": at_once, "late": lambda i, h: 26 - h if i == 9 else 0}

    def wars(self, w):
        return [(h, v[:2]) for h, v in w.happened("war")]

    def test_war_is_declared_once_and_only_for_war_and_abort(self):
        for player, wait in self.PLAYERS.items():
            for outcome in ("alive", "killed", "escaped"):
                for halt in ("halt", "partial", "war"):
                    with self.subTest(player=player, outcome=outcome, halt=halt):
                        n = Night(wait, outcome, halt)
                        w = n.play()
                        w.run([Node(P + "border_effect", "=", "yes", 0, 0, 0, 0, 0)])
                        self.assertEqual(self.wars(w), [(BORDER_HOUR, ("GER", "CZE"))] if halt == "war" else [])
                        self.assertEqual(P + "cze_war" in w.globals, halt == "war")
                        self.assertEqual(w.happened("shown"), [])

    def test_abort_has_the_war_and_then_its_last_page(self):
        for player, wait in {**self.PLAYERS, "leaves .14 open": lambda i, h: None if i == 11 else 0}.items():
            with self.subTest(player=player):
                n = Night(wait, "abort")
                w = n.play()
                self.assertEqual(self.wars(w), [(BORDER_HOUR, ("GER", "CZE"))])
                self.assertEqual(w.happened("shown"), [(BORDER_HOUR, "DHGE_s38_ger.90")])
                kinds = [x for h, x, _v in w.history if h == BORDER_HOUR and x in ("war", "shown")]
                self.assertEqual(kinds, ["war", "shown"])
                self.assertEqual(len(w.happened("aborted")), 1)
                self.assertEqual(max(i for _h, i in n.opened), 11)
                self.assertEqual((w.happened("settled"), w.happened("mission on"), w.happened("counted")), ([], [], []))

    def test_guarantors_are_out_before_the_declaration_and_remembered(self):
        w = Night(never, halt="war")
        w.world.guarantees.discard(("YUG", "CZE"))
        w = w.play()
        ((_hour, (_a, _b, left)),) = w.happened("war")
        self.assertEqual(left, {("FRA", "POL"), ("ROM", "YUG")})
        owing = {tag for tag, flags in w.flags.items() if P + "cze_obligation" in flags}
        self.assertEqual(owing, {"FRA", "ROM"})

    def test_faction_door_is_shut_two_hours_later(self):
        n = Night(never, halt="war")
        n.play(BORDER_HOUR + 1)
        self.assertEqual(n.world.rules["CZE", "can_join_factions"], "yes")
        n.play(BORDER_HOUR + 2)
        self.assertEqual(n.world.rules["CZE", "can_join_factions"], "no")

    def test_declaration_names_the_four_states(self):
        node = next(n for n in walk(named(BORDER)[P + "start_cze_war_effect"]) if n.key == "declare_war_on")
        self.assertEqual(get(node, "type"), "take_state_focus")
        self.assertEqual([c.value or c.key for c in body(node, "generator")], ["69", "74", "1105", "1406"])


class TestRegiment(unittest.TestCase):
    MODIFIER = ("69", P + "regiment_over_border")
    IDEA = P + "regiment_over_border_idea"

    def over(self, roll=None, outcome="alive") -> Night:
        n = Night(at_once, outcome, "partial", roll=roll)
        n.play(BORDER_HOUR)
        return n

    def out(self, w) -> tuple:
        return (P + "regiment_out" in w.flags["GER"], self.MODIFIER in w.dynamic, self.IDEA in w.ideas,
                P + "m_call_back" in w.missions)

    def back(self, w) -> bool:
        return P + "regiment_back" in w.flags["GER"]

    def test_state_after_the_partial_stop(self):
        self.assertEqual(self.out(self.over().world), (True,) * 4)
        for halt in ("halt", "war"):
            n = Night(at_once, halt=halt)
            self.assertEqual(self.out(n.play(BORDER_HOUR)), (False,) * 4)

    def test_nobody_does_anything(self):
        n = self.over()
        n.play(OCT[5] - 1)
        self.assertEqual(self.out(n.world), (True,) * 4)
        n.play(OCT[5])
        self.assertFalse(self.back(n.world))
        self.assertNotIn(P + "m_call_back", n.world.missions)
        n.world.vars[P + "r4"] = 2
        n.play()
        self.assertFalse(self.back(n.world), "the 10th Army obeyed after the matter was settled")

    def test_tenth_army_obeys(self):
        n = self.over()
        n.world.vars[P + "r4"] = 2
        self.assertTrue(self.back(n.play(NINE)))
        self.assertEqual(self.out(n.world), (False,) * 4)
        n = self.over()
        n.play(OCT[2] + 3)
        n.world.vars[P + "r4"] = 2
        self.assertTrue(self.back(n.play(OCT[3])))

    def test_two_calls(self):
        n = self.over()
        n.world.vars[P + "calls"] = 1
        self.assertFalse(n.world.take(P + "d_two_calls"))
        n.world.vars[P + "calls"] = 3
        self.assertTrue(n.world.take(P + "d_two_calls"))
        self.assertEqual((n.world.var("calls"), self.back(n.world), self.out(n.world)), (1, True, (False,) * 4))
        self.assertFalse(n.world.take(P + "d_two_calls"))

    def test_officer(self):
        for index, found in ((0, True), (1, False)):
            with self.subTest(found=found):
                weights = []
                n = self.over(lambda w: (weights.append(w), index)[1])
                self.assertFalse(n.world.take(P + "d_officer_regiment"), "no agenda point before 9:00")
                n.play(NINE)
                self.assertTrue(n.world.take(P + "d_officer_regiment"))
                self.assertEqual(n.world.var("agenda"), 1)
                self.assertFalse(n.world.take(P + "d_officer_regiment"), "sent twice")
                n.play(NINE + 23)
                self.assertFalse(self.back(n.world))
                self.assertEqual(n.world.var("note"), 0)
                n.play(NINE + 24)
                self.assertEqual((n.world.var("note"), n.world.var("note_at")), (12 if found else 13, n.world.var("at")))
                self.assertEqual((weights, self.back(n.world)), ([[70, 30]], found))
                self.assertFalse(n.world.take(P + "d_officer_regiment"), "only one officer in a game")
                n.world.vars[P + "calls"] = 2
                self.assertEqual(n.world.take(P + "d_two_calls"), not found)

    def test_officer_overtaken_by_the_telephone(self):
        n = self.over(lambda w: self.fail("nothing left to decide"))
        n.play(NINE)
        n.world.take(P + "d_officer_regiment")
        n.world.vars[P + "calls"] = 2
        n.world.take(P + "d_two_calls")
        self.assertTrue(self.back(n.play(NINE + 30)))

    def test_last_officer_answers_before_the_settlement(self):
        n = self.over()
        n.play(OCT[4] - 1)
        self.assertTrue(n.world.take(P + "d_officer_regiment"))
        self.assertTrue(self.back(n.play(OCT[5])))
        n = self.over()
        n.play(OCT[4])
        self.assertFalse(n.world.take(P + "d_officer_regiment"))


class TestMissions(unittest.TestCase):
    def lives(self, *args) -> dict[str, tuple[int, int | None]]:
        w = Night(*args).play()
        on, off = ({v: h for h, v in w.happened(x)} for x in ("mission on", "mission off"))
        self.assertEqual(len(w.happened("mission on")), len(on))
        return {k.removeprefix(P + "m_"): (h, off.get(k)) for k, h in on.items()}

    def test_when_each_mission_runs(self):
        self.assertEqual(self.lives(at_once, "alive", "halt"), {"halt_order": (20, DAWN), "nine_receipts": (24, OCT[6])})
        self.assertEqual(self.lives(at_once, "escaped", "war"), {
            "halt_order": (20, DAWN), "ceasefire": (BORDER_HOUR, None), "nine_receipts": (24, OCT[6])})
        self.assertEqual(self.lives(at_once, "alive", "partial"), {
            "halt_order": (20, DAWN), "call_back": (BORDER_HOUR, OCT[5]), "nine_receipts": (24, OCT[6])})
        self.assertEqual(self.lives(never, "alive", "halt")["nine_receipts"], (DAWN, OCT[6]))

    def test_no_mission_runs_out_before_the_clock_takes_it_away(self):
        def end(name, start):  # N days and 23 hours, probe of 22 December
            return start + int(get(find_decision(P + "m_" + name), "days_mission_timeout")) * 24 + 23
        for name, start, stop in (("halt_order", 20, DAWN), ("call_back", BORDER_HOUR, OCT[5]), ("nine_receipts", 24, OCT[6])):
            self.assertGreater(end(name, start), stop, name)
        self.assertEqual((end("ceasefire", BORDER_HOUR) + 8) // 24, 23, "21 October, day 23 after 28 September")

    def test_missions_only_display(self):
        for node in kids(named(MISSIONS)["DHGE_s38_board_cat"]):
            if get(node, "days_mission_timeout"):
                w = World({})
                for escaped in (False, True):
                    if escaped:
                        w.flags["GER"] = {P + "outcome_escaped"}
                    self.assertFalse(w.true(body(node, "available")), node.key)
                    self.assertFalse(w.true(body(node, "activation")), node.key)
                self.assertFalse({"complete_effect", "timeout_effect"} & {c.key for c in kids(node)}, node.key)

    def test_free_hitler_changes_the_text_of_the_first_mission(self):
        w = World({})
        shown = lambda: [get(kids(n)[1], "tooltip") for n in body(find_decision(P + "m_halt_order"), "available")
                         if w.true(body(n, "limit"))]
        self.assertEqual(shown(), [P + "m_halt_order_tt"])
        w.flags["GER"] = {P + "outcome_escaped"}
        self.assertEqual(shown(), [P + "m_halt_order_free_tt"])


class TestStrategy(unittest.TestCase):
    def test_brake_holds_for_this_war_only(self):
        ((_name, node),) = named(STRATEGY).items()
        w = World({})
        on = lambda: w.true(body(node, "enable"), "FRA")
        self.assertFalse(on())
        w.wars.add(frozenset(("GER", "CZE")))
        self.assertFalse(on(), "a war outside the plot")
        w.globals.add(P + "cze_war")
        self.assertTrue(on())
        w.flags["FRA"] = {P + "cabinet_decided"}
        self.assertFalse(on())
        w.flags.clear()
        w.wars.clear()
        self.assertFalse(on(), "still on after the peace")
        self.assertEqual(get(node, "abort_when_not_enabled"), "yes")
        self.assertTrue({"FRA", "ENG", "SOV", "ROM", "YUG"} <= {t.value for t in walk(node) if t.key == "original_tag"})


class TestOldHooks(unittest.TestCase):
    """The old Czech endings: shut on the plot line, open after an abort, untouched everywhere else."""

    HOOKS = OA + "00_on_actions.txt"
    GOLD = OA + "DHGE_v320_on_actions.txt"
    NAMES = [(HOOKS, "Fall Gruen", "activate_decision", "GER_Fall_Grun", {"tag": "GER"}, "CZE"),
             (HOOKS, "capitulation", "country_event", "GER_Czechoslovakia.8", {"tag": "CZE"}, "GER"),
             (GOLD, "gold", "id", "DHGE_v320_ev.1", {"tag": "CZE"}, "GER"),
             (GOLD, "gold of Poland", "id", "DHGE_v320_ev.1", {"tag": "POL"}, "GER")]

    def fires(self, rel, key, value, scope, other, flags) -> bool:
        """Is the effect reached when these two countries meet in the hook, with a fascist Germany?"""
        w = World({})
        w.globals |= {P + f for f in flags}
        real = w.test

        def test(n, here):
            if n.key == "FROM":
                return w.true(n.value, other if here == scope else scope)
            if n.key == "has_government":
                return n.value == "fascist" if here == "GER" else n.value == "democratic"
            return real(n, here)

        w.test = test
        found = []
        for branch in walk(parsed(MOD / "common/on_actions" / rel.rpartition("/")[2])):
            if branch.key == "if" and any(c.key == key and c.value == value for c in walk(branch, skip=("if",))):
                found.append(w.true(body(branch, "limit"), scope))
        self.assertTrue(found, value)
        return any(found)

    def test_hooks(self):
        cases = {"AI Germany or before the line is chosen": ((), True),
                 "plot": (("call_missed",), False),
                 "coup": (("call_missed", "coup_succeeded"), False),
                 "abort": (("call_missed", "plot_aborted"), True)}
        for rel, name, key, value, scope, other in self.NAMES:
            for case, (flags, expected) in cases.items():
                with self.subTest(hook=name, case=case):
                    self.assertEqual(self.fires(rel, key, value, scope["tag"], other, flags), expected)

    def test_gold_of_another_victor_is_not_touched(self):
        self.assertTrue(self.fires(self.GOLD, "id", "DHGE_v320_ev.1", "CZE", "HUN", ("call_missed", "coup_succeeded")))

    @unittest.skipUnless(BASE.is_dir(), "the released v6.4.0 tree is not on this machine")
    def test_other_starts_read_what_they_had(self):
        for start in OLD_STARTS:
            for rel in (self.HOOKS, self.GOLD):
                with self.subTest(start=start, file=rel):
                    self.assertEqual(fold(MOD, rel, start), fold(BASE, rel, start))


# ------------------------------------------------------------------------------ the same clock with the real windows

ORDER = ["1", "2", "3", "4", "5", "105", "6", "7", "8", "9", "11 12 13 14", "111", "15", "16", "116", "18", "17", "19", "20",
         "21 57 22", "23", "71", "25 26 27", "72", "24"]
INDEX = {f"DHGE_s38_ger.{e}": i for i, group in enumerate(ORDER, 1) for e in group.split()}
WINDOWS = {k: v for name in ("night", "week", "autumn") for k, v in events(MOD / f"events/DHGE_s38_ger_{name}.txt").items()}


class Game(World):
    """All scripts of the plot together. delay(rng, index, hour) = hours until the click, None = he never clicks."""

    def __init__(self, seed: int, delay):
        self.rng, self.delay = random.Random(seed), delay
        real = {}
        for name in ("night", "week", "state", "board"):
            real |= named(EFFECTS / f"DHGE_s38_{name}_effects.txt")
        for name in ("dismiss_nazis", "new_government", "opponents", "hitler_dead", "super_event", "debt", "debt_return",
                     "table_advance"):
            real[P + name + "_effect"] = lambda w: None  # government, party, debt and the table: not this test
        super().__init__(real, roll=lambda weights: self.rng.choices(range(len(weights)), weights)[0])
        self.waiting: list[tuple[int, bool, str]] = []  # hour of the answer, answered by the time-out, event
        self.shown: list[tuple[int, str]] = []
        self.window = lambda _w, event_id: self.show(event_id)
        self.run([Node(P + "init_effect", "=", "yes", 0, 0, 0, 0, 0)])

    def show(self, event_id):
        self.shown.append((self.hour, event_id))
        delay = self.delay(self.rng, INDEX.get(event_id, 99), self.hour)
        self.waiting.append((self.hour + 48, True, event_id) if delay is None or delay > 47
                            else (self.hour + delay, False, event_id))

    def state(self):
        return (dict(self.vars), {k: set(v) for k, v in self.flags.items()}, set(self.globals), list(self.queue), len(self.shown))

    def answer(self, timed_out: bool, event_id: str):
        options = [n for n in kids(WINDOWS[event_id]) if n.key == "option" and self.true(body(n, "trigger"))]
        assert options, f"{event_id} has no button"
        stale = event_id in INDEX and self.var("open") != INDEX[event_id]
        before = self.state()
        self.now, self.temp = False, {}
        # The time-out takes the first button the game allows.
        self.run([c for c in kids(options[0] if timed_out else self.rng.choice(options))
                  if c.key not in ("name", "trigger", "ai_chance")])
        if stale:
            assert self.state() == before, f"{event_id} changed something after its deadline"

    def play(self, until=OCT[6] + 60):
        dues = []

        def hour(_w):
            while ready := [x for x in self.waiting if x[0] <= self.hour]:
                self.waiting.remove(ready[0])
                self.answer(*ready[0][1:])
            dues.append(self.var("due"))
        self.pass_hours(until, hour)
        assert dues == sorted(dues)
        return self


class TestWholeNight(unittest.TestCase):
    PLAYERS = {
        "clicks nothing": lambda rng, index, hour: None,
        "clicks everything at once": lambda rng, index, hour: 0,
        "opens four o'clock late": lambda rng, index, hour: max(26 - hour, 0) if index == 9 else 0,
        "leaves four o'clock open until noon": lambda rng, index, hour: 9 if index == 11 else 0,
        "answers when he likes": lambda rng, index, hour: rng.choice([0, 0, 1, 3, 9, 20, None]),
    }

    def games(self):
        for player, delay in self.PLAYERS.items():
            for seed in range(60):
                with self.subTest(player=player, seed=seed):
                    yield player, Game(seed, delay).play()

    def test_order_border_and_war(self):
        seen = Counter()
        for player, g in self.games():
            has = lambda name: P + name in g.flags["GER"]
            order = [INDEX[e] for _h, e in g.shown if e in INDEX]
            self.assertEqual(order, sorted(set(order)), "a window out of order or shown twice")
            early = {11: 20, 13: 22, 14: 24, 15: 33, 16: 35, 17: 40, 18: BORDER_HOUR, 19: NINE, 20: OCT[1], 21: OCT[2],
                     22: OCT[2], 23: OCT[4], 24: OCT[5], 25: OCT[6]}
            for hour, event in g.shown:
                self.assertGreaterEqual(hour, early.get(INDEX.get(event), 0), event)
            four = next(h for h, e in g.shown if INDEX.get(e) == 11)
            self.assertLessEqual(four, DEADLINE_NIGHT)
            abort = P + "plot_aborted" in g.globals
            result = "abort" if abort else next(x for x in ("halt", "partial", "war") if has("halt_" + x))
            seen[player, result] += 1
            self.assertNotEqual(abort, P + "coup_succeeded" in g.globals)
            wars = [h for h, _v in g.happened("war")]
            self.assertEqual(wars, [BORDER_HOUR] if result in ("abort", "war") else [])
            self.assertEqual([h for h, e in g.shown if e == "DHGE_s38_ger.90"], [BORDER_HOUR] if abort else [])
            if result != "partial":
                self.assertNotIn(24, order)
            if not abort:
                self.assertIn((BORDER_HOUR, "DHGE_s38_ger.19"), g.shown)
                self.assertTrue(has("m2_closed"))
                self.assertEqual(set(g.missions), {P + "m_ceasefire"} if result == "war" else set())
                broadcast = [h for h, e in g.shown if e == "DHGE_s38_ger.15"]
                self.assertTrue(all(h >= four + 2 for h in broadcast))
        for result in ("halt", "partial", "war", "abort"):
            self.assertTrue(any(r == result and n for (_p, r), n in seen.items()), f"never drawn: {result}")

    def test_player_who_clicks_nothing_gets_the_default_night(self):
        for seed in range(30):
            g = Game(seed, self.PLAYERS["clicks nothing"]).play(BORDER_HOUR)
            self.assertEqual([(h, INDEX[e]) for h, e in g.shown], [(0, 1), (3, 2), (28, 11), (46, 18)])
            flags = {f.removeprefix(P) for f in g.flags["GER"]}
            self.assertTrue({"kordt_out", "brau_skip", "order_sent", "word_ss", "b1_radio", "b2_gestapo",
                             "heinz_ignore", "speech_music", "signed_no"} <= flags)
            self.assertFalse({"outcome_abort", "halt_halt"} & flags)
            self.assertEqual("halt_war" in flags, "outcome_escaped" in flags)

    def test_mission_two_runs_from_the_teleprinter_room(self):
        games = [Game(seed, self.PLAYERS["clicks everything at once"]).play() for seed in range(20)]
        lives = {tuple(h for x in ("mission on", "mission off") for h, v in g.happened(x) if v == P + "m_nine_receipts")
                 for g in games if P + "plot_aborted" not in g.globals}
        self.assertEqual(lives, {(24, OCT[6])})


class TestTexts(unittest.TestCase):
    def loc(self, lang) -> dict[str, str]:
        raw = (MOD / f"localisation/{lang}/DHGE_s38_border_l_{lang}.yml").read_bytes()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
        lines = raw.decode("utf-8-sig").splitlines()
        self.assertEqual(lines[0], f"l_{lang}:")
        rows = [re.fullmatch(r' (\w+):0 "([^"]+)"', x) for x in lines[1:]]
        self.assertTrue(all(rows))
        keys = Counter(m[1] for m in rows)
        self.assertEqual(max(keys.values()), 1)
        return {m[1]: m[2] for m in rows}

    def test_both_languages_have_every_key_the_script_asks_for(self):
        need = {P + "regiment_over_border", P + "regiment_over_border_idea", P + "regiment_over_border_idea_desc"}
        for node in kids(named(MISSIONS)["DHGE_s38_board_cat"]):
            need |= {node.key, node.key + "_desc"}
            need |= {n.value for n in walk(node) if n.key in ("tooltip", "custom_effect_tooltip")}
            cost = get(node, "custom_cost_text")
            need |= {cost, cost + "_blocked", cost + "_tooltip"} if cost else set()
        cn, en = self.loc("simp_chinese"), self.loc("english")
        self.assertEqual(set(cn), need)
        self.assertEqual(set(en), need)
        self.assertFalse([k for k, v in en.items() if re.search(r"[\u3000-\u9fff\uff00-\uffef]", v)])
        self.assertFalse([k for k, v in cn.items() if not re.search(r"[\u4e00-\u9fff]", v)])


def walk(tree, skip=()):
    for n in kids(tree) if isinstance(tree, Node) else tree:
        yield n
        if isinstance(n.value, list) and n.key not in skip:
            yield from walk(n, skip)


if __name__ == "__main__":
    unittest.main()
