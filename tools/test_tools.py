"""Isolated unit self-tests for all M0-2 DHGE tools.

Uses temporary directories only; never writes to real mod/, baseline/, or DH workshop files.
"""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from build_ai_plan_override import build_ai_override
from build_focus_override import build_override
from check_mod import check_mod
from extract_dh_catalog import extract_catalog
from gen_auto_research import generate_auto_research
from hash_baseline import collect_hashes, compare_baselines
from pdx_parser import check_brace_balance, parse_text


SAMPLE_FOCUS_TREE = (
    "#!gfx:interface\\_Goals.gfx\r\n"
    "focus_tree = {\r\n"
    "\tid = GER_fascist\r\n"
    "\tdefault = no\r\n"
    "\tfocus = {\r\n"
    "\t\tid = GER_Alpha\r\n"
    "\t\ticon = GFX_GER_Alpha\r\n"
    "\t\tcost = 30\r\n"
    "\t\tx = 1\r\n"
    "\t\ty = 0\r\n"
    "\t\tavailable = {\r\n"
    "\t\t\talways = no\r\n"
    "\t\t}\r\n"
    "\t\tcompletion_reward = {\r\n"
    "\t\t\tadd_political_power = 10\r\n"
    "\t\t}\r\n"
    "\t}\r\n"
    "}\r\n"
)


class TestPdxParser(unittest.TestCase):
    def test_brace_balance_ignores_comments_and_strings(self) -> None:
        ok, errs = check_brace_balance('a = { b = "hello { world" # } comment\n}')
        self.assertTrue(ok, errs)

    def test_brace_balance_catches_errors(self) -> None:
        ok, errs = check_brace_balance("a = { b = 1\n")
        self.assertFalse(ok)
        self.assertTrue(any("Unclosed" in e for e in errs))

        ok2, errs2 = check_brace_balance("a = 1 }\n")
        self.assertFalse(ok2)
        self.assertTrue(any("Unexpected closing" in e for e in errs2))

    def test_parse_tree_nodes(self) -> None:
        nodes = parse_text(SAMPLE_FOCUS_TREE)
        self.assertEqual(len(nodes), 1)
        self.assertEqual(nodes[0].key, "focus_tree")


