#!/usr/bin/env python3
"""Generate the startup effects of the 1938 start that depend on other 1938 data.

  DHGE_s38_startup_focuses_effect      marks the focuses done before 28 September 1938 (start1938_countries.py)
  DHGE_s38_world_trees_effect          own trees outside Europe (OWN_TREES below): load, mark, write the lasting effects
  DHGE_s38_world_tree_SPN_effect       the same for the Nationalists, who exist only once the civil war has been set up
  DHGE_s38_production_counters_effect  tells the automatic production which lines exist (start1938_oob*.py)

Nothing is written when a focus, a tree, a spirit or an equipment type is unknown.

    python -X utf8 tools/build_start1938_startup.py           # write the effect file
    python -X utf8 tools/build_start1938_startup.py --check   # compare with the file on disk, write nothing
"""
from __future__ import annotations

import re
import sys
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from importlib import import_module
from pathlib import Path

if __package__:
    from .pdx_parser import children_of, first_scalar, parse_file, parse_text, strip_quotes, walk_nodes
else:
    from pdx_parser import children_of, first_scalar, parse_file, parse_text, strip_quotes, walk_nodes

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "mod/common/scripted_effects/DHGE_s38_startup_generated_effects.txt"
FOCUS_DIRS = (ROOT / "release_standalone/ShatteredDawn/common/national_focus", ROOT / "mod/common/national_focus")
IDEA_DIRS = (ROOT / "release_standalone/ShatteredDawn/common/ideas", ROOT / "mod/common/ideas")
# Each has unit_files(); together they hold every opening file of 1938.
UNIT_MODULES = ("start1938_oob", "start1938_oob_asia", "start1938_oob_spain", "start1938_oob_powers")
INTERIM = "DHGE_s38_interim_tree"
UNIT_STEM = re.compile(r"DHGE_1938_([A-Z][A-Z0-9]{2})(?:_[a-z]+)?")

# Counter of the automatic production (DHGE_ap_ver_*) by equipment, as DHGE_auto_production_effects.txt sorts them.
COUNTER = {
    "Small_Arms": "1", "Heavy_Weapons": "2", "Support": "3", "Artillery": "4", "Anti_Tank_Gun": "5",
    "Infantry_Support_Gun": "5", "Anti_Aircraft_Gun": "6", "Motorized": "7", "APC": "8", "Light_Tank": "9",
    "Medium_Tank": "10", "Fighter": "11", "Attacker": "12", "Train": "train",
}
# Built by a line, but no counter exists for them.
UNCOUNTED = {
    "Armored_Car", "Tactical_Bomber", "Naval_Bomber", "CV_Fighter", "CV_Attacker", "SHBB", "BB", "BC", "CV", "CA", "CL", "DD", "SS",
    "Fighter_Bomber",
}
# The 1933 values of DHGE_auto_init_effect, for countries whose production lines are still those of 1933.
LINES_1933 = {
    "2": ("GER", "FRA"), "6": ("GER", "ENG", "JAP", "ITA"), "7": ("GER", "SOV", "ENG", "FRA"),
    "9": ("SOV", "ENG", "FRA", "JAP", "ITA"), "5": ("FRA",), "10": ("FRA",), "train": ("FRA",),
    "11": ("SOV", "ENG", "FRA", "USA", "JAP", "ITA", "CHI"),
}


@dataclass(frozen=True)
class OwnTree:
    """A country that leaves the interim tree of the 1938 start for its own one.

    Marking a focus pays nothing, so what the country still has of the rewards is written here by hand: the values are
    final ones, the start of 1933 plus the rewards. DESIGN lists the values that differ from that sum.
    """
    tree: str
    prefix: str                       # of the focuses in `done`
    done: str
    values: Mapping[str, float]
    ideas: str
    balance: tuple[str, float] | None = None  # power balance, position
    drop_ideas: str = ""
    flags: str = ""
    global_flags: str = ""
    drop_flags: str = ""
    before: tuple[str, ...] = ()      # effects that must run before the values are set
    after: tuple[str, ...] = ()
    dynamic: bool = False             # created while the game starts; keeps the interim tree if its own does not load

    def focuses(self) -> list[str]:
        return [self.prefix + name for name in self.done.split()]


