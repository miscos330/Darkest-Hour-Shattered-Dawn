"""Batch 6: old events, decisions and pulses that would replay the first year of the Sino-Japanese war in a 1938 start.

Three things are checked for every guard: a 1938 game loses (or changes) the object, v6.4.0 did not have the guard,
and the 1933, 1946 and 1950 starts read what v6.4.0 had. The rest covers the ledger flags of batch 6, the new texts
and the cost of night event .20.
"""

from __future__ import annotations

import re
import unittest
from functools import lru_cache
from pathlib import Path

from tools import build_start1938_ledger as ledger
from tools import build_start1938_night as night
from tools.pdx_parser import first_scalar, get_nodes, parse_text
from tools.test_v650_guards_1938 import (
    BASE, DEC, MOD, N38, OA, OLD_STARTS, S33, S38, Country, closed, field, find, fold, node_of, tree, without_guard,
    without_player_follow, words)

EV = "events/"
# file, object, field
CLOSED = [
    (EV + "_Misc_Flavor_events.txt", "CaptureEvents_JAP.5", "trigger"),
    (EV + "_Misc_Flavor_events.txt", "CaptureEvents_JAP.22", "trigger"),
    (EV + "DHGE_china_detail_events.txt", "DHGE_chi_detail.8", "trigger"),
    (EV + "DHGE_china_detail_events.txt", "DHGE_chi_detail.9", "trigger"),
    (EV + "DHGE_china_detail_events.txt", "DHGE_chi_detail.14", "trigger"),
    (DEC + "CHI_decisions.txt", "CHI_Sign_a_Non_Aggression_Pact_with_the_Soviets", "visible"),
    (DEC + "CHI_decisions.txt", "CHI_Flood_the_Yellow_River", "visible"),
]
# Later chapters of the same chains, which a 1938 game still needs
OPEN = [
    (EV + "_Misc_Flavor_events.txt", "CaptureEvents_JAP.7", "trigger"),
    *((EV + "DHGE_china_detail_events.txt", f"DHGE_chi_detail.{n}", "trigger") for n in (10, 11, 12, 13)),
]
CHINA, DETAIL = EV + "CHI_events.txt", OA + "DHGE_china_detail_on_actions.txt"
PUPPETS, BALANCE = OA + "DHGE_v403_axis_puppets_on_actions.txt", OA + "DHGE_war_balance_on_actions.txt"
SUPER, WARLORDS = OA + "DHGE_v250_superevents_on_actions.txt", EV + "DHGE_v460_six_warlords_events.txt"
FILES = sorted({x[0] for x in CLOSED} | {CHINA, DETAIL, PUPPETS, BALANCE, SUPER})
# file, event, text of the 1938 start
TEXTS = [
    (WARLORDS, "DHGE_v460_swl.8", "DHGE_s38_old_swl8_d"),
    (EV + "NZL_events.txt", "NZL_Election_1938.1", "DHGE_s38_old_nzl_election_d"),
    (EV + "BEL_events.txt", "BEL_Election_1939.1", "DHGE_s38_old_bel_election_d"),
]
ARMY = "CHI_Incompetent_NRA"
OVERSTRETCH = "DHGE_JAP_continental_overextension"
REGIMES = {"NCG", "NRG", "MEN", "SCG", "NSG"}
# Read nowhere, or read only by what these flags must keep open: 1939, 1940 and the cities that fall in the game
NEVER = """DHGE_EHB_established DHGE_occ_613_ready DHGE_v241_NRG_garrison_init DHGE_se_fired_21 DHGE_WJW_established
    DHGE_mengjiang_united DHGE_v301_comm_wuhan DHGE_v301_comm_guangzhou DHGE_chi_moved_to_chongqing Spanish_Civil_War""".split()

needs_base = unittest.skipUnless((BASE / "common").is_dir(), "needs work/start_gate/base_v640")


def flat(node):
    if isinstance(node, tuple):
        yield node
        for part in node:
            yield from flat(part)


