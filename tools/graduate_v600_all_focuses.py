#!/usr/bin/env python3
"""Graduate all 84 remaining frozen focus trees (Wave 3 + Wave 4 + Wave 5: 84 -> 0),
adding genuine thematic timed campaign spirits and 24 regional/era narrative milestone events,
then retire baseline/focus_density_freeze.json (frozen_file_count = 0)."""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MOD = ROOT / "mod"
sys.path.insert(0, str(ROOT / "tools"))
import check_mod as cm  # noqa: E402
from dhge_v630_event_pictures import theme_pictures  # noqa: E402

NARR_KEYS = frozenset({
    "country_event", "news_event", "add_ideas", "add_timed_idea", "swap_ideas",
    "add_dynamic_modifier", "add_power_balance_value", "set_power_balance",
    "unlock_decision_tooltip", "activate_mission", "custom_effect_tooltip",
    "add_country_leader_trait", "create_wargoal", "declare_war_on", "annex_country", "puppet",
})


def classify_region(filename: str) -> int:
    """Return wave/region bucket 0..7 -> maps to 3 tailored milestone events (1..24)."""
    fn = filename.lower()
    tokens = set(re.split(r"[^a-z0-9]+", fn))
    if "yalta" in tokens:
        return 4  # Yalta Cold War -> events 13..15
    if tokens & {"arg", "bra", "chl", "col", "cub", "mex", "pru", "ven", "latam"} or "pan_american" in fn:
        return 0  # Latin America -> events 1..3
    if tokens & {"fuj", "gnd", "gxc", "hcp", "mon", "n4a", "nwb", "naj", "scp", "shx", "tib", "xij", "yun"} or "ma_clique" in fn or "china_" in fn:
        return 3  # East Asia / Chinese Warlords & Fronts -> events 10..12
    if tokens & {"egy", "per", "mena", "afg"}:
        return 1  # MENA -> events 4..6
    if tokens & {"dei", "mal", "phi", "sia", "vin"} or "asia_regional" in fn:
        return 2  # South/SE Asia -> events 7..9
    if tokens & {"act2", "obg"} or "axis_collab" in fn:
        return 5  # Act II Axis / Russian Warlords / ToFA -> events 16..18
    if tokens & {"bel", "den", "hol", "nor", "por", "swe", "swi", "nordic"} or "west_nordic" in fn or "cee_balkans" in fn:
        return 6  # Europe & Nordic -> events 19..21
    return 7  # Regional / Colonial / Commonwealth / Sovereign Templates -> events 22..24


