"""1938 start, corrections after v6.6.0: Spain, the unrest in Manchukuo, and three English texts.

A small player for the few triggers and effects involved: each object is read from the mod and run under a start and a
list of facts, once for 1938 and once for each earlier start, which must behave as it did.
"""
from __future__ import annotations

from pathlib import Path
import re
import sys
import unittest

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO), str(REPO / "tools")]

import test_v660_gui_fit as gui  # noqa: E402
from _paths import skip_unless_assets  # noqa: E402
from tools.dhge_start_gate import parse  # noqa: E402

MOD = REPO / "mod"
DEC, EVENTS, LOC = "common/decisions/", "events/", "common/scripted_localisation/"
FOCUS = "common/national_focus/DHGE_spa_focus.txt"
MED, MED_EVENTS = DEC + "DHGE_v3_med_decisions.txt", EVENTS + "DHGE_v3_med_events.txt"
MED_GROUP, STRAIT = DEC + "DHGE_v660d_tech_sharing_decisions.txt", DEC + "DHGE_spa_v13_decisions.txt"
S38 = (1938, 9, 28)
OLD = ((1933, 1, 1), (1946, 1, 1), (1950, 6, 25))
DISTRICTS = {"981": 44, "915": 50, "916": 39, "717": 45, "1020": 38, "714": 34}  # 28 September 1938



def blocks(nodes):
    """All blocks of a tree, outermost first."""
    for node in nodes:
        if isinstance(node.value, tuple):
            yield node
            yield from blocks(node.value)


def value(nodes, key):
    return next((n.value for n in nodes if n.key == key), None)


def found(rel: str, name: str) -> tuple:
    """The block with this key, id or name."""
    for node in blocks(parse((MOD / rel).read_text(encoding="utf-8-sig"))):
        if node.key == name or name in (value(node.value, "id"), value(node.value, "name")):
            return node.value
    raise AssertionError(f"{name} is not in {rel}")


def words(nodes) -> set[str]:
    return {w for n in nodes for w in ((n.key, *words(n.value)) if isinstance(n.value, tuple) else (n.key, n.value))}


class Facts(dict):
    """Truth of a trigger, by 'key value' or 'SCOPE key value'. A trigger that is not listed is an error."""

    def __init__(self, start, *facts, **known):
        super().__init__()
        self.start = start
        for more in (*facts, known):
            self.update(more)

    def met(self, node, scope="") -> bool:
        key, inside = node.key, node.value
        if key in ("AND", "OR", "NOT"):
            results = [self.met(n, scope) for n in inside]
            return all(results) if key == "AND" else any(results) if key == "OR" else not any(results)
        if key == "if":
            return not self.field(inside, "limit") or all([self.met(n, scope) for n in inside if n.key != "limit"])
        if key == "DHGE_start_1938":
            return ((1938, 9, 1) < self.start < (1939, 1, 1)) == (inside == "yes")
        if key == "has_start_date":
            day = tuple(map(int, inside.split(".")))
            return self.start > day if node.op == ">" else self.start < day
        if isinstance(inside, tuple):
            return all([self.met(n, f"{scope}{key} ") for n in inside])
        return self[f"{scope}{key} {inside}"]

    def field(self, block: tuple, name: str) -> bool:
        return all([self.met(n) for n in value(block, name) or ()])

    def run(self, nodes: tuple):
        """The effects that come to pass, without the if and else around them."""
        taken = False
        for node in nodes:
            if node.key in ("if", "else_if", "else"):
                taken = taken and node.key != "if"
                if not taken and self.field(node.value, "limit"):
                    taken = True
                    yield from self.run(tuple(n for n in node.value if n.key != "limit"))
            else:
                yield node


class Quiet(Facts):
    """Whatever is not listed is false."""

    def __missing__(self, leaf):
        return False


class Aid(unittest.TestCase):
    def test_the_four_aid_decisions_are_retired(self):
        """Nothing has opened them since v2.0.0, when the aid focuses and the repeatable shipment took their place."""
        for tag in ("GER", "ITA", "SOV", "FRA"):
            decision = found(MED, f"DHGE_v3_spa_aid_{tag.lower()}")
            for start in (S38, *OLD):
                facts = Facts(start, {f"{tag} exists yes": True, f"{tag} has_war_with SPA": False, "always no": False})
                self.assertFalse(facts.field(decision, "visible"), (tag, start))


