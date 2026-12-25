"""State of the 1938 plot: start values and clock, the government after the coup, spirits, credit, super event, abort.

World runs the shipped script with a small interpreter that refuses every command it does not know, and complains when
a spirit or minister is removed that is not there or added twice. Effects of other files are only recorded.
"""

from __future__ import annotations

import json
import re
import unittest
from copy import deepcopy
from datetime import datetime, timedelta
from itertools import product
from pathlib import Path

from tools.dhge_start_gate import Fold
from tools.pdx_parser import children_of, first_scalar, get_nodes, parse_text, strip_quotes, walk_nodes
from tools.test_v650_guards_1938 import BASE, MOD, OLD_STARTS, S38, STARTS, definitions, tree

STATE = "common/scripted_effects/DHGE_s38_state_effects.txt"
DEBT = "common/scripted_effects/DHGE_s38_debt_effects.txt"
OPENING = "common/scripted_effects/DHGE_s38_cg_effects.txt"
TOPBAR = "common/scripted_effects/_Narratives_scripted_effects.txt"
HOOK = "common/on_actions/DHGE_zz_s38_night_on_actions.txt"
IDEAS = "common/ideas/DHGE_s38_plot_ideas.txt"
PEOPLE = "common/characters/GER.txt"
MINISTERS = "common/characters/DHGE_v320_cabinet_ministers.txt"  # many countries; Rust is the Nazi among the Germans
RUST = "DHGE_v320_GER_bernhard_rust_adv"
STORY = Path(__file__).resolve().parent / "data/s38_first_night.json"
OBEY = ("DHGE_s38_obey_low", "DHGE_s38_obey_mid", "DHGE_s38_obey_high")
OUTCOMES = ("alive", "killed", "escaped")
REMOVED = {"GER_Rudolf_Hess_Deputy", "GER_Joachim_von_Ribbentrop_FM", "GER_Wilhelm_Frick_MoS",
           "GER_Hermann_Goring_CoAir", "GER_Wilhelm_Keitel_CoStaff"}
# Hidden event -> story time, contract section 3
CLOCK = {
    900: "28 11", 902: "29 2", 903: "29 4", 909: "29 12", 906: "29 17", 907: "29 19", 908: "30 0", 917: "30 5",
    919: "30 6", 920: "30 9", 921: "1 12", 922: "2 12", 923: "3 12", 924: "4 12", 925: "5 12", 926: "6 12",
    910: "7 1",
}


def scalar(node):
    return strip_quotes(node.value) if isinstance(node.value, str) else None


def blocks(rel: str) -> dict[str, list]:
    return {n.key: n.value for n in tree(MOD, rel) if n.key and isinstance(n.value, list)}


def advisers(root: Path) -> dict[str, list]:
    """idea token -> its "available"; an empty list when it has none."""
    found = {}
    for rel in (PEOPLE, MINISTERS):
        for person in children_of(next(n for n in tree(root, rel) if n.key == "characters")):
            for role in get_nodes(children_of(person), "advisor"):
                gate = get_nodes(role.value, "available")
                found[first_scalar(role.value, "idea_token")] = gate[0].value if gate else []
    return found


def ideas(rel: str) -> dict[str, list]:
    top = next(n for n in tree(MOD, rel) if n.key == "ideas")
    return {i.key: i.value for group in top.value for i in children_of(group) if i.key}


def start_of_1938() -> list:
    history = tree(MOD, "history/countries/GER - Germany.txt")
    dated = next(n for n in history if n.key == "1938.9.28")
    return next(n for n in dated.value if n.key == "if").value


