#!/usr/bin/env python3
"""1938 start: politics and diplomacy of Japan, China and their subjects on 28 September 1938.

  bodies()   TAG -> effect lines for the country's 1938 block, in the format of start1938_countries.py

country_bodies() appends these lines to its own ones: JAP already repeats Manchukuo's status there and CHI those of its
warlords. Flags that a line of tools/data/start1938_ledger.json can explain are set by the ledger. Values that the
startup files write for every start are corrected in DHGE_s38_world_asia_start_effect
(mod/common/scripted_effects/DHGE_s38_world_asia_effects.txt).

Order across the files: the states change hands first, then the countries run in the order of the tag files, CHI before
JAP and both before their subjects. So CHI founds the front, JAP makes its subjects and declares the war, and every
subject writes its government in its own block, because set_autonomy gives it the ideology of the overlord.

Popularities, base stability and base war support are design values; no source gives such numbers.
"""
from __future__ import annotations

from itertools import permutations

if __package__:
    from .start1938_countries import (
        block, cabinet, flags, new_leader, politics, popularities, recruit, retire, technologies, unemployment)
else:
    from start1938_countries import (
        block, cabinet, flags, new_leader, politics, popularities, recruit, retire, technologies, unemployment)

JAPAN_SIDE = ("JAP", "MAN", "NCG", "NRG", "MEN", "SCG", "NSG")
CHINA_SIDE = ("CHI", "PRC", "N4A", "SHX", "GXC", "YUN")
COLLABORATORS = ("NCG", "NRG", "MEN", "SCG", "NSG")

# Base values under the modifiers of ideas, laws, leader and unemployment.
# With everything counted: JAP 0.55 / 0.75, CHI 0.45 / 0.80, PRC 0.75 / 0.85 (test_v660_start1938_asia.py). Design values.
BASE_OPINION = {
    "JAP": (0.72, 0.83),
    "CHI": (0.62, 0.65),
    "PRC": (0.91, 0.20),
    "SHX": (0.45, 0.55),
    "GXC": (0.60, 0.55),
    "YUN": (0.50, 0.55),
    "XIK": (0.35, 0.30),
    "QIH": (0.50, 0.40),
    "NXA": (0.50, 0.40),
    "XIJ": (0.45, 0.55),
    "MAN": (0.35, 0.55),
    "NCG": (0.40, 0.25),
    "NRG": (0.35, 0.20),
    "MEN": (0.45, 0.35),
}

# Men who are not part of a division. The core population feeds the pool of the others; these tags own no core or have a
# law that calls up nobody. N4A, NCG and MEN: what DHGE_v302_n4a.2 and DHGE_war_balance_on_actions.txt gave together with the
# divisions that are now on the map from the first day. The rest are design values.
MANPOWER = {
    "N4A": 48000, "NCG": 85000, "MEN": 45000, "NRG": 40000, "SCG": 10000, "NSG": 10000, "XIK": 20000, "QIH": 20000,
    "NXA": 20000,
}

JAP_TECHS = """
Small_Arms_1935 Infantry_Kit_1935 Heavy_Weapons_1936
Artillery_1935 Anti_Tank_Gun_1935 Anti_Aircraft_Gun_1935
Recon_1933 Signal_Company_1933 Logistics_Company_1933 Maintenance_Company_1933 Military_Police_1933
Field_Hospital_Health_1933 Field_Hospital_Psychology_1933 Weather_Company_Snow_1933
Teleprinter DHGE_Shortwave_Radio_1934 Radio_Broadcasting DHGE_Div_HQ_Foot_1934
Recon_1936 Signal_Company_1936 Logistics_Company_1936 Maintenance_Company_1936
Field_Hospital_Health_1936 Field_Hospital_Psychology_1936
Motorized_1932 Light_Tank_1934 Light_Tank_1936 Medium_Tank_1936 Armored_Car_1936
DHGE_All_Metal_Monoplane_1934 Transport_Plane_1934 Fighter_1936 Tactical_Bomber_1936 Fighter_Bomber_1933
Attacker_1933 Attacker_1936 Naval_Bomber_1936 CV_Fighter_1933 CV_Fighter_1936 CV_Attacker_1933
CV_1933 CV_1936 BB_1933 SHBB_1936 CA_1936 CL_1933 DD_1936 SS_1933 SS_1936
DHGE_Industrial_Metallurgy_1934 Factory_Controllers Assembly_Lines Oil_Distillation
""".split()