class Manchukuo(unittest.TestCase):
    """The heat on the board is the average of six districts and is worked out again every month."""

    PLACES = ((MED, "DHGE_v3_man_map_jilin_sweep", "remove_effect", ("915", "981"), 16, 16),
              (MED, "DHGE_v3_man_map_heilongjiang_frontier", "remove_effect", ("714", "717"), 12, 12),
              (MED_EVENTS, "DHGE_v3_med_ev.256.a", None, tuple(DISTRICTS), 15, 15),
              (MED_EVENTS, "DHGE_v3_med_ev.256.b", None, tuple(DISTRICTS), 8, 8),
              (MED_EVENTS, "DHGE_v3_med_ev.257.b", None, tuple(DISTRICTS), 12, 12))

    @staticmethod
    def play(rel, name, part, start) -> dict[str, float]:
        effects = found(rel, name)
        state = {f"DHGE_man_guerrilla_{k}": float(v) for k, v in DISTRICTS.items()}
        state |= {"DHGE_man_guerrilla_heat": sum(DISTRICTS.values()) / 6, "DHGE_man_gui_dirty": 0.0}
        for node in Facts(start).run(value(effects, part) if part else effects):
            if node.key in ("subtract_from_variable", "add_to_variable") and node.value[0].key in state:
                change, = node.value
                state[change.key] += float(change.value) * (1 if node.key == "add_to_variable" else -1)
            elif node.key == "clamp_variable" and value(node.value, "var") in state:
                name = value(node.value, "var")
                state[name] = min(100.0, max(0.0, state[name]))
        return state

    def test_what_the_board_shows_lasts(self):
        for rel, name, part, districts, amount, _old in self.PLACES:
            state = self.play(rel, name, part, S38)
            for key, before in DISTRICTS.items():
                self.assertEqual(before - (amount if key in districts else 0), state[f"DHGE_man_guerrilla_{key}"], (name, key))
            pulse = sum(state[f"DHGE_man_guerrilla_{k}"] for k in DISTRICTS) / 6
            self.assertAlmostEqual(pulse, state["DHGE_man_guerrilla_heat"], delta=0.5, msg=name)
            self.assertEqual(1, state["DHGE_man_gui_dirty"], "the board is drawn again")

    def test_earlier_starts_are_as_before(self):
        for rel, name, part, _districts, _amount, old in self.PLACES:
            for start in OLD:
                state = self.play(rel, name, part, start)
                self.assertAlmostEqual(sum(DISTRICTS.values()) / 6 - old, state["DHGE_man_guerrilla_heat"])
                self.assertEqual(sum(DISTRICTS.values()), sum(state[f"DHGE_man_guerrilla_{k}"] for k in DISTRICTS))


class Buildings(unittest.TestCase):
    """A focus never builds for the other side of the war."""

    FOCUSES = {"renfe_railway_unification": 0, "devastated_regions_rebuilding": 2, "ini_industrial_institute": 1,
               "ebro_hydroelectric_dams": 1, "aviles_bilbao_heavy_steel": 2, "hispano_suiza_casa_aircraft": 2,
               "barcelona_valencia_ports": 2, "peninsular_air_defense_grid": 0}
    REPUBLIC = {"41", "165", "167", "168", "175"}

    def play(self, name: str, start: tuple, mine: set[str]) -> list[str]:
        """The states that get something; 'own' for the state picked among those the country holds."""
        got = []
        holds = {f"controls_state {n}": str(n) in mine for n in range(1, 2000)}
        for node in Facts(start, holds).run(value(found(FOCUS, f"DHGE_SPA_{name}"), "completion_reward")):
            if node.key.isdigit():
                got.append(node.key)
            elif node.key == "random_owned_controlled_state":
                limit = words(value(node.value, "limit"))
                self.assertEqual("dockyard" in words(node.value), "is_coastal" in limit)
                self.assertIn("is_on_continent", limit)
                got.append("own")
            elif node.key == "add_resource":
                got.append(value(node.value, "state"))
        return got

    def test_nothing_goes_to_the_enemy(self):
        for name in self.FOCUSES:
            everything = set(self.play(name, OLD[0], set()))
            for mine in (self.REPUBLIC, everything - self.REPUBLIC, set()):
                self.assertLessEqual(set(self.play(name, S38, mine)), mine | {"own"}, name)

    def test_a_factory_is_never_lost(self):
        for name, factories in self.FOCUSES.items():
            self.assertEqual(factories, self.play(name, S38, set()).count("own"), name)

    def test_who_holds_everything_gets_everything(self):
        for name in self.FOCUSES:
            plain = self.play(name, OLD[0], set())
            self.assertNotIn("own", plain)
            for start in (S38, *OLD):
                self.assertEqual(plain, self.play(name, start, set(plain)), (name, start))