class World:
    """Germany on 28 September 1938."""

    def __init__(self, start=S38, ai=False):
        self.start, self.ai = (*start, 8), ai
        self.vars: dict[str, float] = {}
        self.temp: dict[str, float] = {}
        self.flags: set[str] = set()
        self.global_flags: set[str] = set()
        self.booked: list[tuple[str, int]] = []
        self.calls: list[tuple] = []
        self.damaged: list[dict] = []
        self.songs: list[str] = []
        self.balance = True
        self.party, self.leader, self.support = "fascist", "GER_Adolf_Hitler", {}
        self.tree, self.people, self.portrait = "GER_fascist", {"GER_Adolf_Hitler", "GER_Erwin_von_Witzleben"}, {}
        block = start_of_1938()
        self.ideas = {n.value or n.key for added in get_nodes(block, "add_ideas") for n in added.value}
        self.done = {scalar(n) for n in get_nodes(block, "unlock_national_focus")}
        self.effects = blocks(STATE) | blocks(DEBT) | blocks(OPENING) | blocks(TOPBAR)
        self.triggers = {n.key: n.value for rel in ("common/scripted_triggers/DHGE_scenario_triggers.txt",
                                                    "common/scripted_triggers/_General_scripted_triggers.txt")
                         for n in tree(MOD, rel) if n.key and isinstance(n.value, list)}

    # -- conditions

    def number(self, word) -> float:
        try:
            return float(word)
        except ValueError:
            return self.temp.get(word, self.vars.get(word, 0.0))

    def met(self, nodes) -> bool:
        return all(self.one(n) for n in nodes)

    def one(self, n) -> bool:
        key, value = n.key, n.value
        if key in ("AND", "OR", "NOT"):
            results = [self.one(x) for x in value]
            return {"AND": all, "OR": any, "NOT": lambda r: not any(r)}[key](results)
        if key == "check_variable":
            (test,) = value
            left, right = self.number(test.key), self.number(test.value)
            return {"<": left < right, ">": left > right, "=": left == right}[test.op]
        if key == "has_start_date":
            then = tuple(int(x) for x in value.split("."))
            return self.start < then if n.op == "<" else self.start > then
        if key == "has_power_balance":
            return self.balance
        value = strip_quotes(value)
        if key in self.triggers:
            return self.met(self.triggers[key]) == (value == "yes")
        return {
            "always": lambda: value == "yes",
            "is_ai": lambda: self.ai == (value == "yes"),
            "original_tag": lambda: value == "GER",
            "has_global_flag": lambda: value in self.global_flags,
            "has_country_flag": lambda: value in self.flags,
            "has_idea": lambda: value in self.ideas,
            "has_character": lambda: value in self.people,
            "has_government": lambda: value == self.party,
            "has_completed_focus": lambda: value in self.done,
            "has_war_with": lambda: False,
            "has_country_leader": lambda: False,  # only a minister under Strasser asks
            "is_country_leader": lambda: self.leader == "GER_Adolf_Hitler",  # only Hitler's own roles ask
        }[key]()

    # -- effects

    def run(self, nodes):
        taken = False
        for n in nodes:
            if n.key in ("if", "else_if", "else"):
                if n.key == "if":
                    taken = False
                if not taken and self.met(next((x.value for x in n.value if x.key == "limit"), [])):
                    taken = True
                    self.run([x for x in n.value if x.key != "limit"])
            else:
                self.do(n)

    def call(self, name: str):
        self.run(self.effects[name])

    def do(self, n):
        key, value = n.key, n.value
        if key in self.effects and value == "yes":
            return self.call(key)
        if key == "log":
            return None
        if isinstance(value, str) and re.fullmatch(r"(DHGE_\w+|remove_active_faction|change_faction_\w+|"
                                                   r"remove_possible_\w+|mark_focus_tree_layout_dirty)", key):
            self.calls.append((key, dict(self.temp), tuple(sorted(self.global_flags))))
            return None
        return getattr(self, "do_" + key)(value)

    def _change(self, store, block, how):
        (n,) = block
        store[n.key] = how(self.number(n.key), self.number(n.value))

    def do_set_variable(self, v): self._change(self.vars, v, lambda _old, new: new)
    def do_add_to_variable(self, v): self._change(self.vars, v, lambda old, new: old + new)
    def do_set_temp_variable(self, v): self._change(self.temp, v, lambda _old, new: new)
    def do_subtract_from_temp_variable(self, v): self._change(self.temp, v, lambda old, new: old - new)

    def _clamp(self, store, block):
        name, low, high = (first_scalar(block, k) for k in ("var", "min", "max"))
        store[name] = max(min(self.number(name), self.number(high)), self.number(low))

    def do_clamp_variable(self, v): self._clamp(self.vars, v)
    def do_clamp_temp_variable(self, v): self._clamp(self.temp, v)
    def do_set_country_flag(self, v): self.flags.add(v)
    def do_clr_country_flag(self, v): self.flags.discard(v)
    def do_set_global_flag(self, v): self.global_flags.add(v)

    def do_scoped_play_song(self, v): self.songs.append(strip_quotes(v))

    def do_country_event(self, v):
        self.booked.append((first_scalar(v, "id"), int(first_scalar(v, "hours", "0"))))

    def do_add_ideas(self, v):
        assert v not in self.ideas, f"{v} is already there"
        self.ideas.add(v)

    def do_remove_ideas(self, v):
        assert v in self.ideas, f"{v} is not there"
        self.ideas.remove(v)

    do_activate_advisor, do_deactivate_advisor = do_add_ideas, do_remove_ideas

    def do_delete_units(self, v): self.damaged.append({n.key: strip_quotes(scalar(n)) for n in v})

    def do_create_unit(self, v): self.damaged.append({n.key: strip_quotes(scalar(n)) for n in v})

    def do_capital_scope(self, v): self.run(v)

    def do_set_politics(self, v):
        self.party, self.leader = first_scalar(v, "ruling_party"), None
        self.elections = first_scalar(v, "elections_allowed")

    def do_set_popularities(self, v): self.support = {n.key: int(n.value) for n in v}

    def do_set_portraits(self, v):
        self.portrait[first_scalar(v, "character")] = strip_quotes(first_scalar(get_nodes(v, "civilian")[0].value, "large"))

    def do_add_country_leader_role(self, v):
        role = get_nodes(v, "country_leader")[0].value
        assert first_scalar(v, "promote_leader") == "yes" and first_scalar(role, "ideology") == "military_dictatorship"
        self.leader = first_scalar(v, "character")

    def do_retire_character(self, v): self.people.remove(v)

    def do_remove_power_balance(self, v):
        assert self.balance
        self.balance = False

    def do_set_power_balance(self, v): self.balance = True

    def do_load_focus_tree(self, v):
        self.tree, self.done = first_scalar(v, "tree"), set()

    def do_complete_national_focus(self, v): self.done.add(v)

    # -- shorthand

    def called(self, name: str) -> list[dict]:
        return [temp for key, temp, _flags in self.calls if key == name]


