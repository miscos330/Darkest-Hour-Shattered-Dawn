"""1938 start: the Spanish Civil War (tools/start1938_spain.py, tools/start1938_oob_spain.py, DHGE_s38_spain_* files)."""
from __future__ import annotations

from collections import Counter
from functools import lru_cache
from pathlib import Path
import re
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_1938_bookmark as builder
import start1938_oob_spain as oob
import start1938_spain as spain
import test_v650_start1938_countries as shared
from _paths import skip_unless_assets
from pdx_parser import Node, check_brace_balance, children_of, first_scalar, get_nodes, parse_file, parse_text, strip_quotes, walk_nodes

MOD_DIR = Path(__file__).resolve().parent.parent / "mod"
EFFECTS = "common/scripted_effects/DHGE_s38_spain_effects.txt"
EVENTS = "events/DHGE_s38_spain_events.txt"
IDEAS = "common/ideas/DHGE_s38_spain_ideas.txt"
OLD_EVENTS = "events/SPA_events.txt"
STRATEGY = "common/ai_strategy/DHGE_s38_spain.txt"
LOC = {lang: f"localisation/{lang}/DHGE_s38_spain_l_{lang}.yml" for lang in ("simp_chinese", "english")}
CATEGORIES = "common/decisions/categories/03_military_decision_categories.txt"
ITA = "common/decisions/ITA_decisions.txt"
SOV = "common/decisions/SOV_decisions.txt"
PACING = "common/on_actions/DHGE_v241_theater_pacing.txt"
MED = "common/on_actions/DHGE_v3_med_on_actions.txt"
BALANCE = "common/on_actions/DHGE_war_balance_on_actions.txt"

MOROCCO = {290, 699, 950, 951, 954}
START = (1938, 9, 28)
OLD_STARTS = ((1933, 1, 1), (1946, 1, 1), (1950, 6, 25))
SPENDING = "taxation_level_3 social_spending_level_3 research_spending_level_3 army_spending_level_5".split()
STARTUP_FRACTURE = -0.10  # DHGE_dyn_SPA_frac_stab: DHGE_v3_med_on_actions.txt for SPA, the start effect for SPN


@lru_cache(maxsize=None)
def tree(rel: str) -> tuple[Node, ...]:
    return tuple(parse_file(MOD_DIR / rel))


@lru_cache(maxsize=None)
def world() -> builder.World:
    return builder.World()


@lru_cache(maxsize=None)
def body() -> tuple[Node, ...]:
    return tuple(parse_text("\n".join(spain.bodies()["SPA"])))


def effect(name: str) -> list[Node]:
    node, = get_nodes(tree(EFFECTS), name)
    return children_of(node)


def every(nodes, key: str) -> list[Node]:
    return [node for node in walk_nodes(nodes) if node.key == key]


def words(nodes, key: str) -> list[str]:
    return [strip_quotes(node.value) for node in every(nodes, key) if isinstance(node.value, str)]


def states_handed_over() -> set[int]:
    creation, = every(tree(EFFECTS), "create_dynamic_country")
    limit, = every([creation], "limit")
    return {int(s) for s in words([limit], "state")}


def handed_provinces() -> dict[str, list[int]]:
    out: dict[str, list[int]] = {"SPN": [], "SPA": []}
    for scope in walk_nodes(effect("DHGE_s38_spain_start_effect")):
        if scope.key in out and isinstance(scope.value, list):
            out[scope.key] += [int(n.value) for n in get_nodes(children_of(scope), "set_province_controller")]
    return out


def controllers(handed: dict[str, list[int]] | None = None) -> dict[int, str]:
    states, handed = states_handed_over(), handed or handed_provinces()
    out = {}
    for sid, state in world().states.items():
        if state.owner == "SPA":
            out.update({province: "SPN" if sid in states else "SPA" for province in state.provinces})
    out.update({province: tag for tag, provinces in handed.items() for province in provinces})
    return out