# Everybody else keeps the interim tree that DHGE_v3_startup_split_on_actions.txt has loaded; one more entry is enough to
# give a country its own tree. Lists and sources: work/start1938_batch6/scout_focus_politics.md, section 2.
OWN_TREES: dict[str, OwnTree] = {
    # Control Faction, southern advance, reform bureaucrats, Yamato, Mangyo.
    "JAP": OwnTree(
        tree="DHGE_JAP_act1_national_unity", prefix="DHGE_JAP_",
        done="""showa_crossroads leave_league_of_nations_v13 v230_imperial_diet_concordat
            kodoha_vs_toseiha_staff_war north_china_tanggu_buffer teijin_scandal_fall_of_saito
            hirota_amau_diplomacy okada_cabinet_budget_clash aizawa_assassinates_nagata kempeitai_thought_police
            emperor_organ_theory_crisis seiyukai_minseito_diet_truce snowfall_in_tokyo_226 toseiha_south
            toseiha_purge_kodoha_officers hirota_act2_transition act2_veto_crisis_opens hirota_active_duty_rule
            1937_ugaki_aborted_cabinet anti_comintern_berlin_axis hayashi_stopgap_cabinet
            marco_polo_bridge_crisis expansionist_chastise_china imperial_general_headquarters
            trautmann_peace_crossroads chinese_coastal_blockade_fleet konoe_first_cabinet
            national_mobilization_law_1938 takahashi_reflation_miracle rural_debt_relief_tohoku
            zaibatsu_export_textiles v230_domestic_automobile_act cabinet_planning_board_kikakuin
            v230_reform_bureaucrats_control electric_power_state_control strategic_petroleum_reserves
            coal_liquefaction_program imperial_general_staff_reorg v230_ija_divine_will ija_triangular_divisions
            type97_chiha_tank_brigades exit_london_naval_treaty_1936 yamato_super_battleship_plan
            third_circle_naval_replenishment resource_vulnerability_audit long_lance_type93_torpedo
            v230_kantai_kessen_doctrine manchurian_five_year_blueprint cer_purchase_and_mantetsu
            chosen_and_taiwan_hydropower mandated_islands_airfields_1936 fushun_shale_and_showa_steel
            kwantung_eastern_maginot manchuria_mangyo_heavy_push""",
        balance=("DHGE_bop_JAP", -0.67),
        values={
            "DHGE_dyn_JAP_ic": 0.14, "DHGE_dyn_JAP_eff": 0.10, "DHGE_dyn_JAP_cg": 0, "DHGE_dyn_JAP_fuel": 0.04,
            "DHGE_dyn_JAP_nav_fuel": -0.04, "DHGE_dyn_JAP_synth": 0.11, "DHGE_dyn_JAP_org": 0.08,
            "DHGE_dyn_JAP_sup": -0.11, "DHGE_dyn_JAP_res": 0.06,
            "DHGE_v3_jap_army_share": 68, "DHGE_v3_jap_navy_share": 32,
            "DHGE_v3_jap_zaibatsu_trust": 50, "DHGE_v3_jap_cabinet_cohesion": 45,
        },
        ideas="""DHGE_JAP_v13_toseiha_total_control DHGE_JAP_v13_active_duty_veto_shackle
            DHGE_JAP_v13_national_mobilization_act_idea DHGE_JAP_v13_yamato_decisive_fleet
            DHGE_JAP_v13_manchurian_five_year_plan DHGE_JAP_v13_coal_liquefaction_drive
            DHGE_JAP_v230_kakushin_command_idea DHGE_JAP_v230_seishin_doctrine_idea
            DHGE_JAP_v230_combined_fleet_idea""",
        flags="DHGE_JAP_sd_active DHGE_JAP_toseiha_active DHGE_JAP_act2_active",
    ),
    # Whampoa, German-trained corps, patronage, fabi, second front at Shanghai. What the German mission, the fleet at
    # Jiangyin and the lines before Nanjing gave is gone by September 1938 and is left out.
    "CHI": OwnTree(
        tree="DHGE_CHI_act1_nanjing", prefix="DHGE_CHI_",
        done="""nanjing_crossroads chiang_whampoa fujian_crisis_response pursuit_guizhou_sichuan
            centralize_provinces may_fifth_draft_debate xian_incident_watershed act2_lushan_declaration
            act2_national_war_zones act2_shanghai_second_front act2_jiangyin_scuttling act2_songhu_sihang
            act2_trautmann_dilemma act2_chongqing_capital act2_taierzhuang_xuzhou act2_sino_soviet_pact
            act2_burma_road_carve act2_shanghai_gudao act2_huayuankou_dilemma act2_southwest_uni
            act2_ganxin_lanzhou_hub act2_peoples_political_council whampoa_central_bank kung_four_bank_credit
            canton_hankow_zhegan_rail national_resources longhai_southwest_arteries
            national_mobilization_planning baojia_new_life_order v23_commission_mining v23_monopolize_tungsten
            v23_nationalize_banks seeckt_advisory_plan sino_german_corps yu_dawei_ordnance jianqiao_air_academy
            chen_shaokun_jiangyin conscription_lushan_corps nanjing_mechanized_school defense_strategy_council
            east_hindenburg_line north_yellow_river_works v23_camco_aviation_works us_hawk_hangzhou
            v23_provincial_patronage_bureau v23_pat_east_yangtze v23_pat_central_hubei v23_pat_north_beiping
            v23_pat_south_liangguang v23_pat_southwest_bastion v23_pat_northwest_frontier
            v23_pat_northeast_recovery sino_german_hapro hapro_heavy_credit counter_us_silver_act
            leith_ross_mission resist_while_negotiating hebei_chahar_buffer sino_soviet_rapprochement
            hongkong_burma_survey suiyuan_bailingmiao prewar_general_staff_review""",
        balance=("DHGE_bop_CHI", -0.65),
        before=("DHGE_pat_init_effect = yes",),
        values={
            "DHGE_dyn_CHI_build": -0.10, "DHGE_dyn_CHI_org": -0.01, "DHGE_dyn_CHI_stab": -0.03,
            "DHGE_dyn_CHI_res": -0.04, "DHGE_dyn_CHI_sci": -0.02, "DHGE_dyn_CHI_pp": 0.01,
            "DHGE_dyn_CHI_fabi_cg": 0.06, "DHGE_dyn_CHI_fabi_stab": 0, "DHGE_dyn_CHI_fabi_trd": -0.15,
            "DHGE_dyn_CHI_fabi_eff": -0.09,
            "DHGE_dyn_CHI_war_org": 0.07, "DHGE_dyn_CHI_war_def": 0.08, "DHGE_dyn_CHI_war_ent": 0.10,
            "DHGE_dyn_CHI_war_sup": -0.04, "DHGE_dyn_CHI_war_rec": 0.04, "DHGE_dyn_CHI_war_ws": 0.05,
            "DHGE_chi_fabi_inflation": 36, "DHGE_chi_act": 2, "DHGE_chi_cave_prep": 2, "DHGE_chi_fort_score": 3,
            "global.DHGE_wl_gxc": 52,
            "DHGE_pat_admin_cap": 89, "DHGE_pat_r1": 66, "DHGE_pat_r2": 66, "DHGE_pat_r3": 66,
            "DHGE_pat_r4": 80, "DHGE_pat_r5": 80, "DHGE_pat_r6": 80, "DHGE_pat_r7": 80,
        },
        ideas="""DHGE_CHI_fabi_stability DHGE_CHI_v12_fabi_kung_expansion DHGE_CHI_rail_spine
            DHGE_CHI_v12_nrc_three_year DHGE_CHI_v12_trunk_railways DHGE_CHI_v12_baojia_new_life
            DHGE_CHI_p1_new_life_order DHGE_CHI_v23_tungsten_monopoly_idea DHGE_CHI_german_trained_corps
            DHGE_CHI_v12_zhongzheng_ordnance DHGE_CHI_v12_conscription_lushan DHGE_CHI_central_artillery
            DHGE_CHI_v23_camco_aviation_idea DHGE_CHI_v12_air_us_hawk DHGE_CHI_v23_seven_regions_charter_idea
            DHGE_CHI_v12_sino_soviet_thaw DHGE_CHI_v12_lushan_resolve DHGE_CHI_v12_operation_z_avg""",
        drop_ideas="""DHGE_CHI_writ_limited_provinces DHGE_CHI_pre_fabi_silver_chaos DHGE_CHI_porter_logistics
            DHGE_CHI_fragmented_arsenals DHGE_CHI_uneven_officer_corps DHGE_CHI_v12_silver_drain_shock""",
        flags="""DHGE_CHI_chiang_active DHGE_CHI_act2_loaded DHGE_CHI_fought_japan DHGE_CHI_jiangyin_scuttled
            DHGE_CHI_fabi_reformed DHGE_CHI_canton_rail_done DHGE_CHI_rail_done DHGE_CHI_cab_weng_wenhao_unlocked
            DHGE_CHI_cab_yu_dawei_unlocked DHGE_CHI_cab_zhou_zhirou_unlocked DHGE_CHI_seeckt_departed""",
        after=("DHGE_pat_refresh_hysteresis_effect = yes",),
    ),
    # Braun's line until Zunyi, then Mao; the National Government's offer of 1937 taken.
    "PRC": OwnTree(
        tree="DHGE_PRC_act1_soviet_longmarch", prefix="DHGE_PRC_",
        done="""red_banner_crossroads satellite_soviets_network military_line_debate fujian_envoy_crisis
            fourth_front_nanjiang otto_braun_short_swift_thrusts reject_fujian_bourgeois_faction
            chen_jitang_secret_passage guangchang_bloodbath phase2_pivot_long_march xiang_river_breakout
            tongdao_turn_to_guizhou zunyi_conference red_army_reorganization_guizhou four_crossings_chishui
            luding_bridge_snow_mountains maoergai_junction_split lazikou_breakthrough wuqizhen_yanan_foothold
            northwest_corridor eastern_expedition_shanxi zhiluozhen_victory wayao_bao_united_front_line
            xian_incident_mediation transition_act2_resistance war_of_resistance luochuan_conference
            eighth_route_army_reorg new_fourth_army_south xian_accord protracted_war pingxingguan_ambush
            jin_cha_ji_base wartime_stipend_negotiations shandong_jianghuai_bases spine_border_economy
            soviet_economic_front spine_border_cooperatives central_soviet_land_audit guantian_arsenal
            spine_mass_line_governance spine_three_rules_eight_points kangda_military_academy
            spine_peoples_war_doctrine chen_yi_southern_rearguard""",
        balance=("DHGE_bop_PRC", -0.31),
        before=("DHGE_pat_init_effect = yes",),
        values={
            "DHGE_dyn_PRC_def": 0.13, "DHGE_dyn_PRC_spd": 0.04, "DHGE_dyn_PRC_org": 0.04, "DHGE_dyn_PRC_sup": -0.05,
            "DHGE_dyn_PRC_eco_build": 0.04, "DHGE_dyn_PRC_eco_eff": 0.04, "DHGE_dyn_PRC_eco_cg": -0.02,
            "DHGE_dyn_PRC_eco_ic": 0.03,
            "DHGE_prc_soviet_morale": 68, "DHGE_prc_guerrilla_bases": 4, "DHGE_prc_guerrilla_nodes": 1,
            "DHGE_pat_admin_cap": 67, "DHGE_pat_r1": 65, "DHGE_pat_r2": 75, "DHGE_pat_r3": 75,
            "DHGE_pat_r4": 73, "DHGE_pat_r5": 73, "DHGE_pat_r6": 65, "DHGE_pat_r7": 85,
        },
        ideas="""DHGE_v220_PRC_border_cooperatives_spirit DHGE_v220_PRC_three_rules_discipline_spirit
            DHGE_PRC_kangda_cadre_pipeline DHGE_PRC_zunyi_troika_command DHGE_PRC_shaanbei_sanctuary
            DHGE_PRC_eighth_route_regulars DHGE_PRC_new_fourth_jiangnan_corps DHGE_PRC_united_front_spirit
            DHGE_PRC_protracted_war_idea DHGE_PRC_enemy_rear_base_network""",
        drop_ideas="""PRC_The_Quarantined_State PRC_Conflicted_Military_1 DHGE_PRC_braun_fortress_doctrine
            DHGE_PRC_long_march_crucible DHGE_PRC_blockhouse_stranglehold""",
        flags="""DHGE_prc_fujian_event_fired DHGE_prc_braun_line_chosen DHGE_prc_gnd_passage_signed
            DHGE_prc_long_march_handled DHGE_prc_zunyi_held DHGE_prc_maoergai_fired DHGE_prc_lazikou_fired
            DHGE_prc_yanan_arrived DHGE_prc_act2_loaded DHGE_prc_phase3_unlocked
            DHGE_PRC_cab_deng_xiaoping_unlocked DHGE_PRC_cab_chen_yi_unlocked DHGE_PRC_cab_su_yu_unlocked""",
        global_flags="DHGE_prc_act2_started",
        drop_flags="DHGE_PRC_cab_otto_braun_unlocked",
        after=("DHGE_pat_refresh_hysteresis_effect = yes",),
    ),
    # Mangyo instead of Mantetsu; the first Five-Year Plan is in its second year.
    "MAN": OwnTree(
        tree="DHGE_MAN_act1_regency", prefix="DHGE_MAN_",
        done="""changchun_crossroads nekka_aftermath zheng_wangdao_manifesto cer_moscow_overtures
            opium_monopoly_dilemma mantetsu_survey_audit kwantung_guidance_friction harbin_white_russian_staff
            six_province_security_audit central_bank_currency mukden_arsenal_inventory kangde_coronation
            concordia_founding cer_purchase_settlement hingan_mongol_banners early_steel_coal_plan
            yoshioka_imperial_shadow matsuoka_mantetsu_summit northern_trunk_fortification
            liaodong_customs_accord zheng_xiaoxu_storm fork_mangyo path_mangyo m_break_mantetsu_monopoly
            m_launch_five_year_charter m_opium_vs_austerity_budget""",
        balance=("DHGE_bop_MAN", -0.41),
        values={
            "DHGE_dyn_MAN_build": 0.09, "DHGE_dyn_MAN_res": 0.10, "DHGE_dyn_MAN_cg": 0.01,
            "DHGE_man_fyp_progress": 42, "DHGE_man_mantetsu_share": 30, "DHGE_man_mangyo_share": 55,
            "DHGE_man_local_share": 15,
            "DHGE_man_guerrilla_981": 44, "DHGE_man_guerrilla_915": 50, "DHGE_man_guerrilla_916": 39,
            "DHGE_man_guerrilla_717": 45,
        },
        ideas="""DHGE_MAN_harbin_emigre_engineers DHGE_MAN_hingan_banner_cavalry DHGE_MAN_mangyo_trust_1
            DHGE_MAN_mantetsu_subordinated DHGE_MAN_unified_standard_rail MAN_Kangde_Emperor""",
        drop_ideas="DHGE_MAN_cer_dual_gauge DHGE_MAN_regency_dilemma",
        flags="""DHGE_MAN_cab_amakasu_unlocked DHGE_MAN_cab_matsuoka_unlocked DHGE_MAN_cab_hoshino_unlocked
            DHGE_MAN_cab_aikawa_unlocked DHGE_MAN_cer_purchased DHGE_MAN_mangyo_path DHGE_MAN_act2_mangyo_active""",
        after=("add_to_variable = { DHGE_man_gui_dirty = 1 }",),
    ),
    # The Republic.
    "SPA": OwnTree(
        tree="DHGE_SPA_act1_cortes", prefix="DHGE_SPA_",
        done="""iberian_crucible azana_reform_cabinet november_1933_elections casas_viejas_inquiry
            agrarian_reform_law lerroux_radical_cabinet ceda_parliamentary_pact secular_school_missions
            azana_military_retirement sanjurjada_amnesty_bill ceda_three_ministers rural_jury_arbitration
            catalan_statute_compromise basque_autonomy_draft october_1934_asturias companys_catalan_state
            gil_robles_war_ministry cnt_saragossa_congress straperlo_chapaprieta_fall assault_guards_expansion
            amnesty_october_prisoners popular_front_pact_1936 alcala_zamora_impeachment
            scatter_suspected_generals dragon_rapide_flight non_intervention_rumors largo_caballero_vanguard
            ban_falange_arrest_jose_antonio calvo_sotelo_castillo_spark casares_quiroga_paralysis
            july_18_republic_arms_unions people_in_arms_1936 no_pasaran ejercito_popular_creation
            jarama_guadalajara_defense moscow_gold_operation_x albacete_international_brigades
            mexican_cardenas_rifles barcelona_may_days_1937 t26_chatos_moscas_deliveries
            french_pyrenees_border_open cartagena_republican_fleet popular_republic catalan_subsecretariat_arms
            valencia_temporary_capital prieto_national_defense dissolve_aragon_council negrin_thirteen_points
            euzkadi_autonomous_statute la_gloriosa_air_force vicente_rojo_staff_plans sim_counterintelligence
            ebro_crossing_counterstroke vizcaya_blast_furnaces asturian_coal_railways catalan_textile_mills
            valencia_citrus_exports instalaza_trubia_arsenals bank_of_spain_gold_audit
            peninsular_garrison_review getafe_cuatro_vientos_air cartagena_ferrol_dockyards
            rif_protectorate_garrison""",
        balance=("DHGE_bop_SPA", -0.13),
        values={
            "DHGE_dyn_SPA_frac_ic": 0, "DHGE_dyn_SPA_frac_build": -0.02, "DHGE_dyn_SPA_frac_org": 0,
            "DHGE_dyn_SPA_frac_def": 0.06, "DHGE_dyn_SPA_frac_rec": 0.02,
            "DHGE_dyn_SPA_dep_xp": 0.04, "DHGE_dyn_SPA_dep_eff": 0.06, "DHGE_dyn_SPA_dep_res": 0.06,
            "DHGE_dyn_SPA_dep_dock": 0.04,
            "DHGE_spa_polar": 80, "DHGE_spa_prov_cat": 55, "DHGE_spa_prov_ast": 45, "DHGE_spa_ruin": 60,
        },
        ideas="""DHGE_SPA_agrarian_reform_institute DHGE_SPA_assault_guards_reform DHGE_SPA_popular_front_coalition
            DHGE_SPA_ejercito_popular_regular DHGE_SPA_moscow_gold_idea DHGE_SPA_negrin_thirteen_points_idea""",
        drop_ideas="DHGE_SPA_cortes_deadlock DHGE_SPA_bienio_negro_cabinet",
        flags="""DHGE_SPA_act2_rep_active DHGE_SPA_companys_cabinet DHGE_coalition_partner_soc
            DHGE_coalition_partner_com""",
        drop_flags="DHGE_SPA_act2_nat_active DHGE_coalition_partner_auth",
    ),
    # The Nationalists. DHGE_s38_spain_start_effect gives them what a start script would, the values and spirits of the
    # Spanish board included; here is only what the focuses add to that. The Condor Legion is a spirit of that effect.
    "SPN": OwnTree(
        tree="DHGE_SPA_act1_cortes", prefix="DHGE_SPA_",
        done="""iberian_crucible azana_reform_cabinet november_1933_elections casas_viejas_inquiry
            agrarian_reform_law lerroux_radical_cabinet ceda_parliamentary_pact secular_school_missions
            azana_military_retirement sanjurjada_amnesty_bill ceda_three_ministers rural_jury_arbitration
            catalan_statute_compromise basque_autonomy_draft october_1934_asturias companys_catalan_state
            gil_robles_war_ministry cnt_saragossa_congress straperlo_chapaprieta_fall assault_guards_expansion
            amnesty_october_prisoners popular_front_pact_1936 alcala_zamora_impeachment
            scatter_suspected_generals dragon_rapide_flight non_intervention_rumors mola_director_conspiracy
            ban_falange_arrest_jose_antonio calvo_sotelo_castillo_spark casares_quiroga_paralysis
            july_18_national_rising burgos_national_defense_junta strait_airlift_ju52 mola_northern_column
            alcazar_of_toledo_relief condor_legion_agreement ctv_italian_corps salazar_viriatos_corridor
            salamanca_headquarters hisma_rowak_minerals mallorca_bomber_bastion burgos_peseta_exchange
            franco_caudillo canarias_baleares_cruisers alfereces_provisionales army_of_africa
            april_1937_unification_decree neutralize_hedilla_fal_conde bilbao_arms_conversion
            vatican_crusade_pastoral northern_campaign_bilbao serrano_suner_interior seville_radio_queipo
            vizcaya_blast_furnaces asturian_coal_railways catalan_textile_mills valencia_citrus_exports
            instalaza_trubia_arsenals bank_of_spain_gold_audit peninsular_garrison_review
            getafe_cuatro_vientos_air cartagena_ferrol_dockyards rif_protectorate_garrison""",
        values={"DHGE_spa_prov_cat": 55, "DHGE_spa_prov_ast": 45},
        ideas="DHGE_SPA_basque_iron_boom",
        dynamic=True,
    ),
}
# Done although their prerequisite is not: it came later in history, or never.
EARLY = {
    "DHGE_CHI_act2_peoples_political_council",  # met in Hankou in July 1938; the clash before it is that of 1941
    "DHGE_SPA_ebro_crossing_counterstroke",     # 25 July 1938; the National Council before it is that of March 1939
}
# Values that are not the 1933 start plus the rewards.
DESIGN = {
    "JAP": {
        "DHGE_v3_jap_army_share": "estimate: the war in China takes about two thirds of the military budget",
        "DHGE_v3_jap_navy_share": "estimate, the rest of the budget",
        "DHGE_v3_jap_zaibatsu_trust": "estimate: war orders against the controls of the mobilisation law",
        "DHGE_v3_jap_cabinet_cohesion": "estimate: the Konoe cabinet is split over China and resigns in January 1939",
    },
    "CHI": {
        "DHGE_chi_act": "the second act runs since Lushan; only the act change of 1937 sets it",
        "DHGE_pat_r1": "occupied: the reward for the north-east is lost",
        "DHGE_pat_r2": "occupied: the reward for the north is lost",
        "DHGE_pat_r3": "occupied: the reward for the east is lost",
    },
    "PRC": {
        "balance": "estimate: Zunyi took back what Braun's line had given the centre",
        "DHGE_prc_guerrilla_nodes": "estimate: one node, so that the mission against the mopping-up still has to be played",
    },
    "MAN": {},
    "SPA": {
        "DHGE_spa_polar": "estimate: above 84 a script starts the break-up of 1936",
        "DHGE_spa_ruin": "estimate: two years of war",
    },
}


