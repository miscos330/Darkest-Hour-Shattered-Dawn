"""tools/dhge_start_gate.py: every fold rule both ways, small made-up packages, approvals, rules, and mutations of mod/.

The mutations need work/start_gate/base_v640 and are skipped without it. They change copies in memory, never mod/.
"""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from functools import lru_cache
from pathlib import Path

from tools import dhge_start_gate as gate
from tools.dhge_start_gate import Comparison, Definitions, Fold, Package, judge, parse, summary
from tools.pdx_parser import parse_text

HAS_BASE = gate.OLD.is_dir()
S33, S46, S50 = gate.STARTS["1933"], gate.STARTS["1946"], gate.STARTS["1950"]
MET, UNMET = "has_start_date > 1932.1.1", "has_start_date < 1932.1.1"

TRIGGERS = """
DHGE_start_1938 = { has_start_date > 1938.9.1 has_start_date < 1939.1.1 }
DHGE_start_1933 = { has_start_date < 1936.1.2 }
DHGE_s38_plot_line = { DHGE_start_1938 = yes has_global_flag = DHGE_s38_call_missed }
writes_variable = { set_temp_variable = { x = 1 } }
plain = { has_war = yes }
"""
EFFECTS = """
only_1938 = { if = { limit = { DHGE_start_1938 = yes } add_stability = 1 } }
always_something = { add_stability = 1 }
"""
DEFS = Definitions.read([parse(TRIGGERS)], [parse(EFFECTS)])


class TestReading(unittest.TestCase):
    def test_same_tree_as_the_shared_parser(self):
        def plain(nodes):
            return [(n.key, n.op, plain(n.value) if isinstance(n.value, (list, tuple)) else n.value) for n in nodes]
        texts = ['a = { b "c d" 1 2 } # x = {\n k = v l >= 3 m = "a \\" } b" } } n = { o', "a ?= b x = } = { { } }"]
        texts += [gate.decode((gate.NEW / rel).read_bytes()) for rel in (
            "events/DHGE_mil_events.txt", "events/CZE_events.txt", "common/on_actions/DH_on_startup.txt",
            "common/scripted_guis/DHGE_v630_save_notice_gui.txt", "history/states/868-Shanghai.txt")]
        for text in texts:
            self.assertEqual(plain(parse(text)), plain(parse_text(text)), text[:60])

    def test_dates(self):
        self.assertEqual(gate.as_date("1936.01.02"), (1936, 1, 2, 0))
        self.assertEqual(gate.as_date("1936.1.2.5"), (1936, 1, 2, 5))
        for text in ("1936.1", "global.x", None, "50"):
            self.assertIsNone(gate.as_date(text))

    def test_quotes_stay_around_a_constant(self):
        self.assertEqual([gate.unquote(x) for x in ('"a b"', "a", '"@COST"', '"', None)], ["a b", "a", '"@COST"', '"', None])

    def test_names_put_together_at_run_time(self):
        names = gate.Names()
        names.add(b'GER LUX ideas OLD-KEY x = { set_state_flag = owner_@PREV pact_@ROOT.FROM a = "icon_[?tag.GetTag]_[P]" [N]_tail b = [A]_[B] @COST }')
        for name in ("owner_GER", "owner_1057", "PACT_lux", "icon_LUX_ideas", "ger_tail", "Old-Key"):
            self.assertTrue(names.has(name), name)
        for name in ("owner_NEW", "icon_LUX_new", "new_tail", "Old-New", "GER_NEW", "new.1"):
            self.assertFalse(names.has(name), name)
        self.assertTrue(names.has("owner_NEW", gate.anything))