class Winner(unittest.TestCase):
    """Burgos is a country made by script: original_tag = SPA holds for it, tag = SPA does not."""

    PLACES = ((DEC + "DHGE_formables_decisions.txt", "DHGE_dec_form_13", "visible"),
              (DEC + "DHGE_v270_formables_decisions.txt", "DHGE_dec_form_37", "visible"),
              (DEC + "DHGE_v660d_tech_sharing_decisions.txt", "DHGE_v660d_join_mediterranean_mare_nostrum", "visible"),
              (DEC + "DHGE_v660d_tech_sharing_decisions.txt", "DHGE_v660d_join_mediterranean_mare_nostrum", "available"),
              (DEC + "categories/DHGE_v660d_academia_cat.txt", "DHGE_v660d_academia_cat", "visible"))

    class Burgos(Facts):
        def __missing__(self, leaf):
            return leaf.split()[-2:] in (["original_tag", "SPA"], ["is_in_faction", "yes"], ["is_in_faction_with", "ITA"])

    def test_the_winner_has_the_decisions_of_spain(self):
        for rel, name, part in self.PLACES:
            for start in (S38, *OLD):
                self.assertEqual(start == S38, self.Burgos(start).field(found(rel, name), part), (name, part, start))


class OldTooltips(unittest.TestCase):
    """The game prints every condition of `available`, except the limit of an if whose block it skips."""

    def test_no_line_about_the_start(self):
        for rel, name, asked in ((MED_GROUP, "DHGE_v660d_join_mediterranean_mare_nostrum", "tag"),
                                 (STRAIT, "DHGE_SPA_v13_dec_tangier_dmz_takeover", "controls_state")):
            for start in OLD:
                printed = words(tuple(Quiet(start).run(value(found(rel, name), "available"))))
                self.assertFalse(printed & {"DHGE_start_1938", "has_start_date", "RIF", "original_tag"}, (name, start))
                self.assertIn(asked, printed, (name, start))


class Tangier(unittest.TestCase):
    def test_burgos_may_occupy_the_town(self):
        decision = found(DEC + "SPA_decisions.txt", "SPA_Occupy_Tangier")
        facts = {"DHGE_act1_live yes": True, "tag SPN": True, "TIZ is_guaranteed_by ROOT": False, "country_exists TIZ": True}
        self.assertTrue(Facts(S38, facts).field(decision, "visible"))
        self.assertFalse(Facts(S38, facts, {"country_exists TIZ": False}).field(decision, "visible"))
        self.assertFalse(Facts(OLD[0], facts).field(decision, "visible"), "1933 still needs the guarantee")

    def test_the_protectorate_counts_as_own_ground(self):
        decision = found(DEC + "DHGE_spa_v13_decisions.txt", "DHGE_SPA_v13_dec_tangier_dmz_takeover")
        facts = {"has_political_power 39": True, "has_war no": True, "controls_state 290": False,
                 "RIF is_subject_of ROOT": True, "RIF controls_state 290": True}
        self.assertTrue(Facts(S38, facts).field(decision, "available"))
        self.assertFalse(Facts(S38, facts, {"RIF is_subject_of ROOT": False}).field(decision, "available"))
        for start in OLD:
            self.assertFalse(Facts(start, facts).field(decision, "available"))
            self.assertTrue(Facts(start, facts, {"controls_state 290": True}).field(decision, "available"))


