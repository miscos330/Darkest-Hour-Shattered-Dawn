"""War in China, 1938 start: Hainan, inflation, Wuhan, Changsha, the Wang government, the New Fourth Army, Khalkhin Gol.

The scripts of mod/ run in a small world that knows who holds which state, who is a player and what day it is. A condition
the world does not know stops the test; an effect it does not model is only written down.
"""
from __future__ import annotations

import re
import unittest
from functools import lru_cache

from tools.pdx_parser import children_of, first_scalar, get_nodes, strip_quotes, walk_nodes
from tools.test_v650_guards_1938 import (BASE, DEC, FOC, MOD, OA, OLD_STARTS, S33, S38, definitions, find, fold, node_of, tree,
                                          without_layout, without_player_follow)

EV, AI, EFF = "events/", "common/ai_strategy/", "common/scripted_effects/"
COLUMNS = EV + "DHGE_v510_china_resistance_events.txt"
RESISTANCE = OA + "DHGE_v480_china_resistance_on_actions.txt"
ASIA, PRC_PULSE = OA + "DHGE_v301_asia_on_actions.txt", OA + "DHGE_prc_civilwar_on_actions.txt"
CHINA, WORLD_EVENTS = EV + "DHGE_s38_china_events.txt", EV + "DHGE_s38_world_events.txt"
BORDER, WANNAN = EV + "JAP_SOV_Border_Conflict.txt", EV + "DHGE_v302_n4a_events.txt"
CHI_TREE, PRC_TREE = FOC + "DHGE_chi_focus.txt", FOC + "DHGE_prc_focus.txt"
AMBUSH, FABI = EV + "DHGE_prc_civilwar_events.txt", DEC + "DHGE_sino_jap_balance_decisions.txt"
OWN_EFFECTS = EFF + "DHGE_s38_china_effects.txt"
# file, object (None: the whole file) that the old starts read as in v6.4.0
SAME = [
    (RESISTANCE, None), (OA + "DHGE_v304_on_actions.txt", None), (PRC_PULSE, None), (COLUMNS, None), (WANNAN, None),
    (BORDER, "JAP_SOV_Khalkhin_Gol_Incident.1"), (BORDER, "JAP_SOV_Heihe_Incident.1"),
    (EV + "DHGE_china_collab_events.txt", "DHGE_china_collab.19"), (EV + "DHGE_china_detail_events.txt", "DHGE_chi_detail.22"),
    (DEC + "DHGE_v510_china_resistance_decisions.txt", "DHGE_v510_dec_djz_raise_column"),
    (DEC + "DHGE_v401_axis_puppets_decisions.txt", "DHGE_v401_rel_JAP_wjw"),
    (DEC + "DHGE_cwl_uniq_decisions.txt", "DHGE_cwl_u_shx_taiyuan"),
    (EFF + "DHGE_v403_axis_puppets_effects.txt", "DHGE_v403_jap_spawn_wjw_core_effect"),
    (OA + "DHGE_sino_jap_on_actions.txt", "on_monthly_CHI"), (ASIA, "on_monthly"), (AMBUSH, "DHGE_prc_cw.55"),
    (FABI, "DHGE_CHI_stabilize_fabi_currency"),
    (FOC + "DHGE_china_collab_focus.txt", "DHGE_WJW_absorb_reformed_ministries"), (PRC_TREE, "DHGE_PRC_wannan_crisis_response"),
    *((CHI_TREE, "DHGE_CHI_act2_" + name) for name in (
        "wuhan_defense", "xue_yue_changsha", "zaoyi_winter_off", "second_changsha_iron", "united_front_friction")),
]
needs_base = unittest.skipUnless((BASE / "common").is_dir(), "needs work/start_gate/base_v640")


def date(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in text.split("."))[:3]