def misplaced(control: dict[int, str]) -> list[str]:
    out = []
    for stem, army in oob.armies().items():
        side = stem.split("_")[2]
        places = [(u.name, u.location) for u in army.units]
        places += [(f.name, place) for f in army.fleets for place in (f.base, *(t.base for t in f.task_forces))]
        out += [f"{stem}: {name} in {place}" for name, place in places if control.get(place) != side]
    return out


def date(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in strip_quotes(text).split("."))


def holds(nodes: list[Node], start: tuple, today: tuple, facts: dict[str, bool]) -> bool:
    """A limit under a start and a date. Everything else has to be listed in facts, by key or by 'key value'."""
    def one(node: Node) -> bool:
        parts = children_of(node) if isinstance(node.value, list) else []
        if node.key in ("AND", "OR", "NOT"):
            results = [one(part) for part in parts]
            return all(results) if node.key == "AND" else any(results) if node.key == "OR" else not any(results)
        if node.key == "DHGE_start_1938":
            return ((1938, 9, 1) < start < (1939, 1, 1)) == (node.value == "yes")
        if node.key == "date":
            return today < date(node.value) if node.op == "<" else today > date(node.value)
        key = node.key if isinstance(node.value, list) else f"{node.key} {node.value}"
        return facts[key]
    return all(one(node) for node in nodes)


def block_after(nodes, name: str, key: str) -> list[Node]:
    found, = (node for node in walk_nodes(nodes) if node.key == name and isinstance(node.value, list))
    part, = get_nodes(children_of(found), key)
    return children_of(part)


def limit_with(nodes, *wanted: str) -> list[Node]:
    found = [children_of(node) for node in every(nodes, "limit")
             if set(wanted) <= {f"{n.key} {n.op} {n.value}" for n in walk_nodes(children_of(node)) if isinstance(n.value, str)}]
    assert len(found) == 1, (wanted, len(found))
    return found[0]


def phase_two() -> list[Node]:
    branches = [node for node in every(tree(PACING), "else_if") if "DHGE_V251_SCW_PHASE2" in str(children_of(node))]
    innermost, = (node for node in branches if not any(other in walk_nodes(children_of(node)) for other in branches))
    return children_of(get_nodes(children_of(innermost), "limit")[0])


def postwar() -> list[Node]:
    return limit_with(tree(MED), "date > 1939.1.1", "has_country_flag = DHGE_SPA_v3_postwar_unlocked")


def feelings(ideas: list[str], leader_traits: list[str], base: tuple[float, float], popularity: float) -> tuple[float, float]:
    total = Counter(stability_factor=0.0, war_support_factor=0.0)
    for idea in ideas:
        if idea in shared.advisors():
            sources = [shared.traits()[t] for t in shared.advisors()[idea][2]]
        else:
            sources = [shared.idea_categories()[idea][1]]
        for source in sources:
            total.update(shared.factors(source))
    for trait in leader_traits:
        total.update(shared.factors(shared.traits()[trait]))
    stability = base[0] + total["stability_factor"] + STARTUP_FRACTURE + popularity * shared.POPULARITY_SHARE
    return round(stability, 3), round(base[1] + total["war_support_factor"], 3)


