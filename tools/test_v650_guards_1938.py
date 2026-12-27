"""Guards that keep old content out of a 1938.9.28 start.

GUARDS lists every guarded object: file, how to find it, and the guard. Three things are checked:
the guard is written in the object, a 1938 start really loses (or changes) the object, and the 1933,
1946 and 1950 starts read exactly what v6.4.0 had. The last part needs work/start_gate/base_v640 and
is skipped without it.
"""

from __future__ import annotations

import re
import unittest
from collections import Counter
from functools import lru_cache
from pathlib import Path
from unittest import mock

from tools import check_start1938_debt as debt
from tools.dhge_start_gate import Definitions, Fold, Package, braces, key_of, unquote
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
# The old debt system: shut off the history line, open again when the plot was called off.
NAB = "NOT = { AND = { DHGE_s38_off_history_line = yes NOT = { DHGE_s38_plot_failed = yes } } }"
# The same, and open again when the conference table has handed over to the next tree.
NAT = ("NOT = { AND = { DHGE_s38_off_history_line = yes NOT = { DHGE_s38_plot_failed = yes } "
       "NOT = { has_country_flag = DHGE_s38_table_closed } } }")
RAW33 = "has_start_date < 1936.1.2"
PAST = "limit = { DHGE_start_1938 = yes } custom_trigger_tooltip = { tooltip = DHGE_s38_focus_past_tt always = no }"
UNSETTLED = "limit = { DHGE_s38_off_history_line = yes } custom_trigger_tooltip = { tooltip = DHGE_s38_focus_unsettled_tt always = no }"
# States of a 1938 game besides True (the plot runs) and False (the history line, always taken by an AI Germany):
# no line chosen yet; after the coup; after the plot was called off.
UNSET, COUP, ABORT = "unset", "coup", "abort"

# file, object, field that must be impossible in 1938, guard, "start" (every 1938 game), "plot" (open on the
# history line) or "debt" (open there and after an abort)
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
    (DEC + "DHGE_v3_core_decisions.txt", "DHGE_ger_emergency_bond_redemption", "visible", NAB, "debt"),
    (DEC + "DHGE_v470_economy_decisions.txt", "DHGE_v470_mefo_gold_aus_dec", "visible", NAB, "debt"),
    (DEC + "DHGE_v470_economy_decisions.txt", "DHGE_v470_mefo_gold_cze_dec", "visible", NAB, "debt"),
    (DEC + "DHGE_v470_economy_decisions.txt", "DHGE_v470_mefo_gold_pol_dec", "visible", NAB, "debt"),
    (DEC + "DHGE_v470_economy_decisions.txt", "DHGE_v470_mefo_gold_fra_dec", "visible", NAB, "debt"),
    (DEC + "categories/DHGE_bop_categories.txt", "DHGE_bop_GER_cat", "visible", NAT, "debt"),
    (DEC + "categories/DHGE_v3_core_categories.txt", "DHGE_v3_core_ger_fiscal_cat", "visible", NAB, "debt"),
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
    (DEC + "DHGE_cze_decisions.txt", "DHGE_CZE_mission_sudeten_agitation", "activation", NHL, "start"),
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
    (OA + "DHGE_china_on_actions.txt", "DHGE_chi.20", N38, 3, 1),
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
# Batch 5, 7 October 1938 to 28 February 1939. All of it follows the plot flags, so the history line keeps the old content.
WAIT = ("if = { limit = { DHGE_s38_plot_line = yes } "
        "custom_trigger_tooltip = { tooltip = DHGE_s38_focus_unsettled_tt always = no } }")