class StartupError(ValueError):
    """The 1938 data names something that does not exist."""


def known_focuses() -> set[str]:
    files = {p.name: p for folder in FOCUS_DIRS for p in folder.glob("*.txt")}
    if not files:
        raise StartupError(f"no focus files below {FOCUS_DIRS[0]}")
    return {
        strip_quotes(first_scalar(children_of(node), "id") or "")
        for path in files.values() for node in walk_nodes(parse_file(path)) if node.key in ("focus", "shared_focus")
    }


def known_trees() -> set[str]:
    files = {p.name: p for folder in FOCUS_DIRS for p in folder.glob("*.txt")}
    return {
        strip_quotes(first_scalar(children_of(node), "id") or "")
        for path in files.values() for node in parse_file(path) if node.key == "focus_tree"
    }


def known_ideas() -> set[str]:
    files = {p.name: p for folder in IDEA_DIRS for p in folder.glob("*.txt")}
    return {
        idea.key for path in files.values() for top in parse_file(path) if top.key == "ideas"
        for category in children_of(top) for idea in children_of(category) if isinstance(idea.value, list)
    }


def focuses_effect(done: Mapping[str, Iterable[str]], known: set[str]) -> str:
    lines = ["DHGE_s38_startup_focuses_effect = {"]
    for tag, focuses in done.items():
        focuses = list(focuses)
        if missing := [f for f in focuses if f not in known]:
            raise StartupError(f"{tag}: no such focus: {', '.join(missing)}")
        if double := [f for f, n in Counter(focuses).items() if n > 1]:
            raise StartupError(f"{tag}: listed twice: {', '.join(double)}")
        lines += [f"\t{tag} = {{", *(f"\t\tunlock_national_focus = {f}" for f in focuses), "\t}"]
    total = sum(len(list(focuses)) for focuses in done.values())
    return "\n".join([*lines, f'\tlog = "DHGE_S38_STARTUP focuses={total}"', "}", ""])