def after_coup(outcome="alive", *flags) -> World:
    w = World()
    w.call("DHGE_s38_init_effect")
    w.flags |= {f"DHGE_s38_outcome_{outcome}", *(f"DHGE_s38_{f}" for f in flags)}
    w.vars.update(DHGE_s38_at=11, DHGE_s38_due=11)
    w.call("DHGE_s38_coup_settle_effect")
    return w


class TestStart(unittest.TestCase):
    def hook(self, **kw) -> World:
        w = World(**kw)
        startup = get_nodes(get_nodes(tree(MOD, HOOK), "on_actions")[0].value, "on_startup")[0]
        (country,) = get_nodes(startup.value, "effect")[0].value
        self.assertEqual(country.key, "GER")  # nothing may run in the outermost scope
        w.run(country.value)
        return w

    def test_only_a_human_germany_of_1938(self):
        self.assertTrue(self.hook().booked)
        for start, ai in [(S38, True), *((s, ai) for s in OLD_STARTS for ai in (True, False))]:
            w = self.hook(start=start, ai=ai)
            self.assertEqual((w.vars, w.booked, w.calls, w.flags, w.songs), ({}, [], [], set(), []), (start, ai))

    def test_clock(self):
        w = self.hook()
        start = datetime(1938, 9, 28, 8)
        got = {}
        for name, hours in w.booked:
            when = start + timedelta(hours=hours)
            got[int(name.removeprefix("DHGE_s38_ger."))] = f"{when.day} {when.hour}"
        self.assertEqual(got, CLOCK)
        self.assertEqual(len(w.booked), len(CLOCK))

    def test_the_first_window_opens_last(self):
        w = self.hook()
        self.assertEqual(w.calls, [])  # it waits for the end of the opening
        w.call("DHGE_s38_cg_close_effect")
        self.assertEqual([c[0] for c in w.calls], ["DHGE_s38_advance_effect"])
        self.assertEqual([w.vars["DHGE_s38_" + k] for k in ("due", "at", "open")], [9, 0, 0])
        self.assertFalse(w.global_flags)

    @unittest.skipUnless(STORY.is_file(), "the approved text is not in tools/data yet")
    def test_numbers_of_the_approved_text(self):
        wanted = {k: v for k, v in json.loads(STORY.read_text(encoding="utf-8"))["vars"].items()
                  if isinstance(v, (int, float)) and not isinstance(v, bool) and k not in ("debt", "pp")}
        self.assertGreaterEqual(len(wanted), 15)
        got = self.hook().vars
        self.assertEqual({k: got.get("DHGE_s38_" + k) for k in wanted}, wanted)
        self.assertEqual([got[f"DHGE_s38_r{i}"] for i in range(1, 10)], [2] + [0] * 8)


