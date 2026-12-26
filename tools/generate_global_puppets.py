#!/usr/bin/env python3
"""Single-source-of-truth generator for v4.1.0 Global Puppet Unification.

Reads static country tags, state ownership/cores/impassability, province continents,
country history capitals, and base EN/CN country localisation directly from the
standalone Darkest Hour tree (`release_standalone/ShatteredDawn`) + `mod/` overlay,
then writes:

  - tools/puppet_registry.json
  - mod/common/decisions/categories/DHGE_v410_global_puppets_cat.txt
  - mod/common/decisions/DHGE_v410_ger_expanded_puppets.txt
  - mod/common/decisions/DHGE_v410_majors_puppets.txt
  - mod/common/decisions/DHGE_v410_regionals_puppets.txt
  - mod/common/decisions/DHGE_v410_universal_puppets.txt
  - mod/localisation/english/DHGE_v410_global_puppets_l_english.yml (UTF-8 BOM)
  - mod/localisation/simp_chinese/DHGE_v410_global_puppets_l_simp_chinese.yml (UTF-8 BOM)

Every tag, state ID, non-impassability constraint, brace balance, strict HOI4 1.20
syntax rule (no >=/<=, no on_daily, no meta_trigger, no days_re_enable = 180,
uppercase DHGE_ variables), forbidden public words, and 100% EN==CN loc parity
are verified right inside the generator before writing.
"""

from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bookmark_industry import strip_1938_block

REPO = Path(__file__).resolve().parent.parent
SA = REPO / "release_standalone" / "ShatteredDawn"
MOD = REPO / "mod"

FORBIDDEN_PUBLIC_RE = re.compile(
    r"原作者|作者|贡献者|\bauthor\b|\bcontributor\b|\bGemini\b|\bCodex\b|\bClaude\b"
    r"|Darkest Hour Redux|DH Germany Expanded|至暗时刻[：·]德国扩展"
    r"|Kaiserredux|\bKaiserreich\b|\bKX\b|\bKR\b|\bTNO\b",
    re.I,
)
STALE_LOC_RE = re.compile(
    r"\bDHSD\b|\bv2\.0(?!\.\d)\b|\bv3\.[0-9](?:\.\d+)?\b|\bv4\.0(?:\.\d+)?\b|\bv4\.1(?!\.0\b)(?:\.\d+)?\b|\b10 Majors\b|十大主要|十大国|164\s*国策",
    re.I,
)
LOC_AT_RE = re.compile(r"@")

CONTINENT_NAMES = {
    1: "europe",
    2: "north_america",
    3: "south_america",
    4: "australia",
    5: "africa",
    6: "asia",
    7: "middle_east",
}

# Explicit capital overrides for zero-core tags with broken/placeholder history capitals
# Chinese names for tags that have no country name in any simp_chinese file.
CN_NAME_FALLBACK: dict[str, str] = {"PRY": "也门民主人民共和国"}

ZERO_CORE_CAP_OVERRIDES: dict[str, int] = {
    "FWI": 694,  # Guadeloupe (history/countries had placeholder 310 Cayenne)
}

# Capital overrides for tags whose history file sets one capital and later moves it.
# FES history has capital = 408 then set_capital 563; releases keep Primorye (408), the public texts say so.
TAG_CAP_OVERRIDES: dict[str, int] = {"FES": 408}

# Line endings of each generated file, matching the shipped files byte for byte.
CRLF_OUTPUTS = {
    "mod/common/decisions/DHGE_v410_majors_puppets.txt",
    "mod/common/decisions/DHGE_v410_regionals_puppets.txt",
    "mod/common/scripted_triggers/DHGE_v680_pup_gen_triggers.txt",
    "mod/common/scripted_effects/DHGE_v680_pup_gen_effects.txt",
}

# Axis flag is set only when the overlord really sits in the Axis camp (a democratic HUN or ROM release is not Axis).
AXIS_FLAG_LINE = (
    "if = { limit = { ROOT = { OR = { original_tag = GER original_tag = ITA original_tag = JAP has_government = fascist "
    "is_in_faction_with = GER is_in_faction_with = ITA is_in_faction_with = JAP } } } set_country_flag = DHGE_v401_axis_puppet }"
)
# Tags that only event chains may create (China resistance governments); a release would break those chains.
EVENT_ONLY_TAGS = {"DJZ", "LPA", "LSW"}
PLAYER_ONLY_CAT_GATE = "OR = { is_ai = no NOT = { has_game_rule = { rule = DHGE_rule_axis_puppet_ai option = PLAYER_ONLY } } }"

# Subjects tab of the strategic hub. Players release through it; the bespoke decisions stay for the AI only.
PUP_PAGE_SIZE = 14
PUP_REGIONS = ("eu", "ef", "ap", "af", "am")  # DHGE_v680_pup_rgn 1..5, 0 = every region
PUP_TIER_NUM = {"macro": 1, "regional": 2, "minor": 3}
PUP_CHUNK = 50  # option ids per branch of the dispatch and selection chains
PUP_COST = 15  # same as the decisions' cost = 15
PUP_GEN_TRIGGERS = "mod/common/scripted_triggers/DHGE_v680_pup_gen_triggers.txt"
PUP_GEN_EFFECTS = "mod/common/scripted_effects/DHGE_v680_pup_gen_effects.txt"
AXIS_CAT_GATE = [
    "is_subject = no",
    "NOT = { is_in_faction_with = ENG is_in_faction_with = USA is_in_faction_with = SOV }",
    "OR = { has_government = fascist has_government = authoritarian }",
]  # visible of DHGE_v401_axis_puppets_cat, which players had to pass to see those releases

# Hand-tuned gates on single bespoke releases (historical timing, rival-regime checks). They live here so a
# regeneration keeps them; apply_decision_patches fails loudly if a template change moves an anchor.
# DECISION_PATCHES_BEGIN
DECISION_PATCHES: dict[str, list[tuple[str, str, list[str]]]] = {
    'DHGE_v410_rel_GER_slowenien': [
        ('after', '\t\t\tis_subject = no', ['\t\t\tOR = { NOT = { country_exists = YUG } YUG = { has_capitulated = yes } NOT = { has_war_with = YUG } }']),
    ],
    'DHGE_v410_rel_JAP_syonan': [
        ('after', '\t\t\tNOT = { country_exists = SGP }', ['\t\t\tNOT = { country_exists = JMA }']),
        ('after', '\t\t\tNOT = { 336 = { is_core_of = ROOT } }', ['\t\t\tNOT = { 336 = { is_owned_by = JMA } }']),
        ('after', '\t\t\tis_subject = no', ['\t\t\tNOT = { country_exists = JMA }']),
        ('after', '\t\t\tmodifier = { factor = 0 has_game_rule = { rule = DHGE_rule_axis_puppet_ai option = PLAYER_ONLY } }', ['\t\t\tmodifier = { factor = 0 country_exists = JMA }']),
    ],
    'DHGE_v410_rel_ITA_albania': [
        ('after', '\t\t\tmodifier = { factor = 0 has_game_rule = { rule = DHGE_rule_axis_puppet_ai option = PLAYER_ONLY } }', ['\t\t\tmodifier = { factor = 0 is_historical_focus_on = yes has_war = no }']),
    ],
    'DHGE_v410_rel_ITA_macedonia': [
        ('after', '\t\t\tis_subject = no', ['\t\t\tOR = { NOT = { country_exists = YUG } YUG = { has_capitulated = yes } NOT = { has_war_with = YUG } }']),
    ],
    'DHGE_v410_rel_ITA_slovenia': [
        ('after', '\t\t\tis_subject = no', ['\t\t\tOR = { NOT = { country_exists = YUG } YUG = { has_capitulated = yes } NOT = { has_war_with = YUG } }']),
    ],
    'DHGE_v410_rel_ITA_somalia': [
        ('replace', '\t\t\tOR = { 559 = { is_controlled_by = ROOT } 559 = { is_owned_by = ROOT } }', ['\t\t\t559 = { is_controlled_by = ROOT }']),
        ('replace', '\t\t\tOR = { 559 = { is_controlled_by = ROOT } 559 = { is_owned_by = ROOT } }', ['\t\t\t559 = { is_controlled_by = ROOT }']),
        ('after', '\t\t\tfactor = 65', ['\t\t\tmodifier = { factor = 0 has_war_with = ENG }']),
    ],
    'DHGE_v410_rel_ITA_ethiopia': [
        ('after', '\t\t\tmodifier = { factor = 0 has_game_rule = { rule = DHGE_rule_axis_puppet_ai option = PLAYER_ONLY } }', ['\t\t\tmodifier = { factor = 0 is_historical_focus_on = yes }', '\t\t\tmodifier = {', '\t\t\t\tfactor = 0', '\t\t\t\tOR = {', '\t\t\t\t\tNOT = { has_global_flag = ITA_Won_Against_Ethiopia }', '\t\t\t\t\tcountry_exists = AOI', '\t\t\t\t}', '\t\t\t}']),
    ],
    'DHGE_v410_rel_SPA_guinea': [
        ('after', '\t\t\tis_subject = no', ['\t\t\thas_civil_war = no # v4.8.1: avoid releasing EQG mid-SCW (D01 normal war vs SPA) before winner consolidates', '\t\t\tNOT = { has_war_with = D01 }', '\t\t\tNOT = { country_exists = D01 }', '\t\t\tNOT = { any_enemy_country = { original_tag = SPA } }']),
    ],
    'DHGE_v410_rel_USA_us_zone_germany': [
        ('after', '\t\t\tmodifier = { factor = 0 has_game_rule = { rule = DHGE_rule_axis_puppet_ai option = PLAYER_ONLY } }', ['\t\t\tmodifier = { factor = 0 is_ai = yes NOT = { has_global_flag = Victory_In_Europe_Day } GER = { exists = yes has_capitulated = no } }']),
    ],
    'DHGE_v410_rel_USA_marianas': [
        ('after', '\t\t\tmodifier = { factor = 0 has_game_rule = { rule = DHGE_rule_axis_puppet_ai option = HISTORICAL_ONLY } }', ['\t\t\tmodifier = { factor = 0 is_historical_focus_on = yes }', '\t\t\tmodifier = { factor = 0 has_war = no }']),
    ],
    'DHGE_v410_rel_ENG_british_zone_germany': [
        ('after', '\t\t\tmodifier = { factor = 0 has_game_rule = { rule = DHGE_rule_axis_puppet_ai option = PLAYER_ONLY } }', ['\t\t\tmodifier = { factor = 0 is_ai = yes NOT = { has_global_flag = Victory_In_Europe_Day } GER = { exists = yes has_capitulated = no } }']),
    ],
    'DHGE_v410_rel_FRA_french_zone_germany': [
        ('after', '\t\t\tmodifier = { factor = 0 has_game_rule = { rule = DHGE_rule_axis_puppet_ai option = PLAYER_ONLY } }', ['\t\t\tmodifier = { factor = 0 is_ai = yes NOT = { has_global_flag = Victory_In_Europe_Day } GER = { exists = yes has_capitulated = no } }']),
    ],
    'DHGE_v410_rel_HUN_serbia': [
        ('replace', '\t\t\tmodifier = { factor = 0 is_historical_focus_on = yes is_in_faction_with = GER GER = { exists = yes has_capitulated = no } }', ['\t\t\tmodifier = { factor = 0 is_historical_focus_on = yes GER = { exists = yes has_capitulated = no OR = { is_in_faction_with = ROOT has_war_with = YUG controls_state = 107 controls_state = 45 } } }']),
    ],
    'DHGE_v410_rel_BUL_macedonia': [
        ('after', '\t\t\tis_subject = no', ['\t\t\tOR = { NOT = { country_exists = YUG } YUG = { has_capitulated = yes } NOT = { has_war_with = YUG } }']),
    ],
    'DHGE_v410_rel_PER_balochistan': [
        ('after', '\t\t\tis_subject = no', ['\t\t\tOR = { is_ai = no AND = { surrender_progress < 0.05 has_defensive_war = no } }']),
        ('after', '\t\t\tmodifier = { factor = 0 has_game_rule = { rule = DHGE_rule_axis_puppet_ai option = HISTORICAL_ONLY } }', ['\t\t\tmodifier = { factor = 0 OR = { surrender_progress > 0.05 has_defensive_war = yes } }']),
    ],
}
# DECISION_PATCHES_END

# Extra explicit state grants for zero-core tags when released via universal/bespoke decisions
ZERO_CORE_EXTRA_STATES: dict[str, list[int]] = {
    "FWI": [694, 932],  # Guadeloupe + Martinique
    "BWI": [689, 690, 691, 692, 693, 308],
    "RGS": [502],
    "TRS": [811],
    "SHD": [743, 597, 1034],
}

# Inner Siberian/remote breakaway warlords: always sorted into the East region; flagged in the registry.
SIBERIAN_AND_MICRO_WARLORDS = {
    "SVD", "TYU", "OMK", "NVS", "TMK", "KRS", "IRK", "AMR", "MGD", "URM", "VGC", "VYK",
}

# Curated tier overrides for accurate security force handover scaling
MACRO_TIER_TAGS = {
    "ENG", "FRA", "GER", "SOV", "USA", "JAP", "ITA", "CHI", "PRC", "RAJ", "BRA", "CAN", "AST",
    "SPA", "POL", "TUR", "PER", "MEX", "ARG", "SAF", "INS", "UKR", "BLR", "KAZ", "MAN", "AHD",
    "WGR", "EGR", "UOZ", "BOZ", "FOZ", "PRS", "RHI", "CSA", "PSA", "TEX", "CAL", "GLK", "NEN",
    "COL", "VEN", "PRU", "CHL", "BOL", "EGY", "SUD", "ALG", "MOR", "NGA", "COG", "ETH", "TZN",
    "ANG", "MZB", "NAM", "MAD", "SAU", "IRQ", "PAK", "BAN", "BRM", "SIA", "VIN", "PHI", "KOR",
    "DPR", "VNS", "FES", "YAK", "SWE", "NOR", "FIN", "ROM", "HUN", "YUG", "CZE", "GRE", "POR",
    "HOL", "BEL", "BUL", "AUS", "SWI", "AFG", "XIJ", "TIB", "MON", "UZB", "NZL", "QUE",
    "RBR", "RFR", "ROS", "RUK", "RMO", "RKA", "RTU", "RUR", "RSB", "RNA", "RNF", "RWF", "RZA",
    "ROF", "RSW", "RIB", "RBL", "RME", "RKS", "RNR", "RND", "RBF", "GGP", "MBF", "OBG", "MSC",
    "IAF", "IDM", "IGR", "ILV", "JAU", "JBO", "JMA", "JNG", "JPC", "WJW", "NCG", "PHC", "BRC",
}

MINOR_TIER_TAGS = {
    "LUX", "ALS", "SAR", "MLT", "CYP", "FAR", "ICE", "GRL", "TRS", "MNT", "SLV", "MAC", "ALB",
    "CRN", "NIR", "WAL", "CRS", "SRD", "CHE", "ING", "DAG", "KMK", "CRM", "NAU", "SAM", "SOL",
    "FSM", "MHL", "MRI", "FIJ", "HWI", "HKG", "MCU", "SGP", "RYU", "CVE", "STP", "EQG", "TOG",
    "RWA", "BRD", "DJI", "KUW", "LEB", "PAL", "JOR", "OMA", "YEM", "TIZ", "CAY", "SUR", "GUY",
    "FWI", "JAM", "BWI", "HAI", "DOM", "PAN", "NFL", "RIF", "MNP", "TAN",
}

AXIS_OVERLORDS = {"GER", "ITA", "JAP", "SPA", "HUN", "ROM", "BUL", "FIN"}

NON_AXIS_BESPOKE_OVERLORDS = [
    "SOV", "USA", "ENG", "FRA", "CHI", "PRC",
    "POL", "TUR", "PER", "GRE", "POR", "HOL", "BEL", "SWE", "NOR", "DEN",
    "BRA", "ARG", "MEX", "ETH", "SAF", "RAJ", "AST", "CAN", "SIA", "EGY", "SAU", "YUG", "CZE",
]

# Format of each bespoke tuple:
# (tag, slug, en_name, cn_name, autonomy, tier, ai_mode, group, cap_override, extra_states, core_sources)
# ai_mode: "macro" (AI auto in AUTO_RELEASE & GRANULAR), "granular" (AI only in GRANULAR_BALKANIZE), "never" (player only)

