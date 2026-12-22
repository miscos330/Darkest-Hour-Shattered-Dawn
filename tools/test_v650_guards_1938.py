"""Guards that keep old content out of a 1938.9.28 start.

GUARDS lists every guarded object: file, how to find it, and the guard. Three things are checked:
the guard is written in the object, a 1938 start really loses (or changes) the object, and the 1933,
1946 and 1950 starts read exactly what v6.4.0 had. The last part needs work/start_gate/base_v640 and
is skipped without it.
"""

from __future__ import annotations

import re
import unittest
from functools import lru_cache
from pathlib import Path

from tools.dhge_start_gate import Definitions, Fold, braces
from tools.pdx_parser import Node, parse_text

REPO = Path(__file__).resolve().parent.parent
MOD = REPO / "mod"
BASE = REPO / "work/start_gate/base_v640"

S33, S38, S46, S50 = (1933, 1, 1), (1938, 9, 28), (1946, 1, 1), (1950, 1, 1)
OLD_STARTS = (S33, S46, S50)
STARTS = {
    "DHGE_start_1933": lambda s: s < (1936, 1, 2),
    "DHGE_start_1938": lambda s: (1938, 9, 1) < s < (1939, 1, 1),
    "DHGE_start_1946": lambda s: (1945, 12, 31) < s < (1949, 1, 1),
    "DHGE_start_1950": lambda s: s > (1949, 12, 31),
}
TRIGGERS = "common/scripted_triggers/"

OA = "common/on_actions/"
DEC = "common/decisions/"
FOC = "common/national_focus/"
N38 = "NOT = { DHGE_start_1938 = yes }"
NHL = "NOT = { DHGE_s38_off_history_line = yes }"
RAW33 = "has_start_date < 1936.1.2"
PAST = "limit = { DHGE_start_1938 = yes } custom_trigger_tooltip = { tooltip = DHGE_s38_focus_past_tt always = no }"
UNSETTLED = "limit = { DHGE_s38_off_history_line = yes } custom_trigger_tooltip = { tooltip = DHGE_s38_focus_unsettled_tt always = no }"
UNSET = "unset"  # a 1938 game in which neither line has been chosen