# The Chiang Kai-shek rifle, the German howitzers and anti-tank guns; I-15, I-16 and Hawk III; T-26 and SB from the USSR.
CHI_TECHS = """
Small_Arms_1935 Infantry_Kit_1935 Motor_Compatible_Carriage Optical_Sighting_Mechanism
Artillery_1935 Anti_Tank_Gun_1935 Anti_Aircraft_Gun_1935
Recon_1933 Signal_Company_1933 Logistics_Company_1933 Maintenance_Company_1933 Field_Hospital_Health_1933
Motorized_1932 Heavy_Tank_1916 Light_Tank_1917 Light_Tank_1926 Light_Tank_1934
Fighter_1924 Fighter_1933 Fighter_Bomber_1924 Fighter_Bomber_1933 Tactical_Bomber_1925 Tactical_Bomber_1933
""".split()

PRC_TECHS = """
Small_Arms_1935 Infantry_Kit_1935
Signal_Company_1924 Logistics_Company_1924 Maintenance_Company_1924 Field_Hospital_Health_1924
""".split()

# What Yan'an's army knows already in 1933, for the New Fourth Army, whose own history file only has rifles and trains.
PRC_LAND_TECHS_1933 = """
Infantry_Kit_1914 Infantry_Kit_1918 Heavy_Weapons_1905 Heavy_Weapons_1916
Support_Company Engineers Attack_Coordination Flamethrowers Improvised_Combat_Tactics Trench_Warfare_Tech
Pillboxes Reinforced_Bunkers Raft_River_Crossing Cargo_Ship_Transports Beachheads
Recon_1900 Recon_1908 Recon_1916 Recon_1924
Military_Police_1900 Military_Police_1908 Military_Police_1916 Military_Police_1924 Signal_Company_1914
Field_Hospital_1900 Field_Hospital_Psychology_1908 Field_Hospital_Psychology_1916
Field_Hospital_Health_1908 Field_Hospital_Health_1916
Logistics_Company_1900 Logistics_Company_1908 Logistics_Company_1916
Maintenance_Company_1900 Maintenance_Company_1908 Maintenance_Company_1916
Artillery_1910 Artillery_Range_Finding_And_Surveying_Tools Artillery_1916 High_Explosive_Shells Split_Trail_Carriage
Basic_Construction_Machines Automatic_Feed_Calculator Analog_Fire_Control Analytical_Engine_Computing_Unit
Ciphering_Machine Industrial_Management
""".split()

# The events that found these governments hand them the technology of China. They got no navy and no air force.
COLLABORATOR_TECHS = [
    *PRC_LAND_TECHS_1933,
    *"""Signal_Company_1924 Logistics_Company_1924 Maintenance_Company_1924 Field_Hospital_Health_1924
    Infantry_Support_Gun_1914 Anti_Aircraft_Gun_1914 Motorized_1916 Armored_Car_1911 Armored_Car_1916
    Factory_Electrification Facilities_Design Moving_Assembly_Line""".split(),
]
MAN_TECHS_1933 = """
Infantry_Kit_1914 Infantry_Kit_1918 Heavy_Weapons_1905 Heavy_Weapons_1916 Artillery_1910 Armored_Car_1911
Basic_Construction_Machines Automatic_Feed_Calculator Analog_Fire_Control Analytical_Engine_Computing_Unit
Industrial_Management Factory_Electrification
""".split()