class TestBuildFocusOverride(unittest.TestCase):
    def _setup_dh(self, root: Path) -> tuple[Path, str]:
        dh_dir = root / "dh"
        f = dh_dir / "common" / "national_focus" / "GER_focus.txt"
        f.parent.mkdir(parents=True, exist_ok=True)
        raw = SAMPLE_FOCUS_TREE.encode("utf-8")
        f.write_bytes(raw)
        return dh_dir, hashlib.sha256(raw).hexdigest()

    def test_empty_patches_byte_identical(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            dh_dir, h = self._setup_dh(root)
            patches = root / "patches.json"
            patches.write_text(
                json.dumps(
                    {
                        "source_relpath": "common/national_focus/GER_focus.txt",
                        "expected_sha256": h,
                        "focus_tree_id": "GER_fascist",
                        "patches": [],
                    }
                ),
                encoding="utf-8",
            )
            out = root / "out" / "GER_focus.txt"
            rec_path = root / "receipt.json"
            rec = build_override(dh_dir, patches, out, rec_path)
            self.assertTrue(rec["byte_identical_to_source"])
            self.assertEqual(out.read_bytes(), SAMPLE_FOCUS_TREE.encode("utf-8"))
            self.assertEqual(rec["output_sha256"], h)

    def test_hash_mismatch_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            dh_dir, _ = self._setup_dh(root)
            patches = root / "patches.json"
            patches.write_text(
                json.dumps(
                    {
                        "source_relpath": "common/national_focus/GER_focus.txt",
                        "expected_sha256": "0" * 64,
                        "focus_tree_id": "GER_fascist",
                        "patches": [],
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaises(RuntimeError) as ctx:
                build_override(dh_dir, patches, root / "out.txt", root / "rec.json")
            self.assertIn("SHA-256 mismatch", str(ctx.exception))

    def test_id_addressed_patches_and_crlf(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            dh_dir, h = self._setup_dh(root)
            patches = root / "patches.json"
            patches.write_text(
                json.dumps(
                    {
                        "source_relpath": "common/national_focus/GER_focus.txt",
                        "expected_sha256": h,
                        "focus_tree_id": "GER_fascist",
                        "patches": [
                            {"op": "add_shared_focus", "shared_focus": "DHGE_hist_root"},
                            {
                                "op": "replace_focus_block",
                                "focus_id": "GER_Alpha",
                                "block": "available",
                                "body": "has_country_flag = DHGE_unlocked",
                            },
                            {
                                "op": "append_focus_block",
                                "focus_id": "GER_Alpha",
                                "block": "allow_branch",
                                "body": "NOT = { has_country_flag = DHGE_hide }",
                            },
                            {
                                "op": "append_in_focus_block",
                                "focus_id": "GER_Alpha",
                                "block": "completion_reward",
                                "lines": "set_country_flag = DHGE_done",
                            },
                        ],
                    }
                ),
                encoding="utf-8",
            )
            out = root / "out.txt"
            rec = build_override(dh_dir, patches, out, root / "rec.json")
            self.assertFalse(rec["byte_identical_to_source"])
            self.assertEqual(len(rec["patches_applied"]), 4)
            text = out.read_bytes().decode("utf-8")
            self.assertIn("\tshared_focus = DHGE_hist_root\r\n", text)
            self.assertIn("has_country_flag = DHGE_unlocked", text)
            self.assertIn("allow_branch = {", text)
            self.assertIn("set_country_flag = DHGE_done", text)
            ok, errs = check_brace_balance(text)
            self.assertTrue(ok, errs)


class TestBuildAiPlanOverride(unittest.TestCase):
    SAMPLE_AI_PLAN = (
        "GER_Historical = {\r\n"
        "\tname = \"Germany Historical Behaviour\"\r\n"
        "\tabort = {}\r\n"
        "\tai_national_focuses = {\r\n"
        "\t\tGER_Alpha\r\n"
        "\t\tGER_Beta\r\n"
        "\t}\r\n"
        "}\r\n"
    )

    def test_set_abort_and_insert_focus_after(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            dh = root / "dh"
            src = dh / "common" / "ai_strategy_plans" / "GER.txt"
            src.parent.mkdir(parents=True)
            raw = self.SAMPLE_AI_PLAN.encode("utf-8")
            src.write_bytes(raw)
            h = hashlib.sha256(raw).hexdigest()

            patches = root / "ai_patches.json"
            patches.write_text(
                json.dumps(
                    {
                        "source_relpath": "common/ai_strategy_plans/GER.txt",
                        "expected_sha256": h,
                        "patches": [
                            {"op": "set_abort", "plan_id": "GER_Historical", "body": "has_country_flag = DHGE_ai_override"},
                            {"op": "insert_focus_after", "plan_id": "GER_Historical", "anchor": "GER_Alpha", "focus": "DHGE_hist_one"},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            out = root / "out" / "GER.txt"
            rec_path = root / "ai_receipt.json"
            rec = build_ai_override(dh, patches, out, rec_path)
            self.assertFalse(rec["byte_identical_to_source"])
            self.assertEqual(rec["patch_count"], 2)
            txt = out.read_bytes().decode("utf-8")
            self.assertIn("has_country_flag = DHGE_ai_override", txt)
            self.assertIn("\t\tGER_Alpha\r\n\t\tDHGE_hist_one\r\n\t\tGER_Beta\r\n", txt)
            ok, errs = check_brace_balance(txt)
            self.assertTrue(ok, errs)

            # Verify hash mismatch fails
            patches.write_text(
                json.dumps({"source_relpath": "common/ai_strategy_plans/GER.txt", "expected_sha256": "0" * 64, "patches": []}),
                encoding="utf-8",
            )
            with self.assertRaises(RuntimeError):
                build_ai_override(dh, patches, out, rec_path)


class TestHashBaseline(unittest.TestCase):
    def test_detects_drift(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            dh = root / "dh"
            (dh / "descriptor.mod").parent.mkdir(parents=True, exist_ok=True)
            (dh / "descriptor.mod").write_text('name="DH"\n', encoding="utf-8")
            base = collect_hashes(dh, None, extra_dh_files=["descriptor.mod"])
            cur_same = collect_hashes(dh, None, extra_dh_files=["descriptor.mod"])
            self.assertTrue(compare_baselines(base, cur_same)["ok"])

            (dh / "descriptor.mod").write_text('name="DH v2"\n', encoding="utf-8")
            cur_mod = collect_hashes(dh, None, extra_dh_files=["descriptor.mod"])
            diff = compare_baselines(base, cur_mod)
            self.assertFalse(diff["ok"])
            self.assertEqual(diff["changes"][0]["status"], "modified")


class TestExtractCatalog(unittest.TestCase):
    def test_extracts_defines_techs_units_buildings(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            dh = Path(td)
            (dh / "common" / "defines").mkdir(parents=True)
            (dh / "common" / "defines" / "01_DH.lua").write_text(
                'NDefines.NFocus.FOCUS_POINT_DAYS = 1\nNDefines.NGame.START_DATE = "1933.1.1.12"\n',
                encoding="utf-8",
            )
            (dh / "common" / "technologies").mkdir(parents=True)
            (dh / "common" / "technologies" / "LAND_Infantry.txt").write_text(
                "technologies = {\n"
                "\tTech_A = { start_year = 1933 research_cost = 1.5 XOR = { Tech_Alt } path = { leads_to_tech = Tech_B } }\n"
                "\tTech_Alt = { start_year = 1933 research_cost = 1.5 XOR = { Tech_A } }\n"
                "\tTech_B = { start_year = 1936 research_cost = 2.0 }\n"
                "}\n",
                encoding="utf-8",
            )
            (dh / "common" / "units").mkdir(parents=True)
            (dh / "common" / "units" / "_Regimental_Support.txt").write_text(
                "sub_units = {\n"
                "\trifle_detachment = { group = support categories = { category_regimental_support_battalions } combat_width = 0 }\n"
                "}\n",
                encoding="utf-8",
            )
            (dh / "common" / "buildings").mkdir(parents=True)
            (dh / "common" / "buildings" / "00_buildings.txt").write_text(
                "buildings = {\n"
                "\tindustrial_complex = { base_cost = 4000 level_cap = { shares_slots = yes state_max = 20 } }\n"
                "}\n",
                encoding="utf-8",
            )
            cat = extract_catalog(dh)
            self.assertEqual(cat["defines"]["NDefines.NFocus.FOCUS_POINT_DAYS"], 1)
            self.assertEqual(cat["technologies"]["Tech_A"]["xor"], ["Tech_Alt"])
            self.assertEqual(cat["technologies"]["Tech_B"]["prerequisites"], ["Tech_A"])
            self.assertTrue(cat["sub_units"]["rifle_detachment"]["is_regimental_support"])
            self.assertEqual(cat["buildings"]["industrial_complex"]["base_cost"], 4000)


class TestCheckMod(unittest.TestCase):
    def _create_base_fixture(self, root: Path) -> tuple[Path, Path, Path, Path]:
        dh = root / "dh"
        mod = root / "mod"
        hooks = root / "DH_hooks.md"
        receipt = root / "receipt.json"

        (dh / "common" / "national_focus").mkdir(parents=True)
        (dh / "common" / "national_focus" / "GER_focus.txt").write_bytes(SAMPLE_FOCUS_TREE.encode("utf-8"))
        (dh / "interface").mkdir(parents=True)
        (dh / "interface" / "_Goals.gfx").write_text(
            'spriteTypes = { spriteType = { name = "GFX_GER_Alpha" texturefile = "gfx/interface/goals/a.dds" } }\n',
            encoding="utf-8",
        )
        (dh / "common" / "units").mkdir(parents=True)
        (dh / "common" / "units" / "infantry.txt").write_text(
            "sub_units = {\n\tinfantry = { }\n\tartillery_battalion = { }\n}\n",
            encoding="utf-8",
        )
        (dh / "events").mkdir(parents=True)
        (dh / "events" / "GER_events.txt").write_text(
            "add_namespace = GER_test\ncountry_event = { id = GER_test.1 }\n",
            encoding="utf-8",
        )
        (dh / "common" / "ideas").mkdir(parents=True)
        (dh / "common" / "ideas" / "GER.txt").write_text(
            "ideas = { country = { GER_base_idea = { } } }\n",
            encoding="utf-8",
        )

        (mod / "common" / "national_focus").mkdir(parents=True)
        (mod / "localisation" / "english").mkdir(parents=True)
        (mod / "localisation" / "simp_chinese").mkdir(parents=True)
        (mod / "descriptor.mod").write_text(
            'version="0.0.1"\nname="DH Germany Expanded"\nsupported_version="1.19.*"\n',
            encoding="utf-8",
        )
        (mod / "common" / "national_focus" / "GER_focus.txt").write_bytes(SAMPLE_FOCUS_TREE.encode("utf-8"))
        h = hashlib.sha256(SAMPLE_FOCUS_TREE.encode("utf-8")).hexdigest()
        receipt.write_text(json.dumps({"output_sha256": h}), encoding="utf-8")

        (mod / "common" / "national_focus" / "DHGE_hist_focus.txt").write_text(
            "shared_focus = {\n"
            "\tid = DHGE_hist_one\n"
            "\ticon = GFX_GER_Alpha\n"
            "\tprerequisite = { focus = GER_Alpha }\n"
            "\tcost = 35\n"
            "\tcompletion_reward = {\n"
            "\t\tset_country_flag = DHGE_flag_ok\n"
            "\t\tset_country_flag = SA_Coup\n"
            "\t\tcountry_event = { id = GER_test.1 }\n"
            "\t\tadd_ideas = GER_base_idea\n"
            "\t}\n"
            "}\n",
            encoding="utf-8",
        )
        (mod / "localisation" / "english" / "DHGE_hist_l_english.yml").write_bytes(
            b"\xef\xbb\xbf" + 'l_english:\n DHGE_hist_one:0 "One"\n DHGE_hist_one_desc:0 "Desc"\n'.encode("utf-8")
        )
        (mod / "localisation" / "simp_chinese" / "DHGE_hist_l_simp_chinese.yml").write_bytes(
            b"\xef\xbb\xbf" + 'l_simp_chinese:\n DHGE_hist_one:0 "一"\n DHGE_hist_one_desc:0 "描述"\n'.encode("utf-8")
        )
        hooks.write_text(
            "| 标识 | 类型 | 用途 | DH 来源位置 | 状态 |\n"
            "|---|---|---|---|---|\n"
            "| `SA_Coup` | country_flag | test | events | test |\n",
            encoding="utf-8",
        )
        return mod, dh, hooks, receipt

    def test_clean_mod_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            mod, dh, hooks, receipt = self._create_base_fixture(Path(td))
            res = check_mod(mod, dh, None, hooks, receipt)
            self.assertTrue(res["ok"], res["errors"])

    def test_negative_cases_caught(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            mod, dh, hooks, receipt = self._create_base_fixture(Path(td))
            # Introduce multiple violations at once
            (mod / "localisation" / "simp_chinese" / "DHGE_hist_l_simp_chinese.yml").write_bytes(
                'l_simp_chinese:\n DHGE_hist_one:0 "作者测试"\n'.encode("utf-8")  # missing BOM, missing _desc, forbidden word
            )
            (mod / "common" / "on_actions").mkdir(parents=True)
            (mod / "common" / "on_actions" / "DHGE_bad_on_actions.txt").write_text(
                "on_actions = { on_daily_GER = { effect = { set_country_flag = UNREGISTERED_FLAG } } }\n",
                encoding="utf-8",
            )
            (mod / "common" / "national_focus" / "DHGE_broken_focus.txt").write_text(
                "shared_focus = { id = DHGE_bad icon = GFX_MISSING prerequisite = { focus = NO_SUCH_FOCUS }\n",
                encoding="utf-8",
            )
            res = check_mod(mod, dh, None, hooks, receipt)
            self.assertFalse(res["ok"])
            joined = "\n".join(res["errors"])
            self.assertIn("[bom]", joined)
            self.assertIn("[public-text]", joined)
            self.assertIn("[loc]", joined)
            self.assertIn("[perf]", joined)
            self.assertIn("[prefix]", joined)
            self.assertIn("[braces]", joined)
            self.assertIn("[gfx-ref]", joined)
            self.assertIn("[focus-ref]", joined)

    def test_vanilla_gfx_and_focus_max_x_guardrail(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            mod, dh, hooks, receipt = self._create_base_fixture(root)
            game = root / "game"
            (game / "interface").mkdir(parents=True)
            (game / "interface" / "decisions.gfx").write_text(
                'spriteTypes = { spriteType = { name = "GFX_decision_vanilla_only" texturefile = "x.dds" } }\n',
                encoding="utf-8",
            )
            (mod / "interface").mkdir(parents=True)
            (mod / "interface" / "DHGE_ui.gui").write_text(
                'guiTypes = { containerWindowType = { name = "w" buttonType = { name = "b" spriteType = "GFX_decision_vanilla_only" } } }\n',
                encoding="utf-8",
            )
            res_ok = check_mod(mod, dh, None, hooks, receipt, game_dir=game)
            self.assertTrue(res_ok["ok"], res_ok["errors"])

            # Add an out-of-bounds focus (x=50 relative to GER_Alpha x=1 -> abs_x=51 > 46)
            (mod / "common" / "national_focus" / "DHGE_wide_focus.txt").write_text(
                "shared_focus = { id = DHGE_too_wide icon = GFX_GER_Alpha x = 50 y = 0 relative_position_id = GER_Alpha cost = 10 }\n",
                encoding="utf-8",
            )
            res_bad = check_mod(mod, dh, None, hooks, receipt, game_dir=game)
            self.assertFalse(res_bad["ok"])
            self.assertTrue(any("[focus-layout]" in e for e in res_bad["errors"]), res_bad["errors"])

    def test_forbids_ge_le_operators(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            mod, dh, hooks, receipt = self._create_base_fixture(Path(td))
            (mod / "common" / "scripted_triggers").mkdir(parents=True)
            (mod / "common" / "scripted_triggers" / "DHGE_op_ok.txt").write_text(
                "# comment with >= and <= is allowed\n"
                "DHGE_ok_trigger = {\n"
                "\tcheck_variable = { var = DHGE_x value = 1 compare = greater_than_or_equals }\n"
                "\tcheck_variable = { var = DHGE_x value = 5 compare = less_than_or_equals }\n"
                "}\n",
                encoding="utf-8",
            )
            res_ok = check_mod(mod, dh, None, hooks, receipt)
            self.assertTrue(res_ok["ok"], res_ok["errors"])

            (mod / "common" / "scripted_triggers" / "DHGE_op_bad.txt").write_text(
                "DHGE_bad_trigger = {\n"
                "\tcheck_variable = { DHGE_x >= 1 }\n"
                "\tcheck_variable = { DHGE_y <= 2 }\n"
                "}\n",
                encoding="utf-8",
            )
            res_bad = check_mod(mod, dh, None, hooks, receipt)
            self.assertFalse(res_bad["ok"])
            syntax_errs = [e for e in res_bad["errors"] if "[syntax]" in e]
            self.assertEqual(len(syntax_errs), 2, res_bad["errors"])

    def test_warns_on_state_var_gt_zero(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            mod, dh, hooks, receipt = self._create_base_fixture(Path(td))
            (mod / "common" / "scripted_triggers").mkdir(parents=True)
            (mod / "common" / "scripted_triggers" / "DHGE_state_ok.txt").write_text(
                "DHGE_state_ok_trigger = {\n"
                "\tNOT = { check_variable = { DHGE_picked_state = 0 } }\n"
                "}\n",
                encoding="utf-8",
            )
            res_ok = check_mod(mod, dh, None, hooks, receipt)
            self.assertTrue(res_ok["ok"], res_ok["errors"])
            self.assertEqual(res_ok["warnings"], [])

            (mod / "common" / "scripted_triggers" / "DHGE_state_warn.txt").write_text(
                "DHGE_state_warn_trigger = {\n"
                "\tcheck_variable = { DHGE_picked_state > 0 }\n"
                "\tcheck_variable = { var = DHGE_other_state value = 0 compare = greater_than }\n"
                "}\n",
                encoding="utf-8",
            )
            res_w = check_mod(mod, dh, None, hooks, receipt)
            self.assertTrue(res_w["ok"], res_w["errors"])
            st_warns = [w for w in res_w["warnings"] if "[state-var]" in w]
            self.assertEqual(len(st_warns), 2, res_w["warnings"])

    def test_gui_log_error_and_loc_at_warning(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            mod, dh, hooks, receipt = self._create_base_fixture(Path(td))
            (mod / "common" / "scripted_guis").mkdir(parents=True)
            (mod / "common" / "scripted_guis" / "DHGE_bad_gui.txt").write_text(
                "scripted_gui = {\n"
                "\tDHGE_w = {\n"
                "\t\tcontext_type = player_context\n"
                "\t\twindow_name = \"DHGE_w\"\n"
                "\t\teffects = {\n"
                "\t\t\tbtn_click = {\n"
                "\t\t\t\tset_variable = { DHGE_open = 1 }\n"
                "\t\t\t\tlog = \"broken\"\n"
                "\t\t\t}\n"
                "\t\t}\n"
                "\t}\n"
                "}\n",
                encoding="utf-8",
            )
            (mod / "localisation" / "english" / "DHGE_at_l_english.yml").write_bytes(
                b"\xef\xbb\xbf"
                + 'l_english:\n DHGE_AT_OK:0 "Flag @GER ok"\n DHGE_AT_BAD:0 "Civ @ Berlin"\n'.encode("utf-8")
            )
            (mod / "localisation" / "simp_chinese" / "DHGE_at_l_simp_chinese.yml").write_bytes(
                b"\xef\xbb\xbf"
                + 'l_simp_chinese:\n DHGE_AT_OK:0 "国旗 @GER 正常"\n DHGE_AT_BAD:0 "民工 @ 柏林"\n'.encode("utf-8")
            )
            res = check_mod(mod, dh, None, hooks, receipt)
            self.assertFalse(res["ok"])
            self.assertEqual(len([e for e in res["errors"] if "[gui-log]" in e]), 1, res["errors"])
            self.assertEqual(len([w for w in res["warnings"] if "[loc-at]" in w]), 2, res["warnings"])

    def test_rejects_invalid_scope_iterator(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            mod, dh, hooks, receipt = self._create_base_fixture(Path(td))
            (mod / "common" / "scripted_triggers").mkdir(parents=True)
            (mod / "common" / "scripted_triggers" / "DHGE_scope_ok.txt").write_text(
                "DHGE_scope_ok_trigger = {\n"
                "\tany_owned_state = { is_controlled_by = ROOT }\n"
                "}\n",
                encoding="utf-8",
            )
            res_ok = check_mod(mod, dh, None, hooks, receipt)
            self.assertTrue(res_ok["ok"], res_ok["errors"])

            (mod / "common" / "scripted_triggers" / "DHGE_scope_bad.txt").write_text(
                "DHGE_scope_bad_trigger = {\n"
                "\tany_owned_controlled_state = { is_core_of = ROOT }\n"
                "}\n",
                encoding="utf-8",
            )
            res_bad = check_mod(mod, dh, None, hooks, receipt)
            self.assertFalse(res_bad["ok"])
            self.assertEqual(len([e for e in res_bad["errors"] if "[scope]" in e]), 1, res_bad["errors"])


class TestGenAutoResearch(unittest.TestCase):
    def test_generates_and_skips_xor_and_hidden(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cat_path = root / "cat.json"
            cat_path.write_text(
                json.dumps(
                    {
                        "technologies": {
                            "Tech_Ind": {
                                "id": "Tech_Ind",
                                "file": "Industry_And_Resources.txt",
                                "is_hidden_file": False,
                                "start_year": 1935,
                                "research_cost": 2.0,
                                "xor": [],
                                "has_allow_block": False,
                            },
                            "Tech_XorA": {
                                "id": "Tech_XorA",
                                "file": "Industry_And_Resources.txt",
                                "is_hidden_file": False,
                                "start_year": 1935,
                                "research_cost": 2.0,
                                "xor": ["Tech_XorB"],
                                "has_allow_block": False,
                            },
                            "Tech_Hidden": {
                                "id": "Tech_Hidden",
                                "file": "_Hidden_Tech.txt",
                                "is_hidden_file": True,
                                "start_year": 1935,
                                "research_cost": 1.0,
                                "xor": [],
                                "has_allow_block": False,
                            },
                        }
                    }
                ),
                encoding="utf-8",
            )
            eff = root / "eff.txt"
            loc = root / "loc.txt"
            man = root / "man.json"
            res = generate_auto_research(cat_path, eff, loc, man)
            self.assertEqual(res["stats"]["eligible"], 1)
            self.assertEqual(res["stats"]["skipped_xor"], 1)
            self.assertEqual(res["stats"]["skipped_hidden"], 1)
            eff_txt = eff.read_text(encoding="utf-8")
            self.assertIn("Tech_Ind", eff_txt)
            self.assertNotIn("Tech_XorA", eff_txt)
            self.assertNotIn("Tech_Hidden", eff_txt)
            self.assertIn("compare = greater_than_or_equals", eff_txt)
            self.assertIn("compare = less_than_or_equals", eff_txt)
            for line in eff_txt.splitlines():
                code_part = line.split("#", 1)[0]
                self.assertNotIn(">=", code_part)
                self.assertNotIn("<=", code_part)
            loc_txt = loc.read_text(encoding="utf-8")
            self.assertIn('localization_key = "Tech_Ind"', loc_txt)


class TestV11GuardrailsAndHistory(unittest.TestCase):
    def test_v11_engine_guardrails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tc = TestCheckMod()
            mod, dh, hooks, receipt = tc._create_base_fixture(Path(td))
            (dh / "interface" / "_Techs.gfx").write_text(
                'spriteTypes = { spriteType = { name = "GFX_GER_APC_1941_medium" texturefile = "gfx/interface/technologies/apc.dds" } }\n',
                encoding="utf-8",
            )
            (mod / "common" / "national_focus" / "DHGE_bad_icon_focus.txt").write_text(
                "shared_focus = { id = DHGE_bad_ico icon = GFX_GER_APC_1941_medium cost = 10 completion_reward = { } }\n",
                encoding="utf-8",
            )
            (mod / "common" / "scripted_effects").mkdir(parents=True)
            (mod / "common" / "scripted_effects" / "DHGE_bad_v11_effects.txt").write_text(
                'DHGE_bad_v11_effect = {\n'
                '\tset_autonomy = { target = POL autonomous_state = DHGE_test }\n'
                '\trecruit_character = DHGE_test_char\n'
                '\tif = { limit = { any_character = { is_character = DHGE_test_char } } add_political_power = 1 }\n'
                '\tdivision_template = { name = "Bad" regiments = { artillery_brigade = { x = 0 y = 0 } } }\n'
                '\tcreate_unit = { division = "name = "1. Bad" division_template = "Bad"" owner = ROOT }\n'
                '}\n',
                encoding="utf-8",
            )
            res = check_mod(mod, dh, None, hooks, receipt)
            self.assertFalse(res["ok"])
            joined = "\n".join(res["errors"])
            self.assertIn("[focus-icon-type]", joined)
            self.assertIn("[set-autonomy]", joined)
            self.assertIn("[recruit-runtime]", joined)
            self.assertIn("[is-character]", joined)
            self.assertIn("[subunit]", joined)
            self.assertIn("[create-unit-quote]", joined)

    def test_gfx_texture_file_existence(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tc = TestCheckMod()
            mod, dh, hooks, receipt = tc._create_base_fixture(Path(td))
            (mod / "interface").mkdir(parents=True)
            (mod / "interface" / "DHGE_missing_tex.gfx").write_text(
                'spriteTypes = { spriteType = { name = "GFX_DHGE_broken_pic" texturefile = "gfx/event_pictures/does_not_exist.png" } }\n',
                encoding="utf-8",
            )
            res = check_mod(mod, dh, None, hooks, receipt)
            self.assertFalse(res["ok"])
            self.assertTrue(any("[gfx-tex]" in e for e in res["errors"]), res["errors"])

    def test_brand_name_and_char_small_face_guardrails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tc = TestCheckMod()
            mod, dh, hooks, receipt = tc._create_base_fixture(Path(td))
            (mod / "localisation" / "english" / "DHGE_brand_l_english.yml").write_bytes(
                b"\xef\xbb\xbf" + 'l_english:\n DHGE_b:0 "Darkest Hour Redux Title"\n'.encode("utf-8")
            )
            (mod / "localisation" / "simp_chinese" / "DHGE_brand_l_simp_chinese.yml").write_bytes(
                b"\xef\xbb\xbf" + 'l_simp_chinese:\n DHGE_b:0 "Darkest Hour Redux 标题"\n'.encode("utf-8")
            )
            (mod / "common" / "characters").mkdir(parents=True)
            (mod / "common" / "characters" / "DHGE_face_characters.txt").write_text(
                'characters = { DHGE_SOV_Leon_Trotsky = { portraits = { army = { small = "GFX_idea_Wrong_Person" } } } }\n',
                encoding="utf-8",
            )
            res = check_mod(mod, dh, None, hooks, receipt)
            self.assertFalse(res["ok"])
            self.assertTrue(any("[brand-name]" in e for e in res["errors"]), res["errors"])
            self.assertTrue(any("[char-small-face]" in w for w in res["warnings"]), res["warnings"])

    def test_v301_regression_guards(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tc = TestCheckMod()
            mod, dh, hooks, receipt = tc._create_base_fixture(Path(td))
            # 1. Bare army_experience inside trigger block
            (mod / "common" / "national_focus" / "DHGE_exp_trig_focus.txt").write_text(
                "shared_focus = { id = DHGE_bad_exp icon = GFX_GER_Alpha cost = 10 available = { army_experience > 25 } completion_reward = { army_experience = 10 } }\n",
                encoding="utf-8",
            )
            # 2. Invalid dynamic equipment token
            (mod / "common" / "scripted_effects").mkdir(parents=True, exist_ok=True)
            (mod / "common" / "scripted_effects" / "DHGE_bad_dyn_tok.txt").write_text(
                "DHGE_bad_tok_eff = { if = { limit = { check_variable = { num_equipment@fighter_equipment < 10 } } } }\n",
                encoding="utf-8",
            )
            # 3. Duplicate naval goal objective_type colliding with DH
            (dh / "common" / "ai_navy" / "goals").mkdir(parents=True, exist_ok=True)
            (dh / "common" / "ai_navy" / "goals" / "goals_base.txt").write_text(
                "dh_convoy_goal = { objective_type = convoy_protection }\n",
                encoding="utf-8",
            )
            (mod / "common" / "ai_navy" / "goals").mkdir(parents=True, exist_ok=True)
            (mod / "common" / "ai_navy" / "goals" / "DHGE_dup_naval.txt").write_text(
                "dhge_dup_goal = { objective_type = convoy_protection }\n",
                encoding="utf-8",
            )
            # 4. Latin-only Bebas_Neue font on dh_version_label
            (mod / "interface").mkdir(parents=True, exist_ok=True)
            (mod / "interface" / "frontendmainview.gui").write_text(
                'guiTypes = { instantTextBoxType = { name = "dh_version_label" text = "DHGE_MENU_VERSION" font = "Bebas_Neue_20" } }\n',
                encoding="utf-8",
            )
            res = check_mod(mod, dh, None, hooks, receipt)
            self.assertFalse(res["ok"])
            joined = "\n".join(res["errors"])
            self.assertIn("[exp-trigger]", joined)
            self.assertIn("[dyn-token-oos]", joined)
            self.assertIn("[naval-goal-dup]", joined)
            self.assertIn("[cjk-font]", joined)

    def test_v302_ctd_and_focus_guards(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tc = TestCheckMod()
            mod, dh, hooks, receipt = tc._create_base_fixture(Path(td))
            (mod / "common" / "scripted_effects").mkdir(parents=True, exist_ok=True)
            (mod / "common" / "scripted_effects" / "DHGE_bad_trade.txt").write_text(
                "DHGE_bad_trade_eff = { create_import = { resource = steel factories = 1 exporter = SWE } }\n",
                encoding="utf-8",
            )
            (mod / "interface").mkdir(parents=True, exist_ok=True)
            (mod / "interface" / "DHGE_bad_modal.gui").write_text(
                'guiTypes = { containerWindowType = { name = "DHGE_m" click_to_front = yes } }\n',
                encoding="utf-8",
            )
            res = check_mod(mod, dh, None, hooks, receipt)
            self.assertFalse(res["ok"])
            joined = "\n".join(res["errors"])
            self.assertIn("[create-import-ctd]", joined)
            self.assertIn("[click-to-front]", joined)

    def test_v303_ai_template_locked_tags_guard(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tc = TestCheckMod()
            mod, dh, hooks, receipt = tc._create_base_fixture(Path(td))
            (mod / "common" / "ai_templates").mkdir(parents=True, exist_ok=True)
            (mod / "common" / "ai_templates" / "DHGE_ai_templates.txt").write_text(
                "DHGE_Infantry_Standard = { blocked_for = { GER ENG } role = infantry }\n",
                encoding="utf-8",
            )
            res = check_mod(mod, dh, None, hooks, receipt)
            self.assertFalse(res["ok"])
            self.assertTrue(any("[ai-tpl-lock]" in e for e in res["errors"]), res["errors"])

    def test_v303_focus_historical_and_art_guards(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tc = TestCheckMod()
            mod, dh, hooks, receipt = tc._create_base_fixture(Path(td))
            (mod / "common" / "national_focus" / "DHGE_test_tree_focus.txt").write_text(
                "focus_tree = {\n"
                "\tid = DHGE_test_tree\n"
                "\tcountry = { factor = 0 }\n"
                "\tfocus = { id = DHGE_t_a icon = GFX_DHGE_goal_industry_01 x = 0 y = 1 cost = 7 mutually_exclusive = { focus = DHGE_t_b } ai_will_do = { factor = 10 } completion_reward = { } }\n"
                "\tfocus = { id = DHGE_t_b icon = GFX_GER_Alpha x = 2 y = 1 cost = 28 mutually_exclusive = { focus = DHGE_t_a } ai_will_do = { factor = 10 } completion_reward = { } }\n"
                "}\n",
                encoding="utf-8",
            )
            res = check_mod(mod, dh, None, hooks, receipt)
            self.assertFalse(res["ok"])
            joined = "\n".join(res["errors"])
            self.assertIn("[focus-icon-art]", joined)
            self.assertIn("[focus-cost-guard]", joined)
            self.assertIn("[hist-path-guard]", joined)

    def test_v304_idea_icon_and_template_hygiene_guards(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tc = TestCheckMod()
            mod, dh, hooks, receipt = tc._create_base_fixture(Path(td))
            (mod / "common" / "ideas").mkdir(parents=True, exist_ok=True)
            (mod / "common" / "ideas" / "DHGE_bad_ideas.txt").write_text(
                "ideas = {\n"
                "\tcountry = {\n"
                "\t\tDHGE_missing_pic_idea = { modifier = { stability_factor = 0.01 } }\n"
                "\t\tDHGE_double_prefix_idea = { picture = GFX_idea_generic_foo modifier = { stability_factor = 0.01 } }\n"
                "\t}\n"
                "}\n",
                encoding="utf-8",
            )
            (mod / "common" / "ai_templates").mkdir(parents=True, exist_ok=True)
            (mod / "common" / "ai_templates" / "_DH_Generic.txt").write_text(
                "Bad_Tpl = { sub = { target_template = { support = { engineer = 1 mot_recon = 1 recon = 1 artillery_battery = 1 anti_air_battery = 1 logistics_company = 1 } } } }\n",
                encoding="utf-8",
            )
            res = check_mod(mod, dh, None, hooks, receipt)
            self.assertFalse(res["ok"])
            joined = "\n".join(res["errors"])
            self.assertIn("[idea-icon-guard]", joined)
            self.assertIn("[ai-tpl-dup-recon]", joined)
            self.assertIn("[ai-tpl-sup-cap]", joined)

    def test_v100_release_guards(self) -> None:
        from PIL import Image

        with tempfile.TemporaryDirectory() as td:
            tc = TestCheckMod()
            mod, dh, hooks, receipt = tc._create_base_fixture(Path(td))
            # 1. Shrunk available_for in overridden ai_templates
            (dh / "common" / "ai_templates").mkdir(parents=True, exist_ok=True)
            (dh / "common" / "ai_templates" / "_DH_Generic.txt").write_text(
                "Infantry_Generic = { available_for = { GER SOV ENG } }\n",
                encoding="utf-8",
            )
            (mod / "common" / "ai_templates").mkdir(parents=True, exist_ok=True)
            (mod / "common" / "ai_templates" / "_DH_Generic.txt").write_text(
                "Infantry_Generic = { available_for = { GER } }\n",
                encoding="utf-8",
            )
            # 2. Frozen dirty scripted_gui
            (mod / "common" / "scripted_guis").mkdir(parents=True, exist_ok=True)
            (mod / "common" / "scripted_guis" / "DHGE_frozen.txt").write_text(
                "scripted_gui = {\n"
                "\tDHGE_frozen_win = {\n"
                "\t\tcontext_type = player_context\n"
                "\t\twindow_name = \"DHGE_frozen_win\"\n"
                "\t\tdirty = DHGE_frozen_dirty\n"
                "\t\teffects = { btn_click = { set_variable = { other_var = 2 } } }\n"
                "\t}\n"
                "}\n",
                encoding="utf-8",
            )
            # 3. Forbidden DH external link
            (mod / "interface").mkdir(parents=True, exist_ok=True)
            (mod / "interface" / "frontendgamesetupview.gui").write_text(
                'guiTypes = { buttonType = { name = "x" web_link = "https://darkest-hour-hoi-iv.fandom.com/wiki/Test" } }\n',
                encoding="utf-8",
            )
            # 4. Flat 2-color spirit PNG
            (mod / "gfx" / "interface" / "ideas").mkdir(parents=True, exist_ok=True)
            im = Image.new("RGB", (60, 68), (40, 60, 90))
            im.save(mod / "gfx" / "interface" / "ideas" / "DHGE_idea_flat_test.png")
            # 5. Stale version/brand text in localisation
            (mod / "localisation" / "english" / "DHGE_stale_l_english.yml").write_text(
                '\ufeffl_english:\n DHGE_STALE:0 "DHSD v3.0.4 10 Majors"\n',
                encoding="utf-8",
            )
            (mod / "localisation" / "simp_chinese" / "DHGE_stale_l_simp_chinese.yml").write_text(
                '\ufeffl_simp_chinese:\n DHGE_STALE:0 "DHSD v3.0.4 十大主要"\n',
                encoding="utf-8",
            )
            res = check_mod(mod, dh, None, hooks, receipt)
            self.assertFalse(res["ok"])
            joined = "\n".join(res["errors"])
            self.assertIn("[ai-tpl-available-for-guard]", joined)
            self.assertIn("[sgui-dirty-guard]", joined)
            self.assertIn("[frontend-weblink-guard]", joined)
            self.assertIn("[icon-flat-guard]", joined)
            self.assertIn("[loc-stale-guard]", joined)


    def test_tag_collision_guard(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tc = TestCheckMod()
            mod, dh, hooks, receipt = tc._create_base_fixture(Path(td))
            (dh / "common" / "country_tags").mkdir(parents=True, exist_ok=True)
            (dh / "common" / "country_tags" / "00_countries.txt").write_text(
                'RCG = "countries/African.txt"\n', encoding="utf-8"
            )
            (dh / "common" / "country_tag_aliases").mkdir(parents=True, exist_ok=True)
            (dh / "common" / "country_tag_aliases" / "tag_aliases.txt").write_text(
                "RNG = { original_tag = CHI has_cosmetic_tag = RNG }\n", encoding="utf-8"
            )
            (mod / "common" / "country_tags").mkdir(parents=True, exist_ok=True)
            (mod / "common" / "country_tags" / "DHGE_tags.txt").write_text(
                'RCG = "countries/DHGE_RCG.txt"\nRNG = "countries/DHGE_RNG.txt"\n', encoding="utf-8"
            )
            (mod / "common" / "national_focus").mkdir(parents=True, exist_ok=True)
            (mod / "common" / "national_focus" / "DHGE_dominions_focus.txt").write_text(
                "focus_tree = { id = DHGE_dom country = { modifier = { tag = NEA } } }\n", encoding="utf-8"
            )
            res = check_mod(mod, dh, None, hooks, receipt)
            self.assertFalse(res["ok"])
            joined = "\n".join(res["errors"])
            self.assertIn("[tag-collision-guard]", joined)
            self.assertIn("RCG", joined)
            self.assertIn("RNG", joined)
            self.assertIn("NEA", joined)

if __name__ == "__main__":
    unittest.main(verbosity=2)
