"""Deterministic generator for v5.4.0 Act I Three-Continent Deepening:
  1. Dedicated 44-focus Chaco War & Andean tree for BOL (mod/common/national_focus/DHGE_bol_focus.txt)
  2. Dedicated 44-focus Chaco War & Southern Cone tree for PAR (mod/common/national_focus/DHGE_par_focus.txt)
  3. RAJ Balance of Power (DHGE_bop_RAJ: Crown Viceroy <-> Swaraj Front) + startup hook & decisions
  4. Three-Continent Oil Prelude decisions (PER/EGY/TUR/INS/SIA/PHI/BOL/PAR/BRA/ARG/MEX)
  5. 4 Regional Land-Infiltration Raids (mod/common/raids/DHGE_v540_regional_raids.txt)
  6. 30 Historical Events + Ideas + 100% EN/CN UTF-8 BOM localisation
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MOD = ROOT / "mod"

# Neutral generic art only: Bolivia and Paraguay have no national focus art of their own,
# and other countries' portraits and flags read wrong in a Chaco War tree.
ICONS = {
    "pol": "GFX_goal_generic_national_unity",
    "const": "GFX_GENERIC_New_Constitution",
    "export": "GFX_goal_generic_trade",
    "mil": "GFX_focus_generic_military_dictatorship",
    "ban": "GFX_focus_generic_national_security",
    "coup": "GFX_focus_generic_conspiracy",
    "rule": "GFX_focus_generic_improve_the_administration",
    "elec": "GFX_focus_generic_election",
    "demo": "GFX_focus_generic_vote",
    "def": "GFX_goal_generic_defence",
    "rev": "GFX_focus_generic_workers",
    "agr": "GFX_focus_generic_land_redistribution",
    "ind": "GFX_goal_generic_production",
    "heavy": "GFX_focus_generic_steel_mill",
    "mine": "GFX_focus_generic_mining_industry",
    "oil": "GFX_goal_generic_oil_refinery",
    "truck": "GFX_focus_generic_truck",
    "elec_grid": "GFX_focus_generic_electrification",
    "rail": "GFX_focus_generic_railroad",
    "welf": "GFX_focus_generic_welfare",
    "mount": "GFX_focus_generic_mountain_troops",
    "air": "GFX_focus_generic_pilot_training",
    "dip": "GFX_focus_generic_south_america",
    "coop": "GFX_focus_generic_military_mission",
}

# Domain-coloured medallions chosen focus by focus (2026-12-22); ICONS stays as the fallback and for the reward logic.
FOCUS_ICONS = {
    "DHGE_BOL_agrarian_indigenous_congress": "GFX_DHGE_WT_P_UN_UN_Addressing_our_Sins",
    "DHGE_BOL_altiplano_mountaineers": "GFX_DHGE_WT_A_GENERIC_GENERIC_Mountain_Warfare",
    "DHGE_BOL_andean_defense_pact": "GFX_DHGE_WT_D_GER_GER_Europaischer_Staatenbund",
    "DHGE_BOL_andean_heavy_foundry": "GFX_DHGE_WT_A_GER_GER_Standardpanzer",
    "DHGE_BOL_andean_industrial_heart": "GFX_DHGE_WT_E_SPA_SPA_1933_Industria_Regeneracionista",
    "DHGE_BOL_beni_rubber_boom": "GFX_DHGE_WT_E_JAP_JAP_Strike_Southern_Resource_Area",
    "DHGE_BOL_bilbao_air_corps": "GFX_DHGE_WT_L_ROM_ROM_Romanian_Airforce",
    "DHGE_BOL_busch_labor_code": "GFX_DHGE_WT_P_SPA_SPA_Rectify_Some_of_Largos_Labour_Reforms",
    "DHGE_BOL_camiri_oilfields": "GFX_DHGE_WT_E_TUR_TUR_Anatolian_Economic_Program",
    "DHGE_BOL_chaco_high_command": "GFX_DHGE_WT_A_FRA_FRA_The_Supreme_War_Council",
    "DHGE_BOL_cochabamba_rail_link": "GFX_DHGE_WT_E_ENG_ENG_Continental_Industrialisation_Projects",
    "DHGE_BOL_concordancia_oligarchy": "GFX_DHGE_WT_P_GENERIC_GENERIC_Parliament",
    "DHGE_BOL_found_ypfb": "GFX_DHGE_WT_E_FRA_FRA_Create_the_Bureau_de_Petrole",
    "DHGE_BOL_kundt_doctrine": "GFX_DHGE_WT_A_GENERIC_GENERIC_Superior_Firepower",
    "DHGE_BOL_la_paz_air_academy": "GFX_DHGE_WT_L_GENERIC_GENERIC_Flight_School",
    "DHGE_BOL_la_paz_hydroelectric": "GFX_DHGE_WT_E_ITA_ITA_Omodeo_Electric_Plant",
    "DHGE_BOL_lima_entente": "GFX_DHGE_WT_D_ITA_ITA_Stressa_Front",
    "DHGE_BOL_m_n_r_vanguard": "GFX_DHGE_WT_P_FRA_FRA_Revolution",
    "DHGE_BOL_military_socialism": "GFX_DHGE_WT_P_GENERIC_GENERIC_Ideology_Military_Dictatorship",
    "DHGE_BOL_miners_militia_corps": "GFX_DHGE_WT_P_SPA_SPA_La_Revolucion_del_34",
    "DHGE_BOL_modern_andina_army": "GFX_DHGE_WT_A_ITA_ITA_Lend_an_Ear_to_Pariani",
    "DHGE_BOL_nanawa_assault": "GFX_DHGE_WT_A_GENERIC_GENERIC_Attack_Concentration",
    "DHGE_BOL_new_bolivia_charter": "GFX_DHGE_WT_D_SPA_SPA_The_Republican_Deal",
    "DHGE_BOL_oruro_tin_smelters": "GFX_DHGE_WT_E_ITA_ITA_Parola_dOrdine_Autarchia",
    "DHGE_BOL_pacific_outlet_question": "GFX_DHGE_WT_D_UN_UN_Redrawing_the_Maps",
    "DHGE_BOL_palacio_quemado_crisis": "GFX_DHGE_WT_P_BUL_BUL_The_Schism_in_the_Military_Union",
    "DHGE_BOL_pan_american_tin_pact": "GFX_DHGE_WT_E_SPA_SPA_1933_Promote_Exportation",
    "DHGE_BOL_patino_tin_compact": "GFX_DHGE_WT_E_GER_GER_Economic_Recovery_Policy",
    "DHGE_BOL_penaranda_maneuver": "GFX_DHGE_WT_A_SAF_SAF_Bush_Warfare",
    "DHGE_BOL_potosi_strategic_reserve": "GFX_DHGE_WT_E_GENERIC_GENERIC_Gold",
    "DHGE_BOL_radepa_lodge": "GFX_DHGE_WT_A_GENERIC_GENERIC_Modern_Elitism",
    "DHGE_BOL_reclaim_antofagasta_claims": "GFX_DHGE_WT_D_GENERIC_GENERIC_Draw_Borders",
    "DHGE_BOL_santa_cruz_agro_belt": "GFX_DHGE_WT_E_FRA_FRA_Investments_in_Moroccan_Agriculture",
    "DHGE_BOL_santa_cruz_corumba_rail": "GFX_DHGE_WT_E_GER_GER_Deutsches_Reichbahn",
    "DHGE_BOL_sovereign_cordillera": "GFX_DHGE_WT_A_GENERIC_GENERIC_Purge_the_Old_Guard",
    "DHGE_BOL_sucre_ordnance_works": "GFX_DHGE_WT_E_ENG_ENG_Royal_Army_Ordnance_Corps",
    "DHGE_BOL_tin_arsenal_survey": "GFX_DHGE_WT_E_SAF_SAF_An_Industrialized_South_Africa",
    "DHGE_BOL_transandean_pipeline": "GFX_DHGE_WT_E_SOV_SOV_Second_Baku",
    "DHGE_BOL_villamontes_bastion": "GFX_DHGE_WT_A_SOV_SOV_Defense_of_the_Union",
    "DHGE_BOL_wall_street_loans": "GFX_DHGE_WT_E_USA_USA_Restore_Confidence_in_the_Banks",
    "DHGE_BOL_water_truck_convoys": "GFX_DHGE_WT_A_GENERIC_GENERIC_Mechanization",
    "DHGE_PAR_asuncion_river_docks": "GFX_DHGE_WT_E_USA_USA_Begin_the_Marshall_Plan",
    "DHGE_PAR_asuncion_war_college": "GFX_DHGE_WT_A_GENERIC_GENERIC_Military_Academy",
    "DHGE_PAR_atlantic_trade_credit": "GFX_DHGE_WT_E_USA_USA_Restore_Confidence_in_the_Banks",
    "DHGE_PAR_buenos_aires_entente": "GFX_DHGE_WT_P_FRA_FRA_Matignot_Agreement",
    "DHGE_PAR_campo_via_kessel": "GFX_DHGE_WT_A_GER_GER_Around_the_Maginot",
    "DHGE_PAR_chaco_mennonite_breadbasket": "GFX_DHGE_WT_E_SPA_SPA_1933_Combat_Rural_Desolation",
    "DHGE_PAR_chaco_oil_prospecting": "GFX_DHGE_WT_E_FRA_FRA_Create_the_Bureau_de_Petrole",
    "DHGE_PAR_colorado_army_alliance": "GFX_DHGE_WT_A_GENERIC_GENERIC_Political_Army",
    "DHGE_PAR_corralito_encirclements": "GFX_DHGE_WT_A_SAF_SAF_Bush_Warfare",
    "DHGE_PAR_drive_to_parapiti": "GFX_DHGE_WT_A_GER_GER_Auf_zum_Marsch",
    "DHGE_PAR_eight_hour_labor_ministry": "GFX_DHGE_WT_E_ITA_ITA_Reduce_Work_hours",
    "DHGE_PAR_estigarribia_command": "GFX_DHGE_WT_A_SOV_SOV_Tukhachevskys_Reformists",
    "DHGE_PAR_febrerista_agrarian_act": "GFX_DHGE_WT_E_SPA_SPA_1933_The_Agrarian_Reform",
    "DHGE_PAR_febrerista_revolution": "GFX_DHGE_WT_P_FRA_FRA_Revolution",
    "DHGE_PAR_february_crossroads": "GFX_DHGE_WT_P_GER_GER_Day_of_the_Rope",
    "DHGE_PAR_guarani_code_talkers": "GFX_DHGE_WT_A_ENG_ENG_Expand_the_Royal_Corps_of_Signals",
    "DHGE_PAR_guarani_sovereignty": "GFX_DHGE_WT_P_TUR_TUR_A_Victory_For_Turkey",
    "DHGE_PAR_isla_poi_supply_hub": "GFX_DHGE_WT_A_GENERIC_GENERIC_Mechanization",
    "DHGE_PAR_liberal_republic": "GFX_DHGE_WT_P_GENERIC_GENERIC_Parliament",
    "DHGE_PAR_montevideo_river_union": "GFX_DHGE_WT_E_SPA_SPA_1933_Promote_Exportation",
    "DHGE_PAR_morinigo_directorate": "GFX_DHGE_WT_P_GENERIC_GENERIC_Ideology_Military_Dictatorship",
    "DHGE_PAR_nanawa_elastic_line": "GFX_DHGE_WT_A_GENERIC_GENERIC_Digging_In",
    "DHGE_PAR_oriental_agro_plan": "GFX_DHGE_WT_E_GENERIC_GENERIC_Animal_Husbandry",
    "DHGE_PAR_pan_american_solidarity": "GFX_DHGE_WT_D_USA_USA_The_Good_Neighbor",
    "DHGE_PAR_paraguayan_meatpacking": "GFX_DHGE_WT_E_ENG_ENG_Food_Rations",
    "DHGE_PAR_parana_iron_foundry": "GFX_DHGE_WT_E_UN_UN_Reignite_the_Ruhr_Industrial_Zone",
    "DHGE_PAR_phoenix_of_asuncion": "GFX_DHGE_WT_P_SPA_SPA_The_Crusade_Begins",
    "DHGE_PAR_plata_diplomacy": "GFX_DHGE_WT_D_GENERIC_GENERIC_An_Act_Of_Neutrality",
    "DHGE_PAR_plata_industrial_model": "GFX_DHGE_WT_E_SPA_SPA_1933_Industria_Regeneracionista",
    "DHGE_PAR_potez_air_wing": "GFX_DHGE_WT_L_GENERIC_GENERIC_Militarize_Civilian_Airports",
    "DHGE_PAR_quebracho_tannin_mills": "GFX_DHGE_WT_E_GER_GER_IG_Farben",
    "DHGE_PAR_rio_asuncion_bridge": "GFX_DHGE_WT_E_GER_GER_Deutsches_Reichbahn",
    "DHGE_PAR_river_gunboats": "GFX_DHGE_WT_N_VIN_VIN_Indochinese_Navy",
    "DHGE_PAR_river_merchant_fleet": "GFX_DHGE_WT_E_ENG_ENG_Lifeblood_of_the_Empire",
    "DHGE_PAR_route_two_highway": "GFX_DHGE_WT_E_GENERIC_GENERIC_Road_Construction",
    "DHGE_PAR_sajonia_munitions_complex": "GFX_DHGE_WT_E_ENG_ENG_Royal_Army_Ordnance_Corps",
    "DHGE_PAR_southern_cone_shield": "GFX_DHGE_WT_D_GER_GER_Europaischer_Staatenbund",
    "DHGE_PAR_state_monopoly_corps": "GFX_DHGE_WT_E_GENERIC_GENERIC_Nationalize_Banks",
    "DHGE_PAR_veterans_home_guard": "GFX_DHGE_WT_A_USA_USA_Prepare_to_Federalize_the_National_Guard",
    "DHGE_PAR_ypacarai_power_plant": "GFX_DHGE_WT_E_GENERIC_GENERIC_Hydroelectricity",
}


def make_focus_tree(
    tree_id: str,
    tag: str,
    nodes: list[tuple],
    loc_en: dict[str, str],
    loc_cn: dict[str, str],
) -> str:
    """Build a Gate-4a + Gate-4b compliant focus tree (0% stat_only, >=25% narrative)."""
    lines = [
        f"# Darkest Hour: Shattered Dawn (v5.4.0) — {tag} Dedicated Chaco & Regional Overhaul Tree ({len(nodes)} Focuses)",
        "focus_tree = {",
        f"\tid = {tree_id}",
        "\tcountry = {",
        "\t\tfactor = 0",
        "\t\tmodifier = {",
        "\t\t\tadd = 50",
        f"\t\t\toriginal_tag = {tag}",
        "\t\t}",
        "\t}",
        "\tdefault = no",
        "\tcontinuous_focus_position = { x = 50 y = 1200 }",
        "",
    ]
    for fid, icon_k, x, y, prereqs, mut_ex, reward, en_t, en_d, cn_t, cn_d in nodes:
        loc_en[fid] = en_t
        loc_en[f"{fid}_desc"] = en_d
        loc_cn[fid] = cn_t
        loc_cn[f"{fid}_desc"] = cn_d
        lines.append("\tfocus = {")
        lines.append(f"\t\tid = {fid}")
        lines.append(f"\t\ticon = {FOCUS_ICONS.get(fid, ICONS[icon_k])}")
        lines.append(f"\t\tx = {x}")
        lines.append(f"\t\ty = {y}")
        lines.append("\t\tcost = 21" if y == 0 else "\t\tcost = 35")
        if fid == "DHGE_PAR_1940_constitution":
            lines.append("\t\tavailable = { date > 1939.6.1 }")
        if not prereqs:
            # Chaco-era roots stay closed in the 1946 / 1950 starts and after an Act II jump.
            lines.extend([
                "\t\tavailable = {",
                "\t\t\thas_start_date < 1945.12.31",
                "\t\t\tNOT = { has_global_flag = DHGE_act2_active }",
                "\t\t\tNOT = { has_global_flag = DHGE_act2_yalta_active }",
                "\t\t}",
            ])
        for pr in prereqs:
            if isinstance(pr, list):
                body = " ".join(f"focus = {p}" for p in pr)
                lines.append(f"\t\tprerequisite = {{ {body} }}")
            else:
                lines.append(f"\t\tprerequisite = {{ focus = {pr} }}")
        for mx in mut_ex:
            lines.append(f"\t\tmutually_exclusive = {{ focus = {mx} }}")
        if fid in ("DHGE_BOL_military_socialism", "DHGE_PAR_febrerista_revolution"):
            lines.append("\t\tai_will_do = { factor = 12 modifier = { factor = 4 is_historical_focus_on = yes } }")
        elif fid in ("DHGE_BOL_concordancia_oligarchy", "DHGE_BOL_m_n_r_vanguard", "DHGE_PAR_liberal_republic", "DHGE_PAR_morinigo_directorate"):
            lines.append("\t\tai_will_do = { factor = 12 modifier = { factor = 0 is_historical_focus_on = yes } }")
        else:
            lines.append("\t\tai_will_do = { factor = 12 }")
        lines.append("\t\tcompletion_reward = {")
        rtext = reward.strip()
        for rline in rtext.splitlines():
            lines.append("\t\t\t" + rline.strip())
        # Ensure every economic/military focus also grants a thematic timed campaign modifier or flag (zero stat-only hollow nodes)
        if not any(tok in rtext for tok in (
            "country_event", "add_ideas", "add_timed_idea", "add_equipment_to_stockpile",
            "add_opinion_modifier", "add_research_slot", "set_politics", "add_core_of",
        )):
            if icon_k in ("oil",):
                lines.append("\t\t\tadd_timed_idea = { idea = DHGE_v540_chaco_oil_expansion days = 240 }")
                lines.append("\t\t\tunlock_decision_tooltip = DHGE_v540_latam_oil_sovereignty_dec")
            elif icon_k in ("air",):
                lines.append("\t\t\tadd_timed_idea = { idea = DHGE_v540_chaco_air_corps_surge days = 240 }")
            elif icon_k in ("mil", "def", "mount", "heavy", "ban"):
                lines.append("\t\t\tadd_timed_idea = { idea = DHGE_v540_chaco_defense_mobilization days = 240 }")
            else:
                lines.append("\t\t\tadd_timed_idea = { idea = DHGE_v540_chaco_industrial_drive days = 240 }")
        lines.append("\t\t}")
        lines.append("\t}")
    lines.append("}")
    return "\n".join(lines) + "\n"


def build_bol_tree(loc_en: dict[str, str], loc_cn: dict[str, str]) -> str:
    # 44 focuses across 4 crisp branches: Chaco Command (x=0..4), Politics (x=6..10), Economy/Oil/Tin (x=12..14), Diplomacy (x=16)
    nodes = [
        # Branch 1: Chaco War Command (11 focuses, x=0..4)
        ("DHGE_BOL_chaco_high_command", "mil", 2, 0, [], [],
         "country_event = { id = DHGE_v540_bol.1 days = 1 }\narmy_experience = 25\nadd_ideas = DHGE_v540_bol_chaco_mobilization",
         "Reorganize the Chaco High Command", "Consolidate La Paz and Villa Montes staff lines to halt the Paraguayan advance across the Green Hell.",
         "重组查科最高统帅部", "整合拉巴斯总参谋部与维拉蒙特斯前线指挥体系，遏制巴拉圭军队在查科荒漠的穿插攻势并整顿高原补给线。"),
        ("DHGE_BOL_kundt_doctrine", "coop", 0, 1, ["DHGE_BOL_chaco_high_command"], ["DHGE_BOL_penaranda_maneuver"],
         "country_event = { id = DHGE_v540_bol.2 days = 2 }\nadd_doctrine_cost_reduction = { name = DHGE_BOL_kundt_doctrine cost_reduction = 0.5 uses = 2 category = land_doctrine }\nadd_ideas = DHGE_v540_bol_german_mission",
         "Hans Kundt's Assault Doctrine", "Retain General Hans Kundt's Prussian artillery-backed frontal assaults against Nanawa and Gondra.",
         "汉斯·孔特突击学说", "继续信任普鲁士军事顾问汉斯·孔特的炮火正面强攻战术，集中重炮与步兵集团强行突破纳纳瓦防线。"),
        ("DHGE_BOL_penaranda_maneuver", "mount", 4, 1, ["DHGE_BOL_chaco_high_command"], ["DHGE_BOL_kundt_doctrine"],
         "country_event = { id = DHGE_v540_bol.3 days = 2 }\nadd_doctrine_cost_reduction = { name = DHGE_BOL_penaranda_maneuver cost_reduction = 0.5 uses = 2 category = land_doctrine }\nadd_ideas = DHGE_v540_bol_chaco_scouts",
         "Peñaranda's Mobile Defense", "Elevate General Enrique Peñaranda and Colonel Bernardino Bilbao Rioja to fight fluid desert warfare.",
         "佩尼亚兰达机动防御", "提拔恩里克·佩尼亚兰达与毕尔巴鄂·里奥哈指挥查科机动防御，依靠轻步兵侦察与水井控制网消耗敌军。"),
        ("DHGE_BOL_nanawa_assault", "heavy", 0, 2, ["DHGE_BOL_kundt_doctrine"], [],
         "add_equipment_to_stockpile = { type = Artillery_equipment_1916 amount = 120 producer = BOL }\n688 = { add_building_construction = { type = bunker level = 2 instant_build = yes province = { all_provinces = yes limit_to_border = yes } } }",
         "Storm Fortín Nanawa", "Mass Vickers tanks, flamethrowers, and mountain guns to crack the eastern Chaco fortress belt.",
         "强攻纳纳瓦堡垒群", "集中维克斯轻型坦克、喷火器与山地火炮向查科东线堡垒群发起决定性突击，力争打通巴拉圭河航道。"),
        ("DHGE_BOL_water_truck_convoys", "truck", 2, 2, [["DHGE_BOL_kundt_doctrine", "DHGE_BOL_penaranda_maneuver"]], [],
         "add_equipment_to_stockpile = { type = Motorized_equipment_1932 amount = 300 producer = BOL }\n487 = { add_building_construction = { type = infrastructure level = 2 instant_build = yes } }\nadd_ideas = DHGE_v540_chaco_water_logistics",
         "Santa Cruz Water Truck Convoys", "Cut supply roads from Santa Cruz and Tarija to solve the lethal thirst of the Chaco front.",
         "圣克鲁斯运水车队", "紧急修筑自圣克鲁斯与塔里哈通往查科前线的军用公路，组建机动运水车队彻底缓解前线干渴与补给危机。"),
        ("DHGE_BOL_bilbao_air_corps", "air", 4, 2, ["DHGE_BOL_penaranda_maneuver"], [],
         "add_tech_bonus = { name = DHGE_BOL_bilbao_air_corps bonus = 1.0 uses = 2 category = light_air }\n302 = { add_building_construction = { type = air_base level = 2 instant_build = yes } }",
         "Bilbao Rioja Air Corps", "Deploy Curtiss Hawk fighters and Junkers transports to dominate the skies over Villa Montes.",
         "毕尔巴鄂高原航空队", "扩建拉巴斯与查科前沿野战机场，部署柯蒂斯霍克战斗机与容克斯运输机夺取查科战场制空权。"),
        ("DHGE_BOL_villamontes_bastion", "def", 1, 3, ["DHGE_BOL_nanawa_assault", "DHGE_BOL_water_truck_convoys"], [],
         "country_event = { id = DHGE_v540_bol.4 days = 1 }\n487 = { add_building_construction = { type = supply_node level = 1 instant_build = yes province = 14888 } add_extra_state_shared_building_slots = 1 }",
         "Defense of Villa Montes", "Turn the Andean foothills around Villa Montes into an impregnable shield for Bolivia's oilfields.",
         "维拉蒙特斯要塞防线", "依托安第斯东麓山地构筑维拉蒙特斯纵深防御阵地，死守圣克鲁斯油田门户并粉碎敌军渡河企图。"),
        ("DHGE_BOL_altiplano_mountaineers", "mount", 3, 3, ["DHGE_BOL_water_truck_convoys", "DHGE_BOL_bilbao_air_corps"], [],
         "add_tech_bonus = { name = DHGE_BOL_altiplano_mountaineers bonus = 1.0 uses = 2 category = mountaineers_tech }\nadd_manpower = 28000\nadd_equipment_to_stockpile = { type = Small_Arms_equipment_1916 amount = 2200 producer = BOL }",
         "Altiplano Mountain Brigades", "Train dedicated high-altitude infantry brigades drawn from La Paz, Oruro, and Cochabamba.",
         "阿尔蒂普拉诺山地旅", "在拉巴斯、奥鲁罗与科恰班巴征召熟悉高海拔作战的精锐山地步兵旅，补强安第斯纵深机动打击力量。"),
        ("DHGE_BOL_chaco_truce_reckoning", "const", 2, 4, [["DHGE_BOL_villamontes_bastion", "DHGE_BOL_altiplano_mountaineers"]], [],
         "country_event = { id = DHGE_v540_bol.5 days = 1 }\nadd_stability = 0.08\nremove_ideas = DHGE_v540_bol_chaco_mobilization",
         "Chaco Armistice & Veteran Reckoning", "Confront the political earthquake unleashed by returning Chaco veterans demanding national renewal.",
         "查科停战与老兵清算", "查科战事告一段落后，数万归国老兵要求清算战前寡头体制与腐败军政集团，玻利维亚迎来国家重塑时刻。"),
        ("DHGE_BOL_modern_andina_army", "mil", 1, 5, ["DHGE_BOL_chaco_truce_reckoning"], [],
         "add_tech_bonus = { name = DHGE_BOL_modern_andina_army bonus = 1.0 uses = 2 category = infantry_weapons }\n302 = { add_extra_state_shared_building_slots = 2 add_building_construction = { type = arms_factory level = 1 instant_build = yes } }",
         "Andean Combined Arms Staff", "Establish the National War Academy in Cochabamba and domestic small-arms assembly workshops.",
         "安第斯合成化总参", "在科恰班巴设立现代陆军战争学院并建成国产轻武器兵工厂，以查科血战教训全面重塑正规军体系。"),
        ("DHGE_BOL_la_paz_air_academy", "air", 3, 5, ["DHGE_BOL_chaco_truce_reckoning"], [],
         "air_experience = 35\nadd_tech_bonus = { name = DHGE_BOL_la_paz_air_academy bonus = 1.0 uses = 2 category = medium_air }\n1496 = { add_building_construction = { type = air_base level = 2 instant_build = yes } }",
         "High-Altitude Aviation Academy", "Develop pressurized transport and tactical bombing squadrons able to operate from El Alto.",
         "埃尔阿尔托高原航校", "依托世界最高军用机场建设高原航空训练与战术轰炸联队，大幅提升跨安第斯山脉的远程投送与支援能力。"),

        # Branch 2: Post-Chaco Politics (13 focuses, x=6..10)
        ("DHGE_BOL_palacio_quemado_crisis", "pol", 8, 0, [], [],
         "country_event = { id = DHGE_v540_bol.6 days = 1 }\nadd_political_power = 90",
         "Crisis at Palacio Quemado", "President Daniel Salamanca's war policy collides with the army and tin barons; Bolivia's regime hangs by a thread.",
         "焦宫宪政危机", "萨拉曼卡总统的战时政策与陆军将领、锡矿寡头激烈冲突，拉巴斯焦宫陷入政变与宪政重组的十字路口。"),
        ("DHGE_BOL_military_socialism", "rev", 6, 1, ["DHGE_BOL_palacio_quemado_crisis"], ["DHGE_BOL_concordancia_oligarchy", "DHGE_BOL_m_n_r_vanguard"],
         "country_event = { id = DHGE_v540_bol.7 days = 1 }\nset_politics = { ruling_party = socialist elections_allowed = no }\nadd_popularity = { ideology = socialist popularity = 0.25 }\nadd_ideas = DHGE_v540_bol_mil_socialism_idea",
         "Toro & Busch's Military Socialism", "Young Chaco officers under David Toro and Germán Busch seize power to build a state-led social republic.",
         "托罗与布施的军事社会主义", "戴维·托罗与赫尔曼·布施率领查科少壮派军官接管政权，宣布打破锡矿寡头垄断并推行国家主导社会改革。"),
        ("DHGE_BOL_concordancia_oligarchy", "elec", 8, 1, ["DHGE_BOL_palacio_quemado_crisis"], ["DHGE_BOL_military_socialism", "DHGE_BOL_m_n_r_vanguard"],
         "country_event = { id = DHGE_v540_bol.8 days = 1 }\nset_politics = { ruling_party = democratic elections_allowed = yes }\nadd_popularity = { ideology = democratic popularity = 0.22 }\nadd_ideas = DHGE_v540_bol_rosca_accord",
         "Concordancia Constitutional Pact", "Unite Traditional Liberals and Genuine Republicans to stabilize parliamentary rule and foreign credit.",
         "协和宪政联盟", "联合自由党与共和党组建协和政府，稳定议会秩序并重新恢复伦敦与纽约资本市场对玻利维亚的信用额度。"),
        ("DHGE_BOL_m_n_r_vanguard", "coup", 10, 1, ["DHGE_BOL_palacio_quemado_crisis"], ["DHGE_BOL_military_socialism", "DHGE_BOL_concordancia_oligarchy"],
         "country_event = { id = DHGE_v540_bol.9 days = 1 }\nset_politics = { ruling_party = authoritarian elections_allowed = no }\nadd_popularity = { ideology = authoritarian popularity = 0.25 }\nadd_ideas = DHGE_v540_bol_mnr_nationalism",
         "Nationalist Revolutionary Vanguard", "Forge a radical nationalist coalition of junior officers, miners, and Paz Estenssoro's reformists.",
         "民族主义革命先锋", "整合青年军官、矿工工会与民族主义革命运动骨干，以彻底反寡头与经济主权为核心重塑国家政体。"),
        ("DHGE_BOL_found_ypfb", "oil", 6, 2, ["DHGE_BOL_military_socialism"], [],
         "country_event = { id = DHGE_v540_bol.10 days = 1 }\n487 = { add_resource = { type = oil amount = 10 } add_extra_state_shared_building_slots = 2 add_building_construction = { type = synthetic_refinery level = 1 instant_build = yes } }",
         "Nationalize Standard Oil & Found YPFB", "Expropriate Standard Oil's concessions in 1937 and establish Yacimientos Petrolíferos Fiscales Bolivianos.",
         "石油国有化与创立YPFB", "没收美孚石油在玻利维亚的特许矿区并组建国有石油公司YPFB，打响拉丁美洲能源主权国有化第一枪。"),
        ("DHGE_BOL_busch_labor_code", "welf", 6, 3, ["DHGE_BOL_found_ypfb"], [],
         "add_ideas = DHGE_v540_bol_busch_code\n302 = { add_extra_state_shared_building_slots = 2 add_building_construction = { type = industrial_complex level = 1 instant_build = yes } }",
         "Germán Busch Labor & Mining Code", "Enact Bolivia's landmark labor protections and compel mining exporters to surrender foreign exchange to the central bank.",
         "布施劳工法与矿业外汇管制", "颁布历史性劳工法保障矿工权益，并强制锡矿出口商将全部外汇结汇至中央银行以支撑国家工业建设。"),
        ("DHGE_BOL_patino_tin_compact", "mine", 8, 2, ["DHGE_BOL_concordancia_oligarchy"], [],
         "1493 = { add_resource = { type = tungsten amount = 14 } add_extra_state_shared_building_slots = 2 add_building_construction = { type = industrial_complex level = 1 instant_build = yes } }\nadd_political_power = 60",
         "Patiño-Hochschild Tin Compact", "Negotiate export quotas and smelter investment with the Big Three tin houses to fund state treasuries.",
         "帕蒂尼奥锡矿财团协定", "与帕蒂尼奥、霍希尔德、阿拉马约三大锡矿豪门签订出口配额与税收协定，换取财政稳定与冶炼设施投资。"),
        ("DHGE_BOL_wall_street_loans", "export", 8, 3, ["DHGE_BOL_patino_tin_compact"], [],
         "add_offsite_building = { type = industrial_complex level = 2 }\nadd_tech_bonus = { name = DHGE_BOL_wall_street_loans bonus = 0.75 uses = 2 category = industry }",
         "Inter-American Development Credit", "Secure Eximbank infrastructure loans and Lend-Lease industrial machinery from Washington.",
         "泛美开发银行信贷", "争取华盛顿进出口银行基建贷款与工业成套设备援助，加速玻利维亚公路网与矿产深加工现代化。"),
        ("DHGE_BOL_radepa_lodge", "rule", 10, 2, ["DHGE_BOL_m_n_r_vanguard"], [],
         "add_ideas = DHGE_v540_bol_radepa_discipline\n1492 = { add_extra_state_shared_building_slots = 2 add_building_construction = { type = arms_factory level = 1 instant_build = yes } }",
         "RADEPA Officer Lodge Mandate", "Empower the secret Chaco veterans' lodge to purge corruption and enforce austere wartime mobilization.",
         "RADEPA军官秘密社团整肃", "依托查科老兵秘密军官组织RADEPA铁腕整肃贪腐官僚，建立高度集权的战时动员与国营军工体系。"),
        ("DHGE_BOL_agrarian_indigenous_congress", "agr", 10, 3, ["DHGE_BOL_radepa_lodge"], [],
         "add_manpower = 45000\n1496 = { add_extra_state_shared_building_slots = 2 add_building_construction = { type = industrial_complex level = 1 instant_build = yes } }",
         "First Indigenous Congress & Land Reform", "Abolish pongueaje forced labor and mobilize the rural Quechua and Aymara majority behind the state.",
         "首届原住民大会与废除劳役", "召开全国原住民代表大会并正式废除封建强制劳役制，释放高原广大农民人口与粮食增产潜力。"),
        ("DHGE_BOL_central_bank_sovereignty", "const", 7, 4, [["DHGE_BOL_busch_labor_code", "DHGE_BOL_wall_street_loans"]], [],
         "add_research_slot = 1\nadd_stability = 0.06",
         "Nationalize the Central Bank of Bolivia", "Place monetary issuance and strategic mineral royalties permanently under sovereign Bolivian control.",
         "玻利维亚央行彻底国有化", "将货币发行权与战略矿产特许税永久纳入国家主权掌控，并为高等教育与地质科研增设独立研发槽。"),
        ("DHGE_BOL_miners_militia_corps", "ban", 9, 4, [["DHGE_BOL_wall_street_loans", "DHGE_BOL_agrarian_indigenous_congress"]], [],
         "add_equipment_to_stockpile = { type = Small_Arms_equipment_1939 amount = 3000 producer = BOL }\n1493 = { add_building_construction = { type = arms_factory level = 1 instant_build = yes } }",
         "Armed Miners & Altiplano Guard", "Organize disciplined territorial regiments across the Potosí and Oruro mining camps.",
         "波托西矿工卫队建制化", "在波托西与奥鲁罗矿区组建正规编制的领土防卫团，配发新式步枪以保卫国家战略矿脉与铁路枢纽。"),
        ("DHGE_BOL_new_bolivia_charter", "demo", 8, 5, ["DHGE_BOL_central_bank_sovereignty", "DHGE_BOL_miners_militia_corps"], [],
         "country_event = { id = DHGE_v540_bol.11 days = 1 }\nadd_stability = 0.08\nadd_war_support = 0.08",
         "Charter of the New Republic", "Proclaim Bolivia's modern constitutional order uniting the Altiplano, valleys, and eastern lowlands.",
         "新玻利维亚国家宪章", "正式颁布联结阿尔蒂普拉诺高原、中部河谷与东部低地的新共和国宪章，宣告国家迈入现代工业纪元。"),

        # Branch 3: Economy, Tin & Santa Cruz Oil (12 focuses, x=12..14)
        ("DHGE_BOL_tin_arsenal_survey", "mine", 13, 0, [], [],
         "1493 = { add_resource = { type = tungsten amount = 10 } add_resource = { type = steel amount = 6 } }\n302 = { add_extra_state_shared_building_slots = 1 }",
         "Altiplano Tin & Tungsten Survey", "Map high-grade tin, tungsten, and antimony lodes vital to global wartime alloy production.",
         "高原锡钨战略矿藏普查", "全面勘测波托西与奥鲁罗高品位锡、钨、锑矿脉，将玻利维亚打造为全球战时特种合金的关键供应基地。"),
        ("DHGE_BOL_cochabamba_rail_link", "rail", 12, 1, ["DHGE_BOL_tin_arsenal_survey"], [],
         "1496 = { add_building_construction = { type = infrastructure level = 2 instant_build = yes } }\n487 = { add_building_construction = { type = infrastructure level = 2 instant_build = yes } }",
         "Cochabamba–Santa Cruz Highway", "Bridge the Andes to the eastern plains so Santa Cruz grain and oil can feed La Paz.",
         "科恰班巴—圣克鲁斯战略干道", "贯通安第斯山区与东部圣克鲁斯平原的战略公路与铁路支线，打通高原矿区与东方粮油产区的经济动脉。"),
        ("DHGE_BOL_oruro_tin_smelters", "heavy", 14, 1, ["DHGE_BOL_tin_arsenal_survey"], [],
         "1493 = { add_extra_state_shared_building_slots = 2 add_building_construction = { type = industrial_complex level = 2 instant_build = yes } }",
         "Oruro Domestic Tin Smelters", "Refine Bolivian ore domestically rather than shipping raw concentrate to Liverpool.",
         "奥鲁罗本土锡冶炼联合体", "兴建本土高纯度锡钨冶炼厂，摆脱将原矿廉价运往海外精炼的殖民贸易格局并大幅提升工业产值。"),
        ("DHGE_BOL_camiri_oilfields", "oil", 12, 2, ["DHGE_BOL_cochabamba_rail_link"], [],
         "487 = { add_resource = { type = oil amount = 12 } add_building_construction = { type = fuel_silo level = 2 instant_build = yes } }",
         "Expand Camiri & Bermejo Oilfields", "Sink modern rotary wells along the sub-Andean oil belt to guarantee domestic fuel independence.",
         "扩建卡米里与贝尔梅霍油田", "在亚安第斯油气带大规模钻探现代旋转深井并配套储油库，确保玻利维亚陆空军燃料完全自给。"),
        ("DHGE_BOL_beni_rubber_boom", "agr", 14, 2, ["DHGE_BOL_oruro_tin_smelters"], [],
         "1494 = { add_resource = { type = rubber amount = 12 } add_building_construction = { type = infrastructure level = 1 instant_build = yes } }\n1495 = { add_resource = { type = rubber amount = 8 } }",
         "Beni & Pando Amazon Rubber Revival", "Revitalize Amazonian wild rubber tapping in Beni and Pando for wartime Allied demand.",
         "贝尼与潘多亚马逊橡胶复兴", "重启贝尼与潘多热带雨林天然橡胶采割并修筑河运码头，抢占二战爆发后急剧飙升的全球橡胶市场。"),
        ("DHGE_BOL_la_paz_hydroelectric", "elec_grid", 13, 3, ["DHGE_BOL_camiri_oilfields", "DHGE_BOL_beni_rubber_boom"], [],
         "302 = { add_extra_state_shared_building_slots = 2 add_building_construction = { type = industrial_complex level = 1 instant_build = yes } }\nadd_tech_bonus = { name = DHGE_BOL_la_paz_hydroelectric bonus = 0.75 uses = 2 category = electronics }",
         "Cordillera Real Hydroelectric Grid", "Harness Andean glacial meltwater to electrify La Paz workshops and Potosí mine hoists.",
         "皇家山脉水电电网工程", "开发安第斯冰川融水水电站，为拉巴斯机器制造业与波托西深井矿机提供稳定低价电力。"),
        ("DHGE_BOL_sucre_ordnance_works", "ind", 12, 4, ["DHGE_BOL_la_paz_hydroelectric"], [],
         "1492 = { add_extra_state_shared_building_slots = 2 add_building_construction = { type = arms_factory level = 2 instant_build = yes } }",
         "Sucre Arsenal & Munitions Works", "Convert Chuquisaca railway shops into artillery shell and mortar manufacturing plants.",
         "苏克雷国家兵工弹药厂", "扩建丘基萨卡铁路机厂为现代迫击炮与榴弹炮弹药生产基地，彻底结束战时弹药完全依赖进口的窘境。"),
        ("DHGE_BOL_santa_cruz_agro_belt", "agr", 14, 4, ["DHGE_BOL_la_paz_hydroelectric"], [],
         "487 = { add_extra_state_shared_building_slots = 2 add_building_construction = { type = industrial_complex level = 2 instant_build = yes } }\nadd_manpower = 35000",
         "Santa Cruz Eastern Agricultural Belt", "Clear fertile eastern lowlands for sugar, cotton, and cattle ranches to end food imports.",
         "圣克鲁斯东方农牧开发带", "大规模垦殖东部肥沃平原发展蔗糖、棉花与畜牧业，实现国内粮食自给并吸引高原人口向东部均衡迁移。"),
        ("DHGE_BOL_transandean_pipeline", "oil", 13, 5, ["DHGE_BOL_sucre_ordnance_works", "DHGE_BOL_santa_cruz_agro_belt"], [],
         "487 = { add_resource = { type = oil amount = 8 } }\n1496 = { add_extra_state_shared_building_slots = 2 add_building_construction = { type = synthetic_refinery level = 1 instant_build = yes } }",
         "Trans-Andean Petroleum Pipeline", "Pump Santa Cruz crude directly to Cochabamba and Sucre refineries across the Cordillera.",
         "跨安第斯输油管道工程", "建成从卡米里油田直抵科恰班巴与苏克雷炼油厂的高山输油管道，奠定南美内陆能源枢纽地位。"),
        ("DHGE_BOL_andean_heavy_foundry", "heavy", 12, 6, ["DHGE_BOL_transandean_pipeline"], [],
         "302 = { add_extra_state_shared_building_slots = 2 add_building_construction = { type = arms_factory level = 2 instant_build = yes } }\nadd_tech_bonus = { name = DHGE_BOL_andean_heavy_foundry bonus = 1.0 uses = 1 category = armor }",
         "El Alto Heavy Armor Foundry", "Produce licensed light tanks and armored cars engineered for steep Andean passes.",
         "拉巴斯装甲机械重工", "引进许可图纸生产适应高原陡坡与荒漠地形的装甲侦察车及轻型坦克，全面升级陆军突击矛头。"),
        ("DHGE_BOL_potosi_strategic_reserve", "mine", 14, 6, ["DHGE_BOL_transandean_pipeline"], [],
         "1493 = { add_resource = { type = tungsten amount = 12 } add_resource = { type = chromium amount = 8 } }\nadd_political_power = 75",
         "Strategic Alloy Export Monopoly", "Leverage Bolivia's wartime tin and tungsten monopoly to finance post-war industrialization.",
         "战略合金出口议价垄断", "凭借全球稀缺的锡钨矿产定价权换取黄金储备与成套机床，夯实玻利维亚战后长期工业繁荣。"),
        ("DHGE_BOL_andean_industrial_heart", "ind", 13, 7, ["DHGE_BOL_andean_heavy_foundry", "DHGE_BOL_potosi_strategic_reserve"], [],
         "add_research_slot = 1\nadd_ideas = DHGE_v540_bol_andean_powerhouse",
         "Heart of the Andes Industrialized", "Transform Bolivia from a raw-ore exporter into a resilient South American industrial heartland.",
         "安第斯工业心脏崛起", "完成从单一原矿出口国向综合冶金、能源与军工强国的跨越，彻底改写南美内陆战略版图。"),

        # Branch 4: Diplomacy & Pacific Outlet (8 focuses, x=16)
        ("DHGE_BOL_pacific_outlet_question", "dip", 16, 0, [], [],
         "country_event = { id = DHGE_v540_bol.12 days = 1 }\nadd_political_power = 60",
         "The Pacific Outlet Question", "Reopen Bolivia's historic diplomatic campaign to regain sovereign access to the Pacific Ocean.",
         "重提太平洋出海口问题", "重新启动自硝石战争以来绵延半世纪的出海口外交攻势，在安第斯地缘棋局中争取港口与战略通道。"),
        ("DHGE_BOL_lima_entente", "coop", 16, 1, ["DHGE_BOL_pacific_outlet_question"], [],
         "if = { limit = { country_exists = PRU } PRU = { add_opinion_modifier = { target = BOL modifier = medium_increase } } }\nadd_political_power = 50",
         "La Paz–Lima Andean Entente", "Strengthen diplomatic, rail, and Lake Titicaca trade links with Peru.",
         "拉巴斯—利马安第斯协约", "深化与秘鲁在的的喀喀湖水陆联运及边防协调领域的合作，打破南锥体强邻的战略合围。"),
        ("DHGE_BOL_buenos_aires_mediators", "const", 16, 2, ["DHGE_BOL_lima_entente"], [],
         "if = { limit = { country_exists = ARG } ARG = { add_opinion_modifier = { target = BOL modifier = medium_increase } } }\nadd_stability = 0.04",
         "Engage the Buenos Aires Mediators", "Work with the ABC-Peru peace conference to secure favorable Chaco border and river transit rights.",
         "斡旋布宜诺斯艾利斯和会", "借力阿巴智秘四国调停机制，在查科边界划定与巴拉圭河自由通航权谈判中为玻利维亚争取最大利益。"),
        ("DHGE_BOL_pan_american_tin_pact", "export", 16, 3, ["DHGE_BOL_buenos_aires_mediators"], [],
         "if = { limit = { country_exists = USA } USA = { add_opinion_modifier = { target = BOL modifier = large_increase } } }\nadd_offsite_building = { type = industrial_complex level = 1 }",
         "Allied Tin & Rubber Supply Pact", "Guarantee strategic tin and rubber shipments to Washington in exchange for Lend-Lease hardware.",
         "同盟国锡矿与橡胶供应协定", "向反法西斯阵营稳定供应战略锡钨与橡胶，换取大规模租借法案武器装备与美元贷款。"),
        ("DHGE_BOL_reclaim_antofagasta_claims", "mil", 16, 4, ["DHGE_BOL_pan_american_tin_pact"], [],
         "add_state_claim = 506\nadd_war_support = 0.08",
         "Assert Antofagasta Corridor Claims", "Formally table Bolivia's historic claim to the coastal Atacama corridor.",
         "重申安托法加斯塔走廊权益", "在泛美外交会议上正式重申玻利维亚对阿塔卡马出海走廊的历史法理主张，强化陆军战备意志。"),
        ("DHGE_BOL_santa_cruz_corumba_rail", "rail", 16, 5, ["DHGE_BOL_reclaim_antofagasta_claims"], [],
         "if = { limit = { country_exists = BRA } BRA = { add_opinion_modifier = { target = BOL modifier = large_increase } } }\n487 = { add_building_construction = { type = infrastructure level = 2 instant_build = yes } }",
         "Santa Cruz–Corumbá Brazilian Rail", "Complete the treaty railway linking Bolivian oilfields directly to Brazil's Atlantic port network.",
         "圣克鲁斯—科伦巴跨国铁路", "落实玻巴铁路条约，将圣克鲁斯石油与物资经科伦巴直通巴西大西洋港口网，打破内陆封锁。"),
        ("DHGE_BOL_andean_defense_pact", "def", 16, 6, ["DHGE_BOL_santa_cruz_corumba_rail"], [],
         "set_rule = { can_create_factions = yes }\narmy_experience = 30\nadd_war_support = 0.05",
         "Andean Collective Security Charter", "Establish a sovereign Andean mutual-defense framework across the western cordillera.",
         "安第斯集体安全宪章", "主导倡议安第斯山脉各国防务互助与情报共享机制，解锁自主创建地区阵营权限。"),
        ("DHGE_BOL_sovereign_cordillera", "pol", 16, 7, ["DHGE_BOL_andean_defense_pact"], [],
         "add_political_power = 120\nadd_stability = 0.06\nadd_ideas = DHGE_v540_bol_sovereign_andes",
         "Sovereign Bastion of the Cordillera", "Crown Bolivia's rise from the ashes of the Chaco into an unyielding Andean power.",
         "安第斯主权堡垒", "走出查科战争阴霾，确立玻利维亚在南美腹地能源、矿产与高原防务上的独立大国地位。"),
    ]
    assert len(nodes) == 44, len(nodes)
    return make_focus_tree("DHGE_BOL_chaco_tree", "BOL", nodes, loc_en, loc_cn)


def build_par_tree(loc_en: dict[str, str], loc_cn: dict[str, str]) -> str:
    nodes = [
        # Branch 1: Estigarribia's Chaco Maneuver War (11 focuses, x=0..4)
        ("DHGE_PAR_estigarribia_command", "mil", 2, 0, [], [],
         "country_event = { id = DHGE_v540_par.1 days = 1 }\narmy_experience = 30\nadd_ideas = DHGE_v540_par_chaco_spirit",
         "Marshal Estigarribia's Command", "Grant Colonel José Félix Estigarribia full operational freedom across the Gran Chaco front.",
         "埃斯蒂加里维亚统帅权", "授予何塞·费利克斯·埃斯蒂加里维亚全权指挥大查科战区，充分发挥巴拉圭军队熟悉丛林荒漠的机动优势。"),
        ("DHGE_PAR_corralito_encirclements", "mount", 0, 1, ["DHGE_PAR_estigarribia_command"], ["DHGE_PAR_nanawa_elastic_line"],
         "country_event = { id = DHGE_v540_par.2 days = 2 }\nadd_doctrine_cost_reduction = { name = DHGE_PAR_corralito_encirclements cost_reduction = 0.5 uses = 2 category = land_doctrine }\nadd_ideas = DHGE_v540_par_corralito_tactics",
         "Corralito Jungle Encirclements", "Perfect light-infantry flanking trails (piques) to cut Bolivian water convoys and bag entire divisions.",
         "科拉利托丛林穿插合围", "发扬开辟隐蔽林间小道断水围歼的独门战法，以灵活轻步兵纵队包抄重装敌军补给线。"),
        ("DHGE_PAR_nanawa_elastic_line", "def", 4, 1, ["DHGE_PAR_estigarribia_command"], ["DHGE_PAR_corralito_encirclements"],
         "country_event = { id = DHGE_v540_par.3 days = 2 }\n1400 = { add_building_construction = { type = bunker level = 3 instant_build = yes province = { all_provinces = yes limit_to_border = yes } } }\nadd_ideas = DHGE_v540_par_verdun_of_america",
         "The Verdun of South America", "Fortify Isla Po'i and Nanawa with interlocking trench arcs to bleed enemy assaults white.",
         "南美凡尔登防线", "在伊斯拉波伊与纳纳瓦构筑多层交错壕沟与铁丝网工事，以逸待劳彻底消耗敌军强攻锐气。"),
        ("DHGE_PAR_campo_via_kessel", "mil", 0, 2, ["DHGE_PAR_corralito_encirclements"], [],
         "country_event = { id = DHGE_v540_par.4 days = 1 }\nadd_equipment_to_stockpile = { type = Small_Arms_equipment_1916 amount = 3200 producer = BOL }\nadd_equipment_to_stockpile = { type = Artillery_equipment_1916 amount = 90 producer = BOL }",
         "Triumph of Campo Vía", "Close the double envelopment at Campo Vía and re-equip Paraguayan regiments with captured arms.",
         "坎波维亚大合围", "在坎波维亚完成双翼合围战役，缴获大批步枪、迫击炮与卡车直接武装巴拉圭精锐突击团。"),
        ("DHGE_PAR_isla_poi_supply_hub", "truck", 2, 2, [["DHGE_PAR_corralito_encirclements", "DHGE_PAR_nanawa_elastic_line"]], [],
         "1400 = { add_building_construction = { type = infrastructure level = 2 instant_build = yes } }\nadd_equipment_to_stockpile = { type = Motorized_equipment_1932 amount = 260 producer = PAR }\nadd_ideas = DHGE_v540_chaco_water_logistics",
         "Puerto Casado–Isla Po'i Rail & Water", "Extend narrow-gauge quebracho railways and cistern trucks from the Paraguay River deep into the Chaco.",
         "卡萨多港铁路与运水枢纽", "将巴拉圭河畔的窄轨铁路与运水卡车补给网延伸至伊斯拉波伊，保障前线纵深持续作战能力。"),
        ("DHGE_PAR_river_gunboats", "heavy", 4, 2, ["DHGE_PAR_nanawa_elastic_line"], [],
         "navy_experience = 25\n301 = { add_extra_state_shared_building_slots = 2 add_building_construction = { type = dockyard level = 1 instant_build = yes } }",
         "Humaitá & Paraguay River Flotilla", "Deploy Italian-built river gunboats to guard troop transports and shell riverside staging depots.",
         "乌迈塔号内河炮舰舰队", "充分发挥意制大型内河炮舰的火力与护航效能，牢牢掌控巴拉圭河黄金运输大动脉。"),
        ("DHGE_PAR_drive_to_parapiti", "mount", 1, 3, ["DHGE_PAR_campo_via_kessel", "DHGE_PAR_isla_poi_supply_hub"], [],
         "add_state_claim = 688\nadd_state_claim = 1040\nadd_war_support = 0.08",
         "Drive to the Parapití River", "Push vanguard columns across the arid western Chaco to secure Paraguayan sovereignty over the lowlands.",
         "挺进帕拉皮蒂河", "组织快速轻步兵纵队向西横扫高查科荒原，确立巴拉圭对大查科核心平原的实际控制与法理主张。"),
        ("DHGE_PAR_guarani_code_talkers", "elec_grid", 3, 3, ["DHGE_PAR_isla_poi_supply_hub", "DHGE_PAR_river_gunboats"], [],
         "add_tech_bonus = { name = DHGE_PAR_guarani_code_talkers bonus = 1.0 uses = 2 category = electronics }\nadd_ideas = DHGE_v540_par_guarani_signals",
         "Guaraní Battlefield Signals", "Use Guaraní-language radio encryption to achieve unbreakable tactical coordination.",
         "瓜拉尼语战场密电通讯", "依托全民通晓的瓜拉尼语建立几乎无法破译的前线无线电通讯体系，令敌军侦听彻底失灵。"),
        ("DHGE_PAR_chaco_victory_settlement", "const", 2, 4, [["DHGE_PAR_drive_to_parapiti", "DHGE_PAR_guarani_code_talkers"]], [],
         "country_event = { id = DHGE_v540_par.5 days = 1 }\nadd_stability = 0.08\nremove_ideas = DHGE_v540_par_chaco_spirit",
         "Chaco Peace & Veterans' Settlement", "Integrate vast new Chaco territories and demobilize hero regiments into frontier colonies.",
         "查科和约与老兵垦殖", "在查科停战后妥善安置英雄老兵并兴建边境垦殖聚落，将战火洗礼转化为国家凝聚力。"),
        ("DHGE_PAR_asuncion_war_college", "mil", 1, 5, ["DHGE_PAR_chaco_victory_settlement"], [],
         "add_tech_bonus = { name = DHGE_PAR_asuncion_war_college bonus = 1.0 uses = 2 category = infantry_weapons }\n301 = { add_extra_state_shared_building_slots = 2 add_building_construction = { type = arms_factory level = 1 instant_build = yes } }",
         "Asunción Military Academy & Arsenal", "Codify Estigarribia's operational art and expand the Sajonia naval-ordnance arsenal.",
         "亚松森陆军学院与兵工厂", "系统总结查科机动战法并扩建萨霍尼亚兵工厂，实现步兵武器与迫击炮本土化维护生产。"),
        ("DHGE_PAR_potez_air_wing", "air", 3, 5, ["DHGE_PAR_chaco_victory_settlement"], [],
         "air_experience = 30\nadd_tech_bonus = { name = DHGE_PAR_potez_air_wing bonus = 1.0 uses = 2 category = light_air }\n301 = { add_building_construction = { type = air_base level = 2 instant_build = yes } }",
         "Ñu Guazú Aviation Wing", "Modernize Paraguay's air arm with French and American reconnaissance and fighter squadrons.",
         "纽瓜苏航空联队现代化", "扩建亚松森纽瓜苏空军基地，换装现代侦察机与战斗机以巡逻广袤的大查科领空。"),

        # Branch 2: Post-Chaco Politics (13 focuses, x=6..10)
        ("DHGE_PAR_february_crossroads", "pol", 8, 0, [], [],
         "country_event = { id = DHGE_v540_par.6 days = 1 }\nadd_political_power = 90",
         "Post-War Political Crossroads", "Tensions flare between Liberal President Eusebio Ayala's cabinet and returning Chaco officers.",
         "战后亚松森政治十字路口", "自由派总统尤塞比奥·阿亚拉的战后紧缩政策激怒归国查科将士，巴拉圭政坛暗流汹涌。"),
        ("DHGE_PAR_febrerista_revolution", "rev", 6, 1, ["DHGE_PAR_february_crossroads"], ["DHGE_PAR_liberal_republic", "DHGE_PAR_morinigo_directorate"],
         "country_event = { id = DHGE_v540_par.7 days = 1 }\nset_politics = { ruling_party = socialist elections_allowed = no }\nadd_popularity = { ideology = socialist popularity = 0.26 }\nadd_ideas = DHGE_v540_par_febrerista_order",
         "The February 1936 Revolution", "Colonel Rafael Franco marches into Asunción backed by Chaco veterans, proclaiming a revolutionary social republic.",
         "1936年二月革命", "拉斐尔·佛朗哥上校在查科老兵与工人拥护下发动二月革命，宣布终结旧自由派寡头并推行社会改革。"),
        ("DHGE_PAR_liberal_republic", "elec", 8, 1, ["DHGE_PAR_february_crossroads"], ["DHGE_PAR_febrerista_revolution", "DHGE_PAR_morinigo_directorate"],
         "country_event = { id = DHGE_v540_par.8 days = 1 }\nset_politics = { ruling_party = democratic elections_allowed = yes }\nadd_popularity = { ideology = democratic popularity = 0.24 }\nadd_ideas = DHGE_v540_par_liberal_charter",
         "Preserve the Liberal Republic", "Back Estigarribia and Eusebio Ayala in defending constitutional democracy and fiscal orthodoxy.",
         "捍卫自由党宪政共和国", "联合埃斯蒂加里维亚与自由派改革者稳住宪法体制，以稳健财政与议会协商引领战后重建。"),
        ("DHGE_PAR_morinigo_directorate", "coup", 10, 1, ["DHGE_PAR_february_crossroads"], ["DHGE_PAR_febrerista_revolution", "DHGE_PAR_liberal_republic"],
         "country_event = { id = DHGE_v540_par.9 days = 1 }\nset_politics = { ruling_party = authoritarian elections_allowed = no }\nadd_popularity = { ideology = authoritarian popularity = 0.26 }\nadd_ideas = DHGE_v540_par_morinigo_state",
         "Morínigo's Nationalist Directorate", "General Higinio Morínigo establishes a disciplined military-nationalist regime anchored by the army.",
         "莫里尼戈民族主义军政", "伊希尼奥·莫里尼戈将军接掌国家大权，以军队铁律压制党争并推行国家统制型工业振兴。"),
        ("DHGE_PAR_febrerista_agrarian_act", "agr", 6, 2, ["DHGE_PAR_febrerista_revolution"], [],
         "add_manpower = 40000\n301 = { add_extra_state_shared_building_slots = 2 add_building_construction = { type = industrial_complex level = 1 instant_build = yes } }",
         "Veterans' Land Redistribution Act", "Break up absentee foreign quebracho estates and grant fertile plots to 10,000 Chaco veteran families.",
         "查科老兵土地分配法案", "征购缺席地主与外资红木大庄园，向数万查科退伍军人家庭分配耕地并建立农业合作社。"),
        ("DHGE_PAR_eight_hour_labor_ministry", "welf", 6, 3, ["DHGE_PAR_febrerista_agrarian_act"], [],
         "add_ideas = DHGE_v540_par_labor_reform\nadd_stability = 0.06",
         "Ministry of Labor & Eight-Hour Day", "Enact Paraguay's first national labor code, minimum wages, and public health clinics.",
         "设立劳工部与八小时工作制", "颁布巴拉圭历史上首部现代劳工法与最低工资标准，大幅提升城市工人与农业劳动者生产效率。"),
        ("DHGE_PAR_1940_constitution", "const", 8, 2, ["DHGE_PAR_liberal_republic"], [],
         "country_event = { id = DHGE_v540_par.10 days = 1 }\nadd_political_power = 90\n301 = { add_extra_state_shared_building_slots = 2 add_building_construction = { type = industrial_complex level = 1 instant_build = yes } }",
         "Estigarribia's 1940 Modern Charter", "Strengthen executive coordination while preserving civil rights, public schools, and agrarian credit.",
         "埃斯蒂加里维亚1940新宪法", "在保障公民权利的同时强化中央行政效能，大力兴办国民教育并设立国家农业信贷银行。"),
        ("DHGE_PAR_atlantic_trade_credit", "export", 8, 3, ["DHGE_PAR_1940_constitution"], [],
         "add_offsite_building = { type = industrial_complex level = 2 }\nadd_tech_bonus = { name = DHGE_PAR_atlantic_trade_credit bonus = 0.75 uses = 2 category = industry }",
         "Washington & London Credit Accord", "Attract Allied development loans for roads, river dredging, and meat-packing exports.",
         "华盛顿与伦敦信贷协定", "争取美英战时开发信贷用于公路建设、内河疏浚与肉类罐头出口，推动国民经济高速增长。"),
        ("DHGE_PAR_colorado_army_alliance", "rule", 10, 2, ["DHGE_PAR_morinigo_directorate"], [],
         "add_ideas = DHGE_v540_par_guion_rojo\n301 = { add_extra_state_shared_building_slots = 2 add_building_construction = { type = arms_factory level = 1 instant_build = yes } }",
         "National Army & Colorado Accord", "Align the officer corps with nationalist civilian cadres to enforce central state authority.",
         "陆军与红党民族主义结盟", "将正规军官团与民族主义文官干部深度整合，建立稳固的中央集权动员体制与兵工扩建计划。"),
        ("DHGE_PAR_state_monopoly_corps", "ban", 10, 3, ["DHGE_PAR_colorado_army_alliance"], [],
         "add_equipment_to_stockpile = { type = Small_Arms_equipment_1939 amount = 2600 producer = PAR }\n1400 = { add_extra_state_shared_building_slots = 2 add_building_construction = { type = arms_factory level = 1 instant_build = yes } }",
         "State Grain & Tannin Monopolies", "Channel export revenues from tannin, beef, and cotton directly into defense rearmament.",
         "国家单宁与农牧专卖局", "将红木单宁、牛肉与棉花出口外汇统一归口国家专卖局调度，全力反哺国防重整与边疆要塞。"),
        ("DHGE_PAR_guarani_currency_reform", "const", 7, 4, [["DHGE_PAR_eight_hour_labor_ministry", "DHGE_PAR_atlantic_trade_credit"]], [],
         "add_research_slot = 1\nadd_stability = 0.06",
         "Introduce the Guaraní Currency", "Replace the depreciated peso with the stable Guaraní and fund the National University of Asunción.",
         "瓜拉尼新货币与国立大学改革", "以稳健的瓜拉尼新币取代贬值旧比索，同时扩建亚松森国立大学工科与农学院并解锁新科研槽。"),
        ("DHGE_PAR_veterans_home_guard", "mil", 9, 4, [["DHGE_PAR_atlantic_trade_credit", "DHGE_PAR_state_monopoly_corps"]], [],
         "add_manpower = 35000\narmy_experience = 25\n301 = { add_building_construction = { type = arms_factory level = 1 instant_build = yes } }",
         "Chaco Veterans Territorial Guard", "Maintain a rapid-mobilization reserve corps across Oriental Paraguay and the Chaco.",
         "查科老兵国民警卫军", "在巴拉圭东岸与查科垦区编成常备预备役师团，确保国家在任何南锥体危机中均能迅速动员。"),
        ("DHGE_PAR_phoenix_of_asuncion", "demo", 8, 5, ["DHGE_PAR_guarani_currency_reform", "DHGE_PAR_veterans_home_guard"], [],
         "country_event = { id = DHGE_v540_par.11 days = 1 }\nadd_stability = 0.08\nadd_war_support = 0.08",
         "Phoenix of the Paraguay River", "Seal Paraguay's rebirth from the ruins of 1870 and the fires of the Chaco into a proud regional power.",
         "巴拉圭河畔的凤凰重生", "彻底走出三国同盟战争的历史创伤，以查科荣光与现代建制确立巴拉圭在拉普拉塔流域的尊严与实力。"),

        # Branch 3: Economy, River Trade & Chaco Oil (12 focuses, x=12..14)
        ("DHGE_PAR_oriental_agro_plan", "agr", 13, 0, [], [],
         "301 = { add_extra_state_shared_building_slots = 2 add_building_construction = { type = industrial_complex level = 1 instant_build = yes } }\nadd_political_power = 45",
         "Oriental Paraguay Agro-Export Plan", "Expand cotton, yerba mate, and cattle exports across the fertile eastern river valleys.",
         "东巴拉圭农牧出口振兴", "重点扶持东部河谷棉花、马黛茶与优质肉牛出口产业，为战时外汇与战后工业化积累第一桶金。"),
        ("DHGE_PAR_quebracho_tannin_mills", "ind", 12, 1, ["DHGE_PAR_oriental_agro_plan"], [],
         "1400 = { add_extra_state_shared_building_slots = 2 add_building_construction = { type = industrial_complex level = 1 instant_build = yes } add_resource = { type = rubber amount = 6 } }",
         "Chaco Quebracho & Tannin Mills", "Modernize tannin extraction plants along Puerto Casado and Puerto Pinasco.",
         "查科红木单宁加工厂", "升级卡萨多港与皮纳斯科港的红木单宁提炼与木材加工设施，把查科森林资源转化为高附加值工业品。"),
        ("DHGE_PAR_asuncion_river_docks", "export", 14, 1, ["DHGE_PAR_oriental_agro_plan"], [],
         "301 = { add_building_construction = { type = infrastructure level = 2 instant_build = yes } add_extra_state_shared_building_slots = 1 }",
         "Modernize Port of Asunción", "Dredge the Paraguay River channel and install electric cargo cranes at Asunción's customs wharves.",
         "亚松森河港现代化工程", "疏浚巴拉圭河深水航道并在亚松森海关码头加装电动龙门吊，显著扩大通往大西洋的河海联运吞吐量。"),
        ("DHGE_PAR_chaco_oil_prospecting", "oil", 12, 2, ["DHGE_PAR_quebracho_tannin_mills"], [],
         "1400 = { add_resource = { type = oil amount = 10 } add_building_construction = { type = fuel_silo level = 2 instant_build = yes } }",
         "Gran Chaco Petroleum Prospecting", "Launch geological drilling campaigns across the western Bajo Chaco basin.",
         "大查科石油地质钻探", "在下查科沉积盆地展开系统性石油钻探并兴建储油罐区，努力实现巴拉圭燃油自给。"),
        ("DHGE_PAR_paraguayan_meatpacking", "heavy", 14, 2, ["DHGE_PAR_asuncion_river_docks"], [],
         "301 = { add_extra_state_shared_building_slots = 2 add_building_construction = { type = industrial_complex level = 2 instant_build = yes } }",
         "Zeballos Cué Canning & Leather Works", "Build industrial frigoríficos supplying canned beef and combat boots to wartime Europe.",
         "泽巴约斯库埃罐头皮革工场", "扩建大型肉类冷藏罐头与军靴皮革加工厂，借二战全球军需采购热潮赚取丰厚工业利润。"),
        ("DHGE_PAR_route_two_highway", "rail", 13, 3, ["DHGE_PAR_chaco_oil_prospecting", "DHGE_PAR_paraguayan_meatpacking"], [],
         "301 = { add_building_construction = { type = infrastructure level = 2 instant_build = yes } }\n1400 = { add_building_construction = { type = infrastructure level = 2 instant_build = yes } }",
         "Marshal Estigarribia Highway", "Pave the national trunk highway from Asunción eastward toward Villarrica and the Paraná border.",
         "埃斯蒂加里维亚国家公路", "修筑贯穿亚松森至比亚里卡及巴拉那河边境的沥青战略干道，打破单一依赖水运的交通瓶颈。"),
        ("DHGE_PAR_ypacarai_power_plant", "elec_grid", 12, 4, ["DHGE_PAR_route_two_highway"], [],
         "301 = { add_extra_state_shared_building_slots = 2 add_building_construction = { type = industrial_complex level = 1 instant_build = yes } }\nadd_tech_bonus = { name = DHGE_PAR_ypacarai_power_plant bonus = 0.75 uses = 2 category = electronics }",
         "Paraná Hydroelectric Survey", "Begin hydro-power engineering along the Acaray and Paraná tributaries to power domestic industry.",
         "巴拉那流域水电勘测工程", "启动阿卡赖河与巴拉那河支流水电开发规划，为亚松森工业区提供充沛廉价电力。"),
        ("DHGE_PAR_sajonia_munitions_complex", "mil", 14, 4, ["DHGE_PAR_route_two_highway"], [],
         "301 = { add_extra_state_shared_building_slots = 2 add_building_construction = { type = arms_factory level = 2 instant_build = yes } }",
         "Sajonia Heavy Ordnance Expansion", "Manufacture mortar shells, grenades, and truck bodies inside Paraguay's premier arsenal.",
         "萨霍尼亚重型兵工扩产", "大幅扩建萨霍尼亚兵工厂，实现迫击炮弹、手榴弹与军用卡车车体的本土化批量制造。"),
        ("DHGE_PAR_parana_iron_foundry", "mine", 13, 5, ["DHGE_PAR_ypacarai_power_plant", "DHGE_PAR_sajonia_munitions_complex"], [],
         "301 = { add_resource = { type = steel amount = 10 } add_extra_state_shared_building_slots = 1 add_building_construction = { type = arms_factory level = 1 instant_build = yes } }",
         "Ybycuí Heritage Iron Foundry Revival", "Revive Paraguay's historic iron-smelting tradition with modern electric arc furnaces.",
         "伊比奎钢铁冶炼复兴", "复兴巴拉圭十九世纪伊比奎炼铁传统，兴建现代电弧炉钢厂彻底扭转钢铁原材料短缺。"),
        ("DHGE_PAR_chaco_mennonite_breadbasket", "agr", 12, 6, ["DHGE_PAR_parana_iron_foundry"], [],
         "1400 = { add_extra_state_shared_building_slots = 2 add_building_construction = { type = industrial_complex level = 2 instant_build = yes } }\nadd_manpower = 30000",
         "Filadelfia Chaco Cooperative Belt", "Support agricultural cooperatives in the central Chaco to transform wasteland into a dairy and grain hub.",
         "查科菲拉德尔菲亚农垦带", "扶持中查科垦殖合作社兴修蓄水池与乳品加工厂，把昔日绿色地狱改造为稳固的粮仓与前线基地。"),
        ("DHGE_PAR_river_merchant_fleet", "export", 14, 6, ["DHGE_PAR_parana_iron_foundry"], [],
         "add_equipment_to_stockpile = { type = convoy_1 amount = 45 producer = PAR }\n301 = { add_building_construction = { type = dockyard level = 1 instant_build = yes } }",
         "State Merchant Fleet (FLOMERES)", "Launch a sovereign Paraguayan river-ocean freighter fleet freeing exports from foreign shipping cartels.",
         "创立国家商船队FLOMERES", "组建直属巴拉圭国旗的河海联运商船队，摆脱外国航运巨头对拉普拉塔出口运费的卡脖子。"),
        ("DHGE_PAR_plata_industrial_model", "ind", 13, 7, ["DHGE_PAR_chaco_mennonite_breadbasket", "DHGE_PAR_river_merchant_fleet"], [],
         "add_research_slot = 1\nadd_ideas = DHGE_v540_par_plata_miracle",
         "Autonomous Engine of the Plata", "Establish Paraguay as a self-reliant agro-industrial and river-trade hub in the Southern Cone.",
         "拉普拉塔自主工业典范", "将巴拉圭锻造为兼具稳固农牧出口、本土钢电军工与主权航运网的南锥体枢纽强国。"),

        # Branch 4: Southern Cone Diplomacy (8 focuses, x=16)
        ("DHGE_PAR_plata_diplomacy", "dip", 16, 0, [], [],
         "country_event = { id = DHGE_v540_par.12 days = 1 }\nadd_political_power = 60",
         "Diplomacy of the Río de la Plata", "Navigate carefully between Argentina's river leverage and Brazil's growing eastern frontier.",
         "拉普拉塔流域平衡外交", "在阿根廷的河口航运影响力与巴西的东进战略之间展开精密周旋，为巴拉圭赢得最大战略回旋空间。"),
        ("DHGE_PAR_buenos_aires_entente", "coop", 16, 1, ["DHGE_PAR_plata_diplomacy"], [],
         "if = { limit = { country_exists = ARG } ARG = { add_opinion_modifier = { target = PAR modifier = large_increase } } }\nadd_political_power = 50",
         "Saavedra Lamas River Accord", "Coordinate Chaco peace diplomacy and Paraná trade tariffs with Buenos Aires.",
         "萨维德拉·拉马斯流域协定", "借助阿根廷外长萨维德拉·拉马斯的外交支持，确保查科和约优势并降低巴拉那河中转关税。"),
        ("DHGE_PAR_rio_asuncion_bridge", "rail", 16, 2, ["DHGE_PAR_buenos_aires_entente"], [],
         "if = { limit = { country_exists = BRA } BRA = { add_opinion_modifier = { target = PAR modifier = large_increase } } }\n301 = { add_building_construction = { type = infrastructure level = 1 instant_build = yes } }",
         "Asunción–Rio de Janeiro Corridor", "Secure Brazilian port access at Santos to balance Argentine control over the Plata estuary.",
         "亚松森—里约热内卢走廊", "与巴西达成桑托斯自由港过境协定，开辟第二条大西洋出海通道以制衡单一邻国封锁。"),
        ("DHGE_PAR_pan_american_solidarity", "demo", 16, 3, ["DHGE_PAR_rio_asuncion_bridge"], [],
         "if = { limit = { country_exists = USA } USA = { add_opinion_modifier = { target = PAR modifier = large_increase } } }\nadd_offsite_building = { type = industrial_complex level = 1 }",
         "Good Neighbor Hemispheric Accord", "Align with the Pan-American security pact to receive Lend-Lease aircraft and coastal-river craft.",
         "睦邻泛美安全协定", "加入泛美防务协调框架，争取美国租借法案教练机、无线电设备与公路工程援建。"),
        ("DHGE_PAR_montevideo_river_union", "export", 16, 4, ["DHGE_PAR_pan_american_solidarity"], [],
         "if = { limit = { country_exists = URG } URG = { add_opinion_modifier = { target = PAR modifier = large_increase } } }\nadd_stability = 0.04",
         "Montevideo Free-Port Partnership", "Negotiate customs-free warehousing at Montevideo for Paraguayan beef and cotton.",
         "蒙得维的亚自由港合作", "与乌拉圭签署蒙得维的亚免税保税仓协定，打通面向欧洲与北美的快捷出口枢纽。"),
        ("DHGE_PAR_chaco_permanent_border", "const", 16, 5, ["DHGE_PAR_montevideo_river_union"], [],
         "if = { limit = { owns_state = 688 } 688 = { add_core_of = PAR } }\nif = { limit = { owns_state = 1040 } 1040 = { add_core_of = PAR } }\nadd_stability = 0.05",
         "Ratify the Chaco Permanent Frontier", "Legally integrate liberated Gran Chaco provinces into Paraguay's permanent administrative map.",
         "永久确立大查科国界", "通过泛美仲裁条约与行政建制彻底稳固大查科领土法理，将查科各省整合为巴拉圭核心领土。"),
        ("DHGE_PAR_southern_cone_shield", "def", 16, 6, ["DHGE_PAR_chaco_permanent_border"], [],
         "set_rule = { can_create_factions = yes }\narmy_experience = 30\nadd_war_support = 0.05",
         "Southern Cone Mutual Defense", "Establish a sovereign Paraguayan regional defense doctrine safeguarding the interior basin.",
         "南锥体共同防务机制", "确立巴拉圭作为南美内陆战略支点的独立防务体系，并解锁自主组建地区同盟的权限。"),
        ("DHGE_PAR_guarani_sovereignty", "pol", 16, 7, ["DHGE_PAR_southern_cone_shield"], [],
         "add_political_power = 120\nadd_stability = 0.06\nadd_ideas = DHGE_v540_par_guarani_pride",
         "Unconquered Guaraní Republic", "Ensure Paraguay enters the postwar world undefeated, prosperous, and respected across the Americas.",
         "不屈的瓜拉尼共和国", "以查科战功、现代财政与独立流域外交为基石，让巴拉圭以昂扬姿态迈入战后美洲新秩序。"),
    ]
    assert len(nodes) == 44, len(nodes)
    return make_focus_tree("DHGE_PAR_chaco_tree", "PAR", nodes, loc_en, loc_cn)


def build_events(loc_en: dict[str, str], loc_cn: dict[str, str]) -> str:
    ev_specs = [
        # 12 BOL events
        ("DHGE_v540_bol.1", "Chaco High Command Convened in La Paz", "拉巴斯查科最高统帅部成立",
         "With Paraguayan columns probing Fortín Saavedra, La Paz centralizes logistics and frontline command for a decisive campaign.",
         "随着巴拉圭前锋逼近萨维德拉要塞，拉巴斯决定统一全国兵员、高原运输与查科前线指挥权以扭转战局。", "Press the offensive", "全力推进查科战线", "add_war_support = 0.04"),
        ("DHGE_v540_bol.2", "General Hans Kundt Returns to the Front", "汉斯·孔特将军重掌前线",
         "Veteran Prussian instructor Hans Kundt assumes direct command of the Chaco assault divisions, promising a swift breakthrough.",
         "曾长期训练玻利维亚陆军的普鲁士将领汉斯·孔特重返查科前线，誓言以集中炮火正面撕开巴拉圭防线。", "Trust Prussian discipline", "信任普鲁士铁纪", "army_experience = 15"),
        ("DHGE_v540_bol.3", "Peñaranda & Bilbao Rioja Reshape Field Tactics", "佩尼亚兰达与毕尔巴鄂革新战法",
         "Bolivian field officers abandon rigid frontal charges in favor of mobile water-line defense and reconnaissance patrols.",
         "玻利维亚本土少壮将领摒弃僵化正面强攻，改采机动防线、侦察小队与水井封锁战术稳住战线。", "Adapt to the Green Hell", "适应绿色地狱战法", "army_experience = 15"),
        ("DHGE_v540_bol.4", "The Stand at Villa Montes", "维拉蒙特斯保卫战",
         "Dug into the Andean foothills protecting the Santa Cruz oil belt, Bolivian artillery halts the enemy's westernmost advance.",
         "依托安第斯东麓构筑的维拉蒙特斯重炮防线顽强顶住猛攻，成功护住玻利维亚命脉圣克鲁斯油田。", "Hold the oil foothills", "死守油田门户", "add_stability = 0.04"),
        ("DHGE_v540_bol.5", "The Chaco Generation Returns Home", "查科一代老兵凯旋与反思",
         "Survivors of the desert trenches return to La Paz determined never again to tolerate corrupt pre-war oligarchic rule.",
         "历经查科荒漠血战洗礼的数万老兵重返拉巴斯，掀起席卷全国的反寡头与社会改革政治浪潮。", "Hear the veterans' call", "倾听老兵改革呼声", "add_political_power = 40"),
        ("DHGE_v540_bol.6", "The Corralito of Villa Montes", "维拉蒙特斯围宫政变危机",
         "Friction between President Salamanca and the army explodes into a constitutional showdown over Bolivia's future.",
         "萨拉曼卡总统与前线将领的矛盾彻底爆发，拉巴斯政坛进入宪政与军政重洗牌的关键节点。", "Chart Bolivia's destiny", "抉择国家未来", "add_political_power = 30"),
        ("DHGE_v540_bol.7", "Military Socialism Proclaimed", "军事社会主义宣言发布",
         "Colonels David Toro and Germán Busch proclaim a state-socialist republic promising labor rights and resource sovereignty.",
         "戴维·托罗与赫尔曼·布施宣布建立军事社会主义政府，誓言保障劳工权益并收回战略油矿主权。", "For the social republic", "建设社会共和国", "add_stability = 0.03"),
        ("DHGE_v540_bol.8", "Concordancia Parliamentary Restoration", "协和联盟恢复议会秩序",
         "Traditional constitutional parties form the Concordancia pact to reassure tin investors and international creditors.",
         "传统宪政政党组成协和内阁，宣布维护议会法制与外资信用以重启锡矿与基础设施融资。", "Restore fiscal stability", "稳固宪政与财政", "add_stability = 0.03"),
        ("DHGE_v540_bol.9", "Nationalist Vanguard Takes the Helm", "民族主义革命先锋执政",
         "A disciplined coalition of reformist officers and nationalist intellectuals pledges to break foreign economic tutelage.",
         "改革派军官与民族主义知识分子结成强硬同盟，誓言打破外国资本垄断并推动工业自主。", "Sovereignty above all", "国家主权至上", "add_war_support = 0.04"),
        ("DHGE_v540_bol.10", "Standard Oil Expropriated — YPFB Born", "美孚特许区国有化与YPFB诞生",
         "Bolivia shocks Wall Street by nationalizing Standard Oil's Santa Cruz concessions and creating YPFB — Latin America's pioneering state oil firm.",
         "玻利维亚宣布没收美孚石油在圣克鲁斯的矿区并成立国有石油公司YPFB，震撼华尔街并成为拉美能源国有化先驱。", "Our oil belongs to Bolivia", "玻利维亚石油归玻利维亚", "add_political_power = 50"),
        ("DHGE_v540_bol.11", "New Charter of the Bolivian Republic", "玻利维亚新共和国宪章颁布",
         "From La Paz to Santa Cruz, delegates sign the modern charter uniting Altiplano industry and eastern lowlands.",
         "来自高原与东部平原的代表齐聚拉巴斯签署新宪章，宣告玻利维亚迈入统一工业化时代。", "Long live the Republic", "共和国万岁", "add_stability = 0.05"),
        ("DHGE_v540_bol.12", "La Paz Reopens the Pacific Corridor Debate", "拉巴斯重开太平洋出海口外交议程",
         "Bolivian envoys present formal memoranda across South American capitals calling for sovereign access to the Pacific.",
         "玻利维亚外交使团向南美各国递交照会，正式重申恢复太平洋主权出海口与区域铁路互联的历史诉求。", "Seek the ocean horizon", "眺望太平洋海岸", "add_political_power = 35"),

        # 12 PAR events
        ("DHGE_v540_par.1", "Estigarribia Takes the Field", "埃斯蒂加里维亚挂帅出征",
         "Asunción places full faith in José Félix Estigarribia's mastery of Chaco terrain and flexible mobile columns.",
         "亚松森将全国陆军托付给深谙查科地理的埃斯蒂加里维亚，依托灵活轻步兵纵队迎战强敌。", "Victory or death in the Chaco", "查科决胜", "add_war_support = 0.04"),
        ("DHGE_v540_par.2", "The Corralito Flanking Doctrine", "科拉利托林间包抄战法成熟",
         "Paraguayan macheteros cut invisible trails through thorn scrub to sever enemy water supplies and trap whole brigades.",
         "巴拉圭工兵与侦察连在荆棘灌木丛中开辟隐蔽小道，频频切断敌军水源并完成经典围歼。", "Outmaneuver them all", "以巧破力", "army_experience = 15"),
        ("DHGE_v540_par.3", "Nanawa Stands Unbroken", "纳纳瓦防线屹立不倒",
         "Wave after wave of artillery and tanks breaks against Paraguayan trenches at Nanawa — dubbed the Verdun of South America.",
         "敌军坦克与重炮接连猛扑纳纳瓦防线，均在巴拉圭将士的顽强抵抗下折戟沉沙，赢得南美凡尔登之名。", "They shall not pass", "绝不后退一步", "army_experience = 15"),
        ("DHGE_v540_par.4", "Encirclement at Campo Vía", "坎波维亚大捷震动南美",
         "Two full enemy divisions lay down their arms inside Estigarribia's pocket, showering Paraguay with rifles, trucks, and guns.",
         "埃斯蒂加里维亚在坎波维亚干净利落合围敌军两个主力师，缴获海量步枪、火炮与卡车彻底扭转战局。", "Sound the bells of Asunción", "敲响亚松森凯旋钟声", "add_stability = 0.05"),
        ("DHGE_v540_par.5", "Gran Chaco Armistice Celebrated", "大查科停战与凯旋大阅兵",
         "Veterans march through Asunción beneath banners proclaiming Paraguay's survival and sovereignty over the Gran Chaco.",
         "查科将士高举战旗在亚松森举行盛大凯旋阅兵，全国民众欢呼大查科主权尘埃落定。", "Honor the Chaco heroes", "致敬查科英雄", "add_political_power = 45"),
        ("DHGE_v540_par.6", "Storm Clouds Over Asunción", "亚松森战后政局风云突变",
         "Demobilized officers clash with traditional Liberal politicians over pensions, land reform, and the spoils of victory.",
         "战后复员军官团与传统自由派政客在老兵抚恤、土改和财政紧缩问题上分歧激化，政局一触即发。", "Decide Paraguay's course", "抉择巴拉圭前途", "add_political_power = 30"),
        ("DHGE_v540_par.7", "The February Revolution Triumphs", "1936年二月革命胜利",
         "Colonel Rafael Franco assumes the presidency amid cheering veteran crowds, launching land redistribution and labor laws.",
         "拉斐尔·佛朗哥在老兵与市民欢呼声中出任总统，宣布启动土改、八小时工作制与民族复兴大计。", "Forward the February Revolution", "推进二月革命", "add_stability = 0.03"),
        ("DHGE_v540_par.8", "Liberal Constitutionalists Hold Firm", "自由派宪政政府稳住局势",
         "Eusebio Ayala and Marshal Estigarribia rally moderate officers to preserve parliamentary governance and river commerce.",
         "尤塞比奥·阿亚拉与埃斯蒂加里维亚稳住温和派军官，确保宪法政府延续并重启河运外贸繁荣。", "Defend constitutional rule", "维护宪政体制", "add_stability = 0.03"),
        ("DHGE_v540_par.9", "Morínigo Establishes Nationalist Rule", "莫里尼戈建立民族主义军政",
         "General Higinio Morínigo consolidates power with the armed forces, prioritizing internal order and state-directed industry.",
         "伊希尼奥·莫里尼戈将军依托陆军整肃政坛，建立强力中央秩序并推行国家主导型工业建设。", "Order and discipline", "秩序与纪律", "add_war_support = 0.04"),
        ("DHGE_v540_par.10", "The 1940 Charter of Modernization", "1940年巴拉圭现代化宪章",
         "Estigarribia's constitutional reform modernizes central administration, public highways, and agrarian credit.",
         "埃斯蒂加里维亚主导的宪制改革强化现代国家行政效能，全面铺开国道公路与农业信贷体系。", "Build a modern nation", "建设现代国家", "add_political_power = 45"),
        ("DHGE_v540_par.11", "Rebirth on the Paraguay River", "巴拉圭河畔的盛世重生",
         "With new highways, a stable Guaraní currency, and thriving river trade, Paraguay stands reborn as a proud Southern Cone pillar.",
         "随着国家公路通车、瓜拉尼新币企稳与河海商船起航，巴拉圭在南锥体重新赢得尊严与繁荣。", "Long live Paraguay", "巴拉圭万岁", "add_stability = 0.05"),
        ("DHGE_v540_par.12", "Asunción Opens Plata Basin Talks", "亚松森启动拉普拉塔流域外交",
         "Paraguayan diplomats open parallel negotiations with Buenos Aires and Rio de Janeiro to guarantee Atlantic trade corridors.",
         "巴拉圭外交官同步与布宜诺斯艾利斯和里约热内卢展开磋商，谋求双线大西洋出海与关税优惠。", "Balance the giants", "纵横南北强邻", "add_political_power = 35"),

        # 6 RAJ BoP & Three-Continent Oil Prelude events
        ("DHGE_v540_three.1", "Viceroy's Emergency Ordinances Enforced", "英属印度总督颁布紧急法令",
         "The Viceroy's executive council consolidates provincial security and imperial defense mobilization across the Raj.",
         "新德里总督府强化紧急安全法令与帝国防务动员，将全印行政与军需体系牢牢掌控在英国王室手中。", "Maintain imperial order", "维持帝国秩序", "add_war_support = 0.04"),
        ("DHGE_v540_three.2", "Swaraj Provincial Assemblies Sweep India", "自治运动席卷印度各省议会",
         "Indian nationalist assemblies surge to unprecedented influence, demanding rapid transfer of fiscal and constitutional sovereignty.",
         "印度民族自治力量在各省议会取得压倒性声势，强力推动财政自主与全印制宪自治进程。", "Advance toward Swaraj", "迈向印度自治", "add_stability = 0.04"),
        ("DHGE_v540_three.3", "Abadan & Persian Oil Concession Renegotiated", "阿巴丹与波斯石油特许权重新谈判",
         "Tehran forces a sweeping revision of Anglo-Persian oil royalties, channeling fresh capital into the Trans-Iranian Railway and military modernization.",
         "德黑兰强硬迫使英波石油公司重新修订特许权分成条款，将巨额石油税款投入纵贯铁路与陆军现代化。", "Oil wealth for Iran", "波斯石油造福本国", "add_political_power = 40"),
        ("DHGE_v540_three.4", "Suez Customs & Sinai Petroleum Accord", "苏伊士关税与西奈石油协定",
         "Cairo asserts stronger administrative leverage over Canal transit revenues and Red Sea oil drilling concessions.",
         "开罗借地缘局势升级强化对苏伊士运河税费与红海西奈油田开发的管控权，大幅充实埃及国库。", "Cairo claims its due", "开罗捍卫运河权益", "add_political_power = 40"),
        ("DHGE_v540_three.5", "East Indies Petroleum & Rubber Mobilization", "东印度石油与橡胶战略动员",
         "Palembang, Balikpapan, and Malaya accelerate refinery and rubber output as tensions rise across the Western Pacific.",
         "随着西太平洋战云密布，巨港、巴厘巴板与马来亚全面加速炼油厂与战略橡胶产区扩产防御。", "Fortify the resource belt", "加固资源产区防线", "add_war_support = 0.04"),
        ("DHGE_v540_three.6", "Latin American Petroleum Sovereignty Wave", "拉丁美洲石油主权浪潮",
         "From PEMEX in Mexico to YPF in Argentina and YPFB in Bolivia, national oil companies redraw hemispheric energy politics.",
         "从墨西哥PEMEX到阿根廷YPF与玻利维亚YPFB，拉美各国国有石油公司联手掀起能源主权独立浪潮。", "Energy fuels independence", "能源驱动国家独立", "add_stability = 0.04"),
    ]
    lines = [
        "# Darkest Hour: Shattered Dawn (v5.4.0) — Chaco War (BOL/PAR), RAJ BoP & Three-Continent Oil Events",
        "add_namespace = DHGE_v540_bol",
        "add_namespace = DHGE_v540_par",
        "add_namespace = DHGE_v540_three",
        "",
    ]
    for eid, en_t, cn_t, en_d, cn_d, en_a, cn_a, eff in ev_specs:
        loc_en[f"{eid}.t"] = en_t
        loc_en[f"{eid}.d"] = en_d
        loc_en[f"{eid}.a"] = en_a
        loc_cn[f"{eid}.t"] = cn_t
        loc_cn[f"{eid}.d"] = cn_d
        loc_cn[f"{eid}.a"] = cn_a
        lines.extend([
            "country_event = {",
            f"\tid = {eid}",
            f"\ttitle = {eid}.t",
            f"\tdesc = {eid}.d",
            "\tpicture = GFX_report_event_generic_sign_treaty1",
            "\tis_triggered_only = yes",
            "\toption = {",
            f"\t\tname = {eid}.a",
            f"\t\t{eff}",
            "\t}",
            "}",
            "",
        ])
    return "\n".join(lines)


def build_raj_bop_and_decisions(loc_en: dict[str, str], loc_cn: dict[str, str]) -> tuple[str, str, str, str]:
    bop_txt = """# Darkest Hour: Shattered Dawn (v5.4.0) — British India (RAJ) Balance of Power
