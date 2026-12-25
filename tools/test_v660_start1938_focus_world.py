"""Own focus trees, startup order and texts of the world outside Europe at the 1938 start.

Reads the table of tools/build_start1938_startup.py and the files of mod/. The old starts are compared with v6.4.0 by
test_v650_guards_1938.py; here they only stand next to 1938 to show that a check can tell them apart.
"""
from __future__ import annotations

import re
import unittest
from contextlib import contextmanager
from dataclasses import replace
from functools import lru_cache

from tools import build_start1938_startup as gen
from tools import start1938_asia, start1938_spain
from tools import test_v650_start1938_countries as countries_test
from tools.pdx_parser import children_of, first_scalar, get_nodes, parse_text, strip_quotes
from tools.test_v650_guards_1938 import FOC, MOD, OA, OLD_STARTS, S38, field, find, fold, startup_words
from tools.test_v650_start1938_startup import country, hook, pairs

CALLS = OA + "DHGE_zz_s38_world_on_actions.txt"
EVENTS = MOD / "events/DHGE_s38_world_events.txt"
OWN = gen.OWN_TREES
# Flags that a finished focus of the table sets with a delay, through a decision or an event.
FROM_EVENTS = {"CHI": ("DHGE_CHI_jiangyin_plan_ready", "DHGE_CHI_burma_survey_done")}
# Moved by the rewards and left out: marks that make a window redraw, seats that the parliament counts itself, and the
# German arms trade, which Berlin ended in 1938.
NOT_IN_THE_TABLE = {"DHGE_coalition_dirty", "DHGE_parliament_dirty", "DHGE_parl_total_seats", "DHGE_man_gui_dirty",
                    "DHGE_chi_hapro_level"}
YEAR = re.compile(r"一九[三四]\S年?|(?<!\d)19[34](?!8)\d(?!\d)")
# Focuses gated for 1938: (file, focus, before the event, after it). A state is one the country holds or has lost.
GATES = [
    ("chi", "DHGE_CHI_v23_renovate_kiangnan_dockyard", {"states": set()}, {"states": {"868"}}),
    ("chi", "DHGE_CHI_act2_british_stabilization", {"today": (1940, 9, 30)}, {"today": (1940, 10, 1)}),
    ("chi", "DHGE_CHI_act2_flying_tigers_avg", {"today": (1941, 10, 31)}, {"today": (1941, 11, 1)}),
    ("chi", "DHGE_CHI_act2_xue_yue_changsha", {"today": (1939, 9, 13)}, {"today": (1939, 9, 14), "states": set()}),
    ("chi", "DHGE_CHI_act2_zaoyi_winter_off", {"today": (1940, 4, 3)}, {"today": (1940, 4, 4)}),
    ("chi", "DHGE_CHI_act2_second_changsha_iron", {"today": (1941, 9, 6)}, {"today": (1941, 9, 7)}),
    ("chi", "DHGE_CHI_act2_united_front_friction", {"today": (1940, 10, 18)}, {"today": (1940, 10, 19)}),
    ("prc", "DHGE_PRC_hundred_regiments", {"today": (1940, 7, 31)}, {"today": (1940, 8, 1)}),
    ("prc", "DHGE_PRC_huangqiao_jiangbei_expansion", {"today": (1940, 8, 31)}, {"today": (1940, 9, 1)}),
    ("spa", "DHGE_SPA_catalonia_final_offensive", {"today": (1938, 11, 15)}, {"today": (1938, 11, 16)}),
    ("spa", "DHGE_SPA_casado_national_council_crisis", {"today": (1939, 1, 31)}, {"today": (1939, 2, 1)}),
    ("spa", "DHGE_SPA_law_of_political_responsibilities", {"today": (1939, 1, 31)}, {"today": (1939, 2, 1)}),
    ("spa", "DHGE_SPA_republican_amnesty_tribunals", {"war": True}, {"war": False}),
    ("spa", "DHGE_SPA_v23_rif_protectorate_charter", {"states": {"699"}}, {"states": {"290"}}),
    ("spa", "DHGE_SPA_v23_rif_protectorate_charter", {"rif": False}, {"rif": True}),
    ("spa", "DHGE_SPA_v23_saguia_el_hamra_outposts", {"states": {"290"}}, {"states": {"699"}}),
    ("spa", "DHGE_SPA_v23_saguia_el_hamra_outposts", {"rif": False}, {"rif": True}),
    ("spa", "DHGE_SPA_v23_toledo_infantry_academy", {"states": set()}, {"states": {"175"}}),
    ("spa", "DHGE_SPA_v23_bilbao_submarine_yard", {"states": set()}, {"states": {"776"}}),
    ("spa", "DHGE_SPA_v290_cnt_barcelona_collectives", {"nationalist": True}, {"nationalist": False}),
    ("spa", "DHGE_SPA_v290_cnt_aragon_communes", {"nationalist": True}, {"nationalist": False}),
]
# What the older starts ask as well.
IN_EVERY_START = {"DHGE_CHI_act2_zaoyi_winter_off": ("date", ">", "1938.12.31")}