class TestFolding(unittest.TestCase):
    def fold(self, text, start=S33, **kw):
        return Fold(start, DEFS, **kw).effects(parse(text))

    def check(self, equal, pairs, start=S33, **kw):
        for old, new in pairs:
            with self.subTest(old=old, new=new, start=start):
                (self.assertEqual if equal else self.assertNotEqual)(self.fold(old, start, **kw), self.fold(new, start, **kw))

    def test_dates_and_hours(self):
        self.check(True, [
            ("D = { visible = { has_war = yes } }", f"D = {{ visible = {{ {MET} has_war = yes }} }}"),
            ("D = { visible = { always = no } }", f"D = {{ visible = {{ has_war = yes {UNMET} }} }}"),
            ("D = { }", "D = { visible = { has_start_date > 1933.1.1 } }"),
            ("D = { }", "D = { visible = { has_start_date > 1933.1.1.11 has_start_date < 1933.1.1.13 } }"),
        ])
        self.check(False, [
            ("D = { a = b }", "D = { a = b visible = { has_start_date > 1933.1.1.12 } }"),
            ("D = { a = b }", "D = { a = b visible = { has_start_date < 1933.1.1.12 } }"),
            ("D = { a = b }", "D = { a = b visible = { has_start_date < global.day } }"),
            ("D = { a = b }", "D = { a = b visible = { has_start_date = 1933.1.1 } }"),
            ("D = { a = b }", "D = { a = b visible = { date > 1932.1.1 } }"),
        ])

    def test_logic(self):
        pairs = [
            ("OR = { a = yes b = yes }", f"OR = {{ a = yes AND = {{ {UNMET} c = yes }} b = yes }}"),
            ("a = yes", f"OR = {{ {UNMET} a = yes }}"),
            ("always = yes", f"OR = {{ a = yes {MET} }}"),
            ("NOT = { a = yes }", f"NOT = {{ a = yes {UNMET} }}"),
            ("always = no", f"NOT = {{ a = yes {MET} }}"),
            ("a = yes b = yes", "AND = { a = yes AND = { b = yes } }"),
            ("a = yes", "not = { DHGE_start_1938 = yes } a = yes"),
            ("a = yes", "NOT = { DHGE_s38_plot_line = yes } a = yes"),
            ("a = yes", "DHGE_start_1938 = no a = yes"),
            ("a = yes", "CZE = { NOT = { DHGE_start_1938 = yes } } a = yes"),
            ("always = no", "any_country = { DHGE_start_1938 = yes a = yes }"),
            ("a = yes", f"a = yes all_country = {{ {MET} }}"),
            ("a = yes", f"a = yes hidden_trigger = {{ {MET} }}"),
            ("always = no", f"owner = {{ {UNMET} }}"),
        ]
        self.check(True, [(f"D = {{ visible = {{ {a} }} }}", f"D = {{ visible = {{ {b} }} }}") for a, b in pairs])
        pairs = [
            ("OR = { a = yes b = yes }", "a = yes b = yes"),
            ("NOT = { a = yes }", "a = yes"),
            ("a = yes", "a = yes DHGE_start_1938 = yes"),
            ("a = yes", f"a = yes any_country = {{ {MET} }}"),
            ("always = no", f"all_country = {{ {UNMET} }}"),
            ("a = yes", f"a = yes owner = {{ {MET} }}"),
            ("a = yes", "a = yes plain = yes"),
            ("count_triggers = { amount = 2 a = yes b = yes }", f"count_triggers = {{ amount = 2 a = yes b = yes {MET} }}"),
            ("a = yes", f"a = yes custom_trigger_tooltip = {{ tooltip = x {MET} }}"),
            ("a = yes", "a = yes NOT = { }"),
            ("a = yes", "a = yes OR = { }"),
            ("a > 1", "a < 1"),
        ]
        self.check(False, [(f"D = {{ visible = {{ {a} }} }}", f"D = {{ visible = {{ {b} }} }}") for a, b in pairs])

    def test_a_condition_that_sets_a_variable_stays(self):
        temp = "set_temp_variable = { x = 1 }"
        self.check(False, [
            ("D = { visible = { always = no } }", f"D = {{ visible = {{ {temp} {UNMET} }} }}"),
            ("D = { visible = { always = no } }", f"D = {{ visible = {{ writes_variable = yes {UNMET} }} }}"),
            ("D = { }", f"D = {{ visible = {{ OR = {{ {temp} {MET} }} }} }}"),
            ("a = b", f"a = b if = {{ limit = {{ {temp} }} }}"),
            ("a = b", f"a = b every_country = {{ limit = {{ {temp} }} }}"),
        ])
        self.check(True, [("D = { visible = { always = no } }", f"D = {{ visible = {{ {UNMET} {temp} }} }}")])

    def test_if_chains_in_conditions(self):
        a, b, c = "a = yes", "b = yes", "c = yes"
        pairs = [
            (b, f"if = {{ limit = {{ {UNMET} }} {a} }} else = {{ {b} }}"),
            (a, f"if = {{ limit = {{ {MET} }} {a} }} else = {{ {b} }}"),
            (c, f"{c} if = {{ limit = {{ {UNMET} }} {a} }}"),
            (f"if = {{ limit = {{ {c} }} {a} }} else = {{ {b} }}",
             f"IF = {{ limit = {{ DHGE_start_1938 = yes }} always = no }} Else_If = {{ limit = {{ {c} }} {a} }} ELSE = {{ {b} }}"),
            ("always = yes", f"OR = {{ {a} if = {{ limit = {{ {UNMET} }} {b} }} }}"),
        ]
        self.check(True, [(f"D = {{ visible = {{ {x} }} }}", f"D = {{ visible = {{ {y} }} }}") for x, y in pairs])
        pairs = [
            (a, f"OR = {{ {a} if = {{ limit = {{ {UNMET} }} {b} }} }}"),
            (a, f"if = {{ limit = {{ {c} }} {a} }}"),
            (a, f"if = {{ {a} }}"),
        ]
        self.check(False, [(f"D = {{ visible = {{ {x} }} }}", f"D = {{ visible = {{ {y} }} }}") for x, y in pairs])

    def test_if_chains_in_effects(self):
        no, yes, maybe = (f"limit = {{ {x} }}" for x in (UNMET, MET, "has_war = yes"))
        self.check(True, [
            ("a = 1", f"a = 1 if = {{ {no} b = 1 }}"),
            ("a = 1 b = 1", f"a = 1 if = {{ {yes} b = 1 }} else = {{ c = 1 }}"),
            ("c = 1", f"if = {{ {no} b = 1 }} else = {{ c = 1 }}"),
            (f"if = {{ {maybe} b = 1 }}", f"if = {{ {no} a = 1 }} else_if = {{ {maybe} b = 1 }}"),
            (f"if = {{ {maybe} b = 1 }}", f"if = {{ {maybe} b = 1 }} else = {{ if = {{ {no} c = 1 }} }}"),
            (f"if = {{ {maybe} b = 1 }} c = 1", f"if = {{ {maybe} b = 1 }} only_1938 = yes c = 1"),
        ])
        self.check(False, [
            ("else_if_lost = 1", f"if = {{ {maybe} }} else = {{ b = 1 }}"),
            ("b = 1", f"if = {{ {maybe} }} else = {{ b = 1 }}"),
            (f"if = {{ {maybe} b = 1 }} if = {{ {maybe} c = 1 }}", f"if = {{ {maybe} b = 1 }} else_if = {{ {maybe} c = 1 }}"),
            # an else written inside its if is left alone, whatever its limit says
            ("b = 1", f"if = {{ {no} a = 1 else = {{ b = 1 }} }}"),
            ("a = 1", f"if = {{ {yes} a = 1 else = {{ b = 1 }} }}"),
            ("b = 1", "else = { b = 1 }"),
            ("a = 1", f"if = {{ {no} b = 1 }} a = 1 else = {{ c = 1 }}"),
            ("a = 1 b = 1", "b = 1 a = 1"),
            ("a = 1", "a = 1 always_something = yes"),
            ("a = 1", "a = 1 unknown_effect = yes"),
        ])

    def test_blocks_left_empty(self):
        gone = f"if = {{ limit = {{ {UNMET} }} x = 1 }}"
        self.check(True, [("a = 1", f"a = 1 {b} = {{ {gone} }}")
                          for b in ("GER", "42", "ROOT", "event_target:x", "every_country", "hidden_effect", "immediate")])
        self.check(True, [("a = 1", f"a = 1 every_country = {{ limit = {{ {UNMET} }} x = 1 }}"),
                          ("a = 1", f"a = 1 every_country = {{ limit = {{ tag = GER }} {gone} }}"),
                          ("every_country = { x = 1 }", f"every_country = {{ limit = {{ {MET} }} x = 1 }}")])
        # these draw a random number or mean something even when empty
        self.check(False, [("a = 1", f"a = 1 {b} = {{ {gone} }}") for b in ("random_country", "random", "some_block", "while_loop_effect")])
        self.check(False, [("a = 1", "a = 1 GER = { }"),
                           ("a = 1", f"a = 1 every_country = {{ random_select_amount = 2 {gone} }}"),
                           ("a = 1", f"a = 1 random_country = {{ limit = {{ {UNMET} }} x = 1 }}"),
                           ("random_list = { 1 = { a = 1 } }", f"random_list = {{ 1 = {{ a = 1 }} 1 = {{ {gone} }} }}")])

    def test_always_met_is_not_always_absent(self):
        met = f"= {{ {MET} }}"
        for name in gate.ABSENT_WHEN_MET:
            self.check(True, [("D = { a = 1 }", f"D = {{ a = 1 {name} {met} }}")])
        self.check(False, [("D = { a = 1 }", f"D = {{ a = 1 {name} {met} }}")
                           for name in ("activation", "cancel_trigger", "remove_trigger", "bypass", "cancel", "enable", "abort")])
        self.check(False, [("D = { days_mission_timeout = 9 }", f"D = {{ days_mission_timeout = 9 available {met} }}")])

    def test_weights(self):
        self.check(True, [
            ("ai = { base = 1 }", f"ai = {{ base = 1 modifier = {{ factor = 0 {UNMET} }} }}"),
            ("ai = { modifier = { factor = 0 } }", f"ai = {{ modifier = {{ factor = 0 {MET} }} }}"),
        ])
        self.check(False, [
            ("ai = { base = 1 }", f"ai = {{ base = 1 modifier = {{ factor = 0 {MET} }} }}"),
            ("i = { modifier = { x = 1 } }", "i = { modifier = { x = 2 } }"),
        ])

    def test_options_and_texts_that_never_show(self):
        self.check(True, [("e = { option = { a = 1 } }", f"e = {{ option = {{ a = 1 }} option = {{ trigger = {{ {UNMET} }} b = 1 }} }}"),
                          ("e = { }", f"e = {{ desc = {{ trigger = {{ {UNMET} }} text = x }} }}")])
        self.check(False, [("e = { option = { a = 1 } }", f"e = {{ option = {{ a = 1 }} option = {{ trigger = {{ {MET} }} b = 1 }} }}")])

    def test_flags_nobody_sets(self):
        dead = {"flags": {"DHGE_new": False}}
        for form in ("has_global_flag = DHGE_new", "has_country_flag = { flag = DHGE_new days > 3 }"):
            self.check(True, [("D = { visible = { always = no } }", f"D = {{ visible = {{ {form} }} }}")], **dead)
            self.check(False, [("D = { visible = { always = no } }", f"D = {{ visible = {{ {form} }} }}")])

    def test_no_country_no_scripted_trigger(self):
        def startup(text):
            return Fold(S33, DEFS).file("common/on_actions/x.txt", parse(f"on_actions = {{ on_startup = {{ effect = {{ {text} }} }} }}"))
        nothing = startup(f"if = {{ limit = {{ {UNMET} }} a = 1 }}")
        self.assertEqual(nothing, startup("GER = { if = { limit = { DHGE_start_1938 = yes } a = 1 } }"))
        self.assertEqual(nothing, startup("if = { limit = { GER = { DHGE_start_1938 = yes } } a = 1 }"))
        self.assertNotEqual(nothing, startup("if = { limit = { DHGE_start_1938 = yes } a = 1 }"))
        self.assertNotEqual(nothing, startup("only_1938 = yes"))

    def test_history_blocks(self):
        def read(text, start, rel="history/countries/X.txt"):
            return Fold(start, DEFS).file(rel, parse(text))
        block = "1938.9.28 = { owner = GER }"
        guarded = "1938.9.28 = { if = { limit = { has_start_date < 1939.1.1 } owner = GER } }"
        for rel, wrap in (("history/countries/X.txt", "{}"), ("history/states/1-X.txt", "state = {{ history = {{ {} }} }}")):
            empty = wrap.format("capital = 1")
            for start, open_ in ((S33, False), (S46, True), (S50, True)):
                with self.subTest(rel=rel, start=start):
                    old = read(empty, start, rel)
                    self.assertEqual(old != read(wrap.format("capital = 1 " + block), start, rel), open_)
                    self.assertEqual(old, read(wrap.format("capital = 1 " + guarded), start, rel))
        self.assertNotEqual(read("1946.1.1 = { a = 1 }", S46), read("", S46))
        self.assertEqual(read("1946.1.1 = { a = 1 }", S33), read("", S33))