class World:
    def __init__(self, today, start=S38, held=None, human=(), wars="CHI-JAP PRC-JAP", subjects=None, flags=(), numbers=None,
                 countries="JAP CHI PRC SOV", facts=()):
        self.today, self.start, self.human = today, start, set(human)
        self.held = {str(k): v for k, v in (held or {}).items()}
        self.wars = {frozenset(pair.split("-")) for pair in wars.split()}
        self.subjects, self.numbers = subjects or {}, dict(numbers or {})
        self.flags, self.facts, self.countries = set(flags), set(facts), set(countries.split())
        self.log: list[tuple] = []

    # A scope is (country, None) or (None, state); chain[-1] is the current one and chain[0] is ROOT.
    def inner(self, key, chain):
        tag, state = chain[-1]
        if key.isdigit():
            return None, key
        if key in ("CONTROLLER", "OWNER"):
            return self.held.get(state), None
        if key == "ROOT":
            return chain[0]
        if key == "PREV":
            return chain[-2]
        return (key, None) if re.fullmatch("[A-Z][A-Z0-9]{2}", key) and key not in ("AND", "NOT") else None

    def tag(self, value, chain):
        return (self.inner(value, chain) or (value, None))[0]

    def all(self, nodes, chain) -> bool:
        result, taken = True, False
        for n in nodes:
            if n.key in ("if", "else_if", "else"):
                taken = taken and n.key != "if"
                if not taken and self.all([c for x in get_nodes(n.value, "limit") for c in x.value], chain):
                    taken = True
                    result &= self.all([c for c in n.value if c.key != "limit"], chain)
            else:
                result &= self.holds(n, chain)
        return result

    def holds(self, n, chain) -> bool:
        key, value = n.key, strip_quotes(n.value) if isinstance(n.value, str) else n.value
        tag, state = chain[-1]
        if key == "AND":
            return self.all(value, chain)
        if key == "OR":
            return any(self.all([c], chain) for c in value)
        if key == "NOT":
            return not any(self.all([c], chain) for c in value)
        if key in ("date", "has_start_date"):
            now = self.today if key == "date" else self.start
            return now < date(value) if n.op == "<" else now > date(value)
        if key == "check_variable":
            words = {c.key: c.value for c in value}
            if "compare" in words:
                return self.numbers.get(words["var"], 0) >= float(words["value"])
            if value[0].key == "num_owned_states":
                return tag in self.held.values()
            number = self.numbers.get(value[0].key, 0)
            return number > float(value[0].value) if value[0].op == ">" else number < float(value[0].value)
        if key == "is_controlled_by_ROOT_or_ally":
            return self.held.get(state) == chain[0][0]
        if key in ("is_controlled_by", "is_fully_controlled_by", "is_owned_by"):
            return self.held.get(state) == self.tag(value, chain)
        if key == "is_owned_and_controlled_by":
            return self.held.get(state) == self.tag(value, chain)
        if key == "controls_state":
            return self.held.get(value) == tag
        if key == "has_resistance":
            return (state, "has_resistance") in self.facts
        if key == "state":
            return state == value
        if key in ("tag", "original_tag"):
            return tag == value
        if key in ("exists", "country_exists"):
            return (tag if key == "exists" else value) in self.countries
        if key == "is_ai":
            return (tag not in self.human) == (value == "yes")
        if key == "is_in_faction_with":
            return key in self.facts
        if key == "is_subject_of":
            return self.subjects.get(tag) == self.tag(value, chain)
        if key == "has_war_with":
            return frozenset((tag, self.tag(value, chain))) in self.wars
        if key in ("has_global_flag", "has_country_flag", "has_idea", "has_decision", "has_character", "controls_province"):
            return value in self.flags
        if key == "has_capitulated":
            return ((tag, "has_capitulated") in self.facts) == (value == "yes")
        if key in ("has_template", "is_in_faction", "DHGE_rt_four_stage", "is_historical_focus_on", "DHGE_act1_live"):
            return (key in self.facts) == (value == "yes")
        if key == "num_divisions":
            return self.numbers.get(key, 0) < float(value) if n.op == "<" else self.numbers.get(key, 0) > float(value)
        if value == "yes" and key in definitions(MOD).triggers:
            return self.all(definitions(MOD).triggers[key][0], chain)
        scope = self.inner(key, chain)
        if scope and isinstance(value, list):
            return scope != (None, None) and self.all(value, [*chain, scope])
        raise AssertionError(f"the world does not know {key} = {value if isinstance(value, str) else '...'}")

    def run(self, nodes, chain) -> "World":
        taken = False
        for n in nodes:
            key, value = n.key, n.value
            tag, state = chain[-1]
            if key in ("if", "else_if", "else"):
                taken = taken and key != "if"
                if not taken and self.all([c for x in get_nodes(value, "limit") for c in x.value], chain):
                    taken = True
                    self.run([c for c in value if c.key != "limit"], chain)
            elif key == "hidden_effect":
                self.run(value, chain)
            elif key in ("every_state", "every_country"):
                for name in [*self.held] if key == "every_state" else sorted(self.countries):
                    scope = (None, name) if key == "every_state" else (name, None)
                    if self.all([c for x in get_nodes(value, "limit") for c in x.value], [*chain, scope]):
                        self.run([c for c in value if c.key != "limit"], [*chain, scope])
            elif value == "yes" and key.startswith("DHGE_s38_"):
                self.run(definitions(MOD).effects[key][0], chain)
            elif isinstance(value, list) and self.inner(key, chain):
                self.run(value, [*chain, self.inner(key, chain)])
            else:
                self.effect(key, value, tag, state, chain)
        return self

    def effect(self, key, value, tag, state, chain):
        plain = value if isinstance(value, str) else next(
            (first_scalar(value, name) for name in ("id", "flag", "target", "type") if first_scalar(value, name)), None)
        if key in ("set_global_flag", "set_country_flag", "add_ideas"):
            self.flags.add(plain)
        elif key in ("remove_ideas", "remove_idea"):
            self.flags.discard(plain)
        elif key == "transfer_state_to":
            self.held[state] = plain
            self.countries.add(plain)
        elif key == "change_tag_from":
            old = self.tag(plain, chain)
            self.human = {tag if name == old else name for name in self.human}
            plain = old
        elif key == "annex_country":
            if plain in self.human:
                self.log.append(("game over", plain, None))
            self.countries.discard(plain)
            self.held = {k: tag if v == plain else v for k, v in self.held.items()}
        elif key == "set_variable":
            self.numbers.update({c.key: float(c.value) for c in value if re.fullmatch(r"-?[\d.]+", str(c.value))})
        self.log.append((key, tag or state, plain))

    def did(self, key) -> list:
        return [(who, what) for k, who, what in self.log if k == key]