@contextmanager
def patched(module, **values):
    old = {name: getattr(module, name) for name in values}
    for name, value in values.items():
        setattr(module, name, value)
    try:
        yield
    finally:
        for name, value in old.items():
            setattr(module, name, value)


def home(tag: str) -> str:
    """The country whose files say what it is on the first day: the Nationalists split off from Spain."""
    return "SPA" if tag == "SPN" else tag


@lru_cache(maxsize=None)
def body(tag: str) -> list:
    """The 1938 block, with the lines of the batch modules also while the generator does not know them yet."""
    old = countries_test.bodies().get(tag, "")
    new = [line for module in (start1938_asia, start1938_spain) for line in module.bodies().get(tag, [])]
    return parse_text(old if all(line in old for line in new) else "\n".join([old, *new]))


class Weeks(countries_test.FirstWeeks):
    """What a country can certainly choose, with the flags and spirits its startup effect gives.

    FirstWeeks counts a condition that the files do not settle as possible; here it counts as closed.
    """

    PEACE = countries_test.FirstWeeks.PEACE - {"has_war", "has_war_with", "has_civil_war"}
    ENEMY = {"JAP": "CHI PRC", "MAN": "CHI PRC", "CHI": "JAP", "PRC": "JAP", "SPA": "SPN", "SPN": "SPA"}

    def __init__(self, name: str, done: list[str] | None = None):
        self.name, self.own = name, OWN[name]
        given = parse_text("\n".join([*(f"set_country_flag = {flag}" for flag in self.own.flags.split()),
                                      f"add_ideas = {{ {self.own.ideas} }}"]))
        with patched(countries_test, body=lambda tag: [*body(tag), *given],
                     TREES={**countries_test.TREES, home(name): self.own.tree}):
            super().__init__(home(name), self.own.focuses() if done is None else done)

    def first_day(self, fields):
        with patched(self, every=lambda nodes, day: super(Weeks, self).every(nodes, day) is True):
            return super().first_day(fields)

    def holds(self, node, day):
        value = strip_quotes(node.value) if isinstance(node.value, str) else node.value
        if node.key == "has_war":
            return value == "yes"
        if node.key == "has_war_with":
            return value in self.ENEMY[self.name].split()
        if node.key == "has_cosmetic_tag":
            return value == self.name == "SPN"
        if node.key == "RIF" and [(n.key, n.value) for n in children_of(node)] == [("is_subject_of", "ROOT")]:
            return self.name == "SPN"
        if node.key == "has_country_flag" and value in self.own.drop_flags.split():
            return False
        # The setup effect of the Nationalists takes the government of the Republic away.
        if node.key == "has_idea" and self.name == "SPN" and value == "SPA_Juan_Negrin_Deputy":
            return False
        if node.key == "has_completed_focus" and (end := self.finished(value)) is not None:
            return end <= day
        if node.key == "if":  # the gates: a condition for the start, then what it asks for
            limits = [n for block in get_nodes(value, "limit") for n in children_of(block)]
            asked = super().every(limits, day)
            return asked and super().every([n for n in value if n.key != "limit"], day) if asked is not False else True
        return super().holds(node, day)

    def choices(self, days: int) -> list[int]:
        """Number of open focuses each time the country has to choose, when it always takes the first in the tree."""
        self.start, out, day = {}, [], 0
        while day <= days:
            with patched(countries_test, WINDOW=day):
                free = [name for name in countries_test.tree_members(self.own.tree) if name not in self.done
                        and self.open_on(name, day)]
            out.append(len(free))
            if not free:
                break
            self.done.add(free[0])
            day += cost(free[0])
        return out

    def open_on(self, name: str, day: int) -> bool:
        fields = countries_test.focuses()[name]
        if any(self.done & group for group in focus_groups(name, "mutually_exclusive")):
            return False
        if any(not self.done & group for group in focus_groups(name, "prerequisite")):
            return False
        conditions = [n for key in ("allow_branch", "available") for block in get_nodes(fields, key) for n in children_of(block)]
        return super().every(conditions, day) is True


