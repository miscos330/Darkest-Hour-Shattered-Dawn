#!/usr/bin/env python3
"""Build v6.0.0 Finale:
1. Five-Track 1980 Grand Endings (20 events = 4 outcomes x 5 tracks)
2. Dynamic Replay Director (DHGE_rule_replay_director: OFF / COHERENT_CHAOS / REACTIVE_AI)
3. Dynamic AI Difficulty 2.0 (4-tier zero-combat-cheat 90-day adaptive DM)
4. Super Events #121-#144 (+24 -> 144/144 hard ceiling per DG-6)
5. Path Guide 3.0 (22 -> 26 scrollable pages)
6. 10th Map Mode: DHGE_ideology_sphere_map_mode (update_daily = no, zero daily tick cost)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MOD = ROOT / "mod"
sys.path.insert(0, str(ROOT / "tools"))
from dhge_v630_event_pictures import superevent_sounds, theme_pictures  # noqa: E402


def build_endings_events(loc_en: dict[str, str], loc_cn: dict[str, str]) -> str:
    # 20 Grand Endings (4 categories x 5 Cold War Tracks) + firing matching Grand Ending Super Event (#133-#144)
    endings = [
        # Track 1: Yalta Cold War (1..4)
        (1, 134, "1980 Finale [Yalta]: Superpower Hegemony",
         "From Berlin to the Pacific Rim, your alliance stands unchallenged as the undisputed architect of the late twentieth century.",
         "1980终局【雅尔塔】：超级大国单极霸权",
         "从柏林到环太平洋，你的同盟以压倒性工业、科技与核威慑实力确立了二十世纪末无可撼动的全球主导秩序。",
         "Enter the 1980s as undisputed hegemon", "以无可匹敌的姿态迈入八十年代"),
        (2, 133, "1980 Finale [Yalta]: The Great Detente",
         "Helsinki, SALT II, and orbital docking have forged a durable framework of peaceful coexistence across a still-divided globe.",
         "1980终局【雅尔塔】：伟大的战略缓和",
         "赫尔辛基协定、SALT II 与轨道对接共同铸就了冷战超级大国之间的长期和平共处架构，人类远离了核毁灭深渊。",
         "Preserve the peace of Helsinki", "守护赫尔辛基与核和平红利"),
        (3, 141, "1980 Finale [Yalta]: Multipolar Equilibrium",
         "Neither Washington nor Moscow rules alone; an industrialized Europe, resurgent Asia, and sovereign Global South share the 1980 world stage.",
         "1980终局【雅尔塔】：多极均势新纪元",
         "华盛顿与莫斯科不再独占世界舞台，复兴的欧洲、崛起的东亚与不结盟南方大国共同塑造了多极制衡的1980年。",
         "Navigate the multipolar century", "拥抱多极制衡的崭新世纪"),
        (4, 144, "1980 Finale [Yalta]: Nuclear Twilight",
         "Years of DEFCON alerts and proxy wars leave a scarred but surviving world clinging to second-strike deterrence.",
         "1980终局【雅尔塔】：核黄昏下的残存文明",
         "历经无数次最高战备与代理人风暴，人类在二次核反击的恐怖平衡中艰难迎来了1980年的黎明。",
         "Rebuild from the brink of the abyss", "在深渊边缘重建人类秩序"),
        # Track 2: Axis Cold War (5..8)
        (5, 135, "1980 Finale [Axis]: Continental Supremacy",
         "Berlin's industrial bloc spans Europe from the Atlantic to the Urals, projecting fourth-generation armor and space power worldwide.",
         "1980终局【轴心冷战】：欧陆铁幕霸权",
         "从大西洋到乌拉尔的庞大欧陆工业体系在技术官僚治下度过了危机，以四代重甲与航天力量屹立于1980年。",
         "Seal the continental century", "铸就欧陆新秩序百年基业"),
        (6, 135, "1980 Finale [Axis]: Technocratic Thaw",
         "Pragmatic reforms and trans-oceanic trade accords soften the iron bloc into a cautious global economic competition.",
         "1980终局【轴心冷战】：技术官僚解冻",
         "务实的经济松绑与跨洋贸易协议逐渐软化了铁幕对峙，冷战转向以微电子与太空竞赛为核心的长期博弈。",
         "Guide the gradual continental reform", "引导欧陆体系平稳转型"),
        (7, 136, "1980 Finale [Axis]: Eurasian Fracture",
         "Rivalries between Europe, the Pacific Sphere, and revived eastern republics split Eurasia into competing armed camps.",
         "1980终局【轴心冷战】：欧亚阵营裂解",
         "欧陆、太平洋与欧亚腹地的利益冲突彻底爆发，旧轴心胜利者的联盟在1980年裂解为互相戒备的武装极点。",
         "Brace for a fractured Eurasian decade", "在裂解的欧亚棋局中坚守霸权"),
        (8, 136, "1980 Finale [Axis]: Twilight of Iron",
         "Overextension, partisan insurgencies, and energy shocks erode continental hegemony as 1980 dawns in uncertainty.",
         "1980终局【轴心冷战】：钢铁黄昏",
         "过度扩张、纵深游击损耗与石油冲击不断侵蚀欧陆帝国根基，1980年的钟声伴随着漫长黄昏的预兆。",
         "Hold the line against the tide of history", "竭力延缓历史浪潮的冲击"),
        # Track 3: Red Europe (9..12)
        (9, 137, "1980 Finale [Red Europe]: Horizon of the World Commune",
         "From Lisbon to Vladivostok, federated socialist republics celebrate forty-seven years of transformation and orbital triumph.",
         "1980终局【红色欧洲】：赤色欧陆地平线",
         "从里斯本到海参崴，红色欧陆各共和国以宏伟的工业网格与航天丰碑共同迎来了1980年的盛大庆典。",
         "March toward the socialist twenty-first century", "迈向赤色二十一世纪"),
        (10, 138, "1980 Finale [Red Europe]: Cybernetic Coexistence",
         "OGAS mainframe planning and Atlantic naval hotlines stabilize a prosperous, high-tech socialist Europe alongside the Americas.",
         "1980终局【红色欧洲】：控制论共存纪元",
         "全欧控制论计算网络与大西洋危机热线共同支撑起一个繁荣、高科技的红色欧洲，与美洲形成稳定核均势。",
         "Expand the cybernetic planning grid", "深化控制论科技与和平共存"),
        (11, 138, "1980 Finale [Red Europe]: Polycentric Socialism",
         "Paris, Rome, Belgrade, and Moscow chart divergent socialist roads, transforming the Red Bloc into a lively multipolar federation.",
         "1980终局【红色欧洲】：多中心社会主义",
         "巴黎、罗马、贝尔格莱德与莫斯科走出各具特色的革新道路，红色阵营演进为充满张力的多中心联邦。",
         "Balance unity and national autonomy", "在多元路线间维系阵营凝聚"),
        (12, 137, "1980 Finale [Red Europe]: Red Dusk",
         "Chronic defense spending and transatlantic embargoes strain the vanguard states as a new generation demands sweeping renewal.",
         "1980终局【红色欧洲】：赤色薄暮与革新呼声",
         "沉重的军备负担与跨大西洋封锁考验着老化的体制，新一代公民在1980年发出要求深刻改革的时代强音。",
         "Prepare for the coming era of reform", "直面即将到来的体制革新大考"),
        # Track 4: Broken Eagle / 2ACW (13..16)
        (13, 139, "1980 Finale [Broken Eagle]: Reunited Republic",
         "Healed from the scars of the Second Civil War, a reconstructed North American giant reclaims global leadership by 1980.",
         "1980终局【断翼之鹰】：重塑合众国荣光",
         "彻底抚平第二次美国内战的撕裂创伤，浴火重生的北美工业巨头在1980年以焕然一新的姿态重登世界之巅。",
         "Honor the second founding", "致敬浴火重生的第二次立国"),
        (14, 140, "1980 Finale [Broken Eagle]: Continental Federation",
         "Successor republics across North America bind themselves into a peaceful customs, rail, and mutual-defense confederation.",
         "1980终局【断翼之鹰】：北美大陆邦联和解",
         "北美各继任共和国摒弃兵戎，以跨洲铁路、统一关税与共同防务条约构筑起和平共荣的大陆邦联体系。",
         "Celebrate continental reconciliation", "铭记北美大陆的历史性和解"),
        (15, 140, "1980 Finale [Broken Eagle]: Rival Americas",
         "Fortified borders still divide the Mississippi and Rockies, turning the Western Hemisphere into a permanent multipolar arena.",
         "1980终局【断翼之鹰】：列国并立的美洲",
         "密西西比河与落基山脉两侧依然横亘着重兵防线，西半球以永久多极对峙的形态步入八十年代。",
         "Guard the continental balance of power", "守护美洲大陆的战略均势"),
        (16, 139, "1980 Finale [Broken Eagle]: Shattered Hemisphere",
         "Decades of hemispheric strife leave the Americas fractured while Eurasian and Pacific powers dictate the 1980 global order.",
         "1980终局【断翼之鹰】：破碎西半球",
         "漫长的内耗与分裂令昔日新大陆灯塔黯淡无光，世界权力的中心已永久东移至欧亚与太平洋两岸。",
         "Vow never to surrender sovereignty", "在逆境中坚守独立与重生希望"),
        # Track 5: Tripolar / Multipolar (17..20)
        (17, 141, "1980 Finale [Tripolar]: Grand Three-Pole Equilibrium",
         "Three nuclear superpowers balance one another across three oceans — tense, vigilant, yet locked out of suicidal total war.",
         "1980终局【三极冷战】：三足鼎立大均势",
         "三大核超级大国横跨三大洋彼此牵制，既充满刀锋上的警觉，又因三方制衡而奇迹般避免了全面核大战。",
         "Master the art of three-way diplomacy", "精研三极合纵连横的战略艺术"),
        (18, 142, "1980 Finale [Multipolar]: Renaissance of the Global South",
         "Empowered by decolonization, oil sovereignty, and New Delhi summits, Asia, Africa, and Latin America rise as independent poles.",
         "1980终局【多极世界】：全球南方觉醒盛世",
         "借去殖民化浪潮、资源主权与不结盟运动之势，亚非拉新兴大国在1980年成为左右世界格局的独立支柱。",
         "Champion the multipolar renaissance", "高举新兴世界自主复兴大旗"),
        (19, 143, "1980 Finale [Multipolar]: Orbital & Technological Dawn",
         "Reusable shuttles, GPS constellations, and fourth-generation engineering carry humanity beyond Cold War borders into the space age.",
         "1980终局【多极世界】：航天飞机与信息曙光",
         "可重复使用航天飞机、全球卫星导航与微电子革命超越了意识形态铁幕，将人类带向太空与信息文明黎明。",
         "Look upward to the orbital frontier", "仰望星辰大海的新边疆"),
        (20, 144, "1980 Finale [Shattered Dawn]: Chronicle Complete (1933-1980)",
         "Forty-seven turbulent years — from Weimar's twilight through World War and Cold War to 1980 — stand inscribed in history.",
         "1980终局【破碎黎明】：全纪元编年落幕（1933—1980）",
         "从1933年魏玛黄昏、全面大战到冷战，直至1980年，长达四十七载波澜壮阔的架空史诗已铭刻于史册。",
         "Close the chronicle & continue sandbox play", "合上四十七年编年史并继续自由推演"),
    ]
    lines = [
        "# Darkest Hour: Shattered Dawn (v6.0.0) — Five-Track 1980 Grand Endings (20 Endings)",
        "add_namespace = DHGE_v600_end",
        "",
    ]
    pictures = theme_pictures("endings_1980", [f"DHGE_v600_end.{e[0]}" for e in endings])
    for num, se_id, en_t, en_d, cn_t, cn_d, opt_en, opt_cn in endings:
        eid = f"DHGE_v600_end.{num}"
        loc_en[f"{eid}.t"] = en_t
        loc_en[f"{eid}.d"] = en_d
        loc_en[f"{eid}.a"] = opt_en
        loc_cn[f"{eid}.t"] = cn_t
        loc_cn[f"{eid}.d"] = cn_d
        loc_cn[f"{eid}.a"] = opt_cn
        lines.extend([
            "country_event = {",
            f"\tid = {eid}",
            f"\ttitle = {eid}.t",
            f"\tdesc = {eid}.d",
            f"\tpicture = {pictures[eid]}",
            "\tis_triggered_only = yes",
            "\toption = {",
            f"\t\tname = {eid}.a",
            "\t\tadd_political_power = 150",
            "\t\tadd_stability = 0.05",
            f"\t\tDHGE_fire_super_event_{se_id} = yes",
            f'\t\tlog = "DHGE_V600_ENDING id={eid} se={se_id} tag=[THIS.GetTag]"',
            "\t}",
            "}",
            "",
        ])
    return "\n".join(lines)


def build_replay_director_and_dynamic_ai(loc_en: dict[str, str], loc_cn: dict[str, str]) -> tuple[str, str, str, str]:
    rules = """# Darkest Hour: Shattered Dawn (v6.0.0) — Dynamic Replay Director Game Rule