def _without(names: list[str], known: str | list[str]) -> list[str]:
    return [name for name in names if name not in known]


def opinion(tag: str) -> list[str]:
    stability, war_support = BASE_OPINION[tag]
    return [f"set_stability = {stability}", f"set_war_support = {war_support}"]


def capital(state: int) -> list[str]:
    return [f"set_capital = {{ state = {state} remember_old_capital = no }}"]


def subject(tag: str, state: str) -> list[str]:
    return [f"set_autonomy = {{ target = {tag} autonomous_state = {state} }}"]


def access(side: tuple[str, ...]) -> list[str]:
    """Every member of a side may cross the land of every other one."""
    return [f"{giver} = {{ give_military_access = {guest} }}" for giver, guest in permutations(side, 2)]


def declare_war(enemy: str) -> list[str]:
    # The first declaration may already have brought in the whole front.
    return block("if", f"limit = {{ NOT = {{ has_war_with = {enemy} }} }}",
                 f"declare_war_on = {{ target = {enemy} type = puppet_wargoal_focus }}")


def join_war(tag: str, ally: str, enemy: str) -> list[str]:
    return block(tag, *block("if", f"limit = {{ NOT = {{ has_war_with = {enemy} }} }}",
                             f"add_to_war = {{ targeted_alliance = {ally} enemy = {enemy} hostility_reason = asked_to_join }}"))


def portrait(character: str, large: str, small: str) -> list[str]:
    """For someone whose character file has a leader's picture only in uniform."""
    return block("set_portraits", f"character = {character}",
                 *block("civilian", f'large = "{large}"', f'small = "{small}"'))


def _japan() -> list[str]:
    return [
        *(line for tag in COLLABORATORS for line in subject(tag, "DHGE_AUTONOMY_Collaborator_State")),
        # General election of 30 April 1937.
        *politics("authoritarian", last="1937.4.30", months=48, elections=True),
        *popularities(fascist=15, authoritarian=60, democratic=22, socialist=3),
        *new_leader("JAP_Fumimaro_Konoe", "authoritarian_conservatism",
                    "POSITION_Prime_Minister SUBIDEOLOGY_Authoritarian_Conservatism L_Political_Protege"),
        *cabinet(
            """JAP_Uchida_Kosai_FM JAP_Takahashi_Korekiyo_AM JAP_Yamamoto_Tatsuo_MoS JAP_Fujinuma_Shouhei_HoI
            JAP_Sadao_Araki_CoArmy JAP_Osumi_Mineo_CoNavy JAP_The_Fading_Ballot_Box""",
            # Ugaki resigned on 30 September; Arita followed on 29 October.
            """JAP_Ugaki_Kazushige_FM JAP_Ikeda_Shigeaki_AM JAP_Suetsugu_Nobumasa_MoS
            JAP_Seishiro_Itagaki_CoArmy JAP_Fushimi_Hiroyasu_CoNavy
            three_year_service law_war_economy army_spending_level_5 social_spending_level_2
            DHGE_JAP_v13_toseiha_total_control DHGE_JAP_v13_active_duty_veto_shackle
            DHGE_JAP_v13_national_mobilization_act_idea DHGE_JAP_v13_yamato_decisive_fleet
            DHGE_JAP_v13_manchurian_five_year_plan DHGE_JAP_v13_coal_liquefaction_drive
            DHGE_JAP_v13_embargo_tier1_moral DHGE_JAP_v230_kakushin_command_idea DHGE_JAP_v230_seishin_doctrine_idea
            DHGE_JAP_v230_combined_fleet_idea DHGE_JAP_china_escalation_1""",
        ),
        *unemployment(0.01),
        *opinion("JAP"),
        *flags("""DHGE_JAP_nagata_slain DHGE_JAP_v230_diet_ev_fired DHGE_JAP_v230_226_ev_fired
        DHGE_JAP_v230_mpb_ev_fired DHGE_JAP_v230_kika_ev_fired DHGE_JAP_v230_yamato_pp_paid"""),
        *technologies(JAP_TECHS),
        *access(JAPAN_SIDE),
        # A new subject drops its wars, so the war comes after the last set_autonomy.
        *declare_war("CHI"),
        *declare_war("PRC"),
        *(line for tag in JAPAN_SIDE[1:] for enemy in ("CHI", "PRC") for line in join_war(tag, "JAP", enemy)),
        *(line for tag in CHINA_SIDE[2:] for line in join_war(tag, "CHI", "JAP")),
    ]