weeks = lru_cache(maxsize=None)(Weeks)


def focus_groups(name: str, key: str) -> list[set[str]]:
    return [{strip_quotes(n.value) for n in children_of(group) if n.key == "focus"}
            for group in get_nodes(countries_test.focuses()[name], key)]


def without_prerequisite(own: gen.OwnTree) -> set[str]:
    done = set(own.focuses())
    return {name for name in done if any(not group & done for group in focus_groups(name, "prerequisite"))}


def excluded(own: gen.OwnTree) -> set[str]:
    done = set(own.focuses())
    return {name for name in done if any(group & done for group in focus_groups(name, "mutually_exclusive"))}


class Rewards:
    """Adds up the variables that the rewards of the finished focuses change, in the order of the table."""

    def __init__(self, tag: str):
        self.values = start_values(home(tag))
        self.temp: dict[str, float] = {}
        self.flags = set(FROM_EVENTS.get(tag, ()))
        self.unsettled: set[str] = set()
        self.balance = 0.0
        for name in OWN[tag].focuses():
            for reward in get_nodes(countries_test.focuses()[name], "completion_reward"):
                self.run(children_of(reward), 0)

    def value(self, raw: str) -> float:
        got = number(raw)
        return got if got is not None else self.temp.get(raw, self.values.get(raw, 0))

    def test(self, nodes) -> bool | None:
        results = []
        for node in nodes:
            if node.key == "has_country_flag":
                results.append(strip_quotes(node.value) in self.flags)
            elif node.key == "NOT":
                inner = self.test(children_of(node))
                results.append(None if inner is None else not inner)
            else:
                results.append(None)
        return False if False in results else None if None in results else True

    def run(self, nodes, depth: int) -> None:
        effects = countries_test.scripted_effects()
        chain_over = False
        for node in nodes:
            parts = children_of(node) if isinstance(node.value, list) else []
            if node.key in ("if", "else_if", "else"):
                if node.key == "if":
                    chain_over = False
                limits = [n for block in get_nodes(parts, "limit") for n in children_of(block)]
                result = False if chain_over else self.test(limits)
                inner = [p for p in parts if p.key != "limit"]
                if result is None:
                    self.unsettled |= {children_of(n)[0].key for n in walk(inner) if n.key in ("add_to_variable", "set_variable")}
                elif result:
                    chain_over = True
                    self.run(inner, depth)
            elif node.key == "hidden_effect":
                self.run(parts, depth)
            elif node.key == "set_country_flag" and not parts:
                self.flags.add(strip_quotes(node.value))
            elif node.key in ("set_variable", "add_to_variable", "subtract_from_variable", "multiply_variable", "set_temp_variable"):
                if isinstance(parts[0].value, str):
                    self.change(node.key, parts[0].key, parts[0].value)
                else:
                    self.unsettled.add(parts[0].key)
            elif node.key == "clamp_variable":
                at = {p.key: p.value for p in parts}
                got = self.values.get(at["var"], 0)
                self.values[at["var"]] = min(max(got, float(at.get("min", got))), float(at.get("max", got)))
            elif node.key == "add_power_balance_value":
                self.balance += float(first_scalar(parts, "value"))
            elif node.value == "yes" and node.key in effects and depth < 5:
                self.run(effects[node.key], depth + 1)

    def change(self, key: str, name: str, raw: str) -> None:
        store = self.temp if key == "set_temp_variable" else self.values
        old, new = store.get(name, 0), self.value(raw)
        store[name] = {"add_to_variable": old + new, "subtract_from_variable": old - new,
                       "multiply_variable": old * new}.get(key, new)