def fire(rel: str, name: str, world: World, tag: str, option: str | None = None) -> World:
    """One event: its trigger, its immediate, then the first option on offer or the one named."""
    parts = node_of(tree(MOD, rel), name).value
    chain = [(tag, None)]
    if not all(world.all(x.value, chain) for x in get_nodes(parts, "trigger")):
        world.log.append(("not shown", tag, name))
        return world
    for x in get_nodes(parts, "immediate"):
        world.run(x.value, chain)
    offers = offered(rel, name, world, tag)
    if option is None or option in offers:
        chosen = next(o for o in get_nodes(parts, "option") if first_scalar(o.value, "name") == (option or offers[0]))
        world.run([c for c in chosen.value if c.key not in ("name", "trigger", "ai_chance", "log")], chain)
    return world


def offered(rel, name, world, tag) -> list[str]:
    return [first_scalar(o.value, "name") for o in get_nodes(node_of(tree(MOD, rel), name).value, "option")
            if all(world.all(x.value, [(tag, None)]) for x in get_nodes(o.value, "trigger"))]


def shown(rel, name, field, world, tag) -> str:
    """The first text of this kind whose trigger is met."""
    for n in get_nodes(node_of(tree(MOD, rel), name).value, field):
        if isinstance(n.value, str):
            return n.value
        if all(world.all(x.value, [(tag, None)]) for x in get_nodes(n.value, "trigger")):
            return first_scalar(n.value, "text")
    raise AssertionError(f"{name}: no {field}")


def branch(rel: str, hook: str, event: str, asks: str):
    """The innermost if-block of this hook that sends the event and asks for `asks` in its own limit."""
    def has(nodes, word):
        return any(n.value == word for n in walk_nodes(nodes))
    return [n for n in walk_nodes([node_of(tree(MOD, rel), hook)]) if n.key == "if" and has(n.value, event)
            and has(get_nodes(n.value, "limit"), asks)][-1]


def reward(rel: str, focus: str):
    return get_nodes(node_of(tree(MOD, rel), focus).value, "completion_reward")[0].value


@needs_base
class OldStarts(unittest.TestCase):
    def test_same_script_as_before(self):
        for rel, name in SAME:
            for start in OLD_STARTS:
                with self.subTest(rel=rel, name=name, start=start):
                    old, new = (fold(root, rel, start) if name is None else find(fold(root, rel, start), name) for root in (BASE, MOD))
                    self.assertTrue(new or start != S33)
                    if "/national_focus/" in rel:
                        old, new = (without_layout(("focus", "=", nodes)) for nodes in (old, new))
                    self.assertEqual(old, without_player_follow(new))


