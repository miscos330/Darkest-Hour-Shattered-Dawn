"""Cover the effective tree, persisted research IDs and all generated consumers."""
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest

from tools import gen_auto_research as gen
from tools.extract_dh_catalog import extract_technologies


ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / "mod"
SEED = ROOT / "baseline/dh_catalog.json"
EFFECTS = MOD / "common/scripted_effects/DHGE_auto_research_gen_effects.txt"
LABELS = MOD / "common/scripted_localisation/DHGE_auto_research_gen_loc.txt"


class AutoResearchCatalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((ROOT / "baseline/auto_research_manifest.json").read_bytes())
        cls.rows = cls.manifest["techs"]
        cls.effects = EFFECTS.read_text("utf8")

    def test_generated_outputs_match_active_tree(self):
        with TemporaryDirectory() as work:
            effects, labels, manifest = (Path(work) / f for f in ("effects.txt", "labels.txt", "manifest.json"))
            generated = gen.generate_auto_research(SEED, effects, labels, manifest)
            for key in ("techs", "stats"):
                self.assertEqual(generated[key], self.manifest[key])
            self.assertEqual(effects.read_text("utf8"), self.effects)
            self.assertEqual(labels.read_text("utf8"), LABELS.read_text("utf8"))

    def test_exceptions_and_persisted_ids(self):
        active = extract_technologies(MOD)
        ids = {r["tech_id"]: r["num_id"] for r in self.rows}
        hidden = {tid for tid, info in active.items() if info["is_hidden_file"]}
        self.assertEqual(len(hidden), 25)
        self.assertTrue(active["Mountain_Gun"]["has_allow_block"])
        self.assertEqual(set(active) - hidden - {"Mountain_Gun"}, set(ids))
        self.assertEqual(sorted(ids.values()), list(range(1, 779)))
        original, _ = gen.select_eligible_techs(json.loads(SEED.read_bytes()))
        self.assertEqual(len(original), 766)
        for row in original:
            self.assertEqual(ids[row["tech_id"]], row["num_id"], row["tech_id"])
        gen4 = [r for r in self.rows if r["file"] == "DHGE_v600_gen4_techs.txt"]
        self.assertEqual([r["num_id"] for r in gen4], list(range(767, 779)))
        self.assertEqual([r["domain"] for r in gen4], [2, 3, 4, 5, 5, 6, 8, 9, 10, 10, 11, 11])
        for row in gen4:
            tid = row["tech_id"]
            self.assertEqual(row["start_year"], active[tid]["start_year"])
            self.assertTrue(active[tid]["prerequisites"])
            self.assertFalse(set(active[tid]["prerequisites"]) - ids.keys())

    def test_grants_conflicts_and_nationally_neutral_names(self):
        labels = LABELS.read_text("utf8")
        for row in self.rows:
            tid, num = row["tech_id"], row["num_id"]
            self.assertIn(f"DHGE_ar_gid = {num} }} }} set_technology = {{ {tid} = 1 popup = no }}", self.effects)
            self.assertIn(f"DHGE_ar_cid = {num} }} }} if = {{ limit = {{ OR = {{ has_tech = {tid} "
                          f"is_researching_technology = {tid} }}", self.effects)
            self.assertEqual(row["loc_key"], tid)
            self.assertEqual(labels.count(f'= {num} }} }} localization_key = "{tid}"'), 6, tid)

    def test_picker_guards(self):
        normal, ahead = self.effects.split("DHGE_ar_pick_ahead1 = {")
        rows = {r["tech_id"]: r for r in self.rows}
        for text, is_ahead in ((normal, False), (ahead, True)):
            picked = []
            for line in text.splitlines():
                if "can_research = " not in line:
                    continue
                tid = re.search(r"can_research = (\w+)", line)[1]
                picked.append(tid)
                row = rows[tid]
                year, num = row["start_year"], row["num_id"]
                for slot in range(1, 5):
                    self.assertIn(f"NOT = {{ check_variable = {{ DHGE_ar_x{slot} = {num} }} }}", line)
                if is_ahead:
                    self.assertIn(f"date > {year - 2}.12.31 date < {year}.1.1 ", line)
                elif year > 1930:
                    self.assertIn(f"DHGE_ar_yr_cap > {year - 1} ", line)
            expected = [tid for tid, r in rows.items()
                        if not is_ahead or (r["allow_ahead1"] and r["start_year"] >= 1935)]
            self.assertCountEqual(picked, expected)