class TestNamesOfOthers(unittest.TestCase):
    def test_every_event_effect_and_focus_exists(self):
        used = [n for rel in (STATE, DEBT) for n in walk_nodes(tree(MOD, rel))]
        effects = {n.key for f in (MOD / "common/scripted_effects").glob("*.txt")
                   for n in parse_text(f.read_text(encoding="utf-8-sig")) if n.key}
        self.assertEqual({n.key for n in used if n.key and n.value == "yes" and "effect" in n.key} - effects, set())
        events = {}
        for f in (MOD / "events").glob("DHGE_s38_ger_*.txt"):
            events |= {first_scalar(n.value, "id"): n.value for n in tree(MOD, f"events/{f.name}") if n.key == "country_event"}
        for name in {first_scalar(n.value, "id") for n in used if n.key == "country_event"}:
            self.assertEqual(first_scalar(events[name], "hidden"), "yes", name)
        trees = [n.value for n in tree(MOD, "common/national_focus/DHGE_GER_sep38_focus.txt") if n.key == "focus_tree"]
        self.assertEqual(first_scalar(trees[0], "id"), "DHGE_GER_sep38")
        self.assertIn("DHGE_GER_s38_root", {first_scalar(f.value, "id") for f in get_nodes(trees[0], "focus")})