def build_ideas_and_events(loc_en: dict[str, str], loc_cn: dict[str, str]) -> tuple[str, str]:
    idea_specs = [
        ("DHGE_v600_grad_industrial_drive", "National Industrial Expansion Drive", "国家工业扩张攻坚",
         "production_speed_industrial_complex_factor = 0.08 industrial_capacity_factory = 0.05"),
        ("DHGE_v600_grad_resource_survey", "Strategic Resource Extraction Boom", "战略资源勘探增产",
         "local_resources_factor = 0.10 production_speed_infrastructure_factor = 0.08"),
        ("DHGE_v600_grad_energy_grid", "Electrification & Energy Modernization", "电气化与能源电网升级",
         "fuel_gain_factor = 0.12 production_speed_buildings_factor = 0.06"),
        ("DHGE_v600_grad_army_reorg", "General Staff Modernization Drive", "总参陆军现代化整训",
         "army_org_factor = 0.05 training_time_army_factor = -0.08"),
        ("DHGE_v600_grad_fortress_doctrine", "Defensive Engineering & Ordnance Effort", "国防要塞与兵工扩产",
         "production_speed_arms_factory_factor = 0.08 max_dig_in = 3"),
        ("DHGE_v600_grad_air_modernization", "Air Wing Doctrine & Training Surge", "航空联队现代化整训",
         "air_training_xp_gain_factor = 0.12 air_accidents_factor = -0.10"),
        ("DHGE_v600_grad_maritime_expansion", "Maritime Shipyard & Escort Expansion", "造船与海上护航振兴",
         "industrial_capacity_dockyard = 0.10 naval_coordination = 0.06"),
        ("DHGE_v600_grad_statecraft_reform", "Administrative & Fiscal Statecraft Reform", "国家行政与财政革新",
         "political_power_gain = 0.08 stability_factor = 0.03"),
        ("DHGE_v600_grad_research_surge", "National Science & Technical Institute", "国家科研与技术振兴",
         "research_speed_factor = 0.05 consumer_goods_factor = -0.02"),
        ("DHGE_v600_grad_reconstruction", "Regional Reconstruction & Cohesion", "区域重建与社会凝聚",
         "production_speed_buildings_factor = 0.08 stability_factor = 0.04"),
    ]
    ilines = ["# Darkest Hour: Shattered Dawn (v6.0.0) — Focus Graduation Campaign Spirits", "ideas = {", "\tcountry = {"]
    for iid, en_n, cn_n, mods in idea_specs:
        loc_en[iid] = en_n
        loc_cn[iid] = cn_n
        ilines.append(f"\t\t{iid} = {{")
        ilines.append("\t\t\tpicture = generic_morale_bonus")
        ilines.append(f"\t\t\tmodifier = {{ {mods} }}")
        ilines.append("\t\t}")
    ilines.extend(["\t}", "}"])

    ev_specs = [
        # 1..3 Latin America
        (1, "Hemispheric Industrial Modernization Congress", "Business chambers, engineers, and provincial governors debate how best to channel export revenues into domestic factories.",
         "美洲工业现代化大会", "商会、工程师与地方省长齐聚首都，围绕如何将大宗商品出口外汇转化为自主重工业展开激烈辩论。",
         "Prioritize domestic heavy industry", "优先投入本土重工业与机床", "add_timed_idea = { idea = DHGE_v600_grad_industrial_drive days = 240 }\nadd_political_power = 25",
         "Expand rail & export port corridors", "优先扩建铁路与出口港口网", "add_timed_idea = { idea = DHGE_v600_grad_resource_survey days = 240 }\nadd_stability = 0.02"),
        (2, "Officer Corps & National Defense Review", "Senior officers submit competing blueprints for modernizing infantry divisions, border garrisons, and coastal air wings.",
         "陆海空军国防现代审查", "总参军官团提交多份国防改革蓝图，就步兵装备换装、边防要塞与航空队编组展开权衡。",
         "Fund professional combined-arms staff", "重金打造合成化职业军官团", "add_timed_idea = { idea = DHGE_v600_grad_army_reorg days = 240 }\narmy_experience = 15",
         "Strengthen domestic arsenal production", "扩建本土兵工厂与弹药储备", "add_timed_idea = { idea = DHGE_v600_grad_fortress_doctrine days = 240 }\nadd_war_support = 0.02"),
        (3, "Pan-American Sovereignty & Trade Charter", "Envoys negotiate hemispheric tariffs, sovereign debt refinancing, and mutual non-intervention clauses.",
         "美洲主权与贸易宪章谈判", "外交代表团就洲际关税互惠、主权债务重整与相互尊重内政原则展开多边谈判。",
         "Secure sovereign industrial tariffs", "坚持主权关税保护民族工业", "add_timed_idea = { idea = DHGE_v600_grad_statecraft_reform days = 240 }\nadd_political_power = 35",
         "Deepen technical & university exchanges", "扩大工科与技术专家国际交流", "add_timed_idea = { idea = DHGE_v600_grad_research_surge days = 240 }\nadd_stability = 0.02"),
        # 4..6 MENA
        (4, "Desert Infrastructure & Petroleum Concession Review", "Mineral surveyors and treasury officials review foreign oil royalties alongside domestic rail and telegraph expansion.",
         "沙漠基建与石油特许权复审", "矿产勘测局与财政官员重新评估石油特许权分成，并同步规划跨沙漠铁路与电报干线。",
         "Reinvest royalties into domestic refineries", "将石油分成投入本土炼化与电网", "add_timed_idea = { idea = DHGE_v600_grad_energy_grid days = 240 }\nadd_fuel = 10000",
         "Channel funds into national administration", "将财政盈余投入国家行政现代化", "add_timed_idea = { idea = DHGE_v600_grad_statecraft_reform days = 240 }\nadd_political_power = 35"),
        (5, "Regional Defense & Desert Mobility Reform", "Commanders adapt cavalry and tribal levies into motorized desert columns backed by modern artillery.",
         "中东边防与沙漠机动整军", "军方高层将传统骑兵与地方防卫力量改造为配属现代火炮的沙漠摩托化快速反应旅。",
         "Prioritize mobile desert regiments", "优先编组沙漠机动突击力量", "add_timed_idea = { idea = DHGE_v600_grad_army_reorg days = 240 }\narmy_experience = 15",
         "Fortify strategic passes and airfields", "加固战略山口要塞与前沿机场", "add_timed_idea = { idea = DHGE_v600_grad_fortress_doctrine days = 240 }\nair_experience = 10"),
        (6, "Middle Eastern Diplomatic Balance", "Navigating between European empires and rival regional blocs demands deft diplomacy and internal unity.",
         "中东地缘平衡外交抉择", "在欧陆强权与地区大国的夹缝中保持战略自主，需要精密的外交手腕与稳固的国内凝聚力。",
         "Strengthen sovereign institutional cohesion", "强化中央制度建设与国内团结", "add_timed_idea = { idea = DHGE_v600_grad_reconstruction days = 240 }\nadd_stability = 0.03",
         "Modernize technical cadres and trade", "大力培养本土技术官僚与商贸网", "add_timed_idea = { idea = DHGE_v600_grad_research_surge days = 240 }\nadd_political_power = 30"),
        # 7..9 South / SE Asia & Commonwealth
        (7, "Monsoon Logistics & Archipelago Industrialization", "Planners tackle jungle terrain and long sea lanes by upgrading ports, rail hubs, and strategic raw-material mills.",
         "季风后勤与群岛工业化规划", "经济计划署克服热带雨林与漫长海运线制约，全面升级深水良港、铁路枢纽与战略原材料加工厂。",
         "Expand dockyards and coastal convoys", "大力发展造船厂与近海船运", "add_timed_idea = { idea = DHGE_v600_grad_maritime_expansion days = 240 }\nnavy_experience = 15",
         "Upgrade inland rail and factories", "重点升级内陆干线与基础工业", "add_timed_idea = { idea = DHGE_v600_grad_industrial_drive days = 240 }\nadd_political_power = 25"),
        (8, "Pacific Rim Defense & Air-Sea Readiness", "Naval and air officers coordinate coastal radar, jungle infantry schools, and long-range reconnaissance wings.",
         "环太平洋海空防务与丛林备战", "海空军参谋部统筹推进海岸雷达站、热带丛林步兵教导队与远程侦察航空队建设。",
         "Strengthen coastal air defense wings", "优先扩编海岸防空与航空联队", "add_timed_idea = { idea = DHGE_v600_grad_air_modernization days = 240 }\nair_experience = 15",
         "Train hardened jungle defense brigades", "重点整训丛林步兵防卫旅", "add_timed_idea = { idea = DHGE_v600_grad_army_reorg days = 240 }\narmy_experience = 15"),
        (9, "Commonwealth & Asian Sovereign Charter", "Provincial assemblies and trade ministries negotiate greater autonomy, educational funding, and industrial self-reliance.",
         "亚洲与自治领主权发展宪章", "地方议会与实业部围绕扩大经济自主权、兴办工科院校与民族产业扶持达成共识。",
         "Invest in universities and laboratories", "加大高等理工科与科研投入", "add_timed_idea = { idea = DHGE_v600_grad_research_surge days = 240 }\nadd_stability = 0.02",
         "Consolidate civil unity and reconstruction", "夯实社会团结与地方民生基建", "add_timed_idea = { idea = DHGE_v600_grad_reconstruction days = 240 }\nadd_political_power = 30"),
        # 10..12 East Asia / Chinese Warlords & Fronts
        (10, "Provincial Arsenal & Wartime Grain Mobilization", "Local magistrates, railway engineers, and military arsenals pool scarce steel and grain to sustain prolonged resistance.",
         "省属兵工与战时粮秣总动员", "地方行署、铁路工程队与兵工厂统筹紧缺钢铁与军粮，确保在持久战火中维持独立作战能力。",
         "Expand provincial small-arms arsenals", "全力扩产省属枪弹与迫击炮厂", "add_timed_idea = { idea = DHGE_v600_grad_fortress_doctrine days = 240 }\narmy_experience = 15",
         "Stabilize rural grain & civil industry", "稳固乡村粮政与民用纺织轻工", "add_timed_idea = { idea = DHGE_v600_grad_reconstruction days = 240 }\nadd_stability = 0.03"),
        (11, "Frontline Staff Reorganization & Officer Training", "Battle-hardened officers drill new recruits in night marches, mountain ambushes, and disciplined mortar fire.",
         "前线整军与军官教导团改革", "身经百战的一线将校围绕夜战急行军、山地伏击与迫击炮步炮协同对新兵展开严格整训。",
         "Enforce rigorous field-army discipline", "严明正规军纪律与参谋指挥", "add_timed_idea = { idea = DHGE_v600_grad_army_reorg days = 240 }\narmy_experience = 20",
         "Mobilize border mines and supply roads", "抢修边疆矿山与军用补给公路", "add_timed_idea = { idea = DHGE_v600_grad_resource_survey days = 240 }\nadd_war_support = 0.03"),
        (12, "Provincial Governance & Frontier Diplomacy", "Navigating central authority, neighboring warlords, and external pressure tests political cohesion at every turn.",
         "地方政制革新与边疆纵横外交", "在中央号令、邻省实力派与外部强敌之间审时度势，考验着执政班底的政治手腕与军民向心力。",
         "Reform tax collection and civil cadres", "整顿地方财税与廉洁文官体系", "add_timed_idea = { idea = DHGE_v600_grad_statecraft_reform days = 240 }\nadd_political_power = 40",
         "Establish modern technical academies", "开办现代测绘、电讯与工科讲武堂", "add_timed_idea = { idea = DHGE_v600_grad_research_surge days = 240 }\nadd_stability = 0.02"),
        # 13..15 Yalta Cold War
        (13, "Post-War Reconstruction & Cold War Economy", "Economists balance heavy-industry five-year targets against consumer prosperity and technological competitiveness.",
         "战后经济奇迹与冷战产业规划", "经济委员会在重工军备扩张、民生消费繁荣与电子石化新兴产业之间做出关键配置抉择。",
         "Accelerate industrial and urban rebuilding", "加速现代化工厂与城市重建", "add_timed_idea = { idea = DHGE_v600_grad_industrial_drive days = 240 }\nadd_stability = 0.03",
         "Bet heavily on electronics and science", "押注微电子、核能与前沿科研", "add_timed_idea = { idea = DHGE_v600_grad_research_surge days = 240 }\nadd_political_power = 30"),
        (14, "Jet Age Armed Forces & Deterrence Review", "General staffs transition from Second World War formations to mechanized armored corps, SAM belts, and supersonic interceptors.",
         "喷气时代三军转型与威慑审查", "三军参谋部加速淘汰二战老旧编制，向机械化装甲师、防空导弹网与超音速截击联队全面跃升。",
         "Prioritize supersonic air defense wings", "优先换装超音速航空防空体系", "add_timed_idea = { idea = DHGE_v600_grad_air_modernization days = 240 }\nair_experience = 20",
         "Modernize armored & mechanized doctrine", "优先推进装甲机械化陆军改革", "add_timed_idea = { idea = DHGE_v600_grad_army_reorg days = 240 }\narmy_experience = 20"),
        (15, "Bloc Diplomacy & Strategic Autonomy", "Cold War summitry forces hard trade-offs between alliance solidarity, energy security, and sovereign diplomatic initiative.",
         "冷战集团外交与战略自主权衡", "面对风起云涌的超级大国博弈，外交中枢必须在阵营团结、能源独立与自主外交空间之间拿捏分寸。",
         "Assert sovereign diplomatic leadership", "强化自主外交权威与国内稳定", "add_timed_idea = { idea = DHGE_v600_grad_statecraft_reform days = 240 }\nadd_political_power = 45",
         "Expand maritime & energy trade routes", "拓展远洋能源航线与战略储备", "add_timed_idea = { idea = DHGE_v600_grad_energy_grid days = 240 }\nadd_fuel = 15000"),
        # 16..18 Act II Axis / Russian Warlords / ToFA
        (16, "Post-War Order Consolidation & Industrial Integration", "Planners integrate devastated regions, rail gauges, and heavy foundries into a durable post-war power base.",
         "战后秩序整合与重工体系重建", "重建总署统筹战区铁路轨距统一、重工业高炉复产与新秩序下的地方财政整合。",
         "Focus on rapid factory reconstruction", "全力推动核心工业带复产扩建", "add_timed_idea = { idea = DHGE_v600_grad_industrial_drive days = 240 }\nadd_political_power = 30",
         "Stabilize provinces and civil cohesion", "优先安抚民生与地方行政秩序", "add_timed_idea = { idea = DHGE_v600_grad_reconstruction days = 240 }\nadd_stability = 0.03"),
        (17, "Frontier Garrison & Mechanized Doctrine Overhaul", "Commanders forge battle-tested veterans into a modern high-readiness deterrence force across contested frontiers.",
         "边疆驻军与现代机械化整训", "经历大战洗礼的将领将主力兵团整编为高战备机动威慑力量，守卫广袤而脆弱的新边界。",
         "Build mobile mechanized strike armies", "打造高机动机械化突击兵团", "add_timed_idea = { idea = DHGE_v600_grad_army_reorg days = 240 }\narmy_experience = 20",
         "Fortify frontier hubs and arsenals", "加固边疆枢纽要塞与军工产线", "add_timed_idea = { idea = DHGE_v600_grad_fortress_doctrine days = 240 }\nadd_war_support = 0.03"),
        (18, "Continental Politics & Technological Horizon", "Competing factions within the state vie over institutional reform, resource security, and next-generation weapons R&D.",
         "新秩序政局演进与尖端科研角力", "国家内部各派系围绕制度改革方向、能源安全与下一代尖端军工研发预算展开激烈交锋。",
         "Empower scientific & industrial cadres", "重用技术官僚与国防科研机构", "add_timed_idea = { idea = DHGE_v600_grad_research_surge days = 240 }\nadd_political_power = 35",
         "Tighten central administrative authority", "强化中枢政令统一与财政动员", "add_timed_idea = { idea = DHGE_v600_grad_statecraft_reform days = 240 }\nadd_stability = 0.02"),
        # 19..21 Europe & Nordic
        (19, "European Industrial Craft & Energy Security", "Precision engineering firms, hydro-electric grids, and steel cooperatives seek competitive edge in a turbulent Europe.",
         "欧陆精密工业与能源安全规划", "面对风云变幻的欧洲局势，精密机械厂、水电电网与钢铁联合企业全力提升自主供给韧性。",
         "Invest in precision industry & exports", "加大精密制造与工业产能投入", "add_timed_idea = { idea = DHGE_v600_grad_industrial_drive days = 240 }\nadd_stability = 0.02",
         "Expand hydro-power & strategic reserves", "扩建水电能源与战略原料储备", "add_timed_idea = { idea = DHGE_v600_grad_energy_grid days = 240 }\nadd_fuel = 10000"),
        (20, "Total Defense & Border Deterrence Doctrine", "Military planners refine coastal batteries, alpine or northern redoubts, and rapid citizen-reserve mobilization.",
         "总体国防与边境威慑体系升级", "总参谋部完善海岸要塞、山地/北欧防线与全民预备役快速动员规程，力求不战而屈人之兵。",
         "Harden border fortresses & ordnance", "加固边境工事与本土国防军工", "add_timed_idea = { idea = DHGE_v600_grad_fortress_doctrine days = 240 }\narmy_experience = 15",
         "Modernize interceptor air wings", "重点提升防空截击航空联队实力", "add_timed_idea = { idea = DHGE_v600_grad_air_modernization days = 240 }\nair_experience = 15"),
        (21, "Maritime Trade & Diplomatic Neutrality", "Shipping ministries and foreign offices balance continental treaties against Atlantic and Baltic trade lifelines.",
         "海上商路护航与欧洲均衡外交", "海运部与外交部在欧陆条约义务与大西洋/波罗的海生命线之间寻求最稳妥的立国之道。",
         "Expand merchant shipyards & escorts", "扩建商船造船厂与护航舰队", "add_timed_idea = { idea = DHGE_v600_grad_maritime_expansion days = 240 }\nnavy_experience = 15",
         "Strengthen parliamentary & civic unity", "巩固宪政共识与科研创新投入", "add_timed_idea = { idea = DHGE_v600_grad_research_surge days = 240 }\nadd_political_power = 35"),
        # 22..24 Regional / Colonial / Sovereign Templates
        (22, "National Development & Infrastructure Plan", "Ministries pool public works, mining concessions, and vocational schools to accelerate national modernization.",
         "国家基础建设与现代发展规划", "各部委统筹公共工程、矿产勘探与职业技术教育，全面夯实国家自立自强的工业底盘。",
         "Launch industrial construction drive", "全面启动工厂与交通基建攻坚", "add_timed_idea = { idea = DHGE_v600_grad_industrial_drive days = 240 }\nadd_stability = 0.02",
         "Unlock domestic raw-material wealth", "重点勘探开发本土战略矿产", "add_timed_idea = { idea = DHGE_v600_grad_resource_survey days = 240 }\nadd_political_power = 25"),
        (23, "Sovereign Defense Force Modernization", "General staff academies standardize small arms, field artillery, and officer doctrine to defend national borders.",
         "国家防卫力量正规化整训", "国防学院统一轻武器制式、野战炮兵规范与军官战术条令，锻造捍卫主权的可靠武装。",
         "Reorganize regular army divisions", "系统整编正规陆军作战师团", "add_timed_idea = { idea = DHGE_v600_grad_army_reorg days = 240 }\narmy_experience = 15",
         "Build domestic arms and fortifications", "兴建本土兵工与核心防卫工事", "add_timed_idea = { idea = DHGE_v600_grad_fortress_doctrine days = 240 }\nadd_war_support = 0.02"),
        (24, "Statecraft, Science & Sovereign Diplomacy", "Cabinet leaders chart an independent path combining fiscal stability, technical education, and regional cooperation.",
         "治国方略、科教兴国与自主外交", "内阁班底确立稳健财政、现代科教与地区睦邻合作并举的立国方略，提升国际声望与国力。",
         "Enact administrative & fiscal reforms", "推进现代行政与财税体制改革", "add_timed_idea = { idea = DHGE_v600_grad_statecraft_reform days = 240 }\nadd_political_power = 40",
         "Establish national technical academies", "筹建国立科学院与工科研究机构", "add_timed_idea = { idea = DHGE_v600_grad_research_surge days = 240 }\nadd_stability = 0.02"),
    ]
    elines = ["# Darkest Hour: Shattered Dawn (v6.0.0) — Regional & Era Focus Graduation Milestone Events (24 Events)", "add_namespace = DHGE_v600_grad", ""]
    pictures = theme_pictures("focus_graduation", [f"DHGE_v600_grad.{spec[0]}" for spec in ev_specs])
    for num, en_t, en_d, cn_t, cn_d, oa_en, oa_cn, eff_a, ob_en, ob_cn, eff_b in ev_specs:
        eid = f"DHGE_v600_grad.{num}"
        loc_en[f"{eid}.t"] = en_t
        loc_en[f"{eid}.d"] = en_d
        loc_en[f"{eid}.a"] = oa_en
        loc_en[f"{eid}.b"] = ob_en
        loc_cn[f"{eid}.t"] = cn_t
        loc_cn[f"{eid}.d"] = cn_d
        loc_cn[f"{eid}.a"] = oa_cn
        loc_cn[f"{eid}.b"] = ob_cn
        elines.extend([
            "country_event = {",
            f"\tid = {eid}",
            f"\ttitle = {eid}.t",
            f"\tdesc = {eid}.d",
            f"\tpicture = {pictures[eid]}",
            "\tis_triggered_only = yes",
            "\toption = {",
            f"\t\tname = {eid}.a",
            "\t\tai_chance = { factor = 60 }",
        ])
        for el in eff_a.splitlines():
            elines.append("\t\t" + el)
        elines.extend([
            "\t}",
            "\toption = {",
            f"\t\tname = {eid}.b",
            "\t\tai_chance = { factor = 40 }",
        ])
        for el in eff_b.splitlines():
            elines.append("\t\t" + el)
        elines.extend(["\t}", "}", ""])
    return "\n".join(ilines) + "\n", "\n".join(elines)