# file, object, field that must be impossible in 1938, guard, "start" (every 1938 game) or "plot" (open on the history line)
OBJECTS = [
    (FOC + "GER_focus.txt", "DHGE_GER_v35_oster_a_1", "allow_branch", N38, "start"),
    (FOC + "GER_focus.txt", "DHGE_GER_v35_oster_b_1", "allow_branch", N38, "start"),
    (DEC + "DHGE_mil_decisions.txt", "DHGE_mil_trigger_putsch_crisis", "visible", N38, "start"),
    (DEC + "DHGE_rt_decisions.txt", "DHGE_rt_GER_mil_start", "visible", N38, "start"),
    ("events/DHGE_mil_events.txt", "DHGE_mil.1", "trigger", N38, "start"),
    ("events/DHGE_mil_events.txt", "DHGE_mil.2", "trigger", N38, "start"),
    ("events/DHGE_v350_ger_events.txt", "DHGE_v350_ger.1", "trigger", N38, "start"),
    ("events/DHGE_v350_ger_events.txt", "DHGE_v350_ger.2", "trigger", N38, "start"),
    ("events/DHGE_v350_ger_events.txt", "DHGE_v350_ger.3", "trigger", N38, "start"),
    ("events/DHGE_v350_ger_events.txt", "DHGE_v350_ger.4", "trigger", N38, "start"),
    (DEC + "DHGE_v3_core_decisions.txt", "DHGE_ger_emergency_bond_redemption", "visible", NHL, "plot"),
    (DEC + "DHGE_v470_economy_decisions.txt", "DHGE_v470_mefo_gold_aus_dec", "visible", NHL, "plot"),
    (DEC + "DHGE_v470_economy_decisions.txt", "DHGE_v470_mefo_gold_cze_dec", "visible", NHL, "plot"),
    (DEC + "DHGE_v470_economy_decisions.txt", "DHGE_v470_mefo_gold_pol_dec", "visible", NHL, "plot"),
    (DEC + "DHGE_v470_economy_decisions.txt", "DHGE_v470_mefo_gold_fra_dec", "visible", NHL, "plot"),
    (DEC + "categories/DHGE_bop_categories.txt", "DHGE_bop_GER_cat", "visible", NHL, "plot"),
    (DEC + "categories/DHGE_v3_core_categories.txt", "DHGE_v3_core_ger_fiscal_cat", "visible", NHL, "plot"),
    ("events/DNZ_events.txt", "DNZ_Politics.22", "trigger", "has_start_date < 1933.5.28", "start"),
    ("events/LIT_events.txt", "LIT_Flavour.0", "trigger", "has_start_date < 1933.6.22", "start"),
    ("events/CHI_events.txt", "CHI_War_Buffs_Increase.0", "trigger", "has_start_date < 1935.1.1", "start"),
    ("events/_Flavor_Commonwealth_events.txt", "flavor_ENG.1", "trigger", "has_start_date < 1936.7.25", "start"),
    ("events/_Flavor_Commonwealth_events.txt", "flavor_CAN.1", "trigger", "has_start_date < 1936.7.25", "start"),
    ("events/DHGE_china_detail_events.txt", "DHGE_chi_detail.3", "trigger", N38, "start"),
    ("events/DHGE_china_detail_events.txt", "DHGE_chi_detail.5", "trigger", N38, "start"),
    ("events/DHGE_china_detail_events.txt", "DHGE_chi_detail.7", "trigger", N38, "start"),
    ("events/Sino_Japanese_Conflict_events.txt", "JAP_CHI_Mongolian_Confederation.1", "trigger", "has_start_date < 1935.12.10", "start"),
    ("events/Sino_Japanese_Conflict_events.txt", "JAP_CHI_Mongolian_Confederation.3", "trigger", "has_start_date < 1935.6.10", "start"),
    (DEC + "DHGE_v20_crises_decisions.txt", "DHGE_act1_crisis_5_munich_dec", "visible", N38, "start"),
    (DEC + "DHGE_v320_cabinet_puppets_decisions.txt", "DHGE_v320_conf_munich", "visible", N38, "start"),
    (DEC + "DHGE_v380_regional_if_decisions.txt", "DHGE_v380_reg_dec_munich_stand", "visible", N38, "start"),
    (DEC + "categories/DHGE_v20_dilemmas_categories.txt", "DHGE_v20_dilemmas_cat", "visible", N38, "start"),
    (DEC + "DHGE_v360_four_majors_decisions.txt", "DHGE_v360_dec_fra_feb6_crisis", "visible", N38, "start"),
    (DEC + "DHGE_cze_decisions.txt", "DHGE_CZE_mission_sudeten_agitation", "activation", NHL, "plot"),
    (DEC + "categories/00_political_decision_categories.txt", "ITA_Stresa_Front_category", "visible", N38, "start"),
    (DEC + "categories/01_economic_decision_categories.txt", "ENG_Getting_Out_of_the_Slump", "visible", N38, "start"),
    (DEC + "categories/01_economic_decision_categories.txt", "FRA_Plan_Marquet_category", "visible", N38, "start"),
    (DEC + "categories/01_economic_decision_categories.txt", "SOV_Second_Five_Year_Plan_category", "visible", N38, "start"),
    (DEC + "categories/DHGE_hist_decisions_cat.txt", "DHGE_hist_condor_cat", "visible", N38, "start"),
    (DEC + "SOV_decisions.txt", "SOV_Second_Five_Year_Plan_decision", "activation", N38, "start"),
    (DEC + "FRA_decisions.txt", "FRA_Le_Front_Populaire", "activation", N38, "start"),
    (DEC + "GER_decisions.txt", "GER_Demand_Sudetenland", "visible", N38, "start"),
    (DEC + "ENG_decisions.txt", "ENG_Set_Up_the_Unemployed_Assistance_Board", "visible", N38, "start"),
    (DEC + "ENG_decisions.txt", "ENG_Relief_to_the_Special_Areas", "visible", N38, "start"),
    (DEC + "ENG_decisions.txt", "ENG_Finance_the_Growing_Motor_Industry", "visible", N38, "start"),
    (DEC + "ENG_decisions.txt", "ENG_Loans_to_the_North-Eastern_Shipyards", "visible", N38, "start"),
    (DEC + "ENG_decisions.txt", "ENG_Keep_the_Glaswegian_Shipyards_Open", "visible", N38, "start"),
    (DEC + "DHGE_eng_v12_decisions.txt", "DHGE_ENG_dec_leith_ross_fabi_credit", "visible", N38, "start"),
    (DEC + "DHGE_fra_v12_decisions.txt", "DHGE_FRA_dec_herriot_cabinet_mediation", "visible", N38, "start"),
    (DEC + "DHGE_sov_decisions.txt", "DHGE_SOV_op_z_air_convoy", "visible", N38, "start"),
    (DEC + "DHGE_sov_decisions.txt", "DHGE_SOV_khasan_far_east_alert", "visible", N38, "start"),
    (DEC + "DHGE_sov_decisions.txt", "DHGE_SOV_op_x_spanish_gold_audit", "visible", N38, "start"),
    (DEC + "DHGE_hist_decisions.txt", "DHGE_hist_condor_air_tactics", "visible", N38, "start"),
    (DEC + "DHGE_hist_decisions.txt", "DHGE_hist_condor_armor_test", "visible", N38, "start"),
    (DEC + "DHGE_hist_decisions.txt", "DHGE_hist_condor_88_flak", "visible", N38, "start"),
    (DEC + "DHGE_fin_decisions.txt", "DHGE_fin_trigger_succession_crisis", "visible", N38, "start"),
    (DEC + "DHGE_china_decisions.txt", "DHGE_CHI_lever_coup_guizhou_sichuan", "visible", N38, "start"),
    (DEC + "DHGE_china_decisions.txt", "DHGE_CHI_lever_coup_liangguang_yuhanmou", "visible", N38, "start"),
    (DEC + "categories/DHGE_prc_civilwar_cat.txt", "DHGE_prc_six_soviets_cat", "visible", N38, "start"),
    (FOC + "DHGE_hist_focus.txt", "DHGE_hist_aeg_electrification", "available", PAST, "start"),
    (FOC + "DHGE_hist_focus.txt", "DHGE_hist_schacht_mefo_orthodoxy", "available", PAST, "start"),
    (FOC + "DHGE_hist_focus.txt", "DHGE_hist_goring_four_year_command", "available", PAST, "start"),
    (FOC + "DHGE_hist_focus.txt", "DHGE_hist_reichsbank_clearing_audit", "available", PAST, "start"),
    (FOC + "DHGE_hist_focus.txt", "DHGE_hist_neutral_trade_agreements", "available", UNSETTLED, "plot"),
    (FOC + "DHGE_hist_focus.txt", "DHGE_hist_continental_grossraum", "available", UNSETTLED, "plot"),
    ("events/DHGE_hist_events.txt", "DHGE_hist.20", "trigger", NHL, "plot"),
    ("events/DHGE_hist_events.txt", "DHGE_hist.23", "trigger", NHL, "plot"),
    ("events/DHGE_wei_events.txt", "DHGE_wei.2", "trigger", N38, "start"),
    ("events/DHGE_red_events.txt", "DHGE_red.2", "trigger", N38, "start"),
]
# Monthly hooks and effects: file, text only the guarded part contains, guard, "start" or "plot"
PULSES = [
    (OA + "DHGE_v220_colonial_on_actions.txt", "DHGE_col.1", N38, "start"),
    ("common/scripted_effects/DHGE_v520_skirmishes_effects.txt", "DHGE_v520_zaolzie_fired", NHL, "plot"),
    ("common/scripted_effects/DHGE_crisis_engine.txt", "DHGE_crisis_start_5_munich_effect", N38, "start"),
    (OA + "DHGE_v260_flavor_on_actions.txt", "DHGE_v260_flv_26_munich_radio_broadcast", NHL, "plot"),
]
# file, text that only the guarded part of on_startup contains, guard, copies of the guard, copies of the text
STARTUP = [
    (OA + "DHGE_act2_on_actions.txt", "DHGE_act2.10", RAW33, 2, 1),
    (OA + "DHGE_act2_on_actions.txt", "DHGE_act2.11", RAW33, 2, 1),
    (OA + "DHGE_v300_yalta_on_actions.txt", "DHGE_act2_yalta.1", RAW33, 2, 3),
    (OA + "DHGE_v300_yalta_on_actions.txt", "DHGE_act2_yalta.2", RAW33, 2, 3),
    (OA + "DHGE_v270_preset_on_actions.txt", "DHGE_act2.10", N38, 2, 1),
    (OA + "DHGE_v270_preset_on_actions.txt", "DHGE_act2.11", N38, 2, 1),
    (OA + "DH_on_startup.txt", "FIN_1932_Bunkers", RAW33, 1, 1),
    (OA + "DHGE_china_on_actions.txt", "DHGE_chi.20", N38, 1, 1),
    (OA + "DHGE_med_world_on_actions.txt", "DHGE_ita.20", N38, 1, 1),
    (OA + "DHGE_sov_on_actions.txt", "DHGE_sov.20", N38, 1, 1),
    (OA + "DHGE_west_on_actions.txt", "DHGE_fra.20", N38, 2, 1),
    (OA + "DHGE_west_on_actions.txt", "DHGE_eng.20", N38, 2, 1),
    (OA + "DHGE_naj_on_actions.txt", "DHGE_naj.2", RAW33, 2, 1),
    (OA + "DHGE_naj_on_actions.txt", "DHGE_naj.1", RAW33, 2, 1),
    (OA + "DHGE_china_detail_on_actions.txt", "DHGE_CHI_pre_fabi_silver_chaos", N38, 1, 1),
    (OA + "DHGE_sino_jap_on_actions.txt", "DHGE_CHI_warlord_disobedience", N38, 2, 1),
    (OA + "DHGE_sino_jap_on_actions.txt", "DHGE_CHI_agrarian_backwardness_2", N38, 2, 1),
    (OA + "DHGE_v250_subideo_on_actions.txt", "market_liberalism", RAW33, 57, 3),
    (OA + "DHGE_v250_subideo_on_actions.txt", "leninism_orthodox", RAW33, 57, 1),
]
CHANGED_ONLY = [
    "events/CZE_events.txt",
    "events/GER_events.txt",
    FOC + "DHGE_cze_focus.txt",
    FOC + "DHGE_pol_focus.txt",
    DEC + "categories/DHGE_rt_categories.txt",
    OA + "DHGE_v3_core_on_actions.txt",
    "common/scripted_guis/DHGE_v630_save_notice_gui.txt",
]
FILES = sorted({x[0] for x in OBJECTS} | {x[0] for x in STARTUP} | {x[0] for x in PULSES} | set(CHANGED_ONLY))


