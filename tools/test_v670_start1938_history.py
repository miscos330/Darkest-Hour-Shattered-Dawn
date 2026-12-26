"""The history line of the 1938 start: Munich, Vienna, Prague, Danzig.

A small interpreter plays the shipped script day by day: the entry, the dated events, the old event chain, the German
decisions and the answers of every country. It is played for an AI Germany and for a player in Berlin, Prague, London,
Warsaw and Paris. Anything the interpreter does not know is an error, so a wrong word cannot pass in silence.

It assumes what only the game can show: an AI answers within the hour, a decision is taken on the first day it can be
taken, and the focus dates are those added up from the costs.
"""

from __future__ import annotations

import datetime as dt
import heapq
import json
import re
import subprocess
import tempfile
import unittest
import unittest.mock
from collections import Counter
from functools import lru_cache
from pathlib import Path

from tools import score_start1938_history
from tools.dhge_start_gate import Fold, parse, unquote
from tools.pdx_parser import parse_text
from tools.test_v650_guards_1938 import ABORT, COUP, DEC, FOC, MOD, REPO, S38, UNSET, definitions, find, fold, line_flags, without_layout

GER, HISTORY, WINDOWS = "events/GER_events.txt", "events/DHGE_s38_history.txt", "events/DHGE_s38_history_windows.txt"
POLAND, NIGHT, CLOCK = "events/DHGE_pol_events.txt", "events/DHGE_s38_ger_night.txt", "events/DHGE_s38_ger_clock.txt"
FLAVOR, EFFECTS = "events/_Misc_Flavor_events.txt", "common/scripted_effects/"
GER_FOCUS, POL_FOCUS = FOC + "GER_focus.txt", FOC + "DHGE_pol_focus.txt"
PLAN = "common/ai_strategy_plans/DHGE_s38_ger_ai_plan.txt"
START = dt.datetime(1938, 9, 28, 8)
ARRIVED, MISSED = "DHGE_s38_call_arrived", "DHGE_s38_call_missed"
HELD = "DHGE_s38_hist_danzig_held"

ENG_FOCUS, FRA_FOCUS, CZE_FOCUS = FOC + "DHGE_eng_focus.txt", FOC + "DHGE_fra_focus.txt", FOC + "DHGE_cze_focus.txt"
MOBILIZED = "DHGE_CZE_spirit_48h_mobilization"  # given to Prague at the start: a million men in the bunkers
EVENT_FILES = (GER, HISTORY, WINDOWS, POLAND, NIGHT, CLOCK, "events/SOV_events.txt", FLAVOR, "events/DHGE_cze_events.txt",
               "events/DHGE_eng_v12_events.txt", "events/DHGE_fra_v12_events.txt")
TRIGGER_FILES = ("DHGE_scenario_triggers.txt", "GER_scripted_triggers.txt", "_General_scripted_triggers.txt", "DHGE_act1_gate_triggers.txt")
EFFECT_FILES = ("DHGE_s38_history_effects.txt", "DHGE_s38_state_effects.txt", "DHGE_s38_debt_effects.txt")
# Old events of the chain that nobody sends but the date.
BY_THEMSELVES = ("AtrocityEvents.12", "DHGE_s38_ger.819")
DECISIONS = ("GER_Demand_Sudetenland", "GER_First_Vienna_Award", "GER_End_of_Czechoslovakia", "GER_Memel", "GER_Danzig_or_War")

SUDETENLAND = ("69", "74", "1105", "1406")
OWNER = dict.fromkeys((*SUDETENLAND, "9", "75", "71", "72", "73", "664", "1106", "1107", "1108", "1383"), "CZE") | {
    "188": "LIT", "798": "POL", "766": "POL", "1175": "POL", "85": "DNZ", "62": "GER", "4": "GER"}
CLAIMS = {("GER", s) for s in (*SUDETENLAND, "188", "798", "766")} | {("POL", "72")}
CORES = {("SLO", s) for s in ("664", "71", "1107", "1108", "1383")} | {("CPU", s) for s in ("73", "1106")} | {
    ("HUN", "664"), ("HUN", "1106"), ("GER", "85")}
RULES = dict.fromkeys(("GER", "ITA", "SPA"), "fascist") | {"SOV": "communist", "DNZ": "fascist", "HUN": "authoritarian",
                                                             "POL": "authoritarian", "LIT": "authoritarian"}
ALIVE = ("GER", "CZE", "POL", "HUN", "ENG", "FRA", "SOV", "ITA", "LIT", "DNZ", "BEL")

# Effects that change nothing this test looks at.
IGNORED = set("""
custom_effect_tooltip effect_tooltip add_opinion_modifier add_political_power add_stability add_war_support add_ideas
add_timed_idea add_ai_strategy diplomatic_relation add_named_threat mark_focus_tree_layout_dirty set_rule
apply_ncns_faction_fix sound_effect play_song load_oob inherit_technology send_equipment_fraction set_technology
add_to_variable subtract_from_variable GER_mefo_bills_level_down add_state_claim add_state_core set_power_balance
DHGE_s38_refresh_effect add_extra_state_shared_building_slots add_building_construction modify_building_resources
set_character_flag remove_country_leader_role add_to_war goto_state add_power_balance_value activate_advisor
deactivate_advisor air_experience army_experience swap_ideas DHGE_crisis_start_5_munich_effect add_tech_bonus
""".split())


@lru_cache(maxsize=None)
def script(rel: str) -> tuple:
    return parse((MOD / rel).read_bytes().decode("utf-8-sig"))


def part(nodes, key: str):
    return next((n.value for n in nodes if n.key == key), None)


def parts(nodes, key: str) -> list:
    return [n.value for n in nodes if n.key == key]


def named(files) -> dict:
    return {n.key: n.value for rel in files for n in script(rel) if isinstance(n.value, tuple)}


@lru_cache(maxsize=None)
def events() -> dict:
    return {part(n.value, "id"): n for rel in EVENT_FILES for n in script(rel) if n.key in ("country_event", "news_event")}


@lru_cache(maxsize=None)
def decisions() -> dict:
    category = part(script(DEC + "GER_decisions.txt"), "GER_Heim_ins_Reich_category")
    return {name: part(category, name) for name in DECISIONS}


@lru_cache(maxsize=None)
def focuses(rel: str) -> dict:
    return {part(f, "id"): f for tree in script(rel) if tree.key == "focus_tree" for f in parts(tree.value, "focus")}


@lru_cache(maxsize=None)
def scripted() -> tuple[dict, dict]:
    return (named("common/scripted_triggers/" + f for f in TRIGGER_FILES), named(EFFECTS + f for f in EFFECT_FILES))


def date(text: str) -> dt.datetime:
    return dt.datetime(*map(int, text.split(".")))


def plan_dates() -> dict[str, tuple[dt.datetime, dt.datetime]]:
    """Start and end of every focus of the AI plan, one after the other; the cost of a focus is its days."""
    order = [n.key for n in part(script(PLAN)[0].value, "ai_national_focuses")]
    tree, day, found = focuses(GER_FOCUS), START, {}
    for name in order[:order.index("GER_Secure_the_North")]:
        end = day + dt.timedelta(days=float(part(tree[name], "cost")))
        found[name] = (day, end)
        day = end
    return found