DHGE_rule_replay_director = {
	name = "DHGE_RULE_REPLAY_DIRECTOR"
	group = "DHGE_GAME_RULES_GROUP"
	default = {
		name = DHGE_DIRECTOR_OFF
		text = "DHGE_DIRECTOR_OFF_TEXT"
		desc = "DHGE_DIRECTOR_OFF_DESC"
		allow_achievements = yes
	}
	option = {
		name = DHGE_DIRECTOR_COHERENT_CHAOS
		text = "DHGE_DIRECTOR_CHAOS_TEXT"
		desc = "DHGE_DIRECTOR_CHAOS_DESC"
		allow_achievements = yes
	}
	option = {
		name = DHGE_DIRECTOR_REACTIVE_AI
		text = "DHGE_DIRECTOR_REACTIVE_TEXT"
		desc = "DHGE_DIRECTOR_REACTIVE_DESC"
		allow_achievements = yes
	}
}
"""
    dm = """# Darkest Hour: Shattered Dawn (v6.0.0) — Dynamic AI Difficulty 2.0 (Zero Combat Cheats!)
# Scales ONLY economic/industrial/research/PP cadence over 90-day pulses. Zero attack/defense/org cheats.
DHGE_v600_dynamic_ai_dm = {
	icon = "GFX_idea_DHGE_idea_industry_04"
	enable = { is_ai = yes }
	remove_trigger = { is_ai = no }

	industrial_capacity_factory = DHGE_v600_dai_ic
	production_speed_buildings_factor = DHGE_v600_dai_build
	research_speed_factor = DHGE_v600_dai_res
	political_power_factor = DHGE_v600_dai_pp
}
"""
    eff = """# Darkest Hour: Shattered Dawn (v6.0.0) — Dynamic Replay Director, Dynamic AI 2.0 & 1980 Ending Dispatch
DHGE_v600_init_replay_director_effect = {
	if = {
		limit = { has_game_rule = { rule = DHGE_rule_replay_director option = DHGE_DIRECTOR_COHERENT_CHAOS } }
		set_global_flag = DHGE_v600_director_chaos_active
		# Deterministic regional pivot seeding wired to live Butterfly Scenario AI plans (0 MP OOS)
		random_list = {
			34 = {
				set_global_flag = DHGE_v600_chaos_pack_red_europe
				set_global_flag = DHGE_butterfly_red_europe
			}
			33 = {
				set_global_flag = DHGE_v600_chaos_pack_monarchist_entente
				set_global_flag = DHGE_butterfly_crowned_world
			}
			33 = {
				set_global_flag = DHGE_v600_chaos_pack_pacific_storm
				set_global_flag = DHGE_butterfly_pacific_mirage
			}
		}
		log = "DHGE_V600_DIRECTOR mode=COHERENT_CHAOS initialized"
	}
	else_if = {
		limit = { has_game_rule = { rule = DHGE_rule_replay_director option = DHGE_DIRECTOR_REACTIVE_AI } }
		set_global_flag = DHGE_v600_director_reactive_active
		log = "DHGE_V600_DIRECTOR mode=REACTIVE_AI initialized"
	}
}