def around(root: Path, rel: str, name: str, start, inside: str, **kw) -> list[tuple]:
    """Conditions of every if-branch of the object that contains the text directly in its effects."""
    body = find(fold(root, rel, start, **kw), name)
    return [n[2][0] for n in flat(body) if len(n) == 3 and n[0] == "if" and isinstance(n[2], tuple) and len(n[2]) == 2
            and any(inside in words(x) and "if" not in words(x) for x in n[2][1] if isinstance(x, tuple))]


class TestGuards(unittest.TestCase):
    def test_closed_in_1938(self):
        for rel, name, where in CLOSED:
            with self.subTest(name):
                self.assertTrue(closed(field(find(fold(MOD, rel, S38), name), where)))

    def test_the_guard_is_what_closes_it(self):
        for rel, name, where in CLOSED:
            with self.subTest(name):
                text, found = without_guard(rel, name, N38)
                self.assertEqual(found, 1)
                part = next(c for c in node_of(parse_text(text), name).value if c.key == where)
                owner = next(tag for tag in ("JAP", "CHI", "PRC") if Country(tag).join(
                    [c for c in part.value if c.key == "original_tag"]) is not False) if where == "trigger" else "CHI"
                self.assertFalse(closed(Country(owner).join(part.value)))

    def test_later_chapters_stay_open(self):
        for rel, name, where in OPEN:
            with self.subTest(name):
                self.assertFalse(closed(field(find(fold(MOD, rel, S38), name), where)))

    @needs_base
    def test_old_starts_read_the_same_script(self):
        for rel in FILES:
            for start in OLD_STARTS:
                with self.subTest(rel, start=start):
                    self.assertEqual(fold(BASE, rel, start), without_player_follow(fold(MOD, rel, start)))
            with self.subTest(rel, start=S38):
                self.assertNotEqual(fold(BASE, rel, S38), fold(MOD, rel, S38), "no change in 1938 either")

    def test_files_keep_their_shape(self):
        for rel in (*FILES, *(t[0] for t in TEXTS)):
            with self.subTest(rel):
                self.assertFalse((MOD / rel).read_bytes().startswith(b"\xef\xbb\xbf"))
                self.assertTrue(tree(MOD, rel))


class TestArmySpirit(unittest.TestCase):
    """CHI_War_Buffs_Increase.1-.4: the start gives another army spirit than the one these events improve."""

    STEPS = [(1, "", "_2"), (2, "_2", "_3"), (3, "_3", "_4"), (4, "_4", "_5")]

    def body(self, number, start, facts):
        node = node_of(tree(MOD, CHINA), f"CHI_War_Buffs_Increase.{number}")
        rule = {("has_game_rule", "=", None): True}
        return words(Country("CHI", start=start, facts=facts | rule).effects(
            [c for c in node.value if c.key in ("immediate", "option", "hidden_effect")]))

    def test_swap_needs_the_old_spirit_in_1938(self):
        for number, old, new in self.STEPS:
            for has in (True, False):
                with self.subTest(number=number, has=has):
                    got = self.body(number, S38, {("has_idea", "=", ARMY + old): has})
                    self.assertEqual(ARMY + new in got, has)

    def test_equipment_comes_anyway(self):
        for number, old, _new in self.STEPS[:3]:  # .4 gives none
            with_, without = (self.body(number, S38, {("has_idea", "=", ARMY + old): x}) for x in (True, False))
            gifts = [w for w in with_ if "equipment" in w.lower()]
            with self.subTest(number):
                self.assertTrue(gifts)
                self.assertEqual(gifts, [w for w in without if "equipment" in w.lower()])

    def test_old_starts_never_ask(self):
        for number, old, new in self.STEPS:
            for start in OLD_STARTS:
                self.assertIn(ARMY + new, self.body(number, start, {("has_idea", "=", ARMY + old): False}))


