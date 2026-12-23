"""The debt interface of the 1938 start (design book 4.5): start value, closed old entries, the one writer, the return."""

from __future__ import annotations

import re
import unittest

from tools.dhge_start_gate import Fold
from tools.test_v650_guards_1938 import DEC, MOD, OA, OLD_STARTS, S38, definitions, field, find, fold, startup_words, tree, words

EFFECTS = "common/scripted_effects/DHGE_s38_debt_effects.txt"
HOOK = OA + "DHGE_v20_on_actions.txt"
PULSE = OA + "DHGE_v3_core_on_actions.txt"
DEBT = "DHGE_ger_mefo_debt"
# flag set by the interface -> old entry it closes: file, object, field that asks for the flag to be absent
CLOSED = {
    "DHGE_v470_mefo_resolved": [
        (DEC + "DHGE_v470_economy_decisions.txt", "DHGE_v470_mefo_maturity_mission", "activation"),
        (DEC + "DHGE_v470_economy_decisions.txt", "DHGE_v470_mefo_gold_aus_dec", "visible"),
        (DEC + "DHGE_v470_economy_decisions.txt", "DHGE_v470_mefo_gold_cze_dec", "visible"),
        (DEC + "DHGE_v470_economy_decisions.txt", "DHGE_v470_mefo_gold_pol_dec", "visible"),
        (DEC + "DHGE_v470_economy_decisions.txt", "DHGE_v470_mefo_gold_fra_dec", "visible"),
    ],
    "DHGE_v3_c_ger_1_done": [(DEC + "DHGE_v3_core_decisions.txt", "DHGE_v3_crisis_ger_fiscal_ceiling", "activation")],
}


def body(name: str) -> list:
    return next(n for n in tree(MOD, EFFECTS) if n.key == name).value


def run(name: str, start) -> tuple:
    return Fold(start, definitions(MOD)).effects(body(name))


def for_germany(nodes) -> tuple:
    """The branch that asks for Germany."""
    (_if, _op, (condition, effects)), *_rest = next(v for k, _o, v in nodes if k == "if_chain")
    if condition != ("original_tag", "=", "GER"):
        raise AssertionError(f"first branch asks for {condition}")
    return effects


def absent(flag: str) -> tuple:
    return ("NOT", "=", (("has_country_flag", "=", flag),))


class TestStartValue(unittest.TestCase):
    def test_every_start_gets_its_own_number(self):
        for start in OLD_STARTS:
            with self.subTest(start):
                got = startup_words(MOD, HOOK, start)
                self.assertNotIn("DHGE_s38_debt_init_effect", got)
                self.assertEqual(got[got.index(DEBT) + 2], "28")
        got = startup_words(MOD, HOOK, S38)
        self.assertIn("DHGE_s38_debt_init_effect", got)
        self.assertNotIn(DEBT, got)

    def test_values_and_flags(self):
        got = run("DHGE_s38_debt_init_effect", S38)
        self.assertIn(("set_variable", "=", ((DEBT, "=", "72"),)), got)
        self.assertIn(("set_variable", "=", (("DHGE_mefo_debt", "=", "0"),)), got)
        self.assertEqual({v for k, _o, v in got if k == "set_country_flag"}, {
            "DHGE_v470_mefo_resolved", "DHGE_v3_c_ger_1_done", "DHGE_ger_fc_crunch_fired", "DHGE_v320_depression_rx_picked"})

    def test_the_debt_goes_on_rising_by_one_a_month(self):
        self.assertIn(("add_to_variable", "=", ((DEBT, "=", "1"),)), list(flat(fold(MOD, PULSE, S38))))


class TestOldEntriesWaitForTheFlags(unittest.TestCase):
    def test_flags_close_what_they_are_set_for(self):
        for flag, objects in CLOSED.items():
            for rel, name, where in objects:
                with self.subTest(name):
                    # On the history line: off it, the gold decisions are shut without the flag too.
                    got = field(find(fold(MOD, rel, S38, plot=False), name), where)
                    self.assertIn(absent(flag), list(flat(got)))

    def test_crunch_event_waits_for_its_flag(self):
        self.assertIn(absent("DHGE_ger_fc_crunch_fired"), list(flat(fold(MOD, PULSE, S38))))


class TestWriter(unittest.TestCase):
    NAME = "DHGE_s38_debt_effect"

    def test_it_adds_clamps_and_logs(self):
        got = for_germany(run(self.NAME, S38))
        self.assertEqual([k for k, _o, _v in got], ["add_to_variable", "clamp_variable", "log"])
        self.assertEqual(got[0][2], ((DEBT, "=", "DHGE_s38_debt_change"),))
        self.assertEqual({k: v for k, _o, v in got[1][2]}, {"var": DEBT, "min": "0", "max": "100"})
        for part in ("DHGE_s38_debt_reason", "DHGE_s38_debt_change", DEBT, "GetDateText"):
            self.assertIn(part, got[2][2])

    def test_the_request_is_used_up(self):
        reset = [v[0] for k, _o, v in run(self.NAME, S38) if k == "set_temp_variable"]
        self.assertEqual(reset, [("DHGE_s38_debt_change", "=", "0"), ("DHGE_s38_debt_reason", "=", "0")])

    def test_other_starts_only_get_a_log_line(self):
        for start in OLD_STARTS:
            with self.subTest(start):
                got = run(self.NAME, start)
                self.assertNotIn(DEBT, words(tuple(v for k, _o, v in got if k != "log")))
                self.assertTrue(any(k == "log" and "refused" in v for k, _o, v in got))

    def test_every_reason_is_listed_once(self):
        text = (MOD / EFFECTS).read_text(encoding="utf-8")
        table = text[text.index("# Reasons"):text.index(f"{self.NAME} = {{")]
        numbers = [int(n) for n in re.findall(r"(?:#|\t)(\d+) [a-zA-Z]", table)]
        self.assertEqual(numbers, [*range(1, 22), 30, 31])


class TestReturn(unittest.TestCase):
    NAME = "DHGE_s38_debt_return_effect"

    def test_only_the_maturity_mission_and_the_crunch_come_back(self):
        got = for_germany(run(self.NAME, S38))
        self.assertEqual([v for k, _o, v in got if k == "clr_country_flag"],
                         ["DHGE_v470_mefo_resolved", "DHGE_ger_fc_crunch_fired"])
        self.assertNotIn(DEBT, words(tuple(v for k, _o, v in got if k != "log")))

    def test_the_power_balance_is_the_one_from_startup(self):
        def balance(nodes):
            return next(n for n in flat(nodes) if n[:1] == ("set_power_balance",) and ("id", "=", "DHGE_bop_GER") in n[2])
        self.assertEqual(balance(run(self.NAME, S38)), balance(fold(MOD, HOOK, S38)))

    def test_nothing_happens_in_other_starts(self):
        for start in OLD_STARTS:
            self.assertEqual(run(self.NAME, start), ())


def flat(node):
    if isinstance(node, tuple):
        yield node
        for part in node:
            yield from flat(part)


if __name__ == "__main__":
    unittest.main()
