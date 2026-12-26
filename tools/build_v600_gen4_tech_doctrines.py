#!/usr/bin/env python3
"""Build v6.0.0 Gen 4 (1974-1980) Solid Techs (12), Equipment (9), Designer Modules (14),
Special Projects (+6 -> 56, 100% enable_equipment_modules), Modern Subdoctrines (+12),
HTD Dual-Mode Presets (+12 -> 114), and Space Race Stage 10-12 (Salyut/Apollo-Soyuz/Space Shuttle)."""
from __future__ import annotations

from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent.parent
MOD = ROOT / "mod"


def build_gen4_techs(loc_en: dict[str, str], loc_cn: dict[str, str]) -> str:
    # 12 solid 1976-1978 Gen 4 technologies across existing folders, EVERY ONE enabling real equipment and/or designer modules!
    txt = """# Darkest Hour: Shattered Dawn (v6.0.0) — Generation 4 (1976-1978) Solid Technologies
# ZERO pure-stat hollow filler: every single technology unlocks real Gen-4 equipment and/or designer modules.
technologies = {
	DHGE_Thermal_FLIR_FCS_1976 = {
		force_use_small_tech_layout = yes
		enable_equipment_modules = {
			dhge_tank_thermal_sight_1976
		}
		category_tanks = { breakthrough = 0.08 hard_attack = 0.08 }
		land_night_attack = 0.12
		dependencies = { DHGE_Laser_Rangefinder_FCS_1967 = 1 }
		research_cost = 3.5
		start_year = 1976
		folder = { name = armour_folder position = { x = 6 y = 37 } }
		categories = { armor cat_medium_armor electronics }
		ai_will_do = { factor = 5.5 modifier = { factor = 0 date < "1975.1.1" } }
	}

	DHGE_Gen4_MBT_1978 = {
		enable_equipments = {
			dhge_mbt_equipment_1978
			dhge_mt_diy_1978
		}
		enable_equipment_modules = {
			dhge_tank_depleted_uranium_apfsds_1978
		}
		category_tanks = { hard_attack = 0.12 breakthrough = 0.12 }
		category_all_armor = { armor_value = 0.12 }
		dependencies = { DHGE_MBT_Composite_1967 = 1 }
		research_cost = 4.0
		start_year = 1978
		folder = { name = armour_folder position = { x = 12 y = 37 } }
		categories = { armor cat_medium_armor }
		ai_will_do = { factor = 6.5 modifier = { factor = 0 date < "1977.1.1" } }
	}

	DHGE_Gen4_Multirole_Fighter_1978 = {
		enable_equipments = {
			dhge_fighter_equipment_1978
			dhge_ftr_diy_1978
		}
		enable_equipment_modules = {
			dhge_air_active_radar_aam_1978
		}
		air_superiority_efficiency = 0.12
		air_agility_factor = 0.10
		dependencies = { DHGE_Variable_Sweep_Fighter_1967 = 1 }
		research_cost = 4.0
		start_year = 1978
		folder = { name = air_light_techs_folder position = { x = 4 y = 39 } }
		categories = { light_air light_fighter jet_technology }
		ai_will_do = { factor = 6.5 modifier = { factor = 0 date < "1977.1.1" } }
	}

	DHGE_Armored_CAS_A10_Su25_1976 = {
		force_use_small_tech_layout = yes
		enable_equipment_modules = {
			dhge_air_30mm_gatling_pod_1976
			dhge_air_agm_maverick_1976
		}
		air_cas_efficiency = 0.14
		ground_attack_factor = 0.12
		dependencies = { DHGE_Laser_Guided_Munitions_1967 = 1 }
		research_cost = 3.5
		start_year = 1976
		folder = { name = air_heavy_techs_folder position = { x = 0 y = 37 } }
		categories = { heavy_air cas_bomber air_equipment }
		ai_will_do = { factor = 5.5 modifier = { factor = 0 date < "1975.1.1" } }
	}

	DHGE_Attack_Heli_Gen3_1976 = {
		enable_equipments = {
			dhge_attack_heli_equipment_1976
		}
		dhge_attack_heli_company = { hard_attack = 0.18 ap_attack = 0.20 breakthrough = 0.14 }
		recon_factor = 0.08
		dependencies = { DHGE_Attack_Heli_Gen2_1967 = 1 }
		research_cost = 3.5
		start_year = 1976
		folder = { name = support_folder position = { x = 37 y = 37 } }
		categories = { support_tech recon_tech }
		ai_will_do = { factor = 5.5 modifier = { factor = 0 date < "1975.1.1" } }
	}

	DHGE_Heavy_MLRS_M270_Smerch_1978 = {
		enable_equipments = {
			dhge_heavy_mlrs_equipment_1978
		}
		motorized_rocket_artillery_battalion = { soft_attack = 0.18 breakthrough = 0.15 }
		dependencies = { DHGE_Precision_MLRS_1967 = 1 }
		research_cost = 3.5
		start_year = 1978
		folder = { name = artillery_folder position = { x = -4 y = 39 } }
		categories = { artillery mot_rockets rocketry }
		ai_will_do = { factor = 5.5 modifier = { factor = 0 date < "1977.1.1" } }
	}

	DHGE_Modular_Infantry_1976 = {
		enable_equipments = {
			dhge_small_arms_equipment_1976
		}
		category_all_infantry = { soft_attack = 0.10 defense = 0.12 breakthrough = 0.08 }
		dependencies = { DHGE_Composite_Body_Armor_1967 = 1 }
		research_cost = 3.5
		start_year = 1976
		folder = { name = infantry_folder position = { x = -4 y = 29 } }
		categories = { infantry_weapons small_arms }
		ai_will_do = { factor = 6.0 modifier = { factor = 0 date < "1975.1.1" } }
	}

	DHGE_Gen4_SSN_SSBN_1978 = {
		enable_equipments = {
			dhge_ssn_equipment_1978
		}
		enable_equipment_modules = {
			dhge_ship_slcm_tomahawk_1978
		}
		submarine = { sub_visibility = -0.10 torpedo_attack = 0.12 }
		dependencies = { DHGE_Gen2_SSN_SSBN_1968 = 1 }
		research_cost = 4.0
		start_year = 1978
		folder = { name = naval_screens_folder position = { x = 9 y = 39 } }
		categories = { naval_equipment ss_tech nuclear }
		ai_will_do = { factor = 5.5 modifier = { factor = 0 date < "1977.1.1" } }
	}

	DHGE_Aegis_VLS_Cruiser_1978 = {
		enable_equipments = {
			dhge_ffg_equipment_1978
		}
		enable_equipment_modules = {
			dhge_ship_vls_mk41_1978
		}
		destroyer = { anti_air_attack = 0.15 lg_attack = 0.12 }
		dependencies = { DHGE_Gen2_SSN_SSBN_1968 = 1 }
		research_cost = 4.0
		start_year = 1978
		folder = { name = naval_screens_folder position = { x = 13 y = 39 } }
		categories = { naval_equipment dd_tech electronics }
		ai_will_do = { factor = 5.5 modifier = { factor = 0 date < "1977.1.1" } }
	}

	DHGE_AWACS_E3_Mainstay_1976 = {
		force_use_small_tech_layout = yes
		enable_equipment_modules = {
			dhge_air_awacs_e3_suite_1976
		}
		air_detection = 0.16
		coordination_bonus = 0.08
		dependencies = { DHGE_AWACS_Microprocessors_1968 = 1 }
		research_cost = 4.0
		start_year = 1976
		folder = { name = electronics_folder position = { x = 6 y = 49 } }
		categories = { electronics radar_tech computing_tech }
		ai_will_do = { factor = 6.0 modifier = { factor = 0 date < "1975.1.1" } }
	}

	DHGE_GPS_Navstar_Glonass_1978 = {
		force_use_small_tech_layout = yes
		enable_equipment_modules = {
			dhge_tank_gps_datalink_1978
		}
		recon_factor = 0.14
		coordination_bonus = 0.08
		spotting_chance = 0.14
		dependencies = { DHGE_Tactical_Recon_Sat_1968 = 1 }
		research_cost = 4.0
		start_year = 1978
		folder = { name = rocketry_folder position = { x = -2 y = 37 } }
		categories = { rocketry electronics radar_tech }
		ai_will_do = { factor = 5.5 modifier = { factor = 0 date < "1977.1.1" } }
	}

	DHGE_SLCM_Cruise_Missiles_1976 = {
		force_use_small_tech_layout = yes
		enable_equipment_modules = {
			dhge_air_alcm_cruise_1976
		}
		air_strategic_bomber_bombing_factor = 0.16
		naval_strike_attack_factor = 0.12
		dependencies = { DHGE_MIRV_Deployment_1968 = 1 }
		research_cost = 4.0
		start_year = 1976
		folder = { name = rocketry_folder position = { x = 7 y = 37 } }
		categories = { rocketry nuclear }
		ai_will_do = { factor = 5.5 modifier = { factor = 0 date < "1975.1.1" } }
	}
}
"""
    tech_loc = [
        ("DHGE_Thermal_FLIR_FCS_1976", "Thermal FLIR Fire Control (1976)",
         "All-weather forward-looking infrared thermal sights and digital ballistic computers enable lethal night armored combat.",
         "热成像FLIR火控系统（1976）", "全天候前视红外热成像仪与数字弹道计算机彻底打破夜战与烟雾遮蔽，大幅提升装甲突击精度。"),
        ("DHGE_Gen4_MBT_1978", "Gen-4 Composite Main Battle Tank (1978)",
         "Third/Fourth-generation composite armor hulls, 120mm/125mm high-pressure guns, and turbine/high-output diesels (M1, Leopard 2, T-80).",
         "四代复合装甲主战坦克（1978）", "融合多层复合装甲、大口径高压滑膛炮与高功重比动力的跨时代主战坦克（M1/豹2/T-80标准）。"),
        ("DHGE_Gen4_Multirole_Fighter_1978", "Gen-4 Multirole Air Superiority Fighter (1978)",
         "High-thrust turbofans, fly-by-wire relaxed static stability, and look-down/shoot-down pulse-Doppler radars (F-15, F-16, MiG-29, Su-27).",
         "第四代多用途制空战斗机（1978）", "配备大推重比涡扇、电传飞控与下视下射脉冲多普勒雷达的第四代空中优势战机（F-15/F-16/米格-29/苏-27标准）。"),
        ("DHGE_Armored_CAS_A10_Su25_1976", "Armored Close Air Support Platform (1976)",
         "Titanium-tub armored attack jets armed with 30mm rotary anti-tank cannons and electro-optical Mavericks (A-10, Su-25).",
         "重装甲近距支援攻击机体系（1976）", "以钛合金座舱浴盆防护、30毫米反坦克航炮与电视制导空地导弹为核心的低空装甲杀手（A-10/苏-25标准）。"),
        ("DHGE_Attack_Heli_Gen3_1976", "Gen-3 Heavy Attack Helicopters (1976)",
         "All-weather heavy gunships equipped with laser-guided anti-tank missiles and mast-mounted target acquisition optics (AH-64, Mi-24V).",
         "第三代重型武装直升机（1976）", "配备激光制导反坦克导弹与全天候光电观瞄的重型反装甲武装直升机（阿帕奇/雌鹿改标准）。"),
        ("DHGE_Heavy_MLRS_M270_Smerch_1978", "Heavy Saturation MLRS Systems (1978)",
         "Long-range tracked and wheeled multi-launch rocket artillery capable of grid-square area denial (M270 MLRS, BM-30 Smerch).",
         "重型远程多管火箭炮系统（1978）", "大口径远程模块化齐射火箭炮，具备快速机动发射与覆盖式反装甲/压制打击能力（M270/龙卷风标准）。"),
        ("DHGE_Modular_Infantry_1976", "Modular Small-Caliber Infantry Systems (1976)",
         "High-velocity 5.56mm/5.45mm polymer rifles, Kevlar personal armor, and disposable man-portable ATGMs.",
         "小口径模块化步兵作战体系（1976）", "全面换装5.56/5.45毫米高初速步枪、凯夫拉单兵防弹头盔与便携式反坦克/防空导弹。"),
        ("DHGE_Gen4_SSN_SSBN_1978", "Gen-4 Ultra-Quiet SSN/SSBN Fleet (1978)",
         "Anechoic hull tiles, acoustic rafting, and long-range SLCM/SLBM launch tubes for undetectable blue-water patrols (Ohio, Typhoon, Los Angeles).",
         "第四代静音战略与攻击核潜艇（1978）", "应用消声瓦、浮筏减震与远程潜射巡航/弹道导弹的深海幽灵（俄亥俄/台风/洛杉矶级标准）。"),
        ("DHGE_Aegis_VLS_Cruiser_1978", "Aegis & VLS Guided-Missile Escorts (1978)",
         "Four-face SPY phased-array radars coupled with Mk 41 / Fort vertical launch cells for simultaneous multi-target air defense.",
         "宙斯盾与垂发导弹驱护舰（1978）", "四面相控阵雷达与高密度垂直发射单元协同作战，构建航母编队全向抗饱和防空反导盾牌。"),
        ("DHGE_AWACS_E3_Mainstay_1976", "E-3 / Mainstay Airborne Early Warning (1976)",
         "Long-endurance airborne radar command posts orchestrating theater-wide intercepts and digital data-link tasking.",
         "E-3/A-50 大型预警指挥机网络（1976）", "长航时大型空中旋转雷达指挥中心，实现对战区数百个空中与海面目标的实时统筹与拦截引导。"),
        ("DHGE_GPS_Navstar_Glonass_1978", "Satellite Navigation Constellation (1978)",
         "Orbital atomic-clock navigation satellites delivering precision global positioning to armored divisions, warships, and strike wings.",
         "全球卫星导航星座（GPS/格洛纳斯 1978）", "轨道原子钟导航星座为陆海空三军与远程精确弹药提供全天候、无漂移的全球定位与授时服务。"),
        ("DHGE_SLCM_Cruise_Missiles_1976", "Terrain-Contour Cruise Missiles (1976)",
         "Low-altitude turbofan cruise missiles using digital terrain contour matching to evade radar belts across intercontinental ranges.",
         "地形匹配远程巡航导弹（1976）", "依托数字地形匹配制导低空掠地突防的亚音速战略巡航导弹，极大拓展海空远程精确打击半径。"),
    ]
    for tid, en_t, en_d, cn_t, cn_d in tech_loc:
        loc_en[tid] = en_t
        loc_en[f"{tid}_desc"] = en_d
        loc_cn[tid] = cn_t
        loc_cn[f"{tid}_desc"] = cn_d
    return txt