class Game:
    """One 1938 game. humans: countries with a player. answers: {(tag, event): option}. taken: {decision: day}."""

    ARMY = 600_000  # between the two thresholds of a player's Germany

    def __init__(self, humans=(), answers=None, taken=None, plan=True, historical=True, setup=None, army=ARMY, poland_falls=22):
        self.humans, self.answers, self.taken = set(humans), answers or {}, taken or {}
        self.historical, self.army, self.poland_falls = historical, army, poland_falls
        self.triggers, self.effects = scripted()
        self.now, self.serial, self.queue = START, 0, []
        self.owner, self.alive = dict(OWNER), set(ALIVE)
        self.globals, self.flags, self.vars = set(), Counter(), {}
        self.wars, self.attacks, self.faction, self.subjects = set(), [], {}, {}
        self.fired, self.running, self.done = set(), {}, {}
        self.capitulated, self.leader, self.poland, self.guarantees = set(), {}, None, set()
        self.ideas = {("CZE", MOBILIZED)}  # the only one that is followed
        self.focus = {name: "done" for name in ("GER_Heim_ins_Reich",)}
        self.schedule = plan_dates() if plan and "GER" not in self.humans else {}
        self.moves, self.log, self.choices, self.shown, self.goals, self.teleported = [], [], [], [], [], []
        self.root = "GER"
        if setup:
            setup(self)

    # -- how a game starts

    def line(self):
        """What on_startup does; a player in Berlin answers the first window instead."""
        if "GER" not in self.humans:
            hook = part(part(part(script("common/on_actions/DHGE_zz_s38_history_on_actions.txt"), "on_actions"), "on_startup"), "effect")
            self.run(hook, None)
        return self

    def first_window(self, option: str = ""):
        """option: the answer of a player; without one an AI Germany weighs the answers."""
        self.vars |= {"DHGE_s38_open": 1, "DHGE_s38_due": 1, "DHGE_s38_at": 0}
        self.book("DHGE_s38_ger.919", "GER", hours=46)
        options = parts(events()["DHGE_s38_ger.1"].value, "option")
        if option:
            window = next(o for o in options if part(o, "name") == "DHGE_s38_ger.1." + option)
            self.assert_open(window)
        else:
            window = self.choose("DHGE_s38_ger.1", "GER", [o for o in options if self.true(part(o, "trigger"), "GER")])
        self.run([n for n in window if n.key not in ("name", "trigger", "ai_chance")], "GER")
        return self

    def assert_open(self, option):
        assert self.true(part(option, "trigger"), "GER"), "this answer is not offered"

    def until(self, day: str):
        end = date(day)
        while self.now < end:
            midnight = (self.now + dt.timedelta(days=1)).replace(hour=0)
            while self.queue and self.queue[0][0] <= min(midnight, end):
                self.now, _n, name, tag, sender = heapq.heappop(self.queue)
                self.event(name, tag, sender)
            self.now = midnight
            self.day()
        return self

    def day(self):
        for name, (_begin, end) in list(self.schedule.items()):
            if end <= self.now and name not in self.focus:
                self.complete(name)
        for name in BY_THEMSELVES:
            for tag in sorted(self.alive):
                if name not in self.fired and self.true(part(events()[name].value, "trigger"), tag):
                    self.event(name, tag, tag)
        for name, day in list(self.running.items()):
            if day <= self.now:
                del self.running[name]
                self.run(part(decisions()[name], "remove_effect"), "GER")
        for name, body in decisions().items():
            if name not in self.done and self.can_take(name) and self.wants(name, body):
                self.done[name] = self.now
                self.run(part(body, "complete_effect") or (), "GER")
                self.running[name] = self.now + dt.timedelta(days=int(part(body, "days_remove")))
        # The side that was attacked calls its faction.
        for attacker, target in list(self.attacks):
            for ally in [tag for tag in self.faction if self.together(tag, target) and not self.together(tag, attacker)]:
                self.wars.add(frozenset((attacker, ally)))
        if self.poland and self.now >= self.poland + dt.timedelta(days=self.poland_falls):
            self.capitulated.add("POL")

    def can_take(self, name: str) -> bool:
        body = decisions()[name]
        return self.true(part(body, "visible"), "GER") and self.true(part(body, "available"), "GER")

    def wants(self, name, body) -> bool:
        if "GER" in self.humans:
            return name in self.taken and date(self.taken[name]) <= self.now
        return self.weight(part(body, "ai_will_do"), "GER") > 0

    def complete(self, name: str):
        self.focus[name] = self.now
        if name.startswith(("DHGE_ENG", "DHGE_FRA")):
            tag = name[5:8]
            self.run(part(focuses({"ENG": ENG_FOCUS, "FRA": FRA_FOCUS}[tag])[name], "completion_reward"), tag)
            return
        reward = part(focuses(GER_FOCUS).get(name) or focuses(POL_FOCUS)[name], "completion_reward")
        if name in ("GER_Soviet_Pact", "DHGE_POL_a2_zaolzie_munich_choice"):
            self.run(reward, "POL" if name.startswith("DHGE_POL") else "GER")

    # -- events

    def book(self, name: str, tag: str, sender: str = "", days=0, hours=0):
        self.serial += 1
        heapq.heappush(self.queue, (self.now + dt.timedelta(days=days, hours=hours), self.serial, name, tag, sender))

    def event(self, name: str, tag: str, sender: str):
        node = events()[name]
        body = node.value
        if part(body, "major") == "yes" and tag != "*":
            for other in sorted(self.alive):
                self.play(name, body, other, sender)
            self.fired.add(name)
        else:
            self.play(name, body, tag, sender)

    def play(self, name, body, tag, sender):
        if tag not in self.alive or part(body, "fire_only_once") == "yes" and name in self.fired and part(body, "major") != "yes":
            return
        if not self.true(part(body, "trigger") or (), tag):
            return
        self.fired.add(name)
        self.shown.append((self.now.date(), name, tag))
        root, self.root = self.root, tag
        self.run(part(body, "immediate") or (), tag)
        open_ = [o for o in parts(body, "option") if self.true(part(o, "trigger") or (), tag)]
        if open_:
            chosen = self.choose(name, tag, open_)
            self.run([n for n in chosen if n.key not in ("name", "trigger", "ai_chance")], tag)
        else:
            assert part(body, "hidden") == "yes", f"{name} shows {tag} a window without an answer"
        self.run(part(body, "after") or (), tag)
        self.root = root

    def choose(self, name, tag, options):
        names = [part(o, "name") for o in options]
        if tag in self.humans or (tag, name) in self.answers:
            wanted = self.answers.get((tag, name))
            return options[names.index(f"{name}.{wanted}") if wanted else 0]
        weights = [self.weight(part(o, "ai_chance"), tag) if part(o, "ai_chance") else 1 for o in options]
        self.choices.append((name, tag, dict(zip(names, weights))))
        assert max(weights) > 0, f"{name}: every answer of an AI {tag} weighs nothing"
        return options[weights.index(max(weights))]

    def weight(self, nodes, tag) -> float:
        total = 1.0
        for n in nodes:
            if n.key in ("base", "factor"):
                total = float(n.value)
            elif n.key == "modifier":
                if self.true([c for c in n.value if c.key not in ("add", "factor")], tag):
                    for c in n.value:
                        total = total + float(c.value) if c.key == "add" else total * float(c.value) if c.key == "factor" else total
            else:
                raise AssertionError(f"weight {n.key} is not known to the test")
        return total

    # -- conditions

    def at_war(self, a, b=None) -> bool:
        return any(a in w and (b is None or b in w) for w in self.wars)

    def together(self, a, b) -> bool:
        return a != b and a in self.faction and self.faction[a] == self.faction.get(b)

    def flag(self, tag, name) -> bool:
        return bool(self.flags[tag, name])

    def scope(self, word: str, here):
        return {"ROOT": self.root, "THIS": here}.get(word, word)

    def true(self, nodes, here) -> bool:
        met, chain = True, False
        for n in nodes:
            if n.key == "if":
                chain = self.true(part(n.value, "limit"), here)
                met &= not chain or self.true([c for c in n.value if c.key != "limit"], here)
            elif n.key == "else":
                met &= chain or self.true(n.value, here)
            else:
                met &= self.test(n, here)
        return met

    def test(self, n, here) -> bool:
        key, value = n.key.lower(), unquote(n.value) if isinstance(n.value, str) else n.value
        if key in ("and", "hidden_trigger"):
            return self.true(value, here)
        if key == "custom_trigger_tooltip":
            return self.true([c for c in value if c.key != "tooltip"], here)
        if key in ("or", "not"):
            return any(self.test(c, here) for c in value) == (key == "or")
        if n.key in self.triggers:
            return self.true(self.triggers[n.key], here) == (value == "yes")
        if isinstance(value, tuple) and re.fullmatch(r"[A-Z]{3}|ROOT|\d+|IRQ_Ghazi_I", n.key):
            return self.true(value, self.scope(n.key, here))
        if key == "controller":
            return self.true(value, self.owner[here])
        facts = {
            "always": lambda: True, "exists": lambda: here in self.alive, "is_ai": lambda: here not in self.humans,
            "is_subject": lambda: here in self.subjects, "is_in_faction": lambda: here in self.faction,
            "is_faction_leader": lambda: self.faction.get(here) == here, "has_war": lambda: self.at_war(here),
            "has_capitulated": lambda: here in self.capitulated, "is_historical_focus_on": lambda: self.historical,
            "is_government_in_exile": lambda: False, "has_civil_war": lambda: False}
        if key in facts:
            return facts[key]() == (value == "yes")
        asked = {
            "tag": lambda: here == value, "original_tag": lambda: here == value, "country_exists": lambda: value in self.alive,
            "has_government": lambda: RULES.get(here, "democratic") == value,
            "is_subject_of": lambda: self.subjects.get(here) == value, "is_in_faction_with": lambda: self.together(here, value),
            "is_ally_with": lambda: self.together(here, value), "has_war_with": lambda: self.at_war(here, self.scope(value, here)),
            "owns_state": lambda: self.owner[value] == here, "controls_state": lambda: self.owner[value] == here,
            "is_owned_by": lambda: self.owner[here] == value, "is_controlled_by": lambda: self.owner[here] == value,
            "is_owned_and_controlled_by": lambda: self.owner[here] == value, "is_guaranteed_by": lambda: False,
            "is_core_of": lambda: (value, here) in CORES, "is_claimed_by": lambda: (value, here) in CLAIMS,
            "has_global_flag": lambda: value in self.globals, "has_country_flag": lambda: self.flag(here, value),
            "has_completed_focus": lambda: value in self.focus, "has_decision": lambda: value in self.running,
            "has_idea": lambda: (here, value) in self.ideas, "has_tech": lambda: False, "has_character": lambda: True,
            "has_variable": lambda: value in self.vars, "has_non_aggression_pact_with": lambda: False,
            "has_guaranteed": lambda: (here, value) in self.guarantees, "is_country_leader": lambda: self.leader.get("IRQ") == here}
        if key in asked:
            return asked[key]()
        if key in ("date", "has_start_date"):
            now = self.now if key == "date" else START
            return now > date(value) if n.op == ">" else now < date(value)
        if key == "has_game_rule":
            return False  # nothing was changed before the start
        if key == "has_army_manpower":
            return self.army > float(part(value, "size"))
        if key == "check_variable":
            (c,) = value
            known, wanted = self.vars.get(c.key, 0), float(c.value)
            return {">": known > wanted, "<": known < wanted, "=": known == wanted}[c.op]
        if key == "focus_progress":
            begin, end = self.schedule.get(part(value, "focus"), (dt.datetime.max, dt.datetime.max))
            return begin < self.now < end
        if key == "strength_ratio":
            return next(c.op for c in value if c.key == "ratio") == ">"  # Prague at its strongest
        if key in ("any_neighbor_country", "any_other_country", "is_controlled_by_root_or_ally", "has_power_balance"):
            return key == "is_controlled_by_root_or_ally"
        if key == "surrender_progress":
            return False
        if key == "has_country_leader":
            return self.leader.get(here) == part(value, "character")
        raise AssertionError(f"trigger {n.key} is not known to the test")

    # -- effects

    def give(self, state: str, to: str):
        assert self.owner[state] != to, f"{state} goes to {to} a second time, {self.now:%Y-%m-%d}"
        self.moves.append((self.now.date(), state, self.owner[state], to))
        self.owner[state] = to
        self.alive.add(to)

    def run(self, nodes, here):
        chain = False
        for n in nodes:
            key, value = n.key, unquote(n.value) if isinstance(n.value, str) else n.value
            if key in ("if", "else_if", "else"):
                met = (key != "else_if" or not chain) if key != "else" else not chain
                met = met and (key == "else" or self.true(part(value, "limit"), here))
                chain = met if key == "if" else chain or met
                if met:
                    self.run([c for c in value if c.key != "limit"], here)
            else:
                self.do(key, value, here)

    def do(self, key, value, here):
        if key in IGNORED:
            return
        if key == "hidden_effect":
            self.run(value, here)
        elif re.fullmatch(r"[A-Z]{3}|ROOT|\d+", key):
            to = self.scope(key, here)
            if to in self.alive or to.isdigit() or to in ("SLO", "PBM", "CPU"):
                self.run(value, to)
        elif re.fullmatch(r"(GER|CZE|DHGE)_\w+", key) and isinstance(value, tuple):
            self.run(value, here)  # a character
        elif key in ("country_event", "news_event"):
            name = value if isinstance(value, str) else part(value, "id")
            wait = {k: int(part(value, k) or 0) for k in ("days", "hours")} if isinstance(value, tuple) else {}
            assert name in events(), f"{name} does not exist"
            self.book(name, here, self.root, **wait)
        elif key in ("transfer_state", "transfer_state_to"):
            self.give(*((value, here) if key == "transfer_state" else (here, value)))
        elif key in ("every_owned_state", "every_core_state"):
            mine = [s for s in self.owner if (self.owner[s] == here if key == "every_owned_state" else (here, s) in CORES)]
            for state in mine:
                if self.true(part(value, "limit"), state):
                    self.run([c for c in value if c.key != "limit"], state)
        elif key == "every_other_country":
            pass
        elif key == "annex_country":
            gone = part(value, "target")
            for state in [s for s, o in self.owner.items() if o == gone]:
                self.give(state, here)
            self.alive.discard(gone)
            self.alive.add(here)
        elif key == "declare_war_on":
            target = part(value, "target")
            assert not self.at_war(here, target), f"{here} declares war on {target} a second time"
            self.wars.add(frozenset((here, target)))
            self.attacks.append((here, target))
            self.log.append((self.now.date(), f"WAR {here} {target}"))
            if (here, target) == ("GER", "POL"):
                self.poland = self.now
        elif key == "create_wargoal":
            self.goals.append((here, part(value, "target")))
        elif re.fullmatch(r"(set|clr)_(global|country)_flag", key):
            if "global" in key:
                (self.globals.add if key.startswith("set") else self.globals.discard)(value)
            else:
                self.flags[here, value] = int(key.startswith("set"))
        elif key == "set_variable":
            (c,) = value
            self.vars[c.key] = float(c.value)
        elif key == "create_faction_from_template":
            assert here not in self.faction, f"{here} founds a second faction"
            self.faction[here] = here
        elif key == "add_to_faction":
            assert self.faction.get(here) == here, f"{here} leads no faction and invites {value}"
            self.faction[value] = here
        elif key == "remove_ideas":
            self.ideas.discard((here, value))
        elif key == "give_guarantee":
            self.guarantees.add((here, value))
        elif key == "leave_faction":
            self.faction.pop(here, None)
        elif key == "remove_from_faction":
            self.faction.pop(value, None)
        elif key == "dismantle_faction":
            self.faction = {k: v for k, v in self.faction.items() if v != here}
        elif key == "set_autonomy":
            self.subjects[part(value, "target")] = here
        elif key == "unlock_national_focus":
            self.focus[value] = "done"
        elif key == "complete_national_focus":
            assert value not in self.focus, f"{value} is completed twice"
            self.complete(value)
        elif key == "teleport_armies":
            self.teleported.append((here, part(value, "to_state")))
        elif key == "add_country_leader_role":
            self.leader[here] = part(value, "character")
        elif key == "promote_character":
            self.leader[here] = part(value, "character")
        elif key == "log":
            self.log.append((self.now.date(), value))
        elif value == "yes" and key in self.effects:
            self.run(self.effects[key], here)
        else:
            raise AssertionError(f"effect {key} is not known to the test")

    # -- what happened

    def steps(self, acted=True) -> list[tuple[dt.date, str]]:
        """The DHGE_S38_HIST lines; acted: only those that did something."""
        found = [(day, re.search(r"step=(\w+)", text)[1], "skip=" in text or "wait=" in text)
                 for day, text in self.log if text.startswith("DHGE_S38_HIST")]
        return [(day, step) for day, step, idle in found if not (acted and idle)]

    def day_of(self, step: str) -> dt.date:
        (day,) = [d for d, s in self.steps() if s == step]
        return day

    def war(self, a, b) -> dt.date | None:
        return next((d for d, text in self.log if text == f"WAR {a} {b}"), None)

    def saw(self, tag: str) -> list[str]:
        return [name.rpartition(".")[2] for _day, name, who in self.shown if who == tag and name.startswith("DHGE_s38_ger.")]


D = dt.date