class Hainan(unittest.TestCase):
    MARCH = (1939, 3, 1)

    def pulse(self, held, today=MARCH, **kw):
        world = World(today, held=held, **kw)
        world.run([branch(RESISTANCE, "on_monthly", "DHGE_v510_cres.3", "DHGE_v510_djz_queued")], [("JAP", None)])
        return world

    def test_the_pulse_waits_for_both_ports(self):
        for hainan, canton, sent in (("CHI", "JAP", False), ("JAP", "CHI", False), ("JAP", "JAP", True), ("JAP", "WJW", True)):
            with self.subTest(hainan=hainan, canton=canton):
                world = self.pulse({591: hainan, 592: canton}, subjects={"WJW": "JAP"})
                self.assertEqual(world.did("country_event"), [("PRC", "DHGE_v510_cres.3")] if sent else [])

    def test_the_older_start_still_needs_one(self):
        self.assertTrue(self.pulse({591: "GND", 592: "JAP"}, start=S33).did("country_event"))

    def test_the_question_can_come_again(self):
        flag = [n for n in walk_nodes([branch(RESISTANCE, "on_monthly", "DHGE_v510_cres.3", "DHGE_v510_djz_queued")]) if n.key == "set_global_flag"]
        self.assertEqual([first_scalar(n.value, "days") for n in flag if isinstance(n.value, list)], ["20"])

    def rise(self, held, human=(), option="DHGE_v510_cres.3.a", **kw):
        return fire(COLUMNS, "DHGE_v510_cres.3", World(self.MARCH, held=held, human=human, **kw), "PRC", option)

    def test_hainan_won_back_within_the_five_days(self):
        world = self.rise({591: "CHI", 592: "JAP", 593: "CHI"})
        self.assertTrue(world.did("not shown"))
        self.assertEqual(world.held["591"], "CHI")

    def test_japan_keeps_hainan(self):
        world = self.rise({591: "JAP", 592: "JAP", 593: "CHI"}, facts=[("591", "has_resistance")])
        self.assertEqual(world.held, {"591": "JAP", "592": "JAP", "593": "DJZ"})
        self.assertIn(("591", "25"), world.did("add_resistance"))
        self.assertEqual(len(world.did("create_unit")), 2)
        self.assertEqual({who for who, _ in world.did("create_unit")}, {"593"})
        self.assertEqual(world.did("custom_effect_tooltip"), [("PRC", "DHGE_s38_djz_mainland_tt")])
        self.assertFalse(world.did("army_experience"))

    def test_nothing_is_taken_without_a_base(self):
        for held, human in (({591: "JAP", 592: "JAP", 593: "JAP"}, ()), ({591: "JAP", 592: "JAP", 593: "CHI"}, ("CHI",))):
            with self.subTest(human=human):
                before = {str(k): v for k, v in held.items()}
                world = self.rise(held, human)
                self.assertEqual(world.held, before)
                self.assertNotIn("DJZ", world.countries)
                self.assertFalse(world.did("create_unit"))
                self.assertEqual(world.did("army_experience"), [("PRC", "5")])
                self.assertIn("DHGE_v510_djz_formed", world.flags)
                self.assertEqual(offered(COLUMNS, "DHGE_v510_cres.3", world, "PRC"), ["DHGE_v510_cres.3.a"])

    def test_a_player_can_go_along(self):
        world = self.rise({591: "JAP", 592: "JAP", 593: "CHI"}, ("PRC",), "DHGE_v510_cres.3.b")
        self.assertEqual((world.human, world.held["591"], world.held["593"]), ({"DJZ"}, "JAP", "DJZ"))

    def test_the_base_lies_in_its_state(self):
        text = next((MOD / "history/states").glob("593-*.txt"))
        provinces = re.search(r"provinces = \{([^}]*)\}", text.read_text(encoding="utf-8-sig"))[1].split()
        used = set(re.findall(r"(?:province|prioritize_location) = (\d+)", (MOD / OWN_EFFECTS).read_text(encoding="utf-8")))
        self.assertEqual(used, {"1162"})
        self.assertIn("1162", provinces)

    def test_new_columns_and_the_line_of_the_computer(self):
        decision = node_of(tree(MOD, DEC + "DHGE_s38_china_decisions.txt"), "DHGE_s38_djz_raise_column").value
        old = node_of(tree(MOD, DEC + "DHGE_v510_china_resistance_decisions.txt"), "DHGE_v510_dec_djz_raise_column").value
        world = World((1939, 6, 1), held={591: "JAP", 593: "DJZ"}, wars="DJZ-JAP CHI-JAP")
        chain = [("DJZ", None)]
        for part, wanted in ((decision, True), (old, False)):
            self.assertIs(world.all(get_nodes(part, "visible")[0].value, chain), wanted)
        asks = [c for c in get_nodes(decision, "available")[0].value if c.key != "has_manpower"]
        self.assertTrue(world.all(asks, chain))
        world.run(get_nodes(decision, "remove_effect")[0].value, chain)
        self.assertEqual([who for who, _ in world.did("create_unit")], ["593"])
        hold = node_of(tree(MOD, AI + "DHGE_v510_china_resistance_ai.txt"), "DHGE_s38_DJZ_east_river_hold").value
        self.assertTrue(world.all(get_nodes(hold, "enable")[0].value, chain))