def _china() -> list[str]:
    return [
        "PRC = { set_autonomy = { target = N4A autonomous_state = DHGE_AUTONOMY_Peoples_Republic } }",
        *capital(620),
        *popularities(fascist=12, authoritarian=48, democratic=18, communist=22),
        *recruit("DHGE_CHI_H_H_Kung DHGE_CHI_Chen_Lifu"),
        "create_faction_from_template = faction_template_FACTION_Second_United_Front",
        "apply_ncns_faction_fix = yes",
        *(f"add_to_faction = {tag}" for tag in CHINA_SIDE[1:]),
        *cabinet(
            "CHI_Incompetent_NRA",
            """DHGE_CHI_hh_kung_am DHGE_CHI_chen_lifu_hoi DHGE_v250_CHI_Mao_Bangchu_CoAir
            DHGE_v250_CHI_Bai_Chongxi_CoStaff
            law_service_by_requirement law_war_economy taxation_level_3 army_spending_level_4
            DHGE_china_inadequate_army_2 CHI_Chinese_United_Front
            DHGE_CHI_fabi_stability DHGE_CHI_v12_fabi_kung_expansion DHGE_CHI_fabi_inflation_1 DHGE_CHI_rail_spine
            DHGE_CHI_v12_trunk_railways DHGE_CHI_v12_nrc_three_year DHGE_CHI_v23_tungsten_monopoly_idea
            DHGE_CHI_v12_baojia_new_life DHGE_CHI_p1_new_life_order DHGE_CHI_german_trained_corps
            DHGE_CHI_v12_zhongzheng_ordnance DHGE_CHI_v12_conscription_lushan DHGE_CHI_central_artillery
            DHGE_CHI_v23_camco_aviation_idea DHGE_CHI_v12_air_us_hawk DHGE_CHI_v23_seven_regions_charter_idea
            DHGE_CHI_v12_sino_soviet_thaw DHGE_CHI_v12_lushan_resolve DHGE_CHI_v12_operation_z_avg
            DHGE_CHI_warlord_disobedience DHGE_CHI_unequal_treaties DHGE_CHI_agrarian_backwardness_2
            DHGE_CHI_bureaucratic_corruption DHGE_CHI_conscription_act_buff DHGE_CHI_interior_relocation
            DHGE_CHI_scorched_earth DHGE_CHI_mountain_interior_defense DHGE_v510_kmt_north_guerrilla_spirit""",
        ),
        *opinion("CHI"),
        "remove_opinion_modifier = { target = PRC modifier = hostile_status }",
        *flags("DHGE_CHI_burma_survey_done DHGE_ai_stance_CHI_protracted_def"),
        *technologies(CHI_TECHS),
        *access(CHINA_SIDE),
    ]