class TestAiGermany(unittest.TestCase):
    """Another country is observed or played, Berlin is the computer. The whole accepted course, once."""

    WINDOW_PRAGUE = (D(1939, 1, 29), D(1939, 4, 29))
    WINDOW_WAR = (D(1939, 7, 18), D(1939, 10, 16))

    def in_window(self, day, window):
        self.assertIsNotNone(day)
        self.assertTrue(window[0] <= day <= window[1], day)

    def common(self, game: Game):
        """True in every game with an AI Germany in which Prague gave in."""
        self.assertEqual({ARRIVED, MISSED} & game.globals, {ARRIVED})
        self.in_window(next(d for d, s, _a, to in game.moves if s == "9" and to == "PBM"), self.WINDOW_PRAGUE)
        self.in_window(game.war("GER", "POL"), self.WINDOW_WAR)
        self.assertNotIn("CZE", game.alive)
        for state in ("72", "664", "1106", *SUDETENLAND):
            self.assertEqual([(a, b) for _d, s, a, b in game.moves if s == state],
                             [("CZE", {"72": "POL", "664": "HUN", "1106": "HUN"}.get(state, "GER"))], state)
        for step in ("munich", "teschen", "vienna", "prague"):
            game.day_of(step)
        self.assertIsNone(game.war("GER", "CZE"))
        self.assertEqual(game.faction.get("FRA"), "ENG")
        self.assertEqual(game.faction.get("POL"), "ENG")

    def test_the_course(self):
        game = Game().line().until("1940.6.1")
        self.common(game)
        self.assertEqual(game.steps()[:3], [(D(1938, 9, 28), s) for s in ("start", "mode", "ger_state")])
        self.assertEqual({s: d for d, s in game.steps()[3:]}, {
            "ultimatum": D(1938, 9, 30), "munich": D(1938, 9, 30), "teschen": D(1938, 10, 1), "benes": D(1938, 10, 5),
            "vienna": D(1938, 11, 2), "hacha": D(1938, 11, 30), "prague": D(1939, 3, 15), "soviet_poland": D(1939, 9, 17)})
        self.assertEqual(game.war("SOV", "POL"), D(1939, 9, 17))
        self.assertIn("Molotov_Ribbentrop_Signed", game.globals)
        self.assertEqual(game.leader["CZE"], "DHGE_CZE_Emil_Hacha")
        self.assertEqual(game.owner["188"], "GER")

    def test_every_answer_of_the_chain_is_certain(self):
        """With or without historical focuses: an AI never has two answers, or none."""
        chain = re.compile(r"GER_(Czechoslovakia|Memel)\.\d+|DHGE_s38_ger\.80[78]")
        for historical in (True, False):
            game = Game(historical=historical).line().until("1940.6.1")
            self.common(game)
            seen = set()
            for name, tag, weights in game.choices:
                if chain.fullmatch(name) and part(events()[name].value, "major") != "yes":
                    seen.add(name)
                    with self.subTest(name, tag=tag, historical=historical):
                        self.assertEqual(sum(w > 0 for w in weights.values()), 1, weights)
            self.assertLessEqual({f"GER_Czechoslovakia.{n}" for n in (1, 2, 6, 10, 13, 15)} | {"GER_Memel.1"}, seen)

    def test_without_the_ai_plan_the_dated_events_carry_it(self):
        """The focuses of GER.txt never come: .824, .825, .826 and .828 do the work."""
        game = Game(plan=False).line().until("1940.6.1")
        self.common(game)
        self.assertEqual([game.day_of(s) for s in ("versailles", "pact", "west")], [D(1939, 7, 20), D(1939, 8, 23), D(1940, 5, 10)])
        self.assertEqual(game.war("SOV", "POL"), D(1939, 9, 17))

    def test_when_the_decision_is_late_or_never_taken(self):
        """.826 asks again until the decision is over, and demands Danzig itself when there is none."""
        def never(game):
            game.done["GER_Danzig_or_War"] = game.now

        def late(game):
            game.done["GER_Danzig_or_War"] = game.now
            game.running["GER_Danzig_or_War"] = dt.datetime(1939, 9, 11)

        for setup, day, waits in ((never, D(1939, 9, 8), 1), (late, D(1939, 9, 12), 1)):
            with self.subTest(setup.__name__):
                game = Game(setup=setup).line().until("1939.12.1")
                self.in_window(game.war("GER", "POL"), self.WINDOW_WAR)
                self.assertEqual(game.war("GER", "POL"), day)
                self.assertEqual(sum("step=danzig wait=" in text for _d, text in game.log), waits)

    def test_the_pact_is_signed_once(self):
        """The talks are still on when .825 comes: it looks again 18 days later and finds the signature."""
        def slow(game):
            begin, end = dt.datetime(1939, 8, 1), dt.datetime(1939, 8, 20)
            game.schedule = {**game.schedule, "GER_Soviet_Pact": (begin, end)}

        game = Game(setup=slow).line().until("1939.12.1")
        self.assertEqual([n for _d, n, tag in game.shown if n == "GER_Molotov_Ribbentrop.4"], ["GER_Molotov_Ribbentrop.4"])
        self.assertEqual([text.split(" date")[0] for _d, text in game.log if "step=pact" in text],
                         ["DHGE_S38_HIST step=pact wait=talks", "DHGE_S38_HIST step=pact skip=done"])

    def test_hungary_cannot_come_to_vienna(self):
        """Then Prague keeps Kosice until March and the end of Czechoslovakia gives it away, once."""
        game = Game(setup=lambda g: g.subjects.update(HUN="ITA")).line().until("1939.12.1")
        self.assertEqual(game.steps(acted=False).count((D(1938, 11, 2), "vienna")), 1)
        self.assertNotIn("vienna", [s for _d, s in game.steps()])
        self.assertEqual([to for _d, s, _a, to in game.moves if s == "664"], ["SLO"])
        self.in_window(game.war("GER", "POL"), self.WINDOW_WAR)

    def test_the_world_reads_each_news_once(self):
        game = Game().line().until("1940.6.1")
        read = Counter(name for _day, name, tag in game.shown if tag == "ITA")
        self.assertEqual({n: read[f"DHGE_s38_ger.{n}"] for n in range(810, 816)}, dict.fromkeys(range(810, 816), 1))
        for old in ("GER_Czechoslovakia.19", "GER_Czechoslovakia.9", "AtrocityEvents.13"):
            self.assertEqual(read[old], 0, old)
        days = [next(d for d, n, _t in game.shown if n == f"DHGE_s38_ger.{i}") for i in (810, 811, 812, 813, 814, 815)]
        self.assertEqual(days, [D(1938, 9, 30), D(1938, 10, 2), D(1938, 10, 10), D(1938, 11, 2), D(1938, 11, 5), D(1938, 11, 10)])

    def test_only_warsaw_gains_by_teschen(self):
        game = Game()
        options = parts(events()["DHGE_s38_ger.811"].value, "option")
        for tag in ALIVE:
            shown = [part(o, "name") for o in options if game.true(part(o, "trigger"), tag)]
            self.assertEqual(shown, ["DHGE_s38_ger.811." + ("b" if tag == "POL" else "a")], tag)

    def test_who_cheers_on_15_march(self):
        """Only Slovakia is free at last; every country finds exactly one answer to the news."""
        def answers(line):
            game = Game(setup=lambda g: g.globals.add(line))
            open_ = {tag: [part(o, "name") for o in parts(events()["GER_Czechoslovakia.18"].value, "option")
                           if game.true(part(o, "trigger"), tag)] for tag in (*ALIVE, "SLO")}
            return {tag: found[0].rpartition(".")[2] if len(found) == 1 else found for tag, found in open_.items()}

        own = {"GER": "a", "HUN": "b", "SLO": "c"}
        self.assertEqual(answers(MISSED), dict.fromkeys(ALIVE, "c") | own)
        self.assertEqual(answers(ARRIVED), {t: "a" if RULES.get(t, "democratic") == "democratic" else "e" for t in ALIVE} | own)

    def test_no_czech_division_stays_in_the_ceded_states(self):
        self.assertEqual(Game().line().until("1938.10.5").teleported, [(s, "9") for s in SUDETENLAND])


