"""Paid Cold War decisions, purchase-vs-focus rewards and the space-race GUI."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_mod as cm


class ColdWarPayment(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.idx = cm._V660Index(cm.PROJECT_ROOT / "mod")
        cls.decisions = {d.key: d for _, _, d in cls.idx.decisions}

    def test_paid_decision_paths_including_delayed_events(self):
        for name, price in {
            "act2_space_satellite_dec": 50, "act2_space_lunar_dec": 80,
            "act2_hotline_arms_limitation_dec": 45, "v340_alt_coldwar_entry": 35,
            "v340_indochina_geneva_1954": 35, "v340_cuban_missile_crisis": 30,
            "v470_bretton_woods_dec": 45, "v550_coin_civic_action_dec": 35,
            "v550_coin_airmobile_sweep_dec": 25, "v550_ssbn_deterrent_patrol_dec": 50,
            "v550_abm_phased_array_dec": 55, "v550_decol_full_sovereignty_dec": 35,
        }.items():
            with self.subTest(name=name):
                decision = self.decisions["DHGE_" + name]
                self.assertEqual(cm.first_scalar(cm.children_of(decision), "cost"), str(price))
                block, = cm._v660_block(decision, "complete_effect")
                gain, _ = cm._pp_self_flow(self.idx, cm.children_of(block), frozenset())
                self.assertEqual(gain, price)

    def test_satellite_event_keeps_focus_and_decision_distinct(self):
        def event(number):
            fp, node = self.idx.events[f"DHGE_act2_global.{number}"]
            return self.idx.slice(fp, node)
        original = event(92)
        self.assertIn("add_political_power = 65", original)
        self.assertEqual(original.replace("id = DHGE_act2_global.92", "id = DHGE_act2_global.145")
                         .replace("add_political_power = 65", "add_political_power = 50"), event(145))
        focus = (self.idx.mod_dir / "common/national_focus/DHGE_act2_tofa_focus.txt").read_text(encoding="utf-8-sig")
        self.assertIn("id = DHGE_act2_global.92 days = 1", focus)
        self.assertIn("id = DHGE_act2_global.96 days = 1", focus)
        self.assertIn("add_political_power = 45", event(96))

    def test_launch_postures_including_follow_up(self):
        attempt = self.idx.scripted_effects["DHGE_v290_space_attempt_launch_effect"]
        outer, = cm._v660_block(attempt, "if")
        arms = [n for n in cm.children_of(outer) if n.key in ("if", "else_if", "else")]
        self.assertEqual(len(arms), 3)
        for arm, cost, odds, refund in zip(arms, (50, 20, 35), (90, 55, 75), (40, 20, 35)):
            with self.subTest(cost=cost):
                self.assertEqual(cm.first_scalar(cm.children_of(arm), "add_political_power"), str(-cost))
                roll, = cm._v660_block(arm, "random_list")
                success, = cm._v660_block(roll, str(odds))
                gain, _ = cm._pp_self_flow(self.idx, cm.children_of(success), frozenset())
                self.assertEqual(gain, refund)
                self.assertLessEqual(gain, cost)
        items = cm._v660_pp_refund_items(self.idx)
        self.assertNotIn("button DHGE_cw_space_launch_btn_click", items)
        self.assertNotIn("decision DHGE_v290_space_launch_dec", items)

    def test_free_mefo_completion_is_not_a_purchase(self):
        mission = self.decisions["DHGE_v470_mefo_maturity_mission"]
        self.assertNotIn("cost", [n.key for n in cm.children_of(mission)])
        complete, = cm._v660_block(mission, "complete_effect")
        self.assertEqual(cm.first_scalar(cm.children_of(complete), "add_political_power"), "45")