def walk(nodes):
    for node in nodes:
        yield node
        if isinstance(node.value, list):
            yield from walk(node.value)


def number(raw) -> float | None:
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


@lru_cache(maxsize=None)
def startup_files() -> tuple[str, ...]:
    return tuple(OA + path.name for path in sorted((MOD / OA).glob("DHGE_*.txt"))
                 if OA + path.name != CALLS and re.search(r"^\ton_startup = \{", path.read_text("utf-8-sig"), re.M))


def start_values(tag: str) -> dict[str, float]:
    """What the startup scripts of the older starts give, read for 1938."""
    own = [pair for rel in startup_files() for pair in pairs(country(rel, S38, tag), "set_variable")]
    shared = [pair for rel in startup_files() for pair in pairs(hook(rel, S38), "set_variable") if pair[0].startswith("global.")]
    return {name: number(value) or 0 for name, value in [*own, *shared]}


@lru_cache(maxsize=None)
def rewards(tag: str) -> Rewards:
    return Rewards(tag)


class TestTable(unittest.TestCase):
    def test_every_name_exists(self):
        focuses, trees, ideas = gen.known_focuses(), gen.known_trees(), gen.known_ideas()
        for tag, own in OWN.items():
            with self.subTest(tag):
                self.assertTrue(gen.own_tree_lines(tag, own, focuses, trees, ideas))
                self.assertLessEqual(set(own.focuses()), set(countries_test.tree_members(own.tree)))
                self.assertIn(gen.INTERIM, trees)

    def test_wrong_names_are_refused(self):
        known = {"DHGE_X_a"}, {"T"}, {"I"}
        good = gen.OwnTree(tree="T", prefix="DHGE_X_", done="a", values={}, ideas="I")
        self.assertTrue(gen.own_tree_lines("XXX", good, *known))
        for change in ({"done": "a b"}, {"done": "a a"}, {"tree": "U"}, {"ideas": "J"}, {"ideas": "I", "drop_ideas": "I"}):
            with self.subTest(change), self.assertRaises(gen.StartupError):
                gen.own_tree_lines("XXX", replace(good, **change), *known)

    def test_the_finished_focuses_could_be_finished(self):
        early = set()
        for tag, own in OWN.items():
            self.assertEqual(excluded(own), set(), tag)
            early |= without_prerequisite(own)
        self.assertEqual(early, gen.EARLY)

    def test_the_checks_see_a_wrong_list(self):
        both = next((a, min(group)) for a in countries_test.tree_members(OWN["MAN"].tree)
                    for group in focus_groups(a, "mutually_exclusive") if group)
        wrong = replace(OWN["MAN"], prefix="", done=" ".join(both))
        self.assertTrue(excluded(wrong))
        self.assertTrue(without_prerequisite(replace(OWN["PRC"], done=OWN["PRC"].done.split()[-1])))

    def test_every_flag_is_read(self):
        texts = [path.read_text("utf-8-sig") for folder in ("common", "events") for path in (MOD / folder).rglob("*.txt")
                 if not path.name.startswith("DHGE_s38_startup_generated")]
        everything = "\n".join(texts)
        read = set(re.findall(r"has_(?:country|global)_flag\s*=\s*(?:\{\s*flag\s*=\s*)?(\w+)", everything))
        for tag, own in OWN.items():
            self.assertEqual(set(f"{own.flags} {own.global_flags} {own.drop_flags}".split()) - read, set(), tag)

    def test_values_are_the_start_of_1933_plus_the_rewards(self):
        for tag, own in OWN.items():
            got = rewards(tag)
            design = {name for name in gen.DESIGN.get(tag, {}) if name != "balance"}
            self.assertLessEqual(design, set(own.values), tag)
            sums = {name: round(got.values.get(name, 0), 3) for name in own.values}
            wrong = {name: (value, sums[name]) for name, value in own.values.items()
                     if abs(value - sums[name]) > 0.0005 and name not in design}
            self.assertEqual(wrong, {}, f"{tag}: (table, start of 1933 plus rewards)")
            self.assertEqual(got.unsettled & set(own.values) - design, set(), f"{tag}: depends on a condition")
            self.assertEqual({name for name in design if abs(own.values[name] - sums[name]) < 0.0005}, set(), f"{tag}: no exception")

    def test_balances_are_the_initial_value_plus_the_rewards(self):
        initial = {n.key: float(first_scalar(children_of(n), "initial_value")) for path in (MOD / "common/bop").glob("*.txt")
                   for n in parse_text(path.read_text("utf-8-sig")) if n.key.startswith("DHGE_bop_") and isinstance(n.value, list)
                   and first_scalar(children_of(n), "initial_value")}
        for tag, own in OWN.items():
            if own.balance:
                name, value = own.balance
                got = round(initial[name] + rewards(tag).balance, 3)
                with self.subTest(tag):
                    self.assertEqual(abs(got - value) < 0.0005, "balance" not in gen.DESIGN[tag], (value, got))

    def test_no_changed_value_is_forgotten(self):
        """A board value that the finished rewards moved has to be in the table."""
        for tag, own in OWN.items():
            if tag == "SPN":
                continue
            start = start_values(tag)
            moved = {name for name, value in rewards(tag).values.items()
                     if name.startswith("DHGE_") and abs(value - start.get(name, 0)) > 0.0005}
            with self.subTest(tag):
                self.assertEqual(moved - set(own.values) - NOT_IN_THE_TABLE, set())


