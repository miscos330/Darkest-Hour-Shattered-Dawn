"""tools/check_start1938_debt.py has to find debt writers planted anywhere, and stay quiet about closed ones."""

from __future__ import annotations

import re
import unittest
from unittest import mock

from tools import check_start1938_debt as check
from tools.dhge_start_gate import Package

EFFECTS = "common/scripted_effects/DHGE_s38_debt_effects.txt"
LEDGER = "common/scripted_effects/DHGE_s38_ledger_effects.txt"
PLOT = "NOT = { has_global_flag = DHGE_s38_call_missed }"
WRITE = "add_to_variable = { DHGE_ger_mefo_debt = -20 }"
NEVER = "{} = {{ always = no }}"

# file -> (text, objects that must be reported)
OPEN = {
    "common/decisions/zz_open.txt": (f"""DHGE_zz_cat = {{
        zz_plain = {{ allowed = {{ original_tag = GER }} complete_effect = {{ {WRITE} }} }}
        zz_scoped = {{ complete_effect = {{ GER = {{ subtract_from_variable = {{ var = DHGE_ger_mefo_debt value = 5 }} }} }} }}
        zz_event = {{ complete_effect = {{ country_event = {{ id = zz_planted.1 days = 3 }} }} }}
        zz_mission = {{ days_mission_timeout = 30 available = {{ always = no }} timeout_effect = {{ {WRITE} }} }}
        zz_gate = {{ complete_effect = {{ set_global_flag = DHGE_act2_active }} }}
        zz_in_december = {{ visible = {{ date > 1938.12.1 }} complete_effect = {{ {WRITE} }} }}
    }}""", {"zz_plain", "zz_scoped", "zz_planted.2", "zz_mission", "zz_gate", "zz_in_december"}),
    "events/zz_open.txt": (f"""country_event = {{ id = zz_planted.1 is_triggered_only = yes option = {{ country_event = zz_planted.2 }} }}
        country_event = {{ id = zz_planted.2 is_triggered_only = yes immediate = {{ {WRITE} }} }}
        country_event = {{ id = zz_planted.3 trigger = {{ tag = GER }} option = {{ {WRITE} }} }}
        country_event = {{ id = zz_planted.4 is_triggered_only = yes option = {{ {WRITE} }} }}""", {"zz_planted.3"}),
    "common/on_actions/zz_open.txt": (
        f"on_actions = {{ on_weekly_GER = {{ effect = {{ {WRITE} }} }} }}", {"zz_open.txt:on_weekly_GER"}),
    "common/national_focus/zz_open.txt": (f"""focus_tree = {{ id = DHGE_GER_sep38
        focus = {{ id = zz_focus completion_reward = {{ {WRITE} }} }}
        focus = {{ id = zz_tree completion_reward = {{ load_focus_tree = {{ tree = GER_fascist keep_completed = yes }} }} }} }}""",
        {"zz_focus", "zz_tree"}),
    "common/scripted_guis/zz_open.txt": (f"""scripted_gui = {{ zz_window = {{ context_type = player_context
        effects = {{ zz_click = {{ {WRITE} }} }} }} }}""", {"zz_window"}),
    # Closed by their own conditions, and started or completed by effect.
    "common/decisions/zz_started.txt": (f"""DHGE_zz_cat = {{
        zz_starter = {{ complete_effect = {{ activate_mission = zz_started_mission activate_decision = zz_started_decision
            activate_targeted_decision = {{ target = FROM decision = zz_started_targeted }}
            complete_national_focus = zz_completed GER = {{ Complete_National_Focus = zz_completed_old }} }} }}
        zz_started_mission = {{ days_mission_timeout = 30 {NEVER.format("activation")} timeout_effect = {{ {WRITE} }} }}
        zz_started_decision = {{ {NEVER.format("visible")} complete_effect = {{ {WRITE} }} }}
    }}
    DHGE_zz_shut_cat = {{ zz_started_targeted = {{ complete_effect = {{ {WRITE} }} }} }}""",
        {"zz_started_mission", "zz_started_decision", "zz_started_targeted"}),
    "common/decisions/categories/zz_started.txt": (f"DHGE_zz_shut_cat = {{ {NEVER.format('allowed')} }}", set()),
    "common/national_focus/zz_completed.txt": (f"""focus_tree = {{ id = DHGE_GER_sep38
        focus = {{ id = zz_completed {NEVER.format("available")} completion_reward = {{ {WRITE} }} }} }}
        focus_tree = {{ id = DHGE_GER_zz_older focus = {{ id = zz_completed_old completion_reward = {{ {WRITE} }} }} }}""",
        {"zz_completed", "zz_completed_old"}),
    "common/decisions/zz_flags.txt": ("""DHGE_zz_cat = {
        zz_clears_country = { complete_effect = { clr_country_flag = DHGE_v470_mefo_resolved } }
        zz_clears_global = { complete_effect = { clr_global_flag = DHGE_scn_1938 } }
        zz_clears_ledger = { complete_effect = { clr_global_flag = DHGE_v460_swl_1_fired } }
        zz_modifies = { complete_effect = { modify_country_flag = { flag = DHGE_ger_fc_crunch_fired value = -1 } } }
        zz_returns = { complete_effect = { DHGE_s38_debt_return_effect = yes } }
    }""", {"zz_clears_country", "zz_clears_global", "zz_clears_ledger", "zz_modifies"}),
    "common/decisions/zz_spelling.txt": ("""DHGE_zz_cat = {
        zz_random = { complete_effect = { set_variable_to_random = DHGE_ger_mefo_debt } }
        zz_random_range = { complete_effect = { set_variable_to_random = { var = DHGE_mefo_debt min = 0 max = 60 } } }
        zz_quoted = { complete_effect = { add_to_variable = { "DHGE_ger_mefo_debt" = -20 } } }
        zz_effect_case = { complete_effect = { Add_To_Variable = { DHGE_ger_mefo_debt = -20 } } }
        zz_name_case = { complete_effect = { add_to_variable = { GER.dhge_GER_mefo_debt = -20 } } }
    }""", {"zz_random", "zz_random_range", "zz_quoted", "zz_effect_case", "zz_name_case"}),
    # The writing copy comes first, so that a later one of the same name could hide it.
    "common/ideas/zz_twice.txt": (f"""ideas = {{ country = {{ zz_idea = {{ on_add = {{ {WRITE} }} }} }} }}
        ideas = {{ country = {{ zz_other_idea = {{ on_add = {{ add_stability = 0.1 }} }} }} }}""", {"common/ideas/zz_twice.txt:ideas"}),
    "common/on_actions/zz_twice.txt": (f"""on_actions = {{ on_weekly_GER = {{ effect = {{ {WRITE} }} }}
        on_weekly_GER = {{ effect = {{ add_stability = 0.1 }} }} }}""", {"zz_twice.txt:on_weekly_GER"}),
    "events/zz_twice.txt": (f"""country_event = {{ id = zz_twice.1 trigger = {{ tag = GER }} option = {{ {WRITE} }} }}
        country_event = {{ id = zz_twice.1 trigger = {{ tag = GER }} option = {{ add_stability = 0.1 }} }}""", {"zz_twice.1"}),
    "common/decisions/zz_shared_name.txt": (f"""DHGE_zz_cat = {{ zz_and_focus = {{ complete_effect = {{ {WRITE} }} }}
        zz_and_effect = {{ complete_effect = {{ zz_and_effect = yes }} }} }}""", {"zz_and_focus"}),
    "common/national_focus/zz_shared_name.txt": (
        "focus_tree = { id = zz_tree_of_others focus = { id = zz_and_focus completion_reward = { add_stability = 0.1 } } }", set()),
    "common/scripted_effects/zz_shared_name.txt": (f"zz_and_effect = {{ {WRITE} }}", {"zz_and_effect"}),
    "common/national_focus/zz_mounted.txt": (f"""focus_tree = {{ id = DHGE_GER_sep38 shared_focus = zz_mounted }}
        focus_tree = {{ id = DHGE_GER_zz_older shared_focus = zz_mounted }}
        shared_focus = {{ id = zz_mounted completion_reward = {{ {WRITE} }} }}
        shared_focus = {{ id = zz_below_mounted prerequisite = {{ focus = zz_mounted }} completion_reward = {{ {WRITE} }} }}""",
        {"zz_mounted", "zz_below_mounted"}),
}
CLOSED = {
    "common/decisions/zz_closed.txt": f"""DHGE_zz_closed_cat = {{
        zz_off_the_plot = {{ visible = {{ {PLOT} }} complete_effect = {{ {WRITE} }} }}
        zz_old_start = {{ visible = {{ has_start_date < 1938.1.1 }} complete_effect = {{ {WRITE} }} }}
        zz_resolved = {{ visible = {{ NOT = {{ has_country_flag = DHGE_v470_mefo_resolved }} }} complete_effect = {{ {WRITE} }} }}
        zz_too_late = {{ visible = {{ date < 1938.9.1 }} complete_effect = {{ {WRITE} }} }}
        zz_reader = {{ visible = {{ check_variable = {{ DHGE_ger_mefo_debt > 10 }} }}
            complete_effect = {{ set_variable = {{ zz_copy = DHGE_ger_mefo_debt }} }} }}
        zz_random_copy = {{ complete_effect = {{ set_temp_variable_to_random = DHGE_ger_mefo_debt }} }}
        zz_never_started = {{ days_mission_timeout = 30 {NEVER.format("activation")} timeout_effect = {{ {WRITE} }} }}
        zz_names_it = {{ available = {{ has_active_mission = zz_never_started NOT = {{ has_completed_focus = zz_old_tree }} }}
            complete_effect = {{ remove_mission = zz_never_started activate_mission_tooltip = zz_never_started }} }}
        zz_harmless_flags = {{ complete_effect = {{ clr_country_flag = DHGE_zz_flag clr_global_flag = DHGE_act2_active
            set_global_flag = DHGE_scn_1938 }} }}
    }}""",
    "common/national_focus/zz_closed.txt": f"""focus_tree = {{ id = DHGE_GER_zz_old shared_focus = zz_old_shared
        focus = {{ id = zz_old_tree completion_reward = {{ {WRITE} }} }} }}
        shared_focus = {{ id = zz_old_shared completion_reward = {{ {WRITE} }} }}
        shared_focus = {{ id = zz_below_old prerequisite = {{ focus = zz_old_shared }} completion_reward = {{ {WRITE} }} }}""",
}


