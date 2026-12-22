"""Bookmark isolation for wartime decisions and shared historical timing."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_mod as cm


class DecisionTiming(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        idx = cm._V660Index(cm.PROJECT_ROOT / "mod")
        cls.decisions = {d.key: d for _, _, d in idx.decisions}
        cls.categories = {key: cat for key, (_, cat) in idx.categories.items()}

    def test_wartime_categories(self):
        for key in ("GER_Alpenfestung_category", "DHGE_v320_raids_cat"):
            visible, = cm._v660_block(self.categories[key], "visible")
            self.assertEqual(cm.first_scalar(cm.children_of(visible), "DHGE_act1_live"), "yes", key)

    def test_wartime_decisions(self):
        for key in (
            "GER_Fall_Anton", "GER_Dobruja_Question", "GER_Operation_Panzerfaust",
            "DHGE_v301_case_anton_full_occ", "DHGE_v301_operation_safari_den",
            "DHGE_v320_rnr_quisling_1942", "DHGE_v320_alb_ger_1943", "DHGE_v320_belarus_rada_dec",
            "DHGE_v320_konr_prague_manifesto", "DHGE_v320_dei_sukarno_peta",
            "DHGE_v330_op_countenance_iran", "DHGE_v330_op_fork_iceland",
            "DHGE_v330_fra_cfln_to_gprf", "DHGE_v330_ssr_un_triple_seat",
            "DHGE_chi_burma_hump_supply_lift", "DHGE_sov_launch_bagration_prep",
            "DHGE_prc_hundred_regiments_sabotage", "SOV_Baltic_Basing_Rights",
            "SOV_Demand_Bessarabia", "SOV_Demand_Karjala",
            "SOV_Occupy_Estonia_And_Latvia", "SOV_Occupy_Lithuania",
        ):
            with self.subTest(key=key):
                visible, = cm._v660_block(self.decisions[key], "visible")
                self.assertEqual(cm.first_scalar(cm.children_of(visible), "DHGE_act1_live"), "yes")

    def test_shared_dates_and_early_exceptions(self):
        for key, date, exception in (
            ("ENG_Emirate_of_Cyrenaica", "1949.3.1", "has_war_with"),
            ("ENG_Unification_of_Libya", "1951.12.24", "has_war_with"),
            ("SOV_Grant_Korean_Independence", "1948.9.9", "has_war_with"),
            ("USA_Grant_Korean_Independence", "1948.8.15", "any_country"),
            ("SOV_Establish_the_DDR", "1949.10.7", "has_global_flag"),
            ("SOV_Oust_the_King_of_Romania", "1947.12.30", "has_war_with"),
            ("GER_Operation_Panzerfaust", "1944.10.15", "HUN"),
        ):
            with self.subTest(key=key):
                d = self.decisions[key]
                available, = cm._v660_block(d, "available")
                gate, = cm._v660_block(available, "OR")
                self.assertIn(exception, [n.key for n in cm.children_of(gate)])
                dates = [(n.op, n.value) for n in cm.walk_nodes([gate]) if n.key == "date"]
                self.assertEqual(dates, [(">", date)])
                weight, = cm._v660_block(d, "ai_will_do")
                self.assertEqual([n.value for n in cm.children_of(weight)], ["500" if key.startswith("GER_") else "100"])

    def test_postwar_policies_not_suppressed(self):
        for key in ("DHGE_postwar_demob_dividend_dec", "DHGE_col_initiate_decolonization",
                    "DHGE_v270_am_postwar_disarmament", "DHGE_v470_bretton_woods_dec"):
            visible, = cm._v660_block(self.decisions[key], "visible")
            self.assertIsNone(cm.first_scalar(cm.children_of(visible), "DHGE_act1_live"), key)
