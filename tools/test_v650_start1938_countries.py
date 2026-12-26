"""1938 start: politics, laws, technology, focuses and diplomacy (tools/start1938_countries.py)."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
import re
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_1938_bookmark as builder
import build_start1938_startup as startup
import start1938_countries as countries
from _paths import STANDALONE_DIR, skip_unless_assets
from bookmark_industry import strip_1938_block
from pdx_parser import Node, children_of, first_scalar, get_nodes, parse_file, parse_text, strip_quotes, walk_nodes

MOD_DIR = Path(__file__).resolve().parent.parent / "mod"
START = date(1938, 9, 28)
DEEP = ("GER", "CZE", "POL")
# The design book asks for 0.85 in Czechoslovakia; the laws of its mobilisation leave 0.81 at a base value of 1.
TARGETS = {"GER": (0.50, 0.30), "CZE": (0.55, 0.81), "POL": (0.55, 0.55), "FRA": (0.40, 0.25)}
# Share of the ruling party's popularity that counts as stability: the vanilla define as remembered, not read from a file.
POPULARITY_SHARE = 0.15
# What startup effects add outside the country's block: DHGE_dyn_GER_ord_ws, DHGE_dyn_POL_deter_ws, DHGE_dyn_FRA_ws/_stab.
STARTUP_WAR_SUPPORT = {"GER": 0.02, "CZE": 0.0, "POL": 0.03, "FRA": -0.10}
STARTUP_STABILITY = {"FRA": -0.10}
SPENDING_LAWS = ("taxation", "social_spending", "research_spending", "army_spending")
DATE_IN_LIMIT = re.compile(r"(\d+)\.(\d+)\.(\d+)")
FIRES_EVENTS = {"country_event", "news_event", "state_event", "complete_national_focus", "activate_mission",
                "declare_war_on", "create_faction_from_template", "create_faction", "add_to_faction"}

# The war in China was under way: Japan declares it, China leads the united front.
WARS_IN_HISTORY = {"JAP": {"declare_war_on"}, "CHI": {"create_faction_from_template", "add_to_faction"}}

# Trees of the 1938 start: reloaded empty by DHGE_v3_startup_split_on_actions.txt, except the German and the Czech one.
TREES = {
    "GER": "GER_fascist", "CZE": "DHGE_cze_tree", "POL": "DHGE_POL_act1_sanation", "ENG": "DHGE_ENG_act1_national_gov",
    "FRA": "DHGE_FRA_act1_valse", "ITA": "DHGE_ITA_act1_diarchia", "SOV": "DHGE_SOV_red_tree",
    "USA": "DHGE_USA_act1_new_deal", "JAP": "DHGE_JAP_act1_national_unity", "CHI": "DHGE_CHI_act1_nanjing",
    "PRC": "DHGE_PRC_act1_soviet_longmarch", "MAN": "DHGE_MAN_act1_regency", "SPA": "DHGE_SPA_act1_cortes",
}
WINDOW = 60
# Events and appointments of the focuses that can be chosen in the first 60 days, read one by one: undated, or later than
# 28 September 1938. A new entry has to be read before it is added here.
REVIEWED = {
    "GER": """DHGE_hist.3 DHGE_hist.9 DHGE_hist.15 DHGE_hist.17 DHGE_hist.25 DHGE_hist.40 DHGE_hist.41 DHGE_hist.43
        DHGE_hist.50 DHGE_hist.59 DHGE_hist.62 DHGE_hist.63 DHGE_v470_council.11 DHGE_v510_ger_ic.1 DHGE_v510_ger_ic.2
        DHGE_v510_ger_ic.3 DHGE_v510_ger_ic.6 GER_Berlin_Pact.1 GER_Berlin_Pact.5 GER_Kriegsmarine.1
        GER_Molotov_Ribbentrop.1 GER_SS.2 GER_Stahlpakt.1 GER_Sudtirol_Crisis.1 GER_Trade_Agreement_USSR.1
        GER_Karl_Donitz_CoNavy""",
    "CZE": """DHGE_cze.19 DHGE_cze.20 DHGE_cze.32 DHGE_cze.51 DHGE_cze.52 DHGE_cze.56 DHGE_v250_danube.31
        DHGE_v250_danube.32 DHGE_v290_maj.63 DHGE_v510_pup.12""",
    "POL": """DHGE_s38_ger.807 DHGE_pol_ev.8 DHGE_pol_ev.38 DHGE_pol_ev.46 DHGE_pol_ev.48 DHGE_pol_ev.64 DHGE_pol_ev.70 DHGE_pol_ev.79
        DHGE_pol_ev.80 DHGE_pol_ev.81 DHGE_pol_ev.82 DHGE_pol_ev.83 DHGE_pol_ev.84 DHGE_pol_ev.88 DHGE_pol_ev.89
        DHGE_pol_ev.90 DHGE_pol_ev.91 DHGE_pol_ev.99 DHGE_pol_ev.100 DHGE_pol_ev.101 DHGE_v230_cps.16 DHGE_v230_cps.17
        DHGE_v290_maj.21 DHGE_v290_maj.23 DHGE_v290_maj.63 DHGE_v660c_pol.3 POL_Ignacy_Matuszewski_HoI
        POL_Stanislaw_Kopanski_CoStaff POL_Jozef_Zajac_CoAir POL_August_Zaleski_FM POL_Wladyslaw_Raczkiewicz_Deputy
        POL_Wladyslaw_Sikorski_CoArmy POL_Kazimierz_Sosnkowski_CoArmy""",
    "ENG": """DHGE_s38_ger.806 DHGE_s38_ger.820 DHGE_eng_v12.55 DHGE_eng_v12.56 DHGE_eng_v12.57 DHGE_eng_v12.58 DHGE_eng_v12.67 DHGE_eng_v12.71
        DHGE_eng_v12.78 DHGE_eng_v12.79 DHGE_eng_v12.80 DHGE_eng_v12.115 DHGE_v220_crisis.95 DHGE_v220_fe.14
        DHGE_v290_maj.63 DHGE_v470_council.11 UN_News.1 UN_News.2 UN_UNSC.1 ENG_Kingsley_Wood_AM
        ENG_Lord_John_Gort_CoStaff ENG_Stewart_Menzies_HoI ENG_Lord_Halifax_FM ENG_Anthony_Eden_FM""",
    "FRA": """DHGE_s38_ger.805 DHGE_fra_v12.41 DHGE_fra_v12.47 DHGE_fra_v12.49 DHGE_fra_v12.52 DHGE_fra_v12.54 DHGE_fra_v12.65
        DHGE_fra_v12.66 DHGE_fra_v12.67 DHGE_fra_v12.77 DHGE_fra_v12.81 DHGE_fra_v12.82 DHGE_v220_fe.4 DHGE_v260_cw.39
        DHGE_v260_cw.41 DHGE_v290_maj.63 DHGE_v470_council.11 DHGE_v510_wave2.16 UN_News.1 UN_News.2 UN_UNSC.1
        FRA_Paul_Reynaud_AM""",
    "ITA": """DHGE_ita_v13.8 DHGE_ita_v13.11 DHGE_ita_v13.15 DHGE_ita_v13.44 DHGE_v220_itaprc.2 DHGE_v290_maj.36
        DHGE_v290_maj.63 ITA_Arturo_Riccardi_CoNavy""",
    "SOV": """DHGE_sov.34 DHGE_sov.35 DHGE_sov.36 DHGE_sov.92 DHGE_sov.94 DHGE_sov.96 DHGE_sov.108 DHGE_sov.109
        DHGE_sov.140 DHGE_v220_crisis.95 DHGE_v220_sov_tur.11 DHGE_v220_sov_tur.12 DHGE_v290_maj.63
        SOV_Maksim_Litvinov_FM SOV_Yakov_Smushkevich_CoAir SOV_Vyacheslav_Molotov_FM SOV_Georgy_Malenkov_Deputy
        SOV_Alexander_Novikov_CoAir SOV_Lavrentiy_Beria_MoS SOV_Nikolai_Kuznetsov_CoNavy SOV_Arseny_Zverev_AM""",
    "USA": """DHGE_usa_v13.70 DHGE_usa_v13.73 DHGE_usa_v13.74 DHGE_usa_v13.77 DHGE_usa_v13.83 DHGE_usa_v13.84
        DHGE_usa_v13.88 DHGE_usa_v13.96 DHGE_usa_v13.98 DHGE_usa_v13.109 DHGE_usa_v13.121 DHGE_usa_v13.123
        DHGE_usa_v13.142 DHGE_v230_uj.2 DHGE_v290_maj.9 DHGE_v290_maj.63 DHGE_v360_maj.2 DHGE_v470_council.11
        DHGE_v510_wave2.16 UN_News.1 UN_News.2 UN_UNSC.1 USA_Harry_L_Hopkins_AM""",
    "JAP": """DHGE_jap_v13.34 DHGE_jap_v13.40 DHGE_jap_v13.50 DHGE_jap_v13.72 DHGE_jap_v13.94 DHGE_v290_maj.14 DHGE_v290_maj.63
        DHGE_v470_council.11 DHGE_v510_wave2.16""",
    "CHI": """DHGE_chi.28 DHGE_chi.29 DHGE_chi.30 DHGE_chi.31 DHGE_chi.32 DHGE_chi.33 DHGE_chi_exp.107 DHGE_chi_exp.45
        DHGE_chi_exp.62 DHGE_chi_exp.70 DHGE_chi_exp.72 DHGE_chi_exp.74 DHGE_chi_exp.78 DHGE_chi_exp.79
        DHGE_chi_exp.81 DHGE_chi_exp.82 DHGE_chi_exp.83 DHGE_chi_exp.84 DHGE_chi_exp.92 DHGE_chi_exp.93
        DHGE_chi_exp.94 DHGE_chi_exp.95 DHGE_chi_exp.98 DHGE_chi_news.12 DHGE_chi_news.6 DHGE_chi_news.7
        DHGE_chi_news.8 DHGE_v220_crisis.95 DHGE_s38_chi.1 DHGE_v230_cps.4 DHGE_v290_maj.39 DHGE_v290_maj.63 DHGE_v510_pup.11""",
    "PRC": """DHGE_prc_cw.44 DHGE_prc_cw.48 DHGE_prc_cw.49 DHGE_prc_cw.50 DHGE_prc_cw.51 DHGE_prc_cw.52 DHGE_prc_cw.53
        DHGE_prc_cw.54 DHGE_prc_cw.56 DHGE_prc_cw.57 DHGE_prc_cw.58 DHGE_prc_cw.59 DHGE_prc_cw.62 DHGE_prc_cw.63
        DHGE_prc_cw.64 DHGE_prc_cw.65 DHGE_prc_cw.67 DHGE_prc_cw.68 DHGE_prc_cw.72 DHGE_prc_cw.73 DHGE_prc_cw.74
        DHGE_prc_cw.75 DHGE_prc_cw.76 DHGE_prc_cw.77 DHGE_prc_cw.78 DHGE_prc_cw.80 DHGE_v220_crisis.95
        DHGE_v220_itaprc.12 DHGE_v220_itaprc.18 DHGE_v290_maj.43 DHGE_v290_maj.47 DHGE_v510_pup.11""",
    "MAN": """DHGE_man.10 DHGE_man.38 DHGE_man.39 DHGE_man.40 DHGE_man.41 DHGE_man.42 DHGE_man.43 DHGE_man.44 DHGE_man.45
        DHGE_v290_maj.63""",
    "SPA": """DHGE_spa_v13.110 DHGE_spa_v13.111 DHGE_spa_v13.117 DHGE_spa_v13.119 DHGE_spa_v13.92 DHGE_spa_v13.93
        DHGE_v230_cps.22 DHGE_v290_maj.27 DHGE_v290_maj.28 DHGE_v290_maj.63 DHGE_v470_council.11""",
}
# Focuses of the first weeks whose own text only names years from 1933 to 1937. Roads history did not take, or plans that go
# on from there; none of them brings an old event.
OLD_BACKGROUND = {
    "GER": """DHGE_GER_v35_ic_himmler_2 DHGE_GER_v35_ic_schacht_3 DHGE_GER_v35_ag_1_1 DHGE_GER_v35_ag_1_2""",
    "CZE": "DHGE_CZE_vah_valley_arsenal_dispersal DHGE_CZE_fast_armored_divisions",
    "POL": "",
    "ENG": "DHGE_V360_ENG_edward8_1 DHGE_V360_ENG_churchill36_1 DHGE_V360_ENG_churchill36_2",
    "FRA": "DHGE_V360_FRA_royal_1 DHGE_V360_FRA_doriot_1 DHGE_V360_FRA_commune_1 DHGE_V360_FRA_ic_2 DHGE_V360_FRA_ic_3",
    "ITA": "DHGE_ITA_three_services_readiness",
    "SOV": "",
    "USA": """DHGE_V360_USA_long_1 DHGE_V360_USA_techno_1 DHGE_V360_USA_techno_2 DHGE_V360_USA_red_1 DHGE_V360_USA_ic_2
        DHGE_V360_USA_bplot_3 DHGE_V360_USA_bplot_4""",
    "JAP": "", "CHI": "", "PRC": "", "MAN": "", "SPA": "",
}
# Its text dates the Pact of Steel to 1933; a slip of the old text, the event itself is later.
YEAR_IS_A_SLIP = {"GER_Berlin_Pact.5"}


# Decisions, missions and categories that a focus marked as done opens in the first weeks. Each was read and belongs in
# autumn 1938 or carries no date; the Soviet and American missions are finished by flags of the 1938 blocks.
REVIEWED_DECISIONS = set("""
DHGE_CZE_dec_48h_mobilization_drill DHGE_ENG_dec_chain_home_calibration DHGE_ENG_dec_shadow_factory_surge
DHGE_ENG_dec_suez_fortify_garrison DHGE_FRA_dec_maginot_northern_pillboxes DHGE_FRA_dec_sncaso_fighter_drive
DHGE_POL_dec_enigma_crack DHGE_SOV_urals_evac_prep DHGE_cze_exports_cat DHGE_cze_rop_cat DHGE_fin_succession_cat
DHGE_mil_politics_cat DHGE_pol_v13_cop_cat DHGE_pol_v13_underground_cat DHGE_rt_GER_fin_cat DHGE_rt_GER_mil_cat
DHGE_rt_GER_sa_cat DHGE_sa_political_cat ENG_An_Unsinkable_Aircraft_Carrier ENG_Establish_Maltese_Defences
ENG_Fortify_El_Alamein ENG_Imperial_Defence_Shakeup_Category ENG_Reinforce_the_Imperial_Lifeline
FRA_Finish_the_Maginot_Line_category GER_End_of_Czechoslovakia GER_Incorporate_The_Sudetenland GER_Integrate_Ostmark
GER_Memel GER_Reichswerke_category GER_Waffen_SS_category ITA_Impero_Coloniale SOV_Purge_Anti_Soviet_Army_Officers
SOV_Start_of_Constitutional_Elections USA_Bad_Neighbour
CHI_Expand_State_Steel_Mining CHI_Expand_State_Tungsten_Mining CHI_Mobilize_Newspaper_Companies
CHI_Mobilize_Student_Associations CHI_Mobilize_Trade_Unions CHI_Nationalize_Key_Industry
CHI_Nationalize_Mining CHI_Provincial_Representatives CHI_Provincial_Station_Troops CHI_Provincial_Taxes
DHGE_JAP_v13_dec_coal_liquefaction_push DHGE_JAP_v13_dec_manchuria_shale_surge
DHGE_prep_PRC_wangming DHGE_prep_PRC_zhou Expand_Manchurian_Airfields JAP_Advertise_Manchurian_Prosperity
JAP_Distribute_Monopolies_to_State_Companies JAP_Dowa_Automobiles JAP_Expand_Showa_Steel_Works
JAP_Hirotas_3_Principles_category JAP_Joint_Military_Exercises JAP_Manchurian_Airplanes
JAP_Manchurian_Chemical_Industry
""".split())


def merged(folder: str, pattern: str = "*.txt") -> list[Path]:
    files = {}
    for root in (STANDALONE_DIR, MOD_DIR):
        for path in (root / folder).rglob(pattern):
            files[path.relative_to(root).as_posix().lower()] = path
    return list(files.values())


@dataclass
class Tech:
    year: int = 0
    leads: set[str] = field(default_factory=set)
    needs: set[str] = field(default_factory=set)
    excludes: set[str] = field(default_factory=set)
    before: set[str] = field(default_factory=set)


@lru_cache(maxsize=None)
def idea_categories() -> dict[str, tuple[str, Node]]:
    return {
        idea.key: (category.key, idea)
        for path in merged("common/ideas") for root in get_nodes(parse_file(path), "ideas")
        for category in children_of(root) for idea in children_of(category) if isinstance(idea.value, list)
    }


@lru_cache(maxsize=None)
def characters() -> dict[str, list[Node]]:
    return {
        node.key: children_of(node)
        for path in merged("common/characters") for root in get_nodes(parse_file(path), "characters")
        for node in children_of(root) if isinstance(node.value, list)
    }


@lru_cache(maxsize=None)
def advisors() -> dict[str, tuple[str, str, list[str]]]:
    """Idea token -> (character, slot, traits)."""
    out = {}
    for name, fields in characters().items():
        for advisor in get_nodes(fields, "advisor"):
            parts = children_of(advisor)
            traits = [t.key for block in get_nodes(parts, "traits") for t in children_of(block)]
            out[first_scalar(parts, "idea_token")] = (name, first_scalar(parts, "slot"), traits)
    return out


@lru_cache(maxsize=None)
def traits() -> dict[str, Node]:
    return {
        trait.key: trait for path in merged("common/country_leader")
        for root in get_nodes(parse_file(path), "leader_traits") for trait in children_of(root)
    }


@lru_cache(maxsize=None)
def techs() -> dict[str, Tech]:
    out: dict[str, Tech] = defaultdict(Tech)
    names = set()
    for path in merged("common/technologies"):
        for root in get_nodes(parse_file(path), "technologies"):
            for node in children_of(root):
                if not isinstance(node.value, list):
                    continue
                names.add(node.key)
                parts, tech = children_of(node), out[node.key]
                tech.year = int(first_scalar(parts, "start_year") or 0)
                tech.leads = {first_scalar(children_of(p), "leads_to_tech") for p in get_nodes(parts, "path")}
                tech.needs = {n.key for d in get_nodes(parts, "dependencies") for n in children_of(d)}
                tech.excludes = {n.key or n.value for x in parts if (x.key or "").upper() == "XOR" for n in children_of(x)}
    for name in names:
        for lead in out[name].leads:
            out[lead].before.add(name)
    return {name: out[name] for name in names}


@lru_cache(maxsize=None)
def focuses() -> dict[str, list[Node]]:
    return {
        strip_quotes(first_scalar(children_of(node), "id") or ""): children_of(node)
        for path in merged("common/national_focus") for node in walk_nodes(parse_file(path))
        if node.key in ("focus", "shared_focus") and isinstance(node.value, list)
    }


@lru_cache(maxsize=None)
def localised(language: str) -> set[str]:
    keys = set()
    for path in merged(f"localisation/{language}", "*.yml"):
        keys.update(re.findall(r"^\s*([\w.]+):", path.read_text(encoding="utf-8-sig", errors="replace"), re.M))
    return keys


@lru_cache(maxsize=None)
def focus_trees() -> dict[str, list[Node]]:
    return {first_scalar(children_of(node), "id"): children_of(node) for path in merged("common/national_focus")
            for node in parse_file(path) if node.key == "focus_tree"}


@lru_cache(maxsize=None)
def shared_followers() -> dict[str, list[str]]:
    """Shared focus -> the shared focuses that have it as a prerequisite."""
    after: dict[str, list[str]] = defaultdict(list)
    for path in merged("common/national_focus"):
        for node in parse_file(path):
            if node.key != "shared_focus" or not isinstance(node.value, list):
                continue
            fields = children_of(node)
            for group in get_nodes(fields, "prerequisite"):
                for needed in scalars(children_of(group), "focus"):
                    after[needed].append(strip_quotes(first_scalar(fields, "id")))
    return after


@lru_cache(maxsize=None)
def tree_members(tree: str) -> tuple[str, ...]:
    """Focuses of a tree, with the shared ones it names and everything that hangs on them."""
    parts = focus_trees()[tree]
    found = {strip_quotes(first_scalar(children_of(focus), "id")): None for focus in get_nodes(parts, "focus")}
    queue = [name for name in scalars(parts, "shared_focus") if name in focuses()]
    while queue:
        if (name := queue.pop()) not in found:
            found[name] = None
            queue += shared_followers().get(name, [])
    return tuple(found)


@lru_cache(maxsize=None)
def scripted_effects() -> dict[str, list[Node]]:
    return {node.key: children_of(node) for path in merged("common/scripted_effects") for node in parse_file(path)
            if isinstance(node.value, list)}


def done_before(tag: str) -> list[str]:
    if tag in startup.OWN_TREES:
        return startup.OWN_TREES[tag].focuses()
    return countries.startup_focuses().get(tag) or scalars(body(tag), "unlock_national_focus")


class FirstWeeks:
    """What a country can choose within WINDOW days. A condition the files do not settle counts as possible."""

    # Not the case on the first day, and nothing in the scan makes it so.
    PEACE = {"has_war", "has_war_with", "is_subject", "is_subject_of", "has_capitulated", "has_civil_war",
             "surrender_progress", "DHGE_start_1933", "DHGE_start_1946", "DHGE_start_1950"}

    def __init__(self, tag: str, done: list[str]):
        self.tag, self.done, self.start = tag, set(done), {}
        self.flags = {flag for source in (history(tag), body(tag)) for flag in scalars(source, "set_country_flag")
                      if isinstance(flag, str)}
        self.ideas = set(ideas_in_1938(tag))
        changed = True
        while changed:
            changed = False
            for name in tree_members(TREES[tag]):
                day = None if name in self.done else self.first_day(focuses()[name])
                if day is not None and day < self.start.get(name, WINDOW + 1):
                    self.start[name] = day
                    changed = True

    def finished(self, name: str) -> int | None:
        if name in self.done:
            return 0
        return self.start[name] + int(first_scalar(focuses()[name], "cost")) if name in self.start else None

    def first_day(self, fields: list[Node]) -> int | None:
        for group in get_nodes(fields, "mutually_exclusive"):
            if self.done & set(scalars(children_of(group), "focus")):
                return None
        earliest = 0
        for group in get_nodes(fields, "prerequisite"):
            days = [day for name in scalars(children_of(group), "focus") if (day := self.finished(name)) is not None]
            if not days:
                return None
            earliest = max(earliest, min(days))
        conditions = [n for key in ("allow_branch", "available") for block in get_nodes(fields, key) for n in children_of(block)]
        return next((day for day in range(earliest, WINDOW + 1) if self.every(conditions, day) is not False), None)

    def every(self, nodes: list[Node], day: int) -> bool | None:
        results = [self.holds(node, day) for node in nodes if node.key != "tooltip"]
        return False if False in results else None if None in results else True

    def some(self, nodes: list[Node], day: int) -> bool | None:
        results = [self.holds(node, day) for node in nodes]
        return True if True in results else None if None in results else False

    def holds(self, node: Node, day: int) -> bool | None:
        key, value = node.key, strip_quotes(node.value) if isinstance(node.value, str) else node.value
        if key in ("AND", "hidden_trigger", "custom_trigger_tooltip"):
            return self.every(value, day)
        if key == "OR":
            return self.some(value, day)
        if key == "NOT":
            result = self.some(value, day)
            return None if result is None else not result
        if key in ("date", "has_start_date"):
            limit = date(*map(int, DATE_IN_LIMIT.match(value).groups()))
            now = START + timedelta(days=day) if key == "date" else START
            return now < limit if node.op == "<" else now > limit
        if key in ("always", "DHGE_start_1938"):
            return value == "yes"
        if key in self.PEACE:
            return value == "no"
        if key in ("tag", "original_tag"):
            return value == self.tag
        if key == "has_completed_focus":
            end = self.finished(value)
            return value in self.done or (None if end is not None and end <= day else False)
        if key == "has_country_flag":
            return True if value in self.flags else None
        if key == "has_idea":
            return value in self.ideas
        if key == "country_exists" and value in ("AUS", "SAR"):
            return False
        return None

    def brings(self) -> dict[str, str]:
        """Event or appointed minister -> the focus that brings it."""
        out: dict[str, str] = {}
        for name, day in self.start.items():
            for key in ("select_effect", "complete_effect", "completion_reward"):
                for block in get_nodes(focuses()[name], key):
                    for found in self.effects(children_of(block), day, own=True, depth=0):
                        out.setdefault(found, name)
        return out

    def effects(self, nodes: list[Node], day: int, own: bool, depth: int):
        for node in nodes:
            parts = children_of(node) if isinstance(node.value, list) else []
            if node.key in ("if", "else_if", "else"):
                # Conditions are only judged in the country's own scope.
                if not own or all(self.every(children_of(limit), day) is not False for limit in get_nodes(parts, "limit")):
                    yield from self.effects([p for p in parts if p.key != "limit"], day, own, depth)
            elif node.key in ("country_event", "news_event", "state_event"):
                yield strip_quotes(first_scalar(parts, "id")) if parts else strip_quotes(node.value)
            elif node.key == "activate_advisor":
                yield node.value
            elif node.key in ("promote_character", "add_country_leader_role", "create_country_leader"):
                yield f"leader {first_scalar(parts, 'character') or first_scalar(parts, 'name') if parts else node.value}"
            elif node.key in scripted_effects() and depth < 4:
                yield from self.effects(scripted_effects()[node.key], day, own, depth + 1)
            elif parts:
                same = node.key in ("hidden_effect", "random_list", "random") or (node.key or "").isdigit()
                yield from self.effects(parts, day, own and same, depth)


def asked_focuses(nodes: list[Node]) -> set[str]:
    """Focuses a condition wants finished; those under NOT do not count."""
    return {strip_quotes(n.value) for n in nodes if n.key == "has_completed_focus"}.union(
        *(asked_focuses(n.value) for n in nodes if n.key != "NOT" and isinstance(n.value, list)))


def decisions_opened_at_the_start() -> set[str]:
    """Decisions, missions and categories that a focus marked as done opens within WINDOW days."""
    blocks = []
    folder = MOD_DIR / "common/decisions"
    for path in sorted(folder.rglob("*.txt")):
        for top in parse_file(path):
            for item in [top] if path.parent != folder else children_of(top):
                for key in ("visible", "activation"):
                    for block in get_nodes(children_of(item), key):
                        if asked := asked_focuses(children_of(block)):
                            blocks.append((item.key, asked, children_of(block)))
    found = set()
    for tag in TREES:
        weeks = FirstWeeks(tag, done_before(tag))
        found |= {name for name, asked, block in blocks if asked & weeks.done
                  and any(weeks.every(block, day) is not False for day in range(WINDOW + 1))}
    return found


@lru_cache(maxsize=None)
def chinese_texts() -> dict[str, str]:
    out = {}
    for path in merged("localisation/simp_chinese", "*.yml"):
        text = path.read_text(encoding="utf-8-sig", errors="replace")
        out.update(re.findall(r'^\s*([\w.]+):\d*\s*"(.*)"', text, re.M))
    return out


def holds_in_1938(nodes: list[Node]) -> bool:
    """The start-date conditions among these triggers; anything else counts as met."""
    for node in nodes:
        if node.key == "has_start_date":
            other = date(*map(int, DATE_IN_LIMIT.match(node.value).groups()))
            if not (START < other if node.op == "<" else START > other):
                return False
        elif node.key == "OR" and not any(holds_in_1938([part]) for part in children_of(node)):
            return False
    return True


def started_in_1938(limit: Node) -> bool:
    return holds_in_1938(children_of(limit))


def executed(nodes: list[Node]) -> list[Node]:
    """Effects of a history file that run for the 1938 start, without the dated blocks."""
    out: list[Node] = []
    for node in nodes:
        if node.key == "if":
            parts = children_of(node)
            if all(started_in_1938(limit) for limit in get_nodes(parts, "limit")):
                out += executed([part for part in parts if part.key != "limit"])
        elif not DATE_IN_LIMIT.fullmatch(node.key or ""):
            out.append(node)
    return out


@lru_cache(maxsize=None)
def world() -> builder.World:
    return builder.World()


@lru_cache(maxsize=None)
def history(tag: str) -> list[Node]:
    text = builder.read_file(world().content(world().country_files[tag]))
    return executed(parse_text(strip_1938_block(builder.to_lf(text))))


@lru_cache(maxsize=None)
def bodies() -> dict[str, str]:
    return countries.country_bodies()


@lru_cache(maxsize=None)
def body(tag: str) -> list[Node]:
    return parse_text(bodies()[tag])


def listed(nodes: list[Node], key: str) -> list[str]:
    """Values of an effect that takes either one name or a block of names."""
    out = []
    for node in get_nodes(nodes, key):
        out += [n.key or n.value for n in children_of(node)] if isinstance(node.value, list) else [node.value]
    return out


def scalars(nodes: list[Node], key: str) -> list[str]:
    return [strip_quotes(node.value) for node in get_nodes(nodes, key)]


def recruited(tag: str) -> set[str]:
    return set(scalars(history(tag), "recruit_character")) | set(scalars(body(tag), "recruit_character"))


def slot(idea: str) -> str | None:
    """Slot that can only hold one idea, or None for national spirits."""
    if idea in advisors():
        return advisors()[idea][1]
    category = idea_categories()[idea][0]
    return None if category in ("country", "hidden_ideas") else category


def ideas_in_1938(tag: str) -> list[str]:
    active: list[str] = []
    for node in [*history(tag), *body(tag)]:
        if node.key == "remove_ideas":
            gone = set(listed([node], "remove_ideas"))
            active = [idea for idea in active if idea not in gone]
        elif node.key in ("add_ideas", "add_timed_idea"):
            new = listed([node], "add_ideas") if node.key == "add_ideas" else [first_scalar(children_of(node), "idea")]
            for idea in new:
                taken = slot(idea)
                active = [old for old in active if old != idea and (taken is None or slot(old) != taken)] + [idea]
    return active


def factors(node: Node) -> dict[str, float]:
    keys = ("stability_factor", "war_support_factor", "party_popularity_stability_factor")
    # Traits hold modifiers directly, ideas in a modifier block.
    parts = [*children_of(node), *(n for block in get_nodes(children_of(node), "modifier") for n in children_of(block))]
    return {part.key: float(part.value) for part in parts if part.key in keys}


def opinion(tag: str) -> tuple[float, float]:
    """Stability and war support on the first day, as far as files show it."""
    nodes = body(tag)
    held = ideas_in_1938(tag)
    held += [f"{law}_level_3" for law in SPENDING_LAWS if not any(idea.startswith(law) for idea in held)]
    sources = [traits()[t] for idea in held if idea in advisors() for t in advisors()[idea][2]]
    sources += [idea_categories()[idea][1] for idea in held if idea not in advisors()]
    leader = first_scalar(children_of(get_nodes(nodes, "promote_character")[0]), "character") if tag == "GER" else None
    if leader:
        roles = [children_of(role) for role in get_nodes(characters()[leader], "country_leader")]
    else:
        roles = [children_of(role) for add in get_nodes(nodes, "add_country_leader_role")
                 for role in get_nodes(children_of(add), "country_leader")]
    sources += [traits()[t.key] for role in roles for block in get_nodes(role, "traits") for t in children_of(block)]
    total: dict[str, float] = defaultdict(float)
    for source in sources:
        for key, value in factors(source).items():
            total[key] += value
    if tag == "GER":
        total["party_popularity_stability_factor"] += factors(
            idea_categories()["idea_faction_effects_29_low_high"][1])["party_popularity_stability_factor"]
    politics = children_of(get_nodes(nodes, "set_politics")[0])
    shares = {n.key: float(n.value) for n in children_of(get_nodes([*history(tag), *nodes], "set_popularities")[-1])}
    popularity = shares[first_scalar(politics, "ruling_party")] / 100
    values = {n.key: float(n.value) for source in (history(tag), nodes) for block in get_nodes(source, "set_variable")
              for n in children_of(block) if re.fullmatch(r"-?[\d.]+", n.value or "")}
    jobless = values["current_unemployment"] * (1 + values["unemployment_value_modifier"]) / 2
    stability = (float(scalars(nodes, "set_stability")[0]) + total["stability_factor"] - jobless + STARTUP_STABILITY.get(tag, 0)
                 + popularity * (POPULARITY_SHARE + total["party_popularity_stability_factor"]))
    support = float(scalars(nodes, "set_war_support")[0]) + total["war_support_factor"] + STARTUP_WAR_SUPPORT[tag]
    return stability, support


@skip_unless_assets(standalone=True)
class BodiesTest(unittest.TestCase):
    def test_builder_accepts_every_body(self):
        problems = [p for tag, text in bodies().items() for p in builder.body_problems(world(), tag, text)]
        self.assertEqual(problems, [])

    def test_no_body_starts_events_wars_or_factions(self):
        for tag, text in bodies().items():
            found = {node.key for node in walk_nodes(parse_text(text))} & FIRES_EVENTS
            self.assertLessEqual(found, WARS_IN_HISTORY.get(tag, set()), tag)

    def test_popularities_add_up(self):
        for tag in bodies():
            for block in get_nodes(body(tag), "set_popularities"):
                self.assertEqual(sum(float(n.value) for n in children_of(block)), 100, tag)

    def test_no_election_is_overdue(self):
        """In every country, also in those whose politics only the history of 1933 sets."""
        seen = 0
        for tag in world().country_files:
            own = body(tag) if tag in bodies() else []
            if not (politics := get_nodes([*history(tag), *own], "set_politics")):
                continue
            parts = children_of(politics[-1])
            if first_scalar(parts, "elections_allowed") != "yes":
                continue
            if not (last := strip_quotes(first_scalar(parts, "last_election") or "")):
                continue
            seen += 1
            year, month, _ = map(int, last.split("."))
            months = year * 12 + month - 1 + int(first_scalar(parts, "election_frequency"))
            with self.subTest(tag):
                self.assertGreater(months, 1938 * 12 + 8)
        self.assertGreater(seen, 25)

    def test_new_elections_keep_the_government(self):
        for tag in "SPA COL COS DOM HON MEX PAN URG".split():
            old, new = (children_of(get_nodes(source, "set_politics")[-1]) for source in (history(tag), body(tag)))
            self.assertEqual(first_scalar(old, "ruling_party"), first_scalar(new, "ruling_party"), tag)


@skip_unless_assets(standalone=True)
class PeopleTest(unittest.TestCase):
    def test_ministers_exist_and_serve_this_country(self):
        for tag in bodies():
            for idea in listed(body(tag), "add_ideas"):
                if idea in advisors():
                    self.assertIn(advisors()[idea][0], recruited(tag), f"{tag} {idea}")
                else:
                    self.assertIn(idea, idea_categories(), tag)

    def test_removed_ideas_are_there(self):
        for tag in bodies():
            before = listed(history(tag), "add_ideas")
            for idea in listed(body(tag), "remove_ideas"):
                self.assertIn(idea, before, tag)

    def test_one_minister_per_post(self):
        for tag in bodies():
            new = [advisors()[i][1] for i in listed(body(tag), "add_ideas") if i in advisors()]
            self.assertEqual(len(new), len(set(new)), tag)
            old = {advisors()[i][1]: i for i in listed(history(tag), "add_ideas") if i in advisors()}
            removed = listed(body(tag), "remove_ideas")
            for post in new:
                if post in old:
                    self.assertIn(old[post], removed, f"{tag}: {post} is replaced without a dismissal")

    def test_ministers_leave_before_others_arrive(self):
        for tag in bodies():
            keys = [node.key for node in body(tag) if node.key in ("remove_ideas", "add_ideas")]
            self.assertEqual(keys, sorted(keys, reverse=True), tag)

    def test_leaders_exist(self):
        for tag in bodies():
            for node in get_nodes(body(tag), "add_country_leader_role"):
                parts = children_of(node)
                name = first_scalar(parts, "character")
                self.assertIn(name, recruited(tag))
                role = children_of(get_nodes(parts, "country_leader")[0])
                ideology = first_scalar(role, "ideology")
                own = {first_scalar(children_of(r), "ideology") for r in get_nodes(characters()[name], "country_leader")}
                self.assertNotIn(ideology, own, f"{name} already has this role: promote")
                for trait in children_of(get_nodes(role, "traits")[0]):
                    self.assertIn(trait.key, traits(), name)
                if desc := first_scalar(role, "desc"):
                    self.assertIn(desc, localised("simp_chinese"))
            for node in get_nodes(body(tag), "promote_character"):
                parts = children_of(node)
                name, ideology = first_scalar(parts, "character"), first_scalar(parts, "ideology")
                self.assertIn(name, recruited(tag))
                own = {first_scalar(children_of(r), "ideology") for r in get_nodes(characters()[name], "country_leader")}
                self.assertIn(ideology, own, name)

    def test_new_leaders_have_a_portrait(self):
        sprites = set()
        for path in merged("interface", "*.gfx"):
            sprites.update(re.findall(r'"(GFX_\w+)"', path.read_text(encoding="utf-8-sig", errors="replace")))
        for tag in bodies():
            for node in get_nodes(body(tag), "create_country_leader"):
                self.assertIn(first_scalar(children_of(node), "picture"), sprites, tag)
                self.assertIn(first_scalar(children_of(node), "name"), localised("simp_chinese"), tag)
            for key in ("add_country_leader_role", "promote_character"):
                for node in get_nodes(body(tag), key):
                    name = first_scalar(children_of(node), "character")
                    new = [n for n in get_nodes(body(tag), "set_portraits") if first_scalar(children_of(n), "character") == name]
                    sources = new or get_nodes(characters()[name], "portraits")
                    pictures = [first_scalar(children_of(c), "large") for p in sources
                                for c in get_nodes(children_of(p), "civilian")]
                    self.assertTrue(pictures and pictures[0] in sprites, f"{name}: {pictures}")

    def test_retired_characters_hold_no_office(self):
        for tag in bodies():
            leaders = {first_scalar(children_of(n), "character") for n in body(tag)
                       if n.key in ("promote_character", "add_country_leader_role")}
            held = {advisors()[i][0] for i in ideas_in_1938(tag) if i in advisors()}
            for name in scalars(body(tag), "retire_character"):
                self.assertIn(name, recruited(tag))
                self.assertNotIn(name, leaders | held, tag)

    def test_leader_is_not_also_a_minister(self):
        for tag in bodies():
            leaders = {first_scalar(children_of(n), "character") for n in body(tag)
                       if n.key in ("promote_character", "add_country_leader_role")}
            held = {advisors()[i][0] for i in ideas_in_1938(tag) if i in advisors()}
            self.assertFalse(leaders & held, tag)

    def test_party_names_exist(self):
        for tag in bodies():
            for node in get_nodes(body(tag), "set_party_name"):
                for key in ("name", "long_name"):
                    for language in ("simp_chinese", "english"):
                        self.assertIn(first_scalar(children_of(node), key), localised(language), tag)

    def test_no_relic_of_1933_stays(self):
        relics = {
            "GER": ("GER_The_Weimar_Era", "GER_Treaty_of_Versailles", "GER_A_State_Within_a_State",
                    "GER_Destroyed_German_Spirit", "GER_Kurt_von_Schleicher_Deputy", "GER_Paul_Von_Hindenburg_Deputy"),
            "POL": ("POL_May_Coup", "POL_Jozef_Pilsudski_CoArmy"),
            "ENG": ("ENG_Anglo_Irish_Trade_War_1", "ENG_World_War_One_Reparations", "ENG_George_V_Deputy"),
            "IRE": ("IRE_Anglo_Irish_Trade_War_1", "IRE_Domhnall_Ua_Buachalla_Deputy"),
            "MEX": ("MEX_Callistas", "MEX_Plutarco_Elias_Calles_Deputy"),
            "CAN": ("CAN_Vere_Ponsonby_Deputy",),
            "AST": ("AST_Isaac_Isaacs_Deputy",),
            "NZL": ("NZL_Charles_Bathurst_Deputy",),
            "SAF": ("SAF_GHH_Villiers_Deputy",),
            "RHD": ("RHD_Cecil_Hunter_Rodwell_Deputy",),
            "YUG": ("YUG_Aleksandar_I_Deputy",),
            "HUN": ("HUN_Gyula_Gombos_Deputy",),
            "FRA": ("FRA_Multitude_of_Aircraft_Manufacturers",),
            "ITA": ("ITA_Guido_Jung_AM",),
            "USA": ("USA_the_Noble_Experiment", "USA_The_Lochner_Era", "USA_The_Great_Depression"),
        }
        for tag, ideas in relics.items():
            self.assertFalse(set(ideas) & set(ideas_in_1938(tag)), tag)

    def test_ireland_is_sovereign(self):
        self.assertEqual(first_scalar(body("ENG"), "end_puppet"), "IRE")
        self.assertIn("IRE_Douglas_Hyde_Deputy", ideas_in_1938("IRE"))

    def test_cabinets_of_1938(self):
        cabinets = {
            "USA": """USA_John_Nance_Garner_Deputy USA_Cordell_Hull_FM USA_Henry_Morgenthau_AM USA_Harold_Ickes_MoS
                USA_Malin_Craig_CoArmy USA_William_D_Leahy_CoNavy USA_Henry_H_Arnold_CoAir""",
            "ENG": """ENG_George_VI_Deputy ENG_Lord_Halifax_FM ENG_John_Simon_AM ENG_Samuel_Hoare_MoS
                ENG_Lord_John_Gort_CoStaff ENG_Cyril_Newall_CoAir""",
            "CZE": "CZE_Jan_Syrovy_Deputy DHGE_CZE_Krofta_FM DHGE_CZE_Krejci_CoStaff",
        }
        for tag, wanted in cabinets.items():
            self.assertEqual({i for i in ideas_in_1938(tag) if i in advisors()}, set(wanted.split()), tag)
        self.assertIn("ITA_Paolo_Thaon_di_Revel_AM", ideas_in_1938("ITA"))

    def test_czech_generals_command_and_hold_no_office(self):
        for name in ("DHGE_CZE_Alois_Elias", "DHGE_CZE_Sergej_Ingr"):
            self.assertIn(name, recruited("CZE"))
            self.assertTrue(get_nodes(characters()[name], "corps_commander"), name)
            self.assertNotIn(name, {advisors()[i][0] for i in ideas_in_1938("CZE") if i in advisors()})

    def test_bookmark_shows_spirits_the_country_has(self):
        card = [n for n in walk_nodes(parse_file(MOD_DIR / "common/bookmarks/DHGE_1938.txt")) if n.key in world().country_files]
        self.assertGreater(len(card), 10)
        for node in card:
            tag = node.key
            active = set(ideas_in_1938(tag)) if tag in bodies() else set(listed(history(tag), "add_ideas"))
            self.assertLessEqual(set(listed(children_of(node), "ideas")), active, tag)


@skip_unless_assets(standalone=True)
class DeepCountriesTest(unittest.TestCase):
    def test_stability_and_war_support(self):
        for tag, (stability, support) in TARGETS.items():
            real = opinion(tag)
            self.assertAlmostEqual(real[0], stability, delta=0.01, msg=f"{tag} stability")
            self.assertAlmostEqual(real[1], support, delta=0.01, msg=f"{tag} war support")

    def test_laws(self):
        laws = {
            "GER": ("totalitarian_system", "interventionism", "mixed_economy", "law_partial_mobilisation", "two_year_service"),
            "CZE": ("law_war_economy", "law_service_by_requirement", "mixed_economy", "limited_civil_liberties"),
            "POL": ("law_early_mobilisation", "two_year_service", "limited_civil_liberties"),
        }
        for tag, expected in laws.items():
            self.assertLessEqual(set(expected), set(ideas_in_1938(tag)), tag)

    def test_technology_can_be_reached(self):
        wanted = {"GER": 215, "CZE": 145, "POL": 155}
        for tag, least in wanted.items():
            old = {n.key for block in get_nodes(history(tag), "set_technology") for n in children_of(block)}
            new = [n.key for block in get_nodes(body(tag), "set_technology") for n in children_of(block)]
            self.assertEqual(len(new), len(set(new)), tag)
            self.assertFalse(old & set(new), tag)
            known = old | set(new)
            if tag == "GER":
                self.assertIn("Bicycle_Infantry", known)
            self.assertGreaterEqual(len(known), least, tag)
            for name in new:
                tech = techs()[name]
                self.assertLess(tech.year, 1939, name)
                self.assertTrue(not tech.before or tech.before & known, f"{tag} {name}: no tech leads to it")
                self.assertLessEqual(tech.needs, known, f"{tag} {name}")
                self.assertFalse(tech.excludes & known, f"{tag} {name}")

    def test_focuses_could_have_been_done(self):
        alone = set()
        for tag, tree in TREES.items():
            done = done_before(tag)
            self.assertEqual(len(done), len(set(done)), tag)
            if tag not in ("GER", "CZE"):
                self.assertFalse(scalars(body(tag), "unlock_national_focus"), f"{tag}: the startup split wipes them")
                self.assertLessEqual(set(done), set(tree_members(tree)), tag)
            for name in done:
                fields = focuses()[name]
                if any(not set(scalars(children_of(group), "focus")) & set(done) for group in get_nodes(fields, "prerequisite")):
                    alone.add(name)
                for group in get_nodes(fields, "mutually_exclusive"):
                    self.assertFalse(set(scalars(children_of(group), "focus")) & set(done), f"{name}: excluded")
        self.assertEqual(alone, countries.MARKED_WITHOUT_PREREQUISITE | set(startup.EARLY))
        self.assertIn("GER_Enabling_Act", scalars(body("GER"), "unlock_national_focus"))

    def test_every_reloaded_tree_is_marked(self):
        split = (MOD_DIR / "common/on_actions/DHGE_v3_startup_split_on_actions.txt").read_text(encoding="utf-8")
        for tag in countries.startup_focuses():
            self.assertIn(f"tree = {TREES[tag]} keep_completed = no", split)

    def test_german_road_of_the_four_year_plan(self):
        """Göring's road is taken, so Schacht's is closed by exclusion."""
        done = set(done_before("GER"))
        self.assertLessEqual({"DHGE_hist_aeg_electrification", "DHGE_hist_goring_four_year_command"}, done)
        self.assertNotIn("DHGE_hist_schacht_mefo_orthodoxy", done)
        excluded = {name for group in get_nodes(focuses()["DHGE_hist_schacht_mefo_orthodoxy"], "mutually_exclusive")
                    for name in scalars(children_of(group), "focus")}
        self.assertIn("DHGE_hist_goring_four_year_command", excluded)

    def test_first_weeks_bring_nothing_from_before_the_start(self):
        for tag, reviewed in REVIEWED.items():
            brings = FirstWeeks(tag, done_before(tag)).brings()
            unread = {found: name for found, name in brings.items() if found not in reviewed.split()}
            self.assertEqual(unread, {}, f"{tag}: read these and mark the focus as done, or add them to REVIEWED")
            self.assertEqual(set(reviewed.split()) - set(brings), set(), f"{tag}: no longer reachable")
            for found in set(brings) - YEAR_IS_A_SLIP:
                text = " ".join(chinese_texts().get(found + end, "") for end in (".t", ".d", ".desc"))
                self.assertIsNone(re.search(r"(?<!\d)193[0-7](?!\d)", text), f"{tag} {found}: names an earlier year")

    def test_first_weeks_offer_no_unread_old_focus(self):
        for tag, reviewed in OLD_BACKGROUND.items():
            found = set()
            for name in FirstWeeks(tag, done_before(tag)).start:
                text = f"{chinese_texts().get(name, '')} {chinese_texts().get(name + '_desc', '')}"
                years = [int(year) for year in re.findall(r"(?<!\d)19[1-4]\d(?!\d)", text)]
                if years and 1933 <= max(years) <= 1937:
                    found.add(name)
            self.assertEqual(found, set(reviewed.split()), tag)

    def test_first_weeks_would_bring_old_events_without_the_marks(self):
        """The scan above sees something: every tree has old events when nothing is marked."""
        old = {
            "GER": ("DHGE_hist_aeg_electrification", None), "CZE": ("DHGE_CZE_sokol_civic_defense", "DHGE_cze.26"),
            "ENG": ("DHGE_ENG_imperial_defence_committee_audit", "DHGE_eng_v12.32"),
        }
        for tag in TREES:
            focus, event = old.get(tag, (None, None))
            done = [name for name in done_before(tag) if focus is None or name != focus] if focus else []
            weeks = FirstWeeks(tag, done)
            if focus:
                self.assertIn(focus, weeks.start)
            if focus is None or event:
                self.assertTrue(set(weeks.brings()) - set(REVIEWED[tag].split()), tag)

    def test_flags_and_spirits_later_focuses_ask_for(self):
        """Rewards of marked focuses are not paid; these have to stand in the history instead."""
        wanted = {
            "ENG": ("DHGE_ENG_act2_active DHGE_ENG_path_historical", "DHGE_ENG_chamberlain_rearm_balance"),
            "FRA": ("DHGE_FRA_act2_active DHGE_FRA_path_historical DHGE_bf_FRA_The_End_of_the_Ruling_Party",
                    "DHGE_FRA_matignon_v12_idea"),
            "ITA": ("DHGE_ITA_act2_active DHGE_ITA_novaroma_active", "DHGE_ITA_mediterranean_fuel_crisis"),
            "SOV": ("DHGE_sov_path_stalin DHGE_SOV_hardline_chosen DHGE_sov_red_army_purged",
                    "DHGE_sov_nkvd_yezhov_terror DHGE_sov_litvinov_collective_security DHGE_sov_voroshilov_cavalry_guard"),
            "USA": ("DHGE_USA_act2_active DHGE_USA_newdeal_active DHGE_USA_neutrality_tier2",
                    "DHGE_USA_v13_neutrality_tier2_cash_carry"),
        }
        for tag, (flags, spirits) in wanted.items():
            self.assertLessEqual(set(flags.split()), set(scalars(body(tag), "set_country_flag")), tag)
            self.assertLessEqual(set(spirits.split()), set(ideas_in_1938(tag)), tag)

    def test_marked_focuses_start_no_old_story(self):
        """Events and missions that wait for a marked focus instead of being called by it."""
        self.assertIn("DHGE_se_87_fired", scalars(body("USA"), "set_global_flag"))
        cohesion = [n.value for block in get_nodes(body("ITA"), "set_variable") for n in children_of(block)
                    if n.key == "ITA_Stresa_Front_Cohesion"]
        self.assertEqual(cohesion, ["1"])
        missions = {
            "SOV": ("SOV_decisions.txt", "SOV_Start_of_Constitutional_Elections"),
            "USA": ("USA_decisions.txt", "USA_Bad_Neighbour"),
        }
        for tag, (file, name) in missions.items():
            mission = next(n for n in walk_nodes(parse_file(MOD_DIR / "common/decisions" / file)) if n.key == name)
            needed = scalars(children_of(get_nodes(children_of(mission), "available")[0]), "has_country_flag")
            self.assertEqual(len(needed), 3)
            self.assertLessEqual(set(needed), set(scalars(body(tag), "set_country_flag")), name)

    def test_dynamic_modifiers_and_their_variables(self):
        known = {node.key: node for path in merged("common/dynamic_modifiers") for node in parse_file(path)}
        for tag in DEEP:
            values = {n.key for source in (history(tag), body(tag)) for block in get_nodes(source, "set_variable")
                      for n in children_of(block)}
            for add in get_nodes(body(tag), "add_dynamic_modifier"):
                name = first_scalar(children_of(add), "modifier")
                used = {n.value for n in children_of(known[name]) if re.fullmatch(r"(DHGE_cze|GER_Reichswerke)_\w+", str(n.value))}
                self.assertLessEqual(used, values, name)

    def test_german_factions_share_all_influence(self):
        self.assertEqual(sum(influence for influence, _ in countries.GER_FACTIONS.values()), 100)

    def test_no_old_decision_opens_with_a_marked_focus(self):
        self.assertEqual(REVIEWED_DECISIONS, decisions_opened_at_the_start())

    def test_the_start_card_names_no_finished_focus(self):
        for block in walk_nodes(parse_file(MOD_DIR / "common/bookmarks/DHGE_1938.txt")):
            if block.key in TREES:
                shown = {n.key for n in walk_nodes(get_nodes(children_of(block), "focuses")) if n.key != "focuses"}
                self.assertTrue(shown, block.key)
                self.assertFalse(shown & set(done_before(block.key)), block.key)

    def test_french_staff_reform_ends_the_spirit_of_1938(self):
        self.assertIn("FRA_La_Der_des_Ders_2", ideas_in_1938("FRA"))
        reward = get_nodes(focuses()["DHGE_FRA_gq_command_streamlining"], "completion_reward")
        self.assertIn("FRA_La_Der_des_Ders_2", [n.value for n in walk_nodes(reward) if n.key == "remove_ideas"])


@skip_unless_assets(standalone=True)
class DiplomacyTest(unittest.TestCase):
    def relations(self, tag):
        return {(first_scalar(p, "country"), first_scalar(p, "relation"), first_scalar(p, "active"))
                for p in map(children_of, get_nodes(body(tag), "diplomatic_relation"))}

    def test_pacts_and_guarantees(self):
        self.assertIn(("POL", "non_aggression_pact", "yes"), self.relations("GER"))
        self.assertIn(("DNZ", "docking_rights", "yes"), self.relations("POL"))
        self.assertIn(("AUS", "guarantee", "no"), self.relations("ITA"))
        self.assertIn(("SAR", "guarantee", "no"), self.relations("FRA"))
        for tag, friends in {"FRA": {"CZE", "POL"}, "CZE": {"ROM", "YUG"}, "ROM": {"CZE", "YUG"}, "YUG": {"CZE", "ROM"}}.items():
            self.assertLessEqual(friends, set(scalars(history(tag), "give_guarantee")), tag)

    def test_no_entente_on_the_first_day(self):
        everything = parse_text(builder.read_file(world().content(world().country_files["ENG"])))
        self.assertTrue(get_nodes(walk_nodes(everything), "create_faction_from_template"))
        for key in ("create_faction_from_template", "add_to_faction"):
            self.assertFalse(get_nodes(walk_nodes(history("ENG")), key), key)

    def test_subjects_written_only_for_1933_are_repeated(self):
        for tag in world().country_files:
            text = builder.read_file(world().content(world().country_files[tag]))
            nodes = parse_text(strip_1938_block(builder.to_lf(text)))
            only_1933 = [n for n in nodes if n.key == "if" and get_nodes(children_of(n), "set_autonomy")
                         and not all(started_in_1938(limit) for limit in get_nodes(children_of(n), "limit"))]
            lost = {tuple(sorted((n.key, n.value) for n in children_of(a)))
                    for block in only_1933 for a in get_nodes(children_of(block), "set_autonomy")}
            own = body(tag) if tag in bodies() else []
            kept = {tuple(sorted((n.key, n.value) for n in children_of(a))) for a in get_nodes(own, "set_autonomy")}
            # Subjects without a state of their own in 1938 are gone, and the war in China brought new ones.
            alive = set(world().owners.values())
            lost = {one for one in lost if dict(one)["target"] in alive}
            subjects = {dict(one)["target"] for one in kept}
            self.assertEqual(lost, {one for one in kept if dict(one)["target"] in {dict(old)["target"] for old in lost}}, tag)
            self.assertLessEqual(subjects, alive, tag)


if __name__ == "__main__":
    unittest.main()