class TestPlayers(unittest.TestCase):
    def test_berlin_takes_the_ambassador(self):
        """The windows and the states come by themselves; from March on nothing happens before the player decides."""
        idle = Game(humans=["GER"]).first_window("b").until("1940.6.1")
        self.assertEqual([n for n in idle.saw("GER") if n in ("801", "802", "803")], ["801", "802", "803"])
        self.assertEqual({ARRIVED, MISSED} & idle.globals, {ARRIVED})
        self.assertEqual([s for _d, s in idle.steps()], ["start", "mode", "ger_state", "ultimatum", "munich", "teschen", "benes",
                                                         "vienna", "hacha"])
        self.assertIn("CZE", idle.alive)
        self.assertEqual(idle.wars, set())

    def test_berlin_decides_itself(self):
        taken = {"GER_End_of_Czechoslovakia": "1938.12.1", "GER_Danzig_or_War": "1939.8.1"}
        for army, prague in ((549_999, None), (600_000, D(1939, 1, 15))):
            game = Game(humans=["GER"], taken=taken, army=army).first_window("b").until("1939.6.1")
            with self.subTest(army=army):
                self.assertEqual(next((d for d, s, _a, _b in game.moves if s == "9"), None), prague)
        for army, war in ((750_000, False), (760_000, True)):
            game = Game(humans=["GER"], taken=taken, army=army, setup=lambda g: g.focus.update(GER_End_of_Versailles="done"))
            game.first_window("b").until("1939.10.1")
            with self.subTest(army=army):
                self.assertEqual(game.war("GER", "POL") is not None, war)

    def test_berlin_takes_the_plot(self):
        """No dated event, no step of the line, and the old decision on Prague stays shut."""
        game = Game(humans=["GER"], taken={"GER_End_of_Czechoslovakia": "1939.1.1"}, army=10**6)
        game.effects = game.effects | dict.fromkeys(("DHGE_s38_advance_effect", "DHGE_s38_border_effect", "DHGE_s38_raise_due_effect"), ())
        IGNORED.add("set_temp_variable")
        self.addCleanup(IGNORED.discard, "set_temp_variable")
        game.first_window("a")
        before = dict(game.vars)
        game.run(parse("DHGE_s38_history_start_effect = yes"), "GER")
        self.assertEqual((game.vars, game.log, game.globals), (before, game.log[:1], {MISSED}), "the line is chosen once")
        game.until("1940.6.1")
        self.assertEqual((game.steps(acted=False), game.moves), ([], []))
        self.assertIn("AtrocityEvents.13", {name for _d, name, _t in game.shown}, "Hitler still rules in this test")
        self.assertNotIn("GER_End_of_Czechoslovakia", game.done)

    def test_berlin_is_left_to_the_ai_before_the_first_answer(self):
        """Germany is picked, then `observe`: the clock of the plot has been booked and must stand still."""
        game = Game().first_window().until("1940.6.1")
        (weights,) = [w for name, _tag, w in game.choices if name == "DHGE_s38_ger.1"]
        self.assertGreater(weights["DHGE_s38_ger.1.b"], 1000 * weights["DHGE_s38_ger.1.a"])
        self.assertIn("DHGE_s38_plot_aborted", game.globals)
        self.assertEqual(game.vars["DHGE_s38_due"], 99)
        self.assertNotIn("DHGE_s38_ger.90", {name for _d, name, _t in game.shown})
        self.assertIsNotNone(game.war("GER", "POL"))

    def test_berlin_is_left_to_the_ai_in_april(self):
        """.823 has met a player and will not come again: the decision ends Czechoslovakia, before the war on Poland."""
        game = Game(humans=["GER"]).first_window("b").until("1939.4.1")
        self.assertIn("CZE", game.alive)
        game.humans.clear()
        game.until("1939.12.1")
        self.assertEqual(game.done["GER_End_of_Czechoslovakia"].date(), D(1939, 4, 2))
        self.assertNotIn("CZE", game.alive)
        self.assertIsNotNone(game.war("GER", "POL"))
        self.assertIsNone(game.war("GER", "CZE"))

    def test_the_decision_on_prague_leaves_march_to_the_dated_event(self):
        game = Game().line().until("1940.6.1")
        self.assertNotIn("GER_End_of_Czechoslovakia", game.done)
        refused = Game(humans=["CZE"], answers={("CZE", "GER_Czechoslovakia.13"): "B"}).line().until("1939.12.1")
        self.assertNotIn("GER_End_of_Czechoslovakia", refused.done, "Prague is not asked twice")

    def test_prague_gives_in(self):
        game = Game(humans=["CZE"]).line().until("1940.6.1")
        TestAiGermany().common(game)
        self.assertIn("DHGE_CZE_munich_hour_of_reckoning", game.focus, "the focus would send a second ultimatum")
        self.assertEqual([n for n in game.saw("CZE") if n in ("804", "808", "809", "816", "817")], ["808", "816", "804", "817", "809"])
        self.assertTrue(game.flag("CZE", "DHGE_CZE_munich_ceded"))

    def test_prague_refuses(self):
        game = Game(humans=["CZE"], answers={("CZE", "GER_Czechoslovakia.6"): "B"}).line().until("1939.12.1")
        self.assertEqual(game.goals, [("GER", "CZE")])
        self.assertIn("DHGE_CZE_munich_hour_of_reckoning", game.focus)
        self.assertEqual([m for m in game.moves if m[1] in ("664", "72", *SUDETENLAND)], [], "nothing moves without Munich")
        self.assertEqual([s for _d, s in game.steps() if s in ("munich", "vienna", "prague")], [])
        self.assertIsNotNone(game.war("GER", "POL"))
        self.assert_berlin_wants_war(game)

    def assert_berlin_wants_war(self, game, over="the_sudetenland"):
        """The strategy that turns the war goal of GER_Czechoslovakia.7 or .14 into a war is on, and only then."""
        blocks = {name: part(script("common/ai_strategy/DHGE_s38_ger_sudeten_war.txt"), "DHGE_s38_GER_war_for_" + name)
                  for name in ("the_sudetenland", "prague")}
        strategy = blocks[over]
        self.assertEqual([name for name, body in blocks.items() if game.true(part(body, "enable"), "GER")], [over])
        self.assertIn(("declare_war", "CZE"), {(part(s, "type"), part(s, "id")) for s in parts(strategy, "ai_strategy")})
        for day in ("1939.1.1", "1939.6.1"):
            self.assertFalse(Game().line().until(day).true(part(strategy, "enable"), "GER"), day)
        game.globals.discard(ARRIVED)
        self.assertFalse(game.true(part(strategy, "enable"), "GER"), "only on the history line")
        game.globals.add(ARRIVED)

    def test_prague_keeps_teschen_or_refuses_in_march(self):
        game = Game(humans=["CZE"], answers={("CZE", "DHGE_s38_ger.808"): "b"}).line().until("1939.6.1")
        self.assertEqual(game.owner["72"], "POL", "the end of Czechoslovakia hands it over")
        game = Game(humans=["CZE"], answers={("CZE", "GER_Czechoslovakia.13"): "B"}).line().until("1939.12.1")
        self.assertEqual(game.goals, [("GER", "CZE")])
        self.assertIn("CZE", game.alive)
        self.assert_berlin_wants_war(game, "prague")
        plot = Game()
        plot.event("GER_Czechoslovakia.14", "GER", "CZE")
        self.assertEqual((plot.goals, dict(plot.flags)), ([("GER", "CZE")], {}), "the flag belongs to this line")

    def test_prague_stands_down_after_munich(self):
        """The Sudetenland is gone: no focus, decision or spirit puts a million men into its bunkers any more."""
        tree = focuses(CZE_FOCUS)
        names = ("DHGE_CZE_moravian_slovak_redoubt", "DHGE_CZE_bohemian_steel_counteroffensive", "DHGE_CZE_truth_prevails_citadel")
        drill = part(part(script(DEC + "DHGE_cze_decisions.txt"), "DHGE_cze_rop_cat"), "DHGE_CZE_dec_48h_mobilization_drill")

        names += ("DHGE_CZE_v250_sudeten_emergency_decree",)

        def open_(game):
            game.focus |= dict.fromkeys(("DHGE_CZE_48_hour_total_mobilization", "DHGE_CZE_sokol_civic_defense", *names), "done")
            return [game.true(part(tree[n], "available"), "CZE") for n in names] + [game.true(part(drill, "visible"), "CZE")]

        ceded = Game(humans=["CZE"]).line().until("1938.10.4")
        self.assertIn(("CZE", MOBILIZED), ceded.ideas)
        self.assertEqual(open_(ceded), [False] * 5)
        ceded.until("1938.10.6")
        self.assertNotIn(("CZE", MOBILIZED), ceded.ideas)
        ceded.owner["69"] = "CZE"
        self.assertEqual(open_(ceded), [True] * 5, "taken back")
        refused = Game(humans=["CZE"], answers={("CZE", "GER_Czechoslovakia.6"): "B"}).line().until("1938.10.6")
        self.assertEqual(open_(refused), [True] * 5)
        self.assertIn(("CZE", MOBILIZED), refused.ideas)
        plot = Game(humans=["CZE"], setup=lambda g: g.globals.update((MISSED, "Sudetenland_Ceded_to_Germany")))
        plot.owner["69"] = "GER"
        plot.focus["DHGE_CZE_munich_hour_of_reckoning"] = "done"
        self.assertEqual(open_(plot), [True] * 5, "the plot line keeps what it had")

    def test_london_abandons_or_supports_prague(self):
        TestAiGermany().common(Game(humans=["ENG"]).line().until("1940.6.1"))
        for paris in "AB":
            answers = {("ENG", "GER_Czechoslovakia.1"): "B", ("FRA", "GER_Czechoslovakia.3"): paris}
            game = Game(humans=["ENG"], answers=answers).line().until("1938.12.1")
            with self.subTest(paris=paris):
                self.assertEqual({k for k, v in game.faction.items() if v == "ENG"}, {"ENG", "CZE"} | ({"FRA"} if paris == "A" else set()))
                self.assertEqual((game.moves, game.goals), ([], [("GER", "CZE")]))
                self.assert_berlin_wants_war(game)
                self.assertIn("DHGE_CZE_munich_hour_of_reckoning", game.focus)
                game.until("1939.12.1")
                self.assertEqual(game.faction.get("POL"), "ENG")

    def test_paris_stands_alone(self):
        game = Game(humans=["FRA"], answers={("FRA", "GER_Czechoslovakia.2"): "B"}).line().until("1938.12.1")
        self.assertEqual((game.faction, game.moves), ({"FRA": "FRA", "CZE": "FRA"}, []))
        self.assert_berlin_wants_war(game)

    def test_paris_and_london_after_munich(self):
        """Their focuses take 28 days: they look back at a signed Munich and do not ask again, nor tell Prague again."""
        focus = {"FRA": "DHGE_FRA_munich_dilemma_daladier", "ENG": "DHGE_ENG_munich_peace_in_our_time"}
        old = {"DHGE_fra_v12.52", "DHGE_eng_v12.55", "DHGE_eng_v12.56"}

        def after(answers, tag, line=True):
            game = Game(humans=["FRA", "ENG"], answers=answers, setup=None if line else lambda g: g.globals.add(MISSED)).line()
            game.until("1938.10.28").complete(focus[tag])
            return {name for _d, name, _t in game.until("1938.11.5").shown if name in old or name in ("DHGE_s38_ger.805", "DHGE_s38_ger.806")}

        self.assertEqual((after({}, "FRA"), after({}, "ENG")), ({"DHGE_s38_ger.805"}, {"DHGE_s38_ger.806"}))
        self.assertEqual(after({("FRA", "GER_Czechoslovakia.2"): "B"}, "FRA"), set(), "France has already decided to fight")
        self.assertEqual(after({("CZE", "GER_Czechoslovakia.6"): "B"}, "FRA"), set(), "Prague refused alone")
        self.assertEqual(after({("ENG", "GER_Czechoslovakia.1"): "B", ("FRA", "GER_Czechoslovakia.3"): "B"}, "FRA"), set(), "Paris gave up without London")
        self.assertEqual((after({}, "FRA", False), after({}, "ENG", False)), ({"DHGE_fra_v12.52"}, old - {"DHGE_fra_v12.52"}))

    def test_london_guarantees_what_is_left(self):
        """The focus on Bohemia after Munich: no fleet for a border that is gone, and nothing once Prague is taken."""
        old, new = "DHGE_eng_v12.67", "DHGE_s38_ger.820"

        def after(day="1938.11.24", answers=None, line=True, setup=None):
            game = Game(humans=["ENG"], answers=answers, setup=None if line else lambda g: g.globals.add(MISSED)).line().until(day)
            if setup:
                setup(game)
            game.complete("DHGE_ENG_defend_bohemia_ultimatum")
            end = game.now + dt.timedelta(days=3)
            return [n for _d, n, _t in game.until(f"{end:%Y.%m.%d}").shown if n in (old, new)]

        refused = {("CZE", "GER_Czechoslovakia.6"): "B"}
        self.assertEqual((after(), after(line=False)), ([new], [old]))
        self.assertEqual(after("1939.4.1"), [], "no Czechoslovakia left to guarantee")
        self.assertEqual(after("1939.3.15"), [], "annexed on the day before the window")
        self.assertEqual(after(answers=refused), [old], "the border is still there")
        self.assertEqual(after(answers=refused, setup=lambda g: g.wars.add(frozenset(("GER", "CZE")))), [])

    def test_churchill_comes_back_before_or_after_munich(self):
        event = events()["DHGE_eng_v12.57"].value
        for line, ceded, text in ((ARRIVED, True, "DHGE_s38_eng_churchill_after_munich_d"), (ARRIVED, False, "DHGE_eng_v12.57.d"),
                                  (MISSED, True, "DHGE_eng_v12.57.d"), (MISSED, False, "DHGE_eng_v12.57.d")):
            game = Game(setup=lambda g: g.globals.update((line, "Sudetenland_Ceded_to_Germany") if ceded else (line,)))
            shown = [part(d, "text") for d in parts(event, "desc") if game.true(part(d, "trigger"), "ENG")]
            self.assertEqual(shown, [text], (line, ceded))

    def test_warsaw(self):
        """A player there is asked once: by Munich if the focus was taken before it, else by the focus."""
        focus = "DHGE_POL_a2_zaolzie_munich_choice"
        for day, asked in (("1938.9.29", D(1938, 9, 30)), ("1938.10.26", D(1938, 10, 27)), (None, None)):
            def setup(game, day=day):
                if day:
                    game.schedule[focus] = (START, date(day))

            for answer in "ab":
                with self.subTest(focus=day, answer=answer):
                    game = Game(humans=["POL"], answers={("POL", "DHGE_s38_ger.807"): answer}, setup=setup).line().until("1939.6.1")
                    self.assertEqual([d for d, name, _t in game.shown if name == "DHGE_s38_ger.807"], [asked] if asked else [])
                    taken = [d for d, s, _a, to in game.moves if (s, to) == ("72", "POL")]
                    # GER_Czechoslovakia.15 hands Teschen over in March to whoever holds Katowice and has not declined it.
                    self.assertEqual(taken, [] if asked and answer == "b" else [asked + dt.timedelta(days=1) if asked else D(1939, 3, 15)])
                    self.assertEqual(game.owner["72"], "PBM" if asked and answer == "b" else "POL")

    def test_warsaw_takes_its_time_over_danzig(self):
        """The demand of .826 comes late and the war later still: Moscow waits for it, and gives up before 15 October."""
        def never(game):
            game.done["GER_Danzig_or_War"] = game.now

        game = Game(humans=["POL"], answers={("POL", "GER_Danzig_or_War.1"): "B"}, setup=never).line().until("1939.12.1")
        self.assertEqual(game.war("GER", "POL"), D(1939, 9, 21))
        self.assertEqual(game.war("SOV", "POL"), D(1939, 9, 23))
        game = Game(humans=["POL"], answers={("POL", "GER_Danzig_or_War.1"): "A"}).line().until("1939.12.1")
        self.assertIsNone(game.war("SOV", "POL"))
        self.assertEqual([text.split(" date")[0].rpartition("=")[2] for _d, text in game.log if "step=soviet_poland" in text][-1], "no_war")

    def test_warsaw_and_danzig(self):
        """A player's yes ends the quarrel without a war; no second demand follows."""
        for answer, war in (("A", False), ("B", True)):
            game = Game(humans=["POL"], answers={("POL", "GER_Danzig_or_War.1"): answer}).line().until("1940.6.1")
            with self.subTest(answer):
                self.assertEqual(game.war("GER", "POL") is not None, war)
                self.assertEqual([n for _d, n, _t in game.shown].count("GER_Danzig_or_War.1"), 1)


class TestSwitch(unittest.TestCase):
    def test_one_writer_and_never_both_lines(self):
        """The night test proves that the plot cannot follow the history line; here: nobody else sets the flag."""
        writers = [p.relative_to(MOD).as_posix() for folder in ("common", "events", "history") for p in sorted((MOD / folder).rglob("*.txt"))
                   if re.search(rf"set_global_flag\s*=\s*(\{{\s*flag\s*=\s*)?{ARRIVED}\b", p.read_text(encoding="utf-8-sig", errors="replace"))]
        self.assertEqual(writers, [EFFECTS + "DHGE_s38_history_effects.txt"])
        for first in (MISSED, ARRIVED):
            game = Game(setup=lambda g: g.globals.add(first)).line()
            self.assertEqual((game.globals, game.queue, game.log), ({first}, [], []))

    def test_only_a_national_socialist_germany_of_1938(self):
        effect = scripted()[1]["DHGE_s38_history_start_effect"]
        for start in ((1933, 1, 1), (1946, 1, 1), (1950, 1, 1)):
            self.assertEqual(Fold(start, definitions(MOD)).effects(effect), ())
        with unittest.mock.patch.dict(RULES, {"GER": "democratic"}):
            self.assertEqual(Game().line().queue, [])

    def test_the_dated_events_do_nothing_off_the_line(self):
        for n in range(821, 829):
            game = Game()
            game.event(f"DHGE_s38_ger.{n}", "GER", "GER")
            with self.subTest(n):
                self.assertEqual((game.queue, game.moves, game.wars, game.globals, dict(game.flags)), ([], [], set(), set(), {}))
                self.assertEqual([("skip=gate" in text) for _d, text in game.log], [True])

    def test_from_march_on_a_player_acts_for_himself(self):
        for n in range(823, 829):
            game = Game(humans=["GER"], setup=lambda g: g.globals.add(ARRIVED))
            game.event(f"DHGE_s38_ger.{n}", "GER", "GER")
            self.assertEqual((game.queue, game.moves, game.wars), ([], [], set()), n)

    def test_every_window_and_news_has_a_sender(self):
        """And none is sent twice in one course; what the walks above do not reach is named here."""
        ids = {part(n.value, "id") for rel in (HISTORY, WINDOWS) for n in script(rel) if n.key in ("country_event", "news_event")}
        self.assertEqual(ids, {f"DHGE_s38_ger.{n}" for n in (*range(801, 818), 819, *range(820, 829), *range(830, 837))})
        course = [Game().line(), Game(humans=["GER"]).first_window("b"), Game(humans=["HUN"]).line()]
        seen = {name for game in course for _d, name, _t in game.until("1940.6.1").shown}
        # .819 needs the government in exile; .805, .806 and .820 a focus: test_paris_and_london_after_munich and the next one.
        # .830 to .836 need a focus, Hatay or a hot crisis: TestToldOnce.
        self.assertEqual(ids - seen, {f"DHGE_s38_ger.{n}" for n in (805, 806, 819, 820, *range(830, 837))})


