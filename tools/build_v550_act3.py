#!/usr/bin/env python3
"""Build v5.5.0 Act III (1975-1980), Decolonization 2.0, COIN 2.0, True Nuclear Second-Strike,
and Five-Track Late Cold War Alignment (36 events, 3 decision categories, 18 ideas, scripted effects,
zero-daily singleton on_actions, and UTF-8 BOM bilingual EN/CN localisation)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MOD = ROOT / "mod"
sys.path.insert(0, str(ROOT / "tools"))
from dhge_v630_event_pictures import theme_pictures  # noqa: E402

# v6.3.0 Act III consequences: hooks into the generated events. The effects they call, the follow-up events
# (namespace DHGE_v630_act3c) and their loc live in the hand-written DHGE_v630_act3_consequences_* files.
# Keys per event number: "immediate" (runs for every receiver; the effects are idempotent),
# "a"/"b" (appended to that option), "ai_a" (extra ai_chance modifiers on option a), "extra_options".
# Option a of event 12 is the Soviet intervention when the SOV takes it, exactly like DHGE_v610_cw.9 option a: it sets
# the one flag later events read (the 1980 Moscow boycott keys on DHGE_v610_kabul_intervened) and runs the puppet
# effect, which shows its own tooltip only for the outcome that will really happen. The USA gets the same option name
# for its own response and must not set the flag.
AFGHAN_HOOK = (
    "if = {\n"
    "\tlimit = { tag = SOV }\n"
    "\tset_global_flag = DHGE_v610_kabul_intervened\n"
    "\tDHGE_v630_act3c_afghan_intervention_effect = yes\n"
    "}"
)
HOOKS: dict[int, dict] = {
    2: {"immediate": "hidden_effect = { DHGE_v630_act3c_unsc_seat_effect = yes }"},
    5: {
        "immediate": "hidden_effect = { DHGE_v630_act3c_saigon_start_effect = yes }",
        "extra_options": [
            "option = {\n"
            "\tname = DHGE_v630_act3c.saigon_aid\n"
            "\ttrigger = {\n"
            "\t\ttag = USA\n"
            "\t\thas_global_flag = DHGE_v630_act3c_saigon_pending\n"
            "\t\tNOT = { has_global_flag = DHGE_v630_act3c_saigon_aid }\n"
            "\t\tNOT = { has_global_flag = DHGE_v630_act3c_saigon_fallen }\n"
            "\t\tcountry_exists = VNS\n"
            "\t}\n"
            "\tai_chance = { factor = 10 }\n"
            "\tDHGE_v630_act3c_saigon_aid_effect = yes\n"
            "}"
        ],
    },
    7: {
        "a": "DHGE_v630_act3c_carnation_democracy_effect = yes\nDHGE_v630_act3c_lusophone_release_effect = yes",
        "b": "DHGE_v630_act3c_lusophone_release_effect = yes",
    },
    10: {
        # Option a's rewards live in these effects (DHGE_v630_act3_consequences_effects.txt), not in the option itself:
        # the war's lessons where the 1979 war is really fought, a smaller deployment reward everywhere else
        "a": "DHGE_v630_act3c_sino_viet_war_effect = yes\nDHGE_v630_act3c_sino_viet_vin_lessons_effect = yes",
        "ai_a": "modifier = { factor = 10 tag = PRC DHGE_v630_act3c_historical_track = yes }",
    },
    11: {"immediate": "hidden_effect = { DHGE_v630_act3c_iran_revolution_effect = yes }"},
    12: {"a": AFGHAN_HOOK},
}


def build_events(loc_en: dict[str, str], loc_cn: dict[str, str]) -> str:
    # (id_num, en_t, en_d, cn_t, cn_d, opt_a_en, opt_a_cn, eff_a, opt_b_en, opt_b_cn, eff_b)
    specs = [
        (1, "Zhenbao Island & the Ussuri Flashpoint",
         "Border patrols along the frozen Ussuri River have erupted into artillery duels, exposing the deep ideological rift across northern Eurasia.",
         "珍宝岛与乌苏里江边境冲突",
         "冰封的乌苏里江沿岸巡逻队爆发激烈炮战，欧亚大陆北方两大阵营之间的战略裂痕彻底公开化。",
         "Reinforce the frontier & brace for strategic realignment", "加固北方边防并筹备战略突围",
         "army_experience = 25\nadd_timed_idea = { idea = DHGE_v550_frontier_alert days = 365 }",
         "Open back-channel de-escalation talks", "启动秘密外交降级磋商",
         "add_political_power = 60\nadd_stability = 0.03"),
        (2, "Ping-Pong Diplomacy & UNSC Realignment",
         "Secret emissaries and diplomatic openings across the Pacific reshape global triangular politics and Security Council representation.",
         "乒乓外交与安理会席位重组",
         "跨越太平洋的秘密特使与外交破冰重塑全球大三角格局，联合国安理会常任理事国力量对比迎来历史性拐点。",
         "Seize the strategic opening", "抓住历史性大三角破冰机遇",
         "add_political_power = 90\nadd_timed_idea = { idea = DHGE_v550_triangular_detente days = 540 }",
         "Maintain strict alliance discipline", "严守既有意识形态阵营纪律",
         "add_war_support = 0.05\nadd_stability = 0.03"),
        (3, "Ostpolitik & the Moscow-Warsaw Treaties",
         "Bold European diplomacy recognizes post-war frontiers in exchange for humanitarian corridors, trade pipelines, and crisis hotlines.",
         "东方政策与莫斯科—华沙条约",
         "务实的欧洲缓和外交以承认战后既有边界换取经济合作、能源管道与防危机热线，为分裂的欧洲打开对话之窗。",
         "Ratify the Eastern Treaties & expand trade", "批准东方条约并扩大东西欧贸易",
         "add_stability = 0.06\nadd_timed_idea = { idea = DHGE_v550_ostpolitik_dividend days = 540 }",
         "Demand firmer reciprocal security guarantees", "坚持对等裁军与强硬安全保障",
         "add_war_support = 0.04\narmy_experience = 20"),
        (4, "The 1973 Middle East War & Second Oil Shock",
         "High-intensity armored and SAM warfare across the Sinai and Golan triggers an oil embargo that rocks industrial economies worldwide.",
         "1973年中东战争与全球能源危机",
         "西奈半岛与戈兰高地爆发大规模装甲与防空导弹决战，随之而来的石油禁运瞬间重创全球工业强国能源命脉。",
         "Launch emergency synthetic fuel & nuclear grid expansion", "紧急扩建合成油与核电替代工程",
         "add_timed_idea = { idea = DHGE_v550_energy_transition_push days = 540 }\nadd_fuel = 25000",
         "Ration civilian consumption & secure sea lanes", "实施燃油配给并增派油轮护航舰队",
         "navy_experience = 20\nadd_political_power = 50"),
        (5, "Fall of Saigon & Indochina Realignment",
         "Armored columns enter Saigon as three decades of Indochinese warfare conclude, forcing every Pacific power to redraw its security perimeter.",
         "西贡陷落与中南半岛战略重塑",
         "装甲纵队开入西贡宣告长达三十年的中南半岛战火终结，太平洋两岸各大国被迫重新划定海空防线与同盟承诺。",
         "Consolidate regional reconstruction & stability", "转向战后重建与地区秩序稳固",
         "add_stability = 0.05\nadd_political_power = 75",
         "Fortify the outer Pacific island defense chain", "强化西太平洋岛链海空威慑体系",
         "navy_experience = 25\nair_experience = 25"),
        (6, "The 1975 Helsinki Final Act",
         "Thirty-five nations sign the Conference on Security and Co-operation in Europe accords, codifying border inviolability, confidence-building inspections, and economic ties.",
         "1975年赫尔辛基最后文件",
         "欧安会三十五国签署赫尔辛基最后文件，正式确立欧洲边界不可侵犯、军事演习通报互信与跨集团经贸合作框架。",
         "Embrace the Helsinki Detente framework", "拥抱赫尔辛基缓和与互信框架",
         "add_stability = 0.06\nadd_timed_idea = { idea = DHGE_v550_helsinki_accords days = 720 }\nDHGE_v290_deescalate_defcon_effect = yes",
         "Sign with reservations & sustain military readiness", "有保留签署并维持战备威慑力度",
         "add_political_power = 60\narmy_experience = 20"),
        (7, "The Carnation Revolution in Lisbon",
         "Junior officers of the Armed Forces Movement topple Europe's longest authoritarian regime with carnations in rifle barrels, ending Lisbon's African colonial wars.",
         "里斯本康乃馨革命",
         "武装部队运动少壮派军官以步枪插康乃馨的和平方式推翻欧洲延续最久的威权体制，并宣布终结耗资巨大的非洲殖民战争。",
         "Transition to democracy & negotiate decolonization", "转向宪政民主并启动和平去殖民化",
         "add_stability = 0.08\nadd_timed_idea = { idea = DHGE_v550_carnation_renewal days = 540 }",
         "Establish a revolutionary council to steer reconstruction", "由革命委员会主导激进社会改革",
         "add_political_power = 80\nadd_war_support = 0.04"),
        (8, "Angola & Mozambique Independence Crisis",
         "Portugal's rapid withdrawal from Lusophone Africa ignites a proxy contest over Luanda's oilfields and Maputo's Indian Ocean ports.",
         "安哥拉与莫桑比克独立代理危机",
         "葡萄牙撤离葡属非洲后，罗安达油田与马普托印度洋港口立刻成为美苏古南多方阵营激烈争夺的冷战新热点。",
         "Dispatch military advisers & secure maritime supply", "派遣军事顾问团并争夺海运枢纽",
         "army_experience = 25\nadd_timed_idea = { idea = DHGE_v550_african_proxy_ops days = 365 }",
         "Back diplomatic mediation through OAU & UNSC", "支持非统组织与安理会外交调停",
         "add_political_power = 75\nadd_stability = 0.03"),
        (9, "Southern Europe Democratization & EEC Enlargement",
         "Across Iberia and the Aegean, authoritarian regimes give way to parliamentary republics seeking integration into the European Common Market.",
         "南欧民主化与欧共体南扩",
         "伊比利亚半岛与爱琴海沿岸的旧政体相继向议会共和转型，欧洲共同市场迎来向地中海扩张的经济融合浪潮。",
         "Accelerate Mediterranean economic integration", "加速地中海共同市场与工业融合",
         "add_timed_idea = { idea = DHGE_v550_eec_enlargement days = 720 }\nadd_stability = 0.05",
         "Protect domestic heavy industry during transition", "在转型期重点保护本土重工业体系",
         "add_offsite_building = { type = industrial_complex level = 1 }\nadd_political_power = 50"),
        (10, "The 1978-1979 Sino-Vietnamese Border Conflict",
         "Long-simmering rivalries across Indochina boil over into fierce mountain and jungle fighting along the northern Vietnamese border.",
         "1978—1979年中越边境自卫冲突",
         "中南半岛长期积蓄的地缘矛盾全面激化，中越边境喀斯特山区爆发高烈度步炮协同山地攻防作战。",
         "Commit modernized artillery & mountain corps", "投入合成化炮兵与山地作战集团",
         "",
         "Seek swift limited objectives & border truce", "坚持有限威慑目标并迅速撤军停火",
         "add_political_power = 65\nadd_stability = 0.04"),
        (11, "The 1979 Iranian Revolution & Second Oil Shock",
         "Mass upheaval topples the Pahlavi monarchy in Tehran, halting Persian Gulf crude exports and sending global oil prices past record highs.",
         "1979年伊朗革命与第二次石油冲击",
         "德黑兰巴列维王朝在革命风暴中倒台，波斯湾原油出口骤停引发第二次全球石油危机，中东地缘天平彻底剧变。",
         "Pivot to energy autarky & Gulf rapid-deployment posture", "强推能源自主并组建波斯湾快反部队",
         "add_timed_idea = { idea = DHGE_v550_second_oil_shock_response days = 540 }\nadd_fuel = 30000",
         "Recalibrate Middle Eastern alliances & trade", "重塑中东外交盟友与能源贸易渠道",
         "add_political_power = 85\nadd_stability = 0.03"),
        (12, "1979 Intervention in Afghanistan & the End of Detente",
         "Airborne troops and armored columns cross the Amu Darya into Kabul, shattering 1970s detente and opening a grueling asymmetric mountain war.",
         "1979年阿富汗变局与缓和终结",
         "空降兵与装甲纵队越过阿姆河进入喀布尔，七十年代美苏缓和格局宣告终结，兴都库什群山陷入漫长的非对称游击泥潭。",
         "Escalate strategic deterrence & COIN operations", "全面升级战略威慑与反叛乱作战准备",
         "army_experience = 30\nadd_timed_idea = { idea = DHGE_v550_second_cold_war_surge days = 540 }\nDHGE_v290_escalate_defcon_effect = yes",
         "Keep diplomatic channels open to cap nuclear risk", "保留战略核谈判热线以防局势失控",
         "add_political_power = 70\nadd_stability = 0.04"),
        (13, "SALT II Strategic Arms Limitation Treaty",
         "Negotiators in Vienna finalize ceilings on MIRVed ICBMs, strategic bombers, and missile launchers even as hawkish critics warn of verification gaps.",
         "第二阶段限制战略武器条约（SALT II）",
         "维也纳谈判代表敲定分导多弹头洲际导弹、战略轰炸机与发射井上限方案，但强硬派仍对核查漏洞发出严厉警告。",
         "Ratify SALT II & reap defense-budget relief", "批准SALT II条约并释放民用财政空间",
         "add_timed_idea = { idea = DHGE_v550_salt2_treaty days = 720 }\nadd_stability = 0.05",
         "Suspend ratification & accelerate Gen 4 modernization", "搁置条约并加速四代尖端武器换装",
         "add_timed_idea = { idea = DHGE_v550_gen4_rearmament days = 540 }\nadd_war_support = 0.06"),
        (14, "True Nuclear Second-Strike & ABM Escalation",
         "Quiet deep-ocean SSBN patrols, hardened concrete silos, and phased-array ABM radars redefine mutual assured deterrence for the 1980s.",
         "二次核反击体系与反导盾牌博弈",
         "静音深海战略核潜艇巡航、抗核加固发射井与相控阵反导雷达共同重塑八十年代的核威慑平衡，战略稳定迈入全新维度。",
         "Fund continuous SSBN deterrent patrols & hardened silos", "优先投入核潜艇二次打击与加固井工程",
         "set_country_flag = DHGE_v550_second_strike_ready\nadd_timed_idea = { idea = DHGE_v550_second_strike_doctrine days = 720 }",
         "Invest in phased-array ABM orbital warning", "重金建设相控阵反导与天基预警网",
         "set_country_flag = DHGE_v550_abm_shield_ready\nadd_timed_idea = { idea = DHGE_v550_abm_defense_grid days = 720 }"),

        # Decolonization 2.0 Four-Theater Spotlights (.15 - .20)
        (15, "Congo Basin & Katanga Uranium Crisis",
         "Decolonization in Central Africa places Shinkolobwe's strategic mineral wealth and the vast Congo River basin at the center of superpower diplomacy.",
         "刚果盆地与加丹加铀矿危机",
         "中非去殖民化浪潮将辛科洛布韦战略矿产与广袤刚果河流域推向美苏欧多方角力的风暴中心。",
         "Back a unified federal Congo & resource partnership", "支持刚果联邦统一并缔结矿产合作",
         "add_political_power = 65\nadd_timed_idea = { idea = DHGE_v550_decol_partnership days = 540 }",
         "Secure strategic mineral extraction corridors directly", "优先确保战略矿脉运输走廊安全",
         "add_war_support = 0.04\narmy_experience = 20"),
        (16, "Maghreb Independence & Atlas Entente",
         "Morocco and Tunisia assert full Mediterranean sovereignty, reshaping shipping lanes and energy pipelines across the western Mediterranean.",
         "马格里布独立与阿特拉斯协约",
         "摩洛哥与突尼斯确立完整地中海主权，北非港口、磷矿与跨地中海航线迎来全新地缘格局。",
         "Negotiate a Mediterranean trade & cultural pact", "缔结跨地中海经贸与安全伙伴协定",
         "add_stability = 0.04\nadd_timed_idea = { idea = DHGE_v550_decol_partnership days = 540 }",
         "Fortify Gibraltar and southern Mediterranean bases", "重点巩固直布罗陀与南地中海海军支点",
         "navy_experience = 25\nadd_political_power = 40"),
        (17, "Hashemite Jordan & the Levant Crossroads",
         "Caught between Arab nationalism, superpower arms sales, and shifting Levant borders, Amman balances desert diplomacy with a disciplined modern army.",
         "哈希姆约旦与黎凡特十字路口",
         "身处阿拉伯民族主义浪潮、大国军售与黎凡特边界博弈之间，安曼凭借精锐陆军与务实外交寻求独立生存之道。",
         "Broker Levant stability & desert infrastructure aid", "推动黎凡特局势稳定与基建援助",
         "add_political_power = 60\nadd_stability = 0.04",
         "Expand desert mechanized defense readiness", "强化沙漠机械化边防机动力量",
         "army_experience = 20\nadd_war_support = 0.04"),
        (18, "Southern Rhodesia & the Zambezi Front",
         "Escalating guerrilla warfare across southern Africa challenges white minority rule in Salisbury and draws neighboring states into a regional diplomatic crisis.",
         "南罗得西亚与赞比西河前线",
         "南部非洲游击战与外交制裁交织升级，赞比西河沿岸陷入宪政谈判与边境武装冲突并行的复杂僵局。",
         "Support the Lancaster House constitutional transition", "支持兰开斯特宫宪政和解与平稳过渡",
         "add_stability = 0.05\nadd_political_power = 65",
         "Maintain armed deterrence along the Zambezi frontier", "维持赞比西河防线武装威慑态势",
         "army_experience = 25\nadd_war_support = 0.04"),
        (19, "Aden, Oman & the Red Sea Maritime Chokepoint",
         "Following the withdrawal east of Suez, Yemen, Oman, and the Horn of Africa become vital guardians of the Bab-el-Mandeb and Strait of Hormuz.",
         "亚丁、阿曼与红海战略咽喉",
         "苏伊士以东撤军之后，也门、阿曼与非洲之角瞬间跃升为捍卫曼德海峡与霍尔木兹油轮航道的核心支点。",
         "Establish Indian Ocean maritime patrol cooperation", "建立印度洋—红海联合护航巡逻机制",
         "navy_experience = 25\nadd_timed_idea = { idea = DHGE_v550_decol_partnership days = 365 }",
         "Invest in Red Sea coastal ports & radar stations", "援建红海沿岸港口与海上监控雷达",
         "add_fuel = 15000\nadd_political_power = 50"),
        (20, "Decolonization 2.0: The Post-Imperial Global Order",
         "Whether through federated commonwealths or full sovereign republics, the dissolution of nineteenth-century empires has redrawn the world map.",
         "去殖民化2.0：后帝国全球新秩序",
         "无论通过联邦化平稳过渡还是彻底的民族独立浪潮，十九世纪延续至今的殖民帝国体系已全面改写世界政治版图。",
         "Welcome the multipolar community of nations", "迎接后帝国时代的多极国际体系",
         "add_stability = 0.05\nadd_political_power = 80",
         "Anchor sovereign trade blocs around strategic resources", "围绕战略资源重塑主权经贸集团",
         "add_timed_idea = { idea = DHGE_v550_decol_partnership days = 540 }"),

        # Track 2/3/4/5 Late Cold War 1975-1980 Parity Events (.21 - .32)
        (21, "[Axis Cold War] 1975 Germania Technocratic Succession",
         "A new generation of industrial managers and military technocrats reshapes Berlin's continental order after three decades of European hegemony.",
         "【轴心冷战】1975日耳曼尼亚技术官僚换代",
         "欧陆霸权维系三十年后，新一代工业经理人与军工技术官僚步入柏林权力中枢，推动经济体制改革与对外战略微调。",
         "Authorize technocratic economic liberalization", "推行技术官僚工业松绑与效率改革",
         "add_timed_idea = { idea = DHGE_v550_ostpolitik_dividend days = 540 }\nadd_stability = 0.05",
         "Reassert military-industrial primacy across Europe", "强化欧陆军工复合体绝对主导地位",
         "add_timed_idea = { idea = DHGE_v550_gen4_rearmament days = 540 }\nadd_war_support = 0.05"),
        (22, "[Axis Cold War] 1978 Eurasian Pipeline & Pacific Oil Crisis",
         "Competing energy demands between Berlin's continental sphere and Tokyo's Pacific Co-Prosperity Sphere trigger sharp economic friction.",
         "【轴心冷战】1978欧亚输油管与太平洋能源危机",
         "柏林欧陆经济圈与东京太平洋共荣圈在石油与稀有金属配额上的激烈竞争，引发自战后以来最严峻的盟友经济摩擦。",
         "Negotiate a trans-Eurasian commodity clearing house", "建立跨欧亚大宗商品与能源清算机制",
         "add_fuel = 30000\nadd_political_power = 65",
         "Secure independent synthetic fuel & strategic reserves", "强推合成燃料与战略油库自主扩容",
         "add_timed_idea = { idea = DHGE_v550_energy_transition_push days = 540 }"),
        (23, "[Axis Cold War] 1979 Eastern Frontier Reform or Crackdown",
         "Economic stagnation and persistent partisan networks across the eastern protectorates force a decisive choice between devolution and iron rule.",
         "【轴心冷战】1979东欧属地改制或铁腕整肃",
         "东欧广袤属地的经济停滞与地下游击网络迫使中枢做出历史抉择：实行有限自治改制，还是发起新一轮军事清剿。",
         "Grant autonomous industrial charters to ease occupation cost", "授予有限自治工业特许以减轻驻军负担",
         "add_stability = 0.06\nadd_timed_idea = { idea = DHGE_v550_coin_hearts_minds days = 540 }",
         "Launch helicopter-mobile security sweeps", "投入直升机机降部队展开全面清剿",
         "army_experience = 30\nadd_timed_idea = { idea = DHGE_v550_coin_airmobile days = 540 }"),
        (24, "[Red Europe] 1975 Congress of Socialist Pluralism",
         "Western European socialist capitals debate Moscow over industrial self-management, parliamentary pluralism, and cybernetic planning.",
         "【红色欧洲】1975社会主义多元与规划大会",
         "西欧红色各国与莫斯科围绕工厂自治、议会民主与计算机计划经济展开大辩论，红色欧陆步入深刻制度演进期。",
         "Embrace cybernetic planning & confederated unity", "采纳控制论经济规划并维护欧陆团结",
         "add_timed_idea = { idea = DHGE_v550_helsinki_accords days = 540 }\nadd_stability = 0.05",
         "Enforce centralized vanguard planning discipline", "坚持高度集中统一的重工与国防规划",
         "add_timed_idea = { idea = DHGE_v550_gen4_rearmament days = 540 }\nadd_political_power = 60"),
        (25, "[Red Europe] 1978 OGAS Cybernetic Network Online",
         "Mainframe computing centers link steelworks, rail dispatchers, and power grids from Lisbon to Vladivostok in real-time economic coordination.",
         "【红色欧洲】1978全苏与欧陆控制论计算网上线",
         "大型电子计算机节点将里斯本至海参崴的钢厂、铁路调度与电网接入实时数据网络，工业物流效率跃升新台阶。",
         "Prioritize civilian consumer & electronics output", "向消费品与微电子产业倾斜算力资源",
         "add_timed_idea = { idea = DHGE_v550_eec_enlargement days = 540 }\nadd_stability = 0.05",
         "Dedicate mainframe networks to aerospace & defense R&D", "将大型机算力优先投入航天与国防科研",
         "add_timed_idea = { idea = DHGE_v550_second_strike_doctrine days = 540 }"),
        (26, "[Red Europe] 1979 North Atlantic Naval Standoff",
         "Nuclear carrier battle groups and Red Banner missile cruisers shadow each other across the GIUK Gap, testing crisis communication lines.",
         "【红色欧洲】1979北大西洋海空对峙",
         "大西洋两岸的核动力航母战斗群与红旗导弹巡洋舰在格陵兰—冰岛—英国缺口贴身较量，危机热线面临极限考验。",
         "Sign the Incidents at Sea Agreement", "签署《防止海上意外事件协定》管控危机",
         "navy_experience = 25\nadd_stability = 0.04\nDHGE_v290_deescalate_defcon_effect = yes",
         "Demonstrate blue-water supremacy across the Atlantic", "举行大规模跨大西洋实弹海空联合演习",
         "navy_experience = 40\nadd_war_support = 0.05"),
        (27, "[Broken Eagle] 1975 North American Continental Accord",
         "Decades after the Second American Civil War, North American industrial centers negotiate continental rail, trade, and energy protocols.",
         "【断翼之鹰】1975北美大陆重建与经贸协定",
         "第二次美国内战余波渐平数十年后，北美大陆各方围绕跨洲铁路、电网互联与工业贸易展开里程碑式务实谈判。",
         "Build an integrated North American customs grid", "建立北美大陆统一关税与能源互联网络",
         "add_timed_idea = { idea = DHGE_v550_eec_enlargement days = 540 }\nadd_stability = 0.05",
         "Guard sovereign industrial autonomy & border readiness", "严守主权工业壁垒与洲际边防戒备",
         "add_timed_idea = { idea = DHGE_v550_frontier_alert days = 540 }"),
        (28, "[Broken Eagle] 1978 Two-Ocean Trade Renaissance",
         "Rebuilt Pacific and Atlantic shipyards launch container fleets and jetliner routes linking a revitalized Americas back to global markets.",
         "【断翼之鹰】1978两洋贸易复兴",
         "太平洋与大西洋船厂大批下水现代化集装箱船队与喷气客机航线，经历裂变重生的美洲大陆重返全球经济核心。",
         "Champion open oceanic commerce & naval escorts", "倡导自由大洋贸易并扩编远洋护航舰队",
         "navy_experience = 25\nadd_offsite_building = { type = industrial_complex level = 1 }",
         "Reinvest export surplus into aerospace modernization", "将出口顺差全力投入第四代航空航天计划",
         "air_experience = 30\nadd_timed_idea = { idea = DHGE_v550_gen4_rearmament days = 540 }"),
        (29, "[Broken Eagle] 1979 Bicentennial Constitutional Convention",
         "With the Bicentennial era closing, statesmen across the Americas debate a permanent continental peace charter and non-aggression architecture.",
         "【断翼之鹰】1979北美两百周年制宪和平大会",
         "随着建国二百周年纪念期进入尾声，北美政治家齐聚一堂，就永久性大陆和平宪章与军控互信机制展开历史表决。",
         "Ratify the Continental Peace & Reconciliation Charter", "签署《北美大陆永久和平与和解宪章》",
         "add_stability = 0.08\nadd_political_power = 90",
         "Preserve armed neutrality & hemispheric deterrence", "保留武装中立地位与洲际战略威慑",
         "add_war_support = 0.06\narmy_experience = 25"),
        (30, "[Tripolar World] 1975 Three-Pole Strategic Equilibrium",
         "Three rival superpowers maneuver across Eurasia, the Pacific, and the Atlantic — where every bilateral thaw triggers fierce counter-diplomacy.",
         "【三极冷战】1975三大核极战略再平衡",
         "横跨欧亚、太平洋与大西洋的三极超级大国展开错综复杂的合纵连横，任何两极之间的缓和都立刻牵动第三极的神经。",
         "Play the pivot power to extract trade & tech concessions", "充当战略支点左右逢源换取技术红利",
         "add_timed_idea = { idea = DHGE_v550_triangular_detente days = 540 }\nadd_political_power = 75",
         "Harden independent tri-service military self-reliance", "强化绝对独立自主的三军核常兼备实力",
         "add_timed_idea = { idea = DHGE_v550_gen4_rearmament days = 540 }"),
        (31, "[Multipolar World] 1978 New Delhi Non-Aligned Economic Summit",
         "Rising powers across Asia, Africa, and Latin America convene in New Delhi to demand fairer commodity terms and sovereign development credit.",
         "【多极世界】1978新德里不结盟经济峰会",
         "亚非拉新兴大国齐聚新德里，共同呼吁建立公平的大宗商品贸易定价权与不受冷战集团胁迫的自主开发融资体系。",
         "Co-sponsor the Global South industrial credit fund", "联合发起全球南方工业互助与贸易基金",
         "add_timed_idea = { idea = DHGE_v550_decol_partnership days = 540 }\nadd_stability = 0.04",
         "Focus on bilateral resource-for-machinery accords", "重点推进双边资源换工业设备协议",
         "add_political_power = 70\nadd_fuel = 15000"),
        (32, "[Multipolar World] 1979 Eurasian Nuclear Parity Accord",
         "Facing four or more nuclear-armed poles, diplomats craft a multilateral no-first-use and crisis-hotline protocol to keep the 1980s cold.",
         "【多极世界】1979欧亚多极核均势协定",
         "面对多极核威慑时代的空前复杂性，各国裁军代表起草多边危机热线与核查协议，力图将八十年代稳定在冷和平轨道内。",
         "Join the Multilateral Nuclear Hotlines Accord", "加入多边核危机热线与战略稳定协定",
         "add_timed_idea = { idea = DHGE_v550_salt2_treaty days = 720 }\nDHGE_v290_deescalate_defcon_effect = yes",
         "Retain full launch-on-warning retaliatory freedom", "保留完全自主的预警即发射核反击权",
         "set_country_flag = DHGE_v550_second_strike_ready\nadd_war_support = 0.05"),

        # COIN 2.0 & Second-Strike Outcome Events (.33 - .36)
        (33, "COIN 2.0: Civic Action Wins Local Compliance",
         "Electrification, rural clinics, and disciplined local policing erode insurgent recruitment networks across contested provinces.",
         "反叛乱2.0：民生清乡赢得地方合作",
         "随着乡村通电、医疗站建设与纪律严明的地方警政推进，争议省份的叛乱补给与征募网络显著瓦解。",
         "Institutionalize the civic reconstruction program", "将清乡民生建制化并巩固长期顺从度",
         "add_timed_idea = { idea = DHGE_v550_coin_hearts_minds days = 365 }\nadd_stability = 0.03",
         "Reallocate security savings to regular forces", "将省下的治安经费转投正规机动部队",
         "army_experience = 20\nadd_political_power = 35"),
        (34, "COIN 2.0: Air-Mobile Sweep Neutralizes Sanctuary",
         "Helicopter gunships and airborne rangers strike deep into mountainous insurgent supply dumps, disrupting guerrilla logistics for months.",
         "反叛乱2.0：直升机机降端掉游击巢穴",
         "武装直升机与空中突击步兵直插高山密林叛乱物资枢纽，沉重打击了非对称游击武装的补给线与士气。",
         "Codify vertical-envelopment COIN manuals", "将立体垂直包围战术编入陆军条令",
         "army_experience = 25\nadd_timed_idea = { idea = DHGE_v550_coin_airmobile days = 365 }",
         "Follow up with amnesty offers to wavering cadres", "乘胜发布特赦令分化瓦解外围武装",
         "add_political_power = 25\nadd_stability = 0.02"),
        (35, "Second-Strike Deterrence Verified at Sea",
         "Ballistic missile submarines complete a 70-day undetected Arctic and Pacific patrol, proving an invulnerable retaliatory second strike.",
         "深海二次核反击巡航验收成功",
         "战略弹道导弹核潜艇圆满完成七十昼夜零暴露北冰洋与深海巡航，证实我国已拥有坚不可摧的二次核报复威慑力。",
         "Maintain continuous at-sea SSBN patrol rotation", "确立战略核潜艇全年不间断战备值班",
         "set_country_flag = DHGE_v550_second_strike_ready\nadd_timed_idea = { idea = DHGE_v550_second_strike_doctrine days = 720 }\nnavy_experience = 25",
         "Pair SSBN patrols with arms-control leverage", "借二次核反击底牌在核裁军谈判中掌握主动",
         "set_country_flag = DHGE_v550_second_strike_ready\nadd_political_power = 50"),
        (36, "Phased-Array ABM Interception Trial Succeeds",
         "High-altitude interceptor missiles guided by over-the-horizon phased-array radar destroy a dummy re-entry vehicle over the test range.",
         "相控阵反导拦截试验圆满成功",
         "在超视距相控阵雷达精准引导下，高空反导拦截弹在试验场上空成功摧毁模拟再入弹头，战略防空迈入新纪元。",
         "Deploy capital-defense ABM radar rings", "在首都与核心工业圈部署反导雷达防御环",
         "set_country_flag = DHGE_v550_abm_shield_ready\nadd_timed_idea = { idea = DHGE_v550_abm_defense_grid days = 720 }\nair_experience = 25",
         "Share early-warning doctrine with allied commands", "向盟国防空司令部推广早期预警协同规程",
         "set_country_flag = DHGE_v550_abm_shield_ready\nadd_political_power = 55"),
    ]
    lines = [
        "# Darkest Hour: Shattered Dawn (v5.5.0) — Act III (1975-1980), Decolonization 2.0, COIN 2.0, Second-Strike & Five-Track Alignment (36 Events)",
        "add_namespace = DHGE_v550_act3",
        "",
    ]
    pictures = theme_pictures("act3_1969_1980", [f"DHGE_v550_act3.{s[0]}" for s in specs])
    unknown_hooks = sorted(set(HOOKS) - {s[0] for s in specs})
    if unknown_hooks:
        raise KeyError(f"HOOKS name events the generator does not write: {unknown_hooks}")

    def indented(block: str, depth: int) -> list[str]:
        return ["\t" * depth + ln for ln in block.splitlines()]

    for num, en_t, en_d, cn_t, cn_d, oa_en, oa_cn, eff_a, ob_en, ob_cn, eff_b in specs:
        hook = HOOKS.get(num, {})
        eid = f"DHGE_v550_act3.{num}"
        loc_en[f"{eid}.t"] = en_t
        loc_en[f"{eid}.d"] = en_d
        loc_en[f"{eid}.a"] = oa_en
        loc_en[f"{eid}.b"] = ob_en
        loc_cn[f"{eid}.t"] = cn_t
        loc_cn[f"{eid}.d"] = cn_d
        loc_cn[f"{eid}.a"] = oa_cn
        loc_cn[f"{eid}.b"] = ob_cn
        lines.extend([
            "country_event = {",
            f"\tid = {eid}",
            f"\ttitle = {eid}.t",
            f"\tdesc = {eid}.d",
            f"\tpicture = {pictures[eid]}",
            "\tis_triggered_only = yes",
        ])
        if "immediate" in hook:
            lines.append("\timmediate = {")
            lines.extend(indented(hook["immediate"], 2))
            lines.append("\t}")
        lines.extend(["\toption = {", f"\t\tname = {eid}.a"])
        if "ai_a" in hook:
            lines.extend(["\t\tai_chance = {", "\t\t\tfactor = 65", *indented(hook["ai_a"], 3), "\t\t}"])
        else:
            lines.append("\t\tai_chance = { factor = 65 }")
        lines.extend(indented(eff_a, 2))
        lines.extend(indented(hook.get("a", ""), 2))
        lines.extend([
            "\t}",
            "\toption = {",
            f"\t\tname = {eid}.b",
            "\t\tai_chance = { factor = 35 }",
        ])
        lines.extend(indented(eff_b, 2))
        lines.extend(indented(hook.get("b", ""), 2))
        lines.append("\t}")
        for opt in hook.get("extra_options", []):
            lines.extend(indented(opt, 1))
        lines.extend(["}", ""])
    return "\n".join(lines)


def build_ideas(loc_en: dict[str, str], loc_cn: dict[str, str]) -> str:
    specs = [
        ("DHGE_v550_frontier_alert", "Eurasian Frontier High Alert", "欧亚边疆高度战备",
         "army_core_defence_factor = 0.08 max_dig_in = 4 supply_consumption_factor = -0.05"),
        ("DHGE_v550_triangular_detente", "Triangular Diplomatic Opening", "大三角外交破冰红利",
         "trade_opinion_factor = 0.25 political_power_gain = 0.10 research_speed_factor = 0.04"),
        ("DHGE_v550_ostpolitik_dividend", "Ostpolitik Economic Dividend", "东方政策经贸红利",
         "production_speed_industrial_complex_factor = 0.08 consumer_goods_factor = -0.04 stability_factor = 0.04"),
        ("DHGE_v550_energy_transition_push", "Nuclear & Synthetic Energy Push", "核电与合成能源攻坚",
         "fuel_gain_factor = 0.20 production_speed_synthetic_refinery_factor = 0.15 production_speed_nuclear_reactor_factor = 0.15"),
        ("DHGE_v550_helsinki_accords", "Helsinki Final Act Framework", "赫尔辛基缓和互信机制",
         "stability_factor = 0.06 trade_opinion_factor = 0.20 consumer_goods_factor = -0.03"),
        ("DHGE_v550_carnation_renewal", "Carnation Democratic Renewal", "康乃馨民主新生",
         "stability_factor = 0.08 production_speed_buildings_factor = 0.10 political_power_gain = 0.10"),
        ("DHGE_v550_african_proxy_ops", "Overseas Advisory Missions", "海外战略军事顾问团",
         "send_volunteer_size = 2 experience_gain_army_factor = 0.12"),
        ("DHGE_v550_eec_enlargement", "Continental Common Market", "大陆共同市场融合",
         "industrial_capacity_factory = 0.08 production_speed_industrial_complex_factor = 0.08 trade_opinion_factor = 0.20"),
        ("DHGE_v550_mountain_combat_lessons", "Modern Mountain Combined Arms", "现代山地合成作战经验",
         "army_artillery_attack_factor = 0.08 terrain_penalty_reduction = 0.10"),
        ("DHGE_v550_second_oil_shock_response", "Strategic Petroleum Autarky", "战略能源自主体系",
         "fuel_gain_factor = 0.25 max_fuel_factor = 0.20 army_fuel_consumption_factor = -0.10"),
        ("DHGE_v550_second_cold_war_surge", "Second Cold War Readiness", "新冷战全面战备",
         "production_speed_arms_factory_factor = 0.10 war_support_factor = 0.06 command_power_gain_mult = 0.12"),
        ("DHGE_v550_salt2_treaty", "SALT II Arms Control Dividend", "SALT II战略限武红利",
         "consumer_goods_factor = -0.05 stability_factor = 0.05 political_power_gain = 0.08"),
        ("DHGE_v550_gen4_rearmament", "Generation 4 Force Modernization", "第四代尖端军备换装",
         "research_speed_factor = 0.06 industrial_capacity_factory = 0.06 experience_gain_air_factor = 0.10"),
        ("DHGE_v550_second_strike_doctrine", "Assured Second-Strike Deterrence", "可靠二次核反击威慑",
         "war_support_factor = 0.08 nuclear_production_factor = 0.15 navy_submarine_detection_factor = 0.10"),
        ("DHGE_v550_abm_defense_grid", "Phased-Array ABM Early Warning", "相控阵反导早期预警网",
         "static_anti_air_hit_chance_factor = 0.20 industry_air_damage_factor = -0.15 air_defence_factor = 0.08"),
        ("DHGE_v550_decol_partnership", "Post-Colonial Resource Partnership", "后殖民能源与经贸伙伴网",
         "trade_opinion_factor = 0.25 local_resources_factor = 0.08 political_power_gain = 0.06"),
        ("DHGE_v550_coin_hearts_minds", "COIN 2.0: Civic Action Program", "反叛乱2.0：清乡民生计划",
         "compliance_growth = 0.20 resistance_growth = -0.20 required_garrison_factor = -0.15"),
        ("DHGE_v550_coin_airmobile", "COIN 2.0: Air-Mobile Counter-Insurgency", "反叛乱2.0：直升机立体反游击",
         "resistance_damage_to_garrison = -0.25 resistance_decay = 0.20 recon_factor = 0.15"),
    ]
    lines = ["# Darkest Hour: Shattered Dawn (v5.5.0) — Act III, Decolonization 2.0, COIN 2.0 & Second-Strike Ideas", "ideas = {", "\tcountry = {"]
    for iid, en_t, cn_t, mods in specs:
        loc_en[iid] = en_t
        loc_cn[iid] = cn_t
        lines.append(f"\t\t{iid} = {{")
        lines.append("\t\t\tpicture = generic_morale_bonus")
        lines.append(f"\t\t\tmodifier = {{ {mods} }}")
        lines.append("\t\t}")
    lines.extend(["\t}", "}"])
    return "\n".join(lines) + "\n"


def build_decisions(loc_en: dict[str, str], loc_cn: dict[str, str]) -> tuple[str, str]:
    cats = """# Darkest Hour: Shattered Dawn (v5.5.0) — COIN 2.0, Nuclear Second-Strike & Decolonization 2.0 Categories