def own_tree_lines(tag: str, own: OwnTree, focuses: set[str], trees: set[str], ideas: set[str]) -> list[str]:
    """Effects in the scope of the country."""
    done, given, dropped = own.focuses(), own.ideas.split(), own.drop_ideas.split()
    for kind, names, known in (("focus", done, focuses), ("tree", [own.tree], trees), ("spirit", given + dropped, ideas)):
        if missing := [n for n in names if n not in known]:
            raise StartupError(f"{tag}: no such {kind}: {', '.join(missing)}")
        if double := [n for n, times in Counter(names).items() if times > 1]:
            raise StartupError(f"{tag}: listed twice: {', '.join(double)}")
    marks = [f"unlock_national_focus = {name}" for name in done]
    lines = [f"load_focus_tree = {{ tree = {own.tree} keep_completed = no }}"]
    if own.dynamic:
        lines += [f"if = {{ limit = {{ has_focus_tree = {own.tree} }}", *(f"\t{mark}" for mark in marks), "}",
                  f"else = {{ load_focus_tree = {{ tree = {INTERIM} keep_completed = no }} }}"]
    else:
        lines += marks
    lines += [f"clr_country_flag = {flag}" for flag in own.drop_flags.split()]
    lines += [f"set_country_flag = {flag}" for flag in own.flags.split()]
    lines += [f"set_global_flag = {flag}" for flag in own.global_flags.split()]
    lines += [f"if = {{ limit = {{ has_idea = {idea} }} remove_ideas = {idea} }}" for idea in dropped]
    lines += [f"if = {{ limit = {{ NOT = {{ has_idea = {idea} }} }} add_ideas = {idea} }}" for idea in given]
    lines += own.before
    lines += [f"set_variable = {{ {name} = {value} }}" for name, value in own.values.items()]
    if own.balance:
        name, value = own.balance
        lines.append(f"set_power_balance = {{ id = {name} left_side = {name}_left right_side = {name}_right "
                     f"set_value = {value} }}")
    lines += [*own.after, "force_update_dynamic_modifier = yes", "mark_focus_tree_layout_dirty = yes"]
    return lines