def build_gen4_equipment(loc_en: dict[str, str], loc_cn: dict[str, str]) -> str:
    txt = """# Darkest Hour: Shattered Dawn (v6.0.0) — Generation 4 (1976-1978) Equipment (Classic + Dual-Mode DIY)
equipments = {
	dhge_mbt_equipment_1978 = {
		year = 1978
		archetype = medium_armor_equipment
		can_be_produced = {
			OR = {
				NOT = { has_dlc = "No Step Back" }
				has_game_rule = { rule = DHGE_rule_designer_mode option = DHGE_DESIGNER_CLASSIC_ONLY }
			}
		}
		parent = dhge_mbt_equipment_1967
		priority = 1150
		visual_level = 1978
		maximum_speed = 17.5
		reliability = 0.91
		build_cost_ic = 74
		resources = { steel = 6 tungsten = 4 chromium = 6 }
		fuel_consumption = 4.6
		soft_attack = 72
		hard_attack = 122
		air_attack = 0
		defense = 64
		breakthrough = 204
		armor_value = 520
		ap_attack = 580
		hardness = 0.99
	}

	dhge_mt_diy_1978 = {
		abbreviation = "mbt78"
		year = 1978
		archetype = medium_armor_equipment
		parent = dhge_mt_diy_1967
		priority = 1010
		visual_level = 1978
		is_convertable = yes
		can_be_produced = {
			has_dlc = "No Step Back"
			NOT = { has_game_rule = { rule = DHGE_rule_designer_mode option = DHGE_DESIGNER_CLASSIC_ONLY } }
		}
		module_slots = inherit
		upgrades = { tank_nsb_engine_upgrade tank_nsb_armor_upgrade }
		soft_attack = 0
		hard_attack = 0
		ap_attack = 0
		air_attack = 0
		maximum_speed = 13.8
		reliability = 0.97
		build_cost_ic = 42.0
		armor_value = 285
		defense = 46
		breakthrough = 104
		hardness = 0.99
		fuel_consumption = 2.1
		resources = { steel = 4 chromium = 4 tungsten = 2 }
	}

	dhge_fighter_equipment_1978 = {
		year = 1978
		archetype = fighter_equipment
		can_be_produced = {
			OR = {
				NOT = { has_dlc = "By Blood Alone" }
				has_game_rule = { rule = DHGE_rule_designer_mode option = DHGE_DESIGNER_CLASSIC_ONLY }
			}
		}
		parent = dhge_fighter_equipment_1967
		priority = 1650
		air_attack = 64
		air_defence = 48
		air_agility = 140
		naval_strike_attack = 18
		naval_strike_targetting = 3.5
		maximum_speed = 2680
		air_range = 4200
		manpower = 20
		build_cost_ic = 92
		resources = { aluminium = 6 tungsten = 2 chromium = 2 rubber = 1 }
	}

	dhge_ftr_diy_1978 = {
		abbreviation = "fd78"
		year = 1978
		archetype = fighter_equipment
		parent = dhge_ftr_diy_1967
		priority = 1010
		is_convertable = yes
		sprite = jet_plane
		can_be_produced = {
			has_dlc = "By Blood Alone"
			NOT = { has_game_rule = { rule = DHGE_rule_designer_mode option = DHGE_DESIGNER_CLASSIC_ONLY } }
		}
		module_slots = inherit
		air_attack = 0
		air_ground_attack = 0
		air_bombing = 0
		naval_strike_attack = 0
		naval_strike_targetting = 0
		surface_detection = 16
		sub_detection = 6
		air_range = 3100
		maximum_speed = 1340
		air_agility = 122
		air_defence = 50
		weight = 15
		build_cost_ic = 48
		reliability = 0.95
		resources = { aluminium = 6 chromium = 2 tungsten = 2 }
	}

	dhge_small_arms_equipment_1976 = {
		year = 1976
		archetype = infantry_equipment
		parent = dhge_small_arms_equipment_1967
		priority = 950
		visual_level = 6
		reliability = 0.94
		build_cost_ic = 1.55
		resources = { steel = 4 aluminium = 2 rubber = 1 }
		soft_attack = 29.0
		hard_attack = 2.40
		air_attack = 0.16
		defense = 58.0
		breakthrough = 7.4
		ap_attack = 6.8
	}

	dhge_attack_heli_equipment_1976 = {
		year = 1976
		archetype = dhge_attack_heli_equipment
		parent = dhge_attack_heli_equipment_1967
		priority = 220
		visual_level = 2
		maximum_speed = 19
		reliability = 0.88
		fuel_consumption = 1.8
		build_cost_ic = 34
		resources = { aluminium = 5 tungsten = 2 chromium = 1 rubber = 1 }
		soft_attack = 48
		hard_attack = 58
		ap_attack = 620
		air_attack = 12
		defense = 22
		breakthrough = 42
		hardness = 0.55
		armor_value = 30
	}

	dhge_heavy_mlrs_equipment_1978 = {
		year = 1978
		archetype = motorized_rocket_equipment
		parent = Motorized_Rocket_equipment_1958
		priority = 340
		visual_level = 2
		reliability = 0.88
		maximum_speed = 14
		defense = 24
		breakthrough = 28
		hardness = 0.45
		armor_value = 16
		soft_attack = 78
		hard_attack = 12
		ap_attack = 18
		air_attack = 0
		build_cost_ic = 34
		resources = { tungsten = 3 rubber = 1 steel = 4 }
		fuel_consumption = 0.35
	}

	dhge_ssn_equipment_1978 = {
		year = 1978
		archetype = SS_equipment
		parent = dhge_ssn_equipment_1968
		priority = 1250
		build_cost_ic = 2900
		manpower = 125
		naval_range = 48000
		module_slots = inherit
		default_modules = {
			fixed_ship_torpedo_slot = dhge_ship_sub_wire_torpedo_6
			fixed_ship_engine_slot = dhge_ship_nuclear_sub_engine_5
			mid_1_custom_slot = dhge_ship_sonar_4_towed
			rear_1_custom_slot = dhge_ship_sub_anechoic_snorkel
		}
		torpedo_attack = 52
		sub_visibility = 8.5
		surface_detection = 68
		sub_detection = 74
		naval_speed = 32
		reliability = 0.94
		max_strength = 48
		resources = { steel = 4 chromium = 3 tungsten = 2 }
	}

	dhge_ffg_equipment_1978 = {
		year = 1978
		archetype = DD_equipment
		parent = dhge_ffg_equipment_1961
		priority = 1120
		build_cost_ic = 1950
		manpower = 340
		naval_range = 14000
		module_slots = inherit
		default_modules = {
			fixed_ship_battery_slot = ship_light_battery_4
			fixed_ship_anti_air_slot = dhge_ship_sam_launcher_1
			fixed_ship_fire_control_system_slot = dhge_ship_sonar_3_bow
			fixed_ship_radar_slot = dhge_ship_radar_6_sps48
			fixed_ship_torpedo_slot = dhge_ship_ashm_launcher_2
			fixed_ship_engine_slot = dhge_ship_gas_turbine_dd_engine_5
			mid_1_custom_slot = dhge_ship_asw_heli_hangar
			rear_1_custom_slot = ship_depth_charge_4
		}
		torpedo_attack = 42
		anti_air_attack = 64
		sub_attack = 92
		armor_value = 5
		ap_attack = 4.0
		surface_detection = 104
		sub_detection = 92
		surface_visibility = 11
		naval_speed = 36
		reliability = 0.95
		max_strength = 135
		resources = { steel = 4 chromium = 3 aluminium = 2 }
	}
}
"""
    eq_loc = [
        ("dhge_mbt_equipment_1978", "Gen-4 Composite Main Battle Tank", "四代复合装甲主战坦克"),
        ("dhge_mt_diy_1978", "1978 Gen-4 MBT Chassis", "1978四代主战底盘"),
        ("dhge_fighter_equipment_1978", "Gen-4 Multirole Fighter", "第四代多用途战斗机"),
        ("dhge_ftr_diy_1978", "1978 Gen-4 Fighter", "1978四代战机机体"),
        ("dhge_small_arms_equipment_1976", "1976 Modular Infantry Weapons", "1976型模块化步兵武器"),
        ("dhge_attack_heli_equipment_1976", "Gen-3 Heavy Attack Helicopter", "第三代重型武装直升机"),
        ("dhge_heavy_mlrs_equipment_1978", "1978 Heavy Saturation MLRS", "1978型重型远程火箭炮"),
        ("dhge_ssn_equipment_1978", "Gen-4 Ultra-Quiet Nuclear Submarine", "第四代静音核潜艇"),
        ("dhge_ffg_equipment_1978", "1978 Aegis VLS Guided-Missile Escort", "1978型宙斯盾垂发导弹舰"),
    ]
    for k, en_n, cn_n in eq_loc:
        loc_en[k] = en_n
        loc_cn[k] = cn_n
    return txt