class TestStartup(unittest.TestCase):
    def test_calls_in_the_order_of_the_plan(self):
        calls = ["DHGE_s38_world_asia_start_effect", "DHGE_s38_world_colony_start_effect", "DHGE_s38_spain_start_effect",
                 "DHGE_s38_world_trees_effect", "DHGE_s38_world_tree_SPN_effect", "DHGE_s38_world.1"]
        got = startup_words(MOD, CALLS, S38)
        self.assertEqual([word for word in got if word in calls], calls)
        for start in OLD_STARTS:
            self.assertFalse([word for word in startup_words(MOD, CALLS, start) if word.startswith("DHGE_")], start)

    def test_called_effects_exist_and_only_from_here(self):
        called = set(re.findall(r"(DHGE_s38_\w+_effect) = yes", (MOD / CALLS).read_text("utf-8") + EVENTS.read_text("utf-8")))
        generated = {"DHGE_s38_world_trees_effect", "DHGE_s38_world_tree_SPN_effect"}
        self.assertEqual(called - generated - set(countries_test.scripted_effects()), set())
        self.assertLessEqual(generated, called)
        for path in (MOD / "common/on_actions").glob("*.txt"):
            if OA + path.name != CALLS:
                self.assertFalse(called & set(re.findall(r"\w+", path.read_text("utf-8-sig"))), path.name)

    def test_the_file_runs_after_those_it_builds_on(self):
        names = sorted(path.name for path in (MOD / OA).glob("*.txt"))
        mine = names.index(CALLS.removeprefix(OA))
        for name in ("DHGE_v220_colonial_on_actions.txt", "DHGE_v3_startup_split_on_actions.txt", "DHGE_china_on_actions.txt",
                     "DHGE_man_on_actions.txt", "DHGE_v3_med_on_actions.txt", "DHGE_v3_west_on_actions.txt", "DHGE_auto_on_actions.txt"):
            self.assertLess(names.index(name), mine, name)

    def test_first_hour(self):
        event = next(n for n in parse_text(EVENTS.read_text("utf-8")) if n.key == "country_event")
        fields = {n.key: n.value for n in children_of(event)}
        self.assertEqual((fields["id"], fields["hidden"], fields["is_triggered_only"], fields["fire_only_once"]),
                         ("DHGE_s38_world.1", "yes", "yes", "yes"))
        got = [n.key if n.value == "yes" else n.value for n in walk(fields["immediate"]) if isinstance(n.value, str)]
        order = ["DHGE_s38_spain_start_effect", "DHGE_s38_world_tree_SPN_effect", "DHGE_s38_world_asia_first_hour_effect",
                 "army_spending_level_5", "add_ai_war_time_buffs", "remove_possible_reserve_or_militia_effect"]
        self.assertEqual([got.index(word) for word in order], sorted(got.index(word) for word in order))

    def test_marks_come_after_loading(self):
        """Loading a tree with keep_completed = no wipes what was marked before."""
        text = gen.own_trees_effect(OWN, gen.known_focuses(), gen.known_trees(), gen.known_ideas())
        effects = {n.key: n for n in parse_text(text)}
        self.assertEqual(set(effects), {"DHGE_s38_world_trees_effect", "DHGE_s38_world_tree_SPN_effect"})
        blocks = {n.key: children_of(n) for n in children_of(effects["DHGE_s38_world_trees_effect"]) if n.key != "log"}
        self.assertEqual(list(blocks), [tag for tag in OWN if tag != "SPN"])
        for tag, block in blocks.items():
            keys = [n.key for n in block]
            self.assertEqual(keys[0], "load_focus_tree", tag)
            self.assertEqual(keys.count("load_focus_tree"), 1, tag)
            self.assertEqual([n.value for n in block if n.key == "unlock_national_focus"], OWN[tag].focuses(), tag)
        spain = [n.key for n in walk(children_of(effects["DHGE_s38_world_tree_SPN_effect"]))]
        self.assertEqual(spain.count("unlock_national_focus"), len(OWN["SPN"].focuses()))
        self.assertIn(f"tree = {gen.INTERIM} keep_completed = no", text)
        self.assertNotIn("complete_national_focus", text)

    def test_nothing_from_a_reward_is_paid_again(self):
        """Marks pay nothing; what the effect gives is guarded or a final value."""
        text = gen.own_trees_effect(OWN, gen.known_focuses(), gen.known_trees(), gen.known_ideas())
        self.assertFalse(re.search(r"add_(?!ideas|to_variable = \{ DHGE_man_gui_dirty)\w+ =", text))
        for line in text.splitlines():
            if "add_ideas" in line:
                self.assertRegex(line, r"NOT = \{ has_idea = (\w+) \} \} add_ideas = \1 \}")

    def test_the_balances_start_in_a_quiet_range(self):
        for tag, own in OWN.items():
            if own.balance:
                self.assertLess(abs(own.balance[1]), 0.8, tag)

    def test_production_counters_take_every_unit_file(self):
        line = "add_equipment_production = {{ equipment = {{ type = {} }} requested_factories = 1 }}\n".format
        effect = gen.counters_effect({
            "DHGE_1938_SPA": line("Artillery_equipment_1916"), "DHGE_1938_SPA_south": line("Small_Arms_equipment_1916"),
            "DHGE_1938_SPN": line("Support_equipment_1"), "DHGE_1938_JAP_navy": line("SHBB_equipment_1936"), "DHGE_1938_NRG": ""})
        branches = [(first_scalar(children_of(get_nodes(children_of(n), "limit")[0]), "has_cosmetic_tag")
                     or first_scalar(children_of(get_nodes(children_of(n), "limit")[0]), "original_tag"),
                     sorted(children_of(s)[0].key[-1] for s in get_nodes(children_of(n), "set_variable")))
                    for n in children_of(parse_text(effect)[0]) if n.key != "else"]
        self.assertEqual(branches, [("SPN", ["3"]), ("SPA", ["1", "4"]), ("JAP", [])])
        self.assertNotIn("NRG", effect)
        with self.assertRaises(gen.StartupError):
            gen.counters_effect({"DHGE_1938_SPA-south": ""})