@skip_unless_assets()
class Republic(unittest.TestCase):
    def test_the_builder_accepts_the_body(self):
        text = "\n".join(spain.bodies()["SPA"])
        self.assertEqual([], list(builder.body_problems(world(), "SPA", text)))
        self.assertEqual(["SPA"], list(spain.bodies()))

    def test_popularities_add_up(self):
        for nodes in (body(), tree(EFFECTS)):
            for block in every(nodes, "set_popularities"):
                self.assertEqual(100, sum(int(n.value) for n in children_of(block)))

    def test_people_and_ideas_exist(self):
        for name in words(body(), "retire_character"):
            self.assertIn(name, shared.recruited("SPA"))
        known = set(shared.idea_categories()) | set(shared.advisors())
        for idea in shared.listed(list(body()), "add_ideas"):
            self.assertIn(idea, known)

    def test_nobody_is_retired_and_used(self):
        gone = set(words(body(), "retire_character"))
        used = {shared.advisors()[i][0] for i in shared.listed(list(body()), "add_ideas") if i in shared.advisors()}
        used |= set(words(tree(EFFECTS), "is_character"))
        self.assertFalse(gone & used)

    def test_technologies_have_their_parents(self):
        before = {n.key for block in get_nodes(shared.history("SPA"), "set_technology") for n in children_of(block)}
        self.assertFalse(before & set(spain.TECHS), "a technology of 1933 is listed again")
        have = before | set(spain.TECHS)
        self.assertEqual(len(spain.TECHS), len(set(spain.TECHS)))
        self.assertTrue(140 <= len(have - {"popup"}) <= 150, len(have))
        for name in spain.TECHS:
            tech = shared.techs()[name]
            self.assertLessEqual(tech.year, 1938, name)
            self.assertTrue(not tech.before or tech.before & have, f"{name}: none of {tech.before}")
            self.assertLessEqual(tech.needs, have, name)
            self.assertFalse(tech.excludes & have, name)

    def test_technologies_for_the_army(self):
        have = {n.key for block in get_nodes(shared.history("SPA"), "set_technology") for n in children_of(block)}
        have |= set(spain.TECHS)
        self.assertEqual(set(), oob.required_techs()["SPA"] - have)

    def test_stability_and_war_support(self):
        ideas = [i for i in shared.listed(list(body()), "add_ideas")]
        ideas += [i for i in shared.ideas_in_1938("SPA") if i not in ideas and shared.slot(i) in ("economic_system", "civil_rights", "trade_laws")]
        ideas += [*SPENDING, "SPA_La_Guerra_Civil"]
        laws = {"mixed_economy", "limited_civil_liberties"}
        ideas = [*dict.fromkeys([*ideas, *laws])]
        shares = {n.key: int(n.value) for n in children_of(every(body(), "set_popularities")[0])}
        got = feelings(ideas, [], (spain.BASE_STABILITY, spain.BASE_WAR_SUPPORT), shares["democratic"] / 100)
        self.assertEqual((0.30, 0.55), got)