def own_trees_effect(own: Mapping[str, OwnTree], focuses: set[str], trees: set[str], ideas: set[str]) -> str:
    """One effect for the countries that exist from the first day, and one for each that is created later."""
    lines, later = ["DHGE_s38_world_trees_effect = {"], []
    total = 0
    for tag, data in own.items():
        inner = own_tree_lines(tag, data, focuses, trees, ideas)
        if data.dynamic:
            later += [f"DHGE_s38_world_tree_{tag}_effect = {{", "\tif = {", f"\t\tlimit = {{ country_exists = {tag} }}",
                      f"\t\t{tag} = {{", *(f"\t\t\t{line}" for line in inner),
                      "\t\t}",
                      f'\t\tlog = "DHGE_S38_WORLD tree={tag} focuses={len(data.focuses())}"', "\t}", "}", ""]
        else:
            total += len(data.focuses())
            lines += [f"\t{tag} = {{", *(f"\t\t{line}" for line in inner), "\t}"]
    return "\n".join([*lines, f'\tlog = "DHGE_S38_WORLD trees focuses={total}"', "}", "", *later])


def counted_lines(stem: str, text: str) -> dict[str, int]:
    """Number of production lines per counter in one unit file."""
    out: Counter[str] = Counter()
    for node in walk_nodes(parse_text(text)):
        if node.key != "add_equipment_production":
            continue
        kinds = [first_scalar(children_of(n), "type") for n in children_of(node) if n.key == "equipment"]
        if len(kinds) != 1 or not kinds[0]:
            raise StartupError(f"{stem}: a production line without one equipment type")
        archetype = strip_quotes(kinds[0]).partition("_equipment")[0]
        if archetype in COUNTER:
            out[COUNTER[archetype]] += 1
        elif archetype not in UNCOUNTED:
            raise StartupError(f"{stem}: unknown equipment {kinds[0]}")
    return {key: out[key] for key in dict.fromkeys(COUNTER.values()) if key in out}