GER_EXPANDED: list[tuple] = [
    # --- Europe Ethnic & Regional Splits ---
    ("FLA", "flandern", "Reichsgau Flandern", "佛兰德斯帝国大区", "AUTONOMY_Reichsprotectorate", "regional", "granular", "eu", None, [], []),
    ("WLN", "wallonien", "Reichsgau Wallonien", "瓦隆帝国大区", "AUTONOMY_Reichsprotectorate", "regional", "granular", "eu", None, [], []),
    ("BRT", "bretagne", "Herzogtum Bretagne", "布列塔尼保护国", "AUTONOMY_Reichsprotectorate", "minor", "granular", "eu", None, [], []),
    ("OCC", "okzitanien", "Protektorat Okzitanien", "奥克西塔尼亚保护国", "AUTONOMY_Reichsprotectorate", "regional", "granular", "eu", None, [], []),
    ("ALS", "elsass", "CdZ-Gebiet Elsass-Lothringen", "阿尔萨斯-洛林民政管区", "AUTONOMY_Militarverwaltung", "minor", "never", "eu", None, [], []),
    ("LUX", "luxemburg", "CdZ-Gebiet Luxemburg", "卢森堡民政管区", "AUTONOMY_Militarverwaltung", "minor", "never", "eu", None, [], []),
    ("WAL", "wales", "Protektorat Wales", "威尔士保护国", "AUTONOMY_Reichsprotectorate", "minor", "granular", "eu", None, [], []),
    ("CRN", "cornwall", "Schutzgebiet Cornwall", "康沃尔保护领", "AUTONOMY_Reichsprotectorate", "minor", "granular", "eu", None, [], []),
    ("NIR", "nordirland", "Militärbezirk Nordirland", "北爱尔兰军管区", "AUTONOMY_Militarverwaltung", "minor", "granular", "eu", None, [], []),
    ("IRE", "irland", "Schutzstaat Irland", "爱尔兰保护国", "AUTONOMY_Reichsprotectorate", "regional", "granular", "eu", None, [], []),
    ("CAT", "katalonien", "Protektorat Katalonien", "加泰罗尼亚保护国", "AUTONOMY_Reichsprotectorate", "regional", "granular", "eu", None, [], []),
    ("BSQ", "baskenland", "Protektorat Baskenland", "巴斯克保护国", "AUTONOMY_Reichsprotectorate", "minor", "granular", "eu", None, [], []),
    ("ADU", "andalusien", "Protektorat Andalusien", "安达卢西亚保护国", "AUTONOMY_Reichsprotectorate", "regional", "granular", "eu", None, [], []),
    ("POR", "portugal", "Schutzstaat Portugal", "葡萄牙保护国", "AUTONOMY_Reichsprotectorate", "regional", "granular", "eu", None, [], []),
    ("TSI", "neapel", "Protektorat Neapel-Sizilien", "那不勒斯-西西里保护国", "AUTONOMY_Reichsprotectorate", "regional", "granular", "eu", None, [], []),
    ("SCL", "sizilien", "Flottenbezirk Sizilien", "西西里海军管区", "AUTONOMY_Militarverwaltung", "minor", "granular", "eu", None, [], []),
    ("SRD", "sardinien", "Inselbezirk Sardinien", "撒丁岛军管区", "AUTONOMY_Militarverwaltung", "minor", "granular", "eu", None, [], []),
    ("CRS", "korsika", "Inselbezirk Korsika", "科西嘉军管区", "AUTONOMY_Militarverwaltung", "minor", "granular", "eu", None, [], []),
    ("TRS", "adriatisches_kustenland", "Operationszone Adriatisches Küstenland", "亚得里亚滨海行动区", "AUTONOMY_Militarverwaltung", "minor", "granular", "eu", 811, [811], []),
    ("SLO", "slowakei", "Schutzstaat Slowakei", "斯洛伐克保护国", "AUTONOMY_Reichsprotectorate", "regional", "granular", "eu", None, [], []),
    ("SLV", "slowenien", "CdZ-Gebiet Untersteiermark-Krain", "下施蒂利亚-斯洛文尼亚管区", "AUTONOMY_Militarverwaltung", "minor", "granular", "eu", None, [], []),
    ("ALB", "albanien", "Protektorat Albanien", "阿尔巴尼亚保护国", "AUTONOMY_Reichsprotectorate", "minor", "granular", "eu", None, [], []),
    ("MNT", "montenegro", "Militärverwaltung Montenegro", "黑山军管区", "AUTONOMY_Militarverwaltung", "minor", "granular", "eu", None, [], []),
    ("MAC", "mazedonien", "Verwaltungsgebiet Mazedonien", "马其顿管区", "AUTONOMY_Militarverwaltung", "minor", "granular", "eu", None, [], []),
    ("BOS", "bosnien", "Verwaltungsgebiet Bosnien", "波斯尼亚管区", "AUTONOMY_Reichsprotectorate", "regional", "granular", "eu", None, [], []),
    ("VOJ", "banat", "Prinz-Eugen-Gau Banat", "巴纳特欧根亲王大区", "AUTONOMY_Militarverwaltung", "minor", "granular", "eu", None, [], []),
    ("GAL", "galizien", "Distrikt Galizien", "加利西亚特区", "AUTONOMY_Militarverwaltung", "regional", "granular", "eu", None, [], []),
    ("TRN", "siebenburgen", "Schutzgebiet Siebenbürgen", "特兰西瓦尼亚保护领", "AUTONOMY_Reichsprotectorate", "regional", "granular", "eu", None, [], []),
    ("GRE", "griechenland", "Militärbefehlshaber Griechenland", "德属希腊军政区", "AUTONOMY_Militarverwaltung", "regional", "granular", "eu", None, [], []),
    ("CYP", "zypern", "Flottenstützpunkt Zypern", "塞浦路斯海军基地", "AUTONOMY_Militarverwaltung", "minor", "granular", "eu", None, [], []),
    ("MLT", "malta", "Festung Malta", "马耳他要塞管区", "AUTONOMY_Militarverwaltung", "minor", "granular", "eu", None, [], []),
    ("ICE", "island", "Atlantikstützpunkt Island", "冰岛大西洋基地", "AUTONOMY_Militarverwaltung", "minor", "granular", "eu", None, [], []),
    ("FAR", "faroer", "Wetterstation Färöer", "法罗群岛基地", "AUTONOMY_Militarverwaltung", "minor", "granular", "eu", None, [], []),
    ("GRL", "gronland", "Arktisgebiet Grönland", "格陵兰北极管区", "AUTONOMY_Militarverwaltung", "minor", "granular", "eu", None, [], []),
    ("SWI", "schweiz_dir", "Schutzstaat Eidgenossenschaft", "瑞士邦联保护国", "AUTONOMY_Reichsprotectorate", "regional", "never", "eu", 151, [], []),

    # --- East Front Curated Tier-2 Ethnic & Legion Splits ---
    ("CRM", "gotengau", "Reichsgau Gotengau (Taurien-Krim)", "哥特大区（克里米亚-陶里亚）", "AUTONOMY_Reichskommissariat", "minor", "granular", "ef", 137, [137], []),
    ("KMK", "kalmuckien", "Kalmückisches Kavallerie-Gebiet", "卡尔梅克骑兵自治保护区", "AUTONOMY_Militarverwaltung", "minor", "granular", "ef", 237, [237], []),
    ("EST", "estland", "Generalbezirk Estland", "爱沙尼亚总辖区", "AUTONOMY_Reichskommissariat", "regional", "granular", "ef", None, [], []),
    ("LAT", "lettland", "Generalbezirk Lettland", "拉脱维亚总辖区", "AUTONOMY_Reichskommissariat", "regional", "granular", "ef", None, [], []),
    ("LIT", "litauen", "Generalbezirk Litauen", "立陶宛总辖区", "AUTONOMY_Reichskommissariat", "regional", "granular", "ef", None, [], []),
    ("BLR", "weissruthenien", "Weißruthenischer Zentralrat", "白俄罗斯中央拉达辖区", "AUTONOMY_Reichskommissariat", "regional", "granular", "ef", None, [], []),
    ("UKR", "ukraine_hetmanat", "Ukrainisches Hetmanat", "乌克兰盖特曼保护国", "AUTONOMY_Reichsprotectorate", "macro", "granular", "ef", None, [], []),
    ("GEO", "georgien", "Georgisches Direktorium", "格鲁吉亚军团执政区", "AUTONOMY_Reichsprotectorate", "regional", "granular", "ef", None, [], []),
    ("ARM", "armenien", "Armenisches Direktorium", "亚美尼亚军团执政区", "AUTONOMY_Reichsprotectorate", "regional", "granular", "ef", None, [], []),
    ("AZR", "aserbaidschan", "Ölprotektorat Baku-Aserbaidschan", "巴库-阿塞拜疆石油保护国", "AUTONOMY_Reichskommissariat", "regional", "granular", "ef", None, [], []),
    ("CHE", "tschetschenien", "Bergkaukasus-Tschetschenien", "北高加索-车臣山地保护区", "AUTONOMY_Militarverwaltung", "minor", "granular", "ef", None, [], []),
    ("DAG", "dagestan", "Bergkaukasus-Dagestan", "北高加索-达吉斯坦山地保护区", "AUTONOMY_Militarverwaltung", "minor", "granular", "ef", None, [], []),
    ("ING", "inguschetien", "Bergkaukasus-Inguschetien", "北高加索-印古什山地保护区", "AUTONOMY_Militarverwaltung", "minor", "granular", "ef", None, [], []),
    ("KRL", "ostkarelien", "Militärbezirk Ostkarelien", "东卡累利阿军管区", "AUTONOMY_Militarverwaltung", "regional", "granular", "ef", None, [], []),
    ("NOV", "nowgorod", "Landesverwaltung Nowgorod", "诺夫哥罗德民政区", "AUTONOMY_Militarverwaltung", "regional", "granular", "ef", None, [], []),
    ("KOM", "komi", "Forstbezirk Komi-Petschora", "科米-伯朝拉资源管区", "AUTONOMY_Militarverwaltung", "regional", "granular", "ef", None, [], []),
    ("BSH", "baschkirien", "Volga-Ural-Gebiet Baschkirien", "巴什基尔自治管区", "AUTONOMY_Reichsprotectorate", "regional", "granular", "ef", None, [], []),
    ("KAZ", "kasachstan", "Steppenbezirk Kasachstan", "哈萨克斯坦草原管区", "AUTONOMY_Reichskommissariat", "macro", "granular", "ef", None, [], []),
    ("UZB", "usbekistan", "Generalbezirk Usbekistan", "乌兹别克斯坦总辖区", "AUTONOMY_Reichsprotectorate", "regional", "granular", "ef", None, [], []),
    ("TMS", "turkmenistan", "Kaspibezirk Turkmenistan", "土库曼斯坦里海管区", "AUTONOMY_Reichsprotectorate", "regional", "granular", "ef", None, [], []),
    ("KYR", "kirgisistan", "Gebirgsbezirk Kirgisistan", "吉尔吉斯斯坦山地管区", "AUTONOMY_Reichsprotectorate", "regional", "granular", "ef", None, [], []),
    ("TAJ", "tadschikistan", "Pamirbezirk Tadschikistan", "塔吉克斯坦帕米尔管区", "AUTONOMY_Reichsprotectorate", "regional", "granular", "ef", None, [], []),
    ("FES", "amur_fern", "Fernostprovinz Amur", "阿穆尔-远东滨海总督区", "AUTONOMY_Reichskommissariat", "macro", "granular", "ef", None, [], []),
    ("YAK", "jakutien", "Nordostbezirk Jakutien", "雅库特资源管区", "AUTONOMY_Reichskommissariat", "regional", "granular", "ef", None, [], []),
    ("BRY", "burjatien", "Baikalbezirk Burjatien", "布里亚特-贝加尔管区", "AUTONOMY_Reichsprotectorate", "regional", "granular", "ef", None, [], []),

    # --- 1914 Historical Schutzgebiete (Overseas Colonies) ---
    ("NAM", "dswa", "Deutsch-Südwestafrika", "德属西南非洲保护领", "DHGE_AUTONOMY_Colonial_GovGen", "regional", "granular", "af", 541, [], []),
    ("TZN", "doa", "Deutsch-Ostafrika", "德属东非洲保护领", "DHGE_AUTONOMY_Colonial_GovGen", "macro", "granular", "af", 546, [], []),
    ("RWA", "ruanda", "Residenz Ruanda", "德属卢旺达驻扎官区", "DHGE_AUTONOMY_Colonial_GovGen", "minor", "granular", "af", None, [], []),
    ("BRD", "urundi", "Residenz Urundi", "德属乌隆迪驻扎官区", "DHGE_AUTONOMY_Colonial_GovGen", "minor", "granular", "af", None, [], []),
    ("CMR", "kamerun", "Deutsch-Kamerun", "德属喀麦隆保护领", "DHGE_AUTONOMY_Colonial_GovGen", "regional", "granular", "af", 789, [], []),
    ("TOG", "togo", "Deutsch-Togo", "德属多哥保护领", "DHGE_AUTONOMY_Colonial_GovGen", "minor", "granular", "af", 786, [], []),
    ("SHD", "kiautschou", "Schutzgebiet Kiautschou (Tsingtau)", "胶澳保护领（青岛）", "DHGE_AUTONOMY_Colonial_GovGen", "minor", "granular", "ap", 743, [743, 597, 1034], []),
    ("PNG", "neuguinea", "Deutsch-Neuguinea", "德属新几内亚与俾斯麦群岛", "DHGE_AUTONOMY_Colonial_GovGen", "regional", "granular", "ap", 737, [737, 523], []),
    ("SAM", "samoa", "Deutsch-Samoa", "德属萨摩亚保护领", "DHGE_AUTONOMY_Colonial_GovGen", "minor", "granular", "ap", 726, [], []),
    ("SOL", "salomonen", "Deutsch-Salomonen", "德属北所罗门群岛", "DHGE_AUTONOMY_Colonial_GovGen", "minor", "granular", "ap", 634, [], []),
    ("NAU", "nauru", "Phosphatgebiet Nauru", "德属瑙鲁磷矿领", "DHGE_AUTONOMY_Colonial_GovGen", "minor", "granular", "ap", 725, [], []),
    ("FSM", "mikronesien", "Deutsch-Mikronesien (Karolinen)", "德属密克罗尼西亚（加罗林与帕劳）", "DHGE_AUTONOMY_Colonial_GovGen", "minor", "granular", "ap", 684, [684, 647], []),
    ("MHL", "marshall", "Marshall-Inseln", "德属马绍尔群岛", "DHGE_AUTONOMY_Colonial_GovGen", "minor", "granular", "ap", 633, [], []),
    ("MRI", "marianen", "Deutsch-Marianen", "德属马里亚纳群岛", "DHGE_AUTONOMY_Colonial_GovGen", "minor", "granular", "ap", 646, [646, 638], []),

    # --- OKM / KPA Hypothetical African & Atlantic Bases ---
    ("MAD", "madagaskar", "Inselprotektorat Madagaskar", "马达加斯加岛屿保护领", "DHGE_AUTONOMY_Colonial_GovGen", "regional", "granular", "af", 543, [], []),
    ("SEN", "dakar", "Flottenstützpunkt Dakar-Senegal", "达喀尔-塞内加尔海军基地", "DHGE_AUTONOMY_Colonial_GovGen", "regional", "granular", "af", None, [], []),
    ("CVE", "kap_verde", "Atlantikstützpunkt Kap Verde", "佛得角大西洋基地", "DHGE_AUTONOMY_Colonial_GovGen", "minor", "granular", "af", 702, [], []),
    ("STP", "sao_tome", "Inselstützpunkt São Tomé", "圣多美与普林西比基地", "DHGE_AUTONOMY_Colonial_GovGen", "minor", "granular", "af", 705, [], []),
    ("EQG", "aequatorialguinea", "Schutzgebiet Fernando Póo", "费尔南多波-赤道几内亚", "DHGE_AUTONOMY_Colonial_GovGen", "minor", "granular", "af", None, [], []),
    ("COG", "kongo", "Deutsch-Mittelafrika Kongo", "德属刚果保护领", "DHGE_AUTONOMY_Colonial_GovGen", "macro", "granular", "af", None, [], []),
    ("ANG", "angola", "Deutsch-Angola", "德属安哥拉保护领", "DHGE_AUTONOMY_Colonial_GovGen", "regional", "granular", "af", None, [], []),
    ("MZB", "mosambik", "Deutsch-Mosambik", "德属莫桑比克保护领", "DHGE_AUTONOMY_Colonial_GovGen", "regional", "granular", "af", None, [], []),
    ("NGA", "nigeria", "Schutzgebiet Nigeria", "德属尼日利亚总督区", "DHGE_AUTONOMY_Colonial_GovGen", "macro", "granular", "af", None, [], []),
    ("GHA", "goldkuste", "Schutzgebiet Goldküste", "德属黄金海岸", "DHGE_AUTONOMY_Colonial_GovGen", "regional", "granular", "af", None, [], []),
    ("KEN", "kenia", "Kolonialbezirk Kenia", "德属肯尼亚管区", "DHGE_AUTONOMY_Colonial_GovGen", "regional", "granular", "af", None, [], []),
    ("UGA", "uganda", "Kolonialbezirk Uganda", "德属乌干达管区", "DHGE_AUTONOMY_Colonial_GovGen", "regional", "granular", "af", None, [], []),
    ("ZAM", "nordrhodesien", "Bergbaubezirk Nordrhodesien", "北罗得西亚矿业管区", "DHGE_AUTONOMY_Colonial_GovGen", "regional", "granular", "af", None, [], []),
    ("ZIM", "sudrhodesien", "Schutzgebiet Südrhodesien", "南罗得西亚保护领", "DHGE_AUTONOMY_Colonial_GovGen", "regional", "granular", "af", None, [], []),
    ("DJI", "dschibuti", "Flottenstützpunkt Dschibuti", "吉布提红海海军基地", "AUTONOMY_Militarverwaltung", "minor", "granular", "af", None, [], []),
    ("SOM", "somalia", "Protektorat Somalia", "德属索马里保护领", "DHGE_AUTONOMY_Colonial_GovGen", "regional", "granular", "af", None, [], []),
    ("ETH", "abessinien", "Schutzstaat Abessinien", "阿比西尼亚保护国", "AUTONOMY_Reichsprotectorate", "regional", "granular", "af", None, [], []),

    # --- MENA & Oil Corridors ---
    ("MOR", "marokko", "Protektorat Marokko", "德属摩洛哥保护国", "AUTONOMY_Reichsprotectorate", "regional", "granular", "af", None, [], []),
    ("RIF", "rif", "Rif-Protektorat", "里夫山地保护区", "AUTONOMY_Militarverwaltung", "minor", "granular", "af", None, [], []),
    ("ALG", "algerien", "Generalgouvernement Algerien", "德属阿尔及利亚总督区", "AUTONOMY_Reichsprotectorate", "macro", "granular", "af", None, [], []),
    ("TUN", "tunesien", "Brückenkopf Tunesien", "突尼斯桥头堡管区", "AUTONOMY_Militarverwaltung", "regional", "granular", "af", None, [], []),
    ("LBA", "libyen", "Afrikakorps-Gebiet Libyen", "利比亚非洲军管区", "AUTONOMY_Militarverwaltung", "regional", "granular", "af", None, [], []),
    ("EGY", "aegypten", "Suez-Protektorat Ägypten", "苏伊士-埃及保护国", "AUTONOMY_Reichsprotectorate", "macro", "granular", "af", None, [], []),
    ("SUD", "sudan", "Nil-Protektorat Sudan", "尼罗河-苏丹保护领", "DHGE_AUTONOMY_Colonial_GovGen", "regional", "granular", "af", None, [], []),
    ("IRQ", "irak", "Ölprotektorat Mesopotamien", "美索不达米亚-伊拉克石油保护国", "AUTONOMY_Reichsprotectorate", "regional", "granular", "af", None, [], []),
    ("SYR", "syrien", "Mandatsgebiet Syrien", "德属叙利亚托管区", "AUTONOMY_Reichsprotectorate", "regional", "granular", "af", None, [], []),
    ("LEB", "libanon", "Küstenbezirk Libanon", "黎巴嫩滨海保护区", "AUTONOMY_Reichsprotectorate", "minor", "granular", "af", None, [], []),
    ("PAL", "palaestina", "Sondergebiet Palästina", "巴勒斯坦特别管区", "AUTONOMY_Militarverwaltung", "minor", "granular", "af", None, [], []),
    ("JOR", "transjordanien", "Emirat Transjordanien", "外约旦保护国", "AUTONOMY_Reichsprotectorate", "minor", "granular", "af", None, [], []),
    ("KUR", "kurdistan", "Schutzstaat Kurdistan", "库尔德斯坦保护国", "AUTONOMY_Reichsprotectorate", "regional", "granular", "af", None, [], []),
    ("KUW", "kuwait", "Ölhafen Kuwait", "科威特石油港管区", "AUTONOMY_Militarverwaltung", "minor", "granular", "af", None, [], []),
    ("SAU", "arabien", "Protektorat Arabien", "阿拉伯半岛保护国", "AUTONOMY_Reichsprotectorate", "regional", "granular", "af", None, [], []),
    ("OMA", "oman", "Straße-von-Hormus-Gebiet Oman", "阿曼-霍尔木兹海峡保护领", "DHGE_AUTONOMY_Colonial_GovGen", "minor", "granular", "af", None, [], []),
    ("YEM", "jemen", "Rotmeer-Protektorat Jemen", "也门红海保护国", "DHGE_AUTONOMY_Colonial_GovGen", "minor", "granular", "af", None, [], []),

    # --- Asia-Pacific ---
    ("AHD", "freies_indien", "Freies Indien (Zentrale Berlin)", "自由印度临时政府（柏林系）", "AUTONOMY_Reichsprotectorate", "macro", "granular", "ap", 431, [431], ["RAJ"]),
    ("PAK", "pakistan", "Indus-Protektorat Pakistan", "印度河-巴基斯坦保护国", "AUTONOMY_Reichsprotectorate", "macro", "granular", "ap", None, [], []),
    ("BAN", "bengalen", "Protektorat Bengalen", "孟加拉保护国", "AUTONOMY_Reichsprotectorate", "regional", "granular", "ap", None, [], []),
    ("AFG", "afghanistan", "Hindukusch-Protektorat Afghanistan", "阿富汗兴都库什保护国", "AUTONOMY_Reichsprotectorate", "regional", "granular", "ap", None, [], []),
    ("TIB", "tibet", "Expeditionsprotektorat Tibet", "西藏保护国", "AUTONOMY_Reichsprotectorate", "regional", "granular", "ap", 1339, [], []),
    ("XIJ", "xinjiang", "Tarim-Protektorat Xinjiang", "新疆-塔里木保护区", "AUTONOMY_Reichsprotectorate", "regional", "granular", "ap", None, [], []),
    ("SGP", "singapur", "Stützpunkt Singapur-Malakka", "新加坡-马六甲海峡基地", "DHGE_AUTONOMY_Colonial_GovGen", "minor", "granular", "ap", None, [], []),
    ("MAL", "malaya", "Kautschukgebiet Malaya", "马来亚橡胶保护领", "DHGE_AUTONOMY_Colonial_GovGen", "regional", "granular", "ap", None, [], []),
    ("HKG", "hongkong", "Freihafen Hongkong", "香港自由港管区", "DHGE_AUTONOMY_Colonial_GovGen", "minor", "granular", "ap", None, [], []),
    ("MCU", "macau", "Handelsplatz Macau", "澳门商港管区", "DHGE_AUTONOMY_Colonial_GovGen", "minor", "granular", "ap", None, [], []),
    ("PHI", "philippinen", "Inselprotektorat Philippinen", "菲律宾群岛保护领", "DHGE_AUTONOMY_Colonial_GovGen", "regional", "granular", "ap", None, [], []),
    ("NZL", "neuseeland", "Südsee-Protektorat Neuseeland", "新西兰南太平洋保护领", "DHGE_AUTONOMY_Colonial_GovGen", "regional", "granular", "ap", None, [], []),

    # --- Americas (historically grounded names) ---
    ("RGS", "sudbrasilien", "Republik Südbrasilien (Rio Grande)", "南巴西德裔自治共和国（南里奥格兰德）", "AUTONOMY_Reichsprotectorate", "regional", "granular", "am", 502, [502], []),
    ("VEN", "welserland", "Klein-Venedig (Welserland)", "小威尼斯总督区（韦尔泽领）", "DHGE_AUTONOMY_Colonial_GovGen", "regional", "granular", "am", None, [], []),
    ("PAR", "nueva_germania", "Protektorat Nueva Germania (Paraguay)", "新日耳曼尼亚-巴拉圭保护国", "AUTONOMY_Reichsprotectorate", "regional", "granular", "am", None, [], []),
    ("ARG", "argentinien", "La-Plata-Protektorat Argentinien", "拉普拉塔-阿根廷保护国", "AUTONOMY_Reichsprotectorate", "macro", "granular", "am", None, [], []),
    ("CHL", "chile", "Anden-Protektorat Chile", "安第斯-智利保护国", "AUTONOMY_Reichsprotectorate", "regional", "granular", "am", None, [], []),
    ("PAT", "patagonien", "Südkap-Gebiet Patagonien", "巴塔哥尼亚南端管区", "DHGE_AUTONOMY_Colonial_GovGen", "regional", "granular", "am", None, [], []),
    ("URG", "uruguay", "Flottenbezirk Montevideo-Uruguay", "蒙得维的亚-乌拉圭管区", "AUTONOMY_Reichsprotectorate", "minor", "granular", "am", None, [], []),
    ("BOL", "bolivien", "Hochland-Protektorat Bolivien", "玻利维亚高原矿业保护国", "AUTONOMY_Reichsprotectorate", "regional", "granular", "am", None, [], []),
    ("PRU", "peru", "Protektorat Peru", "德属秘鲁保护国", "AUTONOMY_Reichsprotectorate", "regional", "granular", "am", None, [], []),
    ("ECU", "ecuador", "Protektorat Ecuador", "德属厄瓜多尔保护国", "AUTONOMY_Reichsprotectorate", "regional", "granular", "am", None, [], []),
    ("COL", "kolumbien", "Protektorat Kolumbien", "德属哥伦比亚保护国", "AUTONOMY_Reichsprotectorate", "regional", "granular", "am", None, [], []),
    ("GUY", "guayana", "Schutzgebiet Guayana", "德属圭亚那保护领", "DHGE_AUTONOMY_Colonial_GovGen", "minor", "granular", "am", None, [], []),
    ("SUR", "suriname", "Bauxitgebiet Suriname", "苏里南铝土矿管区", "DHGE_AUTONOMY_Colonial_GovGen", "minor", "granular", "am", None, [], []),
    ("CAY", "cayenne", "Kolonie Cayenne", "德属卡宴殖民地", "DHGE_AUTONOMY_Colonial_GovGen", "minor", "granular", "am", 310, [], []),
    ("QUE", "quebec", "Freistaat Québec", "魁北克保护国", "AUTONOMY_Reichsprotectorate", "regional", "granular", "am", None, [], []),
    ("NFL", "neufundland", "Nordatlantik-Basis Neufundland", "纽芬兰北大西洋基地", "AUTONOMY_Militarverwaltung", "minor", "granular", "am", None, [], []),
    ("NEN", "neuengland", "Protektorat Neuengland", "新英格兰保护国", "AUTONOMY_Reichsprotectorate", "regional", "granular", "am", None, [], []),
    ("GLK", "grosse_seen", "Industriegebiet Große Seen", "五大湖工业保护区", "AUTONOMY_Reichskommissariat", "macro", "granular", "am", None, [], []),
    ("TEX", "texas", "Freistaat Texas (Adelsverein)", "德克萨斯保护国", "AUTONOMY_Reichsprotectorate", "macro", "granular", "am", None, [], []),
    ("CAL", "kalifornien", "Pazifikstaat Kalifornien", "加利福尼亚太平洋保护国", "AUTONOMY_Reichsprotectorate", "macro", "granular", "am", None, [], []),
    ("HWI", "hawaii", "Pazifikstützpunkt Hawaii", "夏威夷太平洋海军基地", "AUTONOMY_Militarverwaltung", "minor", "granular", "ap", 629, [], []),
    ("PAN", "panama", "Kanalzone Panama", "巴拿马运河特区", "AUTONOMY_Militarverwaltung", "minor", "granular", "am", None, [], []),
    ("CUB", "kuba", "Karibik-Protektorat Kuba", "古巴加勒比保护国", "AUTONOMY_Reichsprotectorate", "regional", "granular", "am", None, [], []),
]