class Canton(unittest.TestCase):
    def test_allies_help_a_player_until_the_city_is_lost(self):
        order = node_of(tree(MOD, AI + "DHGE_s38_china.txt"), "DHGE_s38_china_stays_out_of_canton").value
        for human, holder, stays_out in (((), "CHI", True), ((), "JAP", True), (("CHI",), "CHI", False), (("CHI",), "JAP", True)):
            with self.subTest(human=human, holder=holder):
                world = World((1938, 11, 20), held={592: holder}, human=human, wars="GXC-JAP CHI-JAP")
                self.assertIs(world.all(get_nodes(order, "enable")[0].value, [("GXC", None)]), stays_out)


class Inflation(unittest.TestCase):
    def month(self, ideas, value, start=S38):
        world = World((1939, 9, 1), start=start, flags={"DHGE_CHI_inflation_started", *ideas}, numbers={"DHGE_chi_fabi_inflation": value})
        hook = node_of(tree(MOD, OA + "DHGE_sino_jap_on_actions.txt"), "on_monthly_CHI")
        return world.run(get_nodes(hook.value, "effect")[0].value, [("CHI", None)]).did("add_ideas")

    def test_it_comes_back(self):
        level = "DHGE_CHI_fabi_inflation_"
        self.assertEqual(self.month((), 41), [("CHI", level + "1")])
        self.assertEqual(self.month((), 40), [])
        for number in "123":
            self.assertEqual(self.month((level + number,), 45), [])
        self.assertEqual(self.month((), 41, S33), [])

    def test_the_notes_hold_for_half_a_year(self):
        level, pause = "DHGE_CHI_fabi_inflation_", "DHGE_s38_fabi_pause"
        self.assertEqual(self.month((pause,), 60), [])
        decision = get_nodes(node_of(tree(MOD, FABI), "DHGE_CHI_stabilize_fabi_currency").value, "remove_effect")[0].value
        for start, before, paused in ((S38, "1", True), (S38, "2", False), (S33, "1", False)):
            with self.subTest(start=start, before=before):
                world = World((1938, 12, 27), start=start, flags=(level + before,)).run(decision, [("CHI", None)])
                self.assertEqual(world.did("set_country_flag"), [("CHI", pause)] if paused else [])
        flag = next(n for n in walk_nodes(decision) if n.key == "set_country_flag")
        self.assertEqual(first_scalar(flag.value, "days"), "180")


class Wuhan(unittest.TestCase):
    def test_the_focus_tells_who_holds_the_city(self):
        for start, event in ((S38, "DHGE_s38_chi.1"), (S33, "DHGE_chi_exp.70")):
            world = World((1938, 11, 9), start=start, held={620: "JAP"})
            world.run(reward(CHI_TREE, "DHGE_CHI_act2_wuhan_defense"), [("CHI", None)])
            self.assertEqual(world.did("country_event"), [("CHI", event)])
        for holder, text, button in (("CHI", "DHGE_s38_chi.1.d", "DHGE_s38_chi.1.a"), ("JAP", "DHGE_chi_exp.70.d", "DHGE_chi_exp.70.a")):
            world = World((1938, 11, 11), held={620: holder})
            self.assertEqual(shown(CHINA, "DHGE_s38_chi.1", "desc", world, "CHI"), text)
            self.assertEqual(offered(CHINA, "DHGE_s38_chi.1", world, "CHI"), [button])
            self.assertEqual(fire(CHINA, "DHGE_s38_chi.1", world, "CHI").did("army_experience"), [("CHI", "20")])

    def test_nothing_is_paid_when_the_city_fell_meanwhile(self):
        paid = ("add_stability", "add_command_power", "add_war_support")
        for option in "ab":
            for holder in ("CHI", "JAP"):
                with self.subTest(option=option, holder=holder):
                    world = World((1938, 10, 28), held={620: holder, 602: "CHI", 592: "JAP"})
                    fire(WORLD_EVENTS, "DHGE_s38_world.3", world, "CHI", "DHGE_s38_world.3." + option)
                    self.assertEqual(bool([k for k, *_ in world.log if k in paid]), holder == "CHI")