@lru_cache(maxsize=None)
def tree(root: Path, rel: str) -> tuple[Node, ...]:
    return tuple(parse_text((root / rel).read_bytes().decode("utf-8-sig")))


@lru_cache(maxsize=None)
def definitions(root: Path) -> Definitions:
    """Scripted triggers and effects of root; the frozen copy is complete, mod/ is only laid over it."""
    return Definitions.read(*([tree(root, p.relative_to(root).as_posix())
                               for p in sorted((root / f"common/scripted_{kind}").glob("*.txt"))]
                              for kind in ("triggers", "effects")))


@lru_cache(maxsize=None)
def folder(root: Path, start, plot, today, given) -> Fold:
    flags = {} if plot is None else {"DHGE_s38_call_missed": plot is True, "DHGE_s38_call_arrived": plot is False}
    return Fold(start, definitions(root), flags, today, given)


def fold(root: Path, rel: str, start, plot=None, today=None, given=()) -> tuple:
    return folder(root, start, plot, today, tuple(given)).file(rel, tree(root, rel))


def find(nodes, name: str):
    """The block called `name`, or whose id is `name`."""
    for key, _op, value in nodes:
        if not isinstance(value, tuple):
            continue
        if key == name or ("id", "=", name) in value:
            return value
        if key not in ("completion_reward", "option", "complete_effect", "immediate"):
            hit = find([v for v in value if isinstance(v, tuple) and len(v) == 3], name)
            if hit is not None:
                return hit
    return None