def build_gen4_modules(loc_en: dict[str, str], loc_cn: dict[str, str]) -> tuple[str, str, str]:
    tank_m = """# Darkest Hour: Shattered Dawn (v6.0.0) — Gen 4 Tech & SP Exclusive Tank Modules (NSB)
equipment_modules = {
	limit = { has_dlc = "No Step Back" }

	dhge_tank_thermal_sight_1976 = {
		abbreviation = "thm"
		category = tank_special_module
		gfx = tank_radio_3
		sfx = sfx_ui_sd_module_sonar
		add_stats = { build_cost_ic = 3.2 breakthrough = 11 defense = 8 recon = 2 }
		build_cost_resources = { aluminium = 1 tungsten = 1 }
	}
	dhge_tank_depleted_uranium_apfsds_1978 = {
		abbreviation = "du8"
		category = tank_medium_main_armament
		gfx = tank_heavy_cannon_3
		sfx = sfx_ui_sd_module_turret
		add_stats = { soft_attack = 48 hard_attack = 66 ap_attack = 235 breakthrough = 10 build_cost_ic = 8.4 reliability = -0.05 }
		build_cost_resources = { steel = 2 tungsten = 3 chromium = 1 }
	}
	dhge_tank_gps_datalink_1978 = {
		abbreviation = "gps"
		category = tank_special_module
		gfx = tank_radio_3
		sfx = sfx_ui_sd_module_sonar
		add_stats = { build_cost_ic = 2.6 defense = 6 breakthrough = 8 recon = 3 }
		build_cost_resources = { aluminium = 1 tungsten = 1 }
	}
	dhge_sp_tank_aps_arena_v600 = {
		abbreviation = "aps"
		category = tank_special_module
		gfx = tank_welded_armor
		sfx = sfx_ui_sd_module_sonar
		add_stats = { build_cost_ic = 4.6 defense = 14 breakthrough = 12 armor_value = 32 }
		build_cost_resources = { aluminium = 1 chromium = 1 tungsten = 1 }
	}
}
"""
    plane_m = """# Darkest Hour: Shattered Dawn (v6.0.0) — Gen 4 Tech & SP Exclusive Aircraft Modules (BBA)
equipment_modules = {
	limit = { has_dlc = "By Blood Alone" }

	dhge_air_active_radar_aam_1978 = {
		abbreviation = "ara"
		category = fighter_weapon
		gfx = air_air_radar_2
		sfx = sfx_ui_sd_module_turret
		add_stats = { air_attack = 28 air_agility = 4 build_cost_ic = 7.2 weight = 3 }
		build_cost_resources = { aluminium = 1 tungsten = 1 }
	}
	dhge_air_30mm_gatling_pod_1976 = {
		abbreviation = "g30"
		category = cas_weapon
		gfx = aircraft_cannon_2_2x
		sfx = sfx_ui_sd_module_turret
		add_stats = { air_ground_attack = 26 air_attack = 6 build_cost_ic = 5.4 weight = 4 }
		build_cost_resources = { steel = 1 tungsten = 1 }
	}
	dhge_air_agm_maverick_1976 = {
		abbreviation = "mav"
		category = cas_weapon
		gfx = bomb_locks
		sfx = sfx_ui_sd_module_turret
		add_stats = { air_ground_attack = 32 naval_strike_attack = 12 build_cost_ic = 6.2 weight = 4 }
		build_cost_resources = { aluminium = 1 tungsten = 1 }
	}
	dhge_air_awacs_e3_suite_1976 = {
		abbreviation = "e3a"
		category = plane_special_module_large
		gfx = air_air_radar_2
		sfx = sfx_ui_sd_module_sonar
		add_stats = { build_cost_ic = 16.0 air_defence = 16 surface_detection = 45 sub_detection = 18 night_penalty = -0.40 weight = 8 }
		build_cost_resources = { aluminium = 2 tungsten = 1 }
	}
	dhge_air_alcm_cruise_1976 = {
		abbreviation = "alc"
		category = tac_weapon
		gfx = bomb_locks
		sfx = sfx_ui_sd_module_turret
		add_stats = { air_bombing = 36 naval_strike_attack = 18 build_cost_ic = 9.0 weight = 6 }
		build_cost_resources = { aluminium = 1 tungsten = 2 }
	}
	dhge_sp_air_stealth_airframe_v600 = {
		abbreviation = "stl"
		category = plane_special_module_electronics
		gfx = air_air_radar_2
		sfx = sfx_ui_sd_module_sonar
		add_stats = { build_cost_ic = 12.0 air_defence = 22 air_agility = 10 night_penalty = -0.45 weight = 3 }
		build_cost_resources = { aluminium = 2 chromium = 2 }
	}
	dhge_sp_air_asat_seeker_v600 = {
		abbreviation = "ast"
		category = plane_special_module_electronics
		gfx = air_air_radar_2
		sfx = sfx_ui_sd_module_sonar
		add_stats = { build_cost_ic = 9.5 air_attack = 14 surface_detection = 28 weight = 2 }
		build_cost_resources = { aluminium = 1 tungsten = 2 }
	}
	dhge_sp_air_tercom_cruise_v600 = {
		abbreviation = "trc"
		category = plane_special_module_large
		gfx = air_air_radar_2
		sfx = sfx_ui_sd_module_sonar
		add_stats = { build_cost_ic = 11.0 air_bombing = 28 air_range = 850 weight = 4 }
		build_cost_resources = { aluminium = 1 tungsten = 2 }
	}
}
"""
    ship_m = """# Darkest Hour: Shattered Dawn (v6.0.0) — Gen 4 Tech & SP Exclusive Naval Modules (MtG)
equipment_modules = {
	dhge_ship_slcm_tomahawk_1978 = {
		category = ship_torpedo_sub
		parent = dhge_ship_sub_wire_torpedo_6
		gfx = ship_torpedo_sub_4
		sfx = sfx_ui_sd_module_turret
		add_stats = { torpedo_attack = 32 build_cost_ic = 260 }
		build_cost_resources = { steel = 1 tungsten = 2 }
	}
	dhge_ship_vls_mk41_1978 = {
		category = ship_anti_air
		parent = dhge_ship_sam_launcher_1
		gfx = ship_anti_air_4
		sfx = sfx_ui_sd_module_turret
		add_stats = { anti_air_attack = 14.0 lg_attack = 4.0 build_cost_ic = 340 }
		build_cost_resources = { steel = 1 aluminium = 1 tungsten = 1 }
	}
	dhge_sp_ship_vls_aegis_v600 = {
		category = ship_radar
		parent = dhge_sp_ship_phased_aegis
		gfx = ship_radar_4
		sfx = sfx_ui_sd_module_sonar
		multiply_stats = { lg_attack = 0.28 hg_attack = 0.25 anti_air_attack = 0.44 }
		add_stats = { build_cost_ic = 560 surface_detection = 56 sub_detection = 26 anti_air_attack = 6.0 }
		build_cost_resources = { aluminium = 2 tungsten = 2 }
	}
	dhge_sp_ship_satcom_uplink_v600 = {
		category = ship_fire_control_system
		parent = ship_fire_control_system_3
		gfx = ship_fire_control_system_3
		sfx = sfx_ui_sd_module_sonar
		multiply_stats = { lg_attack = 0.22 hg_attack = 0.22 anti_air_attack = 0.20 }
		add_stats = { build_cost_ic = 320 surface_detection = 24 }
		build_cost_resources = { aluminium = 1 tungsten = 1 }
	}
}
"""
    mod_loc = [
        ("dhge_tank_thermal_sight_1976", "Thermal FLIR Fire Control Sight", "热成像FLIR火控瞄准镜"),
        ("dhge_tank_depleted_uranium_apfsds_1978", "120mm/125mm High-Pressure APFSDS Gun", "120/125毫米高压脱穿滑膛炮"),
        ("dhge_tank_gps_datalink_1978", "Satellite Navigation Battle Datalink", "卫星导航战场数据链"),
        ("dhge_sp_tank_aps_arena_v600", "Hard-Kill Active Protection System (APS)", "主动硬杀伤防御系统（APS）"),
        ("dhge_air_active_radar_aam_1978", "Active-Radar BVR Air-to-Air Missiles", "主动雷达超视距空空导弹"),
        ("dhge_air_30mm_gatling_pod_1976", "30mm Armored-Piercing Rotary Cannon", "30毫米重型穿甲转管航炮"),
        ("dhge_air_agm_maverick_1976", "Electro-Optical Anti-Armor Missiles", "光电制导反装甲空地导弹"),
        ("dhge_air_awacs_e3_suite_1976", "E-3 / Mainstay Airborne Command Radar", "大型空中预警指挥雷达套件"),
        ("dhge_air_alcm_cruise_1976", "Air-Launched Cruise Missile Pylons", "空射远程巡航导弹挂架"),
        ("dhge_sp_air_stealth_airframe_v600", "Have Blue Radar-Absorbent Stealth Suite", "雷达吸波隐身涂装与航电"),
        ("dhge_sp_air_asat_seeker_v600", "Anti-Satellite Kinetic Seeker Pod", "反卫星动能拦截导引吊舱"),
        ("dhge_sp_air_tercom_cruise_v600", "TERCOM Digital Terrain-Matching Suite", "TERCOM数字地形匹配巡航制导"),
        ("dhge_ship_slcm_tomahawk_1978", "Submarine-Launched Cruise Missile Tubes", "潜射远程巡航导弹发射管"),
        ("dhge_ship_vls_mk41_1978", "Vertical Launching System (VLS) Cells", "舰载模块化垂直发射系统（VLS）"),
        ("dhge_sp_ship_vls_aegis_v600", "Integrated Aegis Battle-Management Array", "一体化宙斯盾作战指挥相控阵"),
        ("dhge_sp_ship_satcom_uplink_v600", "Orbital SATCOM Naval Fire-Control Uplink", "轨道卫星海军火控数据上链"),
    ]
    for k, en_n, cn_n in mod_loc:
        loc_en[k] = en_n
        loc_cn[k] = cn_n
    return tank_m, plane_m, ship_m


def build_gen4_gfx() -> str:
    # Map every Gen 4 tech & equipment to verified existing DDS textures (Art-9b/10 can upgrade later)
    pairs = [
        ("DHGE_Thermal_FLIR_FCS_1976", "gfx/interface/technologies/Artillery/Counter_Countermeasures.dds"),
        ("DHGE_Gen4_MBT_1978", "gfx/interface/technologies/DHGE_v500/DHGE_MBT_Composite_1967.dds"),
        ("DHGE_Gen4_Multirole_Fighter_1978", "gfx/interface/technologies/DHGE_v500/DHGE_Variable_Sweep_Fighter_1967.dds"),
        ("DHGE_Armored_CAS_A10_Su25_1976", "gfx/interface/technologies/DHGE_v662_fit/DHGE_Armored_CAS_A10_Su25_1976.dds"),
        ("DHGE_Attack_Heli_Gen3_1976", "gfx/interface/technologies/DHGE_v500/DHGE_Attack_Heli_Gen2_1967.dds"),
        ("DHGE_Heavy_MLRS_M270_Smerch_1978", "gfx/interface/technologies/DHGE_v662_fit/DHGE_Heavy_MLRS_M270_Smerch_1978.dds"),
        ("DHGE_Modular_Infantry_1976", "gfx/interface/technologies/DHGE_v500/DHGE_Composite_Body_Armor_1967.dds"),
        ("DHGE_Gen4_SSN_SSBN_1978", "gfx/interface/technologies/DHGE_v500/DHGE_Gen2_SSN_SSBN_1968.dds"),
        ("DHGE_Aegis_VLS_Cruiser_1978", "gfx/interface/technologies/Ships/United States/USA_CG_Ticonderoga.dds"),
        ("DHGE_AWACS_E3_Mainstay_1976", "gfx/interface/technologies/Electronics/Improved_On-Board_Application.dds"),
        ("DHGE_GPS_Navstar_Glonass_1978", "gfx/interface/technologies/DHGE_v500/DHGE_Tactical_Recon_Sat_1968.dds"),
        ("DHGE_SLCM_Cruise_Missiles_1976", "gfx/interface/technologies/DHGE_v500/DHGE_MIRV_Deployment_1968.dds"),
        ("dhge_mbt_equipment_1978", "gfx/interface/technologies/Armor/USA_M1_Abrams.dds"),
        ("dhge_mt_diy_1978", "gfx/interface/technologies/Armor/USA_M1_Abrams.dds"),
        ("dhge_fighter_equipment_1978", "gfx/interface/technologies/Aircraft/USA_F16A.dds"),
        ("dhge_ftr_diy_1978", "gfx/interface/technologies/Aircraft/USA_F16A.dds"),
        ("dhge_small_arms_equipment_1976", "gfx/interface/technologies/DHGE_v500/DHGE_Composite_Body_Armor_1967.dds"),
        ("dhge_attack_heli_equipment_1976", "gfx/interface/technologies/DHGE_v500/DHGE_Attack_Heli_Gen2_1967.dds"),
        ("dhge_heavy_mlrs_equipment_1978", "gfx/interface/technologies/DHGE_v662_fit/DHGE_Heavy_MLRS_M270_Smerch_1978.dds"),
        ("dhge_ssn_equipment_1978", "gfx/interface/technologies/DHGE_v500/dhge_ssn_equipment_1968.dds"),
        ("dhge_ffg_equipment_1978", "gfx/interface/technologies/Ships/United States/USA_CG_Ticonderoga.dds"),
    ]
    lines = ["# Darkest Hour: Shattered Dawn (v6.0.0) — Gen 4 Technology & Equipment Medium Sprites", "spriteTypes = {"]
    for name, tex in pairs:
        lines.append(f'\tSpriteType = {{ name = "GFX_{name}_medium" texturefile = "{tex}" }}')
    lines.append("}")
    return "\n".join(lines) + "\n"