DHGE_v550_coin2_cat = {
	icon = GFX_decision_category_military_operation
	priority = 68
	allowed = { always = yes }
	visible = {
		has_start_date < 1949.12.31
		NOT = { has_country_flag = DH_Country_Optimised }
		OR = {
			is_ai = no
			is_major = yes
		}
		DHGE_cw_year_1950 = yes
		any_controlled_state = { NOT = { is_core_of = ROOT } }
	}
}

DHGE_v550_second_strike_cat = {
	icon = GFX_decision_category_generic_crisis
	priority = 72
	allowed = { always = yes }
	visible = {
		has_start_date < 1949.12.31
		NOT = { has_country_flag = DH_Country_Optimised }
		OR = {
			is_ai = no
			is_major = yes
		}
		DHGE_cw_year_1964 = yes
		OR = {
			num_of_nukes > 0
			has_tech = DHGE_ICBM_1956
			has_tech = DHGE_SSBN_Ballistic_Sub_1964
		}
	}
}

DHGE_v550_decol2_cat = {
	icon = GFX_decision_category_generic_political_actions
	priority = 64
	allowed = {
		OR = {
			original_tag = ENG
			original_tag = FRA
			original_tag = POR
			original_tag = BEL
			original_tag = HOL
			original_tag = SPA
			original_tag = ITA
		}
	}
	visible = {
		has_start_date < 1949.12.31
		NOT = { has_country_flag = DH_Country_Optimised }
		NOT = { has_game_rule = { rule = DHGE_rule_decol_mode option = OFF } }
		DHGE_cw_year_1955 = yes
	}
}
"""
    decs = """# Darkest Hour: Shattered Dawn (v5.5.0) — COIN 2.0, True Nuclear Second-Strike & Decolonization 2.0 Decisions