def field(block, name: str):
    """Value of a trigger field; True when it is absent, i.e. always met."""
    return next((v for k, _o, v in block if k == name), True)


def closed(condition) -> bool:
    """Never met; the fold keeps a tooltip as written, also one around always = no."""
    if condition is False:
        return True
    if not isinstance(condition, tuple) or len(condition) != 3 or not isinstance(condition[2], tuple):
        return False
    key, _op, inner = condition
    return any(map(closed, inner)) if key == "AND" else key == "custom_trigger_tooltip" and ("always", "=", "no") in inner


def words(node) -> list[str]:
    if isinstance(node, tuple):
        return [w for part in node for w in words(part)]
    return [node] if isinstance(node, str) else []


def startup_words(root: Path, rel: str, start, **kw) -> list[str]:
    actions = find(fold(root, rel, start, **kw), "on_actions")
    return words(tuple(n for n in actions if n[0] == "on_startup"))


def pulse_runs(root: Path, rel: str, text: str, start, plot) -> bool:
    folded = fold(root, rel, start, plot=plot)
    body = find(folded, text)
    return bool(body) if body is not None else text in words(folded)


def source(rel: str) -> str:
    return re.sub(r"\s+", " ", (MOD / rel).read_bytes().decode("utf-8-sig"))


class TestFold(unittest.TestCase):
    """Changes that alter an old start must not fold away."""

    def same(self, old, new, start=S33):
        return Fold(start).effects(parse_text(old)) == Fold(start).effects(parse_text(new))

    def test_constant_blocks_that_do_something(self):
        true = "{ has_start_date > 1932.1.1 }"
        for old, new in (
            ("M = { cost = 1 }", f"M = {{ cost = 1 cancel_trigger = {true} }}"),
            ("M = { cost = 1 }", f"M = {{ cost = 1 activation = {true} }}"),
            ("M = { days_mission_timeout = 9 }", f"M = {{ days_mission_timeout = 9 available = {true} }}"),
            ("D = { cost = 1 }", f"D = {{ visible = {{ any_enemy_country = {true} }} cost = 1 }}"),
            ("D = { cost = 1 }", f"D = {{ visible = {{ count_triggers = {{ amount = 2 always = yes }} }} cost = 1 }}"),
            ("D = { visible = { always = no } }", "D = { visible = { all_country = { has_start_date < 1932.1.1 } } }"),
        ):
            with self.subTest(new):
                self.assertFalse(self.same(old, new))

    def test_blocks_that_really_change_nothing(self):
        true = "{ has_start_date > 1932.1.1 }"
        for name in ("visible", "available", "allowed", "trigger"):
            self.assertTrue(self.same("D = { cost = 1 }", f"D = {{ {name} = {true} cost = 1 }}"), name)

    def test_the_hour_of_the_start_counts(self):
        early = "D = { visible = { NOT = { has_start_date > 1933.1.1.5 } } }"
        self.assertTrue(self.same(early, "D = { visible = { always = no } }"))
        self.assertTrue(self.same("D = { visible = { has_start_date < 1933.1.1.13 } }", "D = { }"))

    def test_braces(self):
        self.assertEqual(braces('a = { b = "}" } # }'), (0, 0))
        self.assertEqual(braces("a = { b = { }"), (1, 0))
        self.assertEqual(braces("a = } {"), (0, -1))