class LaterFocuses(unittest.TestCase):
    def test_a_lost_changsha_is_no_victory(self):
        for start, holder, sent in ((S38, "CHI", 2), (S38, "JAP", 0), (S33, "JAP", 2)):
            world = World((1939, 11, 1), start=start, held={602: holder})
            world.run(reward(CHI_TREE, "DHGE_CHI_act2_xue_yue_changsha"), [("CHI", None)])
            self.assertEqual(len(world.did("country_event") + world.did("news_event")), sent)
            self.assertEqual(world.did("add_ideas"), [("CHI", "DHGE_CHI_v12_changsha_furnace")])

    def test_the_general_is_gone(self):
        for start, gone in ((S38, 1), (S33, 0)):
            world = World((1940, 5, 15), start=start, flags={"CHI_Zhang_Zizhong"})
            world.run(reward(CHI_TREE, "DHGE_CHI_act2_zaoyi_winter_off"), [("CHI", None)])
            self.assertEqual(len(world.did("retire_character")), gone)

    def test_no_battle_of_shipai_before_1943(self):
        for start, event in ((S38, "DHGE_s38_chi.2"), (S33, "DHGE_chi_exp.76")):
            world = World((1941, 10, 26), start=start).run(reward(CHI_TREE, "DHGE_CHI_act2_second_changsha_iron"), [("CHI", None)])
            self.assertEqual(world.did("country_event"), [("CHI", event)])
        for today, hunan, name, lines in (((1941, 10, 28), "CHI", "DHGE_s38_chi.2", ""), ((1941, 10, 28), "JAP", "DHGE_s38_chi.2", "_gorges"),
                                          ((1943, 7, 1), "CHI", "DHGE_chi_exp.76", ""), ((1943, 7, 1), "JAP", "DHGE_chi_exp.76", "")):
            with self.subTest(today=today, hunan=hunan):
                world = World(today, held={602: hunan})
                self.assertEqual([shown(CHINA, "DHGE_s38_chi.2", x, world, "CHI") for x in ("title", "desc")], [name + x + lines for x in (".t", ".d")])
                self.assertEqual(offered(CHINA, "DHGE_s38_chi.2", world, "CHI"), [name + ".a"])

    def test_no_quarrel_after_the_attack(self):
        for flags, sent in (((), 1), (("DHGE_n4a_wannan_done",), 0), (("DHGE_s38_wannan_told",), 0)):
            world = World((1941, 2, 1), flags=flags).run(reward(CHI_TREE, "DHGE_CHI_act2_united_front_friction"), [("CHI", None)])
            self.assertEqual(len(world.did("country_event")), sent)