MAJORS_BESPOKE: dict[str, list[tuple]] = {
    "JAP": [
        ("TWG", "taiwan_gov", "Governor-General of Taiwan", "台湾总督府", "DHGE_AUTONOMY_Colonial_GovGen", "regional", "never", "ap", 524, [524], []),
        ("HWI", "hawaii", "Kingdom of Hawaii (Imperial Protectorate)", "夏威夷协和王国", "DHGE_AUTONOMY_CoProsperity_Realm", "minor", "granular", "ap", 629, [], []),
        ("SHN", "shan", "Shan States Protectorate", "掸邦协和保护领", "DHGE_AUTONOMY_CoProsperity_Realm", "regional", "granular", "ap", None, [], []),
        ("ACE", "aceh", "Sultanate of Aceh (Sumatra)", "亚齐苏丹国", "DHGE_AUTONOMY_CoProsperity_Realm", "regional", "granular", "ap", None, [], []),
        ("WPA", "west_papua", "West New Guinea Naval Admin", "西新几内亚海军民政部", "DHGE_AUTONOMY_Military_Gov", "regional", "granular", "ap", None, [], []),
        ("PNJ", "punjab", "Punjab Autonomous State", "旁遮普自治邦", "DHGE_AUTONOMY_CoProsperity_Realm", "regional", "granular", "ap", None, [], []),
        ("KSH", "kashmir", "Kashmir Protectorate", "克什米尔保护邦", "DHGE_AUTONOMY_CoProsperity_Realm", "regional", "granular", "ap", None, [], []),
        ("BAN", "bengal", "Republic of Bengal", "孟加拉协和共和国", "DHGE_AUTONOMY_CoProsperity_Realm", "regional", "granular", "ap", None, [], []),
        ("PAK", "pakistan", "Indus State of Pakistan", "巴基斯坦协和国", "DHGE_AUTONOMY_CoProsperity_Realm", "macro", "granular", "ap", None, [], []),
        ("BAL", "balochistan", "Balochistan Coast Admin", "俾路支海岸管区", "DHGE_AUTONOMY_Military_Gov", "regional", "granular", "ap", None, [], []),
        ("SGP", "syonan", "Syonan-to Special Municipality", "昭南特别市", "DHGE_AUTONOMY_Military_Gov", "minor", "granular", "ap", None, [], []),
        ("MCU", "macau", "Macau Naval Garrison", "澳门海军警备区", "DHGE_AUTONOMY_Military_Gov", "minor", "granular", "ap", None, [], []),
        ("NZL", "new_zealand", "New Zealand Co-Prosperity Realm", "新西兰协和自治领", "DHGE_AUTONOMY_CoProsperity_Realm", "regional", "macro", "ap", None, [], []),
        ("FIJ", "fiji", "Fiji Naval Administration", "斐济海军民政厅", "DHGE_AUTONOMY_Military_Gov", "minor", "granular", "ap", None, [], []),
        ("SOL", "solomons", "Solomon Islands Garrison", "所罗门群岛警备区", "DHGE_AUTONOMY_Military_Gov", "minor", "granular", "ap", 634, [], []),
        ("SAM", "samoa", "Samoa Naval Mandate", "萨摩亚南洋委任领", "DHGE_AUTONOMY_Military_Gov", "minor", "granular", "ap", 726, [], []),
        ("PNG", "papua", "Papua Imperial Administration", "巴布亚帝国民政厅", "DHGE_AUTONOMY_Military_Gov", "regional", "granular", "ap", None, [], []),
        ("NYO", "nanyo", "South Seas Mandate (Nan'yo-cho)", "南洋厅", "DHGE_AUTONOMY_Colonial_GovGen", "minor", "never", "ap", None, [], []),
        ("AMR", "amur", "Amur River Governorate", "黑龙江北岸总督区", "DHGE_AUTONOMY_Military_Gov", "regional", "granular", "ef", None, [], []),
        ("MGD", "magadan", "Okhotsk-Magadan Admin", "鄂霍次克-马加丹管区", "DHGE_AUTONOMY_Military_Gov", "regional", "granular", "ef", None, [], []),
        ("IRK", "irkutsk", "Irkutsk Buffer Republic", "伊尔库茨克缓冲国", "DHGE_AUTONOMY_Client_State", "regional", "granular", "ef", None, [], []),
        ("KRS", "krasnoyarsk", "Yenisei Military Admin", "叶尼塞军管区", "DHGE_AUTONOMY_Military_Gov", "regional", "granular", "ef", None, [], []),
        ("NVS", "novosibirsk", "West Siberia Directorate", "西西伯利亚执政区", "DHGE_AUTONOMY_Client_State", "regional", "granular", "ef", None, [], []),
        ("SUI", "suiyuan", "Suiyuan Pacification Regime", "绥远防共自治政府", "DHGE_AUTONOMY_Collaborator_State", "regional", "granular", "ap", 827, [827], []),
        ("SHD", "shandong", "Shandong Pacification Regime", "山东治安维持政府", "DHGE_AUTONOMY_Collaborator_State", "regional", "granular", "ap", 597, [597, 743, 1034], []),
        ("CAL", "california", "Pacific Republic of California", "加利福尼亚太平洋共和国", "DHGE_AUTONOMY_CoProsperity_Realm", "macro", "granular", "am", None, [], []),
        ("CHL", "chile", "Chilean Pacific Protectorate", "智利太平洋协和国", "DHGE_AUTONOMY_CoProsperity_Realm", "regional", "granular", "am", None, [], []),
        ("PRU", "peru", "Peruvian Pacific Protectorate", "秘鲁太平洋协和国", "DHGE_AUTONOMY_CoProsperity_Realm", "regional", "granular", "am", None, [], []),
        ("PAN", "panama", "Panama Canal Naval Zone", "巴拿马运河海军特区", "DHGE_AUTONOMY_Military_Gov", "minor", "granular", "am", None, [], []),
    ],
    "ITA": [
        ("TUN", "tunisia", "Crown of Tunisia", "意属突尼斯王国", "DHGE_AUTONOMY_Italian_Governatorato", "regional", "macro", "af", None, [], []),
        ("CRS", "corsica", "Governatorato di Corsica", "科西嘉总督区", "DHGE_AUTONOMY_Italian_Governatorato", "minor", "granular", "eu", None, [], []),
        ("MLT", "malta", "Governatorato di Malta", "马耳他总督区", "DHGE_AUTONOMY_Italian_Governatorato", "minor", "granular", "eu", None, [], []),
        ("CYP", "cyprus", "Governatorato di Cipro", "塞浦路斯总督区", "DHGE_AUTONOMY_Italian_Governatorato", "minor", "granular", "eu", None, [], []),
        ("ALB", "albania", "Kingdom of Albania (Personal Union)", "意属阿尔巴尼亚王国", "DHGE_AUTONOMY_Italian_Governatorato", "minor", "macro", "eu", None, [], []),
        ("MAC", "macedonia", "Governatorato di Macedonia", "马其顿总督区", "DHGE_AUTONOMY_Italian_Governatorato", "minor", "granular", "eu", None, [], []),
        ("SER", "serbia", "Protettorato di Serbia", "意属塞尔维亚保护国", "DHGE_AUTONOMY_Italian_Governatorato", "regional", "granular", "eu", None, [], []),
        ("SLV", "slovenia", "Provincia di Lubiana", "卢布尔雅那省总督区", "DHGE_AUTONOMY_Italian_Governatorato", "minor", "granular", "eu", None, [], []),
        ("BOS", "bosnia", "Protettorato di Bosnia", "波斯尼亚保护区", "DHGE_AUTONOMY_Italian_Governatorato", "regional", "granular", "eu", None, [], []),
        ("LBA", "libya", "Governatorato della Libia", "意属利比亚总督区", "DHGE_AUTONOMY_Italian_Governatorato", "regional", "macro", "af", None, [], []),
        ("ALG", "algeria", "Governatorato d'Algeria", "意属阿尔及利亚总督区", "DHGE_AUTONOMY_Italian_Governatorato", "macro", "granular", "af", None, [], []),
        ("MOR", "morocco", "Protettorato del Marocco", "意属摩洛哥保护国", "DHGE_AUTONOMY_Italian_Governatorato", "regional", "granular", "af", None, [], []),
        ("DJI", "djibouti", "Costa dei Somali (Gibuti)", "意属吉布提总督区", "DHGE_AUTONOMY_Italian_Governatorato", "minor", "granular", "af", None, [], []),
        ("KEN", "kenya", "Governatorato del Kenya", "意属肯尼亚总督区", "DHGE_AUTONOMY_Italian_Governatorato", "regional", "granular", "af", None, [], []),
        ("UGA", "uganda", "Governatorato dell'Uganda", "意属乌干达总督区", "DHGE_AUTONOMY_Italian_Governatorato", "regional", "granular", "af", None, [], []),
        ("TZN", "tanganyika", "Governatorato del Tanganica", "意属坦噶尼喀总督区", "DHGE_AUTONOMY_Italian_Governatorato", "regional", "granular", "af", None, [], []),
        ("SOM", "somalia", "Somalia Italiana", "意属索马里总督区", "DHGE_AUTONOMY_Italian_Governatorato", "regional", "granular", "af", None, [], []),
        ("ERI", "eritrea", "Eritrea Italiana", "意属厄立特里亚总督区", "DHGE_AUTONOMY_Italian_Governatorato", "minor", "granular", "af", None, [], []),
        ("ETH", "ethiopia", "Impero d'Etiopia (Viceré)", "意属埃塞俄比亚副王区", "DHGE_AUTONOMY_Italian_Governatorato", "macro", "granular", "af", None, [], []),
        ("YEM", "yemen", "Protettorato dello Yemen", "意属也门保护国", "DHGE_AUTONOMY_Italian_Governatorato", "minor", "granular", "af", None, [], []),
        ("OMA", "oman", "Protettorato dell'Oman", "意属阿曼保护国", "DHGE_AUTONOMY_Italian_Governatorato", "minor", "granular", "af", None, [], []),
        ("SYR", "syria", "Governatorato di Siria", "意属叙利亚总督区", "DHGE_AUTONOMY_Italian_Governatorato", "regional", "granular", "af", None, [], []),
        ("LEB", "lebanon", "Protettorato del Libano", "意属黎巴嫩保护国", "DHGE_AUTONOMY_Italian_Governatorato", "minor", "granular", "af", None, [], []),
        ("PAL", "palestine", "Governatorato di Palestina", "意属巴勒斯坦总督区", "DHGE_AUTONOMY_Italian_Governatorato", "minor", "granular", "af", None, [], []),
        ("JOR", "jordan", "Protettorato di Transgiordania", "意属外约旦保护国", "DHGE_AUTONOMY_Italian_Governatorato", "minor", "granular", "af", None, [], []),
        ("HEJ", "hejaz", "Protettorato dell'Hegiaz", "意属汉志保护国", "DHGE_AUTONOMY_Italian_Governatorato", "regional", "granular", "af", None, [], []),
        ("SAU", "arabia", "Protettorato d'Arabia", "意属阿拉伯保护国", "DHGE_AUTONOMY_Italian_Governatorato", "regional", "granular", "af", None, [], []),
        ("CAT", "catalonia", "Protettorato di Catalogna", "意属加泰罗尼亚保护国", "DHGE_AUTONOMY_Italian_Governatorato", "regional", "granular", "eu", None, [], []),
        ("ADU", "andalusia", "Protettorato d'Andalusia", "意属安达卢西亚保护国", "DHGE_AUTONOMY_Italian_Governatorato", "regional", "granular", "eu", None, [], []),
        ("BRT", "brittany", "Protettorato di Bretagna", "意属布列塔尼保护国", "DHGE_AUTONOMY_Italian_Governatorato", "minor", "granular", "eu", None, [], []),
        ("URG", "uruguay", "Protettorato dell'Uruguay", "乌拉圭拉丁保护国", "DHGE_AUTONOMY_Client_State", "minor", "granular", "am", None, [], []),
        ("BRA", "brazil", "Vicereame del Brasile", "意属巴西拉丁副王区", "DHGE_AUTONOMY_Italian_Governatorato", "macro", "granular", "am", None, [], []),
        ("PAU", "sao_paulo", "Repubblica di San Paolo", "圣保罗意裔自治共和国", "DHGE_AUTONOMY_Client_State", "regional", "granular", "am", None, [], []),
        ("CHL", "chile", "Protettorato del Cile", "意属智利保护国", "DHGE_AUTONOMY_Client_State", "regional", "granular", "am", None, [], []),
        ("PAR", "paraguay", "Protettorato del Paraguay", "意属巴拉圭保护国", "DHGE_AUTONOMY_Client_State", "regional", "granular", "am", None, [], []),
    ],
    "SPA": [
        ("COL", "new_granada", "Virreinato de Nueva Granada", "新格拉纳达副王区", "DHGE_AUTONOMY_Colonial_GovGen", "macro", "macro", "am", None, [], []),
        ("VEN", "venezuela", "Capitanía General de Venezuela", "委内瑞拉都督府", "DHGE_AUTONOMY_Colonial_GovGen", "regional", "granular", "am", None, [], []),
        ("ECU", "quito", "Real Audiencia de Quito", "基多检审庭辖区", "DHGE_AUTONOMY_Colonial_GovGen", "regional", "granular", "am", None, [], []),
        ("BOL", "charcas", "Alto Perú (Charcas)", "上秘鲁副王辖区", "DHGE_AUTONOMY_Colonial_GovGen", "regional", "granular", "am", None, [], []),
        ("CHL", "chile", "Capitanía General de Chile", "智利都督府", "DHGE_AUTONOMY_Colonial_GovGen", "regional", "granular", "am", None, [], []),
        ("PAR", "paraguay", "Intendencia del Paraguay", "巴拉圭总督区", "DHGE_AUTONOMY_Colonial_GovGen", "regional", "granular", "am", None, [], []),
        ("URG", "banda_oriental", "Banda Oriental", "东岸（乌拉圭）都督府", "DHGE_AUTONOMY_Colonial_GovGen", "minor", "granular", "am", None, [], []),
        ("PAN", "panama", "Castilla de Oro (Panamá)", "黄金卡斯蒂利亚-巴拿马辖区", "DHGE_AUTONOMY_Colonial_GovGen", "minor", "granular", "am", None, [], []),
        ("DOM", "santo_domingo", "Capitanía de Santo Domingo", "圣多明各都督府", "DHGE_AUTONOMY_Colonial_GovGen", "minor", "granular", "am", None, [], []),
        ("PHI", "filipinas", "Capitanía General de Filipinas", "西属菲律宾都督府", "DHGE_AUTONOMY_Colonial_GovGen", "regional", "macro", "ap", None, [], []),
        ("RIF", "rif", "Protectorado Español del Rif", "西属里夫保护领", "DHGE_AUTONOMY_Colonial_GovGen", "minor", "granular", "af", None, [], []),
        ("EQG", "guinea", "Guinea Española", "西属几内亚殖民地", "DHGE_AUTONOMY_Colonial_GovGen", "minor", "granular", "af", None, [], []),
        ("FLA", "flandes", "Países Bajos Españoles (Flandes)", "西属佛兰德斯总督区", "DHGE_AUTONOMY_Colonial_GovGen", "regional", "granular", "eu", None, [], []),
        ("WLN", "valonia", "Provincia de Valonia", "西属瓦隆总督区", "DHGE_AUTONOMY_Colonial_GovGen", "regional", "granular", "eu", None, [], []),
        ("LOM", "milan", "Ducado de Milán", "西属米兰公国", "DHGE_AUTONOMY_Client_State", "regional", "granular", "eu", None, [], []),
        ("SRD", "cerdena", "Virreinato de Cerdeña", "西属撒丁副王区", "DHGE_AUTONOMY_Client_State", "minor", "granular", "eu", None, [], []),
        ("SCL", "sicilia", "Virreinato de Sicilia", "西属西西里副王区", "DHGE_AUTONOMY_Client_State", "minor", "granular", "eu", None, [], []),
        ("POR", "portugal", "Reino Asociado de Portugal", "葡萄牙伊比利亚联合王国", "DHGE_AUTONOMY_Client_State", "regional", "granular", "eu", None, [], []),
        ("BRA", "brasil", "Virreinato del Brasil", "伊比利亚巴西副王区", "DHGE_AUTONOMY_Colonial_GovGen", "macro", "granular", "am", None, [], []),
        ("CAL", "alta_california", "Alta California", "上加利福尼亚总督区", "DHGE_AUTONOMY_Colonial_GovGen", "macro", "granular", "am", None, [], []),
        ("TEX", "tejas", "Provincia de Tejas", "西属德克萨斯总督区", "DHGE_AUTONOMY_Colonial_GovGen", "macro", "granular", "am", None, [], []),
        ("YUC", "yucatan", "Capitanía General de Yucatán", "尤卡坦都督府", "DHGE_AUTONOMY_Colonial_GovGen", "regional", "granular", "am", None, [], []),
    ],
    "SOV": [
        ("EGR", "ddr", "East Germany", "东德", "DHGE_AUTONOMY_Soviet_Sister_Republic", "macro", "macro", "eu", 1057, [1057, 64, 65, 61, 62], []),
        ("POL", "poland", "Poland", "波兰", "DHGE_AUTONOMY_Soviet_Sister_Republic", "macro", "macro", "eu", None, [], []),
        ("CZE", "czechoslovakia", "Czechoslovakia", "捷克斯洛伐克", "DHGE_AUTONOMY_Soviet_Sister_Republic", "macro", "macro", "eu", None, [], []),
        ("SLO", "slovakia", "Slovakia", "斯洛伐克", "DHGE_AUTONOMY_Soviet_Sister_Republic", "regional", "granular", "eu", None, [], []),
        ("HUN", "hungary", "Hungary", "匈牙利", "DHGE_AUTONOMY_Soviet_Sister_Republic", "macro", "macro", "eu", None, [], []),
        ("ROM", "romania", "Romania", "罗马尼亚", "DHGE_AUTONOMY_Soviet_Sister_Republic", "macro", "macro", "eu", None, [], []),
        ("BUL", "bulgaria", "Bulgaria", "保加利亚", "DHGE_AUTONOMY_Soviet_Sister_Republic", "regional", "macro", "eu", None, [], []),
        ("YUG", "yugoslavia", "Yugoslavia", "南斯拉夫", "DHGE_AUTONOMY_Soviet_Sister_Republic", "macro", "macro", "eu", None, [], []),
        ("ALB", "albania", "Albania", "阿尔巴尼亚", "DHGE_AUTONOMY_Soviet_Sister_Republic", "minor", "granular", "eu", None, [], []),
        ("FIN", "finland", "Finland", "芬兰", "DHGE_AUTONOMY_Soviet_Sister_Republic", "regional", "macro", "eu", None, [], []),
        ("NOR", "norway", "Norway", "挪威", "DHGE_AUTONOMY_Soviet_Sister_Republic", "regional", "granular", "eu", None, [], []),
        ("DEN", "denmark", "Denmark", "丹麦", "DHGE_AUTONOMY_Soviet_Sister_Republic", "regional", "granular", "eu", None, [], []),
        ("SWE", "sweden", "Sweden", "瑞典", "DHGE_AUTONOMY_Soviet_Sister_Republic", "macro", "granular", "eu", None, [], []),
        ("AUS", "austria", "Austria", "奥地利", "DHGE_AUTONOMY_Soviet_Sister_Republic", "regional", "granular", "eu", None, [], []),
        ("FRA", "france", "France", "法国", "DHGE_AUTONOMY_Soviet_Sister_Republic", "macro", "granular", "eu", None, [], []),
        ("ITA", "italy", "Italy", "意大利", "DHGE_AUTONOMY_Soviet_Sister_Republic", "macro", "granular", "eu", None, [], []),
        ("ENG", "britain", "Britain", "不列颠", "DHGE_AUTONOMY_Soviet_Sister_Republic", "macro", "granular", "eu", None, [], []),
        ("SPA", "spain", "Spain", "西班牙", "DHGE_AUTONOMY_Soviet_Sister_Republic", "macro", "granular", "eu", None, [], []),
        ("GRE", "greece", "Greece", "希腊", "DHGE_AUTONOMY_Soviet_Sister_Republic", "regional", "granular", "eu", None, [], []),
        ("TUR", "turkey", "Turkey", "土耳其", "DHGE_AUTONOMY_Soviet_Sister_Republic", "macro", "granular", "af", None, [], []),
        ("PER", "iran", "Iran", "伊朗", "DHGE_AUTONOMY_Soviet_Sister_Republic", "macro", "granular", "af", None, [], []),
        ("AFG", "afghanistan", "Afghanistan", "阿富汗", "DHGE_AUTONOMY_Soviet_Sister_Republic", "regional", "granular", "ap", None, [], []),
        ("AZS", "south_azerbaijan", "South Azerbaijan", "南阿塞拜疆", "DHGE_AUTONOMY_Soviet_Sister_Republic", "regional", "granular", "af", None, [], []),
        ("KHU", "khuzestan", "Khuzestan", "胡齐斯坦", "DHGE_AUTONOMY_Soviet_Sister_Republic", "regional", "granular", "af", None, [], []),
        ("KUR", "mahabad", "Mahabad Kurdistan", "马哈巴德库尔德斯坦", "DHGE_AUTONOMY_Soviet_Sister_Republic", "regional", "granular", "af", None, [], []),
        ("IRQ", "iraq", "Iraq", "伊拉克", "DHGE_AUTONOMY_Soviet_Sister_Republic", "regional", "granular", "af", None, [], []),
        ("SYR", "syria", "Syria", "叙利亚", "DHGE_AUTONOMY_Soviet_Sister_Republic", "regional", "granular", "af", None, [], []),
        ("DPR", "north_korea", "North Korea", "朝鲜", "DHGE_AUTONOMY_Soviet_Sister_Republic", "regional", "macro", "ap", 527, [527], []),
        ("HOK", "hokkaido", "Hokkaido", "北海道", "DHGE_AUTONOMY_Soviet_Sister_Republic", "regional", "granular", "ap", 536, [536], []),
        ("JAP", "japan", "Japan", "日本", "DHGE_AUTONOMY_Soviet_Sister_Republic", "macro", "granular", "ap", None, [], []),
        ("MAN", "manchuria", "Manchuria", "满洲", "DHGE_AUTONOMY_Soviet_Sister_Republic", "macro", "granular", "ap", None, [], []),
        ("MON", "mongolia", "Mongolia", "蒙古", "DHGE_AUTONOMY_Soviet_Sister_Republic", "regional", "granular", "ap", None, [], []),
        ("XIJ", "xinjiang", "Xinjiang", "新疆", "DHGE_AUTONOMY_Soviet_Sister_Republic", "regional", "granular", "ap", None, [], []),
        ("TIB", "tibet", "Tibet", "西藏", "DHGE_AUTONOMY_Soviet_Sister_Republic", "regional", "granular", "ap", 1339, [], []),
        ("SUI", "suiyuan", "Suiyuan", "绥远", "DHGE_AUTONOMY_Soviet_Sister_Republic", "regional", "granular", "ap", 827, [827], []),
        ("PRC", "china", "China", "中国", "DHGE_AUTONOMY_Soviet_Sister_Republic", "macro", "granular", "ap", None, [], []),
        ("RAJ", "india", "India", "印度", "DHGE_AUTONOMY_Soviet_Sister_Republic", "macro", "granular", "ap", None, [], []),
        ("PAK", "pakistan", "Pakistan", "巴基斯坦", "DHGE_AUTONOMY_Soviet_Sister_Republic", "macro", "granular", "ap", None, [], []),
        ("BAL", "balochistan", "Balochistan", "俾路支", "DHGE_AUTONOMY_Soviet_Sister_Republic", "regional", "granular", "ap", None, [], []),
        # SSR internal constituent republics (strictly player/never for AI so SOV stays cohesive!)
        ("EST", "estonia", "Estonia", "爱沙尼亚", "DHGE_AUTONOMY_Soviet_Sister_Republic", "regional", "never", "ef", None, [], []),
        ("LAT", "latvia", "Latvia", "拉脱维亚", "DHGE_AUTONOMY_Soviet_Sister_Republic", "regional", "never", "ef", None, [], []),
        ("LIT", "lithuania", "Lithuania", "立陶宛", "DHGE_AUTONOMY_Soviet_Sister_Republic", "regional", "never", "ef", None, [], []),
        ("BLR", "belarus", "Byelorussia", "白俄罗斯", "DHGE_AUTONOMY_Soviet_Sister_Republic", "macro", "never", "ef", None, [], []),
        ("UKR", "ukraine", "Ukraine", "乌克兰", "DHGE_AUTONOMY_Soviet_Sister_Republic", "macro", "never", "ef", None, [], []),
        ("GEO", "georgia", "Georgia", "格鲁吉亚", "DHGE_AUTONOMY_Soviet_Sister_Republic", "regional", "never", "ef", None, [], []),
        ("ARM", "armenia", "Armenia", "亚美尼亚", "DHGE_AUTONOMY_Soviet_Sister_Republic", "regional", "never", "ef", None, [], []),
        ("AZR", "azerbaijan", "Azerbaijan", "阿塞拜疆", "DHGE_AUTONOMY_Soviet_Sister_Republic", "regional", "never", "ef", None, [], []),
        ("KAZ", "kazakhstan", "Kazakhstan", "哈萨克斯坦", "DHGE_AUTONOMY_Soviet_Sister_Republic", "macro", "never", "ef", None, [], []),
        ("UZB", "uzbekistan", "Uzbekistan", "乌兹别克斯坦", "DHGE_AUTONOMY_Soviet_Sister_Republic", "regional", "never", "ef", None, [], []),
        ("TMS", "turkmenistan", "Turkmenistan", "土库曼斯坦", "DHGE_AUTONOMY_Soviet_Sister_Republic", "regional", "never", "ef", None, [], []),
        ("KYR", "kyrgyzstan", "Kirghizia", "吉尔吉斯斯坦", "DHGE_AUTONOMY_Soviet_Sister_Republic", "regional", "never", "ef", None, [], []),
        ("TAJ", "tajikistan", "Tajikistan", "塔吉克斯坦", "DHGE_AUTONOMY_Soviet_Sister_Republic", "regional", "never", "ef", None, [], []),
    ],
    "USA": [
        ("UOZ", "us_zone_germany", "U.S. Occupation Zone in Germany", "驻德美军占领区", "DHGE_AUTONOMY_Allied_Occupation_Zone", "macro", "macro", "eu", 55, [55, 52, 53, 54], []),
        ("WGR", "west_germany", "Federal Republic of Germany", "德意志联邦共和国（西德）", "DHGE_AUTONOMY_Client_Republic", "macro", "granular", "eu", 51, [51], []),
        ("JAP", "scap_japan", "SCAP Allied Occupation of Japan", "驻日盟军占领当局", "DHGE_AUTONOMY_Allied_Occupation_Zone", "macro", "macro", "ap", None, [], []),
        ("HOK", "hokkaido", "Hokkaido Allied Command", "北海道盟军管区", "DHGE_AUTONOMY_Allied_Occupation_Zone", "regional", "granular", "ap", 536, [536], []),
        ("KOR", "south_korea", "Republic of Korea (USAMGIK)", "大韩民国（美军政厅）", "DHGE_AUTONOMY_Client_Republic", "macro", "macro", "ap", None, [], []),
        ("RYU", "ryukyu", "USCAR Ryukyu Islands", "琉球列岛美民政府", "AUTONOMY_Insular_Government", "minor", "granular", "ap", None, [], []),
        ("VNS", "south_vietnam", "Republic of Vietnam", "越南共和国（南越）", "DHGE_AUTONOMY_Client_Republic", "regional", "granular", "ap", 286, [286], []),
        ("GUY", "guyana", "Insular Government of Guyana", "美属圭亚那岛屿政府", "AUTONOMY_Insular_Government", "minor", "granular", "am", None, [], []),
        ("PHI", "philippines", "Commonwealth of the Philippines", "菲律宾自治邦", "AUTONOMY_Insular_Government", "regional", "macro", "ap", None, [], []),
        ("CUB", "cuba", "Republic of Cuba (Associated)", "古巴美系联系共和国", "DHGE_AUTONOMY_Client_Republic", "regional", "granular", "am", None, [], []),
        ("PAN", "panama", "Panama Canal Authority", "巴拿马运河管区", "AUTONOMY_Insular_Government", "minor", "granular", "am", None, [], []),
        ("DOM", "dominican", "Dominican Protectorate", "多米尼加保护共和国", "AUTONOMY_Insular_Government", "minor", "granular", "am", None, [], []),
        ("HAI", "haiti", "Haitian Protectorate", "海地保护共和国", "AUTONOMY_Insular_Government", "minor", "granular", "am", None, [], []),
        ("JAM", "jamaica", "Insular Government of Jamaica", "牙买加岛屿政府", "AUTONOMY_Insular_Government", "minor", "granular", "am", None, [], []),
        ("BWI", "caribbean", "Caribbean Insular Federation", "加勒比美属岛屿联邦", "AUTONOMY_Insular_Government", "minor", "granular", "am", 689, [689, 690, 691, 692, 693, 308], []),
        ("SUR", "suriname", "Suriname Defense Territory", "苏里南防务托管区", "AUTONOMY_Insular_Government", "minor", "granular", "am", None, [], []),
        ("YUC", "yucatan", "Republic of Yucatán", "尤卡坦共和国", "DHGE_AUTONOMY_Client_Republic", "regional", "granular", "am", None, [], []),
        ("MEX", "mexico", "Mexican Free Republic", "墨西哥联系共和国", "DHGE_AUTONOMY_Client_Republic", "macro", "granular", "am", None, [], []),
        ("CAN", "canada", "Canadian Commonwealth", "加拿大北美联邦", "DHGE_AUTONOMY_Client_Republic", "macro", "granular", "am", None, [], []),
        ("QUE", "quebec", "Republic of Québec", "魁北克共和国", "DHGE_AUTONOMY_Client_Republic", "regional", "granular", "am", None, [], []),
        ("NFL", "newfoundland", "Newfoundland Atlantic Command", "纽芬兰大西洋防务领", "AUTONOMY_Insular_Government", "minor", "granular", "am", None, [], []),
        ("GRL", "greenland", "Greenland Defense Command", "格陵兰北极防务领", "AUTONOMY_Insular_Government", "minor", "granular", "eu", None, [], []),
        ("ICE", "iceland", "Iceland Defense Command", "冰岛北大西洋防务领", "AUTONOMY_Insular_Government", "minor", "granular", "eu", None, [], []),
        ("LIB", "liberia", "Associated Republic of Liberia", "利比里亚联系共和国", "DHGE_AUTONOMY_Client_Republic", "minor", "granular", "af", None, [], []),
        ("FSM", "micronesia", "Trust Territory of Micronesia", "密克罗尼西亚太平洋托管领", "AUTONOMY_Insular_Government", "minor", "granular", "ap", 684, [684, 647], []),
        ("MHL", "marshalls", "Marshall Islands Trust Territory", "马绍尔群岛托管领", "AUTONOMY_Insular_Government", "minor", "granular", "ap", 633, [], []),
        ("MRI", "marianas", "Northern Mariana Trust Territory", "马里亚纳群岛托管领", "AUTONOMY_Insular_Government", "minor", "granular", "ap", 638, [638, 646], []),
        ("NAU", "nauru", "Nauru Pacific Territory", "瑙鲁托管领", "AUTONOMY_Insular_Government", "minor", "granular", "ap", 725, [], []),
        ("SAM", "samoa", "Samoa Insular Territory", "萨摩亚岛屿托管领", "AUTONOMY_Insular_Government", "minor", "granular", "ap", 726, [], []),
        ("ITA", "italy", "Italian Republic (AMGOT)", "意大利盟军托管共和国", "DHGE_AUTONOMY_Client_Republic", "macro", "granular", "eu", None, [], []),
        ("FRA", "france", "Provisional Republic of France", "法兰西盟军托管共和国", "DHGE_AUTONOMY_Client_Republic", "macro", "granular", "eu", None, [], []),
        ("BRA", "brazil", "Republic of Brazil (Pan-American)", "巴西泛美联系共和国", "DHGE_AUTONOMY_Client_Republic", "macro", "granular", "am", None, [], []),
        ("VEN", "venezuela", "Republic of Venezuela (Pan-American)", "委内瑞拉泛美联系共和国", "DHGE_AUTONOMY_Client_Republic", "regional", "granular", "am", None, [], []),
        ("COL", "colombia", "Republic of Colombia (Pan-American)", "哥伦比亚泛美联系共和国", "DHGE_AUTONOMY_Client_Republic", "regional", "granular", "am", None, [], []),
    ],
    "ENG": [
        ("BOZ", "british_zone_germany", "British Occupation Zone in Germany", "驻德英军占领区", "DHGE_AUTONOMY_Allied_Occupation_Zone", "macro", "macro", "eu", 1183, [1183, 56, 57, 58, 59], []),
        ("WGR", "west_germany", "Federal Republic of Germany", "德意志联邦共和国（西德）", "DHGE_AUTONOMY_Client_Republic", "macro", "granular", "eu", 51, [51], []),
        ("HAN", "hanover", "Kingdom of Hanover (Personal Union)", "汉诺威共主王国", "AUTONOMY_Protectorate", "regional", "granular", "eu", 1044, [], []),
        ("OCC", "aquitaine", "Duchy of Aquitaine-Occitania", "阿基坦-奥克西塔尼亚保护领", "AUTONOMY_Protectorate", "regional", "granular", "eu", None, [], []),
        ("BRT", "brittany", "Protectorate of Brittany", "英属布列塔尼保护领", "AUTONOMY_Protectorate", "minor", "granular", "eu", None, [], []),
        ("SRD", "sardinia", "Protectorate of Sardinia", "英属撒丁保护领", "AUTONOMY_Protectorate", "minor", "granular", "eu", None, [], []),
        ("SCL", "sicily", "Kingdom of Sicily (British Protectorate)", "英属西西里保护国", "AUTONOMY_Protectorate", "minor", "granular", "eu", None, [], []),
        ("MLT", "malta", "Crown Colony of Malta", "马耳他直辖殖民地", "autonomy_dhge_crown_colony", "minor", "never", "eu", None, [], []),
        ("CYP", "cyprus", "Crown Colony of Cyprus", "塞浦路斯直辖殖民地", "autonomy_dhge_crown_colony", "minor", "never", "eu", None, [], []),
        ("GRE", "greece", "Kingdom of Greece (Commonwealth)", "希腊英系保护王国", "AUTONOMY_Protectorate", "regional", "granular", "eu", None, [], []),
        ("LBA", "libya", "British Military Administration Libya", "英属利比亚-昔兰尼加托管区", "DHGE_AUTONOMY_League_Mandate", "regional", "macro", "af", None, [], []),
        ("EGY", "egypt", "Kingdom of Egypt (Protectorate)", "埃及英系保护王国", "AUTONOMY_Protectorate", "macro", "granular", "af", None, [], []),
        ("SUD", "sudan", "Anglo-Egyptian Sudan", "英埃苏丹共管领", "AUTONOMY_Colony", "regional", "granular", "af", None, [], []),
        ("IRQ", "iraq", "Mandate of Iraq", "英属伊拉克托管王国", "DHGE_AUTONOMY_League_Mandate", "regional", "granular", "af", None, [], []),
        ("SYR", "syria", "Levantine Mandate of Syria", "英属叙利亚托管领", "DHGE_AUTONOMY_League_Mandate", "regional", "granular", "af", None, [], []),
        ("PAL", "palestine", "Mandatory Palestine", "英属巴勒斯坦托管地", "DHGE_AUTONOMY_League_Mandate", "minor", "never", "af", None, [], []),
        ("JOR", "transjordan", "Emirate of Transjordan", "英属外约旦酋长国", "DHGE_AUTONOMY_League_Mandate", "minor", "granular", "af", None, [], []),
        ("KUW", "kuwait", "Sheikhdom of Kuwait", "科威特保护酋长国", "AUTONOMY_Protectorate", "minor", "never", "af", None, [], []),
        ("OMA", "oman", "Sultanate of Muscat and Oman", "马斯喀特与阿曼保护国", "AUTONOMY_Protectorate", "minor", "never", "af", None, [], []),
        ("YEM", "yemen", "Aden & Yemen Protectorate", "亚丁与也门保护领", "AUTONOMY_Protectorate", "minor", "granular", "af", None, [], []),
        ("KEN", "kenya", "Colony of Kenya", "英属肯尼亚殖民地", "autonomy_dhge_crown_colony", "regional", "granular", "af", None, [], []),
        ("UGA", "uganda", "Protectorate of Uganda", "英属乌干达保护领", "AUTONOMY_Protectorate", "regional", "granular", "af", None, [], []),
        ("TZN", "tanganyika", "Tanganyika Territory", "英属坦噶尼喀托管地", "DHGE_AUTONOMY_League_Mandate", "regional", "granular", "af", None, [], []),
        ("NGA", "nigeria", "Colony of Nigeria", "英属尼日利亚殖民地", "autonomy_dhge_crown_colony", "macro", "granular", "af", None, [], []),
        ("GHA", "gold_coast", "Crown Colony of the Gold Coast", "英属黄金海岸殖民地", "autonomy_dhge_crown_colony", "regional", "granular", "af", None, [], []),
        ("ZAM", "n_rhodesia", "Northern Rhodesia", "英属北罗得西亚保护领", "AUTONOMY_Protectorate", "regional", "granular", "af", None, [], []),
        ("ZIM", "s_rhodesia", "Southern Rhodesia", "英属南罗得西亚自治殖民地", "AUTONOMY_Colony", "regional", "granular", "af", None, [], []),
        ("NAM", "sw_africa", "South West Africa Mandate", "英联邦西南非洲托管地", "DHGE_AUTONOMY_League_Mandate", "regional", "granular", "af", 541, [], []),
        ("MAD", "madagascar", "Madagascar Occupied Territory", "英属马达加斯加托管领", "AUTONOMY_Protectorate", "regional", "granular", "af", 543, [], []),
        ("RAJ", "india", "Dominion of India", "印度自治领", "AUTONOMY_Colony", "macro", "granular", "ap", None, [], []),
        ("PAK", "pakistan", "Dominion of Pakistan", "巴基斯坦自治领", "AUTONOMY_Colony", "macro", "granular", "ap", None, [], []),
        ("BAN", "bengal", "Presidency of Bengal", "孟加拉管辖区", "AUTONOMY_Colony", "regional", "granular", "ap", None, [], []),
        ("BRM", "burma", "British Burma", "英属缅甸殖民地", "autonomy_dhge_crown_colony", "regional", "granular", "ap", None, [], []),
        ("MAL", "malaya", "Malayan Union", "马来亚联邦", "autonomy_dhge_crown_colony", "regional", "granular", "ap", None, [], []),
        ("SGP", "singapore", "Straits Settlements (Singapore)", "海峡殖民地（新加坡）", "autonomy_dhge_crown_colony", "minor", "never", "ap", None, [], []),
        ("HKG", "hong_kong", "Crown Colony of Hong Kong", "英属香港直辖殖民地", "autonomy_dhge_crown_colony", "minor", "never", "ap", None, [], []),
        ("BWI", "west_indies", "British West Indies Federation", "英属西印度群岛联邦", "autonomy_dhge_crown_colony", "minor", "granular", "am", 689, [689, 690, 691, 692, 693, 308], []),
        ("GUY", "british_guiana", "British Guiana", "英属圭亚那殖民地", "autonomy_dhge_crown_colony", "minor", "never", "am", None, [], []),
        ("ARG", "river_plate", "Dominion of the River Plate", "拉普拉塔自治领", "AUTONOMY_Colony", "macro", "granular", "am", None, [], []),
        ("PAT", "patagonia", "Falkland-Patagonia Territory", "巴塔哥尼亚英联邦领", "autonomy_dhge_crown_colony", "regional", "granular", "am", None, [], []),
    ],
    "FRA": [
        ("FOZ", "french_zone_germany", "French Occupation Zone in Germany", "驻德法军占领区", "DHGE_AUTONOMY_Allied_Occupation_Zone", "macro", "macro", "eu", 807, [807, 42, 50], []),
        ("WGR", "west_germany", "West German Federation", "西德联邦共和国", "DHGE_AUTONOMY_French_Sister_State", "macro", "granular", "eu", 51, [51], []),
        ("SAR", "saar", "Saar Protectorate", "法属萨尔保护领", "AUTONOMY_Protectorate", "minor", "granular", "eu", 806, [806], []),
        ("RHI", "rhineland", "Rhenish Republic (Cisrhenania)", "莱茵兰姐妹共和国", "DHGE_AUTONOMY_French_Sister_State", "macro", "macro", "eu", None, [], []),
        ("BAD", "baden", "Grand Duchy of Baden (Rhine League)", "巴登莱茵邦联国", "DHGE_AUTONOMY_French_Sister_State", "regional", "granular", "eu", None, [], []),
        ("WUR", "wurttemberg", "State of Württemberg (Rhine League)", "符腾堡莱茵邦联国", "DHGE_AUTONOMY_French_Sister_State", "regional", "granular", "eu", None, [], []),
        ("BAV", "bavaria", "State of Bavaria (Rhine League)", "巴伐利亚莱茵邦联国", "DHGE_AUTONOMY_French_Sister_State", "regional", "granular", "eu", None, [], []),
        ("HAN", "westphalia", "State of Hanover-Westphalia", "汉诺威-威斯特伐利亚邦联国", "DHGE_AUTONOMY_French_Sister_State", "regional", "granular", "eu", 1044, [], []),
        ("SAX", "saxony", "State of Saxony (Rhine League)", "萨克森莱茵邦联国", "DHGE_AUTONOMY_French_Sister_State", "regional", "granular", "eu", None, [], []),
        ("PRS", "prussia", "Free State of Prussia", "普鲁士自由邦", "DHGE_AUTONOMY_French_Sister_State", "macro", "granular", "eu", 1057, [1057], []),
        ("POL", "warsaw", "Duchy / Republic of Warsaw", "华沙姐妹国（波兰）", "DHGE_AUTONOMY_French_Sister_State", "macro", "granular", "eu", None, [], []),
        ("CAT", "catalonia", "Catalan Sister Republic", "加泰罗尼亚姐妹共和国", "DHGE_AUTONOMY_French_Sister_State", "regional", "granular", "eu", None, [], []),
        ("LOM", "cisalpine", "Cisalpine Republic (Lombardy)", "山南（伦巴第）姐妹共和国", "DHGE_AUTONOMY_French_Sister_State", "regional", "granular", "eu", None, [], []),
        ("VNC", "venice", "Venetian Sister Republic", "威尼斯姐妹共和国", "DHGE_AUTONOMY_French_Sister_State", "regional", "granular", "eu", None, [], []),
        ("TSI", "parthenopean", "Parthenopean Republic (Naples)", "帕特诺佩（那不勒斯）共和国", "DHGE_AUTONOMY_French_Sister_State", "regional", "granular", "eu", None, [], []),
        ("BEL", "belgium", "Belgian Associated State", "比利时法兰西联盟国", "DHGE_AUTONOMY_French_Sister_State", "regional", "granular", "eu", None, [], []),
        ("WLN", "wallonia", "Republic of Wallonia", "瓦隆姐妹共和国", "DHGE_AUTONOMY_French_Sister_State", "regional", "granular", "eu", None, [], []),
        ("HOL", "batavia", "Batavian Sister Republic", "巴达维亚姐妹共和国", "DHGE_AUTONOMY_French_Sister_State", "regional", "granular", "eu", None, [], []),
        ("LUX", "luxembourg", "Protectorate of Luxembourg", "卢森堡法系保护国", "DHGE_AUTONOMY_French_Sister_State", "minor", "granular", "eu", None, [], []),
        ("SWI", "helvetia", "Helvetic Sister Republic", "赫尔维蒂姐妹共和国", "DHGE_AUTONOMY_French_Sister_State", "regional", "granular", "eu", 151, [], []),
        ("QUE", "new_france", "Republic of New France (Québec)", "新法兰西（魁北克）自治国", "autonomy_dhge_french_union_state", "regional", "granular", "am", None, [], []),
        ("HAI", "saint_domingue", "Saint-Domingue Union State", "圣多明各（海地）联盟国", "autonomy_dhge_french_union_state", "minor", "granular", "am", None, [], []),
        ("CAY", "guiana", "French Guiana Territory", "法属圭亚那领地", "autonomy_dhge_french_union_state", "minor", "never", "am", 310, [], []),
        ("FWI", "antilles", "French West Indies", "法属安的列斯群岛", "autonomy_dhge_french_union_state", "minor", "never", "am", 694, [694, 932], []),
        ("MOR", "morocco", "French Protectorate in Morocco", "法属摩洛哥保护国", "autonomy_dhge_french_union_state", "regional", "never", "af", None, [], []),
        ("ALG", "algeria", "French Union of Algeria", "阿尔及利亚法兰西联盟国", "autonomy_dhge_french_union_state", "macro", "never", "af", None, [], []),
        ("TUN", "tunisia", "French Protectorate of Tunisia", "法属突尼斯保护国", "autonomy_dhge_french_union_state", "regional", "never", "af", None, [], []),
        ("SEN", "senegal", "French Union of Senegal", "塞内加尔法兰西联盟国", "autonomy_dhge_french_union_state", "regional", "never", "af", None, [], []),
        ("COG", "congo", "Equatorial Congo Union State", "刚果法兰西联盟国", "autonomy_dhge_french_union_state", "macro", "granular", "af", None, [], []),
        ("MAD", "madagascar", "Malagasy Union State", "马达加斯加法兰西联盟国", "autonomy_dhge_french_union_state", "regional", "never", "af", 543, [], []),
        ("DJI", "djibouti", "French Somaliland (Djibouti)", "法属索马里兰（吉布提）", "autonomy_dhge_french_union_state", "minor", "never", "af", None, [], []),
        ("SYR", "syria", "Mandate of Syria", "法属叙利亚托管国", "autonomy_dhge_french_union_state", "regional", "never", "af", None, [], []),
        ("LEB", "lebanon", "Greater Lebanon Republic", "大黎巴嫩托管共和国", "autonomy_dhge_french_union_state", "minor", "never", "af", None, [], []),
        ("VIN", "vietnam", "State of Vietnam (French Union)", "越南法兰西联盟国", "autonomy_dhge_french_union_state", "regional", "never", "ap", None, [], []),
        ("VNS", "cochinchina", "Republic of Cochinchina", "交趾支那自治共和国", "autonomy_dhge_french_union_state", "regional", "granular", "ap", 286, [286], []),
        ("CAM", "cambodia", "Kingdom of Cambodia (French Union)", "柬埔寨法兰西联盟王国", "autonomy_dhge_french_union_state", "regional", "never", "ap", None, [], []),
        ("LAO", "laos", "Kingdom of Laos (French Union)", "老挝法兰西联盟王国", "autonomy_dhge_french_union_state", "regional", "never", "ap", None, [], []),
    ],
    "CHI": [
        ("KOR", "korea", "Provisional Republic of Korea", "大韩民国（中韩盟邦）", "DHGE_AUTONOMY_Client_Republic", "macro", "macro", "ap", None, [], []),
        ("RYU", "ryukyu", "Autonomous Kingdom of Ryukyu", "琉球托管邦", "DHGE_AUTONOMY_Tributary_State", "minor", "granular", "ap", None, [], []),
        ("VIN", "vietnam", "Vietnam Nationalist Ally State", "越南光复盟邦", "DHGE_AUTONOMY_Client_Republic", "regional", "granular", "ap", None, [], []),
        ("LAO", "laos", "Kingdom of Laos (Protectorate)", "老挝保护邦", "DHGE_AUTONOMY_Tributary_State", "regional", "granular", "ap", None, [], []),
        ("CAM", "cambodia", "Kingdom of Cambodia (Protectorate)", "柬埔寨保护邦", "DHGE_AUTONOMY_Tributary_State", "regional", "granular", "ap", None, [], []),
        ("BRM", "burma", "Burma Frontier Allied State", "缅甸西南盟邦", "DHGE_AUTONOMY_Client_Republic", "regional", "granular", "ap", None, [], []),
        ("SIA", "siam", "Siam Allied Kingdom", "暹罗友邦保护国", "DHGE_AUTONOMY_Client_Republic", "regional", "granular", "ap", None, [], []),
        ("SHN", "shan", "Shan Frontier Protectorate", "掸邦边疆保护领", "DHGE_AUTONOMY_Tributary_State", "regional", "granular", "ap", None, [], []),
        ("MAL", "malaya", "Malaya Overseas Chinese State", "马来亚自治盟邦", "DHGE_AUTONOMY_Client_Republic", "regional", "granular", "ap", None, [], []),
        ("SGP", "singapore", "Free Port of Singapore", "新加坡自由港特别区", "DHGE_AUTONOMY_Tributary_State", "minor", "granular", "ap", None, [], []),
        ("MON", "mongolia", "Outer Mongolia Autonomous State", "外蒙古自治邦", "DHGE_AUTONOMY_Tributary_State", "regional", "never", "ap", None, [], []),
        ("TAN", "tuva", "Tannu Uriankhai Frontier Territory", "唐努乌梁海自治领", "DHGE_AUTONOMY_Tributary_State", "minor", "never", "ap", None, [], []),
        ("FES", "outer_manchuria", "Outer Manchuria Garrison Zone", "外东北护疆管区", "DHGE_AUTONOMY_Military_Gov", "macro", "granular", "ef", None, [], []),
        ("HOK", "hokkaido", "Hokkaido Occupation Zone", "北海道驻军占领区", "DHGE_AUTONOMY_Allied_Occupation_Zone", "regional", "granular", "ap", 536, [536], []),
        ("JAP", "japan", "Allied Occupation of Japan (ROC)", "驻日中国占领区", "DHGE_AUTONOMY_Allied_Occupation_Zone", "macro", "macro", "ap", None, [], []),
        ("PHI", "philippines", "Republic of the Philippines (Ally)", "菲律宾南洋盟邦", "DHGE_AUTONOMY_Client_Republic", "regional", "granular", "ap", None, [], []),
        ("INS", "indonesia", "Republic of Nusantara", "南洋群岛（印尼）盟邦", "DHGE_AUTONOMY_Client_Republic", "macro", "granular", "ap", None, [], []),
    ],
    "PRC": [
        ("DPR", "dprk", "Democratic People's Republic of Korea", "朝鲜民主主义人民共和国", "DHGE_AUTONOMY_Asian_Peoples_Republic", "regional", "macro", "ap", 527, [527], []),
        ("RYU", "ryukyu", "Ryukyu People's Autonomous Region", "琉球人民自治区", "DHGE_AUTONOMY_Asian_Peoples_Republic", "minor", "granular", "ap", None, [], []),
        ("VIN", "vietnam", "Democratic Republic of Vietnam", "越南民主共和国", "DHGE_AUTONOMY_Asian_Peoples_Republic", "regional", "macro", "ap", None, [], []),
        ("LAO", "laos", "Lao People's Democratic Republic", "老挝人民民主共和国", "DHGE_AUTONOMY_Asian_Peoples_Republic", "regional", "granular", "ap", None, [], []),
        ("CAM", "cambodia", "People's Republic of Kampuchea", "柬埔寨人民共和国", "DHGE_AUTONOMY_Asian_Peoples_Republic", "regional", "granular", "ap", None, [], []),
        ("BRM", "burma", "People's Republic of Burma", "缅甸人民共和国", "DHGE_AUTONOMY_Asian_Peoples_Republic", "regional", "granular", "ap", None, [], []),
        ("SIA", "thailand", "People's Republic of Thailand", "泰国人民共和国", "DHGE_AUTONOMY_Asian_Peoples_Republic", "regional", "granular", "ap", None, [], []),
        ("SHN", "shan", "Shan People's Autonomous Zone", "掸邦人民自治区", "DHGE_AUTONOMY_Asian_Peoples_Republic", "regional", "granular", "ap", None, [], []),
        ("MAL", "malaya", "Malayan People's Republic", "马来亚人民共和国", "DHGE_AUTONOMY_Asian_Peoples_Republic", "regional", "granular", "ap", None, [], []),
        ("SGP", "singapore", "Singapore People's Commune", "新加坡人民公社", "DHGE_AUTONOMY_Asian_Peoples_Republic", "minor", "granular", "ap", None, [], []),
        ("MON", "mongolia", "Mongolian People's Republic", "蒙古人民共和国", "DHGE_AUTONOMY_Asian_Peoples_Republic", "regional", "granular", "ap", None, [], []),
        ("HOK", "hokkaido", "Hokkaido People's Republic", "北海道人民共和国", "DHGE_AUTONOMY_Asian_Peoples_Republic", "regional", "granular", "ap", 536, [536], []),
        ("JAP", "japan", "Japanese People's Republic", "日本人民共和国", "DHGE_AUTONOMY_Asian_Peoples_Republic", "macro", "macro", "ap", None, [], []),
        ("PHI", "philippines", "Philippine People's Republic", "菲律宾人民共和国", "DHGE_AUTONOMY_Asian_Peoples_Republic", "regional", "granular", "ap", None, [], []),
        ("INS", "indonesia", "People's Republic of Indonesia", "印度尼西亚人民共和国", "DHGE_AUTONOMY_Asian_Peoples_Republic", "macro", "granular", "ap", None, [], []),
        ("RAJ", "india", "People's Republic of India", "印度人民共和国", "DHGE_AUTONOMY_Asian_Peoples_Republic", "macro", "granular", "ap", None, [], []),
        ("PAK", "pakistan", "People's Republic of Pakistan", "巴基斯坦人民共和国", "DHGE_AUTONOMY_Asian_Peoples_Republic", "macro", "granular", "ap", None, [], []),
        ("BAN", "bengal", "People's Republic of Bengal", "孟加拉人民共和国", "DHGE_AUTONOMY_Asian_Peoples_Republic", "regional", "granular", "ap", None, [], []),
        ("KAZ", "kazakhstan", "Kazakh People's Republic", "哈萨克斯坦人民共和国", "DHGE_AUTONOMY_Asian_Peoples_Republic", "macro", "granular", "ef", None, [], []),
    ],
}