class TestTexts(unittest.TestCase):
    """What the review found wrong in the texts."""

    @staticmethod
    def texts(language):
        found = {}
        for name in ("DHGE_s38_night", "DHGE_s38_history", "DHGE_pol", "CZE", "HOL", "TUR", "ROM", "GER"):
            raw = (MOD / f"localisation/{language}/{name}_l_{language}.yml").read_text(encoding="utf-8-sig")
            found |= dict(re.findall(r'^ ([\w.]+): ?\d* ?"(.*)"$', raw, re.M))
        return found

    def test_no_date_that_a_late_answer_makes_false(self):
        """The first window can wait until 29 September 11:00; then .801 comes on the 29th and .803 on 4 October."""
        for language, dates in (("simp_chinese", r"明天|同一天|9月28日|下午两点的"), ("english", r"tomorrow|same day|September 28|28 September|set for")):
            texts = self.texts(language)
            for key in ("1.b_tt", "801.d", "801.a_tt", "803.d", "803.a_tt"):
                self.assertNotRegex(texts["DHGE_s38_ger." + key], dates, (language, key))
            self.assertFalse(re.match(r"\d", texts["DHGE_s38_ger.803.d"]), language)

    def test_old_windows_have_words_that_hold_in_every_start(self):
        """In 1933 the Polish focus knows no Munich, and the men of Prague can have changed before 1938."""
        for language, munich in (("simp_chinese", "慕尼黑|历史线|72"), ("english", "Munich|[Hh]istorical|72")):
            texts = self.texts(language)
            for key in [f"DHGE_pol_ev.{n}.{part_}" for n in (64, 65) for part_ in "tdab"] + [f"CZE_Politics.{n}.{p}" for n in range(1, 5) for p in "tdA"]:
                self.assertTrue(texts[key], (language, key))
                self.assertNotRegex(texts[key], munich, (language, key))


    def test_the_changes_of_government_have_words(self):
        """These events come by themselves on their date; the player read raw keys."""
        for language in ("simp_chinese", "english"):
            texts = self.texts(language)
            for rel, names in (("HOL", ("HOL_Politics.1", "HOL_Politics.2")), ("TUR", ("TUR_Politics.2", "TUR_Politics.3")),
                               ("ROM", ("ROM_Politics.3", "ROM_Politics.4", "ROM_Politics.5"))):
                for node in script(f"events/{rel}_events.txt"):
                    if isinstance(node.value, tuple) and part(node.value, "id") in names:
                        for key in (part(node.value, "title"), part(node.value, "desc"), *(part(o, "name") for o in parts(node.value, "option"))):
                            self.assertTrue(texts.get(key), (language, key))


class Sender(Game):
    """Runs one reward and notes the windows it books; every other effect is passed over."""

    def __init__(self, line=True, day="1939.9.20", **state):
        super().__init__()
        self.globals.add(ARRIVED if line else MISSED)
        self.now, self.sent = date(day), []
        self.alive |= {"JAP", "MAN", "TUR", "EST", "LAT", "SLO", "IRQ", "IRE", "SAF"}
        self.owner["803"] = "HAT"
        for name, value in state.items():
            getattr(self, name).update(value)

    def book(self, name, tag, sender="", days=0, hours=0):
        self.sent.append((tag, name))

    def do(self, key, value, here):
        if key in ("country_event", "news_event"):
            self.book(value if isinstance(value, str) else part(value, "id"), here)
        elif key in ("give_guarantee", "hidden_effect", "set_variable") or re.fullmatch(r"(set|clr)_(global|country)_flag", key) or (
                isinstance(value, tuple) and re.fullmatch(r"[A-Z]{3}|ROOT|\d+", key)) or value == "yes" and key in self.effects:
            super().do(key, value, here)

    def reward(self, tag, rel, name):
        self.root = tag
        self.run(part(focuses(FOC + rel)[name], "completion_reward"), tag)
        return self.sent


def block(rel, name):
    """The block called name, or the event with this id, at any depth of a script file."""
    waiting = list(script(rel))
    while waiting:
        node = waiting.pop()
        if isinstance(node.value, tuple):
            if name in (node.key, part(node.value, "id")):
                return node.value
            waiting += node.value
    raise AssertionError(f"{rel} has no {name}")


class TestFocusDates(unittest.TestCase):
    """March to October 1939: a focus that reports an event waits for it on the history line, and only there."""

    WAR = frozenset(("ENG", "GER"))
    ITA, FRA, POL, JAP = "DHGE_ita_focus.txt", "DHGE_fra_focus.txt", "DHGE_pol_focus.txt", "DHGE_jap_focus.txt"
    SOV, BALTIC = "DHGE_sov_red_focus.txt", "DHGE_baltic_shared_focus.txt"
    # tag, file, focus, a day on which it stays closed, what opens it: a later day or a state of the game
    CASES = (
        ("ITA", ITA, "DHGE_ITA_annex_albania_1939", "1939.3.1", "1939.3.10"),
        ("ITA", ITA, "DHGE_ITA_non_belligerency_stall", "1939.8.1", {"wars": {WAR}}),
        ("ITA", ITA, "DHGE_ITA_non_belligerency_stall", "1939.8.1", "1940.6.2"),
        ("FRA", FRA, "DHGE_FRA_ban_the_pcf_1939", "1939.8.1", {"globals": {"Molotov_Ribbentrop_Signed"}}),
        ("FRA", FRA, "DHGE_FRA_ban_the_pcf_1939", "1939.8.1", {"wars": {frozenset(("FRA", "GER"))}}),
        ("SAF", "DHGE_saf_focus.txt", "DHGE_SAF_september_4_parliament_vote", "1939.8.1", {"wars": {WAR}}),
        ("SAF", "DHGE_saf_focus.txt", "DHGE_SAF_september_4_parliament_vote", "1939.8.1", "1940.6.2"),
        ("IRE", "DHGE_ire_focus.txt", "DHGE_IRE_1939_an_eigeandail_emergency", "1939.8.1", {"wars": {WAR}}),
        ("IRE", "DHGE_ire_focus.txt", "DHGE_IRE_1939_an_eigeandail_emergency", "1939.8.1", "1940.6.2"),
        ("POL", POL, "DHGE_POL_a2_british_french_guarantee", "1939.2.1", {"globals": {"End_of_Czechoslovakia"}}),
        ("POL", POL, "DHGE_POL_a2_british_french_guarantee", "1939.2.1", "1939.4.1"),
        ("POL", POL, "DHGE_POL_a2_may5_honor_speech", "1939.4.10", "1939.4.13"),
        ("SOV", SOV, "DHGE_SOV_khalkhin_gol_zhukov", "1939.7.1", "1939.8.21"),
        ("SOV", SOV, "DHGE_SOV_khalkhin_gol_zhukov", "1939.7.1", {"globals": {"DHGE_s38_hist_khalkhin_gol_over"}}),
        ("JAP", JAP, "DHGE_JAP_khasan_and_nomonhan_lessons", "1939.7.1", "1939.8.21"),
        ("EST", BALTIC, "DHGE_BALTIC_molotov_ribbentrop_shadow", "1939.9.12", {"capitulated": {"POL"}}),
        ("EST", BALTIC, "DHGE_BALTIC_molotov_ribbentrop_shadow", "1939.9.12", "1940.1.1"),
    )

    def test_they_wait_for_what_they_report(self):
        for tag, rel, name, day, key in self.CASES:
            available = part(focuses(FOC + rel)[name], "available")

            def open_(line=True, day=day, **state):
                return Sender(line, day, **state).true(available, tag)

            with self.subTest(name, key=key):
                self.assertFalse(open_())
                self.assertTrue(open_(line=False), "the plot line keeps its dates")
                self.assertTrue(open_(day=key) if isinstance(key, str) else open_(**key))

    def test_a_beaten_germany_shuts_nobody_out(self):
        """No war with Germany can come any more: the three focuses that wait for it open at once."""
        for tag, rel, name in (("ITA", self.ITA, "DHGE_ITA_non_belligerency_stall"), ("SAF", "DHGE_saf_focus.txt", "DHGE_SAF_september_4_parliament_vote"),
                               ("IRE", "DHGE_ire_focus.txt", "DHGE_IRE_1939_an_eigeandail_emergency")):
            game = Sender(day="1939.8.1")
            game.alive.discard("GER")
            self.assertTrue(game.true(part(focuses(FOC + rel)[name], "available"), tag), name)

    def test_warsaw_can_mobilize_before_the_war(self):
        """All that the mobilization of August 1939 needs by way of London, one focus after the other from the first day."""
        tree, needed, waiting = focuses(POL_FOCUS), set(), ["DHGE_POL_a2_general_mobilization_order"]
        done = set(re.findall(r"unlock_national_focus = (DHGE_POL_\w+)",
                              (MOD / EFFECTS / "DHGE_s38_startup_generated_effects.txt").read_text(encoding="utf-8-sig")))
        while waiting:
            name = waiting.pop()
            if name not in done | needed:
                needed.add(name)
                waiting += [group[0].value for group in parts(tree[name], "prerequisite")]
        self.assertIn("DHGE_POL_a2_anglo_polish_mutual_pact", needed)
        game = Sender(day="1938.9.28")
        while needed:
            if game.now >= date("1939.3.15"):
                game.globals.add("End_of_Czechoslovakia")
            open_ = [n for n in needed if all(c.value in done for g in parts(tree[n], "prerequisite") for c in g[:1])
                     and game.true([c for c in part(tree[n], "available") or () if c.key != "controls_state"], "POL")]
            if open_:
                # What leads on to the speech first, the bridgehead in the gaps.
                name = min(open_, key=lambda n: ("maczek" in n or "bridgehead" in n or "zachod" in n, n))
                game.now += dt.timedelta(days=int(part(tree[name], "cost")))
                needed.remove(name)
                done.add(name)
            else:
                game.now += dt.timedelta(days=1)
            self.assertLess(game.now, date("1939.9.1"), sorted(needed))

    def test_the_battle_of_britain_waits_for_the_fall_of_france(self):
        gate = [n for n in part(block(DEC + "DHGE_v3_west_decisions.txt", "DHGE_v3_crisis_eng_bob_s1"), "activation") if n.key == "if"]
        for line, day, state, open_ in ((True, "1939.9.5", {}, False), (True, "1940.6.5", {"capitulated": {"FRA"}}, True),
                                        (True, "1940.6.21", {}, True), (False, "1939.9.5", {}, True)):
            self.assertIs(Sender(line, day, **state).true(gate, "ENG"), open_, (line, day))