class Dashboard(unittest.TestCase):
    """The rows ask the country SPA. Leaves inside any_country are asked of Burgos, the only country that has the flag."""

    @staticmethod
    def shown(rel: str, name: str, start: tuple, facts: dict) -> str:
        texts = (n.value for n in found(rel, name) if n.key == "text")
        return next(value(t, "localization_key").strip('"') for t in texts if Quiet(start, facts).field(t, "trigger"))

    PLAYED = {"any_country original_tag SPA": True, "any_country has_country_flag DHGE_SPA_act2_nat_active": True,
              "any_country exists yes": True, "any_country is_ai no": True, "any_country country_exists SPA": True,
              "has_country_flag DHGE_SPA_act2_rep_active": True}
    WON = {**PLAYED, "any_country country_exists SPA": False, "any_country controls_state 41": True,
           **{f"any_country has_country_flag {f}": True for f in ("DHGE_SPA_nationalist_victory", "DHGE_SPA_v3_postwar_unlocked",
                                                                 "DHGE_SPA_act3_active")}}
    GUIDE = LOC + "DHGE_v250_ui_loc.txt"

    def test_the_row_of_spain(self):
        for facts, start, wanted in (
                (self.PLAYED, S38, "DHGE_MP_SPA_FRA"),
                ({**self.PLAYED, "any_country is_ai no": False}, S38, "DHGE_MP_SPA_REP"),
                ({**self.WON, "any_country is_ai no": False}, S38, "DHGE_MP_SPA_FRA"),
                ({"has_country_flag DHGE_SPA_act2_rep_active": True}, S38, "DHGE_MP_SPA_REP"),
                (self.WON, OLD[0], "DHGE_MP_SPA_REP")):
            self.assertEqual(wanted, self.shown(LOC + "DHGE_redux_ui_loc.txt", "DHGE_GetMajorPath_SPA", start, facts))

    def test_the_players_own_row(self):
        facts = {"original_tag SPA": True, "has_country_flag DHGE_SPA_act2_nat_active": True}
        for start, wanted in ((S38, True), (OLD[0], False)):
            self.assertEqual(wanted, "DHGE_MP_SPA_FRA" == self.shown(LOC + "DHGE_redux_ui_loc.txt", "DHGE_GetOwnReduxStatus", start, facts))

    def test_the_falange_of_burgos(self):
        """Both rows name the route when Burgos, not SPA, has finished its focus."""
        done, rel = "has_completed_focus DHGE_SPA_falange_syndicalism", LOC + "DHGE_redux_ui_loc.txt"
        own = {"original_tag SPA": True, "has_country_flag DHGE_SPA_act2_nat_active": True, done: True}
        seen = {**self.PLAYED, "any_country tag SPA": False, f"any_country {done}": True}
        for start in OLD:
            self.assertEqual("DHGE_MP_SPA_FAL", self.shown(rel, "DHGE_GetOwnReduxStatus", start, own))
            self.assertEqual("DHGE_MP_SPA_FAL", self.shown(rel, "DHGE_GetMajorPath_SPA", start, seen))
            # Nobody plays Burgos and the Republic still stands: the row stays with the Republic.
            self.assertEqual("DHGE_MP_SPA_REP", self.shown(rel, "DHGE_GetMajorPath_SPA", start, {**seen, "any_country is_ai no": False}))

    def test_the_guide_after_the_victory(self):
        tab = {"check_variable DHGE_guide_tab 10": True}
        for facts, start, wanted in ((self.WON, S38, "DONE"), (self.PLAYED, S38, "OPEN"), (self.WON, OLD[0], "OPEN")):
            game = {**facts, **tab}
            self.assertEqual(f"DHGE_PSS_SPA_{wanted}", self.shown(self.GUIDE, "GetPathStepStatus", start, game))
            for step in ("1_1", "1_2", "4_1", "4_2"):
                self.assertEqual(f"DHGE_STEP_{wanted}", self.shown(self.GUIDE, f"DHGE_Step_SPA_{step}", start, game), step)


class HungerYears(unittest.TestCase):
    def test_the_text_fits_the_state_of_europe(self):
        def keys(start, war: bool) -> list[str]:
            facts = Facts(start, {f"GER has_war_with {tag}": war and tag == "POL" for tag in ("POL", "ENG", "FRA")})
            return [value(n.value, "text") for n in found(MED_EVENTS, "DHGE_v3_med_ev.135")
                    if n.key == "desc" and facts.field(n.value, "trigger")]
        self.assertEqual(["DHGE_v3_med_ev.135.d"], keys(S38, True))
        self.assertEqual(["DHGE_v3_med_ev.135.d_s38_peace"], keys(S38, False))
        for start in OLD:
            for war in (True, False):
                self.assertEqual(["DHGE_v3_med_ev.135.d"], keys(start, war))

    def test_both_languages_have_it(self):
        for lang in ("english", "simp_chinese"):
            text = (MOD / f"localisation/{lang}/DHGE_v3_med_l_{lang}.yml").read_text(encoding="utf-8-sig")
            self.assertEqual(1, len(re.findall(r'^ DHGE_v3_med_ev\.135\.d_s38_peace:0 "[^"]+"$', text, re.M)), lang)


class English(unittest.TestCase):
    HUB = "interface/DHGE_auto_hub.gui"

    @skip_unless_assets(game=True, standalone=True)
    def test_the_research_banner_holds_the_longest_name(self):
        self.assertGreater(len(set(gui.defined_texts()["DHGE_GetArLastDoneTechName"])), 700)
        self.assertEqual([], gui.fit_report(self.HUB, "DHGE_ar_toast_text"))

    def test_the_banner_text_stays_in_the_banner(self):
        window = gui.box(self.HUB, "DHGE_ar_toast_window")
        text = gui.box(self.HUB, "DHGE_ar_toast_text")
        self.assertLessEqual(text[1] + text[3], window[3])
        self.assertLessEqual(text[0] + text[2], gui.box(self.HUB, "DHGE_ar_toast_close_btn")[0])

    @skip_unless_assets(game=True, standalone=True)
    def test_the_title_of_the_world_overview(self):
        self.assertEqual([], gui.fit_report("interface/DHGE_redux_ui.gui", "DHGE_dash_title"))

    def test_britain_is_short_of_escorts(self):
        text = (MOD / "localisation/english/DHGE_s38_startup_l_english.yml").read_text(encoding="utf-8-sig")
        self.assertIn("fighters and convoy escorts.", re.search(r"DHGE_s38_SW_BRIEF_ENG:0 (.*)", text)[1])


if __name__ == "__main__":
    unittest.main()