ON_STARTUP = "on_actions = {{ on_startup = {{ effect = {{ {} }} }} }}"
MINI = {
    "common/scripted_triggers/t.txt": "OLD_TRIGGER = { has_war = yes }",
    "common/scripted_effects/e.txt": "OLD_EFFECT = { add_stability = 1 } BUILDER = { meta_effect = { text = { DHGE_part_[WHO] = yes } WHO = x } }",
    "common/on_actions/a.txt": ON_STARTUP.format("GER = { add_stability = 1 }"),
    "common/ideas/i.txt": "ideas = { country = { OLD_IDEA = { x = 1 } } }",
    "common/decisions/d.txt": "CAT = { DEC = { visible = { has_war = yes } } }",
    "common/national_focus/f.txt": "focus_tree = { id = T focus = { id = F1 cost = 1 } focus = { id = F2 cost = 1 } }",
    "common/defines/d.lua": "NDefines.X = 1\n",
    "events/e.txt": "add_namespace = old\ncountry_event = { id = old.1 is_triggered_only = yes option = { name = old.1.a } }",
    "history/countries/GER.txt": "capital = 1\n1946.1.1 = { capital = 2 }",
    "history/units/GER_1933.txt": "units = { }",
    "interface/s.gfx": 'spriteTypes = { spriteType = { name = "GFX_old" texturefile = "a.dds" } }',
    "localisation/english/l.yml": '\ufeffl_english:\n OLD_IDEA:0 "Old" # note\n',
    "localisation/english/m.yml": '\ufeffl_english:\n OLD-KEY_X-2:0 "Müller"\n',
    "common/on_actions/b.txt": "on_actions = { on_monthly = { effect = { set_state_flag = OLD_OWNER_@PREV } } }",
    "map/x.csv": "1;2\n",
}


def package(files) -> Package:
    return Package({rel: text.encode("utf-8") for rel, text in files.items()})