def counters_effect(units: Mapping[str, str]) -> str:
    """One country may have several files, as Japan has its fleet and the Republic its southern front."""
    counts: dict[str, dict[str, int]] = {}
    for stem, text in units.items():
        match = UNIT_STEM.fullmatch(stem)
        if not match:
            raise StartupError(f"{stem}: not a DHGE_1938_<TAG> or DHGE_1938_<TAG>_<part> file name")
        found = counts.setdefault(match[1], {})
        for key, n in counted_lines(stem, text).items():
            found[key] = found.get(key, 0) + n
    lines = ["DHGE_s38_production_counters_effect = {"]
    word = "if"
    # Both halves of Spain have the original tag SPA, so the Nationalists are asked for first.
    for tag in sorted(counts, key=lambda t: t != "SPN"):
        if not counts[tag] and not any(tag in tags for tags in LINES_1933.values()):
            continue
        asked = "has_cosmetic_tag = SPN" if tag == "SPN" else f"original_tag = {tag}"
        lines += [f"\t{word} = {{", f"\t\tlimit = {{ {asked} }}"]
        lines += [f"\t\tset_variable = {{ DHGE_ap_ver_{key} = {n} }}" for key, n in counts[tag].items()]
        lines.append("\t}")
        word = "else_if"
    rest = []
    for key, tags in LINES_1933.items():
        if tags := [t for t in tags if t not in counts]:
            asked = " ".join(f"original_tag = {t}" for t in tags)
            asked = f"OR = {{ {asked} }}" if len(tags) > 1 else asked
            rest.append(f"if = {{ limit = {{ {asked} }} set_variable = {{ DHGE_ap_ver_{key} = 1 }} }}")
    if word == "else_if":
        lines += ["\telse = {", *(f"\t\t{line}" for line in rest), "\t}"]
    else:
        lines += [f"\t{line}" for line in rest]
    return "\n".join([*lines, "}", ""])