DHGE_v550_coin2_cat = {
	DHGE_v550_coin_civic_action_dec = {
		icon = generic_political_discourse
		cost = 35
		days_re_enable = 365
		visible = { any_controlled_state = { NOT = { is_core_of = ROOT } } }
		complete_effect = {
			country_event = { id = DHGE_v550_act3.33 days = 2 }
			every_controlled_state = {
				limit = { NOT = { is_core_of = ROOT } has_active_resistance = yes }
				add_compliance = 8
				add_resistance = -6
			}
		}
		ai_will_do = { base = 5 modifier = { factor = 0 has_political_power < 120 } }
	}
	DHGE_v550_coin_airmobile_sweep_dec = {
		icon = generic_operation
		cost = 25
		custom_cost_trigger = { command_power > 24 }
		custom_cost_text = DHGE_v550_cost_cp_25
		days_re_enable = 365
		visible = { any_controlled_state = { NOT = { is_core_of = ROOT } } }
		complete_effect = {
			hidden_effect = { add_command_power = -25 }
			country_event = { id = DHGE_v550_act3.34 days = 2 }
			every_controlled_state = {
				limit = { NOT = { is_core_of = ROOT } has_active_resistance = yes }
				add_resistance = -14
			}
		}
		ai_will_do = { base = 4 modifier = { factor = 0 command_power < 40 } }
	}
	DHGE_v550_coin_border_sanctuary_dec = {
		icon = generic_operation
		cost = 40
		days_re_enable = 540
		visible = { any_controlled_state = { NOT = { is_core_of = ROOT } } }
		complete_effect = {
			add_timed_idea = { idea = DHGE_v550_coin_airmobile days = 240 }
			army_experience = 15
		}
		ai_will_do = { base = 2 modifier = { factor = 0 has_war = no } }
	}
}