WAIT_COUP = WAIT.replace("DHGE_s38_plot_line", "DHGE_s38_coup_done")
NPL = "NOT = { DHGE_s38_plot_line = yes }"
NCO = "NOT = { DHGE_s38_coup_done = yes }"
# The pacts with Rome and Moscow: on the history line the focuses GER_Stahlpakt and GER_Soviet_Pact sign them, so the
# conferences are shut there too.
NCH = NCO + " NOT = { DHGE_s38_history_line = yes }"
NPA = "NOT = { AND = { DHGE_s38_plot_line = yes NOT = { DHGE_s38_plot_failed = yes } } }"
NTREE = "NOT = { AND = { original_tag = GER DHGE_s38_coup_done = yes has_focus_tree = DHGE_GER_sep38 } }"
SIGNED = "NOT = { AND = { DHGE_s38_plot_line = yes has_global_flag = DHGE_s38_cze_signed } }"
# When a guard shuts its object: on the whole plot line, only after the coup, or until the plot is called off
WHOLE, AFTER, UNTIL_ABORT = (True, COUP, ABORT), (COUP,), (True, COUP)
SEP38 = {("has_focus_tree", "=", "DHGE_GER_sep38"): True}
# file, object, field (None: the object is a hook, an effect or an event), what must be gone, country, guard, when, facts
BATCH5 = [
    *((FOC + "DHGE_eng_focus.txt", f"DHGE_ENG_{name}", "available", None, "ENG", WAIT, WHOLE, {}) for name in (
        "munich_peace_in_our_time", "duff_cooper_resignation", "prague_shatters_illusions",
        "churchill_grand_alliance_warning", "defend_bohemia_ultimatum", "guarantee_of_poland")),
    (FOC + "DHGE_v360_four_majors_focus.txt", "DHGE_V360_ENG_churchill36_3", "available", None, "ENG", WAIT, WHOLE, {}),
    *((FOC + "DHGE_fra_focus.txt", f"DHGE_FRA_{name}", "available", None, "FRA", WAIT, WHOLE, {}) for name in (
        "munich_dilemma_daladier", "saar_offensive_dilemma", "polish_kasprzycki_gamelin_protocol", "phoney_war_drole_de_guerre")),
    (FOC + "DHGE_sov_red_focus.txt", "DHGE_SOV_replace_litvinov_molotov", "available", None, "SOV", WAIT, WHOLE, {}),
    (FOC + "DHGE_cze_focus.txt", "DHGE_CZE_v250_hour_of_the_republic", "available", None, "CZE", WAIT, WHOLE, {}),
    (FOC + "DHGE_baltic_shared_focus.txt", "DHGE_BALTIC_1939_memel_ultimatum_crisis", "available", None, "LIT", WAIT, WHOLE, {}),
    (FOC + "DHGE_hun_focus.txt", "DHGE_HUN_first_vienna_award", "available", None, "HUN", WAIT, WHOLE, {}),
    (FOC + "DHGE_hun_focus.txt", "DHGE_HUN_carpatho_ruthenia_drive", "available", None, "HUN", WAIT, WHOLE, {}),
    (FOC + "DHGE_ita_focus.txt", "DHGE_ITA_pact_of_steel_cavallero", "available", None, "ITA", WAIT_COUP, AFTER, {}),
    (DEC + "DHGE_v20_crises_decisions.txt", "DHGE_act1_crisis_6_danzig_dec", "visible", None, "POL", NCO, AFTER, {}),
    (DEC + "DHGE_v270_conferences_decisions.txt", "DHGE_v270_dec_conf_03_pact_steel", "visible", None, "ITA", NCH, (False, COUP), {}),
    # Molotov's pact and the award of Vienna: a Germany without Hitler convenes neither.
    (DEC + "DHGE_v320_cabinet_puppets_decisions.txt", "DHGE_v320_conf_mr_pact", "visible", None, "GER", NCH, (False, COUP), {}),
    (DEC + "DHGE_v320_cabinet_puppets_decisions.txt", "DHGE_v320_conf_vienna", "visible", None, "GER", NCO, AFTER, {}),
    (DEC + "_Political_Decisions_decisions.txt", "join_anti_comintern_pact", "visible", None, "HUN", NPA, UNTIL_ABORT, {}),
    (DEC + "_Political_Decisions_decisions.txt", "anti_fascist_raids", "visible", None, "GER", NTREE, AFTER, SEP38),
    (DEC + "categories/DHGE_v401_axis_puppets_cat.txt", "DHGE_v401_axis_puppets_cat", "visible", None, "GER", NTREE, AFTER, SEP38),
    (DEC + "GER_decisions.txt", "GER_Confiscate_Mills_in_Vitkovice", "visible", None, "GER", NCO, AFTER, {}),
    ("common/ai_strategy/FRA.txt", "FRA_Germany_Bad", "enable", None, "FRA", SIGNED, WHOLE, {}),
    ("events/GER_events.txt", "GER_Flavor.4", "trigger", None, "GER", NCO, AFTER, {}),
    ("events/_Misc_Flavor_events.txt", "AtrocityEvents.12", "trigger", None, "GER", NCO, AFTER, {}),
    ("common/scripted_effects/DHGE_crisis_engine.txt", "DHGE_crisis_start_6_danzig_effect", None, "DHGE_crisis_lead_power", "POL", NCO, AFTER, {}),
    (OA + "DHGE_v270_conf_on_actions.txt", "on_monthly", None, "DHGE_v270_conf.21", "GER", NCH, (False, COUP), {}),
    (OA + "DHGE_v660d_talent_on_actions.txt", "on_monthly_CZE", None, "DHGE_v660d_tal.3", "CZE", NCO, AFTER, {}),
    (OA + "DHGE_v660d_talent_on_actions.txt", "on_capitulation", None, "DHGE_v660d_tal.4", "CZE", NCO, AFTER, {}),
    (OA + "DHGE_v3_med_on_actions.txt", "on_actions", None, "DHGE_v3_med_ev.185", "POL", NCO, AFTER, {}),
    *((OA + "DHGE_war_balance_on_actions.txt", hook, None, "set_cosmetic_tag", "AUS", NCO, AFTER, {})
      for hook in ("on_puppet", "on_release_as_puppet", "on_monthly_AUS")),
    ("events/DHGE_baltic_events.txt", "DHGE_baltic.23", None, "transfer_state", "LIT", NPL, WHOLE, {}),
]
INLAY = "common/focus_inlay_windows/DHGE_majors_inlay.txt"
CHANGED_ONLY = [
    "events/CZE_events.txt",
    "events/GER_events.txt",
    "events/DHGE_pol_events.txt",
    "common/ai_strategy_plans/GER.txt",
    FOC + "DHGE_cze_focus.txt",
    FOC + "DHGE_pol_focus.txt",
    FOC + "DHGE_chi_focus.txt",
    FOC + "DHGE_prc_focus.txt",
    FOC + "DHGE_spa_focus.txt",
    DEC + "categories/DHGE_rt_categories.txt",
    OA + "DHGE_v3_core_on_actions.txt",
    "common/scripted_guis/DHGE_v630_save_notice_gui.txt",
    "common/achievements/DHGE_v380_achievements.txt",
    "common/scripted_effects/DHGE_v500_scheduler_effects.txt",
    DEC + "categories/DHGE_v470_faction_card_cat.txt",
    INLAY,
    OA + "DHGE_startup_on_actions.txt",
    OA + "DHGE_v250_superevents_on_actions.txt",
    OA + "DHGE_v450_base_mtth_on_actions.txt",
]
FILES = sorted({x[0] for x in OBJECTS} | {x[0] for x in STARTUP} | {x[0] for x in PULSES} | {x[0] for x in BATCH5} | set(CHANGED_ONLY))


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
    return Fold(start, definitions(root), line_flags(plot), today, given)


