"""Political-power accounting across formation decisions and regional events."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_mod as cm


class FormationAndRegionalCosts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.idx = cm._V660Index(cm.PROJECT_ROOT / "mod")
        cls.decisions = {d.key: d for _, cat, d in cls.idx.decisions
                         if cat in {"DHGE_formables_cat", "DHGE_v380_regional_if_cat"}}

    def test_paid_paths_do_not_return_power_even_through_events(self):
        self.assertEqual(len(self.decisions), 76)
        for key, decision in self.decisions.items():
            with self.subTest(key=key):
                fields = cm.children_of(decision)
                self.assertEqual(cm.first_scalar(fields, "fire_only_once"), "yes")
                cost = "100" if key.startswith("DHGE_dec_form_") else "25"
                self.assertEqual(cm.first_scalar(fields, "cost"), cost)
                for phase in ("complete_effect", "remove_effect"):
                    for effect in cm._v660_block(decision, phase):
                        gain, _ = cm._pp_self_flow(self.idx, cm.children_of(effect), frozenset())
                        self.assertEqual(gain, 0)

    def test_formation_keeps_cores_spirit_and_celebration(self):
        for num in range(1, 51):
            key = f"DHGE_dec_form_{num:02}"
            with self.subTest(key=key):
                effect, = cm._v660_block(self.decisions[key], "complete_effect")
                self.assertTrue(cm.first_scalar(cm.children_of(effect), "add_ideas"))
                keys = {n.key for n in cm.walk_nodes(cm.children_of(effect))}
                self.assertTrue(keys & {"add_state_core", "add_core_of"})
                if num <= 30:
                    event, = cm._v660_block(effect, "country_event")
                    eid = cm.first_scalar(cm.children_of(event), "id")
                    self.assertEqual(eid, f"DHGE_form.{num}")
                    option, = cm._v660_block(self.idx.events[eid][1], "option")
                    self.assertEqual(cm.first_scalar(cm.children_of(option), "army_experience"), "25")

    def test_regional_industry_and_unrelated_chronicle(self):
        ids = set()
        for key, decision in self.decisions.items():
            if not key.startswith("DHGE_v380_reg_dec_"):
                continue
            effect, = cm._v660_block(decision, "complete_effect")
            event, = cm._v660_block(effect, "country_event")
            eid = cm.first_scalar(cm.children_of(event), "id")
            ids.add(eid)
            options = {cm.first_scalar(cm.children_of(o), "name"): o
                       for o in cm._v660_block(self.idx.events[eid][1], "option")}
            self.assertEqual(set(options), {f"{eid}.{suffix}" for suffix in "abc"})
            industry = cm.children_of(options[eid + ".b"])
            self.assertEqual(cm.first_scalar(industry, "add_stability"), "0.05")
            self.assertTrue(any(n.key == "type" and n.value == "industrial_complex" for n in cm.walk_nodes(industry)))
        self.assertEqual(ids, {f"DHGE_v380_reg.{i}" for i in range(1, 27)})
        for num, reward in ((101, "25"), (102, "50")):
            option, = cm._v660_block(self.idx.events[f"DHGE_v380_reg.{num}"][1], "option")
            self.assertEqual(cm.first_scalar(cm.children_of(option), "add_political_power"), reward)