class TestStartTriggers(unittest.TestCase):
    """STARTS above and the script must mean the same, or every other check here folds with the wrong answer."""

    @staticmethod
    def meaning(root, rel, name, start):
        body = next(n for n in tree(root, TRIGGERS + rel) if n.key == name).value
        return Fold(start, definitions(root)).join(body)

    def test_start_triggers(self):
        dates = [*OLD_STARTS, S38, (1936, 1, 1), (1936, 1, 2), (1938, 9, 1), (1938, 12, 31), (1939, 1, 1), (1948, 12, 31), (1949, 6, 1)]
        for name, wanted in STARTS.items():
            for start in dates:
                with self.subTest(name=name, start=start):
                    self.assertIs(self.meaning(MOD, "DHGE_scenario_triggers.txt", name, start), wanted((*start, 12)))

    def test_the_two_lines_exist_only_in_1938(self):
        for name, flag in (("DHGE_s38_plot_line", "DHGE_s38_call_missed"), ("DHGE_s38_history_line", "DHGE_s38_call_arrived")):
            for start in OLD_STARTS:
                self.assertIs(self.meaning(MOD, "DHGE_scenario_triggers.txt", name, start), False, name)
            self.assertEqual(self.meaning(MOD, "DHGE_scenario_triggers.txt", name, S38), ("has_global_flag", "=", flag))

    def test_off_the_history_line_is_the_state_until_the_call_arrives(self):
        name = "DHGE_s38_off_history_line"
        for start in OLD_STARTS:
            self.assertIs(self.meaning(MOD, "DHGE_scenario_triggers.txt", name, start), False)
        body = next(n for n in tree(MOD, TRIGGERS + "DHGE_scenario_triggers.txt") if n.key == name).value
        self.assertEqual([folder(MOD, S38, plot, None, ()).join(body) for plot in (UNSET, True, False)], [True, True, False])

    def test_act1_ends_with_the_war(self):
        flag = ("NOT", "=", (("has_global_flag", "=", "DHGE_act2_1933_events_suppressed"),))
        for start, wanted in ((S33, flag), (S38, flag), (S46, False), (S50, False)):
            self.assertEqual(self.meaning(MOD, "DHGE_act1_gate_triggers.txt", "DHGE_act1_live", start), wanted)


class TestStartupLeakCheck(unittest.TestCase):
    def test_a_guard_against_1938_is_no_guard_against_1946(self):
        from tools.check_mod import _v660_only_early_starts
        for text, wanted in (
            ("DHGE_start_1933 = yes", True),
            ("DHGE_s38_plot_line = yes", True),
            ("OR = { DHGE_start_1933 = yes DHGE_start_1938 = yes }", True),
            ("NOT = { DHGE_start_1938 = yes }", False),
            ("DHGE_start_1938 = no", False),
            ("NOT = { DHGE_s38_plot_line = yes }", False),
            ("OR = { DHGE_start_1933 = yes DHGE_start_1946 = yes }", False),
            ("DHGE_start_1950 = yes", False),
        ):
            with self.subTest(text):
                self.assertIs(_v660_only_early_starts(parse_text(text)), wanted)

    def test_the_check_reports_it(self):
        import tempfile
        from tools.check_mod import _V660Index, check_v660_startup_leak
        with tempfile.TemporaryDirectory() as tmp:
            mod = Path(tmp)
            (mod / "common/decisions/categories").mkdir(parents=True)
            (mod / "common/decisions/categories/c.txt").write_text("C = { visible = { always = yes } }\n", encoding="utf-8")
            (mod / "common/decisions/d.txt").write_text(
                "C = {\n\tBAD = { visible = { NOT = { DHGE_start_1938 = yes } date > 1936.1.1 } }\n"
                "\tGOOD = { visible = { DHGE_start_1938 = yes date > 1936.1.1 } }\n}\n", encoding="utf-8")
            hits = check_v660_startup_leak(_V660Index(mod))
        self.assertEqual([re.search(r"decision (\w+)", h)[1] for h in hits], ["BAD"])