# Left: Crown Viceroy Authority | Right: Swaraj Independence Front
DHGE_bop_RAJ = {
	initial_value = -0.10
	left_side = DHGE_bop_RAJ_left
	right_side = DHGE_bop_RAJ_right
	decision_category = DHGE_bop_RAJ_cat

	range = {
		id = DHGE_bop_RAJ_mid
		min = -0.15
		max = 0.15
		modifier = {
			political_power_gain = 0.06
			stability_factor = 0.04
			industrial_capacity_factory = 0.04
		}
	}

	side = {
		id = DHGE_bop_RAJ_left
		icon = GFX_DHGE_bop_ENG_crown

		range = {
			id = DHGE_bop_RAJ_left_extreme
			min = -1.0
			max = -0.75
			modifier = {
				army_org_factor = 0.10
				production_speed_arms_factory_factor = 0.12
				command_power_gain_mult = 0.15
				stability_factor = -0.06
			}
			on_activate = {
				if = {
					limit = { NOT = { has_country_flag = DHGE_bop_RAJ_lex_fired } }
					set_country_flag = { flag = DHGE_bop_RAJ_lex_fired days = 365 value = 1 }
					country_event = { id = DHGE_v540_three.1 days = 1 }
				}
			}
		}
		range = {
			id = DHGE_bop_RAJ_left_high
			min = -0.75
			max = -0.45
			modifier = {
				army_org_factor = 0.06
				production_speed_arms_factory_factor = 0.08
				command_power_gain_mult = 0.08
			}
		}
		range = {
			id = DHGE_bop_RAJ_left_low
			min = -0.45
			max = -0.15
			modifier = {
				army_org_factor = 0.03
				production_speed_arms_factory_factor = 0.04
			}
		}
	}

	side = {
		id = DHGE_bop_RAJ_right
		icon = GFX_DHGE_bop_FRA_popular

		range = {
			id = DHGE_bop_RAJ_right_low
			min = 0.15
			max = 0.45
			modifier = {
				production_speed_industrial_complex_factor = 0.05
				stability_factor = 0.03
			}
		}
		range = {
			id = DHGE_bop_RAJ_right_high
			min = 0.45
			max = 0.75
			modifier = {
				production_speed_industrial_complex_factor = 0.10
				consumer_goods_factor = -0.04
				stability_factor = 0.06
			}
		}
		range = {
			id = DHGE_bop_RAJ_right_extreme
			min = 0.75
			max = 1.0
			modifier = {
				production_speed_industrial_complex_factor = 0.14
				consumer_goods_factor = -0.06
				monthly_population = 0.10
				stability_factor = 0.08
				autonomy_gain = 0.6
			}
			on_activate = {
				if = {
					limit = { NOT = { has_country_flag = DHGE_bop_RAJ_rex_fired } }
					set_country_flag = { flag = DHGE_bop_RAJ_rex_fired days = 365 value = 1 }
					country_event = { id = DHGE_v540_three.2 days = 1 }
				}
			}
		}
	}
}
"""
    cat_txt = """# Darkest Hour: Shattered Dawn (v5.4.0) — RAJ BoP & Three-Continent Oil Prelude Categories