class TestGovernment(unittest.TestCase):
    @staticmethod
    def cases():
        for outcome, signed, gestapo, goring, silent in product(OUTCOMES, *[(False, True)] * 4):
            if silent and outcome != "killed":
                continue
            flags = [n for n, on in (("signed_yes", signed), ("gestapo_yes", gestapo), ("goring_yes", goring),
                                     ("after_silent", silent)) if on]
            yield outcome, set(flags)

    def test_result(self):
        before = World().ideas
        self.assertLessEqual(REMOVED | {"GER_Racial_Theories", "GER_Gestapo_2"}, before)
        for outcome, flags in self.cases():
            with self.subTest(outcome=outcome, flags=flags):
                w = after_coup(outcome, *flags)
                self.assertEqual((w.party, w.elections, w.leader), ("authoritarian", "no", "GER_Erwin_von_Witzleben"))
                self.assertEqual(w.support, {"fascist": 62, "authoritarian": 28, "democratic": 5, "socialist": 4, "communist": 1})
                gone = REMOVED | {"GER_The_Hitler_Generation", "GER_Great_General_Staff_OKW", "GER_Gestapo_2", "GER_Racial_Theories"}
                new = {"GER_Franz_Halder_CoStaff", "DHGE_s38_racial_laws", "DHGE_s38_obey_low"}
                if "signed_yes" not in flags:
                    gone = gone | {"GER_Walther_von_Brauchitsch_CoArmy"}
                    new = new | {"GER_Erwin_von_Witzleben_CoArmy"}
                self.assertEqual(w.ideas, before - gone | new)
                self.assertFalse(w.balance)
                self.assertEqual((w.tree, w.done), ("DHGE_GER_sep38", {"DHGE_GER_s38_root"}))
                self.assertEqual("GER_Adolf_Hitler" in w.people, outcome != "killed" or "after_silent" in flags)
                ss = (1 if "gestapo_yes" in flags else 2) + (outcome == "killed")
                self.assertEqual(w.vars["DHGE_s38_ss_stage"], ss)
                self.assertEqual(w.vars["DHGE_s38_gor_stage"], 0 if "goring_yes" in flags else 1)
                self.assertEqual([t["faction_id"] for t in w.called("remove_active_faction")], [29])
                for effect, amount in (("change_faction_influence", "influence_to_add"), ("change_faction_loyalty", "loyalty_to_add")):
                    (temp,) = w.called(effect)
                    self.assertEqual(temp["faction_id"], 17)
                    self.assertLess(temp[amount], 0)
                self.assertEqual(len(w.called("DHGE_s38_start_m1_effect")), 1)
                self.assertFalse(w.called("DHGE_fire_super_event_81"))

    def test_nobody_in_office_is_invalid(self):
        """The engine drops a minister or spirit whose "available" is false, and the old tree's marks are gone."""
        roles = advisers(MOD)
        spirits = ideas("common/ideas/GER.txt") | ideas(IDEAS)
        for outcome, flags in self.cases():
            w = after_coup(outcome, *flags)
            for name in w.ideas:
                gate = roles.get(name)
                if gate is None and name in spirits:
                    gate = [x for g in get_nodes(spirits[name], "available") for x in g.value]
                if name == "GER_Wilhelm_Canaris_HoI":  # never in office: needs a democratic government
                    continue
                if gate is not None:
                    self.assertTrue(w.met(gate), (name, outcome, flags))

    def test_any_nazi_the_player_hired_before_is_dismissed(self):
        roles = advisers(MOD)
        w = World()
        closed_after = {t for t, gate in roles.items() if any(n.value == "yes" and n.key == "DHGE_s38_coup_done"
                        for x in gate if x.key == "NOT" for n in x.value)}
        self.assertLessEqual(REMOVED | {RUST}, closed_after)
        w.call("DHGE_s38_init_effect")
        w.ideas |= closed_after
        w.flags |= {"DHGE_s38_outcome_alive"}
        w.call("DHGE_s38_coup_settle_effect")
        self.assertFalse(w.ideas & closed_after)
        for token in closed_after:
            self.assertFalse(w.met(roles[token]), token)

    def test_runs_once_and_only_after_a_success(self):
        w = after_coup("killed", "gestapo_yes")
        copy = deepcopy(w.__dict__)
        w.call("DHGE_s38_coup_settle_effect")
        self.assertEqual((w.ideas, w.vars, w.calls), (copy["ideas"], copy["vars"], copy["calls"]))
        for flags in (set(), {"DHGE_s38_outcome_abort"}):
            w = World()
            before = set(w.ideas)
            w.flags |= flags
            w.call("DHGE_s38_coup_settle_effect")
            self.assertEqual((w.ideas, w.tree, w.party, w.global_flags, w.calls), (before, "GER_fascist", "fascist", set(), []))

    def test_the_failed_chase_costs_the_division_of_potsdam(self):
        """.13.a says so. The template is that of the order of battle, and it is paid once, wherever the division stands."""
        self.assertEqual(after_coup("escaped").damaged, [])
        w = after_coup("escaped", "div23_hurt")
        w.call("DHGE_s38_coup_settle_effect")
        gone, back = w.damaged
        self.assertEqual(gone["disband"], "no")  # its men and rifles do not go back to the stockpile
        orders = tree(MOD, "history/units/DHGE_1938_GER.txt")
        old = [n.value for top in orders for n in walk_nodes([top]) if n.key == "division"
               and strip_quotes(first_scalar(n.value, "division_template") or "") == gone["division_template"]]
        (old,) = old  # one division has this template, so nothing else leaves the map
        self.assertEqual((back["owner"], back["prioritize_location"]), ("GER", first_scalar(old, "location")))
        said = back["division"].replace('\\"', '"')
        self.assertIn(f'division_template = "{gone["division_template"]}"', said)
        left = float(re.search(r"start_equipment_factor = ([\d.]+)", said).group(1))
        self.assertTrue(0 < left < float(first_scalar(old, "start_equipment_factor")))
        men = float(re.search(r"start_manpower_factor = ([\d.]+)", said).group(1))
        self.assertTrue(0 < men < 1)  # the strength bar counts men, not rifles

    def test_no_damage_filter_the_engine_drops(self):
        """HOI4 1.20 documents `template` for damage_units, but reports it as an unexpected token and hits every unit."""
        for path in sorted((MOD / "common").rglob("*.txt")) + sorted((MOD / "events").glob("*.txt")):
            if "damage_units" not in path.read_text("utf-8-sig", errors="replace"):
                continue
            for top in tree(MOD, path.relative_to(MOD).as_posix()):
                for n in walk_nodes([top]):
                    if n.key == "damage_units" and isinstance(n.value, list):
                        self.assertNotIn("template", [x.key for x in n.value], path.name)

    def test_a_secret_death_ends_later(self):
        w = after_coup("killed", "after_silent")
        w.call("DHGE_s38_hitler_dead_effect")
        self.assertNotIn("GER_Adolf_Hitler", w.people)
        w.call("DHGE_s38_hitler_dead_effect")
        w = after_coup("escaped")
        w.call("DHGE_s38_hitler_dead_effect")
        self.assertIn("GER_Adolf_Hitler", w.people)