class TestPackages(unittest.TestCase):
    def found(self, changes, **kw):
        """(file, object, starts) of every difference after the changes."""
        old = package(MINI)
        new = old.but({rel: None if text is None else text.encode("utf-8") for rel, text in changes.items()})
        return [(r["file"], r["object"], "/".join(r["starts"])) for r in summary(Comparison(old, new, **kw).found)]

    ALL = "1933/1946/1950"

    def test_nothing_changed(self):
        self.assertEqual(self.found({}), [])

    def test_comments_and_spacing(self):
        self.assertEqual(self.found({"common/ideas/i.txt": "# note\n" + MINI["common/ideas/i.txt"].replace(" ", "\n"),
                                     "localisation/english/l.yml": '\ufeffl_english:\n\n# note\n OLD_IDEA:1 "Old" # note\n'}), [])

    def test_changed_pieces_are_named(self):
        for rel, a, b, name, starts in (
            ("common/national_focus/f.txt", "F2 cost = 1", "F2 cost = 2", "T/F2", self.ALL),
            ("common/national_focus/f.txt", "id = T", "id = T x = 1", "T", self.ALL),
            ("common/ideas/i.txt", "x = 1", "x = 2", "ideas/country/OLD_IDEA", self.ALL),
            ("common/decisions/d.txt", "has_war = yes", "has_war = yes has_start_date > 1940.1.1", "CAT/DEC", "1933"),
            ("events/e.txt", "old.1.a", "old.1.b", "old.1", self.ALL),
            ("history/countries/GER.txt", "capital = 2", "capital = 3", "(file)", "1946/1950"),
            ("common/defines/d.lua", "1", "2", "(file)", self.ALL),
            ("map/x.csv", "2", "3", "(file)", self.ALL),
            ("interface/s.gfx", "a.dds", "b.dds", "spriteTypes/GFX_old", self.ALL),
            ("localisation/english/l.yml", '"Old"', '"New"', "OLD_IDEA", self.ALL),
            ("events/e.txt", "old.1.a } }", "old.1.a }", "(BOM, braces, UTF-8)", self.ALL),
        ):
            with self.subTest(rel=rel, name=name):
                self.assertEqual(self.found({rel: MINI[rel].replace(a, b)}), [(rel, name, starts)])

    def test_order_counts(self):
        rel = "common/national_focus/f.txt"
        swapped = MINI[rel].replace("F1", "F0").replace("F2", "F1").replace("F0", "F2")
        self.assertEqual(self.found({rel: swapped}), [(rel, "(order)", self.ALL)])

    def test_removed_file_and_object(self):
        self.assertEqual(self.found({"common/ideas/i.txt": None}), [("common/ideas/i.txt", "(file)", self.ALL)])
        self.assertEqual(self.found({"events/e.txt": "add_namespace = old"}), [("events/e.txt", "old.1", self.ALL)])

    def test_new_definitions_wait_for_a_caller(self):
        effect = {"common/scripted_effects/n.txt": "NEW_EFFECT = { set_global_flag = NEW_FLAG }"}
        self.assertEqual(self.found(effect), [])
        def call(limit):
            return ON_STARTUP.format(f"if = {{ limit = {{ {limit} }} NEW_EFFECT = yes }}")
        rel = "common/on_actions/n.txt"
        self.assertEqual(self.found(effect | {rel: call("has_start_date > 1938.9.1 has_start_date < 1939.1.1")}), [])
        self.assertEqual(sorted(self.found(effect | {rel: call("has_start_date > 1938.9.1")})),
                         [(rel, "on_actions/on_startup", "1946/1950"), ("common/scripted_effects/n.txt", "NEW_EFFECT", "1946/1950")])

    def test_calls_are_followed_through_new_definitions(self):
        found = self.found({
            "common/scripted_effects/n.txt": "ONE = { TWO = yes } TWO = { add_ideas = NEW_IDEA } THREE = { ONE = yes }",
            "common/ideas/n.txt": "ideas = { country = { NEW_IDEA = { x = 1 } } }",
            "common/on_actions/n.txt": ON_STARTUP.format("GER = { ONE = yes }")})
        self.assertEqual({name for _f, name, _s in found}, {"on_actions/on_startup", "ONE", "TWO", "ideas/country/NEW_IDEA"})

    def test_new_objects(self):
        silent = {
            "events/n.txt": "add_namespace = new\ncountry_event = { id = new.1 is_triggered_only = yes }\n"
                            "country_event = { id = new.2 trigger = { has_start_date > 1938.9.1 has_start_date < 1939.1.1 } }",
            "common/ideas/n.txt": "ideas = { country = { NEW_IDEA = { x = 1 } } }",
            "common/characters/n.txt": "characters = { NEW_PERSON = { name = x } }",
            "common/decisions/n.txt": "CAT = { NEW_DEC = { visible = { has_start_date > 1938.9.1 has_start_date < 1939.1.1 } } }",
            "common/ai_strategy/n.txt": "NEW_PLAN = { enable = { has_start_date > 1938.9.1 has_start_date < 1939.1.1 } }",
            "history/units/GER_1938.txt": "units = { division = { name = x } }",
            "interface/n.gfx": 'spriteTypes = { spriteType = { name = "GFX_new" texturefile = "a.dds" } }',
            "localisation/english/n.yml": '\ufeffl_english:\n NEW_IDEA:0 "New"\n',
        }
        for rel, text in silent.items():
            with self.subTest(rel):
                self.assertEqual(self.found({rel: text}), [])
        loud = {
            "events/n.txt": "country_event = { id = new.1 trigger = { has_war = yes } }",
            "common/ideas/none.txt": "= = { x = 1 }",
            "common/ideas/n.txt": "ideas = { political_advisor = { NEW_IDEA = { x = 1 } } }",
            "common/decisions/n.txt": "CAT = { NEW_DEC = { visible = { has_war = yes } } }",
            "common/national_focus/n.txt": "focus_tree = { id = N focus = { id = NF available = { always = no } } }",
            "common/ai_strategy/n.txt": "NEW_PLAN = { enable = { has_war = yes } }",
            "history/countries/N.txt": "capital = 3",
            "interface/n.gfx": 'spriteTypes = { spriteType = { name = "GFX_OLD_IDEA" texturefile = "a.dds" } }',
            "localisation/english/n.yml": '\ufeffl_english:\n OLD_IDEA_desc:0 "Text"\n',
            "common/game_rules/n.txt": "rule = { name = x }",
            "common/defines/n.lua": "NDefines.X = 2",
            "common/countries/n.xyz": "?",
            "music/n.txt": "music = { }",
        }
        for rel, text in loud.items():
            with self.subTest(rel):
                self.assertIn(rel, {f for f, _o, _s in self.found({rel: text})})

    def test_a_new_file_may_not_take_over_an_old_name(self):
        for rel, text in (
            ("common/scripted_triggers/n.txt", "OLD_TRIGGER = { always = no }"),
            ("common/ideas/n.txt", "ideas = { country = { old_idea = { x = 2 } } }"),
            ("events/n.txt", "country_event = { id = old.1 is_triggered_only = yes }"),
            ("localisation/english/n.yml", '\ufeffl_english:\n OLD_IDEA:0 "Other"\n'),
            ("common/scripted_effects/n.txt", "DHGE_part_GER = { add_stability = 1 }"),  # named by BUILDER at run time
            ("localisation/english/n.yml", '\ufeffl_english:\n OLD-KEY_X-2:0 "Other"\n'),
            ("localisation/english/n.yml", '\ufeffl_english:\n VICTORY_POINTS_9:0 "Name"\n'),  # the game asks by number
            ("interface/n.gfx", 'spriteTypes = { spriteType = { name = "GFX_GER_old" texturefile = "b.dds" } }'),
        ):
            with self.subTest(rel):
                self.assertEqual(len(self.found({rel: text})), 1)

    def test_flags_only_1938_can_set(self):
        rel, asks = "common/decisions/d.txt", "CAT = { DEC = { visible = { has_war = yes NOT = { has_global_flag = NEW_FLAG } } } }"
        self.assertEqual(self.found({rel: asks}), [])
        writer = "common/on_actions/n.txt"
        hidden = ON_STARTUP.format("if = { limit = { has_start_date > 1938.9.1 has_start_date < 1939.1.1 } set_global_flag = NEW_FLAG }")
        self.assertEqual(self.found({rel: asks, writer: hidden}), [])
        found = self.found({rel: asks, writer: ON_STARTUP.format("set_global_flag = NEW_FLAG")})
        self.assertIn((rel, "CAT/DEC", self.ALL), found)
        found = self.found({rel: asks, writer: hidden.replace("> 1938.9.1", "> 1946.1.1").replace("< 1939.1.1", "< 1947.1.1")})
        self.assertIn((rel, "CAT/DEC", "1946"), found)

    def test_flags_v640_puts_together(self):
        rel = "common/decisions/d.txt"
        asks = "CAT = {{ DEC = {{ visible = {{ has_war = yes NOT = {{ {} }} }} }} }}"
        for flag in ("has_state_flag = OLD_OWNER_GER", "has_state_flag = { flag = OLD_OWNER_1057 days > 3 }"):
            with self.subTest(flag):
                self.assertEqual(self.found({rel: asks.format(flag)}), [(rel, "CAT/DEC", self.ALL)])
        # a hook that needs such a flag is not idle, although no start date guards it
        hook = "on_actions = { on_monthly_GER = { effect = { if = { limit = { 1057 = { has_state_flag = OLD_OWNER_GER } } add_stability = 1 } } } }"
        self.assertEqual(self.found({"common/on_actions/n.txt": hook}), [("common/on_actions/n.txt", "on_actions/on_monthly_GER", self.ALL)])
        # the same for a new flag that a new hook writes this way
        writer = "on_actions = { on_monthly = { effect = { set_country_flag = NEW_FLAG_@ROOT } } }"
        found = self.found({rel: asks.format("has_country_flag = NEW_FLAG_FRA"), "common/on_actions/n.txt": writer})
        self.assertIn((rel, "CAT/DEC", self.ALL), found)

    def test_only_the_right_condition_closes_a_new_object(self):
        no, yes = "{ has_start_date > 1938.9.1 has_start_date < 1939.1.1 }", "{ has_war = no }"
        mission = "days_mission_timeout = 9"
        for area, wrap, body, closed in (
            ("decisions", "CAT = {{ {} }}", f"visible = {no}", True),
            ("decisions", "CAT = {{ {} }}", f"allowed = {no}", True),
            ("decisions", "CAT = {{ {} }}", f"activation = {no}", False),
            ("decisions", "CAT = {{ {} }}", f"available = {no}", False),
            ("decisions", "CAT = {{ {} }}", f"{mission} activation = {no}", True),
            ("decisions", "CAT = {{ {} }}", f"{mission} allowed = {no} activation = {yes}", True),
            ("decisions", "CAT = {{ {} }}", f"{mission} visible = {no} activation = {yes}", False),
            ("decisions", "CAT = {{ {} }}", f"{mission} selectable_mission = yes activation = {no} visible = {yes}", False),
            ("decisions", "CAT = {{ {} }}", f"{mission} selectable_mission = yes activation = {no} visible = {no}", True),
            ("ai_strategy", "{}", f"enable = {no}", True),
            ("ai_strategy", "{}", f"enable = {yes} visible = {no}", False),
            ("ai_strategy_plans", "{}", f"enable = {yes} activation = {no}", False),
            ("scripted_guis", "scripted_gui = {{ {} }}", f"visible = {no}", True),
            ("scripted_guis", "scripted_gui = {{ {} }}", f"visible = {no} ai_enabled = {yes} ai_weights = {{ x = 1 }}", False),
            ("scripted_guis", "scripted_gui = {{ {} }}", f"visible = {no} ai_enabled = {no} ai_weights = {{ x = 1 }}", True),
            ("scripted_guis", "scripted_gui = {{ {} }}", f"visible = {yes} ai_enabled = {no}", False),
        ):
            with self.subTest(area=area, body=body):
                rel = f"common/{area}/n.txt"
                found = self.found({rel: wrap.format(f"NEW_THING = {{ {body} x = {{ add_stability = -1 }} }}")})
                self.assertEqual([f for f, _o, _s in found], [] if closed else [rel])

    def test_text_that_is_not_utf8(self):
        rel, new_rel = "localisation/english/m.yml", "localisation/english/n.yml"
        old = package(MINI)
        for changes in ({rel: MINI[rel].encode("utf-8").replace("ü".encode(), b"\xfc")},
                        {new_rel: '\ufeffl_english:\n NEW_KEY:0 "'.encode() + b'\xfc"\n'},
                        {"common/ideas/i.txt": MINI["common/ideas/i.txt"].encode() + b"# \xfc"},
                        {"common/scripted_effects/n.txt": b"NEW_EFFECT = { x = \xfc }"},
                        {"common/ideas/i.txt": MINI["common/ideas/i.txt"].encode("utf-16")}):
            with self.subTest(changes):
                self.assertTrue(Comparison(old, old.but(changes)).found)

    def test_the_language_line_comes_first(self):
        rel = "localisation/english/l.yml"
        moved = "\ufeff" + MINI[rel].partition("\n")[2] + "l_english:\n"
        self.assertEqual(self.found({rel: moved}), [(rel, "(language line)", self.ALL)])
        self.assertEqual(self.found({rel: '\ufeff# note\n\n' + MINI[rel].lstrip("\ufeff")}), [])
        new = {"localisation/english/n.yml": '\ufeff NEW_KEY:0 "New"\n'}
        self.assertEqual([name for _f, name, _s in self.found(new)], ["(language line)"])

    def test_files_of_the_base_layer(self):
        layer = {"gfx/flags/GER.tga": gate.sha256(b"flag"), "gfx/x.asset": gate.sha256(b"asset")}
        for rel, data, wanted in (("gfx/flags/GER.tga", "other", 1), ("gfx/flags/ger.TGA", "other", 1), ("gfx/flags/GER.tga", "flag", 0),
                                  ("gfx/flags/NEW.tga", "other", 0), ("gfx/x.asset", "asset", 0)):
            with self.subTest(rel=rel, data=data):
                self.assertEqual(len(self.found({rel: data}, layer=layer)), wanted)

    def test_what_a_release_takes_from_outside_mod(self):
        old = gate.Build({"events", "common/ideas"}, {"gfx/a.dds": "1", "gfx/b.dds": "2"}, {"common/s.txt"})
        with tempfile.TemporaryDirectory() as tmp:
            overlay = Path(tmp)
            def names(**change):
                return sorted({d.object for d in gate.build_differences(old, old._replace(**change), overlay)})
            self.assertEqual(names(), [])
            self.assertEqual(names(replace_paths={"events", "common/defines"}), ["replace_path common/defines", "replace_path common/ideas"])
            self.assertEqual(names(layer={"gfx/a.dds": "9", "gfx/c.dds": "3"}), ["gfx/a.dds", "gfx/b.dds", "gfx/c.dds"])
            self.assertEqual(names(stubs={"common/t.txt"}), ["common/s.txt", "common/t.txt"])
            for rel in ("gfx/b.dds", "common/s.txt"):  # now supplied, and compared, as part of mod/
                (overlay / rel).parent.mkdir(exist_ok=True)
                (overlay / rel).write_text("", encoding="utf-8")
            self.assertEqual(names(layer={"gfx/a.dds": "1"}, stubs=set()), [])

    def test_unreadable_build_inputs(self):
        for text in (b"{", b"{}", b"[]", b'{"replace_paths": [], "files": [], "stubs": []}'):
            with self.subTest(text), self.assertRaises(gate.CannotRun):
                gate.Build.read(lambda _path, text=text: text)

    def test_files_that_replace_the_game(self):
        with tempfile.TemporaryDirectory() as tmp:
            game = Path(tmp)
            for rel in ("common/scripted_effects/game.txt", "gfx/a.dds"):
                (game / rel).parent.mkdir(parents=True)
                (game / rel).write_text("", encoding="utf-8")
            (game / "localisation/english").mkdir(parents=True)
            (game / "localisation/english/v.yml").write_text(' VANILLA_KEY:0 "x"\n', encoding="utf-8")
            new = {"common/scripted_effects/game.txt": "NEW_EFFECT = { a = 1 }"}
            self.assertEqual(len(self.found(new, game=game)), 1)
            self.assertEqual(self.found(new, game=game, replace_paths=["common/scripted_effects"]), [])
            self.assertEqual(len(self.found({"gfx/a.dds": "x"}, game=game)), 1)
            self.assertEqual(self.found({"gfx/b.dds": "x"}, game=game), [])
            text = {"localisation/english/n.yml": '\ufeffl_english:\n VANILLA_KEY:0 "y"\n'}
            self.assertEqual(len(self.found(text, game=game)), 1)
            self.assertEqual(self.found(text), [])

    def test_released_files_outside_the_frozen_copy(self):
        old = package(MINI)
        sha = {"gfx/a.dds": gate.blob(b"one\n"), "gfx/x.asset": gate.blob(b"two\n")}
        for data, wanted in ((b"one\n", 0), (b"one\r\n", 0), (b"other", 1)):
            new = old.but({"gfx/a.dds": data, "gfx/x.asset": b"two\n"})
            self.assertEqual(len(summary(Comparison(old, new, sha).found)), wanted)
        self.assertEqual(len(summary(Comparison(old, old.but({"gfx/a.dds": b"one\n"}), sha).found)), 1)

    def test_a_name_that_differs_only_in_case(self):
        with self.assertRaises(gate.CannotRun):
            self.found({"common/Ideas/i.txt": "x = 1"})