REGIONALS_BESPOKE: dict[str, list[tuple]] = {
    # Axis minor additions (placed in DHGE_v401_axis_puppets_cat; skips v401 tags automatically)
    "HUN": [
        ("SLO", "upper_hungary", "Felvidék Autonomous Governorate", "上匈牙利（斯洛伐克）总督区", "DHGE_AUTONOMY_Client_State", "regional", "granular", "eu", None, [], []),
        ("TRN", "transylvania", "Principality of Transylvania", "特兰西瓦尼亚公国", "DHGE_AUTONOMY_Client_State", "regional", "granular", "eu", None, [], []),
        ("SER", "serbia", "Hungarian Banate of Serbia", "匈属塞尔维亚总督区", "DHGE_AUTONOMY_Military_Gov", "regional", "granular", "eu", None, [], []),
        ("BOS", "bosnia", "Condominium of Bosnia", "匈属波斯尼亚共管领", "DHGE_AUTONOMY_Client_State", "regional", "granular", "eu", None, [], []),
        ("ROM", "wallachia", "Protectorate of Romania", "匈属罗马尼亚保护国", "DHGE_AUTONOMY_Client_State", "macro", "granular", "eu", None, [], []),
        ("AUS", "austria", "Austrian Crown Regency", "奥地利共主摄政区", "DHGE_AUTONOMY_Client_State", "regional", "granular", "eu", None, [], []),
    ],
    "ROM": [
        ("CRM", "crimea", "Romanian Governorate of Crimea", "罗属克里米亚总督区", "DHGE_AUTONOMY_Military_Gov", "minor", "granular", "ef", 137, [137], []),
        ("BUL", "bulgaria", "Danubian Protectorate of Bulgaria", "罗属保加利亚保护国", "DHGE_AUTONOMY_Client_State", "regional", "granular", "eu", None, [], []),
        ("HUN", "hungary", "Tisza Protectorate of Hungary", "罗属匈牙利保护国", "DHGE_AUTONOMY_Client_State", "regional", "granular", "eu", None, [], []),
        ("GRE", "greece", "Vlach-Hellenic Protectorate", "罗属希腊保护国", "DHGE_AUTONOMY_Client_State", "regional", "granular", "eu", None, [], []),
    ],
    "BUL": [
        ("MAC", "macedonia", "Vardar Governorate of Macedonia", "保属马其顿总督区", "DHGE_AUTONOMY_Military_Gov", "minor", "granular", "eu", None, [], []),
        ("SER", "morava", "Morava Inspectorate (Serbia)", "摩拉瓦（塞尔维亚）军政区", "DHGE_AUTONOMY_Military_Gov", "regional", "granular", "eu", None, [], []),
        ("ALB", "albania", "Albanian Balkan Protectorate", "保属阿尔巴尼亚保护国", "DHGE_AUTONOMY_Client_State", "minor", "granular", "eu", None, [], []),
        ("ROM", "dobruja_rom", "North Danubian Protectorate", "保属罗马尼亚保护国", "DHGE_AUTONOMY_Client_State", "macro", "granular", "eu", None, [], []),
    ],
    "FIN": [
        ("EST", "estonia", "Estonian Finnic Sister State", "爱沙尼亚芬兰-乌戈尔盟邦", "DHGE_AUTONOMY_Client_State", "regional", "granular", "ef", None, [], []),
        ("LAT", "latvia", "Livonian Buffer State", "拉脱维亚缓冲国", "DHGE_AUTONOMY_Client_State", "regional", "granular", "ef", None, [], []),
        ("NOR", "finnmark_nor", "Norwegian Nordic Protectorate", "芬属挪威保护国", "DHGE_AUTONOMY_Client_State", "regional", "granular", "eu", None, [], []),
    ],

    # Non-Axis Regional Powers (placed in DHGE_v410_global_puppets_cat)
    "POL": [
        ("BLR", "belarus", "Intermarium Republic of Belarus", "白俄罗斯海间联邦邦国", "DHGE_AUTONOMY_Client_State", "macro", "macro", "ef", None, [], []),
        ("UKR", "ukraine", "Intermarium Republic of Ukraine", "乌克兰海间联邦邦国", "DHGE_AUTONOMY_Client_State", "macro", "macro", "ef", None, [], []),
        ("LIT", "lithuania", "Grand Duchy of Lithuania", "立陶宛大公国（波立联邦）", "DHGE_AUTONOMY_Client_State", "regional", "granular", "ef", None, [], []),
        ("LAT", "latvia", "Duchy of Livonia-Latvia", "利沃尼亚-拉脱维亚盟邦", "DHGE_AUTONOMY_Client_State", "regional", "granular", "ef", None, [], []),
        ("EST", "estonia", "Republic of Estonia (Intermarium)", "爱沙尼亚海间盟邦", "DHGE_AUTONOMY_Client_State", "regional", "granular", "ef", None, [], []),
        ("PRS", "prussia", "Duchy of Prussia (Polish Fief)", "普鲁士波属保护邦", "DHGE_AUTONOMY_Client_State", "macro", "granular", "eu", 1057, [1057], []),
        ("SIL", "silesia", "Autonomous Silesia", "西里西亚自治邦", "DHGE_AUTONOMY_Client_State", "regional", "granular", "eu", None, [], []),
        ("SLO", "slovakia", "Slovak Intermarium State", "斯洛伐克海间盟邦", "DHGE_AUTONOMY_Client_State", "regional", "granular", "eu", None, [], []),
        ("CZE", "bohemia", "Bohemian-Moravian Ally State", "捷克海间盟邦", "DHGE_AUTONOMY_Client_State", "regional", "granular", "eu", None, [], []),
        ("MAD", "madagascar", "Polish Colonial Territory Madagascar", "波属马达加斯加殖民领", "DHGE_AUTONOMY_Colonial_GovGen", "regional", "never", "af", 543, [], []),
    ],
    "TUR": [
        ("SYR", "syria", "Vilayet of Syria", "土属叙利亚行省保护国", "AUTONOMY_Protectorate", "regional", "macro", "af", None, [], []),
        ("IRQ", "iraq", "Vilayet of Baghdad-Mosul", "巴格达-摩苏尔保护国", "AUTONOMY_Protectorate", "regional", "macro", "af", None, [], []),
        ("LEB", "lebanon", "Mutasarrifate of Lebanon", "黎巴嫩自治保护区", "AUTONOMY_Protectorate", "minor", "granular", "af", None, [], []),
        ("PAL", "palestine", "Mutasarrifate of Jerusalem", "耶路撒冷-巴勒斯坦保护区", "AUTONOMY_Protectorate", "minor", "granular", "af", None, [], []),
        ("JOR", "jordan", "Emirate of Transjordan", "外约旦保护国", "AUTONOMY_Protectorate", "minor", "granular", "af", None, [], []),
        ("HEJ", "hejaz", "Sharifate of Hejaz", "汉志谢里夫保护国", "AUTONOMY_Protectorate", "regional", "granular", "af", None, [], []),
        ("EGY", "egypt", "Khedivate of Egypt", "埃及赫迪夫保护国", "AUTONOMY_Protectorate", "macro", "granular", "af", None, [], []),
        ("LBA", "tripolitania", "Vilayet of Tripolitania", "的黎波里塔尼亚保护领", "AUTONOMY_Protectorate", "regional", "granular", "af", None, [], []),
        ("GRE", "rumelia", "Protectorate of Greece", "土属希腊保护国", "AUTONOMY_Protectorate", "regional", "granular", "eu", None, [], []),
        ("BUL", "bulgaria", "Principality of Bulgaria", "保加利亚附庸公国", "AUTONOMY_Protectorate", "regional", "granular", "eu", None, [], []),
        ("CYP", "cyprus", "Republic of Cyprus (Turkish)", "塞浦路斯土属保护领", "AUTONOMY_Protectorate", "minor", "granular", "eu", None, [], []),
        ("AZR", "azerbaijan", "Sister Republic of Azerbaijan", "阿塞拜疆突厥兄弟国", "DHGE_AUTONOMY_Client_State", "regional", "macro", "ef", None, [], []),
        ("AZS", "south_azerbaijan", "South Azerbaijan Autonomous State", "南阿塞拜疆突厥自治邦", "DHGE_AUTONOMY_Client_State", "regional", "granular", "af", None, [], []),
        ("GEO", "georgia", "Caucasus Protectorate of Georgia", "格鲁吉亚高加索保护国", "AUTONOMY_Protectorate", "regional", "granular", "ef", None, [], []),
        ("ARM", "armenia", "Protectorate of Armenia", "亚美尼亚保护区", "AUTONOMY_Protectorate", "regional", "granular", "ef", None, [], []),
        ("CRM", "crimea", "Crimean Khanate / Protectorate", "克里米亚保护国", "AUTONOMY_Protectorate", "minor", "granular", "ef", 137, [137], []),
        ("TMS", "turkmenistan", "Turkic Republic of Turkmenistan", "土库曼斯坦突厥盟邦", "DHGE_AUTONOMY_Client_State", "regional", "granular", "ef", None, [], []),
        ("UZB", "uzbekistan", "Turkic Republic of Uzbekistan", "乌兹别克斯坦突厥盟邦", "DHGE_AUTONOMY_Client_State", "regional", "granular", "ef", None, [], []),
        ("KAZ", "kazakhstan", "Turkic Republic of Kazakhstan", "哈萨克斯坦突厥盟邦", "DHGE_AUTONOMY_Client_State", "macro", "granular", "ef", None, [], []),
    ],
    "PER": [
        ("IRQ", "mesopotamia", "Satrapy of Mesopotamia (Iraq)", "伊拉克-两河保护国", "AUTONOMY_Protectorate", "regional", "macro", "af", None, [], []),
        ("AFG", "khorasan", "Eastern Khorasan (Afghanistan)", "呼罗珊-阿富汗保护国", "AUTONOMY_Protectorate", "regional", "macro", "ap", None, [], []),
        ("AZR", "shirvan", "Governorate of Shirvan (Azerbaijan)", "设拉子-阿塞拜疆保护领", "AUTONOMY_Protectorate", "regional", "granular", "ef", None, [], []),
        ("ARM", "erivan", "Governorate of Erivan (Armenia)", "埃里温-亚美尼亚保护领", "AUTONOMY_Protectorate", "regional", "granular", "ef", None, [], []),
        ("GEO", "kartli", "Protectorate of Georgia", "伊朗属格鲁吉亚保护国", "AUTONOMY_Protectorate", "regional", "granular", "ef", None, [], []),
        ("TMS", "transcaspia", "Governorate of Merv (Turkmenistan)", "木鹿-土库曼保护领", "AUTONOMY_Protectorate", "regional", "granular", "ef", None, [], []),
        ("TAJ", "sogdia", "Sister State of Tajikistan", "塔吉克波斯盟邦", "DHGE_AUTONOMY_Client_State", "regional", "granular", "ef", None, [], []),
        ("BAL", "balochistan", "Makran-Balochistan Protectorate", "莫克兰-俾路支保护领", "AUTONOMY_Protectorate", "regional", "granular", "ap", None, [], []),
        ("KUW", "kuwait", "Persian Gulf Protectorate Kuwait", "科威特波斯湾保护领", "AUTONOMY_Protectorate", "minor", "granular", "af", None, [], []),
        ("OMA", "oman", "Strait of Hormuz Protectorate Oman", "阿曼霍尔木兹保护国", "AUTONOMY_Protectorate", "minor", "granular", "af", None, [], []),
    ],
    "GRE": [
        ("TUR", "anatolia", "Anatolian Occupation Republic", "安纳托利亚希腊托管国", "DHGE_AUTONOMY_Military_Gov", "macro", "granular", "af", None, [], []),
        ("CYP", "cyprus", "Hellenic Republic of Cyprus", "塞浦路斯希腊自治邦", "DHGE_AUTONOMY_Client_State", "minor", "granular", "eu", None, [], []),
        ("ALB", "epirus_alb", "Protectorate of Albania", "希腊属阿尔巴尼亚保护国", "AUTONOMY_Protectorate", "minor", "granular", "eu", None, [], []),
        ("BUL", "bulgaria", "Thracian-Bulgarian Protectorate", "希腊属保加利亚保护国", "AUTONOMY_Protectorate", "regional", "granular", "eu", None, [], []),
        ("MAC", "macedonia", "Autonomous Macedonia", "北马其顿保护区", "AUTONOMY_Protectorate", "minor", "granular", "eu", None, [], []),
        ("EGY", "alexandria", "Protectorate of Egypt", "亚历山大-埃及保护国", "AUTONOMY_Protectorate", "macro", "granular", "af", None, [], []),
    ],
    "POR": [
        ("BRA", "brazil", "United Kingdom of Brazil", "巴西葡语共主王国", "DHGE_AUTONOMY_Colonial_GovGen", "macro", "granular", "am", None, [], []),
        ("ANG", "angola", "Overseas Province of Angola", "葡属安哥拉海外省", "DHGE_AUTONOMY_Colonial_GovGen", "regional", "never", "af", None, [], []),
        ("MZB", "mozambique", "Overseas Province of Mozambique", "葡属莫桑比克海外省", "DHGE_AUTONOMY_Colonial_GovGen", "regional", "never", "af", None, [], []),
        ("CVE", "cabo_verde", "Province of Cape Verde", "葡属佛得角海外省", "DHGE_AUTONOMY_Colonial_GovGen", "minor", "never", "af", 702, [], []),
        ("STP", "sao_tome", "Province of São Tomé", "葡属圣多美海外省", "DHGE_AUTONOMY_Colonial_GovGen", "minor", "never", "af", 705, [], []),
        ("MCU", "macau", "Territory of Macau", "葡属澳门总督区", "DHGE_AUTONOMY_Colonial_GovGen", "minor", "never", "ap", None, [], []),
        ("URG", "cisplatina", "Province of Cisplatina (Uruguay)", "西斯普拉蒂纳（乌拉圭）省", "DHGE_AUTONOMY_Colonial_GovGen", "minor", "granular", "am", None, [], []),
    ],
    "HOL": [
        ("INS", "indonesia", "Netherlands-Indonesian Union", "荷属东印度联邦", "AUTONOMY_Colony", "macro", "granular", "ap", None, [], []),
        ("SUR", "suriname", "Suriname Constituent Country", "荷属苏里南自治领", "AUTONOMY_Colony", "minor", "never", "am", None, [], []),
        ("SAF", "cape_colony", "New Cape Commonwealth", "荷语南非开普自治邦", "AUTONOMY_Colony", "macro", "granular", "af", None, [], []),
        ("FLA", "flanders", "Associated State of Flanders", "佛兰德斯低地盟邦", "DHGE_AUTONOMY_Client_State", "regional", "granular", "eu", None, [], []),
        ("BEL", "southern_netherlands", "Southern Netherlands Regency", "南尼德兰（比利时）盟邦", "DHGE_AUTONOMY_Client_State", "regional", "granular", "eu", None, [], []),
        ("RHI", "rhineland", "Lower Rhine Buffer State", "下莱茵缓冲保护国", "DHGE_AUTONOMY_Client_State", "macro", "granular", "eu", None, [], []),
    ],
    "BEL": [
        ("COG", "congo", "Belgian Congo Governorate", "比属刚果总督区", "AUTONOMY_Colony", "macro", "never", "af", None, [], []),
        ("RWA", "rwanda", "Ruanda Mandate Territory", "比属卢旺达托管地", "DHGE_AUTONOMY_League_Mandate", "minor", "never", "af", None, [], []),
        ("BRD", "urundi", "Urundi Mandate Territory", "比属乌隆迪托管地", "DHGE_AUTONOMY_League_Mandate", "minor", "never", "af", None, [], []),
        ("LUX", "luxembourg", "Union State of Luxembourg", "卢森堡比卢联盟国", "DHGE_AUTONOMY_Client_State", "minor", "granular", "eu", None, [], []),
        ("HOL", "netherlands", "Northern Lowlands Union", "荷兰比卢联盟国", "DHGE_AUTONOMY_Client_State", "regional", "granular", "eu", None, [], []),
    ],
    "SWE": [
        ("NOR", "norway", "United Kingdom of Norway", "挪威北欧共主邦", "DHGE_AUTONOMY_Client_State", "regional", "granular", "eu", None, [], []),
        ("DEN", "denmark", "Nordic Realm of Denmark", "丹麦北欧盟邦", "DHGE_AUTONOMY_Client_State", "regional", "granular", "eu", None, [], []),
        ("FIN", "finland", "Grand Duchy of Finland", "芬兰瑞芬联盟邦", "DHGE_AUTONOMY_Client_State", "regional", "granular", "eu", None, [], []),
        ("EST", "estonia", "Dominion of Swedish Estonia", "瑞属爱沙尼亚总督领", "AUTONOMY_Protectorate", "regional", "granular", "ef", None, [], []),
        ("LAT", "livonia", "Dominion of Swedish Livonia", "瑞属利沃尼亚总督领", "AUTONOMY_Protectorate", "regional", "granular", "ef", None, [], []),
        ("KRL", "karelia", "Protectorate of Karelia", "瑞属卡累利阿保护领", "AUTONOMY_Protectorate", "regional", "granular", "ef", None, [], []),
    ],
    "NOR": [
        ("ICE", "iceland", "North Atlantic Realm of Iceland", "冰岛挪威共主邦", "DHGE_AUTONOMY_Client_State", "minor", "granular", "eu", None, [], []),
        ("GRL", "greenland", "Erik the Red's Land (Greenland)", "格陵兰挪威领", "AUTONOMY_Colony", "minor", "granular", "eu", None, [], []),
        ("FAR", "faroe", "Faroe Islands Autonomous Territory", "法罗群岛自治领", "AUTONOMY_Colony", "minor", "granular", "eu", None, [], []),
        ("SWE", "sweden", "Nordic Associate of Sweden", "瑞典北欧盟邦", "DHGE_AUTONOMY_Client_State", "macro", "granular", "eu", None, [], []),
        ("SCO", "scotland", "North Sea Realm of Scotland", "苏格兰北海盟邦", "DHGE_AUTONOMY_Client_State", "regional", "granular", "eu", None, [], []),
    ],
    "DEN": [
        ("NOR", "norway", "Crown of Norway (Kalmar)", "挪威卡尔马联盟邦", "DHGE_AUTONOMY_Client_State", "regional", "granular", "eu", None, [], []),
        ("SWE", "sweden", "Crown of Sweden (Kalmar)", "瑞典卡尔马联盟邦", "DHGE_AUTONOMY_Client_State", "macro", "granular", "eu", None, [], []),
        ("ICE", "iceland", "Kingdom of Iceland", "冰岛共主王国", "AUTONOMY_Colony", "minor", "never", "eu", None, [], []),
        ("GRL", "greenland", "Territory of Greenland", "丹属格陵兰自治领", "AUTONOMY_Colony", "minor", "never", "eu", None, [], []),
        ("FAR", "faroe", "Faroe Islands", "丹属法罗群岛自治领", "AUTONOMY_Colony", "minor", "never", "eu", None, [], []),
    ],
    "BRA": [
        ("URG", "cisplatina", "Province of Cisplatina (Uruguay)", "乌拉圭（西斯普拉蒂纳）保护国", "DHGE_AUTONOMY_Client_State", "minor", "granular", "am", None, [], []),
        ("PAR", "paraguay", "Protectorate of Paraguay", "巴属巴拉圭保护国", "DHGE_AUTONOMY_Client_State", "regional", "granular", "am", None, [], []),
        ("BOL", "bolivia", "Andean Partner Bolivia", "玻利维亚保护国", "DHGE_AUTONOMY_Client_State", "regional", "granular", "am", None, [], []),
        ("ARG", "argentina", "La Plata Associated Republic", "阿根廷南美盟邦", "DHGE_AUTONOMY_Client_State", "macro", "granular", "am", None, [], []),
        ("PAT", "patagonia", "Republic of Patagonia", "巴塔哥尼亚保护国", "DHGE_AUTONOMY_Client_State", "regional", "granular", "am", None, [], []),
        ("GUY", "guyana", "Protectorate of Guyana", "巴属圭亚那保护领", "AUTONOMY_Protectorate", "minor", "granular", "am", None, [], []),
        ("SUR", "suriname", "Protectorate of Suriname", "巴属苏里南保护领", "AUTONOMY_Protectorate", "minor", "granular", "am", None, [], []),
        ("CAY", "cayenne", "Territory of Cayenne", "巴属卡宴保护领", "AUTONOMY_Protectorate", "minor", "granular", "am", 310, [], []),
        ("VEN", "venezuela", "Northern Amazon Protectorate", "委内瑞拉保护国", "DHGE_AUTONOMY_Client_State", "regional", "granular", "am", None, [], []),
        ("ANG", "angola", "South Atlantic Commonwealth Angola", "安哥拉南大西洋葡语盟邦", "AUTONOMY_Colony", "regional", "granular", "af", None, [], []),
    ],
    "ARG": [
        ("URG", "uruguay", "Oriental Province (Uruguay)", "拉普拉塔乌拉圭盟邦", "DHGE_AUTONOMY_Client_State", "minor", "granular", "am", None, [], []),
        ("PAR", "paraguay", "Upper Paraná Protectorate", "巴拉圭拉普拉塔盟邦", "DHGE_AUTONOMY_Client_State", "regional", "granular", "am", None, [], []),
        ("BOL", "upper_peru", "Upper Peru Associated State", "玻利维亚拉普拉塔盟邦", "DHGE_AUTONOMY_Client_State", "regional", "granular", "am", None, [], []),
        ("CHL", "chile", "Trans-Andean Republic of Chile", "智利安第斯盟邦", "DHGE_AUTONOMY_Client_State", "regional", "granular", "am", None, [], []),
        ("RGS", "rio_grande", "Riograndense Buffer Republic", "南里奥格兰德缓冲共和国", "DHGE_AUTONOMY_Client_State", "regional", "granular", "am", 502, [502], []),
        ("PAU", "sao_paulo", "Republic of São Paulo", "圣保罗缓冲共和国", "DHGE_AUTONOMY_Client_State", "regional", "granular", "am", None, [], []),
        ("BRA", "brazil", "Republic of Brazil (Southern Cone)", "巴西附庸共和国", "DHGE_AUTONOMY_Client_State", "macro", "granular", "am", None, [], []),
    ],
    "MEX": [
        ("TEX", "texas", "Autonomous State of Texas", "德克萨斯墨系自治邦", "DHGE_AUTONOMY_Client_State", "macro", "granular", "am", None, [], []),
        ("CAL", "california", "State of Alta California", "上加利福尼亚墨系自治邦", "DHGE_AUTONOMY_Client_State", "macro", "granular", "am", None, [], []),
        ("CUB", "cuba", "Caribbean Partner Cuba", "古巴加勒比盟邦", "DHGE_AUTONOMY_Client_State", "regional", "granular", "am", None, [], []),
        ("PAN", "panama", "Isthmus Protectorate of Panama", "巴拿马地峡保护国", "DHGE_AUTONOMY_Client_State", "minor", "granular", "am", None, [], []),
        ("COL", "colombia", "Gran Colombian Partner State", "哥伦比亚拉美盟邦", "DHGE_AUTONOMY_Client_State", "regional", "granular", "am", None, [], []),
    ],
    "ETH": [
        ("ERI", "eritrea", "Federated Territory of Eritrea", "厄立特里亚联邦自治领", "AUTONOMY_Protectorate", "minor", "granular", "af", None, [], []),
        ("SOM", "somalia", "Horn Protectorate of Somalia", "索马里非洲之角保护国", "AUTONOMY_Protectorate", "regional", "granular", "af", None, [], []),
        ("DJI", "djibouti", "Red Sea Port of Djibouti", "吉布提红海自治港", "AUTONOMY_Protectorate", "minor", "granular", "af", None, [], []),
        ("SUD", "sudan", "Nubian-Sudanese Protectorate", "苏丹保护国", "AUTONOMY_Protectorate", "regional", "granular", "af", None, [], []),
        ("KEN", "kenya", "East African Partner Kenya", "肯尼亚盟邦", "DHGE_AUTONOMY_Client_State", "regional", "granular", "af", None, [], []),
        ("YEM", "yemen", "Axumite Protectorate of Yemen", "阿克苏姆-也门保护国", "AUTONOMY_Protectorate", "minor", "granular", "af", None, [], []),
    ],
    "SAF": [
        ("NAM", "namibia", "Mandate of South West Africa", "西南非洲托管领", "DHGE_AUTONOMY_League_Mandate", "regional", "never", "af", 541, [], []),
        ("ZIM", "s_rhodesia", "Southern Rhodesia Federation", "南罗得西亚盟邦", "AUTONOMY_Protectorate", "regional", "granular", "af", None, [], []),
        ("ZAM", "n_rhodesia", "Northern Rhodesia Protectorate", "北罗得西亚保护领", "AUTONOMY_Protectorate", "regional", "granular", "af", None, [], []),
        ("MZB", "mozambique", "Southern African Mozambique", "莫桑比克保护领", "AUTONOMY_Protectorate", "regional", "granular", "af", None, [], []),
        ("ANG", "angola", "Atlantic Protectorate Angola", "安哥拉保护领", "AUTONOMY_Protectorate", "regional", "granular", "af", None, [], []),
        ("MAD", "madagascar", "Indian Ocean Territory Madagascar", "马达加斯加托管领", "AUTONOMY_Protectorate", "regional", "granular", "af", 543, [], []),
        ("TZN", "tanganyika", "Tanganyika Associate State", "坦噶尼喀保护领", "AUTONOMY_Protectorate", "regional", "granular", "af", None, [], []),
    ],
    "RAJ": [
        ("BRM", "burma", "Autonomous Province of Burma", "缅甸南亚自治邦", "DHGE_AUTONOMY_Client_State", "regional", "granular", "ap", None, [], []),
        ("AFG", "afghanistan", "Northwest Buffer Afghanistan", "阿富汗缓冲保护国", "AUTONOMY_Protectorate", "regional", "granular", "ap", None, [], []),
        ("TIB", "tibet", "Himalayan Protectorate Tibet", "西藏喜马拉雅缓冲国", "AUTONOMY_Protectorate", "regional", "granular", "ap", 1339, [], []),
        ("SIA", "siam", "Indochina Partner Siam", "暹罗印度洋盟邦", "DHGE_AUTONOMY_Client_State", "regional", "granular", "ap", None, [], []),
        ("MAL", "malaya", "Malaya Strait Protectorate", "马来亚海峡保护领", "AUTONOMY_Protectorate", "regional", "granular", "ap", None, [], []),
        ("OMA", "oman", "Arabian Sea Protectorate Oman", "阿曼阿拉伯海保护领", "AUTONOMY_Protectorate", "minor", "granular", "af", None, [], []),
    ],
    "AST": [
        ("PNG", "papua", "Territory of Papua and New Guinea", "澳属巴布亚新几内亚托管地", "DHGE_AUTONOMY_League_Mandate", "regional", "never", "ap", None, [], []),
        ("WPA", "west_papua", "West New Guinea Territory", "澳属西新几内亚托管地", "DHGE_AUTONOMY_League_Mandate", "regional", "granular", "ap", None, [], []),
        ("SOL", "solomons", "Solomon Islands Protectorate", "澳属所罗门群岛保护领", "AUTONOMY_Protectorate", "minor", "granular", "ap", 634, [], []),
        ("FIJ", "fiji", "Fiji Pacific Protectorate", "斐济大洋洲保护领", "AUTONOMY_Protectorate", "minor", "granular", "ap", None, [], []),
        ("NAU", "nauru", "Nauru Mandate Territory", "澳属瑙鲁托管地", "DHGE_AUTONOMY_League_Mandate", "minor", "never", "ap", 725, [], []),
        ("NZL", "new_zealand", "Tasman Partner New Zealand", "新西兰塔斯曼盟邦", "DHGE_AUTONOMY_Client_State", "regional", "granular", "ap", None, [], []),
        ("INS", "indonesia", "East Indies Pacific Mandate", "东印度群岛托管联邦", "AUTONOMY_Protectorate", "macro", "granular", "ap", None, [], []),
    ],
    "CAN": [
        ("NFL", "newfoundland", "Dominion of Newfoundland", "纽芬兰自治领", "AUTONOMY_Protectorate", "minor", "granular", "am", None, [], []),
        ("GRL", "greenland", "Arctic Territory of Greenland", "格陵兰北极防务领", "AUTONOMY_Protectorate", "minor", "granular", "eu", None, [], []),
        ("ICE", "iceland", "North Atlantic Partner Iceland", "冰岛北大西洋盟邦", "DHGE_AUTONOMY_Client_State", "minor", "granular", "eu", None, [], []),
        ("NEN", "new_england", "New England Free Republic", "新英格兰北美盟邦", "DHGE_AUTONOMY_Client_Republic", "regional", "granular", "am", None, [], []),
        ("GLK", "great_lakes", "Great Lakes Commonwealth", "五大湖北美联邦", "DHGE_AUTONOMY_Client_Republic", "macro", "granular", "am", None, [], []),
        ("BWI", "west_indies", "Canadian West Indies Federation", "加属西印度群岛联邦", "AUTONOMY_Colony", "minor", "granular", "am", 689, [689, 690, 691, 692, 693, 308], []),
    ],
    "SIA": [
        ("LAO", "laos", "Lan Xang Protectorate (Laos)", "澜沧（老挝）暹属保护国", "AUTONOMY_Protectorate", "regional", "granular", "ap", None, [], []),
        ("CAM", "cambodia", "Khmer Protectorate (Cambodia)", "高棉（柬埔寨）暹属保护国", "AUTONOMY_Protectorate", "regional", "granular", "ap", None, [], []),
        ("SHN", "shan", "Saharat Thai Doem (Shan)", "源泰邦（掸邦）保护领", "AUTONOMY_Protectorate", "regional", "granular", "ap", None, [], []),
        ("MAL", "malaya", "Si Rat Malai (Malaya)", "暹属马来亚保护国", "AUTONOMY_Protectorate", "regional", "granular", "ap", None, [], []),
        ("BRM", "burma", "Irrawaddy Protectorate (Burma)", "缅甸保护国", "AUTONOMY_Protectorate", "regional", "granular", "ap", None, [], []),
        ("VIN", "vietnam", "Annam Protectorate (Vietnam)", "安南（越南）保护国", "AUTONOMY_Protectorate", "regional", "granular", "ap", None, [], []),
    ],
    "EGY": [
        ("SUD", "sudan", "Sudan Nile Union State", "苏丹尼罗河联盟国", "DHGE_AUTONOMY_Client_State", "regional", "macro", "af", None, [], []),
        ("LBA", "libya", "Arab Republic of Libya", "利比亚阿拉伯盟邦", "DHGE_AUTONOMY_Client_State", "regional", "granular", "af", None, [], []),
        ("PAL", "palestine", "Arab State of Palestine", "巴勒斯坦阿拉伯保护国", "DHGE_AUTONOMY_Client_State", "minor", "granular", "af", None, [], []),
        ("SYR", "syria", "United Arab Region of Syria", "叙利亚阿拉伯联盟国", "DHGE_AUTONOMY_Client_State", "regional", "granular", "af", None, [], []),
        ("JOR", "jordan", "Arab State of Jordan", "约旦阿拉伯盟邦", "DHGE_AUTONOMY_Client_State", "minor", "granular", "af", None, [], []),
        ("LEB", "lebanon", "Levantine State of Lebanon", "黎巴嫩盟邦", "DHGE_AUTONOMY_Client_State", "minor", "granular", "af", None, [], []),
        ("YEM", "yemen", "Arab Republic of Yemen", "也门阿拉伯盟邦", "DHGE_AUTONOMY_Client_State", "minor", "granular", "af", None, [], []),
    ],
    "SAU": [
        ("YEM", "yemen", "Emirate of Yemen (Arabian League)", "也门阿拉伯保护国", "AUTONOMY_Protectorate", "minor", "granular", "af", None, [], []),
        ("OMA", "oman", "Protectorate of Oman", "阿曼阿拉伯保护国", "AUTONOMY_Protectorate", "minor", "granular", "af", None, [], []),
        ("KUW", "kuwait", "Emirate of Kuwait", "科威特海湾保护国", "AUTONOMY_Protectorate", "minor", "granular", "af", None, [], []),
        ("JOR", "jordan", "Northern Arabian Jordan", "约旦阿拉伯保护国", "AUTONOMY_Protectorate", "minor", "granular", "af", None, [], []),
        ("IRQ", "iraq", "Arab Kingdom of Iraq", "伊拉克阿拉伯盟邦", "DHGE_AUTONOMY_Client_State", "regional", "granular", "af", None, [], []),
        ("SYR", "syria", "Arab State of Syria", "叙利亚阿拉伯盟邦", "DHGE_AUTONOMY_Client_State", "regional", "granular", "af", None, [], []),
        ("PAL", "palestine", "Arab State of Palestine", "巴勒斯坦阿拉伯保护国", "AUTONOMY_Protectorate", "minor", "granular", "af", None, [], []),
    ],
    "YUG": [
        ("BUL", "bulgaria", "Balkan Federal Bulgaria", "保加利亚巴尔干联邦邦国", "DHGE_AUTONOMY_Client_State", "regional", "granular", "eu", None, [], []),
        ("ALB", "albania", "Balkan Federal Albania", "阿尔巴尼亚巴尔干联邦邦国", "DHGE_AUTONOMY_Client_State", "minor", "granular", "eu", None, [], []),
        ("GRE", "greece", "Aegean Balkan Partner Greece", "希腊巴尔干盟邦", "DHGE_AUTONOMY_Client_State", "regional", "granular", "eu", None, [], []),
        ("HUN", "hungary", "Pannonian Buffer Hungary", "匈牙利缓冲保护国", "DHGE_AUTONOMY_Client_State", "regional", "granular", "eu", None, [], []),
        ("TRS", "trieste", "Free Territory of Trieste", "的里雅斯特自由区", "DHGE_AUTONOMY_Client_State", "minor", "granular", "eu", 811, [811], []),
    ],
    "CZE": [
        ("AUS", "austria", "Danubian Partner Austria", "奥地利多瑙河盟邦", "DHGE_AUTONOMY_Client_Republic", "regional", "granular", "eu", None, [], []),
        ("HUN", "hungary", "Danubian Partner Hungary", "匈牙利多瑙河盟邦", "DHGE_AUTONOMY_Client_Republic", "regional", "granular", "eu", None, [], []),
        ("BAV", "bavaria", "Free State of Bavaria", "巴伐利亚缓冲共和国", "DHGE_AUTONOMY_Client_Republic", "regional", "granular", "eu", None, [], []),
        ("SAX", "saxony", "Free State of Saxony", "萨克森缓冲共和国", "DHGE_AUTONOMY_Client_Republic", "regional", "granular", "eu", None, [], []),
        ("SIL", "silesia", "Silesian Autonomous State", "西里西亚自治邦", "DHGE_AUTONOMY_Client_Republic", "regional", "granular", "eu", None, [], []),
    ],
}