class TestGates(unittest.TestCase):
    @staticmethod
    def available(name: str, focus: str, start):
        return field(find(fold(MOD, f"{FOC}DHGE_{name}_focus.txt", start), focus), "available")

    def test_only_1938_has_the_gate(self):
        for name, focus, _before, _after in GATES:
            with self.subTest(focus):
                self.assertIsNot(self.available(name, focus, S38), True)
                for start in OLD_STARTS:
                    self.assertIn(self.available(name, focus, start), (True, (), IN_EVERY_START.get(focus, True)))

    def test_gate_opens_with_the_event(self):
        for name, focus, before, after in GATES:
            with self.subTest(focus):
                block = countries_test.focuses()[focus]
                gate = children_of(get_nodes(block, "available")[0])
                self.assertFalse(opened(gate, **before))
                self.assertTrue(opened(gate, **after))

    def test_no_gate_closes_a_finished_focus(self):
        done = {name for own in OWN.values() for name in own.focuses()}
        self.assertFalse(done & {focus for _n, focus, _b, _a in GATES})


def opened(nodes, today=(1938, 9, 28), states=frozenset(), war=True, nationalist=False, rif=False) -> bool:
    """The gate for a 1938 game. rif: the Spanish zone of Morocco is a subject of the country."""
    def inner(children):
        return opened(children, today, states, war, nationalist, rif)

    for node in nodes:
        if node.key == "if":
            result = inner([n for n in children_of(node) if n.key != "limit"])
        elif node.key == "custom_trigger_tooltip":
            result = inner([n for n in children_of(node) if n.key != "tooltip"])
        elif node.key == "OR":
            result = any(inner([n]) for n in children_of(node))
        elif node.key == "NOT":
            result = not any(inner([n]) for n in children_of(node))
        elif node.key == "date":
            limit = tuple(map(int, node.value.split(".")))
            result = today > limit if node.op == ">" else today < limit
        elif node.key == "controls_state":
            result = node.value in states
        elif [(n.key, n.value) for n in children_of(node)] == [("is_controlled_by_ROOT_or_ally", "yes")]:
            result = node.key in states
        elif node.key == "RIF" and [(n.key, n.value) for n in children_of(node)] == [("is_subject_of", "ROOT")]:
            result = rif
        elif node.key == "has_war":
            result = war == (node.value == "yes")
        elif (node.key, node.value) in (("has_country_flag", "DHGE_SPA_act2_nat_active"), ("has_cosmetic_tag", "SPN")):
            result = nationalist
        else:
            raise AssertionError(f"unknown gate {node.key}")
        if not result:
            return False
    return True