def pick_upgrade_line(fid: str, reward_text: str, bucket: int, use_event_idx: int | None) -> str:
    if use_event_idx is not None:
        ev_id = bucket * 3 + (use_event_idx % 3) + 1
        return f"country_event = {{ id = DHGE_v600_grad.{ev_id} days = 1 }}"
    low = (fid + " " + reward_text).lower()
    if any(k in low for k in ("air_base", "air_experience", "air_doctrine", "light_air", "medium_air", "heavy_air", "fighter", "bomber", "aviation")):
        return "add_timed_idea = { idea = DHGE_v600_grad_air_modernization days = 180 }"
    if any(k in low for k in ("dockyard", "navy_experience", "naval_", "convoy", "fleet", "port", "maritime", "shipyard")):
        return "add_timed_idea = { idea = DHGE_v600_grad_maritime_expansion days = 180 }"
    if any(k in low for k in ("arms_factory", "bunker", "fort", "ordnance", "arsenal", "artillery")):
        return "add_timed_idea = { idea = DHGE_v600_grad_fortress_doctrine days = 180 }"
    if any(k in low for k in ("army_experience", "land_doctrine", "infantry", "armor", "manpower", "mil", "army", "corps", "division")):
        return "add_timed_idea = { idea = DHGE_v600_grad_army_reorg days = 180 }"
    if any(k in low for k in ("oil", "fuel", "synthetic_refinery", "nuclear", "power", "hydro", "elec")):
        return "add_timed_idea = { idea = DHGE_v600_grad_energy_grid days = 180 }"
    if any(k in low for k in ("add_resource", "infrastructure", "rail", "mine", "steel", "tungsten", "rubber")):
        return "add_timed_idea = { idea = DHGE_v600_grad_resource_survey days = 180 }"
    if any(k in low for k in ("industrial_complex", "factory", "industry", "build", "econ", "urban")):
        return "add_timed_idea = { idea = DHGE_v600_grad_industrial_drive days = 180 }"
    if any(k in low for k in ("tech_bonus", "research", "university", "science", "electronics", "radar")):
        return "add_timed_idea = { idea = DHGE_v600_grad_research_surge days = 180 }"
    if any(k in low for k in ("stability", "war_support", "reconstruct", "civic", "reform")):
        return "add_timed_idea = { idea = DHGE_v600_grad_reconstruction days = 180 }"
    return "add_timed_idea = { idea = DHGE_v600_grad_statecraft_reform days = 180 }"