def line_flags(plot) -> dict[str, bool]:
    """Up to the handover on day 90 or 150: the conference table is not closed."""
    return {} if plot is None else {
        "DHGE_s38_call_missed": plot in (True, COUP, ABORT), "DHGE_s38_call_arrived": plot is False,
        "DHGE_s38_coup_succeeded": plot == COUP, "DHGE_s38_plot_aborted": plot == ABORT,
        "DHGE_s38_table_closed": False}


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
                "\tGOOD = { visible = { DHGE_start_1938 = yes date > 1936.1.1 } }\n"
                "\tLATER = { available = { if = { limit = { DHGE_start_1938 = yes } date > 1940.7.31 } } }\n"
                "\tLATE = { visible = { date > 1939.6.1 if = { limit = { DHGE_start_1938 = yes } date > 1940.7.31 } } }\n"
                "\tNOT38 = { visible = { if = { limit = { NOT = { DHGE_start_1938 = yes } } date > 1940.7.31 } } }\n}\n", encoding="utf-8")
            hits = check_v660_startup_leak(_V660Index(mod))
        self.assertEqual([re.search(r"decision (\w+)", h)[1] for h in hits], ["BAD", "LATE", "NOT38"])
        self.assertIn("LATE opens in 1939", hits[1])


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
                # A checkout may carry Windows line endings.
                self.assertEqual((MOD / rel).read_bytes().replace(b"\r\n", b"\n"), text.encode("utf-8"), rel)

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
        for rel, name, where, _guard, line in OBJECTS:
            for plot in (True, UNSET, COUP) + ((ABORT,) if line != "debt" else ()) + ((False,) if line == "start" else ()):
                with self.subTest(name, plot=plot):
                    self.assertTrue(closed(field(find(fold(self.ROOT, rel, S38, plot=plot), name), where)))

    def test_plot_line_objects_stay_on_the_history_line(self):
        for rel, name, where, _guard, line in OBJECTS:
            for plot in {"start": (), "plot": (False,), "debt": (False, ABORT)}[line]:
                with self.subTest(name, plot=plot):
                    self.assertFalse(closed(field(find(fold(self.ROOT, rel, S38, plot=plot), name), where)))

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


class Country(Fold):
    """Folding for one country with some facts known: {(key, operator, value): True or False}."""

    def __init__(self, tag, start=S38, plot=UNSET, facts=None, flags=None):
        super().__init__(start, definitions(MOD), line_flags(plot) | (flags or {}))
        self.tag, self.facts, self.sender = tag, facts or {}, None

    def leaf(self, n):
        key, value = key_of(n), unquote(n.value)
        if key in ("tag", "original_tag"):
            return value == self.tag
        return self.facts.get((key, n.op, value), super().leaf(n))

    def condition(self, n):
        key = key_of(n)
        if key == "custom_trigger_tooltip":
            return self.join([c for c in n.value if c.key != "tooltip"])
        if key == "has_power_balance" and key in self.facts:
            return self.facts[key]
        scope = self.sender if n.key == "FROM" else n.key
        if re.fullmatch("[A-Z]{3}", scope or "") and scope not in ("AND", "NOT"):
            outer, self.tag = self.tag, scope
            try:
                return super().condition(n)
            finally:
                self.tag = outer
        return super().condition(n)

    def play(self, effect: str) -> None:
        """Run a scripted effect as far as flags go."""
        def run(nodes):
            for key, _op, value in nodes:
                hit = re.fullmatch(r"(set|clr)_(country|global)_flag", key or "")
                if hit and isinstance(value, str):
                    self.flags[value] = hit[1] == "set"
                    self._constant.clear()
                elif value == "yes" and key in self.defs.effects:
                    self.play(key)
                elif isinstance(value, tuple) and key != "if_chain":
                    run(value)
        # One statement at a time, so that a flag counts for the ones after it.
        for node in self.defs.effects[effect][0]:
            run(self.effects([node]))


def node_of(nodes, name: str):
    """The parsed block called `name`, or whose id is `name`."""
    for n in nodes:
        if isinstance(n.value, list):
            if n.key == name or any(c.key == "id" and c.value == name for c in n.value):
                return n
            hit = node_of(n.value, name) if n.key not in ("completion_reward", "option", "complete_effect", "immediate") else None
            if hit:
                return hit
    return None


def met(country: Country, rel: str, name: str, where: str, nodes=None):
    """Is this condition field of the object met? True, False, or what is still unknown."""
    part = next((c for c in node_of(nodes or tree(MOD, rel), name).value if c.key == where), None)
    return part is None or country.join(part.value)


def runs(country: Country, rel: str, hook: str) -> list[str]:
    """Every word of what this hook or scripted effect still does for the country."""
    return words(next((n for n in country.effects(node_of(tree(MOD, rel), hook).value)), ()))


def spaced(text: str) -> str:
    """A pattern that finds this script text whatever its line breaks."""
    return r"\s+".join(map(re.escape, text.split()))


def without_guard(rel: str, name: str, guard: str) -> tuple[str, int]:
    """The file with the guard taken out of this one object, and how often it stood there."""
    text = (MOD / rel).read_bytes().decode("utf-8-sig")
    node = node_of(tree(MOD, rel), name)
    body, found = re.subn(spaced(guard), "", text[node.start:node.end])
    return text[:node.start] + body + text[node.end:], found