@skip_unless_assets()
class Armies(unittest.TestCase):
    def test_the_builder_accepts_the_files(self):
        files = oob.unit_files()
        self.assertEqual({"DHGE_1938_SPA", "DHGE_1938_SPA_south", "DHGE_1938_SPN"}, set(files))
        for stem, text in files.items():
            # The southern file uses the templates of the main one.
            borrowed = files["DHGE_1938_SPA"] if stem == "DHGE_1938_SPA_south" else ""
            relations = builder.Diplomacy(world(), {})
            self.assertEqual([], list(builder.unit_problems(world(), stem, stem.split("_")[2], text, relations, borrowed)))

    def test_numbers_of_the_plan(self):
        count = {stem: len(army.units) for stem, army in oob.armies().items()}
        self.assertEqual({"DHGE_1938_SPA": 32, "DHGE_1938_SPA_south": 5, "DHGE_1938_SPN": 48}, count)
        for side in ("SPA", "SPN"):
            names = [u.name for stem, a in oob.armies().items() if stem.split("_")[2] == side for u in a.units]
            self.assertEqual(len(names), len(set(names)))

    def test_templates(self):
        for stem, army in oob.armies().items():
            parent = oob.armies()["DHGE_1938_SPA"] if stem.endswith("_south") else army
            names = {t.name for t in parent.templates}
            self.assertLessEqual({u.template for u in army.units}, names)
            for template in army.templates:
                for slots in (template.regiments, template.support):
                    places = [(s.x, s.y) for s in slots]
                    self.assertEqual(len(places), len(set(places)), template.name)

    def test_everybody_stands_on_his_own_ground(self):
        self.assertEqual([], misplaced(controllers()))

    def test_a_lost_handover_is_noticed(self):
        handed = {tag: list(p) for tag, p in handed_provinces().items()}
        handed["SPN"].remove(872)
        handed["SPA"].remove(9845)
        found = " ".join(misplaced(controllers(handed)))
        self.assertIn("872", found)
        self.assertIn("9845", found)

    def test_air_bases(self):
        control = controllers()
        states = states_handed_over()
        for stem, army in oob.armies().items():
            for wing in army.wings:
                mine = wing.state in states
                self.assertEqual(stem == "DHGE_1938_SPN", mine, wing)
                self.assertIn(control[world().states[wing.state].provinces[0]], ("SPA", "SPN"))

    def test_only_one_italian_division_goes_home(self):
        army = oob.armies()["DHGE_1938_SPN"]
        self.assertEqual(1, sum(u.template == oob.WITHDRAWN for u in army.units))
        self.assertEqual(4, sum(u.template in (oob.WITHDRAWN, oob.MOTORIZED, oob.ARROWS) for u in army.units))
        events = {first_scalar(children_of(n), "id"): n for n in get_nodes(tree(EVENTS), "country_event")}
        gone = {name: [strip_quotes(first_scalar(children_of(b), "division_template")) for b in every([node], "delete_unit_template_and_units")]
                for name, node in events.items()}
        # The Littorio goes after the victory; the Arrows are Spaniards for the most part and stay.
        self.assertEqual({"DHGE_s38_spain.3": [oob.WITHDRAWN], "DHGE_s38_spain.8": [oob.MOTORIZED]}, {k: v for k, v in gone.items() if v})

    def test_production_fits_the_factories(self):
        for stem in ("DHGE_1938_SPA", "DHGE_1938_SPN"):
            mine = states_handed_over()
            have = sum(state.levels.get("arms_factory", 0) for sid, state in world().states.items()
                       if state.owner == "SPA" and (sid in mine) == (stem == "DHGE_1938_SPN"))
            self.assertLessEqual(sum(line.factories for line in oob.armies()[stem].lines), have)