def _yanan() -> list[str]:
    return [
        *capital(622),
        "set_cosmetic_tag = PRC_CPC",
        *cabinet(
            """PRC_Mao_Zedong_Deputy PRC_Zhou_Enlai_MoS PRC_Ye_Ting_CoAir
            PRC_The_Quarantined_State PRC_Conflicted_Military_1 PRC_Alone_Against_the_Old_World""",
            """PRC_Zhou_Enlai_Deputy
            DHGE_china_inadequate_army_2 CHI_Chinese_United_Front
            DHGE_v220_PRC_border_cooperatives_spirit DHGE_v220_PRC_three_rules_discipline_spirit
            DHGE_PRC_kangda_cadre_pipeline DHGE_PRC_zunyi_troika_command DHGE_PRC_shaanbei_sanctuary
            DHGE_PRC_eighth_route_regulars DHGE_PRC_new_fourth_jiangnan_corps DHGE_PRC_united_front_spirit
            DHGE_PRC_protracted_war_idea DHGE_PRC_enemy_rear_base_network DHGE_PRC_guerrilla_resistance
            DHGE_v302_N4A_yangtze_hq_active DHGE_v302_PRC_shaanbei_loess_fortress""",
        ),
        *new_leader("PRC_Mao_Zedong", "maoism", "POSITION_Chairman SUBIDEOLOGY_Maoism DHGE_trait_peoples_strategist"),
        *opinion("PRC"),
        "remove_opinion_modifier = { target = CHI modifier = hostile_status }",
        # The generals of the New Fourth Army serve N4A itself; the flag keeps DHGE_v302_n4a.2 from making them twice.
        *flags("DHGE_prc_phase2_unlocked DHGE_v302_n4a_initial_cmds_spawned"),
        *technologies(PRC_TECHS),
    ]


def _warlords() -> dict[str, list[str]]:
    laws = "law_service_by_requirement law_partial_mobilisation"
    return {
        "SHX": [
            *capital(621),
            *cabinet(
                "SHX_Taiyuan_Arsenal_Guns",
                f"""{laws} CHI_Chinese_United_Front DHGE_CHI_mountain_interior_defense DHGE_china_inadequate_army_4
                DHGE_SHX_v280_village_governance DHGE_v460_shx_three_eggs""",
            ),
            *opinion("SHX"),
        ],
        "GXC": [
            *cabinet(
                "",
                f"""{laws} CHI_Chinese_United_Front DHGE_CHI_mountain_interior_defense DHGE_china_inadequate_army_4
                DHGE_GXC_v280_three_in_one_militia DHGE_v460_gxc_three_self""",
            ),
            *opinion("GXC"),
        ],
        "YUN": [
            *cabinet(
                "",
                f"""{laws} CHI_Chinese_United_Front DHGE_CHI_mountain_interior_defense DHGE_china_inadequate_army_4
                DHGE_YUN_v280_lianda_sanctuary DHGE_v460_yun_burma_lifeline""",
            ),
            *opinion("YUN"),
        ],
        # Liu Wenhui kept Xikang after the loss of Sichuan; Kangding was the seat of its provincial commission.
        "XIK": [*capital(1035), *cabinet("", "DHGE_china_inadequate_army_2"), *opinion("XIK")],
        # Ma Bufang replaced his uncle Ma Lin as governor in March 1938.
        "QIH": [
            *cabinet("QIH_Ma_Bufang_Deputy", "DHGE_china_inadequate_army_2 DHGE_warlord_clique_decay"),
            *new_leader("QIH_Ma_Bufang", "despotism", "POSITION_Military_Governor SUBIDEOLOGY_Despotism"),
            *retire("QIH_Ma_Lin"),
            *opinion("QIH"),
        ],
        "NXA": [*cabinet("", "DHGE_china_inadequate_army_2 DHGE_warlord_clique_decay"), *opinion("NXA")],
        # Sheng Shicai leaned on Moscow, but was and stayed a governor of the Republic: no communist state.
        "XIJ": [
            *cabinet("XIJ_Sheng_Shicai_Deputy",
                     "DHGE_china_inadequate_army_2 DHGE_warlord_clique_decay DHGE_v460_xij_six_policies"),
            *new_leader("XIJ_Sheng_Shicai", "military_dictatorship",
                        "POSITION_Military_Governor SUBIDEOLOGY_Military_Dictatorship"),
            *retire("XIJ_Jin_Shuren"),
            *opinion("XIJ"),
        ],
    }


