"""Startup scripts of the 1938 start: its own values and texts, and no mission from before September 1938.

What the old starts read is compared with v6.4.0 by dhge_start_gate.py; here only the 1938 side is checked,
with one old start next to it to show that the check can tell them apart.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from tools import build_start1938_startup as gen
from tools._paths import skip_unless_assets
from tools.pdx_parser import children_of, parse_text, walk_nodes
from tools.test_v650_guards_1938 import DEC, FOC, MOD, OA, OLD_STARTS, S33, S38, field, find, fold, startup_words, tree, words

STARTUP = OA + "DH_on_startup.txt"
SPLIT = OA + "DHGE_v3_startup_split_on_actions.txt"
POLISH_1933 = OA + "DHGE_v3_med_on_actions.txt"
TEXTS = "common/scripted_localisation/DHGE_startup_loc.txt"
AUTO = "common/scripted_effects/DHGE_auto_core_effects.txt"
GENERATED = "common/scripted_effects/DHGE_s38_startup_generated_effects.txt"
WINTER = {S38: ["418", "518", "1148", "1248"], S33: ["2514", "2614", "3244", "3344"]}
RESERVES = {S38: ["3", "11", "4", "9", "6", "7", "12"], S33: ["3", "34"]}
# country -> ruling party, support of each party as the 1938 start sets it
PARLIAMENTS = {
    "ENG": ("4", {"4": 0.80, "5": 0.11, "6": 0.06, "7": 0.03}),
    "FRA": ("6", {"4": 0.25, "5": 0.16, "6": 0.22, "7": 0, "10": 0.37}),
    "USA": ("6", {"4": 0.38, "6": 0.62, "8": 1}),
}
# Missions that start by themselves once their date is past
MISSIONS = [
    (DEC + "FIN_decisions.txt", "FIN_1932_Bunkers"),
    (DEC + "DHGE_bul_decisions.txt", "DHGE_BUL_mission_imro_terror"),
    (DEC + "DHGE_gre_decisions.txt", "DHGE_GRE_mission_schism_unrest"),
    (DEC + "DHGE_hun_decisions.txt", "DHGE_HUN_mission_trianon_caps"),
    (DEC + "DHGE_rom_decisions.txt", "DHGE_ROM_mission_camarilla_crisis"),
    (DEC + "DHGE_yug_decisions.txt", "DHGE_YUG_mission_ustase_sabotage"),
]
BRIEFINGS = ("GER", "CZE", "POL", "ENG", "FRA", "SOV", "ITA", "HUN")


def flat(node):
    if isinstance(node, tuple):
        yield node
        for part in node:
            yield from flat(part)


def pairs(node, key: str) -> list[tuple[str, str]]:
    """(name, value) of every `key = { name = value }` below node."""
    return [(n[2][0][0], n[2][0][2]) for n in flat(node) if len(n) == 3 and n[0] == key and len(n[2]) == 1]


def hook(rel: str, start) -> tuple:
    return find(find(fold(MOD, rel, start, today=(*start, 12)), "on_actions"), "on_startup")


def country(rel: str, start, tag: str) -> tuple:
    """All effects a startup file gives to one country, in order."""
    return tuple(part for n in flat(hook(rel, start)) if len(n) == 3 and n[0] == tag and isinstance(n[2], tuple) for part in n[2])


class TestStartupValues(unittest.TestCase):
    def test_winter_events_count_from_the_start(self):
        for start, days in WINTER.items():
            got = [dict((k, v) for k, _o, v in n[2]) for n in flat(hook(STARTUP, start)) if n[:1] == ("news_event",)]
            self.assertEqual([e["days"] for e in got if e["id"].startswith("GLOBAL_Winter")], days)

    def test_german_reserves(self):
        for start, ids in RESERVES.items():
            given = pairs(country(STARTUP, start, "GER"), "set_temp_variable")
            self.assertEqual([v for k, v in given if k == "reserve_or_militia_id"], ids)

    def test_parliaments(self):
        """Seats of the listed parties add up to one, one of them rules, and the support is the one in the table."""
        for tag, (ruling, support) in PARLIAMENTS.items():
            effects = country(STARTUP, S38, tag)
            parties = {v for k, v in pairs(effects, "add_to_array") if k == "parliament_array"}
            seats, given = ({k.removeprefix(name): float(v) for k, v in pairs(effects, "set_variable") if k.startswith(name)}
                            for name in ("party_influence_", "party_relative_popularity_"))
            ruled = words(effects)
            with self.subTest(tag):
                self.assertTrue(parties)
                self.assertEqual(set(seats), parties)
                self.assertAlmostEqual(sum(seats.values()), 1)
                self.assertEqual(given, support)
                self.assertEqual(ruled.count("set_parliament_ruling_party"), 1)
                self.assertEqual(ruled[ruled.index("set_parliament_ruling_party") - 1], ruling)
                self.assertNotEqual(effects, country(STARTUP, S33, tag))

    def test_german_chamber_stays_empty(self):
        self.assertEqual([v for k, v in pairs(country(STARTUP, S38, "GER"), "add_to_array") if k == "parliament_array"], [])

    def test_finland_gets_the_bunkers_instead_of_the_mission(self):
        new, old = (words(country(STARTUP, start, "FIN")) for start in (S38, S33))
        self.assertIn("FIN_1932_Bunkers", old)
        self.assertNotIn("FIN_1932_Bunkers", new)
        self.assertIn("FIN_Ink_Bunkers_Lake_Ladoga_Completed", new)
        self.assertNotIn("FIN_Ink_Bunkers_Lake_Ladoga_Completed", old)


class TestInterimTree(unittest.TestCase):
    """Countries whose own tree would replay 1933-37 share one undated tree."""

    NAME = "DHGE_s38_interim_tree"
    FILE = FOC + "DHGE_s38_interim_focus.txt"
    RESCUE = "common/scripted_effects/DHGE_p0_routing_effects.txt"

    def loader(self) -> tuple:
        blocks = [n for n in flat(hook(SPLIT, S38)) if n[:1] == ("every_country",) and self.NAME in words(n)]
        self.assertEqual(len(blocks), 1)
        return blocks[0]

    def test_only_countries_with_a_prepared_tree_keep_it(self):
        from tools.test_v650_start1938_countries import TREES
        spared = [n[2] for n in flat(self.loader()) if len(n) == 3 and n[0] == "original_tag"]
        # The countries of OWN_TREES take the interim tree first; their own is loaded over it later.
        self.assertEqual(sorted(spared), sorted(set(TREES) - set(gen.OWN_TREES)))

    def test_it_replaces_the_trees_of_1933(self):
        got = startup_words(MOD, SPLIT, S38)
        self.assertLess(got.index("DHGE_v610_ensure_1933_minor_trees_effect"), got.index(self.NAME))
        for start in OLD_STARTS:
            self.assertNotIn(self.NAME, startup_words(MOD, SPLIT, start))

    def test_no_country_chooses_it_by_itself(self):
        """The generated effect of the 1938 start loads it for Nationalists whose own tree is refused."""
        text = (MOD / self.FILE).read_text("utf-8")
        self.assertRegex(text, r"country = \{ factor = 0 \}")
        users = [path.name for path in (MOD / "common").rglob("*.txt") if path.name != Path(self.FILE).name
                 and self.NAME in path.read_text("utf-8-sig", errors="replace")]
        self.assertEqual(sorted(users), sorted([Path(SPLIT).name, Path(self.RESCUE).name,
                                                "DHGE_s38_startup_generated_effects.txt"]))

    def test_countries_that_appear_later_get_it_too(self):
        """Every shared tree the rescue effect hands out opens in 1933, except the undated ones."""
        name = "DHGE_rescue_empty_generic_focus_effect"
        effect = find(fold(MOD, self.RESCUE, S38), name)
        block, = [n for n in effect if self.NAME in words(n)]
        asked = {n[2] for n in flat(block) if len(n) == 3 and n[0] == "has_focus_tree"}
        given = {n[2][0][2] for n in flat(effect[0]) if len(n) == 3 and n[0] == "load_focus_tree"}
        self.assertEqual(given - asked, {"DHGE_commissariat_tree", "DHGE_universal_sovereign_tree"})
        for start in OLD_STARTS:
            self.assertNotIn(self.NAME, words(find(fold(MOD, self.RESCUE, start), name)))

    def test_the_start_cards_show_only_focuses_of_the_loaded_tree(self):
        from tools.test_v650_start1938_countries import TREES
        card = tree(MOD, "common/bookmarks/DHGE_1938.txt")
        shown = {n.key.strip('"'): [v.key for f in children_of(n) if f.key == "focuses" for v in children_of(f)]
                 for n in walk_nodes(card) if n.key and any(f.key == "focuses" for f in children_of(n))}
        self.assertGreater(len(shown), 10)
        for tag, names in shown.items():
            if tag != "---":
                self.assertEqual(all("INTERIM" in x for x in names), tag not in TREES, tag)

    def test_it_starts_nothing_and_names_no_year(self):
        text = (MOD / self.FILE).read_text("utf-8")
        self.assertNotRegex(text, r"\b(country_event|news_event|state_event|set_country_flag|set_global_flag|date|activate_\w+)\b")
        for lang in ("simp_chinese", "english"):
            shown = (MOD / f"localisation/{lang}/DHGE_s38_interim_l_{lang}.yml").read_text("utf-8-sig")
            self.assertNotRegex(shown.partition("\n")[2], r"(?<!\d)19\d\d(?!\d)|一九")


class TestFocusTrees(unittest.TestCase):
    MARK = "DHGE_s38_startup_focuses_effect"

    def test_soviets_always_get_the_red_tree(self):
        for start, white in ((S38, False), (S33, True)):
            got = startup_words(MOD, SPLIT, start)
            self.assertIn("DHGE_SOV_red_tree", got)
            self.assertEqual("DHGE_SOV_white_tree" in got, white)

    def test_done_focuses_are_marked_after_every_tree(self):
        got = startup_words(MOD, SPLIT, S38)
        self.assertEqual(got.count(self.MARK), 1)
        loads = [i for i, w in enumerate(got) if w in ("load_focus_tree", "DHGE_v610_ensure_1933_minor_trees_effect")]
        self.assertGreater(len(loads), 5)
        self.assertLess(max(loads), got.index(self.MARK))
        for start in OLD_STARTS:
            self.assertNotIn(self.MARK, startup_words(MOD, SPLIT, start))

    def test_polish_values_follow_the_focuses(self):
        """The 1933 values, replaced by those of the 1938 start, are the 1933 values plus what the marked focuses give."""
        def polish(rel, start):
            return {k: float(v) for k, v in pairs(country(rel, start, "POL"), "set_variable") if k.startswith("DHGE_dyn_POL_")}

        marks = find(fold(MOD, GENERATED, S38), self.MARK)
        done = [v for k, _o, v in next(v for k, _o, v in marks if k == "POL") if k == "unlock_national_focus"]
        focuses = fold(MOD, FOC + "DHGE_pol_focus.txt", S38)
        before, given = polish(POLISH_1933, S38), polish(SPLIT, S38)
        expected = dict(before)
        for focus in done:
            for name, gain in pairs(find(focuses, focus), "add_to_variable"):
                if name.startswith("DHGE_dyn_POL_"):
                    expected[name] += float(gain)
        self.assertEqual({k: round(v, 6) for k, v in (before | given).items()}, {k: round(v, 6) for k, v in expected.items()})
        self.assertNotEqual(expected, before)
        self.assertFalse(polish(SPLIT, S33))


class TestProductionCounters(unittest.TestCase):
    EFFECT = "DHGE_s38_production_counters_effect"
    LINE = "add_equipment_production = {{ equipment = {{ type = {} }} requested_factories = 1 }}\n"

    def test_only_1938_calls_the_generated_effect(self):
        for start in (S38, *OLD_STARTS):
            got = words(find(fold(MOD, AUTO, start), "DHGE_auto_init_effect"))
            self.assertEqual(self.EFFECT in got, start == S38, start)

    def test_the_1933_rule_is_the_one_in_the_automation(self):
        """The generator repeats these numbers for the countries that keep their 1933 production lines."""
        got: dict[str, set[str]] = {}
        for node in flat(find(fold(MOD, AUTO, S33), "DHGE_auto_init_effect")):
            if len(node) != 3 or node[0] != "if" or not isinstance(node[2], tuple):
                continue
            test, body = node[2]
            tags = {v for part in flat(test) if len(part) == 3 for k, v in (part[::2],) if k == "original_tag"}
            for name, _number in pairs(body, "set_variable") if tags else ():
                if name.startswith("DHGE_ap_ver_"):
                    got.setdefault(name.removeprefix("DHGE_ap_ver_"), set()).update(tags)
        self.assertEqual(got, {key: set(tags) for key, tags in gen.LINES_1933.items()})

    def test_counters_follow_the_unit_file(self):
        lines = ("Small_Arms_equipment_1935", "Fighter_equipment_1936", "Fighter_equipment_1933", "BB_equipment_1933")
        text = "".join(map(self.LINE.format, lines))
        self.assertEqual(gen.counted_lines("DHGE_1938_GER", text), {"1": 1, "11": 2})
        with self.assertRaises(gen.StartupError):
            gen.counted_lines("DHGE_1938_GER", self.LINE.format("Zeppelin_equipment_1936"))
        effect = gen.counters_effect({"DHGE_1938_GER": text})
        self.assertEqual([n.key for n in parse_text(effect)[0].value], ["if", "else"])
        self.assertNotIn("original_tag = GER", effect.split("else = {")[1])


class TestGeneratedFile(unittest.TestCase):
    @skip_unless_assets(standalone=True)  # some of the focuses exist only in the base package
    def test_it_is_up_to_date(self):
        self.assertEqual((MOD / GENERATED).read_bytes().replace(b"\r\n", b"\n"), gen.expected())

    def test_focuses_are_only_marked(self):
        nodes = parse_text(gen.focuses_effect({"POL": ["A", "B"]}, {"A", "B"}))[0].value
        self.assertEqual([(n.key, n.value) for n in nodes[0].value], [("unlock_national_focus", "A"), ("unlock_national_focus", "B")])
        marks = next(n for n in tree(MOD, GENERATED) if n.key == "DHGE_s38_startup_focuses_effect")
        self.assertEqual({n.key for block in marks.value if block.key != "log" for n in block.value}, {"unlock_national_focus"})

    def test_wrong_focuses_are_refused(self):
        for done in ({"POL": ["A", "X"]}, {"POL": ["A", "A"]}):
            with self.assertRaises(gen.StartupError):
                gen.focuses_effect(done, {"A"})


class TestTexts(unittest.TestCase):
    @staticmethod
    def loc(lang: str) -> dict[str, str]:
        data = (MOD / f"localisation/{lang}/DHGE_s38_startup_l_{lang}.yml").read_bytes()
        if not data.startswith(b"\xef\xbb\xbf"):
            raise AssertionError(f"{lang}: no BOM")
        return dict(re.findall(r'^ (\w+):0 "(.*)"\r?$', data.decode("utf-8-sig"), re.M))

    @staticmethod
    def shown(name: str, start) -> list[tuple]:
        """Texts of one defined_text in the order the game tries them, each with what it still asks for."""
        block = next(v for k, _o, v in fold(MOD, TEXTS, start) if k == "defined_text" and ("name", "=", name) in v)
        return [(field(v, "localization_key"), field(v, "trigger")) for k, _o, v in block if k == "text"]

    def test_both_languages_have_the_same_keys_and_marks(self):
        chinese, english = self.loc("simp_chinese"), self.loc("english")
        self.assertEqual(set(chinese), set(english))
        for key, text in chinese.items():
            with self.subTest(key):
                self.assertEqual(text.count("\\n"), english[key].count("\\n"))
                for version in (text, english[key]):
                    self.assertEqual(version.count("§!"), len(re.findall(r"§[^!]", version)))

    def test_every_window_text_is_used_and_exists(self):
        used = set(re.findall(r"DHGE_s38_SW_\w+", (MOD / TEXTS).read_text(encoding="utf-8-sig")))
        self.assertEqual(used, {key for key in self.loc("english") if key.startswith("DHGE_s38_SW_")})

    def test_1938_never_falls_back_to_the_1933_texts(self):
        wanted = {
            "DHGE_GetStartupTitle": [("DHGE_s38_SW_TITLE", True)],
            "DHGE_GetStartupSubtitle": [("DHGE_s38_SW_SUBTITLE", True)],
            "DHGE_GetStartupBriefing": [
                *((f"DHGE_s38_SW_BRIEF_{tag}", ("original_tag", "=", tag)) for tag in BRIEFINGS),
                *((f"DHGE_s38_SW_BRIEF_{tag}", ("original_tag", "=", tag)) for tag in ("JAP", "CHI", "PRC", "MAN")),
                ("DHGE_s38_SW_BRIEF_SPN", ("has_cosmetic_tag", "=", "SPN")),
                ("DHGE_s38_SW_BRIEF_SPA", ("original_tag", "=", "SPA")),
                ("DHGE_s38_SW_BRIEF_OTHER", True),
            ],
        }
        for name, texts in wanted.items():
            with self.subTest(name):
                got = [text for text in self.shown(name, S38) if not text[0].startswith("DHGE_SW_ACT2_")]
                self.assertEqual(got[:len(texts)], texts)
                self.assertFalse([key for key, _asks in self.shown(name, S33) if key.startswith("DHGE_s38_")])


class TestFirstSixtyDays(unittest.TestCase):
    def test_missions_of_the_early_thirties_do_not_start(self):
        for rel, name in MISSIONS:
            with self.subTest(name):
                self.assertIs(field(find(fold(MOD, rel, S38), name), "activation"), False)
                self.assertIsNot(field(find(fold(MOD, rel, S33), name), "activation"), False)


if __name__ == "__main__":
    unittest.main()