DHGE_bop_RAJ_cat = {
	icon = GFX_decision_category_generic_political_actions
	allowed = { original_tag = RAJ }
	visible = { has_power_balance = { id = DHGE_bop_RAJ } }
}

DHGE_v540_oil_prelude_cat = {
	icon = GFX_decision_category_generic_prospect_for_resources
	allowed = {
		OR = {
			original_tag = PER
			original_tag = EGY
			original_tag = TUR
			original_tag = INS
			original_tag = SIA
			original_tag = PHI
			original_tag = BOL
			original_tag = PAR
			original_tag = BRA
			original_tag = ARG
			original_tag = MEX
		}
	}
	visible = {
		NOT = { has_country_flag = DH_Country_Optimised }
	}
}
"""
    dec_txt = """# Darkest Hour: Shattered Dawn (v5.4.0) — RAJ BoP & Three-Continent Oil Prelude Decisions
DHGE_bop_RAJ_cat = {
	DHGE_v540_raj_viceroy_council_dec = {
		icon = generic_political_discourse
		cost = 35
		days_re_enable = 180
		available = { has_power_balance = { id = DHGE_bop_RAJ } }
		complete_effect = {
			add_power_balance_value = { id = DHGE_bop_RAJ value = -0.15 }
			army_experience = 10
		}
		ai_will_do = { base = 4 modifier = { factor = 0 is_historical_focus_on = no } }
	}
	DHGE_v540_raj_swaraj_provincial_dec = {
		icon = generic_political_discourse
		cost = 35
		days_re_enable = 180
		available = { has_power_balance = { id = DHGE_bop_RAJ } }
		complete_effect = {
			add_power_balance_value = { id = DHGE_bop_RAJ value = 0.15 }
			add_stability = 0.03
		}
		ai_will_do = { base = 6 }
	}
}