def _new_fourth_army() -> list[str]:
    return [
        *cabinet("", "CHI_Chinese_United_Front DHGE_v303_N4A_guerrilla_hq_survival"),
        *technologies([*PRC_LAND_TECHS_1933, *PRC_TECHS]),
    ]


def _manchukuo() -> list[str]:
    return [
        # MAN_REP is the republic of the regency; without it the name is that of the empire of March 1934.
        "drop_cosmetic_tag = yes",
        *politics("fascist"),
        *popularities(fascist=45, authoritarian=42, communist=13),
        # Kishi takes the ministry in DHGE_s38_world_asia_start_effect: his role is made there.
        *cabinet("MAN_Aisin_Gioro_Xiqia_AM",
                 """two_year_service law_partial_mobilisation DHGE_MAN_harbin_emigre_engineers
                 DHGE_MAN_hingan_banner_cavalry DHGE_MAN_mangyo_trust_1 DHGE_MAN_mantetsu_subordinated
                 MAN_Kangde_Emperor"""),
        *portrait("MAN_Zhang_Jinghui", "GFX_P_MAN_Zhang_Jinghui_0", "GFX_DHGE_idea_MAN_Zhang_Jinghui"),
        *new_leader("MAN_Zhang_Jinghui", "fascism", "POSITION_Prime_Minister SUBIDEOLOGY_Fascism L_Insignificant_Layman"),
        *retire("MAN_Zheng_Xiaoxu"),
        *opinion("MAN"),
        *technologies(_without(COLLABORATOR_TECHS, MAN_TECHS_1933)),
    ]


def _collaborators() -> dict[str, list[str]]:
    """Leaders and popularities of these five are right in their history files, for the year of their founding."""
    return {
        "NCG": [
            "set_cosmetic_tag = PGC",
            *politics("authoritarian"),
            *cabinet("", """DHGE_v280_NCG_Dong_Kang_adv DHGE_v280_NCG_Yin_Tong_adv
                     DHGE_v280_NCG_Du_Xijun_adv two_year_service
                     DHGE_NCG_federal_reserve_bank DHGE_NCG_xinmin_hui_mobilization"""),
            *opinion("NCG"),
            *technologies(COLLABORATOR_TECHS),
        ],
        "NRG": [
            "set_cosmetic_tag = RGC",
            *politics("authoritarian"),
            *cabinet("", """DHGE_v280_NRG_Chen_Lu_adv DHGE_v280_NRG_Xia_Qifeng_adv
                     DHGE_v280_NRG_Gao_Guanwu_adv"""),
            *opinion("NRG"),
            *technologies(COLLABORATOR_TECHS),
        ],
        "MEN": [
            *capital(827),
            "set_cosmetic_tag = DHGE_GOV_MEN_JOINT",
            *politics("authoritarian"),
            *cabinet("", """DHGE_v280_MEN_Wu_Heling_adv DHGE_v280_MEN_Jodbajab_adv
                     DHGE_MEN_mengjiang_joint_bank"""),
            *opinion("MEN"),
            *technologies(_without(COLLABORATOR_TECHS, ["Artillery_1910"])),
        ],
        "SCG": [
            *politics("authoritarian"),
            *cabinet("", "DHGE_SCG_Du_Yunyu_AM DHGE_SCG_Chen_Yuming_CoA"),
            *technologies(COLLABORATOR_TECHS),
        ],
        "NSG": [
            *politics("authoritarian"),
            *cabinet("", "DHGE_NSG_Ma_Yongkui_AM DHGE_NSG_Tian_Rubi_MoS"),
            *technologies(COLLABORATOR_TECHS),
        ],
    }


def bodies() -> dict[str, list[str]]:
    lines = {
        "CHI": _china(),
        "JAP": _japan(),
        "PRC": _yanan(),
        "N4A": _new_fourth_army(),
        "MAN": _manchukuo(),
        **_collaborators(),
        **_warlords(),
    }
    for tag, men in MANPOWER.items():
        lines[tag].append(f"add_manpower = {men}")
    return lines