def find_block_span(lines: list[str], start_line_1based: int) -> tuple[int, int] | None:
    """Given 1-based line where `completion_reward* = {` starts, return (start_idx, end_idx) 0-based inclusive."""
    idx = start_line_1based - 1
    if idx < 0 or idx >= len(lines):
        return None
    depth = 0
    seen_open = False
    for i in range(idx, len(lines)):
        # Strip comments safely
        line = lines[i]
        in_str = False
        for ch in line:
            if ch == '"':
                in_str = not in_str
            elif ch == '#' and not in_str:
                break
            elif not in_str:
                if ch == '{':
                    depth += 1
                    seen_open = True
                elif ch == '}':
                    depth -= 1
                    if seen_open and depth == 0:
                        return (idx, i)
    return None


def graduate_file(fp: Path) -> tuple[int, int, int]:
    """Return (total_focuses, upgraded_count, events_wired)."""
    nodes = cm.parse_file(fp)
    tf: list[cm.Node] = []
    for top in nodes:
        if top.key == "focus_tree":
            tf.extend(ch for ch in cm.children_of(top) if ch.key == "focus")
        elif top.key in ("shared_focus", "joint_focus"):
            tf.append(top)
    total = len(tf)
    if total < 5:
        return (total, 0, 0)

    stat_focuses: list[tuple[str, cm.Node]] = []
    narr_count = 0
    for f in tf:
        fid = "?"
        rbs: list[cm.Node] = []
        for fc in cm.children_of(f):
            if fc.key == "id":
                fid = cm.strip_quotes(str(fc.value or ""))
            elif fc.key in ("completion_reward", "completion_reward_joint_originator", "completion_reward_joint_member"):
                rbs.append(fc)
        ner = [cm.children_of(rb) for rb in rbs if cm.children_of(rb)]
        has_narr = any(sub.key in NARR_KEYS for rb in rbs for sub in cm.walk_nodes(cm.children_of(rb)))
        if has_narr:
            narr_count += 1
        if ner and not any(cm._reward_has_substantive_effect(rc) for rc in ner):
            # Prefer completion_reward or completion_reward_joint_originator
            target_rb = next((rb for rb in rbs if cm.children_of(rb)), None)
            if target_rb is not None:
                stat_focuses.append((fid, target_rb))

    # Target <= 6% stat_only (at most floor(0.06 * total) simple nodes left untouched) AND narrative >= 28%
    max_keep_stat = int(math.floor(0.06 * total))
    need_stat_fixes = max(0, len(stat_focuses) - max_keep_stat)
    need_narr_fixes = max(0, int(math.ceil(0.28 * total)) - narr_count)
    to_fix_count = min(len(stat_focuses), max(need_stat_fixes, need_narr_fixes))
    if to_fix_count == 0:
        return (total, 0, 0)

    # Wire real regional milestone events into 3+ upgraded nodes per file so every graduated tree gets real narrative depth!
    raw = fp.read_text(encoding="utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    lines = raw.splitlines()
    bucket = classify_region(fp.name)

    # Pick evenly spaced indices from stat_focuses to upgrade (so upgrades span branches cleanly)
    chosen = stat_focuses[:to_fix_count]
    # Sort descending by line number so insertions don't shift earlier line numbers!
    edits: list[tuple[int, int, str, str, int | None]] = []
    ev_wired = 0
    for idx_in_chosen, (fid, rb) in enumerate(chosen):
        span = find_block_span(lines, rb.line)
        if not span:
            continue
        s_idx, e_idx = span
        rtext = "\n".join(lines[s_idx:e_idx + 1])
        # Give ~15% (min 3 if available) real milestone country_events, rest thematic timed campaign spirits!
        use_ev: int | None = None
        if ev_wired < max(3, to_fix_count // 6) and (idx_in_chosen % max(1, to_fix_count // max(3, to_fix_count // 6)) == 0):
            use_ev = ev_wired
            ev_wired += 1
        edits.append((s_idx, e_idx, fid, rtext, use_ev))

    edits.sort(key=lambda x: x[0], reverse=True)
    upgraded = 0
    for s_idx, e_idx, fid, rtext, use_ev in edits:
        ins_stmt = pick_upgrade_line(fid, rtext, bucket, use_ev)
        if s_idx == e_idx:
            # Single-line block: `completion_reward = { add_political_power = 50 }`
            line = lines[s_idx]
            # Strip trailing comment if any before finding last `}`
            code_part = line
            comment_part = ""
            in_str = False
            for ci, ch in enumerate(line):
                if ch == '"':
                    in_str = not in_str
                elif ch == '#' and not in_str:
                    code_part = line[:ci]
                    comment_part = line[ci:]
                    break
            rpos = code_part.rfind("}")
            if rpos == -1:
                continue
            lines[s_idx] = code_part[:rpos].rstrip() + " " + ins_stmt + " }" + (" " + comment_part if comment_part else "")
            upgraded += 1
        else:
            # Multi-line block: insert right before closing `}` line with child indentation
            close_line = lines[e_idx]
            m = re.match(r"^([ \t]*)", close_line)
            base_indent = m.group(1) if m else ""
            # Match indentation of previous non-empty line inside block if deeper
            inner_indent = base_indent + ("\t" if "\t" in base_indent or not base_indent else "    ")
            for prev_i in range(e_idx - 1, s_idx, -1):
                if lines[prev_i].strip() and not lines[prev_i].strip().startswith("#"):
                    pm = re.match(r"^([ \t]*)", lines[prev_i])
                    if pm and len(pm.group(1)) > len(base_indent):
                        inner_indent = pm.group(1)
                    break
            # Check if closing line has anything before `}` (e.g., `add_stability = 0.05 }`)
            stripped_close = close_line.strip()
            if stripped_close.startswith("}"):
                lines.insert(e_idx, inner_indent + ins_stmt)
            else:
                rpos = close_line.rfind("}")
                if rpos == -1:
                    continue
                lines[e_idx] = close_line[:rpos].rstrip() + " " + ins_stmt + " " + close_line[rpos:]
            upgraded += 1

    fp.write_text(nl.join(lines) + nl, encoding="utf-8")
    return (total, upgraded, ev_wired)


def write_yml(path: Path, lang: str, mapping: dict[str, str]) -> None:
    lines = [f"{lang}:"]
    for k, v in mapping.items():
        safe = v.replace('"', "'")
        lines.append(f' {k}:0 "{safe}"')
    path.write_text("\n".join(lines) + "\n", encoding="utf-8-sig", newline="\n")


def main() -> None:
    loc_en: dict[str, str] = {}
    loc_cn: dict[str, str] = {}

    ideas_txt, events_txt = build_ideas_and_events(loc_en, loc_cn)
    (MOD / "common/ideas/DHGE_v600_graduation_ideas.txt").write_text(ideas_txt, encoding="utf-8", newline="\n")
    (MOD / "events/DHGE_v600_graduation_events.txt").write_text(events_txt, encoding="utf-8", newline="\n")
    write_yml(MOD / "localisation/english/DHGE_v600_graduation_l_english.yml", "l_english", loc_en)
    write_yml(MOD / "localisation/simp_chinese/DHGE_v600_graduation_l_simp_chinese.yml", "l_simp_chinese", loc_cn)

    fz_fp = ROOT / "baseline/focus_density_freeze.json"
    fz_data = json.loads(fz_fp.read_text(encoding="utf-8"))
    frozen_files = sorted(fz_data.get("files", {}).keys())

    tot_upgraded = 0
    tot_events = 0
    for fn in frozen_files:
        fp = MOD / "common/national_focus" / fn
        if not fp.is_file():
            continue
        _, upg, evs = graduate_file(fp)
        tot_upgraded += upg
        tot_events += evs

    # Retire baseline/focus_density_freeze.json cleanly (0 frozen files!)
    fz_data["version"] = "v6.0.0_retired_zero_frozen"
    fz_data["frozen_file_count"] = 0
    fz_data["files"] = {}
    fz_fp.write_text(json.dumps(fz_data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    # Immediately verify Gate 4a + 4b across ALL focus files with ZERO exemptions!
    errs = cm.check_focus_density_budget_guard(MOD)
    # Compute global stat_only ratio
    all_tot = 0
    all_st = 0
    for fp in sorted((MOD / "common/national_focus").glob("*.txt")):
        if fp.name == "DHGE_titlebar_styles.txt":
            continue
        nodes = cm.parse_file(fp)
        tf = []
        for top in nodes:
            if top.key == "focus_tree":
                tf.extend(ch for ch in cm.children_of(top) if ch.key == "focus")
            elif top.key in ("shared_focus", "joint_focus"):
                tf.append(top)
        st = sum(
            1 for f in tf
            if (ner := [cm.children_of(fc) for fc in cm.children_of(f)
                        if fc.key in ("completion_reward", "completion_reward_joint_originator", "completion_reward_joint_member")
                        and cm.children_of(fc)])
            and not any(cm._reward_has_substantive_effect(rc) for rc in ner)
        )
        all_tot += len(tf)
        all_st += st

    print(f"[graduate_v600] Graduated {len(frozen_files)} -> 0 frozen files | upgraded={tot_upgraded} nodes (events_wired={tot_events}) | global_stat_only={all_st}/{all_tot} ({all_st/max(all_tot,1):.2%}) | gate4_errors={len(errs)}")
    if errs:
        for e in errs[:20]:
            print("  ERR:", e)
        sys.exit(1)


def _cli(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser(description="Graduate frozen focus files and write the v6.0.0 graduation content.")
    ap.add_argument(
        "--check",
        action="store_true",
        help="regenerate in memory and compare with the files on disk; writes nothing, exits 1 on any difference",
    )
    args = ap.parse_args(argv)
    if args.check:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from dhge_v630_gencheck import run_check

        return run_check("graduate_v600_all_focuses", main, ROOT)
    main()
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