class TestToldOnce(unittest.TestCase):
    """March to October 1939: what two or three systems report comes once on the history line."""

    def test_memel(self):
        for tag, owner, line, sent in (("LIT", "LIT", True, ["DHGE_baltic.23"]), ("LIT", "GER", True, ["DHGE_s38_ger.830"]),
                                       ("EST", "GER", True, ["DHGE_s38_ger.830"]), ("LAT", "LIT", True, []),
                                       ("LIT", "GER", False, ["DHGE_baltic.23"]), ("EST", "LIT", False, ["DHGE_baltic.23"])):
            with self.subTest(tag, owner=owner, line=line):
                got = Sender(line, owner={"188": owner}).reward(tag, TestFocusDates.BALTIC, "DHGE_BALTIC_1939_memel_ultimatum_crisis")
                self.assertEqual([name for _t, name in got], sent)
        self.one_text("DHGE_s38_ger.830", ("LIT", "EST", "LAT"))

    def one_text(self, name, tags, **state):
        """Every reader gets exactly one description (and title) and at least one answer."""
        body = events()[name].value
        for tag in tags:
            game = Sender(**state)
            for key in ("title", "desc"):
                fits = [d for d in parts(body, key) if isinstance(d, str) or game.true(part(d, "trigger"), tag)]
                self.assertEqual(len(fits), 1, (name, key, tag))
            self.assertTrue([o for o in parts(body, "option") if game.true(part(o, "trigger") or (), tag)], (name, tag))

    def test_the_pact_of_steel(self):
        conference = "common/on_actions/DHGE_v270_conf_on_actions.txt"
        for plot, sent in ((True, True), (False, False)):
            self.assertEqual("DHGE_v270_conf.21" in repr(fold(MOD, conference, S38, plot=plot)), sent)
        visible = part(block(DEC + "DHGE_v270_conferences_decisions.txt", "DHGE_v270_dec_conf_03_pact_steel"), "visible")
        self.assertIn(parse("NOT = { DHGE_s38_history_line = yes }")[0], visible)
        signed, wait = {"faction": {"GER": "GER", "ITA": "GER"}}, ("ITA", "DHGE_s38_ger.835")
        lira = ("ITA", "DHGE_v670d_axis_mid.6")  # asks for a game begun in 1933
        for line, sent in ((True, [wait, lira]), (False, [("GER", "DHGE_ita_v13.56"), ("ITA", "DHGE_ita_v13.55"), lira])):
            for state in (signed, {}):
                self.assertEqual(Sender(line, **state).reward("ITA", TestFocusDates.ITA, "DHGE_ITA_pact_of_steel_cavallero"), sent, line)
        # On the history line nobody reads of a signed pact before there is one, whoever is first.
        later = events()["DHGE_s38_ger.835"].value
        for day, state, sent in (("1939.5.20", {}, [wait]), ("1939.5.20", signed, [("ITA", "DHGE_ita_v13.55"), ("GER", "DHGE_s38_ger.831")]),
                                 ("1939.5.20", {"wars": {frozenset(("GER", "ITA"))}}, []), ("1940.6.2", {}, [])):
            game = Sender(day=day, **state)
            game.run(part(later, "immediate"), "ITA")
            self.assertEqual(game.sent, sent, (day, state))
        names = [part(o, "name") for o in parts(events()["GER_Stahlpakt.2"].value, "option")]
        self.assertEqual(len(names), len(set(names)), "a bystander has his own answer")

    def test_the_bases_in_the_baltic(self):
        rel, asked = TestFocusDates.BALTIC, {"flags": {("SOV", "Baltic_Ultimatum"): 1}, "capitulated": {"POL"}}
        for tag, file, focus, window in (("EST", rel, "DHGE_BALTIC_molotov_ribbentrop_shadow", "DHGE_baltic.25"),
                                         ("EST", rel, "DHGE_BALTIC_concede_base_pacts", "DHGE_baltic.27"),
                                         ("EST", rel, "DHGE_BALTIC_concede_base_pacts", "DHGE_baltic.28"),
                                         ("SOV", TestFocusDates.SOV, "DHGE_SOV_baltic_garrison_ultimatums", "DHGE_sov.111")):
            for line, state, sent in ((True, asked, 0), (True, {"capitulated": {"POL"}}, 1), (False, asked, 1)):
                with self.subTest(window, line=line, sent=sent):
                    got = [name for _t, name in Sender(line, **state).reward(tag, file, focus)]
                    self.assertEqual(got.count(window), sent)
            # A player in Moscow has a decision that asks for the bases; without the three countries it is gone.
            for line, gone, sent in ((True, "", 0), (True, "LIT", 1), (False, "", 1)):
                with self.subTest(window, line=line, gone=gone):
                    game = Sender(line, capitulated={"POL"})
                    game.humans.add("SOV")
                    game.alive.discard(gone)
                    self.assertEqual([name for _t, name in game.reward(tag, file, focus)].count(window), sent)

    def test_khalkhin_gol(self):
        played = {"globals": {"DHGE_mtth_fired_JAP_SOV_Khalkhin_Gol_Incident_1"}}
        for tag, file, focus, windows in (
                ("SOV", TestFocusDates.SOV, "DHGE_SOV_khalkhin_gol_zhukov", {"DHGE_sov.137", "DHGE_sov.138", "DHGE_sov.139"}),
                ("JAP", TestFocusDates.JAP, "DHGE_JAP_khasan_and_nomonhan_lessons", {"DHGE_jap_v13.70", "DHGE_jap_v13.71"})):
            for line, state, sent in ((True, played, set()), (True, {}, windows), (False, played, windows)):
                self.assertEqual({name for _t, name in Sender(line, **state).reward(tag, file, focus)}, sent, (tag, line))

    def test_the_guarantee_of_poland(self):
        polish, british = (("POL", TestFocusDates.POL, "DHGE_POL_a2_british_french_guarantee"), ("ENG", "DHGE_eng_focus.txt", "DHGE_ENG_guarantee_of_poland"))
        given = {"guarantees": {("ENG", "POL")}}
        for line, state, sent in ((True, given, False), (True, {}, True), (False, given, True)):
            self.assertEqual(("ENG", "DHGE_pol_ev.68") in Sender(line, **state).reward(*polish), sent)
            self.assertEqual(("POL", "DHGE_eng_v12.60") in Sender(line, **state).reward(*british), sent)

    def test_the_protocol_of_kasprzycki_and_gamelin(self):
        polish = ("POL", TestFocusDates.POL, "DHGE_POL_a2_british_french_guarantee")
        french = ("FRA", TestFocusDates.FRA, "DHGE_FRA_polish_kasprzycki_gamelin_protocol")
        sign = next(o for o in parts(events()["DHGE_pol_ev.69"].value, "option") if part(o, "name") == "DHGE_pol_ev.69.a")
        for line in (True, False):
            game = Sender(line)
            self.assertIn(("POL", "DHGE_fra_v12.76"), game.reward(*french))
            self.assertEqual(("FRA", "DHGE_pol_ev.69") in game.reward(*polish), not line)
            self.assertEqual(("FRA", "POL") in game.guarantees, line, "Poland keeps the French guarantee")
            game = Sender(line)
            self.assertIn(("FRA", "DHGE_pol_ev.69"), game.reward(*polish))
            game.run(sign, "FRA")
            self.assertEqual(("POL", "DHGE_fra_v12.76") in game.reward(*french), not line)

    def test_hatay_and_the_treaty_of_ankara(self):
        for line, owner, sent in ((True, "HAT", 1), (True, "TUR", 0), (False, "TUR", 1)):
            got = Sender(line, owner={"803": owner}).reward("FRA", TestFocusDates.FRA, "DHGE_FRA_hatay_diplomacy_turkey")
            self.assertEqual(len(got), sent)
        tur = next(name for name, body in focuses(FOC + "DHGE_tur_focus.txt").items() if "DHGE_tur_ev.57" in repr(body))
        french, turkish = ("FRA", TestFocusDates.FRA, "DHGE_FRA_anglo_french_turkish_tripartite"), ("TUR", "DHGE_tur_focus.txt", tur)
        later = events()["DHGE_s38_ger.833"].value
        for line in (True, False):
            for first, second in ((french, turkish), (turkish, french)):
                game = Sender(line)
                game.reward(*first)
                game.reward(*second)
                told = [row for row in game.sent if row in (("TUR", "DHGE_fra_v12.79"), ("FRA", "DHGE_tur_ev.57"))]
                self.assertEqual((len(told), ("ENG", "DHGE_tur_ev.57") in game.sent), (1 if line else 2, True))
        for flag, sent, granted in ((set(), [("FRA", "FRA_Hatay.4")], set()),
                                    ({"DHGE_s38_hist_ankara_treaty"}, [], {("FRA", "TUR"), ("ENG", "TUR")})):
            game = Sender(globals=flag)
            game.run(part(later, "immediate"), "FRA")
            self.assertEqual((game.sent, game.guarantees), (sent, granted))
            self.assertIn("DHGE_s38_hist_ankara_treaty", game.globals)
        treaty = block("events/FRA_events.txt", "FRA_Hatay.4")
        grants = repr(treaty)
        self.assertEqual((grants.count("give_guarantee"), grants.count("non_aggression_pact'")), (2, 2), ".833 repeats these four")

    def test_enigma(self):
        """One conference on 25 July, whatever comes first; whoever comes second gets the grant without a window."""
        polish, british = "DHGE_POL_a2_pyry_enigma_conference", "DHGE_ENG_anglo_polish_mutual_aid"
        windows = ("DHGE_pol_ev.66", "DHGE_eng_v12.61", "DHGE_pol_ev.67")
        for rows, shown in ((((polish, "1939.3.1"),), {windows[0], windows[2]}), (((british, "1939.3.1"),), {windows[1]}),
                            (((polish, "1939.3.1"), (british, "1939.8.5")), {windows[0], windows[2]}),
                            (((british, "1939.3.1"), (polish, "1939.8.5")), {windows[1], windows[2]}),
                            (((british, "1939.2.1"), (polish, "1939.3.1")), {windows[0], windows[2]})):
            game = Game(humans=["ENG"]).line()
            for name, day in rows:
                game.until(day)
                rel, tag = (POL_FOCUS, "POL") if name == polish else (ENG_FOCUS, "ENG")
                game.root = tag
                reward = part(focuses(rel)[name], "completion_reward")
                game.run([n for n in reward if n.key in ("set_country_flag", "if", "else")], tag)
            game.until("1939.8.31")
            with self.subTest(rows):
                seen = [(d, n) for d, n, _t in game.shown if n in windows]
                self.assertEqual({n for _d, n in seen}, shown)
                self.assertEqual(len(seen), len(shown))
                self.assertGreater(min(d for d, _n in seen), D(1939, 7, 24))

    def test_enigma_by_the_decision(self):
        """The decision hides behind the focus, so only this order can double it: the decision, then the focus."""
        decision = block(DEC + "DHGE_pol_decisions.txt", "DHGE_POL_dec_share_enigma_sheets")
        for line, day, open_ in ((True, "1939.7.10", False), (True, "1939.7.25", True), (False, "1939.7.10", True)):
            self.assertIs(Sender(line, day).true(part(decision, "available"), "POL"), open_, (line, day))
        for london in (False, True):
            game = Game(humans=["ENG", "FRA"]).line().until("1939.7.26")
            if london:
                game.flags["ENG", "DHGE_s38_hist_enigma_in_london"] = 1  # its own focus has told it
            game.run(part(decision, "complete_effect"), "POL")
            game.until("1939.7.29")
            for name, tag in (("DHGE_POL_a2_pyry_enigma_conference", "POL"), ("DHGE_ENG_anglo_polish_mutual_aid", "ENG")):
                reward = part(focuses(POL_FOCUS if tag == "POL" else ENG_FOCUS)[name], "completion_reward")
                game.run([n for n in reward if n.key in ("set_country_flag", "if", "else")], tag)
            seen = [n for _d, n, _t in game.until("1939.8.10").shown if n in ("DHGE_pol_ev.66", "DHGE_eng_v12.61", "DHGE_pol_ev.67")]
            self.assertEqual(sorted(seen), ["DHGE_pol_ev.67"] if london else ["DHGE_pol_ev.66", "DHGE_pol_ev.67"])

    def test_the_treaty_of_25_august(self):
        """The Polish focus can be done in June; the signature in London comes at its date, or with the war."""
        name = "DHGE_POL_a2_anglo_polish_mutual_pact"
        self.assertEqual(Sender(True).reward("POL", TestFocusDates.POL, name), [("POL", "DHGE_s38_ger.834")])
        self.assertEqual(Sender(False).reward("POL", TestFocusDates.POL, name), [("POL", "DHGE_pol_ev.77")])
        for war, begin, end in ((False, D(1939, 8, 25), D(1939, 8, 31)), (True, D(1939, 7, 1), D(1939, 7, 8))):
            game = Game(humans=["GER"]).line().until("1939.6.15")
            game.globals.add(ARRIVED)
            game.book("DHGE_s38_ger.834", "POL", days=1)
            game.until("1939.7.1")
            if war:
                game.wars.add(frozenset(("GER", "POL")))
            (day,) = [d for d, n, _t in game.until("1939.9.10").shown if n == "DHGE_pol_ev.77"]
            self.assertTrue(begin <= day <= end, day)

    def test_the_ultimatum_over_danzig_waits_for_august(self):
        """The council can run hot in April; its third stage opens in August, by itself, and once."""
        effects = named([EFFECTS + "DHGE_crisis_engine.txt"])
        steps = ("DHGE_crisis_shift_escalation_effect", "DHGE_crisis_advance_stage_effect")

        def crisis(day, stage=2, heat=8, line=True, number=6, **state):
            game = Sender(line, day, **state)
            game.vars |= {"global.DHGE_crisis_active_id": number, "global.DHGE_crisis_stage": stage, "global.DHGE_crisis_escalation": heat}
            game.effects = game.effects | {name: effects[name] for name in steps} | dict.fromkeys(
                [name for name in effects if name.startswith("DHGE_crisis_") and name not in steps], ())
            return game

        def stage(game):
            return game.vars["global.DHGE_crisis_stage"]

        for step in steps:
            with self.subTest(step):
                call = parse(step + " = yes")
                hot = crisis("1939.4.20")
                hot.run(call, "POL")
                self.assertEqual((stage(hot), hot.sent, HELD in hot.globals), (2, [], True))
                for game in (crisis("1939.8.1"), crisis("1939.4.20", line=False), crisis("1939.4.20", number=5)):
                    game.run(call, "POL")
                    self.assertEqual((stage(game), game.sent, HELD in game.globals), (3, [], False))
                early = crisis("1939.4.20", stage=1)
                early.run(call, "POL")
                self.assertEqual(stage(early), 2, "the first step is free")
        waiting = events()["DHGE_s38_ger.836"].value
        again = [("GER", "DHGE_s38_ger.836")]
        for day, at, held, after, sent in (("1939.7.31", 2, True, 2, again), ("1939.8.1", 2, True, 3, []),
                                           ("1939.8.1", 2, False, 2, again), ("1939.8.1", 1, False, 1, again)):
            with self.subTest(day, stage=at, held=held):
                game = crisis(day, stage=at)
                game.globals |= {HELD} if held else set()
                self.assertTrue(game.true(part(waiting, "trigger"), "GER"))
                game.run(part(waiting, "immediate"), "GER")
                self.assertEqual((stage(game), game.sent), (after, sent))
        for number, at in ((0, 0), (6, 3)):
            self.assertFalse(crisis("1939.8.1", stage=at, number=number).true(part(waiting, "trigger"), "GER"))
        # Danzig is ceded, Poland is gone or the war has begun: the crisis ends without an ultimatum and without an outcome.
        settled = ({}, {"wars": {frozenset(("GER", "POL"))}}, {"owner": {"798": "GER"}}, {"alive": None})
        window = part(block("events/DHGE_v220_crisis_events.txt", "DHGE_v220_crisis.63"), "trigger")
        for state in settled:
            for day in ("1939.5.20", "1939.8.1"):
                with self.subTest(state, day=day):
                    game = crisis(day)
                    game.globals.add(HELD)
                    game.effects["DHGE_crisis_clear_effect"] = effects["DHGE_crisis_clear_effect"]
                    for name, value in state.items():
                        game.alive.discard("POL") if value is None else getattr(game, name).update(value)
                    self.assertIs(game.true(window, "ENG"), not state)
                    game.run(part(waiting, "immediate"), "GER")
                    self.assertEqual("DHGE_crisis_6_resolved" in game.globals, bool(state))
                    if state:
                        self.assertEqual((stage(game), game.vars["global.DHGE_crisis_active_id"], game.sent), (0, 0, []))
        for line, number, open_ in ((True, 6, True), (True, 0, False), (False, 0, True)):
            self.assertIs(crisis("1939.9.5", line=line, number=number).true(window, "POL"), open_)
        self.assertTrue(crisis("1939.9.5", line=False, wars={frozenset(("GER", "POL"))}).true(window, "POL"), "the plot line keeps its window")

    def test_the_watch_over_danzig_begins_with_the_crisis(self):
        start = named([EFFECTS + "DHGE_crisis_engine.txt"])["DHGE_crisis_start_6_danzig_effect"]
        for line in (True, False):
            game = Sender(line, "1939.4.20")
            game.effects = game.effects | dict.fromkeys(("DHGE_crisis_register_member_effect", "DHGE_crisis_mark_dirty_effect",
                                                         "DHGE_crisis_broadcast_stage_events_effect"), ())
            game.vars["global.DHGE_crisis_active_id"] = 0
            game.run(start, "POL")
            self.assertEqual((game.vars["global.DHGE_crisis_stage"], game.sent), (1, [("GER", "DHGE_s38_ger.836")] if line else []))

    def test_the_timer_leaves_room_for_the_ultimatum(self):
        """The window comes 14 days after the third stage opens; a timer that is about to run out gets 30 days more."""
        last = part(events()["DHGE_s38_ger.836"].value, "immediate")[-1]
        self.assertEqual((last.key, [n.key for n in last.value]), ("else", ["for_each_scope_loop", "DHGE_crisis_advance_stage_effect"]))
        self.assertEqual(part(last.value[0].value, "array"), "global.DHGE_crisis_members")
        gate = part(last.value[0].value, "if")
        self.assertEqual(part(gate, "limit"), tuple(parse(
            "has_active_mission = DHGE_crisis_stage_timer check_variable = { days_mission_timeout@DHGE_crisis_stage_timer < 30 }")))
        self.assertEqual(part(gate, "add_days_mission_timeout"), tuple(parse("mission = DHGE_crisis_stage_timer days = 30")))
        self.assertIsNotNone(block(DEC + "DHGE_v20_crises_decisions.txt", "DHGE_crisis_stage_timer"))

    def test_changes_of_government_are_told_once(self):
        """In every start: an event of its date and a focus tell the same death or dismissal; the second only pays out."""
        rows = (("TUR", "DHGE_tur_focus.txt", "DHGE_TUR_act2_milli_sef_mandate", "TUR_Politics.2", "DHGE_tur_ev.37", "events/DHGE_tur_events.txt"),
                ("TUR", "DHGE_tur_focus.txt", "DHGE_TUR_act2_saracoglu_cabinet", "TUR_Politics.3", "DHGE_tur_ev.40", "events/DHGE_tur_events.txt"),
                ("ROM", "DHGE_rom_focus.txt", "DHGE_ROM_calinescu_iron_fist", "ROM_Politics.5", "DHGE_rom.13", "events/DHGE_rom_events.txt"),
                ("ROM", "DHGE_rom_focus.txt", "DHGE_ROM_carol_abdication_antonescu", "ROM_Politics.4", "DHGE_rom.18", "events/DHGE_rom_events.txt"),
                ("HOL", "DHGE_hol_focus.txt", "DHGE_HOL_dismiss_de_geer_appoint_gerbrandy", "HOL_Politics.2", "DHGE_hol.15", "events/DHGE_hol_events.txt"))
        for tag, rel, focus, event, window, file in rows:
            with self.subTest(focus):
                body = block(f"events/{tag}_events.txt", event)
                reward = part(focuses(FOC + rel)[focus], "completion_reward")
                (flag,) = parts(part(body, "option"), "set_country_flag")
                last, other = next((a, b) for a, b in zip(reward, reward[1:]) if a.key == "if" and part(part(a.value, "limit"), "has_country_flag") == flag)
                self.assertIn(window, repr(other))
                paid = [n for n in part(block(file, window), "option") if n.key not in ("name", "ai_chance", "if")]
                self.assertEqual([n for n in last.value if n.key != "limit"], paid)
                if tag == "TUR":
                    self.assertIn(parse(f"NOT = {{ has_completed_focus = {focus} }}")[0], part(body, "trigger"))
        carol = part(block("events/ROM_events.txt", "ROM_Politics.3"), "trigger")
        for condition in ("ROM_Carol_II = { is_country_leader = yes }", "NOT = { has_government = fascist }"):
            self.assertIn(parse(condition)[0], carol)
        self.assertIn(parse("has_war_with = GER")[0], part(block("events/HOL_events.txt", "HOL_Politics.2"), "trigger"))
        self.assertIn(parse("date > 1939.8.9")[0], part(block("events/HOL_events.txt", "HOL_Politics.1"), "trigger"))

    def test_moscow_reads_its_own_side_of_the_pact(self):
        self.one_text("GER_Molotov_Ribbentrop.4", ("GER", "SOV"))
        (own,) = [part(d, "text") for d in parts(events()["GER_Molotov_Ribbentrop.4"].value, "desc") if Sender().true(part(d, "trigger"), "SOV")]
        self.assertEqual(own, "GER_Molotov_Ribbentrop.4.d_sov")
        # The conference would sign first and GER_Soviet_Pact ask Moscow again: on the history line only the focus negotiates.
        self.assertIn(parse("NOT = { DHGE_s38_history_line = yes }")[0],
                      part(block(DEC + "DHGE_v320_cabinet_puppets_decisions.txt", "DHGE_v320_conf_mr_pact"), "visible"))
        engine = EFFECTS + "DHGE_crisis_engine.txt"
        counts = [repr(fold(MOD, engine, S38, plot=plot)).count("non_aggression_pact'") for plot in (True, False)]
        self.assertEqual(counts[0] - counts[1], 1, "the compromise over Danzig signs no pact on the history line")

    def test_news_of_the_little_war_and_of_the_invasion(self):
        news = block("events/HUN_events.txt", "HUN_Little_War.1")
        old, slovak, others = "HUN_Little_War.1.B", "DHGE_s38_hun_little_war_slovakia", "DHGE_s38_hun_little_war_others"
        ally = {"faction": {"HUN": "HUN", "ITA": "HUN", "SLO": "HUN"}}
        for line, tag, name in ((True, "SLO", slovak), (True, "ENG", others), (True, "ITA", old), (True, "HUN", "HUN_Little_War.1.A"),
                                (False, "SLO", old), (False, "ENG", old), (False, "HUN", "HUN_Little_War.1.A")):
            game = Sender(line, **ally)
            self.assertEqual([part(o, "name") for o in parts(news, "option") if game.true(part(o, "trigger") or (), tag)], [name], (line, tag))
        war = {"wars": {frozenset(("GER", "POL"))}}
        for line, state, answer in ((True, war, "DHGE_s38_poland_invaded_others"), (True, {}, "GER_Danzig_or_War.5.D"), (False, war, "GER_Danzig_or_War.5.D")):
            self.one_text("GER_Danzig_or_War.5", ("POL", "GER", "BEL", "SOV"), line=line, **state)
            game = Sender(line, **state)
            self.assertEqual([part(o, "name") for o in parts(events()["GER_Danzig_or_War.5"].value, "option") if game.true(part(o, "trigger"), "BEL")], [answer])

    def test_the_king_and_the_belgian_vote(self):
        king = block("events/DHGE_global_skeleton_events.txt", "DHGE_skel.4")
        for line, leader, open_ in ((True, {"IRQ": "IRQ_Ghazi_I"}, True), (True, {}, False), (False, {}, True)):
            self.assertIs(Sender(line, leader=leader).true(part(king, "trigger"), "IRQ"), open_)
        for rel, window in (("DHGE_v280_flavor_on_actions.txt", "DHGE_v280_flavor.168"), ("DHGE_v260_flavor_on_actions.txt", "DHGE_v260_flavor.62")):
            sent = [f"'{window}'" in repr(fold(MOD, "common/on_actions/" + rel, S38, plot=plot)) for plot in (True, False)]
            self.assertEqual(sent, [True, False], window)
        cabinet = block("events/LIT_events.txt", "LIT_Politics.2")
        for line, owner, text in ((True, "GER", "DHGE_s38_lit_cernius_after_memel_d"), (True, "LIT", "LIT_Politics.2.d"), (False, "GER", "LIT_Politics.2.d")):
            game = Sender(line, owner={"188": owner})
            self.assertEqual([part(d, "text") for d in parts(cabinet, "desc") if game.true(part(d, "trigger"), "LIT")], [text])