class TestPulses(unittest.TestCase):
    def test_overextension_starts_in_january(self):
        limits = [str(x) for x in around(MOD, DETAIL, "on_monthly_JAP", S38, OVERSTRETCH)]
        self.assertTrue(any("('NOT', '=', (('date', '<', '1939.1.1'),))" in x for x in limits), limits)
        self.assertFalse(any("1939.1.1" in str(x) for x in around(MOD, DETAIL, "on_monthly_JAP", S33, OVERSTRETCH)))

    def test_chongqing_ideas_last_until_the_peace(self):
        flag = {("surrender_progress", "<", "0.32"): True, ("has_war_with", "=", "JAP"): True}
        hook = node_of(tree(MOD, BALANCE), "on_monthly_CHI")
        limit = next(n for n in self.nodes(hook) if n.key == "OR" and "DHGE_chi_moved_to_chongqing" in self.names(n))
        for start, moved, ends in ((S38, True, False), (S38, False, True), (S33, True, True)):
            with self.subTest(start=start, moved=moved):
                country = Country("CHI", start=start, facts=flag | {
                    ("has_country_flag", "=", "DHGE_chi_moved_to_chongqing"): moved})
                self.assertIs(country.join([limit]), ends)
        peace = Country("CHI", facts=flag | {("has_war_with", "=", "JAP"): False,
                                             ("has_country_flag", "=", "DHGE_chi_moved_to_chongqing"): True})
        self.assertIs(peace.join([limit]), True)

    def nodes(self, node):
        yield node
        for child in node.value if isinstance(node.value, list) else ():
            yield from self.nodes(child)

    def names(self, node):
        return {n.value for n in self.nodes(node) if isinstance(n.value, str)}

    def test_collaborators_of_japan_are_no_starting_subjects(self):
        flag = "DHGE_v420_starting_subject"
        limit = next(n for n in self.nodes(node_of(tree(MOD, PUPPETS), "on_startup")) if n.key == "if"
                     and any(c.key == "set_country_flag" and c.value == flag for c in n.value))
        limit = first(limit.value, "limit")
        for tag, start, wanted in (*((t, S38, False) for t in sorted(REGIMES)), ("MAN", S38, True), ("KOR", S38, True),
                                   ("NCG", S33, True), ("MEN", (1946, 1, 1), True)):
            with self.subTest(tag=tag, start=start):
                country = Country(tag, start=start, facts={("is_subject", "=", "yes"): True, ("is_subject_of", "=", "JAP"): True})
                self.assertIs(country.join(limit.value), wanted)
        british = Country("MEN", facts={("is_subject", "=", "yes"): True, ("is_subject_of", "=", "JAP"): False})
        self.assertIs(british.join(limit.value), True)

    def test_protracted_war_waits_for_wuhan(self):
        for hook in ("on_state_control_changed", "on_monthly_CHI"):
            with self.subTest(hook):
                for start, nanjing in ((S33, True), (S38, False)):
                    got = around(MOD, SUPER, hook, start, "DHGE_se_fired_21")
                    self.assertTrue(got)
                    self.assertEqual(any("613" in words(x) for x in got), nanjing)
                    self.assertTrue(all({"620", "DHGE_chi_moved_to_chongqing"} & set(words(x)) for x in got))

    @needs_base
    def test_the_showa_storm_is_not_news_in_1938(self):
        """The start of 1938 sets the Toseiha flag itself; the live run of 2026-12-24 showed the 1936 poster on 1 October."""
        def branches(root, start):
            return [w for w in around(root, SUPER, "on_monthly_JAP", start, "DHGE_se_fired_17") if "DHGE_JAP_toseiha_active" in words(w)]
        self.assertTrue(branches(BASE, S33))
        self.assertEqual(branches(MOD, S33), branches(BASE, S33))
        text = (MOD / SUPER).read_text(encoding="utf-8-sig")
        self.assertRegex(text, r"DHGE_JAP_toseiha_active\s+date > 1936\.2\.1\s+NOT = \{ DHGE_start_1938 = yes \}")

    def test_wang_leaves_only_once(self):
        """The monthly pulse and the focus both fire the event; the focus steps aside once he has left or was held."""
        focus = re.search(r"id = DHGE_CHI_act2_wang_hanoi_crisis\b.*?completion_reward", (MOD / "common/national_focus/DHGE_chi_focus.txt")
                          .read_text(encoding="utf-8-sig"), re.S)[0]
        bypass = focus[focus.index("bypass = {"):]
        event = (MOD / EV / "DHGE_phase1_chi_events.txt").read_text(encoding="utf-8-sig")
        event = event[event.index("id = DHGE_chi_exp.62\n" if "id = DHGE_chi_exp.62\n" in event else "id = DHGE_chi_exp.62"):event.index("id = DHGE_chi_exp.63")]
        for flag in ("DHGE_CHI_wang_defected", "DHGE_CHI_wang_detained"):
            self.assertIn(f"has_country_flag = {flag}", bypass)
            self.assertIn(f"set_country_flag = {flag}", event)

    @needs_base
    def test_landings_of_1937_are_over(self):
        """Live run of 2026-12-24: after guerrillas walked into Qingdao, Japan "landed" there with the text of 1938."""
        rel = EV + "DHGE_jap_landing_fallback_events.txt"
        for number in (1, 2, 3):
            with self.subTest(number):
                name = f"DHGE_jap_land.{number}"
                self.assertTrue(closed(field(find(fold(MOD, rel, S38), name), "trigger")))
                self.assertFalse(closed(field(find(fold(BASE, rel, S38), name), "trigger")))
        self.assertFalse(closed(field(find(fold(MOD, rel, S38), "DHGE_jap_land.4"), "trigger")))
        for start in OLD_STARTS:
            self.assertEqual(fold(MOD, rel, start), fold(BASE, rel, start))

    @needs_base
    def test_pulses_found_in_the_live_run(self):
        """Old starts read what v6.4.0 had; 1938 waits for June 1939, has no decree of 1936 and keeps the army of 1941."""
        for name in ("DHGE_v250_mtth_dispatch_on_actions.txt", "DHGE_v450_major_mtth_on_actions.txt"):
            for start in OLD_STARTS:
                with self.subTest(name, start=start):
                    self.assertEqual(fold(MOD, OA + name, start), fold(BASE, OA + name, start))
        self.assertIn("NOT = { AND = { DHGE_start_1938 = yes date < 1939.6.10 } }",
                      (MOD / OA / "DHGE_v250_mtth_dispatch_on_actions.txt").read_text(encoding="utf-8-sig"))
        self.assertNotIn("GER_Heer.2", words(fold(MOD, OA + "DHGE_v450_major_mtth_on_actions.txt", S38)))
        self.assertIn("GER_Heer.2", words(fold(BASE, OA + "DHGE_v450_major_mtth_on_actions.txt", S38)))
        ending = (MOD / "common/scripted_effects/DHGE_s38_ending_effects.txt").read_text(encoding="utf-8-sig")
        republic = ending[ending.index("DHGE_s38_handover_republic_effect = {"):]
        self.assertLess(republic.index("DHGE_gb_free_world_fired"), republic.index("load_focus_tree"))

    def test_titles_of_the_chinese_regimes(self):
        rel = "common/scripted_localisation/_Leader_Titles_scripted_localisation.txt"
        keys = ("DHGE_s38_title_council_chairman", "DHGE_s38_title_deputy_party_leader")
        for language in ("simp_chinese", "english"):
            text = (MOD / f"localisation/{language}/DHGE_s38_startup_l_{language}.yml").read_text(encoding="utf-8-sig")
            for key in keys:
                self.assertIn(f" {key}:0 ", text)
        self.assertTrue(set(keys) <= set(words(fold(MOD, rel, S38))))

    def test_wuhan_is_given_up_by_decision(self):
        """Live run of 2026-12-24: a computer Japan had not taken the city by June 1939."""
        text = " ".join((MOD / EV / "DHGE_s38_world_events.txt").read_text(encoding="utf-8").split())
        self.assertIn("CHI = { country_event = { id = DHGE_s38_world.2 days = 26 } }", text)
        first = text[text.index("name = DHGE_s38_world.3.a"):text.index("name = DHGE_s38_world.3.b")]
        self.assertLess(first.index("teleport_armies"), first.index("set_state_controller_to = JAP"))
        second = text[text.index("name = DHGE_s38_world.3.b"):]
        self.assertIn("modifier = { factor = 0 is_historical_focus_on = yes }", second)
        self.assertNotIn("set_state_controller_to", second)
        # A player of Japan has to take the city; the search goes on while a computer China has lost it.
        look = text[text.index("id = DHGE_s38_world.2 hidden"):text.index("id = DHGE_s38_world.3 title")]
        gate, body = look.split("immediate =")
        self.assertIn("JAP = { is_ai = yes }", gate)
        self.assertIn("OR = { controls_state = 620 is_ai = yes }", gate)
        self.assertIn("limit = { controls_state = 620 # The Japanese", body)
        # Nobody of the Chinese side stays behind, and nothing is given away after peace or the fall of the city.
        self.assertIn("if = { limit = { has_war_with = JAP controls_state = 620 }", first)
        self.assertEqual(first.count("limit = { NOT = { OR = { tag = JAP is_subject_of = JAP is_in_faction_with = JAP } } }"), 2)
        ai = " ".join((MOD / "common/ai_strategy/DHGE_s38_china.txt").read_text(encoding="utf-8").split())
        canton = ai[ai.index("DHGE_s38_china_stays_out_of_canton ="):ai.index("DHGE_s38_JAP_garrison_of_wuhan =")]
        self.assertIn("JAP = { is_ai = yes }", canton)
        self.assertNotIn("DHGE_s38_wuhan_given_up", ai[ai.index("DHGE_s38_JAP_garrison_of_wuhan ="):])

    def test_iberia_waits_for_the_end_of_the_civil_war(self):
        """Super event 28 has no guard of its own: nobody may fire it while the two Spains fight."""
        got = around(MOD, SUPER, "on_monthly_SPA", S38, "DHGE_se_fired_28")
        self.assertEqual(len(got), 1)
        self.assertIn(("has_civil_war", "=", "no"), list(flat(got[0])))
        self.assertIn(("NOT", "=", (("any_enemy_country", "=", ("original_tag", "=", "SPA")),)), list(flat(got[0])))