DHGE_v540_oil_prelude_cat = {
	DHGE_v540_per_abadan_royalties_dec = {
		icon = oil
		allowed = { original_tag = PER }
		visible = { NOT = { has_country_flag = DHGE_v540_per_oil_done } }
		cost = 40
		fire_only_once = yes
		complete_effect = {
			set_country_flag = DHGE_v540_per_oil_done
			country_event = { id = DHGE_v540_three.3 days = 1 }
			413 = { add_resource = { type = oil amount = 10 } }
		}
		ai_will_do = { base = 10 }
	}
	DHGE_v540_egy_suez_oil_dec = {
		icon = oil
		allowed = { original_tag = EGY }
		visible = { NOT = { has_country_flag = DHGE_v540_egy_oil_done } }
		cost = 40
		fire_only_once = yes
		complete_effect = {
			set_country_flag = DHGE_v540_egy_oil_done
			country_event = { id = DHGE_v540_three.4 days = 1 }
			446 = { add_extra_state_shared_building_slots = 1 add_building_construction = { type = fuel_silo level = 1 instant_build = yes } }
		}
		ai_will_do = { base = 10 }
	}
	DHGE_v540_tur_mosul_royalty_dec = {
		icon = oil
		allowed = { original_tag = TUR }
		visible = { NOT = { has_country_flag = DHGE_v540_tur_oil_done } }
		cost = 40
		fire_only_once = yes
		complete_effect = {
			set_country_flag = DHGE_v540_tur_oil_done
			add_offsite_building = { type = industrial_complex level = 1 }
			add_fuel = 15000
		}
		ai_will_do = { base = 10 }
	}
	DHGE_v540_sea_oil_rubber_dec = {
		icon = oil
		allowed = { OR = { original_tag = INS original_tag = SIA original_tag = PHI } }
		visible = { NOT = { has_country_flag = DHGE_v540_sea_oil_done } }
		cost = 40
		fire_only_once = yes
		complete_effect = {
			set_country_flag = DHGE_v540_sea_oil_done
			country_event = { id = DHGE_v540_three.5 days = 1 }
			capital_scope = { add_extra_state_shared_building_slots = 1 add_building_construction = { type = industrial_complex level = 1 instant_build = yes } }
		}
		ai_will_do = { base = 10 }
	}
	DHGE_v540_latam_oil_sovereignty_dec = {
		icon = oil
		allowed = { OR = { original_tag = BOL original_tag = PAR original_tag = BRA original_tag = ARG original_tag = MEX } }
		visible = { NOT = { has_country_flag = DHGE_v540_latam_oil_done } }
		cost = 40
		fire_only_once = yes
		complete_effect = {
			set_country_flag = DHGE_v540_latam_oil_done
			country_event = { id = DHGE_v540_three.6 days = 1 }
			capital_scope = { add_resource = { type = oil amount = 6 } add_building_construction = { type = fuel_silo level = 1 instant_build = yes } }
		}
		ai_will_do = { base = 10 }
	}
}
"""
    oa_txt = """# Darkest Hour: Shattered Dawn (v5.4.0) — RAJ Balance of Power Startup Initialization
