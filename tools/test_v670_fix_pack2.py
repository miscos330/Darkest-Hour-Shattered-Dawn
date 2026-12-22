"""Regression gates for v670_fix_pack2 (18 PERF_1941 errors + 2 UI/loc fixes + P4 Batch 5 defines)."""
from __future__ import annotations

import hashlib
import json
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
MOD = REPO / "mod"
MANIFEST = REPO / "work/v670_fix_pack2/backup_sha256.json"
PHASE1_CHI = MOD / "events/DHGE_phase1_chi_events.txt"
PHASE1_CHI_SHA = "948fe31b1eb81070d561543a12a5f08f9780f38041ea1b0efbdd9c8eac04327d"


def _read_no_bom(rel: str) -> str:
    raw = (MOD / rel).read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf"), f"Unexpected UTF-8 BOM in {rel}"
    return raw.decode("utf-8")


def _read_single_bom(rel: str) -> str:
    raw = (MOD / rel).read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf"), f"Missing UTF-8 BOM in {rel}"
    assert not raw[3:].startswith(b"\xef\xbb\xbf"), f"Double UTF-8 BOM in {rel}"
    return raw[3:].decode("utf-8")


class FixPack2RegressionTests(unittest.TestCase):
    def test_01_backup_manifest_and_protected_files(self) -> None:
        self.assertTrue(MANIFEST.is_file(), f"Missing manifest {MANIFEST}")
        data = json.loads(MANIFEST.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(data.get("files", [])), 20)
        for rec in data["files"]:
            b = REPO / rec["backup_path"]
            self.assertTrue(b.is_file(), f"Missing backup {b}")
            self.assertEqual(hashlib.sha256(b.read_bytes()).hexdigest(), rec["sha256"], rec["path"])
        self.assertEqual(hashlib.sha256(PHASE1_CHI.read_bytes()).hexdigest(), PHASE1_CHI_SHA)
        menu_zh = _read_single_bom("localisation/simp_chinese/DHGE_redux_ui_l_simp_chinese.yml")
        version = re.search(r'^VERSION = "([^"]+)"', (REPO / "tools/dhge_version.py").read_text(encoding="utf-8"), re.M)[1]
        self.assertIn(f'DHGE_MENU_VERSION:0 "至暗时刻：破碎黎明 v{version}"', menu_zh)

    def test_02_faction_leader_is_in_faction_guards(self) -> None:
        tech = _read_no_bom("common/decisions/DHGE_v660d_tech_sharing_decisions.txt")
        self.assertRegex(
            tech,
            r"limit = \{\s*is_in_faction = yes\s*is_faction_leader = no\s*faction_leader = \{ exists = yes \}",
        )
        ger = _read_no_bom("common/decisions/GER_decisions.txt")
        self.assertRegex(
            ger,
            r"ENG = \{\s*if = \{\s*limit = \{ is_in_faction = yes \}\s*faction_leader = \{\s*add_to_faction = YUG",
        )
        jap = _read_no_bom("common/decisions/JAP_decisions.txt")
        self.assertRegex(
            jap,
            r"USA = \{\s*if = \{\s*limit = \{ is_in_faction = yes \}\s*faction_leader = \{\s*country_event = \{\s*id = JAP_Southern_Expansion\.1",
        )

    def test_03_china_resistance_create_unit_impassable_guards(self) -> None:
        ev = _read_no_bom("events/DHGE_v510_china_resistance_events.txt")
        self.assertEqual(ev.count("{"), ev.count("}"))
        self.assertEqual(
            ev.count("limit = { capital_scope = { is_fully_controlled_by = CHI impassable = no } }"),
            2,
        )
        self.assertEqual(
            ev.count("limit = { any_controlled_state = { is_fully_controlled_by = CHI impassable = no } }"),
            2,
        )

    def test_04_puppet_occupation_law_guards(self) -> None:
        gen_eff = _read_no_bom("common/scripted_effects/DHGE_v680_pup_gen_effects.txt")
        self.assertNotIn("else = { add_contested_owner =", gen_eff)
        self.assertIn("else_if = { limit = { OWNER = { has_war_with =", gen_eff)
        self.assertIn("add_to_war = { targeted_alliance = ROOT enemy = PREV hostility_reason = asked_to_join }", gen_eff)

        axis = _read_no_bom("common/decisions/DHGE_v401_axis_puppets_decisions.txt")
        self.assertNotIn("else = { add_contested_owner =", axis)
        self.assertEqual(axis.count("{"), axis.count("}"))

        yug = _read_no_bom("events/YUG_events.txt")
        self.assertEqual(yug.count("{"), yug.count("}"))
        self.assertRegex(
            yug,
            r"set_autonomy = \{\s*target = SER\s*autonomy_state = AUTONOMY_Militarverwaltung\s*end_wars = no\s*\}\s*every_enemy_country = \{",
        )
        self.assertIn("OWNER = { has_war_with = SER }", yug)

        gho = _read_no_bom("common/decisions/DHGE_global_puppet_handover_decisions.txt")
        self.assertEqual(gho.count("{"), gho.count("}"))
        for m in re.finditer(r"set_state_controller_to = (\w+)", gho):
            ctx = gho[max(0, m.start() - 120):m.start()]
            self.assertIn(f"OWNER = {{ has_war_with = {m.group(1)} }}", ctx)

    def test_05_raid_category_headers_and_prc_sandbox_desc(self) -> None:
        cats = (
            "dhge_classic_raids",
            "dhge_paratrooper_raids",
            "dhge_land_infiltration_raids",
            "dhge_naval_commando_raids",
        )
        for lang in ("simp_chinese", "english"):
            txt = _read_single_bom(f"localisation/{lang}/DHGE_v640_raid_type_names_l_{lang}.yml")
            for cid in cats:
                for prefix in ("raid_category_", "raid_category_header_", "tooltip_raid_category_"):
                    self.assertRegex(txt, rf"(?m)^\s*{prefix}{cid}:0\s+\"[^\"]+\"", f"Missing {prefix}{cid} in {lang}")

        for lang in ("simp_chinese", "english"):
            cw = _read_single_bom(f"localisation/{lang}/DHGE_prc_civilwar_l_{lang}.yml")
            for k in ("DHGE_prc_six_soviets_cat_desc", "DHGE_prc_united_front_cat_desc", "DHGE_prc_liberation_war_cat_desc"):
                m = re.search(rf'(?m)^\s*{k}:0\s+"([^"]*)"', cw)
                self.assertIsNotNone(m, f"Missing {k} in {lang}")
                self.assertFalse(m.group(1).startswith(r"\n"), f"{k} in {lang} still starts with leading newline")

    def test_06_p4_batch5_perf_defines_and_generic_gate(self) -> None:
        lua = _read_no_bom("common/defines/DHGE_v650p4_perf_defines.lua")
        for line in (
            "NDefines.NRaids.MAX_STATE_TARGETS_TO_EVALUATE_PER_HOUR = 15",
            "NDefines.NRaids.MAX_TARGETS_TO_UPDATE_PER_FRAME = 30",
            "NDefines.NCountry.EVENT_PROCESS_OFFSET = 10",
            "NDefines.NAI.AI_CONVOY_COUNT_CACHE_REBUILD_INTERVAL_HOURS = 96",
            "NDefines.NAI.AIFC_PATH_MAX_COST = 5.0",
            "NDefines.NGame.TRADE_ROUTE_RECALCULATE_FREQUENCY_DAYS = 90",
        ):
            self.assertIn(line, lua)

        ai_lua = _read_no_bom("common/defines/DHGE_ai_defines.lua")
        self.assertIn("NDefines.NAI.MAX_MICRO_ATTACKS_PER_ORDER = 4", ai_lua)
        self.assertIn("NDefines.NAI.AIFC_UPDATE_FREQUENCY_DAYS = 21", ai_lua)
        self.assertIn("NDefines.NAI.UPDATE_SUPPLY_BOTTLENECKS_FREQUENCY_HOURS = 960", ai_lua)

        perf_lua = _read_no_bom("common/defines/DHGE_perf_defines.lua")
        self.assertIn("NDefines.NAI.RAIDS_CREATE_FREQUENCY_DAYS = 90", perf_lua)
        self.assertIn("NDefines.NAI.AI_NAVAL_GOALS_UPDATE_FREQUENCY_DAYS = 28", perf_lua)
        self.assertIn("NDefines.NDiplomacy.DIPLOMACY_HOURS_BETWEEN_REQUESTS = 48", perf_lua)

        gen_dec = _read_no_bom("common/decisions/GENERIC_decisions.txt")
        self.assertRegex(gen_dec, r"target_root_trigger = \{\s*(?:#[^\n]*\s*)?OR = \{\s*is_ai = no\s*AND = \{\s*has_war_support < 0\.5\s*OR = \{ has_government = communist has_government = fascist \}\s*\}\s*\}\s*has_war_support < 0\.8\s*threat > 0\.30\s*\}")


if __name__ == "__main__":
    unittest.main(verbosity=1)