class TestPlotOutcomes(unittest.TestCase):
    """Old content around the night of 28 September: what each state of the plot closes and opens."""

    ALL = (UNSET, False, True, COUP, ABORT)
    CARD = DEC + "categories/DHGE_v470_faction_card_cat.txt"
    CARD_TICK = ("common/scripted_effects/DHGE_v500_scheduler_effects.txt", "DHGE_v500_slot2_faction_card_effect")
    STREET = {f"Political.{n}" for n in (10, 11, 13, 14)}

    def test_setup_wizard_leaves_the_first_morning_to_the_plot(self):
        for rel, opens in ((OA + "DHGE_v250_superevents_on_actions.txt", "DHGE_startup_wizard_open"),
                           (OA + "DHGE_startup_on_actions.txt", "DHGE_startup.1")):
            for start in (*OLD_STARTS, S38):
                for tag in ("GER", "FRA"):
                    for ai in (False, True):
                        with self.subTest(rel, start=start, tag=tag, ai=ai):
                            facts = {("is_ai", "=", "no"): not ai, ("is_ai", "=", "yes"): ai}
                            left = runs(Country(tag, start, facts=facts), rel, "on_startup")
                            self.assertEqual(opens in left, not ai and not (tag == "GER" and start == S38))
                            self.assertEqual("DHGE_se_gallery_idx" in left, not ai, "the hub gallery needs its first page")

    def test_inner_council_goes_with_the_party_state(self):
        facts = {("exists", "=", "yes"): True, ("dhge_act1_live", "=", "yes"): True}
        flags = {"DH_Country_Optimised": False, "DHGE_v470_fc_initialized": True}
        for plot in self.ALL:
            for tag in ("GER", "ITA"):
                with self.subTest(plot=plot, tag=tag):
                    country = Country(tag, plot=plot, facts=facts, flags=flags)
                    kept = not (tag == "GER" and plot == COUP)
                    self.assertIs(met(country, self.CARD, "DHGE_v470_faction_council_cat", "visible"), kept)
                    self.assertEqual("DHGE_v470_fc_monthly_tick_effect" in runs(country, *self.CARD_TICK), kept)

    def test_no_fascist_street_movement_against_the_plotters(self):
        for plot in self.ALL:
            for tag in ("GER", "ROM"):
                with self.subTest(plot=plot, tag=tag):
                    left = set(runs(Country(tag, plot=plot), OA + "DHGE_v450_base_mtth_on_actions.txt", "on_monthly"))
                    self.assertEqual(self.STREET & left, set() if tag == "GER" and plot == COUP else self.STREET)
                    self.assertIn("Political.8", left)

    def test_achievement(self):
        focus = ("has_completed_focus", "=", "DHGE_GER_v35_oster_a_1")
        for start in (*OLD_STARTS, S38):
            for plot in self.ALL:
                for done in (False, True):
                    with self.subTest(start=start, plot=plot, focus=done):
                        country = Country("GER", start, plot, {focus: done})
                        got = met(country, "common/achievements/DHGE_v380_achievements.txt", "DHGE_nat_21_oster_conspiracy", "happened")
                        self.assertIs(got, done or (start == S38 and plot == COUP))

    def test_anti_comintern_pact_waits_for_the_outcome(self):
        flags = {"Anti_Comintern_Pact": True}
        for plot, open_ in ((UNSET, True), (False, True), (True, False), (COUP, False), (ABORT, True)):
            with self.subTest(plot):
                got = met(Country("SPR", plot=plot, flags=flags), DEC + "GER_decisions.txt", "GER_Join_Anti_Komintern_Pact", "visible")
                self.assertEqual(got is not False, open_)

    def test_the_history_of_1939_is_shut_on_the_plot_line(self):
        """The ultimatum to Prague, and the two focuses of Prague and Warsaw that carry out Munich without Berlin."""
        for plot in self.ALL:
            for tag, rel, name, where in (
                ("GER", DEC + "GER_decisions.txt", "GER_End_of_Czechoslovakia", "visible"),
                ("CZE", FOC + "DHGE_cze_focus.txt", "DHGE_CZE_munich_hour_of_reckoning", "available"),
                ("POL", FOC + "DHGE_pol_focus.txt", "DHGE_POL_a2_zaolzie_munich_choice", "available"),
            ):
                with self.subTest(name, plot=plot):
                    self.assertEqual(met(Country(tag, plot=plot), rel, name, where) is not False, plot in (UNSET, False))

    def test_an_abort_gives_the_old_debt_system_back(self):
        flags = {"DHGE_v470_mefo_resolved": True, "DHGE_ger_fc_crunch_fired": True}
        berlin = Country("GER", plot=True, flags=flags)
        doors = [(rel, name, where) for rel, name, where, _guard, line in OBJECTS if line == "debt"]
        doors.append((DEC + "DHGE_v470_economy_decisions.txt", "DHGE_v470_mefo_maturity_mission", "activation"))

        def shut():
            return [name for rel, name, where in doors if met(berlin, rel, name, where) is False]

        self.assertEqual(shut(), [name for _rel, name, _where in doors])
        berlin.play("DHGE_s38_abort_effect")
        self.assertEqual(shut(), [])

    def test_guards_change_nothing_while_no_flag_is_set(self):
        """Until the first window is answered a 1938 game must read the scripts as if these guards were not there."""
        coup = "NOT = { AND = { original_tag = GER DHGE_s38_coup_done = yes } }"
        wait = ("if = { limit = { DHGE_s38_plot_line = yes } "
                "custom_trigger_tooltip = { tooltip = DHGE_s38_focus_unsettled_tt always = no } }")
        for rel, guard, copies, before in (
            (self.CARD, coup, 1, ""),
            (self.CARD_TICK[0], coup, 1, ""),
            (OA + "DHGE_v450_base_mtth_on_actions.txt", coup, 4, ""),
            (DEC + "GER_decisions.txt", "NOT = { AND = { DHGE_s38_plot_line = yes NOT = { DHGE_s38_plot_failed = yes } } }", 1, ""),
            (DEC + "GER_decisions.txt", "NOT = { DHGE_s38_plot_line = yes }", 1, ""),
            (FOC + "DHGE_cze_focus.txt", wait, 2, ""),
            (FOC + "DHGE_pol_focus.txt", f"available = {{ {wait} }}", 1, ""),
            (DEC + "DHGE_v470_economy_decisions.txt", NAB, 4, NHL),
            (DEC + "DHGE_v3_core_decisions.txt", NAB, 1, NHL),
            (DEC + "categories/DHGE_v3_core_categories.txt", NAB, 1, NHL),
            (DEC + "categories/DHGE_bop_categories.txt", NAT, 1, NHL),
        ):
            with self.subTest(rel, guard=guard):
                without, found = re.subn(spaced(guard), before, (MOD / rel).read_bytes().decode("utf-8-sig"))
                self.assertEqual(found, copies)
                unset = folder(MOD, S38, UNSET, None, ())
                self.assertEqual(unset.file(rel, tree(MOD, rel)), unset.file(rel, tuple(parse_text(without))))

    def test_regime_icon_follows_the_tree(self):
        inlay = node_of(tree(MOD, INLAY), "DHGE_ger_cabinet_inlay_window")
        icons = node_of(inlay.value, "ger_regime_icon").value

        def shown(name):
            for icon in icons:
                known = {("has_focus_tree", "=", c.value): c.value == name for c in icon.value if isinstance(icon.value, list)}
                if icon.value == "yes" or Country("GER", facts=known).join(icon.value) is True:
                    return icon.key

        self.assertEqual({name: shown(name) for name in ("GER_fascist", "DHGE_GER_military_empire", "DHGE_GER_sep38")},
                         {"GER_fascist": "GFX_DHGE_bop_GER_chancellery", "DHGE_GER_military_empire": "GFX_idea_DHGE_idea_imperial_03",
                          "DHGE_GER_sep38": "GFX_idea_DHGE_idea_vanguard_05"})
        self.assertIn('"GFX_idea_DHGE_idea_vanguard_05"', source("interface/DHGE_ideas_and_bop.gfx"))