DHGE_v550_second_strike_cat = {
	DHGE_v550_ssbn_deterrent_patrol_dec = {
		icon = generic_naval
		cost = 50
		fire_only_once = yes
		visible = { NOT = { has_country_flag = DHGE_v550_second_strike_ready } }
		available = {
			OR = {
				has_tech = DHGE_SSBN_Ballistic_Sub_1964
				has_tech = DHGE_Gen2_SSN_SSBN_1968
				has_navy_size = { type = submarine size > 19 }
			}
		}
		complete_effect = {
			country_event = { id = DHGE_v550_act3.35 days = 2 }
			DHGE_v550_compute_second_strike_effect = yes
		}
		ai_will_do = { base = 12 }
	}
	DHGE_v550_hardened_silo_network_dec = {
		icon = generic_construction
		cost = 45
		fire_only_once = yes
		visible = { NOT = { has_country_flag = DHGE_v550_silos_hardened } }
		complete_effect = {
			set_country_flag = DHGE_v550_silos_hardened
			capital_scope = { add_building_construction = { type = anti_air_building level = 2 instant_build = yes } }
			add_timed_idea = { idea = DHGE_v550_second_strike_doctrine days = 540 }
			DHGE_v550_compute_second_strike_effect = yes
		}
		ai_will_do = { base = 10 }
	}
	DHGE_v550_abm_phased_array_dec = {
		icon = generic_air
		cost = 55
		fire_only_once = yes
		visible = { NOT = { has_country_flag = DHGE_v550_abm_shield_ready } }
		complete_effect = {
			country_event = { id = DHGE_v550_act3.36 days = 2 }
			DHGE_v550_compute_second_strike_effect = yes
		}
		ai_will_do = { base = 10 }
	}
	DHGE_v550_salt2_verification_dec = {
		icon = generic_political_discourse
		cost = 40
		days_re_enable = 720
		visible = { DHGE_cw_year_1975 = yes }
		complete_effect = {
			add_timed_idea = { idea = DHGE_v550_salt2_treaty days = 365 }
			DHGE_v290_deescalate_defcon_effect = yes
		}
		ai_will_do = { base = 6 modifier = { factor = 0 check_variable = { global.DHGE_defcon_level > 3 } } }
	}
}

