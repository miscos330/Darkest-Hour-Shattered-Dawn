"""P4 Batch 1: zero-content-loss performance optimizations verification gate."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools.pdx_parser import (
    check_brace_balance,
    children_of,
    first_scalar,
    get_nodes,
    parse_file,
    parse_text,
    walk_nodes,
)

MOD = REPO / "mod"
COMMON = MOD / "common"
DECISIONS = COMMON / "decisions"
AI_STRATEGY = COMMON / "ai_strategy"
ON_ACTIONS = COMMON / "on_actions"
IDEAS = COMMON / "ideas"
SCRIPTED_EFFECTS = COMMON / "scripted_effects"
MANIFEST = REPO / "work/v650p4_perf/backup_sha256.json"


def one(node, key):
    matches = get_nodes(children_of(node), key)
    if len(matches) != 1:
        raise AssertionError(f"Expected 1 '{key}' under '{node.key}', found {len(matches)}")
    return matches[0]


def decision_map(filename: str) -> dict:
    out = {}
    for cat in parse_file(DECISIONS / filename):
        if not isinstance(cat.value, list):
            continue
        for dec in children_of(cat):
            if isinstance(dec.value, list):
                out[dec.key] = dec
    return out


def strategy_map(filename: str) -> dict:
    return {n.key: n for n in parse_file(AI_STRATEGY / filename) if isinstance(n.value, list)}


class P4PerfGateTests(unittest.TestCase):
    def test_01_backup_manifest_encoding_and_syntax(self):
        self.assertTrue(MANIFEST.is_file(), f"Missing backup manifest: {MANIFEST}")
        data = json.loads(MANIFEST.read_text(encoding="utf-8"))
        files = data.get("files", [])
        self.assertEqual(len(files), 31)
        for rec in files:
            rel = rec["path"]
            p = MOD / rel.removeprefix("mod/") if rel.startswith("mod/") else REPO / rel
            b = REPO / rec["backup_path"]
            with self.subTest(path=rel):
                self.assertTrue(p.is_file())
                self.assertTrue(b.is_file())
                raw = p.read_bytes()
                self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"Unexpected UTF-8 BOM in {rel}")
                text = raw.decode("utf-8")
                ok, errs = check_brace_balance(text)
                self.assertTrue(ok, f"Brace error in {rel}: {errs}")
                nodes = parse_text(text)
                self.assertTrue(nodes, f"Empty parse result for {rel}")

    def test_02_batch1_un_war_exhaustion_targets(self):
        decs = decision_map("_UN_decisions.txt")
        for name, leader_key, leader_val in (
            ("UN_War_Exhaustion_Target_State", "Is_United_Nations_Leader", "yes"),
            ("SOV_War_Exhaustion_Target_State", "original_tag", "SOV"),
        ):
            with self.subTest(decision=name):
                dec = decs[name]
                ch = children_of(dec)
                self.assertEqual(first_scalar(ch, "target_array"), "global.ww3_target_states")
                gate = one(dec, "target_root_trigger")
                self.assertEqual(first_scalar(children_of(gate), "has_global_flag"), "World_War_3_Started")
                self.assertEqual(first_scalar(children_of(one(gate, "NOT")), "has_global_flag"), "World_War_3_Over")
                self.assertEqual(first_scalar(children_of(gate), leader_key), leader_val)

    def test_03_batch1_agent_recruitment_decisions(self):
        decs = decision_map("_Agent_recruitment_decisions.txt")
        continents = (
            "europe", "north_america", "south_america", "africa",
            "middle_east", "asia", "australia", "india",
        )
        for cont in continents:
            unlock = decs[f"recruit_in_{cont}"]
            vis_ch = children_of(one(unlock, "visible"))
            self.assertEqual((vis_ch[0].key, vis_ch[0].value), ("is_ai", "no"))

            state_dec = decs[f"recruit_in_{cont}_state"]
            gate_ch = children_of(one(state_dec, "target_root_trigger"))
            self.assertEqual((gate_ch[0].key, gate_ch[0].value), ("is_ai", "no"))
            self.assertEqual((gate_ch[1].key, gate_ch[1].value), ("has_done_agency_upgrade", "upgrade_training_centers"))

    def test_04_batch1_colonial_targeted_decisions(self):
        decs = decision_map("DHGE_v220_colonial_decisions.txt")
        targets = (
            "DHGE_col_invest_colony",
            "DHGE_col_raise_colonial_levy",
            "DHGE_col_pacify_unrest",
            "DHGE_col_jap_assign_civil_admin",
            "DHGE_col_jap_assign_zaibatsu_zone",
            "DHGE_col_jap_assign_military_admin",
            "DHGE_col_jap_assign_naval_base",
        )
        for name in targets:
            with self.subTest(decision=name):
                dec = decs[name]
                self.assertEqual(first_scalar(children_of(dec), "target_array"), "subjects")
                gate = one(dec, "target_root_trigger")
                num_sub = one(gate, "num_subjects")
                self.assertEqual((num_sub.op, num_sub.value), (">", "0"))

    def test_05_batch1_v20_targeted_decisions(self):
        decs = decision_map("DHGE_v20_targeted_decisions.txt")
        for name in ("DHGE_tgt_arms_shipment", "DHGE_tgt_industrial_mission", "DHGE_tgt_military_advisors"):
            with self.subTest(decision=name):
                gate = one(decs[name], "target_root_trigger")
                ors = get_nodes(children_of(gate), "OR")
                self.assertTrue(
                    any(first_scalar(children_of(o), "is_in_faction") == "yes" for o in ors),
                    f"Missing faction/subject gate in {name}",
                )
        for name in ("DHGE_tgt_resource_accord", "DHGE_tgt_border_pressure", "DHGE_tgt_intel_network"):
            with self.subTest(decision=name):
                self.assertEqual(first_scalar(children_of(decs[name]), "target_array"), "neighbors")

    def test_06_batch1_pow_exchange_generic_chi_and_ally_directives(self):
        pow_dec = decision_map("DHGE_v510_warfare3_decisions.txt")["DHGE_v510_propose_general_exchange"]
        self.assertEqual(first_scalar(children_of(pow_dec), "target_array"), "enemies")
        pow_gate = one(pow_dec, "target_root_trigger")
        self.assertEqual(first_scalar(children_of(pow_gate), "is_ai"), "no")
        self.assertEqual(first_scalar(children_of(pow_gate), "has_war"), "yes")

        warmonger = decision_map("GENERIC_decisions.txt")["war_propaganda_against_warmonger"]
        wm_gate = one(warmonger, "target_root_trigger")
        ws = one(wm_gate, "has_war_support")
        self.assertEqual((ws.op, ws.value), ("<", "0.8"))

        chi = decision_map("CHI_decisions.txt")
        controlled_names = (
            "CHI_Nationalize_Key_Industry",
            "CHI_Militarize_Private_Business",
            "CHI_Expand_State_Business",
            "CHI_Reconstruct_Infrastructure",
            "CHI_Reconstruct_Industry",
            "CHI_Reconstruct_Mil_Industry",
            "CHI_Reconstruct_Literacy",
            "CHI_Prepare_Partisans",
            "CHI_Efforts_of_the_Four",
        )
        for name in controlled_names:
            with self.subTest(decision=name):
                ch = children_of(chi[name])
                self.assertEqual(first_scalar(ch, "state_target"), "yes")
                self.assertEqual(first_scalar(ch, "target_array"), "controlled_states")

        ally = decision_map("DHGE_ally_directives_decisions.txt")
        for name in (
            "DHGE_ally_dir_cmd_defensive",
            "DHGE_ally_dir_cmd_offensive",
            "DHGE_ally_dir_cmd_air",
            "DHGE_ally_dir_cmd_naval",
            "DHGE_ally_dir_cmd_industry",
            "DHGE_ally_dir_cmd_clear",
        ):
            with self.subTest(decision=name):
                gate = one(ally[name], "target_root_trigger")
                or_node = one(gate, "OR")
                self.assertEqual(first_scalar(children_of(or_node), "is_in_faction"), "yes")
                self.assertEqual(one(or_node, "num_subjects").value, "0")
        naval_from = one(one(ally["DHGE_ally_dir_cmd_naval"], "target_trigger"), "FROM")
        self.assertLess(one(naval_from, "OR").line, one(naval_from, "any_owned_state").line)
        self.assertEqual(first_scalar(children_of(ally["DHGE_v230_starter_ships_subject_dec"]), "target_array"), "subjects")

    def test_07_batch2_production_ground_is_major_guard(self):
        strats = strategy_map("_DH_Production_Ground.txt")
        checked = 0
        for name, node in strats.items():
            en_list = get_nodes(children_of(node), "enable")
            if not en_list:
                continue
            en = en_list[0]
            if any("production_weight_" in (n.value or "") for n in walk_nodes([en]) if isinstance(n.value, str)):
                ch = children_of(en)
                self.assertEqual((ch[0].key, ch[0].value), ("is_major", "yes"), f"Missing is_major in {name}")
                checked += 1
        self.assertEqual(checked, 62)

    def test_08_batch2_fifteen_strategies_have_allowed(self):
        expected = {
            "ENG.txt": ["ENG_Good_Relations", "ENG_Bad_Relations"],
            "JAP.txt": ["JAP_Good_Relations", "JAP_Bad_Relations"],
            "_Xinjiang_Wars.txt": ["SOV_Support_XIJ"],
            "_DH_Production_Air.txt": ["JAP_Factory_Balance_3", "JAP_Factory_Balance_4", "JAP_Factory_Balance_5"],
            "_Chaco_War.txt": ["PAR_Support", "BOL_Support"],
            "SPA.txt": ["SPN_No_Italian_Alliance", "SPN_Division_Azul"],
            "USA.txt": ["USA_Bad_Relations", "USA_Good_Relations"],
            "_WW3.txt": ["SOV_WW3_Preparation"],
        }
        total = 0
        for filename, names in expected.items():
            strats = strategy_map(filename)
            for name in names:
                with self.subTest(file=filename, strategy=name):
                    allowed = one(strats[name], "allowed")
                    self.assertTrue(
                        any(n.key == "original_tag" for n in walk_nodes([allowed])),
                        f"allowed in {filename}:{name} missing original_tag",
                    )
                    total += 1
        self.assertEqual(total, 15)

    def test_09_batch2_default_and_allies_short_circuits(self):
        garr = strategy_map("_DH_Default.txt")["DEFAULT_Garrisons_High_Prio"]
        gch = children_of(one(garr, "enable"))
        self.assertEqual([c.key for c in gch], ["has_war", "num_divisions", "NOT"])

        allies = strategy_map("_FACTION_Allies.txt")
        alps_en = children_of(one(allies["ALLIES_Dont_Go_Into_The_Alps"], "enable"))
        self.assertEqual(alps_en[0].key, "GER")
        self.assertEqual(first_scalar(children_of(alps_en[0]), "has_war_with"), "ENG")
        self.assertEqual(alps_en[1].key, "OR")
        self.assertEqual(alps_en[2].key, "GER")
        self.assertTrue(get_nodes(children_of(alps_en[2]), "any_owned_state"))

        dday_en = one(allies["ALLIES_DDay_Rush"], "enable")
        self.assertFalse(get_nodes(list(walk_nodes([dday_en])), "any_state"))
        dch = children_of(dday_en)
        keys = [c.key for c in dch]
        self.assertLess(keys.index("if"), keys.index("OR", keys.index("OR") + 1))

    def test_10_batch3_mtth_on_actions_split(self):
        base_oa = parse_file(ON_ACTIONS / "DHGE_v450_base_mtth_on_actions.txt")[0]
        base_hooks = {n.key for n in children_of(base_oa)}
        self.assertTrue({"on_monthly", "on_weekly", "on_weekly_JAP", "on_weekly_SOV"}.issubset(base_hooks))
        base_events = [n for n in walk_nodes([base_oa]) if n.key in ("country_event", "news_event")]
        self.assertEqual(len(base_events), 54)

        maj_oa = parse_file(ON_ACTIONS / "DHGE_v450_major_mtth_on_actions.txt")[0]
        maj_hooks = {n.key for n in children_of(maj_oa)}
        expected_hooks = {
            "on_monthly", "on_weekly",
            "on_monthly_ENG", "on_monthly_USA",
            "on_weekly_CHI", "on_weekly_ENG", "on_weekly_FRA",
            "on_weekly_GER", "on_weekly_ITA", "on_weekly_JAP", "on_weekly_USA",
        }
        self.assertEqual(maj_hooks, expected_hooks)
        maj_events = [n for n in walk_nodes([maj_oa]) if n.key in ("country_event", "news_event")]
        self.assertEqual(len(maj_events), 22)

    def test_11_batch3_landmarks_and_00_on_actions(self):
        lm_oa = parse_file(ON_ACTIONS / "DHGE_v270_landmarks_on_actions.txt")[0]
        scc = one(one(lm_oa, "on_state_control_changed"), "effect")
        outer_if = one(scc, "if")
        lim = one(outer_if, "limit")
        self.assertEqual(first_scalar(children_of(one(lim, "FROM.FROM")), "has_state_flag"), "DHGE_v270_landmark_state")
        inner_state = one(outer_if, "FROM.FROM")
        status_guard = one(inner_state, "if")
        self.assertEqual(first_scalar(children_of(one(one(status_guard, "limit"), "check_variable")), "DHGE_lm_status"), "2")

        oa00 = parse_file(ON_ACTIONS / "00_on_actions.txt")[0]
        scc00 = one(one(oa00, "on_state_control_changed"), "effect")
        ww3_limits = [
            n for n in walk_nodes([scc00])
            if n.key == "limit" and any(x.key == "Is_In_World_War_3" for x in walk_nodes([n]))
        ]
        self.assertEqual(len(ww3_limits), 2)
        for lim in ww3_limits:
            ch = children_of(lim)
            flag_nodes = [c for c in ch if c.key == "has_global_flag" and c.value == "World_War_3_Started"]
            self.assertTrue(flag_nodes, f"Missing World_War_3_Started guard at line {lim.line}")
            from_node = one(lim, "FROM")
            self.assertLess(flag_nodes[0].line, from_node.line)

    def test_12_batch3_axis_puppets_every_owned_state(self):
        effects = {n.key: n for n in parse_file(SCRIPTED_EFFECTS / "DHGE_v403_axis_puppets_effects.txt") if isinstance(n.value, list)}
        sweep = effects["DHGE_v403_jap_china_partition_sweep_effect"]
        self.assertFalse(get_nodes(list(walk_nodes([sweep])), "every_state"))
        owned_loops = get_nodes(list(walk_nodes([sweep])), "every_owned_state")
        self.assertEqual(len(owned_loops), 9)

    def test_13_batch3_ideas_any_enemy_country_guards(self):
        negated_files = {
            "ITA.txt": 10,
            "SPA.txt": 2,
            "DHGE_v302_ef_med_ideas.txt": 4,
            "DHGE_v241_theater_ideas.txt": 3,
            "DHGE_v301_asia_ideas.txt": 3,
        }
        for filename, expected_count in negated_files.items():
            nodes = parse_file(IDEAS / filename)
            found = 0
            for n in walk_nodes(nodes):
                if n.key == "OR" and isinstance(n.value, list):
                    ch = children_of(n)
                    has_no_war = [c for c in ch if c.key == "has_war" and c.value == "no"]
                    not_enemy = [
                        c for c in ch
                        if c.key == "NOT" and any(x.key == "any_enemy_country" for x in children_of(c))
                    ]
                    if not_enemy:
                        self.assertTrue(has_no_war, f"Missing has_war = no before NOT/any_enemy_country in {filename}:{n.line}")
                        self.assertLess(has_no_war[0].line, not_enemy[0].line)
                        found += len(not_enemy)
            self.assertEqual(found, expected_count, filename)

        # Confirm _Economic_Policy.txt already has has_war = yes before any_enemy_country
        econ_nodes = parse_file(IDEAS / "_Economic_Policy.txt")
        econ_checked = 0
        for n in walk_nodes(econ_nodes):
            if n.key == "AND" and isinstance(n.value, list):
                ch = children_of(n)
                enemies = [c for c in ch if c.key == "any_enemy_country"]
                if enemies:
                    wars = [c for c in ch if c.key == "has_war" and c.value == "yes"]
                    self.assertTrue(wars)
                    self.assertLess(wars[0].line, enemies[0].line)
                    econ_checked += 1
        self.assertEqual(econ_checked, 3)

    def test_14_batch3_formables_static_allowed(self):
        for filename, expected_count in (
            ("DHGE_formables_decisions.txt", 30),
            ("DHGE_v270_formables_decisions.txt", 20),
        ):
            decs = decision_map(filename)
            self.assertEqual(len(decs), expected_count)
            for name, dec in decs.items():
                with self.subTest(file=filename, decision=name):
                    allowed = one(dec, "allowed")
                    allowed_tags = {
                        n.value for n in walk_nodes([allowed])
                        if n.key == "original_tag" and isinstance(n.value, str)
                    }
                    self.assertTrue(allowed_tags)
                    vis_first = children_of(one(dec, "visible"))[0]
                    vis_tags = {
                        n.value for n in walk_nodes([vis_first])
                        if n.key in ("tag", "original_tag") and isinstance(n.value, str)
                    }
                    self.assertTrue(vis_tags)
                    self.assertTrue(vis_tags.issubset(allowed_tags), f"{name}: {vis_tags} not subset of {allowed_tags}")


if __name__ == "__main__":
    unittest.main()
