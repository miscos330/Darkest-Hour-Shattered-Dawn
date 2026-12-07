"""Modular DH-base patch package for Darkest Hour: Shattered Dawn (Option C hybrid, v3.1.0)."""

from __future__ import annotations

from ._common import *
from ._common import _read_text_meta as _read_text_meta
from ._common import _write_text_meta as _write_text_meta
from ._common import _find_matching_brace as _find_matching_brace
from ._common import _strip_comments as _strip_comments
from ._common import _check_braces_balanced as _check_braces_balanced
from ._common import _comment_lines_block as _comment_lines_block
from ._common import _inject_small_into_char_block as _inject_small_into_char_block
from ._common import _collect_dynamic_advisor_targets as _collect_dynamic_advisor_targets
from ._common import _BARBAROSSA_LAUNCH_AI_V221 as _BARBAROSSA_LAUNCH_AI_V221
from ._common import _BARBAROSSA_LAUNCH_AI_RAW as _BARBAROSSA_LAUNCH_AI_RAW
from ._common import _BARBAROSSA_LAUNCH_AI_V210_WITH_CMT as _BARBAROSSA_LAUNCH_AI_V210_WITH_CMT
from ._common import _BARBAROSSA_LAUNCH_AI_V210_BARE as _BARBAROSSA_LAUNCH_AI_V210_BARE
from ._common import _upgrade_barbarossa_launch_ai as _upgrade_barbarossa_launch_ai
from ._common import _locate_event_span as _locate_event_span
from ._common import _transform_event_block as _transform_event_block
from ._common import _locate_named_block as _locate_named_block
from ._common import _replace_named_block as _replace_named_block
from ._common import _gui_widget_depth1_text as _gui_widget_depth1_text
from ._common import _patch_named_block as _patch_named_block
from ._common import _v303_guard_sov_rb as _v303_guard_sov_rb
from ._common import _v303_wrap_leader_role as _v303_wrap_leader_role
from ._common import _v304_wrap_leader_role as _v304_wrap_leader_role
from .core_engine import (
    DLC_ENTITY_ZERO_STUBS as DLC_ENTITY_ZERO_STUBS,
    BROKEN_DLC_MUSIC_FILES as BROKEN_DLC_MUSIC_FILES,
    DISABLED_MUSIC_STUB as DISABLED_MUSIC_STUB,
    POWER_GRID_TECHS as POWER_GRID_TECHS,
    ENG_ILLEGAL_APOSTROPHE_KEYS as ENG_ILLEGAL_APOSTROPHE_KEYS,
    UNEMP_OLD_BLOCK as UNEMP_OLD_BLOCK,
    UNEMP_NEW_BLOCK as UNEMP_NEW_BLOCK,
    _patch_dh_on_daily as _patch_dh_on_daily,
    _verify_dh_on_daily as _verify_dh_on_daily,
    _patch_dh_on_startup as _patch_dh_on_startup,
    _verify_dh_on_startup as _verify_dh_on_startup,
    _patch_diplo_action_sgui as _patch_diplo_action_sgui,
    _verify_diplo_action_sgui as _verify_diplo_action_sgui,
    _patch_broken_yml_files as _patch_broken_yml_files,
    _verify_broken_yml_files as _verify_broken_yml_files,
    _patch_tech_tree_errors as _patch_tech_tree_errors,
    _verify_tech_tree_errors as _verify_tech_tree_errors,
    _patch_broken_dlc_music as _patch_broken_dlc_music,
    _verify_broken_dlc_music as _verify_broken_dlc_music,
    _patch_state_modifiers_gfx as _patch_state_modifiers_gfx,
    _verify_state_modifiers_gfx as _verify_state_modifiers_gfx,
    _patch_dlc_entity_stubs as _patch_dlc_entity_stubs,
    _verify_dlc_entity_stubs as _verify_dlc_entity_stubs,
    _patch_bonus_runtime_collisions as _patch_bonus_runtime_collisions,
    _verify_bonus_runtime_collisions as _verify_bonus_runtime_collisions,
    AIRCRAFT_MISSING_NODE_RULES as AIRCRAFT_MISSING_NODE_RULES,
    ENTITY_MISSING_NODE_STRIP_RULES as ENTITY_MISSING_NODE_STRIP_RULES,
    ENTITY_MISSING_NODE_REMAP_RULES as ENTITY_MISSING_NODE_REMAP_RULES,
    _patch_entity_missing_nodes as _patch_entity_missing_nodes,
    _verify_entity_missing_nodes as _verify_entity_missing_nodes,
    _patch_aircraft_missing_nodes as _patch_aircraft_missing_nodes,
    _verify_aircraft_missing_nodes as _verify_aircraft_missing_nodes,
    FACTION_MANIFEST_TARGETS as FACTION_MANIFEST_TARGETS,
    DISABLED_DUPLICATE_BASE_FORMABLES as DISABLED_DUPLICATE_BASE_FORMABLES,
    _patch_factions_120_rules_and_manifests as _patch_factions_120_rules_and_manifests,
    _verify_factions_120_rules_and_manifests as _verify_factions_120_rules_and_manifests,
    _patch_base_tag_typos_and_formable_dups as _patch_base_tag_typos_and_formable_dups,
    _verify_base_tag_typos_and_formable_dups as _verify_base_tag_typos_and_formable_dups,
    V230_NAVAL_AIR_UPKEEP_ANCHOR as V230_NAVAL_AIR_UPKEEP_ANCHOR,
    V230_NAVAL_AIR_UPKEEP_BLOCK as V230_NAVAL_AIR_UPKEEP_BLOCK,
    V251_NAVAL_AIR_FLOOR_OLD as V251_NAVAL_AIR_FLOOR_OLD,
    V251_NAVAL_AIR_FLOOR_NEW as V251_NAVAL_AIR_FLOOR_NEW,
    V251_NAVAL_AIR_WAR_MULT_OLD as V251_NAVAL_AIR_WAR_MULT_OLD,
    V251_NAVAL_AIR_WAR_MULT_NEW as V251_NAVAL_AIR_WAR_MULT_NEW,
    _patch_v230_naval_air_money_upkeep as _patch_v230_naval_air_money_upkeep,
    _verify_v230_naval_air_money_upkeep as _verify_v230_naval_air_money_upkeep,
    V230_POSTWAR_FISCAL_DECISIONS as V230_POSTWAR_FISCAL_DECISIONS,
    _patch_v230_postwar_fiscal_decisions as _patch_v230_postwar_fiscal_decisions,
    _verify_v230_postwar_fiscal_decisions as _verify_v230_postwar_fiscal_decisions,
    V241_MM_STATE_OLD as V241_MM_STATE_OLD,
    V241_MM_STATE_NEW as V241_MM_STATE_NEW,
    V241_MM_WAR_OLD as V241_MM_WAR_OLD,
    V241_MM_WAR_NEW as V241_MM_WAR_NEW,
    _patch_v241_map_modes_debounce as _patch_v241_map_modes_debounce,
    _verify_v241_map_modes_debounce as _verify_v241_map_modes_debounce,
    V241_SCRIPT_ENUM_EQUIPMENT_TOKENS as V241_SCRIPT_ENUM_EQUIPMENT_TOKENS,
    V280_SCRIPT_ENUM_EQUIPMENT_TOKENS as V280_SCRIPT_ENUM_EQUIPMENT_TOKENS,
    ALL_SCRIPT_ENUM_EQUIPMENT_TOKENS as ALL_SCRIPT_ENUM_EQUIPMENT_TOKENS,
    _patch_v241_script_enums_equipment as _patch_v241_script_enums_equipment,
    _verify_v241_script_enums_equipment as _verify_v241_script_enums_equipment,
    V250_MONEY_TT_SPECS as V250_MONEY_TT_SPECS,
    V280_MONEY_TT_NUCLEAR_SPECS as V280_MONEY_TT_NUCLEAR_SPECS,
    _patch_v250_money_tooltip_navy_air as _patch_v250_money_tooltip_navy_air,
    _verify_v250_money_tooltip_navy_air as _verify_v250_money_tooltip_navy_air,
    V250_LOANS_CLAMP_MARKER as V250_LOANS_CLAMP_MARKER,
    V250_LOANS_CLAMP_OLD as V250_LOANS_CLAMP_OLD,
    V250_LOANS_CLAMP_NEW as V250_LOANS_CLAMP_NEW,
    _patch_v250_clamp_current_loans_sum as _patch_v250_clamp_current_loans_sum,
    _verify_v250_clamp_current_loans_sum as _verify_v250_clamp_current_loans_sum,
    V251_CCV_FACILITY_OLD as V251_CCV_FACILITY_OLD,
    V251_CCV_FACILITY_NEW as V251_CCV_FACILITY_NEW,
    V251_TOPBAR_BG_OLD as V251_TOPBAR_BG_OLD,
    V251_TOPBAR_BG_NEW as V251_TOPBAR_BG_NEW,
    V251_TOPBAR_TXT_OLD as V251_TOPBAR_TXT_OLD,
    V251_TOPBAR_TXT_NEW as V251_TOPBAR_TXT_NEW,
    _patch_v251_special_projects_gui_unlock as _patch_v251_special_projects_gui_unlock,
    _verify_v251_special_projects_gui_unlock as _verify_v251_special_projects_gui_unlock,
    V301_SPY_OPS_MARKER_EFF as V301_SPY_OPS_MARKER_EFF,
    V301_SPY_OPS_MARKER_STRAT as V301_SPY_OPS_MARKER_STRAT,
    V301_SPY_SYNC_TOKENS as V301_SPY_SYNC_TOKENS,
    _patch_v301_spy_collab_ai as _patch_v301_spy_collab_ai,
    _verify_v301_spy_collab_ai as _verify_v301_spy_collab_ai,
    V301_COMPLIANCE_MP_MARKER as V301_COMPLIANCE_MP_MARKER,
    _patch_v301_compliance_manpower as _patch_v301_compliance_manpower,
    _verify_v301_compliance_manpower as _verify_v301_compliance_manpower,
    _patch_v302_missing_mosin_wav as _patch_v302_missing_mosin_wav,
    _verify_v302_missing_mosin_wav as _verify_v302_missing_mosin_wav,
    V303_PROD_AIR_OLD as V303_PROD_AIR_OLD,
    V303_PROD_AIR_NEW as V303_PROD_AIR_NEW,
    _patch_v303_production_air_stray_enable as _patch_v303_production_air_stray_enable,
    _verify_v303_production_air_stray_enable as _verify_v303_production_air_stray_enable,
    V303_CABINET_LOC_SPECS as V303_CABINET_LOC_SPECS,
    V303_HAN_FUJU_OLD as V303_HAN_FUJU_OLD,
    V303_HAN_FUJU_NEW as V303_HAN_FUJU_NEW,
    V303_RESERVES_RES_OLD as V303_RESERVES_RES_OLD,
    V303_RESERVES_RES_NEW as V303_RESERVES_RES_NEW,
    V303_SOV_RB_RE as V303_SOV_RB_RE,
    _patch_v303_runtime_error_guards as _patch_v303_runtime_error_guards,
    _verify_v303_runtime_error_guards as _verify_v303_runtime_error_guards,
    V304_LEADER_ROLE_SPECS as V304_LEADER_ROLE_SPECS,
    _V304_ITA_TSOL_OLD as _V304_ITA_TSOL_OLD,
    _V304_ITA_TSOL_NEW as _V304_ITA_TSOL_NEW,
    _V304_PHI_QUEZON_OLD as _V304_PHI_QUEZON_OLD,
    _V304_PHI_QUEZON_NEW as _V304_PHI_QUEZON_NEW,
    _patch_v304_live_runtime_and_portrait_fixes as _patch_v304_live_runtime_and_portrait_fixes,
    _verify_v304_live_runtime_and_portrait_fixes as _verify_v304_live_runtime_and_portrait_fixes,
)
from .characters_loc import (
    MAN_DYNAMIC_ADVISOR_CHARS as MAN_DYNAMIC_ADVISOR_CHARS,
    CHI_DYNAMIC_ADVISOR_CHARS as CHI_DYNAMIC_ADVISOR_CHARS,
    MAN_BROKEN_SMALL_SPRITES as MAN_BROKEN_SMALL_SPRITES,
    _patch_character_file as _patch_character_file,
    _patch_characters_small_portraits as _patch_characters_small_portraits,
    _verify_characters_small_portraits as _verify_characters_small_portraits,
    _patch_chief_executive_zh_loc as _patch_chief_executive_zh_loc,
    _verify_chief_executive_zh_loc as _verify_chief_executive_zh_loc,
    SPA_ZH_IDEA_REPLACEMENTS as SPA_ZH_IDEA_REPLACEMENTS,
    _patch_spa_zh_ideas as _patch_spa_zh_ideas,
    _verify_spa_zh_ideas as _verify_spa_zh_ideas,
    _AUTONOMY_REPLACE_LOC_PATCHES as _AUTONOMY_REPLACE_LOC_PATCHES,
    _patch_autonomy_replace_loc as _patch_autonomy_replace_loc,
    _verify_autonomy_replace_loc as _verify_autonomy_replace_loc,
    V230_SUBIDEOLOGY_INSERTIONS as V230_SUBIDEOLOGY_INSERTIONS,
    _patch_v230_curated_subideologies as _patch_v230_curated_subideologies,
    _verify_v230_curated_subideologies as _verify_v230_curated_subideologies,
    V250_BASE_COUNTRY_CHARACTERS as V250_BASE_COUNTRY_CHARACTERS,
    V250_CHAR_PATCH_MARKER as V250_CHAR_PATCH_MARKER,
    _patch_v250_base_country_characters as _patch_v250_base_country_characters,
    _verify_v250_base_country_characters as _verify_v250_base_country_characters,
    V280_BASE_COUNTRY_CHARACTERS as V280_BASE_COUNTRY_CHARACTERS,
    V280_CHAR_PATCH_MARKER as V280_CHAR_PATCH_MARKER,
    _patch_v280_base_country_characters as _patch_v280_base_country_characters,
    _verify_v280_base_country_characters as _verify_v280_base_country_characters,
    V300_BASE_COUNTRY_CHARACTERS as V300_BASE_COUNTRY_CHARACTERS,
    V300_CHAR_PATCH_MARKER as V300_CHAR_PATCH_MARKER,
    _patch_v300_base_country_characters as _patch_v300_base_country_characters,
    _verify_v300_base_country_characters as _verify_v300_base_country_characters,
    V301_COLONIAL_GOVERNORS as V301_COLONIAL_GOVERNORS,
    V301_GOV_PATCH_MARKER as V301_GOV_PATCH_MARKER,
    _patch_v301_colonial_governors as _patch_v301_colonial_governors,
    _verify_v301_colonial_governors as _verify_v301_colonial_governors,
    V302_SWI_PRESIDENTS as V302_SWI_PRESIDENTS,
    V302_SWI_MARKER as V302_SWI_MARKER,
    _patch_v302_swi_presidents as _patch_v302_swi_presidents,
    _verify_v302_swi_presidents as _verify_v302_swi_presidents,
    V303_LEADER_ROLE_SPECS as V303_LEADER_ROLE_SPECS,
    _patch_v303_duplicate_country_leader_role_guards as _patch_v303_duplicate_country_leader_role_guards,
    _verify_v303_duplicate_country_leader_role_guards as _verify_v303_duplicate_country_leader_role_guards,
)
from .germany_europe import (
    _patch_bormann_act2_available as _patch_bormann_act2_available,
    _verify_bormann_act2_available as _verify_bormann_act2_available,
    _patch_anschluss_historical_peace as _patch_anschluss_historical_peace,
    _verify_anschluss_historical_peace as _verify_anschluss_historical_peace,
    _AUS_CORE_STATES_1933 as _AUS_CORE_STATES_1933,
    _patch_v210_europe_and_act2_fixes as _patch_v210_europe_and_act2_fixes,
    _verify_v210_europe_and_act2_fixes as _verify_v210_europe_and_act2_fixes,
    _patch_v221_europe_barbarossa_and_greece as _patch_v221_europe_barbarossa_and_greece,
    _verify_v221_europe_barbarossa_and_greece as _verify_v221_europe_barbarossa_and_greece,
    V301_BUL_COUP_MARKER as V301_BUL_COUP_MARKER,
    _patch_v301_bul_coup_guard as _patch_v301_bul_coup_guard,
    _verify_v301_bul_coup_guard as _verify_v301_bul_coup_guard,
    _patch_v302_ger_events_schleicher_weserubung_danube as _patch_v302_ger_events_schleicher_weserubung_danube,
    _verify_v302_ger_events_schleicher_weserubung_danube as _verify_v302_ger_events_schleicher_weserubung_danube,
    _patch_v302_war_room_pre1946_and_barbarossa_loops as _patch_v302_war_room_pre1946_and_barbarossa_loops,
    _verify_v302_war_room_pre1946_and_barbarossa_loops as _verify_v302_war_room_pre1946_and_barbarossa_loops,
    _patch_v302_fin_bul_cobelligerent_and_marionettenstaat as _patch_v302_fin_bul_cobelligerent_and_marionettenstaat,
    _verify_v302_fin_bul_cobelligerent_and_marionettenstaat as _verify_v302_fin_bul_cobelligerent_and_marionettenstaat,
    V302_GER_RKS_MARKER as V302_GER_RKS_MARKER,
    _V302_ROS_STATES as _V302_ROS_STATES,
    _V302_RUK_AVAIL_STATES as _V302_RUK_AVAIL_STATES,
    _V302_RUK_STATES as _V302_RUK_STATES,
    _patch_v302_ger_rks_formation as _patch_v302_ger_rks_formation,
    _verify_v302_ger_rks_formation as _verify_v302_ger_rks_formation,
    _patch_v302_ger_ss_heavy_armor_company as _patch_v302_ger_ss_heavy_armor_company,
    _verify_v302_ger_ss_heavy_armor_company as _verify_v302_ger_ss_heavy_armor_company,
    V303_DEN_STRAITS_PAIRS as V303_DEN_STRAITS_PAIRS,
    _patch_v303_danish_straits_overlord_guard as _patch_v303_danish_straits_overlord_guard,
    _verify_v303_danish_straits_overlord_guard as _verify_v303_danish_straits_overlord_guard,
    V303_OCC_GER_PAIRS as V303_OCC_GER_PAIRS,
    V303_OCC_RKS_OLD as V303_OCC_RKS_OLD,
    V303_OCC_RKS_NEW as V303_OCC_RKS_NEW,
    _patch_v303_ger_rks_occ_law_and_telemetry as _patch_v303_ger_rks_occ_law_and_telemetry,
    _verify_v303_ger_rks_occ_law_and_telemetry as _verify_v303_ger_rks_occ_law_and_telemetry,
    V303_LOOP_OA_OLD as V303_LOOP_OA_OLD,
    V303_LOOP_OA_NEW as V303_LOOP_OA_NEW,
    V303_LOOP_WR_PAIRS as V303_LOOP_WR_PAIRS,
    _patch_v303_mbf_barbarossa_groza_exclusions as _patch_v303_mbf_barbarossa_groza_exclusions,
    _verify_v303_mbf_barbarossa_groza_exclusions as _verify_v303_mbf_barbarossa_groza_exclusions,
    V303_FIN_WW12_OLD as V303_FIN_WW12_OLD,
    V303_FIN_WW12_NEW as V303_FIN_WW12_NEW,
    V303_FIN_CW1_OLD as V303_FIN_CW1_OLD,
    V303_FIN_CW1_NEW as V303_FIN_CW1_NEW,
    _patch_v303_fin_winter_and_continuation_war as _patch_v303_fin_winter_and_continuation_war,
    _verify_v303_fin_winter_and_continuation_war as _verify_v303_fin_winter_and_continuation_war,
    V303_GER_PBM_SLO_PAIRS as V303_GER_PBM_SLO_PAIRS,
    _patch_v303_ger_pbm_slo_nonbelligerent_rules as _patch_v303_ger_pbm_slo_nonbelligerent_rules,
    _verify_v303_ger_pbm_slo_nonbelligerent_rules as _verify_v303_ger_pbm_slo_nonbelligerent_rules,
)
from .allies_west import (
    _patch_scw_faction_lock as _patch_scw_faction_lock,
    _verify_scw_faction_lock as _verify_scw_faction_lock,
    _SCW_RESIDUAL_NOT_RE as _SCW_RESIDUAL_NOT_RE,
    _patch_scw_residual_not_guards as _patch_scw_residual_not_guards,
    _verify_scw_residual_not_guards as _verify_scw_residual_not_guards,
    _patch_v220_colonial_events as _patch_v220_colonial_events,
    _verify_v220_colonial_events as _verify_v220_colonial_events,
    V250_RECALL_OLD as V250_RECALL_OLD,
    V250_RECALL_V250_PATCHED as V250_RECALL_V250_PATCHED,
    V250_RECALL_NEW as V250_RECALL_NEW,
    V250_NAVY_CARRIER_OLD as V250_NAVY_CARRIER_OLD,
    V250_NAVY_CARRIER_NEW as V250_NAVY_CARRIER_NEW,
    V250_CASE_FIX_SPECS as V250_CASE_FIX_SPECS,
    _patch_v250_case_recall_and_navy_policy as _patch_v250_case_recall_and_navy_policy,
    _verify_v250_case_recall_and_navy_policy as _verify_v250_case_recall_and_navy_policy,
    _patch_v302_vichy_case_anton_and_neutrality as _patch_v302_vichy_case_anton_and_neutrality,
    _verify_v302_vichy_case_anton_and_neutrality as _verify_v302_vichy_case_anton_and_neutrality,
    _patch_v302_usa_trinity_test_site as _patch_v302_usa_trinity_test_site,
    _verify_v302_usa_trinity_test_site as _verify_v302_usa_trinity_test_site,
    V303_FRA_HUNK_2A_OLD as V303_FRA_HUNK_2A_OLD,
    V303_FRA_HUNK_2A_NEW as V303_FRA_HUNK_2A_NEW,
    V303_FRA_HUNK_2B_OLD as V303_FRA_HUNK_2B_OLD,
    V303_FRA_HUNK_2B_NEW as V303_FRA_HUNK_2B_NEW,
    V303_FRA_HUNK_2C_OLD as V303_FRA_HUNK_2C_OLD,
    V303_FRA_HUNK_2C_NEW as V303_FRA_HUNK_2C_NEW,
    V303_FRA_MORDACQ_OLD as V303_FRA_MORDACQ_OLD,
    V303_FRA_MORDACQ_NEW as V303_FRA_MORDACQ_NEW,
    _patch_v303_vichy_neutrality_and_mbf as _patch_v303_vichy_neutrality_and_mbf,
    _verify_v303_vichy_neutrality_and_mbf as _verify_v303_vichy_neutrality_and_mbf,
    V303_GER_ANTON_OLD as V303_GER_ANTON_OLD,
    V303_GER_ANTON_NEW as V303_GER_ANTON_NEW,
    _patch_v303_fall_anton_mbf_neighbor as _patch_v303_fall_anton_mbf_neighbor,
    _verify_v303_fall_anton_mbf_neighbor as _verify_v303_fall_anton_mbf_neighbor,
    V303_PRU_PAIRS as V303_PRU_PAIRS,
    _patch_v303_ecu_pru_bilateral_war as _patch_v303_ecu_pru_bilateral_war,
    _verify_v303_ecu_pru_bilateral_war as _verify_v303_ecu_pru_bilateral_war,
)
from .soviet_med import (
    _patch_sov_aircraft_crash_node as _patch_sov_aircraft_crash_node,
    _verify_sov_aircraft_crash_node as _verify_sov_aircraft_crash_node,
    V241_SOV_AT_LOC_OLD as V241_SOV_AT_LOC_OLD,
    V241_SOV_AT_LOC_NEW as V241_SOV_AT_LOC_NEW,
    _patch_v241_sov_antitank_oob as _patch_v241_sov_antitank_oob,
    _verify_v241_sov_antitank_oob as _verify_v241_sov_antitank_oob,
    V241_SOV_ECON_GATE_OLD as V241_SOV_ECON_GATE_OLD,
    V241_SOV_ECON_GATE_NEW as V241_SOV_ECON_GATE_NEW,
    _patch_v241_sov_econ_policy_unlock as _patch_v241_sov_econ_policy_unlock,
    _verify_v241_sov_econ_policy_unlock as _verify_v241_sov_econ_policy_unlock,
    V301_EGY_FLIP_MARKER as V301_EGY_FLIP_MARKER,
    _patch_v301_egy_flip_guard as _patch_v301_egy_flip_guard,
    _verify_v301_egy_flip_guard as _verify_v301_egy_flip_guard,
    _patch_v302_sov_events_and_nuke_test as _patch_v302_sov_events_and_nuke_test,
    _verify_v302_sov_events_and_nuke_test as _verify_v302_sov_events_and_nuke_test,
    _patch_v302_atrocity_5b_or_guard as _patch_v302_atrocity_5b_or_guard,
    _verify_v302_atrocity_5b_or_guard as _verify_v302_atrocity_5b_or_guard,
    _patch_v302_sov_decisions_persia_and_lit_claims as _patch_v302_sov_decisions_persia_and_lit_claims,
    _verify_v302_sov_decisions_persia_and_lit_claims as _verify_v302_sov_decisions_persia_and_lit_claims,
    V303_SOV_MR1_OLD as V303_SOV_MR1_OLD,
    V303_SOV_MR1_NEW as V303_SOV_MR1_NEW,
    V303_ITA_GRE_OLD as V303_ITA_GRE_OLD,
    V303_ITA_GRE_NEW as V303_ITA_GRE_NEW,
    _patch_v303_axis_sov_pol_and_ita_gre_timing as _patch_v303_axis_sov_pol_and_ita_gre_timing,
    _verify_v303_axis_sov_pol_and_ita_gre_timing as _verify_v303_axis_sov_pol_and_ita_gre_timing,
)
from .east_asia import (
    _patch_chi_executive_yuan_title as _patch_chi_executive_yuan_title,
    _verify_chi_executive_yuan_title as _verify_chi_executive_yuan_title,
    _JAP_COLLAB_DISABLED_DECISIONS as _JAP_COLLAB_DISABLED_DECISIONS,
    _JAP_RNG_SCOPE_OLD as _JAP_RNG_SCOPE_OLD,
    _JAP_RNG_SCOPE_NEW as _JAP_RNG_SCOPE_NEW,
    _patch_jap_collab_decisions_and_rng_scope as _patch_jap_collab_decisions_and_rng_scope,
    _verify_jap_collab_decisions_and_rng_scope as _verify_jap_collab_decisions_and_rng_scope,
    _patch_v221_eastasia_fixes as _patch_v221_eastasia_fixes,
    _verify_v221_eastasia_fixes as _verify_v221_eastasia_fixes,
    V301_ETS_PATCH_MARKER as V301_ETS_PATCH_MARKER,
    _patch_v301_ets_khotan_scope as _patch_v301_ets_khotan_scope,
    _verify_v301_ets_khotan_scope as _verify_v301_ets_khotan_scope,
    _patch_v302_men_assembly_date_guard as _patch_v302_men_assembly_date_guard,
    _verify_v302_men_assembly_date_guard as _verify_v302_men_assembly_date_guard,
    V302_SARAWAK_CN_FILES as V302_SARAWAK_CN_FILES,
    _patch_v302_sarawak_cn_unification as _patch_v302_sarawak_cn_unification,
    _verify_v302_sarawak_cn_unification as _verify_v302_sarawak_cn_unification,
    _patch_v302_jap_hakko_ichiu_ai_weight as _patch_v302_jap_hakko_ichiu_ai_weight,
    _verify_v302_jap_hakko_ichiu_ai_weight as _verify_v302_jap_hakko_ichiu_ai_weight,
    V303_JAP_INDO2_OLD as V303_JAP_INDO2_OLD,
    V303_JAP_INDO2_NEW as V303_JAP_INDO2_NEW,
    _patch_v303_jap_indochina_vin_clean_peace as _patch_v303_jap_indochina_vin_clean_peace,
    _verify_v303_jap_indochina_vin_clean_peace as _verify_v303_jap_indochina_vin_clean_peace,
    V303_CHI_FUJ_OLD as V303_CHI_FUJ_OLD,
    V303_CHI_FUJ_NEW as V303_CHI_FUJ_NEW,
    _patch_v303_chi_fujian_isolation as _patch_v303_chi_fujian_isolation,
    _verify_v303_chi_fujian_isolation as _verify_v303_chi_fujian_isolation,
)
from .v310_wave0 import (
    apply_v310_wave0_patches as apply_v310_wave0_patches,
    verify_v310_wave0_patches as verify_v310_wave0_patches,
    _patch_v310_dh_on_daily_unemployment_dirty_flag as _patch_v310_dh_on_daily_unemployment_dirty_flag,
    _verify_v310_dh_on_daily_unemployment_dirty_flag as _verify_v310_dh_on_daily_unemployment_dirty_flag,
    _patch_v310_jap_advisor_owner_scope as _patch_v310_jap_advisor_owner_scope,
    _verify_v310_jap_advisor_owner_scope as _verify_v310_jap_advisor_owner_scope,
    _patch_v310_occupation_laws_manpower as _patch_v310_occupation_laws_manpower,
    _verify_v310_occupation_laws_manpower as _verify_v310_occupation_laws_manpower,
    _patch_v310_united_nations_shared_mount as _patch_v310_united_nations_shared_mount,
    _verify_v310_united_nations_shared_mount as _verify_v310_united_nations_shared_mount,
    _patch_v310_bul_scripted_triggers_rename as _patch_v310_bul_scripted_triggers_rename,
    _verify_v310_bul_scripted_triggers_rename as _verify_v310_bul_scripted_triggers_rename,
    _patch_v310_dead_base_focus_bridges as _patch_v310_dead_base_focus_bridges,
    _verify_v310_dead_base_focus_bridges as _verify_v310_dead_base_focus_bridges,
    _patch_v310_hun_spa_deputy_layout_dirty as _patch_v310_hun_spa_deputy_layout_dirty,
    _verify_v310_hun_spa_deputy_layout_dirty as _verify_v310_hun_spa_deputy_layout_dirty,
)