class TestAiPlan(unittest.TestCase):
    def test_the_dates(self):
        dates = plan_dates()
        for name, latest in (("GER_End_of_Versailles", D(1939, 7, 19)), ("GER_Soviet_Pact", D(1939, 8, 10)),
                             ("GER_Around_the_Maginot", D(1940, 5, 20))):
            self.assertLessEqual(dates[name][1].date(), latest, name)

    def test_each_focus_follows_what_it_needs(self):
        history = (MOD / "history/countries/GER - Germany.txt").read_text(encoding="utf-8-sig")
        block = history[history.index("[DHGE_1938_BOOKMARK_START]"):history.index("[DHGE_1938_BOOKMARK_END]")]
        done = set(re.findall(r"unlock_national_focus = (\w+)", block))
        tree = focuses(GER_FOCUS)
        for name in plan_dates():
            for need in parts(tree[name], "prerequisite"):
                self.assertTrue({c.value for c in need} & done, (name, need))
            self.assertNotIn(name, done)
            done.add(name)

    def test_only_one_german_plan_at_a_time(self):
        old = part(script("common/ai_strategy_plans/GER.txt"), "GER_Historical")
        new = script(PLAN)[0].value
        for line, plans in ((False, (True, False)), (True, (False, True))):
            game = Game(setup=lambda g: g.globals.add(ARRIVED) if line else None)
            free = [[n for n in part(p, "enable") if n.key != "OR"] for p in (old, new)]  # the OR asks the game rule
            self.assertEqual(tuple(game.true(p, "GER") for p in free), plans)
            self.assertEqual((game.true(part(old, "abort"), "GER"), game.true(part(new, "abort"), "GER")), (line, False))

    def test_a_player_still_needs_his_army(self):
        available = part(focuses(GER_FOCUS)["GER_End_of_Versailles"], "available")
        for humans, line, open_ in (((), True, True), ((), False, False), (("GER",), True, False)):
            game = Game(humans=humans, setup=lambda g: g.globals.add(ARRIVED) if line else None)
            self.assertIs(game.true(available, "GER"), open_)