class TestBatch5(unittest.TestCase):
    """Old content of October 1938 to February 1939 that a Germany after the coup would still meet."""

    ALL = (UNSET, False, True, COUP, ABORT)

    @staticmethod
    def shut(row, plot, nodes=None, facts=None, tag=None, signed=True) -> bool:
        rel, name, where, gone, owner, _guard, _when, known = row
        country = Country(tag or owner, plot=plot, facts=known if facts is None else facts, flags={"DHGE_s38_cze_signed": signed})
        country.sender = "GER"
        if where:
            return met(country, rel, name, where, nodes) is False
        return gone not in words(tuple(country.effects(node_of(nodes or tree(MOD, rel), name).value)))

    def test_shut_and_open(self):
        for row in BATCH5:
            for plot in self.ALL:
                with self.subTest(row[1], plot=plot):
                    self.assertEqual(self.shut(row, plot), plot in row[6])

    def test_without_its_guard_every_object_is_open(self):
        """So the test above fails as soon as one guard is lost."""
        for row in BATCH5:
            text, found = without_guard(row[0], row[1], row[5])
            nodes = tuple(parse_text(text))
            with self.subTest(row[1]):
                self.assertEqual(found, 1)
                self.assertEqual([plot for plot in self.ALL if self.shut(row, plot, nodes)], [])

    def test_no_flag_means_no_change(self):
        """Before a line is chosen: with the guards of a file taken out, a 1938 game reads the same."""
        for rel in sorted({row[0] for row in BATCH5}):
            text = (MOD / rel).read_bytes().decode("utf-8-sig")
            for guard in {row[5] for row in BATCH5 if row[0] == rel}:
                text = re.sub(spaced(guard), "", text)
            unset = folder(MOD, S38, UNSET, None, ())
            with self.subTest(rel):
                self.assertEqual(self.no_empty(unset.file(rel, tree(MOD, rel))), self.no_empty(unset.file(rel, tuple(parse_text(text)))))

    @classmethod
    def no_empty(cls, node):
        """An `available` that held nothing but the guard."""
        return tuple(cls.no_empty(n) for n in node if n != ("available", "=", ())) if isinstance(node, tuple) else node

    def test_the_two_german_panels_come_back_with_the_next_tree(self):
        for row in (r for r in BATCH5 if r[5] == NTREE):
            for tag, tree_, shut in (("GER", "DHGE_GER_sep38", True), ("GER", "DHGE_GER_military_empire", False), ("HUN", "DHGE_GER_sep38", False)):
                with self.subTest(row[1], tag=tag, tree=tree_):
                    facts = {("has_focus_tree", "=", "DHGE_GER_sep38"): tree_ == "DHGE_GER_sep38"}
                    self.assertEqual(self.shut(row, COUP, facts=facts, tag=tag), shut)

    def test_france_still_arms_against_land_taken_by_force(self):
        row = next(r for r in BATCH5 if r[5] == SIGNED)
        self.assertEqual([self.shut(row, plot, signed=False) for plot in self.ALL], [False] * 5)

    def test_every_road_to_the_danzig_crisis_passes_the_guarded_effect(self):
        others = [p.name for d in ("events", "common") for p in sorted((MOD / d).rglob("*.txt"))
                  if re.search(r"set_variable\s*=\s*\{\s*global\.DHGE_crisis_active_id\s*=\s*6\b", p.read_text(encoding="utf-8-sig"))]
        self.assertEqual(others, ["DHGE_crisis_engine.txt"])


class TestBalanceIsGoneAfterTheCoup(unittest.TestCase):
    def test_nothing_reachable_still_moves_it(self):
        """Follows everything that can run on the plot line after the coup, with the balance removed.

        The three events left are started only by the balance itself, near its end of the scale; it stands at 0.05 and
        lives for twenty hours.
        """
        plain = debt.Plot.condition

        def condition(self, n):
            gone = key_of(n) == "has_power_balance" and any(c.value == "DHGE_bop_GER" for c in n.value)
            return False if gone else plain(self, n)

        def changes(body, _flags):
            return Counter(key for key, _op, value in debt.walk(body)
                           if key == "add_power_balance_value" and value and "DHGE_bop_GER" in debt.words(value))

        with (mock.patch.object(debt.Plot, "condition", condition), mock.patch.object(debt, "changes", changes),
              mock.patch.dict(debt.FLAGS, {"DHGE_s38_coup_succeeded": True, "DHGE_s38_table_closed": False})):
            hits = debt.World(Package.of(MOD)).hits()
        self.assertEqual({hit.name for hit in hits}, {"DHGE_v3_core.95", "DHGE_v3_core.96", "DHGE_v3_core.101"})
        self.assertTrue(all(hit.way[0] == "common/bop/DHGE_bop_majors.txt:DHGE_bop_GER" for hit in hits), hits)

    def test_its_panel_comes_back_with_the_next_tree(self):
        reward = next(c for c in node_of(tree(MOD, DEC + "DHGE_bop_decisions.txt"), "DHGE_bop_GER_dec_audit_cabinet").value
                      if c.key == "complete_effect").value
        for plot, over in ((COUP, False), (COUP, True), (ABORT, False), (False, False)):
            with self.subTest(plot, handed_over=over):
                country = Country("GER", plot=plot, flags={"DHGE_s38_table_closed": over})
                seen = met(country, DEC + "categories/DHGE_bop_categories.txt", "DHGE_bop_GER_cat", "visible")
                self.assertIs(seen, over or plot != COUP)
                self.assertEqual("DHGE_ger_mefo_debt" in words(country.effects(reward)), plot != COUP)

    def test_the_focus_other_countries_complete_keeps_its_effect(self):
        focus = node_of(tree(MOD, FOC + "GER_focus.txt"), "GER_Secure_the_North")
        reward = next(c for c in focus.value if c.key == "completion_reward").value
        change = ("add_power_balance_value", "=", (("id", "=", "DHGE_bop_GER"), ("value", "=", "0.04")))
        for exists in (True, False):
            left = Country("GER", facts={"has_power_balance": exists}).effects(reward)
            self.assertEqual(left.count(change), int(exists))
            self.assertIn("add_timed_idea", [key for key, _op, _value in left])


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

    def test_no_text_leaves_asia_or_spain_in_1933(self):
        """True until v6.5.0. The words are those of the texts that said so."""
        for language, old, wars in (
            ("simp_chinese", ("仍是1933年的样子", "中日战争没有开始"), ("武汉", "埃布罗河")),
            ("english", ("still as in 1933", "still those of 1933", "1933 map", "has not begun"), ("Wuhan", "Ebro")),
        ):
            texts = self.texts(language)
            found = {key: words_ for key, text in texts.items() for words_ in old if words_ in text}
            self.assertEqual(found, {}, language)
            for war in wars:
                self.assertIn(war, texts["DHGE_BOOKMARK_1938_DESC"], language)

    def test_witzleben_has_one_spelling(self):
        old = [p.name for p in (MOD / "localisation/simp_chinese").rglob("*.yml") if "维茨勒本" in p.read_text(encoding="utf-8-sig")]
        self.assertEqual(old, [])