class OneIncident(unittest.TestCase):
    DUE = ("DHGE_v302_n4a_formed", "DHGE_prc_act2_loaded")

    def world(self, today, flags=(), friction=35, countries="JAP CHI PRC N4A", **kw):
        return World(today, flags={*self.DUE, *flags}, numbers={"global.DHGE_uf_friction": friction}, countries=countries,
                     held={749: "N4A", 620: "CHI"}, wars="CHI-JAP PRC-JAP N4A-JAP", facts=["DHGE_act1_live"], **kw)

    def pulse(self, world):
        return world.run([branch(PRC_PULSE, "on_monthly_PRC", "DHGE_prc_cw.55", "DHGE_prc_wannan_fired")], [("PRC", None)]).did("country_event")

    def focus(self, world):
        return world.run(reward(PRC_TREE, "DHGE_PRC_wannan_crisis_response"), [("PRC", None)]).did("country_event")

    def asia(self, world):
        return world.run([branch(ASIA, "on_monthly", "DHGE_v302_n4a.5", "DHGE_v303_n4a_wannan_queued")], [("PRC", None)]).did("country_event")

    def test_friction_brings_nothing_in_1940(self):
        self.assertEqual(self.pulse(self.world((1940, 6, 1), friction=80)), [])
        self.assertTrue(self.pulse(self.world((1940, 6, 1), friction=80, start=S33)))

    def test_exactly_one_whatever_comes_first(self):
        for order in ("pulse asia focus", "asia pulse focus", "focus pulse asia", "focus asia pulse", "pulse focus asia"):
            with self.subTest(order):
                world = self.world((1941, 1, 28))
                for step in order.split():
                    getattr(self, step)(world)
                    if ("PRC", "DHGE_v302_n4a.5") in world.did("country_event"):
                        world.flags |= {"DHGE_n4a_wannan_done", "DHGE_prc_wannan_fired"}
                self.assertEqual(world.did("country_event"), [("PRC", "DHGE_v302_n4a.5")])

    def test_the_short_event_without_the_army(self):
        gone = "JAP CHI PRC"
        self.assertEqual(self.pulse(self.world((1941, 2, 1), countries=gone)), [("PRC", "DHGE_prc_cw.55")])
        self.assertEqual(self.focus(self.world((1941, 2, 1), countries=gone)), [("PRC", "DHGE_prc_cw.55")])
        self.assertEqual(self.focus(self.world((1941, 2, 1), ["DHGE_prc_wannan_fired"], countries=gone)), [])

    def test_the_short_event_is_the_only_one(self):
        """China is beaten when the pulse comes, and fights again later."""
        for option in "ab":
            for start in (S38, S33):
                with self.subTest(option=option, start=start):
                    world = self.world((1941, 2, 1), start=start)
                    world.facts.add(("CHI", "has_capitulated"))
                    self.assertEqual(self.pulse(world), [("PRC", "DHGE_prc_cw.55")])
                    world.facts.add("is_in_faction_with")
                    fire(AMBUSH, "DHGE_prc_cw.55", world, "PRC", "DHGE_prc_cw.55." + option)
                    world.facts.discard(("CHI", "has_capitulated"))
                    self.assertEqual(("PRC", "DHGE_v302_n4a.5") in self.asia(world), start == S33)
                    self.assertEqual("DHGE_s38_wannan_told" in world.flags, start == S38)

    def test_the_condition_is_that_of_the_dispatcher(self):
        """Whenever DHGE_s38_n4a_incident_due holds after the day, the pulse of East Asia sends the event."""
        for changes in ({}, {"countries": "JAP CHI PRC"}, {"flags": ["DHGE_s38_wannan_told"]}):
            world = self.world((1941, 2, 1), **changes)
            due = world.all(definitions(MOD).triggers["DHGE_s38_n4a_incident_due"][0], [("PRC", None)])
            self.assertEqual(due, bool(self.asia(world)))

    def test_a_player_of_the_army_is_told(self):
        for option in "ab":
            for human, told in ((("N4A",), 1), ((), 0)):
                world = fire(WANNAN, "DHGE_v302_n4a.5", self.world((1941, 1, 8), human=human), "PRC", "DHGE_v302_n4a.5." + option)
                self.assertEqual(world.did("country_event").count(("N4A", "DHGE_s38_chi.3")), told)


class WangGovernment(unittest.TestCase):
    """The regimes that go into WJW take their players along."""

    PLACES = [
        (EV + "DHGE_china_collab_events.txt", "DHGE_china_collab.19", "NRG SDG NAC"),
        (EV + "DHGE_china_detail_events.txt", "DHGE_chi_detail.22", "NRG SDG NAC GWS"),
        (EFF + "DHGE_v403_axis_puppets_effects.txt", "DHGE_v403_jap_spawn_wjw_core_effect", "NAC NRG SDG NSG SCG"),
        (DEC + "DHGE_v401_axis_puppets_decisions.txt", "DHGE_v401_rel_JAP_wjw", "NAC NRG SDG NSG SCG"),
        (FOC + "DHGE_china_collab_focus.txt", "DHGE_WJW_absorb_reformed_ministries", "NRG"),
    ]

    def annexations(self, rel, name):
        return {first_scalar(a.value, "target"): n for n in walk_nodes([node_of(tree(MOD, rel), name)])
                if n.key == "if" for a in walk_nodes(n.value) if a.key == "annex_country"
                and not any(c.key in ("if", "else") for c in n.value)}

    def test_no_player_loses_his_country(self):
        for rel, name, tags in self.PLACES:
            blocks = self.annexations(rel, name)
            for tag in tags.split():
                for human in ((tag,), ()):
                    with self.subTest(name, tag=tag, human=human):
                        world = World((1940, 4, 5), held={613: "WJW", 868: tag}, human=human, subjects={tag: "JAP"},
                                      countries=f"JAP WJW {tag}")
                        world.run([blocks[tag]], [("WJW" if "focus" in rel else "JAP", None)])
                        self.assertEqual((world.held["868"], world.did("game over")), ("WJW", []))
                        self.assertEqual(world.human, {"WJW"} if human else set())
                        self.assertEqual(world.did("country_event"), [("WJW", "DHGE_s38_chi.4")] if human else [])