DHGE_v550_decol2_cat = {
	DHGE_v550_decol_federated_charter_dec = {
		icon = generic_political_discourse
		cost = 45
		fire_only_once = yes
		visible = {
			NOT = { has_country_flag = DHGE_v550_decol_charter_done }
			NOT = { has_game_rule = { rule = DHGE_rule_decol_mode option = FULL_HISTORICAL } }
		}
		complete_effect = {
			set_country_flag = DHGE_v550_decol_charter_done
			add_timed_idea = { idea = DHGE_v550_decol_partnership days = 720 }
			add_stability = 0.06
			every_owned_state = {
				limit = { NOT = { is_core_of = ROOT } has_active_resistance = yes }
				add_compliance = 15
			}
		}
		ai_will_do = { base = 10 }
	}
	DHGE_v550_decol_full_sovereignty_dec = {
		icon = generic_political_discourse
		cost = 35
		fire_only_once = yes
		visible = {
			NOT = { has_country_flag = DHGE_v550_decol_charter_done }
			has_game_rule = { rule = DHGE_rule_decol_mode option = FULL_HISTORICAL }
		}
		complete_effect = {
			set_country_flag = DHGE_v550_decol_charter_done
			add_timed_idea = { idea = DHGE_v550_decol_partnership days = 720 }
			add_political_power = 35
			add_stability = 0.08
		}
		ai_will_do = { base = 10 }
	}
}
"""
    loc_en.update({
        "DHGE_v550_coin2_cat": "Asymmetric Counter-Insurgency",
        "DHGE_v550_cost_cp_25": "25 Command Power",
        "DHGE_v550_cost_cp_25_blocked": "25 Command Power",
        "DHGE_v550_coin2_cat_desc": "Coordinate civic reconstruction, air-mobile sweeps, and border interdiction across occupied or contested non-core territories.",
        "DHGE_v550_coin_civic_action_dec": "Hearts & Minds Civic Action",
        "DHGE_v550_coin_civic_action_dec_desc": "Fund local clinics, electrification, and civil police to boost compliance and dry up insurgent support.",
        "DHGE_v550_coin_airmobile_sweep_dec": "Air-Mobile Helicopter Sweep",
        "DHGE_v550_coin_airmobile_sweep_dec_desc": "Launch vertical-envelopment helicopter raids against mountain and jungle insurgent sanctuaries.",
        "DHGE_v550_coin_border_sanctuary_dec": "Cross-Border Logistics Interdiction",
        "DHGE_v550_coin_border_sanctuary_dec_desc": "Tighten frontier reconnaissance and supply-trail interdiction against external guerrilla sanctuaries.",
        "DHGE_v550_second_strike_cat": "Nuclear Second-Strike & Arms Control",
        "DHGE_v550_second_strike_cat_desc": "Build an invulnerable retaliatory nuclear triad through SSBN deterrent patrols, hardened silos, phased-array ABM warning, and SALT II verification.",
        "DHGE_v550_ssbn_deterrent_patrol_dec": "Continuous SSBN Deterrent Patrols",
        "DHGE_v550_ssbn_deterrent_patrol_dec_desc": "Deploy ballistic missile submarines on rotating deep-ocean patrols to guarantee second-strike survivability.",
        "DHGE_v550_hardened_silo_network_dec": "Harden ICBM Silo & Command Bunkers",
        "DHGE_v550_hardened_silo_network_dec_desc": "Reinforce strategic missile silos and hardened command posts against surprise counterforce strikes.",
        "DHGE_v550_abm_phased_array_dec": "Deploy Phased-Array ABM Shield",
        "DHGE_v550_abm_phased_array_dec_desc": "Construct over-the-horizon radar rings and high-altitude interceptor batteries around the national heartland.",
        "DHGE_v550_salt2_verification_dec": "SALT II Satellite Verification Summit",
        "DHGE_v550_salt2_verification_dec_desc": "Exchange strategic telemetry caps to lower DEFCON tension and ease military-budget strain.",
        "DHGE_v550_decol2_cat": "Decolonization: Post-Imperial Transition",
        "DHGE_v550_decol2_cat_desc": "Guide overseas territories into either a federated partnership or full sovereign independence.",
        "DHGE_v550_decol_federated_charter_dec": "Proclaim Federated Commonwealth Charter",
        "DHGE_v550_decol_federated_charter_dec_desc": "Grant autonomous federation status across overseas provinces while preserving unified economic and defense ties.",
        "DHGE_v550_decol_full_sovereignty_dec": "Negotiate Sovereign Independence Accords",
        "DHGE_v550_decol_full_sovereignty_dec_desc": "Conclude orderly decolonization treaties securing long-term diplomatic and resource cooperation.",
    })
    loc_cn.update({
        "DHGE_v550_coin2_cat": "反叛乱：非对称治安与清乡",
        "DHGE_v550_cost_cp_25": "25 指挥点数",
        "DHGE_v550_cost_cp_25_blocked": "25 指挥点数",
        "DHGE_v550_coin2_cat_desc": "在占领区与非核心争议领土统筹推进民生清乡、武装直升机立体清剿与跨境游击补给线切断。",
        "DHGE_v550_coin_civic_action_dec": "推行清乡民生与乡村建设",
        "DHGE_v550_coin_civic_action_dec_desc": "投资地方医疗、通电与民政治理，显著提升顺从度并从根本上瓦解叛乱社会土壤。",
        "DHGE_v550_coin_airmobile_sweep_dec": "武装直升机立体机降清剿",
        "DHGE_v550_coin_airmobile_sweep_dec_desc": "动用直升机机降与空中突击部队直插山区密林巢穴，大幅压低各地抵抗强度。",
        "DHGE_v550_coin_border_sanctuary_dec": "切断跨境游击庇护与补给线",
        "DHGE_v550_coin_border_sanctuary_dec_desc": "强化边境侦察与游击走廊封锁，阻断外部势力向占领区渗透武器与物资。",
        "DHGE_v550_second_strike_cat": "二次核反击体系与战略军控",
        "DHGE_v550_second_strike_cat_desc": "依托战略核潜艇战备巡航、抗核加固导弹井、相控阵反导盾牌与SALT II核查，构筑可靠二次核威慑。",
        "DHGE_v550_ssbn_deterrent_patrol_dec": "启动战略核潜艇深海常备巡航",
        "DHGE_v550_ssbn_deterrent_patrol_dec_desc": "派遣弹道导弹核潜艇执行不间断深海静音巡逻，确保遭受首轮打击后仍具备毁灭性反击能力。",
        "DHGE_v550_hardened_silo_network_dec": "加固洲际导弹发射井与地下指挥所",
        "DHGE_v550_hardened_silo_network_dec_desc": "全面加固战略发射井与地下核指挥中枢，强化生存能力与核心空防密度。",
        "DHGE_v550_abm_phased_array_dec": "部署相控阵反导预警与拦截网",
        "DHGE_v550_abm_phased_array_dec_desc": "围绕首都与核心工业带兴建超视距相控阵雷达与高空反导拦截阵地。",
        "DHGE_v550_salt2_verification_dec": "召开 SALT II 卫星核查峰会",
        "DHGE_v550_salt2_verification_dec_desc": "推动多边战略弹头上限与侦察卫星互信核查，降低 DEFCON 警戒等级并缓解军费压力。",
        "DHGE_v550_decol2_cat": "去殖民化：后帝国平稳转型",
        "DHGE_v550_decol2_cat_desc": "依据开局去殖民化模式，引导海外领地平稳过渡至联邦伙伴体系或完全主权独立。",
        "DHGE_v550_decol_federated_charter_dec": "颁布后帝国联邦共同体宪章",
        "DHGE_v550_decol_federated_charter_dec_desc": "授予海外行省高度自治的联邦地位，兼顾稳定、顺从度与跨洋能源贸易合作。",
        "DHGE_v550_decol_full_sovereignty_dec": "签署全面主权独立移交协定",
        "DHGE_v550_decol_full_sovereignty_dec_desc": "以和平谈判方式完成海外殖民地主权移交，换取长期外交友好与战略矿产合作。",
    })
    return cats, decs


def build_effects_and_on_actions() -> tuple[str, str]:
    eff = """# Darkest Hour: Shattered Dawn (v5.5.0) — Act III (1975-1980), Decolonization 2.0 & Second-Strike Scripted Effects