@unittest.skipUnless(BASE.is_dir(), "needs work/start_gate/base_v640")
class TestOldStartsUnchanged(unittest.TestCase):
    maxDiff = 2000
    # The balance is set for every start, so asking whether it exists changes nothing in the old ones.
    GIVEN = [("has_power_balance", "=", (("id", "=", "DHGE_bop_GER"),))]
    # Colonies that the 1933 start splits off only while their overlord holds them, which in 1933 it does.
    OWNERS_1933 = {"803": "FRA", "550": "ITA", "559": "ITA"}

    def test_the_colonies_of_1933_have_their_owner(self):
        folders = (MOD / "history/states", MOD.parent / "release_standalone/ShatteredDawn/history/states")
        for state, owner in self.OWNERS_1933.items():
            path = next(path for folder in folders for path in sorted(folder.glob(f"{state}-*.txt")))
            # Later starts stand in dated blocks below the first owner.
            self.assertEqual(re.search(r"\bowner = (\w+)", path.read_text(encoding="utf-8-sig"))[1], owner, state)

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
                given = list(self.GIVEN)
                if start == S33:
                    given += [(state, "=", (("is_owned_by", "=", owner),)) for state, owner in self.OWNERS_1933.items()]
                with self.subTest(file=rel, start=start):
                    old = fold(BASE, rel, start, given=given)
                    new = without_player_follow(fold(MOD, rel, start, given=given))
                    if rel.endswith("GER_focus.txt"):  # the cabinet card fix swaps f1 and f2; it has its own test
                        old, new = one_card(old), one_card(new)
                    if "/national_focus/" in rel:
                        # Places on the screen only; test_v650_continuous_focus_box.py and test_v662_player_feedback.py check them.
                        old, new = (without_layout(without_box(nodes)) for nodes in (old, new))
                        old, new = without_accepted(self, rel, old, new)
                    if rel.startswith("events/"):
                        old, new = plain_text(old), plain_text(new)
                    if rel in SAME_IN_OTHER_WORDS:
                        old, new = (renamed(nodes, SAME_IN_OTHER_WORDS[rel]) for nodes in (old, new))
                    if rel.endswith("DHGE_chi_focus.txt"):  # Wang fled twice in every start; test_v660_start1938_oldevents.py checks it
                        bypass = ("bypass", "=", ("OR", "=", (("has_country_flag", "=", "DHGE_CHI_wang_defected"),
                                                              ("has_country_flag", "=", "DHGE_CHI_wang_detained"))))
                        self.assertNotIn(repr(bypass), repr(old))
                        self.assertEqual(repr(new).count(repr(bypass)), 1)
                        new = without(new, bypass)
                    if rel == "events/GER_events.txt":  # what Moscow reads instead, see SAME_IN_OTHER_WORDS
                        moscow = ("desc", "=", (("text", "=", "GER_Molotov_Ribbentrop.4.d_sov"), ("trigger", "=", ("tag", "=", "SOV"))))
                        self.assertNotIn(repr(moscow), repr(old))
                        self.assertEqual(repr(new).count(repr(moscow)), 1)
                        new = without(new, moscow)
                    if rel == INLAY:  # an icon for a tree that only the 1938 plot loads
                        icon = ("GFX_idea_DHGE_idea_vanguard_05", "=", (("has_focus_tree", "=", "DHGE_GER_sep38"),))
                        self.assertNotIn(repr(icon), repr(old))
                        new = without(new, icon)
                    if rel == OA + "DH_on_startup.txt":  # the engine logs an error when the template it adds to is unlocked
                        locks = [("set_division_template_lock", "=", (("division_template", "=", "Infantry Division"), ("is_locked", "=", state)))
                                 for state in ("yes", "no")]
                        before, after = template_block(old), template_block(new)
                        self.assertFalse([n for n in before if n[0] == "set_division_template_lock"])
                        self.assertEqual([n for n in after if n[0] == "set_division_template_lock"], locks)
                        self.assertEqual([n[0] for n in after],
                                         ["set_division_template_lock", "add_units_to_division_template", "set_division_template_lock"])
                        for lock in locks:
                            self.assertEqual(repr(new).count(repr(lock)), 1)
                            new = without(new, lock)
                    if rel == DEC + "DHGE_v20_crises_decisions.txt":  # no purchase that ends too late; test_v662_crisis_time.py checks it
                        new, found = without_time_check(new)
                        self.assertEqual(found, 24)
                    for was, now in ACCEPTED_CIVIL_WARS.get(rel, ()):  # test_v662_med_crises.py and test_v662_live_fixes.py check them
                        self.assertEqual(repr(new).count(repr(now)), 1)
                        new = swapped(new, now, was)
                    if rel == "common/ai_strategy/FRA.txt":  # shut in 1946 and 1950 since v6.5; test_v650_old_start_bugs.py checks it
                        old, new = ([n for n in nodes if n[0] != "FRA_Germany_Took_Rhineland"] for nodes in (old, new))
                    if old != new:
                        self.fail(first_difference(old, new))

    def test_option_names_fall_back_to_the_old_ones(self):
        """`name = X_opt` is a line of text that calls the scripted text X, whose last entry is the old option name."""
        loc = (MOD / "common/scripted_localisation/DHGE_s38_ending.txt").read_text(encoding="utf-8")
        for option, old in (("DHGE_s38_ft_mil12_a_opt", "DHGE_mil.12.a"), ("DHGE_s38_ft_potsdam_a_opt", "DHGE_v290_ger_alt.47.a"),
                            ("DHGE_s38_ft_potsdam_b_opt", "DHGE_v290_ger_alt.47.b")):
            for language in ("simp_chinese", "english"):
                with self.subTest(option, language=language):
                    called = re.fullmatch(r"\[\w+\.(\w+)\]", TestTexts.texts(language)[option])[1]
                    block = next(n for n in parse_text(loc) if any(c.key == "name" and c.value == called for c in n.value))
                    self.assertEqual([(c.key, c.value) for c in block.value[-1].value], [("localization_key", old)])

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