@unittest.skipUnless((BASE / PEOPLE).is_file(), "needs the frozen v6.4.0 scripts")
class TestOtherStarts(unittest.TestCase):
    def test_ministers_read_the_same(self):
        for rel in (PEOPLE, MINISTERS):
            for start, flags in [*((s, {}) for s in OLD_STARTS), (S38, {"DHGE_s38_coup_succeeded": False})]:
                old = Fold(start, definitions(BASE), flags).file(rel, tree(BASE, rel))
                new = Fold(start, definitions(MOD), flags).file(rel, tree(MOD, rel))
                self.assertEqual(old, new, (rel, start))
            coup = Fold(S38, definitions(MOD), {"DHGE_s38_coup_succeeded": True}).file(rel, tree(MOD, rel))
            self.assertNotEqual(old, coup, rel)

    def test_new_triggers(self):
        defs = definitions(MOD)
        for name, flag in (("DHGE_s38_coup_done", "DHGE_s38_coup_succeeded"), ("DHGE_s38_plot_failed", "DHGE_s38_plot_aborted")):
            ((body),) = defs.triggers[name]
            for start in OLD_STARTS:
                self.assertIs(Fold(start, defs, {flag: True}).join(body), False)
            for on in (True, False):
                self.assertIs(Fold(S38, defs, {flag: on}).join(body), on)
        self.assertTrue(STARTS["DHGE_start_1938"]((*S38, 12)))


class TestNumbers(unittest.TestCase):
    def test_spirits_follow_the_numbers(self):
        w = after_coup()
        for obey, wanted in ((-20, 0), (39, 0), (40, 1), (69, 1), (70, 2), (130, 2), (55, 1), (5, 0), (90, 2)):
            for credit in (29, 30, 5, 80):
                w.vars.update(DHGE_s38_obey=obey, DHGE_s38_credit=credit)
                dirty = w.vars["DHGE_s38_dirty"]
                w.call("DHGE_s38_refresh_effect")
                self.assertEqual([i for i in OBEY if i in w.ideas], [OBEY[wanted]], obey)
                self.assertEqual("DHGE_s38_credit_low" in w.ideas, credit < 30, credit)
                self.assertEqual(w.vars["DHGE_s38_obey"], min(max(obey, 0), 100))
                self.assertGreater(w.vars["DHGE_s38_dirty"], dirty)

    def test_no_spirit_after_the_handover(self):
        for obey in (20, 50, 80):
            w = after_coup()
            w.ideas -= {*OBEY, "DHGE_s38_credit_low"}
            w.flags.add("DHGE_s38_table_closed")
            w.vars |= {"DHGE_s38_obey": obey, "DHGE_s38_credit": 10}
            w.call("DHGE_s38_refresh_effect")
            self.assertFalse(w.ideas & {*OBEY, "DHGE_s38_credit_low"})

    def test_no_spirit_before_the_coup(self):
        w = World()
        w.call("DHGE_s38_init_effect")
        before = set(w.ideas)
        w.vars.update(DHGE_s38_leak=130, DHGE_s38_seat_ost=-4, DHGE_s38_credit=10)
        w.call("DHGE_s38_refresh_effect")
        self.assertEqual(w.ideas, before)
        self.assertEqual((w.vars["DHGE_s38_leak"], w.vars["DHGE_s38_seat_ost"]), (100, 0))

    def test_credit_gains_stop_at_forty(self):
        w = World()
        w.call("DHGE_s38_init_effect")
        story = ((8, 48), (-5, 43), (30, 73), (5, 75), (5, 75), (-20, 55), (3, 55), (0, 55))
        for change, wanted in story:
            w.temp["DHGE_s38_credit_change"] = change
            w.call("DHGE_s38_credit_up_effect")
            self.assertEqual(w.vars["DHGE_s38_credit"], wanted, change)
        self.assertEqual(w.vars["DHGE_s38_credit_gain"], 40)
        w.call("DHGE_s38_credit_up_effect")  # without a new amount
        self.assertEqual(w.vars["DHGE_s38_credit"], 55)

    def test_effects_of_the_spirits(self):
        """Design book 4.1; the racial laws keep the numbers of the spirit they replace."""
        own = ideas(IDEAS)

        def modifier(body):
            return {n.key: float(n.value) for n in get_nodes(body, "modifier")[0].value}
        self.assertEqual({k: modifier(v) for k, v in own.items() if k != "DHGE_s38_racial_laws"}, {
            "DHGE_s38_obey_low": {"army_org_factor": -0.12, "stability_factor": -0.08},
            "DHGE_s38_obey_mid": {"army_org_factor": -0.05, "political_power_factor": -0.1},
            "DHGE_s38_obey_high": {},
            "DHGE_s38_credit_low": {"trade_opinion_factor": -0.15},
        })
        self.assertEqual(modifier(own["DHGE_s38_racial_laws"]), modifier(ideas("common/ideas/GER.txt")["GER_Racial_Theories"]))


