"""P4 Batch 4: zero-content-loss performance optimizations verification gate."""
from __future__ import annotations

import hashlib
import json
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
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
CATEGORIES = DECISIONS / "categories"
AI_STRATEGY = COMMON / "ai_strategy"
ON_ACTIONS = COMMON / "on_actions"
SCRIPTED_EFFECTS = COMMON / "scripted_effects"
SCRIPTED_TRIGGERS = COMMON / "scripted_triggers"
SCRIPTED_GUIS = COMMON / "scripted_guis"
EVENTS = MOD / "events"
MANIFEST = REPO / "work/v650p4_batch4/backup_sha256.json"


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


def category_map(filename: str) -> dict:
    return {n.key: n for n in parse_file(CATEGORIES / filename) if isinstance(n.value, list)}


def strategy_map(filename: str) -> dict:
    return {n.key: n for n in parse_file(AI_STRATEGY / filename) if isinstance(n.value, list)}


class P4Batch4Tests(unittest.TestCase):
    def test_01_backup_manifest_encoding_and_syntax(self):
        self.assertTrue(MANIFEST.is_file(), f"Missing backup manifest: {MANIFEST}")
        data = json.loads(MANIFEST.read_text(encoding="utf-8"))
        files = data.get("files", [])
        self.assertEqual(len(files), 100)
        for rec in files:
            rel = rec["path"]
            p = REPO / rel
            b = REPO / rec["backup_path"]
            with self.subTest(path=rel):
                self.assertTrue(p.is_file())
                self.assertTrue(b.is_file())
                b_raw = b.read_bytes()
                self.assertEqual(hashlib.sha256(b_raw).hexdigest(), rec["sha256"])
                self.assertEqual(len(b_raw), rec["size"])
                raw = p.read_bytes()
                if rel.endswith(".txt"):
                    self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"Unexpected UTF-8 BOM in {rel}")
                    text = raw.decode("utf-8")
                    ok, errs = check_brace_balance(text)
                    self.assertTrue(ok, f"Brace error in {rel}: {errs}")
                    self.assertTrue(parse_text(text), f"Empty parse result for {rel}")

    def test_02_item1_v330_partisan_guards(self):
        decs = decision_map("DHGE_v330_decisions.txt")
        rw = decs["DHGE_v330_partisan_rail_war"]
        rw_vis = children_of(one(rw, "visible"))
        self.assertEqual(rw_vis[0].key, "OR")
        or_items = {(c.key, c.value) for c in children_of(rw_vis[0])}
        expected_whitelist = {
            ("is_ai", "no"), ("is_major", "yes"),
            ("original_tag", "CHI"), ("original_tag", "PRC"), ("original_tag", "N4A"),
            ("original_tag", "SHX"), ("original_tag", "POL"), ("original_tag", "YUG"),
            ("original_tag", "GRE"), ("original_tag", "FRA"), ("original_tag", "NOR"),
            ("original_tag", "HOL"), ("original_tag", "BEL"), ("original_tag", "PHI"),
            ("original_tag", "VIN"), ("original_tag", "KOR"),
        }
        self.assertEqual(or_items, expected_whitelist)

        rs = decs["DHGE_v330_partisan_rail_security"]
        rs_vis = children_of(one(rs, "visible"))
        keys = [c.key for c in rs_vis]
        self.assertEqual(keys[0], "is_ai")
        self.assertIn("any_controlled_state", keys)
        any_ctrl_idx = keys.index("any_controlled_state")
        not_flags = [
            first_scalar(children_of(c), "has_country_flag")
            for c in rs_vis[:any_ctrl_idx]
            if c.key == "NOT"
        ]
        self.assertIn("DHGE_v680_pol_rail_security_cd", not_flags)
        self.assertNotIn("DH_Country_Optimised", not_flags)  # small AI countries used this decision in v6.3.0

    def test_03_item2_hydro_dam_gates_and_global_flag(self):
        decs = decision_map("DHGE_v230_expanded_laws_decisions.txt")
        breach = decs["DHGE_breach_hydro_dam_scorched_dec"]
        b_gate = one(breach, "target_root_trigger")
        self.assertEqual(first_scalar(children_of(b_gate), "is_ai"), "no")
        self.assertEqual(first_scalar(children_of(b_gate), "has_war"), "yes")

        repair = decs["DHGE_repair_blown_dam_dec"]
        r_gate = one(repair, "target_root_trigger")
        self.assertEqual(first_scalar(children_of(r_gate), "has_global_flag"), "DHGE_any_dam_blown")
        self.assertEqual(first_scalar(children_of(one(r_gate, "NOT")), "has_country_flag"), "DH_Country_Optimised")

        effs = {
            n.key: n for n in parse_file(SCRIPTED_EFFECTS / "DHGE_v230_governance_effects.txt")
            if isinstance(n.value, list)
        }
        blow = effs["DHGE_blow_hydro_dam_state_effect"]
        self.assertIn(
            "DHGE_any_dam_blown",
            [n.value for n in walk_nodes([blow]) if n.key == "set_global_flag"],
        )

    def test_04_item3_un_trigger_and_ww3_strategies(self):
        trigs = {
            n.key: n for n in parse_file(SCRIPTED_TRIGGERS / "_UN_scripted_triggers.txt")
            if isinstance(n.value, list)
        }
        ctt = one(trigs["Is_United_Nations_Faction_Member"], "custom_trigger_tooltip")
        ch = children_of(ctt)
        arr_idx = next(i for i, c in enumerate(ch) if c.key == "is_in_array")
        or_idx = next(i for i, c in enumerate(ch) if c.key == "OR")
        self.assertLess(arr_idx, or_idx)

        ww3 = strategy_map("_WW3.txt")
        prep_ch = children_of(one(ww3["UN_WW3_Preparation"], "enable"))
        self.assertEqual((prep_ch[0].key, prep_ch[0].value), ("has_global_flag", "Ahistorical_UN_Formed"))
        for name in (
            "UN_WW3_Attack_Plan",
            "UN_Operation_Unthinkable",
            "SOV_WW3_Attack_Plan",
            "SOV_Operation_Red_Dawn",
        ):
            en_ch = children_of(one(ww3[name], "enable"))
            self.assertEqual((en_ch[0].key, en_ch[0].value), ("has_global_flag", "World_War_3_Started"), name)

    def test_05_item4_cmd_hygiene_split_and_hoists(self):
        strats = strategy_map("DHGE_v301_cmd_hygiene.txt")
        static_occ = strats["DHGE_v301_Cmd_Occ_Admin_No_Air_Sea"]
        dyn_occ = strats["DHGE_v301_Cmd_Occ_Admin_No_Air_Sea_Dynamic"]
        static_tags = [
            n.value for n in children_of(one(one(static_occ, "allowed"), "OR"))
            if n.key == "original_tag"
        ]
        dyn_tags = [
            n.value for n in children_of(one(one(dyn_occ, "allowed"), "NOT"))
            if n.key == "original_tag"
        ]
        self.assertEqual(len(static_tags), 62)
        self.assertEqual(len(set(static_tags)), 62)
        self.assertEqual(static_tags, dyn_tags)
        self.assertEqual(len(children_of(one(static_occ, "enable"))), 1)
        self.assertEqual(first_scalar(children_of(one(static_occ, "enable")), "is_ai"), "yes")

        hoisted_minors = (
            "DHGE_v301_Cmd_Minors_No_Bogus_Invasions",
            "DHGE_v301_Cmd_Minors_Air_Hygiene",
            "DHGE_v301_Cmd_Zero_Air_Subjects_Hygiene",
            "DHGE_v302_Cmd_Empty_Air_Minors_Hygiene",
            "DHGE_v303_Cmd_No_Carrier_No_CV_Air",
            "DHGE_v303_Cmd_Minors_No_Strat_Air",
            "DHGE_v303_Cmd_Fuel_Starved_Minors_Air_Pause",
        )
        for name in hoisted_minors:
            with self.subTest(strategy=name):
                allowed = one(strats[name], "allowed")
                self.assertTrue(get_nodes(children_of(allowed), "NOT"))
                en_not_tags = [
                    n for n in walk_nodes([one(strats[name], "enable")])
                    if n.key == "original_tag"
                ]
                self.assertEqual(en_not_tags, [])

    def test_06_item5_div_caps_and_limiter_allowed_hoists(self):
        caps = strategy_map("DHGE_v280_perf_div_caps.txt")
        for name in (
            "DHGE_v280_perf_cap_axis_east_allies",
            "DHGE_v280_perf_cap_occ_admins",
            "DHGE_v280_perf_cap_occ_admins_flags",
            "DHGE_v280_perf_cap_small_subjects",
            "DHGE_v280_perf_cap_dominions_large",
            "DHGE_v280_perf_cap_isolated_minors",
            "DHGE_v510_perf_cap_china_warlords",
            "DHGE_v280_perf_cap_regional_minors_late",
            "DHGE_v620_perf_cap_early_cw_minors_subjects",
        ):
            with self.subTest(strategy=name):
                allowed = one(caps[name], "allowed")
                self.assertTrue(any(n.key == "original_tag" for n in walk_nodes([allowed])))

        lim = strategy_map("DHGE_division_limiter.txt")
        for name in (
            "DHGE_division_limiter_minor_wartime_damp",
            "DHGE_peacetime_minor_no_overseas_invasions",
        ):
            with self.subTest(strategy=name):
                allowed = one(lim[name], "allowed")
                self.assertTrue(get_nodes(children_of(allowed), "NOT"))

    def test_07_item6_act2_russia_target_root_triggers(self):
        decs = decision_map("DHGE_act2_russia_decisions.txt")
        targeted = [d for d in decs.values() if get_nodes(children_of(d), "targets")]
        self.assertEqual(len(targeted), 10)
        for dec in targeted:
            with self.subTest(decision=dec.key):
                gate = one(dec, "target_root_trigger")
                flags = [n.value for n in children_of(gate) if n.key == "has_global_flag"]
                self.assertIn("DHGE_act2_russia_shattered", flags)

    def test_08_item7_static_allowed_hoisting(self):
        mil_cats = category_map("03_military_decision_categories.txt")
        self.assertEqual(
            first_scalar(children_of(one(mil_cats["FIN_National_Defense_Campaign_decisions"], "allowed")), "original_tag"),
            "FIN",
        )

        chi_cats = category_map("DHGE_v510_china_resistance_cat.txt")
        chi_tags = {
            n.value for n in walk_nodes([one(chi_cats["DHGE_v510_china_guerrilla_cat"], "allowed")])
            if n.key == "original_tag"
        }
        self.assertEqual(chi_tags, {"CHI", "LSW", "LPA", "DJZ", "SHX"})

        econ = decision_map("DHGE_v470_economy_decisions.txt")
        for suffix in ("aus", "cze", "pol", "fra"):
            dec = econ[f"DHGE_v470_mefo_gold_{suffix}_dec"]
            self.assertEqual(first_scalar(children_of(one(dec, "allowed")), "original_tag"), "GER")

        act2_g = category_map("DHGE_act2_global_cat.txt")
        for cat_name in ("DHGE_act2_saf_proxy_cat", "DHGE_act2_me_oil_crisis_cat", "DHGE_act2_space_tech_cat"):
            self.assertTrue(any(n.key == "original_tag" for n in walk_nodes([one(act2_g[cat_name], "allowed")])))
        self.assertFalse(get_nodes(children_of(act2_g["DHGE_act2_hotline_crisis_cat"]), "allowed"))

        act2_r = category_map("DHGE_act2_russia_cat.txt")
        ca_tags = {
            n.value for n in walk_nodes([one(act2_r["DHGE_act2_ca_diplomacy_cat"], "allowed")])
            if n.key == "original_tag"
        }
        self.assertEqual(ca_tags, {"KAZ", "UZB", "TMS", "KYR", "TAJ"})

        min_hoisted_counts = {
            "DHGE_v320_cabinet_puppets_decisions.txt": 27,
            "DHGE_v660d_tech_sharing_decisions.txt": 15,
            "DHGE_v270_conferences_decisions.txt": 12,
            "DHGE_v300_econ_decol_decisions.txt": 25,
            "DHGE_v340_coldwar_decisions.txt": 12,
            "DHGE_v330_decisions.txt": 13,
        }
        for filename, expected_min in min_hoisted_counts.items():
            decs = decision_map(filename)
            hoisted = [
                d for d in decs.values()
                if any(
                    n.key == "original_tag"
                    for a in get_nodes(children_of(d), "allowed")
                    for n in walk_nodes([a])
                )
            ]
            self.assertGreaterEqual(len(hoisted), expected_min, filename)

    def test_09_item8_unarrayed_major_targeted_decisions(self):
        usa = decision_map("USA_decisions.txt")
        war_plans = [k for k in usa if k.startswith("USA_War_Plan_")]
        self.assertEqual(len(war_plans), 12)
        for name in war_plans:
            with self.subTest(decision=name):
                dec = usa[name]
                self.assertTrue(get_nodes(children_of(dec), "targets"))
                gate = one(dec, "target_root_trigger")
                self.assertTrue(first_scalar(children_of(gate), "has_country_flag"))

        ger = decision_map("GER_decisions.txt")
        self.assertEqual(
            [c.key for c in children_of(one(ger["GER_Unternehmen_Tannenbaum"], "targets"))],
            ["SWI"],
        )
        for name in (
            "GER_Establish_Landsgruppe",
            "GER_Affirm_Support_for_Party",
            "GER_Fund_Party",
            "GER_Increase_Trade",
            "GER_Expand_Ties",
        ):
            self.assertEqual(
                [c.key for c in children_of(one(ger[name], "targets"))],
                ["BUL", "ROM", "YUG", "HUN"],
                name,
            )

        jap = decision_map("JAP_decisions.txt")
        for name in (
            "JAP_Invite_to_Yen_Bloc_Small_Puppet",
            "JAP_Invite_to_Yen_Bloc_Big_Puppet",
            "JAP_Requisition_Forced_Labor",
        ):
            dec = jap[name]
            self.assertEqual(first_scalar(children_of(dec), "target_array"), "subjects", name)
            self.assertEqual(one(one(dec, "target_root_trigger"), "num_subjects").value, "0", name)

        chi = decision_map("CHI_decisions.txt")
        self.assertEqual(
            [c.key for c in children_of(one(chi["CHI_Invest_in_Trade"], "targets"))],
            ["613", "868", "608", "1559", "605", "592"],
        )

        rt = decision_map("DHGE_rt_prep_decisions.txt")
        for suffix in ("civil", "zaibatsu", "military", "naval"):
            dec = rt[f"DHGE_rt_reorg_JAP_{suffix}"]
            self.assertEqual(first_scalar(children_of(dec), "target_array"), "subjects")
            gate = one(dec, "target_root_trigger")
            self.assertEqual(first_scalar(children_of(gate), "DHGE_rt_four_stage"), "yes")
            self.assertEqual(one(gate, "num_subjects").value, "0")

        gen_text = (REPO / "tools/build_v670_routes.py").read_text(encoding="utf-8")
        self.assertIn("target_array = subjects", gen_text)
        self.assertIn("target_root_trigger = {{ DHGE_rt_four_stage = yes {gate} }}", gen_text)

        v20 = decision_map("DHGE_v20_targeted_decisions.txt")
        for name in ("DHGE_tgt_arms_shipment", "DHGE_tgt_industrial_mission", "DHGE_tgt_military_advisors"):
            # "allies" holds faction members only and would hide neighbouring subjects from the player.
            self.assertIsNone(first_scalar(children_of(v20[name]), "target_array"), name)
            self.assertTrue(get_nodes(children_of(v20[name]), "target_root_trigger"), name)

    def test_10_item9_energy_scars_target_root_trigger(self):
        decs = decision_map("DHGE_v280_energy_scars_decisions.txt")
        for name in (
            "DHGE_v280_repair_depression_scar",
            "DHGE_v280_repair_war_devastation",
            "DHGE_v280_repair_scorched_earth",
            "DHGE_v280_repair_urban_blitz",
        ):
            gate = one(decs[name], "target_root_trigger")
            self.assertEqual(first_scalar(children_of(one(gate, "NOT")), "has_country_flag"), "DH_Country_Optimised")
            cv = one(gate, "check_variable")
            self.assertEqual(one(cv, "num_owned_states").value, "0")

    def test_11_item10_00_on_actions_guards(self):
        oa00 = parse_file(ON_ACTIONS / "00_on_actions.txt")[0]
        scc = one(one(oa00, "on_state_control_changed"), "effect")
        ifs = get_nodes(children_of(scc), "if")
        berlin = [i for i in ifs if any(n.key == "set_country_flag" and n.value == "FRA_tour_deurope_berlin" for n in children_of(i))][0]
        rome = [i for i in ifs if any(n.key == "set_country_flag" and n.value == "FRA_tour_deurope_rome" for n in children_of(i))][0]
        for node, flag_name, state_id in (
            (berlin, "FRA_tour_deurope_berlin", "1057"),
            (rome, "FRA_tour_deurope_rome", "2"),
        ):
            lim = one(node, "limit")
            self.assertEqual(first_scalar(children_of(one(lim, "NOT")), "has_country_flag"), flag_name)
            # Any later capture counts while the troops stand in the city, so no state check on the event itself.
            self.assertFalse(get_nodes(children_of(lim), "FROM.FROM"), state_id)

        self.assertFalse(get_nodes(list(walk_nodes([scc])), "every_other_country"))
        self.assertTrue(get_nodes(list(walk_nodes([scc])), "every_allied_country"))

    def test_12_item11_ai_strategy_hot_reorderings(self):
        sov_gate = strategy_map("DHGE_v302_sov_allies_gate.txt")
        self.assertEqual(
            children_of(one(sov_gate["DHGE_v302_SOV_Subjects_No_Pre1946_Allies_War"], "enable"))[0].key,
            "is_subject_of",
        )
        self.assertTrue(get_nodes(children_of(sov_gate["DHGE_v302_Allies_Never_Attack_SOV_Pre1946"]), "allowed"))

        allies = strategy_map("_FACTION_Allies.txt")
        hw_en = children_of(one(allies["ALLIES_Help_in_Western_Europe"], "enable"))
        self.assertEqual((hw_en[0].key, hw_en[0].value), ("has_global_flag", "Fall_of_France"))
        self.assertEqual(children_of(one(allies["ALLIES_DDay"], "enable"))[0].key, "OR")

        ger = strategy_map("GER.txt")
        self.assertTrue(get_nodes(children_of(ger["GER_Tripartite_Befriend_Germany"]), "allowed"))
        self.assertEqual(children_of(one(ger["GER_Avoid_Royal_Navy"], "enable"))[0].key, "date")

        sov = strategy_map("SOV.txt")
        len_en = children_of(one(sov["SOV_Defend_Leningrad"], "enable"))
        self.assertEqual((len_en[0].key, len_en[0].value), ("has_war_with", "GER"))

        air = strategy_map("_DH_Production_Air.txt")
        for name in (
            "GENERIC_MAJOR_Air_Ratios",
            "GENERIC_MINOR_Air_Ratios",
            "GENERIC_Factory_Balance_3",
            "GENERIC_Factory_Balance_4",
            "GENERIC_Factory_Balance_5",
        ):
            self.assertTrue(get_nodes(children_of(air[name]), "allowed"), name)

        jap = strategy_map("JAP.txt")
        self.assertTrue(get_nodes(children_of(jap["JAP_Dont_Mess_With_Volunteers"]), "allowed"))
        self.assertEqual(children_of(one(jap["JAP_Faction"], "enable"))[0].key, "has_government")

        axis = strategy_map("_FACTION_Axis.txt")
        self.assertTrue(get_nodes(children_of(axis["AXIS_Dont_Help_in_Africa_Asia"]), "allowed"))
        self.assertEqual(
            children_of(one(axis["AXIS_Conquer_Soviet_Spain"], "enable"))[0].value,
            "Barbarossa_Initiated",
        )

        pe = strategy_map("_Peruvian_Ecuadorian_War.txt")
        nonint = pe["ECU_PRU_Foreign_Noninterventionism"]
        self.assertEqual(len(get_nodes(children_of(nonint), "enable")), 1)
        self.assertTrue(get_nodes(children_of(nonint), "allowed"))

    def test_13_item12_mtth_single_tag_hoisted_first(self):
        unhoisted = []
        for p in sorted(EVENTS.glob("*.txt")):
            if p.name == "DHGE_phase1_chi_events.txt" or p.name.startswith("DHGE_v670"):
                continue
            for ev in parse_file(p):
                if ev.key not in ("country_event", "news_event", "unit_leader_event", "state_event"):
                    continue
                ch = children_of(ev)
                if first_scalar(ch, "is_triggered_only") == "yes":
                    continue
                trigs = get_nodes(ch, "trigger")
                if not trigs:
                    continue
                tch = children_of(trigs[0])
                if len(tch) >= 2 and tch[0].key not in ("tag", "original_tag"):
                    if any(c.key in ("tag", "original_tag") and isinstance(c.value, str) for c in tch):
                        unhoisted.append(f"{p.name}:{first_scalar(ch, 'id')}")
        self.assertEqual(unhoisted, [], f"Remaining unhoisted MTTH single-tag triggers: {unhoisted[:10]}")

    def test_14_item13_secondary_cleanups(self):
        acad = decision_map("DHGE_v660d_academia_decisions.txt")["DHGE_v660d_facility_university_trials"]
        or_node = one(one(acad, "available"), "OR")
        or_ch = children_of(or_node)
        self.assertEqual(or_ch[0].key, "num_of_factories")
        self.assertEqual(len(get_nodes(or_ch, "any_controlled_state")), 1)

        wb = parse_file(ON_ACTIONS / "DHGE_war_balance_on_actions.txt")[0]
        hooks = {n.key for n in children_of(wb)}
        for tag in ("AUS", "SPA", "CHI", "JAP", "EGY", "WJW", "NCG", "MEN", "PRC", "ENG", "USA"):
            self.assertIn(f"on_monthly_{tag}", hooks)

        sg = parse_file(SCRIPTED_GUIS / "_Decision_category_scripted_gui.txt")[0]
        gui_map = {n.key: n for n in children_of(sg) if isinstance(n.value, list)}
        asc = gui_map["un_asc_gui"]
        self.assertEqual(first_scalar(children_of(one(asc, "ai_enabled")), "always"), "no")
        asc_vis = children_of(one(asc, "visible"))
        self.assertEqual((asc_vis[0].key, asc_vis[0].value), ("United_Nations_Exists", "yes"))
        self.assertFalse(get_nodes(children_of(gui_map["un_war_exhaustion_gui"]), "ai_check"))

        cw = decision_map("DHGE_v290_cw_decisions.txt")["DHGE_v290_recall_volunteers_dec"]
        cw_vis = children_of(one(cw, "visible"))
        vis_keys = [c.key for c in cw_vis]
        self.assertLess(vis_keys.index("NOT"), vis_keys.index("any_other_country"))
        self.assertNotIn("has_war", vis_keys)  # an AI at war may recall its volunteers
        self.assertFalse(get_nodes(children_of(one(cw, "available")), "any_other_country"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
