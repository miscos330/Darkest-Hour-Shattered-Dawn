"""Offline static validator for DH Germany Expanded (DHGE).

Checks path collisions, encoding/BOM, forbidden public words, brace balance,
controlled GER_focus.txt receipt integrity, ID uniqueness across Mod + DH,
focus graph integrity, GFX/event/idea/scripted references, DHGE_ prefix &
docs/DH_hooks.md whitelist compliance, EN/CN localisation parity, and
performance guardrails (no on_daily hooks).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import statistics
import struct
import sys
from collections import Counter
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
from _paths import DEFAULT_DH_CN_DIR, DEFAULT_DH_DIR, DEFAULT_GAME_DIR  # noqa: E402
from dds_header import has_wrong_length_field  # noqa: E402

DEFAULT_STANDALONE_BASE_DIR = PROJECT_ROOT / "release_standalone" / "ShatteredDawn"
MAX_SAFE_FOCUS_X = 46

from pdx_parser import (
    Node,
    check_brace_balance,
    children_of,
    first_scalar,
    get_nodes,
    parse_file,
    parse_text,
    strip_quotes,
    walk_nodes,
)

PREFIX = "DHGE_"
CONTROLLED_NW_STATE_WHITELIST = {
    "history/states/283-lanzhou.txt",
    "history/states/828-qingyang.txt",
    "history/states/920-gannan.txt",
    "history/states/744-guanzhong.txt",
    "history/states/756-qinling.txt",
}


def _load_bookmark_state_whitelist(filename: str) -> set[str]:
    fp = PROJECT_ROOT / "baseline" / filename
    if not fp.is_file():
        return set()
    try:
        data = json.loads(fp.read_text(encoding="utf-8"))
        return {str(k).lower() for k in data.get("states", {}).keys()}
    except Exception:
        return set()


BOOKMARK_1938_STATE_WHITELIST = _load_bookmark_state_whitelist("bookmark_1938_states.json")
BOOKMARK_1946_STATE_WHITELIST = _load_bookmark_state_whitelist("bookmark_1946_states.json")
BOOKMARK_1950_STATE_WHITELIST = _load_bookmark_state_whitelist("bookmark_1950_states.json")
ALLOWED_STATE_WHITELIST = (
    CONTROLLED_NW_STATE_WHITELIST
    | BOOKMARK_1938_STATE_WHITELIST
    | BOOKMARK_1946_STATE_WHITELIST
    | BOOKMARK_1950_STATE_WHITELIST
)
V11_QUALITY_TREES = {
    "DHGE_gsu_focus.txt",
    "DHGE_man_focus.txt",
    "DHGE_aus_focus.txt",
    "DHGE_cze_focus.txt",
    # v2.5.0 Danube overhaul trees meeting CN desc min>=40c & median>=70c
    "DHGE_hun_focus.txt",
    "DHGE_rom_focus.txt",
    "DHGE_yug_focus.txt",
}
V21_OVERHAUL_TREES = {
    "DHGE_china_collab_focus.txt",
    "DHGE_shared_colonial_modules.txt",
    "DHGE_sov_red_focus.txt",
    "DHGE_sov_white_focus.txt",
    "DHGE_tur_focus.txt",
    "DHGE_ita_focus.txt",
    "DHGE_prc_focus.txt",
    "DHGE_fra_focus.txt",
    "DHGE_eng_focus.txt",
    # v2.3.0: remaining 5 core major trees + 4 GER alternate-history trees (18 total)
    "DHGE_usa_focus.txt",
    "DHGE_jap_focus.txt",
    "DHGE_chi_focus.txt",
    "DHGE_pol_focus.txt",
    "DHGE_spa_focus.txt",
    "DHGE_wei_focus.txt",
    "DHGE_mil_focus.txt",
    "DHGE_sa_focus.txt",
    "DHGE_red_focus.txt",
    # v2.5.0: Danube 4 + Balkans/Finland/Baltics/New ALB/UKR/BLR + 2 shared modules (32 total)
    "DHGE_hun_focus.txt",
    "DHGE_rom_focus.txt",
    "DHGE_cze_focus.txt",
    "DHGE_yug_focus.txt",
    "DHGE_gre_focus.txt",
    "DHGE_finland_focus.txt",
    "DHGE_bul_focus.txt",
    "DHGE_aus_focus.txt",
    "DHGE_baltic_shared_focus.txt",
    "DHGE_alb_focus.txt",
    "DHGE_ukr_focus.txt",
    "DHGE_blr_focus.txt",
    "DHGE_shared_intermarium.txt",
    "DHGE_ger_vassal_shared_focus.txt",
    # v2.6.0: West Europe/Nordics/Neutrals (8) + Commonwealth (5) + regional (2) + shared modules (2) (49 total)
    "DHGE_swe_focus.txt",
    "DHGE_hol_focus.txt",
    "DHGE_bel_focus.txt",
    "DHGE_por_focus.txt",
    "DHGE_nor_focus.txt",
    "DHGE_den_focus.txt",
    "DHGE_swi_focus.txt",
    "DHGE_ire_focus.txt",
    "DHGE_can_focus.txt",
    "DHGE_ast_focus.txt",
    "DHGE_raj_focus.txt",
    "DHGE_saf_focus.txt",
    "DHGE_nzl_focus.txt",
    "DHGE_west_nordic_focus.txt",
    "DHGE_dominions_focus.txt",
    "DHGE_shared_nordic.txt",
    "DHGE_shared_commonwealth.txt",
    # v2.7.0: Americas (4 Tier 2A/2B + 4 new Tier 2C + latam regional + shared_pan_american = 10)
    #         + MENA/Colonial (3 Tier 2B + 3 new Tier 2C + mena_africa regional + shared_mena_oil = 8;
    #           DHGE_shared_colonial_modules.txt is already registered above) -> 67 total
    "DHGE_bra_focus.txt",
    "DHGE_arg_focus.txt",
    "DHGE_mex_focus.txt",
    "DHGE_chl_focus.txt",
    "DHGE_col_focus.txt",
    "DHGE_pru_focus.txt",
    "DHGE_ven_focus.txt",
    "DHGE_cub_focus.txt",
    "DHGE_latam_focus.txt",
    "DHGE_shared_pan_american.txt",
    "DHGE_per_focus.txt",
    "DHGE_egy_focus.txt",
    "DHGE_eth_focus.txt",
    "DHGE_irq_focus.txt",
    "DHGE_sau_focus.txt",
    "DHGE_afg_focus.txt",
    "DHGE_mena_africa_focus.txt",
    "DHGE_shared_mena_oil.txt",
    # v2.8.0: China (4 single-tree + 7 new Tier 2B/2C + warlords regional + shared_china_unification = 13;
    #         DHGE_china_collab_focus.txt is already registered above and now has 0 <=14d focuses)
    #         + SEA/East Asia (4 Tier 2A/2B incl. DEI+INS single-tree + 5 new Tier 2B/2C + asia regional = 10)
    #         -> 90 total
    "DHGE_man_focus.txt",
    "DHGE_nea_focus.txt",
    "DHGE_naj_focus.txt",
    "DHGE_gsu_focus.txt",
    "DHGE_shx_focus.txt",
    "DHGE_gxc_focus.txt",
    "DHGE_gnd_focus.txt",
    "DHGE_yun_focus.txt",
    "DHGE_scp_focus.txt",
    "DHGE_xij_focus.txt",
    "DHGE_ma_clique_focus.txt",
    "DHGE_china_warlords_focus.txt",
    "DHGE_shared_china_unification.txt",
    "DHGE_sia_focus.txt",
    "DHGE_phi_focus.txt",
    "DHGE_dei_focus.txt",
    "DHGE_vin_focus.txt",
    "DHGE_kor_focus.txt",
    "DHGE_brm_focus.txt",
    "DHGE_mal_focus.txt",
    "DHGE_mon_focus.txt",
    "DHGE_tib_focus.txt",
    "DHGE_asia_regional_focus.txt",
    # v2.9.0: Hist/OBG/Universal/2 Shared Modules (5) + Axis Act-II Core GER/JAP/WJW/GND/MED/TOFA (6)
    #         + Axis Act-II Africa/Russia/Central Asia (7) + Track C Multipolar Alt-Cold War (1)
    #         -> 109 total (all 0 <=14d focuses)
    "DHGE_hist_focus.txt",
    "DHGE_obg_focus.txt",
    "DHGE_universal_sovereign_focus.txt",
    "DHGE_shared_minor_mil_ind.txt",
    "DHGE_shared_formable_epilogue.txt",
    "DHGE_fin_focus.txt",
    "DHGE_act2_jap_sphere_focus.txt",
    "DHGE_act2_wjw_focus.txt",
    "DHGE_act2_gnd_focus.txt",
    "DHGE_act2_med_focus.txt",
    "DHGE_act2_tofa_focus.txt",
    "DHGE_act2_africa_rks_focus.txt",
    "DHGE_act2_rus_west_focus.txt",
    "DHGE_act2_rus_wsib_focus.txt",
    "DHGE_act2_rus_csib_focus.txt",
    "DHGE_act2_rus_fareast_focus.txt",
    "DHGE_act2_rus_superregional_focus.txt",
    "DHGE_act2_central_asia_focus.txt",
    "DHGE_act2_trackc_alt_focus.txt",
    # v3.0.0: Track A Yalta 6 Pillars (456f) + 11 Frontline (552f) + Decol/NAM shared (26f)
    #         + Tier-2A Epilogues & 20 new-TAG suites (219f) + CSA (40f) -> +20 files, 129 total (all 0 <=14d)
    "DHGE_act2_yalta_usa_focus.txt",
    "DHGE_act2_yalta_sov_focus.txt",
    "DHGE_act2_yalta_eng_focus.txt",
    "DHGE_act2_yalta_fra_focus.txt",
    "DHGE_act2_yalta_prc_focus.txt",
    "DHGE_act2_yalta_chi_focus.txt",
    "DHGE_act2_yalta_wgr_focus.txt",
    "DHGE_act2_yalta_egr_focus.txt",
    "DHGE_act2_yalta_jap_focus.txt",
    "DHGE_act2_yalta_ita_focus.txt",
    "DHGE_act2_yalta_pol_focus.txt",
    "DHGE_act2_yalta_kor_focus.txt",
    "DHGE_act2_yalta_dpr_focus.txt",
    "DHGE_act2_yalta_raj_focus.txt",
    "DHGE_act2_yalta_pak_focus.txt",
    "DHGE_act2_yalta_isr_focus.txt",
    "DHGE_act2_yalta_egy_focus.txt",
    "DHGE_shared_decol_nam.txt",
    "DHGE_v300_coldwar_minors_epilogues.txt",
    "DHGE_csa_focus.txt",
}
V22_ZERO_SHORT_TREES = set(V21_OVERHAUL_TREES)
# One chapter of the 1938 plot lasts 90 days and a cost is a day, so its focuses run 1-10 days (design book 6.6).
SHORT_FOCUS_TREES = frozenset({"DHGE_GER_sep38"})
MAP_MODE_ENGINE_TEMP_VARS = frozenset({"red", "green", "blue", "alpha", "thickness", "highlighted"})
SGUI_V220_STRICT_FILES = frozenset(
    {
        "DHGE_auto_hub_gui.txt",
        "DHGE_redux_gui.txt",
        "DHGE_topbar_resources_gui.txt",
        "DHGE_crisis_council_gui.txt",
        "DHGE_parliament_gui.txt",
        "DHGE_coalition_gui.txt",
        # v2.3.0 QoL & USA Corporate Contracts strict dirty-guard GUIs
        "DHGE_usa_contracts_gui.txt",
        "DHGE_construction_speed_gui.txt",
        "DHGE_state_transfer_gui.txt",
        # v2.4.0 HTD Historical Blueprint Presets strict dirty-guard GUI
        "DHGE_htd_presets_gui.txt",
        # v2.5.0 TD-08 strict dirty-guard GUIs (_Diplomatic_action_scripted_gui.txt intentionally excluded)
        "DHGE_startup_gui.txt",
        "DHGE_v3_core_gui.txt",
        "DHGE_v3_med_gui.txt",
        "DHGE_v3_west_gui.txt",
        # v2.6.0 World Almanac, HoG badge & War-End banner strict dirty-guard GUIs
        "DHGE_almanac_gui.txt",
        "DHGE_hog_and_warend_gui.txt",
        # v2.7.0 Theater War Room strict dirty-guard GUI
        "DHGE_theater_warroom_gui.txt",
        # v2.9.0 Cold War Scoreboard & 17-Flashpoint Proxy Theater strict dirty-guard GUIs
        "DHGE_act2_coldwar_gui.txt",
        "DHGE_proxy_theater_gui.txt",
        # v3.0.0 60-Item Lazy Achievements Tracker strict dirty-guard GUI
        "DHGE_achievements_gui.txt",
    }
)
SGUI_V220_STRICT_PREFIXES = ("DHGE_v220_", "DHGE_v230_", "DHGE_v240_", "DHGE_v250_", "DHGE_v260_", "DHGE_v270_", "DHGE_v280_", "DHGE_v290_", "DHGE_v300_")
STATE_DYNMOD_STRICT_FILES = frozenset(
    {
        "DHGE_annexation_modifiers.txt",
        "DHGE_patronage_modifiers.txt",
        "DHGE_v230_governance_modifiers.txt",
        # v2.5.0 dynamic modifiers (all carry explicit remove_trigger)
        "DHGE_v250_danube_dynmod.txt",
        "DHGE_v250_balk_dynmod.txt",
        "DHGE_v250_tur_dynmod.txt",
        "DHGE_v250_raid_dynmod.txt",
        # v2.6.0 dynamic modifiers (all 11 carry explicit remove_trigger)
        "DHGE_v260_compliance_dynmod.txt",
        "DHGE_v260_cw_dynmod.txt",
        "DHGE_v260_wnord_dynmod.txt",
        # v2.7.0 dynamic modifiers (16 Americas + 7 MENA + 75 Landmarks = 98, all with remove_trigger)
        "DHGE_v270_amer_dynmod.txt",
        "DHGE_v270_mena_dynmod.txt",
        "DHGE_v270_landmarks_dynmod.txt",
        # v2.8.0 dynamic modifiers (21 China + 21 SEA + 4 Scars = 46, all with remove_trigger)
        "DHGE_v280_china_dynmod.txt",
        "DHGE_v280_sea_dynmod.txt",
        "DHGE_v280_scars_dynmod.txt",
        # v2.9.0 dynamic modifiers (26 Majors + 8 Axis GER + 20 Axis RUS/Track C = 54, all with remove_trigger)
        "DHGE_v290_maj_dynmod.txt",
        "DHGE_v290_axis_ger_dynmod.txt",
        "DHGE_v290_axis_rus_dynmod.txt",
        # v3.0.0 dynamic modifiers (18 Yalta Pillars + 22 Yalta Frontline + 12 Decol/Spheres = 52, all with remove_trigger)
        "DHGE_v300_yalta_p_dynmod.txt",
        "DHGE_v300_yalta_f_dynmod.txt",
        "DHGE_v300_decol_dynmod.txt",
    }
)
ALLOWED_REPLACE_LOC_PATHS = {
    "localisation/english/replace/zzz_dhge_frontend_replace_l_english.yml",
    "localisation/simp_chinese/replace/zzz_dhge_frontend_replace_l_simp_chinese.yml",
    "localisation/english/replace/zzz_dhge_tech_cn_fill_l_english.yml",
    "localisation/simp_chinese/replace/zzz_dhge_tech_cn_fill_l_simp_chinese.yml",
    "localisation/english/replace/_research_l_english.yml",
    "localisation/simp_chinese/replace/_research_l_simp_chinese.yml",
    "localisation/english/replace/_technologies_air_l_english.yml",
    "localisation/simp_chinese/replace/_technologies_air_l_simp_chinese.yml",
    "localisation/english/replace/_technologies_armor_l_english.yml",
    "localisation/simp_chinese/replace/_technologies_armor_l_simp_chinese.yml",
    "localisation/english/replace/_technologies_artillery_l_english.yml",
    "localisation/simp_chinese/replace/_technologies_artillery_l_simp_chinese.yml",
    "localisation/english/replace/_technologies_infantry_l_english.yml",
    "localisation/simp_chinese/replace/_technologies_infantry_l_simp_chinese.yml",
    "localisation/english/replace/_technologies_naval_l_english.yml",
    "localisation/simp_chinese/replace/_technologies_naval_l_simp_chinese.yml",
}
ALLOWED_COLLISION_PATHS = {
    "descriptor.mod",
    "thumbnail.png",
    "common/bookmarks/1933.txt",
    "common/countries/colors.txt",
    "common/national_focus/ger_focus.txt",
    "common/ai_strategy_plans/ger.txt",
    "interface/frontendmainviewbg.gfx",
    "interface/frontendgamesetupview.gui",
    "interface/frontendgamesetupview.gfx",
    "history/countries/ger - germany.txt",
    "history/countries/sov - soviet union.txt",
    "history/countries/prc - comchina.txt",
    "history/countries/chi - china.txt",
    "history/countries/fra - france.txt",
    "history/countries/eng - britain.txt",
    "history/countries/usa - usa.txt",
    "history/countries/jap - japan.txt",
    "history/countries/ita - italy.txt",
    "history/countries/spa - spain.txt",
    "interface/frontendmainview.gui",
    "interface/ingamemenu.gui",
    "common/scripted_guis/_how_to_play_window_scripted_gui.txt",
    "common/scripted_guis/_features_window_scripted_gui.txt",
    "common/scripted_guis/_welcome_screen_scripted_gui.txt",
    "common/script_constants/dh_ai_constants.txt",
    "common/ai_templates/_dh_generic.txt",
    "common/ai_templates/dh_armor.txt",
    "common/ai_templates/dh_infantry.txt",
    "common/ai_templates/dh_motorized_mechanized.txt",
    "common/scripted_guis/_dh_ingame_version.txt",
    "events/prc_events.txt",
    "events/yul_events.txt",
    "events/sino_japanese_conflict_events.txt",
    "history/countries/kor - korea.txt",
    "gfx/interface/logo_game.dds",
    "gfx/interface/pause_menu/pause_menu_bg.png",
    "gfx/interface/pause_menu/pause_menu_button.png",
    "gfx/interface/mainmenu/selected.dds",
    "gfx/interface/musicplayer_dh_logo.dds",
    "gfx/interface/console_win_bg.dds",
    "gfx/interface/bookmark_entry_bg.dds",
    "gfx/interface/country_selection_bg.dds",
    "gfx/interface/country_selection_minor_entry.dds",
    "gfx/interface/lobby_lower_right_sidepanel_bg.dds",
    "gfx/interface/menu_top_date_bg.dds",
    "gfx/interface/minor_portrait_overlay.dds",
    "gfx/interface/play_button.dds",
    "gfx/interface/play_button_ready.dds",
    "gfx/interface/select_date_1933.dds",
    "gfx/interface/select_date_bg.dds",
    "gfx/interface/tiles/tiled_frontend_left_bar.dds",
    "gfx/interface/tiles/tiled_frontend_lower_bar.dds",
    "gfx/interface/tiles/tiled_frontend_right_bar.dds",
    "gfx/interface/tiles/tiled_frontend_upper_bar.dds",
    # v2.1.0 Stage 1B: DH-base runtime noise zeroing overrides
    "common/on_actions/dh_on_weekly.txt",
    "common/on_actions/dh_ai_templates_on_actions.txt",
    "common/ai_templates/dh_garrison.txt",
    "common/ai_templates/dh_marine.txt",
    "common/ai_templates/dh_mountaineers.txt",
    "common/ai_templates/dh_paratroopers.txt",
    "interface/load_screen.gfx",
    "interface/popupwindow.gui",
    "interface/_modifiericons_texticons.gfx",
    # v2.1.0 Stage 2: Direction A map, shaders, fonts, GUI headers, and HUD chrome overrides
    "gfx/fx/constants.fxh",
    "gfx/fx/pdxwater.shader",
    "gfx/fx/standardfuncsgfx.fxh",
    "map/terrain/reflection.dds",
    "map/terrain/colormap_water_0.dds",
    "map/terrain/colormap_water_1.dds",
    "map/terrain/colormap_water_2.dds",
    "map/terrain/fow_rgb_waterspec_a.dds",
    "map/terrain/border_country_0.dds",
    "map/terrain/border_country_1.dds",
    "map/terrain/border_country_2.dds",
    "map/terrain/border_state_0.dds",
    "map/terrain/border_state_1.dds",
    "map/terrain/border_state_2.dds",
    "map/terrain/border_province_0.dds",
    "map/terrain/border_province_1.dds",
    "map/terrain/border_province_2.dds",
    "interface/core_chinese.gfx",
    "interface/_fonts.gfx",
    "interface/countrypoliticsview.gui",
    "interface/countrytechnologyview.gui",
    "interface/countrydiplomacyview.gui",
    "interface/countrydeploymentview.gui",
    "interface/countryproductionlineview.gui",
    # Tier 1 Universal Core Chrome (14 .dds)
    "gfx/interface/tiles/tiles_dialog.dds",
    "gfx/interface/header_bg.dds",
    "gfx/interface/closebutton.dds",
    "gfx/interface/tiles/tiled_plain_bg.dds",
    "gfx/interface/tiles/tiled_plain_bg2.dds",
    "gfx/interface/tiles/tiled_bg.dds",
    "gfx/interface/tiles/tiled_window_1b_border.dds",
    "gfx/interface/tiles/tiled_window2_1b_border.dds",
    "gfx/interface/tiles/tiled_window2_1b_border_black.dds",
    "gfx/interface/tiles/tiled_window_1b_thin_border.dds",
    "gfx/interface/tiles/tiled_window_thin_border.dds",
    "gfx/interface/button_123x34.dds",
    "gfx/interface/button_123x34_red.dds",
    "gfx/interface/button_123x34_grey.dds",
    # Tier 2 Always-On HUD, Politics & VPs (15 .dds)
    "gfx/interface/topbar/background_extended.dds",
    "gfx/interface/topbar/armyoverview_buttons_bg.dds",
    "gfx/interface/topbar/topbar_box_rings_dh.dds",
    "gfx/interface/topbar/topbar_small_box_dh.dds",
    "gfx/interface/topbar/topbar_middle_box_dh.dds",
    "gfx/interface/topbar/topbar_second_box_dh.dds",
    "gfx/interface/topbar/topbar_long_box_dh.dds",
    "gfx/interface/topbar/topbar_nuke_box.dds",
    "gfx/interface/date_pause_button_bg.dds",
    "gfx/interface/date_pause_button.dds",
    "gfx/interface/pol_view_bg.dds",
    "gfx/interface/add_national_goal_button.dds",
    "gfx/interface/category_header.dds",
    "gfx/interface/add_pol_idea_button.dds",
    "gfx/interface/onmap_victorypoints_strip.dds",
    # Tier 3 Secondary Panels (17 .dds)
    "gfx/interface/focus_unavailable_bg.dds",
    "gfx/interface/focus_can_start_bg.dds",
    "gfx/interface/focus_completed_bg.dds",
    "gfx/interface/tiles/tiled_bg_very_small.dds",
    "gfx/interface/decisionview/category_header_bg.dds",
    "gfx/interface/decisionview/decision_item_bg.dds",
    "gfx/interface/theater/theater_group_bg.dds",
    "gfx/interface/theater/assign_group_button.dds",
    "gfx/interface/theater/theatre_dropdown_middle.dds",
    "gfx/interface/theater/theatre_dropdown_bottom.dds",
    "gfx/interface/unitcontrol/army_group_bg.dds",
    "gfx/interface/unitcontrol/army_group_group_bg.dds",
    "gfx/interface/unitcontrol/unit_entry_bg.dds",
    "gfx/interface/unitcontrol/unit_list_header.dds",
    "gfx/interface/mapmode/mapmode_main_bg.dds",
    "gfx/interface/mapmode/map_modes_bg.dds",
    "gfx/interface/stateview/stateview_bg.dds",
    # v2.1.0 Foundation B (Tech & Economy) DH-base overrides (7 files)
    "common/buildings/00_buildings.txt",
    "interface/countrytechtreeview.gui",
    "common/technologies/industry_and_resources.txt",
    "common/technologies/sea_screens.txt",
    "common/technologies/sea_capital_ships.txt",
    "common/technologies/electronics.txt",
    "common/units/equipment/upgrades/naval_upgrades.txt",
    # v2.1.0 Foundation C (Diplomacy, Factions & Peace) DH-base overrides (6 files)
    "common/ideas/_foreign_policy.txt",
    "common/factions/goals/faction_goals_short_term.txt",
    "common/factions/goals/faction_goals_medium_term.txt",
    "common/factions/goals/faction_goals_long_term.txt",
    "common/factions/rules/groups/rule_groups.txt",
    "common/peace_conference/cost_modifiers/00_generic_peace.txt",
    # v2.1.0 Foundations A & D (Autonomy, Subject Manager & Continuous Focus) DH-base overrides (11 files)
    "common/autonomous_states/00_generic_colony.txt",
    "common/autonomous_states/01_generic_protectorate.txt",
    "common/autonomous_states/00_ger_reichskommissariat.txt",
    "common/autonomous_states/00_ger_reichsprotectorate.txt",
    "common/autonomous_states/01_ger_militarverwaltung.txt",
    "common/autonomous_states/02_ger_mitstreiter.txt",
    "common/autonomous_states/02_jap_imperial_associate.txt",
    "common/autonomous_states/01_usa_insular_government.txt",
    "common/scripted_effects/_subject_manager_scripted_effects.txt",
    "common/scripted_localisation/_subject_manager_scripted_localisation.txt",
    "common/continuous_focus/generic.txt",
    # v2.4.0 Track 1 (Tech Tree Expansion) DH-base overrides (8 additional files; 4 + countrytechtreeview.gui listed in v2.1.0 above)
    "common/technologies/air_heavy_aircraft.txt",
    "common/technologies/air_light_aircraft.txt",
    "common/technologies/land_armor.txt",
    "common/technologies/land_artillery.txt",
    "common/technologies/land_infantry.txt",
    "common/technologies/land_special_forces.txt",
    "common/technologies/land_support_companies.txt",
    "common/technologies/rocketry_and_nuclear.txt",
    # v2.4.0 Track 2 (Units & Combat Rebalance) DH-base overrides (5 files) + load-order suffix file
    "common/units/unit_anit_tank.txt",
    "common/units/unit_anti_air.txt",
    "common/units/equipment/land_artillery.txt",
    "common/units/equipment/land_armor_medium.txt",
    "common/units/equipment/land_armor_heavy_super.txt",
    "common/units/equipment/zzz_dhge_v240_postwar_tiers_eq.txt",
    # v4.4.0 Tier-1 Combat, Units & Support Overhaul (27 base overrides)
    "common/units/support_anti_air.txt",
    "common/units/support_anti_tank.txt",
    "common/units/support_armor.txt",
    "common/units/support_artillery.txt",
    "common/units/support_desert_company.txt",
    "common/units/support_engineers.txt",
    "common/units/support_field_hospital.txt",
    "common/units/support_logistics.txt",
    "common/units/support_maintenance.txt",
    "common/units/support_military_police.txt",
    "common/units/support_recon.txt",
    "common/units/support_signal.txt",
    "common/units/support_snow_company.txt",
    "common/units/unit_armored_car.txt",
    "common/units/unit_artillery.txt",
    "common/units/unit_cavalry.txt",
    "common/units/unit_heavy_armor.txt",
    "common/units/unit_infantry.txt",
    "common/units/unit_light_armor.txt",
    "common/units/unit_medium_armor.txt",
    "common/units/unit_spaa.txt",
    "common/units/unit_sp_artillery.txt",
    "common/units/unit_schutzstaffel_battalions.txt",
    "common/units/unit_super_heavy.txt",
    "common/units/unit_tank_destroyers.txt",
    "common/units/_hq.txt",
    "common/units/equipment/land_infantry_eq.txt",
    # v2.8.0 Track 3 (Late Cold War 1958-1964 equipment) tail-loaded suffix file (0 forward refs)
    "common/units/equipment/zzz_dhge_v280_late_coldwar_eq.txt",
    # v2.5.0 P0-2: Clean legacy BBA/NSB *_airframe* / *_tank_chassis* MIO policy overrides (51 -> 0)
    "common/military_industrial_organization/policies/_air_policies.txt",
    "common/military_industrial_organization/policies/_general_policies.txt",
    "common/military_industrial_organization/policies/_land_policies.txt",
    # v2.5.1 P0 #1: Static unroll of War Room meta_trigger multi-thread race (35 + 4 -> 0)
    "common/scripted_triggers/_war_room_scripted_triggers.txt",
    "common/scripted_triggers/_war_room_operations_spy_operations_scripted_triggers.txt",
    # v2.5.1 P1 #6: Restore HOI4 1.20.1.0 Experimental Facilities Roster (removes DH dog placeholder & hide=yes)
    "interface/special_projects/facility_roster.gui",
    # v4.4.1 promoted base overrides (recruitment/economic/domestic laws, naval terrain, War Room floating harbor, AUS Dollfuss guard, CV Attacker)
    "common/ideas/_domestic_policy.txt",
    "common/ideas/_economic_policy.txt",
    "common/ideas/_recruitment_laws.txt",
    "common/scripted_effects/_war_room_operations_scripted_effects.txt",
    "common/terrain/00_terrain.txt",
    "common/units/equipment/air_attack_aircraft.txt",
    "events/aus_events.txt",
    # v4.4.1 HF-17: missing medium/small TGA counterparts for SA gfx/flags/uno.tga
    "gfx/flags/medium/uno.tga",
    "gfx/flags/small/uno.tga",
    # v4.5.0 Sprint 1 promoted base overrides (perf/map modes/weather/night/naval ai_equipment)
    "common/on_actions/dh_on_monthly.txt",
    "common/map_modes/dh_map_modes.txt",
    "common/modifiers/00_static_modifiers.txt",
    "common/ai_equipment/light_cruiser_role.txt",
    "common/ai_equipment/destroyer_role.txt",
    "common/ai_equipment/heavy_cruiser_role.txt",
    "common/ai_equipment/battleship_role.txt",
    # v4.5.0 Sprint 2 Wave-1 promoted base overrides (90 files)
    "common/ai_equipment/battlecruiser_role.txt",
    "common/ai_equipment/carrier_role.txt",
    "common/ai_equipment/submarine_role.txt",
    "common/ai_strategy/_dh_production_air.txt",
    "common/autonomous_states/01_ger_marionettenstaat.txt",
    "common/collections/collections.txt",
    "common/decisions/_formable_nations_decisions.txt",
    "common/decisions/_occupation_ger_decisions.txt",
    "common/decisions/categories/03_military_decision_categories.txt",
    "common/defines/01_dh.lua",
    "common/doctrines/folders/doctrine_folders.txt",
    "common/doctrines/grand_doctrines/air_grand_doctrines.txt",
    "common/doctrines/grand_doctrines/land_grand_doctrines.txt",
    "common/doctrines/grand_doctrines/sea_grand_doctrines.txt",
    "common/doctrines/grand_doctrines/special_forces_grand_doctrines.txt",
    "common/doctrines/subdoctrines/air/air_fighter_aircraft_subdoctrines.txt",
    "common/doctrines/subdoctrines/air/air_heavy_aircraft_subdoctrines.txt",
    "common/doctrines/subdoctrines/air/air_medium_aircraft_subdoctrines.txt",
    "common/doctrines/subdoctrines/air/air_strike_aircraft_subdoctrines.txt",
    "common/doctrines/subdoctrines/land/armor_subdoctrines.txt",
    "common/doctrines/subdoctrines/land/combat_support_subdoctrines.txt",
    "common/doctrines/subdoctrines/land/infantry_subdoctrines.txt",
    "common/doctrines/subdoctrines/land/operations_subdoctrines.txt",
    "common/doctrines/subdoctrines/sea/navy_capital_subdoctrines.txt",
    "common/doctrines/subdoctrines/sea/navy_carrier_doctrines.txt",
    "common/doctrines/subdoctrines/sea/navy_screen_doctrines.txt",
    "common/doctrines/subdoctrines/sea/navy_submarine_doctrines.txt",
    "common/doctrines/subdoctrines/special_forces/special_forces_subdoctrines.txt",
    "common/doctrines/tracks/air_doctrine_track.txt",
    "common/doctrines/tracks/land_doctrine_tracks.txt",
    "common/doctrines/tracks/sea_doctrine_tracks.txt",
    "common/doctrines/tracks/special_forces_tracks.txt",
    "common/factions/goals/faction_manifests.txt",
    "common/factions/icons/pool.txt",
    "common/factions/member_upgrades/member_groups/member_upgrade_groups.txt",
    "common/factions/member_upgrades/member_upgrades.txt",
    "common/factions/rules/call_to_war_rules.txt",
    "common/factions/rules/change_leader_rules.txt",
    "common/factions/rules/dismissal_rules.txt",
    "common/factions/rules/goverment_in_exile_rules.txt",
    "common/factions/rules/joining_rules.txt",
    "common/factions/rules/manpower_contribution_rule.txt",
    "common/factions/rules/peace_rules.txt",
    "common/factions/rules/war_declaration_rules.txt",
    "common/factions/templates/british_factions.txt",
    "common/factions/templates/chinese_united_front.txt",
    "common/factions/templates/generic_factions.txt",
    "common/factions/templates/german_factions.txt",
    "common/factions/templates/italian_factions.txt",
    "common/factions/templates/japanese_factions.txt",
    "common/factions/templates/soviet_factions.txt",
    "common/factions/upgrades/groups/upgrade_groups.txt",
    "common/factions/upgrades/upgrades.txt",
    "common/military_industrial_organization/ai_bonus_weights/ai_bonus_weights.txt",
    "common/military_industrial_organization/policies/_navy_policies.txt",
    "common/occupation_laws/occupation_laws.txt",
    "common/on_actions/00_on_actions.txt",
    "common/on_actions/dh_map_modes_on_actions.txt",
    "common/on_actions/dh_on_daily.txt",
    "common/on_actions/dh_on_startup.txt",
    "common/on_actions/operative_on_actions.txt",
    "common/on_actions/province_cities.txt",
    "common/resistance_compliance_modifiers/compliance_modifiers.txt",
    "common/script_enums.txt",
    "common/scripted_diplomatic_actions/recall_volunteers_diplomatic_action.txt",
    "common/units/_air.txt",
    "common/units/_railway_guns.txt",
    "common/units/_regimental_support.txt",
    "common/units/_sea.txt",
    "common/units/unit_modifiers/unit_modifiers.txt",
    "common/units/equipment/air_ballistic_missiles.txt",
    "common/units/equipment/air_bombers.txt",
    "common/units/equipment/air_fighters.txt",
    "common/units/equipment/air_heavy_fighters.txt",
    "common/units/equipment/air_naval_bombers.txt",
    "common/units/equipment/modules/00_ship_modules.txt",
    "common/units/equipment/sea_battlecruisers.txt",
    "common/units/equipment/sea_battleships.txt",
    "common/units/equipment/sea_carriers.txt",
    "common/units/equipment/sea_convoys.txt",
    "common/units/equipment/sea_destroyers.txt",
    "common/units/equipment/sea_escort_carrier.txt",
    "common/units/equipment/sea_floating_harbour.txt",
    "common/units/equipment/sea_heavy_cruisers.txt",
    "common/units/equipment/sea_heavy_submarines.txt",
    "common/units/equipment/sea_light_carrier.txt",
    "common/units/equipment/sea_light_cruisers.txt",
    "common/units/equipment/sea_submarines.txt",
    "events/bul_events.txt",
    "events/fin_events.txt",
    "events/sov_soviet_cw_events.txt",
    # v4.5.0 Sprint 3C Promote-Then-Edit: JAP manpower + _System_events MTTH retirement
    "common/ideas/jap.txt",
    "events/_system_events.txt",
    # v4.5.0 Sprint 3D Promote-Then-Edit: 5 low-coupling base event files (40 MTTH retired)
    "events/_political_events.txt",
    "events/jap_sov_border_conflict.txt",
    "events/ger_sov_war_events.txt",
    "events/_ai_balancing.txt",
    "events/spa_events.txt",
    # v4.5.0 Sprint 3E Promote-Then-Edit: final 8 major base event files (22 MTTH -> 0 base MTTH)
    "events/_un_events.txt",
    "events/chi_events.txt",
    "events/eng_events.txt",
    "events/fra_events.txt",
    "events/ger_events.txt",
    "events/ita_events.txt",
    "events/jap_events.txt",
    "events/usa_events.txt",
    # v4.5.0 Sprint 4 Art-Batch C-4 Flag Dedup: 11 distinct RK flag sets (33 TGAs)
    *(
        f"gfx/flags/{sub}{tag.lower()}.tga"
        for tag in ("RBF", "RKA", "RKS", "RMO", "RND", "RNR", "ROS", "RSB", "RTU", "RUK", "RUR")
        for sub in ("", "medium/", "small/")
    ),
    # v4.6.0 Sprint 1 Wave-2 promoted base overrides (189 files)
    "common/ideas/_dh.txt",
    "common/ideas/_difficulty_system.txt",
    "common/ideas/_factions_ideas.txt",
    "common/ideas/_goals_and_achievements.txt",
    "common/ideas/_ideology_drift.txt",
    "common/ideas/_money_system.txt",
    "common/ideas/_narrative_tokens.txt",
    "common/ideas/_reserves_and_militias_ideas.txt",
    "common/ideas/_startup.txt",
    "common/ideas/_subject_manager_ideas.txt",
    "common/ideas/_tech.txt",
    "common/ideas/_un.txt",
    "common/ideas/_war_room_ideas.txt",
    "common/ideas/afg.txt",
    "common/ideas/air_spirits.txt",
    "common/ideas/ajc.txt",
    "common/ideas/army_spirits.txt",
    "common/ideas/aus.txt",
    "common/ideas/bel.txt",
    "common/ideas/bol.txt",
    "common/ideas/bul.txt",
    "common/ideas/can.txt",
    "common/ideas/chi.txt",
    "common/ideas/chi_shared.txt",
    "common/ideas/chi_warlord.txt",
    "common/ideas/cro.txt",
    "common/ideas/cze.txt",
    "common/ideas/den.txt",
    "common/ideas/dnz.txt",
    "common/ideas/eng.txt",
    "common/ideas/eth.txt",
    "common/ideas/ets.txt",
    "common/ideas/fin.txt",
    "common/ideas/fra.txt",
    "common/ideas/generic.txt",
    "common/ideas/ger.txt",
    "common/ideas/ger_str.txt",
    "common/ideas/gre.txt",
    "common/ideas/gua.txt",
    "common/ideas/guz.txt",
    "common/ideas/hnn.txt",
    "common/ideas/hun.txt",
    "common/ideas/ire.txt",
    "common/ideas/ita.txt",
    "common/ideas/man.txt",
    "common/ideas/mco.txt",
    "common/ideas/mex.txt",
    "common/ideas/mor.txt",
    "common/ideas/navy_spirits.txt",
    "common/ideas/nea.txt",
    "common/ideas/par.txt",
    "common/ideas/pol.txt",
    "common/ideas/prc.txt",
    "common/ideas/pru.txt",
    "common/ideas/raj.txt",
    "common/ideas/rom.txt",
    "common/ideas/saf.txt",
    "common/ideas/shd.txt",
    "common/ideas/shx.txt",
    "common/ideas/sov.txt",
    "common/ideas/spa.txt",
    "common/ideas/swe.txt",
    "common/ideas/tng.txt",
    "common/ideas/tun.txt",
    "common/ideas/tur.txt",
    "common/ideas/usa_dh.txt",
    "common/ideas/vic.txt",
    "common/ideas/vin.txt",
    "common/ideas/xij.txt",
    "common/ideas/yug.txt",
    "common/ideas/yun.txt",
    "common/decisions/_agent_recruitment_decisions.txt",
    "common/decisions/_assassination_decisions_decisions.txt",
    "common/decisions/_factions_decisions_decisions.txt",
    "common/decisions/_money_decisions_decisions.txt",
    "common/decisions/_parliament_decisions.txt",
    "common/decisions/_political_decisions_decisions.txt",
    "common/decisions/_state_decisions_gui_decisions.txt",
    "common/decisions/_un_decisions.txt",
    "common/decisions/_war_room_operations_decisions.txt",
    "common/decisions/_war_room_spy_actions_decisions.txt",
    "common/decisions/aus_decisions.txt",
    "common/decisions/categories/00_political_decision_categories.txt",
    "common/decisions/categories/01_economic_decision_categories.txt",
    "common/decisions/categories/02_diplomatic_decision_categories.txt",
    "common/decisions/categories/_war_room_operations_decision_categories.txt",
    "common/decisions/categories/_war_room_related_decision_categories.txt",
    "common/decisions/chi_decisions.txt",
    "common/decisions/eng_decisions.txt",
    "common/decisions/eth_decisions.txt",
    "common/decisions/fin_decisions.txt",
    "common/decisions/fra_decisions.txt",
    "common/decisions/generic_decisions.txt",
    "common/decisions/ger_balkan_decisions.txt",
    "common/decisions/ger_decisions.txt",
    "common/decisions/hun_decisions.txt",
    "common/decisions/ita_decisions.txt",
    "common/decisions/jap_decisions.txt",
    "common/decisions/kor_decisions.txt",
    "common/decisions/men_decisions.txt",
    "common/decisions/nor_decisions.txt",
    "common/decisions/pol_decisions.txt",
    "common/decisions/prc_decisions.txt",
    "common/decisions/rom_decisions.txt",
    "common/decisions/sau_decisions.txt",
    "common/decisions/sov_decisions.txt",
    "common/decisions/spa_decisions.txt",
    "common/decisions/swe_decisions.txt",
    "common/decisions/tng_decisions.txt",
    "common/decisions/usa_decisions.txt",
    "common/decisions/winter_war_decisions.txt",
    "events/_ace_pilots_events.txt",
    "events/_decisions_events.txt",
    "events/_flavor_commonwealth_events.txt",
    "events/_formable_nations_events.txt",
    "events/_lar_agent_events.txt",
    "events/_misc_flavor_events.txt",
    "events/_nuke_events.txt",
    "events/_parliament_events.txt",
    "events/_reserves_and_militias_events.txt",
    "events/_startup_events.txt",
    "events/_war_justification_events.txt",
    "events/_war_room_events.txt",
    "events/_war_room_operations_diplomatic_actions_events.txt",
    "events/_war_room_operations_spy_operations_events.txt",
    "events/afg_events.txt",
    "events/aoi_events.txt",
    "events/ast_events.txt",
    "events/bel_events.txt",
    "events/bol_events.txt",
    "events/can_events.txt",
    "events/cze_events.txt",
    "events/defeat_of_germany_events.txt",
    "events/dei_events.txt",
    "events/dnz_events.txt",
    "events/egy_events.txt",
    "events/est_events.txt",
    "events/eth_events.txt",
    "events/ets_events.txt",
    "events/generic_events.txt",
    "events/ger_ss_events.txt",
    "events/ger_victory_in_the_east_events.txt",
    "events/ger_victory_in_the_west_events.txt",
    "events/global_winter_events.txt",
    "events/gre_events.txt",
    "events/hol_events.txt",
    "events/hun_events.txt",
    "events/ice_events.txt",
    "events/irq_events.txt",
    "events/lat_events.txt",
    "events/lie_events.txt",
    "events/lit_events.txt",
    "events/lux_events.txt",
    "events/man_events.txt",
    "events/men_events.txt",
    "events/nea_events.txt",
    "events/nor_events.txt",
    "events/nzl_events.txt",
    "events/par_events.txt",
    "events/per_events.txt",
    "events/phi_events.txt",
    "events/pol_events.txt",
    "events/por_events.txt",
    "events/pru_events.txt",
    "events/raj_events.txt",
    "events/rhd_events.txt",
    "events/rom_events.txt",
    "events/saf_events.txt",
    "events/sau_events.txt",
    "events/sia_events.txt",
    "events/sov_17th_congress_events.txt",
    "events/sov_baltics_annexation_events.txt",
    "events/sov_events.txt",
    "events/swe_events.txt",
    "events/swi_events.txt",
    "events/swk_events.txt",
    "events/tan_events.txt",
    "events/tib_events.txt",
    "events/tiz_events.txt",
    "events/tng_events.txt",
    "events/tur_events.txt",
    "events/winter_war_events.txt",
    "events/xij_events.txt",
    "events/yug_events.txt",
    "events/yun_events.txt",
    "map/adjacency_rules.txt",
    "map/buildings.txt",
    "map/supply_nodes.txt",
    "common/national_focus/01_dh_titlebar_styles.txt",
    "common/national_focus/generic_focus.txt",
    "common/national_focus/united_nations_shared.txt",
    "common/state_category/state_category.txt",
    "common/technology_sharing/00_tech_sharing_groups.txt",
    "history/countries/hol - holland.txt",
    "history/countries/pol - poland.txt",
    "history/countries/swe - sweden.txt",
    # v4.7.0 Sprint 5 Wave-3a promoted base equipment & upgrade overrides (14 files -> 38/38 equipment ownership)
    "common/units/equipment/land_aa.txt",
    "common/units/equipment/land_armor_heavy.txt",
    "common/units/equipment/land_armor_light.txt",
    "common/units/equipment/land_armor_modern.txt",
    "common/units/equipment/land_armored_cars.txt",
    "common/units/equipment/land_at.txt",
    "common/units/equipment/land_mechanized.txt",
    "common/units/equipment/land_motorized.txt",
    "common/units/equipment/land_railway_gun.txt",
    "common/units/equipment/land_support_eq.txt",
    "common/units/equipment/land_trains.txt",
    "common/units/equipment/land_utility_helicopters.txt",
    "common/units/equipment/upgrades/air_upgrades.txt",
    "common/units/equipment/upgrades/land_upgrades.txt",
    # v4.8.0 Phase T-2/T-3: late-loading modular NSB tank & BBA plane DIY frames (must sort after base archetypes)
    "common/units/equipment/zzz_dhge_v480_tank_diy_eq.txt",
    "common/units/equipment/zzz_dhge_v480_plane_diy_eq.txt",
    "common/units/equipment/zzz_dhge_v490_postwar_eq.txt",
    "common/units/equipment/zzz_dhge_v600_gen4_eq.txt",
} | ALLOWED_REPLACE_LOC_PATHS | ALLOWED_STATE_WHITELIST


def _load_v500_promoted_base_files() -> set[str]:
    fp = PROJECT_ROOT / "baseline" / "v500_promoted_base_files.json"
    if not fp.is_file():
        return set()
    try:
        return {str(x).lower() for x in json.loads(fp.read_text(encoding="utf-8")).get("files", [])}
    except Exception:
        return set()


V500_PROMOTED_BASE_FILES = _load_v500_promoted_base_files()
ALLOWED_COLLISION_PATHS |= V500_PROMOTED_BASE_FILES


def _load_visual_redo_allowlist() -> set[str]:
    fp = Path(__file__).resolve().parent / "visual_redo_allowlist.txt"
    if not fp.is_file():
        return set()
    return {
        ln.strip().lower()
        for ln in fp.read_text(encoding="utf-8-sig").splitlines()
        if ln.strip() and not ln.strip().startswith("#")
    }


ALLOWED_COLLISION_PATHS |= _load_visual_redo_allowlist()
EVENT_TYPES = {
    "country_event",
    "news_event",
    "state_event",
    "unit_leader_event",
    "operative_leader_event",
}
FLAG_WRITE_KEYS = {
    "set_country_flag",
    "clr_country_flag",
    "modify_country_flag",
    "set_global_flag",
    "clr_global_flag",
    "modify_global_flag",
    "set_state_flag",
    "clr_state_flag",
}
VAR_WRITE_KEYS = {
    "set_variable",
    "set_temp_variable",
    "add_to_variable",
    "add_to_temp_variable",
    "subtract_from_variable",
    "subtract_from_temp_variable",
    "multiply_variable",
    "multiply_temp_variable",
    "divide_variable",
    "divide_temp_variable",
    "clamp_variable",
    "clamp_temp_variable",
    "clear_variable",
}
FORBIDDEN_PATTERNS = [
    (re.compile(r"原作者"), "原作者"),
    (re.compile(r"作者"), "作者"),
    (re.compile(r"贡献者"), "贡献者"),
    (re.compile(r"\bauthor\b", re.IGNORECASE), "author"),
    (re.compile(r"\bcontributor\b", re.IGNORECASE), "contributor"),
    (re.compile(r"\bclaude\b", re.IGNORECASE), "Claude"),
    (re.compile(r"\bgemini\b", re.IGNORECASE), "Gemini"),
    (re.compile(r"\bcodex\b", re.IGNORECASE), "Codex"),
]
GFX_RE = re.compile(r"\bGFX_[A-Za-z0-9_]+\b")
LOC_KEY_RE = re.compile(r'^\s*([A-Za-z0-9_.\-]+)\s*:\d*\s*"')
LOC_STRICT_LINE_RE = re.compile(r'^\s*([A-Za-z0-9_.\-]+):\d*\s*"(.*)"\s*(?:#.*)?$')
LOC_HDR_LINE_RE = re.compile(r"^\s*l_(english|simp_chinese):\s*(?:#.*)?$")
SCOPE_ITER_PREFIXES = ("any_", "all_", "every_", "random_")
BUILTIN_SCOPE_ITERATORS: frozenset[str] = frozenset(
    {
        # Triggers (HOI4 1.19 documentation/triggers_documentation.md)
        "all_active_scientist", "all_allied_country", "all_army_leader", "all_character",
        "all_claimant", "all_collection_elements", "all_controlled_state", "all_core_state",
        "all_country", "all_country_of", "all_country_with_original_tag", "all_enemy_country",
        "all_guaranteed_country", "all_military_industrial_organization", "all_navy_leader",
        "all_neighbor_country", "all_neighbor_state", "all_occupied_country", "all_of",
        "all_of_scopes", "all_operative_leader", "all_other_country", "all_owned_state",
        "all_purchase_contracts", "all_scientists", "all_state", "all_subject_countries",
        "all_unit_leader", "any_active_scientist", "any_allied_country", "any_army_leader",
        "any_character", "any_claim", "any_collection_element", "any_controlled_state",
        "any_core_state", "any_country", "any_country_division", "any_country_of",
        "any_country_with_core", "any_country_with_original_tag",
        "any_country_with_original_tag_of", "any_enemy_country", "any_guaranteed_country",
        "any_home_area_neighbor_country", "any_military_industrial_organization",
        "any_navy_leader", "any_neighbor_country", "any_neighbor_state",
        "any_occupied_country", "any_of", "any_of_scopes", "any_operative_leader",
        "any_other_country", "any_other_country_of", "any_other_country_with_original_tag_of",
        "any_owned_state", "any_province_building_level", "any_purchase_contract",
        "any_scientist", "any_state", "any_state_division", "any_state_in", "any_state_of",
        "any_subject_country", "any_unit_leader", "any_war_score",
        # Effects (HOI4 1.19 documentation/effects_documentation.md)
        "every_active_scientist", "every_allied_country", "every_army_leader", "every_character",
        "every_collection_element", "every_controlled_state", "every_core_state", "every_country",
        "every_country_division", "every_country_with_original_tag", "every_enemy_country",
        "every_faction_member", "every_military_industrial_organization", "every_navy_leader",
        "every_neighbor_country", "every_neighbor_state", "every_occupied_country",
        "every_operative", "every_other_country", "every_owned_state", "every_possible_country",
        "every_purchase_contract", "every_scientist", "every_state", "every_state_division",
        "every_subject_country", "every_unit_leader", "random_active_scientist",
        "random_allied_country", "random_army_leader", "random_character",
        "random_controlled_state", "random_core_state", "random_country",
        "random_country_division", "random_country_with_original_tag", "random_enemy_country",
        "random_list", "random_military_industrial_organization", "random_navy_leader",
        "random_neighbor_country", "random_neighbor_state", "random_occupied_country",
        "random_operative", "random_other_country", "random_owned_controlled_state",
        "random_owned_state", "random_purchase_contract", "random_scientist",
        "random_scope_in_array", "random_state", "random_state_division",
        "random_subject_country", "random_unit_leader",
    }
)


def load_valid_scope_iterators(game_dir: Path | None) -> set[str]:
    """Load official any_/all_/every_/random_ block keys from HOI4 docs, falling back to builtin list."""
    found: set[str] = set()
    if game_dir:
        doc_dir = game_dir / "documentation"
        for name in ("triggers_documentation.md", "effects_documentation.md"):
            fp = doc_dir / name
            if fp.is_file():
                txt = fp.read_text(encoding="utf-8", errors="replace")
                found.update(re.findall(r"^\*\s+\[((?:any|all|every|random)_[A-Za-z0-9_]+)\]", txt, re.M))
    return found if found else set(BUILTIN_SCOPE_ITERATORS)


def rel_posix(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def load_hooks_whitelist(hooks_path: Path) -> dict[str, str]:
    """Parse first two columns of markdown tables in docs/DH_hooks.md."""
    whitelist: dict[str, str] = {}
    if not hooks_path.is_file():
        return whitelist
    for line in hooks_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        parts = [p.strip() for p in line.strip("|").split("|")]
        if len(parts) < 2:
            continue
        ident = parts[0].strip("` ")
        kind = parts[1].strip("` ")
        if not ident or ident in ("标识", "---") or set(ident) <= {"-", ":"}:
            continue
        whitelist[ident] = kind
    return whitelist


def index_root_symbols(root: Path, exclude_relpaths: set[str] | None = None) -> dict[str, set[str]]:
    excl = {p.lower() for p in (exclude_relpaths or set())}
    idx: dict[str, set[str]] = {
        "focuses": set(),
        "events": set(),
        "ideas": set(),
        "decisions": set(),
        "decision_categories": set(),
        "scripted_effects": set(),
        "scripted_triggers": set(),
        "gfx": set(),
    }
    if not root.is_dir():
        return idx

    def iter_txt(sub: str, recursive: bool = False) -> list[Path]:
        d = root / Path(sub)
        if not d.is_dir():
            return []
        files = sorted(d.rglob("*.txt") if recursive else d.glob("*.txt"))
        return [f for f in files if rel_posix(f, root).lower() not in excl]

    # Focuses
    for fp in iter_txt("common/national_focus"):
        nodes = parse_file(fp)
        for n in nodes:
            if n.key in ("shared_focus", "joint_focus") and isinstance(n.value, list):
                fid = first_scalar(children_of(n), "id")
                if fid:
                    idx["focuses"].add(fid)
            elif n.key == "focus_tree" and isinstance(n.value, list):
                for f in get_nodes(children_of(n), "focus"):
                    fid = first_scalar(children_of(f), "id")
                    if fid:
                        idx["focuses"].add(fid)

    # Events
    for fp in iter_txt("events", recursive=True):
        nodes = parse_file(fp)
        for n in nodes:
            if n.key in EVENT_TYPES and isinstance(n.value, list):
                eid = first_scalar(children_of(n), "id")
                if eid:
                    idx["events"].add(eid)

    # Ideas
    for fp in iter_txt("common/ideas"):
        nodes = parse_file(fp)
        for ideas_block in get_nodes(nodes, "ideas"):
            for cat in children_of(ideas_block):
                if not isinstance(cat.value, list):
                    continue
                for idea in children_of(cat):
                    if idea.key and isinstance(idea.value, list):
                        idx["ideas"].add(idea.key)

    # Character advisor idea_tokens also act as valid idea IDs in HOI4
    for fp in iter_txt("common/characters"):
        for n in walk_nodes(parse_file(fp)):
            if n.key == "idea_token" and isinstance(n.value, str):
                idx["ideas"].add(strip_quotes(n.value))

    # Decisions & categories
    for fp in iter_txt("common/decisions"):
        nodes = parse_file(fp)
        for cat in nodes:
            if cat.key and isinstance(cat.value, list):
                for dec in children_of(cat):
                    if dec.key and isinstance(dec.value, list):
                        idx["decisions"].add(dec.key)

    for fp in iter_txt("common/decisions/categories"):
        nodes = parse_file(fp)
        for cat in nodes:
            if cat.key and isinstance(cat.value, list):
                idx["decision_categories"].add(cat.key)

    # Scripted effects & triggers
    for fp in iter_txt("common/scripted_effects"):
        for n in parse_file(fp):
            if n.key and isinstance(n.value, list):
                idx["scripted_effects"].add(n.key)

    for fp in iter_txt("common/scripted_triggers"):
        for n in parse_file(fp):
            if n.key and isinstance(n.value, list):
                idx["scripted_triggers"].add(n.key)

    # GFX sprite names
    iface_dir = root / "interface"
    if iface_dir.is_dir():
        for fp in sorted(iface_dir.rglob("*.gfx")):
            if rel_posix(fp, root).lower() in excl:
                continue
            raw = fp.read_text(encoding="utf-8", errors="replace")
            for m in re.finditer(r'name\s*=\s*"([^"]+)"', raw):
                idx["gfx"].add(m.group(1))

    return idx


LOC_KEY_VAL_RE = re.compile(r'^\s*([A-Za-z0-9_.\-]+)\s*:\d*\s*"((?:[^"\\]|\\.)*)"')


def parse_loc_file(path: Path) -> tuple[str | None, dict[str, int]]:
    lang, keys, _, _ = parse_loc_file_strict(path)
    return lang, keys


def parse_loc_file_with_values(path: Path) -> tuple[str | None, dict[str, int], dict[str, str]]:
    lang, keys, values, _ = parse_loc_file_strict(path)
    return lang, keys, values


def parse_loc_file_strict(
    path: Path,
) -> tuple[str | None, dict[str, int], dict[str, str], tuple[int, str] | None]:
    """Parse HOI4 .yml strictly: stop indexing after the first malformed line (matching HOI4 C++ loader)."""
    raw = path.read_bytes()
    text = raw[3:].decode("utf-8") if raw.startswith(b"\xef\xbb\xbf") else raw.decode("utf-8")
    lang: str | None = None
    keys: dict[str, int] = {}
    values: dict[str, str] = {}
    first_bad: tuple[int, str] | None = None
    for lineno, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if lang is None and LOC_HDR_LINE_RE.match(line):
            lang = stripped.split(":", 1)[0].strip()
            continue
        m_strict = LOC_STRICT_LINE_RE.match(line)
        if not m_strict:
            first_bad = (lineno, stripped[:80])
            break
        k, v = m_strict.group(1), m_strict.group(2)
        keys[k] = lineno
        values[k] = v
    return lang, keys, values, first_bad


def clean_cn_desc_text(val: str) -> str:
    s = val.replace("\\n", "")
    s = re.sub(r"§.", "", s)
    s = re.sub(r"£[^£]+£", "", s)
    s = re.sub(r"\s+", "", s)
    return s


def index_focus_xy(root: Path, exclude_relpaths: set[str] | None = None) -> dict[str, tuple[int, int, str | None]]:
    """Map focus_id -> (x, y, relative_position_id) for resolving absolute (x, y) coordinates."""
    excl = {p.lower() for p in (exclude_relpaths or set())}
    pos: dict[str, tuple[int, int, str | None]] = {}
    nf_dir = root / "common" / "national_focus"
    if not nf_dir.is_dir():
        return pos
    for fp in sorted(nf_dir.glob("*.txt")):
        if rel_posix(fp, root).lower() in excl:
            continue
        for n in parse_file(fp):
            targets: list[Node] = []
            if n.key in ("shared_focus", "joint_focus") and isinstance(n.value, list):
                targets.append(n)
            elif n.key == "focus_tree" and isinstance(n.value, list):
                targets.extend(get_nodes(children_of(n), "focus"))
            for f in targets:
                kids = children_of(f)
                fid = first_scalar(kids, "id")
                x_raw = first_scalar(kids, "x")
                y_raw = first_scalar(kids, "y")
                rel_id = first_scalar(kids, "relative_position_id")
                if fid and x_raw is not None and y_raw is not None:
                    try:
                        pos[fid] = (int(float(x_raw)), int(float(y_raw)), rel_id)
                    except ValueError:
                        pass
    return pos


def resolve_abs_xy(fid: str, xy_map: dict[str, tuple[int, int, str | None]]) -> tuple[int, int] | None:
    seen: set[str] = set()
    cur: str | None = fid
    total_x = 0
    total_y = 0
    while cur is not None:
        if cur in seen or cur not in xy_map:
            return None
        seen.add(cur)
        x_val, y_val, rel_id = xy_map[cur]
        total_x += x_val
        total_y += y_val
        cur = rel_id
    return (total_x, total_y)


def find_duplicate_focus_writes(block_nodes: list[Node]) -> list[tuple[str, str]]:
    """Detect duplicate BoP or persistent variable writes in the same sequential execution block.

    Flattens hidden_effect into its enclosing sequential block while inspecting conditional
    branches (if/else_if/else/random_list), effect_tooltip, and nested scopes independently
    to avoid false positives on mutually exclusive branches or tooltip previews.
    """
    dups: list[tuple[str, str]] = []
    bop_counts: Counter[str] = Counter()
    var_counts: Counter[str] = Counter()
    nested_blocks: list[list[Node]] = []

    def _collect_seq(nodes: list[Node]) -> None:
        for ch in nodes:
            if not ch.key or not isinstance(ch.value, list):
                continue
            if ch.key == "hidden_effect":
                _collect_seq(children_of(ch))
            elif ch.key == "add_power_balance_value":
                bid = first_scalar(children_of(ch), "id") or "<default>"
                bop_counts[bid] += 1
            elif ch.key in ("set_variable", "add_to_variable", "subtract_from_variable"):
                vname = extract_written_name(ch)
                if vname:
                    var_counts[vname] += 1
            else:
                nested_blocks.append(children_of(ch))

    _collect_seq(block_nodes)
    for bid, cnt in sorted(bop_counts.items()):
        if cnt > 1:
            dups.append(("bop", f"{bid} (x{cnt})"))
    for vname, cnt in sorted(var_counts.items()):
        if cnt > 1:
            dups.append(("var", f"{vname} (x{cnt})"))
    for sub in nested_blocks:
        dups.extend(find_duplicate_focus_writes(sub))
    return dups


def index_gui_window_names(roots: list[Path | None]) -> set[str]:
    names: set[str] = set()
    for root in roots:
        if not root or not (root / "interface").is_dir():
            continue
        for fp in sorted((root / "interface").rglob("*.gui")):
            raw = fp.read_text(encoding="utf-8", errors="ignore")
            for m in re.finditer(r'containerWindowType\s*=\s*\{[^{}]*?name\s*=\s*"([^"]+)"', raw, re.S):
                names.add(m.group(1))
    return names


def extract_written_name(node: Node) -> str | None:
    if isinstance(node.value, str):
        return strip_quotes(node.value)
    if isinstance(node.value, list):
        kids = children_of(node)
        for explicit in ("flag", "var"):
            v = first_scalar(kids, explicit)
            if v:
                return v
        # Shorthand form: set_temp_variable = { money_to_gain = -200 }
        for k in kids:
            if k.key and k.op == "=" and k.key not in ("days", "value", "tooltip", "min", "max"):
                return strip_quotes(k.key)
    return None


def index_gfx_only(root: Path | None) -> set[str]:
    sprites: set[str] = set()
    if not root or not (root / "interface").is_dir():
        return sprites
    for fp in sorted((root / "interface").rglob("*.gfx")):
        raw = fp.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r'name\s*=\s*"([^"]+)"', raw):
            sprites.add(m.group(1))
    return sprites


def index_focus_positions(root: Path, exclude_relpaths: set[str] | None = None) -> dict[str, tuple[int, str | None]]:
    """Map focus_id -> (x, relative_position_id) for resolving absolute x coordinates."""
    excl = {p.lower() for p in (exclude_relpaths or set())}
    pos: dict[str, tuple[int, str | None]] = {}
    nf_dir = root / "common" / "national_focus"
    if not nf_dir.is_dir():
        return pos
    for fp in sorted(nf_dir.glob("*.txt")):
        if rel_posix(fp, root).lower() in excl:
            continue
        for n in parse_file(fp):
            targets: list[Node] = []
            if n.key in ("shared_focus", "joint_focus") and isinstance(n.value, list):
                targets.append(n)
            elif n.key == "focus_tree" and isinstance(n.value, list):
                targets.extend(get_nodes(children_of(n), "focus"))
            for f in targets:
                kids = children_of(f)
                fid = first_scalar(kids, "id")
                x_raw = first_scalar(kids, "x")
                rel_id = first_scalar(kids, "relative_position_id")
                if fid and x_raw is not None:
                    try:
                        pos[fid] = (int(float(x_raw)), rel_id)
                    except ValueError:
                        pass
    return pos


def resolve_abs_x(fid: str, pos_map: dict[str, tuple[int, str | None]]) -> int | None:
    seen: set[str] = set()
    cur: str | None = fid
    total = 0
    while cur is not None:
        if cur in seen or cur not in pos_map:
            return None
        seen.add(cur)
        x_val, rel_id = pos_map[cur]
        total += x_val
        cur = rel_id
    return total


_TD05_SUBIDEOLOGY_DDS = frozenset({
    "a_colonial_technocracy.dds",
    "a_guided_democracy.dds",
    "a_integralism_auth.dds",
    "a_kemalist_etatism.dds",
    "a_military_junta.dds",
    "a_nasserism.dds",
    "a_oligarchic_republic.dds",
    "a_paternal_autocracy.dds",
    "a_peronism.dds",
    "a_salazarism.dds",
    "a_sanationism.dds",
    "c_bukharinism.dds",
    "c_eurocommunism.dds",
    "c_guevarism.dds",
    "c_hoxhaism.dds",
    "c_khrushchevism.dds",
    "c_left_communism.dds",
    "c_leninism_orthodox.dds",
    "c_titoism.dds",
    "d_agrarian_democracy.dds",
    "d_christian_democracy.dds",
    "d_constitutional_monarchism.dds",
    "d_gaullism.dds",
    "d_market_liberalism.dds",
    "d_new_deal_liberalism.dds",
    "d_nordic_social_democracy.dds",
    "d_one_nation_conservatism.dds",
    "d_progressive_democracy.dds",
    "d_radical_republicanism.dds",
    "d_welfare_liberalism.dds",
    "f_austro_fascism.dds",
    "f_corporatist_fascism.dds",
    "f_esoteric_militarism.dds",
    "f_integral_nationalism.dds",
    "f_national_bolshevism.dds",
    "f_national_syndicalism.dds",
    "f_neo_imperial_militarism.dds",
    "f_showa_statism.dds",
    "f_ultranationalism.dds",
    "f_ustashism.dds",
    "s_agrarian_socialism.dds",
    "s_anarcho_syndicalism.dds",
    "s_baathism_left.dds",
    "s_council_communism.dds",
    "s_fabianism.dds",
    "s_guild_socialism.dds",
    "s_popular_frontism.dds",
    "s_posadism.dds",
    "s_reformist_socialism.dds",
})


def is_standalone_dhge_overlay_path(rel_l: str, overlay_tags_lower: set[str]) -> bool:
    """Identify previously merged DHGE overlay files inside release_standalone/ShatteredDawn."""
    fname = rel_l.rsplit("/", 1)[-1]
    if (
        fname.startswith(("dhge_", "zzz_dhge_", "sp_dhge_"))
        or re.search(r"/dhge_[^/]*/", rel_l) is not None
        or rel_l
        in (
            "credits_and_attribution.md",
            "gfx/interface/archetype_motorized_equipment.dds",
        )
    ):
        return True
    if rel_l.startswith("history/countries/"):
        m_hc = re.match(r"^([a-z0-9]{3})\s*-\s*.+\.txt$", fname)
        if m_hc and m_hc.group(1) in overlay_tags_lower:
            return True
    elif rel_l.startswith("history/units/"):
        m_hu = re.match(r"^([a-z0-9]{3})_.+\.txt$", fname)
        if m_hu and m_hu.group(1) in overlay_tags_lower:
            return True
    elif rel_l.startswith("gfx/flags/") and fname.endswith(".tga"):
        stem = fname[:-4]
        if stem in overlay_tags_lower or stem in (
            "kor_govgen", "twg_govgen", "eri_fascist", "eri_authoritarian",
            # v3.0.1: 14 user-requested colonial variant flags (0/42 exist in base DH v202_raw)
            "dji_fra", "eri_ita", "mad_fra", "mzb_por", "nam_saf", "nga_eng", "pal_eng",
            "png_ast", "rif_spa", "sli_eng", "som_ita", "sud_eng", "swz_eng", "tzn_eng",
            # v4.2.0: Art-Batch A/B + colonial/SSR non-dhge flag stems
            "brm_eng", "oma_eng", "sov_konr", "rnr_quisling", "gre_ger", "mnt_ger",
            "alb_ger", "bcr_ger", "konr", "mal_jap",
            "blr_sov_ssr_communist", "uzb_sov_ssr_communist", "kaz_sov_ssr_communist",
            "geo_sov_ssr_communist", "azr_sov_ssr_communist", "mol_sov_ssr_communist",
            "kyr_sov_ssr_communist", "taj_sov_ssr_communist", "arm_sov_ssr_communist",
            "tms_sov_ssr_communist", "est_sov_ssr_communist", "krl_sov_ssr_communist",
            # v6.2.0: 1946 cosmetic flags (not in the DH baseline)
            "bul_sov_1946", "rom_sov_1946", "gre_monarchy",
        ):
            return True
        if any(stem.startswith(f"{t}_") for t in overlay_tags_lower):
            return True
    elif rel_l.startswith("gfx/interface/dhge_redux/dhge_d_") and fname.endswith(".png"):
        return True
    elif rel_l.startswith("gfx/interface/ideologies/") and fname in _TD05_SUBIDEOLOGY_DDS:
        return True
    elif rel_l.startswith("gfx/interface/ideas/cabinet/") and fname.endswith(".png"):
        for gfx_name in (
            "DHGE_v430_batch_d_cabinet.gfx",
            "DHGE_batch_d2_cabinet.gfx",
            "DHGE_v500_d2b_cabinet.gfx",
            "DHGE_v500_c4b_cabinet.gfx",
            "DHGE_v520_d2c_generals.gfx",
        ):
            cab_gfx = PROJECT_ROOT / "mod" / "interface" / gfx_name
            if cab_gfx.is_file():
                cab_txt = cab_gfx.read_text(encoding="utf-8", errors="ignore")
                if rel_l in cab_txt.lower():
                    return True
    elif rel_l.startswith("gfx/leaders/") and fname.endswith(".png"):
        stem = fname[:-4]
        if stem in (
            # v3.0.2: 7 Wikimedia Commons public-domain historical colonial governor portraits (0/7 in base DH v202_raw)
            "sud_john_maffey",
            "sud_stewart_symes",
            "pal_arthur_wauchope",
            "nga_donald_cameron",
            "rif_luciano_lopez_ferrer",
            "rif_juan_moles",
            "aof_jules_brevie",
            # v4.2.0: Art-Batch A (6) & B (14) verified PD historical portraits
            "aef_raphael_antonetti", "alb_ibrahim_bicakciu", "alb_mustafa_merlika_kruja",
            "alb_rexhep_mitrovica", "blr_wilhelm_kube", "dji_chapon_baissac",
            "foz_marie_pierre_koenig", "gsu_shao_lizi", "kor_song_jin_woo",
            "leb_charles_debbas", "leb_damien_de_martel", "leb_henri_ponsot",
            "n4a_ye_ting", "nga_bernard_bourdillon", "nsg_xia_gong",
            "nyo_hisao_hayashi", "pal_harold_macmichael", "phc_jorge_b_vargas",
            "scg_yu_pinqing", "som_maurizio_rava",
            # v4.4.0: Art-Batch C-1 & C-2 portraits
            "ger_louis_ferdinand", "ger_hjalmar_schacht", "ger_claus_von_stauffenberg",
            "ger_august_thalheimer", "ger_ernst_niekisch", "ger_karl_otto_paetel",
            "usa_smedley_butler", "usa_charles_lindbergh", "usa_howard_scott",
            "usa_charles_coughlin", "usa_william_z_foster", "usa_robert_la_follette_jr",
            "usa_upton_sinclair",
            "sov_vladimir_kirillovich", "sov_anton_denikin", "sov_pyotr_krasnov",
            "sov_grigory_zinoviev", "sov_lev_kamenev",
            "eng_arthur_horner", "eng_ernest_bevin", "eng_sylvia_pankhurst",
            "fra_louis_napoleon", "fra_georges_valois", "fra_henri_comte_de_paris",
            "fra_jean_duc_de_guise",
            # v4.4.0: Art-Batch C-3 portraits
            "ita_dino_grandi", "ita_antonio_gramsci", "ita_umberto_ii",
            "ita_julius_evola", "ita_carlo_rosselli",
            "jap_kita_ikki", "jap_nosaka_sanzo", "jap_ugaki_kazushige", "jap_minobe_tatsukichi",
            "chi_chen_jiongming", "chi_liu_shaoqi", "chi_xiang_ying", "chi_zhang_junmai",
            "ind_mohandas_gandhi", "ind_vallabhbhai_patel",
            "brm_aung_san", "brm_ne_win",
            "phi_emilio_aguinaldo", "phi_luis_taruc",
        ):
            return True
        c4b_gfx = PROJECT_ROOT / "mod" / "interface" / "DHGE_v500_c4b_portraits.gfx"
        if c4b_gfx.is_file() and rel_l in c4b_gfx.read_text(encoding="utf-8", errors="ignore").lower():
            return True
    return False


def check_mod(
    mod_dir: Path,
    dh_dir: Path,
    dh_cn_dir: Path | None = None,
    hooks_path: Path | None = None,
    receipt_path: Path | None = None,
    game_dir: Path | None = None,
    ai_receipt_path: Path | None = None,
    overlay_only: bool = False,
) -> dict:
    errors: list[str] = []
    warnings: list[str] = []

    if not mod_dir.is_dir():
        return {"ok": False, "errors": [f"Mod directory does not exist: {mod_dir}"], "warnings": [], "stats": {}}

    # Auto-fallback from missing Workshop DH_DIR to intact standalone merged base when available
    if not dh_dir.is_dir() and dh_dir == DEFAULT_DH_DIR and DEFAULT_STANDALONE_BASE_DIR.is_dir():
        dh_dir = DEFAULT_STANDALONE_BASE_DIR

    hooks = load_hooks_whitelist(hooks_path) if hooks_path else {}

    # Detect whether dh_dir is a merged standalone package (contains DHGE_tags.txt)
    is_standalone_base = (dh_dir / "common" / "country_tags" / "DHGE_tags.txt").is_file()
    standalone_overlay_tags: set[str] = set()
    if is_standalone_base:
        for tfp in sorted((dh_dir / "common" / "country_tags").glob("DHGE_*.txt")):
            for tn in parse_file(tfp):
                if tn.key and re.fullmatch(r"[A-Z0-9]{3}", tn.key):
                    standalone_overlay_tags.add(tn.key)
    standalone_overlay_tags_l = {t.lower() for t in standalone_overlay_tags}

    # 1. Path collision check
    mod_files = [p for p in sorted(mod_dir.rglob("*")) if p.is_file()]
    if overlay_only and V500_PROMOTED_BASE_FILES:
        mod_files = [p for p in mod_files if rel_posix(p, mod_dir).lower() not in V500_PROMOTED_BASE_FILES]
    dh_all_relpaths = {rel_posix(p, dh_dir).lower() for p in dh_dir.rglob("*") if p.is_file()} if dh_dir.is_dir() else set()
    standalone_overlay_relpaths = (
        {p for p in dh_all_relpaths if is_standalone_dhge_overlay_path(p, standalone_overlay_tags_l)}
        if is_standalone_base
        else set()
    )
    dh_paths = dh_all_relpaths - standalone_overlay_relpaths
    dh_cn_paths = (
        {rel_posix(p, dh_cn_dir).lower() for p in dh_cn_dir.rglob("*") if p.is_file()}
        if dh_cn_dir and dh_cn_dir.is_dir()
        else set()
    )

    for fp in mod_files:
        rel = rel_posix(fp, mod_dir)
        rel_l = rel.lower()
        if rel_l.startswith("history/states/") and fp.suffix.lower() == ".txt" and rel_l not in ALLOWED_STATE_WHITELIST:
            errors.append(
                f"[state-whitelist] {rel} is outside the controlled Northwest + bookmark state manifests "
                f"(nw={len(CONTROLLED_NW_STATE_WHITELIST)}, b1938={len(BOOKMARK_1938_STATE_WHITELIST)}, b1946={len(BOOKMARK_1946_STATE_WHITELIST)}, b1950={len(BOOKMARK_1950_STATE_WHITELIST)})"
            )
        if rel_l in dh_paths and rel_l not in ALLOWED_COLLISION_PATHS:
            errors.append(f"[collision] {rel} collides with Darkest Hour file")
        if rel_l in dh_cn_paths and rel_l not in ALLOWED_COLLISION_PATHS:
            errors.append(f"[collision] {rel} collides with Darkest Hour CN file")

    # 2. descriptor.mod check
    desc_path = mod_dir / "descriptor.mod"
    if not desc_path.is_file():
        errors.append("[descriptor] Missing mod/descriptor.mod")
    else:
        raw_desc = desc_path.read_bytes()
        if raw_desc.startswith(b"\xef\xbb\xbf"):
            errors.append("[bom] mod/descriptor.mod must be UTF-8 without BOM")
        try:
            desc_text = raw_desc.decode("utf-8")
        except UnicodeDecodeError as exc:
            errors.append(f"[encoding] mod/descriptor.mod is not valid UTF-8: {exc}")
            desc_text = ""
        if re.search(r"^\s*replace_path\s*=", desc_text, re.MULTILINE):
            errors.append("[descriptor] replace_path is forbidden in descriptor.mod")
        for pat, label in FORBIDDEN_PATTERNS:
            if pat.search(desc_text):
                errors.append(f"[public-text] Forbidden word '{label}' found in mod/descriptor.mod")

    # 3. Receipt / contract check for controlled overrides (GER_focus.txt & ai_strategy_plans/GER.txt)
    ger_focus_mod = mod_dir / "common" / "national_focus" / "GER_focus.txt"
    override_receipts_path = PROJECT_ROOT / "baseline" / "override_receipts.json"
    ger_unfrozen = False
    if override_receipts_path.is_file():
        try:
            _or_data = json.loads(override_receipts_path.read_text(encoding="utf-8"))
            _ger_or = _or_data.get("overrides", {}).get("common/national_focus/GER_focus.txt", {})
            ger_unfrozen = _ger_or.get("status") == "unfrozen_contract_guarded"
        except Exception:
            ger_unfrozen = False
    if ger_focus_mod.is_file() and receipt_path and receipt_path.is_file() and not ger_unfrozen:
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        actual_hash = hashlib.sha256(ger_focus_mod.read_bytes()).hexdigest()
        expected_hash = receipt.get("output_sha256", "").lower()
        if actual_hash != expected_hash:
            errors.append(
                f"[receipt] mod/common/national_focus/GER_focus.txt SHA-256 ({actual_hash}) "
                f"does not match build receipt ({expected_hash}); regenerate via build_focus_override.py"
            )

    ger_ai_mod = mod_dir / "common" / "ai_strategy_plans" / "GER.txt"
    if ger_ai_mod.is_file():
        if not ai_receipt_path or not ai_receipt_path.is_file():
            errors.append(
                "[receipt] mod/common/ai_strategy_plans/GER.txt exists without a matching ai_plan_build_receipt.json; "
                "generate via build_ai_plan_override.py"
            )
        else:
            ai_receipt = json.loads(ai_receipt_path.read_text(encoding="utf-8"))
            actual_ai_hash = hashlib.sha256(ger_ai_mod.read_bytes()).hexdigest()
            expected_ai_hash = ai_receipt.get("output_sha256", "").lower()
            if actual_ai_hash != expected_ai_hash:
                errors.append(
                    f"[receipt] mod/common/ai_strategy_plans/GER.txt SHA-256 ({actual_ai_hash}) "
                    f"does not match build receipt ({expected_ai_hash}); regenerate via build_ai_plan_override.py"
                )

    # 4. Encoding, BOM, filename prefix, brace balance, no replace/ loc
    for fp in mod_files:
        rel = rel_posix(fp, mod_dir)
        rel_l = rel.lower()
        raw = fp.read_bytes()
        has_bom = raw.startswith(b"\xef\xbb\xbf")

        if fp.suffix.lower() in (".txt", ".gfx", ".gui", ".mod") or (
            fp.suffix.lower() == ".lua" and rel_l.startswith("common/defines/")
        ):
            if has_bom:
                errors.append(f"[bom] {rel} must be UTF-8 without BOM")
            try:
                text = raw.decode("utf-8")
            except UnicodeDecodeError as exc:
                errors.append(f"[encoding] {rel} is not valid UTF-8: {exc}")
                continue
            if fp.suffix.lower() in (".txt", ".gfx", ".gui"):
                ok, b_errs = check_brace_balance(text)
                if not ok:
                    for be in b_errs:
                        errors.append(f"[braces] {rel}: {be}")

        elif fp.suffix.lower() == ".yml" and rel_l.startswith("localisation/"):
            is_promoted_loc = rel_l in V500_PROMOTED_BASE_FILES
            if not is_promoted_loc and "/replace/" in f"/{rel_l}" and rel_l not in ALLOWED_REPLACE_LOC_PATHS:
                errors.append(f"[loc] {rel} must not be inside a replace/ directory")
            if not has_bom:
                errors.append(f"[bom] {rel} must be UTF-8 with BOM")
            try:
                text = (raw[3:] if has_bom else raw).decode("utf-8")
            except UnicodeDecodeError as exc:
                errors.append(f"[encoding] {rel} is not valid UTF-8: {exc}")
                continue
            if not is_promoted_loc:
                for pat, label in FORBIDDEN_PATTERNS:
                    if pat.search(text):
                        errors.append(f"[public-text] Forbidden word '{label}' found in {rel}")
                if re.search(r"Darkest Hour Redux|DH Germany Expanded|至暗时刻[：·]德国扩展", text, re.IGNORECASE):
                    errors.append(f"[brand-name] Disallowed/retired public brand in {rel}; use 'Darkest Hour: Shattered Dawn' / '至暗时刻：破碎黎明'")
                if re.search(r"(kaiserredux|\bkaiserreich\b|\bkx\b|\bkr\b|\btno\b|kx)", text, re.IGNORECASE):
                    errors.append(f"[third-party-mod-ref] Third-party mod reference (KX/KR/TNO/Kaiserredux/Kaiserreich) found in {rel}")
            for lineno, line in enumerate(text.splitlines(), 1):
                st_ln = line.strip()
                if not st_ln or st_ln.startswith("#") or LOC_HDR_LINE_RE.match(line):
                    continue
                m_strict = LOC_STRICT_LINE_RE.match(line)
                if not m_strict:
                    errors.append(
                        f"[loc-line-format] {rel} (line {lineno}): malformed .yml line breaks HOI4 loader for all subsequent keys: {st_ln[:80]}"
                    )
                    break
                if not is_promoted_loc and re.search(r"@(?![A-Z][A-Z0-9]{2}\b)", m_strict.group(2)):
                    warnings.append(
                        f"[loc-at] {rel} (line {lineno}): '@' not followed by a 3-char country tag is parsed as a "
                        "flag icon in HOI4 and swallows the next 3 characters; use another separator"
                    )

        # Filename prefix & zero third-party mod reference rule for new files
        if rel_l not in ALLOWED_COLLISION_PATHS:
            if re.search(r"kx|kaiserredux|kaiserreich", fp.name, re.IGNORECASE):
                errors.append(f"[third-party-mod-ref] Filename {rel} must not contain third-party mod references")
            if fp.suffix.lower() in (".txt", ".gfx") or (
                fp.suffix.lower() == ".lua" and rel_l.startswith("common/defines/")
            ):
                raw_tp = fp.read_text(encoding="utf-8-sig", errors="replace")
                # "Kxng" is how the base package spells Thai division names.
                if re.search(r"(kaiserredux|\bkaiserreich\b|\bkx\b|\bkr\b|\btno\b|kx(?!ng))", raw_tp, re.IGNORECASE):
                    errors.append(f"[third-party-mod-ref] Third-party mod reference found in {rel}")
            is_custom_tag_history = (
                rel_l.startswith("history/countries/")
                and bool(re.match(r"^[A-Z0-9]{3}\s*-\s*.+\.txt$", fp.name))
            )
            is_custom_tag_oob = (
                rel_l.startswith("history/units/")
                and bool(re.match(r"^[A-Z0-9]{3}_.+\.txt$", fp.name))
            )
            if (
                fp.suffix.lower() in (".txt", ".gfx", ".gui", ".yml")
                or (fp.suffix.lower() == ".lua" and rel_l.startswith("common/defines/"))
            ) and not fp.name.startswith(PREFIX) and not is_custom_tag_history and not is_custom_tag_oob:
                errors.append(f"[prefix] New file {rel} must start with '{PREFIX}'")

    # 5. Build DH + Vanilla GFX + Mod symbol index (excluding previously merged DHGE overlay if using standalone base)
    dh_excl_all = standalone_overlay_relpaths
    dh_excl_no_ger = standalone_overlay_relpaths | {"common/national_focus/ger_focus.txt"}
    dh_idx_all = index_root_symbols(dh_dir, exclude_relpaths=dh_excl_all)
    dh_idx_without_ger_focus = index_root_symbols(dh_dir, exclude_relpaths=dh_excl_no_ger)
    mod_idx_new = index_root_symbols(mod_dir, exclude_relpaths={"common/national_focus/ger_focus.txt"})
    mod_idx_all = index_root_symbols(mod_dir)
    vanilla_gfx = index_gfx_only(game_dir)

    combined_focuses = dh_idx_without_ger_focus["focuses"] | mod_idx_all["focuses"]
    if not ger_focus_mod.is_file():
        combined_focuses |= dh_idx_all["focuses"]
    combined_events = dh_idx_all["events"] | mod_idx_new["events"]
    combined_ideas = dh_idx_all["ideas"] | mod_idx_new["ideas"]
    combined_gfx = vanilla_gfx | dh_idx_all["gfx"] | mod_idx_new["gfx"]
    combined_effects = dh_idx_all["scripted_effects"] | mod_idx_new["scripted_effects"]
    combined_triggers = dh_idx_all["scripted_triggers"] | mod_idx_new["scripted_triggers"]
    valid_scope_iterators = load_valid_scope_iterators(game_dir)

    # Index DH + mod valid subunits and sprite textures (for [subunit] & [focus-icon-type] checks)
    valid_subunits: set[str] = set()
    if (dh_dir / "common" / "units").is_dir():
        for uf in (dh_dir / "common" / "units").glob("*.txt"):
            if is_standalone_base and uf.name.lower().startswith(("dhge_", "zzz_dhge_")):
                continue
            for m_su in re.finditer(r"^\t([A-Za-z]\w+)\s*=\s*\{", uf.read_text(encoding="utf-8", errors="ignore"), re.M):
                valid_subunits.add(m_su.group(1))
    if (mod_dir / "common" / "units").is_dir():
        for uf in (mod_dir / "common" / "units").glob("*.txt"):
            for m_su in re.finditer(r"^\t([A-Za-z]\w+)\s*=\s*\{", uf.read_text(encoding="utf-8-sig", errors="ignore"), re.M):
                valid_subunits.add(m_su.group(1))
    # Index DH valid sub-ideologies and concrete equipment IDs
    valid_sub_ideologies: set[str] = set()
    if (dh_dir / "common" / "ideologies").is_dir():
        for ifp in (dh_dir / "common" / "ideologies").glob("*.txt"):
            if is_standalone_base and ifp.name.lower().startswith("dhge_"):
                continue
            itxt = re.sub(r"#[^\n]*", "", ifp.read_text(encoding="utf-8-sig", errors="ignore"))
            for m_ty in re.finditer(r"\btypes\s*=\s*\{", itxt):
                d_b = 0
                pos = m_ty.end() - 1
                while pos < len(itxt):
                    if itxt[pos] == "{":
                        d_b += 1
                    elif itxt[pos] == "}":
                        d_b -= 1
                        if d_b == 0:
                            break
                    pos += 1
                body_ty = itxt[m_ty.end():pos]
                d_in = 0
                for tok_m in re.finditer(r"([A-Za-z0-9_]+)\s*=\s*\{|\{|\}", body_ty):
                    s_tok = tok_m.group(0)
                    if s_tok == "{":
                        d_in += 1
                    elif s_tok == "}":
                        d_in -= 1
                    else:
                        if d_in == 0:
                            valid_sub_ideologies.add(tok_m.group(1))
                        d_in += 1
    valid_equipment_ids: set[str] = set()
    for eq_root, is_dh_eq in (
        (dh_dir / "common" / "units" / "equipment", True),
        (mod_dir / "common" / "units" / "equipment", False),
    ):
        if eq_root.is_dir():
            for efp in eq_root.rglob("*.txt"):
                if is_dh_eq and is_standalone_base and efp.name.lower().startswith(("dhge_", "zzz_dhge_")):
                    continue
                etxt = re.sub(r"#[^\n]*", "", efp.read_text(encoding="utf-8-sig", errors="ignore"))
                m_eq_root = re.search(r"\bequipments\s*=\s*\{", etxt)
                if not m_eq_root:
                    continue
                body_eq = etxt[m_eq_root.end():]
                d_in = 0
                for tok_m in re.finditer(r"([A-Za-z0-9_]+)\s*=\s*\{|\{|\}", body_eq):
                    s_tok = tok_m.group(0)
                    if s_tok == "{":
                        d_in += 1
                    elif s_tok == "}":
                        d_in -= 1
                        if d_in < 0:
                            break
                    else:
                        if d_in == 0:
                            valid_equipment_ids.add(tok_m.group(1))
                        d_in += 1
    # Index recruited characters and DHGE advisor idea_tokens
    recruited_chars: set[str] = set()
    for r_dir in (
        dh_dir / "history" / "countries",
        dh_dir / "history" / "general",
        mod_dir / "history" / "countries",
        mod_dir / "history" / "general",
    ):
        if r_dir.is_dir():
            for rfp in r_dir.glob("*.txt"):
                if r_dir.parent.parent == dh_dir and rel_posix(rfp, dh_dir).lower() in standalone_overlay_relpaths:
                    continue
                for rm in re.finditer(
                    r"\brecruit_character\s*=\s*([A-Za-z0-9_]+)",
                    rfp.read_text(encoding="utf-8-sig", errors="ignore"),
                ):
                    recruited_chars.add(rm.group(1))
    mod_char_idea_owner: dict[str, str] = {}
    if (mod_dir / "common" / "characters").is_dir():
        for cfp in sorted((mod_dir / "common" / "characters").glob("*.txt")):
            ctxt = cfp.read_text(encoding="utf-8-sig", errors="ignore")
            for im in re.finditer(r"\bidea_token\s*=\s*([A-Za-z0-9_]+)", ctxt):
                cm = list(re.finditer(r"^\t([A-Za-z0-9_]+)\s*=\s*\{", ctxt[:im.start()], re.M))
                if cm:
                    mod_char_idea_owner[im.group(1)] = cm[-1].group(1)
    dynamic_advisor_role_tokens: set[str] = set()
    for afp in sorted(mod_dir.rglob("*.txt")):
        atxt = afp.read_text(encoding="utf-8-sig", errors="ignore")
        if "add_advisor_role" not in atxt:
            continue
        for am in re.finditer(r"\badd_advisor_role\s*=\s*\{", atxt):
            chunk = atxt[am.start():am.start() + 600]
            im = re.search(r"\bidea_token\s*=\s*([A-Za-z0-9_]+)", chunk)
            if im:
                dynamic_advisor_role_tokens.add(im.group(1))
    sprite_textures: dict[str, str] = {}
    for base_d in (dh_dir, mod_dir):
        if (base_d / "interface").is_dir():
            for gf in (base_d / "interface").rglob("*.gfx"):
                if base_d == dh_dir and rel_posix(gf, dh_dir).lower() in standalone_overlay_relpaths:
                    continue
                gtxt = gf.read_text(encoding="utf-8", errors="ignore")
                for m_sp in re.finditer(r"spriteType\s*=\s*\{(.*?)\}", gtxt, re.S):
                    blk = m_sp.group(1)
                    mn = re.search(r'name\s*=\s*"([^"]+)"', blk)
                    mt = re.search(r'texturefile\s*=\s*"([^"]+)"', blk, re.I)
                    if mn and mt:
                        tex_rel = mt.group(1).replace("\\", "/")
                        sprite_textures[mn.group(1)] = tex_rel
                        if base_d == mod_dir and rel_posix(gf, mod_dir).lower() not in V500_PROMOTED_BASE_FILES:
                            dh_has_tex = (dh_dir / tex_rel).is_file() and (
                                not is_standalone_base or tex_rel.lower() not in standalone_overlay_relpaths
                            )
                            tex_exists = (
                                (mod_dir / tex_rel).is_file()
                                or dh_has_tex
                                or (game_dir is not None and (game_dir / tex_rel).is_file())
                            )
                            if not tex_exists:
                                errors.append(
                                    f"[gfx-tex] {rel_posix(gf, mod_dir)}: sprite '{mn.group(1)}' textureFile '{tex_rel}' not found in mod, DH, or vanilla"
                                )

    focus_pos_map = index_focus_positions(dh_dir, exclude_relpaths=dh_excl_no_ger)
    if not ger_focus_mod.is_file():
        focus_pos_map.update(index_focus_positions(dh_dir, exclude_relpaths=dh_excl_all))
    focus_pos_map.update(index_focus_positions(mod_dir))

    # 6. Duplicate IDs + Prefix checks across Mod new files
    seen_local: dict[str, dict[str, str]] = {
        "focuses": {},
        "events": {},
        "ideas": {},
        "decisions": {},
        "decision_categories": {},
        "scripted_effects": {},
        "scripted_triggers": {},
    }

    def register_new_id(kind: str, ident: str, rel: str, dh_set: set[str]) -> None:
        ident_l = ident.lower()
        if ident_l in seen_local[kind]:
            errors.append(f"[duplicate] {kind} '{ident}' duplicated (case-insensitive) in {rel} and {seen_local[kind][ident_l]}")
        else:
            seen_local[kind][ident_l] = rel
        if ident in dh_set:
            errors.append(f"[duplicate] {kind} '{ident}' in {rel} collides with Darkest Hour")
        if not ident.startswith(PREFIX) and ident not in hooks:
            errors.append(f"[prefix] {kind} '{ident}' in {rel} lacks '{PREFIX}' prefix and is not in DH_hooks.md")

    new_focus_ids: set[str] = set()
    focus_nodes_to_validate: list[tuple[str, Node, bool]] = []  # (rel, focus_node, is_override_file)

    for fp in sorted((mod_dir / "common" / "national_focus").glob("*.txt")) if (mod_dir / "common" / "national_focus").is_dir() else []:
        rel = rel_posix(fp, mod_dir)
        is_override = rel.lower() in (
            "common/national_focus/ger_focus.txt",
            "common/national_focus/united_nations_shared.txt",
        )
        nodes = parse_file(fp)
        for n in nodes:
            if n.key in ("shared_focus", "joint_focus") and isinstance(n.value, list):
                fid = first_scalar(children_of(n), "id")
                if fid:
                    if not is_override:
                        register_new_id("focuses", fid, rel, dh_idx_all["focuses"])
                        new_focus_ids.add(fid)
                    focus_nodes_to_validate.append((rel, n, is_override))
            elif n.key == "focus_tree" and isinstance(n.value, list):
                for sf_ref in get_nodes(children_of(n), "shared_focus"):
                    sf_id = strip_quotes(sf_ref.value) if isinstance(sf_ref.value, str) else None
                    if sf_id and sf_id not in combined_focuses:
                        errors.append(f"[focus-ref] {rel}: shared_focus '{sf_id}' is not defined")
                for f in get_nodes(children_of(n), "focus"):
                    fid = first_scalar(children_of(f), "id")
                    if fid:
                        if not is_override:
                            register_new_id("focuses", fid, rel, dh_idx_all["focuses"])
                            new_focus_ids.add(fid)
                        focus_nodes_to_validate.append((rel, f, is_override))

    # Validate focus links & icons
    for rel, fnode, is_override in focus_nodes_to_validate:
        kids = children_of(fnode)
        fid = first_scalar(kids, "id") or "<unknown>"
        for pre in get_nodes(kids, "prerequisite"):
            for fn in get_nodes(children_of(pre), "focus"):
                target = strip_quotes(fn.value) if isinstance(fn.value, str) else None
                if target and target not in combined_focuses:
                    errors.append(f"[focus-ref] {rel} ({fid}): prerequisite focus '{target}' not found")
        for mx in get_nodes(kids, "mutually_exclusive"):
            for fn in get_nodes(children_of(mx), "focus"):
                target = strip_quotes(fn.value) if isinstance(fn.value, str) else None
                if target and target not in combined_focuses:
                    errors.append(f"[focus-ref] {rel} ({fid}): mutually_exclusive focus '{target}' not found")
        rel_pos = first_scalar(kids, "relative_position_id")
        if rel_pos and rel_pos not in combined_focuses:
            errors.append(f"[focus-ref] {rel} ({fid}): relative_position_id '{rel_pos}' not found")

        if not is_override:
            abs_x = resolve_abs_x(fid, focus_pos_map)
            if abs_x is not None and abs(abs_x) > MAX_SAFE_FOCUS_X:
                errors.append(
                    f"[focus-layout] {rel} ({fid}): resolved x={abs_x} (abs={abs(abs_x)}) exceeds DH safe clickable limit {MAX_SAFE_FOCUS_X} (M0-4 P4)"
                )
            for icon_node in get_nodes(kids, "icon"):
                if isinstance(icon_node.value, str):
                    icon_val = strip_quotes(icon_node.value)
                    if icon_val.startswith("GFX_") and icon_val not in combined_gfx:
                        errors.append(f"[gfx-ref] {rel} ({fid}): icon '{icon_val}' not defined in DH or mod")
                    elif icon_val in sprite_textures:
                        tex = sprite_textures[icon_val]
                        if "/goals/" not in tex.lower() or "animated_test" in icon_val.lower():
                            errors.append(
                                f"[focus-icon-type] {rel} ({fid}): icon '{icon_val}' points to non-goal texture '{tex}'"
                            )
                    elif icon_val.endswith("_medium"):
                        errors.append(
                            f"[focus-icon-type] {rel} ({fid}): icon '{icon_val}' is an equipment _medium sprite, not a goal icon"
                        )
                elif isinstance(icon_node.value, list):
                    icon_val = first_scalar(children_of(icon_node), "value")
                    if icon_val and icon_val.startswith("GFX_") and icon_val not in combined_gfx:
                        errors.append(f"[gfx-ref] {rel} ({fid}): icon '{icon_val}' not defined in DH or mod")

    # Events in mod (allowlisted DH override files skip DH-namespace/collision duplication checks)
    ev_dir = mod_dir / "events"
    if ev_dir.is_dir():
        for fp in sorted(ev_dir.rglob("*.txt")):
            rel = rel_posix(fp, mod_dir)
            is_ev_override = rel.lower() in ALLOWED_COLLISION_PATHS
            for n in parse_file(fp):
                if n.key == "add_namespace" and isinstance(n.value, str):
                    ns = strip_quotes(n.value)
                    if not is_ev_override and not ns.startswith(PREFIX) and ns not in hooks:
                        errors.append(f"[prefix] Event namespace '{ns}' in {rel} must start with '{PREFIX}'")
                elif n.key in EVENT_TYPES and isinstance(n.value, list):
                    eid = first_scalar(children_of(n), "id")
                    if eid and not is_ev_override:
                        register_new_id("events", eid, rel, dh_idx_all["events"])

    # Ideas in mod (allowlisted DH override files skip DH-collision/prefix checks)
    ideas_dir = mod_dir / "common" / "ideas"
    if ideas_dir.is_dir():
        for fp in sorted(ideas_dir.glob("*.txt")):
            rel = rel_posix(fp, mod_dir)
            is_idea_override = rel.lower() in ALLOWED_COLLISION_PATHS
            for ib in get_nodes(parse_file(fp), "ideas"):
                for cat in children_of(ib):
                    if not isinstance(cat.value, list):
                        continue
                    for idea in children_of(cat):
                        if idea.key and isinstance(idea.value, list) and not is_idea_override:
                            register_new_id("ideas", idea.key, rel, dh_idx_all["ideas"])

    # Decisions & categories in mod
    dec_dir = mod_dir / "common" / "decisions"
    if dec_dir.is_dir():
        for fp in sorted(dec_dir.glob("*.txt")):
            rel = rel_posix(fp, mod_dir)
            is_dec_override = rel.lower() in ALLOWED_COLLISION_PATHS
            for cat in parse_file(fp):
                if cat.key and isinstance(cat.value, list):
                    for dec in children_of(cat):
                        if dec.key and isinstance(dec.value, list) and not is_dec_override:
                            register_new_id("decisions", dec.key, rel, dh_idx_all["decisions"])

    cat_dir = dec_dir / "categories"
    if cat_dir.is_dir():
        for fp in sorted(cat_dir.glob("*.txt")):
            rel = rel_posix(fp, mod_dir)
            is_cat_override = rel.lower() in ALLOWED_COLLISION_PATHS
            for cat in parse_file(fp):
                if cat.key and isinstance(cat.value, list) and not is_cat_override:
                    register_new_id("decision_categories", cat.key, rel, dh_idx_all["decision_categories"])

    # Scripted effects & triggers in mod
    for sub, kind in (
        ("common/scripted_effects", "scripted_effects"),
        ("common/scripted_triggers", "scripted_triggers"),
    ):
        d = mod_dir / Path(sub)
        if d.is_dir():
            for fp in sorted(d.glob("*.txt")):
                rel = rel_posix(fp, mod_dir)
                is_sc_override = rel.lower() in ALLOWED_COLLISION_PATHS
                for n in parse_file(fp):
                    if n.key and isinstance(n.value, list) and not is_sc_override:
                        register_new_id(kind, n.key, rel, dh_idx_all[kind])

    # Performance & pulse-guard check on on_actions
    oa_dir = mod_dir / "common" / "on_actions"
    if oa_dir.is_dir():
        for fp in sorted(oa_dir.glob("*.txt")):
            rel = rel_posix(fp, mod_dir)
            for oa in get_nodes(parse_file(fp), "on_actions"):
                for hook_node in children_of(oa):
                    if hook_node.key and (hook_node.key == "on_daily" or hook_node.key.startswith("on_daily_")):
                        if rel.lower() == "common/on_actions/dh_on_daily.txt" and hook_node.key == "on_daily":
                            continue  # Pre-existing DH Money core; scheduled for Economy 3.0 migration in v4.7.0
                        errors.append(
                            f"[perf] [pulse-guard] {rel}: '{hook_node.key}' is forbidden; use on_weekly or on_monthly"
                        )
                    elif hook_node.key in ("on_weekly", "on_monthly"):
                        for eff_node in get_nodes(children_of(hook_node), "effect"):
                            for direct_child in children_of(eff_node):
                                if direct_child.key in ("every_country", "every_state"):
                                    errors.append(
                                        f"[pulse-guard] {rel} (line {direct_child.line}): unguarded '{direct_child.key}' "
                                        f"directly inside global '{hook_node.key}.effect'; wrap in an explicit guard/filter"
                                    )

    # Character small-portrait historical identity check (forbid borrowing another person's face)
    char_dir = mod_dir / "common" / "characters"
    if char_dir.is_dir():
        char_stop = {"dhge", "sa", "mil", "wei", "red", "fin", "sov", "prc", "chi", "fra", "eng", "usa", "jap", "ita", "spa", "rep", "advisor", "chief", "flieger", "chair", "patriot", "cab", "act1", "adv", "sr", "linlithgow"}
        verified_d2b_small_aliases = {
            ("DHGE_BUL_Prince_Kiril", "GFX_idea_Kyril_Of_Bulgaria"),
            ("DHGE_CAN_JS_Woodsworth", "GFX_idea_JS_Woordworth"),
        }
        for fp in sorted(char_dir.glob("*.txt")):
            rel = rel_posix(fp, mod_dir)
            if rel.lower() in V500_PROMOTED_BASE_FILES:
                continue
            for cb in get_nodes(parse_file(fp), "characters"):
                for ch in children_of(cb):
                    if not ch.key or not isinstance(ch.value, list):
                        continue
                    toks = [t for t in ch.key.lower().split("_") if t and t not in char_stop]
                    surname = toks[-1] if toks else ""
                    for pblk in get_nodes(children_of(ch), "portraits"):
                        for psub in children_of(pblk):
                            if psub.key in ("civilian", "army", "navy") and isinstance(psub.value, list):
                                if not first_scalar(children_of(psub), "small"):
                                    errors.append(
                                        f"[char-block-small] {rel}: character '{ch.key}.{psub.key}' missing 'small' portrait (triggers '_small' runtime error in HOI4 1.20)"
                                    )
                        for sub in walk_nodes(children_of(pblk)):
                            if sub.key == "small" and isinstance(sub.value, str):
                                sp = strip_quotes(sub.value)
                                if sp.startswith(f"GFX_DHGE_idea_{ch.key}") or sp == "GFX_idea_Generic_Minister" or (ch.key, sp) in verified_d2b_small_aliases:
                                    continue
                                if surname and surname not in sp.lower():
                                    warnings.append(
                                        f"[char-small-face] {rel}: character '{ch.key}' uses small portrait '{sp}' whose name does not match surname '{surname}'"
                                    )

    # 7. Deep reference & flag/var prefix checks for all non-override script & GUI files in mod/
    for fp in mod_files:
        rel = rel_posix(fp, mod_dir)
        rel_l = rel.lower()
        if fp.suffix.lower() == ".gui":
            if rel_l in V500_PROMOTED_BASE_FILES:
                continue
            gui_raw = re.sub(r"#[^\n]*", "", fp.read_text(encoding="utf-8", errors="replace"))
            if re.search(r"Darkest Hour Redux|DH Germany Expanded|至暗时刻[：·]德国扩展", gui_raw, re.IGNORECASE):
                errors.append(f"[brand-name] Disallowed/retired public brand in {rel}")
            if re.search(r"(kaiserredux|\bkaiserreich\b|\bkx\b|\bkr\b|\btno\b|kx)", fp.read_text(encoding="utf-8", errors="replace"), re.IGNORECASE):
                errors.append(f"[third-party-mod-ref] Third-party mod reference found in {rel}")
            for sp in sorted(set(re.findall(r'spriteType\s*=\s*"(GFX_[^"]+)"', gui_raw))):
                if sp not in combined_gfx:
                    errors.append(f"[gfx-ref] {rel}: GUI sprite '{sp}' not defined in vanilla, DH, or mod")
            continue
        if fp.suffix.lower() != ".txt" or rel_l in ALLOWED_COLLISION_PATHS:
            if rel_l == "common/ai_strategy_plans/ger.txt":
                for plan_node in parse_file(fp):
                    for nf in get_nodes(children_of(plan_node), "ai_national_focuses"):
                        for item in children_of(nf):
                            if item.key and item.op is None and item.key.startswith(PREFIX) and item.key not in combined_focuses:
                                errors.append(f"[focus-ref] {rel}: AI plan focus '{item.key}' is not defined")
            continue
        raw_text = fp.read_text(encoding="utf-8", errors="replace")
        # Forbid unsupported >= / <= operators outside comments and string literals,
        # and warn on state-scope variable comparisons with '> 0' (HOI4 stores state IDs as negative tokens).
        state_gt_short_re = re.compile(r"check_variable\s*=\s*\{\s*([A-Za-z0-9_]*_state)\s*>\s*0(?:\.0+)?\s*\}")
        state_gt_long_re = re.compile(
            r"check_variable\s*=\s*\{[^{}]*\bvar\s*=\s*([A-Za-z0-9_]*_state)\b[^{}]*\bvalue\s*=\s*0(?:\.0+)?\b[^{}]*\bcompare\s*=\s*greater_than\b"
        )
        for lineno, line in enumerate(raw_text.splitlines(), 1):
            no_cmt = line.split("#", 1)[0]
            if "division" in no_cmt:
                m_div = re.search(
                    r'\bdivision\s*=\s*"(.*)"(?:\s*(?:owner|allow_spawning|prioritize_location|\})|\s*$)',
                    no_cmt,
                )
                if m_div:
                    inner = m_div.group(1)
                    if re.search(r'(?<!\\)"', inner):
                        errors.append(
                            f"[create-unit-quote] {rel} (line {lineno}): unescaped double quote inside create_unit division string"
                        )
            code_part = re.sub(r'"(?:\\.|[^"\\])*"', '""', no_cmt)
            if re.search(r"\bhas_command_power\b", code_part):
                errors.append(
                    f"[invalid-trigger] {rel} (line {lineno}): 'has_command_power' is not a valid HOI4 trigger; use 'command_power'"
                )
            if ">=" in code_part or "<=" in code_part:
                errors.append(
                    f"[syntax] {rel} (line {lineno}): unsupported operator '>=' or '<=' in Clausewitz script; "
                    "use long form check_variable = { var = X value = Y compare = greater_than_or_equals|less_than_or_equals }"
                )
            m_st = state_gt_short_re.search(code_part) or state_gt_long_re.search(code_part)
            if m_st:
                warnings.append(
                    f"[state-var] {rel} (line {lineno}): '{m_st.group(1)} > 0' will fail because HOI4 state scope "
                    "variables are stored as negative fixed-point tokens; use NOT = { check_variable = { "
                    f"{m_st.group(1)} = 0 }} }} instead"
                )
        # Strip comments before GFX scan
        no_comments = re.sub(r"#[^\n]*", "", raw_text)
        if rel_l.startswith("common/national_focus/") and re.search(r"^\s*default\s*=\s*yes\b", no_comments, re.M):
            errors.append(
                f"[focus-default] {rel}: custom focus tree must use 'default = no' (conflicts with DH generic_focus default = yes)"
            )
        for m_eq in re.finditer(
            r"add_equipment_to_stockpile\s*=\s*\{[^}]*?\btype\s*=\s*([A-Za-z0-9_]+)\b",
            no_comments,
        ):
            eq_id = m_eq.group(1)
            if eq_id in ("infantry_equipment", "artillery_equipment", "anti_air_equipment", "support_equipment", "motorized_equipment", "convoy"):
                errors.append(
                    f"[equip-archetype] {rel}: add_equipment_to_stockpile uses bare archetype '{eq_id}'; use a concrete DH equipment variant"
                )
            elif valid_equipment_ids and eq_id not in valid_equipment_ids:
                errors.append(
                    f"[invalid-equip] {rel}: add_equipment_to_stockpile uses unknown DH equipment '{eq_id}'"
                )
        for gfx in sorted(set(GFX_RE.findall(no_comments))):
            if gfx not in combined_gfx:
                errors.append(f"[gfx-ref] {rel}: '{gfx}' not defined in DH or mod")

        nodes = parse_text(raw_text)
        if rel_l.startswith("common/scripted_guis/"):
            for sg_root in get_nodes(nodes, "scripted_gui"):
                for sg_def in children_of(sg_root):
                    for eff_block in get_nodes(children_of(sg_def), "effects"):
                        for desc in walk_nodes(children_of(eff_block)):
                            if desc.key == "log":
                                errors.append(
                                    f"[gui-log] {rel} (line {desc.line}): 'log' inside scripted_gui effects breaks "
                                    "button click execution in HOI4; move diagnostics to a scripted_effect or on_action"
                                )
        for n in walk_nodes(nodes):
            if not n.key:
                continue
            # Validate any_/all_/every_/random_ block iterators against HOI4 docs
            if (
                isinstance(n.value, list)
                and n.key.startswith(SCOPE_ITER_PREFIXES)
                and not n.key.startswith(PREFIX)
                and n.key not in valid_scope_iterators
            ):
                errors.append(
                    f"[scope] {rel} (line {n.line}): '{n.key}' is not a valid HOI4 scope iterator "
                    "(verify against documentation/triggers_documentation.md & effects_documentation.md)"
                )
            # Forbid wrong parameter autonomous_state inside set_autonomy (must be autonomy_state)
            if n.key == "set_autonomy" and isinstance(n.value, list):
                for ch in children_of(n):
                    if ch.key == "autonomous_state":
                        errors.append(
                            f"[set-autonomy] {rel} (line {ch.line}): use 'autonomy_state' instead of 'autonomous_state' inside set_autonomy"
                        )
            # Forbid runtime recruit_character outside history/
            if n.key == "recruit_character" and not rel_l.startswith("history/"):
                errors.append(
                    f"[recruit-runtime] {rel} (line {n.line}): recruit_character must only run in history/ files (otherwise fails after save/reload)"
                )
            # Forbid any_character = { is_character = ... } spam pattern
            if n.key == "any_character" and isinstance(n.value, list):
                for ch in children_of(n):
                    if ch.key == "is_character":
                        errors.append(
                            f"[is-character] {rel} (line {ch.line}): avoid 'any_character = {{ is_character = ... }}'; use 'has_character =' instead"
                        )
            # Validate division_template subunits against DH common/units/
            if n.key == "division_template" and isinstance(n.value, list) and valid_subunits:
                for grp_k in ("regiments", "support", "regimental_support"):
                    for grp in get_nodes(children_of(n), grp_k):
                        for unit_node in children_of(grp):
                            if unit_node.key and unit_node.key not in valid_subunits:
                                errors.append(
                                    f"[subunit] {rel} (line {unit_node.line}): invalid DH subunit '{unit_node.key}' inside division_template.{grp_k}"
                                )
            # Validate country_leader sub-ideologies against DH common/ideologies/
            if n.key == "country_leader" and isinstance(n.value, list) and valid_sub_ideologies:
                sub_ideo = first_scalar(children_of(n), "ideology")
                if sub_ideo and sub_ideo not in valid_sub_ideologies:
                    errors.append(
                        f"[invalid-ideology] {rel} (line {n.line}): '{sub_ideo}' is not a valid DH country_leader sub-ideology"
                    )
            # Reject bare DHGE_* scripted_effect invocations directly inside on_startup.effect (None scope)
            if rel_l.startswith("common/on_actions/") and n.key == "on_startup" and isinstance(n.value, list):
                for eff_n in get_nodes(children_of(n), "effect"):
                    for ch in children_of(eff_n):
                        if ch.key and ch.key.startswith(PREFIX) and isinstance(ch.value, str) and strip_quotes(ch.value) == "yes":
                            errors.append(
                                f"[on-startup-scope] {rel} (line {ch.line}): bare scripted_effect '{ch.key}' inside on_startup.effect runs in None scope; wrap in a country scope"
                            )
            # Validate activate_advisor = DHGE_* is defined in common/characters/ + recruited (or add_advisor_role)
            if n.key == "activate_advisor" and isinstance(n.value, str):
                adv_tok = strip_quotes(n.value)
                if adv_tok.startswith(PREFIX) and adv_tok not in dynamic_advisor_role_tokens:
                    owner_cid = mod_char_idea_owner.get(adv_tok)
                    if not owner_cid:
                        errors.append(
                            f"[advisor-reg] {rel} (line {n.line}): activate_advisor '{adv_tok}' is not defined in mod/common/characters/ or add_advisor_role"
                        )
                    elif owner_cid not in recruited_chars:
                        errors.append(
                            f"[advisor-reg] {rel} (line {n.line}): activate_advisor '{adv_tok}' belongs to unrecruited character '{owner_cid}' (recruit in history/countries/ or history/general/)"
                        )
            # Fired events
            if n.key in EVENT_TYPES:
                if isinstance(n.value, str):
                    ev_id = strip_quotes(n.value)
                    if "." in ev_id and ev_id not in combined_events:
                        errors.append(f"[event-ref] {rel}: event '{ev_id}' not defined in DH or mod")
                elif isinstance(n.value, list):
                    ev_id = first_scalar(children_of(n), "id")
                    if ev_id and "." in ev_id and ev_id not in combined_events:
                        errors.append(f"[event-ref] {rel}: event '{ev_id}' not defined in DH or mod")

            # Ideas referenced
            if n.key in ("add_ideas", "remove_ideas", "has_idea"):
                if isinstance(n.value, str):
                    iid = strip_quotes(n.value)
                    if iid not in combined_ideas:
                        errors.append(f"[idea-ref] {rel}: idea '{iid}' not defined in DH or mod")
                elif isinstance(n.value, list):
                    for child in children_of(n):
                        if child.key and child.op is None and child.key not in combined_ideas:
                            errors.append(f"[idea-ref] {rel}: idea '{child.key}' not defined in DH or mod")
            elif n.key == "swap_ideas" and isinstance(n.value, list):
                for sub_k in ("add_idea", "remove_idea"):
                    iid = first_scalar(children_of(n), sub_k)
                    if iid and iid not in combined_ideas:
                        errors.append(f"[idea-ref] {rel}: swap_ideas {sub_k} '{iid}' not defined in DH or mod")

            # Scripted effect / trigger calls with DHGE_ prefix
            if n.key.startswith(PREFIX) and n.op == "=" and isinstance(n.value, str) and strip_quotes(n.value) in ("yes", "no"):
                if n.key not in combined_effects and n.key not in combined_triggers:
                    # Ignore variable assignments inside variable blocks? Those are under set_variable etc.
                    # Only flag if it clearly looks like a scripted_effect / scripted_trigger invocation
                    if n.key.endswith("_effect") or n.key.endswith("_trigger"):
                        errors.append(f"[scripted-ref] {rel}: '{n.key}' not defined in scripted_effects/triggers")

            # Flag / variable write prefix check
            if n.key in FLAG_WRITE_KEYS or n.key in VAR_WRITE_KEYS:
                target = extract_written_name(n)
                if (
                    target
                    and not target.startswith(PREFIX)
                    and not target.startswith(f"global.{PREFIX}")
                    and not target.startswith("var:")
                    and target not in hooks
                    and not (rel_l.startswith("common/map_modes/") and target in MAP_MODE_ENGINE_TEMP_VARS)
                ):
                    errors.append(
                        f"[prefix] {rel} (line {n.line}): {n.key} target '{target}' lacks '{PREFIX}' prefix "
                        f"and is not registered in docs/DH_hooks.md"
                    )

    # Verify registered DH scripted_effects / scripted_triggers actually exist in DH
    for ident, kind in hooks.items():
        if kind == "scripted_effect" and dh_dir.is_dir() and ident not in dh_idx_all["scripted_effects"]:
            warnings.append(f"[hooks] Registered scripted_effect '{ident}' not found in DH common/scripted_effects/")
        elif kind == "scripted_trigger" and dh_dir.is_dir() and ident not in dh_idx_all["scripted_triggers"]:
            warnings.append(f"[hooks] Registered scripted_trigger '{ident}' not found in DH common/scripted_triggers/")

    # 7b. Permanent HOI4 1.20 / DH guardrails: bookmark refs, 1.20 idea modifiers, DH tech categories
    if (mod_dir / "common" / "bookmarks").is_dir():
        for bfp in sorted((mod_dir / "common" / "bookmarks").glob("*.txt")):
            brel = rel_posix(bfp, mod_dir)
            for bn in walk_nodes(parse_file(bfp)):
                if bn.key == "focuses" and isinstance(bn.value, list):
                    for ch in children_of(bn):
                        if ch.key and ch.op is None and ch.key not in combined_focuses:
                            errors.append(f"[bookmark-ref] {brel} (line {ch.line}): invalid focus '{ch.key}'")
                elif bn.key == "ideas" and isinstance(bn.value, list):
                    for ch in children_of(bn):
                        if ch.key and ch.op is None and ch.key not in combined_ideas:
                            errors.append(f"[bookmark-ref] {brel} (line {ch.line}): invalid idea '{ch.key}'")

    valid_120_mods: set[str] = set()
    if game_dir and (game_dir / "documentation" / "modifiers_documentation.md").is_file():
        md_raw = (game_dir / "documentation" / "modifiers_documentation.md").read_text(encoding="utf-8", errors="ignore")
        valid_120_mods.update(re.findall(r"^\*\s+\[([a-z0-9_]+)\]\(#", md_raw, re.M))
        # Also accept DH custom modifier_definitions and unit/ideology dynamic modifiers
        if (dh_dir / "common" / "modifier_definitions").is_dir():
            for mfp in (dh_dir / "common" / "modifier_definitions").glob("*.txt"):
                for mn in parse_file(mfp):
                    if mn.key:
                        valid_120_mods.add(mn.key)
        if (dh_dir / "common" / "ideologies").is_dir():
            for ifp in (dh_dir / "common" / "ideologies").glob("*.txt"):
                for idos in get_nodes(parse_file(ifp), "ideologies"):
                    for grp in children_of(idos):
                        if grp.key:
                            valid_120_mods.update({f"{grp.key}_drift", f"{grp.key}_acceptance"})
        for broot in (dh_dir / "common" / "buildings", mod_dir / "common" / "buildings", game_dir / "common" / "buildings"):
            if broot.is_dir():
                for bfp in broot.glob("*.txt"):
                    for bblk in get_nodes(parse_file(bfp), "buildings"):
                        for b in children_of(bblk):
                            if b.key:
                                valid_120_mods.update({
                                    f"production_speed_{b.key}_factor",
                                    f"production_cost_{b.key}_factor",
                                    f"state_production_speed_{b.key}_factor",
                                    f"local_building_slots_factor",
                                })
        for rroot in (dh_dir, mod_dir, game_dir):
            if not rroot or not rroot.is_dir():
                continue
            itag_dir = rroot / "common" / "idea_tags"
            if itag_dir.is_dir():
                for tfp in itag_dir.glob("*.txt"):
                    for icat in get_nodes(parse_file(tfp), "idea_categories"):
                        for cat in children_of(icat):
                            for sc in children_of(cat):
                                if sc.key in ("slot", "character_slot") and isinstance(sc.value, str):
                                    valid_120_mods.add(f"{strip_quotes(sc.value)}_cost_factor")
                    for sblk in get_nodes(parse_file(tfp), "slot_ledgers"):
                        for sl in children_of(sblk):
                            if sl.key:
                                valid_120_mods.add(f"{sl.key}_cost_factor")
            udir = rroot / "common" / "units"
            if udir.is_dir():
                for ufp in udir.glob("*.txt"):
                    for subblk in get_nodes(parse_file(ufp), "sub_units"):
                        for u in children_of(subblk):
                            if u.key:
                                valid_120_mods.update({
                                    f"unit_{u.key}_design_cost_factor",
                                    f"experience_gain_{u.key}_combat_factor",
                                    f"experience_gain_{u.key}_training_factor",
                                })
            eqdir = rroot / "common" / "units" / "equipment"
            if eqdir.is_dir():
                for efp in eqdir.glob("*.txt"):
                    for eblk in get_nodes(parse_file(efp), "equipments"):
                        for eq in children_of(eblk):
                            if eq.key:
                                valid_120_mods.add(f"{eq.key}_design_cost_factor")
            uldir = rroot / "common" / "unit_leader"
            if uldir.is_dir():
                for lfp in uldir.glob("*.txt"):
                    for lblk in get_nodes(parse_file(lfp), "leader_traits"):
                        for tr in children_of(lblk):
                            if tr.key:
                                pfx_tr = tr.key if tr.key.startswith("trait_") else f"trait_{tr.key}"
                                valid_120_mods.add(f"{pfx_tr}_xp_gain_factor")
            ct_fp = rroot / "common" / "combat_tactics.txt"
            if ct_fp.is_file():
                for tn in parse_file(ct_fp):
                    if tn.key and tn.key.startswith("tactic_"):
                        valid_120_mods.add(f"{tn.key}_preferred_weight_factor")
    if valid_120_mods and (mod_dir / "common" / "ideas").is_dir():
        for ifp in sorted((mod_dir / "common" / "ideas").glob("*.txt")):
            irel = rel_posix(ifp, mod_dir)
            for ib in get_nodes(parse_file(ifp), "ideas"):
                for cat in children_of(ib):
                    if not isinstance(cat.value, list):
                        continue
                    for idea in children_of(cat):
                        if not isinstance(idea.value, list):
                            continue
                        # Check ONLY direct idea-level modifier = { ... } blocks (skip ai_will_do = { modifier = { ... } } weight blocks)
                        for mn in get_nodes(children_of(idea), "modifier"):
                            if isinstance(mn.value, list):
                                for ch in children_of(mn):
                                    if ch.key and ch.op == "=" and not isinstance(ch.value, list):
                                        if ch.key not in valid_120_mods and not ch.key.startswith("custom_modifier"):
                                            errors.append(f"[modifier-120] {irel} (line {ch.line}): unknown HOI4 1.20 modifier '{ch.key}'")

    valid_tech_cats: set[str] = set()
    if (dh_dir / "common" / "technology_tags").is_dir():
        for tfp in (dh_dir / "common" / "technology_tags").glob("*.txt"):
            for tn in walk_nodes(parse_file(tfp)):
                if tn.key == "technology_categories" and isinstance(tn.value, list):
                    for ch in children_of(tn):
                        if ch.key:
                            valid_tech_cats.add(ch.key)
    if valid_tech_cats:
        for sfp in mod_files:
            if sfp.suffix.lower() != ".txt":
                continue
            srel = rel_posix(sfp, mod_dir)
            if srel.lower().startswith("history/") or srel.lower() in ("common/national_focus/ger_focus.txt", "common/ai_strategy_plans/ger.txt", "events/prc_events.txt", "events/yul_events.txt", "events/sino_japanese_conflict_events.txt"):
                continue
            for tn in walk_nodes(parse_file(sfp)):
                if tn.key == "add_tech_bonus" and isinstance(tn.value, list):
                    for ch in get_nodes(children_of(tn), "category"):
                        cval = strip_quotes(ch.value) if isinstance(ch.value, str) else None
                        if cval and cval not in valid_tech_cats:
                            errors.append(f"[tech-cat] {srel} (line {ch.line}): unknown DH technology category '{cval}'")

    # 7b. v3.0.1 Regression Guards (exp triggers, dynamic equipment tokens, duplicate naval goals, CJK menu font)
    _EXP_TRIGGER_KEYS = {
        "available", "bypass", "allow_branch", "limit", "trigger", "visible",
        "cancel_trigger", "enable", "abort", "allowed", "potential",
        "highlight_states_trigger", "ai_target_trigger", "ai_mission_desire_trigger", "triggers",
    }
    _EXP_EFFECT_KEYS = {
        "completion_reward", "complete_effect", "remove_effect", "timeout_effect",
        "immediate", "option", "effect", "on_add", "on_remove", "cancel_effect",
        "select_effect", "on_complete", "startup_effect",
    }
    _EXP_WEIGHT_PARENTS = {"ai_will_do", "mean_time_to_happen", "ai_chance", "weight"}
    _BANNED_DYN_EQ_RE = re.compile(
        r"\b(num_equipment(?:_in_armies)?@(?:fighter_equipment|Attacker_equipment|medium_tank_aa_equipment))\b"
    )
    _ANY_DYN_EQ_RE = re.compile(r"\bnum_equipment(?:_in_armies)?@([A-Za-z0-9_]+)\b")

    valid_eq_tokens: set[str] = set()
    eq_roots = [dh_dir / "common" / "units" / "equipment"]
    if game_dir:
        eq_roots.append(game_dir / "common" / "units" / "equipment")
    for eq_root in eq_roots:
        if eq_root.is_dir():
            for efp in eq_root.glob("*.txt"):
                try:
                    for eqblk in get_nodes(parse_file(efp), "equipments"):
                        for eq_node in children_of(eqblk):
                            if eq_node.key:
                                valid_eq_tokens.add(eq_node.key)
                except Exception:
                    pass
    if valid_eq_tokens:
        valid_eq_tokens.update({"convoy", "train_equipment"})

    def _walk_exp_triggers(nodes: list, srel_path: str, in_trigger: bool = False, parent_key: str | None = None) -> None:
        for nd in nodes:
            if isinstance(nd.value, list):
                if nd.key in _EXP_TRIGGER_KEYS or (nd.key == "modifier" and parent_key in _EXP_WEIGHT_PARENTS):
                    next_trig = True
                elif nd.key in _EXP_EFFECT_KEYS:
                    next_trig = False
                else:
                    next_trig = in_trigger
                _walk_exp_triggers(nd.value, srel_path, next_trig, nd.key)
            elif in_trigger and nd.key in ("army_experience", "navy_experience", "air_experience"):
                errors.append(
                    f"[exp-trigger] {srel_path} (line {nd.line}): bare '{nd.key}' inside trigger block; use 'has_{nd.key}'"
                )

    for sfp in mod_files:
        if sfp.suffix.lower() != ".txt":
            continue
        srel = rel_posix(sfp, mod_dir)
        srel_l = srel.lower()
        if not (srel_l.startswith("common/") or srel_l.startswith("events/")):
            continue
        if srel_l in ("common/national_focus/ger_focus.txt", "common/ai_strategy_plans/ger.txt", "events/prc_events.txt", "events/yul_events.txt", "events/sino_japanese_conflict_events.txt"):
            continue
        _walk_exp_triggers(parse_file(sfp), srel)
        raw_lines = sfp.read_text(encoding="utf-8", errors="ignore").splitlines()
        for lno, raw_ln in enumerate(raw_lines, 1):
            code_ln = raw_ln.split("#", 1)[0]
            for bm in _BANNED_DYN_EQ_RE.finditer(code_ln):
                errors.append(
                    f"[dyn-token-oos] {srel} (line {lno}): invalid dynamic equipment token '{bm.group(1)}'"
                )
            if valid_eq_tokens:
                for am in _ANY_DYN_EQ_RE.finditer(code_ln):
                    tok = am.group(1)
                    if tok not in valid_eq_tokens and tok not in ("fighter_equipment", "Attacker_equipment", "medium_tank_aa_equipment"):
                        errors.append(
                            f"[dyn-token-oos] {srel} (line {lno}): unknown equipment token '{tok}' in num_equipment@{tok}"
                        )

    dh_naval_goal_dir = dh_dir / "common" / "ai_navy" / "goals"
    mod_naval_goal_dir = mod_dir / "common" / "ai_navy" / "goals"
    if dh_naval_goal_dir.is_dir() and mod_naval_goal_dir.is_dir():
        dh_naval_files = {
            p.name.lower()
            for p in dh_naval_goal_dir.glob("*.txt")
            if not (is_standalone_base and p.name.lower().startswith("dhge_"))
        }
        dh_naval_obj_types: set[str] = set()
        for gfp in dh_naval_goal_dir.glob("*.txt"):
            if is_standalone_base and gfp.name.lower().startswith("dhge_"):
                continue
            for gn in walk_nodes(parse_file(gfp)):
                if gn.key == "objective_type" and isinstance(gn.value, str):
                    dh_naval_obj_types.add(strip_quotes(gn.value))
        for mfp in sorted(mod_naval_goal_dir.glob("*.txt")):
            if mfp.name.lower() in dh_naval_files:
                continue
            mrel = rel_posix(mfp, mod_dir)
            for gn in walk_nodes(parse_file(mfp)):
                if gn.key == "objective_type" and isinstance(gn.value, str):
                    oval = strip_quotes(gn.value)
                    if oval in dh_naval_obj_types:
                        errors.append(
                            f"[naval-goal-dup] {mrel} (line {gn.line}): duplicate objective_type '{oval}' already defined in DH ai_navy/goals"
                        )

    fe_gui = mod_dir / "interface" / "frontendmainview.gui"
    if fe_gui.is_file():
        for gn in walk_nodes(parse_file(fe_gui)):
            if gn.key == "instantTextBoxType" and isinstance(gn.value, list):
                kids = children_of(gn)
                gname = strip_quotes(first_scalar(kids, "name") or "")
                gtext = strip_quotes(first_scalar(kids, "text") or "")
                gfont = strip_quotes(first_scalar(kids, "font") or "")
                if gname == "dh_version_label" or gtext == "DHGE_MENU_VERSION":
                    if re.match(r"^(?:Bebas_Neue|Tempo_Std)", gfont, re.I):
                        errors.append(
                            f"[cjk-font] interface/frontendmainview.gui (line {gn.line}): Latin-only font '{gfont}' on '{gname}' cannot render CJK glyphs"
                        )

    # 7c. v3.0.2 Regression Guards: forbid create_import (HOI4 1.20 CCreateImportEffect NULL-deref CTD) and click_to_front in DHGE_*.gui
    for sfp in mod_files:
        srel = rel_posix(sfp, mod_dir)
        srel_l = srel.lower()
        if sfp.suffix.lower() == ".txt" and (srel_l.startswith("common/") or srel_l.startswith("events/")):
            if srel_l in ("common/national_focus/ger_focus.txt", "common/ai_strategy_plans/ger.txt", "events/prc_events.txt", "events/yul_events.txt", "events/sino_japanese_conflict_events.txt"):
                continue
            for lno, raw_ln in enumerate(sfp.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                code_ln = raw_ln.split("#", 1)[0]
                if re.search(r"\bcreate_import\s*=", code_ln):
                    errors.append(
                        f"[create-import-ctd] {srel} (line {lno}): create_import causes CCreateImportEffect NULL-deref CTD in HOI4 1.20; use DHGE_dyn_auto_trade dynamic modifier"
                    )
        elif sfp.suffix.lower() == ".gui" and srel_l.startswith("interface/dhge_"):
            for lno, raw_ln in enumerate(sfp.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                code_ln = raw_ln.split("#", 1)[0]
                if re.search(r"\bclick_to_front\s*=\s*yes\b", code_ln):
                    errors.append(
                        f"[click-to-front] {srel} (line {lno}): click_to_front = yes in custom DHGE GUI traps ESC / pause menu focus"
                    )

    # 7d. v3.0.3 Regression Guard: Track A non-China AI templates must block all 41 DH country_lock_all_division_template TAGs
    ai_tpl_fp = mod_dir / "common" / "ai_templates" / "DHGE_ai_templates.txt"
    if ai_tpl_fp.is_file():
        required_locked_tags = {
            "GER", "ENG", "FRA", "POL", "JAP", "ITA", "USA", "SOV", "FIN",
            "MEX", "GUA", "HON", "ELS", "NIC", "COS", "PAN", "CUB", "HAI", "DOM",
            "COL", "VEN", "BRA", "URG", "ECU", "PRU", "BOL", "PAR", "CHL", "ARG",
            "RNR", "RND", "RBF", "RKS", "GGP", "ROS", "RUK", "RMO", "RKA", "RTU", "RUR", "RSB",
        }
        tpl_nodes = parse_file(ai_tpl_fp)
        for blk in tpl_nodes:
            if not blk.key or blk.key == "DHGE_Infantry_China":
                continue
            blocked_nodes = [c for c in children_of(blk) if c.key == "blocked_for"]
            if not blocked_nodes:
                errors.append(
                    f"[ai-tpl-lock] common/ai_templates/DHGE_ai_templates.txt ({blk.key}): missing blocked_for for DH locked TAGs"
                )
                continue
            blocked_tags = {
                str(t.value or t.key or "").upper()
                for t in children_of(blocked_nodes[0])
                if (t.value or t.key)
            }
            missing_tags = sorted(required_locked_tags - blocked_tags)
            if missing_tags:
                errors.append(
                    f"[ai-tpl-lock] common/ai_templates/DHGE_ai_templates.txt ({blk.key}): missing {len(missing_tags)} DH locked TAG(s) in blocked_for: {missing_tags[:8]}"
                )

    # 7d. Focus-tree v3.0.3 / v1.1 permanent regression guards:
    #   - [focus-icon-art]: 0 flat GFX_DHGE_goal_* placeholders
    #   - [focus-cost-guard]: hard block cost<=6 (DH FPD=1) AND <=14d ratio > 30% on standard trees (>=20 focuses)
    #   - [hist-path-guard]: Historical Mode lock on multi-fork trees
    #   - [focus-dup-write]: global zero duplicate BoP / persistent variable writes in same focus execution block
    #   - [focus-prereq-row]: zero same-row / upward cross-column prereq bugs on V11_QUALITY_TREES
    #   - [inlay-window]: validate common/focus_inlay_windows/ definitions & focus_tree inlay_window references
    ger_alt_tree_ids = {
        "DHGE_GER_brown_revolution",
        "DHGE_GER_military_empire",
        "DHGE_GER_weimar_republic",
        "DHGE_GER_red_germany",
    }
    focus_xy_map = index_focus_xy(dh_dir, exclude_relpaths=dh_excl_no_ger)
    if not ger_focus_mod.is_file():
        focus_xy_map.update(index_focus_xy(dh_dir, exclude_relpaths=dh_excl_all))
    focus_xy_map.update(index_focus_xy(mod_dir))

    # Index common/focus_inlay_windows/ across DH + Mod and validate mod definitions
    defined_inlay_windows: set[str] = set()
    for base_iw in (dh_dir, mod_dir):
        iw_dir = base_iw / "common" / "focus_inlay_windows"
        if iw_dir.is_dir():
            for iw_fp in sorted(iw_dir.glob("*.txt")):
                if base_iw == dh_dir and is_standalone_base and iw_fp.name.lower().startswith("dhge_"):
                    continue
                for wn in parse_file(iw_fp):
                    if wn.key and isinstance(wn.value, list):
                        defined_inlay_windows.add(wn.key)

    mod_iw_dir = mod_dir / "common" / "focus_inlay_windows"
    if mod_iw_dir.is_dir():
        known_gui_windows = index_gui_window_names([game_dir, dh_dir, mod_dir])
        seen_iw: dict[str, str] = {}
        for iw_fp in sorted(mod_iw_dir.glob("*.txt")):
            iw_rel = rel_posix(iw_fp, mod_dir)
            for wn in parse_file(iw_fp):
                if not wn.key or not isinstance(wn.value, list):
                    continue
                wid = wn.key
                if not wid.startswith(PREFIX):
                    errors.append(f"[prefix] {iw_rel}: focus_inlay_window '{wid}' lacks '{PREFIX}' prefix")
                if wid.lower() in seen_iw:
                    errors.append(f"[duplicate] focus_inlay_window '{wid}' duplicated in {iw_rel} and {seen_iw[wid.lower()]}")
                else:
                    seen_iw[wid.lower()] = iw_rel
                wname = first_scalar(children_of(wn), "window_name")
                if not wname:
                    errors.append(f"[inlay-window] {iw_rel} ({wid}): missing required 'window_name'")
                elif known_gui_windows and wname not in known_gui_windows:
                    errors.append(
                        f"[inlay-window] {iw_rel} ({wid}): window_name '{wname}' not found in any interface/*.gui"
                    )

    v11_tree_focus_ids: dict[str, list[str]] = {}
    nf_dir = mod_dir / "common" / "national_focus"
    if nf_dir.is_dir():
        for nf_fp in sorted(nf_dir.glob("DHGE_*.txt")):
            if nf_fp.name == "DHGE_titlebar_styles.txt":
                continue
            nf_txt = nf_fp.read_text(encoding="utf-8-sig", errors="replace")
            is_v11_quality = nf_fp.name in V11_QUALITY_TREES
            is_v21_overhaul = nf_fp.name in V21_OVERHAUL_TREES
            is_v22_zero_short = nf_fp.name in V22_ZERO_SHORT_TREES
            if is_v11_quality:
                v11_tree_focus_ids[nf_fp.name] = []
            v21_file_focus_ids: Counter[str] = Counter()
            if is_v21_overhaul and re.search(r"\bkeep_completed\s*=\s*no\b", re.sub(r"#[^\n]*", "", nf_txt)):
                errors.append(
                    f"[v21-overhaul-guard] common/national_focus/{nf_fp.name}: forbidden 'keep_completed = no' on V21_OVERHAUL_TREES"
                )
            if re.search(r"\bicon\s*=\s*GFX_DHGE_goal_", nf_txt):
                errors.append(
                    f"[focus-icon-art] common/national_focus/{nf_fp.name}: uses flat placeholder GFX_DHGE_goal_* icon; use verified DH native goal sprites"
                )
            parsed_nf = parse_file(nf_fp)
            shared_tiny_fids: list[str] = []
            shared_short_fids: list[str] = []
            for tnode in parsed_nf:
                if tnode.key in ("shared_focus", "joint_focus") and isinstance(tnode.value, list):
                    fkids = children_of(tnode)
                    fid = first_scalar(fkids, "id") or "?"
                    if is_v11_quality and fid != "?":
                        v11_tree_focus_ids[nf_fp.name].append(fid)
                    if is_v21_overhaul and fid != "?":
                        v21_file_focus_ids[fid] += 1
                        f_xy_v21 = resolve_abs_xy(fid, focus_xy_map)
                        if f_xy_v21 is not None and abs(f_xy_v21[0]) > MAX_SAFE_FOCUS_X:
                            errors.append(
                                f"[v21-overhaul-guard] common/national_focus/{nf_fp.name} ({fid}): "
                                f"resolved abs(x)={abs(f_xy_v21[0])} exceeds MAX_SAFE_FOCUS_X ({MAX_SAFE_FOCUS_X})"
                            )
                    cv = first_scalar(fkids, "cost")
                    if cv:
                        try:
                            cval_s = float(cv)
                            if cval_s <= 6.0:
                                shared_tiny_fids.append(f"{fid}(cost={cv})")
                            if cval_s <= 14.0:
                                shared_short_fids.append(f"{fid}(cost={cv})")
                        except ValueError:
                            pass
                    for eff_k in ("completion_reward", "select_effect"):
                        for eff_blk in get_nodes(fkids, eff_k):
                            dups = find_duplicate_focus_writes(children_of(eff_blk))
                            if dups:
                                desc_dups = [f"{k}:{v}" for k, v in dups[:6]]
                                errors.append(
                                    f"[focus-dup-write] common/national_focus/{nf_fp.name} ({fid}.{eff_k}): "
                                    f"duplicate BoP/variable write(s) in same focus: {desc_dups}"
                                )
                    if is_v11_quality:
                        f_xy = resolve_abs_xy(fid, focus_xy_map)
                        if f_xy is not None:
                            for pre in get_nodes(fkids, "prerequisite"):
                                for pf in get_nodes(children_of(pre), "focus"):
                                    pid = strip_quotes(pf.value) if isinstance(pf.value, str) else None
                                    if pid:
                                        p_xy = resolve_abs_xy(pid, focus_xy_map)
                                        if p_xy is not None and f_xy[1] <= p_xy[1]:
                                            errors.append(
                                                f"[focus-prereq-row] common/national_focus/{nf_fp.name} ({fid}): "
                                                f"prerequisite '{pid}' at y={p_xy[1]} >= focus y={f_xy[1]} (same-row or upward prerequisite)"
                                            )
                    continue
                if tnode.key != "focus_tree":
                    continue
                tkids = children_of(tnode)
                tid = first_scalar(tkids, "id") or nf_fp.stem
                for iw_ref in get_nodes(tkids, "inlay_window"):
                    iw_kids = children_of(iw_ref)
                    iw_id = first_scalar(iw_kids, "id")
                    if not iw_id:
                        errors.append(
                            f"[inlay-window] common/national_focus/{nf_fp.name} ({tid}): inlay_window missing 'id'"
                        )
                    elif iw_id not in defined_inlay_windows:
                        errors.append(
                            f"[inlay-window] common/national_focus/{nf_fp.name} ({tid}): inlay_window '{iw_id}' not defined in common/focus_inlay_windows/"
                        )
                    pos_nodes = get_nodes(iw_kids, "position")
                    if not pos_nodes or first_scalar(children_of(pos_nodes[0]), "x") is None or first_scalar(children_of(pos_nodes[0]), "y") is None:
                        errors.append(
                            f"[inlay-window] common/national_focus/{nf_fp.name} ({tid}): inlay_window '{iw_id or '?'}' missing position {{ x y }}"
                        )
                f_nodes = [c for c in tkids if c.key == "focus"]
                tiny_fids = []
                short_fids = []
                has_y1_fork = False
                for fn in f_nodes:
                    fkids = children_of(fn)
                    fid = first_scalar(fkids, "id") or "?"
                    if is_v11_quality and fid != "?":
                        v11_tree_focus_ids[nf_fp.name].append(fid)
                    if is_v21_overhaul and fid != "?":
                        v21_file_focus_ids[fid] += 1
                        f_xy_v21 = resolve_abs_xy(fid, focus_xy_map)
                        if f_xy_v21 is not None and abs(f_xy_v21[0]) > MAX_SAFE_FOCUS_X:
                            errors.append(
                                f"[v21-overhaul-guard] common/national_focus/{nf_fp.name} ({tid}/{fid}): "
                                f"resolved abs(x)={abs(f_xy_v21[0])} exceeds MAX_SAFE_FOCUS_X ({MAX_SAFE_FOCUS_X})"
                            )
                    cv = first_scalar(fkids, "cost")
                    if cv:
                        try:
                            cval = float(cv)
                            if cval <= 6.0:
                                tiny_fids.append(f"{fid}(cost={cv})")
                            if cval <= 14.0:
                                short_fids.append(f"{fid}(cost={cv})")
                        except ValueError:
                            pass
                    yv = first_scalar(fkids, "y")
                    if yv == "1" and any(c.key == "mutually_exclusive" for c in fkids):
                        has_y1_fork = True
                    for eff_k in ("completion_reward", "select_effect"):
                        for eff_blk in get_nodes(fkids, eff_k):
                            dups = find_duplicate_focus_writes(children_of(eff_blk))
                            if dups:
                                desc_dups = [f"{k}:{v}" for k, v in dups[:6]]
                                errors.append(
                                    f"[focus-dup-write] common/national_focus/{nf_fp.name} ({fid}.{eff_k}): "
                                    f"duplicate BoP/variable write(s) in same focus: {desc_dups}"
                                )
                    if is_v11_quality:
                        f_xy = resolve_abs_xy(fid, focus_xy_map)
                        if f_xy is not None:
                            for pre in get_nodes(fkids, "prerequisite"):
                                for pf in get_nodes(children_of(pre), "focus"):
                                    pid = strip_quotes(pf.value) if isinstance(pf.value, str) else None
                                    if pid:
                                        p_xy = resolve_abs_xy(pid, focus_xy_map)
                                        if p_xy is not None and f_xy[1] <= p_xy[1]:
                                            errors.append(
                                                f"[focus-prereq-row] common/national_focus/{nf_fp.name} ({fid}): "
                                                f"prerequisite '{pid}' at y={p_xy[1]} >= focus y={f_xy[1]} (same-row or upward prerequisite)"
                                            )
                if tiny_fids and tid not in SHORT_FOCUS_TREES:
                    errors.append(
                        f"[focus-cost-guard] common/national_focus/{nf_fp.name} ({tid}): {len(tiny_fids)} focus(es) have cost<=6 (DH FOCUS_POINT_DAYS=1): {tiny_fids[:6]}"
                    )
                if is_v22_zero_short and short_fids:
                    errors.append(
                        f"[v21-overhaul-guard] common/national_focus/{nf_fp.name} ({tid}): "
                        f"{len(short_fids)} focus(es) <=14d forbidden on v2.2.0 certified overhaul tree: {short_fids[:6]}"
                    )
                elif is_v21_overhaul and len(f_nodes) > 0 and (len(short_fids) / len(f_nodes)) > 0.20:
                    errors.append(
                        f"[v21-overhaul-guard] common/national_focus/{nf_fp.name} ({tid}): <=14d focus ratio "
                        f"{len(short_fids)}/{len(f_nodes)} ({len(short_fids) * 100.0 / len(f_nodes):.1f}%) exceeds 20% cap on V21_OVERHAUL_TREES"
                    )
                if len(f_nodes) >= 20 and tid not in SHORT_FOCUS_TREES and (len(short_fids) / len(f_nodes)) > 0.30:
                    errors.append(
                        f"[focus-cost-guard] common/national_focus/{nf_fp.name} ({tid}): <=14d focus ratio "
                        f"{len(short_fids)}/{len(f_nodes)} ({len(short_fids) * 100.0 / len(f_nodes):.1f}%) exceeds 30% cap on standard tree"
                    )
                if has_y1_fork and tid not in ger_alt_tree_ids and "is_historical_focus_on" not in nf_txt:
                    errors.append(
                        f"[hist-path-guard] common/national_focus/{nf_fp.name} ({tid}): multi-branch political tree lacks is_historical_focus_on AI lock"
                    )
            if is_v21_overhaul:
                dup_v21_fids = sorted(k for k, c in v21_file_focus_ids.items() if c > 1)
                if dup_v21_fids:
                    errors.append(
                        f"[v21-overhaul-guard] common/national_focus/{nf_fp.name}: duplicate focus ID(s): {dup_v21_fids[:8]}"
                    )
            if is_v22_zero_short and shared_short_fids:
                errors.append(
                    f"[v21-overhaul-guard] common/national_focus/{nf_fp.name}: "
                    f"{len(shared_short_fids)} shared_focus(es) <=14d forbidden on v2.2.0 certified overhaul tree: {shared_short_fids[:6]}"
                )
            if shared_tiny_fids:
                errors.append(
                    f"[focus-cost-guard] common/national_focus/{nf_fp.name}: {len(shared_tiny_fids)} shared_focus(es) have cost<=6 (DH FOCUS_POINT_DAYS=1): {shared_tiny_fids[:6]}"
                )

    # 7e. v3.0.4 Regression Guard: Every mod country idea must resolve to a real GFX_idea_* sprite (0 question marks)
    _base_dh_missing_idea_icon_caps = {
        "common/ideas/_subject_manager_ideas.txt": 19,
        "common/ideas/ajc.txt": 1,
        "common/ideas/bol.txt": 2,
        "common/ideas/chi.txt": 14,
        "common/ideas/chi_warlord.txt": 1,
        "common/ideas/cze.txt": 3,
        "common/ideas/eng.txt": 24,
        "common/ideas/eth.txt": 2,
        "common/ideas/fin.txt": 1,
        "common/ideas/fra.txt": 4,
        "common/ideas/generic.txt": 5,
        "common/ideas/ger.txt": 2,
        "common/ideas/ger_str.txt": 1,
        "common/ideas/hun.txt": 6,
        "common/ideas/ita.txt": 13,
        "common/ideas/man.txt": 1,
        "common/ideas/saf.txt": 1,
        "common/ideas/sov.txt": 8,
        "common/ideas/tng.txt": 1,
        "common/ideas/tun.txt": 1,
        "common/ideas/tur.txt": 55,
        "common/ideas/usa_dh.txt": 27,
        "common/ideas/vic.txt": 27,
    }
    ideas_dir = mod_dir / "common" / "ideas"
    if ideas_dir.is_dir():
        for idea_fp in sorted(ideas_dir.glob("*.txt")):
            irel = rel_posix(idea_fp, mod_dir)
            missing_sprites: list[tuple[str, str]] = []
            for root_n in parse_file(idea_fp):
                if root_n.key != "ideas":
                    continue
                for sec_n in get_nodes(children_of(root_n), "country"):
                    for idea_n in children_of(sec_n):
                        if not idea_n.key or not isinstance(idea_n.value, list):
                            continue
                        pic_val = first_scalar(children_of(idea_n), "picture")
                        if pic_val and pic_val.startswith("GFX_idea_"):
                            errors.append(
                                f"[idea-icon-guard] {irel} ({idea_n.key}): double-prefixed picture '{pic_val}'; omit 'GFX_idea_' prefix"
                            )
                            continue
                        sprite_key = f"GFX_idea_{pic_val or idea_n.key}"
                        if sprite_key not in combined_gfx:
                            missing_sprites.append((idea_n.key, sprite_key))
            cap = _base_dh_missing_idea_icon_caps.get(irel.lower(), 0)
            if len(missing_sprites) > cap:
                for idea_k, sprite_key in missing_sprites[cap:]:
                    errors.append(
                        f"[idea-icon-guard] {irel} ({idea_k}): missing icon sprite '{sprite_key}' in Vanilla/DH/Mod"
                    )

    # 7f. v3.0.4 -> v4.4.0 Regression Guard: AI templates must never mix mot_recon + recon or exceed 10 support companies (01_DH.lua MAX_DIVISION_SUPPORT_WIDTH = 2 * HEIGHT = 5)
    ai_tpl_dir = mod_dir / "common" / "ai_templates"
    if ai_tpl_dir.is_dir():
        for tpl_fp in sorted(ai_tpl_dir.glob("*.txt")):
            trel = rel_posix(tpl_fp, mod_dir)
            for nd in walk_nodes(parse_file(tpl_fp)):
                if nd.key == "support" and isinstance(nd.value, list):
                    sup_keys = [c.key for c in children_of(nd) if c.key]
                    if "mot_recon" in sup_keys and "recon" in sup_keys:
                        errors.append(
                            f"[ai-tpl-dup-recon] {trel} (line {nd.line}): illegal duplicate mot_recon + recon in same support block"
                        )
                    if len(sup_keys) > 10:
                        errors.append(
                            f"[ai-tpl-sup-cap] {trel} (line {nd.line}): support block has {len(sup_keys)} > 10 companies"
                        )

    # 7g. v1.0.0 Permanent Release Regression Guards:
    #   (1) [ai-tpl-available-for-guard]: overridden DH ai_templates must never shrink DH's available_for whitelist
    #   (2) [sgui-dirty-guard]: interactive player_context scripted_guis with dirty=<var> must mutate <var> in effects
    #   (3) [frontend-weblink-guard]: zero DH Fandom Wiki / DH social web_links in interface/*.gui
    #   (4) [icon-flat-guard]: every mod/gfx/interface/ideas/DHGE_idea_*.png must have >= 900 unique RGB colors
    #   (5) [loc-stale-guard]: zero DHSD / bare v2.0 / legacy v3.0(.x!=4) / 10 Majors / 164 国策 stale text in mod/localisation/
    if ai_tpl_dir.is_dir():
        dh_tpl_dir = dh_dir / "common" / "ai_templates"
        for tpl_fp in sorted(ai_tpl_dir.glob("*.txt")):
            dh_orig = dh_tpl_dir / tpl_fp.name
            if not dh_orig.is_file():
                continue
            dh_avail: dict[str, set[str]] = {}
            for blk in parse_file(dh_orig):
                if not blk.key or not isinstance(blk.value, list):
                    continue
                av_nodes = get_nodes(children_of(blk), "available_for")
                if av_nodes:
                    dh_avail[blk.key] = {
                        str(c.value or c.key or "").upper()
                        for an in av_nodes
                        for c in children_of(an)
                        if (c.value or c.key)
                    }
            mod_avail: dict[str, set[str]] = {}
            for blk in parse_file(tpl_fp):
                if not blk.key or not isinstance(blk.value, list):
                    continue
                av_nodes = get_nodes(children_of(blk), "available_for")
                if av_nodes:
                    mod_avail[blk.key] = {
                        str(c.value or c.key or "").upper()
                        for an in av_nodes
                        for c in children_of(an)
                        if (c.value or c.key)
                    }
            for blk_name, orig_tags in dh_avail.items():
                if blk_name not in mod_avail:
                    errors.append(
                        f"[ai-tpl-available-for-guard] common/ai_templates/{tpl_fp.name} ({blk_name}): "
                        f"dropped DH original available_for whitelist ({sorted(orig_tags)[:8]})"
                    )
                else:
                    dropped = sorted(orig_tags - mod_avail[blk_name])
                    if dropped:
                        errors.append(
                            f"[ai-tpl-available-for-guard] common/ai_templates/{tpl_fp.name} ({blk_name}): "
                            f"shrank DH available_for whitelist, missing {dropped[:8]}"
                        )

    sgui_dir = mod_dir / "common" / "scripted_guis"
    if sgui_dir.is_dir():
        for sg_fp in sorted(sgui_dir.glob("DHGE_*.txt")):
            sg_rel = rel_posix(sg_fp, mod_dir)
            is_strict_v220_sgui = sg_fp.name in SGUI_V220_STRICT_FILES or sg_fp.name.startswith(
                SGUI_V220_STRICT_PREFIXES
            )
            for root_n in parse_file(sg_fp):
                if root_n.key != "scripted_gui":
                    continue
                for win_n in children_of(root_n):
                    if not win_n.key or not isinstance(win_n.value, list):
                        continue
                    wkids = children_of(win_n)
                    ctx = first_scalar(wkids, "context_type")
                    dirty_var = first_scalar(wkids, "dirty")
                    eff_nodes = get_nodes(wkids, "effects")
                    if is_strict_v220_sgui:
                        if not dirty_var:
                            errors.append(
                                f"[sgui-dirty-guard] {sg_rel} ({win_n.key}): missing required 'dirty = <var>' "
                                f"on player-facing v2.2.0+ scripted GUI"
                            )
                        ai_en_nodes = get_nodes(wkids, "ai_enabled")
                        ai_always_no = any(
                            first_scalar(children_of(an), "always") == "no" for an in ai_en_nodes
                        )
                        if not ai_always_no:
                            errors.append(
                                f"[sgui-dirty-guard] {sg_rel} ({win_n.key}): missing required "
                                f"'ai_enabled = {{ always = no }}' on player-facing v2.2.0+ scripted GUI"
                            )
                    if ctx == "player_context" and dirty_var and eff_nodes:
                        has_click = any(
                            c.key and c.key.endswith("_click")
                            for en in eff_nodes
                            for c in children_of(en)
                        )
                        if has_click:
                            mutated = False
                            for en in eff_nodes:
                                for sub in walk_nodes(children_of(en)):
                                    if sub.key in ("add_to_variable", "set_variable") and isinstance(sub.value, list):
                                        if any(c.key == dirty_var for c in children_of(sub)):
                                            mutated = True
                                            break
                                if mutated:
                                    break
                            if not mutated:
                                errors.append(
                                    f"[sgui-dirty-guard] {sg_rel} ({win_n.key}): uses dirty = {dirty_var} "
                                    f"with clickable effects but never mutates {dirty_var} inside effects"
                                )

    gui_dir = mod_dir / "interface"
    dh_weblink_re = re.compile(
        r"wikia\.nocookie\.net|darkest-hour-hoi-iv|reddit\.com/r/DHmod|@darkesthourhoi4|"
        r"open\.spotify\.com/artist/3NOXLFPXjQI8wycztr9QH8|discord\.gg/EvTZfaEyrE",
        re.IGNORECASE,
    )
    if gui_dir.is_dir():
        for gfp in sorted(gui_dir.glob("*.gui")):
            gtxt = gfp.read_text(encoding="utf-8-sig", errors="replace")
            m_wl = dh_weblink_re.search(gtxt)
            if m_wl:
                errors.append(
                    f"[frontend-weblink-guard] interface/{gfp.name}: forbidden DH external link '{m_wl.group(0)}'"
                )

    ideas_gfx_dir = mod_dir / "gfx" / "interface" / "ideas"
    if ideas_gfx_dir.is_dir():
        try:
            from PIL import Image as _PilImage
        except Exception:
            _PilImage = None
        if _PilImage is not None:
            flat_icons: list[str] = []
            for pfp in sorted(ideas_gfx_dir.glob("DHGE_idea_*.png")):
                try:
                    with _PilImage.open(pfp) as im:
                        rgb = im.convert("RGB")
                        cols = rgb.getcolors(maxcolors=4096)
                        if cols is not None and len(cols) < 900:
                            flat_icons.append(f"{pfp.name}({len(cols)}c)")
                except Exception as exc:
                    errors.append(f"[icon-flat-guard] gfx/interface/ideas/{pfp.name}: unreadable PNG ({exc})")
            if flat_icons:
                errors.append(
                    f"[icon-flat-guard] {len(flat_icons)} spirit icon(s) below 900 unique RGB colors (flat placeholder): {flat_icons[:8]}"
                )

    stale_loc_re = re.compile(
        r"\bDHSD\b|\bv2\.0(?!\.\d)\b|\bv3\.[0-9](?:\.\d+)?\b|\bv4\.[0123](?:\.\d+)?\b|\bv4\.4(?!\.1\b)(?:\.\d+)?\b|\b10 Majors\b|十大主要|十大国|164\s*国策",
        re.IGNORECASE,
    )
    loc_root = mod_dir / "localisation"
    if loc_root.is_dir():
        for lfp in sorted(loc_root.rglob("*.yml")):
            lrel = rel_posix(lfp, mod_dir)
            ltxt = lfp.read_text(encoding="utf-8-sig", errors="replace")
            lbody = "\n".join(ln for ln in ltxt.splitlines() if not ln.lstrip().startswith("#"))
            m_st = stale_loc_re.search(lbody)
            if m_st:
                errors.append(
                    f"[loc-stale-guard] {lrel}: stale version/brand marker '{m_st.group(0)}' found"
                )


    # 7h. [colors-guard] If mod overrides common/countries/colors.txt, ensure all DH TAG color entries are preserved
    mod_colors_fp = mod_dir / "common" / "countries" / "colors.txt"
    dh_colors_fp = dh_dir / "common" / "countries" / "colors.txt"
    dh_color_tags: set[str] = set()
    mod_color_tags: set[str] = set()
    if mod_colors_fp.is_file():
        mod_color_tags = {
            n.key
            for n in parse_file(mod_colors_fp)
            if n.key and isinstance(n.value, list) and re.fullmatch(r"[A-Z0-9]{3}", n.key)
        }
    if mod_colors_fp.is_file() and dh_colors_fp.is_file():
        dh_color_tags = {
            n.key
            for n in parse_file(dh_colors_fp)
            if n.key and isinstance(n.value, list) and re.fullmatch(r"[A-Z0-9]{3}", n.key)
        }
        if is_standalone_base:
            dh_color_tags -= standalone_overlay_tags
        dropped_colors = sorted(dh_color_tags - mod_color_tags)
        if dropped_colors:
            errors.append(
                f"[colors-guard] common/countries/colors.txt dropped {len(dropped_colors)} DH TAG color(s): {dropped_colors[:10]}"
            )

    # 7h-2. [dynamic-color-guard] Verify all 50 dynamic country slots D01..D50 exist in mod colors.txt
    if mod_colors_fp.is_file():
        expected_dyn_colors = {f"D{i:02d}" for i in range(1, 51)}
        if (
            (mod_color_tags & expected_dyn_colors)
            or (dh_color_tags & expected_dyn_colors)
            or len(mod_color_tags) >= 50
        ):
            missing_dyn_colors = sorted(expected_dyn_colors - mod_color_tags)
            if missing_dyn_colors:
                errors.append(
                    f"[dynamic-color-guard] common/countries/colors.txt missing {len(missing_dyn_colors)} dynamic country color slot(s) (D01..D50): {missing_dyn_colors[:10]}"
                )

    # 7i. [tag-collision-guard] Verify custom static TAGs never collide with DH tags/aliases & NEA is never in dominions
    dh_reserved_tags: set[str] = set()
    for tag_sub in ("common/country_tags", "common/country_tag_aliases"):
        d_dir = dh_dir / tag_sub
        if d_dir.is_dir():
            for tfp in sorted(d_dir.glob("*.txt")):
                if is_standalone_base and tfp.name.lower().startswith("dhge_"):
                    continue
                for tn in parse_file(tfp):
                    if tn.key and re.fullmatch(r"[A-Z0-9]{3}", tn.key):
                        dh_reserved_tags.add(tn.key)
    mod_tag_dir = mod_dir / "common" / "country_tags"
    if mod_tag_dir.is_dir():
        for tfp in sorted(mod_tag_dir.glob("*.txt")):
            if rel_posix(tfp, mod_dir).lower() in V500_PROMOTED_BASE_FILES:
                continue
            for tn in parse_file(tfp):
                if tn.key and re.fullmatch(r"[A-Z0-9]{3}", tn.key):
                    if tn.key in dh_reserved_tags:
                        errors.append(
                            f"[tag-collision-guard] {rel_posix(tfp, mod_dir)} defines TAG '{tn.key}' which collides with DH country_tags or country_tag_aliases"
                        )
    for dom_rel in (
        "common/national_focus/DHGE_dominions_focus.txt",
        "common/decisions/categories/DHGE_phase4_categories.txt",
    ):
        dfp = mod_dir / dom_rel
        if dfp.is_file():
            dtxt = dfp.read_text(encoding="utf-8-sig", errors="ignore")
            if re.search(r"\btag\s*=\s*NEA\b", dtxt):
                errors.append(
                    f"[tag-collision-guard] {dom_rel} binds 'tag = NEA' (DH Northeastern Army China, NOT Newfoundland!)"
                )

    # 7j. [cosmetic-tag-collision] Verify set_cosmetic_tag never collides with static TAGs, dynamic D01..D50, or non-cosmetic DH aliases
    def _alias_declares_self_cosmetic(alias_node: Node, alias_key: str, in_not: bool = False) -> bool:
        if not isinstance(alias_node.value, list):
            return False
        for ch in alias_node.value:
            ck = (ch.key or "").upper()
            if ck == "NOT":
                if _alias_declares_self_cosmetic(ch, alias_key, in_not=True):
                    return True
            elif not in_not and ch.key == "has_cosmetic_tag" and isinstance(ch.value, str):
                if strip_quotes(ch.value) == alias_key:
                    return True
            elif isinstance(ch.value, list):
                if _alias_declares_self_cosmetic(ch, alias_key, in_not=in_not):
                    return True
        return False

    cosmetic_static_tags: set[str] = set()
    for base_tag_root, is_dh_root in (
        (dh_dir / "common" / "country_tags", True),
        (mod_dir / "common" / "country_tags", False),
    ):
        if base_tag_root.is_dir():
            for tfp in sorted(base_tag_root.glob("*.txt")):
                if is_dh_root and is_standalone_base and tfp.name.lower().startswith("dhge_"):
                    continue
                for tn in parse_file(tfp):
                    if tn.key and re.fullmatch(r"[A-Z0-9]{3}", tn.key):
                        cosmetic_static_tags.add(tn.key)

    cosmetic_non_self_aliases: set[str] = set()
    for base_alias_root, is_dh_root in (
        (dh_dir / "common" / "country_tag_aliases", True),
        (mod_dir / "common" / "country_tag_aliases", False),
    ):
        if base_alias_root.is_dir():
            for afp in sorted(base_alias_root.glob("*.txt")):
                if is_dh_root and is_standalone_base and afp.name.lower().startswith("dhge_"):
                    continue
                for an in parse_file(afp):
                    if an.key and re.fullmatch(r"[A-Z0-9]{3}", an.key):
                        if not _alias_declares_self_cosmetic(an, an.key):
                            cosmetic_non_self_aliases.add(an.key)

    cosmetic_dynamic_tags = {f"D{i:02d}" for i in range(1, 51)}
    for fp_ct in mod_files:
        if fp_ct.suffix.lower() != ".txt":
            continue
        raw_ct = fp_ct.read_text(encoding="utf-8-sig", errors="ignore")
        if "set_cosmetic_tag" not in raw_ct:
            continue
        ct_nc = re.sub(r"#[^\n]*", "", raw_ct)
        if "set_cosmetic_tag" not in ct_nc:
            continue
        rel_ct = rel_posix(fp_ct, mod_dir)
        for node_ct in walk_nodes(parse_text(ct_nc)):
            if node_ct.key == "set_cosmetic_tag" and isinstance(node_ct.value, str):
                ctag = strip_quotes(node_ct.value)
                if not ctag:
                    continue
                if ctag in cosmetic_dynamic_tags:
                    errors.append(
                        f"[cosmetic-tag-collision] {rel_ct}: set_cosmetic_tag = '{ctag}' collides with dynamic country TAG (D01..D50)"
                    )
                elif ctag in cosmetic_static_tags:
                    errors.append(
                        f"[cosmetic-tag-collision] {rel_ct}: set_cosmetic_tag = '{ctag}' collides with static country TAG"
                    )
                elif ctag in cosmetic_non_self_aliases and not (rel_ct.lower() in ("events/fra_events.txt", "common/scripted_effects/_un_scripted_effects.txt") and ctag == "FFL"):
                    errors.append(
                        f"[cosmetic-tag-collision] {rel_ct}: set_cosmetic_tag = '{ctag}' collides with DH country tag alias"
                    )

    # 7k. [faction-template-ref] Verify create_faction_from_template / has_faction_template reference real templates
    faction_tpl_dirs = [
        (d, is_dh_root)
        for d, is_dh_root in (
            (dh_dir / "common" / "factions" / "templates", True),
            (mod_dir / "common" / "factions" / "templates", False),
        )
        if d.is_dir()
    ]
    if faction_tpl_dirs:
        known_faction_templates: set[str] = set()
        for ft_dir, is_dh_root in faction_tpl_dirs:
            for ftfp in sorted(ft_dir.glob("*.txt")):
                if is_dh_root and is_standalone_base and ftfp.name.lower().startswith("dhge_"):
                    continue
                for ftn in parse_file(ftfp):
                    if ftn.key and isinstance(ftn.value, list):
                        known_faction_templates.add(ftn.key)
        for fp_ft in mod_files:
            if fp_ft.suffix.lower() != ".txt":
                continue
            rel_ft = rel_posix(fp_ft, mod_dir)
            if rel_ft.lower().startswith("common/factions/templates/"):
                continue
            raw_ft = fp_ft.read_text(encoding="utf-8-sig", errors="ignore")
            if "create_faction_from_template" not in raw_ft and "has_faction_template" not in raw_ft:
                continue
            ft_nc = re.sub(r"#[^\n]*", "", raw_ft)
            if "create_faction_from_template" not in ft_nc and "has_faction_template" not in ft_nc:
                continue
            for node_ft in walk_nodes(parse_text(ft_nc)):
                if node_ft.key == "has_faction_template" and isinstance(node_ft.value, str):
                    tpl_id = strip_quotes(node_ft.value)
                    if tpl_id and tpl_id not in known_faction_templates:
                        errors.append(
                            f"[faction-template-ref] {rel_ft}: has_faction_template references undefined template '{tpl_id}'"
                        )
                elif node_ft.key == "create_faction_from_template":
                    tpl_id = ""
                    if isinstance(node_ft.value, str):
                        tpl_id = strip_quotes(node_ft.value)
                    elif isinstance(node_ft.value, list):
                        tval = first_scalar(children_of(node_ft), "template")
                        if tval:
                            tpl_id = strip_quotes(tval)
                    if tpl_id and tpl_id not in known_faction_templates:
                        errors.append(
                            f"[faction-template-ref] {rel_ft}: create_faction_from_template references undefined template '{tpl_id}'"
                        )

    # 8. Localisation parity, focus coverage, and v1.1 anti-filler desc/Mad-Libs guards
    en_keys: set[str] = set()
    cn_keys: set[str] = set()
    cn_values: dict[str, str] = {}
    loc_dir = mod_dir / "localisation"
    if (loc_dir / "english").is_dir():
        for fp in sorted((loc_dir / "english").rglob("*_l_english.yml")):
            lang, keys = parse_loc_file(fp)
            if lang != "l_english":
                errors.append(f"[loc] {rel_posix(fp, mod_dir)} missing 'l_english:' header")
            en_keys |= set(keys)
    if (loc_dir / "simp_chinese").is_dir():
        for fp in sorted((loc_dir / "simp_chinese").rglob("*_l_simp_chinese.yml")):
            lang, keys, vals = parse_loc_file_with_values(fp)
            if lang != "l_simp_chinese":
                errors.append(f"[loc] {rel_posix(fp, mod_dir)} missing 'l_simp_chinese:' header")
            cn_keys |= set(keys)
            cn_values.update(vals)

    only_en = sorted(en_keys - cn_keys)
    only_cn = sorted(cn_keys - en_keys)
    if only_en:
        errors.append(f"[loc] Keys in English but missing in simp_chinese ({len(only_en)}): {only_en[:10]}")
    if only_cn:
        errors.append(f"[loc] Keys in simp_chinese but missing in English ({len(only_cn)}): {only_cn[:10]}")

    for fid in sorted(new_focus_ids):
        for req_key in (fid, f"{fid}_desc"):
            if req_key not in en_keys:
                errors.append(f"[loc] New focus '{fid}' missing English key '{req_key}'")
            if req_key not in cn_keys:
                errors.append(f"[loc] New focus '{fid}' missing simp_chinese key '{req_key}'")

    # 8a. Verify DHGE_* event, decision, and decision category keys exist in both EN and CN (post-break aware)
    dhge_req_loc: dict[str, set[str]] = {}
    for fp_l in mod_files:
        rel_l_f = rel_posix(fp_l, mod_dir).lower()
        if fp_l.suffix.lower() != ".txt":
            continue
        if rel_l_f.startswith("events/") and fp_l.name.startswith(PREFIX):
            t_ev = re.sub(r"#[^\n]*", "", fp_l.read_text(encoding="utf-8-sig", errors="ignore"))
            for m_k in re.finditer(r"\b(?:title|desc)\s*=\s*(DHGE_[A-Za-z0-9_.\-]+)\b", t_ev):
                dhge_req_loc.setdefault(m_k.group(1), set()).add(rel_posix(fp_l, mod_dir))
            for m_k in re.finditer(r"\boption\s*=\s*\{\s*name\s*=\s*(DHGE_[A-Za-z0-9_.\-]+)\b", t_ev):
                dhge_req_loc.setdefault(m_k.group(1), set()).add(rel_posix(fp_l, mod_dir))
        elif rel_l_f.startswith("common/decisions/categories/") and fp_l.name.startswith(PREFIX):
            for dn in parse_file(fp_l):
                if dn.key and dn.key.startswith(PREFIX) and isinstance(dn.value, list):
                    dhge_req_loc.setdefault(dn.key, set()).add(rel_posix(fp_l, mod_dir))
        elif rel_l_f.startswith("common/decisions/") and not rel_l_f.startswith("common/decisions/categories/") and fp_l.name.startswith(PREFIX):
            for cat_n in parse_file(fp_l):
                if isinstance(cat_n.value, list):
                    for dec_n in children_of(cat_n):
                        if dec_n.key and dec_n.key.startswith(PREFIX) and isinstance(dec_n.value, list):
                            dhge_req_loc.setdefault(dec_n.key, set()).add(rel_posix(fp_l, mod_dir))
    miss_en_extra = sorted(k for k in dhge_req_loc if k not in en_keys)
    miss_cn_extra = sorted(k for k in dhge_req_loc if k not in cn_keys)
    if miss_en_extra:
        errors.append(f"[loc] Missing English keys for events/decisions ({len(miss_en_extra)}): {miss_en_extra[:10]}")
    if miss_cn_extra:
        errors.append(f"[loc] Missing simp_chinese keys for events/decisions ({len(miss_cn_extra)}): {miss_cn_extra[:10]}")

    # 8b. Anti-filler CN description quality guards scoped to V11_QUALITY_TREES
    for tree_fname, fids in sorted(v11_tree_focus_ids.items()):
        cleaned_descs: list[tuple[str, str]] = []
        for fid in fids:
            dk = f"{fid}_desc"
            if dk in cn_values:
                cleaned_descs.append((fid, clean_cn_desc_text(cn_values[dk])))
        if not cleaned_descs:
            continue
        lengths = [len(c) for _, c in cleaned_descs]
        too_short = [f"{fid}({len(c)}c)" for fid, c in cleaned_descs if len(c) < 40]
        if too_short:
            errors.append(
                f"[focus-desc-len] common/national_focus/{tree_fname}: {len(too_short)} focus(es) have CN desc < 40 chars: {too_short[:8]}"
            )
        med_len = statistics.median(lengths)
        if med_len < 70:
            errors.append(
                f"[focus-desc-len] common/national_focus/{tree_fname}: median CN focus desc length {med_len:.1f} < 70 chars"
            )
        suffix_counts: Counter[str] = Counter(c[-18:] for _, c in cleaned_descs if len(c) >= 18)
        repeated_suffixes = [(suf, cnt) for suf, cnt in suffix_counts.most_common() if cnt >= 5]
        if repeated_suffixes:
            sample = ", ".join(f"'{suf}'(x{cnt})" for suf, cnt in repeated_suffixes[:3])
            errors.append(
                f"[focus-madlibs] common/national_focus/{tree_fname}: repeated >=18-char CN suffix >=5 times: {sample}"
            )

    # 8c. v2.0.2 Permanent Regression Gates: [loc-cost-blocked], [tga-origin], [dm-tex], [promote-char], [dup-leader-role], [nap-guard]
    # 8c-1. [loc-cost-blocked] Every custom_cost_text key must have <key> and <key>_blocked in EN and CN
    dec_root = mod_dir / "common" / "decisions"
    if dec_root.is_dir():
        base_en_keys: set[str] | None = None
        base_cn_keys: set[str] | None = None
        for dfp in sorted(dec_root.glob("*.txt")):
            drel = rel_posix(dfp, mod_dir)
            dtxt = re.sub(r"#[^\n]*", "", dfp.read_text(encoding="utf-8-sig", errors="ignore"))
            matches = list(re.finditer(r"\bcustom_cost_text\s*=\s*([A-Za-z0-9_]+)\b", dtxt))
            if not matches:
                continue
            is_dhge = dfp.name.upper().startswith("DHGE_")
            if not is_dhge and base_en_keys is None:
                base_en_keys, base_cn_keys = set(), set()
                for root_loc in (dh_dir, dh_cn_dir, game_dir):
                    if root_loc is None or not root_loc.is_dir():
                        continue
                    en_sub = root_loc / "localisation" / "english"
                    if en_sub.is_dir():
                        for fp_l in en_sub.rglob("*_l_english.yml"):
                            _, ks = parse_loc_file(fp_l)
                            base_en_keys |= set(ks)
                    cn_sub = root_loc / "localisation" / "simp_chinese"
                    if cn_sub.is_dir():
                        for fp_l in cn_sub.rglob("*_l_simp_chinese.yml"):
                            _, ks = parse_loc_file(fp_l)
                            base_cn_keys |= set(ks)
            en_pool = en_keys if is_dhge else (en_keys | (base_en_keys or set()))
            cn_pool = cn_keys if is_dhge else (cn_keys | (base_cn_keys or set()))
            for m_cc in matches:
                ck = m_cc.group(1)
                for rk in (ck, f"{ck}_blocked"):
                    if rk not in en_pool:
                        errors.append(f"[loc-cost-blocked] {drel}: custom_cost_text key '{rk}' missing in English loc")
                    if rk not in cn_pool:
                        errors.append(f"[loc-cost-blocked] {drel}: custom_cost_text key '{rk}' missing in simp_chinese loc")

    # 8c-2. [tga-origin] Uncompressed TGA flags in mod/gfx/flags must use Clausewitz bottom-left origin (desc & 0x20 == 0)
    flags_root = mod_dir / "gfx" / "flags"
    if flags_root.is_dir():
        bad_tgas: list[str] = []
        for tfp in sorted(flags_root.rglob("*.tga")):
            hdr = tfp.read_bytes()[:18]
            if len(hdr) == 18 and hdr[2] == 2 and (hdr[17] & 0x20):
                bad_tgas.append(rel_posix(tfp, flags_root))
        if bad_tgas:
            errors.append(
                f"[tga-origin] {len(bad_tgas)} flag TGA(s) use top-left origin (desc bit 0x20 set; renders upside-down in HOI4): {bad_tgas[:8]}"
            )

    # 8c-3. [dm-tex] Dynamic modifier icons must resolve to an existing texture file in mod, DH, or vanilla
    dm_root = mod_dir / "common" / "dynamic_modifiers"
    if dm_root.is_dir():
        van_sprite_textures: dict[str, str] = {}
        if game_dir is not None and (game_dir / "interface").is_dir():
            for gf in (game_dir / "interface").rglob("*.gfx"):
                gtxt = gf.read_text(encoding="utf-8", errors="ignore")
                for m_sp in re.finditer(r"spriteType\s*=\s*\{(.*?)\}", gtxt, re.I | re.S):
                    blk = m_sp.group(1)
                    mn = re.search(r'name\s*=\s*"([^"]+)"', blk, re.I)
                    mt = re.search(r'texturefile\s*=\s*"([^"]+)"', blk, re.I)
                    if mn and mt and mn.group(1) not in van_sprite_textures:
                        van_sprite_textures[mn.group(1)] = mt.group(1).replace("\\", "/")
        all_sprite_tex = {**van_sprite_textures, **sprite_textures}
        for dmfp in sorted(dm_root.glob("*.txt")):
            dmrel = rel_posix(dmfp, mod_dir)
            if dmrel.lower() in V500_PROMOTED_BASE_FILES:
                continue
            dmtxt = re.sub(r"#[^\n]*", "", dmfp.read_text(encoding="utf-8-sig", errors="ignore"))
            for m_ic in re.finditer(r"\bicon\s*=\s*\"?(GFX_[A-Za-z0-9_]+)\"?", dmtxt):
                ic = m_ic.group(1)
                tex = all_sprite_tex.get(ic)
                if tex:
                    tex_ok = (
                        (mod_dir / tex).is_file()
                        or (dh_dir / tex).is_file()
                        or (game_dir is not None and (game_dir / tex).is_file())
                    )
                    if not tex_ok:
                        errors.append(f"[dm-tex] {dmrel}: dynamic modifier icon '{ic}' texture '{tex}' missing on disk")
                elif game_dir is not None and ic not in combined_gfx:
                    errors.append(f"[dm-tex] {dmrel}: dynamic modifier icon '{ic}' sprite not defined")
            if dmfp.name in STATE_DYNMOD_STRICT_FILES:
                for dm_n in parse_file(dmfp):
                    if dm_n.key and isinstance(dm_n.value, list):
                        if not get_nodes(children_of(dm_n), "remove_trigger"):
                            errors.append(
                                f"[state-dynmod-remove] {dmrel} ({dm_n.key}): state-scoped dynamic_modifier missing 'remove_trigger'"
                            )

    # 8c-4 & 8c-5. [promote-char] & [dup-leader-role] Static character leader-role validation
    char_cl_roles: dict[str, list[str]] = {}
    for c_base in (dh_dir, mod_dir):
        c_dir = c_base / "common" / "characters"
        if not c_dir.is_dir():
            continue
        for cfp in sorted(c_dir.glob("*.txt")):
            if c_base == dh_dir and rel_posix(cfp, dh_dir).lower() in standalone_overlay_relpaths:
                continue
            ctxt = re.sub(r"#[^\n]*", "", cfp.read_text(encoding="utf-8-sig", errors="ignore"))
            for cm in re.finditer(r"(?m)^\t([A-Za-z0-9_]+)\s*=\s*\{", ctxt):
                cid = cm.group(1)
                depth = 0
                pos = cm.end() - 1
                while pos < len(ctxt):
                    if ctxt[pos] == "{":
                        depth += 1
                    elif ctxt[pos] == "}":
                        depth -= 1
                        if depth == 0:
                            break
                    pos += 1
                cblk = ctxt[cm.end() - 1 : pos + 1]
                ideos: list[str] = []
                for clm in re.finditer(r"\bcountry_leader\s*=\s*\{", cblk):
                    d2 = 0
                    p2 = clm.end() - 1
                    while p2 < len(cblk):
                        if cblk[p2] == "{":
                            d2 += 1
                        elif cblk[p2] == "}":
                            d2 -= 1
                            if d2 == 0:
                                break
                        p2 += 1
                    im = re.search(r"\bideology\s*=\s*([A-Za-z0-9_]+)", cblk[clm.end() - 1 : p2 + 1])
                    if im:
                        ideos.append(im.group(1))
                char_cl_roles[cid] = ideos

    for fp_chk in mod_files:
        if fp_chk.suffix.lower() != ".txt":
            continue
        rel_chk = rel_posix(fp_chk, mod_dir)
        if rel_chk.lower().startswith("history/"):
            continue
        txt_chk = re.sub(r"#[^\n]*", "", fp_chk.read_text(encoding="utf-8-sig", errors="ignore"))
        if "promote_character" in txt_chk:
            for pm in re.finditer(r"\bpromote_character\s*=\s*(\{[^}]+\}|[A-Za-z0-9_]+)", txt_chk):
                arg = pm.group(1).strip()
                if arg.startswith("{"):
                    cm = re.search(r"\bcharacter\s*=\s*([A-Za-z0-9_]+)", arg)
                    im = re.search(r"\bideology\s*=\s*([A-Za-z0-9_]+)", arg)
                    cname = cm.group(1) if cm else None
                    req_ideo = im.group(1) if im else None
                else:
                    cname = arg
                    req_ideo = None
                if not cname or cname not in char_cl_roles:
                    continue
                roles = char_cl_roles[cname]
                pre_ctx = txt_chk[max(0, pm.start() - 200) : pm.start()]
                if len(roles) > 1 and not req_ideo:
                    errors.append(
                        f"[promote-char] {rel_chk}: bare promote_character = {cname} ambiguous for multi-role character {roles}; specify ideology"
                    )
                elif (
                    len(roles) == 0
                    and "can_be_country_leader" not in pre_ctx
                    and "has_ideology" not in pre_ctx
                    and "add_country_leader_role" not in txt_chk[max(0, pm.start() - 600) : pm.start()]
                ):
                    errors.append(
                        f"[promote-char] {rel_chk}: promote_character on '{cname}' which has 0 static country_leader roles and no can_be_country_leader guard"
                    )
        if "add_country_leader_role" in txt_chk:
            for am in re.finditer(r"\badd_country_leader_role\s*=\s*\{", txt_chk):
                d2 = 0
                p2 = am.end() - 1
                while p2 < len(txt_chk):
                    if txt_chk[p2] == "{":
                        d2 += 1
                    elif txt_chk[p2] == "}":
                        d2 -= 1
                        if d2 == 0:
                            break
                    p2 += 1
                ablk = txt_chk[am.end() - 1 : p2 + 1]
                cm = re.search(r"\bcharacter\s*=\s*([A-Za-z0-9_]+)", ablk)
                im = re.search(r"\bideology\s*=\s*([A-Za-z0-9_]+)", ablk)
                if cm and im and im.group(1) in char_cl_roles.get(cm.group(1), []):
                    errors.append(
                        f"[dup-leader-role] {rel_chk}: add_country_leader_role duplicates existing '{im.group(1)}' role on '{cm.group(1)}'"
                    )
        # 8c-6. [nap-guard] Non-aggression pact activation outside history/ must be guarded against already-active pact
        if "non_aggression_pact" in txt_chk:
            for nm in re.finditer(r"\bdiplomatic_relation\s*=\s*\{([^}]*relation\s*=\s*non_aggression_pact[^}]*)\}", txt_chk, re.S):
                if "active = yes" in nm.group(1):
                    pre_ctx = txt_chk[max(0, nm.start() - 220) : nm.start()]
                    if "has_non_aggression_pact_with" not in pre_ctx:
                        errors.append(
                            f"[nap-guard] {rel_chk}: unguarded diplomatic_relation non_aggression_pact active = yes without has_non_aggression_pact_with check"
                        )

    # 8d. v2.1.0 Permanent Regression Gates: [wargoal-date-guard], [advisor-small-portrait], [font-gfx-syntax], [ai-tpl-tech-guard]
    # 8d-1. [wargoal-date-guard]: Non-Act2 DHGE focus create_wargoal calls must carry a date/war/historical guard and telemetry log
    act2_wargoal_file_prefixes = (
        "dhge_act2_",
        "dhge_gcw_",
        "dhge_cold_war_",
        "dhge_europe_",
        "dhge_eastasia_",
        "dhge_med_",
        "dhge_russia_",
        "dhge_tofa_",
        "dhge_sphere_",
    )
    wargoal_guard_re = re.compile(
        r"\b(?:date\s*>|is_historical_focus_on\s*=\s*no\b|has_global_flag\s*=\s*(?:DHGE_act2|second_sino_japanese_war|sino_japanese_war|DHGE_ww2|DHGE_marco_polo|spanish_civil_war|DHGE_)|has_war_with\s*=|has_war\s*=\s*yes\b|DHGE_WARGOAL_EXEMPT\b)"
    )
    nf_dir_wg = mod_dir / "common" / "national_focus"
    if nf_dir_wg.is_dir():
        for ffp in sorted(nf_dir_wg.glob("DHGE_*.txt")):
            frel = rel_posix(ffp, mod_dir)
            fname_l = ffp.name.lower()
            is_act2_file = fname_l.startswith(act2_wargoal_file_prefixes)
            raw_ftxt = ffp.read_text(encoding="utf-8-sig", errors="ignore")
            if "create_wargoal" not in raw_ftxt:
                continue
            for fm in re.finditer(r"(?m)^\t(?:focus|shared_focus|joint_focus)\s*=\s*\{", raw_ftxt):
                d2 = 0
                p2 = fm.end() - 1
                while p2 < len(raw_ftxt):
                    ch = raw_ftxt[p2]
                    if ch == "{":
                        d2 += 1
                    elif ch == "}":
                        d2 -= 1
                        if d2 == 0:
                            break
                    p2 += 1
                fblk = raw_ftxt[fm.start() : p2 + 1]
                fblk_nc = re.sub(r"#[^\n]*", "", fblk)
                if "create_wargoal" not in fblk_nc:
                    continue
                mid = re.search(r"\bid\s*=\s*([A-Za-z0-9_]+)", fblk_nc)
                fid = mid.group(1) if mid else "<unknown>"
                if not is_act2_file and not wargoal_guard_re.search(fblk):
                    errors.append(
                        f"[wargoal-date-guard] {frel}: focus '{fid}' has create_wargoal without date/war/historical guard"
                    )
                if "DHGE_WARGOAL" not in fblk_nc:
                    errors.append(
                        f"[wargoal-date-guard] {frel}: focus '{fid}' has create_wargoal without DHGE_WARGOAL telemetry log"
                    )

    ev_dir_wg = mod_dir / "events"
    if ev_dir_wg.is_dir():
        for efp in sorted(ev_dir_wg.rglob("DHGE_*.txt")):
            erel = rel_posix(efp, mod_dir)
            raw_etxt = efp.read_text(encoding="utf-8-sig", errors="ignore")
            etxt_nc = re.sub(r"#[^\n]*", "", raw_etxt)
            if "create_wargoal" not in etxt_nc:
                continue
            for m_wg in re.finditer(r"\bcreate_wargoal\s*=\s*\{", etxt_nc):
                ctx_around = etxt_nc[max(0, m_wg.start() - 500) : min(len(etxt_nc), m_wg.end() + 200)]
                if "DHGE_WARGOAL" not in ctx_around:
                    errors.append(
                        f"[wargoal-date-guard] {erel}: create_wargoal lacks nearby DHGE_WARGOAL telemetry log"
                    )

    # 8d-2. [advisor-small-portrait]: Characters receiving add_advisor_role in mod/ must have a small portrait defined or set_portraits
    char_has_small: dict[str, bool] = {}
    for c_base in (dh_dir, mod_dir):
        c_dir = c_base / "common" / "characters"
        if not c_dir.is_dir():
            continue
        for cfp in sorted(c_dir.glob("*.txt")):
            if c_base == dh_dir and rel_posix(cfp, dh_dir).lower() in standalone_overlay_relpaths:
                continue
            ctxt = re.sub(r"#[^\n]*", "", cfp.read_text(encoding="utf-8-sig", errors="ignore"))
            for cm in re.finditer(r"(?m)^\t([A-Za-z0-9_]+)\s*=\s*\{", ctxt):
                cid = cm.group(1)
                d2 = 0
                p2 = cm.end() - 1
                while p2 < len(ctxt):
                    if ctxt[p2] == "{":
                        d2 += 1
                    elif ctxt[p2] == "}":
                        d2 -= 1
                        if d2 == 0:
                            break
                    p2 += 1
                cblk = ctxt[cm.end() - 1 : p2 + 1]
                char_has_small[cid] = bool(re.search(r"\bsmall\s*=\s*\"?GFX_[A-Za-z0-9_]+\"?", cblk))

    set_portraits_small_chars: set[str] = set()
    for fp_sp in mod_files:
        if fp_sp.suffix.lower() != ".txt":
            continue
        sp_txt = re.sub(r"#[^\n]*", "", fp_sp.read_text(encoding="utf-8-sig", errors="ignore"))
        if "set_portraits" not in sp_txt:
            continue
        for sm in re.finditer(r"\bset_portraits\s*=\s*\{", sp_txt):
            d2 = 0
            p2 = sm.end() - 1
            while p2 < len(sp_txt):
                if sp_txt[p2] == "{":
                    d2 += 1
                elif sp_txt[p2] == "}":
                    d2 -= 1
                    if d2 == 0:
                        break
                p2 += 1
            sblk = sp_txt[sm.end() - 1 : p2 + 1]
            cm = re.search(r"\bcharacter\s*=\s*([A-Za-z0-9_]+)", sblk)
            if cm and re.search(r"\bsmall\s*=\s*\"?GFX_[A-Za-z0-9_]+\"?", sblk):
                set_portraits_small_chars.add(cm.group(1))

    for fp_adv in mod_files:
        if fp_adv.suffix.lower() != ".txt":
            continue
        rel_adv = rel_posix(fp_adv, mod_dir)
        adv_txt = re.sub(r"#[^\n]*", "", fp_adv.read_text(encoding="utf-8-sig", errors="ignore"))
        if "add_advisor_role" not in adv_txt:
            continue
        for am in re.finditer(r"\badd_advisor_role\s*=\s*\{", adv_txt):
            d2 = 0
            p2 = am.end() - 1
            while p2 < len(adv_txt):
                if adv_txt[p2] == "{":
                    d2 += 1
                elif adv_txt[p2] == "}":
                    d2 -= 1
                    if d2 == 0:
                        break
                p2 += 1
            ablk = adv_txt[am.end() - 1 : p2 + 1]
            cm = re.search(r"\bcharacter\s*=\s*([A-Za-z0-9_]+)", ablk)
            if cm:
                cid = cm.group(1)
                if cid in char_has_small and not char_has_small[cid] and cid not in set_portraits_small_chars:
                    errors.append(
                        f"[advisor-small-portrait] {rel_adv}: add_advisor_role target '{cid}' lacks a small portrait in characters or set_portraits"
                    )

    # 8d-3. [font-gfx-syntax]: Validate core_chinese.gfx / load_screen.gfx / _Fonts.gfx for removed fonts & duplicate fontfiles
    dead_removed_fonts = {"mapfont_small", "main_24", "messagelog", "vic_18s", "fps_font"}
    for fgfx_name in ("core_chinese.gfx", "load_screen.gfx", "_Fonts.gfx"):
        fgfx_fp = mod_dir / "interface" / fgfx_name
        if not fgfx_fp.is_file():
            continue
        fgfx_rel = rel_posix(fgfx_fp, mod_dir)
        fgfx_txt = re.sub(r"#[^\n]*", "", fgfx_fp.read_text(encoding="utf-8-sig", errors="ignore"))
        if fgfx_name == "core_chinese.gfx":
            for bm in re.finditer(r"\bbitmapfont_override\s*=\s*\{", fgfx_txt):
                d2 = 0
                p2 = bm.end() - 1
                while p2 < len(fgfx_txt):
                    if fgfx_txt[p2] == "{":
                        d2 += 1
                    elif fgfx_txt[p2] == "}":
                        d2 -= 1
                        if d2 == 0:
                            break
                    p2 += 1
                bblk = fgfx_txt[bm.end() - 1 : p2 + 1]
                nm = re.search(r'\bname\s*=\s*"([^"]+)"', bblk)
                if nm and nm.group(1).lower() in dead_removed_fonts:
                    errors.append(
                        f"[font-gfx-syntax] {fgfx_rel}: bitmapfont_override references removed font '{nm.group(1)}'"
                    )
        for ffm in re.finditer(r"\bfontfiles\s*=\s*\{([^}]*)\}", fgfx_txt, re.S):
            entries = re.findall(r'"([^"]+)"', ffm.group(1))
            seen_ff: set[str] = set()
            for ent in entries:
                ent_l = ent.lower()
                if ent_l in seen_ff:
                    errors.append(
                        f"[font-gfx-syntax] {fgfx_rel}: duplicate fontfile '{ent}' inside fontfiles block"
                    )
                seen_ff.add(ent_l)

    # 8d-4. [ai-tpl-tech-guard]: Every mod/common/ai_templates/*.txt target_template using active=no subunits must check has_tech
    locked_subunits: set[str] = {
        "garrison",
        "marine",
        "mountaineers",
        "paratrooper",
        "motorized",
        "motorized_artillery_battalion",
        "engineer",
        "recon",
        "mot_recon",
        "field_hospital",
        "logistics_company",
        "military_police",
        "signal_company",
        "maintenance_company",
        "ranger_battalion",
    }
    units_dir = dh_dir / "common" / "units"
    if units_dir.is_dir():
        for ufp in sorted(units_dir.glob("*.txt")):
            utxt = re.sub(r"#[^\n]*", "", ufp.read_text(encoding="utf-8-sig", errors="ignore"))
            for un in parse_text(utxt):
                if un.key == "sub_units" and isinstance(un.value, list):
                    for su in children_of(un):
                        if su.key and isinstance(su.value, list):
                            act = first_scalar(children_of(su), "active")
                            if act and act.lower() == "no":
                                locked_subunits.add(su.key)

    aitpl_dir = mod_dir / "common" / "ai_templates"
    if aitpl_dir.is_dir():
        for tfp in sorted(aitpl_dir.glob("*.txt")):
            trel = rel_posix(tfp, mod_dir)
            ttxt = re.sub(r"#[^\n]*", "", tfp.read_text(encoding="utf-8-sig", errors="ignore"))
            for role_node in parse_text(ttxt):
                if not role_node.key or not isinstance(role_node.value, list):
                    continue
                for sub_node in children_of(role_node):
                    if not sub_node.key or not isinstance(sub_node.value, list):
                        continue
                    t_nodes = get_nodes(children_of(sub_node), "target_template")
                    if not t_nodes:
                        continue
                    used_locked: set[str] = set()
                    for tn in t_nodes:
                        for sec in children_of(tn):
                            if sec.key in ("regiments", "support") and isinstance(sec.value, list):
                                for u_child in children_of(sec):
                                    if u_child.key in locked_subunits:
                                        used_locked.add(u_child.key)
                    if not used_locked:
                        continue
                    has_tech_gate = False
                    for check_scope in (role_node, sub_node):
                        for gn in get_nodes(children_of(check_scope), "enable") + get_nodes(children_of(check_scope), "available") + get_nodes(children_of(check_scope), "upgrade_prio"):
                            for wn in walk_nodes([gn]):
                                if wn.key == "has_tech":
                                    has_tech_gate = True
                                    break
                            if has_tech_gate:
                                break
                        if has_tech_gate:
                            break
                    # Allow explicit disabled templates (enable = { always = no })
                    is_disabled = False
                    for en in get_nodes(children_of(sub_node), "enable"):
                        if first_scalar(children_of(en), "always") == "no":
                            is_disabled = True
                            break
                    if not has_tech_gate and not is_disabled:
                        errors.append(
                            f"[ai-tpl-tech-guard] {trel}: template '{role_node.key}.{sub_node.key}' uses tech-locked subunit(s) {sorted(used_locked)[:5]} without any has_tech guard"
                        )

    # 8e. v2.1.1 Permanent Regression Gates: [font-luma-parity] & [ai-tpl-zero-prio]
    # 8e-1. [font-luma-parity]: Every multi-fontfile bitmapfont/bitmapfont_override in mod/interface/*.gfx must have
    #       matching glyph polarity (forbids pairing dark-baked <64 luma with light-baked >192 luma!)
    try:
        from PIL import Image as _PilImage
        import numpy as _np
    except ImportError:
        _PilImage = None
        _np = None

    if _PilImage is not None and _np is not None:
        _fnt_luma_cache: dict[str, float | None] = {}

        def _find_ci(base: Path, rel: str) -> Path | None:
            # The game resolves font paths case-insensitively; so must this check, or it silently finds
            # nothing on a case-sensitive file system (Linux CI) and the gate never fires.
            cur = base
            for part in rel.split("/"):
                if not part:
                    continue
                exact = cur / part
                if exact.exists():
                    cur = exact
                    continue
                if not cur.is_dir():
                    return None
                low = part.lower()
                hit = next((c for c in cur.iterdir() if c.name.lower() == low), None)
                if hit is None:
                    return None
                cur = hit
            return cur if cur.is_file() else None

        def _measure_font_luma(stem: str) -> float | None:
            st = stem.replace("\\", "/")
            if st.lower().endswith(".fnt"):
                st = st[:-4]
            st_l = st.lower()
            if st_l in _fnt_luma_cache:
                return _fnt_luma_cache[st_l]
            bases = [mod_dir, dh_dir]
            if game_dir is not None:
                bases.append(game_dir)
            for b in bases:
                if not b.is_dir():
                    continue
                fnt_fp = _find_ci(b, st + ".fnt")
                if fnt_fp is None:
                    continue
                m_pg = re.search(r'file="([^"]+)"', fnt_fp.read_text(encoding="utf-8", errors="ignore"))
                if not m_pg:
                    continue
                dds_name = m_pg.group(1)
                for db in bases:
                    dds_fp = _find_ci(db, "gfx/fonts/" + dds_name) if db.is_dir() else None
                    if dds_fp is not None:
                        try:
                            arr = _np.asarray(_PilImage.open(dds_fp).convert("RGBA"))
                            mask = arr[:, :, 3] > 64
                            if bool(mask.any()):
                                rgb = arr[mask][:, :3].astype(float)
                                luma = float((0.299 * rgb[:, 0] + 0.587 * rgb[:, 1] + 0.114 * rgb[:, 2]).mean())
                                _fnt_luma_cache[st_l] = luma
                                return luma
                        except Exception:
                            pass
            _fnt_luma_cache[st_l] = None
            return None

        mod_iface_dir = mod_dir / "interface"
        if mod_iface_dir.is_dir():
            for gf_luma in sorted(mod_iface_dir.glob("*.gfx")):
                grel = rel_posix(gf_luma, mod_dir)
                gtxt = re.sub(r"#[^\n]*", "", gf_luma.read_text(encoding="utf-8-sig", errors="ignore"))
                if "bitmapfont" not in gtxt.lower():
                    continue
                for bm in re.finditer(r"\bbitmapfont(?:_override)?\s*=\s*\{", gtxt):
                    d2 = 0
                    p2 = bm.end() - 1
                    while p2 < len(gtxt):
                        if gtxt[p2] == "{":
                            d2 += 1
                        elif gtxt[p2] == "}":
                            d2 -= 1
                            if d2 == 0:
                                break
                        p2 += 1
                    bblk = gtxt[bm.end() - 1 : p2 + 1]
                    nm = re.search(r'\bname\s*=\s*"([^"]+)"', bblk)
                    ffm = re.search(r"\bfontfiles\s*=\s*\{([^}]*)\}", bblk, re.S)
                    if not nm or not ffm:
                        continue
                    ffs = re.findall(r'"(gfx/fonts/[^"]+)"', ffm.group(1), re.I)
                    if len(ffs) < 2:
                        continue
                    lumas: list[tuple[str, float]] = []
                    for ff in ffs:
                        lv = _measure_font_luma(ff)
                        if lv is not None:
                            lumas.append((ff.rsplit("/", 1)[-1], lv))
                    if len(lumas) >= 2:
                        min_l = min(v for _, v in lumas)
                        max_l = max(v for _, v in lumas)
                        if min_l < 64.0 and max_l > 192.0:
                            desc = ", ".join(f"{k}={v:.1f}" for k, v in lumas)
                            errors.append(
                                f"[font-luma-parity] {grel}: font '{nm.group(1)}' mixes dark-baked (<64) and light-baked (>192) fontfiles ({desc})"
                            )

    # 8e-2. [ai-tpl-zero-prio]: Forbid role-level upgrade_prio factor = 0 on locked-AI flags (causes ChosenRole == -1 CTD in CAIMilitaryMinister!)
    if aitpl_dir.is_dir():
        lock_flag_names = {"AI_Using_Premade_Templates", "DHGE_ai_tpl_takeover_done", "AI_BALANCE_Debuffs"}
        for tfp in sorted(aitpl_dir.glob("*.txt")):
            trel = rel_posix(tfp, mod_dir)
            ttxt = re.sub(r"#[^\n]*", "", tfp.read_text(encoding="utf-8-sig", errors="ignore"))
            for role_node in parse_text(ttxt):
                if not role_node.key or not isinstance(role_node.value, list):
                    continue
                for up_node in get_nodes(children_of(role_node), "upgrade_prio"):
                    for mod_node in get_nodes(children_of(up_node), "modifier"):
                        fac = first_scalar(children_of(mod_node), "factor")
                        if fac in ("0", "0.0", "0.00"):
                            uses_lock = any(
                                isinstance(wn.value, str) and strip_quotes(wn.value) in lock_flag_names
                                for wn in walk_nodes([mod_node])
                            )
                            if uses_lock:
                                errors.append(
                                    f"[ai-tpl-zero-prio] {trel}: role '{role_node.key}' zeroes role-level upgrade_prio via factor = 0 on locked-AI flag (causes ChosenRole == -1 CTD; guard sub-template enable={{}} instead)"
                                )

    # 8f. v2.2.1 Permanent Cold-Startup Regression Gates:
    #     [mapmode-key-guard], [invalid-trigger-guard], [faction-rule-group-dup], [loc-token-case-guard]
    _re_map_mode_in_force = re.compile(
        r"\bforce_update_map_mode\s*=\s*\{[^{}]*\bmap_mode\s*=",
        re.S,
    )
    _re_num_of_owned_states = re.compile(r"\bnum_of_owned_states\b")
    _re_calc_true_if = re.compile(r"\bcalc_true_if\b")
    _re_bad_getid_token = re.compile(r"\[[^\]]*\bGetId\b[^\]]*\]")

    for fp in mod_files:
        if fp.suffix.lower() != ".txt":
            continue
        rel = rel_posix(fp, mod_dir)
        raw_txt = fp.read_text(encoding="utf-8-sig", errors="ignore")
        no_cmt = re.sub(r"#[^\n]*", "", raw_txt)

        # 8f-1. [mapmode-key-guard]: force_update_map_mode must use `mapmode =`, never `map_mode =`
        if "force_update_map_mode" in no_cmt:
            if _re_map_mode_in_force.search(no_cmt):
                errors.append(
                    f"[mapmode-key-guard] {rel}: force_update_map_mode uses invalid key 'map_mode =' (must be 'mapmode =')"
                )
            else:
                # AST fallback for nested/multiline force_update_map_mode blocks
                for wn in walk_nodes(parse_text(no_cmt)):
                    if wn.key == "force_update_map_mode" and isinstance(wn.value, list):
                        for child in children_of(wn):
                            if child.key == "map_mode":
                                errors.append(
                                    f"[mapmode-key-guard] {rel}: AST force_update_map_mode contains invalid key 'map_mode' (must be 'mapmode')"
                                )

        # 8f-2. [invalid-trigger-guard]: ban non-existent HOI4 triggers `num_of_owned_states` and `calc_true_if`
        if _re_num_of_owned_states.search(no_cmt):
            errors.append(
                f"[invalid-trigger-guard] {rel}: invalid trigger 'num_of_owned_states' (use 'check_variable = {{ num_owned_states ... }}')"
            )
        if _re_calc_true_if.search(no_cmt):
            scope_hint = " inside common/factions/goals/" if rel.lower().startswith("common/factions/goals/") else ""
            errors.append(
                f"[invalid-trigger-guard] {rel}: invalid HOI4 trigger 'calc_true_if'{scope_hint} (use 'count_triggers = {{ amount = N ... }}')"
            )

        # 8f-4. [loc-token-case-guard]: state ID loc command in hoi4.exe is GetID (case-sensitive), never GetId
        for bm in _re_bad_getid_token.finditer(no_cmt):
            errors.append(
                f"[loc-token-case-guard] {rel}: case-mismatched loc token '{bm.group(0)}' (must use 'GetID', not 'GetId')"
            )

    # 8f-3. [faction-rule-group-dup]: Forbid multiple default_rules from the same rule_group_* in faction templates
    rg_fp = mod_dir / "common" / "factions" / "rules" / "groups" / "rule_groups.txt"
    if not rg_fp.is_file():
        rg_fp = dh_dir / "common" / "factions" / "rules" / "groups" / "rule_groups.txt"
    if not rg_fp.is_file() and game_dir and game_dir.is_dir():
        rg_fp = game_dir / "common" / "factions" / "rules" / "groups" / "rule_groups.txt"
    tpl_dir = mod_dir / "common" / "factions" / "templates"
    if rg_fp.is_file() and tpl_dir.is_dir():
        rule_to_group: dict[str, str] = {}
        rg_txt = re.sub(r"#[^\n]*", "", rg_fp.read_text(encoding="utf-8-sig", errors="ignore"))
        for grp_node in parse_text(rg_txt):
            if not grp_node.key or not isinstance(grp_node.value, list):
                continue
            for rules_blk in get_nodes(children_of(grp_node), "rules"):
                if isinstance(rules_blk.value, list):
                    for rchild in children_of(rules_blk):
                        if rchild.op is None and rchild.key:
                            rule_to_group[rchild.key] = grp_node.key
        for tfp in sorted(tpl_dir.glob("*.txt")):
            trel = rel_posix(tfp, mod_dir)
            ttxt = re.sub(r"#[^\n]*", "", tfp.read_text(encoding="utf-8-sig", errors="ignore"))
            for tpl_node in parse_text(ttxt):
                if not tpl_node.key or not isinstance(tpl_node.value, list):
                    continue
                for dr_blk in get_nodes(children_of(tpl_node), "default_rules"):
                    if not isinstance(dr_blk.value, list):
                        continue
                    seen_grp: dict[str, str] = {}
                    for dchild in children_of(dr_blk):
                        tok = dchild.key if dchild.op is None and dchild.key else None
                        if not tok:
                            continue
                        grp = rule_to_group.get(tok)
                        if grp:
                            if grp in seen_grp:
                                errors.append(
                                    f"[faction-rule-group-dup] {trel}: template '{tpl_node.key}' sets two default_rules in '{grp}' ('{seen_grp[grp]}' vs '{tok}')"
                                )
                            else:
                                seen_grp[grp] = tok

    # 8g. v2.5.0 Permanent AST Regression Gates:
    #     [mio-archetype-whitelist], [sp-complexity-guard], [scientist-traits-parity],
    #     [orphan-tag-routing], [loc-zero-dup], [tech-bare-subunit-mod], [subunit-bare-movement]

    # 8g-1. [mio-archetype-whitelist]: forbid legacy BBA/NSB *_airframe* / *_tank_chassis* in MIO equipment slots
    _re_banned_mio_arch = re.compile(r"^(?:[A-Za-z0-9_]*_)?(?:airframe|tank_chassis)(?:_[A-Za-z0-9_]+)?$", re.I)
    _mio_list_keys = frozenset({"equipment_type", "limit_to_equipment_type", "research_categories"})
    _mio_bonus_keys = frozenset({"equipment_bonus", "production_bonus"})
    mio_root = mod_dir / "common" / "military_industrial_organization"
    if mio_root.is_dir():
        for mfp in sorted(mio_root.rglob("*.txt")):
            mrel = rel_posix(mfp, mod_dir)
            bad_toks: set[str] = set()
            for wn in walk_nodes(parse_file(mfp)):
                if wn.key == "has_mio_equipment_type" and isinstance(wn.value, str):
                    tok = strip_quotes(wn.value)
                    if _re_banned_mio_arch.match(tok):
                        bad_toks.add(tok)
                elif wn.key in _mio_list_keys and isinstance(wn.value, list):
                    for ch in children_of(wn):
                        tok = ch.key if ch.op is None and ch.key else None
                        if tok and _re_banned_mio_arch.match(strip_quotes(tok)):
                            bad_toks.add(strip_quotes(tok))
                elif wn.key in _mio_bonus_keys and isinstance(wn.value, list):
                    for ch in children_of(wn):
                        if ch.key and isinstance(ch.value, list) and _re_banned_mio_arch.match(strip_quotes(ch.key)):
                            bad_toks.add(strip_quotes(ch.key))
            if bad_toks:
                errors.append(
                    f"[mio-archetype-whitelist] {mrel}: forbidden BBA/NSB designer archetype(s) in DH fixed-line MIO: {sorted(bad_toks)[:8]}"
                )

    # 8g-2. [sp-complexity-guard]: enforce sp_complexity.* constant (no inline { min max } blocks)
    sp_proj_dir = mod_dir / "common" / "special_projects" / "projects"
    if sp_proj_dir.is_dir():
        for spfp in sorted(sp_proj_dir.glob("*.txt")):
            sprel = rel_posix(spfp, mod_dir)
            for proj_node in parse_file(spfp):
                if not proj_node.key or not isinstance(proj_node.value, list):
                    continue
                for cnode in get_nodes(children_of(proj_node), "complexity"):
                    if isinstance(cnode.value, list):
                        errors.append(
                            f"[sp-complexity-guard] {sprel} ({proj_node.key}): inline complexity block forbidden; use sp_complexity.<level>"
                        )
                    else:
                        cval = strip_quotes(str(cnode.value or ""))
                        if not re.match(r"^sp_complexity\.[A-Za-z0-9_]+$", cval):
                            errors.append(
                                f"[sp-complexity-guard] {sprel} ({proj_node.key}): invalid complexity '{cval}'; must match sp_complexity.<level>"
                            )

    # 8g-3. [scientist-traits-parity]: every trait used in scientist character files must exist in mod/common/scientist_traits/*.txt
    sci_trait_dir = mod_dir / "common" / "scientist_traits"
    defined_sci_traits: set[str] = set()
    if sci_trait_dir.is_dir():
        for stfp in sorted(sci_trait_dir.glob("*.txt")):
            for stn in parse_file(stfp):
                if stn.key and isinstance(stn.value, list):
                    defined_sci_traits.add(stn.key)
    for sci_fn in ("DHGE_v250_scientists.txt", "DHGE_v460_scientists_naval_land.txt"):
        sci_fp = mod_dir / "common" / "characters" / sci_fn
        if not sci_fp.is_file():
            continue
        for root_n in parse_file(sci_fp):
            if root_n.key != "characters" or not isinstance(root_n.value, list):
                continue
            for char_n in children_of(root_n):
                if not char_n.key or not isinstance(char_n.value, list):
                    continue
                for sci_blk in get_nodes(children_of(char_n), "scientist"):
                    for tr_blk in get_nodes(children_of(sci_blk), "traits"):
                        if not isinstance(tr_blk.value, list):
                            continue
                        for tn in children_of(tr_blk):
                            tok = tn.key if tn.op is None and tn.key else None
                            if tok and tok not in defined_sci_traits:
                                errors.append(
                                    f"[scientist-traits-parity] common/characters/{sci_fn} ({char_n.key}): "
                                    f"undefined scientist trait '{tok}' (not in mod/common/scientist_traits/*.txt)"
                                )

    # 8g-4. [orphan-tag-routing]: every active static source=='dhge_v230' TAG in tools/tag_registry.json
    #       must appear in a non-universal focus_tree under mod/common/national_focus/*.txt
    v230_tags_fp = mod_dir / "common" / "country_tags" / "DHGE_v230_expansion_tags.txt"
    reg_fp = PROJECT_ROOT / "tools" / "tag_registry.json"
    if v230_tags_fp.is_file() and reg_fp.is_file() and nf_dir.is_dir():
        try:
            reg_data = json.loads(reg_fp.read_text(encoding="utf-8"))
        except Exception:
            reg_data = {}
        expected_v230 = sorted(
            tag
            for tag, meta in reg_data.get("static_tags", {}).items()
            if isinstance(meta, dict) and meta.get("source") == "dhge_v230" and meta.get("status") == "active"
        )
        routed_tags: set[str] = set()
        for nfp in sorted(nf_dir.glob("*.txt")):
            if nfp.name.lower() in ("dhge_universal_sovereign_focus.txt", "dhge_titlebar_styles.txt"):
                continue
            for tn in parse_file(nfp):
                if tn.key != "focus_tree" or not isinstance(tn.value, list):
                    continue
                for c_blk in get_nodes(children_of(tn), "country"):
                    for wn in walk_nodes(children_of(c_blk)):
                        if wn.key in ("tag", "original_tag") and isinstance(wn.value, str):
                            routed_tags.add(strip_quotes(wn.value).upper())
        unrouted = [t for t in expected_v230 if t not in routed_tags]
        if unrouted:
            errors.append(
                f"[orphan-tag-routing] {len(unrouted)} active dhge_v230 TAG(s) lack a non-universal focus tree route: {unrouted[:12]}"
            )

    # 8g-5. [loc-zero-dup]: forbid intra-file and cross-file duplicate .yml keys in english/ and simp_chinese/
    for loc_sub, loc_glob in (("english", "*_l_english.yml"), ("simp_chinese", "*_l_simp_chinese.yml")):
        sub_dir = loc_dir / loc_sub
        if not sub_dir.is_dir():
            continue
        seen_loc: dict[str, str] = {}
        dup_hits: list[str] = []
        for lfp in sorted(sub_dir.rglob(loc_glob)):
            lrel = rel_posix(lfp, mod_dir)
            if lrel.lower() in V500_PROMOTED_BASE_FILES:
                continue
            raw_b = lfp.read_bytes()
            try:
                ltxt = (raw_b[3:] if raw_b.startswith(b"\xef\xbb\xbf") else raw_b).decode("utf-8")
            except UnicodeDecodeError:
                continue
            for lineno, line in enumerate(ltxt.splitlines(), 1):
                st_l = line.strip()
                if not st_l or st_l.startswith("#") or LOC_HDR_LINE_RE.match(line):
                    continue
                m_dup = LOC_STRICT_LINE_RE.match(line)
                if not m_dup:
                    break
                lk = m_dup.group(1)
                loc_ref = f"{lrel}:{lineno}"
                if lk in seen_loc:
                    dup_hits.append(f"{lk} ({seen_loc[lk]} vs {loc_ref})")
                else:
                    seen_loc[lk] = loc_ref
        if dup_hits:
            for dh_msg in dup_hits[:12]:
                errors.append(f"[loc-zero-dup] localisation/{loc_sub}: duplicate key {dh_msg}")
            if len(dup_hits) > 12:
                errors.append(
                    f"[loc-zero-dup] localisation/{loc_sub}: ...and {len(dup_hits) - 12} more duplicate key(s)"
                )

    # 8g-6. [tech-bare-subunit-mod] & [subunit-bare-movement]:
    #       forbid bare top-level sub_visibility or bare movement = outside terrain adjusters in common/technologies/*.txt
    tech_dir = mod_dir / "common" / "technologies"
    if tech_dir.is_dir():
        for tfp in sorted(tech_dir.glob("*.txt")):
            trel = rel_posix(tfp, mod_dir)
            for root_n in parse_file(tfp):
                if root_n.key != "technologies" or not isinstance(root_n.value, list):
                    continue
                for tech_n in children_of(root_n):
                    if not tech_n.key or not isinstance(tech_n.value, list):
                        continue
                    for ch in children_of(tech_n):
                        if ch.key == "sub_visibility" and not isinstance(ch.value, list):
                            errors.append(
                                f"[tech-bare-subunit-mod] {trel} ({tech_n.key}): bare top-level 'sub_visibility = {ch.value}' "
                                f"must be nested inside a subunit block (e.g. submarine = {{ ... }})"
                            )
                        elif ch.key == "movement" and not isinstance(ch.value, list):
                            errors.append(
                                f"[subunit-bare-movement] {trel} ({tech_n.key}): bare top-level 'movement = {ch.value}' "
                                f"must be nested inside a subunit terrain adjuster block"
                            )
                        elif isinstance(ch.value, list):
                            for gc in children_of(ch):
                                if gc.key == "movement" and not isinstance(gc.value, list):
                                    errors.append(
                                        f"[subunit-bare-movement] {trel} ({tech_n.key}.{ch.key}): bare 'movement = {gc.value}' "
                                        f"outside terrain adjuster block (use maximum_speed or <terrain> = {{ movement = ... }})"
                                    )

    # 8g-7. [ideology-token-guard]: forbid vanilla ideology group tokens (communism/fascism/neutrality)
    #       in group-level contexts; DH uses {fascist, authoritarian, democratic, socialist, communist}.
    #       Preserves valid sub-ideology `ideology = fascism` and foreign-policy idea `neutrality`.
    errors.extend(check_ideology_tokens(mod_dir))

    # 8g-8. [mastery-subdoctrine-guard]: every `sub_doctrine = <key>` in mod/**/*.txt must be a
    #       depth-0 subdoctrine key in common/doctrines/subdoctrines/**/*.txt (not a rewards key).
    errors.extend(check_mastery_subdoctrines(mod_dir, dh_dir=dh_dir))

    # 8g-9. [meta-trigger-guard]: forbid multi-thread-unsafe `meta_trigger` in DHGE scripted_triggers,
    #       DHGE decisions, and War Room scripted_trigger overrides (v2.5.1 CTD regression guard).
    errors.extend(check_meta_triggers(mod_dir))

    # 8g-10. [act2-no-ger-singleton]: AST guard forbidding active `on_monthly_GER`, `on_weekly_GER`, or `on_daily`
    #        in `common/on_actions/DHGE_act2*_on_actions.txt`, `DHGE_v290_*.txt`, `DHGE_v300_*.txt`, and `DHGE_v301_*.txt`.
    errors.extend(check_act2_no_ger_singleton(mod_dir))

    # 8g-11. [v280-single-tree-guard]: enforce single focus_tree + zero `keep_completed = no` in
    #        MAN/NEA/NAJ/GSU focus files and unified DEI+INS routing in DHGE_dei_focus.txt.
    errors.extend(check_v280_single_tree_guard(mod_dir))

    # 8g-12. [nuclear-raid-defcon-guard]: enforce DEFCON 1 MAD hard-lock (`DHGE_defcon_1_mad_authorized`
    #        AND `has_variable = global.DHGE_defcon_level`) in every raid of DHGE_v280_nuclear_raids.txt.
    errors.extend(check_nuclear_raid_defcon_guard(mod_dir))

    # 8g-13. [v3.0.1 live-fix regression AST guards]
    errors.extend(check_diplo_action_uppercase_loc(mod_dir, en_keys=en_keys, cn_keys=cn_keys))
    errors.extend(check_focus_no_invalid_include_locked(mod_dir))
    errors.extend(check_add_popularity_no_value(mod_dir))
    errors.extend(check_unit_leader_has_tech_scope(mod_dir))
    errors.extend(check_sp_no_country_modifiers(mod_dir))
    errors.extend(check_topbar_deadzone_guard(mod_dir))
    errors.extend(check_focus_year_gate_guard(mod_dir))

    # 8g-14. [v3.0.2 live-fix regression AST guard]
    errors.extend(check_on_monthly_no_root_or_ally_inside_tag(mod_dir))

    # 8g-15. [v3.1.0 Wave-0 Option C hybrid guards]
    errors.extend(check_override_focus_id_xref_guard(mod_dir))
    errors.extend(check_advisor_slot_and_deactivate_guard(mod_dir))
    errors.extend(check_puppet_conflict_guard(mod_dir))
    errors.extend(check_cosmetic_flag_guard(mod_dir, dh_dir=dh_dir))
    errors.extend(check_focus_model_b_guard(mod_dir))
    errors.extend(check_puppet_tree_routing_guard(mod_dir))
    errors.extend(check_shadow_focus_tree_guard(mod_dir))

    # 8g-16. [v4.5.0 Sprint 3D] Remaining §9.6 CI guards (14/14 suite)
    errors.extend(check_focus_layout_guard(mod_dir))
    errors.extend(check_art_reference_guard(mod_dir, combined_gfx, [game_dir, dh_dir]))
    errors.extend(check_v650_option_name_scalar(mod_dir))
    errors.extend(check_v650_undrawable_glyphs(mod_dir))
    errors.extend(check_v630_event_picture_sprites(mod_dir, game_dir, dh_dir))
    errors.extend(check_v650_focus_titlebar_styles(mod_dir, dh_dir))
    errors.extend(check_continuous_focus_box(mod_dir))
    errors.extend(check_v660_quality(mod_dir, game_dir=game_dir, dh_dir=dh_dir))
    errors.extend(check_focus_density_budget_guard(mod_dir))
    errors.extend(check_ai_equipment_slots(mod_dir))
    errors.extend(check_defines_duplicates(mod_dir))
    errors.extend(check_ai_strategy_min_factories_sum(mod_dir))
    errors.extend(check_mtth_and_on_actions_perf(mod_dir))
    errors.extend(check_encoding_and_dds_headers(mod_dir))
    errors.extend(check_sgui_hygiene_guard(mod_dir))
    errors.extend(check_v680_gui_integrity(mod_dir, game_dir=game_dir, dh_dir=dh_dir))
    errors.extend(check_v680_sgui_parent_order(mod_dir, game_dir=game_dir, dh_dir=dh_dir))
    errors.extend(check_cjk_font_glyph_guard(mod_dir, dh_dir=dh_dir))
    errors.extend(check_replace_path_and_patch_verifier_guard(mod_dir))
    errors.extend(check_v460_live_regression_guards(mod_dir, game_dir=game_dir))
    errors.extend(check_v500_gold_guards(mod_dir))

    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "stats": {
            "mod_files_scanned": len(mod_files),
            "dh_focuses_indexed": len(dh_idx_all["focuses"]),
            "dh_events_indexed": len(dh_idx_all["events"]),
            "dh_ideas_indexed": len(dh_idx_all["ideas"]),
            "dh_gfx_indexed": len(dh_idx_all["gfx"]),
            "dh_reserved_tags": len(dh_reserved_tags),
            "dh_standalone_fallback": is_standalone_base,
            "vanilla_gfx_indexed": len(vanilla_gfx),
            "mod_new_focuses": len(new_focus_ids),
            "loc_en_keys": len(en_keys),
            "loc_cn_keys": len(cn_keys),
            "hooks_registered": len(hooks),
        },
    }


DH_IDEOLOGY_GROUPS = frozenset(
    {
        "fascist",
        "authoritarian",
        "democratic",
        "socialist",
        "communist",
        # Added to common/ideologies/00_ideologies.txt by v7.1.0
        "social_democrat",
        "conservative",
        "despotism_group",
        "national_socialism_group",
        "esoteric_nazism",
    }
)
VANILLA_BAD_IDEOLOGY_GROUPS = frozenset({"communism", "fascism", "neutrality"})
IDEOLOGY_SCOPE_TOKENS = frozenset({"ROOT", "FROM", "PREV", "THIS"})

RE_GOV_OR_RULING = re.compile(r"\b(has_government|ruling_party)\s*=\s*([A-Za-z0-9_]+)")
RE_IDEO_MOD = re.compile(r"\b(communism|fascism|neutrality)_(drift|acceptance)\b")
RE_POP_AT = re.compile(r"party_popularity@([A-Za-z0-9_]+)")
RE_IDEO_GROUP_BLOCK = re.compile(
    r"\b(add_popularity|set_popularities|popularities|set_party_name|set_politics)\s*=\s*\{([^}]*)\}",
    re.S,
)
RE_SUBDOCTRINE_REF = re.compile(r"\bsub_doctrine\s*=\s*([A-Za-z0-9_]+)")
RE_META_TRIGGER = re.compile(r"\bmeta_trigger\b")
META_TRIGGER_EXACT_WAR_ROOM = (
    "common/scripted_triggers/_War_Room_scripted_triggers.txt",
    "common/scripted_triggers/_War_Room_Operations_Spy_Operations_scripted_triggers.txt",
)
ACT2_FORBIDDEN_GER_SINGLETON_HOOKS = frozenset({"on_monthly_GER", "on_weekly_GER", "on_daily"})
V280_SINGLE_TREE_FILES = (
    "DHGE_man_focus.txt",
    "DHGE_nea_focus.txt",
    "DHGE_naj_focus.txt",
    "DHGE_gsu_focus.txt",
)


def check_ideology_tokens(mod_dir: Path) -> list[str]:
    """Flag vanilla ideology group tokens (communism/fascism/neutrality) in DH group-level contexts."""
    errors: list[str] = []
    if not mod_dir.is_dir():
        return errors
    for fp in sorted(mod_dir.rglob("*.txt")):
        rel = rel_posix(fp, mod_dir)
        raw = fp.read_text(encoding="utf-8-sig", errors="replace")
        raw_lines = raw.splitlines()
        nc_lines = [line.split("#", 1)[0] for line in raw_lines]
        for lineno, code in enumerate(nc_lines, 1):
            for m in RE_GOV_OR_RULING.finditer(code):
                val = m.group(2)
                if val not in DH_IDEOLOGY_GROUPS and val.upper() not in IDEOLOGY_SCOPE_TOKENS:
                    errors.append(f"[ideology-token-guard] {rel}:{lineno}: invalid {m.group(1)} = {val}")
            for m in RE_IDEO_MOD.finditer(code):
                errors.append(f"[ideology-token-guard] {rel}:{lineno}: invalid vanilla modifier {m.group(0)}")
            for m in RE_POP_AT.finditer(code):
                val = m.group(1)
                if val not in DH_IDEOLOGY_GROUPS and val != "ruling_ideology":
                    errors.append(f"[ideology-token-guard] {rel}:{lineno}: invalid party_popularity@{val}")
        raw_nc = "\n".join(nc_lines)
        for m in RE_IDEO_GROUP_BLOCK.finditer(raw_nc):
            kind, body_nc = m.group(1), m.group(2)
            for bad in VANILLA_BAD_IDEOLOGY_GROUPS:
                if re.search(rf"\b{bad}\b", body_nc):
                    lineno = raw_nc[: m.start()].count("\n") + 1
                    errors.append(f"[ideology-token-guard] {rel}:{lineno}: invalid '{bad}' inside {kind} = {{ ... }}")
    return errors


def check_mastery_subdoctrines(mod_dir: Path, dh_dir: Path | None = None) -> list[str]:
    """Verify every `sub_doctrine = <key>` in mod/**/*.txt matches a depth-0 subdoctrine (DH + mod VFS)."""
    errors: list[str] = []
    if not mod_dir.is_dir():
        return errors
    defined_subdocs: set[str] = set()
    defined_rewards: set[str] = set()
    roots: list[Path] = []
    if dh_dir is not None and dh_dir.is_dir():
        roots.append(dh_dir)
    roots.append(mod_dir)
    for base in roots:
        sd_dir = base / "common" / "doctrines" / "subdoctrines"
        if not sd_dir.is_dir():
            continue
        for sfp in sorted(sd_dir.rglob("*.txt")):
            for node in parse_file(sfp):
                if node.key and isinstance(node.value, list):
                    defined_subdocs.add(node.key)
                    for rblk in get_nodes(children_of(node), "rewards"):
                        if isinstance(rblk.value, list):
                            for rnode in children_of(rblk):
                                if rnode.key and isinstance(rnode.value, list):
                                    defined_rewards.add(rnode.key)
    if not defined_subdocs:
        return errors
    for fp in sorted(mod_dir.rglob("*.txt")):
        rel = rel_posix(fp, mod_dir)
        raw = fp.read_text(encoding="utf-8-sig", errors="replace")
        for lineno, line in enumerate(raw.splitlines(), 1):
            code = line.split("#", 1)[0]
            for m in RE_SUBDOCTRINE_REF.finditer(code):
                val = m.group(1)
                if val not in defined_subdocs:
                    hint = " (matches a rewards = { ... } entry, not a subdoctrine ID)" if val in defined_rewards else ""
                    errors.append(f"[mastery-subdoctrine-guard] {rel}:{lineno}: undefined sub_doctrine = {val}{hint}")
    return errors


def check_meta_triggers(mod_dir: Path) -> list[str]:
    """Reject `meta_trigger` inside DHGE scripted_triggers/decisions and War Room scripted_trigger overrides."""
    errors: list[str] = []
    if not mod_dir.is_dir():
        return errors
    targets: list[Path] = []
    seen: set[Path] = set()
    st_dir = mod_dir / "common" / "scripted_triggers"
    if st_dir.is_dir():
        for fp in sorted(st_dir.glob("DHGE_*.txt")):
            if fp not in seen:
                seen.add(fp)
                targets.append(fp)
    dec_dir = mod_dir / "common" / "decisions"
    if dec_dir.is_dir():
        for fp in sorted(dec_dir.rglob("DHGE_*.txt")):
            if fp not in seen:
                seen.add(fp)
                targets.append(fp)
    for rel in META_TRIGGER_EXACT_WAR_ROOM:
        fp = mod_dir / rel
        if fp.is_file() and fp not in seen:
            seen.add(fp)
            targets.append(fp)
    for fp in targets:
        rel = rel_posix(fp, mod_dir)
        raw = fp.read_text(encoding="utf-8-sig", errors="replace")
        for lineno, line in enumerate(raw.splitlines(), 1):
            code = line.split("#", 1)[0]
            if RE_META_TRIGGER.search(code):
                errors.append(f"[meta-trigger-guard] {rel}:{lineno}: forbidden 'meta_trigger' (multi-thread CTD risk)")
    return errors


def check_act2_no_ger_singleton(mod_dir: Path) -> list[str]:
    """AST guard: reject any active `on_monthly_GER`, `on_weekly_GER`, or `on_daily` inside Act-II / v2.9 / v3.0 on_actions."""
    errors: list[str] = []
    oa_dir = mod_dir / "common" / "on_actions"
    if not oa_dir.is_dir():
        return errors

    def _walk(nodes: list, rel: str) -> None:
        for node in nodes:
            if node.key in ACT2_FORBIDDEN_GER_SINGLETON_HOOKS:
                errors.append(
                    f"[act2-no-ger-singleton] {rel}:{node.line}: forbidden '{node.key}' "
                    "(use global mutexed on_monthly/on_weekly singleton dispatcher instead of GER-bound or daily hook)"
                )
            if isinstance(node.value, list):
                _walk(node.value, rel)

    seen_fps: set[Path] = set()
    for pat in ("DHGE_act2*_on_actions.txt", "DHGE_v290_*.txt", "DHGE_v300_*.txt", "DHGE_v301_*.txt", "DHGE_v302_*.txt", "DHGE_v303_*.txt", "DHGE_v304_*.txt"):
        for fp in sorted(oa_dir.glob(pat)):
            if fp in seen_fps:
                continue
            seen_fps.add(fp)
            rel = rel_posix(fp, mod_dir)
            _walk(parse_file(fp), rel)
    return errors


def check_v280_single_tree_guard(mod_dir: Path) -> list[str]:
    """AST guard: reject `keep_completed = no` and enforce single `focus_tree` in MAN/NEA/NAJ/GSU + unified DEI+INS."""
    errors: list[str] = []
    nf_dir = mod_dir / "common" / "national_focus"
    if not nf_dir.is_dir():
        return errors

    def _walk_keep_no(nodes: list, rel: str) -> None:
        for node in nodes:
            if node.key == "keep_completed" and str(node.value).strip() == "no":
                errors.append(
                    f"[v280-single-tree-guard] {rel}:{node.line}: forbidden 'keep_completed = no' in v2.8.0 single-tree file"
                )
            if isinstance(node.value, list):
                _walk_keep_no(node.value, rel)

    def _collect_tags(nodes: list, out: set[str]) -> None:
        for node in nodes:
            if node.key in ("original_tag", "tag") and not isinstance(node.value, list):
                out.add(str(node.value).strip().strip('"'))
            if isinstance(node.value, list):
                _collect_tags(node.value, out)

    for fname in V280_SINGLE_TREE_FILES:
        fp = nf_dir / fname
        if not fp.is_file():
            continue
        rel = rel_posix(fp, mod_dir)
        ast_nodes = parse_file(fp)
        trees = [n for n in ast_nodes if n.key == "focus_tree" and isinstance(n.value, list)]
        if len(trees) != 1:
            errors.append(
                f"[v280-single-tree-guard] {rel}: expected exactly 1 top-level 'focus_tree' block, found {len(trees)}"
            )
        _walk_keep_no(ast_nodes, rel)

    dei_fp = nf_dir / "DHGE_dei_focus.txt"
    if dei_fp.is_file():
        rel = rel_posix(dei_fp, mod_dir)
        ast_nodes = parse_file(dei_fp)
        trees = [n for n in ast_nodes if n.key == "focus_tree" and isinstance(n.value, list)]
        if len(trees) != 1:
            errors.append(
                f"[v280-single-tree-guard] {rel}: expected exactly 1 top-level 'focus_tree' block, found {len(trees)}"
            )
        _walk_keep_no(ast_nodes, rel)
        routed_tags: set[str] = set()
        for tnode in trees:
            for cnode in get_nodes(children_of(tnode), "country"):
                if isinstance(cnode.value, list):
                    _collect_tags(cnode.value, routed_tags)
        missing_tags = sorted({"DEI", "INS"} - routed_tags)
        if missing_tags:
            errors.append(
                f"[v280-single-tree-guard] {rel}: unified DEI+INS single tree missing country routing tag(s): {', '.join(missing_tags)}"
            )
    return errors


def check_nuclear_raid_defcon_guard(mod_dir: Path) -> list[str]:
    """AST guard: every raid in DHGE_v280_nuclear_raids.txt must enforce DEFCON 1 MAD hard-lock."""
    errors: list[str] = []
    fp = mod_dir / "common" / "raids" / "DHGE_v280_nuclear_raids.txt"
    if not fp.is_file():
        return errors
    rel = rel_posix(fp, mod_dir)
    ast_nodes = parse_file(fp)

    def _has_kv(nodes: list, target_key: str, target_val: str) -> bool:
        for n in nodes:
            if n.key == target_key and not isinstance(n.value, list) and str(n.value).strip().strip('"') == target_val:
                return True
            if isinstance(n.value, list) and _has_kv(n.value, target_key, target_val):
                return True
        return False

    for tnode in get_nodes(ast_nodes, "types"):
        if not isinstance(tnode.value, list):
            continue
        for rnode in children_of(tnode):
            if not rnode.key or not isinstance(rnode.value, list):
                continue
            r_children = children_of(rnode)
            for section in ("ai_will_do", "available", "launchable"):
                sec_nodes = get_nodes(r_children, section)
                if not sec_nodes or not isinstance(sec_nodes[0].value, list):
                    errors.append(
                        f"[nuclear-raid-defcon-guard] {rel}:{rnode.line}: raid '{rnode.key}' missing '{section}' block"
                    )
                    continue
                s_children = children_of(sec_nodes[0])
                has_flag = _has_kv(s_children, "has_global_flag", "DHGE_defcon_1_mad_authorized")
                has_var = _has_kv(s_children, "has_variable", "global.DHGE_defcon_level")
                if not has_flag or not has_var:
                    missing = []
                    if not has_flag:
                        missing.append("DHGE_defcon_1_mad_authorized")
                    if not has_var:
                        missing.append("has_variable = global.DHGE_defcon_level")
                    errors.append(
                        f"[nuclear-raid-defcon-guard] {rel}:{rnode.line}: raid '{rnode.key}.{section}' missing "
                        + " and ".join(missing)
                    )
    return errors


RE_FOCUS_NOMINAL_YEAR = re.compile(r"(?:^|_)(19(?:3[4-9]|[456]\d))(?:_|$)")
RE_YML_KEY_LINE = re.compile(r"^\s+([A-Za-z0-9_.\-]+):\d*\s+\"")
# Pre-1934 retrospective focuses (1906-1933) are already excluded by RE_FOCUS_NOMINAL_YEAR;
# reserve this set for any explicitly documented post-1933 retrospective focus IDs.
FOCUS_YEAR_GATE_EXEMPT_IDS: frozenset[str] = frozenset()


def _collect_yml_keys(loc_dir: Path) -> set[str]:
    keys: set[str] = set()
    if not loc_dir.is_dir():
        return keys
    for fp in sorted(loc_dir.rglob("*.yml")):
        for line in fp.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            m = RE_YML_KEY_LINE.match(line)
            if m:
                keys.add(m.group(1))
    return keys


def check_diplo_action_uppercase_loc(
    mod_dir: Path,
    en_keys: set[str] | None = None,
    cn_keys: set[str] | None = None,
) -> list[str]:
    """AST guard: every scripted_diplomatic_action has ALL-UPPERCASE _TITLE/_ACTION_DESC/_SEND_DESC in EN & CN."""
    errors: list[str] = []
    da_dir = mod_dir / "common" / "scripted_diplomatic_actions"
    if not da_dir.is_dir():
        return errors
    files = sorted(da_dir.glob("*.txt"))
    if not files:
        return errors
    if en_keys is None:
        en_keys = _collect_yml_keys(mod_dir / "localisation" / "english")
    if cn_keys is None:
        cn_keys = _collect_yml_keys(mod_dir / "localisation" / "simp_chinese")
    for fp in files:
        rel = rel_posix(fp, mod_dir)
        if rel.lower() in V500_PROMOTED_BASE_FILES:
            continue
        for root_node in parse_file(fp):
            if root_node.key != "scripted_diplomatic_actions" or not isinstance(root_node.value, list):
                continue
            for act in children_of(root_node):
                if not act.key or not isinstance(act.value, list):
                    continue
                disabled = any(
                    str(c.key or "") == "allowed"
                    and isinstance(c.value, list)
                    and any(
                        str(ac.key or "") == "always" and str(ac.value or "").strip('"') == "no"
                        for ac in children_of(c)
                    )
                    for c in children_of(act)
                )
                if disabled:
                    continue
                upper = act.key.upper()
                for suf in ("TITLE", "ACTION_DESC", "SEND_DESC"):
                    loc_key = f"{upper}_{suf}"
                    if loc_key not in en_keys:
                        errors.append(
                            f"[diplo-action-uppercase-loc] {rel}:{act.line}: action '{act.key}' missing EN key '{loc_key}'"
                        )
                    if loc_key not in cn_keys:
                        errors.append(
                            f"[diplo-action-uppercase-loc] {rel}:{act.line}: action '{act.key}' missing CN key '{loc_key}'"
                        )
    return errors


def check_focus_no_invalid_include_locked(mod_dir: Path) -> list[str]:
    """AST guard: reject `include_locked` inside `add_building_construction` blocks in DHGE_*.txt focuses."""
    errors: list[str] = []
    nf_dir = mod_dir / "common" / "national_focus"
    if not nf_dir.is_dir():
        return errors

    def _walk(nodes: list, rel: str, in_abc: bool) -> None:
        for n in nodes:
            if n.key == "include_locked" and in_abc:
                errors.append(
                    f"[focus-no-invalid-include-locked] {rel}:{n.line}: invalid 'include_locked' inside add_building_construction"
                )
            if isinstance(n.value, list):
                _walk(n.value, rel, in_abc or n.key == "add_building_construction")

    for fp in sorted(nf_dir.glob("DHGE_*.txt")):
        raw = fp.read_text(encoding="utf-8-sig", errors="replace")
        if "include_locked" not in raw:
            continue
        _walk(parse_file(fp), rel_posix(fp, mod_dir), False)
    return errors


def check_add_popularity_no_value(mod_dir: Path) -> list[str]:
    """AST guard: reject `value =` inside `add_popularity = { ... }` across mod/**/*.txt (must be `popularity =`)."""
    errors: list[str] = []
    if not mod_dir.is_dir():
        return errors

    def _walk(nodes: list, rel: str, in_ap: bool) -> None:
        for n in nodes:
            if n.key == "value" and in_ap:
                errors.append(
                    f"[add-popularity-no-value] {rel}:{n.line}: invalid 'value =' inside add_popularity (use 'popularity =')"
                )
            if isinstance(n.value, list):
                _walk(n.value, rel, in_ap or n.key == "add_popularity")

    for fp in sorted(mod_dir.rglob("*.txt")):
        raw = fp.read_text(encoding="utf-8-sig", errors="replace")
        if "add_popularity" not in raw:
            continue
        _walk(parse_file(fp), rel_posix(fp, mod_dir), False)
    return errors


def check_unit_leader_has_tech_scope(mod_dir: Path) -> list[str]:
    """AST guard: reject bare `has_tech` outside `FROM = { ... }` in mod/common/unit_leader/DHGE_*.txt."""
    errors: list[str] = []
    ul_dir = mod_dir / "common" / "unit_leader"
    if not ul_dir.is_dir():
        return errors

    def _walk(nodes: list, rel: str, in_from: bool) -> None:
        for n in nodes:
            if n.key == "has_tech" and not in_from:
                errors.append(
                    f"[unit-leader-has-tech-scope] {rel}:{n.line}: bare 'has_tech' outside FROM = {{ ... }} country scope"
                )
            if isinstance(n.value, list):
                _walk(n.value, rel, in_from or n.key == "FROM")

    for fp in sorted(ul_dir.glob("DHGE_*.txt")):
        raw = fp.read_text(encoding="utf-8-sig", errors="replace")
        if "has_tech" not in raw:
            continue
        _walk(parse_file(fp), rel_posix(fp, mod_dir), False)
    return errors


def check_sp_no_country_modifiers(mod_dir: Path) -> list[str]:
    """AST guard: reject invalid `country_modifiers` inside mod/common/special_projects/projects/DHGE_*.txt."""
    errors: list[str] = []
    sp_dir = mod_dir / "common" / "special_projects" / "projects"
    if not sp_dir.is_dir():
        return errors

    def _walk(nodes: list, rel: str) -> None:
        for n in nodes:
            if n.key == "country_modifiers":
                errors.append(
                    f"[sp-no-country-modifiers] {rel}:{n.line}: invalid 'country_modifiers' inside special project (unsupported in HOI4 1.20)"
                )
            if isinstance(n.value, list):
                _walk(n.value, rel)

    for fp in sorted(sp_dir.glob("DHGE_*.txt")):
        raw = fp.read_text(encoding="utf-8-sig", errors="replace")
        if "country_modifiers" not in raw:
            continue
        _walk(parse_file(fp), rel_posix(fp, mod_dir))
    return errors


def check_topbar_deadzone_guard(mod_dir: Path) -> list[str]:
    """AST guard: reject any DHGE_*.gui upper_right top_bar window (y < 90, incl. Row 1 y < 40) with center x in [-550, 0]."""
    errors: list[str] = []
    sg_dir = mod_dir / "common" / "scripted_guis"
    gui_dir = mod_dir / "interface"
    if not gui_dir.is_dir():
        return errors

    topbar_windows: set[str] = set()
    if sg_dir.is_dir():
        for fp in sorted(sg_dir.glob("DHGE_*.txt")):
            for n in parse_file(fp):
                if n.key != "scripted_gui" or not isinstance(n.value, list):
                    continue
                for sg in children_of(n):
                    if not isinstance(sg.value, list):
                        continue
                    ch = children_of(sg)
                    pw = get_nodes(ch, "parent_window_token")
                    wn = get_nodes(ch, "window_name")
                    if pw and str(pw[0].value).strip().strip('"') == "top_bar" and wn:
                        topbar_windows.add(str(wn[0].value).strip().strip('"'))

    def _parse_num(val: object) -> float | None:
        s = str(val).strip().strip('"')
        if s.endswith("%"):
            return None
        try:
            return float(s)
        except ValueError:
            return None

    def _walk_gui(nodes: list, rel: str) -> None:
        for n in nodes:
            if n.key == "containerWindowType" and isinstance(n.value, list):
                ch = children_of(n)
                nm_n = get_nodes(ch, "name")
                wname = str(nm_n[0].value).strip().strip('"') if nm_n else ""
                ori_n = get_nodes(ch, "orientation")
                ori = str(ori_n[0].value).strip().strip('"').lower() if ori_n else ""
                is_tb = (wname in topbar_windows) or (not topbar_windows and "topbar" in wname.lower())
                if is_tb and ori == "upper_right":
                    pos_n = get_nodes(ch, "position")
                    sz_n = get_nodes(ch, "size")
                    px = _parse_num(get_nodes(children_of(pos_n[0]), "x")[0].value) if pos_n and get_nodes(children_of(pos_n[0]), "x") else 0.0
                    py = _parse_num(get_nodes(children_of(pos_n[0]), "y")[0].value) if pos_n and get_nodes(children_of(pos_n[0]), "y") else 0.0
                    sw = _parse_num(get_nodes(children_of(sz_n[0]), "width")[0].value) if sz_n and get_nodes(children_of(sz_n[0]), "width") else 0.0
                    if px is not None and py is not None and sw is not None and py < 90:
                        cx = px + sw / 2.0
                        if -550.0 <= cx <= 0.0:
                            errors.append(
                                f"[topbar-deadzone-guard] {rel}:{n.line}: top_bar upper_right window '{wname}' "
                                f"(x={px:g}, y={py:g}, width={sw:g}, center_x={cx:g}) falls inside [-550, 0] HUD click deadzone"
                            )
            if isinstance(n.value, list):
                _walk_gui(n.value, rel)

    for gfp in sorted(gui_dir.glob("DHGE_*.gui")):
        _walk_gui(parse_file(gfp), rel_posix(gfp, mod_dir))
    return errors


def check_focus_year_gate_guard(mod_dir: Path) -> list[str]:
    """AST guard: DHGE_*.txt focuses with nominal year 1934-1969 in id must carry a date/elapsed_months/flag gate."""
    errors: list[str] = []
    nf_dir = mod_dir / "common" / "national_focus"
    if not nf_dir.is_dir():
        return errors

    def _has_gate(nodes: list) -> bool:
        for n in nodes:
            if n.key == "date" and n.op in (">", ">="):
                return True
            if n.key in ("has_global_flag", "has_country_flag"):
                return True
            if n.key in ("has_variable", "check_variable"):
                if isinstance(n.value, list):
                    if any(c.key and "DHGE_act2_elapsed_months" in str(c.key) for c in n.value):
                        return True
                elif "DHGE_act2_elapsed_months" in str(n.value):
                    return True
            if isinstance(n.value, list) and _has_gate(n.value):
                return True
        return False

    def _walk(nodes: list, rel: str) -> None:
        for n in nodes:
            if n.key in ("focus", "shared_focus") and isinstance(n.value, list):
                ch = children_of(n)
                id_n = get_nodes(ch, "id")
                if id_n and not isinstance(id_n[0].value, list):
                    fid = str(id_n[0].value).strip().strip('"')
                    if fid not in FOCUS_YEAR_GATE_EXEMPT_IDS:
                        m = RE_FOCUS_NOMINAL_YEAR.search(fid)
                        if m:
                            gate_blocks = get_nodes(ch, "available") + get_nodes(ch, "allow_branch")
                            if not any(isinstance(b.value, list) and _has_gate(b.value) for b in gate_blocks):
                                errors.append(
                                    f"[focus-year-gate-guard] {rel}:{n.line}: focus '{fid}' (nominal year {m.group(1)}) "
                                    "missing date > / DHGE_act2_elapsed_months / DHGE_act2_active / flag gate"
                                )
            elif isinstance(n.value, list):
                _walk(n.value, rel)

    for fp in sorted(nf_dir.glob("DHGE_*.txt")):
        _walk(parse_file(fp), rel_posix(fp, mod_dir))
    return errors


_ON_ACTION_TAG_SCOPE_RE = re.compile(r"^[A-Z][A-Z0-9]{2}$")
_ON_ACTION_BOOL_KEYWORDS = frozenset({"NOT", "AND", "OR"})


def check_on_monthly_no_root_or_ally_inside_tag(mod_dir: Path) -> list[str]:
    """[v3.0.2] Flag `is_controlled_by_ROOT_or_ally` inside any singleton TAG = { ... } block
    under `on_monthly` / `on_peace` in `mod/common/on_actions/*.txt` (ROOT is arbitrary in global
    on_actions, NOT the enclosing TAG, causing silent trigger failure such as v3.0.1 Collab=0).
    """
    errors: list[str] = []
    oa_dir = mod_dir / "common" / "on_actions"
    if not oa_dir.is_dir():
        return errors

    def _walk(nodes: list, rel: str, in_hook: str | None, tag_scope: str | None) -> None:
        for n in nodes:
            key = str(n.key or "")
            if in_hook is None:
                if key == "on_actions" and isinstance(n.value, list):
                    _walk(n.value, rel, None, None)
                elif key in ("on_monthly", "on_peace") and isinstance(n.value, list):
                    _walk(n.value, rel, key, None)
                continue
            if tag_scope is not None and key == "is_controlled_by_ROOT_or_ally":
                errors.append(
                    f"[on-monthly-no-root-or-ally-inside-tag] {rel}:{n.line}: "
                    f"forbidden is_controlled_by_ROOT_or_ally inside {in_hook} -> {tag_scope} = {{ ... }}; "
                    "use explicit CONTROLLER = { ... } check"
                )
            if isinstance(n.value, list):
                next_tag = tag_scope
                if _ON_ACTION_TAG_SCOPE_RE.match(key) and key not in _ON_ACTION_BOOL_KEYWORDS:
                    next_tag = key
                _walk(n.value, rel, in_hook, next_tag)

    for fp in sorted(oa_dir.glob("*.txt")):
        _walk(parse_file(fp), rel_posix(fp, mod_dir), None, None)
    return errors


def check_override_focus_id_xref_guard(
    mod_dir: Path,
    override_receipts_path: Path | None = None,
) -> list[str]:
    """[focus-id-xref-guard] Verify unfrozen/promoted focus tree overrides keep required tree ID & all contract focus IDs."""
    errors: list[str] = []
    if override_receipts_path is None:
        if mod_dir.resolve() != (PROJECT_ROOT / "mod").resolve():
            return errors
        override_receipts_path = PROJECT_ROOT / "baseline" / "override_receipts.json"
    if not override_receipts_path.is_file():
        return errors
    try:
        data = json.loads(override_receipts_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return [f"[focus-id-xref-guard] Failed to parse {override_receipts_path}: {exc}"]
    for rel, meta in data.get("overrides", {}).items():
        if not rel.startswith("common/national_focus/"):
            continue
        fp = mod_dir / rel
        if not fp.is_file():
            errors.append(f"[focus-id-xref-guard] Registered override missing: {rel}")
            continue
        raw = "\n".join(ln.split("#", 1)[0] for ln in fp.read_text(encoding="utf-8-sig", errors="replace").splitlines())
        req_tree = meta.get("required_tree_id")
        if req_tree and not re.search(rf"\bfocus_tree\s*=\s*\{{[^{{}}]*?\bid\s*=\s*{re.escape(req_tree)}\b", raw, re.S):
            errors.append(f"[focus-id-xref-guard] {rel}: missing required focus_tree id '{req_tree}'")
        defined: set[str] = set()
        r_lines = raw.splitlines()
        for i, ln in enumerate(r_lines):
            if re.search(r"^\s*(?:shared_)?focus\s*=\s*\{", ln):
                for j in range(i + 1, min(i + 12, len(r_lines))):
                    m = re.match(r"^\s*id\s*=\s*([A-Za-z0-9_]+)", r_lines[j])
                    if m:
                        defined.add(m.group(1))
                        break
        missing = [cid for cid in meta.get("contract_focus_ids", []) if cid not in defined]
        if missing:
            errors.append(
                f"[focus-id-xref-guard] {rel}: missing {len(missing)} contract focus ID(s): {missing[:8]}"
            )
    return errors


def check_advisor_slot_and_deactivate_guard(mod_dir: Path) -> list[str]:
    """[advisor-slot-guard] Verify mod Deputy_Leader blocks use OWNER incumbent_deputy_var and no bare deactivate_advisor remains."""
    errors: list[str] = []
    if mod_dir.resolve() != (PROJECT_ROOT / "mod").resolve():
        return errors
    char_dir = mod_dir / "common" / "characters"
    if char_dir.is_dir():
        for fp in sorted(char_dir.glob("*.txt")):
            if rel_posix(fp, mod_dir).lower() in V500_PROMOTED_BASE_FILES:
                continue
            raw = fp.read_text(encoding="utf-8-sig", errors="replace")
            if "advisor" not in raw:
                continue
            for m in re.finditer(r"\badvisor\s*=\s*\{", raw):
                bstart = raw.index("{", m.start())
                d = 0
                bend = -1
                in_c = False
                for k in range(bstart, len(raw)):
                    ch = raw[k]
                    if ch == "#":
                        in_c = True
                    elif ch == "\n":
                        in_c = False
                    elif not in_c:
                        if ch == "{":
                            d += 1
                        elif ch == "}":
                            d -= 1
                            if d == 0:
                                bend = k
                                break
                if bend < 0:
                    continue
                nc = "\n".join(ln.split("#", 1)[0] for ln in raw[m.start() : bend + 1].splitlines())
                if not re.search(r"\bslot\s*=\s*[A-Za-z0-9_]+", nc):
                    errors.append(f"[advisor-slot-guard] common/characters/{fp.name}: advisor block missing slot")
                if not re.search(r"\bidea_token\s*=\s*[A-Za-z0-9_]+", nc):
                    errors.append(f"[advisor-slot-guard] common/characters/{fp.name}: advisor block missing idea_token")
                if re.search(r"\bslot\s*=\s*Deputy_Leader\b", nc):
                    if "incumbent_deputy_var" not in nc or "OWNER" not in nc:
                        tok_m = re.search(r"\bidea_token\s*=\s*([A-Za-z0-9_]+)", nc)
                        errors.append(
                            f"[advisor-slot-guard] common/characters/{fp.name}: Deputy_Leader "
                            f"'{tok_m.group(1) if tok_m else '?'}' missing OWNER incumbent_deputy_var hook"
                        )
    deact_re = re.compile(r"\bdeactivate_advisor\s*=\s*([A-Za-z0-9_]+)\b")
    for fp in sorted(mod_dir.rglob("*.txt")):
        if fp.name == "GER_focus.txt":
            continue
        txt = fp.read_text(encoding="utf-8-sig", errors="replace")
        if "deactivate_advisor" not in txt:
            continue
        lines = txt.splitlines()
        rel = rel_posix(fp, mod_dir)
        for i, ln in enumerate(lines):
            code = ln.split("#", 1)[0]
            if "deactivate_advisor" not in code:
                continue
            prev3 = "\n".join(l.split("#", 1)[0] for l in lines[max(0, i - 3) : i])
            for m in deact_re.finditer(code):
                tok = m.group(1)
                if re.search(rf"\bhas_idea\s*=\s*{re.escape(tok)}\b", code[: m.start()]):
                    continue
                if re.search(rf"\blimit\s*=\s*\{{[^{{}}]*\bhas_idea\s*=\s*{re.escape(tok)}\b", prev3) and "else" not in prev3.split(tok)[-1]:
                    continue
                errors.append(f"[advisor-slot-guard] {rel}:{i + 1}: unguarded deactivate_advisor = {tok}")
    return errors


def check_puppet_conflict_guard(mod_dir: Path) -> list[str]:
    """[puppet-conflict-guard] Ensure zero create_dynamic_country in mod/, no duplicate (overlord, target) bespoke releases, and no days_re_enable = 180 regressions."""
    errors: list[str] = []
    for fp in sorted(mod_dir.rglob("*.txt")):
        txt = fp.read_text(encoding="utf-8-sig", errors="replace")
        if "create_dynamic_country" not in txt:
            continue
        rel = rel_posix(fp, mod_dir)
        dyn_hits: list[int] = []
        for i, ln in enumerate(txt.splitlines(), 1):
            code = ln.split("#", 1)[0]
            if re.search(r"\bcreate_dynamic_country\b", code):
                dyn_hits.append(i)
        _base_dh_cdc_caps = {
            "common/decisions/_un_decisions.txt": 1,
            "common/decisions/ger_decisions.txt": 1,
            "common/decisions/jap_decisions.txt": 4,
            "common/decisions/sov_decisions.txt": 1,
            "events/defeat_of_germany_events.txt": 1,
            "events/ger_victory_in_the_west_events.txt": 1,
            "events/sov_events.txt": 6,
            "events/sov_soviet_cw_events.txt": 1,
            "events/spa_events.txt": 1,
            "events/_un_events.txt": 1,
            "events/fra_events.txt": 1,
            "events/ita_events.txt": 2,
            "events/jap_events.txt": 3,
            "common/scripted_effects/_un_scripted_effects.txt": 4,
            "common/scripted_effects/_war_room_events_scripted_effects.txt": 1,
            # The Nationalists of the 1938 start: the same SPN alias the old civil war event founds.
            "common/scripted_effects/dhge_s38_spain_effects.txt": 1,
        }
        cap = _base_dh_cdc_caps.get(rel.lower())
        if cap is not None:
            # Pre-existing DH CW/event dynamic breakaway blocks bounded at verified base counts
            if len(dyn_hits) > cap:
                for i in dyn_hits[cap:]:
                    errors.append(
                        f"[puppet-conflict-guard] {rel}:{i}: unexpected extra create_dynamic_country (use static tag from tools/puppet_registry.json)"
                    )
        else:
            for i in dyn_hits:
                errors.append(f"[puppet-conflict-guard] {rel}:{i}: forbidden create_dynamic_country (use static tag from tools/puppet_registry.json)")

    bespoke_files = [
        mod_dir / "common" / "decisions" / "DHGE_v401_axis_puppets_decisions.txt",
        mod_dir / "common" / "decisions" / "DHGE_v410_ger_expanded_puppets.txt",
        mod_dir / "common" / "decisions" / "DHGE_v410_majors_puppets.txt",
        mod_dir / "common" / "decisions" / "DHGE_v410_regionals_puppets.txt",
        # Since the subjects tab the release bodies (and their log lines) live in generated scripted effects.
        mod_dir / "common" / "scripted_effects" / "DHGE_v680_pup_gen_effects.txt",
    ]
    seen_pairs: dict[tuple[str, str], str] = {}
    for fp in bespoke_files:
        if not fp.is_file():
            continue
        rel = rel_posix(fp, mod_dir)
        txt = fp.read_text(encoding="utf-8-sig", errors="replace")
        if re.search(r"^\s*days_re_enable\s*=\s*180\b", txt, re.M):
            errors.append(f"[puppet-conflict-guard] {rel}: days_re_enable = 180 regression (use 30d flag cooldown)")
        for m in re.finditer(r"DHGE_(?:AXIS|GLOBAL)_PUPPET_CREATED overlord=([A-Z0-9]{3}) tag=([A-Z0-9]{3})\b", txt):
            pair = (m.group(1), m.group(2))
            if pair in seen_pairs:
                errors.append(f"[puppet-conflict-guard] {rel}: duplicate bespoke pair {pair[0]}->{pair[1]} (already in {seen_pairs[pair]})")
            else:
                seen_pairs[pair] = rel
    if any(fp.is_file() for fp in bespoke_files) and not seen_pairs:
        errors.append("[puppet-conflict-guard] no DHGE_AXIS/GLOBAL_PUPPET_CREATED release log found; the guard scans nothing")

    univ_fp = mod_dir / "common" / "decisions" / "DHGE_v410_universal_puppets.txt"
    if univ_fp.is_file():
        utxt = univ_fp.read_text(encoding="utf-8-sig", errors="replace")
        if re.search(r"^\s*days_re_enable\s*=\s*180\b", utxt, re.M):
            errors.append("[puppet-conflict-guard] common/decisions/DHGE_v410_universal_puppets.txt: days_re_enable = 180 regression")
    return errors


def check_cosmetic_flag_guard(mod_dir: Path, dh_dir: Path | None = None) -> list[str]:
    """[cosmetic-flag-guard] Ensure every active set_cosmetic_tag target in mod/common, mod/events and mod/history has large/medium/small TGA flags."""
    errors: list[str] = []
    if dh_dir is not None and not dh_dir.is_dir() and dh_dir == DEFAULT_DH_DIR and DEFAULT_STANDALONE_BASE_DIR.is_dir():
        dh_dir = DEFAULT_STANDALONE_BASE_DIR

    refs: dict[str, str] = {}

    def _walk(nodes: list, rel: str) -> None:
        for n in nodes:
            key = str(n.key or "")
            val = n.value
            if isinstance(val, list):
                ch = children_of(n)
                disabled = False
                for c in ch:
                    if str(c.key or "") == "allowed" and isinstance(c.value, list):
                        if any(
                            str(ac.key or "") == "always" and str(ac.value or "").strip('"') == "no"
                            for ac in children_of(c)
                        ):
                            disabled = True
                            break
                if disabled:
                    continue
                _walk(ch, rel)
            elif key == "set_cosmetic_tag":
                ctag = str(val or "").strip('"').strip()
                if not ctag or "@" in ctag or "[" in ctag or "$" in ctag or ctag in ("PREV", "ROOT", "FROM", "THIS"):
                    continue
                refs.setdefault(ctag, f"{rel}:{n.line}")

    for sub in ("common", "events", "history/countries"):
        sdir = mod_dir / sub
        if not sdir.is_dir():
            continue
        for fp in sorted(sdir.rglob("*.txt")):
            rel = rel_posix(fp, mod_dir)
            _walk(parse_file(fp), rel)

    flag_roots: list[Path] = []
    for root in (mod_dir, dh_dir):
        if root is not None and (root / "gfx" / "flags").is_dir():
            flag_roots.append(root / "gfx" / "flags")
    if not flag_roots:
        return errors

    # These change the name or the colour only; the country keeps the flag of its own tag.
    _base_dh_name_only_ctags = frozenset(
        {
            "24A",
            "ADR",
            "AJC_BPA",
            "ALB_1944_communist",
            "APG",
            "AUS_REP",
            "AZH",
            "BAV_Danube_Confederation",
            "BAV_South_Germany",
            "BOL_AUT",
            "BUL_SOV_1946",
            "CSL",
            "CZE_SOV_1946",
            "DHGE_FORM_CATALONIA",
            "DHGE_FORM_YUGOSLAVIA_REFORMED",
            "DHGE_GOV_SOV_RESTORED",
            "DRV",
            "ENG_Exile",
            "FER_Second_Republic",
            "FER_USA",
            "FRA_PGFR",
            "FRA_UK",
            "FRC",
            "GER_GREATER_KAISERREICH",
            "GER_GREATER_REICH",
            "GER_North_Germany",
            "GRE_Monarchy",
            "HLS",
            "HUN_SOV_1946",
            "Latin_America",
            "MAH",
            "MAN_REP",
            "MEN_EMPIRE",
            "MEN_mengkukuo",
            "NBH",
            "NRK",
            "PER_IRAN",
            "PER_PERSIA",
            "PKWN",
            "PPR",
            "ROM_SOV_1946",
            "SAF_COM",
            "SOV_RUSSIA",
            "SWB",
            "THA",
            "XIJ_XINJIANGPR",
        }
    )
    for ctag, ref in sorted(refs.items()):
        if ctag in _base_dh_name_only_ctags:
            continue
        missing_sizes: list[str] = []
        for sz in ("", "medium", "small"):
            found = False
            for froot in flag_roots:
                sdir = froot / sz if sz else froot
                if not sdir.is_dir():
                    continue
                if (sdir / f"{ctag}.tga").is_file() or any(sdir.glob(f"{ctag}_*.tga")):
                    found = True
                    break
            if not found:
                missing_sizes.append(sz or "large")
        if missing_sizes:
            errors.append(
                f"[cosmetic-flag-guard] {ref}: cosmetic tag '{ctag}' missing flag size(s): {','.join(missing_sizes)}"
            )
    return errors


_LEGACY_SHADOW_FOCUS_TREE_IDS = frozenset(
    {
        "USA_focus",
        "SOV_Stalin",
        "ITA",
        "ENG_Democracy",
        "JAP_focustree",
        "FRA_Democracy",
        "POL_Focus",
        "CHI",
        "ETH_focus_tree",
    }
)


# Measured in game 1.20.2 with the probe b5_probe (2026-12-23): in a tree put in place by load_focus_tree, allow_branch on
# a focus that has a prerequisite does hide the focus and its children. Only the 1938 plot changes trees that way with such
# focuses, so only these are let through; everywhere else the old finding stands and the pair stays an error.
_ALLOW_BRANCH_BELOW_ROOT_TREE = "DHGE_GER_sep38"
_ALLOW_BRANCH_BELOW_ROOT_FILES = frozenset({"DHGE_mil_focus.txt", "DHGE_wei_focus.txt"})
# Slovakia gets this tree by load_focus_tree in the 1950 start. Seen in game with v7.1.0 rc7: both branches are hidden there.
_ALLOW_BRANCH_BELOW_ROOT_1950 = frozenset(
    {
        ("DHGE_axis_collab_focus.txt", "DHGE_axis_collab_tree", "DHGE_COL_vic_national_revolution"),
        ("DHGE_axis_collab_focus.txt", "DHGE_axis_collab_tree", "DHGE_COL_rsi_verona_manifesto"),
    }
)


def _always_open_before_1950(branch: Node) -> bool:
    """allow_branch = { OR = { NOT = { has_start_date > 1949.12.31 } ... } }: nothing changes in the older starts."""
    only = children_of(branch)
    return len(only) == 1 and only[0].key == "OR" and any(
        [(c.key, c.op, c.value) for c in children_of(n)] == [("has_start_date", ">", "1949.12.31")]
        for n in get_nodes(children_of(only[0]), "NOT")
    )


def _allow_branch_below_root_measured(file_name: str, tree_id: str | None, focus: Node) -> bool:
    if tree_id == _ALLOW_BRANCH_BELOW_ROOT_TREE:
        return True
    if (file_name, tree_id, first_scalar(children_of(focus), "id")) in _ALLOW_BRANCH_BELOW_ROOT_1950:
        return all(_always_open_before_1950(branch) for branch in get_nodes(children_of(focus), "allow_branch"))
    if file_name not in _ALLOW_BRANCH_BELOW_ROOT_FILES or tree_id is None:
        return False
    return all(
        any("DHGE_s38_" in f"{n.key} {n.value}" or n.key == "DHGE_start_1938" for n in walk_nodes(children_of(branch)))
        for branch in get_nodes(children_of(focus), "allow_branch")
    )


def check_focus_model_b_guard(mod_dir: Path) -> list[str]:
    """[focus-model-b-guard] Reject focuses/shared_focuses that combine both allow_branch and prerequisite."""
    errors: list[str] = []
    nf_dir = mod_dir / "common" / "national_focus"
    if not nf_dir.is_dir():
        return errors
    for fp in sorted(nf_dir.glob("*.txt")):
        rel = rel_posix(fp, mod_dir)
        for root_n in parse_file(fp):
            items = (
                [c for c in children_of(root_n) if c.key == "focus" and isinstance(c.value, list)]
                if root_n.key == "focus_tree" and isinstance(root_n.value, list)
                else ([root_n] if root_n.key in ("focus", "shared_focus") and isinstance(root_n.value, list) else [])
            )
            tree_id = first_scalar(children_of(root_n), "id") if root_n.key == "focus_tree" else None
            for nd in items:
                cks = {c.key for c in children_of(nd)}
                if "allow_branch" in cks and "prerequisite" in cks:
                    if _allow_branch_below_root_measured(fp.name, tree_id, nd):
                        continue
                    fid = next((str(c.value) for c in children_of(nd) if c.key == "id"), "?")
                    errors.append(
                        f"[focus-model-b-guard] {rel}:{nd.line}: focus '{fid}' combines allow_branch and prerequisite (use Model-B independent root)"
                    )
    return errors


def check_puppet_tree_routing_guard(mod_dir: Path) -> list[str]:
    """[puppet-tree-routing-guard] Ensure key puppets/satellites have exclusive/regional tree weights > 10 outside universal_sovereign."""
    errors: list[str] = []
    nf_dir = mod_dir / "common" / "national_focus"
    if not nf_dir.is_dir():
        return errors

    required_by_file = (
        ("MBF", "DHGE_commissariat_focus.txt"),
        ("PHC", "DHGE_asia_regional_focus.txt"),
        ("BRC", "DHGE_asia_regional_focus.txt"),
        ("WJW", "DHGE_china_collab_focus.txt"),
        ("NCG", "DHGE_china_collab_focus.txt"),
        ("MEN", "DHGE_china_collab_focus.txt"),
        ("N4A", "DHGE_n4a_focus.txt"),
        ("AHD", "DHGE_raj_focus.txt"),
        ("CRO", "DHGE_axis_collab_focus.txt"),
        ("SLO", "DHGE_axis_collab_focus.txt"),
        ("SER", "DHGE_axis_collab_focus.txt"),
        ("ISR", "DHGE_act2_yalta_isr_focus.txt"),
        ("VIC", "DHGE_axis_collab_focus.txt"),
        ("RSI", "DHGE_axis_collab_focus.txt"),
    )
    active_required = (
        [t for t, owner in required_by_file if (nf_dir / owner).is_file()]
        if (nf_dir / "DHGE_universal_sovereign_focus.txt").is_file()
        else []
    )
    if not active_required:
        return errors
    max_weight: dict[str, float] = {t: 0.0 for t in active_required}

    def _collect_tags(nodes: list, out: set[str]) -> None:
        for n in nodes:
            if n.key in ("tag", "original_tag") and isinstance(n.value, str):
                t = n.value.strip('"')
                if t in max_weight:
                    out.add(t)
            elif isinstance(n.value, list):
                _collect_tags(children_of(n), out)

    for fp in sorted(nf_dir.glob("*.txt")):
        if fp.name == "DHGE_universal_sovereign_focus.txt":
            continue
        for root_n in parse_file(fp):
            if root_n.key != "focus_tree" or not isinstance(root_n.value, list):
                continue
            for c_node in get_nodes(children_of(root_n), "country"):
                for mod_node in get_nodes(children_of(c_node), "modifier"):
                    add_s = first_scalar(children_of(mod_node), "add")
                    try:
                        w = float(add_s or "0")
                    except ValueError:
                        w = 0.0
                    found_tags: set[str] = set()
                    _collect_tags(children_of(mod_node), found_tags)
                    for t in found_tags:
                        if w > max_weight[t]:
                            max_weight[t] = w

    for t in active_required:
        if max_weight[t] <= 10.0:
            errors.append(
                f"[puppet-tree-routing-guard] tag '{t}' max non-universal focus_tree weight is {max_weight[t]} (expected > 10)"
            )

    axis_fp = nf_dir / "DHGE_axis_collab_focus.txt"
    if axis_fp.is_file():
        if "is_subject_of = ITA" not in axis_fp.read_text(encoding="utf-8-sig", errors="replace"):
            errors.append("[puppet-tree-routing-guard] DHGE_axis_collab_focus.txt missing 'is_subject_of = ITA' routing for Italian CRO")
    return errors


_RETIRED_BASE_MAJOR_FOCUS_FILES = frozenset({
    "chi_focus.txt", "eng_focus.txt", "eth_focus.txt", "fra_focus.txt",
    "ita_focus.txt", "jap_focus.txt", "pol_focus.txt", "sov_focus.txt", "usa_focus.txt",
})


def check_shadow_focus_tree_guard(mod_dir: Path) -> list[str]:
    """[shadow-focus-tree-guard] Forbid retired 9 legacy base major focus files and all 5 focus-ref verbs targeting them."""
    errors: list[str] = []
    nf_dir = mod_dir / "common" / "national_focus"
    if nf_dir.is_dir():
        for fp in sorted(nf_dir.glob("*.txt")):
            if fp.name.lower() in _RETIRED_BASE_MAJOR_FOCUS_FILES:
                errors.append(
                    f"[shadow-focus-tree-guard] common/national_focus/{fp.name}: retired legacy base major focus tree must not exist"
                )
    retired_focus_ids: set[str] = set()
    map_fp = mod_dir.parent / "tools" / "legacy_to_dhge_focus_map.json"
    if map_fp.is_file() and mod_dir.resolve() == (PROJECT_ROOT / "mod").resolve():
        try:
            mdata = json.loads(map_fp.read_text(encoding="utf-8"))
            if isinstance(mdata.get("semantic_focus_map"), dict):
                retired_focus_ids.update(mdata["semantic_focus_map"].keys())
            if isinstance(mdata.get("flag_folded_legacy_ids"), list):
                retired_focus_ids.update(mdata["flag_folded_legacy_ids"])
        except Exception:
            retired_focus_ids = set()
    # Keep any focus ID still legitimately defined in an active mod focus tree out of retired_focus_ids
    if retired_focus_ids and nf_dir.is_dir():
        active_fids: set[str] = set()
        for fp in nf_dir.glob("*.txt"):
            if fp.name.lower() in _RETIRED_BASE_MAJOR_FOCUS_FILES:
                continue
            for m in re.finditer(r"^\s*id\s*=\s*([A-Za-z0-9_]+)", fp.read_text(encoding="utf-8-sig", errors="ignore"), re.M):
                active_fids.add(m.group(1))
        retired_focus_ids -= active_fids

    block_re = re.compile(r"\bload_focus_tree\s*=\s*\{([^}]*)\}")
    bare_re = re.compile(r"\bload_focus_tree\s*=\s*([A-Za-z0-9_]+)\b")
    fref_re = re.compile(
        r"\b(has_completed_focus|complete_national_focus|unlock_national_focus|uncomplete_national_focus)\s*=\s*([A-Za-z0-9_]+)\b"
    )
    for sub in ("common", "events"):
        sdir = mod_dir / sub
        if not sdir.is_dir():
            continue
        for fp in sorted(sdir.rglob("*.txt")):
            raw = fp.read_text(encoding="utf-8-sig", errors="replace")
            has_lft = "load_focus_tree" in raw
            has_fref = bool(retired_focus_ids) and ("_focus" in raw or "national_focus" in raw)
            if not has_lft and not has_fref:
                continue
            nc = re.sub(r"#[^\n]*", "", raw)
            rel = rel_posix(fp, mod_dir)
            if has_lft:
                for m in block_re.finditer(nc):
                    tm = re.search(r"\btree\s*=\s*([A-Za-z0-9_]+)\b", m.group(1))
                    if tm and tm.group(1) in _LEGACY_SHADOW_FOCUS_TREE_IDS:
                        line = nc[: m.start()].count("\n") + 1
                        errors.append(
                            f"[shadow-focus-tree-guard] {rel}:{line}: forbidden load_focus_tree to deprecated base tree '{tm.group(1)}'"
                        )
                for m in bare_re.finditer(nc):
                    tid = m.group(1)
                    if tid in _LEGACY_SHADOW_FOCUS_TREE_IDS:
                        line = nc[: m.start()].count("\n") + 1
                        errors.append(
                            f"[shadow-focus-tree-guard] {rel}:{line}: forbidden load_focus_tree to deprecated base tree '{tid}'"
                        )
            if has_fref and retired_focus_ids:
                for m in fref_re.finditer(nc):
                    if m.group(2) in retired_focus_ids:
                        line = nc[: m.start()].count("\n") + 1
                        errors.append(
                            f"[shadow-focus-tree-guard] {rel}:{line}: {m.group(1)} references retired legacy focus '{m.group(2)}'"
                        )
    return errors


_LEGACY_MISSING_FZYH_CJK_CHARS = frozenset("內勷卍叡呂奭峇惣斿槃槻氹漖潟濛烺瑈璈畑瞭箓糎級蹚邨鄜闿霨鱵麿")
_STAT_ONLY_REWARD_KEYS = frozenset(
    {
        "add_political_power",
        "add_stability",
        "add_war_support",
        "army_experience",
        "navy_experience",
        "air_experience",
        "add_command_power",
    }
)
_NPOT_MIP_ALLOWED_DDS = frozenset({"map/terrain/fow_rgb_waterspec_a.dds"})
_V450_PLUS_FOCUS_PREFIXES = ("dhge_v450_", "dhge_v460_", "dhge_v470_", "dhge_v480_", "dhge_v490_", "dhge_v500_")


# ---------------------------------------------------------------------------
# v6.6.0 phase 1: focus layout + art reference guards
# ---------------------------------------------------------------------------

# Sprites that carry a national symbol: usable only in trees whose country tags include one listed here.
V660_ICON_BLOCKLIST: dict[str, frozenset[str]] = {
    "GFX_GENERIC_Technocratic_Principles": frozenset({"KOR"}),  # taegeuk emblem
}
# Decision category header sizes that fit the panel header (DH 488x82, vanilla 465x99, small 114x101).
V660_CATEGORY_PICTURE_SIZES = frozenset({(488, 82), (465, 99), (114, 101)})
_V660_SKIP_IDEA_CATEGORIES = frozenset({"hidden_ideas"})


def _v660_parse_focus(node: Node) -> dict:
    f: dict = {"id": None, "x": 0, "y": 0, "rp": None, "prereq": [], "me": [], "icons": [], "ab": False, "line": node.line}
    for c in children_of(node):
        k = c.key
        if k == "id":
            f["id"] = strip_quotes(str(c.value or ""))
        elif k in ("x", "y"):
            try:
                f[k] = int(float(str(c.value)))
            except (TypeError, ValueError):
                pass
        elif k == "relative_position_id":
            f["rp"] = strip_quotes(str(c.value or ""))
        elif k == "prerequisite":
            f["prereq"].append([strip_quotes(str(p.value)) for p in children_of(c) if p.key == "focus" and p.value is not None])
        elif k == "mutually_exclusive":
            f["me"] += [strip_quotes(str(p.value)) for p in children_of(c) if p.key == "focus" and p.value is not None]
        elif k == "icon":
            if isinstance(c.value, str):
                f["icons"].append((strip_quotes(c.value), c.line))
            else:
                f["icons"] += [(strip_quotes(str(v.value)), v.line) for v in children_of(c) if v.key == "value" and isinstance(v.value, str)]
        elif k == "allow_branch":
            f["ab"] = True
    return f


def _v660_focus_trees(mod_dir: Path) -> list[dict]:
    """Every focus_tree with its own focuses plus the shared_focus closure it mounts, positions resolved."""
    nf_dir = mod_dir / "common" / "national_focus"
    shared: dict[str, dict] = {}
    raw_trees: list[dict] = []
    if not nf_dir.is_dir():
        return []
    for fp in sorted(nf_dir.glob("*.txt")):
        rel = rel_posix(fp, mod_dir)
        for top in parse_file(fp):
            if top.key == "shared_focus" and isinstance(top.value, list):
                f = _v660_parse_focus(top)
                if f["id"]:
                    f["file"] = rel
                    shared[f["id"]] = f
            elif top.key == "focus_tree" and isinstance(top.value, list):
                t: dict = {"id": "unknown", "file": rel, "focuses": {}, "shared_roots": [], "tags": set()}
                for c in children_of(top):
                    if c.key == "id":
                        t["id"] = strip_quotes(str(c.value or "")) or "unknown"
                    elif c.key == "focus":
                        f = _v660_parse_focus(c)
                        if f["id"]:
                            f["file"] = rel
                            t["focuses"][f["id"]] = f
                    elif c.key == "shared_focus":
                        t["shared_roots"].append(strip_quotes(str(c.value or "")))
                    elif c.key == "country":
                        for cc in walk_nodes(children_of(c)):
                            if cc.key in ("tag", "original_tag") and isinstance(cc.value, str):
                                t["tags"].add(strip_quotes(cc.value))
                raw_trees.append(t)
    shared_children: dict[str, set[str]] = {}
    for sid, f in shared.items():
        for grp in f["prereq"]:
            for pr in grp:
                shared_children.setdefault(pr, set()).add(sid)
    trees: list[dict] = []
    for t in raw_trees:
        fs = dict(t["focuses"])
        stack = list(t["shared_roots"])
        while stack:
            s = stack.pop()
            if s in fs or s not in shared:
                continue
            fs[s] = shared[s]
            stack += sorted(shared_children.get(s, ()))
        pos: dict[str, tuple[int, int]] = {}

        def _pos(fid: str, seen: tuple[str, ...] = ()) -> tuple[int, int] | None:
            if fid in pos:
                return pos[fid]
            f = fs.get(fid) or shared.get(fid)
            if f is None or fid in seen:
                return None
            if f["rp"]:
                pp = _pos(f["rp"], seen + (fid,))
                res = (pp[0] + f["x"], pp[1] + f["y"]) if pp else (f["x"], f["y"])
            else:
                res = (f["x"], f["y"])
            pos[fid] = res
            return res

        scope: dict[str, frozenset[str]] = {}

        def _scope(fid: str, seen: tuple[str, ...] = ()) -> frozenset[str]:
            # allow_branch only gates from a root focus (observed at v4.3.0), so a focus's visibility scope is
            # the set of allow_branch roots above it.
            if fid in scope:
                return scope[fid]
            f = fs.get(fid)
            if f is None or fid in seen:
                return frozenset()
            roots = {fid} if (f["ab"] and not f["prereq"]) else set()
            for grp in f["prereq"]:
                for pr in grp:
                    roots |= _scope(pr, seen + (fid,))
            scope[fid] = frozenset(roots)
            return scope[fid]

        for fid in fs:
            _pos(fid)
            _scope(fid)
        trees.append({**t, "fs": fs, "pos": {k: v for k, v in pos.items() if k in fs}, "scope": scope})
    return trees


def _v660_co_visible(tree: dict, a: str, b: str) -> bool:
    sa, sb = tree["scope"].get(a, frozenset()), tree["scope"].get(b, frozenset())
    return (not sa) or (not sb) or sa <= sb or sb <= sa


def check_focus_layout_guard(mod_dir: Path) -> list[str]:
    """[focus-layout-guard] Name plates (147 px on a 96 px grid) of co-visible focuses must not overlap (same row,
    |dx| < 2), and a mutually exclusive link must not run through an unrelated co-visible focus. Shared focuses
    count in every tree that mounts them. Replaces the v4.5.0 exact-coordinate collision guard, which saw neither
    shared focuses nor dx = 1."""
    errors: list[str] = []
    for t in _v660_focus_trees(mod_dir):
        fs, pos = t["fs"], t["pos"]
        rows: dict[int, list[tuple[int, str]]] = {}
        for fid, (x, y) in pos.items():
            rows.setdefault(y, []).append((x, fid))
        for y, row in sorted(rows.items()):
            row.sort()
            for (x1, a), (x2, b) in zip(row, row[1:]):
                if x2 - x1 < 2 and _v660_co_visible(t, a, b):
                    gap = "share a cell" if x2 == x1 else "are one column apart"
                    errors.append(
                        f"[focus-layout-guard] {fs[a]['file']}:{fs[a]['line']} ({t['id']}): {a} ({x1},{y}) and {b} ({x2},{y}) "
                        f"{gap}; their name plates overlap"
                    )
        me: dict[str, set[str]] = {}
        for fid, f in fs.items():
            for o in f["me"]:
                me.setdefault(fid, set()).add(o)
                me.setdefault(o, set()).add(fid)
        done: set[tuple[str, str]] = set()
        for a in sorted(me):
            for b in sorted(me[a]):
                if a not in pos or b not in pos or (b, a) in done:
                    continue
                done.add((a, b))
                (xa, ya), (xb, yb) = pos[a], pos[b]
                if ya != yb or not _v660_co_visible(t, a, b):
                    continue
                lo, hi = sorted((xa, xb))
                for x, c in sorted(rows.get(ya, [])):
                    if (
                        lo < x < hi
                        and c not in me[a]
                        and c not in me.get(b, set())
                        and _v660_co_visible(t, c, a)
                        and _v660_co_visible(t, c, b)
                    ):
                        errors.append(
                            f"[focus-layout-guard] {fs[a]['file']}:{fs[a]['line']} ({t['id']}): mutually exclusive link "
                            f"{a} ({xa},{ya}) <-> {b} ({xb},{yb}) runs through unrelated focus {c} ({x},{ya})"
                        )
    return errors


def _v660_image_size(fp: Path) -> tuple[int, int] | None:
    try:
        with fp.open("rb") as fh:
            hdr = fh.read(32)
    except OSError:
        return None
    if hdr[:4] == b"DDS " and len(hdr) >= 20:
        ht, wt = struct.unpack_from("<II", hdr, 12)
        return wt, ht
    if hdr[:8] == b"\x89PNG\r\n\x1a\n" and len(hdr) >= 24:
        return struct.unpack_from(">II", hdr, 16)
    if fp.suffix.lower() == ".tga" and len(hdr) >= 16:
        return struct.unpack_from("<HH", hdr, 12)
    return None


_V660_SPRITE_BLOCK_RE = re.compile(r"(?:spriteType|frameAnimatedSpriteType|corneredTileSpriteType)\s*=\s*\{([^{}]*)\}", re.I)


def _v660_sprite_textures(roots: list[Path]) -> dict[str, str]:
    """Lower-cased sprite name -> texturefile; later roots override earlier ones (vanilla < base < mod)."""
    tex: dict[str, str] = {}
    for root in roots:
        iface = root / "interface"
        if not iface.is_dir():
            continue
        for fp in sorted(iface.rglob("*.gfx")):
            raw = fp.read_text(encoding="utf-8", errors="replace")
            for m in _V660_SPRITE_BLOCK_RE.finditer(raw):
                body = m.group(1)
                nm = re.search(r'\bname\s*=\s*"([^"]+)"', body)
                tf = re.search(r'\btexturefile\s*=\s*"([^"]+)"', body, re.I)
                if nm and tf:
                    tex[nm.group(1).lower()] = tf.group(1).replace("\\", "/")
    return tex


def _v660_used_tokens(mod_dir: Path) -> set[str]:
    """Identifiers referenced outside common/ideas, to tell live ideas from dead definitions."""
    tokens: set[str] = set()
    for sub in ("common", "events", "history", "interface"):
        base = mod_dir / sub
        if not base.is_dir():
            continue
        for fp in base.rglob("*"):
            if fp.suffix.lower() not in (".txt", ".gui") or not fp.is_file():
                continue
            if rel_posix(fp, mod_dir).lower().startswith("common/ideas/"):
                continue
            tokens.update(re.findall(r"[A-Za-z0-9_]+", fp.read_text(encoding="utf-8", errors="replace")))
    return tokens


def check_art_reference_guard(mod_dir: Path, gfx_names: set[str], texture_roots: list[Path] | None = None) -> list[str]:
    """[icon-resolve-guard] Every decision/category icon, category picture, event picture, idea picture and OOB
    officer portrait in mod/ must name a defined sprite, and category pictures must be header-sized.
    [icon-blocklist] National-symbol sprites stay in their own country's focus trees."""
    errors: list[str] = []
    known = {g.lower() for g in gfx_names}
    roots = [p for p in (texture_roots or []) if p is not None] + [mod_dir]

    def _ok(*cands: str) -> bool:
        return any(c.lower() in known for c in cands)

    dec_dir = mod_dir / "common" / "decisions"
    if dec_dir.is_dir():
        for fp in sorted(dec_dir.glob("*.txt")):
            rel = rel_posix(fp, mod_dir)
            for cat in parse_file(fp):
                for dec in children_of(cat):
                    for c in children_of(dec):
                        if c.key != "icon":
                            continue
                        vals = [c] if isinstance(c.value, str) else [k for k in children_of(c) if k.key == "key" and isinstance(k.value, str)]
                        for v in vals:
                            ic = strip_quotes(str(v.value))
                            if not _ok(ic, "GFX_" + ic, "GFX_decision_" + ic):
                                errors.append(f"[icon-resolve-guard] {rel}:{v.line}: decision {dec.key} icon '{ic}' is not a defined sprite")
    cat_dir = dec_dir / "categories"
    if cat_dir.is_dir():
        tex = _v660_sprite_textures(roots)
        size_cache: dict[str, tuple[int, int] | None] = {}
        for fp in sorted(cat_dir.glob("*.txt")):
            rel = rel_posix(fp, mod_dir)
            for cat in parse_file(fp):
                for c in children_of(cat):
                    if c.key == "icon" and isinstance(c.value, str):
                        ic = strip_quotes(c.value)
                        if not _ok(ic, "GFX_decision_category_" + ic, "GFX_decision_" + ic, "GFX_" + ic):
                            errors.append(f"[icon-resolve-guard] {rel}:{c.line}: category {cat.key} icon '{ic}' is not a defined sprite")
                    elif c.key == "picture" and isinstance(c.value, str):
                        pic = strip_quotes(c.value)
                        if not _ok(pic):
                            errors.append(f"[icon-resolve-guard] {rel}:{c.line}: category {cat.key} picture '{pic}' is not a defined sprite")
                            continue
                        tf = tex.get(pic.lower())
                        if not tf:
                            continue
                        if tf not in size_cache:
                            size_cache[tf] = next((_v660_image_size(r / tf) for r in reversed(roots) if (r / tf).is_file()), None)
                        sz = size_cache[tf]
                        if sz is not None and tuple(sz) not in V660_CATEGORY_PICTURE_SIZES:
                            errors.append(
                                f"[icon-resolve-guard] {rel}:{c.line}: category {cat.key} picture '{pic}' is {sz[0]}x{sz[1]}; "
                                "a decision header needs 488x82 (or 465x99 / 114x101)"
                            )
    ev_dir = mod_dir / "events"
    if ev_dir.is_dir():
        for fp in sorted(ev_dir.glob("*.txt")):
            rel = rel_posix(fp, mod_dir)
            for ev in parse_file(fp):
                if not isinstance(ev.value, list):
                    continue
                for c in children_of(ev):
                    if c.key != "picture":
                        continue
                    vals = [c] if isinstance(c.value, str) else [k for k in children_of(c) if k.key == "picture" and isinstance(k.value, str)]
                    for v in vals:
                        pic = strip_quotes(str(v.value))
                        if not _ok(pic):
                            errors.append(f"[icon-resolve-guard] {rel}:{v.line}: event picture '{pic}' is not a defined sprite")
    idea_dir = mod_dir / "common" / "ideas"
    if idea_dir.is_dir():
        used = _v660_used_tokens(mod_dir)
        for fp in sorted(idea_dir.glob("*.txt")):
            rel = rel_posix(fp, mod_dir)
            for top in parse_file(fp):
                if top.key != "ideas":
                    continue
                for cat in children_of(top):
                    if not isinstance(cat.value, list):
                        continue
                    for idea in children_of(cat):
                        if not isinstance(idea.value, list) or idea.key in ("designer", "law", "use_list_view"):
                            continue
                        pics = [c for c in children_of(idea) if c.key == "picture" and isinstance(c.value, str)]
                        if pics:
                            pic = strip_quotes(str(pics[0].value))
                            if not _ok(pic, "GFX_idea_" + pic):
                                errors.append(f"[icon-resolve-guard] {rel}:{pics[0].line}: idea {idea.key} picture '{pic}' is not a defined sprite")
                        elif cat.key not in _V660_SKIP_IDEA_CATEGORIES and idea.key in used and not _ok(f"GFX_idea_{idea.key}"):
                            errors.append(f"[icon-resolve-guard] {rel}:{idea.line}: idea {idea.key} is used but has no picture and no GFX_idea_{idea.key}")
    units_dir = mod_dir / "history" / "units"
    if units_dir.is_dir():
        for fp in sorted(units_dir.glob("*.txt")):
            rel = rel_posix(fp, mod_dir)
            for ln_no, ln in enumerate(fp.read_text(encoding="utf-8-sig", errors="replace").splitlines(), 1):
                for m in re.finditer(r"\bGFX_[A-Za-z0-9_\-\.]+", ln.split("#", 1)[0]):
                    if not _ok(m.group(0)):
                        errors.append(f"[icon-resolve-guard] {rel}:{ln_no}: portrait '{m.group(0)}' is not a defined sprite")
    for t in _v660_focus_trees(mod_dir):
        for fid, f in t["fs"].items():
            for ic, line in f["icons"]:
                allowed = V660_ICON_BLOCKLIST.get(ic)
                if allowed is not None and not (t["tags"] & allowed):
                    errors.append(f"[icon-blocklist] {f['file']}:{line} ({t['id']}): {fid} uses {ic}, a national symbol of {'/'.join(sorted(allowed))}")
    return errors



# ---------------------------------------------------------------------------
# v6.6.0 quality checks (Workshop review plan, "要新增的自动检查" 2, 4-12)
#
# Classes that are clean now fail on the first hit. Classes that still carry known debt are counted against
# baseline/v660_quality_baselines.json: a count may only go down (python -X utf8 tools/check_mod.py
# --write-v660-baseline records lower counts once debt is paid off).
# ---------------------------------------------------------------------------
V660_BASELINE_REL = "baseline/v660_quality_baselines.json"
_V660_START_GUARD_RE = re.compile(
    r"DHGE_act1_live|has_start_date|1950_bookmark_active|DHGE_act2_1933_events_suppressed|DHGE_act2_active"
    r"|DHGE_act2_yalta_active|native_1946|native_1950"
)
_V660_EARLY_START_RE = re.compile(r"DHGE_start_19(?:33|38)|DHGE_s38_\w+")
_V660_TAG_RE = re.compile(r"^[A-Z][A-Z0-9]{2}$")
_V660_EVENT_KEYS = ("country_event", "news_event", "state_event", "unit_leader_event", "operative_leader_event")
_V660_TRIGGER_BLOCKS = ("allowed", "visible", "available", "activation")
_V660_EFFECT_BLOCKS = ("complete_effect", "remove_effect", "timeout_effect")
_V660_TIME_GATE_RE = re.compile(r"\bdate\s*>=?\s*\d{4}|_months\s*>|\bnum_days\b|\bdays_since\b")
# Effects that change who is in which bloc, who governs, or who exists.
_V660_BLOC_GOV_ANNEX_KEYS = frozenset(
    {
        "create_faction", "add_to_faction", "dismantle_faction", "remove_from_faction", "leave_faction",
        "set_politics", "annex_country", "puppet", "set_autonomy", "change_tag_from", "set_cosmetic_tag",
    }
)
# One-click route swaps: the country's own regime, name or focus tree.
_V660_ROUTE_KEYS = frozenset({"set_politics", "set_cosmetic_tag", "change_tag_from", "change_tag", "load_focus_tree"})
_V660_SCOPE_KEYS = frozenset({"FROM", "PREV", "owner", "controller", "overlord", "FROM.FROM"})
_V660_FORMABLE_CAT_RE = re.compile(r"formable|form_nation|unification", re.I)
# Bookmark starts and the countries whose panel the budget samples (the majors a first-time player picks).
_V660_PANEL_STARTS = {
    "1933": ("1933.1.30", ("GER", "SOV", "CHI", "JAP", "ENG", "USA", "FRA", "ITA")),
    "1946": ("1946.1.1", ("USA", "SOV", "ENG")),
    "1950": ("1950.1.1", ("USA", "SOV", "ENG", "GER", "JAP")),
}
_V660_DEPUTY_SPECIAL_LOC = "common/scripted_localisation/_Dual_Leadership_scripted_localisation.txt"
_V660_SGUI_SUFFIXES = (
    "_click_enabled", "_click_right_enabled", "_right_click_enabled", "_click_right", "_click_shift",
    "_click_control", "_click_alt", "_click", "_visible", "_enabled", "_right_click", "_hover",
)
# Text plates measured with the real glyph advances (hoi_16mbs, the font both plates use).
V660_FOCUS_NAME_PLATE_PX = 147  # nationalfocusview.gui focus name box; two lines = 294 px
V660_FOCUS_NAME_SOFT_PX = 220
V660_DECISION_NAME_PX = 330  # countrydecisionview.gui decision_item name_text, one line
# Chinese style classes (plan item 12).
_V660_STYLE_VERSION_RE = re.compile(r"(?<![A-Za-z0-9])[vV]\d+(?:\.\d+)+|(?<![A-Za-z0-9])v\d{2,3}(?![A-Za-z0-9])")
_V660_STYLE_COUNT_RE = re.compile(
    r"\d+\s*(?:/\s*\d+\s*)?(?:个国家|项科技|款|套|幅|种|张|历史图纸|地图模式|超级事件|超事件|成就|可建国|个政权|条国策|个国策|条决议|个决议|个事件|个精神)"
    r"|[一二三四五六七八九十两]+大(?:核心|主线|路线|系统|机制|模块|板块|支柱)"
)
_V660_STYLE_JARGON_RE = re.compile(
    r"\b(?:TAG|GUI|HUD|CTD|OOB|hotfix|sprint|telemetry|Act ?I{1,3})\b"
    r"|遥测|演算开销|休眠|首府地块|全量|纯玩家可见|硬上限|软上限|槽位|双轨|页签|勾选|跳线|已就绪|大修|精修"
)
_V660_STYLE_PROMO = ("宏大", "波澜壮阔", "史诗级", "全方位", "极致", "硬核", "全新", "震撼", "终极", "重磅", "赋能", "闭环", "引领", "打造")
_V660_STYLE_STATE_ID_RE = re.compile(r"[（(]\s*(?:州|State|state)?\s*#?\s*\d{1,4}\s*[)）]")
_V660_STYLE_PLACEHOLDER_RE = re.compile(r"\bTODO\b|\bFIXME\b|占位(?:符|文本|国策|图)|待补|待填|PLACEHOLDER|lorem ipsum|\bXXX\b", re.I)
_V660_FIRST_SCREEN_PREFIXES = (
    "DHGE_SW_", "DHGE_DASH_WIZARD", "DHGE_BOOKMARK_", "DHGE_BM_", "DHGE_BM46", "DHGE_BM50", "DHGE_OTHER_EXPANDED",
    "DHGE_GUIDE", "DHGE_ROUTE_", "DHGE_INTRO_BADGE", "DHGE_PSS_",
)
_V660_BOILERPLATE_MIN_CJK = 20
_V660_BOILERPLATE_MIN_KEYS = 5
# Style-guide classes the Phase 1 classes above miss (docs/反馈/文本风格规范_20261218.md section 六; the per-key
# linter is tools/test_v670_S.py). Tree-wide, so narrower than that linter: words with real in-game meanings
# (引擎 for jet engines, 直通 for hotlines and railways, 跳板 for ramps, 激活, 搭载, 开销) stay with the linter.
_V670_STYLE_INTERNAL_RE = re.compile(
    r"第[二三四]幕|挂载|兜底|保底|性能开销|演算开销|零\s*AI|帧率|节流|按需采样|引擎机制|一键|DIY|IF\s*线|架空线"
    r"|DEFCON|TOFA|超事件\s*#|自动对齐|绝不重复|(?<![\d.A-Za-z])[23]\.0(?![\d.])"
)
_V670_STYLE_GUIDE_COUNT_RE = re.compile(
    r"\d+[ \t]*(?:国(?![民际会家内旗策库债币力])|页|科技|条子分支|条路线|处代理)"
    r"|[一二三四五六七八九十]+大[一-鿿]{0,2}(?:主线|路线|核心|体系)"
)
_V670_STYLE_FIXED_ENDING_RE = re.compile(r"项下的长远执行根基|屏息凝神|掀起深远回响|奠定坚实基础|新篇章")
# Internal label in front of a description ("四大国统一大修国策：…"); names such as "五年计划：钢铁" are fine.
_V670_STYLE_LABEL_PREFIX_RE = re.compile(r"^[^：。]{2,20}(?:国策|分支|路线|计划)：")
# Section 六 C words that intro text may not use at all (the first thirteen also count as promo everywhere).
_V670_STYLE_INTRO_SLOGAN = (
    "宏大", "波澜壮阔", "史诗级", "全方位", "极致", "硬核", "全新", "震撼", "终极", "重磅", "赋能", "引领", "打造",
    "蓄势待发", "风声鹤唳", "千疮百孔", "十字路口", "命运", "浪潮", "洪流", "熔炉", "格局", "博弈",
)
# Section 五 item 8 for the English that follows the Chinese.
_V670_STYLE_EN_RE = re.compile(
    r"\bv\d+\.\d|\bAct I{1,3}\b|\bTAGs?\b|(?<![\d.])[23]\.0(?![\d.])|\bDIY\b|\bdormant\b|\bfallback\b"
    r"|frame ?rate|zero[- ]overhead",
    re.I,
)


class _V660Index:
    """Parse-once view of mod/ for the v6.6.0 checks (decisions, categories, events, scripted effects)."""

    def __init__(self, mod_dir: Path):
        self.mod_dir = mod_dir
        self._texts: dict[Path, str] = {}
        self._trees: dict[Path, list[Node]] = {}
        self._cache: dict[str, object] = {}

    def text(self, fp: Path) -> str:
        t = self._texts.get(fp)
        if t is None:
            raw = fp.read_bytes()
            t = (raw[3:] if raw.startswith(b"\xef\xbb\xbf") else raw).decode("utf-8", errors="replace")
            self._texts[fp] = t
        return t

    def parse(self, fp: Path) -> list[Node]:
        """Parse once per run: decisions, events, focuses and scripted effects are read by several checks."""
        hit = self._trees.get(fp)
        if hit is None:
            try:
                hit = parse_text(self.text(fp))
            except Exception:
                hit = []
            self._trees[fp] = hit
        return hit

    def slice(self, fp: Path, node: Node) -> str:
        return self.text(fp)[node.start:node.end]

    def _files(self, sub: str) -> list[Path]:
        d = self.mod_dir / sub
        return sorted(d.glob("*.txt")) if d.is_dir() else []

    @property
    def categories(self) -> dict[str, tuple[Path, Node]]:
        if "cats" not in self._cache:
            cats: dict[str, tuple[Path, Node]] = {}
            for fp in self._files("common/decisions/categories"):
                for n in self.parse(fp):
                    if n.key and isinstance(n.value, list):
                        cats.setdefault(n.key, (fp, n))
            self._cache["cats"] = cats
        return self._cache["cats"]  # type: ignore[return-value]

    @property
    def decision_blocks(self) -> list[tuple[Path, Node]]:
        """Top-level category blocks of every decision file."""
        if "decblk" not in self._cache:
            out: list[tuple[Path, Node]] = []
            for fp in self._files("common/decisions"):
                out += [(fp, n) for n in self.parse(fp) if n.key and isinstance(n.value, list)]
            self._cache["decblk"] = out
        return self._cache["decblk"]  # type: ignore[return-value]

    @property
    def decisions(self) -> list[tuple[Path, str, Node]]:
        if "decs" not in self._cache:
            self._cache["decs"] = [
                (fp, cat.key, d) for fp, cat in self.decision_blocks for d in children_of(cat) if d.key and isinstance(d.value, list)
            ]
        return self._cache["decs"]  # type: ignore[return-value]

    @property
    def events(self) -> dict[str, tuple[Path, Node]]:
        if "evs" not in self._cache:
            evs: dict[str, tuple[Path, Node]] = {}
            for fp in self._files("events"):
                for n in self.parse(fp):
                    if n.key in _V660_EVENT_KEYS and isinstance(n.value, list):
                        eid = first_scalar(children_of(n), "id")
                        if eid:
                            evs.setdefault(eid, (fp, n))
            self._cache["evs"] = evs
        return self._cache["evs"]  # type: ignore[return-value]

    @property
    def scripted_effects(self) -> dict[str, Node]:
        if "se" not in self._cache:
            se: dict[str, Node] = {}
            for fp in self._files("common/scripted_effects"):
                for n in self.parse(fp):
                    if n.key and isinstance(n.value, list):
                        se[n.key] = n
            self._cache["se"] = se
        return self._cache["se"]  # type: ignore[return-value]

    def effect_files(self) -> list[Path]:
        """Every file whose blocks run effects that can send events."""
        out: list[Path] = []
        for sub in ("common/decisions", "events", "common/national_focus", "common/scripted_effects", "common/on_actions",
                    "common/scripted_guis", "common/characters", "common/ideas"):
            out += self._files(sub)
        return out


def _v660_block(node: Node, key: str) -> list[Node]:
    return [c for c in children_of(node) if c.key == key and isinstance(c.value, list)]


def _v660_only_1938(node: Node) -> bool:
    """True for `if = { limit = { DHGE_start_1938 = yes } ... }`: what it asks for says nothing about the other starts."""
    if node.key != "if" or not isinstance(node.value, list):
        return False
    limits = [c for c in children_of(node) if c.key == "limit"]
    return len(limits) == 1 and [(c.key, c.value) for c in children_of(limits[0])] == [("DHGE_start_1938", "yes")]


def _v660_years(nodes: list[Node]) -> tuple[list[int], list[int]]:
    lo: list[int] = []
    hi: list[int] = []
    skipped = {id(n) for part in walk_nodes(nodes) if _v660_only_1938(part) for n in walk_nodes([part])}
    for n in walk_nodes(nodes):
        if id(n) in skipped:
            continue
        if n.key == "date" and isinstance(n.value, str) and re.match(r"\d{4}", n.value):
            (lo if n.op in (">", ">=") else hi).append(int(n.value[:4]))
    return lo, hi


def _v660_only_early_starts(nodes: list[Node]) -> bool:
    """True when conditions joined by AND need a start before 1946. NOT = { DHGE_start_1938 = yes } does not:
    it keeps a decision out of 1938 and says nothing about 1946 and 1950."""
    for n in nodes:
        if not isinstance(n.value, list):
            if n.value == "yes" and _V660_EARLY_START_RE.fullmatch(n.key or ""):
                return True
        elif n.key == "AND" and _v660_only_early_starts(n.value):
            return True
        elif n.key == "OR" and n.value and all(_v660_only_early_starts([c]) for c in n.value):
            return True
    return False


def _v660_has_start_guard(idx: _V660Index, fp: Path, blocks: list[Node]) -> bool:
    return any(_V660_START_GUARD_RE.search(idx.slice(fp, b)) or _v660_only_early_starts(children_of(b)) for b in blocks)


def check_v660_startup_leak(idx: _V660Index) -> list[str]:
    """[startup-leak-guard] A decision or category whose date floor is 1933-45 and never closes by 1946 must carry
    a start guard (DHGE_act1_live, has_start_date, a bookmark flag), or the 1946/1950 panels show 1930s content."""
    hits: list[str] = []
    cat_info: dict[str, tuple[bool, list[int], list[int]]] = {}
    for key, (fp, cat) in idx.categories.items():
        blocks = [b for k in ("allowed", "visible") for b in _v660_block(cat, k)]
        guard = _v660_has_start_guard(idx, fp, blocks)
        lo, hi = _v660_years(blocks)
        cat_info[key] = (guard, lo, hi)
    with_decisions: set[str] = set()
    for fp, cat_key, d in idx.decisions:
        with_decisions.add(cat_key)
        cguard, clo, chi = cat_info.get(cat_key, (False, [], []))
        blocks = [b for k in _V660_TRIGGER_BLOCKS for b in _v660_block(d, k)]
        if cguard or _v660_has_start_guard(idx, fp, blocks):
            continue
        lo, hi = _v660_years(blocks)
        lo, hi = lo + clo, hi + chi
        if hi and min(hi) <= 1946:
            continue
        if lo and 1933 <= max(lo) <= 1945:
            hits.append(f"{rel_posix(fp, idx.mod_dir)}:{d.line}: decision {d.key} opens in {max(lo)} with no start guard")
    for key, (guard, lo, hi) in cat_info.items():
        if key in with_decisions or guard or (hi and min(hi) <= 1946):
            continue
        if lo and 1933 <= max(lo) <= 1945:
            fp, cat = idx.categories[key]
            hits.append(f"{rel_posix(fp, idx.mod_dir)}:{cat.line}: category {key} opens in {max(lo)} with no start guard")
    return [f"[startup-leak-guard] {h}" for h in hits]


def _v660_event_trigger_tags(ev: Node) -> set[str]:
    """Tags an event's trigger admits through a top-level tag/original_tag (or an OR of them)."""
    tags: set[str] = set()
    for trig in _v660_block(ev, "trigger"):
        for c in children_of(trig):
            if c.key in ("original_tag", "tag") and isinstance(c.value, str) and _V660_TAG_RE.match(c.value):
                tags.add(c.value)
            elif c.key == "OR" and isinstance(c.value, list):
                sub = [x for x in c.value if x.key]
                if sub and all(x.key in ("original_tag", "tag") and isinstance(x.value, str) for x in sub):
                    tags |= {str(x.value) for x in sub}
    return tags


def _v660_sent_event_id(node: Node) -> str | None:
    if node.key not in _V660_EVENT_KEYS:
        return None
    if isinstance(node.value, str):
        return strip_quotes(node.value)
    return first_scalar(children_of(node), "id")


def check_v660_event_target(idx: _V660Index) -> list[str]:
    """[event-target-guard] `TAG = { country_event = X }` must target a tag X's trigger admits."""
    admitted = {eid: _v660_event_trigger_tags(n) for eid, (_fp, n) in idx.events.items()}
    hits: list[str] = []
    for fp in idx.effect_files():
        for n in walk_nodes(idx.parse(fp)):
            if not (n.key and _V660_TAG_RE.match(n.key) and isinstance(n.value, list)):
                continue
            for c in n.value:
                eid = _v660_sent_event_id(c)
                tags = admitted.get(eid or "")
                if tags and n.key not in tags:
                    hits.append(
                        f"[event-target-guard] {rel_posix(fp, idx.mod_dir)}:{c.line}: event {eid} is sent to {n.key} "
                        f"but its trigger only admits {'/'.join(sorted(tags))}"
                    )
    return hits


def _v660_effect_keys(nodes: list[Node], se: dict[str, Node], depth: int = 0, seen: frozenset[str] = frozenset()) -> set[str]:
    out: set[str] = set()
    for n in nodes:
        if n.key == "limit":
            continue
        if n.key:
            out.add(n.key)
        if n.key in se and depth < 4 and n.key not in seen:
            out |= _v660_effect_keys(children_of(se[n.key]), se, depth + 1, seen | {n.key})
        elif isinstance(n.value, list):
            out |= _v660_effect_keys(n.value, se, depth, seen)
    return out


def check_v660_timing_parity(idx: _V660Index) -> list[str]:
    """[ai-player-timing-guard] A decision whose AI waits for a date/month gate must make the human wait too
    when it moves blocs, governments or borders."""
    se = idx.scripted_effects
    hits: list[str] = []
    for fp, _cat, d in idx.decisions:
        ai = _v660_block(d, "ai_will_do")
        if not ai or not _V660_TIME_GATE_RE.search(idx.slice(fp, ai[0])):
            continue
        trig = "".join(idx.slice(fp, b) for k in _V660_TRIGGER_BLOCKS for b in _v660_block(d, k))
        if _V660_TIME_GATE_RE.search(trig):
            continue
        keys = _v660_effect_keys([b for k in _V660_EFFECT_BLOCKS for b in _v660_block(d, k)], se)
        touched = sorted(keys & _V660_BLOC_GOV_ANNEX_KEYS)
        if touched:
            hits.append(
                f"[ai-player-timing-guard] {rel_posix(fp, idx.mod_dir)}:{d.line}: {d.key} gates the AI on time but not the "
                f"player, and runs {', '.join(touched)}"
            )
    return hits


def check_v660_decision_panel(idx: _V660Index) -> list[str]:
    """[decision-panel-guard] Every decision block names a defined category (exact case), and a category that
    only hosts a scripted GUI sets visible_when_empty = yes (an empty category is otherwise hidden)."""
    errors: list[str] = []
    cats = idx.categories
    lower = {k.lower(): k for k in cats}
    used: set[str] = set()
    for fp, cat in idx.decision_blocks:
        used.add(cat.key)
        if cat.key not in cats:
            hint = f" (defined as {lower[cat.key.lower()]})" if cat.key.lower() in lower else ""
            errors.append(f"[decision-panel-guard] {rel_posix(fp, idx.mod_dir)}:{cat.line}: category {cat.key} is not defined{hint}")
    for key, (fp, cat) in sorted(cats.items()):
        if key in used:
            continue
        kids = {c.key: c for c in children_of(cat)}
        if "scripted_gui" in kids and strip_quotes(str(getattr(kids.get("visible_when_empty"), "value", "") or "")) != "yes":
            errors.append(
                f"[decision-panel-guard] {rel_posix(fp, idx.mod_dir)}:{cat.line}: GUI-only category {key} has no decisions "
                "and no visible_when_empty = yes"
            )
    return errors


# ---- 3-valued trigger evaluation for the panel budget (1 sure, 0 never, 0.5 unknown) ----
def _v660_date_num(s: str) -> int:
    p = [int(x) for x in re.findall(r"\d+", s)[:3]] + [1, 1]
    return p[0] * 10000 + p[1] * 100 + p[2]


def _v660_eval(nodes: list[Node], env: dict) -> float:
    res = 1.0
    for n in nodes:
        res = min(res, _v660_eval_one(n, env))
        if res == 0.0:
            break
    return res


def _v660_eval_one(n: Node, env: dict) -> float:
    k, v = n.key, n.value
    if k in ("tooltip", "text"):
        return 1.0
    if isinstance(v, list):
        if k in ("AND", "custom_trigger_tooltip", "hidden_trigger"):
            return _v660_eval(v, env)
        if k == "OR":
            subs = [x for x in v if x.key not in ("tooltip", "text")]
            return max((_v660_eval_one(x, env) for x in subs), default=1.0)
        if k == "NOT":
            subs = [x for x in v if x.key not in ("tooltip", "text")]
            return 1.0 - max((_v660_eval_one(x, env) for x in subs), default=0.0)
        if k == "NOR":
            return 1.0 - max((_v660_eval_one(x, env) for x in v), default=0.0)
        return 0.5
    sv = strip_quotes(str(v or ""))
    if k == "always":
        return 1.0 if sv == "yes" else 0.0
    if k in ("original_tag", "tag") and _V660_TAG_RE.match(sv):
        return 1.0 if sv == env["tag"] else 0.0
    if k == "is_ai":
        return 0.0 if sv == "yes" else 1.0
    if k in ("date", "has_start_date") and re.match(r"\d{3,4}\.", sv):
        a, b = env["date"], _v660_date_num(sv)
        if n.op == ">":
            ok = a > b
        elif n.op == ">=":
            ok = a >= b
        elif n.op == "<":
            ok = a < b
        elif n.op == "<=":
            ok = a <= b
        else:
            ok = a == b
        return 1.0 if ok else 0.0
    if k == "DHGE_act1_live":
        live = env["act1"] if sv == "yes" else not env["act1"]
        return 1.0 if live else 0.0
    if k and re.fullmatch(r"DHGE_start_19\d\d", k):
        return 1.0 if (k[-4:] == env["start"]) == (sv == "yes") else 0.0
    if k and k.startswith("DHGE_s38_") and env["start"] != "1938":
        return 0.0 if sv == "yes" else 1.0
    if k == "has_global_flag" and sv in env["gflags"]:
        return 1.0
    return 0.5


def v660_panel_budget_items(idx: _V660Index) -> dict[str, list[str]]:
    """Categories and decision rows that are surely on screen on day one of each start, per sampled major."""
    by_cat: dict[str, list[Node]] = {}
    for _fp, cat_key, d in idx.decisions:
        by_cat.setdefault(cat_key, []).append(d)
    out: dict[str, list[str]] = {}
    for start, (date_s, tags) in _V660_PANEL_STARTS.items():
        env_base = {
            "date": _v660_date_num(date_s),
            "start": start,
            "act1": start in ("1933", "1938"),
            "gflags": {"DHGE_v630_1950_bookmark_active"} if start == "1950" else set(),
        }
        cats_shown: list[str] = []
        rows: list[str] = []
        for tag in tags:
            env = dict(env_base, tag=tag)
            for key, (_fp, cat) in sorted(idx.categories.items()):
                cv = min([_v660_eval(b.value, env) for k in ("allowed", "visible") for b in _v660_block(cat, k)], default=1.0)
                if cv < 1.0:
                    continue
                sure: list[str] = []
                for d in by_cat.get(key, []):
                    kids = {c.key for c in children_of(d)}
                    if "days_mission_timeout" in kids and first_scalar(children_of(d), "selectable_mission") != "yes":
                        continue
                    dv = min([_v660_eval(b.value, env) for k in ("allowed", "visible") for b in _v660_block(d, k)], default=1.0)
                    if dv == 1.0:
                        sure.append(d.key)
                vwe = first_scalar(children_of(cat), "visible_when_empty") == "yes"
                if sure or vwe:
                    cats_shown.append(f"{tag}:{key}")
                    rows += [f"{tag}:{x}" for x in sure]
        out[f"panel_categories_{start}"] = sorted(cats_shown)
        out[f"panel_rows_{start}"] = sorted(rows)
    return out


def check_v660_deputy_tokens(mod_dir: Path) -> list[str]:
    """[deputy-token-guard] Every Deputy_Leader character carries a character_token (token table or its own on_add),
    or the second political portrait renders blank."""
    tokens: set[str] = set()
    for sub in ("common/scripted_effects", "common/characters"):
        d = mod_dir / sub
        if d.is_dir():
            for fp in d.glob("*.txt"):
                tokens.update(re.findall(r"\btoken:([A-Za-z0-9_\-\.]+)", fp.read_text(encoding="utf-8-sig", errors="replace")))
    special: set[str] = set()
    sl = mod_dir / _V660_DEPUTY_SPECIAL_LOC
    if sl.is_file():
        special = set(re.findall(r"has_idea\s*=\s*([A-Za-z0-9_]+)", sl.read_text(encoding="utf-8-sig", errors="replace")))
    errors: list[str] = []
    cdir = mod_dir / "common" / "characters"
    if not cdir.is_dir():
        return errors
    for fp in sorted(cdir.glob("*.txt")):
        for top in parse_file(fp):
            if top.key != "characters":
                continue
            for ch in children_of(top):
                for adv in get_nodes(children_of(ch), "advisor"):
                    kids = children_of(adv)
                    if first_scalar(kids, "slot") != "Deputy_Leader" or ch.key in tokens:
                        continue
                    if first_scalar(kids, "idea_token") in special:
                        continue
                    errors.append(
                        f"[deputy-token-guard] {rel_posix(fp, mod_dir)}:{ch.line}: Deputy_Leader {ch.key} has no character_token "
                        "(add it to tools/build_v650_dual_portraits.py output or its on_add)"
                    )
    return errors


def check_v660_sgui_consistency(
    mod_dir: Path, game_dir: Path | None = None, dh_dir: Path | None = None
) -> tuple[list[str], dict[str, list[str]]]:
    """[sgui-consistency-guard] Scripted GUIs point at a window that exists, click/visibility keys name elements of
    that window, every DHGE scripted GUI has dirty + ai_enabled = { always = no }, and a .gui window name is defined
    once. Returns (errors, debt items): the debt is mod .gui files that shadow a vanilla file of the same path and
    click/visibility keys of inherited (non-DHGE) scripted GUIs that name no element."""
    layered: dict[str, Path] = {}
    for root in [r for r in (game_dir, dh_dir) if r is not None] + [mod_dir]:
        iface = root / "interface"
        if iface.is_dir():
            for fp in iface.rglob("*.gui"):
                layered[fp.relative_to(root).as_posix().lower()] = fp
    windows: dict[str, set[str]] = {}
    top_defs: dict[str, list[str]] = {}
    for rel, fp in sorted(layered.items()):
        try:
            nodes = parse_file(fp)
        except Exception:
            continue
        for top in nodes:
            if not (top.key and top.key.lower() == "guitypes"):
                continue
            for c in children_of(top):
                if not isinstance(c.value, list):
                    continue
                nm = first_scalar(c.value, "name")
                if not nm:
                    continue
                top_defs.setdefault(nm, []).append(rel)
                for w in [c] + [x for x in walk_nodes(c.value) if (x.key or "").lower() == "containerwindowtype" and isinstance(x.value, list)]:
                    wn = first_scalar(children_of(w), "name")
                    if wn:
                        windows.setdefault(wn, set()).update(
                            strip_quotes(x.value) for x in walk_nodes(children_of(w)) if x.key == "name" and isinstance(x.value, str)
                        )
    errors: list[str] = []
    unbound: list[str] = []
    for nm, rels in sorted(top_defs.items()):
        dhge = [r for r in rels if Path(r).name.lower().startswith("dhge")]
        if len(rels) > 1 and dhge:
            errors.append(f"[sgui-consistency-guard] window {nm} is defined in {len(rels)} files: {', '.join(sorted(rels))}")
    sdir = mod_dir / "common" / "scripted_guis"
    for fp in sorted(sdir.glob("*.txt")) if sdir.is_dir() else []:
        rel = rel_posix(fp, mod_dir)
        for top in parse_file(fp):
            if top.key != "scripted_gui":
                continue
            for g in children_of(top):
                if not isinstance(g.value, list):
                    continue
                kids = {c.key: c for c in g.value}
                if g.key.startswith("DHGE"):
                    ai = children_of(kids["ai_enabled"]) if "ai_enabled" in kids else []
                    if "dirty" not in kids or not (len(ai) == 1 and ai[0].key == "always" and strip_quotes(str(ai[0].value)) == "no"):
                        errors.append(f"[sgui-consistency-guard] {rel}:{g.line}: {g.key} needs dirty and ai_enabled = {{ always = no }}")
                wn = first_scalar(g.value, "window_name")
                if not wn:
                    continue
                if wn not in windows:
                    errors.append(f"[sgui-consistency-guard] {rel}:{g.line}: {g.key} window_name {wn} is not defined in any .gui")
                    continue
                # Rows of a dynamic list live in their entry_container window, not in window_name.
                elems = set(windows[wn])
                for dl in children_of(kids["dynamic_lists"]) if "dynamic_lists" in kids else []:
                    elems |= windows.get(first_scalar(children_of(dl), "entry_container") or "", set())
                for blk in ("effects", "triggers"):
                    for e in children_of(kids[blk]) if blk in kids else []:
                        if not e.key:
                            continue
                        base = next((e.key[: -len(s)] for s in _V660_SGUI_SUFFIXES if e.key.endswith(s)), None)
                        if base is None or base == wn or base in elems:
                            continue
                        msg = f"{rel}:{e.line}: {g.key} key {e.key} names element {base}, which window {wn} does not contain"
                        if g.key.startswith("DHGE"):
                            errors.append(f"[sgui-consistency-guard] {msg}")
                        else:
                            unbound.append(f"{g.key}.{e.key}")
    shadows: list[str] = []
    if game_dir is not None and (game_dir / "interface").is_dir() and (mod_dir / "interface").is_dir():
        van = {fp.relative_to(game_dir).as_posix().lower() for fp in (game_dir / "interface").rglob("*.gui")}
        shadows = sorted(rel_posix(fp, mod_dir) for fp in (mod_dir / "interface").rglob("*.gui") if rel_posix(fp, mod_dir).lower() in van)
    return errors, {"gui_vanilla_overrides": shadows, "sgui_unbound_keys_inherited": sorted(set(unbound))}


def _v660_dead_requirement_items(idx: _V660Index) -> list[str]:
    """Positive checks of flags nobody sets and focuses/ideas/decisions nobody defines (plan item 6)."""
    mod = idx.mod_dir
    set_flags: dict[str, set[str]] = {k: set() for k in ("country", "global", "state", "character", "unit_leader")}
    prefixes: dict[str, set[str]] = {k: set() for k in set_flags}
    set_re = re.compile(r"\bset_(country|global|state|character|unit_leader)_flag\s*=\s*(?:\{[^{}]*?\bflag\s*=\s*)?\"?([A-Za-z0-9_@\[\]\.:\-]+)")
    focuses: set[str] = set()
    ideas: set[str] = set()
    for sub in ("common", "events", "history"):
        d = mod / sub
        if not d.is_dir():
            continue
        for fp in d.rglob("*.txt"):
            t = idx.text(fp) if sub != "history" else fp.read_text(encoding="utf-8-sig", errors="replace")
            for kind, val in set_re.findall(t):
                if "@" in val or "[" in val:
                    prefixes[kind].add(re.split(r"[@\[]", val)[0])
                set_flags[kind].add(val)
    nf = mod / "common" / "national_focus"
    for fp in sorted(nf.glob("*.txt")) if nf.is_dir() else []:
        for n in walk_nodes(idx.parse(fp)):
            if n.key in ("focus", "shared_focus") and isinstance(n.value, list):
                focuses.add(first_scalar(n.value, "id") or "")
    idir = mod / "common" / "ideas"
    for fp in sorted(idir.glob("*.txt")) if idir.is_dir() else []:
        for top in idx.parse(fp):
            if top.key == "ideas":
                for grp in children_of(top):
                    ideas.update(i.key for i in children_of(grp) if i.key and isinstance(i.value, list))
    cdir = mod / "common" / "characters"
    for fp in sorted(cdir.glob("*.txt")) if cdir.is_dir() else []:
        ideas.update(re.findall(r"\bidea_token\s*=\s*([A-Za-z0-9_]+)", idx.text(fp)))
    decisions = {d.key for _fp, _c, d in idx.decisions}
    flag_kind = {"has_country_flag": "country", "has_global_flag": "global", "has_state_flag": "state",
                 "has_character_flag": "character", "has_unit_leader_flag": "unit_leader"}

    def known(kind: str, v: str) -> bool:
        return v in set_flags[kind] or "@" in v or "[" in v or any(v.startswith(p) for p in prefixes[kind] if p)

    def atoms(nodes: list[Node], out: list[Node], weak: bool = False) -> None:
        for n in nodes:
            k = n.key
            if isinstance(n.value, list):
                if k in ("NOT", "OR", "if", "else_if", "else", "count_triggers") or (k or "").startswith(("any_", "all_")):
                    continue  # only conjunctive, unconditional requirements can make a block never true
                atoms(n.value, out, weak)
            elif not weak:
                out.append(n)

    blocks: list[tuple[str, str, Node]] = []
    for fp, _c, d in idx.decisions:
        for c in children_of(d):
            if c.key in _V660_TRIGGER_BLOCKS + ("target_trigger",) and isinstance(c.value, list):
                blocks.append(("decision", d.key, c))
    for key, (_fp, cat) in idx.categories.items():
        for c in children_of(cat):
            if c.key in ("visible", "allowed", "available") and isinstance(c.value, list):
                blocks.append(("category", key, c))
    for eid, (_fp, ev) in idx.events.items():
        for c in children_of(ev):
            if c.key == "trigger" and isinstance(c.value, list):
                blocks.append(("event", eid, c))
    for fp in sorted(nf.glob("*.txt")) if nf.is_dir() else []:
        for n in walk_nodes(idx.parse(fp)):
            if n.key in ("focus", "shared_focus") and isinstance(n.value, list):
                fid = first_scalar(n.value, "id") or "?"
                for c in n.value:
                    if c.key == "available" and isinstance(c.value, list):
                        blocks.append(("focus", fid, c))
    items: set[str] = set()
    for kind, name, blk in blocks:
        out: list[Node] = []
        atoms(children_of(blk), out)
        for a in out:
            v = strip_quotes(str(a.value or ""))
            why = None
            if a.key in flag_kind and not known(flag_kind[a.key], v):
                why = f"{a.key} {v}"
            elif a.key == "has_completed_focus" and v not in focuses:
                why = f"has_completed_focus {v}"
            elif a.key == "has_idea" and v not in ideas:
                why = f"has_idea {v}"
            elif a.key in ("has_decision", "has_active_mission") and v not in decisions:
                why = f"{a.key} {v}"
            if why:
                items.add(f"{kind} {name}: {why}")
    return sorted(items)


_PP_NONEXEC_KEYS = frozenset({"limit", "trigger", "effect_tooltip", "custom_effect_tooltip", "ai_will_do", "modifier", "allowed"})
# Blocks that keep the current scope (a loop body is counted once: the lower bound).
_PP_SAME_SCOPE_KEYS = frozenset({"hidden_effect", "THIS", "while_loop_effect", "for_loop_effect", "for_each_loop", "for_each_scope_loop"})
_PP_EVENT_KEYS = frozenset({"country_event", "news_event"})
_PP_MAX_DEPTH = 48


def _pp_number(raw: str | None, consts: dict[str, str]) -> float | None:
    """A literal, an @constant of the same file, or the fallback of 'var?N'."""
    v = strip_quotes(raw or "")
    if v.startswith("@"):
        v = consts.get(v[1:], "")
    elif "?" in v:
        v = v.rsplit("?", 1)[1]
    try:
        return float(v)
    except ValueError:
        return None


def _pp_file_consts(idx: _V660Index, fp: Path) -> dict[str, str]:
    cache = idx._cache.setdefault("pp_consts", {})  # type: ignore[assignment]
    if fp not in cache:
        cache[fp] = dict(re.findall(r"(?m)^\s*@(\w+)\s*=\s*(-?[\d.]+)", idx.text(fp)))  # type: ignore[index]
    return cache[fp]  # type: ignore[index]


def _pp_decision_token(node: Node) -> str | None:
    """The single literal comparison or assignment { decision_id = token:... }."""
    args = children_of(node)
    if node.op != "=" or len(args) != 1:
        return None
    arg = args[0]
    if arg.key == "decision_id" and arg.op == "=" and isinstance(arg.value, str):
        token = strip_quotes(arg.value)
        if re.fullmatch(r"token:[A-Za-z0-9_]+", token):
            return token
    return None


def _pp_dispatch_body(idx: _V660Index, setter: Node, body: list[Node]) -> list[Node]:
    """Resolve only a proven, immediately bound token switch. Unknown calls keep the full upper bound."""
    token = _pp_decision_token(setter)
    if not token:
        return body

    def preserves_id(nodes: list[Node], stack: frozenset[str]) -> bool:
        # A helper before dispatch may compute duration, but may also reassign decision_id.
        for n in nodes:
            if n.op != "=":
                return False
            if n.key == "set_temp_variable":
                args = children_of(n)
                if (len(args) != 1 or not re.fullmatch(r"[A-Za-z0-9_]+", args[0].key or "")
                        or args[0].key.lower() in ("decision_id", "var", "value")
                        or args[0].op != "=" or not isinstance(args[0].value, str)):
                    return False
            elif n.key == "add_political_power" and isinstance(n.value, str):
                continue
            elif n.key in ("hidden_effect", "if", "else_if", "else") and isinstance(n.value, list):
                if not preserves_id(n.value, stack):
                    return False
            elif n.key == "limit":
                test = children_of(n)
                if len(test) != 1 or test[0].key != "check_variable" or not _pp_decision_token(test[0]):
                    return False
            elif n.key in idx.scripted_effects and n.value == "yes" and n.key not in stack and len(stack) < _PP_MAX_DEPTH:
                if not preserves_id(children_of(idx.scripted_effects[n.key]), stack | {n.key}):
                    return False
            else:
                return False
        return True

    start = next((i for i, n in enumerate(body) if n.key == "if"), None)
    if start is None or not preserves_id(body[:start], frozenset()):
        return body
    cases: dict[str, Node] = {}
    end = start
    while end < len(body) and (end == start or body[end].key == "else_if"):
        arm = body[end]
        limits = get_nodes(children_of(arm), "limit")
        if arm.op != "=" or len(limits) != 1 or limits[0].op != "=":
            return body
        tests = children_of(limits[0])
        if len(tests) != 1 or tests[0].key != "check_variable":
            return body
        case = _pp_decision_token(tests[0])
        if not case or case in cases:
            return body
        cases[case] = arm
        end += 1
    if len(cases) < 2 or token not in cases or (end < len(body) and body[end].key == "else"):
        return body
    # Keep the matched arm unconditional, including its charges, and retain common setup and settlement.
    return body[:start] + children_of(cases[token]) + body[end:]


def _pp_self_flow(idx: _V660Index, nodes: list[Node], seen: frozenset[str], own: bool = True) -> tuple[float, bool]:
    """(most PP an effect block can hand to the taker, whether it charges the taker PP on the way).

    Follows scripted effects and the events it fires (immediate + best option); if/else chains,
    random and random_list take their best branch. Other scope-changing blocks (TAG = {...}, every_*,
    random_owned_* ...) pay someone else, so inside them only ROOT = {...} counts again."""
    if len(seen) > _PP_MAX_DEPTH:
        return 0.0, False
    total, charged = 0.0, False
    chain: list[float] | None = None
    has_else = False

    def close() -> float:
        if chain is None:
            return 0.0
        return max(chain + ([] if has_else else [0.0]))

    def sub(block: list[Node], inner: frozenset[str] = seen, mine: bool = own) -> float:
        nonlocal charged
        g, ch = _pp_self_flow(idx, block, inner, mine)
        charged = charged or ch
        return g

    for i, c in enumerate(nodes):
        k = c.key
        if k in ("else_if", "else") and chain is not None:
            chain.append(sub(children_of(c)))
            has_else = has_else or k == "else"
            continue
        total += close()
        chain, has_else = None, False
        if k is None or k in _PP_NONEXEC_KEYS:
            continue
        if k == "if":
            chain = [sub(children_of(c))]
        elif k == "add_political_power" and not isinstance(c.value, list):
            v = _pp_number(c.value, {})
            if own and v is not None:
                total += v
                charged = charged or v < 0
        elif k == "ROOT" and isinstance(c.value, list):
            total += sub(children_of(c), mine=True)
        elif k in _PP_SAME_SCOPE_KEYS and isinstance(c.value, list):
            total += sub(children_of(c))
        elif k == "random" and isinstance(c.value, list):
            total += max(sub(children_of(c)), 0.0)
        elif k == "random_list" and isinstance(c.value, list):
            arms = [sub(children_of(a)) for a in children_of(c) if isinstance(a.value, list)]
            total += max(arms, default=0.0)
        elif k in _PP_EVENT_KEYS:
            if not own:
                continue
            eid = strip_quotes(c.value) if not isinstance(c.value, list) else first_scalar(children_of(c), "id")
            hit = idx.events.get(eid or "")
            if hit and eid not in seen:
                ev = children_of(hit[1])
                inner = seen | {eid}
                total += sum(sub(children_of(x), inner) for x in ev if x.key == "immediate")
                total += max((sub(children_of(x), inner) for x in ev if x.key == "option"), default=0.0)
        elif not isinstance(c.value, list) and strip_quotes(c.value) == "yes" and k in idx.scripted_effects:
            if k not in seen:
                body = children_of(idx.scripted_effects[k])
                if i and nodes[i - 1].key == "set_temp_variable" and c.op == "=":
                    body = _pp_dispatch_body(idx, nodes[i - 1], body)
                total += sub(body, seen | {k})
        elif isinstance(c.value, list):
            total += sub(children_of(c), mine=False)
    return total + close(), charged


def _v660_pp_refund_items(idx: _V660Index) -> list[str]:
    """Decisions and hub buttons that charge political power and give the taker back more than they charge.

    A decision is listed when complete_effect + remove_effect net more PP than its cost (or, with no
    cost, when those effects charge PP themselves and still net a gain); a scripted GUI click is listed
    when it charges PP somewhere along its effects and still nets a gain. Free grants are not refunds."""
    items: set[str] = set()
    for fp, _cat, d in idx.decisions:
        kids = children_of(d)
        cost = _pp_number(first_scalar(kids, "cost") or "0", _pp_file_consts(idx, fp))
        if cost is None:
            continue
        gain, charged = 0.0, False
        for key in ("complete_effect", "remove_effect"):
            for blk in _v660_block(d, key):
                g, ch = _pp_self_flow(idx, children_of(blk), frozenset())
                gain, charged = gain + g, charged or ch
        if gain > cost and (cost > 0 or charged):
            items.add(f"decision {d.key}")
    for fp in idx._files("common/scripted_guis"):
        for n in walk_nodes(idx.parse(fp)):
            if n.key != "effects" or not isinstance(n.value, list):
                continue
            for b in children_of(n):
                if isinstance(b.value, list):
                    gain, charged = _pp_self_flow(idx, children_of(b), frozenset())
                    if charged and gain > 0:
                        items.add(f"button {b.key}")
    return sorted(items)


# ---------------------------------------------------------------------------
# v6.3.0 placeholder pictures (tools/data/event_picture_map.json)
#
# GFX_report_AUS_Anschluss_Vote is the 1938 plebiscite photo. It is correct in events/DHGE_aus_events.txt and was a
# stand-in everywhere else; event_picture_placeholder counts the stand-ins left, against the v6.6.0 baseline, so the
# count may only go down. Every event picture must also resolve to a registered sprite with its texture on disk.
# ---------------------------------------------------------------------------
V630_PLACEHOLDER_PICTURE = "GFX_report_AUS_Anschluss_Vote"
V630_PLACEHOLDER_HOME = "events/DHGE_aus_events.txt"


def _dxt_length_field_items(mod_dir: Path) -> list[str]:
    """DXT textures whose header gives a wrong byte count (Pillow writes one; tools/dds_header.py corrects it)."""
    out: list[str] = []
    for fp in sorted(mod_dir.rglob("*.dds")):
        with fp.open("rb") as fh:
            if has_wrong_length_field(fh.read(128)):
                out.append(rel_posix(fp, mod_dir))
    return out


def _v630_placeholder_picture_items(mod_dir: Path) -> list[str]:
    """One item per script use of the placeholder outside its home file: '<file>: <event id or block key>'."""
    items: list[str] = []
    for sub, pattern in (("events", "*.txt"), ("common", "*.txt"), ("interface", "*.gui")):
        base = mod_dir / sub
        if not base.is_dir():
            continue
        for fp in sorted(base.rglob(pattern)):
            rel = rel_posix(fp, mod_dir)
            if rel == V630_PLACEHOLDER_HOME:
                continue
            raw = fp.read_text(encoding="utf-8-sig", errors="replace")
            if V630_PLACEHOLDER_PICTURE not in raw:
                continue
            seen: Counter[str] = Counter()
            for top in parse_text(raw):
                label = first_scalar(children_of(top), "id") or top.key or "?"
                for n in walk_nodes([top]):
                    if isinstance(n.value, str) and strip_quotes(n.value) == V630_PLACEHOLDER_PICTURE:
                        seen[label] += 1
                        items.append(f"{rel}: {label}" + (f" ({seen[label]})" if seen[label] > 1 else ""))
    return sorted(items)


def _v630_registered_sprites(roots: list[Path]) -> dict[str, str]:
    """Lower-cased sprite name -> texturefile over interface/**/*.gfx. A later root's file replaces an earlier
    root's file with the same relative path (how a mod file shadows vanilla), so sprites only the replaced file
    defined are not registered."""
    files: dict[str, Path] = {}
    for root in roots:
        iface = root / "interface"
        if iface.is_dir():
            for fp in sorted(iface.rglob("*.gfx")):
                files[rel_posix(fp, root).lower()] = fp
    sprites: dict[str, str] = {}
    for fp in files.values():
        for m in _V660_SPRITE_BLOCK_RE.finditer(fp.read_text(encoding="utf-8", errors="replace")):
            nm = re.search(r'\bname\s*=\s*"([^"]+)"', m.group(1))
            tf = re.search(r'\btexturefile\s*=\s*"([^"]+)"', m.group(1), re.I)
            if nm:
                sprites[nm.group(1).lower()] = tf.group(1).replace("\\", "/") if tf else ""
    return sprites


def check_v650_option_name_scalar(mod_dir: Path) -> list[str]:
    """[option-name-block] An event option takes one plain name. The engine reads name = { text trigger } inside an
    option as an effect, reports "Invalid effect 'text'" and drops the rest of the file's events; title and desc may
    be split that way, options need two options with triggers or a key that points at a defined_text."""
    errors: list[str] = []
    for fp in sorted((mod_dir / "events").rglob("*.txt")):
        rel = rel_posix(fp, mod_dir)
        for ev in parse_file(fp):
            if not isinstance(ev.value, list):
                continue
            for opt in children_of(ev):
                if opt.key != "option" or not isinstance(opt.value, list):
                    continue
                errors.extend(
                    f"[option-name-block] {rel}:{c.line}: {first_scalar(children_of(ev), 'id') or ev.key}: option name must be one key"
                    for c in children_of(opt) if c.key == "name" and isinstance(c.value, list))
    return errors


def check_v650_undrawable_glyphs(mod_dir: Path) -> list[str]:
    """[undrawable-glyph] The game draws U+3007 (the ideographic zero) as "?" although the font files list it, so
    Chinese texts write the zero of a year or a type number as U+96F6."""
    errors: list[str] = []
    for fp in sorted((mod_dir / "localisation").rglob("*.yml")):
        for no, line in enumerate(fp.read_text(encoding="utf-8-sig").splitlines(), 1):
            if "\u3007" in line and not line.lstrip().startswith("#"):
                errors.append(f"[undrawable-glyph] {rel_posix(fp, mod_dir)}:{no}: U+3007 shows as '?' in the game")
    return errors


def check_v630_event_picture_sprites(mod_dir: Path, game_dir: Path | None, dh_dir: Path | None) -> list[str]:
    """[event-picture-sprite] Every event's picture (plain or the picture = { trigger picture } form) in
    events/**/*.txt must name a sprite registered by vanilla, the base package or mod/interface, and that
    sprite's texture must exist. Needs the game install and the base package; without them it checks nothing."""
    if game_dir is None or dh_dir is None or not game_dir.is_dir() or not dh_dir.is_dir():
        return []
    roots = [game_dir, dh_dir, mod_dir]
    sprites = _v630_registered_sprites(roots)
    tex_ok: dict[str, bool] = {}
    errors: list[str] = []
    ev_dir = mod_dir / "events"
    if not ev_dir.is_dir():
        return errors
    for fp in sorted(ev_dir.rglob("*.txt")):
        rel = rel_posix(fp, mod_dir)
        for ev in parse_file(fp):
            if not isinstance(ev.value, list):
                continue
            eid = first_scalar(children_of(ev), "id") or ev.key
            for c in children_of(ev):
                if c.key != "picture":
                    continue
                vals = [c] if isinstance(c.value, str) else [k for k in children_of(c) if k.key == "picture" and isinstance(k.value, str)]
                for v in vals:
                    pic = strip_quotes(str(v.value))
                    tf = sprites.get(pic.lower())
                    if tf is None:
                        errors.append(f"[event-picture-sprite] {rel}:{v.line}: {eid} picture '{pic}' is not a registered sprite")
                        continue
                    if tf and tf not in tex_ok:
                        tex_ok[tf] = any((r / tf).is_file() for r in roots)
                    if tf and not tex_ok[tf]:
                        errors.append(f"[event-picture-sprite] {rel}:{v.line}: {eid} picture '{pic}' texture {tf} is missing")
    return errors


def check_v650_focus_titlebar_styles(mod_dir: Path, dh_dir: Path | None = None) -> list[str]:
    """[focus-titlebar-style] Every focus text_icon must name a style defined in common/national_focus.
    Vanilla styles do not count: the package's replace_path drops vanilla's common/national_focus."""
    dirs = [root / "common" / "national_focus" for root in (dh_dir, mod_dir) if root is not None]
    defined = {
        strip_quotes(first_scalar(children_of(top), "name") or "")
        for d in dirs if d.is_dir()
        for fp in d.glob("*titlebar_styles*.txt")
        for top in parse_file(fp) if top.key == "style"
    }
    errors: list[str] = []
    for fp in sorted(dirs[-1].glob("*.txt")):
        if "text_icon" not in fp.read_text(encoding="utf-8-sig", errors="replace"):
            continue
        for top in parse_file(fp):
            for focus in [top] if top.key in ("shared_focus", "joint_focus") else children_of(top):
                for c in children_of(focus):
                    if c.key == "text_icon" and strip_quotes(str(c.value)) not in defined:
                        fid = first_scalar(children_of(focus), "id") or "?"
                        errors.append(f"[focus-titlebar-style] {rel_posix(fp, mod_dir)}:{c.line}: {fid} uses undefined style '{strip_quotes(str(c.value))}'")
    return errors


# Painted sizes in focus-tree units (one column = 96, one row = 130), measured in game on the 1946 Soviet tree and rounded
# outwards: the continuous-focus box, a focus relative to its grid point (left, top, right, bottom), a cabinet inlay window.
_CONT_BOX_SIZE = (778, 390)
_FOCUS_PAINT = (47, 16, 213, 141)
_INLAY_SIZE = (460, 210)


def check_continuous_focus_box(mod_dir: Path) -> list[str]:
    """[continuous-focus-box] The continuous-focus box is drawn over the tree, so nothing may lie under it: no focus of the
    tree (shared and joint branches and every conditional offset included, hidden branches too) and no inlay window."""

    errors: list[str] = []
    where = ""

    def num(nodes: list[Node], key: str) -> float:
        node = next((n for n in nodes if (n.key or "").lower() == key), None)
        if node is None:
            return 0.0
        try:
            return float(strip_quotes(str(node.value)))
        except ValueError:
            errors.append(f"[continuous-focus-box] {where}:{node.line}: {key} is not a plain number, so the layout cannot be checked")
            return 0.0

    def read_focus(node: Node) -> dict:
        kids = children_of(node)
        return {
            "id": first_scalar(kids, "id") or "?",
            "at": (num(kids, "x"), num(kids, "y")),
            "rp": first_scalar(kids, "relative_position_id"),
            "offsets": [(num(children_of(o), "x"), num(children_of(o), "y")) for o in get_nodes(kids, "offset")],
            "parents": [strip_quotes(str(f.value)) for p in get_nodes(kids, "prerequisite") for f in get_nodes(children_of(p), "focus")],
        }

    shared: dict[str, dict] = {}
    trees: list[tuple[str, Node]] = []
    nf_dir = mod_dir / "common" / "national_focus"
    for fp in sorted(nf_dir.glob("*.txt")) if nf_dir.is_dir() else []:
        where = rel_posix(fp, mod_dir)
        for top in parse_file(fp):
            if top.key in ("shared_focus", "joint_focus") and isinstance(top.value, list):
                f = read_focus(top)
                shared[f["id"]] = f
            elif top.key == "focus_tree":
                trees.append((where, top))
    children: dict[str, list[str]] = {}
    for fid, f in shared.items():
        for parent in f["parents"]:
            children.setdefault(parent, []).append(fid)

    for where, tree in trees:
        kids = children_of(tree)
        tree_id = first_scalar(kids, "id") or "?"
        boxes = get_nodes(kids, "continuous_focus_position")
        if len(boxes) > 1:
            errors.append(f"[continuous-focus-box] {where}:{tree.line}: {tree_id} has {len(boxes)} continuous_focus_position lines, expected 1")
        if not boxes:
            continue
        box_node = boxes[0]
        focuses = {f["id"]: f for f in map(read_focus, get_nodes(kids, "focus"))}
        stack = [strip_quotes(str(n.value)) for n in get_nodes(kids, "shared_focus")]
        while stack:
            fid = stack.pop()
            if fid in shared and fid not in focuses:
                focuses[fid] = shared[fid]
                stack += children.get(fid, [])
        places: dict[str, set[tuple[float, float]]] = {}

        def place(fid: str, seen: frozenset[str] = frozenset()) -> set[tuple[float, float]]:
            if fid in places:
                return places[fid]
            f = focuses.get(fid) or shared.get(fid)
            if f is None or fid in seen:
                return {(0.0, 0.0)}
            shifts = {(0.0, 0.0)}
            for ox, oy in f["offsets"]:
                shifts |= {(x + ox, y + oy) for x, y in shifts}
            base = place(f["rp"], seen | {fid}) if f["rp"] else {(0.0, 0.0)}
            places[fid] = {(bx + f["at"][0] + sx, by + f["at"][1] + sy) for bx, by in base for sx, sy in shifts}
            return places[fid]

        left, top = num(children_of(box_node), "x"), num(children_of(box_node), "y")
        right, bottom = left + _CONT_BOX_SIZE[0], top + _CONT_BOX_SIZE[1]
        covered = {
            fid
            for fid in focuses
            for x, y in place(fid)
            if x * 96 + _FOCUS_PAINT[0] < right and x * 96 + _FOCUS_PAINT[2] > left
            and y * 130 + _FOCUS_PAINT[1] < bottom and y * 130 + _FOCUS_PAINT[3] > top
        }
        for inlay in get_nodes(kids, "inlay_window"):
            for pos in (c for c in children_of(inlay) if c.key in ("position", "override_position")):
                x, y = num(children_of(pos), "x"), num(children_of(pos), "y")
                if x < right and x + _INLAY_SIZE[0] > left and y < bottom and y + _INLAY_SIZE[1] > top:
                    covered.add(first_scalar(children_of(inlay), "id") or "inlay_window")
        if covered:
            errors.append(
                f"[continuous-focus-box] {where}:{box_node.line}: {tree_id}: the box at ({left:g}, {top:g}) covers {', '.join(sorted(covered))}"
            )
    return errors


def _v660_route_items(idx: _V660Index) -> tuple[list[str], list[str]]:
    """(one-click route swaps without mission or preparation, route-prep unlock flags nobody reads)."""
    se = idx.scripted_effects

    def self_keys(nodes: list[Node], depth: int = 0, seen: frozenset[str] = frozenset()) -> set[str]:
        out: set[str] = set()
        for n in nodes:
            k = n.key or ""
            if k == "limit":
                continue
            if k in _V660_ROUTE_KEYS:
                out.add(k)
            elif k in se and depth < 4 and k not in seen:
                out |= self_keys(children_of(se[k]), depth + 1, seen | {k})
            elif isinstance(n.value, list) and not (
                _V660_TAG_RE.match(k) or k in _V660_SCOPE_KEYS or k.startswith(("every_", "random_", "var:", "event_target:"))
            ):
                out |= self_keys(n.value, depth, seen)
        return out

    def event_keys(eid: str) -> set[str]:
        hit = idx.events.get(eid)
        if not hit:
            return set()
        _fp, ev = hit
        imm = self_keys([b for b in _v660_block(ev, "immediate")])
        opts = [self_keys(children_of(o)) for o in _v660_block(ev, "option")]
        forced = set.intersection(*opts) if opts else set()
        return imm | forced

    swaps: list[str] = []
    for fp, cat_key, d in idx.decisions:
        kids = {c.key for c in children_of(d)}
        if "days_mission_timeout" in kids or "days_remove" in kids or _V660_FORMABLE_CAT_RE.search(cat_key):
            continue
        eff = [b for k in _V660_EFFECT_BLOCKS for b in _v660_block(d, k)]
        keys = self_keys(eff)
        for n in walk_nodes(eff):
            eid = _v660_sent_event_id(n)
            if eid and not any(c.key in ("days", "hours") for c in children_of(n)):
                keys |= event_keys(eid)
        if keys:
            swaps.append(f"{d.key}: {', '.join(sorted(keys))}")
    flags: dict[str, str] = {}
    readers: set[str] = set()
    for fp in idx._files("common/decisions"):
        for f in re.findall(r"\bset_country_flag\s*=\s*(DHGE_unlock_[A-Za-z0-9_]+)", idx.text(fp)):
            flags.setdefault(f, fp.name)
    for sub in ("common", "events"):
        d = idx.mod_dir / sub
        for fp in d.rglob("*.txt") if d.is_dir() else []:
            for f in re.findall(r"\bhas_country_flag\s*=\s*(DHGE_unlock_[A-Za-z0-9_]+)", idx.text(fp)):
                if flags.get(f) != fp.name:
                    readers.add(f)
    unread = sorted(f for f in flags if f not in readers)
    return sorted(swaps), unread


def _v660_loc_values(roots: list[Path], lang: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for root in roots:
        d = root / "localisation" / lang
        if not d.is_dir():
            continue
        for fp in sorted(d.rglob("*.yml"), key=lambda p: ("replace" in p.parts, str(p))):
            for line in fp.read_text(encoding="utf-8-sig", errors="replace").splitlines():
                m = LOC_KEY_VAL_RE.match(line)
                if m:
                    out[m.group(1)] = m.group(2)
    return out


class _V660Font:
    """Glyph advances of one bitmap font as l_simp_chinese renders it (core_chinese.gfx override chain)."""

    def __init__(self, roots: list[Path], font: str):
        self.roots = roots
        files = [font]
        gfx = self._find("interface/core_chinese.gfx")
        if gfx is not None:
            for n in walk_nodes(parse_file(gfx)):
                if n.key == "bitmapfont_override" and isinstance(n.value, list) and first_scalar(n.value, "name") == font:
                    ff = [x for x in n.value if x.key == "fontfiles" and isinstance(x.value, list)]
                    if ff:
                        files = [Path(strip_quotes(x.key or "")).name for x in ff[0].value if x.key] or files
        self.adv: list[dict[int, int]] = []
        lh = 0
        for f in files:
            p = self._find(f"gfx/fonts/{f}.fnt")
            if p is None:
                continue
            a: dict[int, int] = {}
            for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
                if line.startswith("common"):
                    m = re.search(r"lineHeight=(\d+)", line)
                    lh = max(lh, int(m.group(1)) if m else 0)
                elif line.startswith("char "):
                    m = re.search(r"\bid=(\d+).*?xadvance=(-?\d+)", line)
                    if m:
                        a[int(m.group(1))] = int(m.group(2))
            self.adv.append(a)
        self.cjk = next((a[0x4E2D] for a in self.adv if 0x4E2D in a), 14)
        # Line pitch: the CJK glyph needs cjk+4 px even when the Latin font declares less (18 px for hoi_16mbs).
        self.pitch = max(lh, self.cjk + 4)

    def _find(self, rel: str) -> Path | None:
        for r in self.roots:
            if (r / rel).is_file():
                return r / rel
        return None

    def char(self, ch: str) -> int:
        o = ord(ch)
        for a in self.adv:
            if o in a:
                return a[o]
        return self.cjk if o >= 0x2E80 else self.cjk // 2

    def width(self, text: str) -> int:
        return sum(self.char(ch) for ch in text)

    def lines(self, text: str, max_w: float) -> int:
        """Greedy wrap: CJK breaks anywhere, Latin words at spaces."""
        n = 0
        for para in text.split("\\n"):
            n += 1
            w = 0
            for word in re.findall(r"[A-Za-z0-9'\-\.,]+ ?|.", para):
                ww = self.width(word)
                if w and w + ww > max_w:
                    n += 1
                    w = 0
                if ww > max_w:
                    n += int(ww // max_w)
                    ww = ww % max_w
                w += ww
        return n


def _v660_plain(text: str, loc: dict[str, str], depth: int = 0) -> str:
    s = text.replace('\\"', '"')
    if depth < 3:
        s = re.sub(r"\$([A-Za-z0-9_.\-]+)(?:\|[^$]*)?\$", lambda m: _v660_plain(loc.get(m.group(1), ""), loc, depth + 1), s)
    s = re.sub(r"§.", "", s)
    s = re.sub(r"£[A-Za-z0-9_\-|]+£?", "■■", s)
    return re.sub(r"\[[^\]]*\]", "XXXX", s)


def _v660_text_width_items(idx: _V660Index, game_dir: Path | None = None, dh_dir: Path | None = None) -> dict[str, list[str]]:
    """Chinese focus and decision names wider than their plates (plan item 2)."""
    font = _V660Font([r for r in (idx.mod_dir, dh_dir, game_dir) if r is not None], "hoi_16mbs")
    loc = _v660_loc_values([r for r in (dh_dir, idx.mod_dir) if r is not None], "simp_chinese")
    over_hard: list[str] = []
    over_soft: list[str] = []
    nf = idx.mod_dir / "common" / "national_focus"
    seen: set[str] = set()
    for fp in sorted(nf.glob("*.txt")) if nf.is_dir() else []:
        for n in walk_nodes(idx.parse(fp)):
            if n.key not in ("focus", "shared_focus") or not isinstance(n.value, list):
                continue
            fid = first_scalar(n.value, "id")
            key = first_scalar(n.value, "text") or fid
            if not fid or fid in seen or key not in loc:
                continue
            seen.add(fid)
            w = max(font.width(p) for p in _v660_plain(loc[key], loc).split("\\n"))
            if w > 2 * V660_FOCUS_NAME_PLATE_PX:
                over_hard.append(fid)
            elif w > V660_FOCUS_NAME_SOFT_PX:
                over_soft.append(fid)
    dec_over: list[str] = []
    for _fp, _cat, d in idx.decisions:
        key = first_scalar(children_of(d), "name") or d.key
        if key in loc and font.width(_v660_plain(loc[key], loc)) > V660_DECISION_NAME_PX:
            dec_over.append(d.key)
    return {
        "gui_text_overflow": _v660_gui_text_overflow_items(idx.mod_dir, game_dir, dh_dir, loc),
        "focus_name_over_294px": sorted(over_hard),
        "focus_name_over_220px": sorted(over_soft),
        "decision_name_over_330px": sorted(set(dec_over)),
    }


def _v660_gui_text_overflow_items(mod_dir: Path, game_dir: Path | None, dh_dir: Path | None, loc: dict[str, str]) -> list[str]:
    """DHGE .gui text boxes with a static loc key whose Chinese text needs more lines than maxHeight holds."""
    fonts: dict[str, _V660Font] = {}
    roots = [r for r in (mod_dir, dh_dir, game_dir) if r is not None]
    out: list[str] = []
    for fp in sorted((mod_dir / "interface").glob("DHGE_*.gui")) if (mod_dir / "interface").is_dir() else []:
        for n in walk_nodes(parse_file(fp)):
            if (n.key or "").lower() not in ("instanttextboxtype", "textboxtype") or not isinstance(n.value, list):
                continue
            kv = {c.key: strip_quotes(str(c.value)) for c in n.value if c.key and isinstance(c.value, str)}
            key, font = kv.get("text", ""), kv.get("font", "")
            try:
                max_w, max_h = float(kv.get("maxWidth", "")), float(kv.get("maxHeight", ""))
            except ValueError:
                continue
            if key not in loc or not font or max_w <= 0:
                continue
            f = fonts.get(font)
            if f is None:
                f = fonts[font] = _V660Font(roots, font)
            need = f.lines(_v660_plain(loc[key], loc), max_w)
            if need > max(1, int(max_h // f.pitch)):
                out.append(f"{fp.name}:{kv.get('name', '?')}: {key} needs {need} lines")
    return sorted(out)


def _v660_style_rows(mod_dir: Path, lang: str) -> list[tuple[str, str]]:
    """(key, text as the player reads it) for every DHGE loc key of one language."""
    d = mod_dir / "localisation" / lang
    rows: list[tuple[str, str]] = []
    for fp in sorted(d.rglob("*.yml")) if d.is_dir() else []:
        if "dhge" not in fp.name.lower():
            continue
        for line in fp.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            m = LOC_KEY_VAL_RE.match(line)
            if m:
                t = re.sub(r"§.|£[A-Za-z0-9_\-|]+£?|\$[^$]*\$", "", m.group(2).replace("\\n", "\n"))
                rows.append((m.group(1), re.sub(r"\[[^\]]*\]", "", t)))
    return rows


def _v660_cn_style_items(mod_dir: Path) -> dict[str, list[str]]:
    """Chinese style debt in DHGE text (plan item 12, plus the v6.7.0 style-guide classes and the English twin),
    per class, with first-screen keys counted apart."""
    cjk = re.compile(r"[一-鿿]")
    classes: dict[str, list[str]] = {
        c: [] for c in ("version", "count", "jargon", "promo", "state_id", "placeholder", "english", "boilerplate",
                        "internal_terms", "guide_count", "fixed_ending", "label_prefix", "intro_slogan")
    }
    first: list[str] = []
    groups: dict[str, list[str]] = {}
    for key, t in _v660_style_rows(mod_dir, "simp_chinese"):
        is_first = key.startswith(_V660_FIRST_SCREEN_PREFIXES)
        nc = len(cjk.findall(t))
        hits = []
        if _V660_STYLE_VERSION_RE.search(t):
            hits.append("version")
        if _V660_STYLE_COUNT_RE.search(t):
            hits.append("count")
        if _V660_STYLE_JARGON_RE.search(t):
            hits.append("jargon")
        if any(w in t for w in _V660_STYLE_PROMO):
            hits.append("promo")
        if _V660_STYLE_STATE_ID_RE.search(t):
            hits.append("state_id")
        if _V660_STYLE_PLACEHOLDER_RE.search(t):
            hits.append("placeholder")
        if nc < 2 and len(re.findall(r"[A-Za-z]", t)) > 40:
            hits.append("english")
        if _V670_STYLE_INTERNAL_RE.search(t):
            hits.append("internal_terms")
        if _V670_STYLE_GUIDE_COUNT_RE.search(t):
            hits.append("guide_count")
        if _V670_STYLE_FIXED_ENDING_RE.search(t):
            hits.append("fixed_ending")
        if key.endswith("_desc") and _V670_STYLE_LABEL_PREFIX_RE.search(t.strip()):
            hits.append("label_prefix")
        if is_first and any(w in t for w in _V670_STYLE_INTRO_SLOGAN):
            hits.append("intro_slogan")
        if nc >= _V660_BOILERPLATE_MIN_CJK:
            groups.setdefault(t.strip(), []).append(key)
        for h in hits:
            classes[h].append(key)
            if is_first:
                first.append(f"{h}:{key}")
    for keys in groups.values():
        if len(keys) >= _V660_BOILERPLATE_MIN_KEYS:
            classes["boilerplate"] += keys
            first += [f"boilerplate:{k}" for k in keys if k.startswith(_V660_FIRST_SCREEN_PREFIXES)]
    en_banned: list[str] = []
    for key, t in _v660_style_rows(mod_dir, "english"):
        if _V670_STYLE_EN_RE.search(t):
            en_banned.append(key)
            if key.startswith(_V660_FIRST_SCREEN_PREFIXES):
                first.append(f"en_banned:{key}")
    out = {f"cn_style_{c}": sorted(set(v)) for c, v in classes.items()}
    out["en_style_banned"] = sorted(set(en_banned))
    out["cn_style_first_screen"] = sorted(set(first))
    return out


def _v660_stable(msg: str) -> str:
    """Drop the line number so a baseline item survives unrelated edits above it."""
    return re.sub(r"^(\[[^\]]+\] [^:]+):\d+:", r"\1:", msg)


def v660_debt_items(mod_dir: Path, game_dir: Path | None = None, dh_dir: Path | None = None, idx: _V660Index | None = None) -> dict[str, list[str]]:
    """Every baseline-counted v6.6.0 class, as sorted item lists (count = len)."""
    idx = idx or _V660Index(mod_dir)
    game_dir = game_dir if game_dir is not None and game_dir.is_dir() else None
    dh_dir = dh_dir if dh_dir is not None and dh_dir.is_dir() else None
    out: dict[str, list[str]] = {}
    out["startup_leak"] = sorted(_v660_stable(m) for m in check_v660_startup_leak(idx))
    out["ai_player_timing"] = sorted(_v660_stable(m) for m in check_v660_timing_parity(idx))
    out["dead_requirements"] = _v660_dead_requirement_items(idx)
    swaps, unread = _v660_route_items(idx)
    out["route_swap_without_mission"] = swaps
    out["route_unlock_flag_unread"] = unread
    out["pp_refund_exceeds_cost"] = _v660_pp_refund_items(idx)
    out["event_picture_placeholder"] = _v630_placeholder_picture_items(mod_dir)
    out["dxt_length_field"] = _dxt_length_field_items(mod_dir)
    out.update(v660_panel_budget_items(idx))
    out.update(_v660_text_width_items(idx, game_dir, dh_dir))
    out.update(_v660_cn_style_items(mod_dir))
    if "sgui" not in idx._cache:
        idx._cache["sgui"] = check_v660_sgui_consistency(mod_dir, game_dir, dh_dir)
    out.update(idx._cache["sgui"][1])  # type: ignore[index]
    return out


def _v660_compare_baseline(items: dict[str, list[str]], baseline: dict) -> list[str]:
    errors: list[str] = []
    base = baseline.get("metrics", {})
    for name, cur in sorted(items.items()):
        rec = base.get(name)
        if rec is None:
            errors.append(f"[v660-baseline] {name}: no baseline recorded in {V660_BASELINE_REL} (run --write-v660-baseline)")
            continue
        if len(cur) > int(rec.get("count", 0)):
            new = [x for x in cur if x not in set(rec.get("items", []))]
            errors.append(
                f"[v660-baseline] {name}: {len(cur)} > baseline {rec.get('count', 0)}; new: {'; '.join(new[:8])}"
                + (f" (+{len(new) - 8} more)" if len(new) > 8 else "")
            )
    return errors


def write_v660_baseline(path: Path, items: dict[str, list[str]]) -> None:
    doc = {
        "_doc": "v6.6.0 quality debt counted by tools/check_mod.py; a count may only go down. "
        "Regenerate with: python -X utf8 tools/check_mod.py --write-v660-baseline",
        "metrics": {k: {"count": len(v), "items": v} for k, v in sorted(items.items())},
    }
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def check_v660_quality(mod_dir: Path, game_dir: Path | None = None, dh_dir: Path | None = None, baseline_path: Path | None = None) -> list[str]:
    """Hard v6.6.0 guards (event targets, decision panel, deputy tokens, scripted GUI consistency) plus the
    baseline comparison for the classes that still carry debt (startup leak, AI/player timing, dead requirements,
    route swaps, panel budget, text width, Chinese style, vanilla .gui overrides)."""
    idx = _V660Index(mod_dir)
    game_dir = game_dir if game_dir is not None and game_dir.is_dir() else None
    dh_dir = dh_dir if dh_dir is not None and dh_dir.is_dir() else None
    errors: list[str] = []
    errors += check_v660_event_target(idx)
    errors += check_v660_decision_panel(idx)
    errors += check_v660_deputy_tokens(mod_dir)
    idx._cache["sgui"] = check_v660_sgui_consistency(mod_dir, game_dir, dh_dir)
    errors += idx._cache["sgui"][0]  # type: ignore[index]
    if baseline_path is None:
        baseline_path = mod_dir.parent / V660_BASELINE_REL
    if baseline_path.is_file():
        errors += _v660_compare_baseline(v660_debt_items(mod_dir, game_dir, dh_dir, idx), json.loads(baseline_path.read_text(encoding="utf-8")))
    elif mod_dir.resolve() == (PROJECT_ROOT / "mod").resolve():
        errors.append(f"[v660-baseline] {V660_BASELINE_REL} is missing (run --write-v660-baseline)")
    return errors


_SUBSTANTIVE_REWARD_KEYS = frozenset(
    {
        "country_event",
        "news_event",
        "state_event",
        "unit_leader_event",
        "add_ideas",
        "add_timed_idea",
        "swap_ideas",
        "remove_ideas",
        "add_dynamic_modifier",
        "remove_dynamic_modifier",
        "add_power_balance_value",
        "set_power_balance",
        "remove_power_balance",
        "declare_war_on",
        "create_wargoal",
        "activate_mission",
        "unlock_decision_tooltip",
        "unlock_decision_category_tooltip",
        "set_country_flag",
        "set_global_flag",
        "clr_country_flag",
        "clr_global_flag",
        "set_variable",
        "add_to_variable",
        "subtract_from_variable",
        "add_research_slot",
        "puppet",
        "annex_country",
        "transfer_state",
        "add_state_core",
        "create_faction",
        "add_to_faction",
        "diplomatic_relation",
        "add_opinion_modifier",
        "create_unit",
        "load_oob",
        "add_equipment_to_stockpile",
        "create_equipment_variant",
        "start_border_war",
        "start_civil_war",
        "set_politics",
        "retire_character",
        "recruit_character",
        "promote_character",
        "add_corps_commander_role",
        "add_field_marshal_role",
        "add_advisor_role",
        "add_scientist_role",
        "add_country_leader_role",
        "custom_effect_tooltip",
        "effect_tooltip",
        "give_guarantee",
        "give_military_access",
        "send_equipment",
        "set_autonomy",
        "release_puppet",
        "release",
        "white_peace",
        "mark_focus_tree_layout_dirty",
    }
)


def _reward_has_substantive_effect(nodes: list[Node]) -> bool:
    """Return True if a focus reward AST subtree contains any real narrative/systemic/gameplay effect."""
    for rc in nodes:
        k = (rc.key or "").strip()
        if k in _SUBSTANTIVE_REWARD_KEYS:
            return True
        if (k.endswith("_effect") or k.startswith("DHGE_")) and not isinstance(rc.value, list):
            return True
        if isinstance(rc.value, list) and _reward_has_substantive_effect(children_of(rc)):
            return True
    return False


def check_focus_density_budget_guard(mod_dir: Path) -> list[str]:
    """[focus-density-budget-guard] Reject empty rewards everywhere (incl. joint_focus), enforce strict AST pureNum <= 0.15 on v5.0+/new trees, and enforce monotonic legacy freeze."""
    nf_dir = mod_dir / "common" / "national_focus"
    if not nf_dir.is_dir():
        return []
    freeze_fp = mod_dir.parent / "baseline" / "focus_density_freeze.json"
    frozen_map: dict[str, dict] = {}
    if freeze_fp.is_file():
        try:
            fdata = json.loads(freeze_fp.read_text(encoding="utf-8"))
            if isinstance(fdata, dict) and isinstance(fdata.get("files"), dict):
                frozen_map = fdata["files"]
        except Exception:
            frozen_map = {}

    errors: list[str] = []
    for fp in sorted(nf_dir.glob("*.txt")):
        if fp.name == "DHGE_titlebar_styles.txt":
            continue
        rel = rel_posix(fp, mod_dir)
        is_legacy_frozen = fp.name in frozen_map
        is_new_strict = not is_legacy_frozen
        nodes = parse_file(fp)
        tree_focuses: list[Node] = []
        for top in nodes:
            if top.key == "focus_tree":
                tree_focuses.extend(ch for ch in children_of(top) if ch.key == "focus")
            elif top.key in ("shared_focus", "joint_focus"):
                tree_focuses.append(top)
        _narr_keys = frozenset({
            "country_event", "news_event", "add_ideas", "add_timed_idea", "swap_ideas",
            "add_dynamic_modifier", "add_power_balance_value", "set_power_balance",
            "unlock_decision_tooltip", "activate_mission", "custom_effect_tooltip",
            "add_country_leader_trait", "create_wargoal", "declare_war_on", "annex_country", "puppet",
        })
        stat_only_count = 0
        narrative_count = 0
        cost60_count = 0
        max_open_y = 0
        for fn in tree_focuses:
            fid = "?"
            cost_val: float | None = None
            y_val: int | None = None
            has_rel_pos = False
            reward_blocks: list[Node] = []
            for fc in children_of(fn):
                if fc.key == "id":
                    fid = strip_quotes(str(fc.value or ""))
                elif fc.key == "cost":
                    try:
                        cost_val = float(str(fc.value))
                    except (TypeError, ValueError):
                        pass
                elif fc.key == "y":
                    try:
                        y_val = int(float(str(fc.value)))
                    except (TypeError, ValueError):
                        pass
                elif fc.key == "relative_position_id":
                    has_rel_pos = True
                elif fc.key in ("completion_reward", "completion_reward_joint_originator", "completion_reward_joint_member"):
                    reward_blocks.append(fc)
                    r_children = children_of(fc)
                    if isinstance(fc.value, list) and len(r_children) == 0:
                        errors.append(
                            f"[focus-density-budget-guard] {rel}:{fn.line}: focus '{fid}' has empty {fc.key}"
                        )
            non_empty_rewards = [children_of(rb) for rb in reward_blocks if children_of(rb)]
            if non_empty_rewards and not any(_reward_has_substantive_effect(rc) for rc in non_empty_rewards):
                stat_only_count += 1
            if is_new_strict:
                has_narr = False
                for rb in reward_blocks:
                    for sub in walk_nodes(children_of(rb)):
                        if sub.key in _narr_keys:
                            has_narr = True
                            break
                    if has_narr:
                        break
                if has_narr:
                    narrative_count += 1
                if cost_val is not None and cost_val >= 60.0:
                    cost60_count += 1
                if not has_rel_pos and y_val is not None:
                    max_open_y = max(max_open_y, y_val)
        total = len(tree_focuses)
        if total >= 5:
            if is_legacy_frozen:
                max_allowed = int(frozen_map[fp.name].get("max_stat_only", total))
                if stat_only_count > max_allowed:
                    errors.append(
                        f"[focus-density-budget-guard] {rel}: legacy frozen stat_only count regressed {stat_only_count}/{total} > frozen ceiling {max_allowed}"
                    )
            else:
                # Gate 4a: anti-hollowness, pacing & calibrated open_y_max <= 36
                if (stat_only_count / total) > 0.15:
                    errors.append(
                        f"[focus-density-budget-guard] {rel}: stat_only ratio {stat_only_count}/{total} ({stat_only_count / total:.1%}) exceeds 0.15 (target <= 0.10)"
                    )
                if (cost60_count / total) > 0.05:
                    errors.append(
                        f"[focus-density-budget-guard] {rel}: cost>=60 ratio {cost60_count}/{total} exceeds 0.05"
                    )
                if max_open_y > 36:
                    errors.append(
                        f"[focus-density-budget-guard] {rel}: root open y_max={max_open_y} exceeds 36"
                    )
                # Gate 4b: narrative & systemic depth floor (>= 15%) when freeze manifest is present (v6.0.0: 0 frozen files, 100% enforced on real mod/)
                if freeze_fp.is_file() and (narrative_count / total) < 0.15:
                    errors.append(
                        f"[focus-density-budget-guard] {rel}: Gate 4b narrative ratio {narrative_count}/{total} ({narrative_count / total:.1%}) below 15% floor"
                    )
    return errors


def check_ai_equipment_slots(mod_dir: Path) -> list[str]:
    """[ai-equipment-slots] Validate common/ai_equipment ship/tank/plane variant modules against equipment module_slots inheritance."""
    ai_eq_dir = mod_dir / "common" / "ai_equipment"
    eq_dir = mod_dir / "common" / "units" / "equipment"
    mod_files_dir = eq_dir / "modules"
    if not ai_eq_dir.is_dir() or not mod_files_dir.is_dir():
        return []
    module_txts = sorted(mod_files_dir.glob("*.txt"))
    if not module_txts:
        return []
    hull_defs: dict[str, tuple[str | None, dict[str, tuple[str, set[str] | str]], bool]] = {}
    for p in sorted(eq_dir.glob("*.txt")):
        for top in parse_file(p):
            if top.key != "equipments":
                continue
            for eq in children_of(top):
                if not eq.key or not isinstance(eq.value, list):
                    continue
                parent: str | None = None
                slots: dict[str, tuple[str, set[str] | str]] = {}
                inherit_all = False
                for ch in children_of(eq):
                    if ch.key in ("archetype", "parent") and ch.value is not None:
                        if ch.key == "parent" or parent is None:
                            parent = strip_quotes(str(ch.value))
                    elif ch.key == "module_slots" and isinstance(ch.value, str):
                        sv = strip_quotes(ch.value)
                        if sv == "inherit":
                            inherit_all = True
                    elif ch.key == "module_slots" and isinstance(ch.value, list):
                        inherit_all = True
                        for sn in children_of(ch):
                            if not sn.key:
                                continue
                            if isinstance(sn.value, str):
                                slots[sn.key] = ("REF", strip_quotes(sn.value))
                            elif isinstance(sn.value, list):
                                cats: set[str] = set()
                                for sc in children_of(sn):
                                    if sc.key == "allowed_module_categories" and isinstance(sc.value, list):
                                        for cc in children_of(sc):
                                            tok = cc.key or (str(cc.value) if isinstance(cc.value, str) else "")
                                            if tok:
                                                cats.add(strip_quotes(tok))
                                slots[sn.key] = ("CATS", cats)
                hull_defs[eq.key] = (parent, slots, inherit_all)

    slot_cache: dict[str, dict[str, set[str]]] = {}

    def _resolve_slots(eq_name: str, seen: set[str] | None = None) -> dict[str, set[str]]:
        if eq_name in slot_cache:
            return slot_cache[eq_name]
        if eq_name not in hull_defs:
            return {}
        if seen is None:
            seen = set()
        if eq_name in seen:
            return {}
        seen.add(eq_name)
        parent, own, inherit_all = hull_defs[eq_name]
        res: dict[str, set[str]] = {k: set(v) for k, v in _resolve_slots(parent, seen).items()} if (parent and inherit_all) else {}
        for sk, (kind, val) in own.items():
            if kind == "CATS" and isinstance(val, set):
                res[sk] = set(val)
            elif val == "inherit":
                pass
            elif val == "none":
                res.pop(sk, None)
            elif isinstance(val, str) and val in res:
                res[sk] = set(res[val])
        slot_cache[eq_name] = res
        return res

    mod_cat: dict[str, str] = {}
    for sm_fp in module_txts:
        for top in parse_file(sm_fp):
            if top.key == "equipment_modules":
                for mn in children_of(top):
                    if mn.key and mn.key != "limit" and isinstance(mn.value, list):
                        for mc in children_of(mn):
                            if mc.key == "category" and mc.value is not None:
                                mod_cat[mn.key] = strip_quotes(str(mc.value))

    errors: list[str] = []
    for p in sorted(ai_eq_dir.glob("*.txt")):
        rel = rel_posix(p, mod_dir)
        for top in parse_file(p):
            if not isinstance(top.value, list):
                continue
            for grp in children_of(top):
                if not isinstance(grp.value, list):
                    continue
                for gc in children_of(grp):
                    if gc.key == "target_variant" and isinstance(gc.value, list):
                        eq_type: str | None = None
                        mods: dict[str, list[str]] = {}
                        for tc in children_of(gc):
                            if tc.key == "type" and tc.value is not None:
                                eq_type = strip_quotes(str(tc.value))
                            elif tc.key == "modules" and isinstance(tc.value, list):
                                for mc in children_of(tc):
                                    if not mc.key:
                                        continue
                                    if isinstance(mc.value, str):
                                        mods[mc.key] = [strip_quotes(mc.value)]
                                    elif isinstance(mc.value, list):
                                        vals: list[str] = []
                                        for sub in children_of(mc):
                                            if sub.key == "any_of" and isinstance(sub.value, list):
                                                for item in children_of(sub):
                                                    tok = item.key or (str(item.value) if isinstance(item.value, str) else "")
                                                    if tok:
                                                        st = strip_quotes(tok)
                                                        if st == "empty":
                                                            errors.append(
                                                                f"[ai-equipment-slots] {rel}: {grp.key} ({eq_type}) slot '{mc.key}' uses forbidden 'empty' inside any_of"
                                                            )
                                                        vals.append(st)
                                        if vals:
                                            mods[mc.key] = vals
                        if eq_type and eq_type in hull_defs:
                            rslots = _resolve_slots(eq_type)
                            for sk, mv_list in mods.items():
                                for mv in mv_list:
                                    if mv in ("empty", "none"):
                                        continue
                                    if sk not in rslots:
                                        errors.append(
                                            f"[ai-equipment-slots] {rel}: {grp.key} ({eq_type}) slot '{sk}' does not exist"
                                        )
                                    else:
                                        allowed = rslots[sk]
                                        cat = mod_cat.get(mv, mv)
                                        if allowed and mv not in allowed and cat not in allowed:
                                            errors.append(
                                                f"[ai-equipment-slots] {rel}: {grp.key} ({eq_type}) slot '{sk}' module '{mv}' category '{cat}' not in {sorted(allowed)}"
                                            )
    return errors


def check_defines_duplicates(mod_dir: Path) -> list[str]:
    """[defines-duplicates] Detect duplicate NDefines keys (same-file or cross-DHGE) and numeric sign flips vs 01_DH.lua."""
    def_dir = mod_dir / "common" / "defines"
    if not def_dir.is_dir():
        return []
    errors: list[str] = []
    base_defs: dict[str, str] = {}
    dhge_defs: dict[str, list[tuple[str, int, str]]] = {}
    for p in sorted(def_dir.glob("*.lua")):
        rel = rel_posix(p, mod_dir)
        seen: set[str] = set()
        for lineno, ln in enumerate(p.read_text(encoding="utf-8-sig", errors="replace").splitlines(), 1):
            code = ln.split("--", 1)[0]
            m = re.match(r"^\s*(NDefines(?:_[A-Za-z0-9]+)?\.[A-Za-z0-9_.]+)\s*=\s*([^\s,;}]+)", code)
            if not m:
                continue
            k, v = m.group(1), m.group(2)
            if k in seen:
                errors.append(f"[defines-duplicates] {rel}:{lineno}: duplicate NDefines key '{k}' in same file")
            seen.add(k)
            if p.name.lower() == "01_dh.lua":
                base_defs[k] = v
            else:
                dhge_defs.setdefault(k, []).append((rel, lineno, v))
    for k, occs in sorted(dhge_defs.items()):
        files_distinct = {o[0] for o in occs}
        if len(files_distinct) > 1:
            locs = ", ".join(f"{r}:{ln}" for r, ln, _ in occs)
            errors.append(f"[defines-duplicates] cross-file duplicate NDefines key '{k}' in {locs}")
        if k in base_defs:
            try:
                bv = float(base_defs[k])
                nv = float(occs[-1][2])
                if bv != 0 and nv != 0 and (bv < 0) != (nv < 0):
                    errors.append(
                        f"[defines-duplicates] {occs[-1][0]}:{occs[-1][1]}: sign flip vs 01_DH.lua for '{k}' ({bv} -> {nv})"
                    )
            except ValueError:
                pass
    return errors


def check_ai_strategy_min_factories_sum(mod_dir: Path, threshold: int = 50) -> list[str]:
    """[ai-strategy-min-factories] Reject per-archetype equipment_production_min_factories_archetype sums exceeding threshold."""
    ais_dir = mod_dir / "common" / "ai_strategy"
    if not ais_dir.is_dir():
        return []
    errors: list[str] = []
    for fp in sorted(ais_dir.glob("*.txt")):
        rel = rel_posix(fp, mod_dir)
        for top in parse_file(fp):
            if not isinstance(top.value, list):
                continue
            by_arch: dict[str, int] = {}
            for ch in children_of(top):
                if ch.key == "ai_strategy":
                    tc = {c.key: c.value for c in children_of(ch)}
                    if strip_quotes(str(tc.get("type", ""))) == "equipment_production_min_factories_archetype":
                        arch = strip_quotes(str(tc.get("id", "")))
                        try:
                            val = int(float(str(tc.get("value", 0))))
                            by_arch[arch] = by_arch.get(arch, 0) + val
                        except (TypeError, ValueError):
                            pass
            for arch, tot in sorted(by_arch.items()):
                if tot > threshold:
                    errors.append(
                        f"[ai-strategy-min-factories] {rel}: strategy '{top.key}' sums {tot} > {threshold} for '{arch}'"
                    )
    return errors


def check_error_log_regression(error_log_path: Path) -> dict:
    """Classify runtime error.log lines into external_env / engine_cmd_drop / engine_ai_invalid / mod_script_error."""
    counts = {
        "external_env": 0,
        "engine_cmd_drop": 0,
        "engine_ai_invalid": 0,
        "mod_script_error": 0,
        "other_engine": 0,
    }
    mod_errors: list[str] = []
    if not error_log_path.is_file():
        return {"present": False, "total_lines": 0, "counts": counts, "mod_script_errors": mod_errors, "ok": True}

    ext_re = re.compile(
        r"steam|dlc|checksum|shader|audio|workshop|graphics|driver|discord|launcher|telemetry|pdx_|paradox account",
        re.I,
    )
    mod_re = re.compile(
        r"\bDHGE_|events/|common/|interface/|history/|localisation/|Invalid scope|Unknown effect|"
        r"Unknown trigger|Unexpected token|Malformed token|Invalid focus|Duplicate ID|Missing localization|"
        r"non-existing|does not exist in|failed to find texture",
        re.I,
    )
    dh_base_ignore_re = re.compile(
        r"_Diplomatic_action_scripted_gui\.txt.*context_type|context_type.*_Diplomatic_action_scripted_gui\.txt",
        re.I,
    )
    total = 0
    for raw_line in error_log_path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        total += 1
        cur = line
        while True:
            pm = re.match(r"^\[\d{2}:\d{2}:\d{2}\]\[[^\]]+\]:\s*(.*)$", cur)
            if not pm:
                break
            cur = pm.group(1)
        if "AI tried to post an invalid command:" in cur:
            counts["engine_ai_invalid"] += 1
        elif "Dropped command:" in cur or ("rejected" in cur.lower() and "command" in cur.lower()):
            counts["engine_cmd_drop"] += 1
        elif ext_re.search(cur):
            counts["external_env"] += 1
        elif dh_base_ignore_re.search(cur):
            counts["other_engine"] += 1
        elif mod_re.search(cur):
            counts["mod_script_error"] += 1
            if len(mod_errors) < 50:
                mod_errors.append(cur)
        else:
            counts["other_engine"] += 1
    return {
        "present": True,
        "total_lines": total,
        "counts": counts,
        "mod_script_errors": mod_errors,
        "ok": counts["mod_script_error"] == 0,
    }


def check_mtth_and_on_actions_perf(mod_dir: Path) -> list[str]:
    """[mtth-on-actions-perf] Forbid mean_time_to_happen in mod/events/ and non-whitelisted on_daily* hooks."""
    errors: list[str] = []
    ev_dir = mod_dir / "events"
    if ev_dir.is_dir():
        for fp in sorted(ev_dir.glob("*.txt")):
            nc = re.sub(r"#[^\n]*", "", fp.read_text(encoding="utf-8-sig", errors="replace"))
            if re.search(r"\bmean_time_to_happen\b", nc):
                rel = rel_posix(fp, mod_dir)
                errors.append(f"[mtth-on-actions-perf] {rel}: forbidden mean_time_to_happen in mod/events/")
    oa_dir = mod_dir / "common" / "on_actions"
    if oa_dir.is_dir():
        for fp in sorted(oa_dir.glob("*.txt")):
            rel = rel_posix(fp, mod_dir)
            nc = re.sub(r"#[^\n]*", "", fp.read_text(encoding="utf-8-sig", errors="replace"))
            if rel.lower() != "common/on_actions/dh_on_daily.txt" and re.search(
                r"\bon_daily(?:_[A-Za-z0-9]{3})?\s*=\s*\{", nc
            ):
                errors.append(f"[mtth-on-actions-perf] {rel}: forbidden on_daily* hook outside DH_on_daily.txt")
            if rel.lower() == "common/on_actions/dh_on_monthly.txt" and "United_Nations_Decolonization" in nc:
                if "DHGE_un_decol_month_lock" not in nc:
                    errors.append(
                        f"[mtth-on-actions-perf] {rel}: missing DHGE_un_decol_month_lock global singleton guard"
                    )
    return errors


def check_encoding_and_dds_headers(mod_dir: Path) -> list[str]:
    """[encoding-dds-guard] Enforce BOM rules (.txt no BOM, .yml with BOM) and valid non-NPOT-mip DDS headers."""
    errors: list[str] = []
    for fp in sorted(mod_dir.rglob("*")):
        if not fp.is_file():
            continue
        suf = fp.suffix.lower()
        rel = rel_posix(fp, mod_dir)
        if suf == ".txt":
            with fp.open("rb") as fh:
                if fh.read(3) == b"\xef\xbb\xbf":
                    errors.append(f"[encoding-dds-guard] {rel}: .txt file must NOT have UTF-8 BOM")
        elif suf == ".yml" and rel.lower().startswith("localisation/"):
            with fp.open("rb") as fh:
                if fh.read(3) != b"\xef\xbb\xbf":
                    errors.append(f"[encoding-dds-guard] {rel}: .yml file must have UTF-8 BOM")
        elif suf == ".dds":
            with fp.open("rb") as fh:
                hdr = fh.read(128)
            if len(hdr) < 128 or hdr[:4] != b"DDS ":
                errors.append(f"[encoding-dds-guard] {rel}: invalid/fake DDS header")
                continue
            ht, wt = struct.unpack_from("<II", hdr, 12)
            mips = struct.unpack_from("<I", hdr, 28)[0]
            is_pot = wt > 0 and (wt & (wt - 1)) == 0 and ht > 0 and (ht & (ht - 1)) == 0
            if mips > 1 and not is_pot and rel.lower() not in _NPOT_MIP_ALLOWED_DDS:
                errors.append(
                    f"[encoding-dds-guard] {rel}: NPOT DDS ({wt}x{ht}) with mipMapCount={mips} (>1) corrupts UI"
                )
    return errors


def check_sgui_hygiene_guard(mod_dir: Path) -> list[str]:
    """[sgui-hygiene-guard] Require dirty + ai_enabled={always=no} and forbid meta_*/update_daily=yes in DHGE_*.txt SGUIs."""
    sgui_dir = mod_dir / "common" / "scripted_guis"
    if not sgui_dir.is_dir():
        return []
    errors: list[str] = []
    for fp in sorted(sgui_dir.glob("DHGE_*.txt")):
        rel = rel_posix(fp, mod_dir)
        nc = re.sub(r"#[^\n]*", "", fp.read_text(encoding="utf-8-sig", errors="replace"))
        if "meta_effect" in nc or "meta_trigger" in nc:
            errors.append(f"[sgui-hygiene-guard] {rel}: forbidden meta_effect/meta_trigger in SGUI")
        if re.search(r"\bupdate_daily\s*=\s*yes\b", nc):
            errors.append(f"[sgui-hygiene-guard] {rel}: forbidden update_daily = yes in SGUI")
        for top in parse_text(nc):
            if top.key == "scripted_gui":
                for ch in children_of(top):
                    if not isinstance(ch.value, list):
                        continue
                    c_map = {c.key: c for c in children_of(ch)}
                    if "dirty" not in c_map:
                        errors.append(f"[sgui-hygiene-guard] {rel}: SGUI '{ch.key}' missing 'dirty = <var>'")
                    if "ai_enabled" not in c_map:
                        errors.append(f"[sgui-hygiene-guard] {rel}: SGUI '{ch.key}' missing 'ai_enabled'")
                    else:
                        ai_ch = children_of(c_map["ai_enabled"])
                        if not (
                            len(ai_ch) == 1
                            and ai_ch[0].key == "always"
                            and strip_quotes(str(ai_ch[0].value or "")) == "no"
                        ):
                            errors.append(
                                f"[sgui-hygiene-guard] {rel}: SGUI '{ch.key}' ai_enabled must be {{ always = no }}"
                            )
    return errors


# Mod .gui files that replace a vanilla file of the same path. Frozen at v6.8.0: the list may only shrink. A new
# vanilla-named .gui is how v4.6.0 crashed (an old copy lacked a window the engine needed), so new GUI goes into
# new DHGE_*.gui files.
V680_GUI_SHADOW_ALLOW = frozenset(
    {
        "interface/achievements.gui",
        "interface/airselectionview.gui",
        "interface/airwingdetails.gui",
        "interface/airwingreorganization.gui",
        "interface/alerts.gui",
        "interface/career_profile/awards_view.gui",
        "interface/career_profile/career_profile_view.gui",
        "interface/career_profile/playthrough_overview_window.gui",
        "interface/combatlogview.gui",
        "interface/command_character_view.gui",
        "interface/core.gui",
        "interface/countryconstructionsview.gui",
        "interface/countrydecisionview.gui",
        "interface/countrydeploymentview.gui",
        "interface/countrydiplomacyview.gui",
        "interface/countrydoctrinetreeview.gui",
        "interface/countryintelledger.gui",
        "interface/countryintelligenceagencyview.gui",
        "interface/countrylogisticsview.gui",
        "interface/countryoccupationview.gui",
        "interface/countryofficercorpview.gui",
        "interface/countrypoliticsview.gui",
        "interface/countryproductionlineview.gui",
        "interface/countrystateview.gui",
        "interface/countrytechnologyview.gui",
        "interface/countrytechtreeview.gui",
        "interface/countrytradeview.gui",
        "interface/divisiondesignerview.gui",
        "interface/doctrines/doctrines_view.gui",
        "interface/equipmentoverview.gui",
        "interface/equipmentupgradedesignerwindow.gui",
        "interface/eventwindow.gui",
        "interface/factions/countryfactionview.gui",
        "interface/factions/faction_customization.gui",
        "interface/factions/faction_ping_window.gui",
        "interface/factions/faction_popup.gui",
        "interface/factions/faction_research.gui",
        "interface/factions/new_faction_window.gui",
        "interface/factions/topbarfactionbutton.gui",
        "interface/frontendgamesetupview.gui",
        "interface/frontendmainview.gui",
        "interface/garrisonlogview.gui",
        "interface/ingamemenu.gui",
        "interface/landcombat.gui",
        "interface/load_screen.gui",
        "interface/mapicons.gui",
        "interface/music_station_base.gui",
        "interface/music_station_classic.gui",
        "interface/musicplayer.gui",
        "interface/nationalfocusview.gui",
        "interface/navalcombatresultswindow.gui",
        "interface/notifications/legacy_message_popup_window.gui",
        "interface/notifications/notification.gui",
        "interface/nudge.gui",
        "interface/popupwindow.gui",
        "interface/railway_gun.gui",
        "interface/settings.gui",
        "interface/special_projects/facility_roster.gui",
        "interface/strategicairview.gui",
        "interface/theatreselector.gui",
        "interface/topbar.gui",
        "interface/unitview.gui",
    }
)

_V680_GUI_TOK = re.compile(r'#[^\n]*|"[^"\n]*"|([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(\{|"[^"\n]*"|[^\s{}"#]+)|\{|\}')
_V680_SGUI_WIN_RE = re.compile(r'\b(parent_window_name|window_name)\s*=\s*"?([A-Za-z0-9_\.\-]+)"?')
_V680_GFX_NAME_RE = re.compile(r'\bname\s*=\s*"?([A-Za-z0-9_\.\-@]+)"?', re.I)


def _v680_gui_scan(text: str) -> tuple[set[str], list[tuple[int, str]]]:
    """Window names (containerWindowType/windowType) and sprite references (spriteType/quadTextureSprite values,
    with line numbers) of one .gui text. Comments and free-standing strings are skipped."""
    wins: set[str] = set()
    sprites: list[tuple[int, str]] = []
    stack: list[str] = []
    for m in _V680_GUI_TOK.finditer(text):
        s = m.group(0)
        if s[0] in "#\"":
            continue
        key = m.group(1)
        if key is not None:
            val = m.group(2)
            if val == "{":
                stack.append(key.lower())
                continue
            kl, v = key.lower(), strip_quotes(val)
            if kl == "name" and stack and stack[-1] in ("containerwindowtype", "windowtype"):
                wins.add(v)
            elif kl in ("spritetype", "quadtexturesprite") and v and "[" not in v:
                sprites.append((text.count("\n", 0, m.start()) + 1, v))
        elif s == "{":
            stack.append("")
        elif stack:
            stack.pop()
    return wins, sprites


def check_v680_gui_integrity(mod_dir: Path, game_dir: Path | None = None, dh_dir: Path | None = None) -> list[str]:
    """[v680-gui-integrity] Every scripted GUI window_name and parent_window_name names a window defined in some
    .gui (vanilla, DH or mod, mod files replacing same-path base files); every sprite a DHGE .gui uses is defined in
    some .gfx; no new mod .gui replaces a vanilla .gui (only V680_GUI_SHADOW_ALLOW), and no DHGE-named interface
    file shares a path with a vanilla interface file."""
    game_dir = game_dir if game_dir is not None and game_dir.is_dir() else None
    dh_dir = dh_dir if dh_dir is not None and dh_dir.is_dir() else None
    errors: list[str] = []
    layered: dict[str, Path] = {}
    gfx_files: list[Path] = []
    for root in [r for r in (game_dir, dh_dir) if r is not None] + [mod_dir]:
        iface = root / "interface"
        if not iface.is_dir():
            continue
        # A standalone base under dh_dir also carries an older copy of the DHGE overlay; only mod/ counts for those.
        own = root == mod_dir
        for fp in iface.rglob("*.gui"):
            if own or not fp.name.lower().startswith("dhge"):
                layered[fp.relative_to(root).as_posix().lower()] = fp
        gfx_files.extend(fp for fp in iface.rglob("*.gfx") if own or not fp.name.lower().startswith("dhge"))
    windows: set[str] = set()
    mod_gui_sprites: dict[str, list[tuple[int, str]]] = {}
    for rel, fp in sorted(layered.items()):
        wins, sprites = _v680_gui_scan(fp.read_text(encoding="utf-8-sig", errors="replace"))
        windows |= wins
        if fp.name.lower().startswith("dhge") and fp.is_relative_to(mod_dir):
            mod_gui_sprites[rel_posix(fp, mod_dir)] = sprites
    sprite_defs: set[str] = set()
    for fp in gfx_files:
        sprite_defs.update(_V680_GFX_NAME_RE.findall(re.sub(r"#[^\n]*", "", fp.read_text(encoding="utf-8-sig", errors="replace"))))
    sdir = mod_dir / "common" / "scripted_guis"
    sgui_texts = {fp: re.sub(r"#[^\n]*", "", fp.read_text(encoding="utf-8-sig", errors="replace")) for fp in sorted(sdir.glob("*.txt"))} if sdir.is_dir() else {}
    # The engine names the window of a placed scripted GUI "<scripted gui key>_instance"; other GUIs may nest in it.
    for txt in sgui_texts.values():
        for top in parse_text(txt):
            if top.key == "scripted_gui":
                windows.update(f"{g.key}_instance" for g in children_of(top) if g.key and isinstance(g.value, list))
    for fp, txt in sgui_texts.items():
        for m in _V680_SGUI_WIN_RE.finditer(txt):
            if m.group(2) not in windows:
                ln = txt.count("\n", 0, m.start()) + 1
                errors.append(f"[v680-gui-integrity] {rel_posix(fp, mod_dir)}:{ln}: {m.group(1)} {m.group(2)} is not defined in any .gui")
    for rel, sprites in sorted(mod_gui_sprites.items()):
        for ln, sp in sprites:
            if sp not in sprite_defs:
                errors.append(f"[v680-gui-integrity] {rel}:{ln}: sprite {sp} is not defined in any .gfx")
    if game_dir is not None and (mod_dir / "interface").is_dir():
        van = {fp.relative_to(game_dir).as_posix().lower() for fp in (game_dir / "interface").rglob("*") if fp.is_file()}
        for fp in sorted((mod_dir / "interface").rglob("*")):
            rel = rel_posix(fp, mod_dir)
            rl = rel.lower()
            if not fp.is_file() or rl not in van:
                continue
            if fp.name.lower().startswith("dhge"):
                errors.append(f"[v680-gui-integrity] {rel}: a DHGE file must not share a path with a vanilla interface file")
            elif fp.suffix.lower() == ".gui" and rl not in V680_GUI_SHADOW_ALLOW:
                errors.append(f"[v680-gui-integrity] {rel}: new mod .gui replaces the vanilla file; put new windows in a new DHGE_*.gui")
    return errors


def _sgui_sorts_before(a: str, b: str) -> bool:
    """File a loads strictly before file b. The engine sorts case-insensitively; '_' sits between the upper- and
    lower-case letters, so the order must hold under both foldings to be safe either way."""
    return a.lower() < b.lower() and a.upper() < b.upper()


def check_v680_sgui_parent_order(mod_dir: Path, game_dir: Path | None = None, dh_dir: Path | None = None) -> list[str]:
    """[v680-sgui-parent-order] Scripted GUIs load in file-name order, and a child whose parent_window_name is placed
    by a scripted GUI that has not loaded yet logs "Parent window for <child> is not found" and never shows (the v6.2
    cold war tab). For every mod scripted GUI with parent_window_name naming a window placed by another scripted GUI
    (its window_name or "<key>_instance"), the parent's file must sort strictly before the child's file, or, in the same
    file, the parent block must come first. Parents that only a .gui defines (vanilla panels) are not ordered."""
    game_dir = game_dir if game_dir is not None and game_dir.is_dir() else None
    dh_dir = dh_dir if dh_dir is not None and dh_dir.is_dir() else None
    layered: dict[str, Path] = {}
    for root in [r for r in (game_dir, dh_dir) if r is not None] + [mod_dir]:
        sdir = root / "common" / "scripted_guis"
        if not sdir.is_dir():
            continue
        own = root == mod_dir
        for fp in sdir.glob("*.txt"):
            if own or not fp.name.lower().startswith("dhge"):
                layered[fp.name.lower()] = fp
    placed: dict[str, list[tuple[str, int]]] = {}
    children: list[tuple[Path, int, int, str, str]] = []
    for fp in layered.values():
        txt = re.sub(r"#[^\n]*", "", fp.read_text(encoding="utf-8-sig", errors="replace"))
        idx = 0
        for top in parse_text(txt):
            if top.key != "scripted_gui" or not isinstance(top.value, list):
                continue
            for g in children_of(top):
                if not g.key or not isinstance(g.value, list):
                    continue
                idx += 1
                kids = children_of(g)
                win = strip_quotes(first_scalar(kids, "window_name") or "")
                for name in {win, f"{g.key}_instance"} - {""}:
                    placed.setdefault(name, []).append((fp.name, idx))
                parent = strip_quotes(first_scalar(kids, "parent_window_name") or "")
                if parent and fp.is_relative_to(mod_dir):
                    children.append((fp, idx, g.line, g.key, parent))
    errors: list[str] = []
    for fp, idx, line, key, parent in sorted(children, key=lambda c: (c[0].name.lower(), c[1])):
        defs = placed.get(parent)
        if not defs:
            continue
        if any(pf.lower() == fp.name.lower() and pi < idx or _sgui_sorts_before(pf, fp.name) for pf, pi in defs):
            continue
        where = ", ".join(sorted({pf for pf, _ in defs}))
        errors.append(
            f"[v680-sgui-parent-order] {rel_posix(fp, mod_dir)}:{line}: {key} has parent_window_name {parent}, placed by "
            f"{where}, which does not load before it; rename the file so it sorts after the parent's file"
        )
    return errors


def check_cjk_font_glyph_guard(mod_dir: Path, dh_dir: Path | None = None) -> list[str]:
    """[cjk-font-glyph-guard] Ensure simp_chinese/*.yml CJK ideographs exist in fzyh_16.fnt (minus frozen 30-char legacy allowlist)."""
    fnt_fp: Path | None = None
    for cand_root in (mod_dir, dh_dir):
        if cand_root is not None:
            cand = cand_root / "gfx" / "fonts" / "fzyh_16.fnt"
            if cand.is_file():
                fnt_fp = cand
                break
    cn_dir = mod_dir / "localisation" / "simp_chinese"
    if fnt_fp is None or not cn_dir.is_dir():
        return []
    fnt_ids = {int(m.group(1)) for m in re.finditer(r"\bid=(\d+)", fnt_fp.read_text(encoding="utf-8-sig", errors="replace"))}
    if not fnt_ids:
        return []
    errors: list[str] = []
    for yml in sorted(cn_dir.rglob("*.yml")):
        rel = rel_posix(yml, mod_dir)
        if rel.lower() in V500_PROMOTED_BASE_FILES:
            continue
        for lineno, ln in enumerate(yml.read_text(encoding="utf-8-sig", errors="replace").splitlines(), 1):
            s = ln.strip()
            if not s or s.startswith("#") or s.startswith("l_simp_chinese"):
                continue
            q1 = s.find('"')
            q2 = s.rfind('"')
            val = s[q1 + 1 : q2] if (q1 >= 0 and q2 > q1) else ""
            bad: list[str] = []
            for ch in val:
                cp = ord(ch)
                if 0x4E00 <= cp <= 0x9FFF and cp not in fnt_ids and ch not in _LEGACY_MISSING_FZYH_CJK_CHARS:
                    tok = f"{ch}(U+{cp:04X})"
                    if tok not in bad:
                        bad.append(tok)
            if bad:
                errors.append(f"[cjk-font-glyph-guard] {rel}:{lineno}: unmapped CJK glyph(s) not in fzyh_16.fnt: {', '.join(bad[:6])}")
    return errors


def check_replace_path_and_patch_verifier_guard(
    mod_dir: Path, project_root: Path | None = None
) -> list[str]:
    """[replace-path-patch-verifier] Validate replace_paths hygiene and _patch_* -> _verify_* parity in tools/base_patches/."""
    errors: list[str] = []
    desc_fp = mod_dir / "descriptor.mod"
    if desc_fp.is_file():
        for lineno, ln in enumerate(desc_fp.read_text(encoding="utf-8-sig", errors="replace").splitlines(), 1):
            code = ln.split("#", 1)[0].strip()
            m = re.match(r'replace_path\s*=\s*"([^"]+)"', code)
            if m and (m.group(1).endswith("/") or "\\" in m.group(1)):
                errors.append(f"[replace-path-patch-verifier] descriptor.mod:{lineno}: invalid replace_path '{m.group(1)}'")

    is_explicit_root = project_root is not None
    eff_root = project_root if project_root is not None else PROJECT_ROOT
    if not is_explicit_root and mod_dir.resolve() != (eff_root / "mod").resolve():
        return errors

    tpl_fp = eff_root / "tools" / "descriptor_template.json"
    if tpl_fp.is_file():
        try:
            tdata = json.loads(tpl_fp.read_text(encoding="utf-8"))
            rps = tdata.get("replace_paths", [])
            seen_rps: set[str] = set()
            for rp in rps:
                if not isinstance(rp, str) or not rp or rp.endswith("/") or "\\" in rp or rp.startswith("/"):
                    errors.append(f"[replace-path-patch-verifier] descriptor_template.json: malformed replace_path '{rp}'")
                elif rp in seen_rps:
                    errors.append(f"[replace-path-patch-verifier] descriptor_template.json: duplicate replace_path '{rp}'")
                seen_rps.add(rp)
        except Exception as exc:
            errors.append(f"[replace-path-patch-verifier] failed reading descriptor_template.json: {exc}")

    bp_init = eff_root / "tools" / "base_patches" / "__init__.py"
    if bp_init.is_file():
        btxt = bp_init.read_text(encoding="utf-8", errors="replace")
        apply_calls = set(re.findall(r"\b((?:_patch|apply)_[A-Za-z0-9_]+)\s*\(", btxt))
        verify_calls = set(re.findall(r"\b((?:_verify|verify)_[A-Za-z0-9_]+)\s*\(", btxt))
        for ac in sorted(apply_calls):
            if ac == "apply_all_base_patches" or ac in ("_patch_character_file", "_patch_named_block"):
                continue
            expected_vc = ac.replace("_patch_", "_verify_", 1) if ac.startswith("_patch_") else ac.replace("apply_", "verify_", 1)
            if expected_vc not in verify_calls:
                errors.append(
                    f"[replace-path-patch-verifier] tools/base_patches/__init__.py: '{ac}' lacks matching '{expected_vc}'"
                )
    return errors


def check_v460_live_regression_guards(mod_dir: Path, game_dir: Path | None = None) -> list[str]:
    """6 static guards added after v460_live (CTD + 2,227 mod_script_error closure):
    1. [gui-vanilla-window-guard] popupwindow.gui critical windows + full diff vs vanilla 1.20.
    2. [gui-widget-syntax-guard] DHGE_*.gui illegal widget nesting, iconType size=, buttonType width/height.
    3. [bare-political-power-guard] forbid bare 'political_power >/<' (must be has_political_power).
    4. [char-split-effect-guard] forbid >=6 consecutive single-letter non-brace lines in events/decisions.
    5. [sp-oil-and-scope-guard] forbid 'oil =' in SP resource_cost and 'FROM = {' in SP ai_will_do.
    6. [mio-limit-placement-guard] forbid 'limit_to_equipment_type' inside MIO equipment_bonus blocks.
    """
    errors: list[str] = []
    wpat = re.compile(r'\b(?:containerWindowType|windowType)\s*=\s*\{\s*(?:#[^\n]*\n\s*)*name\s*=\s*"([^"]+)"')

    # 1. popupwindow.gui required vanilla 1.20.1 windows (CTD prevention)
    mpop = mod_dir / "interface" / "popupwindow.gui"
    if mpop.is_file():
        mtxt = mpop.read_text(encoding="utf-8", errors="replace")
        mn = set(wpat.findall(mtxt))
        required = {
            "facility_captured_popup_window",
            "project_research_completed",
            "research_finished_popup_window",
            "confirmation_popup_window",
        }
        if game_dir is not None:
            vpop = game_dir / "interface" / "popupwindow.gui"
            if vpop.is_file():
                required |= set(wpat.findall(vpop.read_text(encoding="utf-8", errors="replace")))
        missing_w = sorted(required - mn)
        if missing_w:
            errors.append(
                f"[gui-vanilla-window-guard] interface/popupwindow.gui: missing required vanilla window(s): {', '.join(missing_w)}"
            )

    # 2. DHGE_*.gui widget syntax & nesting (handles both single-line and multi-line widgets)
    leaf_widgets = {"instantTextBoxType", "instantTextboxType", "buttonType", "background", "iconType"}
    iface = mod_dir / "interface"
    if iface.is_dir():
        for gp in sorted(iface.glob("DHGE_*.gui")):
            rel = gp.relative_to(mod_dir).as_posix()
            stack: list[str] = []
            for i, raw in enumerate(gp.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                s = re.sub(r'"[^"]*"', '""', raw.split("#", 1)[0])
                for m in re.finditer(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*=\s*\{|\{|\}", s):
                    tok = m.group(0)
                    if tok == "}":
                        if stack:
                            stack.pop()
                    elif tok == "{":
                        stack.append("sub")
                    else:
                        kw = m.group(1)
                        parent = stack[-1] if stack else ""
                        if kw in ("iconType", "containerWindowType") and parent in leaf_widgets:
                            errors.append(
                                f"[gui-widget-syntax-guard] {rel}:{i}: '{kw}' illegally nested inside '{parent}'"
                            )
                        if kw == "size" and parent == "iconType":
                            errors.append(
                                f"[gui-widget-syntax-guard] {rel}:{i}: iconType does not support 'size =' (use scale or containerWindowType)"
                            )
                        if kw == "size" and parent == "buttonType":
                            rest = s[m.end():]
                            end_b = rest.find("}")
                            inner_s = rest[:end_b] if end_b != -1 else rest
                            if re.search(r"\b(?:width|height)\b", inner_s):
                                errors.append(
                                    f"[gui-widget-syntax-guard] {rel}:{i}: buttonType size must use 'x / y', not 'width / height'"
                                )
                        stack.append(kw)
                if len(stack) >= 2 and stack[-1] == "size" and stack[-2] == "buttonType":
                    if re.search(r"\b(?:width|height)\s*=", s):
                        errors.append(
                            f"[gui-widget-syntax-guard] {rel}:{i}: buttonType size must use 'x / y', not 'width / height'"
                        )

    # 3. Bare political_power >/<
    bpat = re.compile(r"(?<![A-Za-z0-9_])political_power\s*[<>]")
    for sub in ("common/decisions", "common/national_focus", "common/on_actions", "common/scripted_triggers", "common/special_projects", "events"):
        d = mod_dir / sub
        if not d.is_dir():
            continue
        for p in sorted(d.rglob("*.txt")):
            rel = p.relative_to(mod_dir).as_posix()
            for i, ln in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                nc = ln.split("#", 1)[0]
                if bpat.search(nc):
                    errors.append(f"[bare-political-power-guard] {rel}:{i}: use 'has_political_power' instead of bare 'political_power'")

    # 4. Char-split effect lines (>= 6 consecutive single-letter non-brace lines)
    for sub in ("events", "common/decisions"):
        d = mod_dir / sub
        if not d.is_dir():
            continue
        for p in sorted(d.glob("*.txt")):
            run = 0
            for i, ln in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                st = ln.split("#", 1)[0].strip()
                if len(st) == 1 and st.isalpha():
                    run += 1
                    if run == 6:
                        errors.append(
                            f"[char-split-effect-guard] {p.relative_to(mod_dir).as_posix()}:{i-5}: single-character split lines detected"
                        )
                else:
                    run = 0

    # 5. Special projects: forbid oil in resource_cost and FROM={ in ai_will_do
    sp_dir = mod_dir / "common" / "special_projects" / "projects"
    if sp_dir.is_dir():
        for sp in sorted(sp_dir.glob("*.txt")):
            rel = sp.relative_to(mod_dir).as_posix()
            txt = re.sub(r"#[^\n]*", "", sp.read_text(encoding="utf-8", errors="replace"))
            for key, pat, msg in (
                ("resource_cost", r"\boil\s*=", "oil is illegal in special project resource_cost"),
                ("ai_will_do", r"\bFROM\s*=\s*\{", "use ROOT = { ... } for country scope inside SP ai_will_do"),
            ):
                for m in re.finditer(rf"\b{key}\s*=\s*\{{", txt):
                    st = m.end(); depth = 1; j = st
                    while j < len(txt) and depth > 0:
                        if txt[j] == "{": depth += 1
                        elif txt[j] == "}": depth -= 1
                        j += 1
                    if re.search(pat, txt[st:j-1]):
                        errors.append(f"[sp-oil-and-scope-guard] {rel}: {msg}")
                        break

    # 6. MIO limit_to_equipment_type inside equipment_bonus
    mio_dir = mod_dir / "common" / "military_industrial_organization" / "organizations"
    if mio_dir.is_dir():
        for mp in sorted(mio_dir.glob("*.txt")):
            rel = mp.relative_to(mod_dir).as_posix()
            txt = re.sub(r"#[^\n]*", "", mp.read_text(encoding="utf-8", errors="replace"))
            for m in re.finditer(r"\bequipment_bonus\s*=\s*\{", txt):
                st = m.end(); depth = 1; j = st
                while j < len(txt) and depth > 0:
                    if txt[j] == "{": depth += 1
                    elif txt[j] == "}": depth -= 1
                    j += 1
                if re.search(r"\blimit_to_equipment_type\s*=", txt[st:j-1]):
                    errors.append(
                        f"[mio-limit-placement-guard] {rel}: 'limit_to_equipment_type' must sit on trait block, not inside equipment_bonus"
                    )
                    break

    # 7. [v470-facility-need-detection-guard] HOI4 1.20.1 CBuildingTemplate::IsVisibleTo NULL-deref CTD
    #    (RVA 0x1AD132C) when on_startup add_building_construction spawns a need_detection=yes facility.
    bld_fp = mod_dir / "common" / "buildings" / "00_buildings.txt"
    wf_fp = mod_dir / "common" / "on_actions" / "DHGE_v460_world_facilities_on_actions.txt"
    if bld_fp.is_file() and wf_fp.is_file():
        btxt = re.sub(r"#[^\n]*", "", bld_fp.read_text(encoding="utf-8", errors="replace"))
        for fname in ("naval_facility", "nuclear_facility", "air_facility", "land_facility"):
            bm = re.search(rf"\b{fname}\s*=\s*\{{", btxt)
            if bm:
                st = bm.end(); depth = 1; j = st
                while j < len(btxt) and depth > 0:
                    if btxt[j] == "{": depth += 1
                    elif btxt[j] == "}": depth -= 1
                    j += 1
                if re.search(r"\bneed_detection\s*=\s*yes\b", btxt[st:j-1]):
                    errors.append(
                        f"[v470-facility-need-detection-guard] common/buildings/00_buildings.txt: "
                        f"{fname} must keep need_detection = no while on_startup spawns facilities"
                    )

    return errors


def check_v500_gold_guards(mod_dir: Path, project_root: Path | None = None) -> list[str]:
    """6 permanent CI guards added in v5.0.0 Gold:
    1. [gui-scaling-guard] 1080p@1.25x safety: auto_hub height <= 650, ar_toast y >= 216, topbar x >= -880.
    2. [loc-texticon-guard] Forbid bare currency pound signs (£ followed by digit) in localisation .yml.
    3. [cjk-glyph-guard] Forbid raw hardcoded CJK glyphs in non-comment .gui lines.
    4. [mp-oos-guard] Forbid random_list / random_country / random_other_country inside scripted_guis/.
    5. [meta-script-ratchet-guard] Enforce 0 meta_* in DHGE_* + scrubbed hot files and monotonic cap across mod/.
    6. [hardcoded-path-guard] Forbid machine-specific drive literals (Dev/Work/Users/SourceManagement) in tools/*.py.
    """
    errors: list[str] = []
    iface_dir = mod_dir / "interface"
    if iface_dir.is_dir():
        # 1. [gui-scaling-guard]
        ah_fp = iface_dir / "DHGE_auto_hub.gui"
        if ah_fp.is_file():
            ah_txt = ah_fp.read_text(encoding="utf-8-sig", errors="replace")
            m_ah = re.search(
                r'name\s*=\s*"DHGE_auto_hub_window"[^\n]*\n[^\n]*\n\s*size\s*=\s*\{\s*width\s*=\s*\d+\s+height\s*=\s*(\d+)',
                ah_txt,
            )
            if m_ah and int(m_ah.group(1)) > 650:
                errors.append(
                    f"[gui-scaling-guard] interface/DHGE_auto_hub.gui: DHGE_auto_hub_window height={m_ah.group(1)} exceeds 650px (1080p@1.25x cap)"
                )
            m_toast = re.search(
                r'name\s*=\s*"DHGE_ar_toast_window"[^\n]*\n\s*position\s*=\s*\{\s*x\s*=\s*-?\d+\s+y\s*=\s*(\d+)',
                ah_txt,
            )
            if m_toast and int(m_toast.group(1)) < 216:
                errors.append(
                    f"[gui-scaling-guard] interface/DHGE_auto_hub.gui: DHGE_ar_toast_window y={m_toast.group(1)} < 216 (collides with DHGE_ar_topbar_hud)"
                )
        for gfp in sorted(iface_dir.glob("DHGE_*.gui")):
            gtxt = gfp.read_text(encoding="utf-8-sig", errors="replace")
            for m_tb in re.finditer(
                r'name\s*=\s*"(DHGE_(?:[a-z0-9_]+_topbar_entry|tb_(?:drawer|classic_toggle)_entry))"\s+position\s*=\s*\{\s*x\s*=\s*(-?\d+)\s+y\s*=\s*(\d+)\s*\}',
                gtxt,
            ):
                xval = int(m_tb.group(2))
                if xval < -880:
                    errors.append(
                        f"[gui-scaling-guard] interface/{gfp.name}: topbar container '{m_tb.group(1)}' x={xval} < -880 (collides with 1080p@1.25x resource strip)"
                    )

        # 3. [cjk-glyph-guard]
        cjk_re = re.compile(r"[\u4e00-\u9fff]")
        for gfp in sorted(iface_dir.rglob("*.gui")):
            gtxt = gfp.read_text(encoding="utf-8-sig", errors="replace")
            rel = rel_posix(gfp, mod_dir)
            for lno, ln in enumerate(gtxt.splitlines(), 1):
                code = ln.split("#", 1)[0]
                if cjk_re.search(code):
                    errors.append(f"[cjk-glyph-guard] {rel}:{lno}: raw CJK glyph in .gui must use localisation key")
                    break

    # 2. [loc-texticon-guard]
    loc_dir = mod_dir / "localisation"
    if loc_dir.is_dir():
        bare_pound_re = re.compile(r"£[0-9]")
        for yfp in sorted(loc_dir.rglob("*.yml")):
            ytxt = yfp.read_text(encoding="utf-8-sig", errors="replace")
            rel = rel_posix(yfp, mod_dir)
            for lno, ln in enumerate(ytxt.splitlines(), 1):
                if ln.lstrip().startswith("#"):
                    continue
                if bare_pound_re.search(ln):
                    errors.append(f"[loc-texticon-guard] {rel}:{lno}: bare currency '£' before digit breaks HOI4 texticon parser")

        # 2b. [loc-untranslated-cn-guard] (v5.1.0: 0 untranslated tech/research strings in replace/_*.yml)
        en_rep_dir = loc_dir / "english" / "replace"
        cn_rep_dir = loc_dir / "simp_chinese" / "replace"
        if en_rep_dir.is_dir() and cn_rep_dir.is_dir():
            loc_kv_re = re.compile(r'^\s+([A-Za-z0-9_.\-]+):\d*\s+"(.*)"\s*(?:#.*)?$')
            cjk_check_re = re.compile(r"[\u4e00-\u9fff]")
            fmt_strip_re = re.compile(r"\[[^\]]*\]|\$[^\$]*\$|§[!A-Za-z0-9_]|£[A-Za-z0-9_]+£?|\\n")
            en_rep_map: dict[str, str] = {}
            for efp in sorted(en_rep_dir.glob("_*.yml")):
                for eln in efp.read_text(encoding="utf-8-sig", errors="replace").splitlines():
                    em = loc_kv_re.match(eln)
                    if em:
                        en_rep_map[em.group(1)] = em.group(2)
            for cfp in sorted(cn_rep_dir.glob("_*.yml")):
                rel_c = rel_posix(cfp, mod_dir)
                for clno, cln in enumerate(cfp.read_text(encoding="utf-8-sig", errors="replace").splitlines(), 1):
                    cm = loc_kv_re.match(cln)
                    if not cm:
                        continue
                    ck, cv = cm.group(1), cm.group(2)
                    ev = en_rep_map.get(ck)
                    if ev is not None and cv == ev and not cjk_check_re.search(cv):
                        cleaned = fmt_strip_re.sub(" ", cv).strip()
                        if len(cleaned) >= 12 and re.search(r"[A-Za-z]{4,}", cleaned):
                            errors.append(
                                f"[loc-untranslated-cn-guard] {rel_c}:{clno}: untranslated English string for '{ck}'"
                            )

    # 4. [mp-oos-guard]
    sgui_dir = mod_dir / "common" / "scripted_guis"
    if sgui_dir.is_dir():
        rng_re = re.compile(r"\b(random_list|random_country|random_other_country)\b")
        for sfp in sorted(sgui_dir.rglob("*.txt")):
            stxt = sfp.read_text(encoding="utf-8-sig", errors="replace")
            rel = rel_posix(sfp, mod_dir)
            for lno, ln in enumerate(stxt.splitlines(), 1):
                code = ln.split("#", 1)[0]
                m = rng_re.search(code)
                if m:
                    errors.append(f"[mp-oos-guard] {rel}:{lno}: forbidden RNG '{m.group(1)}' inside scripted_gui (causes MP OOS)")

    # 5. [meta-script-ratchet-guard]
    mt_total = 0
    me_total = 0
    scrubbed_zero = {
        "common/on_actions/dh_on_monthly.txt",
        "common/on_actions/dh_on_weekly.txt",
        "common/scripted_guis/_war_room_event_scripted_gui.txt",
        "common/scripted_effects/_dh_production_ground.txt",
        "common/scripted_effects/dhge_annexation_effects.txt",
        "common/scripted_effects/sov_scripted_effects.txt",
        "common/scripted_localisation/sov_scripted_localisation.txt",
        "common/scripted_effects/_war_room_operations_scripted_effects.txt",
        "common/scripted_effects/_factions_scripted_effects.txt",
        "common/scripted_triggers/_factions_scripted_triggers.txt",
        "common/scripted_localisation/_factions_scripted_localisation.txt",
        "common/scripted_triggers/_subject_manager_scripted_triggers.txt",
        "common/scripted_triggers/_parliament_scripted_triggers.txt",
        "common/scripted_localisation/_parliament_scripted_localisation.txt",
        "common/scripted_effects/_parliament_scripted_effects.txt",
        "common/scripted_effects/_message_log_scripted_effects.txt",
        "common/scripted_guis/_message_log_scripted_gui.txt",
        "common/scripted_localisation/_message_log_scripted_localisation.txt",
        "common/scripted_guis/_subject_manager_scripted_gui.txt",
        "common/scripted_localisation/_subject_manager_scripted_localisation.txt",
        "common/scripted_guis/_decision_category_scripted_gui.txt",
        "common/scripted_effects/_how_to_play_window_scripted_effects.txt",
    }
    mt_re = re.compile(r"\bmeta_trigger\b")
    me_re = re.compile(r"\bmeta_effect\b")
    for sub in ("common", "events"):
        sdir = mod_dir / sub
        if not sdir.is_dir():
            continue
        for fp in sorted(sdir.rglob("*.txt")):
            raw = fp.read_text(encoding="utf-8-sig", errors="replace")
            if "meta_trigger" not in raw and "meta_effect" not in raw:
                continue
            rel = rel_posix(fp, mod_dir)
            rel_l = rel.lower()
            is_zero_target = fp.name.startswith("DHGE_") or rel_l in scrubbed_zero
            for lno, ln in enumerate(raw.splitlines(), 1):
                code = ln.split("#", 1)[0]
                if mt_re.search(code):
                    mt_total += 1
                    if is_zero_target:
                        errors.append(f"[meta-script-ratchet-guard] {rel}:{lno}: forbidden meta_trigger in zero-meta file")
                if me_re.search(code):
                    me_total += 1
                    if is_zero_target:
                        errors.append(f"[meta-script-ratchet-guard] {rel}:{lno}: forbidden meta_effect in zero-meta file")
    if mt_total > 0:
        errors.append(f"[meta-script-ratchet-guard] global meta_trigger count {mt_total} exceeded v6.0.0 zero-meta ceiling 0")
    if me_total > 0:
        errors.append(f"[meta-script-ratchet-guard] global meta_effect count {me_total} exceeded v6.0.0 zero-meta ceiling 0")

    # 5b. [zero-on-daily-guard] & [zero-ai-sgui-guard] (v5.5.0 / v6.0.0)
    oa_dir = mod_dir / "common" / "on_actions"
    if oa_dir.is_dir():
        od_re = re.compile(r"\bon_daily\b")
        for ofp in sorted(oa_dir.rglob("*.txt")):
            rel = rel_posix(ofp, mod_dir)
            for lno, ln in enumerate(ofp.read_text(encoding="utf-8-sig", errors="replace").splitlines(), 1):
                if od_re.search(ln.split("#", 1)[0]):
                    errors.append(f"[zero-on-daily-guard] {rel}:{lno}: forbidden on_daily hook")
    if sgui_dir.is_dir():
        for sfp in sorted(sgui_dir.rglob("*.txt")):
            rel = rel_posix(sfp, mod_dir)
            stxt = "\n".join(ln.split("#", 1)[0] for ln in sfp.read_text(encoding="utf-8-sig", errors="replace").splitlines())
            for m in re.finditer(r"\bai_enabled\s*=\s*\{([^}]*)\}", stxt, re.S):
                body = " ".join(m.group(1).split())
                if body != "always = no":
                    errors.append(f"[zero-ai-sgui-guard] {rel}: forbidden AI-enabled scripted_gui (ai_enabled = {{ {body} }})")

    # 6. [hardcoded-path-guard]
    eff_root = project_root if project_root is not None else PROJECT_ROOT
    if project_root is not None or mod_dir.resolve() == (eff_root / "mod").resolve():
        tdir = eff_root / "tools"
        if tdir.is_dir():
            bad_path_re = re.compile(r"(?i)[A-Z]:[/\\]{1,2}(?:Dev|Work|Users|SourceManagement|SteamLibrary)")
            exempt = {"_paths.py", "test_tools.py", "build_optional_perf_addon.py"}
            for tfp in sorted(tdir.glob("*.py")):
                if tfp.name in exempt:
                    continue
                for lno, ln in enumerate(tfp.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                    if bad_path_re.search(ln):
                        errors.append(f"[hardcoded-path-guard] tools/{tfp.name}:{lno}: hardcoded machine path must route through tools/_paths.py")
                        break

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Run offline static checks for DH Germany Expanded.")
    parser.add_argument("--mod-dir", type=Path, default=PROJECT_ROOT / "mod")
    parser.add_argument("--game-dir", type=Path, default=DEFAULT_GAME_DIR)
    parser.add_argument("--dh-dir", type=Path, default=DEFAULT_DH_DIR)
    parser.add_argument("--dh-cn-dir", type=Path, default=DEFAULT_DH_CN_DIR)
    parser.add_argument("--hooks", type=Path, default=PROJECT_ROOT / "docs" / "DH_hooks.md")
    parser.add_argument("--receipt", type=Path, default=PROJECT_ROOT / "baseline" / "focus_build_receipt.json")
    parser.add_argument("--ai-receipt", type=Path, default=PROJECT_ROOT / "baseline" / "ai_plan_build_receipt.json")
    parser.add_argument("--json", action="store_true", dest="as_json")
    parser.add_argument("--overlay-only", action="store_true", help="Skip v5.0 promoted base files for fast iteration")
    parser.add_argument(
        "--write-v660-baseline",
        action="store_true",
        help=f"Record the current v6.6.0 debt counts in {V660_BASELINE_REL} and exit (counts may only go down)",
    )
    args = parser.parse_args()

    if args.write_v660_baseline:
        dh = args.dh_dir if args.dh_dir.is_dir() else DEFAULT_STANDALONE_BASE_DIR
        items = v660_debt_items(args.mod_dir, args.game_dir, dh)
        out = args.mod_dir.parent / V660_BASELINE_REL
        old = json.loads(out.read_text(encoding="utf-8")).get("metrics", {}) if out.is_file() else {}
        for name, cur in sorted(items.items()):
            prev = old.get(name, {}).get("count")
            print(f"[V660] {name}: {prev} -> {len(cur)}")
        write_v660_baseline(out, items)
        print(f"[V660] wrote {out}")
        return 0

    result = check_mod(
        mod_dir=args.mod_dir,
        dh_dir=args.dh_dir,
        dh_cn_dir=args.dh_cn_dir,
        hooks_path=args.hooks,
        receipt_path=args.receipt,
        game_dir=args.game_dir,
        ai_receipt_path=args.ai_receipt,
        overlay_only=args.overlay_only,
    )

    if args.as_json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        s = result["stats"]
        print(
            f"[STATS] mod_files={s.get('mod_files_scanned', 0)}, "
            f"dh_focuses={s.get('dh_focuses_indexed', 0)}, dh_events={s.get('dh_events_indexed', 0)}, "
            f"dh_ideas={s.get('dh_ideas_indexed', 0)}, dh_gfx={s.get('dh_gfx_indexed', 0)}, "
            f"new_focuses={s.get('mod_new_focuses', 0)}, loc_en={s.get('loc_en_keys', 0)}, "
            f"loc_cn={s.get('loc_cn_keys', 0)}, hooks={s.get('hooks_registered', 0)}"
        )
        for w in result["warnings"]:
            print(f"[WARN] {w}")
        for e in result["errors"]:
            print(f"[ERROR] {e}")
        print(f"[RESULT] {'PASS' if result['ok'] else 'FAIL'} (errors={len(result['errors'])}, warnings={len(result['warnings'])})")

    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