# ---------------------------------------------------------------------------
# Public API (called by tools/build_standalone_release.py)
# ---------------------------------------------------------------------------

from .v320_overhaul import (
    apply_v320_overhaul_patches as apply_v320_overhaul_patches,
    verify_v320_overhaul_patches as verify_v320_overhaul_patches,
)
from .v401_fixes import (
    apply_v401_fix_patches as apply_v401_fix_patches,
    verify_v401_fix_patches as verify_v401_fix_patches,
)
from .puppet_unification import (
    apply_puppet_unification_patches as apply_puppet_unification_patches,
    verify_puppet_unification_patches as verify_puppet_unification_patches,
)


def apply_all_base_patches(out_mod: Path) -> int:
    """Apply all v3.0.3 DH-base surgical patches (1..70) idempotently. Returns count of modified/created files."""
    out_mod = Path(out_mod)
    if not out_mod.is_dir():
        return 0
    total = 0
    total += _patch_dh_on_daily(out_mod)
    total += _patch_dh_on_startup(out_mod)
    # NOTE [v2.1.1 P0-4]: Intentionally DO NOT patch _Diplomatic_action_scripted_gui.txt;
    # removing context_type = diplomatic_action causes HOI4 to default to player_context
    # with no visible trigger, pinning the War Room Intel panel permanently over topbar and breaking Esc.
    total += _patch_broken_yml_files(out_mod)
    total += _patch_tech_tree_errors(out_mod)
    total += _patch_broken_dlc_music(out_mod)
    total += _patch_state_modifiers_gfx(out_mod)
    total += _patch_dlc_entity_stubs(out_mod)
    total += _patch_characters_small_portraits(out_mod)
    total += _patch_bonus_runtime_collisions(out_mod)
    total += _patch_chi_executive_yuan_title(out_mod)
    total += _patch_chief_executive_zh_loc(out_mod)
    total += _patch_bormann_act2_available(out_mod)
    total += _patch_sov_aircraft_crash_node(out_mod)
    total += _patch_anschluss_historical_peace(out_mod)
    total += _patch_scw_faction_lock(out_mod)
    total += _patch_entity_missing_nodes(out_mod)
    total += _patch_spa_zh_ideas(out_mod)
    total += _patch_scw_residual_not_guards(out_mod)
    total += _patch_factions_120_rules_and_manifests(out_mod)
    total += _patch_base_tag_typos_and_formable_dups(out_mod)
    total += _patch_jap_collab_decisions_and_rng_scope(out_mod)
    total += _patch_v210_europe_and_act2_fixes(out_mod)
    total += _patch_autonomy_replace_loc(out_mod)
    total += _patch_v220_colonial_events(out_mod)
    total += _patch_v221_europe_barbarossa_and_greece(out_mod)
    total += _patch_v221_eastasia_fixes(out_mod)
    total += _patch_v230_curated_subideologies(out_mod)
    total += _patch_v230_naval_air_money_upkeep(out_mod)
    total += _patch_v230_postwar_fiscal_decisions(out_mod)
    total += _patch_v241_map_modes_debounce(out_mod)
    total += _patch_v241_script_enums_equipment(out_mod)
    total += _patch_v241_sov_antitank_oob(out_mod)
    total += _patch_v241_sov_econ_policy_unlock(out_mod)
    total += _patch_v250_money_tooltip_navy_air(out_mod)
    total += _patch_v250_clamp_current_loans_sum(out_mod)
    total += _patch_v250_base_country_characters(out_mod)
    total += _patch_v250_case_recall_and_navy_policy(out_mod)
    total += _patch_v251_special_projects_gui_unlock(out_mod)
    total += _patch_v280_base_country_characters(out_mod)
    total += _patch_v300_base_country_characters(out_mod)
    total += _patch_v301_colonial_governors(out_mod)
    total += _patch_v301_ets_khotan_scope(out_mod)
    total += _patch_v301_spy_collab_ai(out_mod)
    total += _patch_v301_compliance_manpower(out_mod)
    total += _patch_v301_egy_flip_guard(out_mod)
    total += _patch_v301_bul_coup_guard(out_mod)
    total += _patch_v302_sov_events_and_nuke_test(out_mod)
    total += _patch_v302_atrocity_5b_or_guard(out_mod)
    total += _patch_v302_swi_presidents(out_mod)
    total += _patch_v302_missing_mosin_wav(out_mod)
    total += _patch_v302_men_assembly_date_guard(out_mod)
    total += _patch_v302_sarawak_cn_unification(out_mod)
    total += _patch_v302_ger_events_schleicher_weserubung_danube(out_mod)
    total += _patch_v302_sov_decisions_persia_and_lit_claims(out_mod)
    total += _patch_v302_war_room_pre1946_and_barbarossa_loops(out_mod)
    total += _patch_v302_vichy_case_anton_and_neutrality(out_mod)
    total += _patch_v302_fin_bul_cobelligerent_and_marionettenstaat(out_mod)
    total += _patch_v302_ger_rks_formation(out_mod)
    total += _patch_v302_ger_ss_heavy_armor_company(out_mod)
    total += _patch_v302_usa_trinity_test_site(out_mod)
    total += _patch_v302_jap_hakko_ichiu_ai_weight(out_mod)
    total += _patch_v303_danish_straits_overlord_guard(out_mod)
    total += _patch_v303_vichy_neutrality_and_mbf(out_mod)
    total += _patch_v303_fall_anton_mbf_neighbor(out_mod)
    total += _patch_v303_ger_rks_occ_law_and_telemetry(out_mod)
    total += _patch_v303_mbf_barbarossa_groza_exclusions(out_mod)
    total += _patch_v303_fin_winter_and_continuation_war(out_mod)
    total += _patch_v303_ger_pbm_slo_nonbelligerent_rules(out_mod)
    total += _patch_v303_ecu_pru_bilateral_war(out_mod)
    total += _patch_v303_jap_indochina_vin_clean_peace(out_mod)
    total += _patch_v303_chi_fujian_isolation(out_mod)
    total += _patch_v303_axis_sov_pol_and_ita_gre_timing(out_mod)
    total += _patch_v303_production_air_stray_enable(out_mod)
    total += _patch_v303_runtime_error_guards(out_mod)
    total += _patch_v303_duplicate_country_leader_role_guards(out_mod)
    total += _patch_v304_live_runtime_and_portrait_fixes(out_mod)
    total += apply_v310_wave0_patches(out_mod)
    total += apply_v320_overhaul_patches(out_mod)
    total += apply_v401_fix_patches(out_mod)
    total += apply_puppet_unification_patches(out_mod)
    return total


