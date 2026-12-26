"""History line of the 1938 start: content of 1939 to 1943 that relied on 1933, or told of things that had not happened."""

from __future__ import annotations

import re
import unittest
from functools import lru_cache

from tools import start1938_countries as countries
from tools.pdx_parser import children_of, first_scalar, get_nodes, parse_text, walk_nodes
from tools.test_v650_guards_1938 import (
    BASE, FOC, MOD, OA, OLD_STARTS, S33, S38, Country, find, fold, met, node_of, startup_words, tree, words)

AT_WAR = ("has_war_with", "=", "GER")
GER, IRQ, SKEL = "events/GER_events.txt", "events/IRQ_events.txt", "events/DHGE_global_skeleton_events.txt"
ENGLAND, FLAVOR = "events/DHGE_eng_v12_events.txt", "events/DHGE_v260_interwar_flavor_events.txt"
CZECH = "events/DHGE_cze_events.txt"
ZAOLZIE_WAITING = "DHGE_s38_pol_zaolzie_waiting"
COUP_TOLD = "DHGE_s38_irq_coup_told"
WORLD = OA + "DHGE_zz_s38_world_on_actions.txt"
PROMOTED = {f"USA_{n}" for n in """Malin_Craig George_Van_Horn_Moseley Hugh_Aloysius_Drum Frank_Ross_McCoy Fox_Conner William_E_Cole
    George_S_Simonds Andrew_Moses David_L_Stone""".split()}

needs_base = unittest.skipUnless((BASE / "common").is_dir(), "needs work/start_gate/base_v640")


def opens(tag, rel, name, facts, start=S38, today=None):
    country = Country(tag, start, False, facts)
    if today:
        country.today = today
    return met(country, rel, name, "available")


@lru_cache(maxsize=None)
def loc(language: str, name: str) -> dict[str, str]:
    text = (MOD / f"localisation/{language}/{name}_l_{language}.yml").read_bytes().decode("utf-8-sig")
    return dict(re.findall(r'^ ([\w.]+):\d* "(.*)"\r?$', text, re.M))


class TestOldStarts(unittest.TestCase):
    @needs_base
    def test_they_read_the_same_script(self):
        for rel in (IRQ, SKEL, FLAVOR, CZECH):
            for start in OLD_STARTS:
                with self.subTest(rel, start=start):
                    self.assertEqual(fold(BASE, rel, start), fold(MOD, rel, start))


class TestWarOverPoland(unittest.TestCase):
    """GER_Danzig_or_War.3: the Entente does not exist on the first day of the 1938 start."""

    def effects(self, start, facts=None, plot=False):
        event = node_of(tree(MOD, GER), "GER_Danzig_or_War.3")
        return Country("GER", start, plot, facts).effects(get_nodes(event.value, "option")[0].value)

    def test_the_entente_comes_before_poland(self):
        free = {("exists", "=", "yes"): True, ("is_in_faction", "=", "no"): True, ("is_subject", "=", "no"): True}
        got = words(self.effects(S38, free))
        founded = got.index("create_faction_from_template")
        joins = [got[i + 2] for i, word in enumerate(got) if word == "add_to_faction"]
        self.assertEqual(joins, ["FRA", "POL"])
        self.assertLess(founded, got.index("add_to_faction"))
        self.assertIn("faction_template_FACTION_Entente", got)
        self.assertLess(got.index("can_create_factions"), founded, "Britain's foreign policy forbids it")

    def test_not_twice_not_elsewhere(self):
        for start, facts, plot in ((S33, {}, None), (S38, {("is_in_faction", "=", "no"): False}, False), (S38, {}, "coup")):
            with self.subTest(start=start, plot=plot):
                got = words(self.effects(start, facts, plot))
                self.assertNotIn("create_faction_from_template", got)
                self.assertEqual(got.count("add_to_faction"), 1)

    def test_a_human_poland_decides_on_zaolzie(self):
        """On the history line Warsaw is asked before Prague, a player there only when its focus raised its hand."""
        event = node_of(tree(MOD, GER), "GER_Czechoslovakia.10")
        for start, human, waiting, given, asked in (
                (S38, True, False, False, False), (S38, True, True, False, True), (S38, False, False, False, True),
                (S33, True, False, True, False), (S33, False, False, True, False)):
            with self.subTest(start=start, human=human, waiting=waiting):
                facts = {("is_ai", "=", "no"): human, ("is_ai", "=", "yes"): not human, ("exists", "=", "yes"): True,
                         ("owns_state", "=", "72"): True}
                berlin = Country("GER", start, False, facts, {ZAOLZIE_WAITING: waiting})
                got = words(berlin.effects(get_nodes(event.value, "option")))
                self.assertEqual("GER_Czechoslovakia.12" in got, given)
                self.assertEqual("DHGE_s38_ger.807" in got, asked)