def call(change: str, reason: str) -> str:
    return (f"set_temp_variable = {{ DHGE_s38_debt_change = {change} }} set_temp_variable = {{ DHGE_s38_debt_reason = {reason} }} "
            "DHGE_s38_debt_effect = yes")


class TestDebtCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.package = Package.of(check.MOD)
        cls.world = check.World(cls.package)
        cls.hits = cls.world.hits()

    def planted(self, texts: dict[str, str]) -> list[check.Hit]:
        package = self.package.but({rel: text.encode() for rel, text in texts.items()})
        return check.World(package, self.world.folded).hits()

    def test_the_mod_is_clean(self):
        self.assertEqual(check.judge(self.hits, check.allowed(self.package)) + check.call_problems(self.package), [])

    def test_planted_writers(self):
        hits = self.planted({rel: text for rel, (text, _names) in OPEN.items()} | CLOSED)
        found = {hit.name for hit in hits if "zz_" in hit.file}
        self.assertEqual(found, {name for _text, names in OPEN.values() for name in names})
        problems = check.judge(hits, check.WHITELIST)
        for name in found:
            self.assertTrue(any(f" {name} changes" in line for line in problems), name)
        way = next(hit.way for hit in hits if hit.name == "zz_planted.2")
        self.assertEqual(way, ("zz_event", "zz_planted.1", "zz_planted.2"))
        reopened = {hit.what for hit in hits if hit.way == ("zz_returns", check.RETURN)}
        self.assertEqual(reopened, {"DHGE_v470_mefo_resolved", "DHGE_ger_fc_crunch_fired"})
        rel = "common/decisions/zz_flags.txt"
        calls = check.call_problems(self.package.but({rel: OPEN[rel][0].encode()}))
        self.assertTrue(any("zz_returns calls" in line for line in calls), calls)

    def test_one_more_write_in_a_listed_place(self):
        """The monthly hook may write; a second change hidden in the same hook must still be seen."""
        rel = "common/on_actions/DHGE_v3_core_on_actions.txt"
        text = self.package.read(rel).decode("utf-8-sig")
        first = "add_to_variable = { DHGE_ger_mefo_debt = 1 }"
        self.assertEqual(text.count(first), 1)
        folded = {name: nodes for name, nodes in self.world.folded.items() if name != rel}
        package = self.package.but({rel: text.replace(first, f"{first} {WRITE}").encode()})
        problems = check.judge(check.World(package, folded).hits(), check.allowed(package))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("3 times, listed are 2", problems[0])

    def test_an_entry_that_is_gone_fails(self):
        gone = [hit for hit in self.hits if hit.name != "DHGE_v470_econ.1"]
        self.assertEqual(check.judge(gone, check.allowed(self.package)),
                         ["whitelist: DHGE_v470_econ.1 no longer changes DHGE_mefo_debt"])

    def test_only_the_handover_may_give_germany_an_old_tree(self):
        """Once the effect exists its entry must be met: one load of the listed tree, reached from somewhere."""
        name, tree = "DHGE_s38_handover_republic_effect", "DHGE_GER_weimar_republic"
        rel, start = "common/scripted_effects/DHGE_s38_zz_handover.txt", "common/decisions/zz_handover.txt"
        entries = check.WHITELIST | {(name, tree): check.HANDOVER[name, tree]}
        load = f"load_focus_tree = {{ tree = {tree} keep_completed = yes }}"
        other = "load_focus_tree = GER_fascist"
        begins = f"DHGE_zz_cat = {{ zz_hands_over = {{ complete_effect = {{ {name} = yes }} }} }}"
        for body, click, wrong in ((load, begins, None), (f"{load} {load}", begins, "2 times, listed are 1"),
                                   (f"{load} {other}", begins, f"{name} changes GER_fascist"),
                                   (load, "", f"{name} no longer changes {tree}")):
            with self.subTest(body=body, click=click):
                package = Package({rel: f"{name} = {{ {body} }}".encode(), start: click.encode(), **{
                    path: self.package.read(path) for path in (EFFECTS, LEDGER)}})
                self.assertIn((name, tree), check.allowed(package))
                hits = [h for h in check.World(package).hits() if h.name == name]
                problems = check.judge(hits, {(name, tree): entries[name, tree]})
                self.assertEqual(len(problems), int(wrong is not None), problems)
                self.assertIn(wrong or "", "".join(problems))
        self.assertNotIn((name, tree), check.allowed(Package({EFFECTS: self.package.read(EFFECTS)})))