class TestContent(unittest.TestCase):
    """Something to choose on the first day, and still something a year later."""

    def test_open_focuses(self):
        for tag in OWN:
            with self.subTest(tag):
                first = [name for name, day in weeks(tag).start.items() if day == 0]
                self.assertGreaterEqual(len(first), 6, first)

    def test_a_year_of_choices(self):
        for tag in OWN:
            with self.subTest(tag):
                choices = Weeks(tag).choices(365)
                self.assertGreaterEqual(min(choices), 4, choices)

    def test_morocco_belongs_to_the_nationalists(self):
        morocco = {"DHGE_SPA_v23_rif_protectorate_charter", "DHGE_SPA_v23_saguia_el_hamra_outposts"}
        self.assertLessEqual(morocco, {name for name, day in weeks("SPN").start.items() if day == 0})
        with patched(countries_test, WINDOW=365):
            self.assertFalse(morocco & set(Weeks("SPA").start))

    def test_nothing_of_the_past_is_offered(self):
        for tag in OWN:
            self.assertFalse(set(weeks(tag).start) & set(OWN[tag].focuses()), tag)
        self.assertIn("DHGE_MAN_changchun_crossroads", Weeks("MAN", []).start)

    def test_no_text_of_the_first_weeks_names_another_year(self):
        """Dates in words count as well: the Flying Tigers event told of December 1941 in the autumn of 1938."""
        texts = countries_test.chinese_texts()
        for tag in OWN:
            seen = weeks(tag)
            with patched(countries_test, TREES={**countries_test.TREES, home(tag): OWN[tag].tree}):
                shown = {*seen.start, *seen.brings()}
            named = {name for name in shown for end in ("", "_desc", ".t", ".d", ".desc")
                     if YEAR.search(texts.get(name + end, "").replace("一九三八年", ""))}
            self.assertEqual(named, set(), tag)
        self.assertTrue(YEAR.search(texts["DHGE_chi_exp.93.d"]))

    def test_the_nationalists_get_no_minister_of_the_republic(self):
        """Seen in the game: SPN took a focus of the shared tree that appoints Azana and the log filled with errors."""
        republic = {"SPA_Manuel_Azana_Deputy", "SPA_Jose_Giral_Deputy", "SPA_Dolores_Ibarruri_Deputy", "SPA_Juan_Negrin_Deputy",
                    "SPA_Francisco_Largo_Caballero_Deputy"}

        def appointing(names):
            return {name for name in names for reward in get_nodes(countries_test.focuses()[name], "completion_reward")
                    for node in walk(children_of(reward)) if node.key == "activate_advisor" and node.value in republic}

        with patched(countries_test, WINDOW=365):
            self.assertEqual(appointing(Weeks("SPN").start), set())
            self.assertTrue(appointing(countries_test.tree_members(OWN["SPN"].tree)))

    def test_an_empty_queue_is_seen(self):
        """All but the last focus done: one choice, then none."""
        members = countries_test.tree_members(OWN["MAN"].tree)
        self.assertEqual(Weeks("MAN", list(members)).choices(365), [0])