class TestApprovals(unittest.TestCase):
    ROW = {"file": "f", "object": "o", "starts": ["1946", "1950"], "old": "aa", "new": "bb"}
    OK = ROW | {"reason": "why", "decision": "who"}

    def test_exact_match_only(self):
        self.assertEqual([len(x) for x in judge([self.ROW], [self.OK])], [0, 1, 0])
        self.assertEqual([len(x) for x in judge([self.ROW], [self.OK | {"starts": ["1950", "1946"]}])], [0, 1, 0])
        for change in ({"new": "cc"}, {"old": "cc"}, {"starts": ["1946"]}, {"object": "p"}, {"file": "g"}):
            with self.subTest(change):
                self.assertEqual([len(x) for x in judge([self.ROW], [self.OK | change])], [1, 0, 1])
        self.assertEqual([len(x) for x in judge([], [self.OK])], [0, 0, 1])

    def test_unreadable_approvals_stop_the_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.json"
            with self.assertRaises(gate.CannotRun):
                gate.load_approvals(path)
            for text in ("{", "{}", json.dumps([self.OK | {"reason": ""}]), json.dumps([self.ROW])):
                path.write_text(text, encoding="utf-8")
                with self.subTest(text), self.assertRaises(gate.CannotRun):
                    gate.load_approvals(path)
            path.write_text(json.dumps([self.OK]), encoding="utf-8")
            self.assertEqual(gate.load_approvals(path), [self.OK])

    def test_the_repo_file_says_why_and_who(self):
        entries = gate.load_approvals(gate.APPROVED)
        for entry in entries:
            self.assertRegex(entry["reason"], r"^D[1-9]\d?: ")
        self.assertEqual(len({(e["file"], e["object"], *e["starts"]) for e in entries}), len(entries))