class TestGuardsPresent(unittest.TestCase):
    def test_objects_carry_their_guard(self):
        for rel, name, where, guard, _line in OBJECTS:
            with self.subTest(name):
                text = (MOD / rel).read_bytes().decode("utf-8-sig")

                def block(nodes):
                    for n in nodes:
                        if isinstance(n.value, list):
                            if n.key == name or any(c.key == "id" and c.value == name for c in n.value):
                                return n
                            hit = block(n.value)
                            if hit:
                                return hit
                    return None

                node = block([n for n in tree(MOD, rel)])
                part = next(c for c in node.value if c.key == where)
                self.assertIn(guard, re.sub(r"\s+", " ", text[part.start:part.end]))

    def test_startup_files_carry_their_guard(self):
        for rel, _text, guard, copies, _n in STARTUP:
            with self.subTest(rel):
                self.assertEqual(source(rel).count(guard), copies)

    def test_route_table_reproduces_the_generated_files(self):
        from tools import build_v670_routes as gen
        for rel, text in gen.outputs().items():
            if rel.startswith("common/decisions"):
                self.assertEqual((MOD / rel).read_bytes(), text.encode("utf-8"), rel)

    def test_no_scripted_start_trigger_without_a_country(self):
        """In the outermost on_startup scope a trigger with several conditions fails and spoils the limits after it."""
        scope = re.compile(r"^([A-Z][A-Z0-9]{2}|(every|random|any|all)_\w+|event_target:.*|\d+)$")

        def walk(nodes, inside):
            for n in nodes:
                if not inside and re.match(r"DHGE_(start_19|s38_)", n.key or "") and n.value in ("yes", "no"):
                    bad.append(f"{rel}:{n.line}")
                if isinstance(n.value, list):
                    walk(n.value, inside or bool(scope.match(n.key or "")))

        bad: list[str] = []
        for rel in (f for f in FILES if f.startswith(OA)):
            for top in tree(MOD, rel):
                for hook in top.value:
                    if hook.key == "on_startup":
                        walk(hook.value, False)
        self.assertEqual(bad, [])