class TestFocusesOf1939(unittest.TestCase):
    WAR_FOCUSES = [
        ("ENG", FOC + "DHGE_eng_focus.txt", "DHGE_ENG_ultimatum_and_phoney_war"),
        ("FRA", FOC + "DHGE_fra_focus.txt", "DHGE_FRA_saar_offensive_dilemma"),
        ("FRA", FOC + "DHGE_fra_focus.txt", "DHGE_FRA_phoney_war_drole_de_guerre"),
    ]

    def test_war_focuses_wait_for_the_war(self):
        for tag, rel, name in self.WAR_FOCUSES:
            with self.subTest(name):
                self.assertIs(opens(tag, rel, name, {AT_WAR: False}), False)
                self.assertIsNot(opens(tag, rel, name, {AT_WAR: True}), False)
                self.assertIsNot(opens(tag, rel, name, {AT_WAR: False}, S33), False)

    def alternatives(self, rel, name):
        """The conditions of which a 1938 game needs one."""
        node = next(c for c in node_of(tree(MOD, rel), name).value if c.key == "available")
        block = next(n for n in get_nodes(node.value, "if")
                     if first_scalar(children_of(get_nodes(n.value, "limit")[0]), "DHGE_start_1938") == "yes")
        return get_nodes(block.value, "OR")[0].value

    def test_prague_waits_for_the_event_or_the_date(self):
        options = self.alternatives(FOC + "DHGE_eng_focus.txt", "DHGE_ENG_prague_shatters_illusions")
        self.assertIn("1939.3.31", [n.value for n in options if n.key == "date"], "a way out when Prague stands")
        for holds in (True, False):
            known = {("owns_state", "=", "9"): holds, ("country_exists", "=", "CZE"): True, AT_WAR: False}
            country = Country("ENG", S38, False, known, {"End_of_Czechoslovakia": False})
            self.assertEqual(any(country.condition(n) is True for n in options if n.key != "date"), not holds)

    def test_zaolzie_is_open_from_the_first_day(self):
        """The guarantee, Plan Zachod and the mobilization stand behind this focus."""
        whole = {("country_exists", "=", "CZE"): True, ("owns_state", "=", "69"): True}
        for start in (S38, S33):
            self.assertIs(opens("POL", FOC + "DHGE_pol_focus.txt", "DHGE_POL_a2_zaolzie_munich_choice", whole, start, start), True)

    def test_no_polish_ultimatum_to_a_whole_czechoslovakia(self):
        reward = node_of(tree(MOD, FOC + "DHGE_pol_focus.txt"), "DHGE_POL_a2_zaolzie_munich_choice")
        body = next(c for c in reward.value if c.key == "completion_reward").value
        for start, sudeten, teschen, asked in ((S38, True, True, False), (S38, False, True, True), (S38, False, False, False),
                                               (S33, True, True, True)):
            with self.subTest(start=start, sudeten=sudeten, teschen=teschen):
                facts = {("exists", "=", "yes"): True, ("owns_state", "=", "69"): sudeten, ("owns_state", "=", "72"): teschen}
                got = words(Country("POL", start, False, facts).effects(body))
                self.assertEqual(("DHGE_s38_ger.807" if start == S38 else "DHGE_pol_ev.64") in got, asked)
                self.assertEqual("add_political_power" in got, not asked)
                self.assertEqual(ZAOLZIE_WAITING in got, not asked)

    def test_the_waiting_demand_comes_with_the_cession(self):
        for start, waiting, sudeten, teschen, asked in (
                (S38, True, False, True, True), (S38, False, False, True, False), (S38, True, True, True, False),
                (S38, True, False, False, False), (S33, True, False, True, False)):
            with self.subTest(start=start, waiting=waiting, sudeten=sudeten, teschen=teschen):
                facts = {("country_exists", "=", "POL"): True, ("owns_state", "=", "69"): sudeten, ("owns_state", "=", "72"): teschen}
                prague = Country("CZE", start, False, facts, {ZAOLZIE_WAITING: waiting})
                defies, cedes = (words(prague.effects(n.value)) for n in get_nodes(node_of(tree(MOD, CZECH), "DHGE_cze.20").value, "option"))
                self.assertEqual(cedes.count("DHGE_pol_ev.64"), int(asked))
                self.assertEqual("clr_country_flag" in cedes, asked, "the demand comes once")
                self.assertNotIn("DHGE_pol_ev.64", defies)
                if asked:
                    self.assertGreater(cedes.index("DHGE_pol_ev.64"), max(i for i, w in enumerate(cedes) if w == "transfer_state"))

    def test_the_signed_package_keeps_the_same_promise(self):
        """A human Germany can win 69 at the table; Warsaw is asked then as well, after the transfer."""
        effect = node_of(tree(MOD, "common/scripted_effects/DHGE_s38_sudeten_effects.txt"), "DHGE_s38_transfer_states_effect")
        block = next(n.value for n in get_nodes(get_nodes(effect.value, "if")[0].value, "if")
                     if first_scalar(n.value, "transfer_state") == "69")
        self.assertLess([n.key for n in block].index("transfer_state"), max(i for i, n in enumerate(block) if n.key == "if"))
        for waiting, teschen in ((True, True), (True, False), (False, True)):
            with self.subTest(waiting=waiting, teschen=teschen):
                facts = {("country_exists", "=", "POL"): True, ("is_owned_by", "=", "CZE"): teschen}
                berlin = Country("GER", S38, False, facts, {ZAOLZIE_WAITING: waiting})
                got = words(berlin.effects(get_nodes(block, "if")))
                self.assertEqual("DHGE_pol_ev.64" in got, waiting and teschen)
                self.assertEqual("clr_country_flag" in got, waiting and teschen)