class TestRules(unittest.TestCase):
    GOOD = {"common/scripted_triggers/t.txt": TRIGGERS, "common/scripted_effects/e.txt": EFFECTS}

    def broken(self, files):
        return gate.check_rules(package(self.GOOD | files))

    def test_scripted_start_trigger_without_a_country(self):
        for text, wanted in (
            ("if = { limit = { DHGE_start_1938 = yes } a = 1 }", 1),
            ("if = { limit = { NOT = { DHGE_s38_plot_line = yes } } a = 1 }", 1),
            ("only_1938 = yes", 2),  # the effect itself and the trigger in it
            ("hidden_effect = { only_1938 = yes }", 2),
            ("random_list = { 5 = { only_1938 = yes } }", 2),
            ("GER = { only_1938 = yes }", 0),
            ("if = { limit = { GER = { DHGE_start_1938 = yes } } a = 1 }", 0),
            ("every_country = { limit = { DHGE_start_1938 = yes } a = 1 }", 0),
            ("if = { limit = { has_start_date > 1938.9.1 } a = 1 }", 0),
        ):
            with self.subTest(text):
                self.assertEqual(len(self.broken({"common/on_actions/a.txt": ON_STARTUP.format(text)})), wanted)

    def test_1938_history_blocks_are_guarded(self):
        block = "1938.9.28 = {{ {} }}"
        for text, wanted in (
            ("owner = GER", 2),
            ("if = { limit = { has_start_date < 1939.1.1 } owner = GER }", 0),
            ("if = { limit = { DHGE_start_1938 = yes } owner = GER }", 0),
            ("if = { limit = { has_start_date < 1946.1.2 } owner = GER }", 1),
            ("if = { limit = { has_start_date < 1939.1.1 } owner = GER } add_core_of = GER", 2),
        ):
            for rel, wrap in (("history/countries/X.txt", "{}"), ("history/states/1.txt", "state = {{ history = {{ {} }} }}")):
                with self.subTest(text=text, rel=rel):
                    self.assertEqual(len(self.broken({rel: wrap.format(block.format(text))})), wanted)

    def test_owner_may_change_when_it_is_given_back(self):
        for text, wanted in (
            ("owner = SAR 1938.9.28 = { owner = GER } 1939.1.1 = { owner = SAR }", 0),
            ("owner = SAR 1938.9.28 = { owner = GER } 1939.1.1 = { owner = FRA }", 2),
            ("owner = SAR 1938.9.28 = { owner = GER } 1939.1.1 = { owner = SAR add_core_of = GER }", 2),
            ("owner = SAR 1938.9.28 = { owner = GER } 1939.1.2 = { owner = SAR }", 2),
            ("owner = SAR 1938.9.28 = { owner = GER add_core_of = GER } 1939.1.1 = { owner = SAR }", 2),
            ("1938.9.28 = { owner = GER } 1939.1.1 = { owner = SAR }", 2),
        ):
            with self.subTest(text):
                self.assertEqual(len(self.broken({"history/states/1.txt": f"state = {{ history = {{ {text} }} }}"})), wanted)

    def test_else_stands_after_the_if(self):
        limit = "limit = { DHGE_start_1938 = yes }"
        for text, wanted in ((f"if = {{ {limit} a = 1 else = {{ b = 1 }} }}", 1), (f"if = {{ {limit} a = 1 }} else = {{ b = 1 }}", 0)):
            self.assertEqual(len(self.broken({"events/e.txt": f"country_event = {{ immediate = {{ {text} }} }}"})), wanted)

    def test_each_start_has_its_own_trigger(self):
        for a, b in (("has_start_date < 1936.1.2", "has_start_date < 1950.1.2"), ("DHGE_start_1938 = yes has_global_flag", "has_global_flag"),
                     ("has_start_date > 1938.9.1 ", "")):
            with self.subTest(b):
                self.assertTrue(gate.check_rules(package(self.GOOD | {"common/scripted_triggers/t.txt": TRIGGERS.replace(a, b)})))

    # A tiny world: Austria has states 1 and 3, Germany 2, Japan 4, China 5 and 6.
    WORLD = {1: "AUS", 2: "GER", 3: "AUS", 4: "JAP", 5: "CHI", 6: "CHI"}
    GUARD = "1938.9.28 = {{ if = {{ limit = {{ has_start_date < 1939.1.1 }} {} }} }}"
    GIVEN = GUARD.format("GER = { transfer_state = PREV }")
    LAST = "1938.9.28 = { owner = GER } 1939.1.1 = { owner = AUS }"

    def world(self, blocks=None, files=None) -> Package:
        states = {f"history/states/{sid}.txt": f"state = {{ id = {sid} history = {{ owner = {owner} {(blocks or {}).get(sid, '')} }} }}"
                  for sid, owner in self.WORLD.items()}
        return package(self.GOOD | states | (files or {}))

    def test_history_follows_the_state_numbers(self):
        first_effect_1950 = "1950.1.1 = { GER = { transfer_state = PREV } }"
        for what, blocks, wanted in (
            ("nothing changes", {}, []),
            ("effect first, plain line last", {1: self.GIVEN, 3: self.LAST}, []),
            ("effect on the last state", {1: self.GIVEN, 3: self.GIVEN}, ["takes the last state of AUS in the 1938 start"]),
            ("plain line where an effect works", {1: self.LAST}, ["a bare owner line in 1938, but AUS has 1 more states"]),
            # Germany gets state 1 before it loses state 2, so it never runs empty.
            ("a country that gained before it loses", {1: self.GIVEN, 2: self.GUARD.format("JAP = { transfer_state = PREV }")}, []),
            # Germany is empty after state 2, although it owns state 3 in the end.
            ("empty half way", {2: self.GUARD.format("JAP = { transfer_state = PREV }"), 3: self.GIVEN},
             ["takes the last state of GER in the 1938 start"]),
            ("a later start", {1: first_effect_1950, 3: first_effect_1950}, ["takes the last state of AUS in the 1950 start"]),
        ):
            with self.subTest(what):
                found = gate.check_rules(self.world(blocks))
                self.assertEqual(len(found), len(wanted), found)
                for line, text in zip(found, wanted):
                    self.assertIn(text, line)

    def test_a_package_with_some_states_only_is_not_simulated(self):
        self.assertEqual(self.broken({"history/states/7.txt": "state = { id = 7 history = { owner = AUS " + self.LAST + " } }"}), [])

    def test_old_starts_keep_their_owners(self):
        old = self.world()
        self.assertEqual(gate.owner_differences(old, self.world({1: self.GIVEN, 3: self.LAST})), [])
        never_back = self.world({3: "1938.9.28 = { owner = GER }"})
        self.assertEqual(gate.owner_differences(old, never_back), [
            f"state 3 belongs to GER instead of AUS in the {start} start" for start in ("1946", "1950")])
        self.assertEqual(len(gate.owner_differences(old, self.world({3: "1933.1.1 = { owner = GER }"}))), 3)

    def test_startup_leaves_the_states_of_1938_alone(self):
        blocks = {1: self.GIVEN, 3: self.LAST}
        effects = {"common/scripted_effects/e.txt": "split_effect = { AUS = { transfer_state = 1 } }"}
        for what, text, files, wanted in (
            ("plain", "AUS = { transfer_state = 1 }", {}, 1),
            ("both ways of a rule", "if = { limit = { has_game_rule = { rule = x option = y } } AUS = { transfer_state = 3 } } "
             "else = { AUS = { transfer_state = 1 } }", {}, 2),
            ("through a scripted effect", "GER = { split_effect = yes }", effects, 1),
            ("by scope", "1 = { transfer_state_to = AUS }", {}, 1),
            ("listed in a limit", "every_state = { limit = { OR = { state = 1 state = 3 } } transfer_state_to = AUS }", {}, 2),
            ("a whole country", "JAP = { annex_country = { target = GER transfer_troops = yes } }", {}, 2),
            ("state that 1938 does not change", "AUS = { transfer_state = 5 }", {}, 0),
            ("same owner", "GER = { transfer_state = 1 }", {}, 0),
            ("not in 1938", "if = { limit = { has_start_date < 1936.1.2 } AUS = { transfer_state = 1 } }", {}, 0),
            ("only if Austria still has it", "if = { limit = { 1 = { is_owned_by = AUS } } AUS = { transfer_state = 1 } }", {}, 0),
            ("only if Germany has it", "if = { limit = { 1 = { is_owned_by = GER } } AUS = { transfer_state = 1 } }", {}, 1),
            ("not if Germany has it", "if = { limit = { NOT = { GER = { owns_state = 1 } } } AUS = { transfer_state = 1 } }", {}, 0),
        ):
            with self.subTest(what):
                new = self.world(blocks, {"common/on_actions/a.txt": ON_STARTUP.format(text), **files})
                self.assertEqual(len(found := gate.startup_conflicts(new)), wanted, found)

    def test_wars_and_subjects_of_1938(self):
        war = "declare_war_on = { target = CHI type = x }"
        puppet = "set_autonomy = {{ target = GER autonomous_state = AUTONOMY_PUPPET {} }}"
        held = {5: self.GUARD.format("JAP = { set_province_controller = 50 }")}
        for what, blocks, jap, chi, wanted in (
            ("war and occupied ground", held, war, "", []),
            ("occupied ground without a war", held, "", "", ["JAP holds province 50 of CHI without a war"]),
            ("war on nobody", {}, "declare_war_on = { target = ETH type = x }", "", ["declare_war_on names ETH"]),
            ("war that 1933 alone declares", {}, "if = { limit = { has_start_date < 1936.1.2 } declare_war_on = { target = ETH type = x } }", "", []),
            ("ally of nobody", {}, war + " GER = { add_to_war = { targeted_alliance = ETH enemy = CHI } }", "", ["add_to_war names ETH"]),
            ("faction of nobody", {}, "", "add_to_faction = PRC", ["add_to_faction names PRC"]),
            ("subject before the war", {}, puppet.format("") + war, "", []),
            ("subject after the war", {}, war + puppet.format(""), "", ["set_autonomy for GER after the war of CHI and JAP"]),
            ("subject after the war, kept", {}, war + puppet.format("end_wars = no"), "", []),
            ("subject nobody owns a state of", {}, puppet.format("").replace("GER", "MEN"), "", ["set_autonomy names MEN"]),
        ):
            with self.subTest(what):
                new = self.world(blocks, {"history/countries/JAP - Japan.txt": self.GUARD.format(jap),
                                          "history/countries/CHI - China.txt": self.GUARD.format(chi),
                                          "common/country_tags/00.txt": 'JAP = "x" CHI = "x"'})
                found = gate.war_problems(new)
                self.assertEqual(len(found), len(wanted), found)
                for line, text in zip(found, wanted):
                    self.assertIn(text, line)

    def test_a_shared_result_ends_with_its_files(self):
        first = self.world({1: self.GIVEN, 3: self.LAST})
        self.assertEqual(gate.ownership_problems(first), [])
        self.assertEqual(gate.ownership_problems(first.but({"events/e.txt": b"a"})), [])
        broken = first.but({"history/states/3.txt": first.read("history/states/1.txt").replace(b"id = 1", b"id = 3")})
        self.assertEqual(len(gate.ownership_problems(broken)), 1)

    def test_the_mod_keeps_the_rules_that_need_no_base(self):
        self.assertEqual(gate.check_rules(Package.of(gate.NEW)), [])