def verify_all_base_patches(out_mod: Path) -> list[str]:
    """Verify every applicable v3.0.3 DH-base patch (1..70) is intact. Returns list of error messages (empty = PASS)."""
    out_mod = Path(out_mod)
    if not out_mod.is_dir():
        return []
    errs: list[str] = []
    errs.extend(_verify_dh_on_daily(out_mod))
    errs.extend(_verify_dh_on_startup(out_mod))
    errs.extend(_verify_broken_yml_files(out_mod))
    errs.extend(_verify_tech_tree_errors(out_mod))
    errs.extend(_verify_broken_dlc_music(out_mod))
    errs.extend(_verify_state_modifiers_gfx(out_mod))
    errs.extend(_verify_dlc_entity_stubs(out_mod))
    errs.extend(_verify_characters_small_portraits(out_mod))
    errs.extend(_verify_bonus_runtime_collisions(out_mod))
    errs.extend(_verify_chi_executive_yuan_title(out_mod))
    errs.extend(_verify_chief_executive_zh_loc(out_mod))
    errs.extend(_verify_bormann_act2_available(out_mod))
    errs.extend(_verify_sov_aircraft_crash_node(out_mod))
    errs.extend(_verify_anschluss_historical_peace(out_mod))
    errs.extend(_verify_scw_faction_lock(out_mod))
    errs.extend(_verify_entity_missing_nodes(out_mod))
    errs.extend(_verify_spa_zh_ideas(out_mod))
    errs.extend(_verify_scw_residual_not_guards(out_mod))
    errs.extend(_verify_factions_120_rules_and_manifests(out_mod))
    errs.extend(_verify_base_tag_typos_and_formable_dups(out_mod))
    errs.extend(_verify_jap_collab_decisions_and_rng_scope(out_mod))
    errs.extend(_verify_v210_europe_and_act2_fixes(out_mod))
    errs.extend(_verify_autonomy_replace_loc(out_mod))
    errs.extend(_verify_v220_colonial_events(out_mod))
    errs.extend(_verify_v221_europe_barbarossa_and_greece(out_mod))
    errs.extend(_verify_v221_eastasia_fixes(out_mod))
    errs.extend(_verify_v230_curated_subideologies(out_mod))
    errs.extend(_verify_v230_naval_air_money_upkeep(out_mod))
    errs.extend(_verify_v230_postwar_fiscal_decisions(out_mod))
    errs.extend(_verify_v241_map_modes_debounce(out_mod))
    errs.extend(_verify_v241_script_enums_equipment(out_mod))
    errs.extend(_verify_v241_sov_antitank_oob(out_mod))
    errs.extend(_verify_v241_sov_econ_policy_unlock(out_mod))
    errs.extend(_verify_v250_money_tooltip_navy_air(out_mod))
    errs.extend(_verify_v250_clamp_current_loans_sum(out_mod))
    errs.extend(_verify_v250_base_country_characters(out_mod))
    errs.extend(_verify_v250_case_recall_and_navy_policy(out_mod))
    errs.extend(_verify_v251_special_projects_gui_unlock(out_mod))
    errs.extend(_verify_v280_base_country_characters(out_mod))
    errs.extend(_verify_v300_base_country_characters(out_mod))
    errs.extend(_verify_v301_colonial_governors(out_mod))
    errs.extend(_verify_v301_ets_khotan_scope(out_mod))
    errs.extend(_verify_v301_spy_collab_ai(out_mod))
    errs.extend(_verify_v301_compliance_manpower(out_mod))
    errs.extend(_verify_v301_egy_flip_guard(out_mod))
    errs.extend(_verify_v301_bul_coup_guard(out_mod))
    errs.extend(_verify_v302_sov_events_and_nuke_test(out_mod))
    errs.extend(_verify_v302_atrocity_5b_or_guard(out_mod))
    errs.extend(_verify_v302_swi_presidents(out_mod))
    errs.extend(_verify_v302_missing_mosin_wav(out_mod))
    errs.extend(_verify_v302_men_assembly_date_guard(out_mod))
    errs.extend(_verify_v302_sarawak_cn_unification(out_mod))
    errs.extend(_verify_v302_ger_events_schleicher_weserubung_danube(out_mod))
    errs.extend(_verify_v302_sov_decisions_persia_and_lit_claims(out_mod))
    errs.extend(_verify_v302_war_room_pre1946_and_barbarossa_loops(out_mod))
    errs.extend(_verify_v302_vichy_case_anton_and_neutrality(out_mod))
    errs.extend(_verify_v302_fin_bul_cobelligerent_and_marionettenstaat(out_mod))
    errs.extend(_verify_v302_ger_rks_formation(out_mod))
    errs.extend(_verify_v302_ger_ss_heavy_armor_company(out_mod))
    errs.extend(_verify_v302_usa_trinity_test_site(out_mod))
    errs.extend(_verify_v302_jap_hakko_ichiu_ai_weight(out_mod))
    errs.extend(_verify_v303_danish_straits_overlord_guard(out_mod))
    errs.extend(_verify_v303_vichy_neutrality_and_mbf(out_mod))
    errs.extend(_verify_v303_fall_anton_mbf_neighbor(out_mod))
    errs.extend(_verify_v303_ger_rks_occ_law_and_telemetry(out_mod))
    errs.extend(_verify_v303_mbf_barbarossa_groza_exclusions(out_mod))
    errs.extend(_verify_v303_fin_winter_and_continuation_war(out_mod))
    errs.extend(_verify_v303_ger_pbm_slo_nonbelligerent_rules(out_mod))
    errs.extend(_verify_v303_ecu_pru_bilateral_war(out_mod))
    errs.extend(_verify_v303_jap_indochina_vin_clean_peace(out_mod))
    errs.extend(_verify_v303_chi_fujian_isolation(out_mod))
    errs.extend(_verify_v303_axis_sov_pol_and_ita_gre_timing(out_mod))
    errs.extend(_verify_v303_production_air_stray_enable(out_mod))
    errs.extend(_verify_v303_runtime_error_guards(out_mod))
    errs.extend(_verify_v303_duplicate_country_leader_role_guards(out_mod))
    errs.extend(_verify_v304_live_runtime_and_portrait_fixes(out_mod))
    errs.extend(verify_v310_wave0_patches(out_mod))
    errs.extend(verify_v320_overhaul_patches(out_mod))
    errs.extend(verify_v401_fix_patches(out_mod))
    errs.extend(verify_puppet_unification_patches(out_mod))
    return errs