class TestScore(unittest.TestCase):
    """tools/score_start1938_history.py on short made-up logs."""

    COURSE = (
        ("1938.09.28.09", "DHGE_S38_HIST step=start ai=yes date=x"), ("1938.09.30.10", "DHGE_S38_HIST step=munich date=x"),
        ("1938.10.01.20", "DHGE_S38_HIST step=teschen date=x"), ("1938.11.02.08", "DHGE_S38_HIST step=vienna s1106=yes date=x"),
        ("1939.03.15.08", "DHGE_S38_HIST step=prague date=x"), ("1939.03.16.08", "DHGE_ANNEXED winner=PBM loser=CZE date=x"),
        ("1939.09.01.02", "DHGE_DECLARE_WAR initiator=GER target=POL date=x"), ("1939.09.03.03", "DHGE_WAR root=GER from=ENG date=x"),
        ("1939.09.03.03", "DHGE_WAR root=GER from=FRA date=x"), ("1939.09.05.02", "DHGE_S38_HIST step=danzig skip=war date=x"),
        ("1939.10.05.02", "DHGE_CAPITULATION loser=POL winner=GER date=x"), ("1940.06.22.02", "DHGE_CAPITULATION loser=FRA winner=GER date=x"),
        ("1941.01.02.02", "anything"))

    def score(self, course=COURSE, dumps=0, ok=True, start="1938.9.28.8"):
        with tempfile.TemporaryDirectory() as folder:
            run = Path(folder)
            (run / "logs_final").mkdir()
            # The menu loads 1933 first; nothing before the last start counts.
            lines = ["[08:00:00][no_game_date]: Start-date: 1933.1.1", "[08:00:01][1933.01.01.01]: DHGE_S38_NIGHT chose", f"\tStart-date: {start}"]
            lines += [f"[08:01:00][{day}]: {text}" for day, text in course]
            (run / "logs_final/game.log").write_text("\n".join(lines), encoding="utf-8")
            (run / "health.log").write_text(f"08:02:00 alive=True gameDate=1941.01.01 dumpsNew={dumps}\n", encoding="utf-8")
            (run / "log_check.json").write_text(json.dumps({"ok": ok, "verdict": "x"}), encoding="utf-8")
            return score_start1938_history.score(run)

    def test_a_good_run(self):
        result = self.score()
        self.assertEqual((result["passed"], result["failures"], result["hints"]), (True, [], []))
        self.assertEqual(result["idle_steps"], ["danzig skip=war 1939-09-05"])

    def test_what_fails_a_run(self):
        def without(word):
            return tuple(row for row in self.COURSE if word not in row[1])

        def also(day, text):
            return tuple(sorted((*self.COURSE, (day, text))))

        for kwargs, words_ in (
                ({"course": without("step=start")}, "line:"), ({"course": also("1938.09.28.10", "DHGE_S38_HIST step=start ai=yes")}, "line:"),
                ({"course": also("1938.09.28.12", "DHGE_S38_NIGHT chose")}, "line:"), ({"course": self.COURSE[:-1]}, "length:"),
                ({"course": without("loser=CZE")}, "CZE annexed: never happened"),
                ({"course": also("1938.12.01.01", "DHGE_ANNEXED winner=PBM loser=CZE")}, "59 days early"),
                ({"course": without("target=POL")}, "GER attacks POL: never happened"),
                ({"course": also("1938.11.09.08", "DHGE_S38_HIST step=vienna s1106=yes")}, "step vienna acted 2 times"),
                ({"course": also("1938.09.29.08", "DHGE_S38_HIST step=vienna s1106=yes")}, "order: vienna"),
                ({"course": also("1939.08.30.08", "DHGE_WAR root=ENG from=GER")}, "order: ENG-GER war"),
                ({"course": also("1939.03.14.08", "DHGE_DECLARE_WAR initiator=GER target=CZE")}, "war between Germany and Czechoslovakia"),
                ({"dumps": 1}, "crashes: 1"), ({"ok": False}, "errors:"), ({"start": "1933.1.1"}, "no 1938 game")):
            with self.subTest(words_, **{k: v for k, v in kwargs.items() if k != "course"}):
                result = self.score(**kwargs)
                self.assertFalse(result["passed"])
                self.assertTrue([f for f in result["failures"] if words_ in f], result["failures"])

    def test_it_reads_the_lines_the_script_writes(self):
        written = {step for game in (Game().line().until("1940.6.1"),) for _d, step in game.steps()}
        self.assertLessEqual(set(score_start1938_history.STEPS) | {"start"}, written)


# The objects this batch changed, as they stood before it. When one of them is changed again on purpose, take it out.
BEFORE = "5bb31cde"
CHANGED = {
    GER: ("GER_Czechoslovakia.1", "GER_Czechoslovakia.2", "GER_Czechoslovakia.3", "GER_Czechoslovakia.5", "GER_Czechoslovakia.6",
          "GER_Czechoslovakia.10", "GER_Czechoslovakia.14", "GER_Czechoslovakia.15", "GER_Czechoslovakia.18", "GER_Memel.1", "GER_Danzig_or_War.1"),
    POL_FOCUS: ("DHGE_POL_a2_zaolzie_munich_choice", "DHGE_POL_a2_pyry_enigma_conference", "DHGE_POL_a2_british_french_guarantee",
                "DHGE_POL_a2_may5_honor_speech", "DHGE_POL_a2_operation_peking_navy", "DHGE_POL_a2_anglo_polish_mutual_pact"),
    POLAND: ("DHGE_pol_ev.69",),
    "events/CZE_events.txt": ("CZE_Politics.4",),
    FLAVOR: ("AtrocityEvents.12",),
    CLOCK: ("DHGE_s38_ger.919",),
    DEC + "GER_decisions.txt": ("GER_End_of_Czechoslovakia", "GER_Danzig_or_War"),
    DEC + "DHGE_cze_decisions.txt": ("DHGE_CZE_mission_sudeten_agitation", "DHGE_CZE_dec_48h_mobilization_drill"),
    DEC + "DHGE_v20_crises_decisions.txt": ("DHGE_act1_crisis_6_danzig_dec",),
    EFFECTS + "DHGE_crisis_engine.txt": ("DHGE_crisis_start_6_danzig_effect", "DHGE_crisis_resolve_compromise_effect",
                                         "DHGE_crisis_shift_escalation_effect", "DHGE_crisis_advance_stage_effect"),
    "events/DHGE_v220_crisis_events.txt": ("DHGE_v220_crisis.63",),
    GER_FOCUS: ("GER_End_of_Versailles",),
    CZE_FOCUS: ("DHGE_CZE_moravian_slovak_redoubt", "DHGE_CZE_bohemian_steel_counteroffensive", "DHGE_CZE_truth_prevails_citadel",
                "DHGE_CZE_v250_sudeten_emergency_decree"),
    ENG_FOCUS: ("DHGE_ENG_munich_peace_in_our_time", "DHGE_ENG_defend_bohemia_ultimatum", "DHGE_ENG_guarantee_of_poland",
                "DHGE_ENG_anglo_polish_mutual_aid"),
    FRA_FOCUS: ("DHGE_FRA_munich_dilemma_daladier", "DHGE_FRA_ban_the_pcf_1939", "DHGE_FRA_polish_kasprzycki_gamelin_protocol",
                "DHGE_FRA_hatay_diplomacy_turkey", "DHGE_FRA_anglo_french_turkish_tripartite"),
    FOC + "DHGE_ita_focus.txt": ("DHGE_ITA_annex_albania_1939", "DHGE_ITA_pact_of_steel_cavallero", "DHGE_ITA_non_belligerency_stall"),
    FOC + "DHGE_saf_focus.txt": ("DHGE_SAF_september_4_parliament_vote",),
    FOC + "DHGE_ire_focus.txt": ("DHGE_IRE_1939_an_eigeandail_emergency",),
    FOC + "DHGE_sov_red_focus.txt": ("DHGE_SOV_khalkhin_gol_zhukov", "DHGE_SOV_baltic_garrison_ultimatums"),
    FOC + "DHGE_jap_focus.txt": ("DHGE_JAP_khasan_and_nomonhan_lessons",),
    FOC + "DHGE_baltic_shared_focus.txt": ("DHGE_BALTIC_1939_memel_ultimatum_crisis", "DHGE_BALTIC_molotov_ribbentrop_shadow",
                                           "DHGE_BALTIC_concede_base_pacts"),
    DEC + "DHGE_pol_decisions.txt": ("DHGE_POL_dec_share_enigma_sheets",),
    DEC + "JAP_decisions.txt": ("JAP_SOV_Fighting_Draws_to_a_Close",),
    DEC + "DHGE_v270_conferences_decisions.txt": ("DHGE_v270_dec_conf_03_pact_steel",),
    DEC + "DHGE_v320_cabinet_puppets_decisions.txt": ("DHGE_v320_conf_mr_pact",),
    DEC + "DHGE_v3_west_decisions.txt": ("DHGE_v3_crisis_eng_bob_s1",),
    "common/on_actions/DHGE_v270_conf_on_actions.txt": ("on_actions",),
    "common/on_actions/DHGE_v280_flavor_on_actions.txt": ("on_actions",),
    "common/on_actions/DHGE_v260_flavor_on_actions.txt": ("on_actions",),
    "events/DHGE_global_skeleton_events.txt": ("DHGE_skel.4",),
    "events/HUN_events.txt": ("HUN_Little_War.1",),
    "events/FRA_events.txt": ("FRA_Hatay.2",),
    "common/ai_strategy_plans/GER.txt": ("GER_Historical",),
}


def before(rel: str) -> str | None:
    done = subprocess.run(["git", "show", f"{BEFORE}:mod/{rel}"], cwd=REPO, capture_output=True)
    return done.stdout.decode("utf-8-sig") if done.returncode == 0 else None


@unittest.skipIf(before("descriptor.mod") is None, f"commit {BEFORE} is not in this checkout")
class TestPlotLineUnchanged(unittest.TestCase):
    """The start gate compares the other starts only. With the call missed every object must read as before the batch."""

    STATES = (UNSET, True, COUP, ABORT)

    @staticmethod
    def content(rel, nodes, name):
        """The object; of a focus not its place on the screen, because many were moved on 26 December 2026."""
        found = find(nodes, name)
        return without_layout(("focus", "=", found)) if "national_focus" in rel and found else found

    def test_old_objects(self):
        for rel, names in CHANGED.items():
            old = tuple(parse_text(before(rel)))
            for state in self.STATES:
                was = Fold(S38, definitions(MOD), line_flags(state)).file(rel, old)
                now = fold(MOD, rel, S38, plot=state)
                for name in names:
                    with self.subTest(name, state=state):
                        self.assertIsNotNone(find(now, name))
                        self.assertEqual(self.content(rel, now, name), self.content(rel, was, name))

    def test_the_line_itself_differs(self):
        """So the comparison above can see a difference at all."""
        for rel, names in CHANGED.items():
            old = tuple(parse_text(before(rel)))
            was, now = Fold(S38, definitions(MOD), line_flags(False)).file(rel, old), fold(MOD, rel, S38, plot=False)
            for name in names:
                with self.subTest(name):
                    self.assertNotEqual(self.content(rel, now, name), self.content(rel, was, name))

    def test_the_night(self):
        """One new answer in the first window, and one new block before the queue that only the game rule opens."""
        def blocks(rel, text):
            return {part(n.value, "id") or n.key: n for n in parse(text) if isinstance(n.value, tuple)}

        for rel, changed in ((NIGHT, "DHGE_s38_ger.1"), (EFFECTS + "DHGE_s38_night_effects.txt", "DHGE_s38_advance_effect")):
            was, now = blocks(rel, before(rel)), blocks(rel, (MOD / rel).read_bytes().decode("utf-8-sig"))
            self.assertEqual({k for k in was.keys() | now.keys() if was.get(k) != now.get(k)}, {changed})
            new = [n for n in now[changed].value if n not in was[changed].value]
            self.assertEqual([n for n in now[changed].value if n not in new], list(was[changed].value))
            (block,) = new
            if rel == NIGHT:
                self.assertEqual(part(block.value, "name"), "DHGE_s38_ger.1.b")
            else:
                self.assertEqual(part(part(block.value, "limit"), "has_game_rule"), parse("rule = DHGE_S38_CALL option = ARRIVED"))


if __name__ == "__main__":
    unittest.main()