PROMOTE_HIST = [('ENG', 'BOZ'), ('ENG', 'LBA'), ('FRA', 'FOZ'), ('FRA', 'SAR'), ('GER', 'ALB'), ('GER', 'CRM'), ('GER', 'GRE'), ('GER', 'KMK'), ('GER', 'MNT'), ('GER', 'SLO'), ('ITA', 'ALB'), ('ITA', 'ERI'), ('ITA', 'ETH'), ('ITA', 'LBA'), ('ITA', 'SLV'), ('ITA', 'SOM'), ('ITA', 'TUN'), ('JAP', 'SGP'), ('JAP', 'SHD'), ('JAP', 'SUI'), ('SOV', 'ALB'), ('SOV', 'BUL'), ('SOV', 'CZE'), ('SOV', 'DPR'), ('SOV', 'EGR'), ('SOV', 'HUN'), ('SOV', 'POL'), ('SOV', 'ROM'), ('SOV', 'YUG'), ('USA', 'JAP'), ('USA', 'KOR'), ('USA', 'PHI'), ('USA', 'RYU'), ('USA', 'UOZ')]
PROMOTE_HIST = set(map(tuple, PROMOTE_HIST))
PROMOTE_MACRO = [('ARG', 'BOL'), ('ARG', 'CHL'), ('ARG', 'PAR'), ('ARG', 'RGS'), ('ARG', 'URG'), ('AST', 'FIJ'), ('AST', 'NZL'), ('AST', 'SOL'), ('AST', 'WPA'), ('BRA', 'ARG'), ('BRA', 'BOL'), ('BRA', 'PAR'), ('BRA', 'URG'), ('BUL', 'MAC'), ('BUL', 'SER'), ('CHI', 'BRM'), ('CHI', 'CAM'), ('CHI', 'FES'), ('CHI', 'HOK'), ('CHI', 'INS'), ('CHI', 'JAP'), ('CHI', 'KOR'), ('CHI', 'LAO'), ('CHI', 'MAL'), ('CHI', 'PHI'), ('CHI', 'RYU'), ('CHI', 'SHN'), ('CHI', 'SIA'), ('CHI', 'VIN'), ('EGY', 'LBA'), ('EGY', 'PAL'), ('EGY', 'SUD'), ('EGY', 'SYR'), ('ENG', 'ARG'), ('ENG', 'BAN'), ('ENG', 'BRM'), ('ENG', 'BWI'), ('ENG', 'EGY'), ('ENG', 'GHA'), ('ENG', 'GRE'), ('ENG', 'HAN'), ('ENG', 'IRQ'), ('ENG', 'JOR'), ('ENG', 'KEN'), ('ENG', 'MAD'), ('ENG', 'MAL'), ('ENG', 'NAM'), ('ENG', 'NGA'), ('ENG', 'PAK'), ('ENG', 'RAJ'), ('ENG', 'SUD'), ('ENG', 'SYR'), ('ENG', 'TZN'), ('ENG', 'UGA'), ('ENG', 'WGR'), ('ENG', 'YEM'), ('ENG', 'ZAM'), ('ENG', 'ZIM'), ('ETH', 'DJI'), ('ETH', 'ERI'), ('ETH', 'SOM'), ('ETH', 'SUD'), ('FIN', 'EST'), ('FRA', 'BAV'), ('FRA', 'BEL'), ('FRA', 'COG'), ('FRA', 'HAI'), ('FRA', 'HAN'), ('FRA', 'HOL'), ('FRA', 'LUX'), ('FRA', 'POL'), ('FRA', 'QUE'), ('FRA', 'RHI'), ('FRA', 'SWI'), ('FRA', 'VNS'), ('FRA', 'WGR'), ('GER', 'AFG'), ('GER', 'AHD'), ('GER', 'ALG'), ('GER', 'ARG'), ('GER', 'BAN'), ('GER', 'CHL'), ('GER', 'CMR'), ('GER', 'COL'), ('GER', 'CUB'), ('GER', 'EGY'), ('GER', 'IRE'), ('GER', 'IRQ'), ('GER', 'LBA'), ('GER', 'MAD'), ('GER', 'MOR'), ('GER', 'NAM'), ('GER', 'NZL'), ('GER', 'PAK'), ('GER', 'PHI'), ('GER', 'PNG'), ('GER', 'POR'), ('GER', 'PRU'), ('GER', 'SHD'), ('GER', 'SUD'), ('GER', 'SYR'), ('GER', 'TOG'), ('GER', 'TUN'), ('GER', 'TZN'), ('GER', 'VEN'), ('GRE', 'ALB'), ('GRE', 'BUL'), ('GRE', 'CYP'), ('GRE', 'MAC'), ('HUN', 'SER'), ('HUN', 'SLO'), ('HUN', 'TRN'), ('ITA', 'ALG'), ('ITA', 'BOS'), ('ITA', 'BRA'), ('ITA', 'CHL'), ('ITA', 'CRS'), ('ITA', 'CYP'), ('ITA', 'DJI'), ('ITA', 'HEJ'), ('ITA', 'JOR'), ('ITA', 'KEN'), ('ITA', 'LEB'), ('ITA', 'MAC'), ('ITA', 'MLT'), ('ITA', 'MOR'), ('ITA', 'OMA'), ('ITA', 'PAL'), ('ITA', 'PAR'), ('ITA', 'SAU'), ('ITA', 'SER'), ('ITA', 'SYR'), ('ITA', 'TZN'), ('ITA', 'UGA'), ('ITA', 'URG'), ('ITA', 'YEM'), ('JAP', 'ACE'), ('JAP', 'BAL'), ('JAP', 'BAN'), ('JAP', 'CAL'), ('JAP', 'CHL'), ('JAP', 'FIJ'), ('JAP', 'HWI'), ('JAP', 'NZL'), ('JAP', 'PAK'), ('JAP', 'PAN'), ('JAP', 'PNG'), ('JAP', 'PRU'), ('JAP', 'SAM'), ('JAP', 'SHN'), ('JAP', 'SOL'), ('JAP', 'WPA'), ('MEX', 'CAL'), ('MEX', 'CUB'), ('MEX', 'PAN'), ('MEX', 'TEX'), ('PER', 'AFG'), ('PER', 'AZR'), ('PER', 'BAL'), ('PER', 'IRQ'), ('POL', 'BLR'), ('POL', 'LIT'), ('POL', 'PRS'), ('POL', 'UKR'), ('PRC', 'BAN'), ('PRC', 'BRM'), ('PRC', 'CAM'), ('PRC', 'DPR'), ('PRC', 'HOK'), ('PRC', 'INS'), ('PRC', 'JAP'), ('PRC', 'KAZ'), ('PRC', 'LAO'), ('PRC', 'MAL'), ('PRC', 'MON'), ('PRC', 'PAK'), ('PRC', 'PHI'), ('PRC', 'RAJ'), ('PRC', 'RYU'), ('PRC', 'SHN'), ('PRC', 'SIA'), ('PRC', 'VIN'), ('RAJ', 'AFG'), ('RAJ', 'BRM'), ('RAJ', 'TIB'), ('ROM', 'BUL'), ('ROM', 'CRM'), ('SAF', 'ANG'), ('SAF', 'MZB'), ('SAF', 'ZAM'), ('SAF', 'ZIM'), ('SAU', 'IRQ'), ('SAU', 'JOR'), ('SAU', 'KUW'), ('SAU', 'OMA'), ('SAU', 'YEM'), ('SIA', 'BRM'), ('SIA', 'CAM'), ('SIA', 'LAO'), ('SIA', 'MAL'), ('SIA', 'SHN'), ('SOV', 'AFG'), ('SOV', 'AUS'), ('SOV', 'AZS'), ('SOV', 'DEN'), ('SOV', 'FIN'), ('SOV', 'GRE'), ('SOV', 'HOK'), ('SOV', 'IRQ'), ('SOV', 'JAP'), ('SOV', 'KHU'), ('SOV', 'KUR'), ('SOV', 'MAN'), ('SOV', 'MON'), ('SOV', 'NOR'), ('SOV', 'PAK'), ('SOV', 'PER'), ('SOV', 'PRC'), ('SOV', 'RAJ'), ('SOV', 'SUI'), ('SOV', 'SWE'), ('SOV', 'SYR'), ('SOV', 'TIB'), ('SOV', 'TUR'), ('SOV', 'XIJ'), ('SPA', 'BOL'), ('SPA', 'BRA'), ('SPA', 'CHL'), ('SPA', 'COL'), ('SPA', 'DOM'), ('SPA', 'ECU'), ('SPA', 'EQG'), ('SPA', 'PAN'), ('SPA', 'PAR'), ('SPA', 'PHI'), ('SPA', 'POR'), ('SPA', 'RIF'), ('SPA', 'URG'), ('SPA', 'VEN'), ('SWE', 'DEN'), ('SWE', 'EST'), ('SWE', 'FIN'), ('SWE', 'LAT'), ('SWE', 'NOR'), ('TUR', 'AZR'), ('TUR', 'AZS'), ('TUR', 'BUL'), ('TUR', 'CRM'), ('TUR', 'CYP'), ('TUR', 'EGY'), ('TUR', 'GRE'), ('TUR', 'IRQ'), ('TUR', 'SYR'), ('USA', 'BRA'), ('USA', 'BWI'), ('USA', 'CAN'), ('USA', 'COL'), ('USA', 'CUB'), ('USA', 'DOM'), ('USA', 'FRA'), ('USA', 'FSM'), ('USA', 'GRL'), ('USA', 'GUY'), ('USA', 'HAI'), ('USA', 'HOK'), ('USA', 'ICE'), ('USA', 'ITA'), ('USA', 'LIB'), ('USA', 'MEX'), ('USA', 'MHL'), ('USA', 'MRI'), ('USA', 'NAU'), ('USA', 'PAN'), ('USA', 'SAM'), ('USA', 'VEN'), ('USA', 'VNS'), ('USA', 'WGR'), ('YUG', 'ALB'), ('YUG', 'BUL'), ('YUG', 'GRE'), ('YUG', 'TRS')]
PROMOTE_MACRO = set(map(tuple, PROMOTE_MACRO))
HIST_YIELD_TO_GER = {("HUN", "SER"), ("ROM", "CRM"), ("BUL", "SER")}