def build_v600_special_projects(loc_en: dict[str, str], loc_cn: dict[str, str]) -> str:
    specs = [
        ("sp_dhge_v600_have_blue_stealth", "specialization_air", "GFX_sp_DHGE_bf_sp_dhge_v480_mach2_avionics",
         "sp_tag_jet sp_tag_aircraft", 85, "1974.1.1", "DHGE_v600_sp_stealth_done",
         "aluminium = 14 chromium = 8 tungsten = 6", "air_experience = 90", "air_equipment",
         "By Blood Alone", "dhge_sp_air_stealth_airframe_v600",
         "dhge_sp_v460_air_r1 dhge_sp_v460_air_r2 dhge_sp_v460_air_r6 dhge_sp_v460_shared_r2",
         "Have Blue Stealth Airframe", "Test a faceted airframe and radar-absorbent coating to reduce radar visibility.",
         "空军经验 +90。获得两次航空装备研究加成，每次 +50%。",
         "海弗蓝隐身低可探测验证机", "研制多面体雷达散射外形与吸波涂层，开启隐身突防作战新纪元。",
         "+90 Air Experience and two +50% aircraft equipment research bonuses."),
        ("sp_dhge_v600_asat_kinetic_interceptor", "specialization_air", "GFX_sp_DHGE_bf_sp_dhge_v460_abm_shield",
         "sp_tag_jet sp_tag_aircraft", 80, "1975.1.1", "DHGE_v600_sp_asat_done",
         "aluminium = 10 tungsten = 10 chromium = 6", "air_experience = 85", "rocketry",
         "By Blood Alone", "dhge_sp_air_asat_seeker_v600",
         "dhge_sp_v460_air_r1 dhge_sp_v460_air_r2 dhge_sp_v460_air_r6 dhge_sp_v460_shared_r2",
         "ASAT Orbital Kinetic Interceptor", "Air-launched miniature homing vehicle capable of blinding enemy reconnaissance satellites.",
         "空军经验 +85。获得两次火箭研究加成，每次 +50%。",
         "空射反卫星动能拦截器（ASAT）", "由高空高速截击机发射动能拦截弹，具备在战时摧毁低轨侦察卫星的战略威慑能力。",
         "+85 Air Experience and two +50% rocketry research bonuses."),
        ("sp_dhge_v600_aegis_vls_combat_system", "specialization_naval", "GFX_sp_DHGE_bf_sp_dhge_v460_abm_shield",
         "sp_tag_surface_ship", 85, "1975.1.1", "DHGE_v600_sp_aegis_vls_done",
         "steel = 10 aluminium = 10 tungsten = 8", "navy_experience = 90", "naval_equipment",
         "Man the Guns", "dhge_sp_ship_vls_aegis_v600",
         "dhge_sp_v460_naval_r2 dhge_sp_v460_naval_r4 dhge_sp_v460_naval_r6 dhge_sp_v460_naval_r7",
         "Integrated Aegis VLS Combat System", "Automated phased-array battle management coordinating vertical-launch SAM salvos against saturation attacks.",
         "海军经验 +90。获得两次海军装备研究加成，每次 +50%。",
         "一体化宙斯盾垂发作战系统", "将四面相控阵雷达与垂直发射系统深度集成，大幅提升舰队抗饱和导弹齐射防空能力。",
         "+90 Navy Experience and two +50% naval equipment research bonuses."),
        ("sp_dhge_v600_tercom_cruise_missile", "specialization_air", "GFX_sp_DHGE_bf_sp_dhge_v480_mach2_avionics",
         "sp_tag_aircraft", 80, "1974.1.1", "DHGE_v600_sp_tercom_done",
         "aluminium = 10 tungsten = 10 steel = 6", "air_experience = 85", "rocketry",
         "By Blood Alone", "dhge_sp_air_tercom_cruise_v600",
         "dhge_sp_v460_air_r1 dhge_sp_v460_air_r2 dhge_sp_v460_air_r6 dhge_sp_v460_shared_r2",
         "TERCOM Strategic Cruise Missile", "Digital contour-matching terrain guidance allowing nuclear and conventional cruise missiles to hug treetops.",
         "空军经验 +85。获得两次火箭研究加成，每次 +50%。",
         "TERCOM地形匹配战略巡航导弹", "融合数字地图与雷达高度计实现超低空掠地远程精确打击，突破严密防空雷达网。",
         "+85 Air Experience and two +50% rocketry research bonuses."),
        ("sp_dhge_v600_reusable_space_shuttle", "specialization_nuclear", "GFX_sp_DHGE_bf_sp_dhge_v460_nuc_sub",
         "sp_tag_nuclear_power", 90, "1976.1.1", "DHGE_v600_sp_shuttle_done",
         "aluminium = 14 chromium = 10 tungsten = 8", "add_political_power = 120\n\t\t\t\t\tset_temp_variable = { DHGE_t_sp_gain = 45 }\n\t\t\t\t\tDHGE_v660a_space_award_effect = yes", "electronics",
         "Man the Guns", "dhge_sp_ship_satcom_uplink_v600",
         "dhge_sp_v460_shared_r1 dhge_sp_v460_shared_r2",
         "Reusable Orbital Space Shuttle", "Launch heavy communications satellites with a reusable winged orbiter.",
         "政治点 +120。获得两次电子研究加成，每次 +50%。\\n太空竞赛本阶段进度 +45，上限 100。尚未参赛时保留至报名，完成第 12 阶段后仅获其余奖励。",
         "可重复使用轨道航天飞机计划", "研制可重复入轨的有翼航天飞机，批量部署军用通信侦察星座并冲刺太空竞赛终极里程碑。",
         "+120 Political Power and two +50% electronics research bonuses.\\nGain 45 Space Race progress, capped at 100. Unused before enrollment, this award applies on entry. After milestone 12, only the other rewards apply."),
        ("sp_dhge_v600_active_protection_arena", "specialization_land", "GFX_sp_DHGE_bf_sp_dhge_v480_composite_era_mbt",
         "sp_tag_tank", 80, "1976.1.1", "DHGE_v600_sp_aps_done",
         "steel = 10 tungsten = 8 chromium = 8", "army_experience = 90", "armor",
         "No Step Back", "dhge_sp_tank_aps_arena_v600",
         "dhge_sp_v460_land_r1 dhge_sp_v460_land_r2 dhge_sp_v460_land_r5 dhge_sp_v460_shared_r1",
         "Hard-Kill Active Protection System", "Millimeter-wave turret radar firing defensive counter-munitions to intercept incoming ATGMs in flight.",
         "陆军经验 +90。获得两次装甲研究加成，每次 +50%。",
         "坦克硬杀伤主动防御系统（APS）", "在主战坦克炮塔加装毫米波预警雷达与拦截弹，空中摧毁来袭反坦克导弹与火箭弹。",
         "+90 Army Experience and two +50% armor research bonuses."),
    ]
    lines = [
        "# Darkest Hour: Shattered Dawn (v6.0.0) — 6 Generation-4 Capstone Special Projects (50 -> 56 Total)",
        "# 100% wire real enable_equipment_modules; 0 oil cost, literal prototype_time, ROOT in ai_will_do.",
        "",
    ]
    for (sp_id, spec, icon, tags, ptime, dt, flag, res, extra_eff, tcat, dlc, mod_id, rewards,
         en_t, en_d, cn_tt, cn_t, cn_d, en_tt) in specs:
        slot_cn, slot_en = {
            "dhge_sp_air_stealth_airframe_v600": ("飞机电子设备", "aircraft electronics"),
            "dhge_sp_air_asat_seeker_v600": ("飞机电子设备", "aircraft electronics"),
            "dhge_sp_air_tercom_cruise_v600": ("飞机大型特殊设备", "large aircraft special module"),
            "dhge_sp_ship_vls_aegis_v600": ("舰载雷达", "ship radar"),
            "dhge_sp_ship_satcom_uplink_v600": ("舰载火控", "ship fire control"),
            "dhge_sp_tank_aps_arena_v600": ("坦克特殊设备", "tank special module"),
        }[mod_id]
        condition = f'has_dlc = "{dlc}"'
        req_cn, req_en = dlc, dlc
        if dlc != "Man the Guns":
            condition += " NOT = { has_game_rule = { rule = DHGE_rule_designer_mode option = DHGE_DESIGNER_CLASSIC_ONLY } }"
            req_cn += " 并关闭仅经典固定装备线"
            req_en += " with classic-only mode off"
        loc_en[sp_id] = en_t
        loc_en[f"{sp_id}_desc"] = en_d
        loc_en[f"{sp_id}_effect_tt"] = en_tt
        loc_cn[sp_id] = cn_t
        loc_cn[f"{sp_id}_desc"] = cn_d
        loc_cn[f"{sp_id}_effect_tt"] = cn_tt
        loc_cn[f"{sp_id}_module_tt"] = f"§Y设计器§!　解锁「${mod_id}$」，需配有兼容的{slot_cn}安装位。"
        loc_en[f"{sp_id}_module_tt"] = f"§YDesigner§!  Unlocks ${mod_id}$ for a compatible {slot_en} slot."
        loc_cn[f"{sp_id}_locked_tt"] = f"§g设计器不可用。安装「${mod_id}$」需启用 {req_cn}。§!"
        loc_en[f"{sp_id}_locked_tt"] = f"§gFitting ${mod_id}$ requires {req_en}.§!"
        lines.append(f"""{sp_id} = {{
\tspecialization = {spec}
\ticon = {icon}
\tproject_tags = {{ {tags} }}
\tprototype_time = {ptime}
\tcomplexity = sp_complexity.large
\tbreakthrough_cost = {{ {spec} = 2 }}
\tavailable = {{
\t\tdate > {dt}
\t\tFROM = {{ NOT = {{ has_country_flag = {flag} }} }}
\t}}
\tresource_cost = {{ resources = {{ {res} }} }}
\tai_will_do = {{
\t\tbase = 1
\t\tmodifier = {{ factor = 3 ROOT = {{ is_major = yes }} }}
\t}}
\tproject_output = {{
\t\tcountry_effects = {{
\t\t\thidden_effect = {{
\t\t\t\tif = {{
\t\t\t\t\tlimit = {{ NOT = {{ has_country_flag = {flag} }} }}
\t\t\t\t\tset_country_flag = {flag}
\t\t\t\t\t{extra_eff}
\t\t\t\t\tadd_tech_bonus = {{ name = {sp_id} bonus = 0.50 uses = 2 category = {tcat} }}
\t\t\t\t}}
\t\t\t}}
\t\t\tcustom_effect_tooltip = {sp_id}_effect_tt
\t\t\tif = {{
\t\t\t\tlimit = {{ {condition} }}
\t\t\t\tcustom_effect_tooltip = {sp_id}_module_tt
\t\t\t}}
\t\t\telse = {{ custom_effect_tooltip = {sp_id}_locked_tt }}
\t\t}}
\t\tenable_equipment_modules = {{
\t\t\tlimit = {{ has_dlc = "{dlc}" }}
\t\t\t{mod_id}
\t\t}}
\t}}
\tgeneric_prototype_rewards = {{ {rewards} }}
}}
""")
    return "\n".join(lines)