DHGE_v600_reactive_director_pulse_effect = {
	if = {
		limit = {
			has_global_flag = DHGE_v600_director_reactive_active
			NOT = { has_global_flag = DHGE_v600_reactive_cd }
		}
		set_global_flag = { flag = DHGE_v600_reactive_cd value = 1 days = 180 }
		if = {
			limit = { any_country = { is_ai = no exists = yes } }
			random_country = {
				limit = { is_ai = no exists = yes }
				save_event_target_as = dhge_v600_human_anchor
			}
			if = {
				limit = {
					has_event_target = dhge_v600_human_anchor
					event_target:dhge_v600_human_anchor = { num_of_factories > 99 }
				}
				every_country = {
					limit = {
						is_ai = yes
						is_major = yes
						NOT = { is_in_faction_with = event_target:dhge_v600_human_anchor }
						NOT = { is_subject_of = event_target:dhge_v600_human_anchor }
						NOT = { tag = event_target:dhge_v600_human_anchor }
					}
					add_ai_strategy = { type = antagonize id = event_target:dhge_v600_human_anchor value = 25 }
					add_ai_strategy = { type = contain id = event_target:dhge_v600_human_anchor value = 20 }
				}
			}
		}
	}
}

DHGE_v600_dynamic_ai_pulse_effect = {
	if = {
		limit = {
			has_game_rule = { rule = DHGE_rule_ai_difficulty option = DHGE_AI_DIFF_DYNAMIC }
			NOT = { has_global_flag = DHGE_v600_dai_90d_cd }
		}
		set_global_flag = { flag = DHGE_v600_dai_90d_cd value = 1 days = 85 }
		# Determine human snowball tier (1..4) without any combat cheats
		set_temp_variable = { DHGE_t_human_ic = 0 }
		every_country = {
			limit = { is_ai = no }
			if = { limit = { check_variable = { num_of_factories > DHGE_t_human_ic } } set_temp_variable = { DHGE_t_human_ic = num_of_factories } }
		}
		set_temp_variable = { DHGE_t_ic_b = 0.05 }
		set_temp_variable = { DHGE_t_bl_b = 0.05 }
		set_temp_variable = { DHGE_t_rs_b = 0.03 }
		set_temp_variable = { DHGE_t_pp_b = 0.05 }
		if = {
			limit = { check_variable = { DHGE_t_human_ic > 299 } }
			set_temp_variable = { DHGE_t_ic_b = 0.22 }
			set_temp_variable = { DHGE_t_bl_b = 0.20 }
			set_temp_variable = { DHGE_t_rs_b = 0.12 }
			set_temp_variable = { DHGE_t_pp_b = 0.18 }
		}
		else_if = {
			limit = { check_variable = { DHGE_t_human_ic > 179 } }
			set_temp_variable = { DHGE_t_ic_b = 0.15 }
			set_temp_variable = { DHGE_t_bl_b = 0.14 }
			set_temp_variable = { DHGE_t_rs_b = 0.08 }
			set_temp_variable = { DHGE_t_pp_b = 0.12 }
		}
		else_if = {
			limit = { check_variable = { DHGE_t_human_ic > 99 } }
			set_temp_variable = { DHGE_t_ic_b = 0.10 }
			set_temp_variable = { DHGE_t_bl_b = 0.09 }
			set_temp_variable = { DHGE_t_rs_b = 0.05 }
			set_temp_variable = { DHGE_t_pp_b = 0.08 }
		}
		every_country = {
			limit = {
				is_ai = yes
				is_major = yes
				NOT = { has_country_flag = DH_Country_Optimised }
			}
			set_variable = { DHGE_v600_dai_ic = DHGE_t_ic_b }
			set_variable = { DHGE_v600_dai_build = DHGE_t_bl_b }
			set_variable = { DHGE_v600_dai_res = DHGE_t_rs_b }
			set_variable = { DHGE_v600_dai_pp = DHGE_t_pp_b }
			if = {
				limit = { NOT = { has_dynamic_modifier = { modifier = DHGE_v600_dynamic_ai_dm } } }
				add_dynamic_modifier = { modifier = DHGE_v600_dynamic_ai_dm }
			}
		}
	}
}

DHGE_v600_dispatch_1980_ending_effect = {
	if = {
		limit = {
			DHGE_cw_year_1980 = yes
			NOT = { has_global_flag = DHGE_v600_1980_ending_fired }
		}
		set_global_flag = DHGE_v600_1980_ending_fired
		every_country = {
			limit = { is_ai = no }
			if = {
				limit = { check_variable = { global.DHGE_cw_track_id = 2 } }
				if = { limit = { num_of_factories > 249 } country_event = { id = DHGE_v600_end.5 days = 3 } }
				else_if = { limit = { check_variable = { global.DHGE_defcon_level > 3 } } country_event = { id = DHGE_v600_end.6 days = 3 } }
				else_if = { limit = { has_war = yes } country_event = { id = DHGE_v600_end.7 days = 3 } }
				else = { country_event = { id = DHGE_v600_end.8 days = 3 } }
			}
			else_if = {
				limit = { check_variable = { global.DHGE_cw_track_id = 3 } }
				if = { limit = { num_of_factories > 249 } country_event = { id = DHGE_v600_end.9 days = 3 } }
				else_if = { limit = { check_variable = { global.DHGE_defcon_level > 3 } } country_event = { id = DHGE_v600_end.10 days = 3 } }
				else_if = { limit = { has_war = yes } country_event = { id = DHGE_v600_end.11 days = 3 } }
				else = { country_event = { id = DHGE_v600_end.12 days = 3 } }
			}
			else_if = {
				limit = { check_variable = { global.DHGE_cw_track_id = 4 } }
				if = { limit = { num_of_factories > 249 } country_event = { id = DHGE_v600_end.13 days = 3 } }
				else_if = { limit = { check_variable = { global.DHGE_defcon_level > 3 } } country_event = { id = DHGE_v600_end.14 days = 3 } }
				else_if = { limit = { has_war = yes } country_event = { id = DHGE_v600_end.15 days = 3 } }
				else = { country_event = { id = DHGE_v600_end.16 days = 3 } }
			}
			else_if = {
				limit = { check_variable = { global.DHGE_cw_track_id = 5 } }
				if = { limit = { check_variable = { DHGE_space_stage > 11 } } country_event = { id = DHGE_v600_end.19 days = 3 } }
				else_if = { limit = { num_of_factories > 249 } country_event = { id = DHGE_v600_end.17 days = 3 } }
				else_if = { limit = { check_variable = { global.DHGE_defcon_level > 3 } } country_event = { id = DHGE_v600_end.18 days = 3 } }
				else = { country_event = { id = DHGE_v600_end.20 days = 3 } }
			}
			else = {
				if = { limit = { num_of_factories > 249 } country_event = { id = DHGE_v600_end.1 days = 3 } }
				else_if = { limit = { check_variable = { global.DHGE_defcon_level > 3 } } country_event = { id = DHGE_v600_end.2 days = 3 } }
				else_if = { limit = { check_variable = { global.DHGE_defcon_level < 2 } } country_event = { id = DHGE_v600_end.4 days = 3 } }
				else = { country_event = { id = DHGE_v600_end.3 days = 3 } }
			}
		}
	}
}
"""
    oa = """# Darkest Hour: Shattered Dawn (v6.0.0) — Replay Director, Dynamic AI 2.0 & 1980 Ending Hooks (Zero on_daily)