def without_time_check(nodes):
    """The decisions that defuse a crisis as they were before they asked for enough days, and how many they are.

    Only the exact form is taken back: more than 30 days on the decision's own mission, and its own flag while that runs.
    """
    out, found = [], 0
    for key, op, value in nodes:
        if key.startswith("DHGE_defuse_"):
            mission = key.replace("_defuse_", "_crisis_")
            days = ("available", "=", ("custom_trigger_tooltip", "=", (
                ("tooltip", "=", "DHGE_rt_time_30_tt"), ("check_variable", "=", ((f"days_mission_timeout@{mission}", ">", "30"),)))))
            flag = ("set_country_flag", "=", f"{mission}_defused")
            late = ("remove_effect", "=", (("if_chain", "=", (("if", "=", (("has_active_mission", "=", mission), (flag,))),)),))
            if days in value and late in value:
                value = tuple(("remove_effect", "=", (flag,)) if n == late else n for n in value if n != days)
                found += 1
        elif isinstance(value, tuple) and value and all(isinstance(n, tuple) and len(n) == 3 for n in value):
            value, inner = without_time_check(value)
            found += inner
        out.append((key, op, value))
    return tuple(out), found


def one_card(node):
    if isinstance(node, tuple):
        return tuple(one_card(part) for part in node)
    return "DHGE_fc" if node in ("DHGE_fc_f1", "DHGE_fc_f2") else node


def template_block(node) -> tuple:
    """The one block that adds battalions to the British "Infantry Division"."""
    def blocks(part):
        if isinstance(part, tuple):
            if any(isinstance(n, tuple) and n[:1] == ("add_units_to_division_template",) for n in part):
                yield part
            for inner in part:
                yield from blocks(inner)
    (block,) = blocks(node)
    return block


def without(node, part):
    return tuple(without(inner, part) for inner in node if inner != part) if isinstance(node, tuple) else node


def without_player_follow(nodes):
    """Without the calls that move the player of a merged regime along, and without the clauses about them: is_ai = no."""
    if not isinstance(nodes, tuple):
        return nodes
    players = [("NOT", "=", ((who, "=", facts),)) for who, facts in (
        ("AND", (("original_tag", "=", "NRG"), ("is_ai", "=", "no"), ("is_subject", "=", "no"))),
        ("NRG", ("AND", "=", (("is_ai", "=", "no"), ("is_subject", "=", "no")))),
        ("owner", ("AND", "=", (("is_ai", "=", "no"), ("is_subject_of", "=", "JAP")))))]
    players += [(f"DHGE_collab_players_join_{which}_wjw_effect", "=", "yes") for which in ("new", "released")]
    nodes = tuple(n for n in nodes if n not in players)
    return tuple(without_player_follow(n) for n in nodes if not (
        isinstance(n, tuple) and len(n) == 3 and isinstance(n[2], tuple) and len(n[2]) == 1
        and re.fullmatch(r"DHGE_(s38|collab)_player_joins_\w+_effect", str(n[2][0][0]))))


# Values that changed on purpose: the save generation of v6.5.0, and option names that now go through a text with the old
# name as its fallback (test_option_names_fall_back_to_the_old_ones).
SAME_IN_OTHER_WORDS = {
    "common/scripted_guis/DHGE_v630_save_notice_gui.txt": {("value", "=", "3"): ("value", "=", "2")},
    "events/DHGE_mil_events.txt": {("name", "=", "DHGE_s38_ft_mil12_a_opt"): ("name", "=", "DHGE_mil.12.a")},
    # The party name of the SA government is a text key now, so that it shows in Chinese too.
    # Wrong in every start: a bystander cheered for Germany, and Moscow read Berlin's words. test_v670_start1938_history.py checks both.
    "events/GER_events.txt": {
        ("long_name", "=", "DHGE_party_GER_sa_long"): ("long_name", "=", "Sturmabteilung"),
        ("name", "=", "DHGE_party_GER_sa"): ("name", "=", "SA"),
        ("name", "=", "GER_Stahlpakt.2.B"): ("name", "=", "GER_Stahlpakt.2.A"),
        ("desc", "=", (("text", "=", "GER_Molotov_Ribbentrop.4.d"), ("trigger", "=", ("NOT", "=", (("tag", "=", "SOV"),))))):
            ("desc", "=", "GER_Molotov_Ribbentrop.4.d")},
}


def renamed(node, names):
    if not isinstance(node, tuple):
        return node
    return names.get(node, None) or tuple(renamed(part, names) for part in node)


def plain_text(node):
    """A second text for 1938 turns `desc = X` (or a title) into `desc = { text = X }` beside one that is never shown: the same in the old starts."""
    if not isinstance(node, tuple):
        return node
    if len(node) == 3 and node[0] in ("desc", "title", "name") and isinstance(node[2], tuple) and len(node[2]) == 1 and node[2][0][:2] == ("text", "="):
        return (*node[:2], node[2][0][2])
    return tuple(plain_text(part) for part in node if not (
        isinstance(part, tuple) and part[:1] in (("desc",), ("title",), ("name",)) and isinstance(part[-1], tuple) and ("trigger", "=", False) in part[-1]))