class TestCalls(unittest.TestCase):
    """Small packages, so the callers listed for mod/ are taken out."""

    def setUp(self):
        patch = mock.patch.object(check, "RETURN_CALLERS", {})
        patch.start()
        self.addCleanup(patch.stop)

    def problems(self, body: str, rel: str = "events/zz.txt") -> list[str]:
        text = f"country_event = {{ id = zz.1 option = {{ {body} }} }}"
        return check.call_problems(Package({rel: text.encode()}))

    def test_a_listed_call_passes(self):
        self.assertEqual(self.problems(call("-8", "2")), [])

    def test_wrong_calls_are_named(self):
        self.assertIn("does not belong", self.problems(call("-9", "2"))[0])
        self.assertIn("does not belong", self.problems(call("-8", "99"))[0])
        self.assertIn("without", self.problems("DHGE_s38_debt_effect = yes")[0])
        self.assertIn("without", self.problems("set_temp_variable = { DHGE_s38_debt_change = -8 } DHGE_s38_debt_effect = yes")[0])

    def test_numbers_of_the_table_need_no_entry_yet(self):
        ours = "events/DHGE_s38_ger_zz.txt"
        self.assertEqual(self.problems(call("-3", "62"), ours), [])
        self.assertEqual(self.problems(call("-3", "62") + " " + call("-3", "62"), ours), [])
        for body, rel in ((call("-3", "62") + " " + call("-2", "62"), ours), (call("-9", "62"), ours), (call("0", "62"), ours),
                          (call("-3", "65"), ours), (call("-3", "62"), "events/zz.txt"), (call("-8", "30"), ours)):
            with self.subTest(body, rel=rel):
                self.assertIn("does not belong", "".join(self.problems(body, rel)))

    def test_no_number_stands_twice(self):
        blocks = [n for block in check.TABLE_BLOCKS.values() for n in block]
        self.assertEqual(sorted(blocks), list(range(22, 65)))
        self.assertLessEqual(set(check.TABLE_REASONS), set(blocks))
        self.assertFalse(set(check.REASONS) & set(blocks))

    def test_only_the_startup_sets_the_start_value(self):
        self.assertIn("may call", self.problems("DHGE_s38_debt_init_effect = yes")[0])
        self.assertEqual(self.problems("DHGE_s38_debt_init_effect = yes", check.INIT_CALLER), [])

    def test_whoever_opens_the_old_system_is_listed(self):
        body = "if = { limit = { has_war = no } DHGE_s38_debt_return_effect = yes }"
        self.assertEqual(self.problems(body), ["events/zz.txt:zz.1 calls DHGE_s38_debt_return_effect and is not listed"])
        with mock.patch.object(check, "RETURN_CALLERS", {"events/zz.txt:zz.1": "the coup failed"}):
            self.assertEqual(self.problems(body), [])
            self.assertEqual(self.problems("add_stability = 0.1"),
                             ["listed caller events/zz.txt:zz.1 no longer calls DHGE_s38_debt_return_effect"])
        definition = Package({EFFECTS: (check.MOD / EFFECTS).read_bytes()})
        self.assertEqual(check.call_problems(definition), [])

    def test_reasons_match_the_comment_in_the_effect_file(self):
        text = (check.MOD / EFFECTS).read_text(encoding="utf-8")
        table = text[text.index("# Reasons"):text.index("DHGE_s38_debt_effect = {")]
        written = {int(n): float(change) for n, change in re.findall(r"(?:#|\t)(\d+) [a-zA-Z][^\t\n]*?\(([+-]\d+)\)", table)}
        known = {n: float(changes[0]) for n, (_what, changes) in (check.REASONS | check.TABLE_REASONS).items()}
        self.assertEqual(written, {n: known.get(n) for n in written})
        self.assertLessEqual(check.REASONS.keys(), written.keys(), "the table there may leave out the numbers from 22 on")


if __name__ == "__main__":
    unittest.main()