class TestCommandLine(unittest.TestCase):
    def run_gate(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            return gate.main(list(args)), out.getvalue()

    def test_cannot_run_is_not_a_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            empty = Path(tmp) / "empty"
            empty.mkdir()
            approved = Path(tmp) / "a.json"
            approved.write_text("[]", encoding="utf-8")
            for args in (["compare", "--old", f"{tmp}/none"], ["compare", "--old", str(empty)],
                         ["compare", "--approved", f"{tmp}/none.json"], ["rules", "--old", f"{tmp}/none"],
                         ["explain", "x.txt", "--start", "1933", "--old", str(empty)]):
                with self.subTest(args):
                    code, text = self.run_gate(*args)
                    self.assertEqual(code, 2)
                    self.assertIn("CANNOT RUN", text)

    def test_a_baseline_that_is_not_the_release(self):
        old = package({"events/e.txt": "a", "map/m.txt": "b", "common/s.txt": ""})
        released, build = {"events/e.txt": gate.blob(b"a")}, gate.Build(set(), {"map/m.txt": gate.sha256(b"b")}, {"common/s.txt"})
        gate.check_baseline(old, released | {"gfx/x.gfx": "0", "common/x.info": "0", "events/x.dds": "0"}, build)
        for changes, more, layer in (({"events/e.txt": b"x"}, {}, {}), ({"map/m.txt": b"x"}, {}, {}), ({"common/s.txt": b"x"}, {}, {}),
                                     ({"events/extra.txt": b""}, {}, {}), ({}, {"events/gone.txt": "0"}, {}), ({}, {}, {"map/gone.txt": "0"})):
            with self.subTest(changes=changes, more=more, layer=layer), self.assertRaises(gate.CannotRun):
                gate.check_baseline(old.but(changes), released | more, build._replace(layer=build.layer | layer))


# ------------------------------------------------------------------------------------------ mutations of the real mod

OA = "common/on_actions/"
SCENARIO = OA + "DHGE_00_scenario_on_actions.txt"
FIXUPS = OA + "DHGE_v650_later_start_fixups_on_actions.txt"
START_TRIGGERS = "common/scripted_triggers/DHGE_scenario_triggers.txt"
N38 = "NOT = { DHGE_start_1938 = yes }"

# what, file, text, replacement; the first occurrence is changed
REPLACED = [
    ("scenario hook loses its lower date", SCENARIO, "has_start_date > 1938.9.1", ""),
    ("scenario hook loses its upper date", SCENARIO, "has_start_date < 1939.1.1", ""),
    ("scenario hook reaches 1946 by one day", SCENARIO, "< 1939.1.1", "< 1946.1.2"),
    ("fixups lose their date", FIXUPS, "limit = { has_start_date > 1945.12.31 }", "limit = { }"),
    ("fixups start a day late", FIXUPS, "> 1945.12.31", "> 1946.1.2"),
    ("Shanghai zone fix removed", FIXUPS, "868 = { set_demilitarized_zone = no }", ""),
    ("Leticia fix loses its guard", FIXUPS, "limit = { 1430 = { is_owned_by = COL is_controlled_by = PRU } }", "limit = { always = yes }"),
    ("French plan loses its date", "common/ai_strategy/FRA.txt", "has_start_date < 1945.12.31\n", "\n"),
    ("act 1 trigger ends in 1932", "common/scripted_triggers/DHGE_act1_gate_triggers.txt", "1945.12.31", "1932.12.31"),
    ("1938 trigger covers 1933", START_TRIGGERS, "has_start_date > 1938.9.1", "has_start_date > 1932.9.1"),
    ("1933 trigger covers 1950", START_TRIGGERS, "has_start_date < 1936.1.2", "has_start_date < 1950.1.2"),
    ("plot line without its start", START_TRIGGERS, "DHGE_s38_plot_line = {\n\tDHGE_start_1938 = yes", "DHGE_s38_plot_line = {"),
    ("NOT lost in an event trigger", "events/DHGE_mil_events.txt", N38, "DHGE_start_1938 = yes"),
    ("NOT lost in a decision", "common/decisions/DHGE_rt_decisions.txt", N38, "DHGE_start_1938 = yes"),
    ("wrong start in a category", "common/decisions/categories/DHGE_v20_dilemmas_categories.txt", N38, "NOT = { DHGE_start_1933 = yes }"),
    ("alternative dropped from an event trigger", "events/CZE_events.txt", N38, ""),
    ("date one day before the start", "events/DNZ_events.txt", "has_start_date < 1933.5.28", "has_start_date < 1933.1.1"),
    ("date at the hour of the start", "events/LIT_events.txt", "has_start_date < 1933.6.22", "has_start_date < 1933.1.1.12"),
    ("date turned around", OA + "DHGE_act2_on_actions.txt", "has_start_date < 1936.1.2", "has_start_date > 1936.1.2"),
    ("leader labels lose their date", OA + "DHGE_v250_subideo_on_actions.txt", "has_start_date < 1936.1.2", ""),
    ("startup date too early", OA + "DH_on_startup.txt", "has_start_date < 1936.1.2", "has_start_date < 1932.1.2"),
    ("guard moved from the limit into the effect", OA + "DHGE_sino_jap_on_actions.txt",
     "limit = {\n\t\t\t\t\tCHI = { NOT = { DHGE_start_1938 = yes } }", "CHI = { NOT = { DHGE_start_1938 = yes } }\n\t\t\t\tlimit = {"),
    ("guard on the 1933 limits of the old path", "common/national_focus/DHGE_pol_focus.txt", "limit = { DHGE_s38_off_history_line = yes }", "limit = { always = yes }"),
    ("else becomes a second if", "common/national_focus/DHGE_pol_focus.txt",
     "else = {\n\t\t\t\tOR = { has_war_with = GER has_war_with = SOV date > 1939.8.1", "if = {\n\t\t\t\tlimit = { has_war = yes }\n\t\t\t\tOR = { has_war_with = GER has_war_with = SOV date > 1939.8.1"),
    ("later-start dates in the save notice", "common/scripted_guis/DHGE_v630_save_notice_gui.txt", "has_start_date > 1938.9.1", "has_start_date > 1932.9.1"),
    ("mission goal of the old path", "common/decisions/DHGE_cze_decisions.txt", "activation = {", "cancel_trigger = { has_start_date > 1932.1.1 } activation = {"),
    ("any_* with a condition always met", "common/decisions/DHGE_cze_decisions.txt", "date > 1935.6.1", "date > 1935.6.1 any_enemy_country = { has_start_date > 1932.1.1 }"),
    ("focus cost", "common/national_focus/GER_focus.txt", "cost = 35", "cost = 36"),
    ("approved change changed again", "common/scripted_effects/DHGE_v470_faction_card_effects.txt", "value = -0.015", "value = -0.016"),
    ("event chance in an edited file", "events/DHGE_mil_events.txt", "add = 100", "add = 90"),
    ("number in a file nobody edited", "common/ideas/BOL.txt", "= -0.15", "= -0.16"),
    ("Shanghai owner in 1950", "history/states/868-Shanghai.txt", "owner = WJW", "owner = PRC"),
    ("Peru war guard", "history/countries/PRU - Peru.txt", "has_start_date < 1936.01.02", "has_start_date < 1956.01.02"),
    ("1938 history block without a guard", "history/countries/POL - Poland.txt", "capital = 10", "capital = 10\n1938.9.28 = { set_stability = 0.5 }"),
    ("handed-over state not given back", "history/states/806-Saarland.txt", "1939.1.1 = {\n\t\t\towner = SAR", "1939.1.1 = {\n\t\t\towner = GER"),
    ("handed-over state given back too late", "history/states/806-Saarland.txt", "\t\t1939.1.1 = {", "\t\t1947.1.1 = {"),
    ("last state taken by an effect", "history/states/806-Saarland.txt", "owner = GER\n\t\t\tif = {\n\t\t\t\tlimit = { has_start_date < 1939.1.1 }",
     "if = {\n\t\t\t\tlimit = { has_start_date < 1939.1.1 }\n\t\t\t\tGER = { transfer_state = PREV }"),
    ("startup script takes a state of 1938", OA + "DHGE_v220_colonial_on_actions.txt", "set_global_flag = DHGE_v220_colonial_split_done",
     "set_global_flag = DHGE_v220_colonial_split_done\n\t\t\t\tif = { limit = { has_start_date > 1938.9.1 has_start_date < 1939.1.1 } AUS = { transfer_state = 806 } }"),
    ("effect beside the owner of a handed-over state","history/states/806-Saarland.txt", "owner = GER\n\t\t\tif", "owner = GER\n\t\t\tadd_core_of = FRA\n\t\t\tif"),
    ("text changed", "localisation/english/BOL_l_english.yml", ': "Military', ': "Civil'),
    ("map list changed", "map/supply_nodes.txt", "1 ", "2 "),
    ("engine define changed", "common/defines/DHGE_ai_defines.lua", " = ", " = 1 + "),
    ("picture definition changed", "interface/DHGE_batch_e_banners.gfx", "texturefile", "textureFile_"),
    ("last brace removed", "events/DHGE_mil_events.txt", None, None),
    ("BOM added", "events/LIT_events.txt", "", "\ufeff"),
    ("flag v6.4.0 writes as NAME_@ROOT", "common/decisions/DHGE_rt_decisions.txt", N38, N38 + " NOT = { has_country_flag = DHGE_sphere_pact_ENG }"),
    ("constant in quotes", "common/decisions/GER_decisions.txt", "= @SS_RECRUITMENT_COST", '= "@SS_RECRUITMENT_COST"'),
    ("language line below the texts", "localisation/english/BOL_l_english.yml", "l_english:\n", ""),
    ("mission hidden but active", "common/decisions/DHGE_v20_crises_decisions.txt", "DHGE_v20_crises_cat = {",
     "DHGE_v20_crises_cat = { zz_new = { visible = { DHGE_start_1938 = yes } activation = { has_war = no } days_mission_timeout = 30 } "),
]
ADDED = [
    ("unguarded startup hook", OA + "zz_new.txt", ON_STARTUP.format("GER = { add_political_power = 1 }")),
    ("start trigger without a country", OA + "zz_new.txt", ON_STARTUP.format("if = { limit = { DHGE_start_1938 = yes } GER = { add_political_power = 1 } }")),
    ("ledger called at startup without a country", OA + "zz_new.txt",
     ON_STARTUP.format("if = { limit = { has_start_date > 1938.9.1 has_start_date < 1939.1.1 } DHGE_s38_history_ledger_effect = yes }")),
    ("ledger called from a monthly hook", OA + "zz_new.txt", "on_actions = { on_monthly = { effect = { DHGE_s38_history_ledger_effect = yes } } }"),
    ("flag of the plot line set in every start", OA + "zz_new.txt", ON_STARTUP.format("set_global_flag = DHGE_s38_call_missed")),
    ("event that fires by itself", "events/zz_new.txt", "add_namespace = zz_new\ncountry_event = { id = zz_new.1 trigger = { tag = GER } option = { name = x } }"),
    ("second definition of an old trigger", "common/scripted_triggers/zz_new.txt", "DHGE_act1_live = { always = yes }"),
    ("text replaced by a new file", "localisation/english/replace/zz_new_l_english.yml", '\ufeffl_english:\n DHGE_bop_GER_right:0 "Other"\n'),
    ("text of the base game replaced", "localisation/english/zz_new_l_english.yml", '\ufeffl_english:\n FOCUS_FILTER_POLITICAL:0 "Other"\n'),
    ("scripts for an unknown folder", "common/zz_new/x.txt", "a = { b = 1 }"),
    ("hook behind a flag v6.4.0 writes as NAME_@PREV", OA + "zz_new.txt", "on_actions = { on_monthly_GER = { effect = { if = { limit = "
     "{ 1057 = { has_state_flag = DHGE_start_owner_GER } } add_stability = -0.5 } } } }"),
    ("decision guarded by a mission's key", "common/decisions/zz_new.txt", "war_measures = { zz_new = { activation = { DHGE_start_1938 = yes } } }"),
    ("AI plan with a stray visible", "common/ai_strategy/zz_new.txt", "ZZ_NEW = { enable = { always = yes } visible = { DHGE_start_1938 = yes } }"),
    ("text with a hyphen replaced", "localisation/english/replace/zz_new_l_english.yml", '\ufeffl_english:\n FRA_Form_Franco-British_Union:0 "Other"\n'),
    ("picture with a hyphen replaced", "interface/zz_new.gfx", 'spriteTypes = { spriteType = { name = "GFX_decision_SOV_Marxism-Leninism" texturefile = "x.dds" } }'),
    ("picture a window names by country and ideology", "interface/zz_new.gfx", 'spriteTypes = { spriteType = { name = "GFX_war_room_icon_LUX_fascist" texturefile = "x.dds" } }'),
    ("country picture before a general one", "interface/zz_new.gfx", 'spriteTypes = { spriteType = { name = "GFX_LUX_motorized_equipment_1_medium" texturefile = "x.dds" } }'),
]
REMOVED = [("file deleted", "common/scripted_guis/DHGE_v630_save_notice_gui.txt"), ("history file deleted", "history/states/868-Shanghai.txt")]
# These change nothing in the old starts, so the gate must stay as it is. The first two are the business of test_v650_guards_1938.
NEUTRAL = [
    ("1938 guard removed", "common/decisions/DHGE_rt_decisions.txt", N38, ""),
    ("plot line guard removed", "common/decisions/DHGE_cze_decisions.txt", "NOT = { DHGE_s38_off_history_line = yes }", ""),
    ("same day written differently", "events/DNZ_events.txt", "has_start_date < 1933.5.28", "has_start_date < 1933.6.28"),
    ("comment", "common/national_focus/GER_focus.txt", "\n", "\n# note\n"),
    ("guarded 1938 history block", "history/countries/POL - Poland.txt", "capital = 10",
     "capital = 10\n1938.9.28 = { if = { limit = { has_start_date < 1939.1.1 } set_stability = 0.5 } }"),
]


@lru_cache(maxsize=None)
def real():
    """Both sides without pictures, the released files, and what the gate finds in mod/ as it is."""
    released = {rel: sha for rel, sha in gate.released_files().items() if gate.in_folders(rel)}
    old, new = (Package({k: v for k, v in p.files.items() if gate.in_folders(k)}) for p in gate.load(gate.OLD, gate.NEW))
    return released, old, new, red_lights(old, new, released)


def red_lights(old, new, released) -> set:
    rows = summary(Comparison(old, new, released).found)
    open_rows, _approved, stale = judge(rows, gate.load_approvals(gate.APPROVED))
    return {(kind, r["file"], r["object"], *r["starts"], r["old"], r["new"]) for kind, part in (("open", open_rows), ("stale", stale))
            for r in part} | {("rule", line) for line in gate.check_rules(new)}


@unittest.skipUnless(HAS_BASE, "needs work/start_gate/base_v640")
class TestMutations(unittest.TestCase):
    def after(self, rel, data):
        released, old, new, before = real()
        return red_lights(old, new.but({rel: data}), released) - before

    def edited(self, rel, text, replacement):
        data = real()[2].read(rel)
        if text is None:
            head, _brace, tail = data.rpartition(b"}")
            return head + tail
        source = data.decode("utf-8").replace("\r\n", "\n")
        self.assertIn(text, source, "the mutation no longer fits the file")
        return source.replace(text, replacement, 1).encode("utf-8")

    def test_mutations_turn_it_red(self):
        self.assertGreaterEqual(len(REPLACED) + len(ADDED) + len(REMOVED), 25)
        for what, rel, text, replacement in REPLACED:
            with self.subTest(what):
                self.assertTrue(self.after(rel, self.edited(rel, text, replacement)))
        for what, rel, text in ADDED:
            with self.subTest(what):
                self.assertTrue(self.after(rel, text.encode("utf-8")))
        for what, rel in REMOVED:
            with self.subTest(what):
                self.assertTrue(self.after(rel, None))
        for rel in ("common/decisions/GER_decisions.txt", "history/units/GER_Fallschirmtruppen.txt", "localisation/english/AST_l_english.yml"):
            with self.subTest("saved as cp1252", rel=rel):
                data = real()[2].read(rel)
                bom, body = data[:3] * data.startswith(gate.BOM), data.removeprefix(gate.BOM)
                self.assertTrue(self.after(rel, bom + body.decode("utf-8").encode("cp1252")))

    def test_new_1938_content_does_not(self):
        for what, rel, text in (
            ("mission", "common/decisions/zz_new.txt", "war_measures = { zz_new = { activation = { DHGE_start_1938 = yes } days_mission_timeout = 30 } }"),
            ("pictures", "interface/zz_new.gfx", "spriteTypes = { " + " ".join(
                f'spriteType = {{ name = "{n}" texturefile = "x.dds" }}' for n in ("GFX_GER_s38_zz", "GFX_idea_GER_s38_zz", "GFX_focus_GER_s38_zz")) + " }"),
            ("texts", "localisation/english/zz_new_l_english.yml", '\ufeffl_english:\n DHGE_s38_zz.1.t:0 "x"\n GER_s38_zz_desc:0 "x"\n'),
        ):
            with self.subTest(what):
                self.assertEqual(self.after(rel, text.encode("utf-8")), set())

    def test_harmless_edits_do_not(self):
        for what, rel, text, replacement in NEUTRAL:
            with self.subTest(what):
                self.assertEqual(self.after(rel, self.edited(rel, text, replacement)), set())


if __name__ == "__main__":
    unittest.main()