LAYOUT = ("x", "y", "relative_position_id", "offset")
FOCUS_KEYS = ("focus", "shared_focus", "joint_focus")


def is_focus(node) -> bool:
    return isinstance(node, tuple) and len(node) == 3 and node[0] in FOCUS_KEYS and isinstance(node[2], tuple)


def without_layout(node):
    """Without the place of each focus on the screen. Nothing else is dropped, and only directly inside the focus."""
    if is_focus(node):
        return (*node[:2], tuple(part for part in node[2] if part[0] not in LAYOUT))
    return tuple(without_layout(part) for part in node) if isinstance(node, tuple) else node


def needs(*names: str) -> tuple:
    return ("prerequisite", "=", tuple(("focus", "=", name) for name in names))


# Player feedback of 26 December 2026: these focuses stood far from a prerequisite, so it was dropped or replaced by a near
# one; dates hold back what would otherwise open earlier. file -> focus -> (what v6.4.0 had, what stands there now)
ACCEPTED_FOCUS_CHANGES = {
    FOC + "DHGE_hist_focus.txt": {
        "DHGE_hist_neutral_trade_agreements": (
            [needs("GER_The_Foreign_Offices_Deals", "GER_Formalize_the_Berlin_Pact")], [needs("GER_The_Foreign_Offices_Deals")]),
        "DHGE_hist_wasserfall_sam": ([needs("DHGE_hist_fw190_wurger")], []),
        "DHGE_hist_kammhuber_night_defense": (
            [needs("DHGE_hist_he177_greif", "DHGE_hist_wasserfall_sam")], [needs("DHGE_hist_fw190_wurger", "DHGE_hist_wasserfall_sam")]),
        "DHGE_hist_osttruppen_auxiliaries": (
            [needs("DHGE_hist_nebelwerfer_corps"), ("available", "=", ("has_war_with", "=", "SOV"))],
            [needs("DHGE_hist_brandenburgers"),
             ("available", "=", ("AND", "=", (("date", ">", "1939.3.24"), ("has_war_with", "=", "SOV"))))]),
        "DHGE_hist_siegfried_line_westwall": (
            [needs("DHGE_hist_stosstruppen_doctrine", "DHGE_hist_afrika_korps")], [needs("DHGE_hist_stosstruppen_doctrine")]),
        "DHGE_hist_v290_km_channel_radar_net": (
            [needs("DHGE_hist_v290_km_tactical_cas_school")], [("available", "=", ("date", ">", "1936.8.24"))]),
    },
    FOC + "DHGE_pol_focus.txt": {
        "DHGE_POL_a2_radio_broadcast_preparedness": ([needs("DHGE_POL_a2_baltic_intermarium_talks")], []),
        "DHGE_POL_v290_intm_warsaw_congress": (
            [needs("DHGE_POL_a2_baltic_intermarium_talks", "DHGE_POL_v23_intermarium_bloc")], [needs("DHGE_POL_a2_baltic_intermarium_talks")]),
        "DHGE_POL_v290_ak_underground_state": (
            [needs("DHGE_POL_a3_home_army_armia_krajowa", "DHGE_POL_a3_government_in_exile")], [needs("DHGE_POL_a3_polish_underground_state")]),
        "DHGE_POL_v290_ak_london_delegature": (
            [needs("DHGE_POL_a3_government_in_exile")], [needs("DHGE_POL_a3_polish_underground_state")]),
    },
}


def only_if(condition, *effects) -> tuple:
    return ("if_chain", "=", (("if", "=", (condition, effects)),))


def event(name: str, *days) -> tuple:
    return ("country_event", "=", (("id", "=", name), *(("days", "=", d) for d in days)))


# The live test of 27 December 2026: the crisis in Spain follows its war, and America breaks apart once.
# file -> (what v6.4.0 had or None, what stands there now)
ACCEPTED_CIVIL_WARS = {
    OA + "DHGE_v3_med_on_actions.txt": (
        (None, ("NOT", "=", (("has_global_flag", "=", "Spanish_Civil_War"),))),
        (None, only_if(("AND", "=", (("has_country_flag", "=", "DHGE_SPA_v3_siege_prolonged"),
                                     ("NOT", "=", (("any_enemy_country", "=", ("original_tag", "=", "SPA")),)))),
                       ("clr_country_flag", "=", "DHGE_SPA_v3_siege_prolonged"),
                       ("set_country_flag", "=", "DHGE_SPA_v3_civil_war_settled"),
                       ("set_country_flag", "=", "DHGE_SPA_v3_postwar_unlocked"), event("DHGE_v3_med_ev.96", "2"))),
        (event("DHGE_v3_med_ev.135", "2"),
         only_if(("has_global_flag", "=", "Spanish_Civil_War"), event("DHGE_v3_med_ev.135", "2"))),
    ),
    FOC + "DHGE_v360_four_majors_focus.txt": (
        (event("DHGE_v360_maj.2"),
         only_if(("AND", "=", (("NOT", "=", (("has_global_flag", "=", "DHGE_v360_2acw_resolved"),)),
                               ("NOT", "=", (("has_country_flag", "=", "DHGE_rt_USA_active"),)))), event("DHGE_v360_maj.2"))),
    ),
}


def swapped(node, now, was):
    if not isinstance(node, tuple):
        return node
    return tuple(was if part == now else swapped(part, now, was) for part in node if part != now or was is not None)


def without_accepted(test, rel: str, old, new):
    """Both sides without the parts listed above; each part must be there exactly once, so no other change can hide."""
    for name, sides in ACCEPTED_FOCUS_CHANGES.get(rel, {}).items():
        def drop(node, parts):
            if is_focus(node):
                if ("id", "=", name) not in node[2]:
                    return node
                for part in parts:
                    test.assertEqual(node[2].count(part), 1, f"{name}: {part}")
                return (*node[:2], tuple(inner for inner in node[2] if inner not in parts))
            return tuple(drop(inner, parts) for inner in node) if isinstance(node, tuple) else node
        old, new = (drop(nodes, parts) for nodes, parts in zip((old, new), sides))
    return old, new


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