class Mengjiang(unittest.TestCase):
    def month(self, today, human=(), start=S38, flags=(), facts=("DHGE_rt_four_stage",)):
        world = World(today, start=start, held={827: "MEN", 611: "SCG"}, human=human, subjects={"MEN": "JAP"}, flags=flags, facts=facts)
        return bool(world.run([branch(ASIA, "on_monthly", "DHGE_china_collab.9", "DHGE_mengjiang_united")], [("JAP", None)]).did("country_event"))

    def test_the_paid_union_is_not_overtaken(self):
        player = {"human": ("JAP",)}
        self.assertFalse(self.month((1939, 9, 1), **player))
        self.assertTrue(self.month((1939, 12, 2), **player))
        self.assertFalse(self.month((1939, 12, 2), flags=("DHGE_rt_JAP_mengjiang_prep",), **player))
        for others in ({}, {**player, "start": S33}, {**player, "facts": ()}):
            self.assertTrue(self.month((1939, 9, 1), **others))


class Border(unittest.TestCase):
    def test_the_panel_opens_at_fifty(self):
        for name in ("Khalkhin_Gol", "Heihe"):
            immediate = get_nodes(node_of(tree(MOD, BORDER), f"JAP_SOV_{name}_Incident.1").value, "immediate")[0].value
            first = World((1939, 5, 2)).run(immediate, [("JAP", None)])
            self.assertIn("JAP_SOV_Border_Tensions", first.flags)
            self.assertEqual(first.numbers["global.border_clashes_bop"], 50)
            later = World((1940, 8, 6), flags=("JAP_SOV_Border_Tensions",), numbers={"global.border_clashes_bop": 31})
            self.assertEqual(later.run(immediate, [("JAP", None)]).numbers["global.border_clashes_bop"], 31)
            self.assertNotIn("JAP_SOV_Border_Tensions", World((1939, 5, 2), start=S33).run(immediate, [("JAP", None)]).flags)


class Taiyuan(unittest.TestCase):
    def test_the_arsenal_needs_the_city(self):
        decision = node_of(tree(MOD, DEC + "DHGE_cwl_uniq_decisions.txt"), "DHGE_cwl_u_shx_taiyuan").value
        for start, flags, free in ((S38, (), False), (S38, ("4174",), True), (S33, (), True)):
            asks = [c for x in get_nodes(decision, "available") for c in x.value]
            self.assertIs(World(start, start=start, flags=flags).all(asks, [("SHX", None)]), free)


class Texts(unittest.TestCase):
    @staticmethod
    @lru_cache(maxsize=None)
    def loc(language):
        raw = (MOD / f"localisation/{language}/DHGE_s38_china_l_{language}.yml").read_bytes()
        assert raw.startswith(b"\xef\xbb\xbf"), language
        lines = raw.decode("utf-8-sig").splitlines()
        assert lines[0] == f"l_{language}:"
        return dict(re.fullmatch(r' ([\w.]+):0 "(.+)"', line).groups() for line in lines[1:])

    def test_both_languages(self):
        chinese, english = self.loc("simp_chinese"), self.loc("english")
        self.assertEqual(list(chinese), list(english))
        for key, text in chinese.items():
            with self.subTest(key):
                self.assertNotIn("\u3007", text)
                self.assertNotRegex(english[key], r"[\u3000-\u9fff\uff00-\uffef]")
                self.assertEqual(text.count("\\n"), english[key].count("\\n"))

    def test_every_text_is_used_and_there(self):
        files = [CHINA, OWN_EFFECTS, COLUMNS, DEC + "DHGE_s38_china_decisions.txt"]
        named = set(re.findall(r"DHGE_s38_(?:chi\.\d\.\w+|djz_\w+_tt|djz_raise_column)\b",
                               "\n".join((MOD / rel).read_text(encoding="utf-8") for rel in files)))
        self.assertEqual(named | {"DHGE_s38_djz_raise_column_desc"}, set(self.loc("english")))

    def test_new_files_have_the_shape_of_scripts(self):
        for rel in (CHINA, OWN_EFFECTS, DEC + "DHGE_s38_china_decisions.txt", "common/scripted_triggers/DHGE_s38_china_triggers.txt"):
            raw = (MOD / rel).read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), rel)
            self.assertEqual(raw.count(b"{"), raw.count(b"}"), rel)
            self.assertIn(raw.count(b"\r\n"), (0, raw.count(b"\n")), rel)  # one kind of line ending


if __name__ == "__main__":
    unittest.main()