class TestSuperEvent(unittest.TestCase):
    def fired(self, outcome, at, due, window) -> bool:
        w = after_coup(outcome)
        w.vars.update(DHGE_s38_at=at, DHGE_s38_due=due, DHGE_s38_open=window)
        w.call("DHGE_s38_refresh_effect")
        return bool(w.called("DHGE_fire_super_event_81"))

    def test_waits_for_an_empty_queue(self):
        for at, due, window, wanted in (
            (12, 12, 0, False), (17, 17, 0, False), (18, 18, 19, False),  # the windows of the night and the border
            (19, 19, 0, True),                                            # the option of .20
            (19, 20, 0, False), (20, 22, 0, False),                       # the next one opens in the same moment
            (19, 20, 20, False), (22, 22, 0, True),                       # a slow player: the tick of Monday
        ):
            for outcome in OUTCOMES:
                self.assertIs(self.fired(outcome, at, due, window), wanted and outcome != "escaped", (outcome, at, due, window))


class TestAbort(unittest.TestCase):
    def test_everything_stays_and_the_queue_is_shut(self):
        w = World()
        w.call("DHGE_s38_debt_init_effect")
        w.call("DHGE_s38_init_effect")
        before = set(w.ideas), set(w.done), len(w.calls)
        w.flags.add("DHGE_s38_outcome_abort")
        w.vars.update(DHGE_s38_leak=70, DHGE_s38_at=11, DHGE_s38_due=11)
        w.call("DHGE_s38_abort_effect")
        self.assertEqual((w.ideas, w.done, len(w.calls)), before)
        self.assertEqual((w.party, w.leader, w.tree, w.balance), ("fascist", "GER_Adolf_Hitler", "GER_fascist", True))
        self.assertIn("DHGE_s38_plot_aborted", w.global_flags)
        self.assertFalse(w.flags & {"DHGE_v470_mefo_resolved", "DHGE_ger_fc_crunch_fired"})  # the old debt system runs again
        self.assertGreaterEqual(w.vars["DHGE_s38_at"], 26)
        self.assertEqual((w.vars["DHGE_s38_at"], w.vars["DHGE_s38_open"]), (w.vars["DHGE_s38_due"], 0))
        self.assertEqual(w.vars["DHGE_ger_mefo_debt"], 72)
        w.flags.add("DHGE_s38_outcome_alive")
        w.call("DHGE_s38_coup_settle_effect")
        self.assertEqual(w.party, "fascist")

    def test_not_after_a_success(self):
        w = after_coup()
        w.call("DHGE_s38_abort_effect")
        self.assertNotIn("DHGE_s38_plot_aborted", w.global_flags)
        self.assertFalse(w.balance)


class TestTextsAndPictures(unittest.TestCase):
    def test_texts(self):
        wanted = {k + end for k in ideas(IDEAS) for end in ("", "_desc")}
        for language in ("simp_chinese", "english"):
            raw = (MOD / f"localisation/{language}/DHGE_s38_state_l_{language}.yml").read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
            entries = dict(re.findall(r'^ (\w+):0 "(.+)"$', raw.decode("utf-8-sig").replace("\r\n", "\n"), re.M))
            self.assertEqual(set(entries), wanted)
            if language == "english":
                self.assertFalse(re.search(r"[\u3000-\u9fff]", "".join(entries.values())))

    def test_pictures_are_registered(self):
        sprites = {strip_quotes(n.value) for f in (MOD / "interface").glob("_[IL]*.gfx")
                   for n in walk_nodes(parse_text(f.read_text(encoding="utf-8-sig", errors="replace")))
                   if n.key == "name" and isinstance(n.value, str)}
        for name, body in ideas(IDEAS).items():
            self.assertIn("GFX_idea_" + first_scalar(body, "picture"), sprites, name)
        self.assertIn(after_coup().portrait["GER_Erwin_von_Witzleben"], sprites)


if __name__ == "__main__":
    unittest.main()