def first(nodes, key):
    return next(n for n in nodes if n.key == key)


@lru_cache(maxsize=None)
def data():
    raw = ledger.load()
    entries = ledger.expand(raw)
    return raw, entries, ledger.readers({e.flag for e in entries})


class TestLedger(unittest.TestCase):
    def test_flags_agree_with_their_readers(self):
        raw, entries, readers = data()
        self.assertEqual(ledger.problems(entries, readers), [])
        self.assertEqual(ledger.wrong_names(raw["effect"], entries, ledger.country_tags()), [])
        self.assertEqual(ledger.open_missions(entries), [])

    def test_flags_of_batch_6(self):
        have = {(e.scope, e.flag) for e in data()[1]}
        for scope, names in {
            "global": """CHI_Sino_Japanese_War DHGE_se_fired_19 DHGE_NCG_established DHGE_NRG_established DHGE_xian_settled
                DHGE_prc_act2_started DHGE_v302_n4a_formed DHGE_v480_cres_8ra_fired DHGE_v220_burma_split_done
                DHGE_SKEL_fra_hatay_fired ITA_Won_Against_Ethiopia DHGE_v221_aoi_formed_logged
                DHGE_v260_flv_60_elec_nzl_1938 DHGE_v260_flv_62_elec_bel_1939
                DHGE_v280_flv_115_elec_can_1940 DHGE_v280_flv_116_elec_ast_1940 DHGE_v280_flv_127_elec_saf_1943
                DHGE_v280_flv_128_elec_ast_1943 DHGE_v280_flv_129_elec_nzl_1943""",
            "IRQ": "DHGE_SKEL_irq_ghazi_crash_fired",
            "CHI": "DHGE_chi_moved_to_wuhan DHGE_CHI_fought_japan CHI_NAP_with_Soviets DHGE_CHI_inflation_started",
            "JAP": "DHGE_JAP_china_war_started", "PRC": "DHGE_prc_act2_loaded DHGE_prc_act2_prompted",
            "NCG": "DHGE_v241_NCG_garrison_init", "MEN": "DHGE_v241_MEN_garrison_init",
        }.items():
            for name in names.split():
                with self.subTest(name):
                    self.assertIn((scope, name), have)

    def test_what_must_stay_open_is_not_set(self):
        self.assertEqual({e.flag for e in data()[1]} & set(NEVER), set())

    def test_the_other_kind_of_a_flag_is_not_missed(self):
        """A country flag of the same name has its own readers; an unlisted reader of the same kind is still found."""
        _raw, entries, readers = data()
        entry = next(e for e in entries if e.flag == "DHGE_prc_act2_started")
        kinds = {r.kind for r in readers[entry.flag]}
        self.assertEqual(kinds, {"global", "country"})
        cut = entry._replace(others=entry.others[1:])
        self.assertEqual(len(ledger.problems([cut], readers)), 1)

    def test_no_row_waits_for_batch_6(self):
        raw = data()[0]
        waiting = [r.get("row", r.get("id")) for part in ("rows", "sweep") for r in raw[part]
                   if r["decision"] == "later batch" and r.get("batch") == 6]
        self.assertEqual(waiting, [])


