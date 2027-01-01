"""1938 start: old spirits, decisions and texts that have to follow the start date.

Every condition is evaluated as the game would, for a start, a day and a list of facts: what the 1938 start changes, and
that the other three starts keep their dates."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
import re
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pdx_parser import Node, check_brace_balance, children_of, first_scalar, get_nodes, parse_file, strip_quotes, walk_nodes

MOD = Path(__file__).resolve().parent.parent / "mod"
DECISIONS = "common/decisions/"
ASIA_IDEAS = "common/ideas/DHGE_v301_asia_ideas.txt"
THEATER_IDEAS = "common/ideas/DHGE_v241_theater_ideas.txt"
MED_IDEAS = "common/ideas/DHGE_v302_ef_med_ideas.txt"
PHASE_C = DECISIONS + "DHGE_phase_c_decisions.txt"
CHINA = DECISIONS + "DHGE_china_decisions.txt"
CORE = DECISIONS + "DHGE_v3_core_decisions.txt"
BALANCE = DECISIONS + "DHGE_sino_jap_balance_decisions.txt"
FOUR_STAGE = DECISIONS + "DHGE_rt_prep_decisions.txt"
LEGACY = DECISIONS + "DHGE_v510_china_resistance_decisions.txt"
CATEGORIES = DECISIONS + "categories/03_military_decision_categories.txt"
MONTHLY = "common/on_actions/DHGE_war_balance_on_actions.txt"
PACING = "common/on_actions/DHGE_v241_theater_pacing.txt"
SPAIN = "common/scripted_effects/DHGE_s38_spain_effects.txt"
DELAYS = "common/scripted_effects/DHGE_s38_world_asia_effects.txt"
EVENTS = "events/DHGE_phase1_chi_events.txt"
CARD = "common/bookmarks/DHGE_1938.txt"
LOC = {lang: f"localisation/{lang}/DHGE_s38_oldevents_l_{lang}.yml" for lang in ("simp_chinese", "english")}

S38 = (1938, 9, 28)
S50 = (1950, 1, 1)
OLD_STARTS = ((1933, 1, 1), (1946, 1, 1), S50)


@lru_cache(maxsize=None)
def tree(rel: str) -> tuple[Node, ...]:
    return tuple(parse_file(MOD / rel))


@lru_cache(maxsize=None)
def start_1938() -> tuple[Node, ...]:
    node, = get_nodes(tree("common/scripted_triggers/DHGE_scenario_triggers.txt"), "DHGE_start_1938")
    return tuple(children_of(node))


def day(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in strip_quotes(text).split("."))


def holds(nodes, start: tuple, today: tuple, facts: dict[str, bool]) -> bool:
    """Dates and the start are worked out; anything else has to be in facts, as 'key value' or as the key of a block."""
    def compare(node: Node, value: tuple) -> bool:
        return value < day(node.value) if node.op == "<" else value > day(node.value)

    def one(node: Node) -> bool:
        parts = children_of(node) if isinstance(node.value, list) else []
        if node.key == "if":
            limit, = get_nodes(parts, "limit")
            return not all(map(one, children_of(limit))) or all(one(p) for p in parts if p is not limit)
        if node.key in ("AND", "OR", "NOT"):
            results = [one(part) for part in parts]
            return all(results) if node.key == "AND" else any(results) if node.key == "OR" else not any(results)
        if node.key == "DHGE_start_1938":
            return all(map(one, start_1938())) == (node.value == "yes")
        if node.key in ("date", "has_start_date"):
            return compare(node, today if node.key == "date" else start)
        return facts[node.key if isinstance(node.value, list) else f"{node.key} {node.value}"]
    return all(map(one, nodes))


def definition(rel: str, name: str) -> list[Node]:
    found, = (node for node in walk_nodes(tree(rel)) if node.key == name and isinstance(node.value, list))
    return children_of(found)


def part(rel: str, name: str, key: str) -> list[Node]:
    found, = get_nodes(definition(rel, name), key)
    return children_of(found)


def without_guard(nodes: list[Node]) -> list[Node]:
    return [n for n in nodes if not any(w.key == "DHGE_start_1938" for w in walk_nodes([n]))]


def words(nodes, key: str) -> list[str]:
    return [strip_quotes(n.value) for n in walk_nodes(nodes) if n.key == key and isinstance(n.value, str)]


class SpanishSpirits(unittest.TestCase):
    """The second phase of the war lasts until 16 November in the 1938 start."""
    LAST_DAY = {  # the last day on which the other starts keep the spirit
        (ASIA_IDEAS, "DHGE_v301_SCW_phase2_grind"): (1938, 10, 1),
        (THEATER_IDEAS, "DHGE_v241_SCW_attrition_waning"): (1938, 11, 1),
        (MED_IDEAS, "DHGE_v302_SCW_rep_phase2_anchor"): (1938, 11, 1),
        (MED_IDEAS, "DHGE_v302_SCW_rif_brake"): (1938, 10, 1),
        (MED_IDEAS, "DHGE_v302_SCW_emergency_hold"): (1938, 11, 1),
    }
    HOLD = "DHGE_v302_SCW_emergency_hold"
    AT_WAR = {"is_ai no": False, "has_war no": False, "any_enemy_country": True, "has_cosmetic_tag SPN": False,
               "surrender_progress 0.38": False}

    def cancelled(self, key: tuple[str, str], start: tuple, today: tuple, **changed: bool) -> bool:
        return holds(part(*key, "cancel"), start, today, self.AT_WAR | changed)

    def test_all_spirits_of_the_start_are_checked(self):
        given = set(words(definition(SPAIN, "DHGE_s38_spain_brakes_on_effect"), "add_ideas"))
        self.assertEqual({name for _, name in self.LAST_DAY} - {"DHGE_v302_SCW_rif_brake", self.HOLD}, given)

    def test_held_until_the_sixteenth(self):
        for key in self.LAST_DAY:
            for today in (S38, (1938, 10, 2), (1938, 11, 2), (1938, 11, 15), (1938, 11, 16)):
                self.assertFalse(self.cancelled(key, S38, today), (key[1], today))
            for today in ((1938, 11, 17), (1939, 1, 1)):
                self.assertTrue(self.cancelled(key, S38, today), (key[1], today))

    def test_other_starts_keep_their_dates(self):
        for key, last in self.LAST_DAY.items():
            for start in OLD_STARTS:
                for today in ((1937, 12, 1), last, (*last[:2], 2), (1938, 11, 15), (1938, 11, 17)):
                    self.assertEqual(today > last, self.cancelled(key, start, today), (key[1], start, today))

    def test_the_other_reasons_still_end_them(self):
        for key in self.LAST_DAY:
            for reason in ({"is_ai no": True}, {"has_war no": True}, {"any_enemy_country": False}):
                for start in (S38, OLD_STARTS[0]):
                    self.assertTrue(self.cancelled(key, start, (1938, 9, 29), **reason), (key[1], reason))

    def pulse(self, action: str, start: tuple, today: tuple, progress: float, held: bool) -> bool:
        """Whether the monthly pulse of the second phase gives the emergency hold, or takes it away."""
        limits = [children_of(get_nodes(children_of(n), "limit")[0]) for n in walk_nodes(tree(PACING))
                  if n.key in ("if", "else_if") and [c.key for c in children_of(n)] == ["limit", action]
                  and words([n], action) == [self.HOLD]]
        limit, = (nodes for nodes in limits if any(n.key == "date" for n in walk_nodes(nodes)))
        facts = {f"has_idea {self.HOLD}": held, "surrender_progress 0.36": progress > 0.36, "surrender_progress 0.26": progress < 0.26}
        return holds(limit, start, today, facts)

    def test_a_side_near_collapse_gets_the_emergency_hold(self):
        for today in ((1938, 10, 1), (1938, 11, 1)):
            self.assertTrue(self.pulse("add_ideas", S38, today, 0.39, held=False), today)
            self.assertFalse(self.pulse("add_ideas", S38, today, 0.30, held=False), today)
            self.assertFalse(self.pulse("remove_ideas", S38, today, 0.39, held=True), today)
            self.assertTrue(self.pulse("remove_ideas", S38, today, 0.20, held=True), today)
        self.assertFalse(self.pulse("add_ideas", S38, (1938, 12, 1), 0.39, held=False))
        self.assertTrue(self.pulse("remove_ideas", S38, (1938, 12, 1), 0.39, held=True))
        self.assertIn(self.HOLD, words(definition(SPAIN, "DHGE_s38_spain_brakes_off_effect"), "remove_ideas"))

    def test_the_hold_in_the_other_starts(self):
        for start in OLD_STARTS:
            for today in ((1937, 12, 1), (1938, 9, 1), (1938, 10, 1), (1938, 11, 1), (1938, 12, 1)):
                second_phase = today < (1938, 10, 1)
                self.assertEqual(second_phase, self.pulse("add_ideas", start, today, 0.39, held=False), (start, today))
                self.assertEqual(not second_phase, self.pulse("remove_ideas", start, today, 0.39, held=True), (start, today))

    def test_urban_defence_ends_with_the_phase(self):
        # v7.1.0 wraps the whole monthly effect in one condition that keeps it out of the 1950 start
        gate, = get_nodes(part(MONTHLY, "on_monthly_SPA", "effect"), "if")
        first = get_nodes(children_of(gate), "if")[0]
        self.assertEqual({"DHGE_SPA_no_pasaran_attrition"}, set(words([first], "add_ideas")))
        limit = [n for block in (gate, first) for n in children_of(get_nodes(children_of(block), "limit")[0])]
        facts = {"has_cosmetic_tag SPN": False, "is_ai yes": True, "has_idea SPA_La_Guerra_Civil": True, "any_enemy_country": True}
        for today, wanted in (((1938, 10, 1), True), ((1938, 11, 1), True), ((1938, 12, 1), False)):
            self.assertEqual(wanted, holds(limit, S38, today, facts), today)
        for start in OLD_STARTS:
            for today in ((1937, 12, 1), (1938, 10, 1), (1938, 11, 1), (1938, 12, 1)):
                self.assertEqual(start != S50 and today < (1938, 11, 1), holds(limit, start, today, facts), (start, today))
        self.assertIn("DHGE_SPA_no_pasaran_attrition",
                      words(definition(SPAIN, "DHGE_s38_spain_brakes_off_effect"), "remove_ideas"))


class ChineseDecisions(unittest.TestCase):
    OPENS = {"SHX": (1941, 6, 1), "GXC": (1941, 6, 1), "YUN": (1941, 6, 1), "QIH": (1941, 6, 1), "XIJ": (1942, 6, 1)}
    SHORT = {"has_political_power 74": True}

    def test_neighbours_are_not_annexed_at_once(self):
        for tag, last in self.OPENS.items():
            available = part(PHASE_C, f"DHGE_CHI_integrate_{tag}", "available")
            for today in (S38, (1938, 11, 27), (1940, 1, 1), last):
                self.assertFalse(holds(available, S38, today, self.SHORT), (tag, today))
            self.assertTrue(holds(available, S38, (*last[:2], 2), self.SHORT), tag)
            for start in OLD_STARTS:
                for today in ((1936, 6, 1), (1936, 6, 2), S38, (1943, 1, 1), (1951, 1, 1)):
                    # the 1950 start has its own China content: the warlord decisions stay closed there since v7.1.0
                    wanted = start != S50 and today > (1936, 6, 1)
                    self.assertEqual(wanted, holds(available, start, today, self.SHORT), (tag, start, today))

    def test_the_price_still_counts(self):
        for tag in self.OPENS:
            available = part(PHASE_C, f"DHGE_CHI_integrate_{tag}", "available")
            self.assertFalse(holds(available, S38, (1943, 1, 1), {"has_political_power 74": False}), tag)

    def test_the_north_west_waits_as_long_as_xinjiang(self):
        name = "DHGE_CHI_lever_coup_northwest_frontier"
        self.assertIn("XIJ", words(part(CHINA, name, "remove_effect"), "target"))
        visible = part(CHINA, name, "visible")
        facts = {f"country_exists {tag}": True for tag in ("XIJ", "XIK", "YUL", "NXA", "QIH")}
        for today in (S38, (1941, 6, 2), self.OPENS["XIJ"], (1942, 6, 2)):
            self.assertEqual(today > self.OPENS["XIJ"], holds(visible, S38, today, facts), today)
        for start in OLD_STARTS:
            for today in ((1941, 6, 1), (1941, 6, 2), (1942, 6, 2), (1951, 1, 1)):
                self.assertEqual(start != S50 and today > (1941, 6, 1), holds(visible, start, today, facts), (start, today))

    def test_the_long_march_is_over(self):
        visible = part(CATEGORIES, "PRC_Long_March", "visible")
        self.assertFalse(holds(visible, S38, S38, {}))
        for start in OLD_STARTS:
            self.assertTrue(holds(visible, start, start, {}), start)

    def test_hundred_regiments_wait_for_august_1940(self):
        raid = part(PHASE_C, "DHGE_PRC_hundred_regiments_raid", "available")
        for today, war, wanted in ((S38, True, False), ((1940, 7, 31), True, False), ((1940, 8, 1), True, True), ((1940, 8, 1), False, False)):
            self.assertEqual(wanted, holds(raid, S38, today, {"has_war_with JAP": war}), (today, war))
        for start in OLD_STARTS:
            self.assertTrue(holds(raid, start, start, {"has_war_with JAP": False}), start)

        sabotage = part(CORE, "DHGE_prc_hundred_regiments_sabotage", "visible")
        facts = {"DHGE_act1_live yes": True, "has_war_with JAP": True, "has_idea DHGE_idea_prc_guerrilla_web": False}
        for today in (S38, (1939, 6, 2), (1940, 7, 31), (1940, 8, 1)):
            self.assertEqual(today > (1940, 7, 31), holds(sabotage, S38, today, facts), today)
        for start in OLD_STARTS:
            for today in ((1939, 6, 1), (1939, 6, 2)):
                self.assertEqual(today > (1939, 6, 1), holds(sabotage, start, today, facts), (start, today))

    def test_japan_does_not_pass_its_law_twice(self):
        visible = part(BALANCE, "DHGE_JAP_national_mobilization_act", "visible")
        for given in (False, True):
            facts = {"original_tag JAP": True, "has_idea DHGE_JAP_wartime_total_mobilization": given}
            self.assertFalse(holds(visible, S38, S38, facts))
            for start in OLD_STARTS:
                self.assertEqual(not given, holds(visible, start, (1938, 9, 28), facts), start)


class DelayedArmies(unittest.TestCase):
    """The timed flags of the 1938 start hold back the event and the decisions that call the same event."""
    BY_HAND = {
        "lsw": ((FOUR_STAGE, "DHGE_rt_CHI_lsw_prep"), (LEGACY, "DHGE_v510_dec_form_lsw")),
        "lpa": ((FOUR_STAGE, "DHGE_rt_CHI_lpa_prep"), (LEGACY, "DHGE_v510_dec_form_lpa")),
    }

    @staticmethod
    def facts(army: str, queued: bool, formed: bool = False) -> dict[str, bool]:
        return {"DHGE_rt_four_stage yes": True, "DHGE_rt_legacy yes": True, "DHGE_act1_live yes": True, "original_tag CHI": True,
                "has_war_with JAP": True, f"has_global_flag DHGE_v510_{army}_formed": formed,
                f"has_global_flag DHGE_v510_{army}_queued": queued}

    def test_the_start_sets_these_flags(self):
        timed = {first_scalar(children_of(n), "flag"): int(first_scalar(children_of(n), "days"))
                 for n in get_nodes(definition(DELAYS, "DHGE_s38_world_asia_delays_effect"), "set_global_flag")}
        self.assertEqual((95, 180), (timed["DHGE_v510_lsw_queued"], timed["DHGE_v510_lpa_queued"]))

    def test_closed_while_the_flag_runs(self):
        for army, places in self.BY_HAND.items():
            for rel, name in places:
                visible = part(rel, name, "visible")
                self.assertFalse(holds(visible, S38, S38, self.facts(army, queued=True)), name)
                self.assertTrue(holds(visible, S38, (1939, 4, 1), self.facts(army, queued=False)), name)

    def test_other_starts_do_not_look_at_the_flag(self):
        for army, places in self.BY_HAND.items():
            for rel, name in places:
                visible = part(rel, name, "visible")
                for start in OLD_STARTS:
                    for queued in (True, False):
                        for formed in (True, False):
                            self.assertEqual(not formed, holds(visible, start, (1938, 9, 28), self.facts(army, queued, formed)), (name, start))

    def test_a_lost_guard_is_noticed(self):
        rel, name = self.BY_HAND["lpa"][0]
        self.assertTrue(holds(without_guard(part(rel, name, "visible")), S38, S38, self.facts("lpa", queued=True)))


class Texts(unittest.TestCase):
    @staticmethod
    def texts(lang: str) -> dict[str, str]:
        raw = (MOD / LOC[lang]).read_bytes()
        assert raw.startswith(b"\xef\xbb\xbf"), lang
        return dict(re.findall(r'^ ([\w.]+):0 "(.*)"\r?$', raw.decode("utf-8-sig"), re.M))

    def test_yumen_does_not_wait_for_a_war_that_runs(self):
        event, = (children_of(n) for n in get_nodes(tree(EVENTS), "country_event") if first_scalar(children_of(n), "id") == "DHGE_chi_exp.45")

        def shown(start: tuple) -> list[str]:
            return [first_scalar(children_of(n), "text") for n in get_nodes(event, "desc")
                    if holds(children_of(get_nodes(children_of(n), "trigger")[0]), start, start, {})]
        self.assertEqual(["DHGE_s38_old_yumen_d"], shown(S38))
        for start in OLD_STARTS:
            self.assertEqual(["DHGE_chi_exp.45.d"], shown(start))
        for lang in LOC:
            self.assertTrue(self.texts(lang)["DHGE_s38_old_yumen_d"], lang)
        self.assertNotIn("爆发", self.texts("simp_chinese")["DHGE_s38_old_yumen_d"])

    def test_the_japanese_card_is_not_in_1937(self):
        card, = (children_of(n) for n in walk_nodes(tree(CARD)) if n.key == "JAP" and isinstance(n.value, list))
        shown = [n.key or n.value for n in children_of(get_nodes(card, "ideas")[0])]
        self.assertNotIn("DHGE_JAP_china_escalation_1", shown)
        self.assertIn("DHGE_JAP_v13_national_mobilization_act_idea", shown)


class Files(unittest.TestCase):
    def test_braces(self):
        for rel in (ASIA_IDEAS, THEATER_IDEAS, MED_IDEAS, PHASE_C, CHINA, CORE, BALANCE, FOUR_STAGE, LEGACY, CATEGORIES,
                    MONTHLY, PACING, SPAIN, EVENTS, CARD):
            balanced, errors = check_brace_balance((MOD / rel).read_text(encoding="utf-8-sig"))
            self.assertTrue(balanced, (rel, errors[:1]))


if __name__ == "__main__":
    unittest.main()