DHGE_v550_compute_second_strike_effect = {
	set_temp_variable = { DHGE_t_ss = 0 }
	if = { limit = { has_country_flag = DHGE_v550_second_strike_ready } add_to_temp_variable = { DHGE_t_ss = 45 } }
	if = { limit = { has_country_flag = DHGE_v550_silos_hardened } add_to_temp_variable = { DHGE_t_ss = 30 } }
	if = { limit = { has_country_flag = DHGE_v550_abm_shield_ready } add_to_temp_variable = { DHGE_t_ss = 25 } }
	set_variable = { DHGE_v550_second_strike_score = DHGE_t_ss }
}

DHGE_v550_monthly_act3_pulse_effect = {
	# 1969 Zhenbao Island Flashpoint (fallback: the real-date DHGE_v610_cw.5 chain tells this story when it runs)
	if = {
		limit = {
			DHGE_cw_year_1969 = yes
			NOT = { has_global_flag = DHGE_v550_e1_fired }
			NOT = { has_global_flag = DHGE_v630_1950_bookmark_active }
			NOT = { has_global_flag = DHGE_v610_zhenbao_1969_started }
			# real-date games wait until the v6.1.0 chain (from 1969.2.15) has had its chance
			OR = { has_global_flag = DHGE_act2_jumpstart date > 1969.4.1 }
			country_exists = SOV
			country_exists = PRC
		}
		set_global_flag = DHGE_v550_e1_fired
		# claim the beat so the v6.1.0 chain does not repeat it when the real date reaches 1969
		set_global_flag = DHGE_v610_zhenbao_1969_started
		PRC = { country_event = { id = DHGE_v550_act3.1 days = 5 } }
		SOV = { country_event = { id = DHGE_v550_act3.1 days = 5 } }
	}
	# 1971 Ping-Pong & UNSC Realignment
	if = {
		limit = {
			DHGE_cw_year_1971 = yes
			NOT = { has_global_flag = DHGE_v550_e2_fired }
			NOT = { has_global_flag = DHGE_v630_1950_bookmark_active }
			country_exists = USA
			OR = { country_exists = PRC country_exists = CHI }
		}
		set_global_flag = DHGE_v550_e2_fired
		USA = { country_event = { id = DHGE_v550_act3.2 days = 7 } }
		if = { limit = { country_exists = PRC } PRC = { country_event = { id = DHGE_v550_act3.2 days = 7 } } }
	}
	# 1971 Ostpolitik
	if = {
		limit = {
			DHGE_cw_year_1971 = yes
			NOT = { has_global_flag = DHGE_v550_e3_fired }
			OR = { country_exists = WGR country_exists = GER }
			country_exists = SOV
		}
		set_global_flag = DHGE_v550_e3_fired
		if = { limit = { country_exists = WGR } WGR = { country_event = { id = DHGE_v550_act3.3 days = 9 } } }
		else_if = { limit = { country_exists = GER } GER = { country_event = { id = DHGE_v550_act3.3 days = 9 } } }
	}
	# 1973 Middle East War & Oil Shock
	if = {
		limit = {
			DHGE_cw_year_1973 = yes
			NOT = { has_global_flag = DHGE_v550_e4_fired }
		}
		set_global_flag = DHGE_v550_e4_fired
		every_country = {
			limit = { OR = { is_ai = no tag = USA tag = SOV tag = GER tag = ENG tag = JAP tag = EGY tag = ISR } }
			country_event = { id = DHGE_v550_act3.4 days = 6 }
		}
	}
	# 1975 Fall of Saigon & Carnation Revolution & Helsinki Final Act
	if = {
		limit = {
			DHGE_cw_year_1975 = yes
			NOT = { has_global_flag = DHGE_v550_e5_fired }
		}
		set_global_flag = DHGE_v550_e5_fired
		# Fall of Saigon needs the real US Vietnam war; the 1950 Axis-victory world has none
		if = { limit = { country_exists = USA NOT = { has_global_flag = DHGE_v630_1950_bookmark_active } } USA = { country_event = { id = DHGE_v550_act3.5 days = 4 } } }
		if = { limit = { country_exists = VIN NOT = { has_global_flag = DHGE_v630_1950_bookmark_active } } VIN = { country_event = { id = DHGE_v550_act3.5 days = 4 } } }
		if = { limit = { country_exists = POR } POR = { country_event = { id = DHGE_v550_act3.7 days = 10 } } }
		every_country = {
			limit = { OR = { is_ai = no tag = USA tag = SOV tag = GER tag = WGR tag = ENG tag = FRA } }
			country_event = { id = DHGE_v550_act3.6 days = 16 }
		}
	}
	# 1976 Angola/Mozambique & Southern Europe Democratization & Decolonization 2.0 Spotlights
	if = {
		limit = {
			DHGE_cw_year_1976 = yes
			NOT = { has_global_flag = DHGE_v550_e8_fired }
		}
		set_global_flag = DHGE_v550_e8_fired
		if = { limit = { country_exists = USA } USA = { country_event = { id = DHGE_v550_act3.8 days = 5 } } }
		if = { limit = { country_exists = SOV } SOV = { country_event = { id = DHGE_v550_act3.8 days = 5 } } }
		every_country = {
			limit = { OR = { tag = SPA tag = GRE tag = POR tag = WGR tag = FRA } }
			country_event = { id = DHGE_v550_act3.9 days = 12 }
		}
		if = {
			limit = { NOT = { has_game_rule = { rule = DHGE_rule_decol_mode option = OFF } } }
			if = { limit = { country_exists = COG } COG = { country_event = { id = DHGE_v550_act3.15 days = 8 } } }
			if = { limit = { country_exists = MOR } MOR = { country_event = { id = DHGE_v550_act3.16 days = 9 } } }
			if = { limit = { country_exists = JOR } JOR = { country_event = { id = DHGE_v550_act3.17 days = 10 } } }
			if = { limit = { country_exists = RHD } RHD = { country_event = { id = DHGE_v550_act3.18 days = 11 } } }
			if = { limit = { country_exists = OMA } OMA = { country_event = { id = DHGE_v550_act3.19 days = 12 } } }
			every_country = {
				limit = { is_ai = no }
				country_event = { id = DHGE_v550_act3.20 days = 18 }
			}
		}
	}
	# 1978 Sino-Vietnamese Border Conflict & Track 2/3/4/5 Mid-Act-III Milestones
	if = {
		limit = {
			DHGE_cw_year_1978 = yes
			NOT = { has_global_flag = DHGE_v550_e10_fired }
		}
		set_global_flag = DHGE_v550_e10_fired
		if = { limit = { country_exists = PRC NOT = { has_global_flag = DHGE_v630_1950_bookmark_active } } PRC = { country_event = { id = DHGE_v550_act3.10 days = 6 } } }
		if = { limit = { country_exists = VIN NOT = { has_global_flag = DHGE_v630_1950_bookmark_active } } VIN = { country_event = { id = DHGE_v550_act3.10 days = 6 } } }
		# Track 2/3/4/5 aligned pulses based on active Cold War track
		if = {
			limit = { check_variable = { global.DHGE_cw_track_id = 2 } }
			if = { limit = { country_exists = GER } GER = { country_event = { id = DHGE_v550_act3.21 days = 8 } } }
			if = { limit = { country_exists = JAP } JAP = { country_event = { id = DHGE_v550_act3.22 days = 14 } } }
		}
		else_if = {
			limit = { check_variable = { global.DHGE_cw_track_id = 3 } }
			if = { limit = { country_exists = SOV } SOV = { country_event = { id = DHGE_v550_act3.24 days = 8 } country_event = { id = DHGE_v550_act3.25 days = 18 } } }
		}
		else_if = {
			limit = { check_variable = { global.DHGE_cw_track_id = 4 } }
			every_country = {
				limit = { OR = { tag = USA tag = CSA tag = TEX tag = PSA } }
				country_event = { id = DHGE_v550_act3.27 days = 8 }
				country_event = { id = DHGE_v550_act3.28 days = 18 }
			}
		}
		else_if = {
			limit = { check_variable = { global.DHGE_cw_track_id = 5 } }
			every_country = {
				limit = { OR = { is_ai = no tag = USA tag = SOV tag = PRC tag = RAJ } }
				country_event = { id = DHGE_v550_act3.30 days = 8 }
				country_event = { id = DHGE_v550_act3.31 days = 18 }
			}
		}
	}
	# 1979 Iranian Revolution, Afghanistan, SALT II, Second-Strike & Track 2-5 1979 Climax
	if = {
		limit = {
			DHGE_cw_year_1979 = yes
			NOT = { has_global_flag = DHGE_v550_e11_fired }
		}
		set_global_flag = DHGE_v550_e11_fired
		every_country = {
			limit = { OR = { is_ai = no tag = PER tag = USA tag = SOV tag = ENG } }
			country_event = { id = DHGE_v550_act3.11 days = 4 }
		}
		every_country = {
			limit = { OR = { is_ai = no tag = USA tag = SOV } }
			country_event = { id = DHGE_v550_act3.13 days = 17 }
		}
		every_country = {
			limit = { OR = { is_ai = no tag = USA tag = SOV tag = GER tag = PRC tag = JAP } }
			country_event = { id = DHGE_v550_act3.14 days = 23 }
		}
		if = {
			limit = { check_variable = { global.DHGE_cw_track_id = 2 } country_exists = GER }
			GER = { country_event = { id = DHGE_v550_act3.23 days = 20 } }
		}
		else_if = {
			limit = { check_variable = { global.DHGE_cw_track_id = 3 } country_exists = SOV }
			SOV = { country_event = { id = DHGE_v550_act3.26 days = 20 } }
		}
		else_if = {
			limit = { check_variable = { global.DHGE_cw_track_id = 4 } }
			every_country = {
				limit = { OR = { tag = USA tag = CSA tag = TEX tag = PSA } }
				country_event = { id = DHGE_v550_act3.29 days = 20 }
			}
		}
		else_if = {
			limit = { check_variable = { global.DHGE_cw_track_id = 5 } }
			every_country = {
				limit = { OR = { is_ai = no tag = USA tag = SOV tag = PRC tag = GER } }
				country_event = { id = DHGE_v550_act3.32 days = 20 }
			}
		}
	}
	# 1979 Intervention in Afghanistan (fallback: the real-date DHGE_v610_cw.9 Storm-333 chain tells this story when it runs)
	if = {
		limit = {
			DHGE_cw_year_1979 = yes
			NOT = { has_global_flag = DHGE_v550_e12_fired }
			NOT = { has_global_flag = DHGE_v610_storm333_1979_started }
			# real-date games wait until the v6.1.0 chain (from 1979.11.15) has had its chance; it never runs in the 1950 start
			OR = {
				has_global_flag = DHGE_act2_jumpstart
				has_global_flag = DHGE_v630_1950_bookmark_active
				date > 1980.1.1
			}
		}
		set_global_flag = DHGE_v550_e12_fired
		# claim the beat so the v6.1.0 chain does not repeat it when the real date reaches 1979
		if = {
			limit = { NOT = { has_global_flag = DHGE_v630_1950_bookmark_active } }
			set_global_flag = DHGE_v610_storm333_1979_started
		}
		if = { limit = { country_exists = SOV } SOV = { country_event = { id = DHGE_v550_act3.12 days = 11 } } }
		if = { limit = { country_exists = USA } USA = { country_event = { id = DHGE_v550_act3.12 days = 11 } } }
	}
}
"""
    oa = """# Darkest Hour: Shattered Dawn (v5.5.0) — Act III Monthly Pulse (Zero on_daily, 25-day Singleton Mutex)