def render(done: Mapping[str, Iterable[str]], units: Mapping[str, str], known: set[str], own: str) -> str:
    return "\n".join([
        "# Generated by tools/build_start1938_startup.py from its own table,",
        "# start1938_countries.py and the start1938_oob*.py modules. Do not edit.",
        "",
        "# Only marks the focuses: what the 1938 start needs of their rewards is in the countries' history files.",
        focuses_effect(done, known),
        "# Countries outside Europe with their own tree. Called by DHGE_zz_s38_world_on_actions.txt, after the interim tree.",
        own,
        "# Scope: country. Countries without a 1938 unit file still have the production lines of 1933.",
        counters_effect(units),
    ])


def all_unit_files() -> dict[str, str]:
    out: dict[str, str] = {}
    for name in UNIT_MODULES:
        for stem, text in import_module(f"{__package__}.{name}" if __package__ else name).unit_files().items():
            if stem in out:
                raise StartupError(f"{stem}: in two unit modules")
            out[stem] = text
    return out


def expected() -> bytes:
    if __package__:
        from .start1938_countries import startup_focuses
    else:
        from start1938_countries import startup_focuses
    known = known_focuses()
    own = own_trees_effect(OWN_TREES, known, known_trees(), known_ideas())
    return render(startup_focuses(), all_unit_files(), known, own).encode("utf-8")


def main(argv: list[str]) -> int:
    if argv not in ([], ["--check"]):
        print(__doc__, file=sys.stderr)
        return 2
    try:
        data = expected()
    except StartupError as problem:
        print(f"[build_start1938_startup] {problem}", file=sys.stderr)
        return 1
    if argv:
        if not OUT.is_file() or OUT.read_bytes().replace(b"\r\n", b"\n") != data:
            print(f"[build_start1938_startup] {OUT.name} is out of date", file=sys.stderr)
            return 1
        print(f"[build_start1938_startup] {OUT.name} is up to date")
        return 0
    OUT.write_bytes(data)
    print(f"[build_start1938_startup] wrote {OUT.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