class TestTexts(unittest.TestCase):
    def test_prague_event_has_one_text(self):
        event = node_of(tree(MOD, ENGLAND), "DHGE_eng_v12.59")
        for start, stands, kind in ((S38, True, "new"), (S38, False, "old"), (S33, True, "old")):
            for part in ("title", "desc"):
                with self.subTest(part, start=start, stands=stands):
                    country = Country("ENG", start, False, {("exists", "=", "yes"): stands, ("owns_state", "=", "9"): stands})
                    shown = [first_scalar(n.value, "text") for n in get_nodes(event.value, part)
                             if country.join(get_nodes(n.value, "trigger")[0].value) is True]
                    want = {"new": f"DHGE_s38_eng_prague_stands_{part[0]}", "old": f"DHGE_eng_v12.59.{part[0]}"}[kind]
                    self.assertEqual(shown, [want])

    def test_both_languages(self):
        for name, keys in (("DHGE_eng_v12", ("DHGE_s38_eng_prague_stands_t", "DHGE_s38_eng_prague_stands_d")),
                           ("DHGE_pol", ("DHGE_s38_pol_zaolzie_no_demand_tt",))):
            for key in keys:
                with self.subTest(key):
                    self.assertRegex(loc("simp_chinese", name)[key], r"[\u4e00-\u9fff]")
                    self.assertNotIn("\u3007", loc("simp_chinese", name)[key])
                    self.assertNotRegex(loc("english", name)[key], r"[\u3000-\u9fff\uff00-\uffef]")

    def test_molotov_event_names_no_month(self):
        for language in ("english", "simp_chinese"):
            self.assertNotRegex(loc(language, "DHGE_sov")["DHGE_sov.109.d"], r"1939|May ")


class TestIraq(unittest.TestCase):
    """The coup of 1941 is told by two events; the first one closes the other, in the 1938 start only."""

    def test_only_one_coup(self):
        """An open window without an answer closes the other event too, so the flag comes with the window."""
        for rel, name in ((SKEL, "DHGE_skel.5"), (IRQ, "IRQ_Golden_Square.1")):
            opening = get_nodes(node_of(tree(MOD, rel), name).value, "immediate")[0].value
            for start in (S38, S33):
                with self.subTest(name, start=start):
                    self.assertEqual(COUP_TOLD in words(Country("IRQ", start).effects(opening)), start == S38)
                    for told in (True, False):
                        baghdad = Country("IRQ", start, flags={COUP_TOLD: told})
                        self.assertEqual(met(baghdad, rel, name, "trigger") is not False, not (told and start == S38))

    def test_either_event_brings_the_german_aid(self):
        """The first event shuts the second, so both must carry the regime, the rifles and the appeal to Berlin."""
        chain = {"DHGE_SKEL_irq_golden_square_defiant", "DHGE_SKEL_irq_golden_square_regime", "Small_Arms_equipment_1935", "1200"}
        old = get_nodes(node_of(tree(MOD, IRQ), "IRQ_Golden_Square.1").value, "option")[0].value
        new = get_nodes(node_of(tree(MOD, SKEL), "DHGE_skel.5").value, "option")[0].value
        for start in (S38, *OLD_STARTS):
            for hostile in (True, False):
                with self.subTest(start=start, hostile=hostile):
                    baghdad = Country("IRQ", start, facts={("country_exists", "=", "GER"): True, AT_WAR: hostile})
                    told, first = set(words(baghdad.effects(old))), set(words(baghdad.effects(new)))
                    self.assertEqual(chain & told, chain if start == S38 else set())
                    self.assertEqual("DHGE_skel.6" in told, start == S38 and not hostile)
                    self.assertLessEqual(chain, first)
                    self.assertEqual("DHGE_skel.6" in first, not hostile)
                    self.assertIn("IRQ_Golden_Square_Coup", told)