TIER_EFFECT = {
    "macro": "DHGE_v410_grant_macro_security_force_effect",
    "regional": "DHGE_v410_grant_regional_security_force_effect",
    "minor": "DHGE_v410_grant_minor_security_force_effect",
}

TIER_TT_EN = {
    "macro": "5 security units (3 Security Divs + 2 Garrison Bdes), +60,000 manpower, 5,700 rifles, 350 support, 180 artillery, 160 trucks, 15 trains (surplus-gated small cadre/stockpile deduction from overlord)",
    "regional": "3 security units (2 Security Divs + 1 Garrison Bde), +32,000 manpower, 3,000 rifles, 180 support, 90 artillery, 80 trucks, 8 trains (surplus-gated small cadre/stockpile deduction from overlord)",
    "minor": "2 security garrison brigades, +14,000 manpower, 1,300 rifles, 80 support, 36 artillery, 30 trucks (surplus-gated small cadre/stockpile deduction from overlord)",
}

TIER_TT_CN = {
    "macro": "5 支治安部队（3 个治安师 + 2 个警备旅）、+60,000 人力、5,700 支步枪、350 支援装备、180 火炮、160 卡车与 15 列车（仅当宗主国有盈余时象征性划拨少量骨干与库存）",
    "regional": "3 支治安部队（2 个治安师 + 1 个警备旅）、+32,000 人力、3,000 支步枪、180 支援装备、90 火炮、80 卡车与 8 列车（仅当宗主国有盈余时象征性划拨少量骨干与库存）",
    "minor": "2 个治安警备旅、+14,000 人力、1,300 支步枪、80 支援装备、36 火炮与 30 卡车（仅当宗主国有盈余时象征性划拨少量骨干与库存）",
}


def release_texts(
    kind: str, en: str, cn: str, cap_en: str, cap_cn: str, tier_en: str, tier_cn: str, overlord: str = ""
) -> dict[str, tuple[str, str]]:
    """Player-facing (EN, CN) name/desc/tt of one release decision.

    kind is "universal", "bespoke" or "bespoke_sov". Plain prose only: no tag codes, state IDs or
    English state names in the Chinese text. Shared with the live-loc migration so both stay identical.
    """
    if kind == "universal":
        name = (f"Release {en}", f"扶植{cn}")
        desc = (
            f"Set up {en} with {cap_en} as its capital, sharing the ideology of [ROOT.GetNameDef] and holding a security force of its own. Not possible while {en} still exists.",
            f"以{cap_cn}为首府扶植{cn}，政体与[ROOT.GetNameDef]相同，并拨给一支治安部队。{cn}仍存在时无法释放。",
        )
    else:
        name = (f"Establish a Regime in {en}", f"建立{cn}政权") if kind == "bespoke_sov" else (f"Establish {en}", f"建立{cn}")
        tail_en, tail_cn = (" Its official name follows our government.", "国号随我国政体而定。") if kind == "bespoke_sov" else ("", "")
        desc = (
            f"Set up {en} with {cap_en} as its capital, as a subject of [{overlord}.GetNameDef]. Not possible while that country still exists.{tail_en}",
            f"以{cap_cn}为首府建立{cn}，作为[{overlord}.GetNameDef]的附庸。该国仍存在时无法建立。{tail_cn}",
        )
    tt = (
        f"Releases §Y{en}§! as our subject with {tier_en} and mutual military access.",
        f"释放§Y{cn}§!为我国附属国，拨给{tier_cn}，双方互相开放军事通行。",
    )
    return {"name": name, "desc": desc, "tt": tt}


def load_state_loc(lang: str) -> dict[int, str]:
    """STATE_<id> display names from standalone + mod localisation (mod wins)."""
    out: dict[int, str] = {}
    key_re = re.compile(r'^\s*STATE_(\d+):\d*\s*"((?:[^"\\]|\\.)*)"')
    for root in (SA / "localisation" / lang, MOD / "localisation" / lang):
        if not root.is_dir():
            continue
        for fp in sorted(root.rglob("*.yml")):
            for ln in fp.read_text(encoding="utf-8-sig", errors="replace").splitlines():
                m = key_re.match(ln)
                if m and m.group(2) and "$" not in m.group(2) and "[" not in m.group(2):
                    out[int(m.group(1))] = sanitize_loc(m.group(2))
    return out


def sanitize_loc(val: str) -> str:
    val = val.replace("\\", "").replace('"', "'").replace("@", "").strip()
    # Clean any accidental forbidden words copied from upstream country names
    val = re.sub(r"\bKaiserreich\b", "German Empire", val, flags=re.I)
    val = re.sub(r"\bKaiserredux\b", "Alternate Empire", val, flags=re.I)
    val = re.sub(r"\bDHSD\b", "Shattered Dawn", val, flags=re.I)
    return val


def load_base_loc(lang: str) -> dict[str, str]:
    """TAG names from mod/, then from the built package, which still holds the names of the last build."""
    out: dict[str, str] = {}
    key_re = re.compile(r'^\s*([A-Z0-9]{3})(?:_(?:authoritarian|democratic|fascist|communist|socialist|neutrality))?:\d*\s*"((?:[^"\\]|\\.)*)"')
    for root in (MOD / "localisation" / lang, SA / "localisation" / lang):
        if not root.is_dir():
            continue
        named = set(out)
        files = sorted(root.rglob("*.yml"))
        # Prefer countries_l_* first, then everything else
        files.sort(key=lambda p: (0 if "countries" in p.name.lower() else 1, p.name.lower()))
        for fp in files:
            try:
                txt = fp.read_text(encoding="utf-8-sig", errors="replace")
            except OSError:
                continue
            for ln in txt.splitlines():
                m = key_re.match(ln)
                if not m:
                    continue
                tag, val = m.group(1), m.group(2)
                if tag in named or not val or "$" in val or "[" in val:
                    continue
                if tag not in out or ("_" not in ln.split(":", 1)[0].strip() and "DHGE" in fp.name):
                    out[tag] = sanitize_loc(val)
    return out


def load_game_data():
    # 1. Province -> continent ID
    prov_cont: dict[int, int] = {}
    def_csv = SA / "map" / "definition.csv"
    with def_csv.open("r", encoding="utf-8", errors="replace") as f:
        for row in csv.reader(f, delimiter=";"):
            if len(row) >= 8 and row[0].isdigit():
                try:
                    prov_cont[int(row[0])] = int(row[7])
                except ValueError:
                    pass

    # 2. Static tags
    all_tags: dict[str, str] = {}
    for root in (SA, MOD):
        td = root / "common" / "country_tags"
        if not td.is_dir():
            continue
        for fp in sorted(td.glob("*.txt")):
            for m in re.finditer(r'^\s*([A-Z0-9]{3})\s*=\s*"([^"]+)"', fp.read_text(encoding="utf-8-sig", errors="replace"), re.M):
                all_tags[m.group(1)] = m.group(2)
    for t in EVENT_ONLY_TAGS:
        all_tags.pop(t, None)
    real_tags = sorted(t for t in all_tags if not re.fullmatch(r"D\d{2}", t))
    dyn_reserved = len(all_tags) - len(real_tags)

    # 3. States (mod overrides SA if duplicate ID)
    state_files: dict[int, Path] = {}
    for root in (SA, MOD):
        sd = root / "history" / "states"
        if not sd.is_dir():
            continue
        for fp in sorted(sd.glob("*.txt")):
            m = re.match(r"^(\d+)-", fp.name)
            if m:
                state_files[int(m.group(1))] = fp

    state_names: dict[int, str] = {}
    state_owner: dict[int, str] = {}
    state_mp: dict[int, int] = {}
    state_impass: set[int] = set()
    state_cont: dict[int, str] = {}
    tag_owned: dict[str, list[int]] = {}
    tag_cores: dict[str, list[int]] = {}

    for sid, fp in sorted(state_files.items()):
        m = re.match(r"^\d+-(.+)\.txt$", fp.name)
        state_names[sid] = m.group(1) if m else str(sid)
        # Cores of the puppets that only the 1938 start founds would change the releases of every start.
        txt = strip_1938_block(fp.read_text(encoding="utf-8-sig", errors="replace"))
        code = "\n".join(ln.split("#", 1)[0] for ln in txt.splitlines())
        if re.search(r"\bimpassable\s*=\s*yes\b", code):
            state_impass.add(sid)
        mpm = re.search(r"\bmanpower\s*=\s*(\d+)", code)
        state_mp[sid] = int(mpm.group(1)) if mpm else 0
        om = re.search(r"\bowner\s*=\s*([A-Z0-9]{3})\b", code)
        if om:
            own = om.group(1)
            state_owner[sid] = own
            tag_owned.setdefault(own, []).append(sid)
        for c in set(re.findall(r"\badd_core_of\s*=\s*([A-Z0-9]{3})\b", code)):
            tag_cores.setdefault(c, []).append(sid)
        pm = re.search(r"\bprovinces\s*=\s*\{([^}]+)\}", code, re.S)
        cont = "europe"
        if pm:
            for tok in pm.group(1).split():
                if tok.isdigit():
                    cid = prov_cont.get(int(tok), 0)
                    if cid in CONTINENT_NAMES:
                        cont = CONTINENT_NAMES[cid]
                        break
        state_cont[sid] = cont

    # 4. History countries (filename & capital)
    hc_info: dict[str, tuple[str, int]] = {}
    for root in (SA, MOD):
        hd = root / "history" / "countries"
        if not hd.is_dir():
            continue
        for fp in sorted(hd.glob("*.txt")):
            m = re.match(r"^([A-Z0-9]{3})\s*-\s*(.+)\.txt$", fp.name)
            if not m:
                continue
            txt = fp.read_text(encoding="utf-8-sig", errors="replace")
            cm = re.search(r"\bcapital\s*=\s*(\d+)\b", txt)
            hc_info[m.group(1)] = (sanitize_loc(m.group(2)), int(cm.group(1)) if cm else 0)

    # 5. Existing v4.0.1 bespoke (overlord, target) pairs
    v401_fp = MOD / "common" / "decisions" / "DHGE_v401_axis_puppets_decisions.txt"
    v401_txt = v401_fp.read_text(encoding="utf-8-sig")
    v401_pairs: set[tuple[str, str]] = set()
    v401_count = 0
    for m in re.finditer(r"DHGE_AXIS_PUPPET_CREATED overlord=([A-Z0-9]{3}) tag=([A-Z0-9]{3})\b", v401_txt):
        v401_pairs.add((m.group(1), m.group(2)))
        v401_count += 1

    # 6. Base EN/CN loc
    loc_en = load_base_loc("english")
    loc_cn = load_base_loc("simp_chinese")

    return {
        "state_loc_en": load_state_loc("english"),
        "state_loc_cn": load_state_loc("simp_chinese"),
        "total_tags": len(all_tags),
        "real_tags": real_tags,
        "dyn_reserved": dyn_reserved,
        "state_names": state_names,
        "state_owner": state_owner,
        "state_mp": state_mp,
        "state_impass": state_impass,
        "state_cont": state_cont,
        "tag_owned": tag_owned,
        "tag_cores": tag_cores,
        "hc_info": hc_info,
        "v401_pairs": v401_pairs,
        "v401_count": v401_count,
        "loc_en": loc_en,
        "loc_cn": loc_cn,
    }