def build_subdoctrines(loc_en: dict[str, str], loc_cn: dict[str, str]) -> dict[str, str]:
    # Use the same technology for selection and the player-facing requirement.
    sources = {
        "operations": ("army units", "陆军部队"),
        "armor": ("tanks and armored units", "坦克与装甲部队"),
        "infantry": ("infantry and cavalry", "步兵与骑兵"),
        "combat_support": ("artillery and support battalions", "炮兵与支援部队"),
        "medium_aircraft": ("tactical bombers, heavy fighters and scouts", "战术轰炸机、重型战斗机和侦察机"),
        "fighter_aircraft": ("fighters and interceptors", "战斗机与截击机"),
        "strike_aircraft": ("close air support, naval bombers and suicide aircraft", "近距支援机、海军轰炸机和特攻机"),
        "heavy_aircraft": ("strategic bombers and maritime patrol planes", "战略轰炸机与海上巡逻机"),
        "carriers": ("aircraft carriers", "航空母舰"),
        "submarines": ("submarines", "潜艇"),
        "{ special_forces_first special_forces_second }": ("special forces", "特种部队"),
    }

    def make_block(sid, track, name_k, icon, xp_type, tech, act_lines, rewards_list, en_n, en_d, cn_n, cn_d, is_sf=False):
        en_source, cn_source = sources[track]
        # Stay hidden until the start year of the technology, or until an early researcher has it.
        year = int(tech.rsplit("_", 1)[1])
        loc_en[name_k] = en_n
        loc_en[f"{name_k}_DESC"] = f"Requires §Y${tech}$§!.\\nMastery from {en_source}.\\n{en_d}"
        loc_cn[name_k] = cn_n
        loc_cn[f"{name_k}_DESC"] = f"需要研究「§Y${tech}$§!」。\\n掌握来源　{cn_source}\\n{cn_d}"
        sf_mastery = "\tmastery = { multiplier = 6 categories = { category_special_forces } }\n" if is_sf else ""
        r_blocks = []
        for rk, mast, body, r_en, r_cn in rewards_list:
            loc_en[rk] = r_en
            loc_cn[rk] = r_cn
            r_blocks.append(f"\t\t{rk} = {{\n\t\t\tmastery = {mast}\n\t\t\t{body}\n\t\t}}")
        return f"""{sid} = {{
\ttrack = {track}
\tname = {name_k}
\tdescription = {name_k}_DESC
\ticon = {icon}
\txp_cost = 95
\txp_type = {xp_type}
{sf_mastery}\tvisible = {{ OR = {{ date > {year - 1}.12.31 has_tech = {tech} }} }}
\tavailable = {{ has_tech = {tech} }}
\tai_will_do = {{
\t\tbase = 1
\t\tmodifier = {{ factor = 0.1 date < 1955.1.1 }}
\t\tmodifier = {{ factor = 24 date > 1960.1.1 is_major = yes }}
\t}}
\t{act_lines}
\trewards = {{
{chr(10).join(r_blocks)}
\t}}
}}
"""

    land_blocks = [
        make_block("dhge_subdoc_airland_battle", "operations", "SUBDOCTRINE_DHGE_AIRLAND_BATTLE",
                   "GFX_doctrine_deep_battle_medium", "army", "DHGE_EW_Signal_Support_1958",
                   "coordination_bonus = 0.08\n\tplanning_speed = 0.12",
                   [("dhge_alb_fofa_interdiction", 60, "air_cas_efficiency = 0.08\n\t\t\tcategory_tanks = { breakthrough = 0.08 }", "Follow-On Forces Attack", "打击后续梯队（FOFA）"),
                    ("dhge_alb_joint_tactical_air", 75, "coordination_bonus = 0.06\n\t\t\tcategory_front_line = { max_organisation = 5 }", "Joint Air-Ground Tasking", "空地联合任务指派"),
                    ("dhge_alb_agile_corps_command", 90, "max_planning = 0.10\n\t\t\tarmy_speed_factor = 0.08", "Agile Corps Auftragstaktik", "敏捷军级任务式指挥")],
                   "AirLand Battle", "Army and air staffs coordinate strikes on approaching reserves. Improves planning speed and coordination.",
                   "空地一体战", "地面部队报告增援路线，空军趁敌军尚未展开时实施拦截。提高计划速度和协同能力。"),
        make_block("dhge_subdoc_operational_maneuver_group", "armor", "SUBDOCTRINE_DHGE_OMG_ARMOR",
                   "GFX_doctrine_shock_and_awe_medium", "army", "DHGE_MBT_Gen2_1956",
                   "army_speed_factor = 0.08\n\tcategory_tanks = { breakthrough = 0.08 }",
                   [("dhge_omg_deep_raid_echelon", 60, "category_tanks = { maximum_speed = 0.08 soft_attack = 0.06 }", "Deep Raid Armored Echelon", "纵深奇袭装甲梯队"),
                    ("dhge_omg_mobile_sam_umbrella", 75, "category_tanks = { air_attack = 0.12 defense = 0.08 }", "Organic Mobile SAM Umbrella", "伴随野战防空导弹伞"),
                    ("dhge_omg_operational_collapse", 90, "breakthrough_factor = 0.10\n\t\t\tsupply_consumption_factor = -0.06", "Operational Rear Paralysis", "战役后方瘫痪战法")],
                   "Operational Maneuver Groups", "Armored echelons rush through the breach. Tanks gain breakthrough and the army moves faster.",
                   "战役机动集群", "装甲梯队穿过突破口，赶在敌军预备队之前夺取路口。提高坦克突破能力和陆军行军速度。"),
        make_block("dhge_subdoc_mechanized_desert_storm", "infantry", "SUBDOCTRINE_DHGE_MECH_IFV_WARFARE",
                   "GFX_doctrine_mobile_defense_medium", "army", "DHGE_IFV_1955",
                   "category_all_infantry = { breakthrough = 0.08 defense = 0.06 }",
                   [("dhge_ifv_mounted_assault", 60, "mechanized = { soft_attack = 0.12 breakthrough = 0.10 }", "IFV Mounted Firepower", "步兵战车伴随突击"),
                    ("dhge_ifv_atgm_overwatch", 75, "category_all_infantry = { hard_attack = 0.14 ap_attack = 0.15 }", "Organic ATGM Overwatch", "步兵反坦克导弹掩护"),
                    ("dhge_ifv_night_thermal_push", 90, "land_night_attack = 0.15\n\t\t\tmax_dig_in = 3", "24-Hour Thermal Operations", "全天候热成像持续推进")],
                   "Mechanized Infantry Assault", "Fighting vehicles cover dismounted troops. All infantry gain breakthrough and defense. Mechanized units later gain soft attack.",
                   "步兵战车协同突击", "步兵下车接敌，战车在侧翼掩护。全体步兵提高突破和防御，后续训练还可加强机械化部队的对人攻击。"),
        make_block("dhge_subdoc_asymmetric_coin_grid", "combat_support", "SUBDOCTRINE_DHGE_COIN_GRID",
                   "GFX_doctrine_guerilla_warfare_medium", "army", "DHGE_Airmobile_Recon_1958",
                   "resistance_decay = 0.15\n\trecon_factor = 0.10",
                   [("dhge_cg_heliborne_qrf", 60, "army_speed_factor = 0.06\n\t\t\tattrition = -0.10", "Heliborne Quick Reaction Force", "直升机快速反应分队"),
                    ("dhge_cg_sensor_ambush_net", 75, "intel_from_combat_factor = 0.15\n\t\t\tcategory_recon = { recon = 2 }", "Electronic Sensor & Ambush Net", "电子传感器与伏击监视网"),
                    ("dhge_cg_pacification_corps", 90, "compliance_growth = 0.15\n\t\t\trequired_garrison_factor = -0.12", "Integrated Pacification Corps", "军政一体清乡维稳体系")],
                   "Airmobile Patrols", "Recon teams locate supply routes for helicopter patrols. Improves reconnaissance and speeds resistance decay.",
                   "空中机动巡防", "地面侦察分队标出补给路线，直升机把巡逻队送往道路中断处。提高侦察能力，加快抵抗度下降。"),
    ]
    air_blocks = [
        make_block("dhge_subdoc_wild_weasel_sead", "medium_aircraft", "SUBDOCTRINE_DHGE_WILD_WEASEL",
                   "GFX_doctrine_hunt_and_destroy_medium", "air", "DHGE_Electronic_Countermeasures_1955",
                   "air_cas_efficiency = 0.08\n\tair_accidents_factor = -0.10",
                   [("dhge_ww_anti_radiation_pods", 60, "air_mission_efficiency = 0.08\n\t\t\tground_attack_factor = 0.08", "Anti-Radiation Missile Pods", "反辐射导弹防空压制"),
                    ("dhge_ww_ecm_escort_corridor", 75, "air_defence_factor = 0.10\n\t\t\tair_night_penalty = -0.10", "ECM Jamming Corridors", "电子战干扰突防走廊"),
                    ("dhge_ww_sam_suppression", 90, "air_cas_efficiency = 0.10\n\t\t\tair_strategic_bomber_bombing_factor = 0.10", "Total Integrated SEAD", "全频谱防空网彻底压制")],
                   "Wild Weasel Air Defense Suppression", "Scout crews locate hostile radar. Medium aircraft build mastery while close air support gains efficiency.",
                   "野鼬鼠防空压制", "侦察机定位雷达，中型机编队引导后续攻击。训练这些机组可提高掌握度，近距支援机则获得作战效率加成。"),
        make_block("dhge_subdoc_awacs_bvr_network", "fighter_aircraft", "SUBDOCTRINE_DHGE_AWACS_BVR",
                   "GFX_doctrine_forward_interception_medium", "air", "DHGE_AWACS_Datalink_1964",
                   "air_detection = 0.12\n\tair_superiority_efficiency = 0.08",
                   [("dhge_bvr_datalink_vector", 60, "air_intercept_efficiency = 0.10\n\t\t\tair_agility_factor = 0.06", "AWACS Datalink Vectoring", "预警机数据链引导截击"),
                    ("dhge_bvr_look_down_kills", 75, "air_attack_factor = 0.10\n\t\t\tair_detection = 0.10", "Look-Down Shoot-Down Engagement", "下视下射超视距齐射"),
                    ("dhge_bvr_theater_air_dominance", 90, "air_superiority_efficiency = 0.12\n\t\t\tair_ace_generation_chance_factor = 0.15", "Theater-Wide Air Dominance", "全战区制空权绝对掌控")],
                   "Airborne Early Warning and Interception", "Airborne controllers relay tracks to fighters beyond visual range. Improves detection and air superiority missions.",
                   "预警机引导截击", "预警机把航迹交给前方战斗机，让拦截编队赶在目标转向前占位。提高空中探测和制空任务效率。"),
        make_block("dhge_subdoc_armored_cas_tankbusters", "strike_aircraft", "SUBDOCTRINE_DHGE_TANKBUSTERS",
                   "GFX_doctrine_ground_support_integration_medium", "air", "DHGE_Supersonic_CAS_1961",
                   "ground_attack_factor = 0.10\n\tair_cas_present_factor = 0.08",
                   [("dhge_tb_forward_air_controllers", 60, "air_cas_efficiency = 0.10", "Armored Forward Air Controllers", "装甲前线航空引导官"),
                    ("dhge_tb_standoff_eo_missiles", 75, "ground_attack_factor = 0.12\n\t\t\tair_defence_factor = 0.06", "Standoff Electro-Optical Salvos", "防区外光电反装甲导弹"),
                    ("dhge_tb_fulda_gap_slayer", 90, "air_cas_present_factor = 0.12\n\t\t\tair_mission_efficiency = 0.08", "Low-Altitude Armor Interdiction", "低空重甲集群猎杀体系")],
                   "Armored Close Air Support", "Forward controllers mark armored columns for low passes. Improves ground attack and the combat benefit of close air support.",
                   "装甲强击机近距支援", "前线引导员标出装甲纵队，强击机沿道路低空接敌。增强对地攻击和近距支援对地面作战的增益。"),
        make_block("dhge_subdoc_stealth_deep_strike", "heavy_aircraft", "SUBDOCTRINE_DHGE_STEALTH_STRIKE",
                   "GFX_doctrine_night_bombing_medium", "air", "DHGE_Standoff_Missile_Carrier_1964",
                   "air_strategic_bomber_bombing_factor = 0.10\n\tair_night_penalty = -0.15",
                   [("dhge_ss_low_level_penetration", 60, "air_range_factor = 0.10\n\t\t\tair_defence_factor = 0.08", "Low-Altitude Terrain Following", "低空地形跟踪隐蔽突防"),
                    ("dhge_ss_standoff_cruise_salvo", 75, "air_strategic_bomber_bombing_factor = 0.14", "Standoff Cruise Missile Salvos", "防区外战略巡航导弹齐射"),
                    ("dhge_ss_decapitation_precision", 90, "air_bombing_targetting = 0.15\n\t\t\tair_night_penalty = -0.15", "Precision Strategic Decapitation", "隐身夜间精确斩首打击")],
                   "Low-Observable Deep Strike", "Bombers approach below radar cover. Improves strategic bombing and reduces night penalties.",
                   "低可探测纵深打击", "轰炸机借地形接近目标，在防空圈外发射导弹。增强战略轰炸，减轻夜航惩罚。"),
    ]
    sea_blocks = [
        make_block("dhge_subdoc_aegis_carrier_bastion", "carriers", "SUBDOCTRINE_DHGE_AEGIS_CVBG",
                   "GFX_doctrine_carrier_operations_medium", "navy", "DHGE_Fleet_SAM_Defense_1958",
                   "navy_carrier_air_agility_factor = 0.08\n\tnavy_anti_air_attack_factor = 0.12",
                   [("dhge_acv_outer_air_battle", 60, "navy_carrier_air_attack_factor = 0.10\n\t\t\tspotting_chance = 0.10", "Outer Air Battle Intercepts", "外层防空截击圈"),
                    ("dhge_acv_aegis_vls_ring", 75, "navy_anti_air_attack_factor = 0.16\n\t\t\tscreening_efficiency = 0.10", "Aegis VLS Inner Defense Ring", "宙斯盾垂发内层拦截网"),
                    ("dhge_acv_bluewater_power", 90, "sortie_efficiency = 0.12\n\t\t\tnaval_strike_attack_factor = 0.10", "All-Weather Carrier Strike Group", "全天候核航母打击群")],
                   "Layered Carrier Defense", "Carrier patrols intercept distant threats while escorts cover the inner ring. Improves carrier aircraft agility and fleet anti-aircraft fire.",
                   "航母战斗群分层防空", "舰载机在远处截击，护航舰守住内圈。提高舰载机机动性和舰队防空火力。"),
        make_block("dhge_subdoc_arctic_ssbn_bastion", "submarines", "SUBDOCTRINE_DHGE_ARCTIC_BASTION",
                   "GFX_doctrine_naval_strike_torpedo_tactics_medium", "navy", "DHGE_Quiet_Propeller_1958",
                   "navy_submarine_defence_factor = 0.12\n\tsubmarine = { sub_visibility = -0.08 }",
                   [("dhge_asb_under_ice_patrol", 60, "submarine = { sub_visibility = -0.10 naval_speed = 0.08 }", "Under-Ice Acoustic Patrols", "北极冰下静音巡航"),
                    ("dhge_asb_hunter_killer_pack", 75, "navy_submarine_attack_factor = 0.12\n\t\t\tnavy_submarine_detection_factor = 0.12", "Submarine Escort Patrols", "潜艇护航巡逻"),
                    ("dhge_asb_slcm_coastal_strike", 90, "submarine = { torpedo_attack = 0.15 }\n\t\t\tnaval_coordination = 0.10", "Coordinated Torpedo Attacks", "舰队协同鱼雷攻击")],
                   "Submarine Bastion Patrols", "Escorts screen strategic submarines. Conventional and nuclear submarines benefit. Later rewards improve torpedoes and fleet coordination. This doctrine grants no nuclear strike capability.",
                   "潜艇堡垒巡逻", "攻击潜艇掩护战略潜艇进入巡逻区。常规潜艇和核潜艇都可受益，后续提高鱼雷攻击和舰队协同。此学说不解锁核打击。"),
    ]
    sf_blocks = [
        make_block("dhge_subdoc_counter_terror_direct_action", "{ special_forces_first special_forces_second }",
                   "SUBDOCTRINE_DHGE_DIRECT_ACTION_SF", "GFX_rangers_jaegers_training_medium", "army", "DHGE_Special_Operations_1953",
                   "special_forces_attack_factor = 0.08\n\tspecial_forces_training_time_factor = -0.10",
                   [("dhge_da_cqb_breaching", 60, "category_special_forces = { urban = { attack = 0.15 } breakthrough = 0.10 }", "Precision CQB & Hostage Rescue", "高危城市破门与精锐突击"),
                    ("dhge_da_night_optics_raids", 75, "land_night_attack = 0.12\n\t\t\tspecial_forces_cap = 0.05", "Night-Vision Direct Action", "微光夜视斩首突袭"),
                    ("dhge_da_global_rapid_insertion", 90, "special_forces_out_of_supply_factor = -0.15\n\t\t\tcategory_special_forces = { max_organisation = 8 }", "Global Rapid Insertion Teams", "全球快速投送特种群")],
                   "Direct Action Teams", "Small detachments rehearse entry into defended buildings. Improves special forces attack and shortens training time.",
                   "特战突击分队", "突击队按街区分组演练，先遣人员确认入口，后续小组接应。提高特种部队攻击力并缩短训练时间。", is_sf=True),
        make_block("dhge_subdoc_spetsnaz_deep_interdiction", "{ special_forces_first special_forces_second }",
                   "SUBDOCTRINE_DHGE_DEEP_INTERDICTION_SF", "GFX_rangers_jaegers_training_medium", "army", "DHGE_LRRP_Recon_1961",
                   "special_forces_out_of_supply_factor = -0.12\n\trecon_factor = 0.10",
                   [("dhge_sdi_rail_pipeline_sabotage", 60, "category_special_forces = { breakthrough = 0.10 soft_attack = 0.08 }", "Strategic Logistics Sabotage", "纵深铁路与能源枢纽破袭"),
                    ("dhge_sdi_missile_hunter_cells", 75, "intel_from_combat_factor = 0.15\n\t\t\tcategory_special_forces = { recon = 2 }", "Mobile Missile Hunter Cells", "敌后机动导弹发射车猎杀"),
                    ("dhge_sdi_deep_behind_lines", 90, "special_forces_cap = 0.05\n\t\t\tspecial_forces_attack_factor = 0.10", "Autonomous Deep Interdiction", "敌后百里独立持久破袭")],
                   "Long-Range Interdiction", "Patrols travel beyond regular supply routes to observe railway junctions. Improves reconnaissance and reduces supply penalties for special forces.",
                   "远程侦察与破袭", "巡逻队离开补给线，跟踪敌军铁路枢纽的调动。提高侦察能力，减轻特种部队断补时的惩罚。", is_sf=True),
    ]

    return {
        "common/doctrines/subdoctrines/land/DHGE_v600_land_subdoctrines.txt":
            "# Darkest Hour: Shattered Dawn (v6.0.0) — 4 Modern Cold War Land Subdoctrines\n\n" + "\n".join(land_blocks),
        "common/doctrines/subdoctrines/air/DHGE_v600_air_subdoctrines.txt":
            "# Darkest Hour: Shattered Dawn (v6.0.0) — 4 Modern Cold War Air Subdoctrines\n\n" + "\n".join(air_blocks),
        "common/doctrines/subdoctrines/sea/DHGE_v600_sea_subdoctrines.txt":
            "# Darkest Hour: Shattered Dawn (v6.0.0) — 2 Modern Cold War Sea Subdoctrines\n\n" + "\n".join(sea_blocks),
        "common/doctrines/subdoctrines/special_forces/DHGE_v600_sf_subdoctrines.txt":
            "# Darkest Hour: Shattered Dawn (v6.0.0) — 2 Modern Cold War Special Forces Subdoctrines\n\n" + "\n".join(sf_blocks),
    }