@skip_unless_assets()
class StartEffect(unittest.TestCase):
    def test_files_are_balanced(self):
        for rel in (EFFECTS, EVENTS, IDEAS, STRATEGY, CATEGORIES, ITA, SOV, PACING, MED):
            balanced, errors = check_brace_balance((MOD_DIR / rel).read_text(encoding="utf-8-sig"))
            self.assertTrue(balanced, (rel, errors[:1]))

    def test_guard(self):
        node, = effect("DHGE_s38_spain_start_effect")
        self.assertEqual("if", node.key)
        limit = children_of(get_nodes(children_of(node), "limit")[0])
        words_ = {(n.key, n.value) for n in limit if isinstance(n.value, str)}
        self.assertLessEqual({("tag", "SPA"), ("DHGE_start_1938", "yes")}, words_)

    def test_order(self):
        text = (MOD_DIR / EFFECTS).read_text(encoding="utf-8")
        text = text[:text.index("\nDHGE_s38_spain_nationalist_setup_effect = {")]
        steps = ["set_global_flag = Spanish_Civil_War", "create_dynamic_country", "DHGE_s38_spain_nationalist_setup_effect",
                 "SPA_Spanish_Civil_War_Modifier", "set_nationality = SPN", "DHGE_s38_spain_nationalist_people_effect",
                 "set_province_controller = 872", "CRO_BlackLegion", 'load_oob = "DHGE_1938_SPN"', 'load_oob = "DHGE_1938_SPA_south"',
                 "DHGE_s38_spain_morocco_effect", "leave_faction", "declare_war_on", "add_ideas = SPA_La_Guerra_Civil",
                 "DHGE_s38_spain.1", "DHGE_S38_SPAIN_START"]
        places = [text.index(step) for step in steps]
        self.assertEqual(sorted(places), places)

    def test_the_legion_comes_after_the_war_and_ends_with_it(self):
        text = (MOD_DIR / EFFECTS).read_text(encoding="utf-8")
        start, setup = text.split("\nDHGE_s38_spain_nationalist_setup_effect = {")
        self.assertGreater(start.index("SPN = { add_ideas = DHGE_s38_SPN_condor }"), start.index("declare_war_on"))
        self.assertNotIn("DHGE_s38_SPN_condor", setup)
        cancel = block_after(tree(IDEAS), "DHGE_s38_SPN_condor", "cancel")
        for war, enemy, ends in ((True, True, False), (False, False, True), (True, False, True)):
            facts = {"has_war no": not war, "any_enemy_country": enemy}
            self.assertEqual(ends, holds(cancel, START, START, facts), (war, enemy))

    def test_states(self):
        spanish = {sid for sid, state in world().states.items() if state.owner == "SPA"}
        states = states_handed_over()
        self.assertEqual(set(), states - spanish)
        self.assertLessEqual(MOROCCO, states)
        self.assertIn(176, states)
        for sid in (41, 165, 167, 168):
            self.assertNotIn(sid, states)

    def test_provinces_change_hands_once(self):
        handed, states = handed_provinces(), states_handed_over()
        every_one = handed["SPN"] + handed["SPA"]
        self.assertEqual((21, 4, 25), (len(handed["SPN"]), len(handed["SPA"]), len(set(every_one))))
        for tag, provinces in handed.items():
            for province in provinces:
                self.assertEqual("land", world().provinces[province][0])
                self.assertEqual(tag == "SPA", world().state_of[province] in states, province)

    def test_the_wars_that_must_not_be(self):
        keys = {node.key for rel in (EFFECTS, EVENTS) for node in walk_nodes(tree(rel))}
        self.assertFalse(keys & {"white_peace", "add_to_faction", "add_to_war"})
        war, = every(tree(EFFECTS), "declare_war_on")
        self.assertEqual(("SPA", "civil_war"), (first_scalar(children_of(war), "target"), first_scalar(children_of(war), "type")))

    def test_names_exist(self):
        known = set(shared.idea_categories()) | set(shared.advisors())
        nodes = [*tree(EFFECTS), *tree(EVENTS)]
        for key in ("add_ideas", "remove_ideas", "has_idea"):
            for idea in shared.listed(every(nodes, key), key):
                self.assertIn(idea, known, key)
        for key in ("is_character", "character", "has_character", "retire_character"):
            for name in words(nodes, key):
                self.assertIn(name, shared.characters(), key)
        modifiers = {n.key for path in shared.merged("common/dynamic_modifiers") for n in parse_file(path)}
        for name in words(nodes, "modifier"):
            self.assertIn(name, modifiers)
        effects = shared.scripted_effects()
        for name in ("Assign_Continent_Flags", "update_money_gui_effect"):
            self.assertIn(name, effects)
        for node in walk_nodes(nodes):
            if (node.key or "").endswith("_effect") and node.value == "yes":
                self.assertIn(node.key, effects)
        levels = {n.key for path in shared.merged("common/autonomous_states") for n in walk_nodes(parse_file(path))}
        levels |= {strip_quotes(n.value) for path in shared.merged("common/autonomous_states")
                   for n in walk_nodes(parse_file(path)) if n.key == "id" and isinstance(n.value, str)}
        for name in words(nodes, "autonomy_state"):
            self.assertIn(name, levels)

    def test_sprites_and_traits(self):
        text = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in shared.merged("interface", "*.gfx"))
        sprites = set(re.findall(r'name\s*=\s*"?(GFX_[\w.]+)', text))
        nodes = [*tree(EFFECTS), *tree(EVENTS)]
        for key in ("large", "small", "picture"):
            for name in words(nodes, key):
                self.assertIn(name, sprites)
        self.assertIn("GFX_idea_" + words(tree(IDEAS), "picture")[0], sprites)
        unit_traits = {t.key for path in shared.merged("common/unit_leader") for root in get_nodes(parse_file(path), "leader_traits")
                       for t in children_of(root)}
        for general in every(nodes, "corps_commander"):
            for block in get_nodes(children_of(general), "traits"):
                self.assertLessEqual({t.key or t.value for t in children_of(block)}, unit_traits)

    def test_nothing_in_two_law_slots(self):
        ideas = shared.listed(every(effect("DHGE_s38_spain_nationalist_setup_effect"), "add_ideas"), "add_ideas")
        slots = [shared.slot(idea) for idea in ideas if shared.slot(idea)]
        self.assertEqual(len(slots), len(set(slots)), slots)

    def test_stability_and_war_support_of_the_nationalists(self):
        setup = effect("DHGE_s38_spain_nationalist_setup_effect")
        ideas = shared.listed(every(setup, "add_ideas"), "add_ideas")
        ideas += ["DHGE_v250_SPA_Juan_Antonio_Suanzes_AM", "SPA_La_Guerra_Civil"]
        base = tuple(float(first_scalar(setup, key)) for key in ("set_stability", "set_war_support"))
        got = feelings(ideas, ["POSITION_Caudillo", "SUBIDEOLOGY_Falangism"], base, 0.45)
        self.assertAlmostEqual(0.45, got[0], delta=0.01)
        self.assertAlmostEqual(0.65, got[1], delta=0.01)

    def test_the_republic_does_not_come_along(self):
        setup = effect("DHGE_s38_spain_nationalist_setup_effect")
        removed = set(shared.listed(every(setup, "remove_ideas"), "remove_ideas"))
        given = set(shared.listed(list(body()), "add_ideas"))
        self.assertEqual({"law_war_economy", "law_service_by_requirement"}, given - removed)
        cleared = set(words(setup, "clr_country_flag"))
        self.assertEqual(set(words(body(), "set_country_flag")), cleared)