class Test1938(unittest.TestCase):
    ROOT = MOD

    def test_objects_are_closed(self):
        for rel, name, where, _guard, _line in OBJECTS:
            for plot in (True, UNSET):
                with self.subTest(name, plot=plot):
                    self.assertTrue(closed(field(find(fold(self.ROOT, rel, S38, plot=plot), name), where)))

    def test_plot_line_objects_stay_on_the_history_line(self):
        for rel, name, where, _guard, line in OBJECTS:
            if line == "plot":
                with self.subTest(name):
                    self.assertFalse(closed(field(find(fold(self.ROOT, rel, S38, plot=False), name), where)))

    def test_startup_parts_do_not_run(self):
        for rel, text, _guard, _copies, count in STARTUP:
            with self.subTest(text):
                self.assertEqual(startup_words(self.ROOT, rel, S33).count(text), count, "1933 must keep it")
                self.assertEqual(startup_words(self.ROOT, rel, S38).count(text), 0, "1938 must not run it")

    def test_monthly_parts_do_not_run(self):
        for rel, text, guard, line in PULSES:
            with self.subTest(text):
                self.assertEqual(source(rel).count(guard), 1)
                self.assertTrue(pulse_runs(self.ROOT, rel, text, S33, None))
                self.assertFalse(pulse_runs(self.ROOT, rel, text, S38, True))
                self.assertFalse(pulse_runs(self.ROOT, rel, text, S38, UNSET))
                self.assertEqual(pulse_runs(self.ROOT, rel, text, S38, False), line == "plot")

    def test_oster_children_hang_on_the_hidden_roots(self):
        focuses = find(fold(self.ROOT, FOC + "GER_focus.txt", S38), "GER_fascist")
        parents = {}
        for key, _op, body in focuses:
            if key == "focus":
                fid = field(body, "id")
                parents[fid] = [v for k, _o, v in body if k == "prerequisite"]
        for side in "ab":
            for i in range(2, 6):
                want = (("focus", "=", f"DHGE_GER_v35_oster_{side}_{i - 1}"),)
                self.assertEqual(parents[f"DHGE_GER_v35_oster_{side}_{i}"], [want])

    def test_mil_route_category_opens_only_for_a_running_attempt(self):
        cat = find(fold(self.ROOT, DEC + "categories/DHGE_rt_categories.txt", S38), "DHGE_rt_GER_mil_cat")
        self.assertIn(("has_country_flag", "=", "DHGE_rt_GER_mil_active"), field(cat, "visible")[2])

    def test_munich_and_hitler_conditions(self):
        beran = field(find(fold(self.ROOT, "events/CZE_events.txt", S38), "CZE_Politics.4"), "trigger")
        self.assertIn(("has_global_flag", "=", "Sudetenland_Ceded_to_Germany"), beran[2])
        putsch = field(find(fold(self.ROOT, "events/GER_events.txt", S38), "GER_BeerHallPutsch.2"), "trigger")
        self.assertIn("GER_Adolf_Hitler", words(putsch))

    def test_teschen_focus_opens_for_the_benes_line(self):
        for start, open_ in ((S38, True), (S33, False)):
            focus = find(fold(self.ROOT, FOC + "DHGE_cze_focus.txt", start), "DHGE_CZE_teschen_polish_rapprochement")
            self.assertEqual("DHGE_CZE_path_benes_active" in words(field(focus, "allow_branch")), open_)

    def test_polish_third_act_needs_war_off_the_history_line(self):
        for plot in (True, UNSET, False):
            tree38 = fold(self.ROOT, FOC + "DHGE_pol_focus.txt", S38, plot=plot)
            for name, where in (("DHGE_POL_a2_enter_act3_september", "available"), ("DHGE_POL_a3_september_campaign", "allow_branch")):
                with self.subTest(name=name, plot=plot):
                    self.assertEqual("1939.8.1" in words(field(find(tree38, name), where)), plot is False)

    def test_save_notice_waits_out_the_first_day(self):
        rel, name = "common/scripted_guis/DHGE_v630_save_notice_gui.txt", "DHGE_v630_save_notice_window"
        for start, today, shown in ((S38, (1938, 9, 28), False), (S38, (1938, 10, 1), True),
                                    (S33, (1933, 1, 1), False), (S33, (1933, 1, 5), True)):
            with self.subTest(start=start, today=today):
                got = field(find(fold(self.ROOT, rel, start, today=today), name), "visible")
                self.assertEqual(got is not False, shown)

    def test_berlin_shock_checks_the_balance_first(self):
        got = fold(self.ROOT, OA + "DHGE_v3_core_on_actions.txt", S38)
        change = ("add_power_balance_value", "=", (("id", "=", "DHGE_bop_GER"), ("value", "=", "0.18")))
        self.assertIn(("if", "=", (("has_power_balance", "=", (("id", "=", "DHGE_bop_GER"),)), (change,))), list(self.flat(got)))

    def flat(self, node):
        if isinstance(node, tuple):
            yield node
            for part in node:
                yield from self.flat(part)

    def test_closed_without_an_edit(self):
        """Listed as hidden in 1938 but already shut by their own start date; opening them must be noticed."""
        award = find(fold(self.ROOT, DEC + "GER_decisions.txt", S38), "GER_First_Vienna_Award")
        self.assertIs(field(award, "visible"), False)
        late_weimar = fold(self.ROOT, FOC + "DHGE_v350_ger_alt_expansion.txt", S38)
        focuses = [body for key, _op, body in late_weimar if key == "shared_focus"]
        self.assertGreater(len(focuses), 40)
        self.assertEqual([field(b, "id") for b in focuses if field(b, "available") is not False], [])

    def test_manchukuo_plan_mission_is_done_from_the_start(self):
        """DHGE_v3_man_crisis_five_year (June 1936) waits for this flag to be absent."""
        self.assertIn("DHGE_MAN_v3_five_year_done", startup_words(self.ROOT, OA + "DHGE_man_on_actions.txt", S38))
        mission = find(fold(self.ROOT, DEC + "DHGE_v3_med_decisions.txt", S38), "DHGE_v3_man_crisis_five_year")
        self.assertIn(("NOT", "=", (("has_country_flag", "=", "DHGE_MAN_v3_five_year_done"),)), field(mission, "activation")[2])