on_actions = {
	on_startup = {
		effect = {
			if = {
				limit = { country_exists = RAJ }
				RAJ = {
					if = {
						limit = { NOT = { has_power_balance = { id = DHGE_bop_RAJ } } }
						set_power_balance = {
							id = DHGE_bop_RAJ
							set_value = -0.10
						}
					}
				}
			}
		}
	}
}
"""
    loc_en.update({
        "DHGE_bop_RAJ": "Viceroy Authority vs. Swaraj Front",
        "DHGE_bop_RAJ_left": "Crown Viceroy Authority",
        "DHGE_bop_RAJ_right": "Swaraj Independence Front",
        "DHGE_bop_RAJ_mid": "Constitutional Dyarchy Equilibrium",
        "DHGE_bop_RAJ_left_low": "Imperial Administrative Primacy",
        "DHGE_bop_RAJ_left_high": "Viceroy Executive Rule",
        "DHGE_bop_RAJ_left_extreme": "Crown Emergency Ordinances",
        "DHGE_bop_RAJ_right_low": "Provincial Autonomy Momentum",
        "DHGE_bop_RAJ_right_high": "All-India Swaraj Ascendant",
        "DHGE_bop_RAJ_right_extreme": "Sovereign Constituent Mandate",
        "DHGE_bop_RAJ_cat": "British India — Power Balance",
        "DHGE_bop_RAJ_cat_desc": "Balance Imperial Viceroy executive command against the surging Indian Swaraj constitutional movement.",
        "DHGE_v540_raj_viceroy_council_dec": "Reinforce Viceroy's Executive Council",
        "DHGE_v540_raj_viceroy_council_dec_desc": "Strengthen British administrative authority and Indian Army headquarters readiness.",
        "DHGE_v540_raj_swaraj_provincial_dec": "Empower Provincial Swaraj Ministries",
        "DHGE_v540_raj_swaraj_provincial_dec_desc": "Expand Indian provincial cabinet authority to boost civilian growth and self-rule.",
        "DHGE_v540_oil_prelude_cat": "Three-Continent Strategic Oil & Resources",
        "DHGE_v540_oil_prelude_cat_desc": "Assert national control over petroleum concessions, royalties, and strategic commodity exports across Latin America, MENA, and Southeast Asia.",
        "DHGE_v540_per_abadan_royalties_dec": "Renegotiate Abadan Oil Royalties",
        "DHGE_v540_per_abadan_royalties_dec_desc": "Revise the Anglo-Persian concession to increase Tehran's petroleum revenues and crude output.",
        "DHGE_v540_egy_suez_oil_dec": "Assert Suez Customs & Sinai Oil Rights",
        "DHGE_v540_egy_suez_oil_dec_desc": "Expand Egyptian oversight over Canal transit revenues and Sinai oil storage.",
        "DHGE_v540_tur_mosul_royalty_dec": "Collect Mosul Oil Treaty Royalties",
        "DHGE_v540_tur_mosul_royalty_dec_desc": "Channel treaty oil payments into Turkish industrial and fuel reserves.",
        "DHGE_v540_sea_oil_rubber_dec": "Mobilize Southeast Asian Oil & Rubber",
        "DHGE_v540_sea_oil_rubber_dec_desc": "Fortify and expand strategic petroleum and rubber production ahead of Pacific conflict.",
        "DHGE_v540_latam_oil_sovereignty_dec": "Advance National Petroleum Sovereignty",
        "DHGE_v540_latam_oil_sovereignty_dec_desc": "Empower state oil companies to expand domestic drilling and fuel storage across Latin America.",
    })
    loc_cn.update({
        "DHGE_bop_RAJ": "总督威权 ↔ 全印自治阵线",
        "DHGE_bop_RAJ_left": "英王总督威权",
        "DHGE_bop_RAJ_right": "全印自治阵线",
        "DHGE_bop_RAJ_mid": "二元宪制均势",
        "DHGE_bop_RAJ_left_low": "帝国文官主导",
        "DHGE_bop_RAJ_left_high": "总督行政集权",
        "DHGE_bop_RAJ_left_extreme": "王室紧急法令体制",
        "DHGE_bop_RAJ_right_low": "省域自治动能",
        "DHGE_bop_RAJ_right_high": "全印自治运动高涨",
        "DHGE_bop_RAJ_right_extreme": "主权制宪人民授权",
        "DHGE_bop_RAJ_cat": "英属印度：权力平衡",
        "DHGE_bop_RAJ_cat_desc": "在新德里总督府帝国行政权威与风起云涌的印度自治运动之间权衡政治走向。",
        "DHGE_v540_raj_viceroy_council_dec": "强化总督行政委员会权威",
        "DHGE_v540_raj_viceroy_council_dec_desc": "加强帝国文官与英印陆军指挥体系掌控，令天平向总督一侧倾斜。",
        "DHGE_v540_raj_swaraj_provincial_dec": "扩大印度各省自治内阁权限",
        "DHGE_v540_raj_swaraj_provincial_dec_desc": "向各省自治政府下放财政与民用基建权，推动全印自治进程。",
        "DHGE_v540_oil_prelude_cat": "三大洲战略石油与矿产前传",
        "DHGE_v540_oil_prelude_cat_desc": "在拉丁美洲、中东与东南亚打响战前能源主权、石油特许税与战略资源动员争夺战。",
        "DHGE_v540_per_abadan_royalties_dec": "重谈阿巴丹石油特许权分成",
        "DHGE_v540_per_abadan_royalties_dec_desc": "迫使英波石油公司修订旧约，扩大德黑兰石油收益与胡齐斯坦原油产能。",
        "DHGE_v540_egy_suez_oil_dec": "强化苏伊士关税与西奈油权",
        "DHGE_v540_egy_suez_oil_dec_desc": "拓展埃及在运河税费与红海西奈储油设施方面的主权收益。",
        "DHGE_v540_tur_mosul_royalty_dec": "追索摩苏尔石油条约分成",
        "DHGE_v540_tur_mosul_royalty_dec_desc": "将摩苏尔石油分成收益转化为土耳其工业产能与燃油储备。",
        "DHGE_v540_sea_oil_rubber_dec": "动员东南亚石油与橡胶带",
        "DHGE_v540_sea_oil_rubber_dec_desc": "赶在太平洋战火燃起前扩建并加固东南亚原油与战略橡胶产区。",
        "DHGE_v540_latam_oil_sovereignty_dec": "推进拉美石油主权国有化",
        "DHGE_v540_latam_oil_sovereignty_dec_desc": "扶持拉美各国国有石油企业扩大本土勘探与战略油库建设。",
    })
    return bop_txt, cat_txt, dec_txt, oa_txt


RAID_IDS = ("dhge_v540_raid_chaco_flank", "dhge_v540_raid_abadan_pipeline", "dhge_v540_raid_jungle_depot", "dhge_v540_raid_andean_rail")


def build_raids(loc_en: dict[str, str], loc_cn: dict[str, str]) -> str:
    specs = [
        ("dhge_v540_raid_chaco_flank", "fuel_silo", "GFX_DHGE_bf_raid_target_desert_fuel_dump",
         "GFX_raid_type_icon_dhge_bf_dhge_land_raid_lrdg_desert_depot",
         "Chaco Desert Supply Raid", "Cut enemy water and fuel cisterns deep behind the Chaco frontline.",
         "查科荒漠补给线破袭", "派轻装侦察突击队穿插敌后，焚毁查科荒原储水站与前沿油库。"),
        ("dhge_v540_raid_abadan_pipeline", "synthetic_refinery", "GFX_DHGE_bf_raid_target_workshop_lab",
         "GFX_raid_type_icon_dhge_bf_dhge_land_raid_facility_sabotage",
         "Middle East Oil Pipeline Sabotage", "Infiltrate desert pumping stations to choke enemy refinery throughput.",
         "中东输油管线渗透破袭", "渗透敌方沙漠泵站与炼油设施，瘫痪其战略原油外运与燃油供应。"),
        ("dhge_v540_raid_jungle_depot", "supply_node", "GFX_DHGE_bf_raid_target_rail_viaduct",
         "GFX_raid_type_icon_dhge_bf_dhge_land_raid_partisan_rail",
         "Jungle Supply-Depot Interdiction", "Strike forward jungle railheads and river depots across Southeast Asia or Amazonia.",
         "热带雨林补给枢纽奇袭", "突袭东南亚或亚马逊前线铁路与河运兵站，重创敌方丛林集群后勤。"),
        ("dhge_v540_raid_andean_rail", "infrastructure", "GFX_DHGE_bf_raid_target_rail_viaduct",
         "GFX_raid_type_icon_dhge_bf_dhge_land_raid_partisan_rail",
         "Andean Mountain Rail Commando Raid", "Blast high-altitude rail bridges and mineral transport lines in mountain theaters.",
         "安第斯高山铁路突击", "由精锐山地突击队爆破敌军高山铁路桥与矿产外运干线，迫使其前线失血。"),
    ]
    lines = ["# Darkest Hour: Shattered Dawn (v5.4.0) — 4 Three-Continent Regional Land-Infiltration Raids", "types = {"]
    for rid, btype, ticon, micon, en_t, en_d, cn_t, cn_d in specs:
        loc_en[rid] = en_t
        loc_en[f"{rid}_desc"] = en_d
        loc_en[f"{rid}_fail_tt"] = "The regional infiltration column was intercepted and forced to withdraw."
        loc_cn[rid] = cn_t
        loc_cn[f"{rid}_desc"] = cn_d
        loc_cn[f"{rid}_fail_tt"] = "地区渗透突击队遭到敌方警戒部队拦截，被迫撤出目标区域。"
        lines.append(f"""\t{rid} = {{
\t\tcategory = dhge_land_infiltration_raids
\t\tdays_to_prepare = 45
\t\tdays_re_enable = 240
\t\tspeed_multiplier = 9
\t\tmax_distance = 18
\t\tcommand_power = 20
\t\tai_min_success_chance = 0.65
\t\tai_will_do = {{
\t\t\tbase = 1
\t\t\tmodifier = {{ factor = 0 has_war = no }}
\t\t\tmodifier = {{ factor = 0 NOT = {{ has_war_with = FROM }} }}
\t\t\tmodifier = {{ factor = 0 command_power < 60 }}
\t\t}}
\t\tallowed = {{ has_dlc = "Gotterdammerung" }}
\t\tvisible = {{ }}
\t\tshow_target = {{
\t\t\tNOT = {{ is_in_faction_with = FROM }}
\t\t\tvar:target_state = {{ NOT = {{ is_controlled_by = ROOT }} is_controlled_by = FROM {btype} > 0 }}
\t\t}}
\t\tavailable = {{
\t\t\thas_war_with = FROM
\t\t\tvar:target_state = {{ is_controlled_by = FROM {btype} > 0 }}
\t\t}}
\t\tlaunchable = {{
\t\t\thas_war_with = FROM
\t\t\tvar:target_state = {{ is_controlled_by = FROM {btype} > 0 }}
\t\t}}
\t\ttarget_type = {{ state = {{ {btype} > 0 }} }}
\t\ttarget_icon = {ticon}
\t\tcustom_map_icon = {micon}
\t\tlaunch_sound = raid_land_launchable_sound
\t\tarrow = {{ type = land }}
\t\tunit_model = {{ entity = motorized_vehicle_entity }}
\t\tstarting_point = {{ building_types = {{ supply_node }} allow_faction_buildings = yes }}
\t\tunit_requirements = {{ battalion_types = {{ infantry = {{ min = 3 }} }} }}
\t\tunit_requirements = {{ battalion_types = {{ mountaineers = {{ min = 2 }} }} }}
\t\tsuccess_factors = {{
\t\t\tsuccess = {{
\t\t\t\tbase = 0.55
\t\t\t\texperience = {{ weight = 0.25 start_weight = -0.20 reference = 1.0 }}
\t\t\t\torganisation = {{ weight = 0.10 start_weight = -0.10 reference = 100 }}
\t\t\t\tstrength = {{ weight = 0.10 start_weight = -0.10 reference = 1 }}
\t\t\t\tenemy_units = {{ reference = 4 weight = -0.35 }}
\t\t\t\tintel = {{ weight = 0.20 reference = 100 }}
\t\t\t}}
\t\t\tcritical = {{ base = 0.15 }}
\t\t}}
\t\tsuccess_levels = {{
\t\t\tfailure = {{
\t\t\t\tactor_effects = {{ raid_damage_units = {{ org_damage = 28 str_damage = 10 }} raid_add_unit_experience = 0.05 }}
\t\t\t\tvictim_effects = {{ var:target_state = {{ custom_effect_tooltip = {rid}_fail_tt }} }}
\t\t\t\tvisual_effect = {{ entity = "raid_failed_entity" animation = "attack" }}
\t\t\t}}
\t\t\tlimited_success = {{
\t\t\t\tactor_effects = {{ raid_damage_units = {{ org_damage = 16 str_damage = 5 }} raid_add_unit_experience = 0.10 var:actor_country = {{ army_experience = 8 }} }}
\t\t\t\tvictim_effects = {{ var:target_state = {{ if = {{ limit = {{ {btype} > 0 }} damage_building = {{ type = {btype} damage = 0.40 }} }} }} }}
\t\t\t\tvisual_effect = {{ entity = "air_raids_2_limited_success_entity" animation = "attack" }}
\t\t\t}}
\t\t\tsuccess = {{
\t\t\t\tactor_effects = {{ raid_damage_units = {{ org_damage = 10 str_damage = 3 }} raid_add_unit_experience = 0.18 var:actor_country = {{ army_experience = 14 add_war_support = 0.02 }} }}
\t\t\t\tvictim_effects = {{ var:target_state = {{ if = {{ limit = {{ {btype} > 0 }} damage_building = {{ type = {btype} damage = 0.75 }} }} }} }}
\t\t\t\tvisual_effect = {{ entity = "air_raids_3_success_entity" animation = "attack" }}
\t\t\t}}
\t\t\tcritical_success = {{
\t\t\t\tactor_effects = {{ raid_damage_units = {{ org_damage = 5 str_damage = 1 }} raid_add_unit_experience = 0.25 var:actor_country = {{ army_experience = 22 add_war_support = 0.04 }} }}
\t\t\t\tvictim_effects = {{ var:target_state = {{ if = {{ limit = {{ {btype} > 0 }} damage_building = {{ type = {btype} damage = 1.0 }} }} }} }}
\t\t\t\tvisual_effect = {{ entity = "air_raids_4_critical_success_entity" animation = "attack" }}
\t\t\t}}
\t\t}}
\t}}""")
    lines.append("}")
    return "\n".join(lines) + "\n"


def build_ideas(loc_en: dict[str, str], loc_cn: dict[str, str]) -> str:
    ideas_specs = [
        ("DHGE_v540_bol_chaco_mobilization", "Chaco War Mobilization", "查科战时总动员",
         "war_support_factor = 0.08 conscription = 0.015 army_org_factor = 0.05"),
        ("DHGE_v540_bol_german_mission", "Prussian Military Mission", "普鲁士军事顾问团",
         "army_artillery_attack_factor = 0.10 planning_speed = 0.15"),
        ("DHGE_v540_bol_chaco_scouts", "Chaco Mobile Reconnaissance", "查科机动侦察体系",
         "recon_factor = 0.20 army_speed_factor = 0.08 attrition = -0.10"),
        ("DHGE_v540_chaco_water_logistics", "Chaco Water Truck Logistics", "查科运水后勤网",
         "supply_consumption_factor = -0.12 attrition = -0.15"),
        ("DHGE_v540_bol_mil_socialism_idea", "Military Socialism", "军事社会主义体制",
         "production_speed_industrial_complex_factor = 0.10 consumer_goods_factor = -0.04"),
        ("DHGE_v540_bol_rosca_accord", "Concordancia Fiscal Compact", "协和财政协定",
         "trade_opinion_factor = 0.20 production_speed_buildings_factor = 0.08"),
        ("DHGE_v540_bol_mnr_nationalism", "Andean Resource Nationalism", "安第斯资源民族主义",
         "war_support_factor = 0.08 industrial_capacity_factory = 0.08"),
        ("DHGE_v540_bol_busch_code", "Germán Busch Labor Code", "布施劳工与外汇法典",
         "industrial_capacity_factory = 0.08 stability_factor = 0.05"),
        ("DHGE_v540_bol_radepa_discipline", "RADEPA Officer Discipline", "RADEPA军官团铁纪",
         "army_org_factor = 0.08 political_power_gain = 0.10"),
        ("DHGE_v540_bol_andean_powerhouse", "Andean Industrial Heartland", "安第斯工业心脏",
         "industrial_capacity_factory = 0.10 production_speed_buildings_factor = 0.10"),
        ("DHGE_v540_bol_sovereign_andes", "Sovereign Bastion of the Andes", "安第斯主权堡垒",
         "army_core_defence_factor = 0.12 stability_factor = 0.06"),
        ("DHGE_v540_par_chaco_spirit", "Spirit of the Chaco Defenders", "查科卫士之魂",
         "army_core_defence_factor = 0.12 army_org_factor = 0.08 attrition = -0.12"),
        ("DHGE_v540_par_corralito_tactics", "Corralito Flanking Doctrine", "科拉利托包抄战法",
         "army_speed_factor = 0.10 breakthrough_factor = 0.10 recon_factor = 0.15"),
        ("DHGE_v540_par_verdun_of_america", "Verdun of South America", "南美凡尔登防御体系",
         "max_dig_in = 5 army_defence_factor = 0.10"),
        ("DHGE_v540_par_guarani_signals", "Guaraní Radio Encryption", "瓜拉尼语密电通讯",
         "coordination_bonus = 0.12 encryption = 1.5"),
        ("DHGE_v540_par_febrerista_order", "Febrerista Social Republic", "二月革命社会共和国",
         "production_speed_industrial_complex_factor = 0.10 monthly_population = 0.10"),
        ("DHGE_v540_par_liberal_charter", "Liberal Constitutional Order", "自由派宪政秩序",
         "political_power_gain = 0.10 trade_opinion_factor = 0.20"),
        ("DHGE_v540_par_morinigo_state", "Nationalist Military Directorate", "民族主义军政体制",
         "production_speed_arms_factory_factor = 0.10 army_org_factor = 0.06"),
        ("DHGE_v540_par_labor_reform", "Paraguayan Eight-Hour Code", "巴拉圭八小时劳工法",
         "industrial_capacity_factory = 0.08 stability_factor = 0.05"),
        ("DHGE_v540_par_guion_rojo", "Army–Colorado Nationalist Pact", "陆军与红党民族同盟",
         "war_support_factor = 0.08 conscription_factor = 0.10"),
        ("DHGE_v540_par_plata_miracle", "Plata Agro-Industrial Engine", "拉普拉塔工农引擎",
         "industrial_capacity_factory = 0.10 consumer_goods_factor = -0.05"),
        ("DHGE_v540_par_guarani_pride", "Unconquered Guaraní Republic", "不屈的瓜拉尼共和国",
         "army_core_defence_factor = 0.12 army_morale_factor = 0.10"),
        ("DHGE_v540_chaco_industrial_drive", "Chaco Modernization Drive", "查科现代工业攻坚",
         "production_speed_buildings_factor = 0.08 industrial_capacity_factory = 0.06"),
        ("DHGE_v540_chaco_oil_expansion", "Sub-Andean Petroleum Boom", "亚安第斯石油增产潮",
         "fuel_gain_factor = 0.15 local_resources_factor = 0.10"),
        ("DHGE_v540_chaco_air_corps_surge", "High-Altitude Air Expansion", "高原航空队扩建计划",
         "air_training_xp_gain_factor = 0.15 air_accidents_factor = -0.15"),
        ("DHGE_v540_chaco_defense_mobilization", "Border Defense Mobilization", "边疆国防战备动员",
         "army_org_factor = 0.05 production_speed_arms_factory_factor = 0.08"),
    ]
    lines = ["# Darkest Hour: Shattered Dawn (v5.4.0) — Chaco & Three-Continent Ideas", "ideas = {", "\tcountry = {"]
    for iid, en_t, cn_t, mods in ideas_specs:
        loc_en[iid] = en_t
        loc_cn[iid] = cn_t
        lines.append(f"\t\t{iid} = {{")
        lines.append("\t\t\tpicture = generic_morale_bonus")
        lines.append(f"\t\t\tmodifier = {{ {mods} }}")
        lines.append("\t\t}")
    lines.extend(["\t}", "}"])
    return "\n".join(lines) + "\n"


def write_yml(path: Path, lang: str, mapping: dict[str, str]) -> None:
    lines = [f"{lang}:"]
    for k, v in mapping.items():
        safe = v.replace('"', "'")
        lines.append(f' {k}:0 "{safe}"')
    path.write_text("\n".join(lines) + "\n", encoding="utf-8-sig", newline="\n")


def main() -> None:
    loc_en: dict[str, str] = {}
    loc_cn: dict[str, str] = {}

    (MOD / "common/national_focus/DHGE_bol_focus.txt").write_text(build_bol_tree(loc_en, loc_cn), encoding="utf-8", newline="\n")
    (MOD / "common/national_focus/DHGE_par_focus.txt").write_text(build_par_tree(loc_en, loc_cn), encoding="utf-8", newline="\n")
    (MOD / "events/DHGE_v540_three_continents_events.txt").write_text(build_events(loc_en, loc_cn), encoding="utf-8", newline="\n")
    bop_txt, cat_txt, dec_txt, oa_txt = build_raj_bop_and_decisions(loc_en, loc_cn)
    (MOD / "common/bop/DHGE_v540_raj_bop.txt").write_text(bop_txt, encoding="utf-8", newline="\n")
    (MOD / "common/decisions/categories/DHGE_v540_categories.txt").write_text(cat_txt, encoding="utf-8", newline="\n")
    (MOD / "common/decisions/DHGE_v540_three_continents_decisions.txt").write_text(dec_txt, encoding="utf-8", newline="\n")
    (MOD / "common/on_actions/DHGE_v540_on_actions.txt").write_text(oa_txt, encoding="utf-8", newline="\n")
    (MOD / "common/raids/DHGE_v540_regional_raids.txt").write_text(build_raids(loc_en, loc_cn), encoding="utf-8", newline="\n")
    (MOD / "common/ideas/DHGE_v540_ideas.txt").write_text(build_ideas(loc_en, loc_cn), encoding="utf-8", newline="\n")
    # The raid browser reads raid_type_<id>; reuse the raid titles for it.
    for rid in RAID_IDS:
        loc_en[f"raid_type_{rid}"] = loc_en[rid]
        loc_cn[f"raid_type_{rid}"] = loc_cn[rid]

    write_yml(MOD / "localisation/english/DHGE_v540_three_continents_l_english.yml", "l_english", loc_en)
    write_yml(MOD / "localisation/simp_chinese/DHGE_v540_three_continents_l_simp_chinese.yml", "l_simp_chinese", loc_cn)
    print(f"[build_v540_content] Wrote BOL(44f), PAR(44f), RAJ BoP, Oil Prelude, 4 Raids, 30 Events, {len(loc_en)} EN/CN loc keys")


def _cli(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser(description="Generate the v5.4.0 Three Continents content.")
    ap.add_argument(
        "--check",
        action="store_true",
        help="regenerate in memory and compare with the files on disk; writes nothing, exits 1 on any difference",
    )
    args = ap.parse_args(argv)
    if args.check:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from dhge_v630_gencheck import run_check

        return run_check("build_v540_content", main, ROOT)
    main()
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