def resolve_capital(tag: str, data: dict, override: int | None = None) -> int:
    snames = data["state_names"]
    impass = data["state_impass"]
    smp = data["state_mp"]
    if override is not None:
        assert override in snames, f"{tag}: override cap {override} does not exist"
        assert override not in impass, f"{tag}: override cap {override} is impassable"
        return override
    if tag in TAG_CAP_OVERRIDES:
        ov = TAG_CAP_OVERRIDES[tag]
        assert ov in snames and ov not in impass
        return ov
    if tag in ZERO_CORE_CAP_OVERRIDES:
        ov = ZERO_CORE_CAP_OVERRIDES[tag]
        assert ov in snames and ov not in impass
        return ov
    cores = sorted((s for s in data["tag_cores"].get(tag, []) if s in snames and s not in impass), key=lambda s: (-smp.get(s, 0), s))
    owned = sorted((s for s in data["tag_owned"].get(tag, []) if s in snames and s not in impass), key=lambda s: (-smp.get(s, 0), s))
    _, hcap = data["hc_info"].get(tag, (tag, 0))
    if owned:
        if hcap in owned:
            return hcap
        return owned[0]
    if cores:
        if hcap in cores:
            return hcap
        return cores[0]
    assert hcap in snames and hcap not in impass and (hcap != 310 or tag == "CAY"), (
        f"{tag}: zero-core tag has invalid/placeholder capital {hcap} ({snames.get(hcap)})"
    )
    return hcap


def infer_tab(tag: str, cap: int, data: dict) -> str:
    if data["state_owner"].get(cap) == "SOV" or tag in SIBERIAN_AND_MICRO_WARLORDS or tag in {
        "ROS", "RUK", "RMO", "RKA", "RTU", "RUR", "RSB", "MSC", "DKB", "TAT", "CRM", "KMK",
        "EST", "LAT", "LIT", "BLR", "UKR", "GEO", "ARM", "AZR", "CHE", "DAG", "ING", "KRL",
        "NOV", "KOM", "BSH", "KAZ", "UZB", "TMS", "KYR", "TAJ", "FES", "YAK", "BRY",
    }:
        return "ef"
    c = data["state_cont"].get(cap, "europe")
    if c == "europe":
        return "eu"
    if c in ("asia", "australia"):
        return "ap"
    if c in ("africa", "middle_east"):
        return "af"
    return "am"


def infer_tier(tag: str, core_cnt: int) -> str:
    if tag in MACRO_TIER_TAGS or core_cnt >= 14:
        return "macro"
    if tag in MINOR_TIER_TAGS or core_cnt <= 2:
        return "minor"
    return "regional"


def emit_bespoke_decision(
    dec_id: str,
    overlord: str,
    tag: str,
    cap: int,
    extra_states: list[int],
    core_sources: list[str],
    cosmetic_tag: str,
    autonomy: str,
    tier: str,
    ai_mode: str,
    opt_key: str,
    axis_cat: bool,
) -> tuple[str | None, list[str], list[str]]:
    icon = "ger_reichskommissariats" if overlord in AXIS_OVERLORDS else "GFX_decision_generic_political_discourse"
    cd_flag = f"DHGE_v410_cd_{overlord}_{tag}"
    if ai_mode == "never":
        vis_ai_guard = "\t\t\tis_ai = no"
    elif ai_mode == "granular":
        vis_ai_guard = "\t\t\tOR = { is_ai = no has_game_rule = { rule = DHGE_rule_axis_puppet_ai option = GRANULAR_BALKANIZE } }"
    elif ai_mode == "historical":
        vis_ai_guard = "\t\t\tOR = { is_ai = no NOT = { has_game_rule = { rule = DHGE_rule_axis_puppet_ai option = PLAYER_ONLY } } }"
    else:
        vis_ai_guard = "\t\t\tOR = { is_ai = no AND = { NOT = { has_game_rule = { rule = DHGE_rule_axis_puppet_ai option = PLAYER_ONLY } } NOT = { has_game_rule = { rule = DHGE_rule_axis_puppet_ai option = HISTORICAL_ONLY } } } }"
    lines = [
        f"\t{dec_id} = {{",
        f"\t\ticon = {icon}",
        f"\t\tallowed = {{ original_tag = {overlord} }}",
        f"\t\tvisible = {{",
        vis_ai_guard,
        f"\t\t\tNOT = {{ has_country_flag = {cd_flag} }}",
        f"\t\t\tNOT = {{ country_exists = {tag} }}",
        f"\t\t\tNOT = {{ {cap} = {{ is_core_of = ROOT }} }}",
        f"\t\t\tOR = {{ {cap} = {{ is_controlled_by = ROOT }} {cap} = {{ is_owned_by = ROOT }} }}",
    ]
    lines += [
        f"\t\t}}",
        f"\t\tavailable = {{",
        f"\t\t\tis_subject = no",
        f"\t\t\tOR = {{ {cap} = {{ is_controlled_by = ROOT }} {cap} = {{ is_owned_by = ROOT }} }}",
        f"\t\t}}",
        f"\t\tcost = 15",
        f"\t\tfire_only_once = no",
    ]
    if ai_mode == "never":
        lines.append("\t\tai_will_do = { factor = 0 }")
    elif ai_mode == "granular":
        lines += [
            "\t\tai_will_do = {",
            "\t\t\tfactor = 18",
            "\t\t\tmodifier = { factor = 0 NOT = { has_game_rule = { rule = DHGE_rule_axis_puppet_ai option = GRANULAR_BALKANIZE } } }",
            "\t\t}",
        ]
    elif ai_mode == "historical":
        lines += [
            "\t\tai_will_do = {",
            "\t\t\tfactor = 65",
            "\t\t\tmodifier = { factor = 0 has_game_rule = { rule = DHGE_rule_axis_puppet_ai option = PLAYER_ONLY } }",
            *(["\t\t\tmodifier = { factor = 0 is_historical_focus_on = yes is_in_faction_with = GER GER = { exists = yes has_capitulated = no } }"] if (overlord, tag) in HIST_YIELD_TO_GER else []),
            "\t\t}",
        ]
    else:  # macro (active in AUTO_RELEASE and GRANULAR_BALKANIZE)
        lines += [
            "\t\tai_will_do = {",
            "\t\t\tfactor = 45",
            "\t\t\tmodifier = { factor = 0 has_game_rule = { rule = DHGE_rule_axis_puppet_ai option = PLAYER_ONLY } }",
            "\t\t\tmodifier = { factor = 0 has_game_rule = { rule = DHGE_rule_axis_puppet_ai option = HISTORICAL_ONLY } }",
            *(["\t\t\tmodifier = { factor = 0 is_historical_focus_on = yes is_in_faction_with = GER GER = { exists = yes has_capitulated = no } }"] if (overlord, tag) in HIST_YIELD_TO_GER else []),
            "\t\t}",
        ]

    # Transfer matching states (own cores, optional extra states & core_sources)
    match_terms = [f"is_core_of = {tag}"]
    for s in extra_states:
        if s != cap:
            match_terms.append(f"state = {s}")
    for cs in core_sources:
        match_terms.append(f"is_core_of = {cs}")
    match_expr = " ".join(match_terms)

    lines += [
        "\t\tcomplete_effect = {",
        "\t\t\thidden_effect = {",
        f"\t\t\t\tset_country_flag = {{ flag = {cd_flag} value = 1 days = 30 }}",
        f"\t\t\t\t{cap} = {{ add_core_of = {tag} }}",
        f"\t\t\t\t{tag} = {{ transfer_state = {cap} set_capital = {{ state = {cap} }} set_country_flag = DHGE_managed_puppet }}",
        f"\t\t\t\tset_autonomy = {{ target = {tag} autonomy_state = {autonomy} end_wars = no }}",
        "\t\t\t\tevery_enemy_country = {",
        f"\t\t\t\t\tlimit = {{ NOT = {{ has_war_with = {tag} }} }}",
        f"\t\t\t\t\t{tag} = {{ add_to_war = {{ targeted_alliance = ROOT enemy = PREV hostility_reason = asked_to_join }} }}",
        "\t\t\t\t}",
        "\t\t\t\tevery_state = {",
        "\t\t\t\t\tlimit = {",
        f"\t\t\t\t\t\tNOT = {{ state = {cap} }}",
        "\t\t\t\t\t\tNOT = { is_core_of = ROOT }",
        "\t\t\t\t\t\tNOT = { is_claimed_by = ROOT }",
        "\t\t\t\t\t\tOR = { is_controlled_by = ROOT is_owned_by = ROOT }",
        f"\t\t\t\t\t\tOR = {{ {match_expr} }}",
        "\t\t\t\t\t}",
        f"\t\t\t\t\tadd_claim_by = {tag}",
        f"\t\t\t\t\tif = {{ limit = {{ is_owned_by = ROOT }} transfer_state_to = {tag} }}",
        f"\t\t\t\t\telse_if = {{ limit = {{ OWNER = {{ has_war_with = {tag} }} }} add_contested_owner = {tag} set_state_controller_to = {tag} }}",
        "\t\t\t\t}",
        f"\t\t\t\t{tag} = {{",
    ]
    if overlord == "GER":
        lines += [
            f"\t\t\t\t\t{AXIS_FLAG_LINE}",
            "\t\t\t\t\tif = { limit = { NOT = { has_government = fascist } } set_politics = { ruling_party = fascist elections_allowed = no } }",
            "\t\t\t\t\tset_popularities = { fascist = 66 authoritarian = 20 democratic = 8 socialist = 3 communist = 3 }",
            "\t\t\t\t\tDHGE_v410_apply_ger_route_autonomy_effect = yes",
        ]
    elif overlord == "SOV":
        lines.append("\t\t\t\t\tDHGE_v410_apply_sov_route_autonomy_effect = yes")
    else:
        if overlord in AXIS_OVERLORDS:
            lines.append(f"\t\t\t\t\t{AXIS_FLAG_LINE}")
        lines.append("\t\t\t\t\tDHGE_v410_apply_overlord_ideology_effect = yes")

    lines += [
        f"\t\t\t\t\tset_cosmetic_tag = {cosmetic_tag}",
        *(["\t\t\t\t\tif = { limit = { has_character = DHGE_v420_BLR_Wilhelm_Kube } promote_character = { character = DHGE_v420_BLR_Wilhelm_Kube ideology = fascism } }"] if (overlord == "GER" and tag == "BLR") else []),
        f"\t\t\t\t\t{TIER_EFFECT[tier]} = yes",
        "\t\t\t\t}",
        f"\t\t\t\tgive_military_access = {tag}",
        f"\t\t\t\t{tag} = {{ give_military_access = ROOT }}",
        "\t\t\t\tevery_country = {",
        f"\t\t\t\t\tlimit = {{ is_ally_with = ROOT NOT = {{ tag = {tag} }} NOT = {{ tag = ROOT }} }}",
        f"\t\t\t\t\tgive_military_access = {tag}",
        f"\t\t\t\t\t{tag} = {{ give_military_access = PREV }}",
        "\t\t\t\t}",
        f'\t\t\t\tlog = "DHGE_GLOBAL_PUPPET_CREATED overlord={overlord} tag={tag} cap={cap} tier={tier} autonomy={autonomy} date=[GetDateText]"',
        "\t\t\t}",
        f"\t\t\tcustom_effect_tooltip = {dec_id}_tt",
        "\t\t}",
        "\t}",
    ]
    patched = apply_decision_patches(dec_id, lines)
    first = [f"original_tag = {overlord}"] + (AXIS_CAT_GATE if axis_cat else [])
    dec, can, rel = split_release(patched, f"DHGE_v680_pup_rel_{opt_key}_effect", vis_ai_guard, first, ai_mode != "never")
    return ("\n".join(dec) if dec else None), can, rel


def split_release(
    patched: list[str], rel_name: str, ai_guard: str, first_can: list[str], keep_decision: bool
) -> tuple[list[str] | None, list[str], list[str]]:
    """Split one patched release decision into the AI decision, the player check and the shared effect.

    The check is visible + available without the AI guard (one level of indentation, duplicates dropped);
    the effect is the old hidden_effect body. The kept decision gets is_ai = yes and calls the effect, so the
    AI and the Subjects tab run the same release.
    """
    vs = patched.index("\t\tvisible = {")
    ve = patched.index("\t\t}", vs + 1)
    avs = patched.index("\t\tavailable = {")
    ave = patched.index("\t\t}", avs + 1)
    cs = patched.index("\t\tcomplete_effect = {")
    hs = patched.index("\t\t\thidden_effect = {", cs)
    he = patched.index("\t\t\t}", hs + 1)
    vis = patched[vs + 1:ve]
    can = list(first_can)
    for ln in vis + patched[avs + 1:ave]:
        assert ln.startswith("\t\t\t"), ln
        if ln != ai_guard and ln[3:] not in can:
            can.append(ln[3:])
    rel = []
    for ln in patched[hs + 1:he]:
        assert ln.startswith("\t\t\t\t"), ln
        rel.append(ln[4:])
    if not keep_decision:
        return None, can, rel
    dec = (
        patched[:vs + 1] + ["\t\t\tis_ai = yes"] + vis + patched[ve:cs + 1]
        + [f"\t\t\thidden_effect = {{ {rel_name} = yes }}"] + patched[he + 1:]
    )
    return dec, can, rel


def apply_decision_patches(dec_id: str, lines: list[str]) -> list[str]:
    """Apply the hand-tuned gates of DECISION_PATCHES to one generated decision block.

    Each op is (kind, anchor, new_lines): kind "after" inserts new_lines after the first line equal to
    anchor, "replace" swaps the first line equal to anchor for new_lines. A missing anchor is an error,
    so a template change can never silently drop a gate.
    """
    out = list(lines)
    for kind, anchor, new in DECISION_PATCHES.get(dec_id, ()):
        assert anchor in out, f"{dec_id}: patch anchor not found: {anchor!r}"
        i = out.index(anchor)
        if kind == "after":
            out[i + 1:i + 1] = list(new)
        elif kind == "replace":
            out[i:i + 1] = list(new)
        else:
            raise AssertionError(f"{dec_id}: unknown patch kind {kind}")
    return out


def emit_universal_release(
    tag: str,
    cap: int,
    extra_states: list[int],
    tier: str,
    excluded_overlords: list[str],
) -> tuple[list[str], list[str]]:
    """(check, effect) of one universal release, indented one level. Players only; the AI never had these."""
    cd_flag = f"DHGE_v410_cd_U_{tag}"
    can = [
        f"OR = {{ {cap} = {{ is_controlled_by = ROOT }} {cap} = {{ is_owned_by = ROOT }} }}",
        f"NOT = {{ original_tag = {tag} }}",
        *[f"NOT = {{ original_tag = {ovl} }}" for ovl in sorted(excluded_overlords) if ovl != tag],
        f"NOT = {{ has_country_flag = {cd_flag} }}",
        f"NOT = {{ country_exists = {tag} }}",
        f"NOT = {{ {cap} = {{ is_core_of = ROOT }} }}",
        "is_subject = no",
    ]
    match_terms = [f"is_core_of = {tag}"] + [f"state = {s}" for s in extra_states if s != cap]
    rel = [
        f"set_country_flag = {{ flag = {cd_flag} value = 1 days = 30 }}",
        f"{cap} = {{ add_core_of = {tag} }}",
        f"{tag} = {{ transfer_state = {cap} set_capital = {{ state = {cap} }} set_country_flag = DHGE_managed_puppet }}",
        f"set_autonomy = {{ target = {tag} autonomy_state = DHGE_AUTONOMY_Client_State end_wars = no }}",
        "every_enemy_country = {",
        f"\tlimit = {{ NOT = {{ has_war_with = {tag} }} }}",
        f"\t{tag} = {{ add_to_war = {{ targeted_alliance = ROOT enemy = PREV hostility_reason = asked_to_join }} }}",
        "}",
        "every_state = {",
        "\tlimit = {",
        f"\t\tNOT = {{ state = {cap} }}",
        "\t\tNOT = { is_core_of = ROOT }",
        "\t\tNOT = { is_claimed_by = ROOT }",
        "\t\tOR = { is_controlled_by = ROOT is_owned_by = ROOT }",
        f"\t\tOR = {{ {' '.join(match_terms)} }}",
        "\t}",
        f"\tadd_claim_by = {tag}",
        f"\tif = {{ limit = {{ is_owned_by = ROOT }} transfer_state_to = {tag} }}",
        f"\telse_if = {{ limit = {{ OWNER = {{ has_war_with = {tag} }} }} add_contested_owner = {tag} set_state_controller_to = {tag} }}",
        "}",
        f"{tag} = {{",
        "\tif = { limit = { is_subject_of = GER } DHGE_v410_apply_ger_route_autonomy_effect = yes }",
        "\telse_if = { limit = { is_subject_of = SOV } DHGE_v410_apply_sov_route_autonomy_effect = yes }",
        "\telse = { DHGE_v410_apply_overlord_ideology_effect = yes }",
        f"\t{TIER_EFFECT[tier]} = yes",
        "}",
        f"give_military_access = {tag}",
        f"{tag} = {{ give_military_access = ROOT }}",
        "every_country = {",
        f"\tlimit = {{ is_ally_with = ROOT NOT = {{ tag = {tag} }} NOT = {{ tag = ROOT }} }}",
        f"\tgive_military_access = {tag}",
        f"\t{tag} = {{ give_military_access = PREV }}",
        "}",
        f'log = "DHGE_UNIVERSAL_PUPPET_CREATED overlord=[ROOT.GetTag] tag={tag} cap={cap} tier={tier} date=[GetDateText]"',
    ]
    return can, rel


def _block(name: str, body: list[str]) -> str:
    return f"{name} = {{\n" + "".join(f"\t{ln}\n" for ln in body) + "}\n"


def _chunks(options: list[dict]) -> list[list[dict]]:
    return [options[i:i + PUP_CHUNK] for i in range(0, len(options), PUP_CHUNK)]


def emit_browser_triggers(options: list[dict]) -> str:
    """Per-option release checks plus the selection check the release button uses."""
    out = [
        "# Darkest Hour: Shattered Dawn — release checks for the Subjects tab of the strategic hub",
        "# Generated by tools/generate_global_puppets.py — DO NOT hand-edit.",
        "",
    ]
    for o in options:
        out.append(_block(f"DHGE_v680_pup_can_{o['key']}_trigger", o["can"]))
    sel = ["OR = {"]
    for ch in _chunks(options):
        lo, hi = ch[0]["id"], ch[-1]["id"]
        sel += [
            "\tAND = {",
            f"\t\tcheck_variable = {{ DHGE_v680_pup_sel > {lo - 1} }}",
            f"\t\tcheck_variable = {{ DHGE_v680_pup_sel < {hi + 1} }}",
            "\t\tOR = {",
        ]
        sel += [
            f"\t\t\tAND = {{ check_variable = {{ DHGE_v680_pup_sel = {o['id']} }} DHGE_v680_pup_can_{o['key']}_trigger = yes }}"
            for o in ch
        ]
        sel += ["\t\t}", "\t}"]
    sel.append("}")
    out.append(_block("DHGE_v680_pup_sel_can_trigger", sel))
    return "\n".join(out)


def emit_browser_effects(options: list[dict]) -> str:
    """Per-option release effects, the list scan, the rebuild and the release dispatch."""
    out = [
        "# Darkest Hour: Shattered Dawn — release effects and list building for the Subjects tab of the strategic hub",
        "# Generated by tools/generate_global_puppets.py — DO NOT hand-edit. Hand-written helpers: DHGE_v680_pup_effects.txt",
        "",
    ]
    for o in options:
        out.append(_block(f"DHGE_v680_pup_rel_{o['key']}_effect", o["rel"]))
    scan: list[str] = []
    for r, code in enumerate(PUP_REGIONS, 1):
        scan += [
            "if = {",
            f"\tlimit = {{ OR = {{ check_variable = {{ DHGE_v680_pup_rgn = 0 }} check_variable = {{ DHGE_v680_pup_rgn = {r} }} }} }}",
        ]
        for o in options:
            if o["region"] != code:
                continue
            scan.append(
                f"\tif = {{ limit = {{ DHGE_v680_pup_can_{o['key']}_trigger = yes }} "
                f"set_temp_variable = {{ DHGE_v680_pup_t_opt = {o['id']} }} "
                f"set_temp_variable = {{ DHGE_v680_pup_t_tag = {o['tag']} }} "
                f"set_temp_variable = {{ DHGE_v680_pup_t_tier = {PUP_TIER_NUM[o['tier']]} }} "
                f"set_temp_variable = {{ DHGE_v680_pup_t_kind = {1 if o['kind'] == 'bespoke' else 2} }} "
                "DHGE_v680_pup_put_effect = yes }"
            )
        scan.append("}")
    out.append(_block("DHGE_v680_pup_scan_effect", scan))
    out.append(_block("DHGE_v680_pup_rebuild_effect", [
        "DHGE_v680_pup_clear_slots_effect = yes",
        "DHGE_v680_pup_scan_effect = yes",
        "# A release or a lost capital can empty the current page: fall back to the first page once.",
        "if = {",
        "\tlimit = {",
        "\t\tcheck_variable = { DHGE_v680_pup_pg > 0 }",
        "\t\tNOT = { check_variable = { DHGE_v680_pup_t_n > DHGE_v680_pup_t_lo } }",
        "\t}",
        "\tset_variable = { DHGE_v680_pup_pg = 0 }",
        "\tDHGE_v680_pup_clear_slots_effect = yes",
        "\tDHGE_v680_pup_scan_effect = yes",
        "}",
        "DHGE_v680_pup_finish_page_effect = yes",
    ]))
    disp: list[str] = []
    for ci, ch in enumerate(_chunks(options)):
        lo, hi = ch[0]["id"], ch[-1]["id"]
        disp += [
            "if = {" if ci == 0 else "else_if = {",
            f"\tlimit = {{ check_variable = {{ DHGE_v680_pup_sel > {lo - 1} }} check_variable = {{ DHGE_v680_pup_sel < {hi + 1} }} }}",
        ]
        for oi, o in enumerate(ch):
            disp += [
                "\tif = {" if oi == 0 else "\telse_if = {",
                f"\t\tlimit = {{ check_variable = {{ DHGE_v680_pup_sel = {o['id']} }} DHGE_v680_pup_can_{o['key']}_trigger = yes has_political_power > {PUP_COST - 0.01:.2f} }}",
                f"\t\tadd_political_power = -{PUP_COST}",
                f"\t\thidden_effect = {{ DHGE_v680_pup_rel_{o['key']}_effect = yes }}",
                f"\t\tcustom_effect_tooltip = {o['tt']}",
                "\t}",
            ]
        disp.append("}")
    disp += [
        "hidden_effect = {",
        "\tset_variable = { DHGE_v680_pup_sel = 0 }",
        "\tDHGE_v680_pup_rebuild_effect = yes",
        "}",
    ]
    out.append(_block("DHGE_v680_pup_dispatch_effect", disp))
    return "\n".join(out)


def check_script_syntax(rel: str, text: str) -> None:
    code_lines = [ln.split("#", 1)[0] for ln in text.splitlines()]
    code = "\n".join(code_lines)
    opens, closes = code.count("{"), code.count("}")
    assert opens == closes, f"{rel}: unbalanced braces ({opens} vs {closes})"
    for bad in (">=", "<=", "on_daily", "meta_trigger", "days_re_enable = 180", "create_dynamic_country"):
        assert bad not in code, f"{rel}: forbidden construct '{bad}'"
    for m in re.finditer(r"\b(?:set_temp_variable|add_to_temp_variable)\s*=\s*\{\s*([A-Za-z0-9_]+)", code):
        assert m.group(1).startswith("DHGE_"), f"{rel}: variable '{m.group(1)}' lacks DHGE_ prefix"