class TestTexts(unittest.TestCase):
    @staticmethod
    def texts(language):
        found = {}
        for path in sorted((MOD / "localisation" / language).glob("DHGE_s38_*.yml")):
            found |= re.findall(r'^ (\w+):\d* "(.*)"$', path.read_text(encoding="utf-8-sig"), re.M)
        return found

    def test_focus_reasons_exist_in_both_languages(self):
        for language in ("simp_chinese", "english"):
            self.assertLessEqual({"DHGE_s38_focus_past_tt", "DHGE_s38_focus_unsettled_tt"}, set(self.texts(language)), language)

    def test_the_texts_name_what_keeps_its_1933_state(self):
        for language, spain, japan in (("simp_chinese", "西班牙和欧洲以外的版图仍是1933年的样子", "日本政府和亚洲版图仍是1933年的样子"),
                                       ("english", "Spain and the map outside Europe are still as in 1933", "Japan's government and the map of Asia are still those of 1933")):
            texts = self.texts(language)
            for key, words_ in (("DHGE_BOOKMARK_1938_DESC", spain), ("DHGE_s38_SW_BRIEF_OTHER", spain), ("DHGE_BM38_JAP_DESC", japan)):
                with self.subTest(language=language, key=key):
                    self.assertIn(words_, texts[key])

    def test_witzleben_has_one_spelling(self):
        old = [p.name for p in (MOD / "localisation/simp_chinese").rglob("*.yml") if "维茨勒本" in p.read_text(encoding="utf-8-sig")]
        self.assertEqual(old, [])


@unittest.skipUnless(BASE.is_dir(), "needs work/start_gate/base_v640")
class TestOldStartsUnchanged(unittest.TestCase):
    maxDiff = 2000
    # The balance is set for every start, so asking whether it exists changes nothing in the old ones.
    GIVEN = [("has_power_balance", "=", (("id", "=", "DHGE_bop_GER"),))]

    def test_balance_is_always_set_on_startup(self):
        hook = startup_words(MOD, OA + "DHGE_v20_on_actions.txt", S33)
        self.assertIn("DHGE_bop_GER", hook)

    def test_edited_files_keep_their_braces_and_bom(self):
        for rel in FILES:
            with self.subTest(rel):
                old, new = ((root / rel).read_bytes() for root in (BASE, MOD))
                self.assertEqual(new.startswith(b"\xef\xbb\xbf"), old.startswith(b"\xef\xbb\xbf"))
                self.assertEqual(braces(new.decode("utf-8-sig")), braces(old.decode("utf-8-sig")))

    def test_every_edited_file_reads_the_same(self):
        for rel in FILES:
            for start in OLD_STARTS:
                with self.subTest(file=rel, start=start):
                    old = fold(BASE, rel, start, given=self.GIVEN)
                    new = fold(MOD, rel, start, given=self.GIVEN)
                    if rel.endswith("GER_focus.txt"):  # the cabinet card fix swaps f1 and f2; it has its own test
                        old, new = one_card(old), one_card(new)
                    if "/national_focus/" in rel:  # layout only; test_v650_continuous_focus_box.py checks it
                        old, new = without_box(old), without_box(new)
                    if old != new:
                        self.fail(first_difference(old, new))

    def test_v640_fails_the_1938_checks(self):
        """The checks above must be able to fail: without the guards the old content is open in 1938."""
        for rel, name, where, _guard, _line in OBJECTS:
            with self.subTest(name):
                self.assertFalse(closed(field(find(fold(BASE, rel, S38, plot=True), name), where)))
        for rel, text, _guard, _copies, count in STARTUP:
            with self.subTest(text):
                self.assertEqual(startup_words(BASE, rel, S38).count(text), count)
        for rel, text, _guard, _line in PULSES:
            with self.subTest(text):
                self.assertTrue(pulse_runs(BASE, rel, text, S38, True))


def one_card(node):
    if isinstance(node, tuple):
        return tuple(one_card(part) for part in node)
    return "DHGE_fc" if node in ("DHGE_fc_f1", "DHGE_fc_f2") else node


def without_box(nodes):
    return tuple((key, op, tuple(part for part in value if part[0] != "continuous_focus_position"))
                 if key == "focus_tree" else (key, op, value) for key, op, value in nodes)


def first_difference(a, b, path="") -> str:
    if isinstance(a, tuple) and isinstance(b, tuple) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            if x != y:
                label = a[0] if len(a) == 3 and isinstance(a[0], str) else i
                return first_difference(x, y, f"{path}/{label}")
    return f"{path}: {str(a)[:300]} != {str(b)[:300]}"


if __name__ == "__main__":
    unittest.main()