class TestTexts(unittest.TestCase):
    @staticmethod
    @lru_cache(maxsize=None)
    def loc(language):
        raw = (MOD / f"localisation/{language}/DHGE_s38_oldevents_l_{language}.yml").read_bytes()
        assert raw.startswith(b"\xef\xbb\xbf"), language
        lines = raw.decode("utf-8-sig").splitlines()
        assert lines[0] == f"l_{language}:"
        return dict(re.fullmatch(r' (\w+):0 "(.+)"', line).groups() for line in lines[1:])

    def test_each_start_has_exactly_one_text(self):
        for rel, event, key in TEXTS:
            for start in (*OLD_STARTS, S38):
                with self.subTest(event, start=start):
                    got = [v for k, _o, v in find(fold(MOD, rel, start), event) if k == "desc"]
                    self.assertEqual(got, [(("text", "=", key if start == S38 else f"{event}.d"),)])

    def test_both_languages(self):
        chinese, english = self.loc("simp_chinese"), self.loc("english")
        self.assertEqual(list(chinese), list(english))
        self.assertLessEqual({key for *_, key in TEXTS}, set(chinese))
        for key, text in chinese.items():
            with self.subTest(key):
                self.assertNotIn("\u3007", text)
                self.assertRegex(text, r"[\u4e00-\u9fff]")
                self.assertNotRegex(english[key], r"[\u3000-\u9fff\uff00-\uffef]")
                self.assertNotRegex(text + english[key], r"DHGE_|\$|\[")