def cost(name: str) -> int:
    return int(float(first_scalar(countries_test.focuses()[name], "cost")))


class TestTexts(unittest.TestCase):
    CARDS = ("JAP", "CHI", "SPA")

    @staticmethod
    def texts(name: str, language: str) -> dict[str, str]:
        data = (MOD / f"localisation/{language}/DHGE_s38_{name}_l_{language}.yml").read_bytes()
        if not data.startswith(b"\xef\xbb\xbf"):
            raise AssertionError(f"{name} {language}: no BOM")
        return dict(re.findall(r'^ (\w+):0 "(.*)"\r?$', data.decode("utf-8-sig"), re.M))

    @staticmethod
    def cards() -> dict[str, list]:
        marks = parse_text((MOD / "common/bookmarks/DHGE_1938.txt").read_text("utf-8"))
        return {strip_quotes(n.key): children_of(n) for n in children_of(children_of(marks[0])[0])
                if isinstance(n.value, list) and get_nodes(children_of(n), "history")}

    def test_cards_show_open_focuses_and_real_spirits(self):
        cards, ideas = self.cards(), gen.known_ideas()
        for tag in self.CARDS:
            focuses, spirits = ([n.key or n.value for n in children_of(get_nodes(cards[tag], key)[0])] for key in ("focuses", "ideas"))
            with self.subTest(tag):
                self.assertTrue(focuses and spirits)
                self.assertEqual([name for name in focuses if weeks(tag).start.get(name) != 0], [])
                self.assertEqual(set(spirits) - ideas, set())

    def test_no_card_shows_the_interim_tree_of_a_country_with_its_own(self):
        for tag, card in self.cards().items():
            if tag in OWN:
                self.assertNotIn("DHGE_S38_INTERIM", " ".join(str(n.value) for n in walk(card)))

    def test_both_languages(self):
        for name in ("bookmark", "startup"):
            chinese, english = (self.texts(name, language) for language in ("simp_chinese", "english"))
            self.assertEqual(set(chinese), set(english))
            for key, text in chinese.items():
                with self.subTest(key):
                    self.assertNotIn("\u3007", text)
                    self.assertNotRegex(english[key], r"[\u4e00-\u9fff]")
                    self.assertEqual(text.count("\\n"), english[key].count("\\n"))
                    for version in (text, english[key]):
                        self.assertEqual(version.count("§!"), len(re.findall(r"§[^!]", version)))
                        self.assertNotIn("DHGE_", version)

    def test_own_briefings(self):
        used = (MOD / "common/scripted_localisation/DHGE_startup_loc.txt").read_text("utf-8-sig")
        for tag in OWN:
            asked = "has_cosmetic_tag = SPN" if tag == "SPN" else f"original_tag = {tag}"
            line = f'text = {{ trigger = {{ DHGE_start_1938 = yes {asked} }} localization_key = "DHGE_s38_SW_BRIEF_{tag}" }}'
            self.assertEqual(used.count(line), 1, tag)
            self.assertIn(f"DHGE_s38_SW_BRIEF_{tag}", self.texts("startup", "english"))
        # Both halves of Spain have the original tag SPA.
        self.assertLess(used.index("SW_BRIEF_SPN"), used.index('"DHGE_s38_SW_BRIEF_SPA"'))
        self.assertLess(used.index('"DHGE_s38_SW_BRIEF_SPA"'), used.index("SW_BRIEF_OTHER", used.index("DHGE_s38_SW_BRIEF_SPA")))


if __name__ == "__main__":
    unittest.main()