def main() -> int:
    data = load_game_data()
    real_set = set(data["real_tags"])
    seen_pairs: set[tuple[str, str]] = set(data["v401_pairs"])
    bespoke_by_tag: dict[str, set[str]] = {}
    for ovl, tgt in data["v401_pairs"]:
        bespoke_by_tag.setdefault(tgt, set()).add(ovl)

    en_loc: dict[str, str] = {}
    cn_loc: dict[str, str] = {}

    def add_loc(key: str, en_val: str, cn_val: str) -> None:
        ev = sanitize_loc(en_val)
        cv = sanitize_loc(cn_val)
        for label, v in (("EN", ev), ("CN", cv)):
            bm = FORBIDDEN_PUBLIC_RE.search(v)
            assert bm is None, f"Forbidden word '{bm.group(0)}' in {label} key {key}: {v}"
            sm = STALE_LOC_RE.search(v)
            assert sm is None, f"Stale marker '{sm.group(0)}' in {label} key {key}: {v}"
            assert not LOC_AT_RE.search(v), f"Stray '@' in {label} key {key}: {v}"
        en_loc[key] = ev
        cn_loc[key] = cv

    # Game rule GRANULAR_BALKANIZE + Categories + UI Filter Toggles + Global Handover loc
    add_loc("DHGE_RULE_PUPPET_AI_GRANULAR", "Auto-Release (Granular & Colonial Splits)", "自动释放（启用全细分与殖民地拆分）")
    add_loc(
        "DHGE_RULE_PUPPET_AI_GRANULAR_DESC",
        "AI also releases East Front ethnic regions, minor European states and colonial puppets. More countries late in the game, so it runs a little slower.",
        "AI还会拆出东线民族区、欧洲小邦和殖民地傀儡。后期国家更多，运行稍慢。",
    )
    add_loc("DHGE_v410_ger_expanded_cat", "Reich Granular & Colonial Puppets", "帝国细分辖区与海外殖民地")
    add_loc(
        "DHGE_v410_ger_expanded_cat_desc",
        "Germany's secondary subjects: European ethnic partitions, second-tier Eastern Front territories (Gotengau Crimea, Kalmykia, Ostland, Caucasus and Turkestan sub-units), the 1914 Schutzgebiete colonies, and overseas bases. Autonomy follows Germany's current path; each release hands over a security force, weapons and manpower.",
        "德国的次级傀儡：欧洲民族分治区、东线二级辖区与东方军团区（克里米亚哥特大区、卡尔梅克、东方/高加索/突厥斯坦细分），1914 年时的海外保护领（西南非、东非、喀麦隆、多哥、青岛、新几内亚、南洋群岛）及海外基地。自治程度随德国当前路线变化，释放时移交治安部队、武器与人力。",
    )
    add_loc("DHGE_v410_global_puppets_cat", "Sovereign Puppet & Sphere Administration", "全球大国与地区傀儡总署")
    add_loc(
        "DHGE_v410_global_puppets_cat_desc",
        "Conqueror-specific releases of puppets, mandates, occupation zones and sister republics for the major and regional powers. Every release hands over a security garrison, weapons and manpower.",
        "按征服者不同，为各大国与地区强国提供专属的傀儡、托管地、占领区与姐妹共和国释放决议。每次释放都会移交一支治安部队，以及武器与人力。",
    )
    add_loc("DHGE_v410_universal_puppets_cat", "Universal Releasable Nations", "通用附庸释放")
    add_loc(
        "DHGE_v410_universal_puppets_cat_desc",
        "Once you hold a country's capital, you can install its government here as your subject. Each release costs political power.",
        "占领他国首府后，可在此扶植该国政府为附庸。每次释放都要花费政治点数。",
    )
    add_loc("DHGE_v410_handover_global_puppets", "Hand Over Occupied Territory to Existing Subjects", "向现有附庸移交新占领土")
    add_loc(
        "DHGE_v410_handover_global_puppets_desc",
        "Transfer newly occupied or owned non-core, non-claimed states that are cores or claims of our existing managed puppets.",
        "将我国新占领或拥有的非核心、非宣称地块批量移交给对其拥有核心或宣称的既有附属国，降低驻军消耗。",
    )
    add_loc(
        "DHGE_v410_handover_global_puppets_tt",
        "Transfers all eligible occupied/owned non-core states to matching managed subjects.",
        "将全部符合条件的占领/拥有地块移交给对应的既有傀儡国。",
    )

    registry_bespoke = []
    options: list[dict] = []

    def process_group(overlord: str, entries: list[tuple], file_label: str, cat_name: str) -> list[str]:
        blocks: list[str] = []
        assert overlord in real_set, f"Invalid overlord {overlord}"
        for row in entries:
            tag, slug, en_name, cn_name, autonomy, tier, ai_mode, group, cap_ov, extra_st, core_src = row
            if (overlord, tag) in PROMOTE_HIST:
                ai_mode = "historical"
            elif (overlord, tag) in PROMOTE_MACRO and ai_mode == "granular":
                ai_mode = "macro"

            assert tag in real_set, f"{overlord}: unknown target tag {tag}"
            assert tag != overlord, f"{overlord}: cannot puppet self"
            if (overlord, tag) in seen_pairs:
                raise AssertionError(f"Duplicate bespoke pair ({overlord}, {tag}) in {file_label}")
            seen_pairs.add((overlord, tag))
            bespoke_by_tag.setdefault(tag, set()).add(overlord)

            cap = resolve_capital(tag, data, cap_ov)
            for s in extra_st:
                assert s in data["state_names"] and s not in data["state_impass"], f"{overlord}->{tag}: bad extra state {s}"
            for cs in core_src:
                assert cs in real_set, f"{overlord}->{tag}: bad core source {cs}"

            dec_id = f"DHGE_v410_rel_{overlord}_{slug}"
            ctag = f"DHGE_V410_{overlord}_{tag}"
            opt_key = f"{overlord}_{slug}"
            dec_txt, can, rel = emit_bespoke_decision(
                dec_id=dec_id,
                overlord=overlord,
                tag=tag,
                cap=cap,
                extra_states=extra_st,
                core_sources=core_src,
                cosmetic_tag=ctag,
                autonomy=autonomy,
                tier=tier,
                ai_mode=ai_mode,
                opt_key=opt_key,
                axis_cat=cat_name == "DHGE_v401_axis_puppets_cat",
            )
            if dec_txt is not None:
                blocks.append(dec_txt)
            options.append({
                "key": opt_key, "kind": "bespoke", "tag": tag, "tier": tier, "tt": f"{dec_id}_tt",
                "region": infer_tab(tag, cap, data), "can": can, "rel": rel,
            })
            # Dynamic ideology cosmetic names for SOV (Red SSR vs White Imperial Governorate)
            if overlord == "SOV":
                red_en, red_cn = f"{en_name} People's Republic", f"{cn_name}苏维埃人民共和国"
                wh_en, wh_cn = f"Imperial Governorate of {en_name}", f"俄属{cn_name}帝国总督区"
                add_loc(ctag, red_en, red_cn)
                add_loc(f"{ctag}_DEF", f"the {red_en}", red_cn)
                add_loc(f"{ctag}_ADJ", en_name, cn_name)
                add_loc(f"{ctag}_communist", red_en, red_cn)
                add_loc(f"{ctag}_communist_DEF", f"the {red_en}", red_cn)
                add_loc(f"{ctag}_socialist", f"{en_name} Socialist Republic", f"{cn_name}社会主义共和国")
                add_loc(f"{ctag}_socialist_DEF", f"the {en_name} Socialist Republic", f"{cn_name}社会主义共和国")
                add_loc(f"{ctag}_authoritarian", wh_en, wh_cn)
                add_loc(f"{ctag}_authoritarian_DEF", f"the {wh_en}", wh_cn)
                add_loc(f"{ctag}_fascist", wh_en, wh_cn)
                add_loc(f"{ctag}_fascist_DEF", f"the {wh_en}", wh_cn)
                add_loc(f"{ctag}_democratic", f"Republic of {en_name}", f"{cn_name}民主盟邦")
                add_loc(f"{ctag}_democratic_DEF", f"the Republic of {en_name}", f"{cn_name}民主盟邦")
                disp_en, disp_cn = en_name, cn_name
            else:
                add_loc(ctag, en_name, cn_name)
                add_loc(f"{ctag}_DEF", en_name, cn_name)
                add_loc(f"{ctag}_ADJ", en_name, cn_name)
                if overlord == "GER":
                    base_en = data["loc_en"].get(tag, data["hc_info"][tag][0])
                    base_cn = data["loc_cn"].get(tag, cn_name)
                    add_loc(f"{ctag}_communist", f"Volksrepublik {base_en}", f"{base_cn}人民共和国")
                    add_loc(f"{ctag}_communist_DEF", f"Volksrepublik {base_en}", f"{base_cn}人民共和国")
                    add_loc(f"{ctag}_socialist", f"Räterepublik {base_en}", f"{base_cn}苏维埃共和国")
                    add_loc(f"{ctag}_socialist_DEF", f"Räterepublik {base_en}", f"{base_cn}苏维埃共和国")
                    add_loc(f"{ctag}_democratic", f"Associated Republic of {base_en}", f"{base_cn}泛欧联系共和国")
                    add_loc(f"{ctag}_democratic_DEF", f"Associated Republic of {base_en}", f"{base_cn}泛欧联系共和国")
                disp_en, disp_cn = en_name, cn_name

            texts = release_texts(
                "bespoke_sov" if overlord == "SOV" else "bespoke", disp_en, disp_cn,
                data["state_loc_en"].get(cap, data["state_names"][cap]), data["state_loc_cn"].get(cap, data["state_names"][cap]),
                TIER_TT_EN[tier], TIER_TT_CN[tier], overlord,
            )
            add_loc(dec_id, *texts["name"])
            add_loc(f"{dec_id}_desc", *texts["desc"])
            add_loc(f"{dec_id}_tt", *texts["tt"])
            registry_bespoke.append({
                "id": dec_id,
                "file": file_label,
                "category": cat_name,
                "overlord": overlord,
                "target": tag,
                "capital": cap,
                "extra_states": extra_st,
                "core_sources": core_src,
                "cosmetic_tag": ctag,
                "en_name": en_name,
                "cn_name": cn_name,
                "autonomy": autonomy,
                "tier": tier,
                "ai_mode": ai_mode,
                "group": group,
                "live_1933": bool(data["tag_owned"].get(tag)),
                "ai_decision": dec_txt is not None,
            })
        return blocks

    # 1. Categories file
    non_axis_allowed = "\n".join(f"\t\t\toriginal_tag = {t}" for t in NON_AXIS_BESPOKE_OVERLORDS)
    cat_txt = (
        "# Darkest Hour: Shattered Dawn (v4.1.0) — Global & Universal Puppet Decision Categories\n"
        "# Generated by tools/generate_global_puppets.py — DO NOT hand-edit.\n\n"
        "DHGE_v410_ger_expanded_cat = {\n"
        "\ticon = GFX_decision_category_ger_reichskommissariats\n"
        "\tpriority = 97\n"
        "\tallowed = { original_tag = GER }\n"
        "\tvisible = {\n"
        "\t\tis_ai = yes\n"
        f"\t\t{PLAYER_ONLY_CAT_GATE}\n"
        "\t\tis_subject = no\n"
        "\t\tany_controlled_state = { NOT = { is_core_of = ROOT } }\n"
        "\t}\n"
        "}\n\n"
        "DHGE_v410_global_puppets_cat = {\n"
        "\tpicture = GFX_DHGE_hdr_d2_sphere_administration\n"
        "\ticon = generic_political_discourse\n"
        "\tpriority = 97\n"
        "\tallowed = {\n"
        "\t\tOR = {\n"
        f"{non_axis_allowed}\n"
        "\t\t}\n"
        "\t}\n"
        "\tvisible = {\n"
        f"\t\t{PLAYER_ONLY_CAT_GATE}\n"
        "\t\tis_subject = no\n"
        "\t\tOR = {\n"
        "\t\t\tnum_subjects > 0\n"
        "\t\t\tany_controlled_state = { NOT = { is_core_of = ROOT } }\n"
        "\t\t}\n"
        "\t}\n"
        "}\n\n"
        "DHGE_v410_universal_puppets_cat = {\n"
        "\tpicture = GFX_DHGE_hdr_d2_releasable_nations\n"
        "\ticon = generic_political_discourse\n"
        "\tpriority = 96\n"
        "\tvisible = {\n"
        "\t\tis_ai = no\n"
        "\t\tis_subject = no\n"
        "\t\tany_controlled_state = { NOT = { is_core_of = ROOT } }\n"
        "\t}\n"
        "}\n"
    )

    # 2. GER Expanded puppets
    ger_blocks = process_group(
        "GER", GER_EXPANDED, "mod/common/decisions/DHGE_v410_ger_expanded_puppets.txt", "DHGE_v410_ger_expanded_cat"
    )
    ger_txt = (
        "# Darkest Hour: Shattered Dawn (v4.1.0) — Germany Curated Granular, East Front Tier-2 & Colonial Puppets\n"
        "# Generated by tools/generate_global_puppets.py — Strict HOI4 1.20 syntax.\n"
        "DHGE_v410_ger_expanded_cat = {\n"
        + "\n\n".join(ger_blocks)
        + "\n}\n"
    )

    # 3. Majors puppets (Axis majors JAP/ITA/SPA -> DHGE_v401_axis_puppets_cat; SOV/USA/ENG/FRA/CHI/PRC -> DHGE_v410_global_puppets_cat)
    maj_axis_blocks = []
    maj_glob_blocks = []
    # 1-click handover inside DHGE_v410_global_puppets_cat
    global_handover = (
        "\tDHGE_v410_handover_global_puppets = {\n"
        "\t\ticon = GFX_decision_generic_political_discourse\n"
        "\t\tvisible = {\n"
        f"\t\t\t{PLAYER_ONLY_CAT_GATE}\n"
        "\t\t\tis_subject = no\n"
        "\t\t\thas_civil_war = no\n"
        "\t\t\tany_subject_country = { has_country_flag = DHGE_managed_puppet NOT = { has_country_flag = DHGE_v420_starting_subject } }\n"
        "\t\t\tany_controlled_state = { NOT = { is_core_of = ROOT } NOT = { is_claimed_by = ROOT } NOT = { has_state_flag = DHGE_start_owner_@ROOT } }\n"
        "\t\t}\n"
        "\t\tavailable = {\n"
        "\t\t\tis_subject = no\n"
        "\t\t\tany_subject_country = { has_country_flag = DHGE_managed_puppet NOT = { has_country_flag = DHGE_v420_starting_subject } }\n"
        "\t\t}\n"
        "\t\tcost = 0\n"
        "\t\tdays_re_enable = 60\n"
        "\t\tai_will_do = {\n"
        "\t\t\tfactor = 25\n"
        "\t\t\tmodifier = { factor = 0 has_game_rule = { rule = DHGE_rule_axis_puppet_ai option = PLAYER_ONLY } }\n"
        "\t\t\tmodifier = { factor = 0 NOT = { has_country_flag = DHGE_v420_global_ho_ready } }\n"
        "\t\t}\n"
        "\t\tcomplete_effect = {\n"
        "\t\t\tset_temp_variable = { DHGE_gho_cnt = 0 }\n"
        "\t\t\tevery_subject_country = {\n"
        "\t\t\t\tlimit = { has_country_flag = DHGE_managed_puppet NOT = { has_country_flag = DHGE_v420_starting_subject } }\n"
        "\t\t\t\tevery_state = {\n"
        "\t\t\t\t\tlimit = {\n"
        "\t\t\t\t\t\tOR = { is_controlled_by = ROOT is_owned_by = ROOT }\n"
        "\t\t\t\t\t\tNOT = { is_core_of = ROOT }\n"
        "\t\t\t\t\t\tNOT = { is_claimed_by = ROOT }\n"
        "\t\t\t\t\t\tNOT = { has_state_flag = DHGE_start_owner_@ROOT }\n"
        "\t\t\t\t\t\tOR = { is_core_of = PREV is_claimed_by = PREV }\n"
        "\t\t\t\t\t}\n"
        "\t\t\t\t\tadd_to_temp_variable = { DHGE_gho_cnt = 1 }\n"
        "\t\t\t\t\tif = { limit = { is_owned_by = ROOT } transfer_state_to = PREV }\n"
        "\t\t\t\t\telse_if = { limit = { OWNER = { has_war_with = PREV } } add_contested_owner = PREV set_state_controller_to = PREV }\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t\tclr_country_flag = DHGE_v420_global_ho_ready\n"
        "\t\t\tif = {\n"
        "\t\t\t\tlimit = { check_variable = { DHGE_gho_cnt > 0 } }\n"
        '\t\t\t\tlog = "DHGE_GLOBAL_PUPPET_HANDOVER overlord=[ROOT.GetTag] states=[?DHGE_gho_cnt|0] date=[GetDateText]"\n'
        "\t\t\t}\n"
        "\t\t\tcustom_effect_tooltip = DHGE_v410_handover_global_puppets_tt\n"
        "\t\t}\n"
        "\t}"
    )
    maj_glob_blocks.append(global_handover)
    for ovl, entries in MAJORS_BESPOKE.items():
        if ovl in AXIS_OVERLORDS:
            maj_axis_blocks.extend(
                process_group(ovl, entries, "mod/common/decisions/DHGE_v410_majors_puppets.txt", "DHGE_v401_axis_puppets_cat")
            )
        else:
            maj_glob_blocks.extend(
                process_group(ovl, entries, "mod/common/decisions/DHGE_v410_majors_puppets.txt", "DHGE_v410_global_puppets_cat")
            )
    maj_txt = (
        "# Darkest Hour: Shattered Dawn (v4.1.0) — Major Powers Conqueror-Distinct Puppet Decisions\n"
        "# Generated by tools/generate_global_puppets.py — Strict HOI4 1.20 syntax.\n"
        "DHGE_v401_axis_puppets_cat = {\n"
        + "\n\n".join(maj_axis_blocks)
        + "\n}\n\n"
        "DHGE_v410_global_puppets_cat = {\n"
        + "\n\n".join(maj_glob_blocks)
        + "\n}\n"
    )

    # 4. Regionals puppets
    reg_axis_blocks = []
    reg_glob_blocks = []
    for ovl, entries in REGIONALS_BESPOKE.items():
        if ovl in AXIS_OVERLORDS:
            reg_axis_blocks.extend(
                process_group(ovl, entries, "mod/common/decisions/DHGE_v410_regionals_puppets.txt", "DHGE_v401_axis_puppets_cat")
            )
        else:
            reg_glob_blocks.extend(
                process_group(ovl, entries, "mod/common/decisions/DHGE_v410_regionals_puppets.txt", "DHGE_v410_global_puppets_cat")
            )
    reg_txt = (
        "# Darkest Hour: Shattered Dawn (v4.1.0) — 27 Regional Powers Bespoke Puppet Decisions\n"
        "# Generated by tools/generate_global_puppets.py — Strict HOI4 1.20 syntax.\n"
        "DHGE_v401_axis_puppets_cat = {\n"
        + "\n\n".join(reg_axis_blocks)
        + "\n}\n\n"
        "DHGE_v410_global_puppets_cat = {\n"
        + "\n\n".join(reg_glob_blocks)
        + "\n}\n"
    )

    # 5. Universal releases: no decisions any more, only browser options (the AI never took them)
    tags_registry = {}
    live_cnt = 0
    dormant_cnt = 0
    univ_cnt = 0
    for tag in data["real_tags"]:
        cap = resolve_capital(tag, data)
        extra_st = ZERO_CORE_EXTRA_STATES.get(tag, [])
        tab = infer_tab(tag, cap, data)
        cores = [s for s in data["tag_cores"].get(tag, []) if s not in data["state_impass"]]
        owned = [s for s in data["tag_owned"].get(tag, []) if s not in data["state_impass"]]
        is_live = len(owned) > 0
        if is_live:
            live_cnt += 1
        else:
            dormant_cnt += 1
        tier = infer_tier(tag, len(cores))
        is_gran = tag in SIBERIAN_AND_MICRO_WARLORDS
        en_nm = data["loc_en"].get(tag, data["hc_info"][tag][0])
        cn_nm = data["loc_cn"].get(tag) or CN_NAME_FALLBACK.get(tag, en_nm)
        excl = sorted(bespoke_by_tag.get(tag, set()))
        can, rel = emit_universal_release(tag, cap, extra_st, tier, excl)
        univ_cnt += 1
        did = f"DHGE_v410_univ_rel_{tag}"
        options.append({
            "key": f"U_{tag}", "kind": "universal", "tag": tag, "tier": tier, "tt": f"{did}_tt",
            "region": tab, "can": can, "rel": rel,
        })
        texts = release_texts(
            "universal", en_nm, cn_nm,
            data["state_loc_en"].get(cap, data["state_names"][cap]), data["state_loc_cn"].get(cap, data["state_names"][cap]),
            TIER_TT_EN[tier], TIER_TT_CN[tier],
        )
        add_loc(did, *texts["name"])
        add_loc(f"{did}_desc", *texts["desc"])
        add_loc(f"{did}_tt", *texts["tt"])
        tags_registry[tag] = {
            "en": en_nm,
            "cn": cn_nm,
            "live_1933": is_live,
            "capital": cap,
            "capital_name": data["state_names"][cap],
            "continent": data["state_cont"].get(cap, "europe"),
            "tab": tab,
            "core_count": len(cores),
            "owned_1933_count": len(owned),
            "default_tier": tier,
            "is_granular_only": is_gran,
            "bespoke_overlords": excl,
        }

    # Option ids: bespoke in registry order, then universal. One option per (player, country) at most:
    # a universal release excludes every overlord that has a bespoke one for that country.
    for i, o in enumerate(options, 1):
        o["id"] = i
    by_key = {o["key"]: o for o in options}
    assert len(by_key) == len(options), "duplicate browser option key"
    for b in registry_bespoke:
        b["option_id"] = by_key[b["id"].removeprefix("DHGE_v410_rel_")]["id"]
    for tag, entry in tags_registry.items():
        entry["option_id"] = by_key[f"U_{tag}"]["id"]
    for o in options:
        assert o["region"] in PUP_REGIONS, f"{o['key']}: unknown region {o['region']}"

    univ_txt = (
        "# Darkest Hour: Shattered Dawn — universal releases\n"
        "# Players release these from the Subjects tab of the strategic hub (DHGE_v680_pup_gen_effects.txt);\n"
        "# the AI never took them, so no decisions are left here.\n"
        "# Generated by tools/generate_global_puppets.py — DO NOT hand-edit.\n"
    )

    # Verify strict syntax before writing any file
    outputs = {
        "mod/common/decisions/categories/DHGE_v410_global_puppets_cat.txt": cat_txt,
        "mod/common/decisions/DHGE_v410_ger_expanded_puppets.txt": ger_txt,
        "mod/common/decisions/DHGE_v410_majors_puppets.txt": maj_txt,
        "mod/common/decisions/DHGE_v410_regionals_puppets.txt": reg_txt,
        "mod/common/decisions/DHGE_v410_universal_puppets.txt": univ_txt,
        PUP_GEN_TRIGGERS: emit_browser_triggers(options),
        PUP_GEN_EFFECTS: emit_browser_effects(options),
    }
    for rel, txt in outputs.items():
        check_script_syntax(rel, txt)

    # Verify 100% EN==CN loc parity
    assert set(en_loc.keys()) == set(cn_loc.keys()), "EN/CN loc key mismatch!"
    sorted_keys = sorted(en_loc.keys())
    en_yml = "l_english:\n" + "\n".join(f' {k}:0 "{en_loc[k]}"' for k in sorted_keys) + "\n"
    cn_yml = "l_simp_chinese:\n" + "\n".join(f' {k}:0 "{cn_loc[k]}"' for k in sorted_keys) + "\n"

    # Write all generated files
    for rel, txt in outputs.items():
        fp = REPO / rel
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text(txt, encoding="utf-8", newline="\r\n" if rel in CRLF_OUTPUTS else "\n")

    (MOD / "localisation" / "english" / "DHGE_v410_global_puppets_l_english.yml").write_text(
        en_yml, encoding="utf-8-sig", newline="\n"
    )
    (MOD / "localisation" / "simp_chinese" / "DHGE_v410_global_puppets_l_simp_chinese.yml").write_text(
        cn_yml, encoding="utf-8-sig", newline="\n"
    )

    reg_obj = {
        "version": "6.0.0",
        "stats": {
            "total_static_tags": data["total_tags"],
            "real_static_tags": len(data["real_tags"]),
            "reserved_dynamic_tags": data["dyn_reserved"],
            "live_1933_count": live_cnt,
            "dormant_1933_count": dormant_cnt,
            "bespoke_v401_count": data["v401_count"],
            "bespoke_v410_ger_count": sum(1 for b in registry_bespoke if b["file"].endswith("ger_expanded_puppets.txt")),
            "bespoke_v410_majors_count": sum(1 for b in registry_bespoke if b["file"].endswith("majors_puppets.txt")),
            "bespoke_v410_regionals_count": sum(1 for b in registry_bespoke if b["file"].endswith("regionals_puppets.txt")),
            "bespoke_total_count": data["v401_count"] + len(registry_bespoke),
            "universal_count": univ_cnt,
            "ai_only_decision_count": sum(1 for b in registry_bespoke if b["ai_decision"]),
            "browser_option_count": len(options),
            "total_unique_overlord_tag_pairs_bespoke": len(seen_pairs),
            "loc_keys_per_lang": len(sorted_keys),
        },
        "tags": tags_registry,
        "bespoke_v410": registry_bespoke,
    }
    (REPO / "tools" / "puppet_registry.json").write_text(
        json.dumps(reg_obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )

    print("GENERATED GLOBAL PUPPET SYSTEM OK:")
    for k, v in reg_obj["stats"].items():
        print(f"  {k}: {v}")
    return 0


def _cli(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser(description="Generate the global puppet/release system from the standalone map and mod/.")
    ap.add_argument(
        "--check",
        action="store_true",
        help="regenerate in memory and compare with the files on disk; writes nothing, exits 1 on any difference",
    )
    args = ap.parse_args(argv)
    if args.check:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from dhge_v630_gencheck import run_check

        return run_check(
            "generate_global_puppets",
            main,
            REPO,
            required=(
                (SA / "map" / "definition.csv", "reads the standalone map; build release_standalone/ShatteredDawn first"),
                (SA / "common" / "country_tags", "reads the standalone country tags"),
                (SA / "history" / "states", "reads the standalone state histories"),
            ),
        )
    return main()


if __name__ == "__main__":
    raise SystemExit(_cli())