on_actions = {
	on_startup = {
		effect = {
			if = { limit = { NOT = { AND = { has_start_date > 1949.12.31 has_start_date < 1950.1.2 OR = { has_game_rule = { rule = DHGE_M50_MODE option = M50_MANUAL } has_game_rule = { rule = DHGE_M50_MODE option = M50_AUTO } } } } } 
			if = {
				limit = { NOT = { has_global_flag = DHGE_v600_startup_init_done } }
				set_global_flag = DHGE_v600_startup_init_done
				random_country = {
					limit = { exists = yes }
					DHGE_v600_init_replay_director_effect = yes
				}
			}
		}
		}
	}
	on_monthly = {
		effect = {
			if = { limit = { NOT = { AND = { has_global_flag = DHGE_s50_world OR = { has_game_rule = { rule = DHGE_M50_MODE option = M50_MANUAL } has_game_rule = { rule = DHGE_M50_MODE option = M50_AUTO } } } } } 
			if = {
				limit = { NOT = { has_global_flag = DHGE_v600_month_lock } }
				set_global_flag = { flag = DHGE_v600_month_lock value = 1 days = 25 }
				DHGE_v600_dynamic_ai_pulse_effect = yes
				DHGE_v600_reactive_director_pulse_effect = yes
				DHGE_v600_dispatch_1980_ending_effect = yes
			}
		}
		}
	}
}
"""
    loc_en.update({
        "DHGE_RULE_REPLAY_DIRECTOR": "Dynamic Replay Director",
        "DHGE_DIRECTOR_OFF_TEXT": "Standard (Off)",
        "DHGE_DIRECTOR_OFF_DESC": "Follow standard Historical / Butterfly preset choices with no dynamic director intervention.",
        "DHGE_DIRECTOR_CHAOS_TEXT": "Coherent Chaos (Regional Alt-Packs)",
        "DHGE_DIRECTOR_CHAOS_DESC": "At the start, picks one consistent set of alternate-history scenarios, the same for every player in multiplayer.",
        "DHGE_DIRECTOR_REACTIVE_TEXT": "Reactive AI Balancing Director",
        "DHGE_DIRECTOR_REACTIVE_DESC": "Once a player passes 100 factories, rival powers band together to contain them.",
        "DHGE_v600_dynamic_ai_dm": "Adaptive Strategic Industry (Dynamic AI 2.0)",
    })
    loc_cn.update({
        "DHGE_RULE_REPLAY_DIRECTOR": "动态重玩导演",
        "DHGE_DIRECTOR_OFF_TEXT": "标准模式（关闭）",
        "DHGE_DIRECTOR_OFF_DESC": "遵循标准史实或蝴蝶世界预设，不启用动态重玩导演干预。",
        "DHGE_DIRECTOR_CHAOS_TEXT": "连贯架空混沌（区域联动包）",
        "DHGE_DIRECTOR_CHAOS_DESC": "开局时随机选定一组连贯的架空剧本，联机时各方相同。",
        "DHGE_DIRECTOR_REACTIVE_TEXT": "响应型动态外交导演",
        "DHGE_DIRECTOR_REACTIVE_DESC": "玩家工厂超过100座后，敌对大国会联手遏制。",
        "DHGE_v600_dynamic_ai_dm": "自适应战略工业动员（动态AI 2.0）",
    })
    return rules, dm, eff, oa


def build_super_events_121_144(loc_en: dict[str, str], loc_cn: dict[str, str]) -> tuple[str, str]:
    # 24 new Super Events (#121..#144, hard ceiling 144/144 per DG-6)
    se_specs = [
        (121, "DHGE_se_111_sino_soviet_clash.dds" if False else "DHGE_se_120_first_satellite.dds",
         "Zhenbao Island Clash (1969)", "The frozen river reveals a rift wider than any ideology.", "The northern frontier hardens",
         "珍宝岛风云（1969）", "冰封的乌苏里江映出了比意识形态更深的裂痕。", "北方边疆戒备森严"),
        (122, "DHGE_se_117_abadan_oil.dds",
         "Ping-Pong Diplomacy (1971)", "A small white ball turns the great globe of geopolitics.", "A new strategic triangle dawns",
         "乒乓外交破冰（1971）", "小球转动大球，太平洋两岸开启历史性战略大三角。", "冷战格局剧烈重塑"),
        (123, "DHGE_se_116_prague_defies_munich.dds",
         "Ostpolitik & European Thaw", "Change through rapprochement opens windows across the Iron Curtain.", "Bridges over divided Europe",
         "东方政策与欧陆解冻", "以接近求变革，在铁幕两侧打开理性的对话之窗。", "分裂的欧洲迎来暖流"),
        (124, "DHGE_se_117_abadan_oil.dds",
         "The 1973 Global Oil Shock", "When the crude taps close, every industrial empire trembles.", "Ration fuel and pivot to nuclear power",
         "1973年全球石油冲击", "当波斯湾油阀骤然关闭，整个工业世界随之震颤。", "能源自主成为生死命脉"),
        (125, "DHGE_se_115_habsburg_revival.dds",
         "Carnation Revolution (1974)", "Red carnations bloom in rifle barrels as Europe's oldest empire ends.", "A peaceful dawn over Lisbon",
         "里斯本康乃馨革命（1974）", "红康乃馨绽放在步枪枪口，欧陆最古老的殖民帝国落幕。", "和平钟声回荡伊比利亚"),
        (126, "DHGE_se_116_prague_defies_munich.dds",
         "Helsinki Final Act (1975)", "Thirty-five nations pledge borders, dialogue, and human dignity.", "Detente reaches its zenith",
         "赫尔辛基最后文件（1975）", "三十五国共签欧安协定，缓和外交攀上冷战最高峰。", "铁幕之上点亮理性微光"),
        (127, "DHGE_se_119_nautilus.dds",
         "Fall of Saigon (1975)", "Three decades of Indochinese fire conclude in a single April morning.", "Asia redraws its security lines",
         "西贡陷落（1975）", "绵延三十载的中南半岛战火在一个四月清晨画下句点。", "亚太战略版图彻底改写"),
        (128, "DHGE_se_117_abadan_oil.dds",
         "Angolan Proxy Storm (1976)", "Superpower airlifts and expeditionary columns collide across southern Africa.", "The Cold War burns in the savannah",
         "安哥拉代理风暴（1976）", "跨洋战略空运与远征纵队在南部非洲草原激烈碰撞。", "冷战烈火燃遍非洲大陆"),
        (129, "DHGE_se_118_hydrogen_age.dds",
         "Sino-Vietnamese Border War (1979)", "Artillery thunder echoes across the karst peaks of northern Indochina.", "Mountain fronts test modern arms",
         "中越边境风云（1979）", "炮火雷鸣回荡在喀斯特群峰之间，现代步炮协同迎来实战大考。", "群山见证冷战东亚暗流"),
        (130, "DHGE_se_117_abadan_oil.dds",
         "Iranian Revolution (1979)", "The Peacock Throne falls as a seismic wave sweeps the Persian Gulf.", "The Second Oil Shock erupts",
         "1979年伊朗革命", "孔雀王朝轰然倒塌，波斯湾掀起震动全球的第二次能源海啸。", "中东棋局彻底洗牌"),
        (131, "DHGE_se_118_hydrogen_age.dds",
         "War in Afghanistan (1979)", "Armored columns cross the Amu Darya, burying 1970s detente in mountain snow.", "The Second Cold War begins",
         "阿富汗风暴与缓和终结（1979）", "装甲铁流跨过阿姆河，将七十年代缓和格局埋葬于兴都库什风雪。", "新冷战全面拉开帷幕"),
        (132, "DHGE_se_120_first_satellite.dds",
         "SALT II & Orbital Detente", "Even under gathering clouds, strategic hotlines keep the nuclear lock secure.", "Deterrence holds the fragile peace",
         "SALT II 与轨道平衡", "即便乌云再聚，战略限武条约与太空合作仍牢牢守住核和平底线。", "理性仍未熄灭"),
        # #133..#144: Five-Track 1980 Grand Endings & Gen-4 Capstones
        (133, "DHGE_se_116_prague_defies_munich.dds",
         "1980: The Great Detente", "Through wisdom and restraint, the bipolar world endures without nuclear fire.", "Peace through equilibrium",
         "1980：伟大的缓和时代", "凭借克制与智慧，两极世界跨越重重危机迎来了无核大战的新十年。", "以均势铸就和平"),
        (134, "DHGE_se_120_first_satellite.dds",
         "1980: Superpower Hegemony", "One flag casts its shadow over every sea lane, orbital track, and trading floor.", "The century belongs to the victor",
         "1980：超级大国单极霸权", "一面旗帜的光辉笼罩着每一条大洋航线、轨道走廊与世界金融中枢。", "这个世纪属于胜利者"),
        (135, "DHGE_se_115_habsburg_revival.dds",
         "1980: Continental Iron Order", "Four decades after the war, Europe's steel bloc stands transformed yet unbroken.", "Iron endures into a new decade",
         "1980：欧陆钢铁新秩序", "大战落幕三十五载，欧陆钢铁集团历经技术官僚换代依然巍然屹立。", "钢铁意志步入八十年代"),
        (136, "DHGE_se_118_hydrogen_age.dds",
         "1980: Twilight of Iron", "No empire outruns history forever; fissures widen beneath the continental monolith.", "The long shadow lengthens",
         "1980：钢铁帝国的黄昏", "没有哪个帝国能永远跑赢历史，庞大的大陆巨厦已听见冰层断裂之声。", "长夜将至，暗潮涌动"),
        (137, "DHGE_se_119_nautilus.dds",
         "1980: Horizon of Red Europe", "From the Tagus to the Pacific, red banners greet a transformed industrial continent.", "Forward into the next decade",
         "1980：红色欧洲地平线", "从塔霍河到太平洋，赤色旗帜迎接着焕然一新的现代化工业欧陆。", "向下一个十年奋进"),
        (138, "DHGE_se_120_first_satellite.dds",
         "1980: Cybernetic Coexistence", "Mainframe computers and oceanic treaties anchor a high-tech socialist modernity.", "Calculation replaces confrontation",
         "1980：控制论与高科技共存", "大型计算网络与跨洋安全条约共同托举起一个理性繁荣的现代赤色世界。", "以算力与理性指引未来"),
        (139, "DHGE_se_115_habsburg_revival.dds",
         "1980: The Reborn Republic", "From the ashes of a second civil war, the American eagle soars once more.", "A second founding vindicated",
         "1980：浴火重生的合众国", "从第二次内战的废墟中涅槃归来，美洲之鹰再度振翅高飞。", "第二次立国终成正果"),
        (140, "DHGE_se_116_prague_defies_munich.dds",
         "1980: Confederation of the Americas", "Former rivals trade railcars instead of shells across a reconciled continent.", "Peace across the Western Hemisphere",
         "1980：美洲大陆邦联和解", "昔日宿敌化干戈为玉帛，跨洲铁路与贸易走廊联结起和平的西半球。", "美洲迎来持久和平"),
        (141, "DHGE_se_119_nautilus.dds",
         "1980: Tripolar World Equilibrium", "Three great powers hold the globe in delicate, watchful balance.", "Three poles, one fragile planet",
         "1980：三极冷战大均势", "三大超级大国在三洋六洲之间达成微妙而警觉的战略平衡。", "三足鼎立，维系苍穹"),
        (142, "DHGE_se_117_abadan_oil.dds",
         "1980: Global South Renaissance", "Post-colonial nations step out from empire's shadow as masters of their destiny.", "A truly global century begins",
         "1980：全球南方复兴盛世", "摆脱数百年殖民枷锁的亚非拉列国真正成为自己命运的主人。", "多极世界百花齐放"),
        (143, "DHGE_se_120_first_satellite.dds",
         "Dawn of the Space Shuttle Era", "Winged orbiters glide home from low Earth orbit, turning space into a highway.", "Humanity reaches for the stars",
         "航天飞机纪元降临", "可重复使用的有翼航天飞机从近地轨道优雅返航，太空不再遥不可及。", "人类迈向星辰大海"),
        (144, "DHGE_se_118_hydrogen_age.dds",
         "Shattered Dawn: 1933-1980 Complete", "Forty-seven years of crisis, courage, and alternate history stand eternal.", "The chronicle is yours",
         "破碎黎明：全纪元编年史完结（1933—1980）", "四十七载风云激荡、铁血博弈与命运分叉，尽数化为不朽史诗。", "历史由你亲手书写"),
    ]

    # 1. Write mod/interface/DHGE_v600_superevents.gfx
    gfx_lines = ["# Darkest Hour: Shattered Dawn (v6.0.0) — Super Events #121-#144 Poster Registration (144/144 Ceiling)", "spriteTypes = {"]
    for sid, dds, *_ in se_specs:
        gfx_lines.append(f'\tspriteType = {{ name = "GFX_DHGE_se_{sid}" textureFile = "gfx/interface/DHGE_superevents/{dds}" }}')
    gfx_lines.append("}")
    gfx_txt = "\n".join(gfx_lines) + "\n"

    # 2. Write mod/common/scripted_effects/DHGE_v600_superevents_effects.txt
    eff_lines = [
        "# Darkest Hour: Shattered Dawn (v6.0.0) — Super Events Wave 4 (#121-#144, 144/144 Hard Ceiling)",
        "DHGE_play_super_event_sound_v600_effect = {",
        "\tif = {",
        "\t\tlimit = { is_ai = no NOT = { check_variable = { DHGE_se_muted = 1 } } }",
    ]
    sounds = superevent_sounds([sid for sid, *_ in se_specs])
    for idx, (sid, *_) in enumerate(se_specs):
        kw = "if" if idx == 0 else "else_if"
        eff_lines.append(f'\t\t{kw} = {{ limit = {{ check_variable = {{ DHGE_se_id = {sid} }} }} scoped_sound_effect = "{sounds[sid]}" }}')
    eff_lines.extend([
        '\t\telse = { scoped_sound_effect = "focus_event_sound" }',
        "\t}",
        "}",
        "",
        "DHGE_fire_super_event_v600_dispatch = {",
        "\tif = {",
        "\t\tlimit = { check_variable = { global.DHGE_se_pending > 120 } }",
        '\t\tlog = "DHGE_SE_FIRED id=[?global.DHGE_se_pending]"',
        "\t\tset_variable = { global.DHGE_last_se_id = global.DHGE_se_pending }",
        "\t\tif = {",
        "\t\t\tlimit = {",
        "\t\t\t\tany_country = { is_ai = no }",
        "\t\t\t\tNOT = { has_game_rule = { rule = DHGE_rule_super_events option = DHGE_SE_OFF } }",
        "\t\t\t\tNOT = { has_game_rule = { rule = DHGE_rule_observer_hud option = DHGE_OBS_MINIMAL_TICKER } }",
        "\t\t\t}",
        "\t\t\tevery_country = {",
        "\t\t\t\tlimit = { is_ai = no NOT = { check_variable = { DHGE_se_muted = 1 } } }",
        "\t\t\t\tif = {",
        "\t\t\t\t\tlimit = { has_game_rule = { rule = DHGE_rule_mp_mode option = DHGE_MP_COMPETITIVE } }",
        "\t\t\t\t\tset_variable = { DHGE_se_gallery_idx = global.DHGE_se_pending }",
        "\t\t\t\t\tadd_to_variable = { DHGE_dash_dirty = 1 }",
        "\t\t\t\t}",
        "\t\t\t\telse_if = {",
        "\t\t\t\t\tlimit = { check_variable = { DHGE_se_active = 1 } }",
        "\t\t\t\t\tif = { limit = { NOT = { check_variable = { DHGE_se_q1 > 0 } } } set_variable = { DHGE_se_q1 = global.DHGE_se_pending } }",
        "\t\t\t\t\telse_if = { limit = { NOT = { check_variable = { DHGE_se_q2 > 0 } } } set_variable = { DHGE_se_q2 = global.DHGE_se_pending } }",
        "\t\t\t\t}",
        "\t\t\t\telse = {",
        "\t\t\t\t\tset_variable = { DHGE_se_id = global.DHGE_se_pending }",
        "\t\t\t\t\tset_variable = { DHGE_se_active = 1 }",
        "\t\t\t\t\tadd_to_variable = { DHGE_se_dirty = 1 }",
        "\t\t\t\t\tDHGE_play_super_event_sound_v600_effect = yes",
        "\t\t\t\t}",
        "\t\t\t}",
        "\t\t}",
        "\t}",
        "}",
        "",
    ])
    for sid, _, en_t, en_q, en_b, cn_t, cn_q, cn_b in se_specs:
        loc_en[f"DHGE_SE_{sid}_TITLE"] = en_t
        loc_en[f"DHGE_SE_{sid}_QUOTE"] = en_q
        loc_en[f"DHGE_SE_{sid}_BTN"] = en_b
        loc_en[f"DHGE_SE_{sid}_GALLERY"] = f"#{sid} / 144 — {en_t}"
        loc_cn[f"DHGE_SE_{sid}_TITLE"] = cn_t
        loc_cn[f"DHGE_SE_{sid}_QUOTE"] = cn_q
        loc_cn[f"DHGE_SE_{sid}_BTN"] = cn_b
        loc_cn[f"DHGE_SE_{sid}_GALLERY"] = f"#{sid} / 144 — {cn_t}"
        eff_lines.extend([
            f"DHGE_fire_super_event_{sid} = {{",
            f"\tif = {{ limit = {{ NOT = {{ has_global_flag = DHGE_se_{sid}_fired }} }} set_global_flag = DHGE_se_{sid}_fired set_variable = {{ global.DHGE_se_pending = {sid} }} DHGE_fire_super_event_v600_dispatch = yes }}",
            "}",
        ])
    eff_txt = "\n".join(eff_lines) + "\n"

    # 3. Patch DHGE_redux_ui_loc.txt (all 5 blocks: GFX, TITLE, QUOTE, BTN, GALLERY)
    sloc_fp = MOD / "common/scripted_localisation/DHGE_redux_ui_loc.txt"
    stxt = sloc_fp.read_text(encoding="utf-8")
    snl = "\r\n" if "\r\n" in stxt else "\n"
    if "DHGE_SE_121_TITLE" not in stxt:
        repls = [
            ('\ttext = { trigger = { check_variable = { DHGE_se_id = 120 } } localization_key = "GFX_DHGE_se_120" }',
             lambda sid: f'\ttext = {{ trigger = {{ check_variable = {{ DHGE_se_id = {sid} }} }} localization_key = "GFX_DHGE_se_{sid}" }}'),
            ('\ttext = { trigger = { check_variable = { DHGE_se_id = 120 } } localization_key = "DHGE_SE_120_TITLE" }',
             lambda sid: f'\ttext = {{ trigger = {{ check_variable = {{ DHGE_se_id = {sid} }} }} localization_key = "DHGE_SE_{sid}_TITLE" }}'),
            ('\ttext = { trigger = { check_variable = { DHGE_se_id = 120 } } localization_key = "DHGE_SE_120_QUOTE" }',
             lambda sid: f'\ttext = {{ trigger = {{ check_variable = {{ DHGE_se_id = {sid} }} }} localization_key = "DHGE_SE_{sid}_QUOTE" }}'),
            ('\ttext = { trigger = { check_variable = { DHGE_se_id = 120 } } localization_key = "DHGE_SE_120_BTN" }',
             lambda sid: f'\ttext = {{ trigger = {{ check_variable = {{ DHGE_se_id = {sid} }} }} localization_key = "DHGE_SE_{sid}_BTN" }}'),
            ('\ttext = { trigger = { check_variable = { DHGE_se_gallery_idx = 120 } } localization_key = "DHGE_SE_120_GALLERY" }',
             lambda sid: f'\ttext = {{ trigger = {{ check_variable = {{ DHGE_se_gallery_idx = {sid} }} }} localization_key = "DHGE_SE_{sid}_GALLERY" }}'),
        ]
        for anchor, fmt in repls:
            assert anchor in stxt, f"Missing anchor {anchor}"
            extra = snl.join(fmt(sid) for sid, *_ in se_specs)
            stxt = stxt.replace(anchor, anchor + snl + extra, 1)
        sloc_fp.write_text(stxt, encoding="utf-8")

    # 4. Patch gallery ceiling 120 -> 144 in DHGE_redux_gui.txt & DHGE_v300_superevents_effects.txt
    rg_fp = MOD / "common/scripted_guis/DHGE_redux_gui.txt"
    rg_t = rg_fp.read_text(encoding="utf-8")
    if "DHGE_se_gallery_idx > 120" in rg_t:
        rg_fp.write_text(rg_t.replace("DHGE_se_gallery_idx > 120", "DHGE_se_gallery_idx > 144"), encoding="utf-8")

    se3_fp = MOD / "common/scripted_effects/DHGE_v300_superevents_effects.txt"
    se3_t = se3_fp.read_text(encoding="utf-8")
    if "DHGE_se_gallery_idx > 120" in se3_t:
        se3_t = se3_t.replace("DHGE_se_gallery_idx > 120", "DHGE_se_gallery_idx > 144")
        se3_t = se3_t.replace("set_variable = { DHGE_se_gallery_idx = 120 } }", "set_variable = { DHGE_se_gallery_idx = 144 } }")
        se3_fp.write_text(se3_t, encoding="utf-8")

    return gfx_txt, eff_txt


def patch_path_guide_3_0(loc_en: dict[str, str], loc_cn: dict[str, str]) -> None:
    tabs = [
        (23, "1968-1980", "1968—1980",
         "1968 to 1980",
         "§Y[How to enter]§!\\nThe late Cold War crises begin in 1969,\\nincluding Zhenbao Island, the oil shocks and Helsinki.\\n\\n§Y[First steps]§!\\nPush the space race: space stations, Apollo-Soyuz and the shuttle.\\nBuild a second-strike force and missile defenses.\\n\\n§R[Key risk]§!\\nToo much crisis heat can push the Cold War into nuclear war.",
         "1968年至1980年",
         "§Y【怎么进入】§!\\n冷战后期的危机链从1969年开始，\\n包括珍宝岛冲突、石油危机和赫尔辛基会议。\\n\\n§Y【前三步】§!\\n推进太空竞赛：空间站、阿波罗—联盟号和航天飞机。\\n部署第二次打击力量和反导系统。\\n\\n§R【关键风险】§!\\n危机热度过高会把冷战推向核战争。"),
        (24, "Chaco and India", "查科与英属印度",
         "The Chaco War and British India",
         "§Y[How to enter]§!\\nBolivia and Paraguay have Chaco War focus trees,\\nincluding oil nationalization and the February Revolution of 1936.\\n\\n§Y[First steps]§!\\nBritish India balances the Viceroy's authority against the home rule movement.\\nLatin America, the Middle East and South Asia have oil decisions.\\n\\n§R[Key risk]§!\\nThe longer the Chaco War lasts, the tighter both treasuries get.",
         "查科战争与英属印度",
         "§Y【怎么进入】§!\\n玻利维亚和巴拉圭有查科战争的国策树，\\n包括石油国有化和1936年二月革命。\\n\\n§Y【前三步】§!\\n英属印度在总督权威与自治运动之间平衡。\\n拉美、中东和南亚有石油相关的决议。\\n\\n§R【关键风险】§!\\n查科战争拖得越久，两国财政越吃紧。"),
        (25, "1970s Technology", "1970年代科技",
         "1970s Technology and Special Projects",
         "§Y[How to enter]§!\\nFourth-generation technology opens from 1976 to 1978,\\nincluding tanks, fighters, airborne radar and cruise missiles.\\n\\n§Y[First steps]§!\\nComplete the matching special projects.\\nChoose a branch of modern doctrine.\\n\\n§G[Tip]§!\\nHistorical designs need the matching technology.",
         "1970年代科技与特殊计划",
         "§Y【怎么进入】§!\\n1976年至1978年开放第四代装备科技，\\n包括主战坦克、战斗机、预警机和巡航导弹。\\n\\n§Y【前三步】§!\\n完成对应的特殊计划。\\n选择现代作战学说的分支。\\n\\n§G【提示】§!\\n历史图纸需要对应科技才能使用。"),
        (26, "1946 and 1980", "1946与1980结局",
         "The 1946 Start and the 1980 Endings",
         "§Y[How to enter]§!\\nStart directly on January 1, 1946,\\nor set up an alternate world in the game rules.\\n\\n§Y[First steps]§!\\nChoose a replay director mode in the game rules.\\nPlay through the Cold War toward a 1980 ending.\\n\\n§G[Tip]§!\\nSuper-events can be replayed in the Dashboard overview.",
         "1946年开局与1980年结局",
         "§Y【怎么进入】§!\\n可以直接从1946年1月1日开局，\\n也可以在游戏规则里设定架空的世界。\\n\\n§Y【前三步】§!\\n在游戏规则里选择重玩导演模式。\\n推进冷战，争取1980年的结局。\\n\\n§G【提示】§!\\n超级事件可在「破碎黎明」总览里回放。"),
    ]
    for tid, tab_en, tab_cn, hdr_en, body_en, hdr_cn, body_cn in tabs:
        loc_en[f"DHGE_GUIDE_TAB_{tid}"] = tab_en
        loc_en[f"DHGE_v400_tt_DHGE_guide_tab_{tid}_btn"] = hdr_en
        loc_en[f"DHGE_GUIDE_HDR_{tid}"] = hdr_en
        loc_en[f"DHGE_GUIDE_BODY_{tid}"] = body_en
        loc_cn[f"DHGE_GUIDE_TAB_{tid}"] = tab_cn
        loc_cn[f"DHGE_v400_tt_DHGE_guide_tab_{tid}_btn"] = hdr_cn
        loc_cn[f"DHGE_GUIDE_HDR_{tid}"] = hdr_cn
        loc_cn[f"DHGE_GUIDE_BODY_{tid}"] = body_cn

    # 1. Patch DHGE_guides_ui.gui: enable verticalScrollbar on DHGE_guide_nav_scroll + add tabs 23..26
    ui_fp = MOD / "interface/DHGE_guides_ui.gui"
    utxt = ui_fp.read_text(encoding="utf-8")
    unl = "\r\n" if "\r\n" in utxt else "\n"
    if "DHGE_guide_tab_23_btn" not in utxt:
        nav_anch = '\t\tcontainerWindowType = {' + unl + '\t\t\tname = "DHGE_guide_nav_scroll"' + unl + '\t\t\tposition = { x = 18 y = 64 }' + unl + '\t\t\tsize = { width = 230 height = 486 }' + unl + '\t\t\tclipping = yes'
        nav_repl = nav_anch + unl + '\t\t\tverticalScrollbar = "right_vertical_slider"' + unl + '\t\t\tmargin = { top = 0 bottom = 4 }'
        assert nav_anch in utxt, "DHGE_guide_nav_scroll anchor missing"
        utxt = utxt.replace(nav_anch, nav_repl, 1)

        tab22_anch = (
            '\t\t\tinstantTextBoxType = {' + unl +
            '\t\t\t\tname = "DHGE_guide_tab_22_lbl"' + unl +
            '\t\t\t\tposition = { x = 16 y = 465 }' + unl +
            '\t\t\t\tfont = "hoi_16mbs"' + unl +
            '\t\t\t\ttext = "DHGE_GUIDE_TAB_22"' + unl +
            '\t\t\t\tmaxWidth = 190' + unl +
            '\t\t\t\tmaxHeight = 18' + unl +
            '\t\t\t\tformat = left' + unl +
            '\t\t\t\tfixedsize = yes' + unl +
            '\t\t\t\talwaystransparent = yes' + unl +
            '\t\t\t}'
        )
        assert tab22_anch in utxt, "DHGE_guide_tab_22_lbl anchor missing"
        add_tabs = []
        for idx, (tid, *_) in enumerate(tabs):
            by = 485 + idx * 22
            ly = by + 2
            add_tabs.append(f"""\t\t\tbuttonType = {{
\t\t\t\tname = "DHGE_guide_tab_{tid}_btn"
\t\t\t\tpdx_tooltip = "DHGE_v400_tt_DHGE_guide_tab_{tid}_btn"
\t\t\t\tposition = {{ x = 6 y = {by} }}
\t\t\t\tspriteType = "GFX_DHGE_guide_tab_btn_compact"
\t\t\t\tbuttonText = ""
\t\t\t\tbuttonFont = "hoi_16mbs"
\t\t\t\tclicksound = click_ok
\t\t\t\toversound = ui_menu_over
\t\t\t}}
\t\t\ticonType = {{
\t\t\t\tname = "DHGE_guide_tab_{tid}_active"
\t\t\t\tposition = {{ x = 6 y = {by} }}
\t\t\t\tspriteType = "GFX_DHGE_guide_tab_active_compact"
\t\t\t\talwaystransparent = yes
\t\t\t}}
\t\t\tinstantTextBoxType = {{
\t\t\t\tname = "DHGE_guide_tab_{tid}_lbl"
\t\t\t\tposition = {{ x = 16 y = {ly} }}
\t\t\t\tfont = "hoi_16mbs"
\t\t\t\ttext = "DHGE_GUIDE_TAB_{tid}"
\t\t\t\tmaxWidth = 190
\t\t\t\tmaxHeight = 18
\t\t\t\tformat = left
\t\t\t\tfixedsize = yes
\t\t\t\talwaystransparent = yes
\t\t\t}}""".replace("\n", unl))
        utxt = utxt.replace(tab22_anch, tab22_anch + unl + unl.join(add_tabs), 1)
        ui_fp.write_text(utxt, encoding="utf-8")

    # 2. Patch DHGE_guides_gui.txt
    sg_fp = MOD / "common/scripted_guis/DHGE_guides_gui.txt"
    sg_t = sg_fp.read_text(encoding="utf-8")
    sgnl = "\r\n" if "\r\n" in sg_t else "\n"
    if "DHGE_guide_tab_23_btn_click" not in sg_t:
        c22 = "\t\t\tDHGE_guide_tab_22_btn_click = { set_variable = { DHGE_guide_tab = 22 } set_variable = { DHGE_guide_route = 0 } add_to_variable = { DHGE_guides_dirty = 1 } }"
        assert c22 in sg_t
        sg_t = sg_t.replace(c22, c22 + sgnl + sgnl.join(
            f"\t\t\tDHGE_guide_tab_{tid}_btn_click = {{ set_variable = {{ DHGE_guide_tab = {tid} }} set_variable = {{ DHGE_guide_route = 0 }} add_to_variable = {{ DHGE_guides_dirty = 1 }} }}"
            for tid, *_ in tabs
        ), 1)
        v22 = "\t\t\tDHGE_guide_tab_22_active_visible = { check_variable = { DHGE_guide_tab = 22 } }"
        assert v22 in sg_t
        sg_t = sg_t.replace(v22, v22 + sgnl + sgnl.join(
            f"\t\t\tDHGE_guide_tab_{tid}_active_visible = {{ check_variable = {{ DHGE_guide_tab = {tid} }} }}"
            for tid, *_ in tabs
        ), 1)
        sg_fp.write_text(sg_t, encoding="utf-8")

    # 3. Patch DHGE_guides_loc.txt
    gl_fp = MOD / "common/scripted_localisation/DHGE_guides_loc.txt"
    gl_t = gl_fp.read_text(encoding="utf-8")
    glnl = "\r\n" if "\r\n" in gl_t else "\n"
    if "DHGE_GUIDE_HDR_23" not in gl_t:
        h22 = '\ttext = { trigger = { check_variable = { DHGE_guide_tab = 22 } } localization_key = "DHGE_GUIDE_HDR_22" }'
        b22 = '\ttext = { trigger = { check_variable = { DHGE_guide_tab = 22 } } localization_key = "DHGE_GUIDE_BODY_22" }'
        assert h22 in gl_t and b22 in gl_t
        gl_t = gl_t.replace(h22, h22 + glnl + glnl.join(
            f'\ttext = {{ trigger = {{ check_variable = {{ DHGE_guide_tab = {tid} }} }} localization_key = "DHGE_GUIDE_HDR_{tid}" }}'
            for tid, *_ in tabs
        ), 1)
        gl_t = gl_t.replace(b22, b22 + glnl + glnl.join(
            f'\ttext = {{ trigger = {{ check_variable = {{ DHGE_guide_tab = {tid} }} }} localization_key = "DHGE_GUIDE_BODY_{tid}" }}'
            for tid, *_ in tabs
        ), 1)
        gl_fp.write_text(gl_t, encoding="utf-8")


def patch_10th_map_mode(loc_en: dict[str, str], loc_cn: dict[str, str]) -> None:
    mm_fp = MOD / "common/map_modes/DHGE_map_modes.txt"
    mm_t = mm_fp.read_text(encoding="utf-8")
    if "DHGE_ideology_sphere_map_mode" not in mm_t:
        nl = "\r\n" if "\r\n" in mm_t else "\n"
        new_mode = """
	# 10. Cold War Ideological Spheres Map Mode (v6.0.0 — zero daily tick cost)
	DHGE_ideology_sphere_map_mode = {
		top = {
			type = country

			color = {
				FROM = {
					set_temp_variable = { alpha = 0.88 }
					if = {
						limit = { has_government = communist }
						set_temp_variable = { red = 0.82 }
						set_temp_variable = { green = 0.14 }
						set_temp_variable = { blue = 0.16 }
					}
					else_if = {
						limit = { has_government = socialist }
						set_temp_variable = { red = 0.88 }
						set_temp_variable = { green = 0.42 }
						set_temp_variable = { blue = 0.22 }
					}
					else_if = {
						limit = { has_government = democratic }
						set_temp_variable = { red = 0.18 }
						set_temp_variable = { green = 0.48 }
						set_temp_variable = { blue = 0.88 }
					}
					else_if = {
						limit = { has_government = fascist }
						set_temp_variable = { red = 0.34 }
						set_temp_variable = { green = 0.30 }
						set_temp_variable = { blue = 0.26 }
					}
					else_if = {
						limit = { has_government = authoritarian }
						set_temp_variable = { red = 0.48 }
						set_temp_variable = { green = 0.32 }
						set_temp_variable = { blue = 0.72 }
					}
					else = {
						set_temp_variable = { red = 0.46 }
						set_temp_variable = { green = 0.56 }
						set_temp_variable = { blue = 0.36 }
					}
				}
			}

			thickness = no

			targets = {
				target_array = global.countries
			}
		}

		bottom = {
			type = none
		}

		far_text = country
		near_text = none
		update_daily = no
	}