@skip_unless_assets()
class Events(unittest.TestCase):
    def events(self) -> dict[str, list[Node]]:
        return {first_scalar(children_of(n), "id"): children_of(n) for n in get_nodes(tree(EVENTS), "country_event")}

    def test_every_called_event_exists_and_is_only_triggered(self):
        events = self.events()
        called = {first_scalar(children_of(n), "id") for n in [*every(tree(EFFECTS), "country_event")] if isinstance(n.value, list)}
        self.assertEqual({f"DHGE_s38_spain.{i}" for i in range(1, 8)}, called)
        self.assertLessEqual(called, set(events))
        for name, fields in events.items():
            self.assertEqual("yes", first_scalar(fields, "is_triggered_only"), name)
            trigger, = get_nodes(fields, "trigger")
            self.assertEqual("yes", first_scalar(children_of(trigger), "DHGE_start_1938"), name)
            self.assertLessEqual(len(get_nodes(fields, "option")), 4)
            self.assertEqual(first_scalar(fields, "hidden") == "yes", not get_nodes(fields, "option"), name)

    def test_staying_is_the_first_answer(self):
        first, second = get_nodes(self.events()["DHGE_s38_spain.1"], "option")
        self.assertFalse(every([first], "change_tag_from"))
        self.assertEqual(["SPA"], words([second], "change_tag_from"))

    def test_a_player_in_burgos_gives_the_computer_bonus_back(self):
        """All that the difficulty level hands out at war leaves Burgos before the switch and comes to the Republic after it."""
        rel = "common/scripted_effects/_Difficulty_System_scripted_effects.txt"
        bonus, = get_nodes(parse_file(MOD_DIR / rel), "add_ai_war_time_buffs")
        _stay, go = get_nodes(self.events()["DHGE_s38_spain.1"], "option")
        steps = [(who.key, node) for who in children_of(get_nodes(children_of(go), "hidden_effect")[0]) if isinstance(who.value, list)
                 for node in children_of(who)]
        switch = next(i for i, (_who, node) in enumerate(steps) if node.key == "change_tag_from")
        taken = {idea for who, node in steps[:switch] if who == "SPN" for idea in words([node], "remove_ideas")}
        self.assertEqual(set(words([bonus], "add_ideas")), taken)
        self.assertIn(("SPA", "add_ai_war_time_buffs"), [(who, node.key) for who, node in steps[switch:]])

    def after_the_war(self, name: str) -> list[Node]:
        event, = (n for n in get_nodes(tree(OLD_EVENTS), "country_event") if first_scalar(children_of(n), "id") == name)
        hidden, = every([event], "hidden_effect")
        return [n for n in get_nodes(children_of(hidden), "if")
                if first_scalar(children_of(get_nodes(children_of(n), "limit")[0]), "DHGE_start_1938") == "yes"]

    def test_the_volunteers_go_home_after_the_victory(self):
        call, = every(self.after_the_war("SPN_PostWar.1"), "country_event")
        self.assertEqual(("DHGE_s38_spain.8", "90"), (first_scalar(children_of(call), "id"), first_scalar(children_of(call), "days")))
        option, = get_nodes(self.events()["DHGE_s38_spain.8"], "option")
        self.assertEqual(["DHGE_SPA_ctv_expedition_aid"], words([option], "remove_ideas"))

    def test_the_republic_votes_again_after_the_war(self):
        politics, = every(self.after_the_war("SPA_PostWar.1"), "set_politics")
        fields = children_of(politics)
        self.assertEqual("yes", first_scalar(fields, "elections_allowed"))
        last, months = date(first_scalar(fields, "last_election")), int(first_scalar(fields, "election_frequency"))
        self.assertGreater((last[0] + months // 12, *last[1:]), (1940, 1, 1), "no election may be overdue at once")

    def test_the_weekly_look_can_run_again(self):
        self.assertIsNone(first_scalar(self.events()["DHGE_s38_spain.5"], "fire_only_once"))

    def test_third_phase_does_what_the_monthly_script_does(self):
        monthly = {idea for idea in words(tree(PACING), "remove_ideas") if "SCW" in idea}
        monthly |= set(words(every(tree(BALANCE), "on_monthly_SPA"), "remove_ideas"))
        early = {"DHGE_v241_SCW_unplanned_offensive", "DHGE_v301_SCW_phase1_brake", "DHGE_v302_SCW_rep_defensive_anchor"}
        brakes = set(words(effect("DHGE_s38_spain_brakes_on_effect"), "add_ideas"))
        off = set(words(effect("DHGE_s38_spain_brakes_off_effect"), "remove_ideas"))
        self.assertLessEqual(brakes, off)
        self.assertFalse(brakes & early)
        self.assertLessEqual(off, monthly)


@skip_unless_assets()
class Guards(unittest.TestCase):
    CLOSED = [(ITA, "ITA_Send_in_the_First_Wave_of_Corpo_Truppe_Volontarie"), (ITA, "ITA_Send_in_the_First_Wave_of_Material"),
              (ITA, "ITA_Send_in_the_First_Wave_of_Material_AI"), (SOV, "SOV_Seize_Spanish_Gold_Reserves"),
              (SOV, "SOV_Send_International_Brigades"), (CATEGORIES, "SPA_Spanish_Civil_War_category")]

    def test_old_aid_is_closed_in_1938_only(self):
        for rel, name in self.CLOSED:
            visible = block_after(tree(rel), name, "visible")
            facts = {n.key if isinstance(n.value, list) else f"{n.key} {n.value}": True for n in walk_nodes(visible)}
            facts["any_enemy_country"] = False
            self.assertFalse(holds(visible, START, START, facts), name)
            for start in OLD_STARTS:
                self.assertTrue(holds(visible, start, (1937, 1, 1), facts), (name, start))

    def test_a_lost_guard_is_noticed(self):
        rel, name = self.CLOSED[0]
        visible = [n for n in block_after(tree(rel), name, "visible") if not every([n], "DHGE_start_1938")]
        facts = {n.key: True for n in visible} | {"any_enemy_country": False}
        self.assertTrue(holds(visible, START, START, facts))

    def test_third_phase_waits_for_the_end_of_the_ebro(self):
        for day, wanted in (((1938, 9, 29), True), ((1938, 10, 1), True), ((1938, 11, 15), True), ((1938, 11, 16), False)):
            self.assertEqual(wanted, holds(phase_two(), START, day, {}), day)
        for start in OLD_STARTS:
            for day in ((1937, 12, 1), (1938, 9, 30), (1938, 10, 1), (1938, 11, 1), (1939, 1, 1)):
                self.assertEqual(day < (1938, 10, 1), holds(phase_two(), start, day, {}), (start, day))

    def test_postwar_waits_for_the_war_in_europe(self):
        facts = {"has_war no": True, "has_country_flag DHGE_SPA_v3_postwar_unlocked": False}
        for day, wanted in (((1939, 4, 1), False), ((1939, 9, 1), False), ((1939, 10, 1), True)):
            self.assertEqual(wanted, holds(postwar(), START, day, facts), day)
        for start in OLD_STARTS:
            for day in ((1938, 12, 1), (1939, 2, 1), (1939, 10, 1)):
                self.assertEqual(day > (1939, 1, 1), holds(postwar(), start, day, facts), (start, day))

    def test_strategies_are_for_1938(self):
        for node in tree(STRATEGY):
            enable = children_of(get_nodes(children_of(node), "enable")[0])
            self.assertEqual("yes", first_scalar(enable, "DHGE_start_1938"), node.key)
        self.assertEqual(["165"], words(tree(STRATEGY), "state"))


class Texts(unittest.TestCase):
    @staticmethod
    def texts(rel: str) -> dict[str, str]:
        return dict(re.findall(r'^ ([\w.]+):0 "(.*)"$', (MOD_DIR / rel).read_text(encoding="utf-8-sig"), re.M))

    def wanted(self) -> set[str]:
        keys = {w for key in ("title", "name", "desc", "custom_effect_tooltip") for rel in (EVENTS, EFFECTS)
                for w in words(tree(rel), key) if w.startswith("DHGE_s38_")}
        keys |= set(words(body(), "desc"))
        return keys | {"DHGE_s38_SPN_condor", "DHGE_s38_SPN_condor_desc"}

    def test_both_languages_are_complete(self):
        for rel in LOC.values():
            self.assertEqual(self.wanted(), set(self.texts(rel)), rel)

    def test_encoding_and_line_form(self):
        for lang, rel in LOC.items():
            raw = (MOD_DIR / rel).read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), rel)
            lines = raw.decode("utf-8-sig").splitlines()
            self.assertEqual(f"l_{lang}:", lines[0])
            self.assertEqual(len(lines) - 1, len(self.texts(rel)))
        for rel in (EFFECTS, EVENTS, IDEAS, STRATEGY):
            self.assertFalse((MOD_DIR / rel).read_bytes().startswith(b"\xef\xbb\xbf"), rel)

    def test_a_player_can_read_them(self):
        for lang, rel in LOC.items():
            for key, text in self.texts(rel).items():
                self.assertNotIn("\u3007", text)
                self.assertNotRegex(text, r"DHGE_|SPN|_tt", key)
                self.assertNotIn('"', text, key)
                if lang == "english":
                    self.assertNotRegex(text, r"[\u4e00-\u9fff]", key)

    def test_party_names_exist(self):
        for lang in ("simp_chinese", "english"):
            for key in {w for nodes in (body(), tree(EFFECTS)) for block in every(nodes, "set_party_name")
                        for w in words([block], "name") + words([block], "long_name")}:
                self.assertIn(key, shared.localised(lang))


if __name__ == "__main__":
    unittest.main()
