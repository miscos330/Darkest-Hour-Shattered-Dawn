"""Regression tests for v670_fix_pack4 (Dot 13 runtime errors, P4-Batch6 perf, Player Feedback F1-F6)."""
from __future__ import annotations

import hashlib
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MOD = ROOT / "mod"


def _read(rel: str) -> str:
    return (MOD / rel).read_text(encoding="utf-8-sig")


class TestV670FixPack4(unittest.TestCase):
    def test_protected_invariants_and_bom(self) -> None:
        chi_p = MOD / "events/DHGE_phase1_chi_events.txt"
        sha = hashlib.sha256(chi_p.read_bytes()).hexdigest()
        self.assertEqual(sha, "c3e82ebf1facbb3786de38f1fc43b8511db6ea93f71a3580b42f5c15dc07287f")
        for rel in (
            "events/DHGE_jap_landing_fallback_events.txt",
            "events/JAP_events.txt",
            "events/MEN_events.txt",
            "events/Sino_Japanese_Conflict_events.txt",
            "events/DHGE_china_collab_events.txt",
            "common/on_actions/DHGE_v301_asia_on_actions.txt",
            "common/defines/DHGE_perf_defines.lua",
            "common/scripted_guis/DHGE_topbar_resources_gui.txt",
            "interface/countryconstructionsview.gui",
            "common/scripted_guis/_Construction_Speed_scripted_gui.txt",
            "common/scripted_localisation/_Construction_Speed_scripted_localisation.txt",
            "interface/DHGE_construction_speed.gui",
            "common/ai_equipment/DHGE_v670_naval_autodesign.txt",
            "common/ai_equipment/DHGE_ai_equipment.txt",
            "common/national_focus/GER_focus.txt",
            "common/national_focus/DHGE_hist_focus.txt",
            "common/on_actions/DHGE_v500_gameplay_on_actions.txt",
            "common/technologies/LAND_Armor.txt",
        ):
            raw = (MOD / rel).read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"Unexpected BOM in {rel}")
            txt = raw.decode("utf-8")
            self.assertEqual(txt.count("{"), txt.count("}"), f"Brace mismatch in {rel}")
        for rel in (
            "localisation/simp_chinese/DHGE_v480_tank_designer_l_simp_chinese.yml",
            "localisation/english/DHGE_v480_tank_designer_l_english.yml",
        ):
            raw = (MOD / rel).read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), f"Missing BOM in {rel}")
            self.assertFalse(raw[3:].startswith(b"\xef\xbb\xbf"), f"Double BOM in {rel}")

    def test_runtime_errors_13_fixed(self) -> None:
        # 1. VIN/JAP duplicate docking rights guards
        fb = _read("events/DHGE_jap_landing_fallback_events.txt")
        self.assertGreaterEqual(fb.count("NOT = { is_subject_of = JAP }"), 3)
        jap = _read("events/JAP_events.txt")
        idx = jap.index("DHGE_jap_docking_synced")
        self.assertIn("NOT = { is_subject_of = JAP }", jap[idx:idx + 220])
        self.assertIn("NOT = { is_in_faction_with = JAP }", jap[idx:idx + 220])

        # 2. State 612 border war guards (both MEN_events & Sino_Japanese_Conflict_events)
        for rel in ("events/MEN_events.txt", "events/Sino_Japanese_Conflict_events.txt"):
            txt = _read(rel)
            self.assertIn("divisions_in_border_state = { state = 612 border_state = 827 size < 1 }", txt)
            self.assertIn("divisions_in_border_state = { state = 612 border_state = 827 size > 0 }", txt)
            self.assertIn("prioritize_location = 828", txt)
            self.assertIn("prioritize_location = 7545", txt)

        # 3. NCG/NAC/NRG full-control transfer + PHC/BRC war guard
        collab = _read("events/DHGE_china_collab_events.txt")
        self.assertNotIn("608 = { set_state_owner_to = JAP set_state_owner_to = NCG }", collab)
        self.assertNotIn("613 = { set_state_owner_to = JAP set_state_owner_to = NRG }", collab)
        self.assertIn("is_fully_controlled_by = NCG", collab)
        asia = _read("common/on_actions/DHGE_v301_asia_on_actions.txt")
        self.assertIn("OWNER = { has_war_with = PHC }", asia)
        self.assertIn("OWNER = { has_war_with = BRC }", asia)

    def test_p4_batch6_perf_defines(self) -> None:
        pdef = _read("common/defines/DHGE_v650p4_perf_defines.lua")
        aidef = _read("common/defines/DHGE_ai_defines.lua")
        for line in (
            "EVENT_PROCESS_OFFSET = 10",
            "MAX_STATE_TARGETS_TO_EVALUATE_PER_HOUR = 15",
            "MAX_TARGETS_TO_UPDATE_PER_FRAME = 30",
            "AI_CONVOY_COUNT_CACHE_REBUILD_INTERVAL_HOURS = 96",
            "AIFC_PATH_MAX_COST = 5.0",
            "STRIKE_FORCE_TARGET_RECALC_DAYS = 14",
            "AI_OBJECTIVE_DEFAULT_TARGET_RECALC_DAYS = 14",
            "CONVOY_RAIDING_TARGET_RECALC_DAYS = 30",
            "TRADE_ROUTE_RECALCULATE_FREQUENCY_DAYS = 90",
            "ATTACHED_WINGS_ORDER_UPDATE_DAYS = 5",
        ):
            self.assertIn(line, pdef)
        self.assertIn("MAX_MICRO_ATTACKS_PER_ORDER = 4", aidef)

    def test_f1_duplicate_resource_bar_hidden_by_default(self) -> None:
        tbr = _read("common/scripted_guis/DHGE_topbar_resources_gui.txt")
        self.assertNotIn("DHGE_tbr_hidden", tbr)
        self.assertEqual(tbr.count("check_variable = { DHGE_tbr_shown = 1 }"), 3)

    def test_f2_construction_view_4col_and_drawer_sync(self) -> None:
        ccv = _read("interface/countryconstructionsview.gui")
        self.assertEqual(ccv.count("max_slots_horizontal = 4"), 4)
        self.assertNotIn("GFX_constructions_bg2", ccv)
        self.assertNotIn("GFX_constructions_bg4", ccv)
        self.assertNotIn("GFX_constructions_bg1", ccv)
        self.assertIn("STATE_BUILDINGS", ccv)
        self.assertIn("SHARED_BUILDINGS", ccv)
        self.assertIn("PROVINCE_BUILDINGS", ccv)

        cs_sgui = _read("common/scripted_guis/_Construction_Speed_scripted_gui.txt")
        self.assertIn("always = no", cs_sgui)
        self.assertIn("DHGE_cspeed_open", cs_sgui)

        cs_loc = _read("common/scripted_localisation/_Construction_Speed_scripted_localisation.txt")
        self.assertIn("check_variable = { DHGE_cspeed_open = 1 }", cs_loc)

        dhge_cs = _read("interface/DHGE_construction_speed.gui")
        self.assertIn("position = { x = 708 y = 38 }", dhge_cs)

    def test_f3_naval_autodesign_covers_all_hulls(self) -> None:
        ad = _read("common/ai_equipment/DHGE_v670_naval_autodesign.txt")
        ad_code = "\n".join(ln.split("#", 1)[0] for ln in ad.splitlines())
        self.assertNotIn("base = -1", ad_code)
        self.assertNotIn("history = yes", ad_code)
        covered = set(re.findall(r"\btype = ([A-Za-z0-9_]+)", ad))
        self.assertGreaterEqual(len(covered), 83)
        for hull in (
            "DD_equipment_1933", "DD_equipment_1936", "DD_equipment_1950", "dhge_ffg_equipment_1978",
            "CL_equipment_1933", "CA_equipment_1933", "BC_equipment_1933", "BB_equipment_1922",
            "SHBB_equipment_1936", "CV_equipment_1933", "CVL_equipment_1930", "CVE_equipment_1940",
            "SS_equipment_1933", "SS_equipment_1950", "dhge_ssn_equipment_1978", "HSS_equipment_1933",
        ):
            self.assertIn(hull, covered, f"Missing auto-design for {hull}")
        ai_eq = _read("common/ai_equipment/DHGE_ai_equipment.txt")
        self.assertNotIn("base = -1", ai_eq)

    def test_f4_f5_f6_ger_focus_and_armor_cohesion(self) -> None:
        ger = _read("common/national_focus/GER_focus.txt")
        self.assertIn("continuous_focus_position = { x = 3380 y = 1880 }", ger)
        self.assertRegex(ger, r"id\s*=\s*DHGE_ger_cabinet_inlay_window\s+position\s*=\s*\{\s*x\s*=\s*80\s+y\s*=\s*2020\s*\}")
        self.assertEqual(ger.count("allow_branch = {"), 25)
        icons = set(re.findall(r"\bicon\s*=\s*(GFX_[A-Za-z0-9_]+)", ger))
        self.assertGreaterEqual(len(icons), 80)

        # German icons stay on the domain-tinted DH art, never on vanilla sprites; every one has a texture and a shine.
        gfx = _read("interface/DHGE_v670_ger_goals.gfx")
        sprites = dict(re.findall(r'name = "(GFX_\w+)"\s+texturefile = "([^"]+)"', gfx))
        for name in ("GER_focus.txt", "DHGE_hist_focus.txt"):
            live = re.sub(r"#.*", "", _read(f"common/national_focus/{name}"))
            for icon in re.findall(r"\bicon\s*=\s*(\w+)", live):
                self.assertRegex(icon, r"^GFX_DHGE_GT_[PEALND]_", f"{name}: {icon}")
                self.assertIn(icon + "_shine", sprites)
                self.assertTrue((MOD / sprites[icon]).is_file(), sprites[icon])

        hist = _read("common/national_focus/DHGE_hist_focus.txt")
        self.assertEqual(hist.count("allow_branch = {"), 0)

        oa = _read("common/on_actions/DHGE_v500_gameplay_on_actions.txt")
        self.assertIn("mark_focus_tree_layout_dirty = yes", oa)

        la = _read("common/technologies/LAND_Armor.txt")
        for tech in ("Light_TD_1936", "Medium_SPG_1941", "Heavy_TD_1943", "DHGE_MBT_Gen1_1950", "DHGE_MBT_Gen3_1958"):
            m = re.search(rf"\t{tech}\s*=\s*\{{(.*?)\n\t\}}", la, re.S)
            self.assertIsNotNone(m, tech)
            self.assertIn("enable_equipment_modules", m.group(1), f"{tech} missing NSB modules")


if __name__ == "__main__":
    unittest.main()