class TestChile(unittest.TestCase):
    CHAIN = "events/DHGE_s38_chl_events.txt"

    def test_the_election_brings_the_president(self):
        for start in (S38, *OLD_STARTS):
            with self.subTest(start=start):
                event = find(fold(MOD, FLAVOR, start), "DHGE_v260_flavor.61")
                self.assertEqual("DHGE_s38_chl.1" in words(event), start == S38)
        event = node_of(tree(MOD, self.CHAIN), "DHGE_s38_chl.1")
        self.assertEqual(first_scalar(event.value, "hidden"), "yes")
        promoted = first_scalar(get_nodes(event.value, "immediate")[0].value, "promote_character")
        text = (MOD / "history/general/DHGE_cabinet_advisors.txt").read_text(encoding="utf-8-sig")
        self.assertIn(f"recruit_character = {promoted}\n", text)
        person = node_of(tree(MOD, "common/characters/DHGE_cabinet_advisors.txt"), promoted)
        self.assertTrue(get_nodes(person.value, "country_leader"))

    def test_only_alessandri_hands_over(self):
        trigger = get_nodes(node_of(tree(MOD, self.CHAIN), "DHGE_s38_chl.1").value, "trigger")[0].value
        self.assertEqual(first_scalar(get_nodes(trigger, "CHL_Arturo_Alessandri")[0].value, "is_country_leader"), "yes")
        self.assertEqual(first_scalar(trigger, "has_government"), "democratic")


class TestAmerica(unittest.TestCase):
    def setUp(self):
        self.usa = parse_text("\n".join(countries._overseas()["USA"]))

    def test_generals_are_those_the_skipped_events_leave(self):
        events = tree(MOD, "events/USA_events.txt")
        retired, unlocked = set(), set()
        for number in range(1, 5):
            for node in walk_nodes(node_of(events, f"USA_Generals_Promotions.{number}").value):
                if node.key == "retire_character":
                    retired.add(node.value)
                elif isinstance(node.value, list) and first_scalar(node.value, "set_character_flag") == "corps_commander_unlocked":
                    unlocked.add(node.key)
        self.assertEqual({n.value for n in get_nodes(self.usa, "retire_character")}, retired)
        self.assertEqual(unlocked - retired, PROMOTED)
        for start in (S38, *OLD_STARTS):
            got = set(startup_words(MOD, WORLD, start))
            self.assertEqual(PROMOTED & got, PROMOTED if start == S38 else set())

    def test_landmarks_stand(self):
        for start in (S38, *OLD_STARTS):
            got = startup_words(MOD, WORLD, start)
            for name in ("spawn_landmark_Boulder_Dam", "spawn_landmark_Golden_Gate_Bridge"):
                self.assertEqual(name in got or any(name in w for w in got), start == S38)

    def test_canada_votes_in_march_1940(self):
        body = parse_text("\n".join(countries._overseas()["CAN"]))
        politics = get_nodes(body, "set_politics")[0].value
        self.assertEqual(first_scalar(politics, "last_election").strip('"'), "1935.3.26")
        self.assertEqual(first_scalar(politics, "election_frequency"), "60")


class TestBelgium(unittest.TestCase):
    def test_spaak_has_a_picture(self):
        known = set(re.findall(r'"(GFX_P_BEL_\w+)"', (MOD / "interface/_Leaders.gfx").read_text(encoding="utf-8-sig")))
        spaak = [n.value for n in walk_nodes(tree(MOD, "events/BEL_events.txt"))
                 if n.key == "create_country_leader" and "Spaak" in str(first_scalar(n.value, "name"))]
        self.assertEqual(len(spaak), 2)
        for leader in spaak:
            self.assertIn(first_scalar(leader, "picture"), known)


if __name__ == "__main__":
    unittest.main()