def patch_htd_103_114(loc_en: dict[str, str], loc_cn: dict[str, str]) -> None:
    # Add 12 Gen-4 dual-mode HTD presets (IDs 103..114) across effects, GUI, and scripted loc idempotently!
    htd_meta = [
        (103, "tank", ["USA"], "DHGE_Gen4_MBT_1978", "M1 Abrams (1978)",
         "M1 Abrams (Gen-4 MBT)", "USA | 1978 MBT | Turbine",
         "M1艾布拉姆斯主战坦克", "美国 | 1978四代主战 | 复合装甲+燃气轮机"),
        (104, "tank", ["GER", "WGR"], "DHGE_Gen4_MBT_1978", "Leopard 2A0 (1978)",
         "Leopard 2A0 (Gen-4 MBT)", "Germany | 1978 MBT | 120mm Smoothbore",
         "豹2A0主战坦克", "德国 | 1978四代主战 | 120毫米滑膛炮"),
        (105, "tank", ["SOV"], "DHGE_Gen4_MBT_1978", "T-80B Turbine MBT (1978)",
         "T-80B (Gen-4 Turbine MBT)", "USSR | 1978 MBT | Autoloader",
         "T-80B燃气轮机主战坦克", "苏联 | 1978四代主战 | 自动装弹"),
        (106, "tank", ["ENG"], "DHGE_Gen4_MBT_1978", "Challenger 1 (1978)",
         "Challenger 1 (Gen-4 MBT)", "UK | 1978 MBT | Composite Armor",
         "挑战者1主战坦克", "英国 | 1978四代主战 | 复合装甲"),
        (107, "air", ["USA", "JAP", "ISR"], "DHGE_Gen4_Multirole_Fighter_1978", "F-15A Eagle (1978)",
         "F-15A Eagle (Gen-4 Air Superiority)", "USA/JAP/ISR | 1978 Gen-4 Fighter",
         "F-15A鹰式重型制空战机", "美/日/以 | 1978四代制空 | 主动雷达超视距"),
        (108, "air", ["USA", "HOL", "BEL", "NOR", "DEN", "TUR"], "DHGE_Gen4_Multirole_Fighter_1978", "F-16A Fighting Falcon (1978)",
         "F-16A Fighting Falcon (Gen-4 Light)", "NATO | 1978 Gen-4 Multirole",
         "F-16A战隼轻型多用途战机", "北约 | 1978四代多用途战机"),
        (109, "air", ["SOV", "POL", "CZE", "EGR", "PRC"], "DHGE_Gen4_Multirole_Fighter_1978", "MiG-29 Fulcrum (1978)",
         "MiG-29 Fulcrum (Gen-4 Frontline)", "USSR / Allies | 1978 Fighter",
         "米格-29支点前线制空战机", "苏/华约/中 | 1978四代制空"),
        (110, "air", ["SOV", "PRC"], "DHGE_Gen4_Multirole_Fighter_1978", "Su-27 Flanker (1978)",
         "Su-27 Flanker (Gen-4 Heavy)", "SOV/PRC | 1978 Long-Range Heavy Fighter",
         "苏-27侧卫重型远程战机", "苏/中 | 1978四代重战 | 超远航程与制空"),
        (111, "air", ["USA"], "DHGE_Armored_CAS_A10_Su25_1976", "A-10A Thunderbolt II (1976)",
         "A-10A Thunderbolt II (Armored CAS)", "USA | 1961 CAS | 1976 gun + Maverick",
         "A-10A雷电II重甲攻击机", "美国 | 1961攻击机 | 1976年30毫米转管炮与小牛导弹"),
        (112, "air", ["FRA", "ENG", "GER", "WGR", "ITA"], "DHGE_Gen4_Multirole_Fighter_1978", "Mirage 2000 / Tornado ADV (1978)",
         "Mirage 2000 / Tornado (Euro Gen-4)", "FRA/ENG/GER/ITA | 1978 Euro Gen-4",
         "幻影2000/狂风欧陆四代战机", "法/英/德/意 | 1978欧陆四代多用途"),
        (113, "ship", ["USA", "SOV", "ENG", "JAP"], "DHGE_Aegis_VLS_Cruiser_1978", "1978型垂发导弹舰",
         "1978 VLS Missile Escort", "1978 VLS | Anti-Ship Missiles + Helo",
         "1978型垂发导弹舰", "海上大国 | 防空垂发 | 反舰导弹与直升机"),
        (114, "ship", ["USA", "SOV", "ENG", "FRA"], "DHGE_Gen4_SSN_SSBN_1978", "Ohio / Typhoon Gen-4 Submarine",
         "Ohio / Typhoon Gen-4 Submarine (1978)", "1978 Nuclear Sub | Cruise Missile",
         "俄亥俄/台风级四代核潜艇", "核大国 | 1978核潜艇 | 潜射巡航导弹"),
    ]
    for pid, kind, tags, tech, vname, en_n, en_m, cn_n, cn_m in htd_meta:
        loc_en[f"DHGE_HTD_P{pid}_NAME"] = en_n
        loc_en[f"DHGE_HTD_P{pid}_META"] = en_m
        loc_cn[f"DHGE_HTD_P{pid}_NAME"] = cn_n
        loc_cn[f"DHGE_HTD_P{pid}_META"] = cn_m

    # 1. Patch DHGE_v240_htd_effects.txt
    eff_fp = MOD / "common/scripted_effects/DHGE_v240_htd_effects.txt"
    txt = eff_fp.read_text(encoding="utf-8")
    if "DHGE_htd_list = 103" not in txt:
        # Insert 113, 114 in ship list right after 102
        anchor_ship = "\t\tif = { limit = { OR = { check_variable = { DHGE_htd_show_all = 1 } original_tag = USA original_tag = SOV original_tag = ENG original_tag = FRA } } add_to_array = { DHGE_htd_list = 102 } }"
        add_ship = (
            anchor_ship + "\n\t\t# --- v6.0.0: +2 Gen-4 Aegis VLS & Ultra-Quiet SSBN Presets (IDs 113..114) ---\n"
            "\t\tif = { limit = { OR = { check_variable = { DHGE_htd_show_all = 1 } original_tag = USA original_tag = SOV original_tag = ENG original_tag = JAP } } add_to_array = { DHGE_htd_list = 113 } }\n"
            "\t\tif = { limit = { OR = { check_variable = { DHGE_htd_show_all = 1 } original_tag = USA original_tag = SOV original_tag = ENG original_tag = FRA } } add_to_array = { DHGE_htd_list = 114 } }"
        )
        assert anchor_ship in txt, "HTD ship list anchor missing"
        txt = txt.replace(anchor_ship, add_ship, 1)

        # Insert 103..112 in land/air list right after 101
        anchor_la = "\t\tif = { limit = { OR = { check_variable = { DHGE_htd_show_all = 1 } original_tag = SOV original_tag = PRC original_tag = POL original_tag = EGR } } add_to_array = { DHGE_htd_list = 101 } }"
        la_lines = [anchor_la, "\t\t# --- v6.0.0: +10 Gen-4 MBT & Fighter/CAS Dual-Mode Presets (IDs 103..112) ---"]
        for pid, kind, tags, *_ in htd_meta:
            if kind in ("tank", "air"):
                tcond = " ".join(f"original_tag = {t}" for t in tags)
                la_lines.append(f"\t\tif = {{ limit = {{ OR = {{ check_variable = {{ DHGE_htd_show_all = 1 }} {tcond} }} }} add_to_array = {{ DHGE_htd_list = {pid} }} }}")
        assert anchor_la in txt, "HTD land/air list anchor missing"
        txt = txt.replace(anchor_la, "\n".join(la_lines), 1)

    families = {pid: ("tank" if pid <= 106 else "fighter") for pid in range(103, 113)}
    families.update({111: "cas", 113: "ffg", 114: "ssn"})

    def criteria(pid: int, key: str) -> str:
        return (f"check_variable = {{ {key} = {pid} }} "
                f"NOT = {{ has_country_flag = DHGE_v660b_htd_built_{pid} }} "
                f"DHGE_v660b_htd_{families[pid]}_can_apply = yes")

    def update(path: Path, text: str) -> None:
        raw = path.read_bytes()
        nl = "\r\n" if b"\r\n" in raw else "\n"
        if text.replace("\n", nl).encode("utf-8") != raw:
            path.write_text(text, encoding="utf-8", newline=nl)

    loc_cn["DHGE_HTD_P111_CLASSIC"] = "美国 | 1961攻击机 | 1976固定型强化"
    loc_en["DHGE_HTD_P111_CLASSIC"] = "USA | 1961 CAS | 1976 fixed upgrade"
    loc_cn["DHGE_HTD_BUILT"] = "§G已生成§!"
    loc_en["DHGE_HTD_BUILT"] = "§GBuilt§!"
    loc_cn["DHGE_HTD_CAS_FRAME"] = "§R缺机体§!"
    loc_en["DHGE_HTD_CAS_FRAME"] = "§RFrame§!"
    loc_cn["DHGE_HTD_CAS_ENGINE"] = "§R缺发动机§!"
    loc_en["DHGE_HTD_CAS_ENGINE"] = "§REngine§!"

    extra_apply = []
    for pid, kind, tags, tech, vname, *_ in htd_meta:
        family = families[pid]
        allow = criteria(pid, "DHGE_htd_target_id")
        charge = {"tank": "army", "air": "air", "ship": "navy"}[kind]
        check = {
            "tank": "has_design_based_on = medium_armor_equipment",
            "fighter": "has_design_based_on = fighter_equipment",
            "cas": "OR = { AND = { DHGE_v660b_htd_plane_designer = yes has_design_based_on = Attacker_equipment } AND = { DHGE_v660b_htd_plane_designer = no has_design_based_on = fighter_bomber_equipment } }",
            "ffg": "has_design_based_on = DD_equipment",
            "ssn": "has_design_based_on = SS_equipment",
        }[family]
        receipt = f"""\t\tif = {{
\t\t\tlimit = {{ {check} }}
\t\t\tset_country_flag = DHGE_v660b_htd_built_{pid}
\t\t\t{charge}_experience = -5
\t\t}}"""
        if kind == "tank":
            extra_apply.append(f"""\t# {pid}. {vname} (v6.0.0 Gen-4 MBT Dual-Mode)
\telse_if = {{
\t\tlimit = {{ {allow} }}
\t\tif = {{
\t\t\tlimit = {{ DHGE_v660b_htd_tank_designer = yes }}
\t\t\tcreate_equipment_variant = {{
\t\t\t\tname = "{vname}"
\t\t\t\ttype = dhge_mt_diy_1978
\t\t\t\tmodules = {{
\t\t\t\t\tturret_type_slot = dhge_tank_mbt_autoloader_turret
\t\t\t\t\tmain_armament_slot = dhge_tank_depleted_uranium_apfsds_1978
\t\t\t\t\tsuspension_type_slot = dhge_tank_hydropneumatic_1961
\t\t\t\t\tarmor_type_slot = dhge_tank_composite_armor_2_1967
\t\t\t\t\tengine_type_slot = dhge_tank_turbine_1961
\t\t\t\t}}
\t\t\t}}
\t\t}}
\t\telse = {{
\t\t\tcreate_equipment_variant = {{
\t\t\t\tname = "{vname}"
\t\t\t\ttype = dhge_mbt_equipment_1978
\t\t\t\tupgrades = {{ tank_gun_upgrade = 5 tank_armor_upgrade = 5 tank_engine_upgrade = 5 tank_reliability_upgrade = 4 }}
\t\t\t}}
\t\t}}
{receipt}
\t}}""")
        elif kind == "air":
            w1 = "dhge_air_30mm_gatling_pod_1976" if pid == 111 else "dhge_air_active_radar_aam_1978"
            w2 = "dhge_air_agm_maverick_1976" if pid == 111 else "dhge_air_rotary_cannon_20mm"
            diy_t = "dhge_cas_diy_1961" if pid == 111 else "dhge_ftr_diy_1978"
            cls_t = "dhge_cas_equipment_1961" if pid == 111 else "dhge_fighter_equipment_1978"
            extra_apply.append(f"""\t# {pid}. {vname} (v6.0.0 Gen-4 Air Dual-Mode)
\telse_if = {{
\t\tlimit = {{ {allow} }}
\t\tif = {{
\t\t\tlimit = {{ DHGE_v660b_htd_plane_designer = yes }}
\t\t\tcreate_equipment_variant = {{
\t\t\t\tname = "{vname}"
\t\t\t\ttype = {diy_t}
\t\t\t\tmodules = {{
\t\t\t\t\tfixed_main_weapon_slot = {w1}
\t\t\t\t\tfixed_auxiliary_weapon_slot_1 = {w2}
\t\t\t\t\tengine_type_slot = dhge_air_afterburner_1x
\t\t\t\t}}
\t\t\t}}
\t\t}}
\t\telse = {{
\t\t\tcreate_equipment_variant = {{
\t\t\t\tname = "{vname}"
\t\t\t\ttype = {cls_t}
\t\t\t\tupgrades = {{ plane_gun_upgrade = 5 plane_range_upgrade = 5 plane_engine_upgrade = 5 plane_reliability_upgrade = 4 }}
\t\t\t}}
\t\t}}
{receipt}
\t}}""")
        elif pid == 113:
            extra_apply.append(f"""\t# 113. {vname} (v6.0.0 Gen-4 Aegis VLS MtG)
\telse_if = {{
\t\tlimit = {{ {allow} }}
\t\tcreate_equipment_variant = {{
\t\t\tname = "{vname}"
\t\t\ttype = dhge_ffg_equipment_1978
\t\t\tmodules = {{
\t\t\t\tfixed_ship_battery_slot = ship_light_battery_4
\t\t\t\tfixed_ship_anti_air_slot = dhge_ship_vls_mk41_1978
\t\t\t\tfixed_ship_fire_control_system_slot = dhge_ship_sonar_3_bow
\t\t\t\tfixed_ship_radar_slot = dhge_ship_radar_6_sps48
\t\t\t\tfixed_ship_torpedo_slot = dhge_ship_ashm_launcher_2
\t\t\t\tfixed_ship_engine_slot = dhge_ship_gas_turbine_dd_engine_5
\t\t\t\tmid_1_custom_slot = dhge_ship_asw_heli_hangar
\t\t\t\trear_1_custom_slot = ship_depth_charge_4
\t\t\t}}
\t\t}}
{receipt}
\t}}""")
        elif pid == 114:
            extra_apply.append(f"""\t# 114. {vname} (v6.0.0 Gen-4 SSBN MtG)
\telse_if = {{
\t\tlimit = {{ {allow} }}
\t\tcreate_equipment_variant = {{
\t\t\tname = "{vname}"
\t\t\ttype = dhge_ssn_equipment_1978
\t\t\tmodules = {{
\t\t\t\tfixed_ship_torpedo_slot = dhge_ship_slcm_tomahawk_1978
\t\t\t\tfixed_ship_engine_slot = dhge_ship_nuclear_sub_engine_5
\t\t\t\tmid_1_custom_slot = dhge_ship_sonar_4_towed
\t\t\t\trear_1_custom_slot = dhge_ship_sub_anechoic_snorkel
\t\t\t}}
\t\t}}
{receipt}
\t}}""")

    # Replace only this generation, including when rerunning on a previously patched tree.
    end = txt.index("\n}\n", txt.index("\t# 102. USA/SOV"))
    start = txt.find("\n\t# 103. ", txt.index("\t# 102. USA/SOV"), end)
    txt = txt[:end if start < 0 else start] + "\n" + "\n".join(extra_apply) + txt[end:]
    for pid in (35, 44, 75):
        if f"DHGE_v660b_htd_built_{pid}" not in txt:
            start = txt.index(f"DHGE_htd_target_id = {pid} }}")
            end = txt.index("\n\t\t}\n\t\telse = {", start)
            assert "type = dhge_lt_diy_" in txt[start:end]
            txt = txt[:end] + f"\n\t\t\tif = {{ limit = {{ has_design_based_on = light_armor_equipment }} set_country_flag = DHGE_v660b_htd_built_{pid} }}" + txt[end:]
    update(eff_fp, txt)

    gui_fp = MOD / "common/scripted_guis/DHGE_htd_presets_gui.txt"
    gui = gui_fp.read_text(encoding="utf-8")
    gui = re.sub(r'^\t{5}(?:AND = \{ check_variable = \{ v = (?:10[3-9]|11[0-4]) \} .*|# --- v6.0.0: \+12 Gen-4 Dual-Mode Presets .*?)\n', '', gui, flags=re.M)
    anchor = gui.index("\n", gui.index("check_variable = { v = 102 }"))
    buttons = "".join(f"\n\t\t\t\t\tAND = {{ {criteria(pid, 'v')} }}" for pid in families)
    update(gui_fp, gui[:anchor] + buttons + gui[anchor:])

    loc_fp = MOD / "common/scripted_localisation/DHGE_v240_htd_loc.txt"
    loc = loc_fp.read_text(encoding="utf-8")
    # Remove prior generated status lines but leave earlier equipment IDs untouched.
    loc = re.sub(r"^\t{4}AND = \{ check_variable = \{ v = (?:10[3-9]|11[0-4]) \} .*\n", "", loc, flags=re.M)
    loc = re.sub(r"^\ttext = \{ trigger = \{ check_variable = \{ v = (?:10[3-9]|11[0-4]) \} .*\n", "", loc, flags=re.M)
    for suffix in ("NAME", "META"):
        anchor = loc.index("\n", loc.index(f"localization_key = DHGE_HTD_P102_{suffix}"))
        entries = []
        for pid in families:
            if suffix == "META" and pid == 111:
                entries.append("\ttext = { trigger = { check_variable = { v = 111 } DHGE_v660b_htd_plane_designer = no } localization_key = DHGE_HTD_P111_CLASSIC }")
            entries.append(f"\ttext = {{ trigger = {{ check_variable = {{ v = {pid} }} }} localization_key = DHGE_HTD_P{pid}_{suffix} }}")
        loc = loc[:anchor] + "\n" + "\n".join(entries) + loc[anchor:]
    anchor = loc.index("\n", loc.index("name = DHGE_GetHtdPresetStatus"))
    status = []
    for pid, family in families.items():
        selected = f"check_variable = {{ v = {pid} }}"
        def label(test: str, key: str) -> None:
            status.append(f"\ttext = {{ trigger = {{ {selected} {test} }} localization_key = DHGE_HTD_{key} }}")
        label(f"has_country_flag = DHGE_v660b_htd_built_{pid}", "BUILT")
        if family in ("ffg", "ssn"):
            label('NOT = { has_dlc = "Man the Guns" }', "STATUS_NOMTG")
        if pid == 111:
            label("NOT = { has_tech = DHGE_Supersonic_CAS_1961 }", "CAS_FRAME")
            label("DHGE_v660b_htd_plane_designer = yes NOT = { has_tech = DHGE_Mach2_Fighter_1958 }", "CAS_ENGINE")
        label(f"DHGE_v660b_htd_{family}_can_apply = yes", "STATUS_READY")
        label(f"DHGE_v660b_htd_{family}_ready = yes", "STATUS_NOXP")
    update(loc_fp, loc[:anchor] + "\n" + "\n".join(status) + loc[anchor:])