on_actions = {
	on_monthly = {
		effect = {
			if = {
				limit = {
					NOT = { has_global_flag = DHGE_v550_act3_month_lock }
					DHGE_cw_year_1969 = yes
				}
				set_global_flag = {
					flag = DHGE_v550_act3_month_lock
					value = 1
					days = 25
				}
				DHGE_v550_monthly_act3_pulse_effect = yes
			}
		}
	}
}
"""
    return eff, oa


def write_yml(path: Path, lang: str, mapping: dict[str, str]) -> None:
    lines = [f"{lang}:"]
    for k, v in mapping.items():
        safe = v.replace('"', "'")
        lines.append(f' {k}:0 "{safe}"')
    path.write_text("\n".join(lines) + "\n", encoding="utf-8-sig", newline="\n")


def main() -> None:
    loc_en: dict[str, str] = {}
    loc_cn: dict[str, str] = {}
    (MOD / "events/DHGE_v550_act3_1975_1980_events.txt").write_text(build_events(loc_en, loc_cn), encoding="utf-8", newline="\n")
    (MOD / "common/ideas/DHGE_v550_act3_ideas.txt").write_text(build_ideas(loc_en, loc_cn), encoding="utf-8", newline="\n")
    cats, decs = build_decisions(loc_en, loc_cn)
    (MOD / "common/decisions/categories/DHGE_v550_categories.txt").write_text(cats, encoding="utf-8", newline="\n")
    (MOD / "common/decisions/DHGE_v550_act3_decisions.txt").write_text(decs, encoding="utf-8", newline="\n")
    eff, oa = build_effects_and_on_actions()
    (MOD / "common/scripted_effects/DHGE_v550_act3_effects.txt").write_text(eff, encoding="utf-8", newline="\n")
    (MOD / "common/on_actions/DHGE_v550_act3_on_actions.txt").write_text(oa, encoding="utf-8", newline="\n")
    write_yml(MOD / "localisation/english/DHGE_v550_act3_l_english.yml", "l_english", loc_en)
    write_yml(MOD / "localisation/simp_chinese/DHGE_v550_act3_l_simp_chinese.yml", "l_simp_chinese", loc_cn)
    print(f"[build_v550_act3] Wrote 36 Act III events, 18 ideas, 3 decision categories, singleton on_actions, {len(loc_en)} EN/CN loc keys")


def _cli(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser(description="Generate the v5.5.0 Act III (1975-1980) content.")
    ap.add_argument(
        "--check",
        action="store_true",
        help="regenerate in memory and compare with the files on disk; writes nothing, exits 1 on any difference",
    )
    args = ap.parse_args(argv)
    if args.check:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from dhge_v630_gencheck import run_check

        return run_check("build_v550_act3", main, ROOT)
    main()
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