""".replace("\n", nl)
        rpos = mm_t.rfind("}")
        assert rpos != -1
        mm_fp.write_text(mm_t[:rpos] + new_mode + mm_t[rpos:], encoding="utf-8")

    gfx_fp = MOD / "interface/DHGE_map_modes.gfx"
    gfx_t = gfx_fp.read_text(encoding="utf-8")
    if "DHGE_ideology_sphere_map_mode" not in gfx_t:
        nl = "\r\n" if "\r\n" in gfx_t else "\n"
        add_gfx = """
	spriteType = {
		name = "GFX_mapmode_buttons_deselected_small_DHGE_ideology_sphere_map_mode"
		textureFile = "gfx/interface/mapmodes/mapmode_buttons_deselected_small_dh_map_mode_core_map_mode.dds"
	}
	spriteType = {
		name = "GFX_mapmode_buttons_selected_small_DHGE_ideology_sphere_map_mode"
		textureFile = "gfx/interface/mapmodes/mapmode_buttons_selected_small_dh_map_mode_core_map_mode.dds"
	}
""".replace("\n", nl)
        rpos = gfx_t.rfind("}")
        assert rpos != -1
        gfx_fp.write_text(gfx_t[:rpos] + add_gfx + gfx_t[rpos:], encoding="utf-8")

    loc_en.update({
        "MAPMODE_DHGE_IDEOLOGY_SPHERE_MAP_MODE": "Ideological Spheres",
        "MAPMODE_DHGE_IDEOLOGY_SPHERE_MAP_MODE_NAME": "Ideological Spheres",
        "MAPMODE_DHGE_IDEOLOGY_SPHERE_MAP_MODE_DESCRIPTION": "Colors each country by ideology: democratic blue, communist red, socialist amber, fascist iron-grey, authoritarian indigo, non-aligned olive.",
        "DHGE_ideology_sphere_map_mode_tooltip": "[FROM.GetNameWithFlag] — [FROM.GetRulingPartyLong]",
    })
    loc_cn.update({
        "MAPMODE_DHGE_IDEOLOGY_SPHERE_MAP_MODE": "意识形态阵营图",
        "MAPMODE_DHGE_IDEOLOGY_SPHERE_MAP_MODE_NAME": "意识形态阵营",
        "MAPMODE_DHGE_IDEOLOGY_SPHERE_MAP_MODE_DESCRIPTION": "按意识形态给各国上色：民主蓝、共产红、社会主义琥珀、法西斯铁灰、威权靛紫、不结盟橄榄绿。",
        "DHGE_ideology_sphere_map_mode_tooltip": "[FROM.GetNameWithFlag] — [FROM.GetRulingPartyLong]",
    })


def add_path_guide_summaries(loc_en: dict[str, str], loc_cn: dict[str, str]) -> None:
    """One-line summaries of guide pages 23-26 for the start-screen page picker (DHGE_PSS_TAB_*)."""
    loc_en.update({
        "DHGE_PSS_TAB_23": "§C[1968-1980]§! Late Cold War crises and the space race.",
        "DHGE_PSS_TAB_24": "§Y[Chaco and India]§! Bolivia, Paraguay and British India.",
        "DHGE_PSS_TAB_25": "§G[1970s Technology]§! Fourth-generation equipment and special projects.",
        "DHGE_PSS_TAB_26": "§C[1946 and 1980]§! The 1946 start, the replay director and the 1980 endings.",
    })
    loc_cn.update({
        "DHGE_PSS_TAB_23": "§C【1968—1980】§! 冷战后期危机与太空竞赛。",
        "DHGE_PSS_TAB_24": "§Y【查科与英属印度】§! 玻利维亚、巴拉圭与英属印度。",
        "DHGE_PSS_TAB_25": "§G【1970年代科技】§! 第四代装备与特殊计划。",
        "DHGE_PSS_TAB_26": "§C【1946与1980】§! 1946年开局、重玩导演与1980年结局。",
    })


def write_yml(path: Path, lang: str, mapping: dict[str, str]) -> None:
    lines = [f"{lang}:"]
    for k, v in mapping.items():
        safe = v.replace('"', "'")
        lines.append(f' {k}:0 "{safe}"')
    path.write_text("\n".join(lines) + "\n", encoding="utf-8-sig", newline="\n")


def main() -> None:
    loc_en: dict[str, str] = {}
    loc_cn: dict[str, str] = {}

    (MOD / "events/DHGE_v600_endings_events.txt").write_text(build_endings_events(loc_en, loc_cn), encoding="utf-8", newline="\n")
    rules, dm, eff, oa = build_replay_director_and_dynamic_ai(loc_en, loc_cn)
    (MOD / "common/game_rules/DHGE_v600_replay_director_rules.txt").write_text(rules, encoding="utf-8", newline="\n")
    (MOD / "common/dynamic_modifiers/DHGE_v600_dynamic_ai_dm.txt").write_text(dm, encoding="utf-8", newline="\n")
    (MOD / "common/scripted_effects/DHGE_v600_director_effects.txt").write_text(eff, encoding="utf-8", newline="\n")
    (MOD / "common/on_actions/DHGE_v600_director_on_actions.txt").write_text(oa, encoding="utf-8", newline="\n")

    se_gfx, se_eff = build_super_events_121_144(loc_en, loc_cn)
    (MOD / "interface/DHGE_v600_superevents.gfx").write_text(se_gfx, encoding="utf-8", newline="\n")
    (MOD / "common/scripted_effects/DHGE_v600_superevents_effects.txt").write_text(se_eff, encoding="utf-8", newline="\n")

    patch_path_guide_3_0(loc_en, loc_cn)
    patch_10th_map_mode(loc_en, loc_cn)
    add_path_guide_summaries(loc_en, loc_cn)

    write_yml(MOD / "localisation/english/DHGE_v600_finale_l_english.yml", "l_english", loc_en)
    write_yml(MOD / "localisation/simp_chinese/DHGE_v600_finale_l_simp_chinese.yml", "l_simp_chinese", loc_cn)
    print(f"[build_v600_finale] Wrote 20 1980 Endings, Replay Director, Dynamic AI 2.0, SE #121-#144 (144/144), Path Guide 3.0 (26p), 10th Map Mode, {len(loc_en)} EN/CN loc keys")


def _cli(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser(description="Generate the v6.0.0 finale (endings, director, super events).")
    ap.add_argument(
        "--check",
        action="store_true",
        help="regenerate in memory and compare with the files on disk; writes nothing, exits 1 on any difference",
    )
    args = ap.parse_args(argv)
    if args.check:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from dhge_v630_gencheck import run_check

        return run_check("build_v600_finale", main, ROOT)
    main()
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