def patch_space_stage_12(loc_en: dict[str, str], loc_cn: dict[str, str]) -> str:
    # Extend Space Race Stage 9 -> 12 across DHGE_v290_cw_engines_effects.txt & DHGE_v290_cw_engines_loc.txt
    eff_fp = MOD / "common/scripted_effects/DHGE_v290_cw_engines_effects.txt"
    txt = eff_fp.read_text(encoding="utf-8")
    nl = "\r\n" if "\r\n" in txt else "\n"
    if "DHGE_space_first_12" not in txt:
        txt = txt.replace("check_variable = { DHGE_space_stage < 9 }", "check_variable = { DHGE_space_stage < 12 }")
        txt = txt.replace("clamp_variable = { var = DHGE_space_stage min = 1 max = 9 }", "clamp_variable = { var = DHGE_space_stage min = 1 max = 12 }")
        anch9 = (
            "\telse_if = {" + nl +
            "\t\tlimit = { check_variable = { DHGE_space_stage = 9 } NOT = { has_global_flag = DHGE_space_first_9 } }" + nl +
            "\t\tset_global_flag = DHGE_space_first_9" + nl +
            "\t\tset_variable = { global.DHGE_space_winner_9 = THIS }" + nl +
            "\t\tset_temp_variable = { DHGE_t_is_world_first = 1 }" + nl +
            "\t}"
        )
        assert anch9 in txt, "Space stage 9 anchor missing"
        add10_12 = []
        for s in (10, 11, 12):
            add10_12.append(
                f"\telse_if = {{{nl}"
                f"\t\tlimit = {{ check_variable = {{ DHGE_space_stage = {s} }} NOT = {{ has_global_flag = DHGE_space_first_{s} }} }}{nl}"
                f"\t\tset_global_flag = DHGE_space_first_{s}{nl}"
                f"\t\tset_variable = {{ global.DHGE_space_winner_{s} = THIS }}{nl}"
                f"\t\tset_temp_variable = {{ DHGE_t_is_world_first = 1 }}{nl}"
                f"\t}}"
            )
        txt = txt.replace(anch9, anch9 + nl + nl.join(add10_12), 1)

        # Add Stage 12 Space Shuttle idea upgrade right after Stage 9 lunar triumph
        anch_lunar = "\t\tadd_ideas = DHGE_v290_idea_space_lunar_triumph" + nl + "\t}"
        assert anch_lunar in txt, "Space lunar idea anchor missing"
        txt = txt.replace(
            anch_lunar,
            anch_lunar + nl +
            "\telse_if = {" + nl +
            "\t\tlimit = { check_variable = { DHGE_space_stage = 12 } }" + nl +
            "\t\tremove_ideas = { DHGE_v290_idea_space_lunar_triumph }" + nl +
            "\t\tadd_ideas = DHGE_v600_idea_space_shuttle_era" + nl +
            "\t}",
            1,
        )
        # Allow AI era pacing up to 1971/1975/1979 for Stages 10/11/12
        anch_ai = "\t\t\t\t\t\tAND = { check_variable = { DHGE_space_stage = 8 } DHGE_cw_year_1967 = yes }"
        assert anch_ai in txt
        txt = txt.replace(
            anch_ai,
            anch_ai + nl +
            "\t\t\t\t\t\tAND = { check_variable = { DHGE_space_stage = 9 } DHGE_cw_year_1971 = yes }" + nl +
            "\t\t\t\t\t\tAND = { check_variable = { DHGE_space_stage = 10 } DHGE_cw_year_1975 = yes }" + nl +
            "\t\t\t\t\t\tAND = { check_variable = { DHGE_space_stage = 11 } DHGE_cw_year_1979 = yes }",
            1,
        )
        eff_fp.write_text(txt, encoding="utf-8")

    # Extend scripted_localisation for stages 10..12
    sloc_fp = MOD / "common/scripted_localisation/DHGE_v290_cw_engines_loc.txt"
    stxt = sloc_fp.read_text(encoding="utf-8")
    snl = "\r\n" if "\r\n" in stxt else "\n"
    if "DHGE_V290_SM_12" not in stxt:
        a_sm = '\ttext = { trigger = { check_variable = { DHGE_space_stage = 9 } } localization_key = "DHGE_V290_SM_9" }'
        assert a_sm in stxt
        stxt = stxt.replace(
            a_sm,
            a_sm + snl +
            '\ttext = { trigger = { check_variable = { DHGE_space_stage = 10 } } localization_key = "DHGE_V290_SM_10" }' + snl +
            '\ttext = { trigger = { check_variable = { DHGE_space_stage = 11 } } localization_key = "DHGE_V290_SM_11" }' + snl +
            '\ttext = { trigger = { check_variable = { DHGE_space_stage = 12 } } localization_key = "DHGE_V290_SM_12" }',
            1,
        )
        a_ns = '\ttext = { trigger = { check_variable = { global.DHGE_space_last_news_stage = 8 } } localization_key = "DHGE_V290_SM_8" }'
        assert a_ns in stxt
        stxt = stxt.replace(
            a_ns + snl + '\ttext = { localization_key = "DHGE_V290_SM_9" }',
            a_ns + snl +
            '\ttext = { trigger = { check_variable = { global.DHGE_space_last_news_stage = 9 } } localization_key = "DHGE_V290_SM_9" }' + snl +
            '\ttext = { trigger = { check_variable = { global.DHGE_space_last_news_stage = 10 } } localization_key = "DHGE_V290_SM_10" }' + snl +
            '\ttext = { trigger = { check_variable = { global.DHGE_space_last_news_stage = 11 } } localization_key = "DHGE_V290_SM_11" }' + snl +
            '\ttext = { localization_key = "DHGE_V290_SM_12" }',
            1,
        )
        sloc_fp.write_text(stxt, encoding="utf-8")

    # Also update any SGUI check for DHGE_space_stage < 9 -> < 12
    for sg_fp in (MOD / "common/scripted_guis").glob("*.txt"):
        sg_t = sg_fp.read_text(encoding="utf-8")
        if "DHGE_space_stage < 9" in sg_t:
            sg_fp.write_text(sg_t.replace("DHGE_space_stage < 9", "DHGE_space_stage < 12"), encoding="utf-8")

    loc_en.update({
        "DHGE_V290_SM_10": "Stage 10: Permanent Orbital Space Station (Salyut / Skylab)",
        "DHGE_V290_SM_11": "Stage 11: International Orbital Docking (Apollo-Soyuz)",
        "DHGE_V290_SM_12": "Stage 12: Reusable Space Shuttle Orbiter",
        "DHGE_v600_idea_space_shuttle_era": "Reusable Orbital Shuttle Supremacy",
    })
    loc_cn.update({
        "DHGE_V290_SM_10": "阶段10：常驻轨道空间站（礼炮/天空实验室）",
        "DHGE_V290_SM_11": "阶段11：跨国轨道对接（阿波罗—联盟号）",
        "DHGE_V290_SM_12": "阶段12：可重复使用航天飞机纪元",
        "DHGE_v600_idea_space_shuttle_era": "航天飞机轨道霸权",
    })
    return """# Darkest Hour: Shattered Dawn (v6.0.0) — Space Stage 12 & Gen-4 Capstone Ideas
ideas = {
	country = {
		DHGE_v600_idea_space_shuttle_era = {
			picture = generic_research_bonus
			modifier = {
				research_speed_factor = 0.10
				decryption_power_factor = 0.25
				army_intel_factor = 0.20
				airforce_intel_factor = 0.20
				navy_intel_factor = 0.20
				political_power_gain = 0.15
				stability_factor = 0.06
			}
		}
	}
}
"""