class TestDoctors(unittest.TestCase):
    """Night event .20: the cost of 15 political power never pushes the player below zero."""

    def test_generator(self):
        text = night.expected()[MOD / "events/DHGE_s38_ger_night.txt"].decode()
        event = node_of(parse_text(text), "DHGE_s38_ger.20")
        option = next(o for o in get_nodes(event.value, "option") if first_scalar(o.value, "name") == "DHGE_s38_ger.20.a")
        body = re.sub(r"\s+", " ", text[option.start:option.end])
        self.assertIn("if = { limit = { NOT = { has_political_power < 15 } } add_political_power = -15 } "
                      "else_if = { limit = { has_political_power > 0 } set_political_power = 0 }", body)
        self.assertEqual(text.count("add_political_power"), 1)

    def test_a_gain_needs_no_limit(self):
        self.assertEqual(night.political_power(10), ["add_political_power = 10"])


@needs_base
class TestTheChecksCanFail(unittest.TestCase):
    def test_v640_had_no_guard(self):
        for rel, name, where in CLOSED:
            with self.subTest(name):
                self.assertFalse(closed(field(find(fold(BASE, rel, S38), name), where)))

    def test_v640_pulses(self):
        self.assertTrue(any("613" in words(x) for x in around(BASE, SUPER, "on_monthly_CHI", S38, "DHGE_se_fired_21")))
        self.assertFalse(any("1939.1.1" in str(x) for x in around(BASE, DETAIL, "on_monthly_JAP", S38, OVERSTRETCH)))


if __name__ == "__main__":
    unittest.main()
