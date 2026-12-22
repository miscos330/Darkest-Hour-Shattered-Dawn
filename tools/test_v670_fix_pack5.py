#!/usr/bin/env python3
"""Offline regression suite for v670_fix_pack5 (Dot 20261222_020815 runtime fixes, F3/F4, grad texts, 1941 perf)."""
from __future__ import annotations

import pathlib
import re
import sys
import unittest

REPO = pathlib.Path(__file__).resolve().parent.parent
MOD = REPO / "mod"
sys.path.insert(0, str(REPO / "tools"))
import graduate_v600_all_focuses as grad_mod  # noqa: E402


def _read(rel: str) -> str:
    return (MOD / rel).read_text(encoding="utf-8")


class TestV670FixPack5(unittest.TestCase):
    def test_1_ncg_nrg_full_control_and_no_owner_flip_hack(self) -> None:
        det = _read("events/DHGE_china_detail_events.txt")
        self.assertNotIn("608 = { set_state_owner_to = JAP set_state_owner_to = NCG }", det)
        self.assertNotIn("613 = { set_state_owner_to = JAP set_state_owner_to = NRG }", det)
        m20 = re.search(r"id\s*=\s*DHGE_chi_detail\.20\b.*?id\s*=\s*DHGE_chi_detail\.21\b", det, re.S)
        self.assertIsNotNone(m20)
        b20 = m20.group(0)
        self.assertNotIn("is_controlled_by_ROOT_or_ally", b20)
        self.assertGreaterEqual(b20.count("is_fully_controlled_by = JAP"), 4)
        self.assertGreaterEqual(b20.count("set_state_controller_to = NCG"), 3)

        col = _read("events/DHGE_china_collab_events.txt")
        m17 = re.search(r"id\s*=\s*DHGE_china_collab\.17\b.*?option\s*=\s*\{", col, re.S)
        self.assertIsNotNone(m17)
        self.assertNotIn("is_controlled_by_ROOT_or_ally", m17.group(0))
        self.assertIn("is_fully_controlled_by = JAP", m17.group(0))

    def test_2_state_612_dmz_lifted_for_border_wars(self) -> None:
        sjc = _read("events/Sino_Japanese_Conflict_events.txt")
        self.assertIn("612 = { add_core_of = MEN set_demilitarized_zone = no }", sjc)
        self.assertIn("612 = { is_controlled_by = MEN is_demilitarized_zone = no }", sjc)

        men = _read("events/MEN_events.txt")
        self.assertIn("612 = { set_demilitarized_zone = no }", men)
        self.assertIn("612 = { is_controlled_by = MEN is_demilitarized_zone = no }", men)

        det = _read("events/DHGE_china_detail_events.txt")
        self.assertIn("is_controlled_by = MEN is_owned_by = MEN", det)

    def test_3_no_floating_harbor_stockpile_and_no_self_autonomy(self) -> None:
        wr = _read("common/scripted_effects/_War_Room_Operations_scripted_effects.txt")
        self.assertNotIn("type = Floating_Harbor_equipment_1", wr)
        self.assertIn("ENG_Building_Floating_Harbours_Flag", wr)

        ax = _read("common/decisions/DHGE_v401_axis_puppets_decisions.txt")
        m_ho = re.search(r"DHGE_v401_handover_axis_puppets\s*=\s*\{.*?DHGE_v401_rel_GER_mbf\s*=", ax, re.S)
        self.assertIsNotNone(m_ho)
        self.assertNotIn("set_autonomy = { target = MBF", m_ho.group(0))
        self.assertIn("save_event_target_as = DHGE_ho_sub", m_ho.group(0))

    def test_4_f4_ger_focus_and_f3_ship_blueprints(self) -> None:
        ger = _read("common/national_focus/GER_focus.txt")
        self.assertIn("continuous_focus_position = { x = 3380 y = 1880 }", ger)

        bp = _read("interface/equipmentdesigner/ships/DHGE_v670_ship_blueprints.gui")
        for arch in (
            "DD_equipment", "CL_equipment", "CA_equipment", "BB_equipment", "BC_equipment",
            "CV_equipment", "CVL_equipment", "CVE_equipment", "SS_equipment", "heavy_submarine",
        ):
            self.assertIn(f'name = "equipment_designer_{arch}"', bp)

        oa = _read("common/on_actions/DHGE_v480_designer_on_actions.txt")
        self.assertIn('log = "DHGE_DESIGNER_INIT domain=ship mtg=yes"', oa)
        self.assertIn('log = "DHGE_DESIGNER_INIT domain=ship mtg=no"', oa)

    def test_5_orthogonal_1941_perf_optimizations(self) -> None:
        cap = _read("common/ai_strategy/DHGE_v670_perf_air_cap.txt")
        self.assertIn("DHGE_v670_air_cap_majors_peace", cap)
        self.assertIn("DHGE_v670_air_cap_majors_wartime", cap)
        self.assertIn("DHGE_v670_air_cap_minors_all", cap)
        self.assertNotIn(">=", cap)
        self.assertNotIn("<=", cap)

        air = _read("common/ai_strategy/_DH_Production_Air.txt")
        self.assertGreaterEqual(air.count("has_deployed_air_force_size"), 20)

        sch = _read("common/scripted_effects/DHGE_v500_scheduler_effects.txt")
        self.assertIn("num_of_factories > 10", sch)
        self.assertIn("num_of_factories < 9", sch)

        gen = _read("common/decisions/GENERIC_decisions.txt")
        self.assertNotIn("target_array = enemies", gen)  # would hide a country that is still justifying

        anx = _read("common/on_actions/DHGE_annexation_on_actions.txt")
        self.assertIn("DHGE_annex_comp_cd", anx)

    def test_6_grad_focus_text_remapping_and_classifier(self) -> None:
        expected = {
            "DHGE_china_collab_focus.txt": ({10, 11, 12}, 3),
            "DHGE_axis_collab_focus.txt": ({16, 17, 18}, 5),
            "DHGE_shared_colonial_modules.txt": ({22, 23, 24}, 7),
            "DHGE_shared_decol_nam.txt": ({22, 23, 24}, 7),
            "DHGE_act2_central_asia_focus.txt": ({16, 17, 18}, 5),
            "DHGE_shared_minor_mil_ind.txt": ({22, 23, 24}, 7),
            "DHGE_naj_focus.txt": ({10, 11, 12}, 3),
            "DHGE_obg_focus.txt": ({16, 17, 18}, 5),
            "DHGE_dominions_focus.txt": ({22, 23, 24}, 7),
            "DHGE_shared_commonwealth.txt": ({22, 23, 24}, 7),
            "DHGE_act2_yalta_egy_focus.txt": ({13, 14, 15}, 4),
        }
        for fname, (allowed_ids, bucket) in expected.items():
            self.assertEqual(grad_mod.classify_region(fname), bucket, fname)
            txt = _read(f"common/national_focus/{fname}")
            found = {int(x) for x in re.findall(r"\bDHGE_v600_grad\.(\d+)\b", txt)}
            self.assertTrue(found, f"No grad events found in {fname}")
            self.assertTrue(found.issubset(allowed_ids), f"{fname} had {found}, expected subset of {allowed_ids}")


if __name__ == "__main__":
    unittest.main()