def write_yml(path: Path, lang: str, mapping: dict[str, str]) -> None:
    lines = [f"{lang}:"]
    for k, v in mapping.items():
        safe = v.replace('"', "'")
        lines.append(f' {k}:0 "{safe}"')
    path.write_text("\n".join(lines) + "\n", encoding="utf-8-sig", newline="\n")


def main() -> None:
    loc_en: dict[str, str] = {}
    loc_cn: dict[str, str] = {}

    (MOD / "common/technologies/DHGE_v600_gen4_techs.txt").write_text(build_gen4_techs(loc_en, loc_cn), encoding="utf-8", newline="\n")
    (MOD / "common/units/equipment/zzz_DHGE_v600_gen4_eq.txt").write_text(build_gen4_equipment(loc_en, loc_cn), encoding="utf-8", newline="\n")
    tm, pm, sm = build_gen4_modules(loc_en, loc_cn)
    (MOD / "common/units/equipment/modules/DHGE_v600_tank_gen4_modules.txt").write_text(tm, encoding="utf-8", newline="\n")
    (MOD / "common/units/equipment/modules/DHGE_v600_plane_gen4_modules.txt").write_text(pm, encoding="utf-8", newline="\n")
    (MOD / "common/units/equipment/modules/DHGE_v600_ship_gen4_modules.txt").write_text(sm, encoding="utf-8", newline="\n")
    (MOD / "interface/DHGE_v600_gen4_tech_eq.gfx").write_text(build_gen4_gfx(), encoding="utf-8", newline="\n")
    (MOD / "common/special_projects/projects/DHGE_v600_projects.txt").write_text(build_v600_special_projects(loc_en, loc_cn), encoding="utf-8", newline="\n")

    for rel, content in build_subdoctrines(loc_en, loc_cn).items():
        (MOD / rel).write_text(content, encoding="utf-8", newline="\n")

    patch_htd_103_114(loc_en, loc_cn)
    (MOD / "common/ideas/DHGE_v600_gen4_ideas.txt").write_text(patch_space_stage_12(loc_en, loc_cn), encoding="utf-8", newline="\n")

    write_yml(MOD / "localisation/english/DHGE_v600_gen4_l_english.yml", "l_english", loc_en)
    write_yml(MOD / "localisation/simp_chinese/DHGE_v600_gen4_l_simp_chinese.yml", "l_simp_chinese", loc_cn)
    print(f"[build_v600_gen4] Wrote 12 Gen-4 techs, 9 eq, 16 modules, 6 SPs (56 total), 12 subdoctrines, 12 HTD (114 total), Space Stage 12, {len(loc_en)} EN/CN loc keys")


if __name__ == "__main__":
    main()
