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
from build_standalone_release import build_standalone, collect_live_mod_stats
from check_mod import check_mod
from extract_dh_catalog import extract_catalog
from gen_auto_research import generate_auto_research
from hash_baseline import collect_hashes, compare_baselines, hash_file, verify_against_standalone_fallback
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
                "\tfocus = { id = DHGE_t_a icon = GFX_DHGE_goal_industry_01 x = 0 y = 1 cost = 5 mutually_exclusive = { focus = DHGE_t_b } ai_will_do = { factor = 10 } completion_reward = { } }\n"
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
                "Bad_Tpl = { sub = { target_template = { support = { engineer = 1 mot_recon = 1 recon = 1 artillery_battery = 1 anti_air_battery = 1 anti_tank_company = 1 logistics_company = 1 field_hospital = 1 signal_company = 1 maintenance_company = 1 military_police = 1 } } } }\n",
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
                '\ufeffl_english:\n DHGE_STALE:0 "DHSD v3.0.1 10 Majors"\n',
                encoding="utf-8",
            )
            (mod / "localisation" / "simp_chinese" / "DHGE_stale_l_simp_chinese.yml").write_text(
                '\ufeffl_simp_chinese:\n DHGE_STALE:0 "DHSD v3.0.1 十大主要"\n',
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


class TestV11GatekeeperGuards(unittest.TestCase):
    def test_tag_collision_ignores_nested_not_keyword(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tc = TestCheckMod()
            mod, dh, hooks, receipt = tc._create_base_fixture(Path(td))
            (dh / "common" / "country_tags").mkdir(parents=True, exist_ok=True)
            (dh / "common" / "country_tags" / "00_countries.txt").write_text(
                'CHI = "countries/China.txt"\nNOR = "countries/Norway.txt"\n', encoding="utf-8"
            )
            (dh / "common" / "country_tag_aliases").mkdir(parents=True, exist_ok=True)
            (dh / "common" / "country_tag_aliases" / "tag_aliases.txt").write_text(
                "FFL = {\n"
                "\toriginal_tag = FRA\n"
                "\tNOT = { has_government = fascist }\n"
                "}\n",
                encoding="utf-8",
            )
            res = check_mod(mod, dh, None, hooks, receipt)
            self.assertTrue(res["ok"], res["errors"])
            self.assertEqual(res["stats"]["dh_reserved_tags"], 3)

    def test_focus_cost_guard_7_to_14_and_30pct_cap(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tc = TestCheckMod()
            mod, dh, hooks, receipt = tc._create_base_fixture(Path(td))

            def write_tree(short_count: int, tiny_cost: int | None = None) -> dict:
                focuses = []
                en_lines = ["l_english:"]
                cn_lines = ["l_simp_chinese:"]
                for i in range(20):
                    fid = f"DHGE_cost_f_{i}"
                    c = tiny_cost if (tiny_cost is not None and i == 0) else (7 if i < short_count else 28)
                    focuses.append(
                        f"\tfocus = {{ id = {fid} icon = GFX_GER_Alpha x = {i % 5} y = {i // 5} cost = {c} completion_reward = {{ add_political_power = 5 set_country_flag = DHGE_test_cost_flag_{i} }} }}"
                    )
                    en_lines.append(f' {fid}:0 "Focus {i}"')
                    en_lines.append(f' {fid}_desc:0 "Description {i}"')
                    cn_lines.append(f' {fid}:0 "国策{i}"')
                    cn_lines.append(f' {fid}_desc:0 "描述{i}"')
                (mod / "common" / "national_focus" / "DHGE_cost_test_focus.txt").write_text(
                    "focus_tree = {\n\tid = DHGE_cost_test\n\tdefault = no\n\tcountry = { factor = 0 }\n"
                    + "\n".join(focuses)
                    + "\n}\n",
                    encoding="utf-8",
                )
                (mod / "localisation" / "english" / "DHGE_cost_test_l_english.yml").write_bytes(
                    b"\xef\xbb\xbf" + ("\n".join(en_lines) + "\n").encode("utf-8")
                )
                (mod / "localisation" / "simp_chinese" / "DHGE_cost_test_l_simp_chinese.yml").write_bytes(
                    b"\xef\xbb\xbf" + ("\n".join(cn_lines) + "\n").encode("utf-8")
                )
                return check_mod(mod, dh, None, hooks, receipt)

            # 6/20 (30%) at cost=7 -> allowed
            res_ok = write_tree(short_count=6)
            self.assertTrue(res_ok["ok"], res_ok["errors"])

            # 7/20 (35% > 30%) at cost=7 -> blocked
            res_ratio = write_tree(short_count=7)
            self.assertFalse(res_ratio["ok"])
            self.assertTrue(any("[focus-cost-guard]" in e and "30%" in e for e in res_ratio["errors"]), res_ratio["errors"])

            # cost=6 -> hard blocked even with low ratio
            res_tiny = write_tree(short_count=1, tiny_cost=6)
            self.assertFalse(res_tiny["ok"])
            self.assertTrue(any("[focus-cost-guard]" in e and "cost<=6" in e for e in res_tiny["errors"]), res_tiny["errors"])

    def test_nw_state_whitelist_prc_events_oob_and_colors(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tc = TestCheckMod()
            mod, dh, hooks, receipt = tc._create_base_fixture(Path(td))
            (dh / "history" / "states").mkdir(parents=True, exist_ok=True)
            (mod / "history" / "states").mkdir(parents=True, exist_ok=True)
            for fname, sid in [
                ("283-Lanzhou.txt", 283),
                ("828-Qingyang.txt", 828),
                ("920-Gannan.txt", 920),
                ("744-Guanzhong.txt", 744),
                ("756-Qinling.txt", 756),
            ]:
                body = f"state = {{ id = {sid} history = {{ owner = GSU }} }}\n"
                (dh / "history" / "states" / fname).write_text(body, encoding="utf-8")
                (mod / "history" / "states" / fname).write_text(body, encoding="utf-8")
            (dh / "events" / "PRC_events.txt").write_text("add_namespace = PRC_test\ncountry_event = { id = PRC_test.1 }\n", encoding="utf-8")
            (mod / "events").mkdir(parents=True, exist_ok=True)
            (mod / "events" / "PRC_events.txt").write_text("add_namespace = PRC_test\ncountry_event = { id = PRC_test.1 }\n", encoding="utf-8")
            (mod / "history" / "units").mkdir(parents=True, exist_ok=True)
            (mod / "history" / "units" / "GSU_1933.txt").write_text("units = { }\n", encoding="utf-8")
            (dh / "common" / "countries").mkdir(parents=True, exist_ok=True)
            (dh / "common" / "countries" / "colors.txt").write_text(
                "CHI = { color = rgb { 200 180 60 } }\n", encoding="utf-8"
            )
            (mod / "common" / "countries").mkdir(parents=True, exist_ok=True)
            (mod / "common" / "countries" / "colors.txt").write_text(
                "CHI = { color = rgb { 200 180 60 } }\nGSU = { color = rgb { 165 130 85 } }\n", encoding="utf-8"
            )
            res_ok = check_mod(mod, dh, None, hooks, receipt)
            self.assertTrue(res_ok["ok"], res_ok["errors"])

            # Unlisted state + dropped DH color should fail
            (dh / "history" / "states" / "100-Iceland.txt").write_text("state = { id = 100 }\n", encoding="utf-8")
            (mod / "history" / "states" / "100-Iceland.txt").write_text("state = { id = 100 }\n", encoding="utf-8")
            (mod / "common" / "countries" / "colors.txt").write_text(
                "GSU = { color = rgb { 165 130 85 } }\n", encoding="utf-8"
            )
            res_bad = check_mod(mod, dh, None, hooks, receipt)
            self.assertFalse(res_bad["ok"])
            joined = "\n".join(res_bad["errors"])
            self.assertIn("[state-whitelist]", joined)
            self.assertIn("[collision]", joined)
            self.assertIn("[colors-guard]", joined)

    def test_global_focus_dup_write_and_branch_exemption(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tc = TestCheckMod()
            mod, dh, hooks, receipt = tc._create_base_fixture(Path(td))
            (mod / "common" / "national_focus" / "DHGE_dup_ok_focus.txt").write_text(
                "shared_focus = {\n"
                "\tid = DHGE_dup_branch_ok\n"
                "\ticon = GFX_GER_Alpha\n"
                "\tx = 0\n\ty = 0\n\tcost = 21\n"
                "\tcompletion_reward = {\n"
                "\t\tif = { limit = { always = yes } add_power_balance_value = { id = DHGE_bop_ok value = 0.05 } }\n"
                "\t\telse = { add_power_balance_value = { id = DHGE_bop_ok value = -0.05 } }\n"
                "\t\teffect_tooltip = { add_to_variable = { DHGE_v = 1 } }\n"
                "\t\thidden_effect = { add_to_variable = { DHGE_v = 1 } }\n"
                "\t}\n"
                "}\n",
                encoding="utf-8",
            )
            (mod / "localisation" / "english" / "DHGE_dup_ok_l_english.yml").write_bytes(
                b"\xef\xbb\xbf" + 'l_english:\n DHGE_dup_branch_ok:0 "Ok"\n DHGE_dup_branch_ok_desc:0 "Ok"\n'.encode("utf-8")
            )
            (mod / "localisation" / "simp_chinese" / "DHGE_dup_ok_l_simp_chinese.yml").write_bytes(
                b"\xef\xbb\xbf" + 'l_simp_chinese:\n DHGE_dup_branch_ok:0 "正常"\n DHGE_dup_branch_ok_desc:0 "正常"\n'.encode("utf-8")
            )
            res_ok = check_mod(mod, dh, None, hooks, receipt)
            self.assertTrue(res_ok["ok"], res_ok["errors"])

            (mod / "common" / "national_focus" / "DHGE_dup_bad_focus.txt").write_text(
                "shared_focus = {\n"
                "\tid = DHGE_dup_bad\n"
                "\ticon = GFX_GER_Alpha\n"
                "\tx = 2\n\ty = 0\n\tcost = 21\n"
                "\tcompletion_reward = {\n"
                "\t\tadd_power_balance_value = { id = DHGE_bop_x value = 0.05 }\n"
                "\t\tadd_power_balance_value = { id = DHGE_bop_x value = -0.04 }\n"
                "\t\tadd_to_variable = { DHGE_infl = -2 }\n"
                "\t\thidden_effect = { add_to_variable = { DHGE_infl = 4 } }\n"
                "\t}\n"
                "}\n",
                encoding="utf-8",
            )
            (mod / "localisation" / "english" / "DHGE_dup_bad_l_english.yml").write_bytes(
                b"\xef\xbb\xbf" + 'l_english:\n DHGE_dup_bad:0 "Bad"\n DHGE_dup_bad_desc:0 "Bad"\n'.encode("utf-8")
            )
            (mod / "localisation" / "simp_chinese" / "DHGE_dup_bad_l_simp_chinese.yml").write_bytes(
                b"\xef\xbb\xbf" + 'l_simp_chinese:\n DHGE_dup_bad:0 "坏"\n DHGE_dup_bad_desc:0 "坏"\n'.encode("utf-8")
            )
            res_bad = check_mod(mod, dh, None, hooks, receipt)
            self.assertFalse(res_bad["ok"])
            dup_errs = [e for e in res_bad["errors"] if "[focus-dup-write]" in e]
            self.assertEqual(len(dup_errs), 1, res_bad["errors"])
            self.assertIn("bop:DHGE_bop_x", dup_errs[0])
            self.assertIn("var:DHGE_infl", dup_errs[0])

    def test_v11_quality_tree_anti_filler_and_inlay_windows(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tc = TestCheckMod()
            mod, dh, hooks, receipt = tc._create_base_fixture(Path(td))
            (mod / "interface").mkdir(parents=True, exist_ok=True)
            (mod / "interface" / "DHGE_gsu_inlay.gui").write_text(
                'guiTypes = { containerWindowType = { name = "DHGE_gsu_inlay_ui" } }\n',
                encoding="utf-8",
            )
            (mod / "common" / "focus_inlay_windows").mkdir(parents=True, exist_ok=True)
            (mod / "common" / "focus_inlay_windows" / "DHGE_gsu_inlay.txt").write_text(
                'DHGE_gsu_inlay_win = { window_name = "DHGE_gsu_inlay_ui" }\n',
                encoding="utf-8",
            )

            # Good V11_QUALITY_TREES file
            (mod / "common" / "national_focus" / "DHGE_gsu_focus.txt").write_text(
                "focus_tree = {\n"
                "\tid = DHGE_gsu_tree\n"
                "\tdefault = no\n"
                "\tcountry = { factor = 0 }\n"
                "\tinlay_window = { id = DHGE_gsu_inlay_win position = { x = 100 y = 50 } }\n"
                "\tfocus = { id = DHGE_gsu_1 icon = GFX_GER_Alpha x = 0 y = 0 cost = 21 completion_reward = { add_political_power = 10 } }\n"
                "\tfocus = { id = DHGE_gsu_2 icon = GFX_GER_Alpha x = 0 y = 1 prerequisite = { focus = DHGE_gsu_1 } cost = 28 completion_reward = { add_political_power = 10 } }\n"
                "}\n",
                encoding="utf-8",
            )
            good_cn1 = "民国二十二年兰州城垣之下，邵力子虽领省政却无兵权可恃，唯有联络地方驻军、整饬陇东盐税与河西驿站，方能在中央与西北实力派的夹缝中稳住甘省大局并筹措抗战前夕的军政根基。"
            good_cn2 = "甘南群山与黄河峡谷之间土客杂处、军阀割据多年，唯有通过安抚鲁大昌旧部并开放兰州至天水商道，才能真正消除边区隐患并打通联系关中与四川后方的战略通道。"
            (mod / "localisation" / "english" / "DHGE_gsu_l_english.yml").write_bytes(
                b"\xef\xbb\xbf"
                + (
                    'l_english:\n'
                    ' DHGE_gsu_1:0 "Lanzhou Administration"\n DHGE_gsu_1_desc:0 "First desc."\n'
                    ' DHGE_gsu_2:0 "Pacify Gannan"\n DHGE_gsu_2_desc:0 "Second desc."\n'
                ).encode("utf-8")
            )
            (mod / "localisation" / "simp_chinese" / "DHGE_gsu_l_simp_chinese.yml").write_bytes(
                b"\xef\xbb\xbf"
                + (
                    'l_simp_chinese:\n'
                    f' DHGE_gsu_1:0 "稳住陇上省政"\n DHGE_gsu_1_desc:0 "{good_cn1}"\n'
                    f' DHGE_gsu_2:0 "安抚甘南边区"\n DHGE_gsu_2_desc:0 "{good_cn2}"\n'
                ).encode("utf-8")
            )
            res_ok = check_mod(mod, dh, None, hooks, receipt)
            self.assertTrue(res_ok["ok"], res_ok["errors"])

            # Introduce violations: short desc, Mad-Libs suffix x5, same-row prereq, missing inlay_window
            repeated_tail = "此举必将奠定全省长治久安与军政近代化之根基。"
            bad_focuses = [
                "\tfocus = { id = DHGE_gsu_r0 icon = GFX_GER_Alpha x = 0 y = 0 cost = 21 completion_reward = { add_political_power = 5 } }",
                "\tfocus = { id = DHGE_gsu_r1 icon = GFX_GER_Alpha x = 2 y = 0 prerequisite = { focus = DHGE_gsu_r0 } cost = 21 completion_reward = { add_political_power = 5 } }",
            ]
            en_l = ["l_english:", ' DHGE_gsu_r0:0 "R0"', ' DHGE_gsu_r0_desc:0 "D0"', ' DHGE_gsu_r1:0 "R1"', ' DHGE_gsu_r1_desc:0 "D1"']
            cn_l = [
                "l_simp_chinese:",
                ' DHGE_gsu_r0:0 "短描述"',
                ' DHGE_gsu_r0_desc:0 "过短描述测试"',
                ' DHGE_gsu_r1:0 "同排错置"',
                f' DHGE_gsu_r1_desc:0 "这是第一段重复官话测试文本内容，{repeated_tail}"',
            ]
            for i in range(4):
                fid = f"DHGE_gsu_m{i}"
                bad_focuses.append(
                    f"\tfocus = {{ id = {fid} icon = GFX_GER_Alpha x = {i * 2} y = 1 prerequisite = {{ focus = DHGE_gsu_r0 }} cost = 21 completion_reward = {{ add_political_power = 5 }} }}"
                )
                en_l.extend([f' {fid}:0 "M{i}"', f' {fid}_desc:0 "MD{i}"'])
                cn_l.extend([
                    f' {fid}:0 "套话{i}"',
                    f' {fid}_desc:0 "第{i}条测试文案前半段各不相同，{repeated_tail}"',
                ])
            (mod / "common" / "national_focus" / "DHGE_gsu_focus.txt").write_text(
                "focus_tree = {\n\tid = DHGE_gsu_tree\n\tdefault = no\n\tcountry = { factor = 0 }\n"
                "\tinlay_window = { id = DHGE_no_such_inlay position = { x = 10 y = 10 } }\n"
                + "\n".join(bad_focuses)
                + "\n}\n",
                encoding="utf-8",
            )
            (mod / "localisation" / "english" / "DHGE_gsu_l_english.yml").write_bytes(
                b"\xef\xbb\xbf" + ("\n".join(en_l) + "\n").encode("utf-8")
            )
            (mod / "localisation" / "simp_chinese" / "DHGE_gsu_l_simp_chinese.yml").write_bytes(
                b"\xef\xbb\xbf" + ("\n".join(cn_l) + "\n").encode("utf-8")
            )
            res_bad = check_mod(mod, dh, None, hooks, receipt)
            self.assertFalse(res_bad["ok"])
            joined = "\n".join(res_bad["errors"])
            self.assertIn("[focus-desc-len]", joined)
            self.assertIn("[focus-madlibs]", joined)
            self.assertIn("[focus-prereq-row]", joined)
            self.assertIn("[inlay-window]", joined)

    def test_standalone_base_fallback_excludes_dhge_overlay(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tc = TestCheckMod()
            mod, dh, hooks, receipt = tc._create_base_fixture(Path(td))
            # Simulate a merged standalone base (DH + old v1.0.0 DHGE overlay files)
            (dh / "common" / "country_tags").mkdir(parents=True, exist_ok=True)
            (dh / "common" / "country_tags" / "00_countries.txt").write_text(
                'CHI = "countries/China.txt"\nNOR = "countries/Norway.txt"\n', encoding="utf-8"
            )
            (dh / "common" / "country_tags" / "DHGE_tags.txt").write_text(
                'WJW = "countries/DHGE_WJW.txt"\n', encoding="utf-8"
            )
            (dh / "common" / "national_focus" / "DHGE_hist_focus.txt").write_text(
                (mod / "common" / "national_focus" / "DHGE_hist_focus.txt").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            (dh / "history" / "countries").mkdir(parents=True, exist_ok=True)
            (dh / "history" / "countries" / "WJW - Reorganized China.txt").write_text(
                "capital = 613\n", encoding="utf-8"
            )
            (dh / "gfx" / "flags").mkdir(parents=True, exist_ok=True)
            (dh / "gfx" / "flags" / "WJW.tga").write_bytes(b"\x00" * 18)
            (dh / "gfx" / "flags" / "ERI_fascist.tga").write_bytes(b"\x00" * 18)
            (dh / "gfx" / "flags" / "small").mkdir(parents=True, exist_ok=True)
            (dh / "gfx" / "flags" / "small" / "ERI_authoritarian.tga").write_bytes(b"\x00" * 18)
            (dh / "common" / "ideas" / "DH_base_only.txt").write_text(
                "ideas = { country = { DH_base_only_idea = { } } }\n", encoding="utf-8"
            )
            # Same DHGE overlay files in mod/ should NOT trigger false collisions/duplicates
            (mod / "common" / "country_tags").mkdir(parents=True, exist_ok=True)
            (mod / "common" / "country_tags" / "DHGE_tags.txt").write_text(
                'WJW = "countries/DHGE_WJW.txt"\nGSU = "countries/DHGE_GSU.txt"\n', encoding="utf-8"
            )
            (mod / "history" / "countries").mkdir(parents=True, exist_ok=True)
            (mod / "history" / "countries" / "WJW - Reorganized China.txt").write_text(
                "capital = 613\n", encoding="utf-8"
            )
            (mod / "gfx" / "flags").mkdir(parents=True, exist_ok=True)
            (mod / "gfx" / "flags" / "WJW.tga").write_bytes(b"\x00" * 18)
            (mod / "gfx" / "flags" / "ERI_fascist.tga").write_bytes(b"\x00" * 18)
            (mod / "gfx" / "flags" / "small").mkdir(parents=True, exist_ok=True)
            (mod / "gfx" / "flags" / "small" / "ERI_authoritarian.tga").write_bytes(b"\x00" * 18)

            from check_mod import is_standalone_dhge_overlay_path

            self.assertTrue(is_standalone_dhge_overlay_path("gfx/flags/medium/eri_fascist.tga", set()))
            self.assertTrue(is_standalone_dhge_overlay_path("gfx/flags/small/eri_authoritarian.tga", set()))
            self.assertFalse(is_standalone_dhge_overlay_path("gfx/flags/eri.tga", set()))

            res_ok = check_mod(mod, dh, None, hooks, receipt)
            self.assertTrue(res_ok["ok"], res_ok["errors"])
            self.assertTrue(res_ok["stats"]["dh_standalone_fallback"])
            self.assertEqual(res_ok["stats"]["dh_reserved_tags"], 2)

            # A genuine collision with a non-DHGE DH base file must STILL be caught!
            (mod / "common" / "ideas").mkdir(parents=True, exist_ok=True)
            (mod / "common" / "ideas" / "DH_base_only.txt").write_text(
                "ideas = { country = { DHGE_clash = { picture = generic_manpower_bonus } } }\n", encoding="utf-8"
            )
            res_bad = check_mod(mod, dh, None, hooks, receipt)
            self.assertFalse(res_bad["ok"])
            self.assertTrue(any("[collision]" in e and "DH_base_only.txt" in e for e in res_bad["errors"]), res_bad["errors"])

    def test_build_standalone_preserve_base_auto_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            mod_dir = root / "mod"
            out_mod = root / "release_standalone" / "ShatteredDawn"
            out_dotmod = root / "release_standalone" / "dhge_standalone.mod"
            receipt_fp = root / "receipt.md"
            missing_dh = root / "missing_workshop_dh"
            missing_cn = root / "missing_workshop_cn"

            # Populate existing standalone base with 95 replace_paths, a base DH file, and a stale DHGE file
            out_mod.mkdir(parents=True)
            rps = "\n".join(f'replace_path="path_{i}"' for i in range(95))
            (out_mod / "descriptor.mod").write_text(
                f'version="1.0.0"\nname="Darkest Hour: Shattered Dawn"\n{rps}\nsupported_version="1.20.*"\npicture="thumbnail.png"\n',
                encoding="utf-8",
            )
            (out_mod / "common" / "country_tags").mkdir(parents=True)
            (out_mod / "common" / "country_tags" / "00_countries.txt").write_text('CHI = "countries/China.txt"\n', encoding="utf-8")
            (out_mod / "common" / "national_focus").mkdir(parents=True)
            (out_mod / "common" / "national_focus" / "DHGE_obsolete_deleted.txt").write_text("# stale\n", encoding="utf-8")

            # Populate new mod/ overlay
            (mod_dir / "common" / "national_focus").mkdir(parents=True)
            (mod_dir / "common" / "national_focus" / "DHGE_gsu_focus.txt").write_text(
                "focus_tree = {\n\tid = DHGE_gsu\n\tfocus = { id = DHGE_gsu_1 }\n}\n", encoding="utf-8"
            )
            (mod_dir / "events").mkdir(parents=True)
            (mod_dir / "events" / "DHGE_dmz_engine_events.txt").write_text(
                "country_event = { id = DHGE_dmz.1 }\n", encoding="utf-8"
            )
            (mod_dir / "localisation" / "english").mkdir(parents=True)
            (mod_dir / "localisation" / "simp_chinese").mkdir(parents=True)
            (mod_dir / "localisation" / "english" / "DHGE_x_l_english.yml").write_bytes(
                b"\xef\xbb\xbf" + 'l_english:\n DHGE_k:0 "Val"\n'.encode("utf-8")
            )
            (mod_dir / "localisation" / "simp_chinese" / "DHGE_x_l_simp_chinese.yml").write_bytes(
                b"\xef\xbb\xbf" + 'l_simp_chinese:\n DHGE_k:0 "值"\n'.encode("utf-8")
            )
            (mod_dir / "thumbnail.png").write_bytes(b"PNGFAKE")
            (mod_dir / "descriptor.mod").write_text('version="1.1.0"\n', encoding="utf-8")

            rc = build_standalone(
                preserve_base=False,  # should auto-fallback since missing_dh does not exist!
                version="1.1.0",
                mod_dir=mod_dir,
                out_mod=out_mod,
                out_dotmod=out_dotmod,
                dh_base=missing_dh,
                dh_cn=missing_cn,
                receipt_path=receipt_fp,
            )
            self.assertEqual(rc, 0)
            # Base DH file MUST be preserved untouched
            self.assertTrue((out_mod / "common" / "country_tags" / "00_countries.txt").is_file())
            # Stale DHGE file MUST be pruned
            self.assertFalse((out_mod / "common" / "national_focus" / "DHGE_obsolete_deleted.txt").exists())
            # New mod files MUST be synced
            self.assertTrue((out_mod / "common" / "national_focus" / "DHGE_gsu_focus.txt").is_file())
            # Descriptor & credits updated dynamically to v1.1.0
            desc_out = (out_mod / "descriptor.mod").read_text(encoding="utf-8")
            self.assertIn('version="1.1.0"', desc_out)
            self.assertIn('replace_path="common/scripted_guis"', desc_out)
            self.assertNotIn("dependencies", desc_out.lower())
            credits_out = (out_mod / "CREDITS_AND_ATTRIBUTION.md").read_text(encoding="utf-8")
            self.assertIn("v1.1.0", credits_out)
            self.assertEqual(collect_live_mod_stats(mod_dir)["focuses"], 1)
            self.assertTrue(receipt_fp.is_file())

    def test_v201_loc_break_and_runtime_gates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dh = root / "dh"
            mod = root / "mod"
            (dh / "common" / "ideologies").mkdir(parents=True)
            (dh / "common" / "ideologies" / "00_ideologies.txt").write_text(
                "ideologies = {\n\tcommunist = {\n\t\ttypes = {\n\t\t\tmarxism_leninism = {}\n\t\t}\n\t}\n}\n",
                encoding="utf-8",
            )
            (dh / "common" / "units" / "equipment").mkdir(parents=True)
            (dh / "common" / "units" / "equipment" / "infantry.txt").write_text(
                "equipments = {\n\tSmall_Arms_equipment_1935 = {}\n}\n",
                encoding="utf-8",
            )
            (dh / "interface").mkdir(parents=True)
            (dh / "interface" / "_Goals.gfx").write_text(
                'spriteTypes = { spriteType = { name = "GFX_DH_test" texturefile = "gfx/x.dds" } }\n',
                encoding="utf-8",
            )
            mod.mkdir(parents=True, exist_ok=True)
            (mod / "descriptor.mod").write_text(
                'version="2.1.0"\nname="Darkest Hour: Shattered Dawn"\nsupported_version="1.20.*"\n',
                encoding="utf-8",
            )
            (mod / "common" / "national_focus").mkdir(parents=True)
            (mod / "common" / "national_focus" / "DHGE_bad_focus.txt").write_text(
                "focus_tree = {\n\tid = DHGE_bad_tree\n\tcountry = { factor = 0 }\n\tdefault = no\n"
                "\tfocus = {\n\t\tid = DHGE_bad_f1\n\t\ticon = GFX_DH_test\n\t\tx = 0\n\t\ty = 0\n\t\tcost = 14\n"
                "\t\tavailable = { has_command_power > 10 }\n"
                "\t\tcompletion_reward = {\n"
                "\t\t\tadd_equipment_to_stockpile = { type = CAS_equipment_1940 amount = 10 }\n"
                "\t\t\tactivate_advisor = DHGE_TST_unreg_adv\n"
                "\t\t\t608 = {\n\t\t\t\tcreate_unit = {\n"
                '\t\t\t\t\tdivision = "name = "Bad Unescaped" division_template = "Inf" start_equipment_factor = 1.0"\n'
                "\t\t\t\t\towner = GER\n\t\t\t\t}\n\t\t\t}\n"
                "\t\t}\n\t}\n}\n",
                encoding="utf-8",
            )
            (mod / "common" / "characters").mkdir(parents=True)
            (mod / "common" / "characters" / "DHGE_bad_characters.txt").write_text(
                "characters = {\n\tDHGE_TST_bad_leader = {\n\t\tname = DHGE_TST_bad_leader\n"
                "\t\tcountry_leader = { ideology = leninism }\n\t}\n}\n",
                encoding="utf-8",
            )
            (mod / "common" / "on_actions").mkdir(parents=True)
            (mod / "common" / "on_actions" / "DHGE_bad_on_actions.txt").write_text(
                "on_actions = {\n\ton_startup = {\n\t\teffect = {\n\t\t\tDHGE_bare_effect = yes\n\t\t}\n\t}\n}\n",
                encoding="utf-8",
            )
            (mod / "localisation" / "english").mkdir(parents=True)
            (mod / "localisation" / "simp_chinese").mkdir(parents=True)
            # Multiline broken string BEFORE DHGE_bad_f1 -> must trigger [loc-line-format] AND drop DHGE_bad_f1!
            (mod / "localisation" / "english" / "DHGE_bad_l_english.yml").write_bytes(
                b"\xef\xbb\xbf"
                + 'l_english:\n DHGE_broken:0 "\nLine two"\n DHGE_bad_f1:0 "F1"\n DHGE_bad_f1_desc:0 "D1"\n'.encode("utf-8")
            )
            (mod / "localisation" / "simp_chinese" / "DHGE_bad_l_simp_chinese.yml").write_bytes(
                b"\xef\xbb\xbf"
                + 'l_simp_chinese:\n DHGE_broken:0 "\n第二行"\n DHGE_bad_f1:0 "国策一"\n DHGE_bad_f1_desc:0 "说明一"\n'.encode("utf-8")
            )

            res = check_mod(mod, dh)
            joined = "\n".join(res["errors"])
            for tag in (
                "[loc-line-format]",
                "missing English key 'DHGE_bad_f1'",
                "[create-unit-quote]",
                "[invalid-trigger]",
                "[invalid-equip]",
                "[invalid-ideology]",
                "[on-startup-scope]",
                "[advisor-reg]",
            ):
                self.assertIn(tag, joined, f"Expected {tag} in errors:\n{joined}")

    def test_hash_baseline_standalone_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sa = root / "standalone"
            mod = root / "mod"
            (sa / "common" / "defines").mkdir(parents=True)
            (sa / "common" / "national_focus").mkdir(parents=True)
            (sa / "interface").mkdir(parents=True)
            (mod / "common" / "national_focus").mkdir(parents=True)

            (sa / "common" / "defines" / "01_DH.lua").write_text("NDefines = {}\n", encoding="utf-8")
            (sa / "common" / "national_focus" / "GER_focus.txt").write_text("MODIFIED_BY_MOD\n", encoding="utf-8")
            (mod / "common" / "national_focus" / "GER_focus.txt").write_text("MODIFIED_BY_MOD\n", encoding="utf-8")
            (sa / "interface" / "_Fonts.gfx").write_text("bitmapfonts = {}\n", encoding="utf-8")

            expected = {
                "dh_files": {
                    "descriptor.mod": {"sha256": "0" * 64},
                    "common/defines/01_DH.lua": hash_file(sa / "common" / "defines" / "01_DH.lua"),
                    "common/national_focus/GER_focus.txt": {"sha256": "1" * 64},
                },
                "dh_cn_files": {
                    "descriptor.mod": {"sha256": "2" * 64},
                    "interface/_Fonts.gfx": hash_file(sa / "interface" / "_Fonts.gfx"),
                },
            }
            diff_ok = verify_against_standalone_fallback(expected, sa, mod)
            self.assertTrue(diff_ok["ok"], diff_ok)
            self.assertEqual(diff_ok["checked_dh_files"], 1)
            self.assertEqual(diff_ok["checked_dh_cn_files"], 1)
            self.assertEqual(len(diff_ok["skipped"]), 3)

            # Mutate a non-overridden DH file -> must detect drift!
            (sa / "common" / "defines" / "01_DH.lua").write_text("DRIFTED\n", encoding="utf-8")
            diff_bad = verify_against_standalone_fallback(expected, sa, mod)
            self.assertFalse(diff_bad["ok"])
            self.assertEqual(len(diff_bad["changes"]), 1)

    def test_v202_regression_gates(self) -> None:
        import struct

        with tempfile.TemporaryDirectory() as tmp:
            tc = TestCheckMod()
            mod, dh, hooks, receipt = tc._create_base_fixture(Path(tmp))
            # 1. [loc-cost-blocked]: custom_cost_text without _blocked key
            (mod / "common" / "decisions").mkdir(parents=True, exist_ok=True)
            (mod / "common" / "decisions" / "DHGE_cost_dec.txt").write_text(
                "DHGE_test_cat = { DHGE_test_d = { custom_cost_text = DHGE_cost_cp10 complete_effect = { } } }\n",
                encoding="utf-8",
            )
            (mod / "localisation" / "english" / "DHGE_cost_l_english.yml").write_bytes(
                b"\xef\xbb\xbf" + 'l_english:\n DHGE_test_d:0 "Test"\n DHGE_cost_cp10:0 "10 CP"\n'.encode("utf-8")
            )
            (mod / "localisation" / "simp_chinese" / "DHGE_cost_l_simp_chinese.yml").write_bytes(
                b"\xef\xbb\xbf" + 'l_simp_chinese:\n DHGE_test_d:0 "测试"\n DHGE_cost_cp10:0 "10 指挥"\n'.encode("utf-8")
            )
            # 2. [tga-origin]: top-left TGA flag (desc=0x28)
            (mod / "gfx" / "flags").mkdir(parents=True, exist_ok=True)
            bad_tga = struct.pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, 2, 2, 32, 0x28) + b"\x00" * 16
            (mod / "gfx" / "flags" / "BAD.tga").write_bytes(bad_tga)
            # 3. [dm-tex]: dynamic modifier pointing to sprite with missing texture
            (dh / "interface" / "_state_modifiers.gfx").write_text(
                'spriteTypes = { spriteType = { name = "GFX_mod_missing" texturefile = "gfx/interface/state_modifiers/missing.dds" } }\n',
                encoding="utf-8",
            )
            (mod / "common" / "dynamic_modifiers").mkdir(parents=True, exist_ok=True)
            (mod / "common" / "dynamic_modifiers" / "DHGE_bad_dm.txt").write_text(
                "DHGE_bad_dm = { icon = GFX_mod_missing enable = { always = yes } }\n",
                encoding="utf-8",
            )
            # 4, 5, 6. [promote-char], [dup-leader-role], [nap-guard]
            (dh / "common" / "characters").mkdir(parents=True, exist_ok=True)
            (dh / "common" / "characters" / "TST.txt").write_text(
                "characters = {\n"
                "\tTST_Multi = {\n"
                "\t\tcountry_leader = { ideology = fascism }\n"
                "\t\tcountry_leader = { ideology = authoritarian_conservatism }\n"
                "\t}\n"
                "\tTST_NoLeader = { advisor = { slot = Minister idea_token = x } }\n"
                "\tTST_Existing = { country_leader = { ideology = maoism } }\n"
                "}\n",
                encoding="utf-8",
            )
            (mod / "common" / "scripted_effects").mkdir(parents=True, exist_ok=True)
            (mod / "common" / "scripted_effects" / "DHGE_v202_bad.txt").write_text(
                "DHGE_v202_bad_eff = {\n"
                "\tpromote_character = TST_Multi\n"
                "\tpromote_character = TST_NoLeader\n"
                "\tadd_country_leader_role = { character = TST_Existing country_leader = { ideology = maoism } }\n"
                "\tdiplomatic_relation = { country = GER relation = non_aggression_pact active = yes }\n"
                "}\n",
                encoding="utf-8",
            )
            res = check_mod(mod, dh, None, hooks, receipt)
            self.assertFalse(res["ok"])
            joined = "\n".join(res["errors"])
            for tag in (
                "[loc-cost-blocked]",
                "[tga-origin]",
                "[dm-tex]",
                "[promote-char]",
                "[dup-leader-role]",
                "[nap-guard]",
            ):
                self.assertIn(tag, joined, f"Expected {tag} in:\n{joined}")

    def test_v210_regression_gates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tc = TestCheckMod()
            mod, dh, hooks, receipt = tc._create_base_fixture(Path(tmp))
            # 1. [wargoal-date-guard]: ungated focus create_wargoal without date guard or DHGE_WARGOAL log
            (mod / "common" / "national_focus" / "DHGE_wg_focus.txt").write_text(
                "focus_tree = {\n"
                "\tid = DHGE_wg_tree\n"
                "\tcountry = { factor = 0 }\n"
                "\tfocus = {\n"
                "\t\tid = DHGE_wg_bad\n"
                "\t\ticon = GFX_GER_Alpha\n"
                "\t\tx = 0\n\t\ty = 0\n\t\tcost = 14\n"
                "\t\tcompletion_reward = { create_wargoal = { type = annex_everything target = GER } }\n"
                "\t}\n"
                "}\n",
                encoding="utf-8",
            )
            # 2. [advisor-small-portrait]: add_advisor_role on DH character lacking small portrait
            (dh / "common" / "characters").mkdir(parents=True, exist_ok=True)
            (dh / "common" / "characters" / "MAN.txt").write_text(
                'characters = {\n\tMAN_NoSmall = { portraits = { civilian = { large = "GFX_x" } } }\n}\n',
                encoding="utf-8",
            )
            (mod / "common" / "scripted_effects").mkdir(parents=True, exist_ok=True)
            (mod / "common" / "scripted_effects" / "DHGE_adv_bad.txt").write_text(
                "DHGE_adv_bad_eff = { add_advisor_role = { character = MAN_NoSmall advisor = { slot = Minister idea_token = x } } }\n",
                encoding="utf-8",
            )
            # 3. [font-gfx-syntax]: removed font override + duplicate fontfile
            (mod / "interface").mkdir(parents=True, exist_ok=True)
            (mod / "interface" / "core_chinese.gfx").write_text(
                'bitmapfonts = {\n\tbitmapfont_override = { name = "mapfont_small" fontfiles = { "gfx/fonts/a" "gfx/fonts/a" } }\n}\n',
                encoding="utf-8",
            )
            # 4. [ai-tpl-tech-guard]: target_template using garrison/engineer without has_tech
            (mod / "common" / "ai_templates").mkdir(parents=True, exist_ok=True)
            (mod / "common" / "ai_templates" / "DH_Garrison.txt").write_text(
                "DH_Garrison_role = { gar_1 = { target_template = { regiments = { garrison = 4 } support = { engineer = 1 } } } }\n",
                encoding="utf-8",
            )
            res = check_mod(mod, dh, None, hooks, receipt)
            self.assertFalse(res["ok"])
            joined = "\n".join(res["errors"])
            for tag in (
                "[wargoal-date-guard]",
                "[advisor-small-portrait]",
                "[font-gfx-syntax]",
                "[ai-tpl-tech-guard]",
            ):
                self.assertIn(tag, joined, f"Expected {tag} in:\n{joined}")

    def test_v210_base_patch_specs_and_slim_helpers(self) -> None:
        import io
        import re
        from PIL import Image
        import dh_base_patch_specs as specs
        import slim_standalone_release as ssr

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # 1. Remaining dh_base_patch_specs idempotency + verify on synthetic DH base files
            #    (DH_on_daily.txt, LAND_Special_Forces.txt, Industry_And_Resources.txt, countrytechtreeview.gui
            #     are promoted into mod/ in v4.4-v4.5 Wave 1; verify their baked invariants directly!)
            repo_root = Path(__file__).resolve().parent.parent
            daily_mod = (repo_root / "mod/common/on_actions/DH_on_daily.txt").read_text(encoding="utf-8")
            self.assertNotIn("on_daily_FRA = {", re.sub(r"#[^\n]*", "", daily_mod))
            self.assertIn("has_country_flag = DH_Country_Optimised", daily_mod)
            ind_mod = (repo_root / "mod/common/technologies/Industry_And_Resources.txt").read_text(encoding="utf-8")
            for tid in (
                "Basic_Electrification", "Centralized_Power_Grid", "Grid_Modernization",
                "Distributed_Power_Generation", "Resilient_Power_Networks", "Integrated_Power_Engineering",
            ):
                self.assertIn(tid, ind_mod)
            gui_mod = (repo_root / "mod/interface/countrytechtreeview.gui").read_text(encoding="utf-8")
            self.assertIn("Basic_Electrification_tree", gui_mod)
            self.assertNotIn("GFX_techtree_wmd_folder_tab", re.sub(r"#[^\n]*", "", gui_mod))

            (root / "localisation" / "english").mkdir(parents=True)
            (root / "localisation" / "english" / "MAN_l_english.yml").write_bytes(
                b'\xef\xbb\xbf' + 'l_english:\n MAN_Peasent_Army_desc: "\n'.encode("utf-8")
            )
            # GER_events.txt is promoted in mod/ (Patch 10 retired in Wave 3b-0); verify baked invariant directly
            ger_ev_mod = (repo_root / "mod/events/GER_events.txt").read_text(encoding="utf-8")
            self.assertIn("DHGE_act2_jumpstart", ger_ev_mod)
            self.assertGreater(len(specs.verify_all_base_patches(root)), 0)
            n1 = specs.apply_all_base_patches(root)
            self.assertEqual(n1, 1)
            self.assertEqual(specs.apply_all_base_patches(root), 0)
            self.assertEqual(specs.verify_all_base_patches(root), [])

            # 2. slim_standalone_release DDS mipmap encode + lossless 2D mip strip
            im = Image.new("RGBA", (32, 32), (20, 40, 60, 255))
            dds_raw = ssr.encode_dds_with_mipmaps(im, "DXT1")
            hdr = ssr.parse_dds_header(dds_raw)
            self.assertIsNotNone(hdr)
            assert hdr is not None
            self.assertEqual((hdr["w"], hdr["h"], hdr["mips"], hdr["fourcc"]), (32, 32, 6, b"DXT1"))
            dds_fp = root / "test_font.dds"
            dds_fp.write_bytes(dds_raw)
            saved = ssr.strip_dds_mipmaps_lossless(dds_fp)
            self.assertGreater(saved, 0)
            hdr2 = ssr.parse_dds_header(dds_fp.read_bytes())
            self.assertEqual((hdr2["w"], hdr2["h"], hdr2["raw_mips"]), (32, 32, 1))
            self.assertEqual(Image.open(io.BytesIO(dds_fp.read_bytes())).size, (32, 32))

    def test_v211_font_luma_and_zero_prio_gates(self) -> None:
        from PIL import Image

        with tempfile.TemporaryDirectory() as tmp:
            tc = TestCheckMod()
            mod, dh, hooks, receipt = tc._create_base_fixture(Path(tmp))
            # 1. [font-luma-parity]: black-baked Latin font paired with white-baked CJK fallback MUST fail
            (dh / "gfx" / "fonts").mkdir(parents=True, exist_ok=True)
            (dh / "gfx" / "fonts" / "Typewriter_14.fnt").write_text('page id=0 file="Typewriter_14.dds"\n', encoding="utf-8")
            Image.new("RGBA", (16, 16), (0, 0, 0, 255)).save(dh / "gfx" / "fonts" / "Typewriter_14.dds", format="DDS")
            (dh / "gfx" / "fonts" / "Arial_14.fnt").write_text('page id=0 file="Arial_14.dds"\n', encoding="utf-8")
            Image.new("RGBA", (16, 16), (255, 255, 255, 255)).save(dh / "gfx" / "fonts" / "Arial_14.dds", format="DDS")
            (mod / "interface").mkdir(parents=True, exist_ok=True)
            (mod / "interface" / "_Fonts.gfx").write_text(
                'spriteTypes = {\n\tbitmapfont = {\n\t\tname = "Typewriter_14"\n\t\tfontfiles = { "gfx/fonts/Arial_14" "gfx/fonts/Typewriter_14" }\n\t}\n}\n',
                encoding="utf-8",
            )
            # 2. [ai-tpl-zero-prio]: role-level upgrade_prio factor = 0 on AI_Using_Premade_Templates MUST fail
            (mod / "common" / "ai_templates").mkdir(parents=True, exist_ok=True)
            (mod / "common" / "ai_templates" / "DH_Infantry.txt").write_text(
                "DH_Infantry = {\n\trole = infantry\n\tupgrade_prio = {\n\t\tbase = 10\n\t\tmodifier = { factor = 0 has_country_flag = AI_Using_Premade_Templates }\n\t}\n}\n",
                encoding="utf-8",
            )
            res = check_mod(mod, dh, None, hooks, receipt)
            self.assertFalse(res["ok"])
            joined = "\n".join(res["errors"])
            self.assertIn("[font-luma-parity]", joined)
            self.assertIn("[ai-tpl-zero-prio]", joined)

    def test_v201_dynamic_color_guard(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tc = TestCheckMod()
            mod, dh, hooks, receipt = tc._create_base_fixture(Path(tmp))
            (dh / "common" / "countries").mkdir(parents=True, exist_ok=True)
            (mod / "common" / "countries").mkdir(parents=True, exist_ok=True)
            d15 = "".join(f"D{i:02d} = {{ color = rgb {{ 100 100 {100 + i} }} color_ui = rgb {{ 100 100 {100 + i} }} }}\n" for i in range(1, 16))
            d50 = "".join(f"D{i:02d} = {{ color = rgb {{ 100 100 {100 + i} }} color_ui = rgb {{ 100 100 {100 + i} }} }}\n" for i in range(1, 51))
            (dh / "common" / "countries" / "colors.txt").write_text(d15, encoding="utf-8")

            # Positive: all 50 dynamic slots D01..D50 present -> clean pass
            (mod / "common" / "countries" / "colors.txt").write_text(d50, encoding="utf-8")
            res_ok = check_mod(mod, dh, None, hooks, receipt)
            self.assertTrue(res_ok["ok"], res_ok["errors"])

            # Negative: only D01..D15 present -> caught by [dynamic-color-guard]
            (mod / "common" / "countries" / "colors.txt").write_text(d15, encoding="utf-8")
            res_bad = check_mod(mod, dh, None, hooks, receipt)
            self.assertFalse(res_bad["ok"])
            joined = "\n".join(res_bad["errors"])
            self.assertIn("[dynamic-color-guard]", joined)
            self.assertIn("D16", joined)

    def test_v201_cosmetic_tag_collision_guard(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tc = TestCheckMod()
            mod, dh, hooks, receipt = tc._create_base_fixture(Path(tmp))
            (dh / "common" / "country_tags").mkdir(parents=True, exist_ok=True)
            (dh / "common" / "country_tags" / "00_countries.txt").write_text(
                'GER = "countries/Germany.txt"\nFRA = "countries/France.txt"\nCHI = "countries/China.txt"\n',
                encoding="utf-8",
            )
            (dh / "common" / "country_tag_aliases").mkdir(parents=True, exist_ok=True)
            (dh / "common" / "country_tag_aliases" / "tag_aliases.txt").write_text(
                "VIC = { original_tag = FRA has_cosmetic_tag = VIC }\n"
                "KMT = { original_tag = CHI NOT = { has_cosmetic_tag = RNG } }\n"
                "MOT = { variable = generic_operation_target }\n",
                encoding="utf-8",
            )
            (mod / "common" / "country_tags").mkdir(parents=True, exist_ok=True)
            (mod / "common" / "country_tags" / "DHGE_tags.txt").write_text(
                'WJW = "countries/DHGE_WJW.txt"\n', encoding="utf-8"
            )
            (mod / "common" / "scripted_effects").mkdir(parents=True, exist_ok=True)

            # Positive: custom cosmetic tag + DH self-referencing cosmetic alias VIC -> clean pass
            eff_fp = mod / "common" / "scripted_effects" / "DHGE_cosmetic_test.txt"
            eff_fp.write_text(
                "DHGE_cosmetic_ok = {\n"
                "\tset_cosmetic_tag = DHGE_CUSTOM_STATE\n"
                "\tset_cosmetic_tag = VIC\n"
                "}\n",
                encoding="utf-8",
            )
            res_ok = check_mod(mod, dh, None, hooks, receipt)
            self.assertTrue(res_ok["ok"], res_ok["errors"])

            # Negative: collisions with base TAG, mod TAG, dynamic TAG, and non-cosmetic DH aliases -> caught
            eff_fp.write_text(
                "DHGE_cosmetic_bad = {\n"
                "\tset_cosmetic_tag = GER\n"
                "\tset_cosmetic_tag = WJW\n"
                "\tset_cosmetic_tag = D16\n"
                "\tset_cosmetic_tag = KMT\n"
                "\tset_cosmetic_tag = MOT\n"
                "}\n",
                encoding="utf-8",
            )
            res_bad = check_mod(mod, dh, None, hooks, receipt)
            self.assertFalse(res_bad["ok"])
            joined = "\n".join(res_bad["errors"])
            for tok in ("[cosmetic-tag-collision]", "'GER'", "'WJW'", "'D16'", "'KMT'", "'MOT'"):
                self.assertIn(tok, joined, f"Expected {tok} in:\n{joined}")

    def test_v201_faction_template_ref_guard(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tc = TestCheckMod()
            mod, dh, hooks, receipt = tc._create_base_fixture(Path(tmp))
            (dh / "common" / "factions" / "templates").mkdir(parents=True, exist_ok=True)
            (dh / "common" / "factions" / "templates" / "dh_factions.txt").write_text(
                "faction_template_FACTION_Entente = { name = FACTION_Entente }\n",
                encoding="utf-8",
            )
            (mod / "common" / "factions" / "templates").mkdir(parents=True, exist_ok=True)
            (mod / "common" / "factions" / "templates" / "DHGE_factions.txt").write_text(
                "faction_template_DHGE_custom = { name = DHGE_custom }\n",
                encoding="utf-8",
            )
            (mod / "common" / "scripted_effects").mkdir(parents=True, exist_ok=True)
            eff_fp = mod / "common" / "scripted_effects" / "DHGE_faction_test.txt"

            # Positive: valid DH + mod faction templates in scalar, block, and trigger forms -> clean pass
            eff_fp.write_text(
                "DHGE_faction_ok = {\n"
                "\tcreate_faction_from_template = faction_template_FACTION_Entente\n"
                "\tcreate_faction_from_template = { template = faction_template_DHGE_custom name = DHGE_custom }\n"
                "\tif = { limit = { has_faction_template = faction_template_FACTION_Entente } add_political_power = 5 }\n"
                "}\n",
                encoding="utf-8",
            )
            res_ok = check_mod(mod, dh, None, hooks, receipt)
            self.assertTrue(res_ok["ok"], res_ok["errors"])

            # Negative: undefined template in scalar, block, and trigger forms -> caught
            eff_fp.write_text(
                "DHGE_faction_bad = {\n"
                "\tcreate_faction_from_template = faction_template_vanilla_missing\n"
                "\tcreate_faction_from_template = { template = faction_template_block_missing name = x }\n"
                "\tif = { limit = { has_faction_template = faction_template_allies } add_political_power = 5 }\n"
                "}\n",
                encoding="utf-8",
            )
            res_bad = check_mod(mod, dh, None, hooks, receipt)
            self.assertFalse(res_bad["ok"])
            joined = "\n".join(res_bad["errors"])
            for tok in (
                "[faction-template-ref]",
                "faction_template_vanilla_missing",
                "faction_template_block_missing",
                "faction_template_allies",
            ):
                self.assertIn(tok, joined, f"Expected {tok} in:\n{joined}")

    def test_v210_entity_mesh_and_wave_a_base_patches(self) -> None:
        import dh_base_patch_specs as specs

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # 1. Entity missing nodes (strip + remap across tanks, buildings, aircraft)
            (root / "gfx" / "entities").mkdir(parents=True)
            (root / "gfx" / "entities" / "DH_armor_GER.asset").write_text(
                'entity = {\n\tname = "GER_heavy_armor_entity"\n\tstate = { name = "move"\n'
                '\t\tevent = { time = 0 node = "exhaust" particle = "p" }\n'
                '\t\tevent = { time = 0 node = "left_tracks" particle = "p" }\n'
                '\t\tevent = { time = 0 node = "right_tracks" particle = "p" }\n\t}\n'
                '\tstate = { name = "attack"\n\t\tevent = { time = 0 node = "barrel" particle = "p" }\n\t}\n}\n'
                'entity = {\n\tname = "GER_heavy_armor_1936_entity"\n\tstate = { name = "retreat"\n'
                '\t\tevent = { time = 0 node = "exhaust" particle = "p" }\n'
                '\t\tevent = { time = 0 node = "left_tracks" particle = "p" }\n'
                '\t\tevent = { time = 0 node = "right_tracks" particle = "p" }\n\t}\n}\n',
                encoding="utf-8",
            )
            (root / "gfx" / "entities" / "DH_armor.asset").write_text(
                'entity = {\n\tname = "SOV_heavy_armor_1941_entity"\n\tstate = { name = "move"\n'
                '\t\tevent = { time = 0 node = "exhaust1" particle = "p" }\n'
                '\t\tevent = { time = 0 node = "exhaust2" particle = "p" }\n\t}\n}\n'
                'entity = {\n\tname = "commonwealth_gfx_medium_armor_entity"\n\tstate = { name = "move"\n'
                '\t\tevent = { time = 0 node = "exhaust" particle = "p" }\n\t}\n}\n',
                encoding="utf-8",
            )
            (root / "gfx" / "entities" / "DH_buildings.asset").write_text(
                'entity = {\n\tname = "building_naval_base_1"\n\tstate = { name = "damaged"\n'
                '\t\tevent = { time = 0.1 node = "damage_01" particle = "p" }\n'
                '\t\tevent = { time = 0.1 node = "damage_02" particle = "p" }\n\t}\n}\n',
                encoding="utf-8",
            )
            # 2. East Asia U2 JAP collab decisions + RNG scope guard
            (root / "common" / "decisions").mkdir(parents=True)
            (root / "common" / "decisions" / "JAP_decisions.txt").write_text(
                "cat = {\n"
                "\tJAP_Establish_the_Provisional_Government_of_ROC = {\n"
                "\t\ticon = eng_trade_unions_support\n"
                "\t\tfire_only_once = yes\n"
                "\t\tvisible = { always = yes }\n"
                "\t}\n"
                "\tJAP_Establish_the_Reformed_Government_of_ROC = {\n"
                "\t\ticon = eng_trade_unions_support\n"
                "\t\tfire_only_once = yes\n"
                "\t\tvisible = { always = yes }\n"
                "\t}\n"
                "\tJAP_Establish_the_Reorganized_Government_of_ROC = {\n"
                "\t\ticon = eng_trade_unions_support\n"
                "\t\tfire_only_once = yes\n"
                "\t\tvisible = { always = yes }\n"
                "\t\tcomplete_effect = {\n"
                "\t\t\thidden_effect = {\n"
                "\t\t\t\tRNG = {\n"
                "\t\t\t\t\tif = {\n"
                "\t\t\t\t\t\tlimit = {\n"
                "\t\t\t\t\t\t\thas_character = CHI_Zhou_Fohai\n"
                "\t\t\t\t\t\t}\n"
                "\t\t\t\t\t\tactivate_advisor = CHI_Zhou_Fohai_Deputy\n"
                "\t\t\t\t\t}\n"
                "\t\t\t\t\tset_politics = {\n"
                "\t\t\t\t\t\truling_party = fascist\n"
                "\t\t\t\t\t\telections_allowed = no\n"
                "\t\t\t\t\t}\n"
                "\t\t\t\t\tadd_popularity = {\n"
                "\t\t\t\t\t\tideology = fascist\n"
                "\t\t\t\t\t\tpopularity = 0.5\n"
                "\t\t\t\t\t}\n"
                "\t\t\t\t}\n"
                "\t\t\t}\n"
                "\t\t}\n"
                "\t}\n"
                "}\n",
                encoding="utf-8",
            )
            # 3. Europe E1-E5
            (root / "events").mkdir(parents=True)
            (root / "events" / "GER_events.txt").write_text(
                "news_event = {\n\tid = GER_Anschluss.6\n\toption = {\n"
                "\t\tAUS = {\n\t\t\tremove_state_claim = 39\n\t\t}\n"
                "\t\tannex_country = {\n\t\t\ttarget = AUS\n\t\t\ttransfer_troops = no\n\t\t}\n\t}\n}\n",
                encoding="utf-8",
            )
            (root / "common" / "decisions" / "_War_Room_Operations_decisions.txt").write_text(
                "cat = {\n\toperation_barbarossa_decision_launch_operation = {\n"
                "\t\tai_will_do = {\n\t\t\tbase = 0\n\t\t\tmodifier = {\n\t\t\t\tadd = 100\n"
                "\t\t\t\tset_temp_variable = { operation_id = 7 }\n"
                "\t\t\t\tis_war_room_operation_progress_phase_4_active = yes\n"
                "\t\t\t\tNOT = { surrender_progress > 0.05 }\n\t\t\t}\n"
                "\t\t\tmodifier = {\n\t\t\t\tadd = 100\n\t\t\t\tdate > 1941.8.1\n"
                "\t\t\t\tNOT = { surrender_progress > 0.05 }\n\t\t\t}\n\t\t}\n\t}\n}\n",
                encoding="utf-8",
            )
            (root / "events" / "YUG_events.txt").write_text(
                "country_event = {\n\tid = YUG_Capitulation.1\n\toption = {\n"
                "\t\t\t\t# Croatia\n\t\t\t\tset_autonomy = {\n\t\t\t\t\ttarget = CRO\n"
                "\t\t\t\t\tautonomy_state = AUTONOMY_Marionettenstaat\n\t\t\t\t}\n"
                "\t\t\t\tevery_state = {\n\t\t\t\t\tlimit = {\n\t\t\t\t\t\tis_owned_by = YUG\n"
                "\t\t\t\t\t\tOR = {\n\t\t\t\t\t\t\tis_core_of = CRO\n\t\t\t\t\t\t\tis_core_of = BOS\n"
                "\t\t\t\t\t\t\tstate = 819\n\t\t\t\t\t\t}\n\t\t\t\t\t}\n"
                "\t\t\t\t\ttransfer_state_to = CRO\n\t\t\t\t}\n"
                "\t\t\t\t# Serbia\n\t\t\t\tset_autonomy = {\n\t\t\t\t\ttarget = SER\n"
                "\t\t\t\t\tautonomy_state = AUTONOMY_Militarverwaltung\n\t\t\t\t}\n"
                "\t\t\t\tSER = {\n\t\t\t\t\ttransfer_state = 107 # Contested tags need at least 1 state\n"
                "\t\t\t\t\tevery_core_state = {\n\t\t\t\t\t\tlimit = {\n\t\t\t\t\t\t\tis_owned_by = YUG\n\t\t\t\t\t\t}\n"
                "\t\t\t\t\t\tset_state_controller_to = SER\n\t\t\t\t\t\tadd_contested_owner = SER\n\t\t\t\t\t}\n\t\t\t\t}\n"
                "\t}\n}\n",
                encoding="utf-8",
            )
            (root / "common" / "decisions" / "ITA_decisions.txt").write_text(
                "ITA_Latin_Axis = {\n\tITA_Invite_Spain_to_the_Latin_Axis = {\n"
                "\t\tavailable = {\n\t\t\tis_faction_leader = yes\n\t\t\tNOT = {\n\t\t\t\tSPN = {\n"
                "\t\t\t\t\tis_in_faction = yes\n\t\t\t\t}\n\t\t\t}\n\t\t\tSPN = {\n"
                "\t\t\t\tis_subject = no\n\t\t\t}\n\t\t}\n\t\tcost = 30\n\t\tdays_remove = 10\n"
                "\t\tremove_effect = {\n\t\t\tSPN = {\n\t\t\t\tcountry_event = {\n"
                "\t\t\t\t\tid = ITA_Political_Tree.10\n\t\t\t\t}\n\t\t\t}\n\t\t}\n\t}\n}\n",
                encoding="utf-8",
            )
            (root / "events" / "USA_events.txt").write_text(
                "country_event = {\n\tid = USA_Operation_Husky.0\n"
                "\ttrigger = {\n\t\tOR = {\n\t\t\ttag = USA\n\t\t\ttag = ENG\n\t\t\ttag = FFL\n\t\t}\n"
                "\t\tUSA = {\n\t\t\tis_in_faction_with = ENG\n\t\t}\n"
                "\t\tFFL = {\n\t\t\tis_in_faction_with = ENG\n\t\t}\n"
                "\t\tis_faction_leader = yes\n\t\thas_war_with = GER\n\t\thas_war_with = ITA\n"
                "\t\thas_global_flag = Operation_Torch_Successful\n\t}\n}\n",
                encoding="utf-8",
            )
            # 4. Autonomy replace/ loc disambiguation (UTF-8 BOM)
            (root / "localisation" / "simp_chinese" / "replace").mkdir(parents=True)
            (root / "localisation" / "simp_chinese" / "replace" / "autonomy_l_simp_chinese.yml").write_bytes(
                b"\xef\xbb\xbf"
                + 'l_simp_chinese:\n AUTONOMY_Marionettenstaat: "傀儡国"\n AUTONOMY_Clique: "军阀"\n'.encode("utf-8")
            )
            (root / "localisation" / "english" / "replace").mkdir(parents=True)
            (root / "localisation" / "english" / "replace" / "autonomy_l_english.yml").write_bytes(
                b"\xef\xbb\xbf" + 'l_english:\n AUTONOMY_Clique: "Clique"\n'.encode("utf-8")
            )

            self.assertGreater(len(specs.verify_all_base_patches(root)), 0)
            n1 = specs.apply_all_base_patches(root)
            self.assertGreaterEqual(n1, 11)
            self.assertEqual(specs.apply_all_base_patches(root), 0)
            self.assertEqual(specs.verify_all_base_patches(root), [])
            # Verify BOM preserved on patched autonomy replace/ .yml files
            self.assertTrue(
                (root / "localisation" / "simp_chinese" / "replace" / "autonomy_l_simp_chinese.yml")
                .read_bytes()
                .startswith(b"\xef\xbb\xbf")
            )
            self.assertIn(
                'node = "exhaust_fx"',
                (root / "gfx" / "entities" / "DH_armor_GER.asset").read_text(encoding="utf-8"),
            )
            self.assertIn(
                'node = "damage_locator_01"',
                (root / "gfx" / "entities" / "DH_buildings.asset").read_text(encoding="utf-8"),
            )

    def test_v210_overhaul_focus_guardrail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tc = TestCheckMod()
            mod, dh, hooks, receipt = tc._create_base_fixture(Path(tmp))
            (mod / "common" / "national_focus").mkdir(parents=True, exist_ok=True)
            fp = mod / "common" / "national_focus" / "DHGE_china_collab_focus.txt"

            # Positive: abs(x) <= 46, 0 focuses <=14d (DHGE_china_collab_focus.txt promoted into V22_ZERO_SHORT_TREES in v2.8.0), unique focus IDs -> clean pass
            good_focuses = "\n".join(
                f"\tfocus = {{ id = DHGE_V21_ok_{i} icon = GFX_GER_Alpha x = {i * 2} y = 0 cost = 30 completion_reward = {{ add_political_power = 5 set_country_flag = DHGE_test_v21_ok_{i} }} }}"
                for i in range(5)
            )
            fp.write_text(
                f"focus_tree = {{\n\tid = DHGE_V21_good_tree\n\tcountry = {{ factor = 0 }}\n\tdefault = no\n{good_focuses}\n}}\n",
                encoding="utf-8",
            )
            en_lines = "\n".join(
                f' DHGE_V21_ok_{i}:0 "OK {i}"\n DHGE_V21_ok_{i}_desc:0 "Desc {i}"' for i in range(5)
            )
            cn_lines = "\n".join(
                f' DHGE_V21_ok_{i}:0 "测试 {i}"\n DHGE_V21_ok_{i}_desc:0 "说明 {i}"' for i in range(5)
            )
            (mod / "localisation" / "english" / "DHGE_v21_test_l_english.yml").write_bytes(
                b"\xef\xbb\xbf" + f"l_english:\n{en_lines}\n".encode("utf-8")
            )
            (mod / "localisation" / "simp_chinese" / "DHGE_v21_test_l_simp_chinese.yml").write_bytes(
                b"\xef\xbb\xbf" + f"l_simp_chinese:\n{cn_lines}\n".encode("utf-8")
            )
            res_ok = check_mod(mod, dh, None, hooks, receipt)
            self.assertTrue(res_ok["ok"], res_ok["errors"])

            # Negative: abs(x) > 46, <=14d ratio > 20% (2/4 = 50%), and duplicate focus ID -> all caught
            fp.write_text(
                "focus_tree = {\n\tid = DHGE_V21_bad_tree\n\tcountry = { factor = 0 }\n\tdefault = no\n"
                "\tfocus = { id = DHGE_V21_dup icon = GFX_GER_Alpha x = 0 y = 0 cost = 14 completion_reward = { add_political_power = 5 } }\n"
                "\tfocus = { id = DHGE_V21_dup icon = GFX_GER_Alpha x = 2 y = 0 cost = 14 completion_reward = { add_political_power = 5 } }\n"
                "\tfocus = { id = DHGE_V21_far icon = GFX_GER_Alpha x = -50 y = 0 cost = 30 completion_reward = { add_political_power = 5 } }\n"
                "\tfocus = { id = DHGE_V21_ok_b icon = GFX_GER_Alpha x = 6 y = 0 cost = 30 completion_reward = { add_political_power = 5 } }\n"
                "}\n",
                encoding="utf-8",
            )
            res_bad = check_mod(mod, dh, None, hooks, receipt)
            self.assertFalse(res_bad["ok"])
            joined = "\n".join(res_bad["errors"])
            for tok in ("[v21-overhaul-guard]", "MAX_SAFE_FOCUS_X", "<=14d forbidden", "duplicate focus ID"):
                self.assertIn(tok, joined, f"Expected {tok} in:\n{joined}")


class TestV220IntegrationGates(unittest.TestCase):
    def test_v220_gen_auto_research_base_cost_90(self) -> None:
        import gen_auto_research

        self.assertEqual(gen_auto_research.BASE_TECH_COST_DAYS, 90.0)

    def test_v220_patch16_dh_on_daily_unemployment_guard(self) -> None:
        import re

        repo_root = Path(__file__).resolve().parent.parent
        fp = repo_root / "mod" / "common" / "on_actions" / "DH_on_daily.txt"
        raw = fp.read_bytes()
        self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
        txt = raw.decode("utf-8")
        nc = re.sub(r"#[^\n]*", "", txt)
        self.assertIn("NOT = { has_country_flag = DH_Country_Optimised }", nc)
        self.assertIn("DHGE_last_unemp_val", nc)
        self.assertNotIn("on_daily_FRA = {", nc)

    def test_v220_patch17_colonial_events(self) -> None:
        ev = Path(__file__).resolve().parent.parent / "mod/events"
        for fn, min_cnt in (
            ("FRA_events.txt", 4),
            ("ITA_events.txt", 7),
            ("_UN_events.txt", 2),
            ("JAP_events.txt", 2),
            ("ENG_events.txt", 1),
        ):
            txt = (ev / fn).read_text(encoding="utf-8")
            self.assertGreaterEqual(txt.count("[DHGE-v220-col]"), min_cnt, fn)

    def test_v220_check_mod_four_ast_gates_and_overhaul_trees(self) -> None:
        from check_mod import V21_OVERHAUL_TREES

        expected_9 = {
            "DHGE_china_collab_focus.txt",
            "DHGE_shared_colonial_modules.txt",
            "DHGE_sov_red_focus.txt",
            "DHGE_sov_white_focus.txt",
            "DHGE_tur_focus.txt",
            "DHGE_ita_focus.txt",
            "DHGE_prc_focus.txt",
            "DHGE_fra_focus.txt",
            "DHGE_eng_focus.txt",
        }
        self.assertTrue(expected_9.issubset(V21_OVERHAUL_TREES))

        with tempfile.TemporaryDirectory() as tmp:
            tc = TestCheckMod()
            mod, dh, hooks, receipt = tc._create_base_fixture(Path(tmp))

            # Positive: map_modes temp vars + mod-defined colonial_infantry + compliant sgui/dynmod/pulse
            (mod / "common" / "map_modes").mkdir(parents=True, exist_ok=True)
            (mod / "common" / "map_modes" / "DHGE_map_modes.txt").write_text(
                "scripted_map_modes = {\n\tDHGE_test_mm = {\n\t\tbottom = {\n\t\t\tcolor = {\n"
                "\t\t\t\tset_temp_variable = { red = 0.5 }\n\t\t\t\tset_temp_variable = { green = 0.5 }\n"
                "\t\t\t\tset_temp_variable = { blue = 0.5 }\n\t\t\t\tset_temp_variable = { alpha = 0.8 }\n"
                "\t\t\t}\n\t\t}\n\t}\n}\n",
                encoding="utf-8",
            )
            (mod / "common" / "units").mkdir(parents=True, exist_ok=True)
            (mod / "common" / "units" / "DHGE_colonial_infantry.txt").write_text(
                "sub_units = {\n\tcolonial_infantry = {\n\t\tsprite = infantry\n\t}\n}\n",
                encoding="utf-8",
            )
            (mod / "common" / "scripted_effects").mkdir(parents=True, exist_ok=True)
            (mod / "common" / "scripted_effects" / "DHGE_col_unit_test.txt").write_text(
                "DHGE_col_unit_test_effect = {\n\tdivision_template = {\n\t\tname = \"Colonial Guard\"\n"
                "\t\tregiments = {\n\t\t\tcolonial_infantry = { x = 0 y = 0 }\n\t\t}\n\t}\n}\n",
                encoding="utf-8",
            )
            (mod / "common" / "on_actions").mkdir(parents=True, exist_ok=True)
            (mod / "common" / "on_actions" / "DHGE_v220_ok_oa.txt").write_text(
                "on_actions = {\n\ton_monthly = {\n\t\teffect = {\n\t\t\tif = {\n\t\t\t\tlimit = { is_ai = no }\n"
                "\t\t\t\tevery_country = { add_political_power = 1 }\n\t\t\t}\n\t\t}\n\t}\n}\n",
                encoding="utf-8",
            )
            (mod / "common" / "scripted_guis").mkdir(parents=True, exist_ok=True)
            (mod / "common" / "scripted_guis" / "DHGE_v220_ok_gui.txt").write_text(
                "scripted_gui = {\n\tDHGE_v220_ok_win = {\n\t\tcontext_type = player_context\n"
                "\t\twindow_name = \"DHGE_v220_ok_win\"\n\t\tdirty = DHGE_ok_dirty\n"
                "\t\tai_enabled = { always = no }\n\t}\n}\n",
                encoding="utf-8",
            )
            (mod / "common" / "dynamic_modifiers").mkdir(parents=True, exist_ok=True)
            (mod / "common" / "dynamic_modifiers" / "DHGE_annexation_modifiers.txt").write_text(
                "DHGE_annex_ok = {\n\tenable = { always = yes }\n\tremove_trigger = { always = no }\n}\n",
                encoding="utf-8",
            )
            res_ok = check_mod(mod, dh, None, hooks, receipt)
            self.assertTrue(res_ok["ok"], res_ok["errors"])

            # Negative: trigger all 4 new AST gates + V22_ZERO_SHORT_TREES + keep_completed = no
            (mod / "common" / "on_actions" / "DHGE_v220_bad_oa.txt").write_text(
                "on_actions = {\n\ton_monthly = {\n\t\teffect = {\n\t\t\tevery_country = { add_political_power = 1 }\n"
                "\t\t\tevery_state = { add_extra_state_shared_building_slots = 1 }\n\t\t}\n\t}\n}\n",
                encoding="utf-8",
            )
            (mod / "common" / "scripted_guis" / "DHGE_v220_bad_gui.txt").write_text(
                "scripted_gui = {\n\tDHGE_v220_bad_win = {\n\t\tcontext_type = player_context\n"
                "\t\twindow_name = \"DHGE_v220_bad_win\"\n\t}\n}\n",
                encoding="utf-8",
            )
            (mod / "common" / "dynamic_modifiers" / "DHGE_patronage_modifiers.txt").write_text(
                "DHGE_pat_bad = {\n\tenable = { always = yes }\n}\n",
                encoding="utf-8",
            )
            (mod / "common" / "national_focus").mkdir(parents=True, exist_ok=True)
            (mod / "common" / "national_focus" / "DHGE_fra_focus.txt").write_text(
                "focus_tree = {\n\tid = DHGE_FRA_bad\n\tcountry = { factor = 0 }\n\tdefault = no\n"
                "\tfocus = { id = DHGE_FRA_short icon = GFX_GER_Alpha x = -50 y = 0 cost = 14 "
                "completion_reward = { load_focus_tree = { tree = DHGE_FRA_bad keep_completed = no } } }\n}\n",
                encoding="utf-8",
            )
            res_bad = check_mod(mod, dh, None, hooks, receipt)
            self.assertFalse(res_bad["ok"])
            joined = "\n".join(res_bad["errors"])
            for tok in (
                "[pulse-guard]",
                "unguarded 'every_country'",
                "unguarded 'every_state'",
                "[sgui-dirty-guard]",
                "missing required 'dirty = <var>'",
                "missing required 'ai_enabled = { always = no }'",
                "[state-dynmod-remove]",
                "[focus-layout]",
                "[v21-overhaul-guard]",
                "keep_completed = no",
                "<=14d forbidden on v2.2.0",
            ):
                self.assertIn(tok, joined, f"Expected {tok!r} in:\n{joined}")


class TestV221IntegrationGates(unittest.TestCase):
    def test_v221_patch18_europe_barbarossa_and_greece(self) -> None:
        from dh_base_patch_specs import (
            _patch_v221_europe_barbarossa_and_greece,
            _verify_v221_europe_barbarossa_and_greece,
        )

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dec_fp = root / "common" / "decisions" / "_War_Room_Operations_decisions.txt"
            dec_fp.parent.mkdir(parents=True, exist_ok=True)
            dec_fp.write_text(
                "war_room_operation_category_7 = {\n"
                "\toperation_barbarossa_decision_begin_preparations_for_unternehmen_otto = {\n"
                "\t\tai_will_do = {\n\t\t\tfactor = 600\n\t\t}\n"
                "\t}\n"
                "\toperation_barbarossa_decision_initiate_aufbau_ost = {\n"
                "\t\tai_will_do = {\n\t\t\tfactor = 600\n\t\t}\n"
                "\t}\n"
                "\toperation_barbarossa_decision_optional_prep_1 = {\n"
                "\t\tai_will_do = {\n"
                "\t\t\tfactor = 500\n"
                "\t\t\tmodifier = {\n\t\t\t\tfactor = 0\n\t\t\t\tis_historical_focus_on = yes\n\t\t\t\tdate > 1941.8.1\n\t\t\t}\n"
                "\t\t}\n"
                "\t}\n"
                "\toperation_barbarossa_decision_ready_the_reich_and_heer_for_a_protracted_war = {\n"
                "\t\tai_will_do = {\n"
                "\t\t\tfactor = 500\n"
                "\t\t\tmodifier = {\n\t\t\t\tfactor = 0\n\t\t\t\tis_historical_focus_on = yes\n\t\t\t\tdate > 1941.8.1\n\t\t\t}\n"
                "\t\t}\n"
                "\t}\n"
                "\toperation_barbarossa_decision_launch_operation = {\n"
                "\t\tai_will_do = {\n\t\t\tbase = 0\n"
                "\t\t\tmodifier = {\n\t\t\t\tadd = 100\n"
                "\t\t\t\tset_temp_variable = { operation_id = 7 }\n"
                "\t\t\t\tis_war_room_operation_progress_phase_4_active = yes\n"
                "\t\t\t\tNOT = { surrender_progress > 0.05 }\n\t\t\t}\n"
                "\t\t\tmodifier = {\n\t\t\t\tadd = 100\n\t\t\t\tdate > 1941.8.1\n"
                "\t\t\t\tNOT = { surrender_progress > 0.05 }\n\t\t\t}\n"
                "\t\t}\n"
                "\t}\n"
                "}\n",
                encoding="utf-8",
            )
            ita_fp = root / "events" / "ITA_events.txt"
            ita_fp.parent.mkdir(parents=True, exist_ok=True)
            ita_fp.write_text(
                "country_event = {\n"
                "\tid = ITA_Invasion_of_Greece.4\n"
                "\ttrigger = {\n"
                "\t\ttag = ITA\n"
                "\t\thas_government = fascist\n"
                "\t\tis_in_faction_with = GER\n"
                "\t\thas_global_flag = ITA_Historical_Invasion_of_Greece\n"
                "\t}\n"
                "\toption = { name = ITA_Invasion_of_Greece.4.A }\n"
                "}\n",
                encoding="utf-8",
            )

            pre_errs = _verify_v221_europe_barbarossa_and_greece(root)
            self.assertGreaterEqual(len(pre_errs), 6, pre_errs)
            self.assertEqual(_patch_v221_europe_barbarossa_and_greece(root), 2)
            self.assertEqual(_patch_v221_europe_barbarossa_and_greece(root), 0)
            self.assertEqual(_verify_v221_europe_barbarossa_and_greece(root), [])

            dec_txt = dec_fp.read_text(encoding="utf-8")
            self.assertNotIn("date > 1941.8.1", dec_txt)
            self.assertIn("date > 1941.5.15", dec_txt)
            self.assertIn("date > 1941.4.20", dec_txt)
            self.assertEqual(dec_txt.count("factor = 2000"), 2)
            self.assertEqual(dec_txt.count("add = 2500"), 2)
            eff_mod_fp = Path(__file__).resolve().parent.parent / "mod/common/scripted_effects/_War_Room_Operations_scripted_effects.txt"
            eff_mod_txt = eff_mod_fp.read_text(encoding="utf-8")
            self.assertIn("DHGE_WAR_ROOM_BARBAROSSA_LAUNCH", eff_mod_txt)
            self.assertIn("DHGE_greece_tripartite_partition_done", ita_fp.read_text(encoding="utf-8"))
            for fp in (dec_fp, eff_mod_fp, ita_fp):
                ok, errs = check_brace_balance(fp.read_text(encoding="utf-8"))
                self.assertTrue(ok, f"{fp.name}: {errs}")

    def test_v221_patch19_eastasia_fixes(self) -> None:
        from dh_base_patch_specs import _patch_v221_eastasia_fixes, _verify_v221_eastasia_fixes

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ev = root / "events"
            ev.mkdir(parents=True, exist_ok=True)
            ai_fp = root / "common" / "ai_strategy" / "JAP.txt"
            ai_fp.parent.mkdir(parents=True, exist_ok=True)
            ai_fp.write_text(
                "JAP_Hold_Up_in_China = {\n"
                "\tenable = {\n"
                "\t\tAND = {\n"
                "\t\t\tAND = {\n"
                "\t\t\t\t613 = { # Nanjing\n"
                "\t\t\t\t\tis_controlled_by = JAP\n"
                "\t\t\t\t}\n"
                "\t\t\t}\n"
                "\t\t}\n"
                "\t}\n"
                "}\n"
                "JAP_Invade_Philippines = {\n"
                "\tai_strategy = {\n\t\ttype = invade\n\t\tid = MAL\n\t\tvalue = -200\n\t}\n"
                "\tai_strategy = {\n\t\ttype = invade\n\t\tid = SWK\n\t\tvalue = -200\n\t}\n"
                "\tai_strategy = {\n\t\ttype = invade\n\t\tid = BRU\n\t\tvalue = -200\n\t}\n"
                "\tai_strategy = {\n\t\ttype = invade\n\t\tid = DEI\n\t\tvalue = -200\n\t}\n"
                "}\n"
                "JAP_Invade_South_Asia = {\n"
                "\tenable = {\n"
                "\t\thas_war_with = DEI\n"
                "\t\thas_war_with = ENG\n"
                "\t\tOR = {\n"
                "\t\t\tNOT = { has_war_with = PHI }\n"
                "\t\t\tAND = {\n"
                "\t\t\t\t623 = { is_controlled_by_ROOT_or_ally = yes }\n"
                "\t\t\t\t327 = { is_controlled_by_ROOT_or_ally = yes }\n"
                "\t\t\t\t627 = { is_controlled_by_ROOT_or_ally = yes }\n"
                "\t\t\t}\n"
                "\t\t}\n"
                "\t\tnaval_strength_ratio = {\n"
                "\t\t\ttag = USA\n"
                "\t\t\tratio > 0.5\n"
                "\t\t}\n"
                "\t}\n"
                "}\n"
                "JAP_Invade_South_East_Asia = {\n"
                "\tenable = {\n"
                "\t\thas_war_with = DEI\n"
                "\t\thas_war_with = ENG\n"
                "\t\tOR = {\n"
                "\t\t\tis_ally_with = VIN\n"
                "\t\t\tis_ally_with = SIA\n"
                "\t\t}\n"
                "\t\tOR = {\n"
                "\t\t\tNOT = { has_war_with = PHI }\n"
                "\t\t\tPHI = {\n"
                "\t\t\t\tsurrender_progress > 0.5\n"
                "\t\t\t}\n"
                "\t\t}\n"
                "\t\tnaval_strength_ratio = {\n"
                "\t\t\ttag = USA\n"
                "\t\t\tratio > 0.5\n"
                "\t\t}\n"
                "\t}\n"
                "}\n",
                encoding="utf-8",
            )
            tf_fp = root / "common" / "ai_navy" / "taskforce" / "JAP_taskforce_templates.txt"
            tf_fp.parent.mkdir(parents=True, exist_ok=True)
            tf_fp.write_text(
                "JAP_Naval_Patrol = {\n"
                "\tallowed = { original_tag = JAP }\n"
                "\tai_will_do = { factor = 2 }\n"
                "\n"
                "\tmission = { naval_patrol }\n"
                "\n"
                "\tmin_composition = {\n"
                "\t\tdestroyer = { amount = 3 }\n"
                "\t}\n"
                "\toptimal_composition = {\n"
                "\t\theavy_cruiser = { amount = 2 }\n"
                "\t\tlight_cruiser = { amount = 3 }\n"
                "\t\tdestroyer = { amount = 6 }\n"
                "\t}\n"
                "}\n",
                encoding="utf-8",
            )
            fl_fp = root / "common" / "ai_navy" / "fleet" / "JAP_fleet_templates.txt"
            fl_fp.parent.mkdir(parents=True, exist_ok=True)
            fl_fp.write_text(
                "JAP_dominance_fleet_1 = {\n"
                "\trequired_taskforces = {\n"
                "\t\tJAP_Naval_Strike = 1\n"
                "\t\tJAP_Naval_Patrol = 2\n"
                "\t\tJAP_Naval_Invasion_Support = 1\n"
                "\t}\n"
                "\toptional_taskforces = {\n"
                "\t\tJAP_Naval_Strike = 10\n"
                "\t\tJAP_Naval_Patrol = 10\n"
                "\t\tJAP_Naval_Invasion_Support = 6\n"
                "\t}\n"
                "}\n",
                encoding="utf-8",
            )
            (ev / "JAP_events.txt").write_text(
                "country_event = {\n"
                "\tid = JAP_Indochina.2\n"
                "\toption = {\n"
                "\t\tname = JAP_Indochina.2.A\n"
                "\t\tJAP = {\n"
                "\t\t\tset_autonomy = {\n"
                "\t\t\t\ttarget = FRI\n"
                "\t\t\t\tautonomy_state = AUTONOMY_Imperial_Associate\n"
                "\t\t\t}\n"
                "\t\t}\n"
                "\t}\n"
                "}\n",
                encoding="utf-8",
            )

            pre_errs = _verify_v221_eastasia_fixes(root)
            self.assertGreaterEqual(len(pre_errs), 8, pre_errs)
            self.assertEqual(_patch_v221_eastasia_fixes(root), 4)
            self.assertEqual(_patch_v221_eastasia_fixes(root), 0)
            self.assertEqual(_verify_v221_eastasia_fixes(root), [])

            repo_root = Path(__file__).resolve().parent.parent
            sjw_fp = repo_root / "mod/events/Sino_Japanese_Conflict_events.txt"
            prc_fp = repo_root / "mod/events/PRC_events.txt"
            sjw_txt = sjw_fp.read_text(encoding="utf-8")
            prc_txt = prc_fp.read_text(encoding="utf-8")
            for tok in ("surrender_progress > 0.85", "num_divisions < 40", "date > 1941.12.7"):
                self.assertIn(tok, sjw_txt)
            for tok in ("DHGE_prc_long_march_handled", "DHGE_PRC_LONG_MARCH", "DHGE_prc_yanan_arrived"):
                self.assertIn(tok, prc_txt)
            for fp in (
                sjw_fp,
                prc_fp,
                ai_fp,
                tf_fp,
                fl_fp,
                ev / "JAP_events.txt",
            ):
                ok, errs = check_brace_balance(fp.read_text(encoding="utf-8"))
                self.assertTrue(ok, f"{fp.name}: {errs}")

    def test_v221_check_mod_four_permanent_guards(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tc = TestCheckMod()
            mod, dh, hooks, receipt = tc._create_base_fixture(Path(tmp))

            # Provide rule_groups.txt in dh fixture
            rg_fp = dh / "common" / "factions" / "rules" / "groups" / "rule_groups.txt"
            rg_fp.parent.mkdir(parents=True, exist_ok=True)
            rg_fp.write_text(
                "rule_group_ideology = {\n"
                "\trules = {\n"
                "\t\tjoining_rule_non_communist\n"
                "\t\tjoining_rule_non_fascist\n"
                "\t\tjoining_rule_democratic_non_aligned\n"
                "\t}\n"
                "}\n",
                encoding="utf-8",
            )

            # Positive fixtures: all 4 guards pass cleanly
            (mod / "common" / "scripted_effects").mkdir(parents=True, exist_ok=True)
            (mod / "common" / "scripted_effects" / "DHGE_v221_ok.txt").write_text(
                "DHGE_v221_ok_eff = {\n"
                "\tforce_update_map_mode = { mapmode = DHGE_econ_sphere_map_mode }\n"
                "\tlog = \"DHGE_TEST state=[FROM.GetID]\"\n"
                "}\n",
                encoding="utf-8",
            )
            (mod / "common" / "on_actions").mkdir(parents=True, exist_ok=True)
            (mod / "common" / "on_actions" / "DHGE_v221_ok_oa.txt").write_text(
                "on_actions = {\n\ton_monthly = {\n\t\teffect = {\n"
                "\t\t\tif = { limit = { check_variable = { num_owned_states > 0 } } add_political_power = 1 }\n"
                "\t\t}\n\t}\n}\n",
                encoding="utf-8",
            )
            (mod / "common" / "factions" / "goals").mkdir(parents=True, exist_ok=True)
            (mod / "common" / "factions" / "goals" / "DHGE_v221_ok_goal.txt").write_text(
                "faction_goal_ok = {\n\tcompleted = {\n\t\tcount_triggers = {\n\t\t\tamount = 2\n"
                "\t\t\t46 = { is_controlled_by = ROOT }\n\t\t\t229 = { is_controlled_by = ROOT }\n\t\t}\n\t}\n}\n",
                encoding="utf-8",
            )
            (mod / "common" / "factions" / "templates").mkdir(parents=True, exist_ok=True)
            (mod / "common" / "factions" / "templates" / "DHGE_v221_ok_fac.txt").write_text(
                "faction_template_ok = {\n\tdefault_rules = {\n\t\tjoining_rule_democratic_non_aligned\n\t}\n}\n",
                encoding="utf-8",
            )
            res_ok = check_mod(mod, dh, None, hooks, receipt)
            self.assertTrue(res_ok["ok"], res_ok["errors"])

            # Negative fixtures: trigger all 4 permanent v2.2.1 guards
            (mod / "common" / "scripted_effects" / "DHGE_v221_bad.txt").write_text(
                "DHGE_v221_bad_eff = {\n"
                "\tforce_update_map_mode = { map_mode = DHGE_econ_sphere_map_mode }\n"
                "\tlog = \"DHGE_TEST state=[FROM.GetId]\"\n"
                "}\n",
                encoding="utf-8",
            )
            (mod / "common" / "on_actions" / "DHGE_v221_bad_oa.txt").write_text(
                "on_actions = {\n\ton_monthly = {\n\t\teffect = {\n"
                "\t\t\tif = { limit = { num_of_owned_states > 0 } add_political_power = 1 }\n"
                "\t\t}\n\t}\n}\n",
                encoding="utf-8",
            )
            (mod / "common" / "factions" / "goals" / "DHGE_v221_bad_goal.txt").write_text(
                "faction_goal_bad = {\n\tcompleted = {\n\t\tcalc_true_if = {\n\t\t\tamount = 2\n"
                "\t\t\t46 = { is_controlled_by = ROOT }\n\t\t\t229 = { is_controlled_by = ROOT }\n\t\t}\n\t}\n}\n",
                encoding="utf-8",
            )
            (mod / "common" / "factions" / "templates" / "DHGE_v221_bad_fac.txt").write_text(
                "faction_template_bad = {\n\tdefault_rules = {\n"
                "\t\tjoining_rule_non_communist\n"
                "\t\tjoining_rule_non_fascist\n"
                "\t}\n}\n",
                encoding="utf-8",
            )
            res_bad = check_mod(mod, dh, None, hooks, receipt)
            self.assertFalse(res_bad["ok"])
            joined = "\n".join(res_bad["errors"])
            for tok in (
                "[mapmode-key-guard]",
                "[invalid-trigger-guard]",
                "num_of_owned_states",
                "calc_true_if",
                "[faction-rule-group-dup]",
                "rule_group_ideology",
                "[loc-token-case-guard]",
                "[FROM.GetId]",
            ):
                self.assertIn(tok, joined, f"Expected {tok!r} in:\n{joined}")


class TestV222IntegrationGates(unittest.TestCase):
    @staticmethod
    def _make_pdxmesh(locators: tuple[str, ...], bones: tuple[str, ...]) -> bytes:
        chunks = [b"@@b@"]
        if locators:
            chunks.append(b"[locator\x00")
            for loc in locators:
                chunks.append(b"[[" + loc.encode("utf-8") + b"\x00")
        if bones:
            chunks.append(b"[skeleton\x00")
            for bone in bones:
                chunks.append(b"[[" + bone.encode("utf-8") + b"\x00")
        return b"".join(chunks)

    def test_v222_patch18c_and_move_focus_after(self) -> None:
        from build_ai_plan_override import apply_single_patch
        from dh_base_patch_specs import (
            _patch_v221_europe_barbarossa_and_greece,
            _verify_v221_europe_barbarossa_and_greece,
        )

        # 1. Patch 18-C: initiate_aufbau_ost AI money guard
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            trig_fp = root / "common" / "scripted_triggers" / "_War_Room_Operations_scripted_triggers.txt"
            trig_fp.parent.mkdir(parents=True, exist_ok=True)
            trig_fp.write_bytes(
                (
                    "war_room_operation_decision_available_trigger_operation_barbarossa_decision_initiate_aufbau_ost = {\r\n"
                    "\thas_not_launched_war_room_operation = yes\r\n"
                    "\thas_political_power > 49\r\n"
                    "\tset_temp_variable = { amount_of_money_to_check = 200 }\r\n"
                    "\thas_specific_amount_of_money_with_inflation_included = yes\r\n"
                    "}\r\n"
                ).encode("utf-8")
            )
            pre = _verify_v221_europe_barbarossa_and_greece(root)
            self.assertEqual(len(pre), 1, pre)
            self.assertEqual(_patch_v221_europe_barbarossa_and_greece(root), 1)
            self.assertEqual(_patch_v221_europe_barbarossa_and_greece(root), 0)
            self.assertEqual(_verify_v221_europe_barbarossa_and_greece(root), [])
            raw = trig_fp.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
            self.assertIn(b"\r\n", raw)
            txt = raw.decode("utf-8")
            self.assertIn("is_ai = yes", txt)
            self.assertIn("has_specific_amount_of_money_with_inflation_included = yes", txt)
            ok, errs = check_brace_balance(txt)
            self.assertTrue(ok, errs)

        # 2. move_focus_after op in build_ai_plan_override
        plan_txt = (
            "GER_Historical = {\r\n"
            "\tai_national_focuses = {\r\n"
            "\t\tGER_Bewegungskrieg\r\n"
            "\t\tGER_SS_Fuhrungshauptamt\r\n"
            "\t\tGER_SS_Freiwillige_Divisions\r\n"
            "\t\tGER_Secure_the_North\r\n"
            "\t\tGER_Around_the_Maginot\r\n"
            "\t}\r\n"
            "}\r\n"
        )
        out1, rec1 = apply_single_patch(
            plan_txt,
            {"op": "move_focus_after", "plan_id": "GER_Historical", "anchor": "GER_Bewegungskrieg", "focus": "GER_Secure_the_North"},
        )
        out2, rec2 = apply_single_patch(
            out1,
            {"op": "move_focus_after", "plan_id": "GER_Historical", "anchor": "GER_SS_Fuhrungshauptamt", "focus": "GER_Around_the_Maginot"},
        )
        self.assertEqual(rec1["status"], "applied")
        self.assertEqual(rec2["status"], "applied")
        self.assertLess(out2.index("GER_Secure_the_North"), out2.index("GER_SS_Fuhrungshauptamt"))
        self.assertLess(out2.index("GER_Around_the_Maginot"), out2.index("GER_SS_Freiwillige_Divisions"))

    def test_v222_patch19_eastasia_v2_raw_and_preserve_base_idempotent(self) -> None:
        from dh_base_patch_specs import _patch_v221_eastasia_fixes, _verify_v221_eastasia_fixes

        def _write_jap_fixture(root: Path, *, already_v221: bool) -> None:
            ai_fp = root / "common" / "ai_strategy" / "JAP.txt"
            ai_fp.parent.mkdir(parents=True, exist_ok=True)
            inv_val = "0" if already_v221 else "-200"
            sa_en = (
                "\tenable = {\n\t\thas_war_with = DEI\n\t\thas_war_with = ENG\n"
                "\t\t# [Shattered Dawn v2.2.1] Unblock\n"
                "\t\tnaval_strength_ratio = {\n\t\t\ttag = USA\n\t\t\tratio > 0.35\n\t\t}\n\t}\n"
                if already_v221
                else "\tenable = {\n\t\thas_war_with = DEI\n\t\thas_war_with = ENG\n"
                "\t\tOR = {\n\t\t\tNOT = { has_war_with = PHI }\n\t\t\tAND = {\n"
                "\t\t\t\t623 = { is_controlled_by_ROOT_or_ally = yes }\n"
                "\t\t\t\t327 = { is_controlled_by_ROOT_or_ally = yes }\n"
                "\t\t\t\t627 = { is_controlled_by_ROOT_or_ally = yes }\n\t\t\t}\n\t\t}\n"
                "\t\tnaval_strength_ratio = {\n\t\t\ttag = USA\n\t\t\tratio > 0.5\n\t\t}\n\t}\n"
            )
            sea_en = (
                "\tenable = {\n\t\thas_war_with = DEI\n\t\thas_war_with = ENG\n"
                "\t\tOR = {\n\t\t\tis_ally_with = VIN\n\t\t\tis_ally_with = SIA\n\t\t}\n"
                "\t\t# [Shattered Dawn v2.2.1] Unblock\n"
                "\t\tnaval_strength_ratio = {\n\t\t\ttag = USA\n\t\t\tratio > 0.35\n\t\t}\n\t}\n"
                if already_v221
                else "\tenable = {\n\t\thas_war_with = DEI\n\t\thas_war_with = ENG\n"
                "\t\tOR = {\n\t\t\tis_ally_with = VIN\n\t\t\tis_ally_with = SIA\n\t\t}\n"
                "\t\tOR = {\n\t\t\tNOT = { has_war_with = PHI }\n\t\t\tPHI = {\n\t\t\t\tsurrender_progress > 0.5\n\t\t\t}\n\t\t}\n"
                "\t\tnaval_strength_ratio = {\n\t\t\ttag = USA\n\t\t\tratio > 0.5\n\t\t}\n\t}\n"
            )
            ai_fp.write_text(
                "JAP_Invade_Philippines = {\n"
                "\tai_strategy = {\n\t\ttype = naval_dominance\n\t\tid = 486 # Sulu Sea\n\t\tvalue = 75\n\t}\n"
                "\tai_strategy = {\n\t\ttype = front_control\n\t\ttag = PHI\n\t\tordertype = front\n"
                "\t\texecution_type = rush_weak\n\t\texecute_order = no\n\t\tmanual_attack = yes\n\t}\n"
                f"\tai_strategy = {{\n\t\ttype = invade\n\t\tid = MAL\n\t\tvalue = {inv_val}\n\t}}\n"
                f"\tai_strategy = {{\n\t\ttype = invade\n\t\tid = SWK\n\t\tvalue = {inv_val}\n\t}}\n"
                f"\tai_strategy = {{\n\t\ttype = invade\n\t\tid = BRU\n\t\tvalue = {inv_val}\n\t}}\n"
                f"\tai_strategy = {{\n\t\ttype = invade\n\t\tid = DEI\n\t\tvalue = {inv_val}\n\t}}\n"
                "}\n"
                f"JAP_Invade_South_Asia = {{\n{sa_en}"
                "\tai_strategy = {\n\t\ttype = invade\n\t\tid = MAL\n\t\tvalue = -200\n\t}\n}\n"
                f"JAP_Invade_South_East_Asia = {{\n{sea_en}"
                "\tai_strategy = {\n\t\ttype = invade\n\t\tid = DEI\n\t\tvalue = -100\n\t}\n}\n"
                "JAP_Conquer_Borneo = {\n\tenable = {\n\t\tnaval_strength_ratio = {\n\t\t\ttag = USA\n\t\t\tratio > 0.5\n\t\t}\n\t}\n}\n"
                "JAP_Southern_Air = {\n\tenable = {\n\t\tnaval_strength_ratio = {\n\t\t\ttag = USA\n\t\t\tratio > 0.5\n\t\t}\n\t}\n}\n"
                "JAP_Protect_Our_Expansion = {\n\tenable = {\n\t\thas_war = yes\n\t\tdate > 1942.1.1\n\t}\n"
                "\tai_strategy = {\n\t\ttype = put_unit_buffers\n\t\tratio = 0.5\n\t\tsubtract_fronts_from_need = no\n\t}\n}\n"
                "JAP_If_USA_Gets_Too_Strong_Stop_Invading = {\n\tenable = {\n\t\thas_war_with = USA\n\t}\n}\n"
                "JAP_Protect_Home = {\n\tenable = {\n\t\tOR = {\n\t\t\tdate > 1941.10.1\n\t\t\thas_war_with = USA\n\t\t}\n\t}\n"
                "\tai_strategy = {\n\t\ttype = put_unit_buffers\n\t\tratio = 0.3\n\t}\n"
                "\tai_strategy = {\n\t\ttype = garrison\n\t\tvalue = 60\n\t}\n}\n"
                "JAP_Protect_Home_Less = {\n\tenable = {\n\t\tOR = {\n\t\t\tdate > 1941.10.1\n\t\t\thas_war_with = USA\n\t\t}\n\t}\n"
                "\tai_strategy = {\n\t\ttype = put_unit_buffers\n\t\tratio = 0.2\n\t}\n}\n",
                encoding="utf-8",
            )
            tf_fp = root / "common" / "ai_navy" / "taskforce" / "JAP_taskforce_templates.txt"
            tf_fp.parent.mkdir(parents=True, exist_ok=True)
            patrol_raw = (
                "JAP_Naval_Patrol = {\n\tallowed = { original_tag = JAP }\n\tai_will_do = { factor = 2 }\n"
                "\tmission = { naval_patrol }\n\tmin_composition = { destroyer = { amount = 3 } }\n}\n"
            )
            patrol_v221 = (
                "JAP_Naval_Patrol = {\n\tallowed = { original_tag = JAP }\n\tai_will_do = { factor = 10 }\n"
                "\tmission = { naval_patrol }\n\tmin_composition = { light_cruiser = { amount = 1 } }\n}\n\n"
                "JAP_Patrol_Dominance = {\n\tallowed = { original_tag = JAP }\n\tai_will_do = { factor = 10 }\n"
                "\tmission = { naval_patrol }\n\tmin_composition = { heavy_cruiser = { amount = 1 } }\n}\n"
            )
            tf_fp.write_text(
                "JAP_Naval_Strike = {\n\toptimal_composition = {\n\t\tsubmarine = { amount = 2 }\n\t}\n}\n\n"
                + (patrol_v221 if already_v221 else patrol_raw)
                + "\nJAP_Naval_Invasion_Support = {\n\toptimal_composition = {\n\t\tcarrier = { amount = 2 }\n\t\tsubmarine = { amount = 4 }\n\t}\n}\n\n"
                "JAP_Convoy_Raiding = {\n\toptimal_composition = {\n\t\tlight_cruiser = { amount = 1 }\n\t\tdestroyer = { amount = 2 }\n\t\tsubmarine = { amount = 4 }\n\t}\n}\n",
                encoding="utf-8",
            )
            fl_fp = root / "common" / "ai_navy" / "fleet" / "JAP_fleet_templates.txt"
            fl_fp.parent.mkdir(parents=True, exist_ok=True)
            fl_fp.write_text(
                (
                    "JAP_dominance_fleet_1 = {\n\trequired_taskforces = {\n\t\tJAP_Naval_Strike = 1\n"
                    "\t\tJAP_Patrol_Dominance = 2\n\t\tJAP_Naval_Patrol = 6\n\t\tJAP_Naval_Invasion_Support = 2\n\t}\n}\n\n"
                    if already_v221
                    else "JAP_dominance_fleet_1 = {\n\trequired_taskforces = {\n\t\tJAP_Naval_Strike = 1\n\t\tJAP_Naval_Patrol = 2\n\t}\n}\n\n"
                )
                + "JAP_raiding_fleet_2 = {\n\toptional_taskforces = {\n\t\tJAP_Naval_Strike = 1\n\t\tJAP_Naval_Invasion_Support = 1\n\t}\n}\n\n"
                "JAP_escort_fleet_3 = {\n\toptional_taskforces = {\n\t\tJAP_Naval_Strike = 1\n\t}\n}\n\n"
                "JAP_minelaying_fleet_4 = {\n\toptional_taskforces = {\n\t\tJAP_Naval_Strike = 1\n\t}\n}\n",
                encoding="utf-8",
            )
            goals_fp = root / "common" / "ai_navy" / "goals" / "goals_JAP.txt"
            goals_fp.parent.mkdir(parents=True, exist_ok=True)
            goals_fp.write_text(
                "JAP_naval_invasion_support = {\n\tmin_priority = 50\n\tmax_priority = 100\n}\n\n"
                "JAP_naval_dominance = {\n\tmin_priority = 30\n\tmax_priority = 60\n}\n",
                encoding="utf-8",
            )

        with tempfile.TemporaryDirectory() as tmp1, tempfile.TemporaryDirectory() as tmp2:
            r_raw, r_v221 = Path(tmp1), Path(tmp2)
            _write_jap_fixture(r_raw, already_v221=False)
            _write_jap_fixture(r_v221, already_v221=True)

            for r in (r_raw, r_v221):
                self.assertGreater(len(_verify_v221_eastasia_fixes(r)), 0)
                self.assertEqual(_patch_v221_eastasia_fixes(r), 4)
                self.assertEqual(_patch_v221_eastasia_fixes(r), 0)
                self.assertEqual(_verify_v221_eastasia_fixes(r), [])

            for rel in (
                "common/ai_navy/taskforce/JAP_taskforce_templates.txt",
                "common/ai_navy/fleet/JAP_fleet_templates.txt",
                "common/ai_navy/goals/goals_JAP.txt",
            ):
                self.assertEqual((r_raw / rel).read_bytes(), (r_v221 / rel).read_bytes(), rel)

    def test_v222_patch20_den_ita_infantry_head_idempotent(self) -> None:
        import dh_base_patch_specs as specs

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ent_dir = root / "gfx" / "entities"
            ent_dir.mkdir(parents=True)
            for stub in specs.DLC_ENTITY_ZERO_STUBS:
                (ent_dir / stub).write_bytes(b"")
            den_fp = ent_dir / "DH_infantry_DEN.asset"
            den_fp.write_bytes(
                (
                    'entity = {\r\n'
                    '\tname = "DEN_infantry_entity"\r\n'
                    '\tstate = { name = "idle" animation = "long_idle03"\r\n'
                    '\t\tevent = { time = 0 node = "head" particle = "cigarette_smoke_particle"  keep_particle = yes }\r\n'
                    '\t}\r\n'
                    '\tstate = { name = "idle" animation = "long_idle04" }\r\n'
                    '}\r\n'
                ).encode("utf-8")
            )
            ita_fp = ent_dir / "DH_infantry_ITA.asset"
            ita_fp.write_bytes(
                (
                    'entity = {\r\n'
                    '\tname = "ITA_light_infantry_entity"\r\n'
                    '\tstate = { name = "idle" animation = "long_idle03"\r\n'
                    '\t\tevent = { time = 0 node = "head" particle = "cigarette_smoke_particle"  keep_particle = yes }\r\n'
                    '\t}\r\n'
                    '}\r\n'
                    'entity = {\r\n'
                    '\tname = "ITA_light_infantry_2_entity"\r\n'
                    '\tstate = { name = "idle" animation = "long_idle03"\r\n'
                    '\t\tevent = { time = 0 node = "head" particle = "cigarette_smoke_particle"  keep_particle = yes }\r\n'
                    '\t}\r\n'
                    '}\r\n'
                ).encode("utf-8")
            )

            pre = specs.verify_all_base_patches(root)
            self.assertEqual(len(pre), 3, pre)
            self.assertEqual(specs.apply_all_base_patches(root), 2)
            self.assertEqual(specs.apply_all_base_patches(root), 0)
            self.assertEqual(specs.verify_all_base_patches(root), [])
            for fp in (den_fp, ita_fp):
                raw = fp.read_bytes()
                self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
                self.assertIn(b"\r\n", raw)
                txt = raw.decode("utf-8")
                self.assertNotIn('node = "head"', txt)
                ok, errs = check_brace_balance(txt)
                self.assertTrue(ok, errs)

    def test_v222_gate8_multistate_union_and_downstream_cloner(self) -> None:
        import audit_all_entity_nodes as gate8
        import dh_base_patch_specs as specs

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            van = base / "vanilla"
            dlc = van / "dlc" / "dlc001_aat"
            rel = base / "rel"
            mod = base / "mod"
            for d in (van / "gfx", dlc / "gfx" / "entities", dlc / "gfx" / "models", rel / "gfx" / "entities", rel / "gfx" / "models", mod / "gfx"):
                d.mkdir(parents=True, exist_ok=True)

            # REL mesh has 'back_mid_head' only (NO 'head'); DLC mesh has 'head' only (NO 'back_mid_head')
            (rel / "gfx" / "models" / "DEN_1940.mesh").write_bytes(
                self._make_pdxmesh(("back_mid|head|head",), ("back_mid_head",))
            )
            (dlc / "gfx" / "models" / "NOR_inf.mesh").write_bytes(
                self._make_pdxmesh(("head",), ("head",))
            )
            (rel / "gfx" / "entities" / "DH_meshes.gfx").write_text(
                'objectTypes = {\n\tpdxmesh = { name = "DEN_infantry_1940_mesh" file = "gfx/models/DEN_1940.mesh" }\n}\n',
                encoding="utf-8",
            )
            (dlc / "gfx" / "entities" / "AAT_meshes.gfx").write_text(
                'objectTypes = {\n\tpdxmesh = { name = "NOR_infantry_mesh" file = "gfx/models/NOR_inf.mesh" }\n}\n',
                encoding="utf-8",
            )
            den_asset = rel / "gfx" / "entities" / "DH_infantry_DEN.asset"
            den_asset.write_text(
                'entity = {\n'
                '\tname = "DEN_infantry_entity"\n'
                '\tpdxmesh = "DEN_infantry_1940_mesh"\n'
                '\tstate = { name = "idle" animation = "idle" }\n'
                '\tstate = { name = "idle" animation = "long_idle03"\n'
                '\t\tevent = { time = 0 node = "head" particle = "cigarette_smoke_particle" keep_particle = yes }\n'
                '\t}\n'
                '\tstate = { name = "idle" animation = "long_idle04" }\n'
                '}\n',
                encoding="utf-8",
            )
            (dlc / "gfx" / "entities" / "AAT_units_infantry.asset").write_text(
                'entity = {\n'
                '\tname = "NOR_infantry_entity"\n'
                '\tclone = "DEN_infantry_entity"\n'
                '\tpdxmesh = "NOR_infantry_mesh"\n'
                '}\n',
                encoding="utf-8",
            )

            # 1. BEFORE Patch 20: multi-state union catches missing 'head' in block #2 despite block #3 having no node
            res_before = gate8.run_audit(rel, mod, van)
            self.assertEqual(res_before["downstream_van_dlc_cloners"], 1)
            self.assertEqual(len(res_before["findings_event"]), 1)
            self.assertEqual(res_before["findings_event"][0]["entity"], "DEN_infantry_entity")
            self.assertIn("head", res_before["findings_event"][0]["missing"])

            # 2. Negative guard: remapping head -> back_mid_head breaks downstream DLC cloner NOR_infantry_entity
            den_txt = den_asset.read_text(encoding="utf-8")
            den_asset.write_text(den_txt.replace('node = "head"', 'node = "back_mid_head"'), encoding="utf-8")
            res_remap = gate8.run_audit(rel, mod, van)
            self.assertEqual(len(res_remap["findings_event"]), 1)
            self.assertEqual(res_remap["findings_event"][0]["layer"], "DLC")
            self.assertEqual(res_remap["findings_event"][0]["entity"], "NOR_infantry_entity")
            self.assertIn("back_mid_head", res_remap["findings_event"][0]["missing"])

            # 3. Restore and apply Patch 20 strip: BOTH REL entity and downstream DLC cloner pass with 0 findings
            den_asset.write_text(den_txt, encoding="utf-8")
            for stub in specs.DLC_ENTITY_ZERO_STUBS:
                (rel / "gfx" / "entities" / stub).write_bytes(b"")
            self.assertEqual(specs.apply_all_base_patches(rel), 1)
            self.assertEqual(specs.apply_all_base_patches(rel), 0)
            self.assertEqual(specs.verify_all_base_patches(rel), [])
            res_after = gate8.run_audit(rel, mod, van)
            self.assertEqual(res_after["findings_event"], [])
            self.assertEqual(res_after["findings_attach"], [])
            self.assertEqual(res_after["findings_attach_target"], [])
            self.assertEqual(res_after["unresolved_meshes"], [])


class TestV230IntegrationGates(unittest.TestCase):
    def test_v230_tag_registry_408_active_and_colors_unique(self) -> None:
        import re

        repo = Path(__file__).resolve().parent.parent
        reg = json.loads((repo / "tools" / "tag_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(reg["mod_version"], "v4.9.1")
        self.assertIn("mod/common/country_tags/DHGE_v230_expansion_tags.txt", reg["sources"])
        summary = reg["summary"]
        self.assertEqual(summary["dhge_v230_expansion_static"], 49)
        self.assertEqual(summary["active_static_total"], 436)
        self.assertEqual(summary["planned_v230_static"], 0)
        self.assertEqual(summary["planned_v300_static"], 0)
        self.assertEqual(summary["planned_post_v200_total"], 0)
        self.assertEqual(summary["total_unique_3char_codes_registered"], 522)
        self.assertEqual(summary["collisions"], 0)

        active = [k for k, v in reg["static_tags"].items() if v.get("status") == "active"]
        v230 = {k for k, v in reg["static_tags"].items() if v.get("source") == "dhge_v230" and v.get("status") == "active"}
        self.assertEqual(len(active), 436)
        self.assertEqual(len(v230), 49)
        self.assertEqual(sum(1 for v in reg["static_tags"].values() if v.get("status") == "planned_v230"), 0)

        colors_txt = (repo / "mod" / "common" / "countries" / "colors.txt").read_text(encoding="utf-8")
        color_tags = re.findall(r"(?m)^([A-Z0-9]{3})\s*=\s*\{", colors_txt)
        self.assertEqual(len(color_tags), len(set(color_tags)), "Duplicate TAG in mod/common/countries/colors.txt")
        self.assertTrue(v230.issubset(set(color_tags)), f"Missing v2.3.0 color blocks: {sorted(v230 - set(color_tags))}")

    def test_v230_check_mod_18_overhaul_trees_and_strict_lists(self) -> None:
        from check_mod import (
            SGUI_V220_STRICT_FILES,
            STATE_DYNMOD_STRICT_FILES,
            V21_OVERHAUL_TREES,
            V22_ZERO_SHORT_TREES,
        )

        v230_trees = {
            "DHGE_usa_focus.txt",
            "DHGE_jap_focus.txt",
            "DHGE_chi_focus.txt",
            "DHGE_pol_focus.txt",
            "DHGE_spa_focus.txt",
            "DHGE_wei_focus.txt",
            "DHGE_mil_focus.txt",
            "DHGE_sa_focus.txt",
            "DHGE_red_focus.txt",
        }
        self.assertEqual(len(V21_OVERHAUL_TREES), 129)
        self.assertEqual(len(V22_ZERO_SHORT_TREES), 129)
        self.assertTrue(v230_trees.issubset(V21_OVERHAUL_TREES))
        self.assertTrue(v230_trees.issubset(V22_ZERO_SHORT_TREES))
        self.assertIn("DHGE_v230_governance_modifiers.txt", STATE_DYNMOD_STRICT_FILES)
        for sgui in ("DHGE_usa_contracts_gui.txt", "DHGE_construction_speed_gui.txt", "DHGE_state_transfer_gui.txt"):
            self.assertIn(sgui, SGUI_V220_STRICT_FILES)

    def test_v230_patch21_subideologies_idempotent(self) -> None:
        from dh_base_patch_specs import (
            V230_SUBIDEOLOGY_INSERTIONS,
            _patch_v230_curated_subideologies,
            _verify_v230_curated_subideologies,
        )

        self.assertEqual(sum(len(v) for v in V230_SUBIDEOLOGY_INSERTIONS.values()), 47)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fp = root / "common" / "ideologies" / "00_ideologies.txt"
            fp.parent.mkdir(parents=True, exist_ok=True)
            fp.write_bytes(
                (
                    "ideologies = {\r\n"
                    "\tfascist = {\r\n\t\ttypes = {\r\n\t\t\tfascism = {\r\n\t\t\t}\r\n\t\t}\r\n\t}\r\n"
                    "\tauthoritarian = {\r\n\t\ttypes = {\r\n\t\t\tdespotism = {\r\n\t\t\t}\r\n\t\t}\r\n\t}\r\n"
                    "\tdemocratic = {\r\n\t\ttypes = {\r\n\t\t\tliberalism = {\r\n\t\t\t}\r\n\t\t}\r\n\t}\r\n"
                    "\tsocialist = {\r\n\t\ttypes = {\r\n\t\t\tsocial_democracy = {\r\n\t\t\t}\r\n\t\t}\r\n\t}\r\n"
                    "\tcommunist = {\r\n\t\ttypes = {\r\n\t\t\tstalinism = {\r\n\t\t\t}\r\n\t\t}\r\n\t}\r\n"
                    "}\r\n"
                ).encode("utf-8")
            )
            self.assertEqual(len(_verify_v230_curated_subideologies(root)), 5)
            self.assertEqual(_patch_v230_curated_subideologies(root), 1)
            self.assertEqual(_patch_v230_curated_subideologies(root), 0)
            self.assertEqual(_verify_v230_curated_subideologies(root), [])
            raw = fp.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
            self.assertIn(b"\r\n", raw)
            txt = raw.decode("utf-8")
            self.assertEqual(txt.count("can_be_randomly_selected = no"), 47)
            for base_id in ("fascism", "despotism", "liberalism", "social_democracy", "stalinism"):
                self.assertIn(f"{base_id} = {{", txt)
            ok, errs = check_brace_balance(txt)
            self.assertTrue(ok, errs)

    def test_v230_patch22_upkeep_and_patch23_fiscal_decisions_idempotent(self) -> None:
        from dh_base_patch_specs import (
            _patch_v230_naval_air_money_upkeep,
            _verify_v230_naval_air_money_upkeep,
        )

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            trig_fp = root / "common" / "scripted_triggers" / "_money_scripted_triggers.txt"
            trig_fp.parent.mkdir(parents=True, exist_ok=True)
            trig_fp.write_text(
                "calculate_money_expenses = {\n"
                "\tset_temp_variable = { total_expenses_temp = 0 }\n"
                "\t# Army Spending Affecting Modifiers:\n"
                "\tcalculate_army_spending_modifiers = yes\n"
                "}\n",
                encoding="utf-8",
            )
            self.assertTrue(_verify_v230_naval_air_money_upkeep(root))
            self.assertEqual(_patch_v230_naval_air_money_upkeep(root), 1)
            self.assertEqual(_patch_v230_naval_air_money_upkeep(root), 0)
            self.assertEqual(_verify_v230_naval_air_money_upkeep(root), [])
            txt = trig_fp.read_text(encoding="utf-8")
            self.assertFalse(trig_fp.read_bytes().startswith(b"\xef\xbb\xbf"))
            ok, errs = check_brace_balance(txt)
            self.assertTrue(ok, f"{trig_fp.name}: {errs}")

    def test_v230_version_and_man_single_canonical_bop(self) -> None:
        import re

        import build_standalone_release as bsr

        repo = Path(__file__).resolve().parent.parent
        self.assertEqual(bsr.VERSION, "4.9.1")
        desc = (repo / "mod" / "descriptor.mod").read_text(encoding="utf-8")
        self.assertIn('version="4.9.1"', desc)
        for fp in (repo / "mod").rglob("*.txt"):
            nc = re.sub(r"#[^\n]*", "", fp.read_text(encoding="utf-8-sig", errors="ignore"))
            self.assertNotIn("DHGE_man_power_bop", nc, f"Legacy MAN BOP still active in {fp}")


class TestV240IntegrationGates(unittest.TestCase):
    """Wave B v2.4.0 integration gates: tech DAG, 12-bucket auto-research, units, SP/raids, SGUI, version."""

    LOCKED_SUBUNITS = (
        "dhge_div_hq_foot",
        "dhge_div_hq_mot",
        "dhge_div_hq_mech",
        "dhge_div_hq_para",
        "dhge_jungle_support",
        "dhge_assault_pioneer",
        "jaeger",
        "jungletroop",
        "desertinfantry",
        "light_sp_artillery_battalion",
        "heavy_sp_artillery_battalion",
        "light_tank_destroyer_battalion",
        "heavy_tank_destroyer_battalion",
        "light_sp_anti_air_battalion",
        "heavy_sp_anti_air_battalion",
        "dhge_sam_battery",
        "dhge_heli_recon",
        "dhge_heli_medevac",
        "dhge_heli_logistics",
    )

    LOCKED_EQUIPMENTS = (
        "light_sp_artillery_equipment_1938",
        "light_sp_artillery_equipment_1942",
        "heavy_sp_artillery_equipment_1942",
        "heavy_sp_artillery_equipment_1945",
        "light_tank_destroyer_equipment_1939",
        "light_tank_destroyer_equipment_1942",
        "heavy_tank_destroyer_equipment_1943",
        "heavy_tank_destroyer_equipment_1945",
        "light_sp_anti_air_equipment_1939",
        "light_sp_anti_air_equipment_1943",
        "heavy_sp_anti_air_equipment_1943",
        "heavy_sp_anti_air_equipment_1945",
        "sam_equipment_1952",
        "sam_equipment_1956",
        "dhge_ifv_equipment_1955",
        "dhge_mbt_equipment_1950",
        "dhge_mbt_equipment_1956",
        "dhge_ssn_equipment_1956",
    )

    EXPECTED_SP_PROJECTS = (
        "sp_dhge_proximity_fuze",
        "sp_dhge_radar_chain",
        "sp_dhge_jet_turbine",
        "sp_dhge_heavy_water_reactor",
        "sp_dhge_thermonuclear_device",
        "sp_dhge_ballistic_missile",
        "sp_dhge_nuclear_submarine",
        "sp_dhge_sam_network",
        "sp_dhge_utility_helicopter",
    )

    EXPECTED_RAIDS = (
        "dhge_raid_ruhr_dams",
        "dhge_raid_heavy_water",
        "dhge_raid_uboat_pens",
        "dhge_raid_radar_station",
        "dhge_raid_fuel_refinery",
    )

    def test_v240_tech_count_and_zero_dag_cycles(self) -> None:
        from collections import defaultdict, deque

        import extract_dh_catalog as edc

        repo = Path(__file__).resolve().parent.parent
        base_dir = repo / "release_standalone" / "ShatteredDawn"
        mod_dir = repo / "mod"
        if base_dir.is_dir():
            techs = edc.extract_technologies(base_dir, mod_dir=mod_dir)
        else:
            techs = json.loads((repo / "baseline" / "dh_catalog.json").read_text(encoding="utf-8"))["technologies"]

        self.assertEqual(len(techs), 792)
        indeg = {tid: 0 for tid in techs}
        children: dict[str, list[str]] = defaultdict(list)
        for tid, info in techs.items():
            for pre in info.get("prerequisites") or []:
                if pre in techs:
                    children[pre].append(tid)
                    indeg[tid] += 1
        q = deque(tid for tid, d in indeg.items() if d == 0)
        visited = 0
        while q:
            cur = q.popleft()
            visited += 1
            for nxt in children[cur]:
                indeg[nxt] -= 1
                if indeg[nxt] == 0:
                    q.append(nxt)
        self.assertEqual(visited, 792, f"DAG cycle detected: {792 - visited} nodes stuck")

        # Verify DHGE_SSN_Nuclear_Submarine_1956 wraps sub_visibility inside submarine = { ... }
        sea_txt = (mod_dir / "common" / "technologies" / "SEA_Screens.txt").read_text(encoding="utf-8")
        self.assertNotRegex(sea_txt, r"(?m)^\t\tsub_visibility\s*=")
        self.assertRegex(sea_txt, r"submarine\s*=\s*\{\s*sub_visibility\s*=\s*-0\.10\s*\}")

    def test_v240_gen_auto_research_12_domains_and_bucket_cap(self) -> None:
        import re

        import gen_auto_research as gar

        repo = Path(__file__).resolve().parent.parent
        self.assertEqual(gar.BASE_TECH_COST_DAYS, 90.0)
        self.assertLessEqual(gar.BUCKET_SIZE, 50)
        self.assertEqual(gar.DOMAIN_COUNT, 12)
        self.assertEqual(len(gar.FILE_TO_DOMAIN), 12)
        self.assertEqual(set(gar.FILE_TO_DOMAIN.values()), set(range(1, 13)))

        manifest = json.loads((repo / "baseline" / "auto_research_manifest.json").read_text(encoding="utf-8"))
        st = manifest["stats"]
        self.assertEqual(st["total_catalog"], 792)
        self.assertEqual(st["eligible"], 766)
        self.assertEqual(st["skipped_xor"], 0)
        self.assertEqual(st["self_loops_cleaned"], 0)
        self.assertEqual(st["domain_count"], 12)
        self.assertLessEqual(st["bucket_size"], 50)

        gen_txt = (repo / "mod" / "common" / "scripted_effects" / "DHGE_auto_research_gen_effects.txt").read_text(
            encoding="utf-8"
        )
        caller_txt = (repo / "mod" / "common" / "scripted_effects" / "DHGE_auto_research_effects.txt").read_text(
            encoding="utf-8"
        )
        for d in range(1, 13):
            self.assertIn(f"DHGE_ar_pick_b{d}_normal = {{", gen_txt)
            self.assertIn(f"DHGE_ar_pick_b{d}_normal = yes", caller_txt)

        cur_chain = 0
        max_chain = 0
        for line in gen_txt.splitlines():
            s = line.lstrip()
            if s.startswith("if = {") and "DHGE_ar_pid = 0" not in s and "greater_than_or_equals" not in s:
                cur_chain = 1
            elif s.startswith("else_if = {") and "greater_than_or_equals" not in s:
                cur_chain += 1
            elif s == "}":
                cur_chain = 0
            if cur_chain > max_chain:
                max_chain = cur_chain
        self.assertLessEqual(max_chain, 50, f"Auto-research if/else_if leaf chain exceeded 50: {max_chain}")

    def test_v240_locked_subunits_and_equipments_present_and_unlocked(self) -> None:
        import extract_dh_catalog as edc

        repo = Path(__file__).resolve().parent.parent
        mod_dir = repo / "mod"
        self.assertEqual(len(self.LOCKED_SUBUNITS), 19)
        self.assertEqual(len(self.LOCKED_EQUIPMENTS), 18)

        subunits = edc.extract_sub_units(mod_dir)
        equipments = edc.extract_equipments(mod_dir)
        techs = edc.extract_technologies(mod_dir)

        unlocked_sub = {s for info in techs.values() for s in info.get("enable_subunits", [])}
        unlocked_eq = {e for info in techs.values() for e in info.get("enable_equipments", [])}

        missing_su = [s for s in self.LOCKED_SUBUNITS if s not in subunits]
        missing_eq = [e for e in self.LOCKED_EQUIPMENTS if e not in equipments]
        unwired_su = [s for s in self.LOCKED_SUBUNITS if s not in unlocked_sub]
        unwired_eq = [e for e in self.LOCKED_EQUIPMENTS if e not in unlocked_eq]
        self.assertEqual(missing_su, [], f"Missing locked subunits: {missing_su}")
        self.assertEqual(missing_eq, [], f"Missing locked equipments: {missing_eq}")
        self.assertEqual(unwired_su, [], f"Subunits not unlocked by tech: {unwired_su}")
        self.assertEqual(unwired_eq, [], f"Equipments not unlocked by tech: {unwired_eq}")

    def test_v240_check_mod_allowlists_and_strict_sgui(self) -> None:
        from check_mod import ALLOWED_COLLISION_PATHS, SGUI_V220_STRICT_FILES

        self.assertIn("DHGE_htd_presets_gui.txt", SGUI_V220_STRICT_FILES)
        for rel in (
            "common/technologies/air_heavy_aircraft.txt",
            "common/technologies/air_light_aircraft.txt",
            "common/technologies/land_armor.txt",
            "common/technologies/land_artillery.txt",
            "common/technologies/land_infantry.txt",
            "common/technologies/land_special_forces.txt",
            "common/technologies/land_support_companies.txt",
            "common/technologies/rocketry_and_nuclear.txt",
            "common/units/unit_anit_tank.txt",
            "common/units/unit_anti_air.txt",
            "common/units/equipment/land_artillery.txt",
            "common/units/equipment/land_armor_medium.txt",
            "common/units/equipment/land_armor_heavy_super.txt",
            "common/units/equipment/zzz_dhge_v240_postwar_tiers_eq.txt",
        ):
            self.assertIn(rel, ALLOWED_COLLISION_PATHS)

    def test_v240_doctrine_special_projects_and_raids_present(self) -> None:
        import re

        repo = Path(__file__).resolve().parent.parent
        mod_dir = repo / "mod"

        gd_txt = (mod_dir / "common" / "doctrines" / "grand_doctrines" / "DHGE_v240_land_grand_doctrines.txt").read_text(
            encoding="utf-8"
        )
        self.assertRegex(gd_txt, r"(?m)^guerilla_warfare\s*=\s*\{")

        sp_const = (mod_dir / "common" / "script_constants" / "DHGE_v240_sp_constants.txt").read_text(encoding="utf-8")
        self.assertRegex(sp_const, r"(?m)^sp_complexity\s*=\s*\{")
        for tier in ("small", "medium", "large", "insane"):
            self.assertRegex(sp_const, rf"(?m)^\t{tier}\s*=\s*\{{")

        sp_txt = (mod_dir / "common" / "special_projects" / "projects" / "DHGE_v240_projects.txt").read_text(
            encoding="utf-8"
        )
        found_sp = re.findall(r"(?m)^(sp_dhge_[a-z0-9_]+)\s*=\s*\{", sp_txt)
        self.assertEqual(len(found_sp), 9)
        self.assertEqual(set(found_sp), set(self.EXPECTED_SP_PROJECTS))
        self.assertNotIn("complexity = {", sp_txt)
        self.assertEqual(len(re.findall(r"(?m)^\tcomplexity\s*=\s*sp_complexity\.(small|medium|large|insane)\b", sp_txt)), 9)

        raids_txt = (mod_dir / "common" / "raids" / "DHGE_v240_raids.txt").read_text(encoding="utf-8")
        found_raids = re.findall(r"(?m)^\t(dhge_raid_[a-z0-9_]+)\s*=\s*\{", raids_txt)
        self.assertEqual(len(found_raids), 5)
        self.assertEqual(set(found_raids), set(self.EXPECTED_RAIDS))

    def test_v240_version_parity_and_yml_bom(self) -> None:
        import build_standalone_release as bsr

        repo = Path(__file__).resolve().parent.parent
        self.assertEqual(bsr.VERSION, "4.9.1")
        desc = (repo / "mod" / "descriptor.mod").read_text(encoding="utf-8")
        self.assertIn('version="4.9.1"', desc)

        for rel in (
            "mod/localisation/english/DHGE_cosmetic_l_english.yml",
            "mod/localisation/simp_chinese/DHGE_cosmetic_l_simp_chinese.yml",
            "mod/localisation/english/DHGE_redux_ui_l_english.yml",
            "mod/localisation/simp_chinese/DHGE_redux_ui_l_simp_chinese.yml",
            "mod/localisation/english/DHGE_startup_l_english.yml",
            "mod/localisation/simp_chinese/DHGE_startup_l_simp_chinese.yml",
            "mod/localisation/english/replace/zzz_DHGE_frontend_replace_l_english.yml",
            "mod/localisation/simp_chinese/replace/zzz_DHGE_frontend_replace_l_simp_chinese.yml",
        ):
            raw = (repo / rel).read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), f"Missing UTF-8 BOM in {rel}")
            text = raw[3:].decode("utf-8")
            self.assertIn("v4.9.1", text, f"Missing v4.9.1 banner in {rel}")
            self.assertNotIn("v2.8.0", text, f"Stale v2.8.0 banner in {rel}")
            self.assertNotIn("v2.7.0", text, f"Stale v2.7.0 banner in {rel}")
            self.assertNotIn("v2.6.0", text, f"Stale v2.6.0 banner in {rel}")
            self.assertNotIn("v2.5.1", text, f"Stale v2.5.1 banner in {rel}")
            self.assertNotIn("v2.5.0", text, f"Stale v2.5.0 banner in {rel}")
            self.assertNotIn("v2.4.1", text, f"Stale v2.4.1 banner in {rel}")
            self.assertNotIn("v2.4.0", text, f"Stale v2.4.0 banner in {rel}")
            self.assertNotIn("v2.3.0", text, f"Stale v2.3.0 banner in {rel}")


class TestV241FixGates(unittest.TestCase):
    """v2.4.1 live-fix regression gates: Patches 24-27 idempotency, script error fixes, version parity."""

    ACTIVE_VERSION_YMLS = (
        "mod/localisation/english/DHGE_cosmetic_l_english.yml",
        "mod/localisation/simp_chinese/DHGE_cosmetic_l_simp_chinese.yml",
        "mod/localisation/english/DHGE_redux_ui_l_english.yml",
        "mod/localisation/simp_chinese/DHGE_redux_ui_l_simp_chinese.yml",
        "mod/localisation/english/DHGE_startup_l_english.yml",
        "mod/localisation/simp_chinese/DHGE_startup_l_simp_chinese.yml",
        "mod/localisation/english/replace/zzz_DHGE_frontend_replace_l_english.yml",
        "mod/localisation/simp_chinese/replace/zzz_DHGE_frontend_replace_l_simp_chinese.yml",
    )

    def test_v241_base_patches_24_to_27_idempotent(self) -> None:
        from dh_base_patch_specs import (
            apply_all_base_patches,
            verify_all_base_patches,
        )

        repo_root = Path(__file__).resolve().parent.parent
        # Promoted Wave-1 files keep Patch 24/25/27 invariants directly in mod/
        mm_mod = (repo_root / "mod/common/on_actions/DH_Map_Modes_on_actions.txt").read_bytes()
        self.assertFalse(mm_mod.startswith(b"\xef\xbb\xbf"))
        mm_txt = mm_mod.decode("utf-8")
        for tok in ("DHGE_mm_upd_cd", "days = 7", "DHGE_mm_war_cd", "days = 1"):
            self.assertIn(tok, mm_txt)
        se_mod = (repo_root / "mod/common/script_enums.txt").read_bytes()
        self.assertFalse(se_mod.startswith(b"\xef\xbb\xbf"))
        se_txt = se_mod.decode("utf-8")
        for tok in ("light_sp_artillery_equipment", "dhge_attack_heli_equipment", "dhge_cvn_equipment_1961"):
            self.assertIn(tok, se_txt)
        ep_mod = (repo_root / "mod/common/ideas/_Economic_Policy.txt").read_bytes()
        self.assertFalse(ep_mod.startswith(b"\xef\xbb\xbf"))
        ep_nc = "\n".join(ln.split("#", 1)[0] for ln in ep_mod.decode("utf-8").splitlines())
        self.assertNotIn("SOV_Pragmatic_Approach_to_Target_Figures", ep_nc)
        self.assertGreaterEqual(ep_nc.count("date > 1936.1.1"), 2)

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            at_fp = root / "history/units/SOV_antitank.txt"
            at_fp.parent.mkdir(parents=True, exist_ok=True)
            at_fp.write_bytes(
                b"\xef\xbb\xbf"
                + (
                    "units = {\r\n"
                    "\tdivision = {\r\n"
                    "\t\tlocation = XXX # Narofominsk\r\n"
                    "\t}\r\n"
                    "}\r\n"
                ).encode("utf-8")
            )
            self.assertEqual(apply_all_base_patches(root), 1)
            self.assertEqual(verify_all_base_patches(root), [])
            self.assertEqual(apply_all_base_patches(root), 0)
            raw = at_fp.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
            self.assertIn(b"\r\n", raw)
            at_txt = raw.decode("utf-8")
            self.assertIn("location = 6348 # Narofominsk", at_txt)
            self.assertNotIn("location = XXX", at_txt)

    def test_v241_zero_bare_modify_building_resources(self) -> None:
        from pdx_parser import parse_text

        repo = Path(__file__).resolve().parent.parent

        def walk_mbr(nodes, parents=()):
            for n in nodes:
                if n.key == "modify_building_resources":
                    yield parents
                if isinstance(n.value, list):
                    yield from walk_mbr(n.value, parents + (n.key,))

        total_inside = 0
        bare: list[tuple[str, tuple[str, ...]]] = []
        for fp in sorted((repo / "mod/common/technologies").glob("*.txt")):
            txt = fp.read_text(encoding="utf-8-sig", errors="replace")
            if "modify_building_resources" not in txt:
                continue
            for parents in walk_mbr(parse_text(txt)):
                if "on_research_complete" in parents:
                    total_inside += 1
                else:
                    bare.append((fp.name, parents))
        self.assertGreaterEqual(total_inside, 12)
        self.assertEqual(bare, [], f"Bare modify_building_resources outside on_research_complete: {bare}")

    def test_v241_zero_top_level_suppression_factor_in_subdoctrines(self) -> None:
        from pdx_parser import parse_text

        repo = Path(__file__).resolve().parent.parent
        fp = repo / "mod/common/doctrines/subdoctrines/land/DHGE_v240_land_subdoctrines.txt"

        def walk_sf(nodes, parents=()):
            for n in nodes:
                if n.key == "suppression_factor":
                    yield parents
                if isinstance(n.value, list):
                    yield from walk_sf(n.value, parents + (n.key,))

        hits = list(walk_sf(parse_text(fp.read_text(encoding="utf-8"))))
        self.assertGreaterEqual(len(hits), 2)
        bad = [p for p in hits if not p or p[-1] != "military_police"]
        self.assertEqual(bad, [], f"Top-level / non-subunit suppression_factor in subdoctrines: {bad}")

    def test_v241_zero_local_org_regain_in_buildings_and_loc_synced(self) -> None:
        import re

        repo = Path(__file__).resolve().parent.parent
        b_txt = (repo / "mod/common/buildings/00_buildings.txt").read_text(encoding="utf-8")
        b_nc = re.sub(r"#[^\n]*", "", b_txt)
        self.assertEqual(re.findall(r"\blocal_org_regain\b", b_nc), [])
        self.assertIn("local_supplies_for_controller = 0.04", b_nc)

        en_raw = (repo / "mod/localisation/english/DHGE_v230_laws_mio_l_english.yml").read_bytes()
        cn_raw = (repo / "mod/localisation/simp_chinese/DHGE_v230_laws_mio_l_simp_chinese.yml").read_bytes()
        self.assertTrue(en_raw.startswith(b"\xef\xbb\xbf"))
        self.assertTrue(cn_raw.startswith(b"\xef\xbb\xbf"))
        self.assertIn("Local Supplies for Controller", en_raw[3:].decode("utf-8"))
        self.assertNotIn("Local Org Regain", en_raw[3:].decode("utf-8"))
        self.assertIn("控制者本地补给", cn_raw[3:].decode("utf-8"))
        self.assertNotIn("本地组织度恢复", cn_raw[3:].decode("utf-8"))

    def test_v241_zero_include_locked_on_non_shared_buildings(self) -> None:
        from pdx_parser import parse_text

        repo = Path(__file__).resolve().parent.parent

        def has_kv(nodes, key: str, val: str) -> bool:
            for n in nodes:
                if n.key == key and str(n.value) == val:
                    return True
                if isinstance(n.value, list) and has_kv(n.value, key, val):
                    return True
            return False

        def walk_fbs(nodes):
            for n in nodes:
                if n.key == "free_building_slots" and isinstance(n.value, list):
                    yield n.value
                if isinstance(n.value, list):
                    yield from walk_fbs(n.value)

        b_txt = (repo / "mod/common/buildings/00_buildings.txt").read_text(encoding="utf-8")
        shared: set[str] = set()
        for top in parse_text(b_txt):
            if top.key == "buildings" and isinstance(top.value, list):
                for b in top.value:
                    if b.key and isinstance(b.value, list) and has_kv(b.value, "shares_slots", "yes"):
                        shared.add(b.key)
        self.assertIn("arms_factory", shared)
        self.assertNotIn("infrastructure", shared)

        bad: list[tuple[str, str | None]] = []
        for fp in sorted((repo / "mod").rglob("*.txt")):
            txt = fp.read_text(encoding="utf-8-sig", errors="ignore")
            if "include_locked" not in txt:
                continue
            for children in walk_fbs(parse_text(txt)):
                inc = next((str(c.value) for c in children if c.key == "include_locked"), None)
                if inc == "yes":
                    btype = next((str(c.value) for c in children if c.key == "building"), None)
                    if btype not in shared:
                        bad.append((fp.relative_to(repo).as_posix(), btype))
        self.assertEqual(bad, [], f"include_locked = yes on non-shared buildings: {bad}")

    def test_v241_version_parity_and_ger_ai_plan_receipt(self) -> None:
        import hashlib

        import build_standalone_release as bsr
        from pdx_parser import children_of, get_nodes, parse_text

        repo = Path(__file__).resolve().parent.parent
        self.assertEqual(bsr.VERSION, "4.9.1")
        desc = (repo / "mod/descriptor.mod").read_text(encoding="utf-8")
        self.assertIn('version="4.9.1"', desc)
        for rel in self.ACTIVE_VERSION_YMLS:
            raw = (repo / rel).read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), f"Missing UTF-8 BOM in {rel}")
            txt = raw[3:].decode("utf-8")
            self.assertIn("v4.9.1", txt, f"Missing v4.9.1 in {rel}")
            self.assertNotIn("v2.8.0", txt, f"Stale v2.8.0 in {rel}")
            self.assertNotIn("v2.7.0", txt, f"Stale v2.7.0 in {rel}")
            self.assertNotIn("v2.6.0", txt, f"Stale v2.6.0 in {rel}")
            self.assertNotIn("v2.5.1", txt, f"Stale v2.5.1 in {rel}")
            self.assertNotIn("v2.5.0", txt, f"Stale v2.5.0 in {rel}")
            self.assertNotIn("v2.4.1", txt, f"Stale v2.4.1 in {rel}")
            self.assertNotIn("v2.4.0", txt, f"Stale v2.4.0 in {rel}")

        ger_fp = repo / "mod/common/ai_strategy_plans/GER.txt"
        ger_raw = ger_fp.read_bytes()
        receipt = json.loads((repo / "baseline/ai_plan_build_receipt.json").read_text(encoding="utf-8"))
        self.assertEqual(hashlib.sha256(ger_raw).hexdigest(), receipt["output_sha256"].lower())

        plans = {
            n.key: [c.key for c in children_of(get_nodes(children_of(n), "ai_national_focuses")[0]) if c.key and c.op is None]
            for n in parse_text(ger_raw.decode("utf-8"))
            if n.key in ("GER_Historical", "GER_Berlin_Moscow_Alliance") and isinstance(n.value, list)
        }
        hist = plans["GER_Historical"]
        i_bw = hist.index("GER_Bewegungskrieg")
        # Since v3.5.0, optional DHGE_hist_* flavor nodes are deferred after GER_Totaler_Krieg
        # to eliminate the 14-month Totaler_Krieg AI plan delay while preserving every node.
        self.assertEqual(
            hist[i_bw : i_bw + 9],
            [
                "GER_Bewegungskrieg",
                "GER_Secure_the_North",
                "GER_Around_the_Maginot",
                "GER_Formalize_the_Berlin_Pact",
                "GER_Rule_over_the_Danube",
                "GER_Kriegswirtschaft",
                "GER_Eye_to_The_East",
                "GER_SS_Fuhrungshauptamt",
                "GER_SS_Freiwillige_Divisions",
            ],
        )
        i_tk = hist.index("GER_Totaler_Krieg")
        for deferred_id in (
            "DHGE_hist_condor_legion",
            "DHGE_hist_lessons_of_spain",
            "DHGE_hist_do17_fast_bomber",
            "DHGE_hist_stosstruppen_doctrine",
            "DHGE_hist_brandenburgers",
            "DHGE_hist_nebelwerfer_corps",
        ):
            self.assertIn(deferred_id, hist)
            self.assertGreater(hist.index(deferred_id), i_tk)
        i_ee = hist.index("GER_Eye_to_The_East")
        self.assertEqual(
            hist[i_ee : i_ee + 3],
            ["GER_Eye_to_The_East", "GER_SS_Fuhrungshauptamt", "GER_SS_Freiwillige_Divisions"],
        )
        bma = plans["GER_Berlin_Moscow_Alliance"]
        i_bma = bma.index("GER_Secure_the_North")
        self.assertEqual(bma[i_bma : i_bma + 2], ["GER_Secure_the_North", "GER_Around_the_Maginot"])


class TestV250IntegrationGates(unittest.TestCase):
    """v2.5.0 integration gates: 109 chars wiring, Patches 28-31, CN tech sync, AST guards, telemetry parser, version."""

    ACTIVE_VERSION_YMLS = (
        "mod/localisation/english/DHGE_cosmetic_l_english.yml",
        "mod/localisation/simp_chinese/DHGE_cosmetic_l_simp_chinese.yml",
        "mod/localisation/english/DHGE_redux_ui_l_english.yml",
        "mod/localisation/simp_chinese/DHGE_redux_ui_l_simp_chinese.yml",
        "mod/localisation/english/DHGE_startup_l_english.yml",
        "mod/localisation/simp_chinese/DHGE_startup_l_simp_chinese.yml",
        "mod/localisation/english/replace/zzz_DHGE_frontend_replace_l_english.yml",
        "mod/localisation/simp_chinese/replace/zzz_DHGE_frontend_replace_l_simp_chinese.yml",
    )

    def test_v250_history_receipt_and_109_characters_wired(self) -> None:
        import hashlib
        import re

        from dh_base_patch_specs import V250_BASE_COUNTRY_CHARACTERS

        repo = Path(__file__).resolve().parent.parent
        receipt = json.loads((repo / "baseline/history_build_receipt.json").read_text(encoding="utf-8"))
        hp = json.loads((repo / "tools/history_patches.json").read_text(encoding="utf-8"))
        self.assertEqual(len(receipt["files"]), 10)
        self.assertEqual(receipt["total_characters"], 160)

        hp_chars: set[str] = set()
        for spec in hp["countries"]:
            rel = spec["source_relpath"]
            fp = repo / "mod" / rel
            raw = fp.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"Unexpected BOM in {rel}")
            rec = receipt["files"][rel.lower()]
            self.assertEqual(hashlib.sha256(raw).hexdigest(), rec["output_sha256"], f"Receipt SHA mismatch for {rel}")
            txt = raw.decode("utf-8")
            for cid in spec["recruit_characters"]:
                self.assertIn(f"recruit_character = {cid}", txt)
                hp_chars.add(cid)

        for rel in ("ENG - Britain.txt", "FRA - France.txt"):
            txt = (repo / "mod/history/countries" / rel).read_text(encoding="utf-8")
            self.assertIn("set_research_slots = 4", txt, f"{rel} lost v2.4.0 set_research_slots = 4")
        ita_txt = (repo / "mod/history/countries/ITA - Italy.txt").read_text(encoding="utf-8")
        self.assertIn("recruit_character = ITA_Alcide_De_Gasperi", ita_txt)
        self.assertNotIn("recruit_character = ITA_Alcide_de_Gasperi", ita_txt)

        base_chars = [cid for _, _, cids in V250_BASE_COUNTRY_CHARACTERS for cid in cids]
        self.assertEqual(len(V250_BASE_COUNTRY_CHARACTERS), 16)
        self.assertEqual(len(base_chars), 37)
        self.assertEqual(len(set(base_chars)), 37)

        sci_txt = (repo / "mod/common/characters/DHGE_v250_scientists.txt").read_text(encoding="utf-8")
        adv_txt = (repo / "mod/common/characters/DHGE_v250_major_advisors.txt").read_text(encoding="utf-8")
        defined_v250 = set(re.findall(r"(?m)^\t(DHGE_[A-Za-z0-9_]+)\s*=\s*\{", sci_txt)) | set(
            re.findall(r"(?m)^\t(DHGE_[A-Za-z0-9_]+)\s*=\s*\{", adv_txt)
        )
        self.assertEqual(len(defined_v250), 109)
        wired_all = hp_chars | set(base_chars)
        self.assertEqual(sorted(defined_v250 - wired_all), [], "Unwired v2.5.0 characters found")

    def test_v250_patches_28_to_31_idempotent_and_bom(self) -> None:
        from dh_base_patch_specs import (
            UTF8_BOM,
            V250_BASE_COUNTRY_CHARACTERS,
            _patch_v250_base_country_characters,
            _patch_v250_clamp_current_loans_sum,
            _patch_v250_money_tooltip_navy_air,
            _verify_v250_base_country_characters,
            _verify_v250_clamp_current_loans_sum,
            _verify_v250_money_tooltip_navy_air,
        )

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Patch 28 fixtures (EN CRLF + CN LF, both UTF-8 BOM)
            en_m = root / "localisation/english/_Money_l_english.yml"
            cn_m = root / "localisation/simp_chinese/_Money_l_simp_chinese.yml"
            en_m.parent.mkdir(parents=True, exist_ok=True)
            cn_m.parent.mkdir(parents=True, exist_ok=True)
            en_m.write_bytes(
                UTF8_BOM
                + (
                    'l_english:\r\n'
                    ' MONEY_TOOLTIP:0 "Military Spending: [?expenses_from_our_army_spending|2+] £money_icon£ '
                    '\\n   Used Military Factories: 0"\r\n'
                ).encode("utf-8")
            )
            cn_m.write_bytes(
                UTF8_BOM
                + (
                    'l_simp_chinese:\n'
                    ' MONEY_TOOLTIP:0 "军事开支：[?expenses_from_our_army_spending|2+]£money_icon£'
                    '\\n已用军用工厂：0"\n'
                ).encode("utf-8")
            )
            self.assertEqual(len(_verify_v250_money_tooltip_navy_air(root)), 2)
            self.assertEqual(_patch_v250_money_tooltip_navy_air(root), 2)
            self.assertEqual(_patch_v250_money_tooltip_navy_air(root), 0)
            self.assertEqual(_verify_v250_money_tooltip_navy_air(root), [])
            self.assertTrue(en_m.read_bytes().startswith(UTF8_BOM))
            self.assertIn(b"\r\n", en_m.read_bytes())
            self.assertTrue(cn_m.read_bytes().startswith(UTF8_BOM))
            self.assertNotIn(b"\r\n", cn_m.read_bytes())

            # Patch 29 fixture
            me = root / "common/scripted_effects/_money_scripted_effects.txt"
            me.parent.mkdir(parents=True, exist_ok=True)
            me.write_bytes(
                (
                    "take_loan_effect = {\r\n"
                    "\thidden_effect = {\r\n"
                    "\t\tadd_to_variable = { current_loans_sum = money_to_gain }\r\n"
                    "\t\tadd_money_with_tooltip_effect = yes\r\n"
                    "\t}\r\n"
                    "}\r\n"
                ).encode("utf-8")
            )
            self.assertEqual(len(_verify_v250_clamp_current_loans_sum(root)), 1)
            self.assertEqual(_patch_v250_clamp_current_loans_sum(root), 1)
            self.assertEqual(_patch_v250_clamp_current_loans_sum(root), 0)
            self.assertEqual(_verify_v250_clamp_current_loans_sum(root), [])
            self.assertFalse(me.read_bytes().startswith(UTF8_BOM))
            self.assertTrue(check_brace_balance(me.read_text(encoding="utf-8"))[0])

            # Patch 30 fixtures (simulate upstream DH UTF-8 BOM on .txt)
            for rel, anchor, _ in V250_BASE_COUNTRY_CHARACTERS:
                fp = root / rel
                fp.parent.mkdir(parents=True, exist_ok=True)
                fp.write_bytes(UTF8_BOM + f"capital = 1\r\n{anchor}\r\n".encode("utf-8"))
            self.assertTrue(_verify_v250_base_country_characters(root))
            self.assertEqual(_patch_v250_base_country_characters(root), 16)
            self.assertEqual(_patch_v250_base_country_characters(root), 0)
            self.assertEqual(_verify_v250_base_country_characters(root), [])
            for rel, _, cids in V250_BASE_COUNTRY_CHARACTERS:
                raw = (root / rel).read_bytes()
                self.assertFalse(raw.startswith(UTF8_BOM), f"BOM remained on {rel}")
                txt = raw.decode("utf-8")
                for cid in cids:
                    self.assertIn(f"recruit_character = {cid}", txt)

            # Patch 31 promoted files in mod/ keep recall/navy invariants directly
            repo_root = Path(__file__).resolve().parent.parent
            rec_mod = (repo_root / "mod/common/scripted_diplomatic_actions/recall_volunteers_diplomatic_action.txt").read_bytes()
            nav_mod = (repo_root / "mod/common/military_industrial_organization/policies/_navy_policies.txt").read_bytes()
            for mod_raw in (rec_mod, nav_mod):
                self.assertFalse(mod_raw.startswith(UTF8_BOM))
                self.assertTrue(check_brace_balance(mod_raw.decode("utf-8"))[0])
            import re as _re
            self.assertIn("always = no", rec_mod.decode("utf-8"))
            self.assertNotIn("ship_hull_carrier", _re.sub(r"#[^\n]*", "", nav_mod.decode("utf-8")))
            self.assertIn("CV_equipment", nav_mod.decode("utf-8"))

    def test_v250_auto_research_cn_sync_and_registries(self) -> None:
        from check_mod import (
            ALLOWED_COLLISION_PATHS,
            ALLOWED_REPLACE_LOC_PATHS,
            SGUI_V220_STRICT_FILES,
            STATE_DYNMOD_STRICT_FILES,
            V11_QUALITY_TREES,
            V21_OVERHAUL_TREES,
            V22_ZERO_SHORT_TREES,
        )

        repo = Path(__file__).resolve().parent.parent
        manifest = json.loads((repo / "baseline/auto_research_manifest.json").read_text(encoding="utf-8"))
        s = manifest["stats"]
        self.assertEqual(s["eligible"], 766)
        self.assertEqual(s["loc_cn_has_cjk"], 766)
        self.assertEqual(s["loc_cn_same_as_en"], 0)

        for rel in (
            "localisation/english/replace/zzz_dhge_tech_cn_fill_l_english.yml",
            "localisation/simp_chinese/replace/zzz_dhge_tech_cn_fill_l_simp_chinese.yml",
        ):
            self.assertIn(rel, ALLOWED_REPLACE_LOC_PATHS)
        for rel in (
            "common/military_industrial_organization/policies/_air_policies.txt",
            "common/military_industrial_organization/policies/_general_policies.txt",
            "common/military_industrial_organization/policies/_land_policies.txt",
        ):
            self.assertIn(rel, ALLOWED_COLLISION_PATHS)
        for fn in (
            "DHGE_hun_focus.txt",
            "DHGE_rom_focus.txt",
            "DHGE_cze_focus.txt",
            "DHGE_yug_focus.txt",
            "DHGE_gre_focus.txt",
            "DHGE_finland_focus.txt",
            "DHGE_bul_focus.txt",
            "DHGE_aus_focus.txt",
            "DHGE_baltic_shared_focus.txt",
            "DHGE_alb_focus.txt",
            "DHGE_ukr_focus.txt",
            "DHGE_blr_focus.txt",
            "DHGE_shared_intermarium.txt",
            "DHGE_ger_vassal_shared_focus.txt",
        ):
            self.assertIn(fn, V21_OVERHAUL_TREES)
            self.assertIn(fn, V22_ZERO_SHORT_TREES)
        for fn in ("DHGE_hun_focus.txt", "DHGE_rom_focus.txt", "DHGE_yug_focus.txt"):
            self.assertIn(fn, V11_QUALITY_TREES)
        for fn in (
            "DHGE_v250_danube_dynmod.txt",
            "DHGE_v250_balk_dynmod.txt",
            "DHGE_v250_tur_dynmod.txt",
            "DHGE_v250_raid_dynmod.txt",
        ):
            self.assertIn(fn, STATE_DYNMOD_STRICT_FILES)
        for fn in (
            "DHGE_startup_gui.txt",
            "DHGE_v3_core_gui.txt",
            "DHGE_v3_med_gui.txt",
            "DHGE_v3_west_gui.txt",
        ):
            self.assertIn(fn, SGUI_V220_STRICT_FILES)
        self.assertNotIn("_Diplomatic_action_scripted_gui.txt", SGUI_V220_STRICT_FILES)

    def test_v250_ast_guards_negative_cases(self) -> None:
        tc = TestCheckMod()
        with tempfile.TemporaryDirectory() as td:
            mod, dh, hooks, receipt = tc._create_base_fixture(Path(td))
            # 1. [mio-archetype-whitelist]
            mio_fp = mod / "common/military_industrial_organization/policies/DHGE_bad_mio.txt"
            mio_fp.parent.mkdir(parents=True, exist_ok=True)
            mio_fp.write_text(
                "DHGE_bad_pol = {\n\tallowed = { has_mio_equipment_type = small_plane_airframe }\n"
                "\tequipment_bonus = { heavy_tank_chassis = { armor_value = 0.05 } }\n}\n",
                encoding="utf-8",
            )
            # 2. [sp-complexity-guard]
            sp_fp = mod / "common/special_projects/projects/DHGE_bad_sp.txt"
            sp_fp.parent.mkdir(parents=True, exist_ok=True)
            sp_fp.write_text("DHGE_sp_test = {\n\tcomplexity = { min = 1 max = 2 }\n}\n", encoding="utf-8")
            # 3. [scientist-traits-parity]
            st_fp = mod / "common/scientist_traits/DHGE_st.txt"
            st_fp.parent.mkdir(parents=True, exist_ok=True)
            st_fp.write_text("scientist_trait_real = {\n\tmodifier = {}\n}\n", encoding="utf-8")
            sc_fp = mod / "common/characters/DHGE_v250_scientists.txt"
            sc_fp.parent.mkdir(parents=True, exist_ok=True)
            sc_fp.write_text(
                "characters = {\n\tDHGE_sci_bad = {\n\t\tscientist = {\n\t\t\ttraits = { scientist_trait_missing }\n\t\t}\n\t}\n}\n",
                encoding="utf-8",
            )
            # 4. [orphan-tag-routing]
            ct_fp = mod / "common/country_tags/DHGE_v230_expansion_tags.txt"
            ct_fp.parent.mkdir(parents=True, exist_ok=True)
            ct_fp.write_text('RFR = "countries/France.txt"\n', encoding="utf-8")
            # 5. [loc-zero-dup]
            en_dup = mod / "localisation/english/DHGE_dup_l_english.yml"
            cn_dup = mod / "localisation/simp_chinese/DHGE_dup_l_simp_chinese.yml"
            en_dup.write_bytes(b'\xef\xbb\xbfl_english:\n DHGE_DUP_KEY:0 "A"\n DHGE_DUP_KEY:0 "B"\n')
            cn_dup.write_bytes(b'\xef\xbb\xbfl_simp_chinese:\n DHGE_DUP_KEY:0 "\xe7\x94\xb2"\n DHGE_DUP_KEY:0 "\xe4\xb9\x99"\n')
            # 6. [tech-bare-subunit-mod] & [subunit-bare-movement]
            tech_fp = mod / "common/technologies/DHGE_bad_tech.txt"
            tech_fp.parent.mkdir(parents=True, exist_ok=True)
            tech_fp.write_text(
                "technologies = {\n"
                "\tDHGE_t1 = {\n"
                "\t\tsub_visibility = -0.1\n"
                "\t\tinfantry = { movement = 0.05 }\n"
                "\t}\n"
                "}\n",
                encoding="utf-8",
            )
            res = check_mod(mod, dh, None, hooks, receipt)
            errs = "\n".join(res["errors"])
            for tag in (
                "[mio-archetype-whitelist]",
                "[sp-complexity-guard]",
                "[scientist-traits-parity]",
                "[orphan-tag-routing]",
                "[loc-zero-dup]",
                "[tech-bare-subunit-mod]",
                "[subunit-bare-movement]",
            ):
                self.assertIn(tag, errs, f"Expected AST guard {tag} to fire; errors={res['errors']}")

    def test_v250_parse_live_telemetry_synthetic(self) -> None:
        import parse_live_telemetry as plt

        with tempfile.TemporaryDirectory() as td:
            run = Path(td)
            (run / "observe_monitor.tsv").write_text(
                "wall\tgame_date\terr_new\n"
                "23:59:00\t1933.01.01\t0\n"
                "00:01:00\t1933.03.02\t5\n",
                encoding="utf-8",
            )
            (run / "logs_startup").mkdir()
            (run / "logs_startup/error.log").write_text(
                "[23:58:00][no_game_date]: Sample startup warning\n", encoding="utf-8"
            )
            (run / "logs_final").mkdir()
            (run / "logs_final/error.log").write_text(
                "[23:59:10][1933.01.05.01]: AI tried to post an invalid command: order_assign_command\n"
                "[23:59:12][1933.01.06.01]: Dropped command: naval_mission_move_command, tick: 123\n",
                encoding="utf-8",
            )
            (run / "logs_final/game.log").write_text(
                "[00:00:10][1934.01.01.01]: DHGE_TELEMETRY_ANNUAL date= 1934 GER divs=25 mil=30 civ=60 dock=15 mp=200 air=100 coal=2000 coal_p=4000\n"
                "[00:00:11][1934.01.01.01]: DHGE_TELEMETRY_MONEY date= 1934 tag=GER money=500.0 inf=0.010 ships=20 planes=100\n"
                "[00:00:12][1934.02.01.01]: DHGE_SE_FIRED id=19\n"
                "[00:00:13][1934.03.01.01]: DHGE_CAPITULATION loser=ETH winner=ITA date= 1934\n",
                encoding="utf-8",
            )
            md = plt.render_markdown(run)
            self.assertIn("30.00 d/min", md)
            self.assertIn("| 1934 | GER | 25 | 30 |", md)
            self.assertIn("| 1934.01.01 | GER | 500.0 |", md)
            self.assertIn("#19", md)
            self.assertIn("| 1934.03.01 | ETH | ITA |", md)
            self.assertIn("invalid:order_assign_command", md)
            self.assertIn("dropped:naval_mission_move_command", md)

    def test_v250_version_parity_jap_opt_d_and_photo_credits(self) -> None:
        import build_standalone_release as bsr

        repo = Path(__file__).resolve().parent.parent
        self.assertEqual(bsr.VERSION, "4.9.1")
        self.assertIn('version="4.9.1"', (repo / "mod/descriptor.mod").read_text(encoding="utf-8"))
        reg = json.loads((repo / "tools/tag_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(reg["mod_version"], "v4.9.1")
        credits_txt = (repo / "docs/HISTORICAL_PHOTO_CREDITS.txt").read_text(encoding="utf-8")
        self.assertIn("## Current Release Status (`v4.9.1`)", credits_txt)
        jap_ev = (repo / "mod/events/DHGE_jap_v13_events.txt").read_text(encoding="utf-8")
        self.assertIn("name = DHGE_jap_v13.22.opt_d", jap_ev)
        self.assertNotIn("name = DHGE_jap_v13.22.d", jap_ev)
        for rel in self.ACTIVE_VERSION_YMLS:
            raw = (repo / rel).read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), f"Missing UTF-8 BOM in {rel}")
            txt = raw[3:].decode("utf-8")
            self.assertIn("v4.9.1", txt, f"Missing v4.9.1 in {rel}")
            self.assertNotIn("v2.8.0", txt, f"Stale v2.8.0 in {rel}")
            self.assertNotIn("v2.7.0", txt, f"Stale v2.7.0 in {rel}")
            self.assertNotIn("v2.6.0", txt, f"Stale v2.6.0 in {rel}")
            self.assertNotIn("v2.5.1", txt, f"Stale v2.5.1 in {rel}")
            self.assertNotIn("v2.5.0", txt, f"Stale v2.5.0 in {rel}")
            self.assertNotIn("v2.4.1", txt, f"Stale v2.4.1 in {rel}")


class TestV251HotfixGates(unittest.TestCase):
    """v2.5.1 hotfix gates: War Room meta_trigger unroll, ideology/subdoctrine guards, SP GUI, verify-only, Patch 22 & 32."""

    ACTIVE_VERSION_YMLS = (
        "mod/localisation/english/DHGE_cosmetic_l_english.yml",
        "mod/localisation/simp_chinese/DHGE_cosmetic_l_simp_chinese.yml",
        "mod/localisation/english/DHGE_redux_ui_l_english.yml",
        "mod/localisation/simp_chinese/DHGE_redux_ui_l_simp_chinese.yml",
        "mod/localisation/english/DHGE_startup_l_english.yml",
        "mod/localisation/simp_chinese/DHGE_startup_l_simp_chinese.yml",
        "mod/localisation/english/replace/zzz_DHGE_frontend_replace_l_english.yml",
        "mod/localisation/simp_chinese/replace/zzz_DHGE_frontend_replace_l_simp_chinese.yml",
    )

    def test_v251_war_room_zero_meta_triggers(self) -> None:
        import re

        import check_mod as cm
        from pdx_parser import check_brace_balance

        repo = Path(__file__).resolve().parent.parent
        for rel in (
            "common/scripted_triggers/_War_Room_scripted_triggers.txt",
            "common/scripted_triggers/_War_Room_Operations_Spy_Operations_scripted_triggers.txt",
        ):
            self.assertIn(rel.lower(), cm.ALLOWED_COLLISION_PATHS)
            fp = repo / "mod" / rel
            self.assertTrue(fp.is_file(), f"Missing War Room override: {rel}")
            raw = fp.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"Unexpected UTF-8 BOM in {rel}")
            txt = raw.decode("utf-8")
            ok, errs = check_brace_balance(txt)
            self.assertTrue(ok, f"Unbalanced braces in {rel}: {errs}")
            nc = re.sub(r"#[^\n]*", "", txt)
            self.assertNotRegex(nc, r"\bmeta_trigger\b", f"Residual meta_trigger in {rel}")

    def test_v251_ideology_and_mastery_subdoctrine_guards(self) -> None:
        import re

        import check_mod as cm

        repo = Path(__file__).resolve().parent.parent
        mod_dir = repo / "mod"
        self.assertEqual(cm.check_ideology_tokens(mod_dir), [])

        for fp in sorted(mod_dir.rglob("*.txt")):
            rel = fp.relative_to(mod_dir).as_posix()
            nc = re.sub(r"#[^\n]*", "", fp.read_text(encoding="utf-8-sig", errors="replace"))
            self.assertNotRegex(nc, r"\bsub_doctrine\s*=\s*mobile_guerrilla_columns\b", f"Invalid sub_doctrine ref in {rel}")
            if not rel.startswith("common/doctrines/subdoctrines/"):
                self.assertNotRegex(nc, r"\bmobile_guerrilla_columns\b", f"Stale reward key ref in {rel}")

        dh_dir = repo / "release_standalone" / "ShatteredDawn"
        if dh_dir.is_dir():
            self.assertEqual(cm.check_mastery_subdoctrines(mod_dir, dh_dir=dh_dir), [])

        # Synthetic positive + negative checks for both guards
        with tempfile.TemporaryDirectory() as tmp:
            tmod = Path(tmp) / "mod"
            (tmod / "common" / "doctrines" / "subdoctrines").mkdir(parents=True, exist_ok=True)
            (tmod / "common" / "doctrines" / "subdoctrines" / "test_sd.txt").write_text(
                "dhge_subdoc_protracted_peoples_war = {\n"
                "\trewards = {\n"
                "\t\tmobile_guerrilla_columns = { army_org_factor = 0.05 }\n"
                "\t}\n"
                "}\n",
                encoding="utf-8",
            )
            (tmod / "events").mkdir(parents=True, exist_ok=True)
            (tmod / "events" / "ok.txt").write_text(
                "# has_government = communism\n"
                "# add_popularity = { ideology = communism popularity = 0.1 }\n"
                "country_leader = { ideology = fascism }\n"
                "trigger = { has_government = communist has_idea = neutrality }\n"
                "effect = { add_mastery = { amount = 10 sub_doctrine = dhge_subdoc_protracted_peoples_war } }\n",
                encoding="utf-8",
            )
            self.assertEqual(cm.check_ideology_tokens(tmod), [])
            self.assertEqual(cm.check_mastery_subdoctrines(tmod), [])

            (tmod / "events" / "bad.txt").write_text(
                "trigger = { has_government = communism check_variable = { party_popularity@fascism > 0.1 } }\n"
                "modifier = { communism_drift = 0.02 }\n"
                "effect = {\n"
                "\tadd_popularity = { ideology = neutrality popularity = 0.05 }\n"
                "\tadd_mastery = { amount = 10 sub_doctrine = mobile_guerrilla_columns }\n"
                "}\n",
                encoding="utf-8",
            )
            ierrs = cm.check_ideology_tokens(tmod)
            self.assertEqual(len(ierrs), 4, f"Expected 4 ideology hits, got: {ierrs}")
            serrs = cm.check_mastery_subdoctrines(tmod)
            self.assertEqual(len(serrs), 1, f"Expected 1 subdoctrine hit, got: {serrs}")
            self.assertIn("rewards", serrs[0])

    def test_v251_facility_roster_and_se28_scw_guard(self) -> None:
        import re

        import check_mod as cm
        from pdx_parser import check_brace_balance

        repo = Path(__file__).resolve().parent.parent
        rel = "interface/special_projects/facility_roster.gui"
        self.assertIn(rel, cm.ALLOWED_COLLISION_PATHS)
        fr_fp = repo / "mod" / rel
        self.assertTrue(fr_fp.is_file(), f"Missing {rel}")
        fr_raw = fr_fp.read_bytes()
        self.assertFalse(fr_raw.startswith(b"\xef\xbb\xbf"), "facility_roster.gui must not have BOM")
        fr_txt = fr_raw.decode("utf-8")
        ok, errs = check_brace_balance(fr_txt)
        self.assertTrue(ok, f"facility_roster.gui unbalanced braces: {errs}")
        self.assertNotRegex(re.sub(r"#[^\n]*", "", fr_txt), r"\bhide\s*=\s*yes\b")

        se_fp = repo / "mod/common/on_actions/DHGE_v250_superevents_on_actions.txt"
        se_raw = se_fp.read_bytes()
        self.assertFalse(se_raw.startswith(b"\xef\xbb\xbf"), "DHGE_v250_superevents_on_actions.txt must not have BOM")
        se_txt = se_raw.decode("utf-8")
        ok_se, errs_se = check_brace_balance(se_txt)
        self.assertTrue(ok_se, f"DHGE_v250_superevents_on_actions.txt unbalanced braces: {errs_se}")
        self.assertGreaterEqual(
            se_txt.count("NOT = { any_enemy_country = { original_tag = SPA } }"),
            3,
            "SE #28 SCW-end checks must guard against active dynamic-tag SPA war",
        )

    def test_v251_verify_only_no_receipt_write(self) -> None:
        import build_standalone_release as bsr

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mod_dir = root / "mod"
            out_mod = root / "out_mod"
            out_dotmod = root / "dhge_standalone.mod"
            receipt_fp = root / "docs" / "receipts" / "test_receipt.md"
            (mod_dir / "common").mkdir(parents=True, exist_ok=True)
            (out_mod / "common").mkdir(parents=True, exist_ok=True)
            sample = b"# sample\n"
            (mod_dir / "common" / "DHGE_sample.txt").write_bytes(sample)
            (out_mod / "common" / "DHGE_sample.txt").write_bytes(sample)
            desc = (
                f'version="{bsr.VERSION}"\n'
                f'name="{bsr.MOD_NAME}"\n'
                f'supported_version="{bsr.SUPPORTED_VERSION}"\n'
                'replace_path="common/scripted_guis"\n'
                'replace_path="common/units/names_railway_guns"\n'
            )
            (out_mod / "descriptor.mod").write_text(desc, encoding="utf-8")
            out_dotmod.write_text(desc, encoding="utf-8")

            rc = bsr.verify_standalone(
                replace_paths=["common/scripted_guis", "common/units/names_railway_guns"],
                version=bsr.VERSION,
                mod_dir=mod_dir,
                out_mod=out_mod,
                out_dotmod=out_dotmod,
                dh_base=root / "absent_dh",
                receipt_path=receipt_fp,
                write_receipt=False,
            )
            self.assertEqual(rc, 0)
            self.assertFalse(receipt_fp.exists(), "verify_standalone(write_receipt=False) must not create receipt")

            sentinel = "SENTINEL_UNTOUCHED\n"
            receipt_fp.parent.mkdir(parents=True, exist_ok=True)
            receipt_fp.write_text(sentinel, encoding="utf-8")
            rc2 = bsr.verify_standalone(
                replace_paths=["common/scripted_guis", "common/units/names_railway_guns"],
                version=bsr.VERSION,
                mod_dir=mod_dir,
                out_mod=out_mod,
                out_dotmod=out_dotmod,
                dh_base=root / "absent_dh",
                receipt_path=receipt_fp,
                write_receipt=False,
            )
            self.assertEqual(rc2, 0)
            self.assertEqual(receipt_fp.read_text(encoding="utf-8"), sentinel)

            src = (Path(__file__).resolve().parent / "build_standalone_release.py").read_text(encoding="utf-8")
            self.assertIn("write_receipt=False", src)

    def test_v251_patch22_tuned_and_patch32_idempotent(self) -> None:
        from dh_base_patch_specs import (
            V251_CCV_FACILITY_OLD,
            V251_TOPBAR_BG_OLD,
            V251_TOPBAR_TXT_OLD,
            _patch_v230_naval_air_money_upkeep,
            _patch_v251_special_projects_gui_unlock,
            _verify_v230_naval_air_money_upkeep,
            _verify_v251_special_projects_gui_unlock,
            verify_all_base_patches,
        )
        from pdx_parser import check_brace_balance

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            trig_fp = root / "common" / "scripted_triggers" / "_money_scripted_triggers.txt"
            trig_fp.parent.mkdir(parents=True, exist_ok=True)
            trig_fp.write_text(
                "calculate_money_expenses = {\n"
                "\tset_temp_variable = { total_expenses_temp = 0 }\n"
                "\t# Army Spending Affecting Modifiers:\n"
                "\tcalculate_army_spending_modifiers = yes\n"
                "}\n",
                encoding="utf-8",
            )
            self.assertEqual(_patch_v230_naval_air_money_upkeep(root), 1)
            self.assertEqual(_patch_v230_naval_air_money_upkeep(root), 0)
            self.assertEqual(_verify_v230_naval_air_money_upkeep(root), [])
            patched = trig_fp.read_text(encoding="utf-8")
            self.assertIn("greater_than = 600", patched)
            self.assertIn("expenses_from_our_navy_air_spending = 0.08", patched)
            self.assertIn("multiply = -0.35", patched)
            self.assertIn("max = -45", patched)

            # Simulate --preserve-base upgrade from legacy v2.5.0 values (300 / 0.12)
            legacy = patched.replace("greater_than = 600", "greater_than = 300").replace(
                "expenses_from_our_navy_air_spending = 0.08",
                "expenses_from_our_navy_air_spending = 0.12",
            )
            trig_fp.write_text(legacy, encoding="utf-8")
            self.assertTrue(_verify_v230_naval_air_money_upkeep(root))
            self.assertEqual(_patch_v230_naval_air_money_upkeep(root), 1)
            self.assertEqual(_patch_v230_naval_air_money_upkeep(root), 0)
            self.assertEqual(_verify_v230_naval_air_money_upkeep(root), [])

            # Patch 32: Special Projects GUI unlocks
            ccv_fp = root / "interface" / "countryconstructionsview.gui"
            tb_fp = root / "interface" / "topbar.gui"
            ccv_fp.parent.mkdir(parents=True, exist_ok=True)
            ccv_fp.write_text("guiTypes = {\n" + V251_CCV_FACILITY_OLD + "\t\t\t}\n}\n", encoding="utf-8")
            tb_fp.write_text("guiTypes = {\n" + V251_TOPBAR_BG_OLD + V251_TOPBAR_TXT_OLD + "}\n", encoding="utf-8")
            pre_errs = _verify_v251_special_projects_gui_unlock(root)
            self.assertEqual(len(pre_errs), 3, f"Expected 3 hide=yes errors before Patch 32, got: {pre_errs}")
            self.assertEqual(_patch_v251_special_projects_gui_unlock(root), 2)
            self.assertEqual(_patch_v251_special_projects_gui_unlock(root), 0)
            self.assertEqual(_verify_v251_special_projects_gui_unlock(root), [])
            self.assertEqual(verify_all_base_patches(root), [])
            for fp in (trig_fp, ccv_fp, tb_fp):
                self.assertFalse(fp.read_bytes().startswith(b"\xef\xbb\xbf"))
                ok, errs = check_brace_balance(fp.read_text(encoding="utf-8"))
                self.assertTrue(ok, f"{fp.name}: {errs}")

    def test_v251_version_parity(self) -> None:
        import build_standalone_release as bsr

        repo = Path(__file__).resolve().parent.parent
        self.assertEqual(bsr.VERSION, "4.9.1")
        self.assertIn('version="4.9.1"', (repo / "mod/descriptor.mod").read_text(encoding="utf-8"))
        reg = json.loads((repo / "tools/tag_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(reg["mod_version"], "v4.9.1")
        for rel in self.ACTIVE_VERSION_YMLS:
            raw = (repo / rel).read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), f"Missing UTF-8 BOM in {rel}")
            txt = raw[3:].decode("utf-8")
            self.assertIn("v4.9.1", txt)
            self.assertNotIn("v2.8.0", txt)
            self.assertNotIn("v2.7.0", txt)
            self.assertNotIn("v2.6.0", txt)
            self.assertNotIn("v2.5.1", txt)
            self.assertNotIn("v2.5.0", txt)


class TestV260IntegrationGates(unittest.TestCase):
    """v2.6.0 integration gates: shell TAGs, sub-ideology GFX, Wave-2 counts, endonyms, inlay windows, loc brackets, meta_trigger."""

    ACTIVE_VERSION_YMLS = (
        "mod/localisation/english/DHGE_cosmetic_l_english.yml",
        "mod/localisation/simp_chinese/DHGE_cosmetic_l_simp_chinese.yml",
        "mod/localisation/english/DHGE_redux_ui_l_english.yml",
        "mod/localisation/simp_chinese/DHGE_redux_ui_l_simp_chinese.yml",
        "mod/localisation/english/DHGE_startup_l_english.yml",
        "mod/localisation/simp_chinese/DHGE_startup_l_simp_chinese.yml",
        "mod/localisation/english/replace/zzz_DHGE_frontend_replace_l_english.yml",
        "mod/localisation/simp_chinese/replace/zzz_DHGE_frontend_replace_l_simp_chinese.yml",
    )

    V260_OVERHAUL_TREES = (
        "DHGE_swe_focus.txt",
        "DHGE_hol_focus.txt",
        "DHGE_bel_focus.txt",
        "DHGE_por_focus.txt",
        "DHGE_nor_focus.txt",
        "DHGE_den_focus.txt",
        "DHGE_swi_focus.txt",
        "DHGE_ire_focus.txt",
        "DHGE_can_focus.txt",
        "DHGE_ast_focus.txt",
        "DHGE_raj_focus.txt",
        "DHGE_saf_focus.txt",
        "DHGE_nzl_focus.txt",
        "DHGE_west_nordic_focus.txt",
        "DHGE_dominions_focus.txt",
        "DHGE_shared_nordic.txt",
        "DHGE_shared_commonwealth.txt",
    )

    def test_v260_shell_tags_have_at_least_3_characters(self) -> None:
        import re

        repo = Path(__file__).resolve().parent.parent
        reg = json.loads((repo / "tools" / "tag_registry.json").read_text(encoding="utf-8"))
        v230_tags = sorted(k for k, v in reg["static_tags"].items() if v.get("source") == "dhge_v230" and v.get("status") == "active")
        v220_tags = sorted(k for k, v in reg["static_tags"].items() if v.get("source") == "dhge_v220" and v.get("status") == "active")
        self.assertEqual(len(v230_tags), 49)
        self.assertEqual(len(v220_tags), 17)

        hc_dir = repo / "mod" / "history" / "countries"
        failures: list[str] = []
        for tag in v230_tags + v220_tags:
            matches = sorted(list(hc_dir.glob(f"{tag} - *.txt")) + list(hc_dir.glob(f"{tag}-*.txt")))
            if not matches:
                failures.append(f"{tag}: missing history file")
                continue
            nc = re.sub(r"#[^\n]*", "", matches[0].read_text(encoding="utf-8-sig", errors="replace"))
            cnt = len(re.findall(r"(?m)^\s*recruit_character\s*=\s*[A-Za-z0-9_]+", nc))
            if cnt < 3:
                failures.append(f"{tag}: only {cnt} recruit_character (< 3)")
        self.assertEqual(failures, [], f"Empty/underfilled shell TAGs: {failures}")

    def test_v260_subideology_gfx_88_of_88_coverage(self) -> None:
        import re

        repo = Path(__file__).resolve().parent.parent
        sub_gfx = repo / "mod" / "interface" / "DHGE_subideologies.gfx"
        self.assertTrue(sub_gfx.is_file(), "Missing mod/interface/DHGE_subideologies.gfx")
        alias_names = re.findall(r'name\s*=\s*"(GFX_ideology_[^"]+)"', sub_gfx.read_text(encoding="utf-8-sig"))
        self.assertEqual(len(alias_names), len(set(alias_names)), "Duplicate spriteType in DHGE_subideologies.gfx")
        self.assertGreaterEqual(len(alias_names), 49)

        standalone = repo / "release_standalone" / "ShatteredDawn"
        ideo_fp = standalone / "common" / "ideologies" / "00_ideologies.txt"
        if ideo_fp.is_file():
            it = re.sub(r"#[^\n]*", "", ideo_fp.read_text(encoding="utf-8-sig", errors="replace"))
            subideos: set[str] = set()
            for m in re.finditer(r"\btypes\s*=\s*\{", it):
                pos, depth = m.end(), 1
                while pos < len(it) and depth > 0:
                    ch = it[pos]
                    if ch == "{":
                        depth += 1
                    elif ch == "}":
                        depth -= 1
                    elif depth == 1:
                        km = re.match(r"([A-Za-z0-9_]+)\s*=\s*\{", it[pos:])
                        if km:
                            subideos.add(km.group(1))
                            pos += km.end() - 1
                            depth += 1
                    pos += 1
            self.assertEqual(len(subideos), 88, f"Expected 88 sub-ideologies, found {len(subideos)}")
            sprites: set[str] = set()
            for root in (repo / "mod", standalone):
                for gfp in (root / "interface").rglob("*.gfx"):
                    gt = gfp.read_text(encoding="utf-8-sig", errors="replace")
                    sprites.update(re.findall(r'name\s*=\s*"(GFX_ideology_[^"]+)"', gt))
            missing = sorted(s for s in subideos if f"GFX_ideology_{s}" not in sprites)
            self.assertEqual(missing, [], f"Missing GFX_ideology_* sprites: {missing}")

    def test_v260_wave2_counts_and_raid_aliases(self) -> None:
        import re
        from pdx_parser import children_of, parse_file

        repo = Path(__file__).resolve().parent.parent
        standalone = repo / "release_standalone" / "ShatteredDawn"

        ag_fp = repo / "mod/common/intelligence_agencies/DHGE_v260_agencies.txt"
        ag_cnt = sum(1 for n in parse_file(ag_fp) if n.key == "intelligence_agency" and isinstance(n.value, list))
        self.assertGreaterEqual(ag_cnt, 72)

        op_fp = repo / "mod/common/operations/DHGE_v260_operations.txt"
        op_cnt = sum(1 for n in parse_file(op_fp) if n.key and isinstance(n.value, list))
        self.assertGreaterEqual(op_cnt, 16)

        mio_dir = repo / "mod/common/military_industrial_organization/organizations"
        mio_usa = sum(1 for n in parse_file(mio_dir / "DHGE_major_mios.txt") if n.key and isinstance(n.value, list))
        mio_w1 = sum(1 for n in parse_file(mio_dir / "DHGE_v250_mios_wave1.txt") if n.key and isinstance(n.value, list))
        mio_w2 = sum(1 for n in parse_file(mio_dir / "DHGE_v260_mios_wave2.txt") if n.key and isinstance(n.value, list))
        self.assertEqual(mio_usa, 6)
        self.assertEqual(mio_w1, 54)
        self.assertGreaterEqual(mio_w2, 33)
        self.assertGreaterEqual(mio_usa + mio_w1 + mio_w2, 93)

        sp_dir = repo / "mod/common/special_projects/projects"
        sp_cnt = sum(
            1
            for p in sorted(sp_dir.glob("DHGE_*.txt"))
            for n in parse_file(p)
            if n.key and isinstance(n.value, list)
        )
        self.assertGreaterEqual(sp_cnt, 15)

        raid_ids: set[str] = set()
        for rfp in sorted((repo / "mod/common/raids").glob("*.txt")):
            for n in parse_file(rfp):
                if n.key == "types" and isinstance(n.value, list):
                    for ch in children_of(n):
                        if ch.key and isinstance(ch.value, list):
                            raid_ids.add(ch.key)
        self.assertGreaterEqual(len(raid_ids), 13)
        if (standalone / "common/raids").is_dir():
            for rfp in sorted((standalone / "common/raids").glob("*.txt")):
                for n in parse_file(rfp):
                    if n.key == "types" and isinstance(n.value, list):
                        for ch in children_of(n):
                            if ch.key and isinstance(ch.value, list):
                                raid_ids.add(ch.key)
            self.assertGreaterEqual(len(raid_ids), 14)

        mil_gfx = (repo / "mod/interface/DHGE_v250_mil.gfx").read_text(encoding="utf-8")
        for rid in ("dhge_raid_bruneval", "dhge_raid_tirpitz", "dhge_raid_coastal_commando", "dhge_raid_supply_hub"):
            self.assertIn(f'name = "GFX_raid_type_icon_{rid}"', mil_gfx)

        htd_txt = (repo / "mod/common/scripted_effects/DHGE_v240_htd_effects.txt").read_text(encoding="utf-8-sig")
        htd_ids = {int(x) for x in re.findall(r"add_to_array\s*=\s*\{\s*DHGE_htd_list\s*=\s*(\d+)\s*\}", htd_txt)}
        self.assertGreaterEqual(len(htd_ids), 52)
        self.assertTrue(set(range(1, 53)).issubset(htd_ids))

    def test_v260_endonyms_state_provinces_and_exclusions(self) -> None:
        import re

        repo = Path(__file__).resolve().parent.parent
        standalone = repo / "release_standalone" / "ShatteredDawn"
        end_fp = repo / "mod/common/scripted_effects/DHGE_v260_endonyms_effects.txt"
        raw = end_fp.read_bytes()
        self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), "DHGE_v260_endonyms_effects.txt must be UTF-8 NO-BOM")
        txt = raw.decode("utf-8")

        # Verify PRU (Peru) is NOT inside Germanic (# DE) classifier; PRS (Prussia) is used instead.
        m_de = re.search(r"limit\s*=\s*\{([^\n]+)\}\s*\n\s*set_temp_variable\s*=\s*\{\s*DHGE_endo_grp\s*=\s*1\s*\}", txt)
        self.assertIsNotNone(m_de)
        self.assertNotIn("original_tag = PRU", m_de.group(1))
        self.assertIn("original_tag = PRS", m_de.group(1))

        cur_state: int | None = None
        pairs: set[tuple[int, int]] = set()
        for line in txt.splitlines():
            code = line.split("#", 1)[0]
            sm = re.search(r"\bstate\s*=\s*(\d+)\b", code)
            if sm:
                cur_state = int(sm.group(1))
            pm = re.search(r"set_province_name\s*=\s*\{\s*id\s*=\s*(\d+)", code)
            if pm:
                self.assertIsNotNone(cur_state, f"set_province_name outside state= block: {line}")
                pairs.add((cur_state, int(pm.group(1))))

        self.assertGreaterEqual(len(pairs), 217)
        provs = {p for _, p in pairs}
        self.assertNotIn(3151, provs, "Leningrad (3151) must be excluded from dynamic endonyms")
        self.assertNotIn(3529, provs, "Stalingrad (3529) must be excluded from dynamic endonyms")

        states_dir = standalone / "history" / "states"
        if states_dir.is_dir():
            state_provs: dict[int, set[int]] = {}
            for base_dir in (states_dir, repo / "mod" / "history" / "states"):
                if not base_dir.is_dir():
                    continue
                for sf in base_dir.glob("*.txt"):
                    st = re.sub(r"#[^\n]*", "", sf.read_text(encoding="utf-8-sig", errors="replace"))
                    idm = re.search(r"\bid\s*=\s*(\d+)", st)
                    pm = re.search(r"\bprovinces\s*=\s*\{([^}]*)\}", st, re.S)
                    if idm and pm:
                        state_provs[int(idm.group(1))] = {int(x) for x in re.findall(r"\d+", pm.group(1))}
            bad = sorted((s, p) for s, p in pairs if s not in state_provs or p not in state_provs[s])
            self.assertEqual(bad, [], f"Invalid (state_id, prov_id) pairs in endonyms: {bad}")

    def test_v260_eng_fra_inlay_windows_mounted(self) -> None:
        import re
        from pdx_parser import check_brace_balance, children_of, first_scalar, get_nodes, parse_file

        repo = Path(__file__).resolve().parent.parent
        inlay_fp = repo / "mod/common/focus_inlay_windows/DHGE_eng_fra_inlay.txt"
        gui_fp = repo / "mod/interface/DHGE_eng_fra_inlay.gui"
        self.assertTrue(inlay_fp.is_file(), "Missing DHGE_eng_fra_inlay.txt")
        self.assertTrue(gui_fp.is_file(), "Missing DHGE_eng_fra_inlay.gui")

        for fp in (inlay_fp, gui_fp):
            raw = fp.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"Unexpected BOM in {fp.name}")
            ok, errs = check_brace_balance(raw.decode("utf-8"))
            self.assertTrue(ok, f"Unbalanced braces in {fp.name}: {errs}")

        inlay_nodes = {n.key: children_of(n) for n in parse_file(inlay_fp) if n.key and isinstance(n.value, list)}
        gui_txt = gui_fp.read_text(encoding="utf-8")
        self.assertNotRegex(re.sub(r"#[^\n]*", "", gui_txt), r"\bclick_to_front\s*=\s*yes\b")
        self.assertNotIn("ESCAPE", re.sub(r"#[^\n]*", "", gui_txt))

        for nf_name, win_id, gui_name in (
            ("DHGE_eng_focus.txt", "DHGE_eng_cabinet_inlay_window", "DHGE_eng_cabinet_inlay_ui"),
            ("DHGE_fra_focus.txt", "DHGE_fra_cabinet_inlay_window", "DHGE_fra_cabinet_inlay_ui"),
        ):
            self.assertIn(win_id, inlay_nodes)
            self.assertEqual(first_scalar(inlay_nodes[win_id], "window_name"), gui_name)
            self.assertEqual(first_scalar(inlay_nodes[win_id], "internal"), "yes")
            self.assertIn(f'name = "{gui_name}"', gui_txt)

            nf_nodes = parse_file(repo / "mod/common/national_focus" / nf_name)
            mounted_ids = []
            for tn in nf_nodes:
                if tn.key == "focus_tree" and isinstance(tn.value, list):
                    for iw in get_nodes(children_of(tn), "inlay_window"):
                        mounted_ids.append(first_scalar(children_of(iw), "id"))
            self.assertIn(win_id, mounted_ids, f"{nf_name} does not mount {win_id}")

    def test_v260_loc_no_invalid_brackets_and_bom(self) -> None:
        import re

        repo = Path(__file__).resolve().parent.parent
        defined_sloc: set[str] = set()
        for sfp in (repo / "mod/common/scripted_localisation").glob("*.txt"):
            st = re.sub(r"#[^\n]*", "", sfp.read_text(encoding="utf-8-sig", errors="replace"))
            defined_sloc.update(re.findall(r"\bname\s*=\s*([A-Za-z0-9_]+)", st))

        valid_var_re = re.compile(
            r"^\[\?(?:(?:Root|ROOT|This|THIS|From|FROM|Prev|PREV)\.)?[A-Za-z0-9_]+(?:\.(?:Get[A-Za-z]+))?(?:\|[%+\-=*0-9A-Za-z]+)?\]$"
        )
        valid_scope_re = re.compile(
            r"^\[(?:(?:Root|ROOT|This|THIS|From|FROM|Prev|PREV|[A-Z0-9]{3})\.)?([A-Za-z0-9_]+)\]$"
        )
        builtin_methods = {"leader_name_two", "leader_title_two"}

        bad: list[str] = []
        yml_files = []
        for lang in ("english", "simp_chinese"):
            yml_files.extend(sorted((repo / "mod/localisation" / lang).glob(f"DHGE_v260_*_l_{lang}.yml")))
        self.assertGreaterEqual(len(yml_files), 10)

        for yfp in yml_files:
            raw = yfp.read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), f"Missing UTF-8 BOM in {yfp.name}")
            txt = raw[3:].decode("utf-8")
            for lineno, line in enumerate(txt.splitlines(), 1):
                m = re.match(r'^\s*[A-Za-z0-9_.\-]+:\d*\s*"(.*)"\s*(?:#.*)?$', line)
                if not m:
                    continue
                val = m.group(1)
                if val.count("[") != val.count("]"):
                    bad.append(f"{yfp.name}:{lineno}: unbalanced brackets")
                    continue
                for tok in re.findall(r"\[[^\]]*\]", val):
                    if valid_var_re.match(tok):
                        continue
                    sm = valid_scope_re.match(tok)
                    if sm:
                        fn = sm.group(1)
                        if fn.startswith("Get") or fn in builtin_methods or fn in defined_sloc:
                            continue
                    bad.append(f"{yfp.name}:{lineno}: {tok}")
        self.assertEqual(bad, [], f"Invalid [...] brackets in v2.6.0 loc: {bad[:20]}")

    def test_v260_zero_meta_triggers_and_strict_registrations(self) -> None:
        import re

        import build_standalone_release as bsr
        import check_mod as cm

        repo = Path(__file__).resolve().parent.parent
        mod_dir = repo / "mod"

        self.assertEqual(cm.check_meta_triggers(mod_dir), [])
        hits: list[str] = []
        for fp in sorted(mod_dir.rglob("*.txt")):
            if fp.name.startswith("DHGE_") or fp.name.startswith("_War_Room"):
                raw = fp.read_text(encoding="utf-8-sig", errors="replace")
                for lineno, line in enumerate(raw.splitlines(), 1):
                    if re.search(r"\bmeta_trigger\b", line.split("#", 1)[0]):
                        hits.append(f"{fp.relative_to(mod_dir).as_posix()}:{lineno}")
        self.assertEqual(hits, [], f"Forbidden meta_trigger found: {hits}")

        with tempfile.TemporaryDirectory() as tmp:
            tmod = Path(tmp) / "mod"
            (tmod / "common/scripted_triggers").mkdir(parents=True)
            (tmod / "common/decisions").mkdir(parents=True)
            (tmod / "common/scripted_triggers/DHGE_ok.txt").write_text("# meta_trigger = {}\nDHGE_t = { always = yes }\n", encoding="utf-8")
            (tmod / "common/scripted_triggers/_War_Room_scripted_triggers.txt").write_text("# 0 meta_trigger\nwr_ok = { always = yes }\n", encoding="utf-8")
            self.assertEqual(cm.check_meta_triggers(tmod), [])

            (tmod / "common/scripted_triggers/DHGE_bad.txt").write_text("DHGE_b = { meta_trigger = { text = {} } }\n", encoding="utf-8")
            (tmod / "common/decisions/DHGE_bad_dec.txt").write_text("cat = { d = { available = { meta_trigger = {} } } }\n", encoding="utf-8")
            (tmod / "common/scripted_triggers/_War_Room_Operations_Spy_Operations_scripted_triggers.txt").write_text(
                "wr_bad = { meta_trigger = {} }\n", encoding="utf-8"
            )
            errs = cm.check_meta_triggers(tmod)
            self.assertEqual(len(errs), 3, f"Expected 3 [meta-trigger-guard] hits, got: {errs}")
            for e in errs:
                self.assertIn("[meta-trigger-guard]", e)

        for fn in self.V260_OVERHAUL_TREES:
            self.assertIn(fn, cm.V21_OVERHAUL_TREES)
            self.assertIn(fn, cm.V22_ZERO_SHORT_TREES)
        for fn in ("DHGE_v260_compliance_dynmod.txt", "DHGE_v260_cw_dynmod.txt", "DHGE_v260_wnord_dynmod.txt"):
            self.assertIn(fn, cm.STATE_DYNMOD_STRICT_FILES)
        for fn in ("DHGE_almanac_gui.txt", "DHGE_hog_and_warend_gui.txt"):
            self.assertIn(fn, cm.SGUI_V220_STRICT_FILES)

        self.assertEqual(bsr.VERSION, "4.9.1")
        self.assertIn('version="4.9.1"', (repo / "mod/descriptor.mod").read_text(encoding="utf-8"))
        reg = json.loads((repo / "tools/tag_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(reg["mod_version"], "v4.9.1")
        self.assertIn("## Current Release Status (`v4.9.1`)", (repo / "docs/HISTORICAL_PHOTO_CREDITS.txt").read_text(encoding="utf-8"))
        for rel in self.ACTIVE_VERSION_YMLS:
            raw = (repo / rel).read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), f"Missing UTF-8 BOM in {rel}")
            txt = raw[3:].decode("utf-8")
            self.assertIn("v4.9.1", txt, f"Missing v4.9.1 in {rel}")
            self.assertNotIn("v2.8.0", txt, f"Stale v2.8.0 in {rel}")
            self.assertNotIn("v2.7.0", txt, f"Stale v2.7.0 in {rel}")
            self.assertNotIn("v2.6.0", txt, f"Stale v2.6.0 in {rel}")
            self.assertNotIn("v2.5.1", txt, f"Stale v2.5.1 in {rel}")


class TestV270IntegrationGates(unittest.TestCase):
    """v2.7.0 integration gates: Act-II singleton clock, 50 formables + Patch 33, 25 landmarks, ship modules, Wave-3 counts, UI/presets/map modes, loc BOM & brackets."""

    ACTIVE_VERSION_YMLS = (
        "mod/localisation/english/DHGE_cosmetic_l_english.yml",
        "mod/localisation/simp_chinese/DHGE_cosmetic_l_simp_chinese.yml",
        "mod/localisation/english/DHGE_redux_ui_l_english.yml",
        "mod/localisation/simp_chinese/DHGE_redux_ui_l_simp_chinese.yml",
        "mod/localisation/english/DHGE_startup_l_english.yml",
        "mod/localisation/simp_chinese/DHGE_startup_l_simp_chinese.yml",
        "mod/localisation/english/replace/zzz_DHGE_frontend_replace_l_english.yml",
        "mod/localisation/simp_chinese/replace/zzz_DHGE_frontend_replace_l_simp_chinese.yml",
    )

    V270_FOCUS_FILES = (
        # 10 Americas files
        "DHGE_bra_focus.txt",
        "DHGE_arg_focus.txt",
        "DHGE_mex_focus.txt",
        "DHGE_chl_focus.txt",
        "DHGE_col_focus.txt",
        "DHGE_pru_focus.txt",
        "DHGE_ven_focus.txt",
        "DHGE_cub_focus.txt",
        "DHGE_latam_focus.txt",
        "DHGE_shared_pan_american.txt",
        # 9 MENA / Colonial v2 files (DHGE_shared_colonial_modules.txt pre-registered since v2.1)
        "DHGE_per_focus.txt",
        "DHGE_egy_focus.txt",
        "DHGE_eth_focus.txt",
        "DHGE_irq_focus.txt",
        "DHGE_sau_focus.txt",
        "DHGE_afg_focus.txt",
        "DHGE_mena_africa_focus.txt",
        "DHGE_shared_colonial_modules.txt",
        "DHGE_shared_mena_oil.txt",
    )

    def test_v270_act2_singleton_no_ger_hooks_and_ast_guard(self) -> None:
        import re

        import check_mod as cm

        repo = Path(__file__).resolve().parent.parent
        mod_dir = repo / "mod"
        act2_files = sorted((mod_dir / "common/on_actions").glob("DHGE_act2*_on_actions.txt"))
        self.assertGreaterEqual(len(act2_files), 5)

        self.assertEqual(cm.check_act2_no_ger_singleton(mod_dir), [])
        for fp in act2_files:
            nc = re.sub(r"#[^\n]*", "", fp.read_text(encoding="utf-8-sig"))
            self.assertNotRegex(nc, r"\bon_monthly_GER\b", f"Active on_monthly_GER in {fp.name}")
            self.assertNotRegex(nc, r"\bon_weekly_GER\b", f"Active on_weekly_GER in {fp.name}")

        core_nc = re.sub(
            r"#[^\n]*", "", (mod_dir / "common/on_actions/DHGE_act2_on_actions.txt").read_text(encoding="utf-8-sig")
        )
        self.assertIn("DHGE_act2_monthly_pulse_lock", core_nc)

        # Positive & negative AST guard test (comments must be ignored; active hooks rejected)
        with tempfile.TemporaryDirectory() as tmp:
            tmod = Path(tmp) / "mod"
            oa = tmod / "common/on_actions"
            oa.mkdir(parents=True)
            (oa / "DHGE_act2_ok_on_actions.txt").write_text(
                "# on_monthly_GER = {} on_weekly_GER = {}\non_actions = {\n\ton_monthly = { effect = { } }\n}\n",
                encoding="utf-8",
            )
            (oa / "DHGE_other_on_actions.txt").write_text(
                "on_actions = { on_monthly_GER = { effect = { } } }\n",
                encoding="utf-8",
            )
            self.assertEqual(cm.check_act2_no_ger_singleton(tmod), [])

            (oa / "DHGE_act2_bad_on_actions.txt").write_text(
                "on_actions = {\n\ton_monthly_GER = { effect = { } }\n\ton_weekly_GER = { effect = { } }\n}\n",
                encoding="utf-8",
            )
            errs = cm.check_act2_no_ger_singleton(tmod)
            self.assertEqual(len(errs), 2, f"Expected 2 [act2-no-ger-singleton] hits, got: {errs}")
            for e in errs:
                self.assertIn("[act2-no-ger-singleton]", e)

    def test_v270_formables_50_unique_and_patch33_formable_prb(self) -> None:
        import re

        import dh_base_patch_specs as specs
        from pdx_parser import children_of, parse_file

        repo = Path(__file__).resolve().parent.parent
        dec_dir = repo / "mod/common/decisions"
        f1 = dec_dir / "DHGE_formables_decisions.txt"
        f2 = dec_dir / "DHGE_v270_formables_decisions.txt"

        def _extract_formables(fp: Path) -> tuple[list[str], list[str]]:
            ids: list[str] = []
            ctags: list[str] = []
            for cat_n in parse_file(fp):
                if isinstance(cat_n.value, list):
                    for dn in children_of(cat_n):
                        if dn.key and dn.key.startswith("DHGE_dec_form_") and isinstance(dn.value, list):
                            ids.append(dn.key)
            nc = re.sub(r"#[^\n]*", "", fp.read_text(encoding="utf-8-sig"))
            ctags.extend(re.findall(r"\bset_cosmetic_tag\s*=\s*([A-Za-z0-9_]+)", nc))
            return ids, ctags

        ids_1, tags_1 = _extract_formables(f1)
        ids_2, tags_2 = _extract_formables(f2)
        self.assertEqual(len(ids_1), 30)
        self.assertEqual(len(ids_2), 20)
        all_ids = ids_1 + ids_2
        all_tags = tags_1 + tags_2
        self.assertEqual(len(all_ids), 50)
        self.assertEqual(len(set(all_ids)), 50, "Duplicate DHGE formable decision ID")
        self.assertEqual(len(all_tags), 50)
        self.assertEqual(len(set(all_tags)), 50, "Duplicate DHGE formable cosmetic tag")

        # Promoted mod/common/decisions/_Formable_Nations_decisions.txt keeps disabled Formable_PRB & renamed CAT/YUG
        form_mod = (Path(__file__).resolve().parent.parent / "mod/common/decisions/_Formable_Nations_decisions.txt").read_text(encoding="utf-8")
        for fid in ("Formable_TRC", "Formable_SCN", "Formable_BLT", "Formable_CLT", "Formable_PRB"):
            m_f = re.search(rf"(?m)^[ \t]*{fid}\s*=\s*\{{[\s\S]{{0,500}}?allowed\s*=\s*\{{\s*always\s*=\s*no\s*\}}", form_mod)
            self.assertIsNotNone(m_f, f"Promoted _Formable_Nations_decisions.txt missing always=no for {fid}")
        self.assertIn("DHGE_FORM_CATALONIA", form_mod)
        self.assertIn("DHGE_FORM_YUGOSLAVIA_REFORMED", form_mod)

    def test_v270_landmarks_25_states_and_75_dynmods(self) -> None:
        import re

        from pdx_parser import children_of, get_nodes, parse_file

        repo = Path(__file__).resolve().parent.parent
        dyn_fp = repo / "mod/common/dynamic_modifiers/DHGE_v270_landmarks_dynmod.txt"
        oa_fp = repo / "mod/common/on_actions/DHGE_v270_landmarks_on_actions.txt"

        dyn_nodes = [n for n in parse_file(dyn_fp) if n.key and isinstance(n.value, list)]
        self.assertEqual(len(dyn_nodes), 75)
        self.assertEqual(len({n.key for n in dyn_nodes}), 75)
        missing_rt = [n.key for n in dyn_nodes if not get_nodes(children_of(n), "remove_trigger")]
        self.assertEqual(missing_rt, [], f"Landmark dynmods missing remove_trigger: {missing_rt}")

        oa_nc = re.sub(r"#[^\n]*", "", oa_fp.read_text(encoding="utf-8-sig"))
        self.assertNotRegex(oa_nc, r"\bon_daily\b")
        state_ids: list[int] = []
        for n in parse_file(oa_fp):
            if n.key == "on_actions" and isinstance(n.value, list):
                for hook in get_nodes(children_of(n), "on_startup"):
                    for eff in get_nodes(children_of(hook), "effect"):
                        for if_n in get_nodes(children_of(eff), "if"):
                            for ch in children_of(if_n):
                                if ch.key and ch.key.isdigit() and isinstance(ch.value, list):
                                    state_ids.append(int(ch.key))
        self.assertEqual(len(state_ids), 25)
        self.assertEqual(len(set(state_ids)), 25, f"Duplicate landmark state IDs: {state_ids}")

        standalone_states = repo / "release_standalone/ShatteredDawn/history/states"
        if standalone_states.is_dir():
            valid_states: set[int] = set()
            for base_dir in (standalone_states, repo / "mod/history/states"):
                if not base_dir.is_dir():
                    continue
                for sf in base_dir.glob("*.txt"):
                    st = re.sub(r"#[^\n]*", "", sf.read_text(encoding="utf-8-sig", errors="replace"))
                    m = re.search(r"\bid\s*=\s*(\d+)", st)
                    if m:
                        valid_states.add(int(m.group(1)))
            invalid = sorted(sid for sid in state_ids if sid not in valid_states)
            self.assertEqual(invalid, [], f"Invalid landmark state IDs: {invalid}")

    def test_v270_ship_modules_10_additive_and_base_untouched(self) -> None:
        from pdx_parser import children_of, parse_file

        repo = Path(__file__).resolve().parent.parent
        mod_dir = repo / "mod/common/units/equipment/modules"
        mod_base = mod_dir / "00_ship_modules.txt"
        self.assertTrue(mod_base.is_file(), "mod/ must own promoted 00_ship_modules.txt")
        self.assertFalse(mod_base.read_bytes().startswith(b"\xef\xbb\xbf"))
        self.assertTrue(check_brace_balance(mod_base.read_text(encoding="utf-8"))[0])

        def _module_ids(fp: Path) -> list[str]:
            out: list[str] = []
            for n in parse_file(fp):
                if n.key == "equipment_modules" and isinstance(n.value, list):
                    for ch in children_of(n):
                        if ch.key and ch.key != "limit" and isinstance(ch.value, list):
                            out.append(ch.key)
            return out

        v270_ids = _module_ids(mod_dir / "DHGE_v270_ship_modules.txt")
        self.assertEqual(len(v270_ids), 10)
        self.assertEqual(len(set(v270_ids)), 10)

        base_ids = _module_ids(mod_base)
        self.assertEqual(len(base_ids), 88)
        self.assertEqual(set(v270_ids) & set(base_ids), set())

        sa_base = repo / "release_standalone/ShatteredDawn/common/units/equipment/modules/00_ship_modules.txt"
        if sa_base.is_file():
            self.assertEqual(set(_module_ids(sa_base)), set(base_ids))

    def test_v270_mios_medals_diplo_arms_and_conferences(self) -> None:
        from pdx_parser import children_of, first_scalar, parse_file

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        # 105 total DHGE MIOs (6 + 54 + 33 + 12)
        mio_dir = mod / "common/military_industrial_organization/organizations"
        mio_counts = {}
        all_mios: list[str] = []
        for fn, expected in (
            ("DHGE_major_mios.txt", 6),
            ("DHGE_v250_mios_wave1.txt", 54),
            ("DHGE_v260_mios_wave2.txt", 33),
            ("DHGE_v270_mios_wave3.txt", 12),
        ):
            ids = [n.key for n in parse_file(mio_dir / fn) if n.key and isinstance(n.value, list)]
            mio_counts[fn] = len(ids)
            self.assertEqual(len(ids), expected, f"{fn} expected {expected} MIOs, got {len(ids)}")
            all_mios.extend(ids)
        self.assertEqual(len(all_mios), 105)
        self.assertEqual(len(set(all_mios)), 105, "Duplicate DHGE MIO ID")

        # +24 unit medals
        medal_ids: list[str] = []
        for n in parse_file(mod / "common/unit_medals/DHGE_v270_unit_medals.txt"):
            if n.key == "unit_medals" and isinstance(n.value, list):
                for ch in children_of(n):
                    if ch.key and isinstance(ch.value, list):
                        medal_ids.append(ch.key)
        self.assertEqual(len(medal_ids), 24)
        self.assertEqual(len(set(medal_ids)), 24)

        # +8 new diplo actions (16 total)
        def _diplo_ids(fp: Path) -> list[str]:
            out: list[str] = []
            for n in parse_file(fp):
                if n.key == "scripted_diplomatic_actions" and isinstance(n.value, list):
                    for ch in children_of(n):
                        if ch.key and isinstance(ch.value, list):
                            out.append(ch.key)
            return out

        da_v220 = _diplo_ids(mod / "common/scripted_diplomatic_actions/DHGE_v220_diplo_actions.txt")
        da_v270 = _diplo_ids(mod / "common/scripted_diplomatic_actions/DHGE_v270_diplo_actions.txt")
        self.assertEqual(len(da_v220), 8)
        self.assertEqual(len(da_v270), 8)
        self.assertEqual(len(set(da_v220 + da_v270)), 16)

        # 12 arms market decisions
        am_decs = [
            ch.key
            for n in parse_file(mod / "common/decisions/DHGE_v270_arms_market_decisions.txt")
            if isinstance(n.value, list)
            for ch in children_of(n)
            if ch.key and isinstance(ch.value, list)
        ]
        self.assertEqual(len(am_decs), 12)
        self.assertEqual(len(set(am_decs)), 12)

        # 12 conference summit events (fire_only_once = yes; 39 total triggered-only) + 12 decisions
        conf_nodes = [
            n
            for n in parse_file(mod / "events/DHGE_v270_conference_events.txt")
            if n.key in ("country_event", "news_event") and isinstance(n.value, list)
        ]
        self.assertEqual(len(conf_nodes), 39)
        summits = [
            first_scalar(children_of(n), "id")
            for n in conf_nodes
            if first_scalar(children_of(n), "fire_only_once") == "yes"
        ]
        self.assertEqual(len(summits), 12)
        for n in conf_nodes:
            self.assertEqual(first_scalar(children_of(n), "is_triggered_only"), "yes")

        conf_decs = [
            ch.key
            for n in parse_file(mod / "common/decisions/DHGE_v270_conferences_decisions.txt")
            if isinstance(n.value, list)
            for ch in children_of(n)
            if ch.key and isinstance(ch.value, list)
        ]
        self.assertEqual(len(conf_decs), 12)

    def test_v270_map_modes_preset_factions_and_ig_decisions(self) -> None:
        import re

        from pdx_parser import children_of, first_scalar, get_nodes, parse_file

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        # 8 DHGE map modes (6 from v2.7.0 + DHGE_crisis_flashpoint in v2.8.0 + DHGE_coldwar_bloc_nuclear in v2.9.0), all update_daily = no
        mm_nodes: list[tuple[str, str | None]] = []
        for n in parse_file(mod / "common/map_modes/DHGE_map_modes.txt"):
            if n.key == "scripted_map_modes" and isinstance(n.value, list):
                for ch in children_of(n):
                    if ch.key and isinstance(ch.value, list):
                        mm_nodes.append((ch.key, first_scalar(children_of(ch), "update_daily")))
        self.assertEqual(len(mm_nodes), 8)
        for mid, ud in mm_nodes:
            self.assertEqual(ud, "no", f"Map mode {mid} must set update_daily = no")

        bad_mm_eq: list[str] = []
        for fp in sorted(mod.rglob("*.txt")):
            nc = re.sub(r"#[^\n]*", "", fp.read_text(encoding="utf-8-sig", errors="replace"))
            if re.search(r"\bmap_mode\s*=", nc):
                bad_mm_eq.append(fp.relative_to(mod).as_posix())
        self.assertEqual(bad_mm_eq, [], f"Invalid 'map_mode =' (must be 'mapmode ='): {bad_mm_eq}")

        # 7 DHGE_MASTER_PRESET options
        preset_opts: list[str | None] = []
        for n in parse_file(mod / "common/game_rules/DHGE_master_preset.txt"):
            if n.key == "DHGE_MASTER_PRESET" and isinstance(n.value, list):
                for ch in children_of(n):
                    if ch.key in ("default", "option") and isinstance(ch.value, list):
                        preset_opts.append(first_scalar(children_of(ch), "name"))
        self.assertEqual(len(preset_opts), 7)
        self.assertEqual(len(set(preset_opts)), 7)

        # 4 CW faction templates + 12 ratio_progress goals (0 active calc_true_if)
        tpl_ids = {
            n.key
            for n in parse_file(mod / "common/factions/templates/DHGE_factions.txt")
            if n.key and isinstance(n.value, list)
        }
        cw_tpls = {
            "faction_template_dhge_nato",
            "faction_template_dhge_wto",
            "faction_template_dhge_nam",
            "faction_template_dhge_paneuropa",
        }
        self.assertTrue(cw_tpls.issubset(tpl_ids), f"Missing CW faction templates: {cw_tpls - tpl_ids}")
        self.assertGreaterEqual(len(tpl_ids), 19)

        fg_fp = mod / "common/factions/goals/DHGE_v270_faction_goals.txt"
        fg_nc = re.sub(r"#[^\n]*", "", fg_fp.read_text(encoding="utf-8-sig"))
        self.assertNotRegex(fg_nc, r"\bcalc_true_if\b")
        goal_nodes = [n for n in parse_file(fg_fp) if n.key and isinstance(n.value, list)]
        self.assertEqual(len(goal_nodes), 12)
        for gn in goal_nodes:
            ch = children_of(gn)
            self.assertTrue(get_nodes(ch, "ratio_progress"), f"{gn.key} missing ratio_progress")
            self.assertEqual(first_scalar(ch, "auto_complete"), "yes", f"{gn.key} missing auto_complete = yes")

        # 16 4-verb IG decisions
        ig_decs = {
            ch.key
            for n in parse_file(mod / "common/decisions/DHGE_v270_interest_groups_decisions.txt")
            if isinstance(n.value, list)
            for ch in children_of(n)
            if ch.key and isinstance(ch.value, list)
        }
        expected_ig = {
            f"DHGE_v270_ig_{grp}_{verb}"
            for grp in ("ind", "mil", "lab", "int")
            for verb in ("consult", "subsidize", "coopt", "curb")
        }
        self.assertEqual(ig_decs, expected_ig)

    def test_v270_loc_no_invalid_brackets_and_bom(self) -> None:
        import re

        repo = Path(__file__).resolve().parent.parent
        defined_sloc: set[str] = set()
        for sfp in (repo / "mod/common/scripted_localisation").glob("*.txt"):
            st = re.sub(r"#[^\n]*", "", sfp.read_text(encoding="utf-8-sig", errors="replace"))
            defined_sloc.update(re.findall(r"\bname\s*=\s*([A-Za-z0-9_]+)", st))

        valid_var_re = re.compile(
            r"^\[\?(?:(?:Root|ROOT|This|THIS|From|FROM|Prev|PREV|Controller|CONTROLLER|Owner|OWNER|Capital|CAPITAL|global)\.)*[A-Za-z0-9_]+(?:\.(?:Get[A-Za-z]+))?(?:\|[%+\-=*0-9A-Za-z]+)?\]$"
        )
        valid_scope_re = re.compile(
            r"^\[(?:(?:Root|ROOT|This|THIS|From|FROM|Prev|PREV|Controller|CONTROLLER|Owner|OWNER|Capital|CAPITAL|[A-Z0-9]{3})\.)*([A-Za-z0-9_]+)\]$"
        )
        builtin_methods = {"leader_name_two", "leader_title_two"}

        en_files = sorted((repo / "mod/localisation/english").glob("DHGE_v270_*_l_english.yml"))
        cn_files = sorted((repo / "mod/localisation/simp_chinese").glob("DHGE_v270_*_l_simp_chinese.yml"))
        self.assertEqual(len(en_files), 5, f"Expected 5 EN v2.7.0 ymls, got {[p.name for p in en_files]}")
        self.assertEqual(len(cn_files), 5, f"Expected 5 CN v2.7.0 ymls, got {[p.name for p in cn_files]}")

        bad: list[str] = []
        keys_by_stem: dict[str, set[str]] = {}
        for yfp in en_files + cn_files:
            raw = yfp.read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), f"Missing UTF-8 BOM in {yfp.name}")
            txt = raw[3:].decode("utf-8")
            keys: set[str] = set()
            for lineno, line in enumerate(txt.splitlines(), 1):
                m = re.match(r'^\s*([A-Za-z0-9_.\-]+):\d*\s*"(.*)"\s*(?:#.*)?$', line)
                if not m:
                    continue
                keys.add(m.group(1))
                val = m.group(2)
                if val.count("[") != val.count("]"):
                    bad.append(f"{yfp.name}:{lineno}: unbalanced brackets")
                    continue
                for tok in re.findall(r"\[[^\]]*\]", val):
                    if valid_var_re.match(tok):
                        continue
                    sm = valid_scope_re.match(tok)
                    if sm:
                        fn = sm.group(1)
                        if fn.startswith("Get") or fn in builtin_methods or fn in defined_sloc:
                            continue
                    bad.append(f"{yfp.name}:{lineno}: {tok}")
            keys_by_stem[yfp.name] = keys
        self.assertEqual(bad, [], f"Invalid [...] brackets in v2.7.0 loc: {bad[:20]}")

        for efp in en_files:
            cfp_name = efp.name.replace("_l_english.yml", "_l_simp_chinese.yml")
            self.assertIn(cfp_name, keys_by_stem)
            self.assertEqual(keys_by_stem[efp.name], keys_by_stem[cfp_name], f"EN/CN key mismatch: {efp.name}")

    def test_v270_strict_registrations_and_version_parity(self) -> None:
        import build_standalone_release as bsr
        import check_mod as cm

        repo = Path(__file__).resolve().parent.parent
        self.assertEqual(len(cm.V21_OVERHAUL_TREES), 129)
        self.assertEqual(len(cm.V22_ZERO_SHORT_TREES), 129)
        for fn in self.V270_FOCUS_FILES:
            self.assertIn(fn, cm.V21_OVERHAUL_TREES)
            self.assertIn(fn, cm.V22_ZERO_SHORT_TREES)
        for fn in ("DHGE_v270_amer_dynmod.txt", "DHGE_v270_mena_dynmod.txt", "DHGE_v270_landmarks_dynmod.txt"):
            self.assertIn(fn, cm.STATE_DYNMOD_STRICT_FILES)
        self.assertIn("DHGE_theater_warroom_gui.txt", cm.SGUI_V220_STRICT_FILES)
        self.assertIn("DHGE_v270_", cm.SGUI_V220_STRICT_PREFIXES)

        self.assertEqual(bsr.VERSION, "4.9.1")
        self.assertIn('version="4.9.1"', (repo / "mod/descriptor.mod").read_text(encoding="utf-8"))
        reg = json.loads((repo / "tools/tag_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(reg["mod_version"], "v4.9.1")
        self.assertIn("## Current Release Status (`v4.9.1`)", (repo / "docs/HISTORICAL_PHOTO_CREDITS.txt").read_text(encoding="utf-8"))
        for rel in self.ACTIVE_VERSION_YMLS:
            raw = (repo / rel).read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), f"Missing UTF-8 BOM in {rel}")
            txt = raw[3:].decode("utf-8")
            self.assertIn("v4.9.1", txt, f"Missing v4.9.1 in {rel}")
            self.assertNotIn("v2.8.0", txt, f"Stale v2.8.0 in {rel}")
            self.assertNotIn("v2.7.0", txt, f"Stale v2.7.0 in {rel}")
            self.assertNotIn("v2.6.0", txt, f"Stale v2.6.0 in {rel}")


class TestV280IntegrationGates(unittest.TestCase):
    """v2.8.0 integration gates: 780 techs/19 chunks, ship modules, Patch 25/28/34, single trees, 119 MIOs, 27 SPs, 22 raids + MAD lock, 84 HTD, systems, loc BOM & brackets."""

    ACTIVE_VERSION_YMLS = (
        "mod/localisation/english/DHGE_cosmetic_l_english.yml",
        "mod/localisation/simp_chinese/DHGE_cosmetic_l_simp_chinese.yml",
        "mod/localisation/english/DHGE_redux_ui_l_english.yml",
        "mod/localisation/simp_chinese/DHGE_redux_ui_l_simp_chinese.yml",
        "mod/localisation/english/DHGE_startup_l_english.yml",
        "mod/localisation/simp_chinese/DHGE_startup_l_simp_chinese.yml",
        "mod/localisation/english/replace/zzz_DHGE_frontend_replace_l_english.yml",
        "mod/localisation/simp_chinese/replace/zzz_DHGE_frontend_replace_l_simp_chinese.yml",
    )

    V280_CHINA_FOCUS_FILES = (
        "DHGE_man_focus.txt",
        "DHGE_nea_focus.txt",
        "DHGE_naj_focus.txt",
        "DHGE_gsu_focus.txt",
        "DHGE_shx_focus.txt",
        "DHGE_gxc_focus.txt",
        "DHGE_gnd_focus.txt",
        "DHGE_yun_focus.txt",
        "DHGE_scp_focus.txt",
        "DHGE_xij_focus.txt",
        "DHGE_ma_clique_focus.txt",
        "DHGE_china_warlords_focus.txt",
        "DHGE_shared_china_unification.txt",
    )

    V280_SEA_FOCUS_FILES = (
        "DHGE_sia_focus.txt",
        "DHGE_phi_focus.txt",
        "DHGE_dei_focus.txt",
        "DHGE_vin_focus.txt",
        "DHGE_kor_focus.txt",
        "DHGE_brm_focus.txt",
        "DHGE_mal_focus.txt",
        "DHGE_mon_focus.txt",
        "DHGE_tib_focus.txt",
        "DHGE_asia_regional_focus.txt",
    )

    V270_SHIP_MODULES_EXPECTED = (
        "dhge_ship_radar_5_phased",
        "dhge_ship_fcs_4_digital",
        "dhge_ship_sonar_3_bow",
        "dhge_ship_sub_homing_torpedo_5",
        "dhge_ship_sam_launcher_1",
        "dhge_ship_ashm_launcher_1",
        "dhge_ship_asroc_launcher_5",
        "dhge_ship_nuclear_sub_engine_5",
        "dhge_ship_nuclear_cruiser_engine_5",
        "dhge_ship_angled_deck_space",
    )

    def test_v280_tech_780_auto_research_19_chunks_and_ship_modules(self) -> None:
        import math
        import re
        from collections import defaultdict, deque

        import dh_base_patch_specs as bps

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        cat = json.loads((repo / "baseline/dh_catalog.json").read_text(encoding="utf-8"))
        techs = cat["technologies"]
        self.assertEqual(len(techs), 792)

        # Zero DAG cycles across all 780 techs
        indeg = {tid: 0 for tid in techs}
        children: dict[str, list[str]] = defaultdict(list)
        for tid, info in techs.items():
            for pre in info.get("prerequisites") or []:
                if pre in techs:
                    children[pre].append(tid)
                    indeg[tid] += 1
        q = deque(tid for tid, d in indeg.items() if d == 0)
        visited = 0
        while q:
            u = q.popleft()
            visited += 1
            for v in children[u]:
                indeg[v] -= 1
                if indeg[v] == 0:
                    q.append(v)
        self.assertEqual(visited, 792, f"DAG cycle detected: {792 - visited} nodes stuck")

        man = json.loads((repo / "baseline/auto_research_manifest.json").read_text(encoding="utf-8"))
        st = man["stats"]
        self.assertEqual(st["total_catalog"], 792)
        self.assertEqual(st["eligible"], 766)
        self.assertEqual(st["loc_cn_has_cjk"], 766)
        self.assertEqual(st["loc_cn_same_as_en"], 0)
        self.assertEqual(st["self_loops_cleaned"], 0)
        self.assertEqual(st["domain_count"], 12)
        self.assertEqual(st["bucket_size"], 50)

        # 19 auto-research sub-chunks, all <= 50
        chunk_sizes: list[int] = []
        for d in range(1, 13):
            cnt = st["domain_counts"][str(d)]
            n_chunks = math.ceil(cnt / 50)
            rem = cnt
            for _ in range(n_chunks):
                sz = min(50, rem)
                chunk_sizes.append(sz)
                rem -= sz
        self.assertEqual(len(chunk_sizes), 21, f"Expected 21 chunks, got {len(chunk_sizes)}: {chunk_sizes}")
        self.assertTrue(all(1 <= sz <= 50 for sz in chunk_sizes), chunk_sizes)
        self.assertEqual(sum(chunk_sizes), 766)

        # 10/10 v2.7.0 ship modules wired via enable_equipment_modules in mod/common/technologies/
        enabled_mods: set[str] = set()
        for tfp in sorted((mod / "common/technologies").glob("*.txt")):
            nc = re.sub(r"#[^\n]*", "", tfp.read_text(encoding="utf-8-sig"))
            for m in re.finditer(r"\benable_equipment_modules\s*=\s*\{([^}]*)\}", nc, re.S):
                enabled_mods.update(re.findall(r"[A-Za-z0-9_]+", m.group(1)))
        missing_mods = sorted(set(self.V270_SHIP_MODULES_EXPECTED) - enabled_mods)
        self.assertEqual(missing_mods, [], f"Unwired v2.7.0 ship modules: {missing_mods}")

        # Promoted mod/common/script_enums.txt contains all 54 v2.4.0+v2.8.0 additive tokens cleanly
        se_fp = mod / "common/script_enums.txt"
        se_raw = se_fp.read_bytes()
        self.assertFalse(se_raw.startswith(b"\xef\xbb\xbf"))
        se_nc = re.sub(r"#[^\n]*", "", se_raw.decode("utf-8"))
        eq_nc = re.sub(
            r"#[^\n]*",
            "",
            (mod / "common/units/equipment/zzz_DHGE_v280_late_coldwar_eq.txt").read_text(encoding="utf-8"),
        )
        eq_defs = set(re.findall(r"(?m)^\t([A-Za-z0-9_]+)\s*=\s*\{", eq_nc))
        self.assertEqual(len(eq_defs), 29)
        for tok in eq_defs:
            self.assertEqual(len(re.findall(rf"\b{re.escape(tok)}\b", se_nc)), 1, tok)

    def test_v280_patches_25_28_34_idempotent_fresh_and_upgrade(self) -> None:
        import dh_base_patch_specs as bps

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            # Patch 28: already v2.5.0-patched _Money_l_*.yml upgrades idempotently with nuclear upkeep + BOM
            en_m = root / "localisation/english/_Money_l_english.yml"
            cn_m = root / "localisation/simp_chinese/_Money_l_simp_chinese.yml"
            en_m.parent.mkdir(parents=True, exist_ok=True)
            cn_m.parent.mkdir(parents=True, exist_ok=True)
            en_m.write_bytes(
                bps.UTF8_BOM
                + (
                    'l_english:\r\n'
                    ' MONEY_TOOLTIP:0 "Military Spending: [?expenses_from_our_army_spending|2+] £money_icon£ '
                    '\\n   Navy & Air Upkeep: [?expenses_from_our_navy_air_spending|2+] £money_icon£ '
                    '\\n   Used Military Factories: 0"\r\n'
                ).encode("utf-8")
            )
            cn_m.write_bytes(
                bps.UTF8_BOM
                + (
                    'l_simp_chinese:\n'
                    ' MONEY_TOOLTIP:0 "军事开支：[?expenses_from_our_army_spending|2+]£money_icon£'
                    '\\n海空军维护开支：[?expenses_from_our_navy_air_spending|2+]£money_icon£'
                    '\\n已用军用工厂：0"\n'
                ).encode("utf-8")
            )
            self.assertEqual(len(bps._verify_v250_money_tooltip_navy_air(root)), 2)
            self.assertEqual(bps._patch_v250_money_tooltip_navy_air(root), 2)
            self.assertEqual(bps._patch_v250_money_tooltip_navy_air(root), 0)
            self.assertEqual(bps._verify_v250_money_tooltip_navy_air(root), [])
            self.assertTrue(en_m.read_bytes().startswith(bps.UTF8_BOM))
            self.assertTrue(cn_m.read_bytes().startswith(bps.UTF8_BOM))
            self.assertIn("expenses_from_our_nuclear_upkeep", en_m.read_bytes().decode("utf-8-sig"))
            self.assertIn("expenses_from_our_nuclear_upkeep", cn_m.read_bytes().decode("utf-8-sig"))

            # Patch 34: synthetic 17-file fixture with BOM gets stripped to NO-BOM + 95 recruit_character lines
            for rel, anchor, _ in bps.V280_BASE_COUNTRY_CHARACTERS:
                cfp = root / rel
                cfp.parent.mkdir(parents=True, exist_ok=True)
                cfp.write_bytes(bps.UTF8_BOM + f"capital = 1\r\n{anchor}\r\n".encode("utf-8"))
            self.assertEqual(bps._patch_v280_base_country_characters(root), 17)
            self.assertEqual(bps._patch_v280_base_country_characters(root), 0)
            self.assertEqual(bps._verify_v280_base_country_characters(root), [])
            for rel, _, cids in bps.V280_BASE_COUNTRY_CHARACTERS:
                raw = (root / rel).read_bytes()
                self.assertFalse(raw.startswith(bps.UTF8_BOM), rel)
                txt = raw.decode("utf-8")
                for cid in cids:
                    self.assertIn(f"recruit_character = {cid}", txt)

    def test_v280_single_tree_and_nuclear_raid_guards(self) -> None:
        import re

        import check_mod as cm
        from pdx_parser import parse_file

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        # Real mod passes both AST guards cleanly
        self.assertEqual(cm.check_v280_single_tree_guard(mod), [])
        self.assertEqual(cm.check_nuclear_raid_defcon_guard(mod), [])

        # Zero active keep_completed = no across MAN/NEA/NAJ/GSU focus files & NAJ external callers
        for rel in (
            "common/national_focus/DHGE_man_focus.txt",
            "common/national_focus/DHGE_nea_focus.txt",
            "common/national_focus/DHGE_naj_focus.txt",
            "common/national_focus/DHGE_gsu_focus.txt",
            "common/national_focus/DHGE_dei_focus.txt",
            "events/DHGE_naj_events.txt",
            "common/on_actions/DHGE_naj_on_actions.txt",
        ):
            nc = re.sub(r"#[^\n]*", "", (mod / rel).read_text(encoding="utf-8-sig"))
            self.assertNotRegex(nc, r"\bkeep_completed\s*=\s*no\b", f"Forbidden keep_completed = no in {rel}")

        for fn in ("DHGE_man_focus.txt", "DHGE_nea_focus.txt", "DHGE_naj_focus.txt", "DHGE_gsu_focus.txt", "DHGE_dei_focus.txt"):
            trees = [n for n in parse_file(mod / "common/national_focus" / fn) if n.key == "focus_tree"]
            self.assertEqual(len(trees), 1, f"{fn} expected 1 focus_tree, got {len(trees)}")

        # Negative fixture assertions for both guards
        with tempfile.TemporaryDirectory() as tmp:
            tmod = Path(tmp) / "mod"
            (tmod / "common/national_focus").mkdir(parents=True)
            (tmod / "common/raids").mkdir(parents=True)
            (tmod / "common/national_focus/DHGE_man_focus.txt").write_text(
                "focus_tree = { id = a focus = { id = x completion_reward = { load_focus_tree = { tree = b keep_completed = no } } } }\n"
                "focus_tree = { id = b }\n",
                encoding="utf-8",
            )
            (tmod / "common/national_focus/DHGE_dei_focus.txt").write_text(
                "focus_tree = { id = d country = { modifier = { add = 50 original_tag = DEI } } }\n",
                encoding="utf-8",
            )
            st_errs = cm.check_v280_single_tree_guard(tmod)
            self.assertEqual(len(st_errs), 3, st_errs)
            self.assertTrue(all("[v280-single-tree-guard]" in e for e in st_errs))

            (tmod / "common/raids/DHGE_v280_nuclear_raids.txt").write_text(
                "types = {\n"
                "\tdhge_bad_nuke = {\n"
                "\t\tai_will_do = { base = 1 }\n"
                "\t\tavailable = { has_global_flag = DHGE_defcon_1_mad_authorized }\n"
                "\t\tlaunchable = { has_variable = global.DHGE_defcon_level }\n"
                "\t}\n"
                "}\n",
                encoding="utf-8",
            )
            nr_errs = cm.check_nuclear_raid_defcon_guard(tmod)
            self.assertEqual(len(nr_errs), 3, nr_errs)
            self.assertTrue(all("[nuclear-raid-defcon-guard]" in e for e in nr_errs))

    def test_v280_wave4_military_systems_and_character_counts(self) -> None:
        import re

        import dh_base_patch_specs as bps
        from pdx_parser import children_of, first_scalar, parse_file

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"
        sa = repo / "release_standalone/ShatteredDawn"

        # 119 distinct DHGE MIOs (6 + 54 + 33 + 12 + 14)
        mio_dir = mod / "common/military_industrial_organization/organizations"
        all_mios: list[str] = []
        for fn, expected in (
            ("DHGE_major_mios.txt", 6),
            ("DHGE_v250_mios_wave1.txt", 54),
            ("DHGE_v260_mios_wave2.txt", 33),
            ("DHGE_v270_mios_wave3.txt", 12),
            ("DHGE_v280_mios_wave4.txt", 14),
        ):
            ids = [n.key for n in parse_file(mio_dir / fn) if n.key and isinstance(n.value, list)]
            self.assertEqual(len(ids), expected, f"{fn}: expected {expected}, got {len(ids)}")
            all_mios.extend(ids)
        self.assertEqual(len(all_mios), 119)
        self.assertEqual(len(set(all_mios)), 119, "Duplicate DHGE MIO ID")

        # 27 Special Projects (9 + 6 + 12)
        sp_dir = mod / "common/special_projects/projects"
        all_sps: list[str] = []
        for fn, expected in (
            ("DHGE_v240_projects.txt", 9),
            ("DHGE_v260_projects.txt", 6),
            ("DHGE_v280_projects.txt", 12),
        ):
            ids = [n.key for n in parse_file(sp_dir / fn) if n.key and isinstance(n.value, list)]
            self.assertEqual(len(ids), expected, f"{fn}: expected {expected}, got {len(ids)}")
            all_sps.extend(ids)
        self.assertEqual(len(set(all_sps)), 27)

        # 22 total raids (1 base nuclear_strike + 5 + 4 + 4 + 5 covert + 3 nuclear triad)
        raid_ids: set[str] = set()
        for base in (sa, mod):
            rdir = base / "common/raids"
            if not rdir.is_dir():
                continue
            for rfp in sorted(rdir.glob("*.txt")):
                for tn in parse_file(rfp):
                    if tn.key == "types" and isinstance(tn.value, list):
                        for rn in children_of(tn):
                            if rn.key and isinstance(rn.value, list):
                                raid_ids.add(rn.key)
        self.assertEqual(len(raid_ids), 34 if sa.is_dir() else 33)
        nuc_ids = [
            rn.key
            for tn in parse_file(mod / "common/raids/DHGE_v280_nuclear_raids.txt")
            if tn.key == "types" and isinstance(tn.value, list)
            for rn in children_of(tn)
            if rn.key and isinstance(rn.value, list)
        ]
        self.assertEqual(len(nuc_ids), 3)

        # 96 HTD presets (1..96, expanded from 84 in v4.7.0-s4) + 3-state era filter
        htd_eff = (mod / "common/scripted_effects/DHGE_v240_htd_effects.txt").read_text(encoding="utf-8")
        htd_nums = sorted(set(int(x) for x in re.findall(r"add_to_array\s*=\s*\{\s*DHGE_htd_list\s*=\s*(\d+)\s*\}", htd_eff)))
        self.assertEqual(htd_nums, list(range(1, 97)))
        self.assertGreaterEqual(len(re.findall(r"\bcreate_equipment_variant\s*=\s*\{", htd_eff)), 96)
        htd_gui = (mod / "common/scripted_guis/DHGE_htd_presets_gui.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_htd_era", htd_gui)
        self.assertIn("DHGE_htd_era_toggle_btn_click", htd_gui)

        # +14 Officer Corps spirits across 8 SA slots (2/2/2/2/2/1/2/1)
        expected_slots = {
            "academy_spirit": 2,
            "army_spirit": 2,
            "division_command_spirit": 2,
            "naval_academy_spirit": 2,
            "navy_spirit": 2,
            "naval_command_spirit": 1,
            "air_force_spirit": 2,
            "air_force_command_spirit": 1,
        }
        found_slots: dict[str, int] = {}
        for n in parse_file(mod / "common/ideas/DHGE_v280_officer_spirits.txt"):
            if n.key == "ideas" and isinstance(n.value, list):
                for sn in children_of(n):
                    if sn.key in expected_slots and isinstance(sn.value, list):
                        found_slots[sn.key] = sum(1 for c in children_of(sn) if c.key and isinstance(c.value, list))
        self.assertEqual(found_slots, expected_slots)
        self.assertEqual(sum(found_slots.values()), 14)

        # +6 Cold War unit leader traits (4 land + 2 navy)
        cw_traits: list[tuple[str, str | None]] = []
        for n in parse_file(mod / "common/unit_leader/DHGE_v280_cw_traits.txt"):
            if n.key == "leader_traits" and isinstance(n.value, list):
                for tn in children_of(n):
                    if tn.key and isinstance(tn.value, list):
                        cw_traits.append((tn.key, first_scalar(children_of(tn), "type")))
        self.assertEqual(len(cw_traits), 6)
        self.assertEqual(sum(1 for _, t in cw_traits if t == "land"), 4)
        self.assertEqual(sum(1 for _, t in cw_traits if t == "navy"), 2)

        # +9 autonomy states (64 total across SA + mod; overlord_trade_cost_factor >= -0.80)
        v280_auto = [
            n
            for n in parse_file(mod / "common/autonomous_states/DHGE_v280_autonomies.txt")
            if n.key == "autonomy_state" and isinstance(n.value, list)
        ]
        self.assertEqual(len(v280_auto), 9)
        for an in v280_auto:
            for mn in children_of(an):
                if mn.key == "modifier" and isinstance(mn.value, list):
                    tc = first_scalar(children_of(mn), "overlord_trade_cost_factor")
                    if tc is not None:
                        self.assertGreaterEqual(float(tc), -0.80)
        if sa.is_dir():
            all_auto_ids: set[str] = set()
            for base in (sa, mod):
                ad = base / "common/autonomous_states"
                if ad.is_dir():
                    for afp in ad.glob("*.txt"):
                        for an in parse_file(afp):
                            if an.key == "autonomy_state" and isinstance(an.value, list):
                                aid = first_scalar(children_of(an), "id")
                                if aid:
                                    all_auto_ids.add(aid)
            self.assertEqual(len(all_auto_ids), 64)

        # 195 flavor & election events (0 MTTH, 195/195 is_triggered_only = yes)
        flav_nodes = [
            n
            for n in parse_file(mod / "events/DHGE_v280_flavor_events.txt")
            if n.key in ("country_event", "news_event") and isinstance(n.value, list)
        ]
        self.assertEqual(len(flav_nodes), 195)
        for fn in flav_nodes:
            ch = children_of(fn)
            self.assertEqual(first_scalar(ch, "is_triggered_only"), "yes")
            self.assertFalse(any(c.key == "mean_time_to_happen" for c in ch))

        # 8 DHGE map modes (+DHGE_coldwar_bloc_nuclear in v2.9.0), all update_daily = no
        mm_nodes = [
            (ch.key, first_scalar(children_of(ch), "update_daily"))
            for n in parse_file(mod / "common/map_modes/DHGE_map_modes.txt")
            if n.key == "scripted_map_modes" and isinstance(n.value, list)
            for ch in children_of(n)
            if ch.key and isinstance(ch.value, list)
        ]
        self.assertEqual(len(mm_nodes), 8)
        self.assertIn("DHGE_crisis_flashpoint", [k for k, _ in mm_nodes])
        for mid, ud in mm_nodes:
            self.assertEqual(ud, "no", mid)

        # 293 unique endonym VPs (217 v2.6.0 + 76 v2.8.0, 0 overlap)
        e260 = set(
            int(x)
            for x in re.findall(
                r"\bset_province_name\s*=\s*\{\s*id\s*=\s*(\d+)",
                (mod / "common/scripted_effects/DHGE_v260_endonyms_effects.txt").read_text(encoding="utf-8"),
            )
        )
        e280 = set(
            int(x)
            for x in re.findall(
                r"\bset_province_name\s*=\s*\{\s*id\s*=\s*(\d+)",
                (mod / "common/scripted_effects/DHGE_v280_endonyms_v2_effects.txt").read_text(encoding="utf-8"),
            )
        )
        self.assertEqual(len(e260), 217)
        self.assertEqual(len(e280), 76)
        self.assertEqual(e260 & e280, set(), "Overlap between v2.6.0 and v2.8.0 endonym VPs")
        self.assertEqual(len(e260 | e280), 293)

        # 127 characters (32 in mod/history/countries/ + 95 in Patch 34, 0 overlap, 0 mod shadow)
        ch_defs = set(
            re.findall(
                r"(?m)^\t(DHGE_v280_[A-Za-z0-9_]+)\s*=\s*\{",
                (mod / "common/characters/DHGE_v280_minor_chars.txt").read_text(encoding="utf-8"),
            )
        )
        self.assertEqual(len(ch_defs), 127)
        mod_rec: set[str] = set()
        for hfp in sorted((mod / "history/countries").glob("*.txt")):
            mod_rec.update(
                re.findall(
                    r"(?m)^\s*recruit_character\s*=\s*(DHGE_v280_[A-Za-z0-9_]+)\b",
                    hfp.read_text(encoding="utf-8", errors="replace"),
                )
            )
        p34_chars = [cid for _, _, cids in bps.V280_BASE_COUNTRY_CHARACTERS for cid in cids]
        self.assertEqual(len(bps.V280_BASE_COUNTRY_CHARACTERS), 17)
        self.assertEqual(len(mod_rec), 32)
        self.assertEqual(len(p34_chars), 95)
        self.assertEqual(len(set(p34_chars)), 95)
        self.assertEqual(mod_rec & set(p34_chars), set())
        self.assertEqual(ch_defs, mod_rec | set(p34_chars))
        for rel, _, _ in bps.V280_BASE_COUNTRY_CHARACTERS:
            self.assertFalse((mod / rel).exists(), f"Patch 34 target must not be shadowed in mod/: {rel}")

    def test_v280_loc_no_invalid_brackets_and_bom(self) -> None:
        import re

        repo = Path(__file__).resolve().parent.parent
        defined_sloc: set[str] = set()
        for sfp in (repo / "mod/common/scripted_localisation").glob("*.txt"):
            st = re.sub(r"#[^\n]*", "", sfp.read_text(encoding="utf-8-sig", errors="replace"))
            defined_sloc.update(re.findall(r"\bname\s*=\s*([A-Za-z0-9_]+)", st))

        valid_var_re = re.compile(
            r"^\[\?(?:(?:Root|ROOT|This|THIS|From|FROM|Prev|PREV|Controller|CONTROLLER|Owner|OWNER|Capital|CAPITAL|global)\.)*[A-Za-z0-9_]+(?:\.(?:Get[A-Za-z]+))?(?:\|[%+\-=*0-9A-Za-z]+)?\]$"
        )
        valid_scope_re = re.compile(
            r"^\[(?:(?:Root|ROOT|This|THIS|From|FROM|Prev|PREV|Controller|CONTROLLER|Owner|OWNER|Capital|CAPITAL|[A-Z0-9]{3})\.)*([A-Za-z0-9_]+)\]$"
        )
        builtin_methods = {"leader_name_two", "leader_title_two"}

        en_files = sorted((repo / "mod/localisation/english").glob("DHGE_v280_*_l_english.yml"))
        cn_files = sorted((repo / "mod/localisation/simp_chinese").glob("DHGE_v280_*_l_simp_chinese.yml"))
        self.assertEqual(len(en_files), 5, f"Expected 5 EN v2.8.0 ymls, got {[p.name for p in en_files]}")
        self.assertEqual(len(cn_files), 5, f"Expected 5 CN v2.8.0 ymls, got {[p.name for p in cn_files]}")

        bad: list[str] = []
        keys_by_stem: dict[str, set[str]] = {}
        for yfp in en_files + cn_files:
            raw = yfp.read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), f"Missing UTF-8 BOM in {yfp.name}")
            txt = raw[3:].decode("utf-8")
            keys: set[str] = set()
            for lineno, line in enumerate(txt.splitlines(), 1):
                m = re.match(r'^\s*([A-Za-z0-9_.\-]+):\d*\s*"(.*)"\s*(?:#.*)?$', line)
                if not m:
                    continue
                keys.add(m.group(1))
                val = m.group(2)
                if val.count("[") != val.count("]"):
                    bad.append(f"{yfp.name}:{lineno}: unbalanced brackets")
                    continue
                for tok in re.findall(r"\[[^\]]*\]", val):
                    if valid_var_re.match(tok):
                        continue
                    sm = valid_scope_re.match(tok)
                    if sm:
                        fn = sm.group(1)
                        if fn.startswith("Get") or fn in builtin_methods or fn in defined_sloc:
                            continue
                    bad.append(f"{yfp.name}:{lineno}: {tok}")
            keys_by_stem[yfp.name] = keys
        self.assertEqual(bad, [], f"Invalid [...] brackets in v2.8.0 loc: {bad[:20]}")

        for efp in en_files:
            cfp_name = efp.name.replace("_l_english.yml", "_l_simp_chinese.yml")
            self.assertIn(cfp_name, keys_by_stem)
            self.assertEqual(keys_by_stem[efp.name], keys_by_stem[cfp_name], f"EN/CN key mismatch: {efp.name}")

    def test_v280_strict_registrations_and_version_parity(self) -> None:
        import build_standalone_release as bsr
        import check_mod as cm

        repo = Path(__file__).resolve().parent.parent
        self.assertEqual(len(cm.V21_OVERHAUL_TREES), 129)
        self.assertEqual(len(cm.V22_ZERO_SHORT_TREES), 129)
        self.assertIn("DHGE_china_collab_focus.txt", cm.V22_ZERO_SHORT_TREES)
        for fn in self.V280_CHINA_FOCUS_FILES + self.V280_SEA_FOCUS_FILES:
            self.assertIn(fn, cm.V21_OVERHAUL_TREES)
            self.assertIn(fn, cm.V22_ZERO_SHORT_TREES)
        for fn in ("DHGE_v280_china_dynmod.txt", "DHGE_v280_sea_dynmod.txt", "DHGE_v280_scars_dynmod.txt"):
            self.assertIn(fn, cm.STATE_DYNMOD_STRICT_FILES)
        self.assertIn("DHGE_v280_", cm.SGUI_V220_STRICT_PREFIXES)
        self.assertIn("common/units/equipment/zzz_dhge_v280_late_coldwar_eq.txt", cm.ALLOWED_COLLISION_PATHS)

        self.assertEqual(bsr.VERSION, "4.9.1")
        self.assertIn('version="4.9.1"', (repo / "mod/descriptor.mod").read_text(encoding="utf-8"))
        reg = json.loads((repo / "tools/tag_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(reg["mod_version"], "v4.9.1")
        self.assertIn("## Current Release Status (`v4.9.1`)", (repo / "docs/HISTORICAL_PHOTO_CREDITS.txt").read_text(encoding="utf-8"))
        for rel in self.ACTIVE_VERSION_YMLS:
            raw = (repo / rel).read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), f"Missing UTF-8 BOM in {rel}")
            txt = raw[3:].decode("utf-8")
            self.assertIn("v4.9.1", txt, f"Missing v4.9.1 in {rel}")
            self.assertNotIn("v2.8.0", txt, f"Stale v2.8.0 in {rel}")
            self.assertNotIn("v2.7.0", txt, f"Stale v2.7.0 in {rel}")
        self.assertIn(
            "792 Techs",
            (repo / "mod/localisation/english/DHGE_cosmetic_l_english.yml").read_bytes()[3:].decode("utf-8"),
        )
        self.assertIn(
            "792 科技",
            (repo / "mod/localisation/simp_chinese/DHGE_cosmetic_l_simp_chinese.yml").read_bytes()[3:].decode("utf-8"),
        )


class TestV290IntegrationGates(unittest.TestCase):
    """v2.9.0 integration gates: frozen GER_focus SHA-256, 12 major inlays, hist/ger_alt/trackc, retired bridge & MAD forward, 5 CW engines, 19 faction templates, 8 map modes, 60 super events, loc BOM/brackets, strict gates & version parity."""

    GER_FOCUS_FROZEN_SHA256 = "8992827f8b48219207c1b9c5048ee4e100aa2fbe6be055d87741618d8b14a8f1"

    V290_NEW_OVERHAUL_TREES = (
        "DHGE_hist_focus.txt",
        "DHGE_obg_focus.txt",
        "DHGE_universal_sovereign_focus.txt",
        "DHGE_shared_minor_mil_ind.txt",
        "DHGE_shared_formable_epilogue.txt",
        "DHGE_fin_focus.txt",
        "DHGE_act2_jap_sphere_focus.txt",
        "DHGE_act2_wjw_focus.txt",
        "DHGE_act2_gnd_focus.txt",
        "DHGE_act2_med_focus.txt",
        "DHGE_act2_tofa_focus.txt",
        "DHGE_act2_africa_rks_focus.txt",
        "DHGE_act2_rus_west_focus.txt",
        "DHGE_act2_rus_wsib_focus.txt",
        "DHGE_act2_rus_csib_focus.txt",
        "DHGE_act2_rus_fareast_focus.txt",
        "DHGE_act2_rus_superregional_focus.txt",
        "DHGE_act2_central_asia_focus.txt",
        "DHGE_act2_trackc_alt_focus.txt",
    )

    ACTIVE_VERSION_YMLS = (
        "mod/localisation/english/DHGE_cosmetic_l_english.yml",
        "mod/localisation/simp_chinese/DHGE_cosmetic_l_simp_chinese.yml",
        "mod/localisation/english/DHGE_redux_ui_l_english.yml",
        "mod/localisation/simp_chinese/DHGE_redux_ui_l_simp_chinese.yml",
        "mod/localisation/english/DHGE_startup_l_english.yml",
        "mod/localisation/simp_chinese/DHGE_startup_l_simp_chinese.yml",
        "mod/localisation/english/replace/zzz_DHGE_frontend_replace_l_english.yml",
        "mod/localisation/simp_chinese/replace/zzz_DHGE_frontend_replace_l_simp_chinese.yml",
    )

    def test_v290_ger_focus_sha256_and_12_major_inlays(self) -> None:
        import hashlib
        import re

        from pdx_parser import children_of, first_scalar, parse_file

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        import check_mod as cm
        or_data = json.loads((repo / "baseline/override_receipts.json").read_text(encoding="utf-8"))
        self.assertEqual(or_data["overrides"]["common/national_focus/GER_focus.txt"]["pre_unfreeze_frozen_sha256"], self.GER_FOCUS_FROZEN_SHA256)
        self.assertEqual(cm.check_override_focus_id_xref_guard(mod), [])

        ef_nodes = [
            n
            for n in parse_file(mod / "common/focus_inlay_windows/DHGE_eng_fra_inlay.txt")
            if n.key and isinstance(n.value, list)
        ]
        maj_nodes = [
            n
            for n in parse_file(mod / "common/focus_inlay_windows/DHGE_majors_inlay.txt")
            if n.key and isinstance(n.value, list)
        ]
        self.assertEqual(len(ef_nodes), 2)
        self.assertEqual(len(maj_nodes), 10)
        all_inlays = {n.key for n in ef_nodes + maj_nodes}
        self.assertEqual(len(all_inlays), 12)
        for node in ef_nodes + maj_nodes:
            self.assertEqual(first_scalar(children_of(node), "internal"), "yes", f"{node.key} must set internal = yes")

        for gfn in ("DHGE_eng_fra_inlay.gui", "DHGE_majors_inlay.gui"):
            nc = re.sub(r"#[^\n]*", "", (mod / "interface" / gfn).read_text(encoding="utf-8-sig"))
            self.assertNotIn("click_to_front", nc, f"Forbidden click_to_front in {gfn}")
            self.assertNotRegex(nc, r'\bESCAPE\b', f"Forbidden ESCAPE shortcut in {gfn}")

    def test_v290_hist_ger_alt_trackc_retired_bridge_and_mad_forward(self) -> None:
        import re

        from pdx_parser import children_of, first_scalar, parse_file

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        # DHGE_hist_focus.txt: 100f, 0 <= 14d, >= 35 DHGE_bop_GER hooks
        def _has_token(nodes: list, tok: str) -> bool:
            for ch in nodes:
                if ch.key == tok or (not isinstance(ch.value, list) and str(ch.value).strip() == tok):
                    return True
                if isinstance(ch.value, list) and _has_token(ch.value, tok):
                    return True
            return False

        hist_focuses = [
            n
            for n in parse_file(mod / "common/national_focus/DHGE_hist_focus.txt")
            if n.key in ("focus", "shared_focus") and isinstance(n.value, list)
        ]
        self.assertEqual(len(hist_focuses), 100)
        short_hist = [
            first_scalar(children_of(f), "id")
            for f in hist_focuses
            if float(first_scalar(children_of(f), "cost") or 0) <= 14.0
        ]
        self.assertEqual(short_hist, [], f"Short <=14d focuses in DHGE_hist_focus.txt: {short_hist}")
        bop_focuses = sum(1 for f in hist_focuses if _has_token(children_of(f), "DHGE_bop_GER"))
        self.assertGreaterEqual(bop_focuses, 35, f"Expected >=35 DHGE_bop_GER focuses, got {bop_focuses}")

        # DHGE_v290_ger_alt_events.txt: 180 triggered-only events, 0 MTTH
        ger_alt_evs = [
            n
            for n in parse_file(mod / "events/DHGE_v290_ger_alt_events.txt")
            if n.key in ("country_event", "news_event") and isinstance(n.value, list)
        ]
        self.assertEqual(len(ger_alt_evs), 180)
        for ev in ger_alt_evs:
            ch = children_of(ev)
            self.assertEqual(first_scalar(ch, "is_triggered_only"), "yes")
            self.assertFalse(any(c.key == "mean_time_to_happen" for c in ch))

        # DHGE_act2_trackc_alt_focus.txt: 7 trees, 188 focuses, 0 <= 14d, 0 keep_completed = no
        tc_path = mod / "common/national_focus/DHGE_act2_trackc_alt_focus.txt"
        tc_trees = [n for n in parse_file(tc_path) if n.key == "focus_tree" and isinstance(n.value, list)]
        self.assertEqual(len(tc_trees), 7)
        tc_focuses = [c for t in tc_trees for c in children_of(t) if c.key == "focus" and isinstance(c.value, list)]
        self.assertEqual(len(tc_focuses), 188)
        self.assertEqual(
            [first_scalar(children_of(f), "id") for f in tc_focuses if float(first_scalar(children_of(f), "cost") or 0) <= 14.0],
            [],
        )
        tc_nc = re.sub(r"#[^\n]*", "", tc_path.read_text(encoding="utf-8-sig"))
        self.assertNotRegex(tc_nc, r"\bkeep_completed\s*=\s*no\b")

        # 0 dangling active DHGE_GER_final_struggle focus ID refs anywhere in mod/
        dangling: list[str] = []
        for fp in sorted(mod.rglob("*")):
            if not fp.is_file() or fp.suffix.lower() not in (".txt", ".yml", ".gui", ".gfx"):
                continue
            nc = re.sub(r"#[^\n]*", "", fp.read_text(encoding="utf-8-sig", errors="replace"))
            if re.search(r"\bDHGE_GER_final_struggle\b", nc):
                dangling.append(fp.relative_to(mod).as_posix())
        self.assertEqual(dangling, [], f"Dangling DHGE_GER_final_struggle focus ID refs: {dangling}")

        fin_ef = (mod / "common/scripted_effects/DHGE_fin_effects.txt").read_text(encoding="utf-8-sig")
        self.assertIn("load_focus_tree = { tree = DHGE_GER_act2a_hegemony keep_completed = yes }", fin_ef)

        # Legacy DHGE_act2_launch_mad_salvo_effect forwards DETERRENCE_MAD cleanly to dynamic capital_scope MAD
        setup_nodes = parse_file(mod / "common/scripted_effects/DHGE_act2_setup_effects.txt")
        mad_node = next((n for n in setup_nodes if n.key == "DHGE_act2_launch_mad_salvo_effect" and isinstance(n.value, list)), None)
        self.assertIsNotNone(mad_node)
        mad_children = children_of(mad_node)
        self.assertTrue(_has_token(mad_children, "DHGE_v290_launch_dynamic_mad_effect"))
        self.assertTrue(_has_token(mad_children, "DHGE_v290_set_defcon_level_effect"))
        self.assertFalse(_has_token(mad_children, "launch_nuke"))

    def test_v290_cold_war_5_engines_guis_factions_rules_and_singleton_guard(self) -> None:
        import re
        import tempfile

        import check_mod as cm
        from pdx_parser import children_of, first_scalar, parse_file

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        # Scripted GUIs: dirty = & ai_enabled = { always = no }
        for sfn in ("DHGE_proxy_theater_gui.txt", "DHGE_act2_coldwar_gui.txt"):
            sg_blocks = [
                ch
                for n in parse_file(mod / "common/scripted_guis" / sfn)
                if n.key == "scripted_gui" and isinstance(n.value, list)
                for ch in children_of(n)
                if ch.key and isinstance(ch.value, list)
            ]
            self.assertGreaterEqual(len(sg_blocks), 1, f"No scripted_gui windows in {sfn}")
            for wb in sg_blocks:
                wch = children_of(wb)
                dirty_val = first_scalar(wch, "dirty")
                self.assertTrue(dirty_val, f"Missing dirty = on {sfn}:{wb.key}")
                ai_node = next((c for c in wch if c.key == "ai_enabled" and isinstance(c.value, list)), None)
                self.assertIsNotNone(ai_node, f"Missing ai_enabled on {sfn}:{wb.key}")
                self.assertEqual(first_scalar(children_of(ai_node), "always"), "no", f"{sfn}:{wb.key} must set ai_enabled = {{ always = no }}")

        # 0 ESCAPE & 0 click_to_front in both .gui files
        for gfn in ("DHGE_proxy_theater.gui", "DHGE_act2_coldwar_gui.gui"):
            nc = re.sub(r"#[^\n]*", "", (mod / "interface" / gfn).read_text(encoding="utf-8-sig"))
            self.assertNotRegex(nc, r"\bESCAPE\b", f"Forbidden ESCAPE in {gfn}")
            self.assertNotIn("click_to_front", nc, f"Forbidden click_to_front in {gfn}")

        # Volunteer recall wired on peace, DEFCON synced, global.SD_superpowers present
        cw_oa = re.sub(r"#[^\n]*", "", (mod / "common/on_actions/DHGE_v290_cw_engines_on_actions.txt").read_text(encoding="utf-8-sig"))
        self.assertIn("on_peace", cw_oa)
        self.assertIn("on_peaceconference_ended", cw_oa)
        self.assertIn("DHGE_v290_recall_volunteers_from_scope_effect", cw_oa)
        cw_ef = re.sub(r"#[^\n]*", "", (mod / "common/scripted_effects/DHGE_v290_cw_engines_effects.txt").read_text(encoding="utf-8-sig"))
        self.assertIn("recall_volunteers_from", cw_ef)
        self.assertIn("global.DHGE_defcon_level", cw_ef)
        self.assertIn("global.DHGE_act2_alert_level", cw_ef)
        self.assertIn("set_global_flag = DHGE_defcon_1_mad_authorized", cw_ef)
        self.assertIn("clr_global_flag = DHGE_defcon_1_mad_authorized", cw_ef)
        self.assertIn("global.SD_superpowers", cw_ef)

        # 19 faction templates (+4: seato, cento, arab_league, oas)
        tpl_ids = {
            n.key
            for n in parse_file(mod / "common/factions/templates/DHGE_factions.txt")
            if n.key and isinstance(n.value, list)
        }
        self.assertEqual(len(tpl_ids), 19)
        for tid in (
            "faction_template_dhge_seato",
            "faction_template_dhge_cento",
            "faction_template_dhge_arab_league",
            "faction_template_dhge_oas",
        ):
            self.assertIn(tid, tpl_ids)

        # Game rules: DHGE_rule_decol_mode & DHGE_rule_ww3_mode
        rule_keys = {
            n.key
            for n in parse_file(mod / "common/game_rules/DHGE_v290_decol_rule.txt")
            if n.key and isinstance(n.value, list)
        }
        self.assertIn("DHGE_rule_decol_mode", rule_keys)
        self.assertIn("DHGE_rule_ww3_mode", rule_keys)

        # 0 on_daily / on_monthly_GER / on_weekly_GER in DHGE_v290_*.txt on_actions
        v290_oas = sorted((mod / "common/on_actions").glob("DHGE_v290_*.txt"))
        self.assertGreaterEqual(len(v290_oas), 3)
        for fp in v290_oas:
            nc = re.sub(r"#[^\n]*", "", fp.read_text(encoding="utf-8-sig"))
            self.assertNotRegex(nc, r"\bon_daily\b", f"Forbidden on_daily in {fp.name}")
            self.assertNotRegex(nc, r"\bon_monthly_GER\b", f"Forbidden on_monthly_GER in {fp.name}")
            self.assertNotRegex(nc, r"\bon_weekly_GER\b", f"Forbidden on_weekly_GER in {fp.name}")
        self.assertEqual(cm.check_act2_no_ger_singleton(mod), [])

        with tempfile.TemporaryDirectory() as td:
            tmod = Path(td)
            toa = tmod / "common/on_actions"
            toa.mkdir(parents=True)
            (toa / "DHGE_v290_bad_test.txt").write_text(
                "on_actions = { on_monthly_GER = { effect = { } } on_weekly_GER = { effect = { } } }\n",
                encoding="utf-8",
            )
            errs = cm.check_act2_no_ger_singleton(tmod)
            self.assertEqual(len(errs), 2)

    def test_v290_map_modes_8_and_super_events_60(self) -> None:
        import re

        from pdx_parser import children_of, first_scalar, parse_file

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"
        sa = repo / "release_standalone/ShatteredDawn"

        # 8 DHGE map modes, all update_daily = no
        mm_nodes = [
            (ch.key, first_scalar(children_of(ch), "update_daily"))
            for n in parse_file(mod / "common/map_modes/DHGE_map_modes.txt")
            if n.key == "scripted_map_modes" and isinstance(n.value, list)
            for ch in children_of(n)
            if ch.key and isinstance(ch.value, list)
        ]
        self.assertEqual(len(mm_nodes), 8)
        self.assertIn("DHGE_coldwar_bloc_nuclear", [k for k, _ in mm_nodes])
        for mid, ud in mm_nodes:
            self.assertEqual(ud, "no", f"Map mode {mid} must set update_daily = no")

        # 60/60 Super Events: GFX_DHGE_se_41..60 textures exist on disk, 20 distinct, exclude DHGE_se_18_med_storm.png
        sprites: dict[str, str] = {}
        for n in parse_file(mod / "interface/DHGE_v290_superevents.gfx"):
            if n.key == "spriteTypes" and isinstance(n.value, list):
                for sp in children_of(n):
                    if sp.key == "spriteType" and isinstance(sp.value, list):
                        sname = (first_scalar(children_of(sp), "name") or "").strip('"')
                        tfile = (first_scalar(children_of(sp), "textureFile") or "").strip('"')
                        if sname:
                            sprites[sname] = tfile

        se_texs: list[str] = []
        for idx in range(41, 61):
            key = f"GFX_DHGE_se_{idx}"
            self.assertIn(key, sprites, f"Missing sprite alias {key}")
            rel = sprites[key].replace("\\", "/")
            self.assertNotIn("DHGE_se_18_med_storm.png", rel)
            exists_on_disk = (mod / rel).is_file() or (sa.is_dir() and (sa / rel).is_file())
            self.assertTrue(exists_on_disk, f"Texture missing on disk for {key}: {rel}")
            se_texs.append(rel)
        self.assertEqual(len(set(se_texs)), 20, "GFX_DHGE_se_41..60 must alias 20 distinct PNG textures")

        # DHGE_se_41_fired..DHGE_se_60_fired wired across on_actions, effects, and Almanac
        se_oa = (mod / "common/on_actions/DHGE_v290_superevents_on_actions.txt").read_text(encoding="utf-8-sig")
        se_ef = (mod / "common/scripted_effects/DHGE_v290_superevents_effects.txt").read_text(encoding="utf-8-sig")
        alm_ef = (mod / "common/scripted_effects/DHGE_v260_almanac_effects.txt").read_text(encoding="utf-8-sig")
        ui_loc = (mod / "common/scripted_localisation/DHGE_redux_ui_loc.txt").read_text(encoding="utf-8-sig")
        for idx in range(41, 61):
            flag = f"DHGE_se_{idx}_fired"
            self.assertIn(flag, se_oa, f"Missing {flag} in DHGE_v290_superevents_on_actions.txt")
            self.assertIn(flag, se_ef, f"Missing {flag} in DHGE_v290_superevents_effects.txt")
            self.assertIn(flag, alm_ef, f"Missing {flag} in DHGE_v260_almanac_effects.txt")
            self.assertIn(f"GFX_DHGE_se_{idx}", ui_loc, f"Missing GFX_DHGE_se_{idx} in DHGE_redux_ui_loc.txt")

        # Gallery delegates Prev/Next to DHGE_v300_se_gallery_{prev,next}_effect (wrapping at 120 in v4.9.1)
        redux_gui = re.sub(r"#[^\n]*", "", (mod / "common/scripted_guis/DHGE_redux_gui.txt").read_text(encoding="utf-8-sig"))
        self.assertIn("DHGE_v300_se_gallery_prev_effect = yes", redux_gui)
        self.assertIn("DHGE_v300_se_gallery_next_effect = yes", redux_gui)
        se300_fx = re.sub(r"#[^\n]*", "", (mod / "common/scripted_effects/DHGE_v300_superevents_effects.txt").read_text(encoding="utf-8-sig"))
        self.assertRegex(se300_fx, r"set_variable\s*=\s*\{\s*DHGE_se_gallery_idx\s*=\s*120\s*\}")
        self.assertRegex(se300_fx, r"check_variable\s*=\s*\{\s*DHGE_se_gallery_idx\s*>\s*120\s*\}")

    def test_v290_loc_bom_parity_and_no_invalid_brackets(self) -> None:
        import re

        repo = Path(__file__).resolve().parent.parent
        defined_sloc: set[str] = set()
        for sfp in (repo / "mod/common/scripted_localisation").glob("*.txt"):
            st = re.sub(r"#[^\n]*", "", sfp.read_text(encoding="utf-8-sig", errors="replace"))
            defined_sloc.update(re.findall(r"\bname\s*=\s*([A-Za-z0-9_]+)", st))

        valid_var_re = re.compile(
            r"^\[\?(?:(?:Root|ROOT|This|THIS|From|FROM|Prev|PREV|Controller|CONTROLLER|Owner|OWNER|Capital|CAPITAL|global)\.)*[A-Za-z0-9_]+(?:\^[A-Za-z0-9_]+)?(?:\.(?:Get[A-Za-z]+))?(?:\|[%+\-=*0-9A-Za-z]+)?\]$"
        )
        valid_scope_re = re.compile(
            r"^\[(?:(?:Root|ROOT|This|THIS|From|FROM|Prev|PREV|Controller|CONTROLLER|Owner|OWNER|Capital|CAPITAL|[A-Z0-9]{3})\.)*([A-Za-z0-9_]+)\]$"
        )
        builtin_methods = {"leader_name_two", "leader_title_two"}

        en_files = sorted((repo / "mod/localisation/english").glob("DHGE_v290_*_l_english.yml"))
        cn_files = sorted((repo / "mod/localisation/simp_chinese").glob("DHGE_v290_*_l_simp_chinese.yml"))
        self.assertEqual(len(en_files), 5, f"Expected 5 EN v2.9.0 ymls, got {[p.name for p in en_files]}")
        self.assertEqual(len(cn_files), 5, f"Expected 5 CN v2.9.0 ymls, got {[p.name for p in cn_files]}")

        bad: list[str] = []
        keys_by_stem: dict[str, set[str]] = {}
        for yfp in en_files + cn_files:
            raw = yfp.read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), f"Missing UTF-8 BOM in {yfp.name}")
            txt = raw[3:].decode("utf-8")
            keys: set[str] = set()
            for lineno, line in enumerate(txt.splitlines(), 1):
                m = re.match(r'^\s*([A-Za-z0-9_.\-]+):\d*\s*"(.*)"\s*(?:#.*)?$', line)
                if not m:
                    continue
                keys.add(m.group(1))
                val = m.group(2)
                if val.count("[") != val.count("]"):
                    bad.append(f"{yfp.name}:{lineno}: unbalanced brackets")
                    continue
                for tok in re.findall(r"\[[^\]]*\]", val):
                    if valid_var_re.match(tok):
                        continue
                    sm = valid_scope_re.match(tok)
                    if sm:
                        fn = sm.group(1)
                        if fn.startswith("Get") or fn in builtin_methods or fn in defined_sloc:
                            continue
                    bad.append(f"{yfp.name}:{lineno}: {tok}")
            keys_by_stem[yfp.name] = keys
        self.assertEqual(bad, [], f"Invalid [...] brackets in v2.9.0 loc: {bad[:20]}")

        for efp in en_files:
            cfp_name = efp.name.replace("_l_english.yml", "_l_simp_chinese.yml")
            self.assertIn(cfp_name, keys_by_stem)
            self.assertEqual(keys_by_stem[efp.name], keys_by_stem[cfp_name], f"EN/CN key mismatch: {efp.name}")

    def test_v290_strict_registrations_focus_total_and_version_parity(self) -> None:
        import build_standalone_release as bsr
        import check_mod as cm
        from pdx_parser import children_of, parse_file

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        self.assertEqual(len(cm.V21_OVERHAUL_TREES), 129)
        self.assertEqual(len(cm.V22_ZERO_SHORT_TREES), 129)
        for fn in self.V290_NEW_OVERHAUL_TREES:
            self.assertIn(fn, cm.V21_OVERHAUL_TREES)
            self.assertIn(fn, cm.V22_ZERO_SHORT_TREES)
        for fn in ("DHGE_v290_maj_dynmod.txt", "DHGE_v290_axis_ger_dynmod.txt", "DHGE_v290_axis_rus_dynmod.txt"):
            self.assertIn(fn, cm.STATE_DYNMOD_STRICT_FILES)
        for fn in ("DHGE_proxy_theater_gui.txt", "DHGE_act2_coldwar_gui.txt"):
            self.assertIn(fn, cm.SGUI_V220_STRICT_FILES)
        self.assertIn("DHGE_v290_", cm.SGUI_V220_STRICT_PREFIXES)
        self.assertNotIn("DHGE_GER_final_struggle", (repo / "tools/check_mod.py").read_text(encoding="utf-8"))

        # Exact total non-GER mod focuses == 12,801 (11,508 v2.9.0 + 1,293 v3.0.0)
        def _count_focuses(nodes: list) -> int:
            tot = 0
            for n in nodes:
                if n.key in ("focus", "shared_focus") and isinstance(n.value, list):
                    tot += 1
                elif n.key == "focus_tree" and isinstance(n.value, list):
                    tot += _count_focuses(children_of(n))
            return tot

        non_ger_focuses = sum(
            _count_focuses(parse_file(fp))
            for fp in sorted((mod / "common/national_focus").glob("*.txt"))
            if fp.name not in ("GER_focus.txt", "united_nations_shared.txt")
        )
        self.assertEqual(non_ger_focuses, 13707)

        # Version parity 2.9.0
        self.assertEqual(bsr.VERSION, "4.9.1")
        self.assertIn('version="4.9.1"', (mod / "descriptor.mod").read_text(encoding="utf-8"))
        reg = json.loads((repo / "tools/tag_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(reg["mod_version"], "v4.9.1")
        credits_txt = (repo / "docs/HISTORICAL_PHOTO_CREDITS.txt").read_text(encoding="utf-8")
        self.assertIn("## Current Release Status (`v4.9.1`)", credits_txt)
        for idx in range(41, 61):
            self.assertIn(f"GFX_DHGE_se_{idx}", credits_txt)
        for rel in self.ACTIVE_VERSION_YMLS:
            raw = (repo / rel).read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), f"Missing UTF-8 BOM in {rel}")
            txt = raw[3:].decode("utf-8")
            self.assertIn("v4.9.1", txt, f"Missing v4.9.1 in {rel}")
            self.assertNotIn("v2.8.0", txt, f"Stale v2.8.0 in {rel}")


class TestV300GoldIntegrationGates(unittest.TestCase):
    """v3.0.0 GOLD integration gates: 432 TAGs, 72 RGBA TGAs, 112 chars + Patch 35, +1,293f Yalta/decol/CSA,
    Day-2 jumpstart load_focus_tree, 110 triggered-only events, 60+20 achievements, 80/80 SE + 6-tab filter,
    10 UTF-8 BOM loc files, strict check_mod registrations, and 3.0.0 version parity."""

    V300_NEW_TAGS = (
        "ADU", "BIA", "BOZ", "CSA", "DPR", "EGR", "EPI", "FOZ",
        "GAL", "GLK", "HKG", "HOK", "KAT", "MCU", "NEN", "PAT",
        "PAU", "PNJ", "PSA", "RGS", "UOZ", "VNS", "WGR", "YUC",
    )
    V300_YALTA_PILLAR_FILES = {
        "DHGE_act2_yalta_usa_focus.txt": 90,
        "DHGE_act2_yalta_sov_focus.txt": 90,
        "DHGE_act2_yalta_eng_focus.txt": 68,
        "DHGE_act2_yalta_fra_focus.txt": 68,
        "DHGE_act2_yalta_prc_focus.txt": 72,
        "DHGE_act2_yalta_chi_focus.txt": 68,
    }
    V300_YALTA_FRONT_FILES = {
        "DHGE_act2_yalta_wgr_focus.txt": 56,
        "DHGE_act2_yalta_egr_focus.txt": 52,
        "DHGE_act2_yalta_jap_focus.txt": 60,
        "DHGE_act2_yalta_ita_focus.txt": 52,
        "DHGE_act2_yalta_pol_focus.txt": 52,
        "DHGE_act2_yalta_kor_focus.txt": 48,
        "DHGE_act2_yalta_dpr_focus.txt": 48,
        "DHGE_act2_yalta_raj_focus.txt": 52,
        "DHGE_act2_yalta_pak_focus.txt": 44,
        "DHGE_act2_yalta_isr_focus.txt": 44,
        "DHGE_act2_yalta_egy_focus.txt": 44,
    }
    V300_MINOR_DECOL_FILES = {
        "DHGE_shared_decol_nam.txt": 26,
        "DHGE_v300_coldwar_minors_epilogues.txt": 219,
        "DHGE_csa_focus.txt": 40,
    }
    V300_EXISTING_TRACK_A_TREES = (
        ("USA", "DHGE_act2_yalta_usa_tree"),
        ("SOV", "DHGE_act2_yalta_sov_tree"),
        ("ENG", "DHGE_act2_yalta_eng_tree"),
        ("FRA", "DHGE_act2_yalta_fra_tree"),
        ("PRC", "DHGE_act2_yalta_prc_tree"),
        ("CHI", "DHGE_act2_yalta_chi_tree"),
        ("JAP", "DHGE_act2_yalta_jap_tree"),
        ("ITA", "DHGE_act2_yalta_ita_tree"),
        ("POL", "DHGE_act2_yalta_pol_tree"),
        ("KOR", "DHGE_act2_yalta_kor_tree"),
        ("RAJ", "DHGE_act2_yalta_raj_tree"),
        ("PAK", "DHGE_act2_yalta_pak_tree"),
        ("ISR", "DHGE_act2_yalta_isr_tree"),
        ("EGY", "DHGE_act2_yalta_egy_tree"),
    )
    ACTIVE_VERSION_YMLS = (
        "mod/localisation/english/DHGE_cosmetic_l_english.yml",
        "mod/localisation/simp_chinese/DHGE_cosmetic_l_simp_chinese.yml",
        "mod/localisation/english/DHGE_redux_ui_l_english.yml",
        "mod/localisation/simp_chinese/DHGE_redux_ui_l_simp_chinese.yml",
        "mod/localisation/english/DHGE_startup_l_english.yml",
        "mod/localisation/simp_chinese/DHGE_startup_l_simp_chinese.yml",
        "mod/localisation/english/replace/zzz_DHGE_frontend_replace_l_english.yml",
        "mod/localisation/simp_chinese/replace/zzz_DHGE_frontend_replace_l_simp_chinese.yml",
    )

    def test_v300_tag_registry_432_and_zero_orphan_routing(self) -> None:
        import re

        repo = Path(__file__).resolve().parent.parent
        reg = json.loads((repo / "tools/tag_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(reg["mod_version"], "v4.9.1")
        self.assertIn("mod/common/country_tags/DHGE_v300_coldwar_tags.txt", reg["sources"])
        s = reg["summary"]
        self.assertEqual(s["dhge_v300_coldwar_static"], 24)
        self.assertEqual(s["active_static_total"], 436)
        self.assertEqual(s["active_1933_state_holders"], 119)
        self.assertEqual(s["planned_v300_static"], 0)
        self.assertEqual(s["planned_post_v200_total"], 0)
        self.assertEqual(s["total_unique_3char_codes_registered"], 522)
        self.assertEqual(s["collisions"], 0)

        st = reg["static_tags"]
        bl = reg["reserved_collision_blacklist"]
        self.assertNotIn("AND", st)
        self.assertIn("AND", bl)
        self.assertIn("ADU", st)
        self.assertEqual(st["ADU"]["status"], "active")
        self.assertIn("SAH", st)
        self.assertEqual(st["SAH"]["status"], "active")
        self.assertNotIn("WSH", st)

        active = [k for k, v in st.items() if v.get("status") == "active"]
        v300 = sorted(k for k, v in st.items() if v.get("source") == "dhge_v300")
        self.assertEqual(len(active), 436)
        self.assertEqual(v300, list(self.V300_NEW_TAGS))
        self.assertEqual(sum(1 for v in st.values() if v.get("status") == "planned_v300"), 0)
        for code in self.V300_NEW_TAGS:
            self.assertEqual(st[code]["states_1933"], 0, f"{code} must be dormant in 1933")

        ds_keys = set(reg["dynamic_slots"].keys()) if isinstance(reg["dynamic_slots"], dict) else {x["code"] for x in reg["dynamic_slots"]}
        ta_keys = set(reg["tag_aliases"].keys()) if isinstance(reg["tag_aliases"], dict) else {x["code"] for x in reg["tag_aliases"]}
        st_keys = set(st.keys())
        self.assertEqual((st_keys & ds_keys) | (st_keys & ta_keys) | (ds_keys & ta_keys), set())

        tag_txt = (repo / "mod/common/country_tags/DHGE_v300_coldwar_tags.txt").read_text(encoding="utf-8")
        disk_tags = sorted(re.findall(r"(?m)^([A-Z0-9]{3})\s*=", tag_txt))
        self.assertEqual(disk_tags, list(self.V300_NEW_TAGS))
        colors_txt = (repo / "mod/common/countries/colors.txt").read_text(encoding="utf-8")
        color_tags = re.findall(r"(?m)^([A-Z0-9]{3})\s*=\s*\{", colors_txt)
        self.assertEqual(len(color_tags), len(set(color_tags)))
        self.assertTrue(set(self.V300_NEW_TAGS).issubset(set(color_tags)))

        routed_src = "\n".join(
            (repo / "mod/common/national_focus" / fn).read_text(encoding="utf-8")
            for fn in (
                "DHGE_act2_yalta_wgr_focus.txt",
                "DHGE_act2_yalta_egr_focus.txt",
                "DHGE_act2_yalta_dpr_focus.txt",
                "DHGE_csa_focus.txt",
                "DHGE_v300_coldwar_minors_epilogues.txt",
            )
        )
        for code in self.V300_NEW_TAGS:
            self.assertRegex(
                routed_src,
                rf"\b(?:original_tag|tag)\s*=\s*{code}\b",
                f"Orphan v3.0.0 TAG without dedicated focus routing: {code}",
            )

    def test_v300_72_tga_flags_binary_header_and_size(self) -> None:
        import struct

        repo = Path(__file__).resolve().parent.parent
        flag_root = repo / "mod/gfx/flags"
        specs = (("", 82, 52, 17074), ("medium", 41, 26, 4282), ("small", 10, 7, 298))
        total_bytes = 0
        checked = 0
        for code in self.V300_NEW_TAGS:
            for sub, exp_w, exp_h, exp_sz in specs:
                fp = (flag_root / sub / f"{code}.tga") if sub else (flag_root / f"{code}.tga")
                self.assertTrue(fp.is_file(), f"Missing flag TGA: {fp}")
                data = fp.read_bytes()
                self.assertEqual(len(data), exp_sz, f"Unexpected size for {fp.name}: {len(data)}")
                id_len, cmap_t, img_t, _c0, _cl, _cb, x0, y0, w, h, bpp, desc = struct.unpack_from(
                    "<BBBHHBHHHHBB", data, 0
                )
                self.assertEqual((id_len, cmap_t, img_t, x0, y0, w, h, bpp, desc), (0, 0, 2, 0, 0, exp_w, exp_h, 32, 0x08))
                alphas = data[21::4]
                self.assertEqual(alphas, b"\xff" * (exp_w * exp_h), f"Non-opaque alpha in {fp}")
                total_bytes += len(data)
                checked += 1
        self.assertEqual(checked, 72)
        self.assertEqual(total_bytes, 519696)

    def test_v300_112_characters_and_patch_35_idempotency(self) -> None:
        import collections
        import re
        import shutil
        import tempfile

        import dh_base_patch_specs as pspec

        repo = Path(__file__).resolve().parent.parent
        char_txt = (repo / "mod/common/characters/DHGE_v300_coldwar_leaders.txt").read_text(encoding="utf-8")
        defined = re.findall(r"(?m)^\t(DHGE_v300_[A-Za-z0-9_]+)\s*=\s*\{", char_txt)
        self.assertEqual(len(defined), 112)
        self.assertEqual(len(set(defined)), 112)

        new_tag_recruits: list[str] = []
        existing_mod_recruits: list[str] = []
        new_tag_set = set(self.V300_NEW_TAGS)
        for hfp in sorted((repo / "mod/history/countries").glob("*.txt")):
            tag = hfp.name.split(" ", 1)[0]
            nc = re.sub(r"#[^\n]*", "", hfp.read_text(encoding="utf-8-sig"))
            all_recs = re.findall(r"(?m)^\s*recruit_character\s*=\s*([A-Za-z0-9_]+)", nc)
            dups = [k for k, v in collections.Counter(all_recs).items() if v > 1]
            self.assertEqual(dups, [], f"Duplicate recruit_character in {hfp.name}: {dups}")
            v300_recs = [c for c in all_recs if c.startswith("DHGE_v300_")]
            if tag in new_tag_set:
                new_tag_recruits.extend(v300_recs)
            else:
                existing_mod_recruits.extend(v300_recs)

        p35_recruits = [cid for _, _, cids in pspec.V300_BASE_COUNTRY_CHARACTERS for cid in cids]
        self.assertEqual(len(pspec.V300_BASE_COUNTRY_CHARACTERS), 8)
        self.assertEqual(len(new_tag_recruits), 80)
        self.assertEqual(len(existing_mod_recruits), 20)
        self.assertEqual(len(p35_recruits), 12)
        self.assertEqual(set(new_tag_recruits) | set(existing_mod_recruits) | set(p35_recruits), set(defined))
        self.assertEqual(len(new_tag_recruits) + len(existing_mod_recruits) + len(p35_recruits), 112)

        with tempfile.TemporaryDirectory(prefix="dhge_test_p35_") as td:
            tdp = Path(td)
            sa = repo / "release_standalone/ShatteredDawn"
            for rel, anchor, _ in pspec.V300_BASE_COUNTRY_CHARACTERS:
                dst = tdp / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                src = sa / rel
                if src.is_file():
                    shutil.copy2(src, dst)
                else:
                    dst.write_text(f"capital = 1\n{anchor}\n", encoding="utf-8")
            a1 = pspec._patch_v300_base_country_characters(tdp)
            a2 = pspec._patch_v300_base_country_characters(tdp)
            post_errs = pspec._verify_v300_base_country_characters(tdp)
            self.assertEqual(a2, 0, "Patch 35 second run must be a no-op")
            self.assertGreaterEqual(a1, 0)
            self.assertEqual(post_errs, [], f"Patch 35 post-verify errors: {post_errs}")

    def test_v300_focus_counts_1293_and_zero_keep_completed_no(self) -> None:
        import re

        from pdx_parser import children_of, parse_file

        repo = Path(__file__).resolve().parent.parent
        nf = repo / "mod/common/national_focus"

        def _count(nodes: list) -> int:
            tot = 0
            for n in nodes:
                if n.key in ("focus", "shared_focus") and isinstance(n.value, list):
                    tot += 1
                elif n.key == "focus_tree" and isinstance(n.value, list):
                    tot += _count(children_of(n))
            return tot

        p_sum = 0
        for fn, exp in self.V300_YALTA_PILLAR_FILES.items():
            got = _count(parse_file(nf / fn))
            self.assertEqual(got, exp, f"Focus count mismatch in {fn}")
            p_sum += got
        self.assertEqual(p_sum, 456)

        f_sum = 0
        for fn, exp in self.V300_YALTA_FRONT_FILES.items():
            got = _count(parse_file(nf / fn))
            self.assertEqual(got, exp, f"Focus count mismatch in {fn}")
            f_sum += got
        self.assertEqual(f_sum, 552)
        self.assertEqual(p_sum + f_sum, 1008)

        m_sum = 0
        for fn, exp in self.V300_MINOR_DECOL_FILES.items():
            got = _count(parse_file(nf / fn))
            self.assertEqual(got, exp, f"Focus count mismatch in {fn}")
            m_sum += got
        self.assertEqual(m_sum, 285)
        self.assertEqual(p_sum + f_sum + m_sum, 1293)

        all_v300_20 = (
            list(self.V300_YALTA_PILLAR_FILES)
            + list(self.V300_YALTA_FRONT_FILES)
            + list(self.V300_MINOR_DECOL_FILES)
        )
        self.assertEqual(len(all_v300_20), 20)
        for fn in all_v300_20:
            nc = re.sub(r"#[^\n]*", "", (nf / fn).read_text(encoding="utf-8"))
            self.assertNotRegex(nc, r"\bkeep_completed\s*=\s*no\b", f"keep_completed = no in {fn}")

        non_ger_total = sum(
            _count(parse_file(fp))
            for fp in sorted(nf.glob("*.txt"))
            if fp.name not in ("GER_focus.txt", "united_nations_shared.txt")
        )
        self.assertEqual(non_ger_total, 13707)

    def test_v300_jumpstart_rules_research_offset_and_load_focus_tree(self) -> None:
        import re

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        rules = (mod / "common/game_rules/DHGE_act2_game_rules.txt").read_text(encoding="utf-8")
        self.assertIn("DIRECT_YALTA_1946", rules)
        self.assertIn("DIRECT_MULTIPOLAR_ALT", rules)

        ideas = (mod / "common/ideas/DHGE_v300_econ_decol_ideas.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_act2_jumpstart_research_offset", ideas)

        je_nc = re.sub(
            r"#[^\n]*",
            "",
            (mod / "common/scripted_effects/DHGE_v300_yalta_jumpstart_effects.txt").read_text(encoding="utf-8"),
        )
        self.assertNotRegex(je_nc, r"\bkeep_completed\s*=\s*no\b")
        for tag, tree_id in self.V300_EXISTING_TRACK_A_TREES:
            self.assertRegex(
                je_nc,
                rf"country_exists\s*=\s*{tag}\b.*?\b{tag}\s*=\s*\{{[^}}]*load_focus_tree\s*=\s*\{{\s*tree\s*=\s*{tree_id}\s+keep_completed\s*=\s*yes\s*\}}",
                f"Missing guarded keep_completed=yes load_focus_tree for {tag} -> {tree_id}",
            )
        self.assertGreaterEqual(je_nc.count("DHGE_v300_reload_yalta_track_a_trees_effect = yes"), 3)
        self.assertGreaterEqual(je_nc.count("DHGE_v300_reload_tier2a_epilogue_trees_effect = yes"), 3)

    def test_v300_110_yalta_events_and_singleton_on_actions(self) -> None:
        import re
        import tempfile

        import check_mod as cm
        from pdx_parser import children_of, parse_file

        repo = Path(__file__).resolve().parent.parent
        ev_fp = repo / "mod/events/DHGE_act2_yalta_events.txt"
        ev_nc = re.sub(r"#[^\n]*", "", ev_fp.read_text(encoding="utf-8"))
        self.assertNotIn("mean_time_to_happen", ev_nc)
        nodes = parse_file(ev_fp)
        events = [n for n in nodes if n.key == "country_event" and isinstance(n.value, list)]
        self.assertEqual(len(events), 110)
        for ev in events:
            trig = [c for c in children_of(ev) if c.key == "is_triggered_only" and str(c.value).strip() == "yes"]
            self.assertEqual(len(trig), 1, f"Yalta event at line {ev.line} missing is_triggered_only = yes")

        self.assertEqual(cm.check_act2_no_ger_singleton(repo / "mod"), [])
        with tempfile.TemporaryDirectory(prefix="dhge_oa_v300_") as td:
            oa = Path(td) / "common/on_actions"
            oa.mkdir(parents=True)
            (oa / "DHGE_v300_bad_test.txt").write_text(
                "on_actions = { on_daily = { effect = { } } on_monthly_GER = { effect = { } } }\n",
                encoding="utf-8",
            )
            errs = cm.check_act2_no_ger_singleton(Path(td))
            self.assertEqual(len(errs), 2)

    def test_v300_60_achievements_sgui_and_20_native_mirror(self) -> None:
        import re

        from pdx_parser import children_of, parse_file

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        ach_fx = re.sub(r"#[^\n]*", "", (mod / "common/scripted_effects/DHGE_v300_ach_effects.txt").read_text(encoding="utf-8"))
        done_flags = {int(m) for m in re.findall(r"\bDHGE_ach_(\d{2})_done\b", ach_fx)}
        self.assertEqual(done_flags, set(range(1, 61)))

        sgui_txt = re.sub(r"#[^\n]*", "", (mod / "common/scripted_guis/DHGE_achievements_gui.txt").read_text(encoding="utf-8"))
        self.assertRegex(sgui_txt, r"\bdirty\s*=\s*DHGE_ach_dirty\b")
        self.assertGreaterEqual(len(re.findall(r"ai_enabled\s*=\s*\{\s*always\s*=\s*no\s*\}", sgui_txt)), 2)

        gui_txt = re.sub(r"#[^\n]*", "", (mod / "interface/DHGE_achievements.gui").read_text(encoding="utf-8"))
        self.assertNotIn("ESCAPE", gui_txt)
        self.assertNotIn("click_to_front", gui_txt)

        nat_nodes = parse_file(mod / "common/achievements/DHGE_v300_achievements.txt")
        uid_nodes = [n for n in nat_nodes if n.key == "unique_id"]
        self.assertEqual(len(uid_nodes), 1)
        self.assertEqual(str(uid_nodes[0].value).strip(), "DHGE_shattered_dawn_v300")
        entries = [n for n in nat_nodes if n.key != "unique_id" and isinstance(n.value, list)]
        self.assertEqual(len(entries), 20)
        for ent in entries:
            ckeys = {c.key for c in children_of(ent)}
            self.assertEqual(ckeys, {"possible", "happened"}, f"Bad native achievement schema: {ent.key}")

    def test_v300_80_super_events_gallery_filter_and_zero_escape(self) -> None:
        import re

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        gfx_txt = (mod / "interface/DHGE_v300_superevents.gfx").read_text(encoding="utf-8")
        se_texs: list[str] = []
        for idx in range(61, 81):
            m = re.search(
                rf'name\s*=\s*"GFX_DHGE_se_{idx}"\s+texturefile\s*=\s*"([^"]+)"',
                gfx_txt,
                re.S | re.I,
            )
            self.assertIsNotNone(m, f"Missing GFX_DHGE_se_{idx} in DHGE_v300_superevents.gfx")
            tex = m.group(1)
            self.assertNotIn("DHGE_se_18_med_storm", tex)
            self.assertTrue((mod / tex).is_file(), f"Missing SE texture on disk: {tex}")
            se_texs.append(tex)
        self.assertEqual(len(set(se_texs)), 20)

        se_oa = (mod / "common/on_actions/DHGE_v300_superevents_on_actions.txt").read_text(encoding="utf-8")
        se_fx = (mod / "common/scripted_effects/DHGE_v300_superevents_effects.txt").read_text(encoding="utf-8")
        ui_loc = (mod / "common/scripted_localisation/DHGE_redux_ui_loc.txt").read_text(encoding="utf-8")
        combined_se = se_oa + "\n" + se_fx
        for idx in range(61, 81):
            self.assertIn(f"DHGE_se_{idx}_fired", combined_se)
            self.assertIn(f"GFX_DHGE_se_{idx}", ui_loc)

        self.assertRegex(se_fx, r"DHGE_se_gallery_idx\s*=\s*120\b")
        self.assertRegex(se_fx, r"DHGE_se_gallery_idx\s*>\s*120\b")
        redux_gui = (mod / "common/scripted_guis/DHGE_redux_gui.txt").read_text(encoding="utf-8")
        for tab in ("all", "act1", "hist", "alt", "cw", "ww3"):
            self.assertIn(f"DHGE_dash_se_cat_{tab}_btn_click", redux_gui)
        ui_gui = re.sub(r"#[^\n]*", "", (mod / "interface/DHGE_redux_ui.gui").read_text(encoding="utf-8"))
        self.assertNotIn("ESCAPE", ui_gui)

    def test_v300_loc_bom_brackets_strict_gates_and_version_parity(self) -> None:
        import re

        import build_standalone_release as bsr
        import check_mod as cm

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        defined_sloc: set[str] = set()
        for sfp in (mod / "common/scripted_localisation").glob("*.txt"):
            st = re.sub(r"#[^\n]*", "", sfp.read_text(encoding="utf-8-sig", errors="replace"))
            defined_sloc.update(re.findall(r"\bname\s*=\s*([A-Za-z0-9_]+)", st))

        valid_var_re = re.compile(
            r"^\[\?(?:(?:Root|ROOT|This|THIS|From|FROM|Prev|PREV|Controller|CONTROLLER|Owner|OWNER|Capital|CAPITAL|global)\.)*[A-Za-z0-9_]+(?:\^[A-Za-z0-9_]+)?(?:\.(?:Get[A-Za-z]+))?(?:\|[%+\-=*0-9A-Za-z]+)?\]$"
        )
        valid_scope_re = re.compile(
            r"^\[(?:(?:Root|ROOT|This|THIS|From|FROM|Prev|PREV|Controller|CONTROLLER|Owner|OWNER|Capital|CAPITAL|[A-Z0-9]{3})\.)*([A-Za-z0-9_]+)\]$"
        )
        builtin_methods = {"leader_name_two", "leader_title_two"}

        en_files = sorted((mod / "localisation/english").glob("DHGE_v300_*_l_english.yml"))
        cn_files = sorted((mod / "localisation/simp_chinese").glob("DHGE_v300_*_l_simp_chinese.yml"))
        self.assertEqual(len(en_files), 5)
        self.assertEqual(len(cn_files), 5)

        bad: list[str] = []
        keys_by_file: dict[str, set[str]] = {}
        for yfp in en_files + cn_files:
            raw = yfp.read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), f"Missing UTF-8 BOM in {yfp.name}")
            txt = raw[3:].decode("utf-8")
            keys: set[str] = set()
            for lineno, line in enumerate(txt.splitlines(), 1):
                m = re.match(r'^\s*([A-Za-z0-9_.\-]+):\d*\s*"(.*)"\s*(?:#.*)?$', line)
                if not m:
                    continue
                keys.add(m.group(1))
                val = m.group(2)
                if val.count("[") != val.count("]"):
                    bad.append(f"{yfp.name}:{lineno}: unbalanced brackets")
                    continue
                for tok in re.findall(r"\[[^\]]*\]", val):
                    if valid_var_re.match(tok):
                        continue
                    sm = valid_scope_re.match(tok)
                    if sm:
                        fn = sm.group(1)
                        if fn.startswith("Get") or fn in builtin_methods or fn in defined_sloc:
                            continue
                    bad.append(f"{yfp.name}:{lineno}: {tok}")
            keys_by_file[yfp.name] = keys
        self.assertEqual(bad, [], f"Invalid [...] brackets in v3.0.0 loc: {bad[:20]}")
        for efp in en_files:
            cfp_name = efp.name.replace("_l_english.yml", "_l_simp_chinese.yml")
            self.assertEqual(keys_by_file[efp.name], keys_by_file[cfp_name], f"EN/CN mismatch: {efp.name}")

        self.assertEqual(len(cm.V21_OVERHAUL_TREES), 129)
        self.assertEqual(len(cm.V22_ZERO_SHORT_TREES), 129)
        for fn in (
            list(self.V300_YALTA_PILLAR_FILES)
            + list(self.V300_YALTA_FRONT_FILES)
            + list(self.V300_MINOR_DECOL_FILES)
        ):
            self.assertIn(fn, cm.V21_OVERHAUL_TREES)
            self.assertIn(fn, cm.V22_ZERO_SHORT_TREES)
        self.assertEqual(len(cm.STATE_DYNMOD_STRICT_FILES), 22)
        for fn in ("DHGE_v300_yalta_p_dynmod.txt", "DHGE_v300_yalta_f_dynmod.txt", "DHGE_v300_decol_dynmod.txt"):
            self.assertIn(fn, cm.STATE_DYNMOD_STRICT_FILES)
        self.assertEqual(len(cm.SGUI_V220_STRICT_FILES), 20)
        self.assertIn("DHGE_achievements_gui.txt", cm.SGUI_V220_STRICT_FILES)
        self.assertIn("DHGE_v300_", cm.SGUI_V220_STRICT_PREFIXES)

        self.assertEqual(bsr.VERSION, "4.9.1")
        self.assertIn('version="4.9.1"', (mod / "descriptor.mod").read_text(encoding="utf-8"))
        credits_txt = (repo / "docs/HISTORICAL_PHOTO_CREDITS.txt").read_text(encoding="utf-8")
        self.assertIn("## Current Release Status (`v4.9.1`)", credits_txt)
        for idx in range(61, 81):
            self.assertIn(f"GFX_DHGE_se_{idx}", credits_txt)
        self.assertIn("519,696", credits_txt)
        hooks_txt = (repo / "docs/DH_hooks.md").read_text(encoding="utf-8")
        self.assertIn("Patch 35", hooks_txt)
        self.assertIn("72", hooks_txt)
        for rel in self.ACTIVE_VERSION_YMLS:
            raw = (repo / rel).read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), f"Missing UTF-8 BOM in {rel}")
            t = raw[3:].decode("utf-8")
            self.assertIn("v4.9.1", t, f"Missing v4.9.1 in {rel}")
            self.assertNotIn("2.9.0", t, f"Stale 2.9.0 in {rel}")


class TestV301LiveFixGates(unittest.TestCase):
    """v3.0.1 live-fix integration gates: error.log hygiene, deadzone relocation, 16 uppercase diplo loc,
    42 colonial variant TGAs, BNB/RIF_SPA loc, OVERLORD guards, SJW_Japanese_Victory.1, Patches 36-41,
    yalta country-scope init, china collab compliance guards, 7 permanent AST guards, and 3.0.1 parity."""

    ACTIVE_VERSION_YMLS = (
        "mod/localisation/english/DHGE_cosmetic_l_english.yml",
        "mod/localisation/simp_chinese/DHGE_cosmetic_l_simp_chinese.yml",
        "mod/localisation/english/DHGE_redux_ui_l_english.yml",
        "mod/localisation/simp_chinese/DHGE_redux_ui_l_simp_chinese.yml",
        "mod/localisation/english/DHGE_startup_l_english.yml",
        "mod/localisation/simp_chinese/DHGE_startup_l_simp_chinese.yml",
        "mod/localisation/english/replace/zzz_DHGE_frontend_replace_l_english.yml",
        "mod/localisation/simp_chinese/replace/zzz_DHGE_frontend_replace_l_simp_chinese.yml",
    )

    COLONIAL_VARIANT_14 = (
        "SOM_ITA", "ERI_ITA", "MZB_POR", "NAM_SAF", "NGA_ENG", "SUD_ENG", "SLI_ENG",
        "TZN_ENG", "SWZ_ENG", "PAL_ENG", "PNG_AST", "DJI_FRA", "MAD_FRA", "RIF_SPA",
    )

    def test_v301_startup_error_hygiene_and_dynamic_tokens(self) -> None:
        import re
        import check_mod as cm

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        # 0 invalid include_locked, 0 add_popularity value=, 0 bare country_modifiers, 0 bare has_tech
        self.assertEqual(cm.check_focus_no_invalid_include_locked(mod), [])
        self.assertEqual(cm.check_add_popularity_no_value(mod), [])
        self.assertEqual(cm.check_sp_no_country_modifiers(mod), [])
        self.assertEqual(cm.check_unit_leader_has_tech_scope(mod), [])

        # 0 invalid subdoctrine modifiers
        air_sd = (mod / "common/doctrines/subdoctrines/air/DHGE_v280_air_subdoctrines.txt").read_text(encoding="utf-8-sig")
        self.assertIsNone(re.search(r"\bair_close_air_support_(?:attack|defence)_factor\b", air_sd))
        sea_sd = (mod / "common/doctrines/subdoctrines/sea/DHGE_v270_sea_subdoctrines.txt").read_text(encoding="utf-8-sig")
        self.assertNotIn("convoy_raiding_coordination", sea_sd)
        self.assertIn("convoy_raiding_efficiency_factor", sea_sd)
        self.assertRegex(sea_sd, r"carrier\s*=\s*\{[^}]*carrier_sub_detection\s*=")

        # 0 invalid num_ships / num_deployed_planes triggers in DHGE_v300_ach_effects.txt
        ach_eff = (mod / "common/scripted_effects/DHGE_v300_ach_effects.txt").read_text(encoding="utf-8-sig")
        ach_nc = "\n".join(ln.split("#", 1)[0] for ln in ach_eff.splitlines())
        self.assertIsNone(re.search(r"\bnum_ships\b", ach_nc))
        self.assertIsNone(re.search(r"\bnum_deployed_planes\b", ach_nc))
        self.assertIn("has_navy_size", ach_nc)
        self.assertIn("has_deployed_air_force_size", ach_nc)

        # 18 unique dynamic tokens in DHGE_v222_tokens.txt
        tok_lines = [
            ln.strip()
            for ln in (mod / "common/synchronized_dynamic_tokens/DHGE_v222_tokens.txt").read_text(encoding="utf-8-sig").splitlines()
            if ln.strip() and not ln.strip().startswith("#")
        ]
        self.assertEqual(len(tok_lines), 18)
        self.assertEqual(len(set(tok_lines)), 18)
        for req in (
            "hydro_power",
            "energy_infrastructure",
            "commercial_nuclear_reactor",
            "nuclear_reactor_heavy_water",
            "tac_bomber_equipment",
            "strat_bomber_equipment",
        ):
            self.assertIn(req, tok_lines)

    def test_v301_topbar_relocation_and_diplo_uppercase_loc(self) -> None:
        import check_mod as cm
        from pdx_parser import children_of, get_nodes, parse_file

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        self.assertEqual(cm.check_topbar_deadzone_guard(mod), [])

        expected = {
            "interface/DHGE_achievements.gui": ("DHGE_ach_topbar_entry", -949, 43, 83),
            "interface/DHGE_theater_warroom.gui": ("DHGE_twr_topbar_entry", -1038, 43, 83),
        }
        for rel, (wname, ex, ey, ew) in expected.items():
            found = False
            for n in parse_file(mod / rel):
                if n.key == "guiTypes" and isinstance(n.value, list):
                    for c in children_of(n):
                        if c.key == "containerWindowType" and isinstance(c.value, list):
                            ch = children_of(c)
                            nm = get_nodes(ch, "name")
                            if nm and str(nm[0].value).strip('"') == wname:
                                pos = children_of(get_nodes(ch, "position")[0])
                                sz = children_of(get_nodes(ch, "size")[0])
                                px = int(str(get_nodes(pos, "x")[0].value).strip('"'))
                                py = int(str(get_nodes(pos, "y")[0].value).strip('"'))
                                sw = int(str(get_nodes(sz, "width")[0].value).strip('"'))
                                self.assertEqual((px, py, sw), (ex, ey, ew), f"{rel} {wname}")
                                self.assertLess(px + sw, -550, f"{wname} must stay left of -550 deadzone")
                                found = True
            self.assertTrue(found, f"Missing {wname} in {rel}")

        # Achievements topbar button uses standard textSpriteType GFX_sort_button_83x29
        ach_gui = (mod / "interface/DHGE_achievements.gui").read_text(encoding="utf-8-sig")
        self.assertIn('GFX_sort_button_83x29', ach_gui)

        # 16/16 active scripted diplomatic actions have ALL-UPPERCASE _TITLE, _ACTION_DESC, _SEND_DESC in EN & CN (disabled recall_volunteers excluded)
        active_acts: list[str] = []
        disabled_acts: list[str] = []
        for fp in sorted((mod / "common/scripted_diplomatic_actions").glob("*.txt")):
            for n in parse_file(fp):
                if n.key == "scripted_diplomatic_actions" and isinstance(n.value, list):
                    for a in children_of(n):
                        if a.key and isinstance(a.value, list):
                            disabled = any(
                                str(c.key or "") == "allowed"
                                and isinstance(c.value, list)
                                and any(
                                    str(ac.key or "") == "always" and str(ac.value or "").strip('"') == "no"
                                    for ac in children_of(c)
                                )
                                for c in children_of(a)
                            )
                            if disabled:
                                disabled_acts.append(a.key)
                            else:
                                active_acts.append(a.key)
        self.assertEqual(len(active_acts), 16)
        self.assertEqual(disabled_acts, ["recall_volunteers"])
        self.assertEqual(cm.check_diplo_action_uppercase_loc(mod), [])

    def test_v301_colonial_flags_bnb_rif_and_overlord_guards(self) -> None:
        import struct

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        size_specs = (
            ("", 82, 52, 17074),
            ("medium", 41, 26, 4282),
            ("small", 10, 7, 298),
        )
        total_files = 0
        total_bytes = 0
        rel_paths: set[str] = set()
        for sub, ew, eh, ebytes in size_specs:
            base = mod / "gfx/flags" / sub if sub else mod / "gfx/flags"
            for tag in self.COLONIAL_VARIANT_14:
                fp = base / f"{tag}.tga"
                self.assertTrue(fp.is_file(), f"Missing colonial TGA: {fp}")
                data = fp.read_bytes()
                self.assertEqual(len(data), ebytes, f"Bad TGA byte size: {fp}")
                id_len, cmap_type, img_type = struct.unpack_from("<BBB", data, 0)
                w, h, bpp, desc = struct.unpack_from("<HHBB", data, 12)
                self.assertEqual((id_len, cmap_type, img_type, w, h, bpp, desc), (0, 0, 2, ew, eh, 32, 0x08), str(fp))
                self.assertGreater(max(data[18 + 3 :: 4]), 0, f"Empty alpha channel in {fp}")
                total_files += 1
                total_bytes += len(data)
                rel_paths.add(fp.relative_to(mod).as_posix().lower())

        self.assertEqual(total_files, 42)
        self.assertEqual(total_bytes, 303156)

        approved_fp = repo / "work/visual_redo_20261204/qa/approved.json"
        if approved_fp.is_file():
            raw_app = approved_fp.read_text(encoding="utf-8", errors="replace").lower()
            for tag in self.COLONIAL_VARIANT_14:
                self.assertNotIn(f"{tag.lower()}.tga", raw_app)

        # BNB_democratic & RIF_SPA_AUTONOMY_Protectorate renamed (with UTF-8 BOM preserved)
        en_col = (mod / "localisation/english/DHGE_v220_colonial_l_english.yml").read_bytes()
        cn_col = (mod / "localisation/simp_chinese/DHGE_v220_colonial_l_simp_chinese.yml").read_bytes()
        self.assertTrue(en_col.startswith(b"\xef\xbb\xbf") and cn_col.startswith(b"\xef\xbb\xbf"))
        self.assertIn('BNB_democratic:0 "British North Borneo"', en_col[3:].decode("utf-8"))
        self.assertIn('BNB_democratic:0 "英属北婆罗洲"', cn_col[3:].decode("utf-8"))

        en_cnm = (mod / "localisation/english/DHGE_v221_colonial_names_l_english.yml").read_bytes()
        cn_cnm = (mod / "localisation/simp_chinese/DHGE_v221_colonial_names_l_simp_chinese.yml").read_bytes()
        self.assertTrue(en_cnm.startswith(b"\xef\xbb\xbf") and cn_cnm.startswith(b"\xef\xbb\xbf"))
        self.assertIn('RIF_SPA_AUTONOMY_Protectorate:0 "Spanish Morocco"', en_cnm[3:].decode("utf-8"))
        self.assertIn('RIF_SPA_AUTONOMY_Protectorate:0 "西属摩洛哥保护国"', cn_cnm[3:].decode("utf-8"))
        self.assertNotIn('RIF_SPA_AUTONOMY_Protectorate:0 "Spanish Sahara"', en_cnm[3:].decode("utf-8"))

        # OVERLORD guarded with is_subject = yes in colonial on_actions & events
        from pdx_parser import children_of, parse_file

        aef_guarded = False
        def _walk_aef(nodes: list, in_aef: bool = False) -> None:
            nonlocal aef_guarded
            for n in nodes:
                now_aef = in_aef or (n.key == "AEF")
                if now_aef and isinstance(n.value, list):
                    keys = [(c.key, str(c.value) if not isinstance(c.value, list) else "{}") for c in children_of(n)]
                    if ("OVERLORD", "{}") in keys:
                        self.assertIn(("is_subject", "yes"), keys, "AEF OVERLORD missing is_subject = yes guard")
                        self.assertLess(keys.index(("is_subject", "yes")), keys.index(("OVERLORD", "{}")))
                        aef_guarded = True
                if isinstance(n.value, list):
                    _walk_aef(n.value, now_aef)

        _walk_aef(parse_file(mod / "common/on_actions/DHGE_v220_colonial_on_actions.txt"))
        self.assertTrue(aef_guarded, "Did not find AEF OVERLORD block in DHGE_v220_colonial_on_actions.txt")
        ev_txt = (mod / "events/DHGE_v220_colonial_events.txt").read_text(encoding="utf-8-sig")
        self.assertRegex(ev_txt, r"AND\s*=\s*\{\s*is_subject\s*=\s*yes\s+OVERLORD\s*=\s*\{\s*original_tag\s*=\s*FRA\s*\}\s*\}")

    def test_v301_sjw_victory_yalta_scope_collab_compliance_and_on_actions(self) -> None:
        import check_mod as cm
        from pdx_parser import children_of, get_nodes, parse_file

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        # SJW_Japanese_Victory.1: 0 direct JAP annex_country = CHI, requires sp > 0.85, divs < 40, 1941.12.7
        sjw_fp = mod / "events/Sino_Japanese_Conflict_events.txt"
        sjw_txt = sjw_fp.read_text(encoding="utf-8-sig")
        ev_node = None
        for n in parse_file(sjw_fp):
            if n.key == "country_event" and isinstance(n.value, list):
                idn = get_nodes(children_of(n), "id")
                if idn and str(idn[0].value) == "SJW_Japanese_Victory.1":
                    ev_node = n
                    break
        self.assertIsNotNone(ev_node)
        chi_annex_parents: list[str] = []

        def _walk_sjw(nodes: list, parent_scope: str) -> None:
            for c in nodes:
                if c.key == "annex_country" and isinstance(c.value, list):
                    tgt = get_nodes(c.value, "target")
                    if tgt and str(tgt[0].value) == "CHI":
                        chi_annex_parents.append(parent_scope)
                elif isinstance(c.value, list):
                    _walk_sjw(c.value, str(c.key) if c.key else parent_scope)

        _walk_sjw(children_of(ev_node), "ROOT")
        self.assertGreaterEqual(len(chi_annex_parents), 3)
        self.assertTrue(set(chi_annex_parents).issubset({"WJW", "NRG", "NCG"}), f"Direct annex scope found: {chi_annex_parents}")
        sjw_i = sjw_txt.index("id = SJW_Japanese_Victory.1")
        sjw_j = sjw_txt.find("\ncountry_event = {", sjw_i + 20)
        sjw_blk = sjw_txt[sjw_i : sjw_j if sjw_j > 0 else sjw_i + 20000]
        self.assertIn("surrender_progress > 0.85", sjw_blk)
        self.assertIn("num_divisions < 40", sjw_blk)
        self.assertIn("1941.12.7", sjw_blk)

        # DHGE_v300_yalta_on_actions.txt country-scope wrapper around DHGE_v300_init_econ_sphere_vars_effect
        yalta_fp = mod / "common/on_actions/DHGE_v300_yalta_on_actions.txt"
        yalta_parents: list[str] = []

        def _walk_yalta(nodes: list, parent_key: str) -> None:
            for c in nodes:
                if c.key == "DHGE_v300_init_econ_sphere_vars_effect":
                    yalta_parents.append(parent_key)
                elif isinstance(c.value, list):
                    _walk_yalta(c.value, str(c.key) if c.key else parent_key)

        _walk_yalta(parse_file(yalta_fp), "ROOT")
        self.assertEqual(yalta_parents, ["random_country"])

        # DHGE_china_collab_focus.txt: all 19 add_compliance guarded with has_resistance = yes
        cf_lines = (mod / "common/national_focus/DHGE_china_collab_focus.txt").read_text(encoding="utf-8-sig").splitlines()
        comp_lines = [ln for ln in cf_lines if "add_compliance" in ln]
        self.assertEqual(len(comp_lines), 19)
        self.assertTrue(all("has_resistance = yes" in ln for ln in comp_lines))

        # DHGE_v301_*_on_actions.txt: 0 on_daily, 0 on_monthly_GER/on_weekly_GER
        v301_oas = sorted((mod / "common/on_actions").glob("DHGE_v301_*_on_actions.txt"))
        self.assertEqual(len(v301_oas), 3)
        self.assertEqual(cm.check_act2_no_ger_singleton(mod), [])

    def test_v301_base_patches_36_to_41_idempotent(self) -> None:
        import shutil
        import dh_base_patch_specs as specs

        repo = Path(__file__).resolve().parent.parent
        sa = repo / "release_standalone/ShatteredDawn"
        targets = (
            "history/countries/SOM - Somalia.txt",
            "history/countries/ERI - Eritrea.txt",
            "events/ETS_events.txt",
            "history/units/ETS_1933.txt",
            "common/scripted_effects/operation_strat_effects.txt",
            "common/ai_strategy/_Operation_Strategies.txt",
            "common/synchronized_dynamic_tokens/DH_tokens.txt",
            "events/ITA_events.txt",
        )
        # Promoted Wave-1 files keep compliance_modifiers & BUL_events invariants in mod/
        comp_mod = (repo / "mod/common/resistance_compliance_modifiers/compliance_modifiers.txt").read_text(encoding="utf-8")
        self.assertIn("recruitable_population = 0.001", comp_mod)
        self.assertIn("recruitable_population_factor = 0.04", comp_mod)
        bul_mod = (repo / "mod/events/BUL_events.txt").read_text(encoding="utf-8")
        self.assertIn("date > 1944.1.1", bul_mod)
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            if all((sa / rel).is_file() for rel in targets):
                for rel in targets:
                    dst = tmp / rel
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(sa / rel, dst)
            else:
                # Minimal synthetic fallback when standalone snapshot is absent
                for rel in targets[:2]:
                    p = tmp / rel
                    p.parent.mkdir(parents=True, exist_ok=True)
                    p.write_bytes(b"\xef\xbb\xbf# Characters\r\n#######################\r\n# Politics\r\n")
                p = tmp / targets[2]
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(
                    b"\xef\xbb\xbfcountry_event = {\r\n\tid = ETS.1\r\n\timmediate = {\r\n\t\t\tETS = {\r\n"
                    b"\t\t\t\ttransfer_state = 831\r\n\t\t\t\ttransfer_state = 1072\r\n"
                    b"\t\t\t\ttransfer_state = 830\r\n\t\t\t\ttransfer_state = 1701\r\n"
                    b"\t\t\t\ttransfer_state = 1700\r\n\t\t\t\tdeclare_war_on = { target = XIJ }\r\n\t\t\t}\r\n\t}\r\n}\r\n"
                )
                p = tmp / targets[3]
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(b'\xef\xbb\xbfunits = {\r\n\tdivision = {\r\n\t\tname = "Kyrgyz Militia"\r\n\t\tlocation = 1766\r\n\t\tdivision_template = "Militia"\r\n\t}\r\n}\r\n')
                p = tmp / targets[4]
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(
                    "update_operation_ai = {\n\t\t\tif = {\n"
                    "\t\t\t\tadd_to_temp_array = { operation_types = token:operation_boost_resistance }\n"
                    "\t\t\t\tadd_to_temp_array = { operation_types_scores = 1000 }\n\t\t\t}\n"
                    "\t\t\tif = {\n\t\t\t\tlimit = { check_expr = { value = v greater_than = 0 } }\n"
                    "\t\t\t\tset_variable = { generic_operation_type_to_run = operation_types^i } # used in ai strat generic_operation_ai\n"
                    "\t\t\t}\n}\n",
                    encoding="utf-8",
                )
                p = tmp / targets[5]
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(
                    "enable_operative_missions = {\n"
                    "#\tai_strategy = {\n#\t\ttype = operative_mission\n#\t\tmission = boost_ideology\n#\t\tvalue = 100\n#\t}\n"
                    "#\tai_strategy = {\n#\t\ttype = operative_mission\n#\t\tmission = propaganda\n#\t\tvalue = 100\n#\t}\n}",
                    encoding="utf-8",
                )
                p = tmp / targets[6]
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text("operation_infiltrate_civilian\n", encoding="utf-8")
                p = tmp / targets[7]
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(
                    "country_event = {\n\tid = ITA_Egypt.1\n\ttrigger = {\n\t\ttag = ITA\n\t\thas_government = fascist\n"
                    "\t\thas_war_with = EGY\n\t\tEGY = { is_subject_of = ENG }\n\t\t446 = { is_controlled_by_ROOT_or_ally = yes }\n\t}\n}\n",
                    encoding="utf-8",
                )

            pre = specs.verify_all_base_patches(tmp)
            n1 = specs.apply_all_base_patches(tmp)
            if pre:
                self.assertEqual(n1, 8)
            self.assertEqual(specs.apply_all_base_patches(tmp), 0)
            self.assertEqual(specs.verify_all_base_patches(tmp), [])

    def test_v301_seven_ast_guards_negative_and_positive(self) -> None:
        import check_mod as cm

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"
        self.assertEqual(cm.check_focus_year_gate_guard(mod), [])

        with tempfile.TemporaryDirectory() as td:
            m = Path(td)
            (m / "common/scripted_diplomatic_actions").mkdir(parents=True)
            (m / "common/scripted_diplomatic_actions/DHGE_bad.txt").write_text(
                "scripted_diplomatic_actions = { DHGE_bad_act = { allowed = { always = yes } } }\n", encoding="utf-8"
            )
            (m / "common/national_focus").mkdir(parents=True)
            (m / "common/national_focus/DHGE_bad_focus.txt").write_text(
                "focus_tree = {\n"
                "\tid = bad\n"
                "\tfocus = { id = DHGE_BAD_act_1942 cost = 35 completion_reward = { "
                "add_building_construction = { type = industrial_complex level = 1 include_locked = yes } "
                "add_popularity = { ideology = democratic value = 0.05 } } }\n"
                "}\n",
                encoding="utf-8",
            )
            (m / "common/unit_leader").mkdir(parents=True)
            (m / "common/unit_leader/DHGE_bad_traits.txt").write_text(
                "leader_traits = { bad_t = { new_commander_weight = { modifier = { has_tech = Nuclear_Bomb_Tech } } } }\n",
                encoding="utf-8",
            )
            (m / "common/special_projects/projects").mkdir(parents=True)
            (m / "common/special_projects/projects/DHGE_bad_sp.txt").write_text(
                "sp_bad = { project_output = { country_modifiers = { research_speed_factor = 0.1 } } }\n",
                encoding="utf-8",
            )
            (m / "common/scripted_guis").mkdir(parents=True)
            (m / "common/scripted_guis/DHGE_bad_gui.txt").write_text(
                "scripted_gui = { bad_tb = { parent_window_token = top_bar window_name = bad_tb_win } }\n",
                encoding="utf-8",
            )
            (m / "interface").mkdir(parents=True)
            (m / "interface/DHGE_bad.gui").write_text(
                'guiTypes = { containerWindowType = { name = "bad_tb_win" orientation = upper_right '
                'position = { x = -482 y = 9 } size = { width = 76 height = 29 } } }\n',
                encoding="utf-8",
            )
            (m / "common/on_actions").mkdir(parents=True)
            (m / "common/on_actions/DHGE_v301_bad_on_actions.txt").write_text(
                "on_actions = { on_monthly_GER = { effect = {} } on_daily = { effect = {} } }\n",
                encoding="utf-8",
            )

            self.assertTrue(any("[diplo-action-uppercase-loc]" in e for e in cm.check_diplo_action_uppercase_loc(m)))
            self.assertTrue(any("[focus-no-invalid-include-locked]" in e for e in cm.check_focus_no_invalid_include_locked(m)))
            self.assertTrue(any("[add-popularity-no-value]" in e for e in cm.check_add_popularity_no_value(m)))
            self.assertTrue(any("[unit-leader-has-tech-scope]" in e for e in cm.check_unit_leader_has_tech_scope(m)))
            self.assertTrue(any("[sp-no-country-modifiers]" in e for e in cm.check_sp_no_country_modifiers(m)))
            self.assertTrue(any("[topbar-deadzone-guard]" in e for e in cm.check_topbar_deadzone_guard(m)))
            self.assertTrue(any("[focus-year-gate-guard]" in e for e in cm.check_focus_year_gate_guard(m)))
            self.assertEqual(len(cm.check_act2_no_ger_singleton(m)), 2)

    def test_v301_version_parity_docs_and_ger_receipt(self) -> None:
        import hashlib
        import build_standalone_release as bsr

        repo = Path(__file__).resolve().parent.parent
        self.assertEqual(bsr.VERSION, "4.9.1")
        self.assertIn('version="4.9.1"', (repo / "mod/descriptor.mod").read_text(encoding="utf-8"))
        reg = json.loads((repo / "tools/tag_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(reg["mod_version"], "v4.9.1")
        cred = (repo / "docs/HISTORICAL_PHOTO_CREDITS.txt").read_text(encoding="utf-8")
        self.assertIn("## Current Release Status (`v4.9.1`)", cred)
        self.assertIn("303,156", cred)
        self.assertIn("draw_flags.py", cred)
        hooks = (repo / "docs/DH_hooks.md").read_text(encoding="utf-8")
        for tok in ("Patch 36", "Patch 37", "Patch 38", "Patch 39", "Patch 40", "Patch 41", "DHGE_TELEMETRY_EASTFRONT", "DHGE_TELEMETRY_OPS", "DHGE_FOCUS_DONE"):
            self.assertIn(tok, hooks)
        for rel in self.ACTIVE_VERSION_YMLS:
            raw = (repo / rel).read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), f"Missing UTF-8 BOM: {rel}")
            t = raw[3:].decode("utf-8")
            self.assertIn("v4.9.1", t, f"Missing v4.9.1: {rel}")
            self.assertNotIn("v3.0.0", t, f"Stale v3.0.0: {rel}")

        rec = json.loads((repo / "baseline/ai_plan_build_receipt.json").read_text(encoding="utf-8"))
        self.assertEqual(rec["patch_count"], 30)
        ger_sha = hashlib.sha256((repo / "mod/common/ai_strategy_plans/GER.txt").read_bytes()).hexdigest()
        self.assertEqual(ger_sha, rec["output_sha256"].lower())


class TestV302LiveFixGates(unittest.TestCase):
    """v3.0.2 live-fix integration gates: telemetry double-timestamp fix, on_actions AST guard,
    Ach #57 & SE #80 limited_ww3 fix, 7 Wikimedia Commons governor portraits, GER schwere Panzer-Abteilung,
    on_declare_war/on_nuke_drop hooks, historical gates (Anton/SE41/SE44/ITA/LBA), annexation & Baltic gates,
    Patch 38 upgrade & telemetry throttle, SOV_Generals_Promotions tag=SOV, Patches 42-56 idempotency, and 3.0.2 parity."""

    V302_GOVERNOR_PORTRAITS: tuple[tuple[str, int, str, str], ...] = (
        ("gfx/leaders/SUD/SUD_John_Maffey.png", 47907, "ad13979ed3225db0b50bcd1bd1190fec9c9b06c1f6f1f3f53c593c1c2129568c", "sud_john_maffey"),
        ("gfx/leaders/SUD/SUD_Stewart_Symes.png", 48365, "2d3b1651600e7f47911d3e0a2392e12b34091b1e061d3d07209860af648bb3da", "sud_stewart_symes"),
        ("gfx/leaders/PAL/PAL_Arthur_Wauchope.png", 52625, "8353a94fc297ca587951c9cecfd1300ca1f1853656cce020230dff4c3b9b5274", "pal_arthur_wauchope"),
        ("gfx/leaders/NGA/NGA_Donald_Cameron.png", 40875, "9ed2ff2ef3f4bea50ce9cdebf8a6ba3c31741db132c167846364c71844605065", "nga_donald_cameron"),
        ("gfx/leaders/RIF/RIF_Luciano_Lopez_Ferrer.png", 64881, "d40aeb746498ad6ab6a90a503dfde4b9be4aa0217b646f431dde943b96b3a4e9", "rif_luciano_lopez_ferrer"),
        ("gfx/leaders/RIF/RIF_Juan_Moles.png", 63634, "7f0c7d035cdcbab573408f14512e7fcbb3bfef2a9834b6bf8b4bb98173a5dd73", "rif_juan_moles"),
        ("gfx/leaders/AOF/AOF_Jules_Brevie.png", 54764, "45456a7d769709fcda499b96c487c8cc4d7cdd35c9de978109af64401e46716f", "aof_jules_brevie"),
    )

    ACTIVE_VERSION_YMLS: tuple[str, ...] = (
        "mod/localisation/english/DHGE_cosmetic_l_english.yml",
        "mod/localisation/english/DHGE_redux_ui_l_english.yml",
        "mod/localisation/english/DHGE_startup_l_english.yml",
        "mod/localisation/english/replace/zzz_DHGE_frontend_replace_l_english.yml",
        "mod/localisation/simp_chinese/DHGE_cosmetic_l_simp_chinese.yml",
        "mod/localisation/simp_chinese/DHGE_redux_ui_l_simp_chinese.yml",
        "mod/localisation/simp_chinese/DHGE_startup_l_simp_chinese.yml",
        "mod/localisation/simp_chinese/replace/zzz_DHGE_frontend_replace_l_simp_chinese.yml",
    )

    def test_v302_parse_live_telemetry_double_timestamps(self) -> None:
        import parse_live_telemetry as plt

        res = plt.strip_log_prefixes(
            "[05:04:46][1941.09.29.01]: [05:04:49][1941.10.01.01]: DHGE_SE_FIRED id=41"
        )
        self.assertEqual(res, ("1941.10.01.01", "DHGE_SE_FIRED id=41"))
        res3 = plt.strip_log_prefixes(
            "[01:00:00][1940.01.01.01]: [01:00:01][1940.01.02.01]: [01:00:02][1940.01.03.01]: DHGE_NUKE_DROP actor=USA state=529"
        )
        self.assertEqual(res3, ("1940.01.03.01", "DHGE_NUKE_DROP actor=USA state=529"))
        self.assertIsNone(plt.strip_log_prefixes("unprefixed text"))

        with tempfile.TemporaryDirectory() as td:
            gl = Path(td) / "game.log"
            gl.write_text(
                "[05:04:46][1941.09.29.01]: [05:04:49][1941.10.01.01]: DHGE_SE_FIRED id=41\n"
                "[04:17:05][1933.01.16.01]: [04:17:05][1933.01.16.01]: DHGE_CAPITULATION loser=XIK winner=SCP\n"
                "[06:00:00][1941.06.22.01]: [06:00:00][1941.06.22.01]: DHGE_DECLARE_WAR initiator=GER target=SOV\n"
                "[06:01:00][1941.07.25.01]: DHGE_RK_CREATED tag=ROS\n"
                "[06:02:00][1938.05.01.01]: DHGE_N4A_SPAWN state=613\n"
                "[06:03:00][1942.08.15.01]: DHGE_AI_TPL_GER stage=H1\n"
                "[06:04:00][1943.09.08.01]: DHGE_ITA_ARMISTICE\n"
                "[06:05:00][1936.08.01.01]: DHGE_SCW_PHASE phase=1\n"
                "[06:06:00][1938.01.01.01]: DHGE_COLLAB_CREATED tag=WJW\n"
                "[06:07:00][1945.08.06.01]: DHGE_NUKE_DROP actor=USA state=529\n",
                encoding="utf-8",
            )
            parsed = plt.parse_game_log(gl)
            self.assertEqual(parsed["super_events"], [("1941.10.01", "41")])
            self.assertEqual(len(parsed["capitulations"]), 1)
            self.assertEqual(parsed["capitulations"][0]["loser"], "XIK")
            for pfx in (
                "DHGE_DECLARE_WAR",
                "DHGE_NUKE_DROP",
                "DHGE_RK_CREATED",
                "DHGE_N4A_",
                "DHGE_AI_TPL_GER",
                "DHGE_ITA_ARMISTICE",
                "DHGE_SCW_PHASE",
                "DHGE_COLLAB_CREATED",
            ):
                self.assertEqual(parsed["v302_markers"][pfx], 1, f"Missing marker count for {pfx}")

        repo = Path(__file__).resolve().parent.parent
        live_gl = repo / "tests/runs/20261207_v301_live/logs_final/game.log"
        if live_gl.is_file():
            live = plt.parse_game_log(live_gl)
            self.assertEqual(len(live["super_events"]), 14)
            self.assertEqual(len(live["capitulations"]), 47)

    def test_v302_on_actions_zero_root_or_ally_and_ast_guard(self) -> None:
        import check_mod as cm

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"
        for fp in sorted((mod / "common/on_actions").glob("*.txt")):
            nc = "\n".join(
                ln.split("#", 1)[0]
                for ln in fp.read_text(encoding="utf-8-sig").splitlines()
            )
            self.assertNotIn(
                "is_controlled_by_ROOT_or_ally",
                nc,
                f"Active is_controlled_by_ROOT_or_ally found in {fp.name}",
            )
        self.assertEqual(cm.check_on_monthly_no_root_or_ally_inside_tag(mod), [])
        self.assertEqual(cm.check_act2_no_ger_singleton(mod), [])

        with tempfile.TemporaryDirectory() as td:
            m = Path(td)
            (m / "common/on_actions").mkdir(parents=True)
            (m / "common/on_actions/DHGE_bad_oa.txt").write_text(
                "on_actions = {\n"
                "\ton_monthly = {\n"
                "\t\teffect = {\n"
                "\t\t\tJAP = { if = { limit = { 608 = { is_controlled_by_ROOT_or_ally = yes } } } }\n"
                "\t\t}\n"
                "\t}\n"
                "\ton_peace = {\n"
                "\t\teffect = {\n"
                "\t\t\tCHI = { if = { limit = { 613 = { is_controlled_by_ROOT_or_ally = yes } } } }\n"
                "\t\t}\n"
                "\t}\n"
                "}\n",
                encoding="utf-8",
            )
            errs = cm.check_on_monthly_no_root_or_ally_inside_tag(m)
            self.assertEqual(len(errs), 2)
            self.assertTrue(all("[on-monthly-no-root-or-ally-inside-tag]" in e for e in errs))

    def test_v302_ach57_and_se80_no_limited_ww3_flag(self) -> None:
        repo = Path(__file__).resolve().parent.parent
        ach = (repo / "mod/common/scripted_effects/DHGE_v300_ach_effects.txt").read_text(encoding="utf-8-sig")
        se = (repo / "mod/common/on_actions/DHGE_v300_superevents_on_actions.txt").read_text(encoding="utf-8-sig")
        ach_nc = "\n".join(ln.split("#", 1)[0] for ln in ach.splitlines())
        se_nc = "\n".join(ln.split("#", 1)[0] for ln in se.splitlines())
        self.assertNotIn("DHGE_limited_ww3_active", ach_nc)
        self.assertNotIn("DHGE_limited_ww3_active", se_nc)

    def test_v302_colonial_governor_portraits_and_overlay_exemption(self) -> None:
        import hashlib
        import check_mod as cm

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"
        gfx_txt = (mod / "interface/DHGE_v302_colonial_governors.gfx").read_text(encoding="utf-8-sig")
        approved_fp = repo / "work/visual_redo_20261204/qa/approved.json"
        approved_paths: set[str] = set()
        if approved_fp.is_file():
            ap = json.loads(approved_fp.read_text(encoding="utf-8"))
            approved_paths = {e["path"].replace("\\", "/").lower() for e in ap.get("approved", []) if isinstance(e, dict) and "path" in e}

        for rel, exp_bytes, exp_sha, stem in self.V302_GOVERNOR_PORTRAITS:
            fp = mod / rel
            self.assertTrue(fp.is_file(), f"Missing governor portrait: {rel}")
            data = fp.read_bytes()
            self.assertEqual(len(data), exp_bytes, f"Byte size mismatch for {rel}")
            self.assertEqual(hashlib.sha256(data).hexdigest(), exp_sha, f"SHA-256 mismatch for {rel}")
            self.assertNotIn(rel.lower(), approved_paths, f"Collision with approved.json: {rel}")
            self.assertIn(rel, gfx_txt, f"Unregistered portrait in DHGE_v302_colonial_governors.gfx: {rel}")
            self.assertTrue(
                cm.is_standalone_dhge_overlay_path(rel.lower(), set()),
                f"Portrait stem '{stem}' not exempted in is_standalone_dhge_overlay_path",
            )

    def test_v302_ger_heavy_tank_battalion_hooks_and_historical_gates(self) -> None:
        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        # 5. schwere Panzer-Abteilung + division_cap = 13 + heavy_armor
        tpl_ger = (mod / "common/ai_templates/DHGE_ai_templates_ger.txt").read_text(encoding="utf-8-sig")
        tpl_oa = (mod / "common/on_actions/DHGE_ai_templates_on_actions.txt").read_text(encoding="utf-8-sig")
        self.assertIn("DHGE_GER_Schwere_PzAbt", tpl_ger)
        self.assertIn("heavy_armor = 2", tpl_ger)
        self.assertIn('name = "schwere Panzer-Abteilung"', tpl_oa)
        self.assertIn("division_cap = 13", tpl_oa)

        # 6. on_declare_war (DHGE_DECLARE_WAR) & on_nuke_drop (DHGE_NUKE_DROP)
        aw_oa = (mod / "common/on_actions/DHGE_v302_autowar_sov_on_actions.txt").read_text(encoding="utf-8-sig")
        self.assertIn("on_declare_war", aw_oa)
        self.assertIn("DHGE_DECLARE_WAR", aw_oa)
        se_oa = (mod / "common/on_actions/DHGE_v290_superevents_on_actions.txt").read_text(encoding="utf-8-sig")
        self.assertIn("on_nuke_drop", se_oa)
        self.assertIn("DHGE_NUKE_DROP", se_oa)

        # 7. Case Anton (1942.11.1), SE #41 (1942.11.19), SE #44 (1945.7.1), ITA armistice white_peace, LBA autonomy lock
        exp_dec = (mod / "common/decisions/DHGE_v301_ger_exploit_decisions.txt").read_text(encoding="utf-8-sig")
        self.assertIn("date > 1942.11.1", exp_dec)
        self.assertIn("1942.11.19", se_oa)
        self.assertIn("date > 1945.7.1", se_oa)
        ita_ev = (mod / "events/DHGE_ita_v13_events.txt").read_text(encoding="utf-8-sig")
        self.assertIn("white_peace = ENG", ita_ev)
        self.assertIn("white_peace = USA", ita_ev)
        col_oa = (mod / "common/on_actions/DHGE_v220_colonial_on_actions.txt").read_text(encoding="utf-8-sig")
        self.assertIn("DHGE_autonomy_locked", col_oa)

        # 8. DHGE_annexations_decisions.txt pre-surrender & Baltic Ultimatum gates + unowned autonomy/FIN/SIA/nuke fixes
        annex = (mod / "common/decisions/DHGE_annexations_decisions.txt").read_text(encoding="utf-8-sig")
        self.assertIn("has_capitulated", annex)
        self.assertIn("DHGE_act2_active", annex)
        for baltic_tag in ("EST", "LAT", "LIT"):
            self.assertIn(baltic_tag, annex)
        for auto_rel in (
            "common/autonomous_states/00_GER_Reichskommissariat.txt",
            "common/autonomous_states/00_GER_Reichsprotectorate.txt",
            "common/autonomous_states/01_GER_Militarverwaltung.txt",
        ):
            atxt = (mod / auto_rel).read_text(encoding="utf-8-sig")
            self.assertIn("can_decline_call_to_war = yes", atxt, auto_rel)
            self.assertNotIn("can_decline_call_to_war = no", atxt, auto_rel)
        fin_ev = (mod / "events/DHGE_finland_events.txt").read_text(encoding="utf-8-sig")
        self.assertIn("DHGE_FIN_cobelligerent", fin_ev)
        nuke_tech = (mod / "common/technologies/Rocketry_And_Nuclear.txt").read_text(encoding="utf-8-sig")
        self.assertIn('date < "1945.1.1"', nuke_tech)

    def test_v302_patch38_upgrade_and_sov_promotions_tag(self) -> None:
        import dh_base_patch_specs as specs
        import hash_baseline as hb

        self.assertIn("common/decisions/ger_decisions.txt", hb.BASE_PATCHED_KEY_FILES)
        self.assertIn("common/decisions/_occupation_ger_decisions.txt", hb.BASE_PATCHED_KEY_FILES)

        # Synthetic legacy v3.0.1 --preserve-base upgrade test for Patch 38 + Patch 42
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            eff = tmp / "common/scripted_effects/operation_strat_effects.txt"
            eff.parent.mkdir(parents=True, exist_ok=True)
            eff.write_text(
                f"update_operation_ai = {{\n\t{specs.V301_SPY_OPS_MARKER_EFF}\n"
                + "".join(f"\tadd_to_temp_array = {{ operation_types = token:{tok} }}\n" for tok in specs.V301_SPY_SYNC_TOKENS)
                + "\t\t\tif = {\n"
                "\t\t\t\tlimit = { check_expr = { value = v greater_than = 0 } }\n"
                "\t\t\t\tset_variable = { generic_operation_type_to_run = operation_types^i } # used in ai strat generic_operation_ai\n"
                '\t\t\t\tlog = "DHGE_TELEMETRY_OPS actor=[THIS.GetTag] target=[?generic_operation_target.GetTag] op=[?generic_operation_type_to_run.GetTokenKey] ops=[?num_of_operatives|0] date=[GetDateText]"\n'
                "\t\t\t}\n}\n",
                encoding="utf-8",
            )
            strat = tmp / "common/ai_strategy/_Operation_Strategies.txt"
            strat.parent.mkdir(parents=True, exist_ok=True)
            strat.write_text(
                f"enable_operative_missions = {{}}\n{specs.V301_SPY_OPS_MARKER_STRAT}\n"
                "DHGE_v301_major_prewar_operative_missions = {\n"
                "\tenable = { is_major = yes }\n"
                "\tai_strategy = {\n\t\ttype = operative_mission\n\t\tmission = boost_ideology\n\t\tvalue = 60\n\t}\n"
                "\tai_strategy = {\n\t\ttype = operative_mission\n\t\tmission = propaganda\n\t\tvalue = 80\n\t}\n"
                "}\n",
                encoding="utf-8",
            )
            sov = tmp / "events/SOV_events.txt"
            sov.parent.mkdir(parents=True, exist_ok=True)
            sov.write_bytes(
                b"\xef\xbb\xbfcountry_event = {\r\n\tid = SOV_Generals_Promotions.7\r\n\ttrigger = {\r\n\t\toriginal_tag = SOV\r\n\t}\r\n"
                b"\timmediate = {\r\n\t\t\tSOV_Konstantin_Rokossovsky = {\r\n\t\t\t\tset_character_flag = corps_commander_unlocked\r\n\t\t\t}\r\n\t}\r\n}\r\n"
            )
            self.assertEqual(specs.apply_all_base_patches(tmp), 2)
            self.assertEqual(specs.apply_all_base_patches(tmp), 0)
            self.assertEqual(specs.verify_all_base_patches(tmp), [])
            s_txt = specs._strip_comments(strat.read_text(encoding="utf-8"))
            self.assertNotIn("mission = boost_ideology", s_txt)
            self.assertNotIn("mission = propaganda", s_txt)
            self.assertIn("mission = quiet_network", s_txt)
            self.assertIn("mission = control_trade", s_txt)
            e_txt = eff.read_text(encoding="utf-8")
            self.assertIn("DHGE_TELEMETRY_OPS", e_txt)
            self.assertIn("DHGE_ops_log_cd", e_txt)
            sov_mod_txt = (Path(__file__).resolve().parent.parent / "mod/events/SOV_events.txt").read_text(encoding="utf-8")
            sov7_blk = sov_mod_txt.split("id = SOV_Generals_Promotions.7", 1)[1].split("country_event = {", 1)[0]
            self.assertIn("tag = SOV", sov7_blk)
            self.assertNotIn("original_tag = SOV", sov7_blk)
            self.assertIn("has_character = SOV_Konstantin_Rokossovsky", sov7_blk)

        repo = Path(__file__).resolve().parent.parent
        sa = repo / "release_standalone/ShatteredDawn"
        if sa.is_dir():
            self.assertEqual(specs.verify_all_base_patches(sa), [])

    def test_v302_version_parity_and_docs(self) -> None:
        import build_standalone_release as bsr

        repo = Path(__file__).resolve().parent.parent
        self.assertEqual(bsr.VERSION, "4.9.1")
        self.assertIn('version="4.9.1"', (repo / "mod/descriptor.mod").read_text(encoding="utf-8"))
        reg = json.loads((repo / "tools/tag_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(reg["mod_version"], "v4.9.1")
        cred = (repo / "docs/HISTORICAL_PHOTO_CREDITS.txt").read_text(encoding="utf-8")
        self.assertIn("## Current Release Status (`v4.9.1`)", cred)
        self.assertIn("373,051 B", cred)
        self.assertIn("File:Lord Rugby.jpg", cred)
        hooks = (repo / "docs/DH_hooks.md").read_text(encoding="utf-8")
        for tok in ("Patch 42", "Patch 48", "Patch 53", "Patch 56", "DHGE_ops_log_cd", "on-monthly-no-root-or-ally-inside-tag"):
            self.assertIn(tok, hooks)
        for rel in self.ACTIVE_VERSION_YMLS:
            raw = (repo / rel).read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), f"Missing UTF-8 BOM: {rel}")
            t = raw[3:].decode("utf-8")
            self.assertIn("v4.9.1", t, f"Missing v4.9.1: {rel}")
            self.assertNotIn("v3.0.1", t, f"Stale v3.0.1: {rel}")


class TestV303LiveFixGates(unittest.TestCase):
    """v3.0.3 live-fix integration gates: 436 static tags (N4A/PHC/BRC/MBF), Patch 31 visible=no,
    Patches 57-70 (Danish Straits, Vichy 11-colony neutrality & MBF, RK occ laws/logs, VIN clean peace,
    SOV-POL/ITA-GRE timing, _DH_Production_Air stray enable, 28 runtime error.log fixes),
    Weserubung/template names, collab/N4A gates, div caps, frozen GER_focus.txt, and 3.0.3 parity."""

    V303_NEW_TAGS = ("BRC", "MBF", "N4A", "PHC")
    FROZEN_GER_FOCUS_SHA256 = "8992827f8b48219207c1b9c5048ee4e100aa2fbe6be055d87741618d8b14a8f1"

    def test_v303_tag_registry_436_and_flags(self) -> None:
        import re

        repo = Path(__file__).resolve().parent.parent
        reg = json.loads((repo / "tools/tag_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(reg["mod_version"], "v4.9.1")
        s = reg["summary"]
        self.assertEqual(s["dhge_v303_static"], 4)
        self.assertEqual(s["active_static_total"], 436)
        self.assertEqual(s["total_unique_3char_codes_registered"], 522)
        self.assertEqual(s["collisions"], 0)
        st = reg["static_tags"]
        active = [k for k, v in st.items() if v.get("status") == "active"]
        self.assertEqual(len(active), 436)
        for code in self.V303_NEW_TAGS:
            self.assertIn(code, st)
            self.assertEqual(st[code]["status"], "active")
            self.assertEqual(st[code]["source"], "dhge_v303")
            self.assertEqual(st[code]["states_1933"], 0)
            for sub in ("", "medium", "small"):
                fp = repo / "mod/gfx/flags" / sub / f"{code}.tga"
                self.assertTrue(fp.is_file(), f"Missing flag: {fp}")
        for sub in ("", "medium", "small"):
            self.assertTrue((repo / "mod/gfx/flags" / sub / "MBF_fascist.tga").is_file())
        colors_txt = (repo / "mod/common/countries/colors.txt").read_text(encoding="utf-8")
        color_tags = re.findall(r"(?m)^([A-Z0-9]{3})\s*=\s*\{", colors_txt)
        self.assertEqual(len(color_tags), len(set(color_tags)))
        for code in self.V303_NEW_TAGS:
            self.assertIn(code, color_tags)

    def test_v303_recall_volunteers_and_danish_straits_in_sa(self) -> None:
        import re
        import dh_base_patch_specs as specs

        repo = Path(__file__).resolve().parent.parent
        sa = repo / "release_standalone/ShatteredDawn"
        if not sa.is_dir():
            self.skipTest("release_standalone/ShatteredDawn absent")
        rec_fp = sa / "common/scripted_diplomatic_actions/recall_volunteers_diplomatic_action.txt"
        rec_nc = specs._strip_comments(rec_fp.read_text(encoding="utf-8"))
        self.assertRegex(rec_nc, r"\ballowed\s*=\s*\{\s*always\s*=\s*no\s*\}")
        self.assertRegex(rec_nc, r"\bvisible\s*=\s*\{\s*always\s*=\s*no\s*\}")

        adj_fp = sa / "map/adjacency_rules.txt"
        adj_nc = specs._strip_comments(adj_fp.read_text(encoding="utf-8"))
        self.assertGreaterEqual(adj_nc.count("is_subject = yes"), 2)
        self.assertGreaterEqual(adj_nc.count("DHGE_den_protectorate"), 2)
        self.assertGreaterEqual(adj_nc.count("GER = {"), 2)

    def test_v303_weserubung_guard_and_zero_raw_ai_template_names(self) -> None:
        repo = Path(__file__).resolve().parent.parent
        oa = (repo / "mod/common/on_actions/DHGE_ai_templates_on_actions.txt").read_text(encoding="utf-8")
        idx = oa.find("DHGE_AI_WESER_SAFETY_LAUNCH")
        self.assertNotEqual(idx, -1)
        window = oa[max(0, idx - 2500) : idx + 1500]
        for tok in (
            "DHGE_den_protectorate",
            "Denmark_Surrenders_Early",
            "DEN_Samarbejdspolitikken",
            "is_subject_of = GER",
        ):
            self.assertIn(tok, window)
        raw_hits = [
            (i, ln.strip())
            for i, ln in enumerate(oa.splitlines(), 1)
            if '"DHGE_AI_' in ln and not ln.lstrip().startswith("#") and "log =" not in ln
        ]
        self.assertEqual(raw_hits, [], f"Player-visible DHGE_AI_* template names remain: {raw_hits[:5]}")
        self.assertEqual(oa.count("DHGE_AI_TPL_ERA"), 25)

    def test_v303_vin_clean_peace_in_mod_and_sa(self) -> None:
        import dh_base_patch_specs as specs

        repo = Path(__file__).resolve().parent.parent
        jl = (repo / "mod/events/DHGE_jap_landing_fallback_events.txt").read_text(encoding="utf-8")
        sp_mod = specs._locate_event_span(jl, "DHGE_jap_land.11")
        self.assertIsNotNone(sp_mod)
        blk_mod = specs._strip_comments(jl[sp_mod[0] : sp_mod[1] + 1])
        self.assertIn("end_wars = yes", blk_mod)
        self.assertIn("leave_faction = yes", blk_mod)
        self.assertIn("white_peace = VIN", blk_mod)

        sa_jap = repo / "release_standalone/ShatteredDawn/events/JAP_events.txt"
        if sa_jap.is_file():
            jt = sa_jap.read_text(encoding="utf-8")
            sp_sa = specs._locate_event_span(jt, "JAP_Indochina.2")
            self.assertIsNotNone(sp_sa)
            blk_sa = specs._strip_comments(jt[sp_sa[0] : sp_sa[1] + 1])
            self.assertIn("end_wars = yes", blk_sa)
            self.assertIn("leave_faction = yes", blk_sa)
            self.assertIn("white_peace = VIN", blk_sa)

    def test_v303_china_collab_and_n4a_gates(self) -> None:
        import dh_base_patch_specs as specs

        repo = Path(__file__).resolve().parent.parent
        cc = (repo / "mod/events/DHGE_china_collab_events.txt").read_text(encoding="utf-8")
        sp19 = specs._locate_event_span(cc, "DHGE_china_collab.19")
        self.assertIsNotNone(sp19)
        self.assertIn("date > 1940.3.15", specs._strip_comments(cc[sp19[0] : sp19[1] + 1]))
        self.assertIn("transfer_state_to = PHC", cc)
        self.assertIn("transfer_state_to = BRC", cc)
        self.assertIn("DHGE_PMC_ESTABLISHED", cc)
        self.assertIn("DHGE_COLLAB_CREATED", cc)

        n4a = (repo / "mod/events/DHGE_v302_n4a_events.txt").read_text(encoding="utf-8")
        sp2 = specs._locate_event_span(n4a, "DHGE_v302_n4a.2")
        self.assertIsNotNone(sp2)
        b2 = specs._strip_comments(n4a[sp2[0] : sp2[1] + 1])
        self.assertIn("749", b2)
        self.assertNotIn("622 = {", b2)
        self.assertIn("N4A", b2)
        sp6 = specs._locate_event_span(n4a, "DHGE_v302_n4a.6")
        self.assertIsNotNone(sp6)
        b6 = specs._strip_comments(n4a[sp6[0] : sp6[1] + 1])
        self.assertIn("has_global_flag = DHGE_n4a_wannan_done", b6)

    def test_v303_fra_vichy_mbf_div_caps_air_and_frozen_ger_focus(self) -> None:
        import re
        import dh_base_patch_specs as specs

        repo = Path(__file__).resolve().parent.parent
        sa = repo / "release_standalone/ShatteredDawn"
        if sa.is_dir():
            fra = (sa / "events/FRA_events.txt").read_text(encoding="utf-8")
            sp = specs._locate_event_span(fra, "FRA_Capitulation_of_France.2")
            self.assertIsNotNone(sp)
            blk = specs._strip_comments(fra[sp[0] : sp[1] + 1])
            for tok in (
                "DHGE_VICHY_COLONIES_NEUTRALIZED",
                "state = 28",
                "state = 1169",
                "transfer_state_to = GER",
                "transfer_state_to = MBF",
                "AUTONOMY_Militarverwaltung",
                "DHGE_RK_CREATED tag=MBF",
            ):
                self.assertIn(tok, blk)

            air = specs._strip_comments((sa / "common/ai_strategy/_DH_Production_Air.txt").read_text(encoding="utf-8"))
            m = re.search(r"(?m)^GENERIC_Factory_Balance_1\s*=\s*\{", air)
            self.assertIsNotNone(m)
            end = specs._find_matching_brace(air, air.index("{", m.start()))
            self.assertNotRegex(air[m.start() : end + 1], r"\benable\s*=\s*\{\s*always\s*=\s*yes\s*\}")

            self.assertEqual(specs.verify_all_base_patches(sa), [])

        caps = (repo / "mod/common/ai_strategy/DHGE_v280_perf_div_caps.txt").read_text(encoding="utf-8")
        for tok in (
            "num_divisions > 108",
            "num_divisions > 255",
            "num_divisions > 325",
            "num_divisions > 285",
            "original_tag = MBF",
            "original_tag = PHC",
            "original_tag = BRC",
            "DHGE_v303_perf_cap_N4A",
        ):
            self.assertIn(tok, caps)

        import check_mod as cm
        self.assertEqual(cm.check_override_focus_id_xref_guard(repo / "mod"), [])

    def test_v303_version_telemetry_and_docs(self) -> None:
        import build_standalone_release as bsr
        import parse_live_telemetry as plt

        repo = Path(__file__).resolve().parent.parent
        self.assertEqual(bsr.VERSION, "4.9.1")
        self.assertIn('version="4.9.1"', (repo / "mod/descriptor.mod").read_text(encoding="utf-8"))
        hooks = (repo / "docs/DH_hooks.md").read_text(encoding="utf-8")
        for tok in ("Patch 31", "Patch 57", "Patch 60", "Patch 65", "Patch 68", "Patch 70", "Patch 71"):
            self.assertIn(tok, hooks)
        for pfx in (
            "DHGE_NONBELLIG",
            "DHGE_AI_TPL_ERA",
            "DHGE_PMC_ESTABLISHED",
            "DHGE_JAP_GER_FRATRICIDE_FIXED",
            "DHGE_FIN_CONTINUATION_WAR",
            "DHGE_TRIPARTITE_WAR_USA",
            "DHGE_FFL_AEF_RALLIED",
            "DHGE_VICHY_DAKAR",
            "DHGE_FFL_GABON",
            "DHGE_FFL_LEVANT",
            "DHGE_ALLIES_MADAGASCAR",
            "DHGE_ALLIES_TORCH_RALLY",
            "DHGE_RK_UPGRADED",
            "DHGE_GER_HIST_LAW",
        ):
            self.assertIn(pfx, plt._V302_TELEMETRY_PREFIXES)


class TestV304LiveFixGates(unittest.TestCase):
    """v3.0.4 live-fix & strategic feature gates from 20261207_v303_live."""

    FROZEN_GER_FOCUS_SHA256 = "8992827f8b48219207c1b9c5048ee4e100aa2fbe6be055d87741618d8b14a8f1"

    def test_v304_eastfront_mutex_and_ita_air_unblocked(self) -> None:
        repo = Path(__file__).resolve().parent.parent
        eu_oa = (repo / "mod/common/on_actions/DHGE_v301_europe_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("NOT = { has_idea = DHGE_v301_ger_phase1_barbarossa_blitz }", eu_oa)
        self.assertIn("reason=bitter_peace", eu_oa)
        self.assertIn("DHGE_v304_allies_el_alamein_hold_ai", eu_oa)
        self.assertIn("DHGE_v304_allies_torch_foothold_ai", eu_oa)

        med_ai = (repo / "mod/common/ai_strategy/DHGE_v302_eastfront_med_ai.txt").read_text(encoding="utf-8")
        idx = med_ai.index("DHGE_v303_ITA_Ground_Rebalance")
        blk = med_ai[idx : med_ai.index("DHGE_v303_ITA_Air_Soft_Cap")]
        self.assertNotIn("air_factory_balance value = -35", blk)
        self.assertIn("DHGE_v304_Allies_Torch_Defense", med_ai)

    def test_v304_puppet_forced_white_peace_removed(self) -> None:
        repo = Path(__file__).resolve().parent.parent
        sov_oa = (repo / "mod/common/on_actions/DHGE_v302_autowar_sov_on_actions.txt").read_text(encoding="utf-8")
        self.assertNotIn("white_peace = PBM", sov_oa)
        eu_oa = (repo / "mod/common/on_actions/DHGE_v301_europe_on_actions.txt").read_text(encoding="utf-8")
        self.assertNotIn("actor=DEN target=ENG", eu_oa)
        self.assertNotIn("actor=DEN target=SOV", eu_oa)
        asia_oa = (repo / "mod/common/on_actions/DHGE_v301_asia_on_actions.txt").read_text(encoding="utf-8")
        self.assertNotIn("NYO = { white_peace =", asia_oa)
        no_aw = (repo / "mod/common/ai_strategy/DHGE_v301_no_autowar.txt").read_text(encoding="utf-8")
        self.assertNotIn("DHGE_v301_GER_Dont_Call_Occ_Admins", no_aw)
        self.assertNotIn("DHGE_v301_Overlords_Skip_Micro_Colony_Calls", no_aw)

    def test_v304_jap_mongolia_wuhan_brc_and_nac(self) -> None:
        repo = Path(__file__).resolve().parent.parent
        ea = (repo / "mod/common/ai_strategy/DHGE_ai_theaters_east_asia.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_v304_JAP_Outer_Mongolia_No_Stack", ea)
        self.assertIn("DHGE_v304_JAP_Wuhan_1938_Campaign", ea)
        sn_idx = ea.index("DHGE_AI_JAP_Stance_Strike_North")
        self.assertIn("has_completed_focus = DHGE_JAP_kantokuen_siberia", ea[sn_idx : sn_idx + 400])

        asia_oa = (repo / "mod/common/on_actions/DHGE_v301_asia_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_NW_WARLORD_RALLY", asia_oa)
        cc = (repo / "mod/events/DHGE_china_collab_events.txt").read_text(encoding="utf-8")
        self.assertIn("288 = { CONTROLLER = { OR = { tag = JAP is_subject_of = JAP is_in_faction_with = JAP } } }", cc)
        self.assertIn("Nanjing Peace Preservation Corps", cc)

    def test_v304_naval_mideast_act2_scenarios_and_orphan_cleanup(self) -> None:
        repo = Path(__file__).resolve().parent.parent
        act2_oa = (repo / "mod/common/on_actions/DHGE_act2_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("id = DHGE_act2.8", act2_oa)
        self.assertIn("id = DHGE_act2.9", act2_oa)
        eff = (repo / "mod/common/scripted_effects/DHGE_act2_setup_effects.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_act2_setup_stalemate_effect", eff)
        self.assertIn("DHGE_act2_setup_red_europe_effect", eff)
        self.assertIn("capital_scope = { is_on_continent = europe }", eff)
        import dh_base_patch_specs as specs
        oa = specs._strip_comments((repo / "mod/common/on_actions/DHGE_v304_on_actions.txt").read_text(encoding="utf-8"))
        self.assertNotIn("is_controlled_by_ROOT_or_ally", oa)
        for tok in ("DHGE_v304_strat.1", "DHGE_v304_strat.2", "DHGE_v304_strat.4", "DHGE_ORPHAN_TAG_CLEANUP"):
            self.assertIn(tok, oa)

    def test_v304_ui_portraits_mtth_texticon_and_patch71(self) -> None:
        import dh_base_patch_specs as specs

        repo = Path(__file__).resolve().parent.parent
        hog = (repo / "mod/interface/DHGE_hog_and_warend.gui").read_text(encoding="utf-8")
        self.assertNotIn("DHGE_hog_badge_window", hog)
        self.assertIn("DHGE_warend_banner_window", hog)
        self.assertNotIn("[Root.leader_", hog)
        tbr = (repo / "mod/interface/DHGE_topbar_resources.gui").read_text(encoding="utf-8")
        self.assertIn("position = { x = 763 y = 74 }", tbr)
        self.assertIn("GFX_unit_rifle_detachment_icon_small", (repo / "mod/interface/DHGE_v240_units.gfx").read_text(encoding="utf-8"))
        mtth = (repo / "mod/common/mtth/DHGE_v304_war_room_mtth.txt").read_text(encoding="utf-8")
        for opt in ("1", "2", "3"):
            self.assertIn(f"war_room_event_ai_factor_event_42_option_{opt}", mtth)
        self.assertIn("GFX_P_FLA_Staf_de_Clercq_0", (repo / "mod/common/characters/DHGE_bel_characters.txt").read_text(encoding="utf-8"))
        self.assertIn("GFX_P_AJC_Yang_Jingyu_0", (repo / "mod/common/characters/DHGE_naj_characters.txt").read_text(encoding="utf-8"))
        self.assertIn("GFX_P_GWS_Su_Xiwen_0", (repo / "mod/common/characters/DHGE_china_collab_characters.txt").read_text(encoding="utf-8"))

        sa = repo / "release_standalone/ShatteredDawn"
        if sa.is_dir():
            self.assertEqual(specs._verify_v304_live_runtime_and_portrait_fixes(sa), [])
        import check_mod as cm
        self.assertEqual(cm.check_override_focus_id_xref_guard(repo / "mod"), [])

    def test_v304_telemetry_prefixes_registered(self) -> None:
        import parse_live_telemetry as plt

        for pfx in (
            "DHGE_GER_NAVAL_PIVOT_ACTIVE",
            "DHGE_MIDEAST_BREAKTHROUGH_DETECTED",
            "DHGE_ACT2_SCENARIO",
            "DHGE_ORPHAN_TAG_CLEANUP",
            "DHGE_NW_WARLORD_RALLY",
            "DHGE_CASE_ANTON_MBF_EXPANDED",
            "DHGE_CASE_ANTON_BASE_TRIGGERED",
        ):
            self.assertIn(pfx, plt._V302_TELEMETRY_PREFIXES)



class TestV310Wave0FoundationGates(unittest.TestCase):
    """v3.5.0 Wave-0 foundation: base_patches split, GER_focus unfreeze contract, bridges, UN/shared mounts, 8 rules, pilot & Patches 72-78."""

    def test_v310_base_patches_package_modularized_and_facade_intact(self) -> None:
        import dh_base_patch_specs as specs

        repo = Path(__file__).resolve().parent.parent
        bp = repo / "tools/base_patches"
        for mod_name in (
            "__init__.py",
            "_common.py",
            "core_engine.py",
            "characters_loc.py",
            "germany_europe.py",
            "soviet_med.py",
            "east_asia.py",
            "v310_wave0.py",
            "v310_focus_bridge_map.json",
        ):
            self.assertTrue((bp / mod_name).is_file(), f"Missing tools/base_patches/{mod_name}")
        self.assertTrue(callable(specs.apply_all_base_patches))
        self.assertTrue(callable(specs.verify_all_base_patches))
        self.assertTrue(callable(specs.apply_v310_wave0_patches))
        self.assertTrue(callable(specs.verify_v310_wave0_patches))
        self.assertLess(len((repo / "tools/dh_base_patch_specs.py").read_text(encoding="utf-8").splitlines()), 80)

    def test_v310_ger_focus_unfreeze_receipt_and_xref_guard(self) -> None:
        import check_mod as cm

        repo = Path(__file__).resolve().parent.parent
        or_fp = repo / "baseline/override_receipts.json"
        data = json.loads(or_fp.read_text(encoding="utf-8"))
        ger_meta = data["overrides"]["common/national_focus/GER_focus.txt"]
        self.assertEqual(ger_meta["status"], "unfrozen_contract_guarded")
        self.assertEqual(ger_meta["required_tree_id"], "GER_fascist")
        self.assertGreaterEqual(len(ger_meta["contract_focus_ids"]), 50)
        self.assertEqual(cm.check_override_focus_id_xref_guard(repo / "mod", or_fp), [])

        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            nf = tdp / "common/national_focus"
            nf.mkdir(parents=True)
            (nf / "GER_focus.txt").write_text("focus_tree = { id = GER_fascist focus = { id = GER_Chancellor_Hitler } }\n", encoding="utf-8")
            errs = cm.check_override_focus_id_xref_guard(tdp, or_fp)
            self.assertTrue(any("[focus-id-xref-guard]" in e for e in errs))

    def test_v310_regional_game_rules_and_cnt_routing(self) -> None:
        import re

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"
        plans = (mod / "common/ai_strategy_plans/DHGE_v310_regional_rule_plans.txt").read_text(encoding="utf-8")
        for rule in (
            "DHGE_TUR_PATH", "DHGE_POL_PATH", "DHGE_CAN_PATH", "DHGE_RAJ_PATH",
            "DHGE_BRA_PATH", "DHGE_YUG_PATH", "DHGE_ROM_PATH", "DHGE_FIN_PATH",
        ):
            self.assertIn(f"rule = {rule}", plans)
        self.assertIn("DHGE_preset_historical", plans)
        self.assertIn("DHGE_preset_chaotic", plans)

        # Verify every referenced focus ID in focus_factors exists in mod/common/national_focus
        all_ids: set[str] = set()
        for fp in (mod / "common/national_focus").glob("*.txt"):
            all_ids.update(re.findall(r"^\s*id\s*=\s*([A-Za-z0-9_]+)", fp.read_text(encoding="utf-8-sig"), re.M))
        for blk in re.findall(r"focus_factors\s*=\s*\{([^}]*)\}", plans, re.S):
            for fid in re.findall(r"^\s*([A-Za-z0-9_]+)\s*=", blk, re.M):
                self.assertIn(fid, all_ids, f"Unknown focus ID in DHGE_v310_regional_rule_plans.txt: {fid}")

        nord = (mod / "common/national_focus/DHGE_west_nordic_focus.txt").read_text(encoding="utf-8")
        self.assertNotIn("tag = CNT", nord)
        spa = (mod / "common/national_focus/DHGE_spa_focus.txt").read_text(encoding="utf-8")
        self.assertIn("original_tag = CNT", spa)

    def test_v310_un_and_orphan_shared_trees_mounted(self) -> None:
        repo = Path(__file__).resolve().parent.parent
        nf = repo / "mod/common/national_focus"
        for fn in ("DHGE_usa_focus.txt", "DHGE_eng_focus.txt", "DHGE_fra_focus.txt"):
            self.assertIn("shared_focus = UN_Assemble_the_United_Nations", (nf / fn).read_text(encoding="utf-8"))
        for fn in (
            "DHGE_asia_regional_focus.txt", "DHGE_baltic_shared_focus.txt",
            "DHGE_cee_balkans_focus.txt", "DHGE_latam_focus.txt",
            "DHGE_mena_africa_focus.txt", "DHGE_west_nordic_focus.txt",
            "DHGE_shared_colonial_modules.txt",
        ):
            txt = (nf / fn).read_text(encoding="utf-8")
            self.assertIn("shared_focus = DHGE_MINMIL_modernization_charter", txt)
            self.assertIn("shared_focus = DHGE_FORMEPI_union_proclamation", txt)
        self.assertTrue((repo / "mod/common/decisions/DHGE_v310_wave0_decisions.txt").is_file())

    def test_v310_focus_bridge_map_and_annexation_bridge(self) -> None:
        import re

        repo = Path(__file__).resolve().parent.parent
        bmap = json.loads((repo / "tools/base_patches/v310_focus_bridge_map.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(bmap["semantic_has_completed_focus_bridge"]), 60)
        self.assertEqual(len(bmap["event_complete_base_ids"]), 33)
        all_ids: set[str] = set()
        for fp in (repo / "mod/common/national_focus").glob("*.txt"):
            all_ids.update(re.findall(r"^\s*id\s*=\s*([A-Za-z0-9_]+)", fp.read_text(encoding="utf-8-sig"), re.M))
        for bid, did in bmap["semantic_has_completed_focus_bridge"].items():
            self.assertIn(did, all_ids, f"Bridge target {did} (for {bid}) missing from mod/common/national_focus")
        ann = (repo / "mod/events/DHGE_annexation_europe.txt").read_text(encoding="utf-8")
        self.assertEqual(ann.count("DHGE_SOV_western_buffer_security"), 15)

    def test_v310_advisor_slot_guard_and_hun_spa_term_pilot(self) -> None:
        import re
        import check_mod as cm

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"
        self.assertEqual(cm.check_advisor_slot_and_deactivate_guard(mod), [])
        pilot = "\n".join(
            ln.split("#", 1)[0]
            for ln in (mod / "common/national_focus/DHGE_v310_term_focus_pilot.txt").read_text(encoding="utf-8").splitlines()
        )
        fids = re.findall(r"^\s*id\s*=\s*(DHGE_TERM_[A-Za-z0-9_]+)", pilot, re.M)
        self.assertEqual(len(fids), 32)
        self.assertEqual(pilot.count("cancel_if_invalid = yes"), 32)
        self.assertEqual(pilot.count("continue_if_invalid = no"), 32)
        en = (mod / "localisation/english/DHGE_v310_l_english.yml").read_text(encoding="utf-8-sig")
        cn = (mod / "localisation/simp_chinese/DHGE_v310_l_simp_chinese.yml").read_text(encoding="utf-8-sig")
        for fid in fids:
            self.assertIn(f"{fid}:0", en)
            self.assertIn(f"{fid}:0", cn)

    def test_v310_defines_version_and_wave0_base_patches(self) -> None:
        import build_standalone_release as bsr
        import dh_base_patch_specs as specs

        repo = Path(__file__).resolve().parent.parent
        self.assertEqual(bsr.VERSION, "4.9.1")
        econ = (repo / "mod/common/defines/DHGE_economy_defines.lua").read_text(encoding="utf-8")
        self.assertIn("LOCAL_MANPOWER_ACCESSIBLE_NON_CORE_FACTOR = 0.01", econ)
        self.assertIn("MAX_NON_CORE_MANPOWER_FACTOR = 0.25", econ)
        self.assertIn("INITIAL_HISTORY_COMPLIANCE = 70.0", econ)
        sa = repo / "release_standalone/ShatteredDawn"
        if sa.is_dir():
            self.assertEqual(specs.verify_v310_wave0_patches(sa), [])



class TestV400GrandOverhaulGates(unittest.TestCase):
    """End-to-end offline invariant gates for Shattered Dawn v4.0.0 Grand Overhaul."""

    def test_v400_version_and_contract_alignment(self):
        import json as _json
        import re as _re
        import build_standalone_release as _bsr

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"
        self.assertEqual(_bsr.VERSION, "4.9.1")
        self.assertIn('version="4.9.1"', (mod / "descriptor.mod").read_text(encoding="utf-8"))
        reg = _json.loads((repo / "tools/tag_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(reg["mod_version"], "v4.9.1")

        ger_txt = (mod / "common/national_focus/GER_focus.txt").read_text(encoding="utf-8-sig")
        self.assertIn("id = GER_fascist", ger_txt)
        ger_focuses = len(_re.findall(r"^\tfocus\s*=\s*\{", ger_txt, _re.M))
        self.assertGreaterEqual(ger_focuses, 224)

    def test_v400_n4a_tree_and_v380_rosters(self):
        import re as _re

        mod = Path(__file__).resolve().parent.parent / "mod"
        n4a = (mod / "common/national_focus/DHGE_n4a_focus.txt").read_text(encoding="utf-8-sig")
        self.assertIn("id = DHGE_n4a_tree", n4a)
        self.assertEqual(len(_re.findall(r"^\tfocus\s*=\s*\{", n4a, _re.M)), 76)

        se_gfx = (mod / "interface/DHGE_v380_superevents.gfx").read_text(encoding="utf-8-sig")
        self.assertEqual(len(_re.findall(r'name\s*=\s*"GFX_DHGE_se_(?:8[1-9]|9\d|1[01]\d|120)"', se_gfx)), 40)

        ach = (mod / "common/achievements/DHGE_v380_achievements.txt").read_text(encoding="utf-8-sig")
        self.assertIn("unique_id = DHGE_shattered_dawn_v380", ach)
        self.assertEqual(len(_re.findall(r"^DHGE_nat_\d+_", ach, _re.M)), 41)

        bf = (mod / "common/game_rules/DHGE_v380_butterfly_presets.txt").read_text(encoding="utf-8-sig")
        self.assertEqual(len(_re.findall(r"^\toption\s*=\s*\{", bf, _re.M)), 12)

    def test_v400_documentary_trials_zero_positive_buffs(self):
        import re as _re

        mod = Path(__file__).resolve().parent.parent / "mod"
        for rel in (
            "events/DHGE_v400_documentary_trials_events.txt",
            "common/decisions/DHGE_v400_archives_decisions.txt",
        ):
            txt = (mod / rel).read_text(encoding="utf-8-sig")
            # Strip comments
            body = "\n".join(ln.split("#", 1)[0] for ln in txt.splitlines())
            self.assertIsNone(
                _re.search(
                    r"\b(?:add_stability|add_war_support|add_political_power|add_manpower|add_command_power)\s*=\s*(?!-)(?:0*\.\d*[1-9]|[1-9])",
                    body,
                ),
                f"Positive buff forbidden in documentary file {rel}",
            )
            for tok in ("army_experience", "navy_experience", "air_experience", "money_to_gain", "arms_factory", "industrial_complex", "add_research_slot"):
                self.assertNotIn(tok, body, f"Forbidden reward token '{tok}' in documentary file {rel}")

    def test_v400_all_dhge_gui_buttons_have_tooltips(self):
        import re as _re

        gui_dir = Path(__file__).resolve().parent.parent / "mod/interface"
        missing = []
        for fp in sorted(gui_dir.glob("DHGE_*.gui")):
            txt = fp.read_text(encoding="utf-8-sig", errors="replace")
            for m in _re.finditer(r"buttonType\s*=\s*\{", txt):
                s = m.end()
                d, i = 1, s
                while i < len(txt) and d > 0:
                    if txt[i] == "{":
                        d += 1
                    elif txt[i] == "}":
                        d -= 1
                    i += 1
                blk = txt[s : i - 1]
                nm = _re.search(r'name\s*=\s*"([^"]+)"', blk)
                if nm and "pdx_tooltip" not in blk:
                    missing.append(f"{fp.name}:{nm.group(1)}")
        self.assertEqual(missing, [], f"Buttons missing pdx_tooltip: {missing[:10]}")

    def test_v400_check_121_drift_passes(self):
        import subprocess as _sp
        import sys as _sys

        repo = Path(__file__).resolve().parent.parent
        res = _sp.run(
            [_sys.executable, "-X", "utf8", str(repo / "tools/check_121_drift.py")],
            capture_output=True,
            text=True,
            cwd=str(repo),
        )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)




class TestV401LiveFixAndAxisPuppetGates(unittest.TestCase):
    """Regression gates for v4.0.1 live-test fixes and conqueror-distinct Axis puppet system."""

    def test_v401_no_startup_script_errors(self):
        repo = Path(__file__).resolve().parent.parent
        econ = (repo / "mod/common/decisions/DHGE_v320_economy_decisions.txt").read_text(encoding="utf-8")
        self.assertNotIn("stock_ratio", econ)
        self.assertIn("has_equipment = { convoy_1 > 250 }", econ)

        fra = (repo / "mod/common/national_focus/DHGE_fra_focus.txt").read_text(encoding="utf-8")
        self.assertNotIn("deif", fra)

        hog_gui = (repo / "mod/interface/DHGE_hog_and_warend.gui").read_text(encoding="utf-8")
        self.assertNotIn("DHGE_hog_badge_window", hog_gui)
        self.assertIn("DHGE_warend_banner_window", hog_gui)
        self.assertNotIn('text = "DHGE_HOG_BADGE_WRAP"', hog_gui)
        self.assertNotIn("[Root.leader_", hog_gui)
        self.assertNotIn('text = "[This.DHGE_GetHogBadgeLine]"', hog_gui)

    def test_v401_fratricide_live_faction_and_se_gates(self):
        repo = Path(__file__).resolve().parent.parent
        asia = (repo / "mod/common/on_actions/DHGE_v301_asia_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("NOT = { is_in_faction_with = ENG is_in_faction_with = USA }", asia)

        se380 = (repo / "mod/common/on_actions/DHGE_v380_superevents_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("date < 1937.6.1 PRC = {", se380)

        se290 = (repo / "mod/common/on_actions/DHGE_v290_superevents_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("date > 1942.5.15", se290)

    def test_v401_ai_theater_stabilization_and_med_telemetry(self):
        repo = Path(__file__).resolve().parent.parent
        ea = (repo / "mod/common/ai_strategy/DHGE_ai_theaters_east_asia.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_v401_JAP_Persistent_China_Theater", ea)
        self.assertNotIn("date > 1938.5.15", ea)

        ef = (repo / "mod/common/ai_strategy/DHGE_v302_eastfront_med_ai.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_v401_GER_1941_Autumn_Rasputitsa_Brake", ef)
        self.assertIn("DHGE_v401_SOV_Moscow_1941_Hold", ef)
        self.assertIn("DHGE_v401_SOV_Uranus_Winter1942", ef)

        med = (repo / "mod/common/ai_strategy/DHGE_ai_theaters_med_africa.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_v401_ITA_East_Africa_Collapse_Restraint", med)

        oa304 = (repo / "mod/common/on_actions/DHGE_v304_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_TELEMETRY_MED", oa304)

    def test_v401_conqueror_distinct_axis_puppets(self):
        import re as _re

        repo = Path(__file__).resolve().parent.parent
        dec = (repo / "mod/common/decisions/DHGE_v401_axis_puppets_decisions.txt").read_text(encoding="utf-8")
        d_names = _re.findall(r"^\t(DHGE_v401_rel_\w+)\s*=\s*\{", dec, _re.M)
        self.assertGreaterEqual(len(d_names), 100)
        # Verify previously dormant Axis tags are now directly releasable
        for tag in ("RBR", "RFR", "OBG", "RIB", "RBL", "RME", "RNA", "RNF", "RWF", "RZA", "ROF", "RSW",
                    "IAF", "IDM", "IGR", "ILV", "JAU", "JBO", "JMA", "JNG", "JPC", "AHD", "FES", "MBF"):
            self.assertRegex(dec, rf"\b{tag}\b", f"Missing direct puppet decision for {tag}")
        # Verify conqueror-distinct Britain/France/Mexico/USA releases exist
        for key in ("DHGE_v401_rel_GER_rbr", "DHGE_v401_rel_ITA_britain", "DHGE_v401_rel_JAP_britain", "DHGE_v401_rel_SPA_albion",
                    "DHGE_v401_rel_GER_mexico", "DHGE_v401_rel_JAP_mexico", "DHGE_v401_rel_SPA_new_spain",
                    "DHGE_v401_rel_GER_rna", "DHGE_v401_rel_JAP_psa"):
            self.assertIn(key, dec)
        rule = (repo / "mod/common/game_rules/DHGE_v401_axis_puppet_rule.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_rule_axis_puppet_ai", rule)



    def test_v402_no_artificial_ai_date_handcuffs(self):
        repo = Path(__file__).resolve().parent.parent
        puppets = (repo / "mod/common/decisions/DHGE_v401_axis_puppets_decisions.txt").read_text(encoding="utf-8")
        self.assertNotIn("date < ", puppets)
        ita_ev = (repo / "mod/events/ITA_events.txt").read_text(encoding="utf-8")
        self.assertIn("[v4.3.1 Patch 82b]", ita_ev)
        med = (repo / "mod/common/ai_strategy/DHGE_ai_theaters_med_africa.txt").read_text(encoding="utf-8")
        self.assertNotIn("date > 1941.3.1", med)
        self.assertIn("NOT = { 446 = { is_controlled_by_ROOT_or_ally = yes } }", med)
        sag = (repo / "mod/common/ai_strategy/DHGE_v302_sov_allies_gate.txt").read_text(encoding="utf-8")
        self.assertNotIn("date < 1946.1.1", sag)
        ea = (repo / "mod/common/ai_strategy/DHGE_ai_theaters_east_asia.txt").read_text(encoding="utf-8")
        self.assertNotIn("date > 1938.5.15", ea)



    def test_v403_live_fixes_and_puppet_overhaul(self):
        import re as _re

        repo = Path(__file__).resolve().parent.parent
        dec = (repo / "mod/common/decisions/DHGE_v401_axis_puppets_decisions.txt").read_text(encoding="utf-8")
        d_names = _re.findall(r"^\t(DHGE_v401_rel_\w+)\s*=\s*\{", dec, _re.M)
        self.assertEqual(len(d_names), 120)
        self.assertNotIn("days_re_enable = 180", dec)
        self.assertIn("DHGE_v403_handover_ready", dec)
        for key in (
            "DHGE_v401_rel_ITA_cro",
            "DHGE_v401_rel_JAP_south_china",
            "DHGE_v401_rel_JAP_guangxi",
            "DHGE_v401_rel_JAP_sichuan",
            "DHGE_v401_rel_JAP_yunnan",
            "DHGE_v401_rel_JAP_northwest",
            "DHGE_v401_rel_JAP_xinjiang",
            "DHGE_v401_rel_JAP_tibet",
        ):
            self.assertIn(key, dec)

        # Denmark vassal patch promoted into mod/events/GER_events.txt in v4.5.0 Sprint 3E
        ger_ev = (repo / "mod/events/GER_events.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_DEN_VASSALIZED", ger_ev)

        # AOI restraint covers AOI + ENG counteroffensive
        med = (repo / "mod/common/ai_strategy/DHGE_ai_theaters_med_africa.txt").read_text(encoding="utf-8")
        self.assertIn("original_tag = AOI", med)
        self.assertIn("DHGE_v403_ENG_East_Africa_Counteroffensive", med)

        # Anti-collab CHI & monthly AI fallback + diagnostic log
        oa403 = (repo / "mod/common/on_actions/DHGE_v403_axis_puppets_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_v403_chi_anticollab_guard_effect", oa403)
        self.assertIn("DHGE_AXIS_PUPPET_DIAG", oa403)
        self.assertIn("DHGE_AOI_EAST_AFRICA_RESTORED", oa403)

        # LBA colonial recovery + 1933.01 MED telemetry + no 1941.2.1 N4A lock
        oa304 = (repo / "mod/common/on_actions/DHGE_v304_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_ITA_COLONY_RESTORED", oa304)
        self.assertIn("lba_ovl=[LBA.Overlord.GetTag]", oa304)
        self.assertNotIn("date > 1939.8.1", oa304)
        self.assertNotIn("date > 1941.2.1", oa304)

        # ENG_George_V_Deputy focus guard
        eng = (repo / "mod/common/national_focus/DHGE_eng_focus.txt").read_text(encoding="utf-8")
        self.assertIn("if = { limit = { has_idea = ENG_George_V_Deputy } remove_ideas = ENG_George_V_Deputy }", eng)

        # All 21 raid_type_* loc keys present in EN & CN
        en401 = (repo / "mod/localisation/english/DHGE_v401_l_english.yml").read_text(encoding="utf-8-sig")
        cn401 = (repo / "mod/localisation/simp_chinese/DHGE_v401_l_simp_chinese.yml").read_text(encoding="utf-8-sig")
        for rk in ("raid_type_dhge_raid_supply_hub", "raid_type_dhge_raid_u2_high_alt_recon", "raid_type_dhge_raid_covert_sam_suppression"):
            self.assertIn(f" {rk}:", en401)
            self.assertIn(f" {rk}:", cn401)


    def test_v410_global_puppet_unification_and_security_forces(self):
        import json as _json
        import re as _re

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        # 1. Zero create_dynamic_country across mod/ except single pre-existing DH CW FER alias in SOV_Soviet_CW_events.txt
        for fp in sorted(mod.rglob("*.txt")):
            txt = fp.read_text(encoding="utf-8-sig", errors="replace")
            if "create_dynamic_country" in txt:
                rel = fp.relative_to(mod).as_posix()
                hits = [
                    ln for ln in txt.splitlines()
                    if _re.search(r"\bcreate_dynamic_country\b", ln.split("#", 1)[0])
                ]
                _cdc_caps = {
                    "common/decisions/_UN_decisions.txt": 1,
                    "common/decisions/GER_decisions.txt": 1,
                    "common/decisions/JAP_decisions.txt": 4,
                    "common/decisions/SOV_decisions.txt": 1,
                    "events/Defeat_of_Germany_events.txt": 1,
                    "events/GER_Victory_in_the_West_events.txt": 1,
                    "events/SOV_events.txt": 6,
                    "events/SOV_Soviet_CW_events.txt": 1,
                    "events/SPA_events.txt": 1,
                    "events/_UN_events.txt": 1,
                    "events/FRA_events.txt": 1,
                    "events/ITA_events.txt": 2,
                    "events/JAP_events.txt": 3,
                }
                cap = _cdc_caps.get(rel)
                if cap is not None:
                    self.assertLessEqual(len(hits), cap, f"Extra dynamic tag in {rel}")
                else:
                    self.assertEqual(hits, [], f"Dynamic tag left in {rel}")

        # 2. Single source of truth puppet_registry.json covers all 436 real static tags
        reg = _json.loads((repo / "tools/puppet_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(reg["version"], "4.9.1")
        st = reg["stats"]
        self.assertEqual(st["total_static_tags"], 486)
        self.assertEqual(st["real_static_tags"], 436)
        self.assertEqual(st["universal_count"], 436)
        self.assertGreaterEqual(st["bespoke_total_count"], 700)
        self.assertEqual(st["bespoke_v401_count"], 120)
        self.assertGreaterEqual(st["bespoke_v410_ger_count"], 140)
        # Critical tag-code accuracy assertions (MNP=Manipur, MRI=Marianas, CRM=Crimea, KMK=Kalmykia, CVE=Cape Verde)
        self.assertEqual(reg["tags"]["CRM"]["capital"], 137)
        self.assertEqual(reg["tags"]["KMK"]["capital"], 237)
        self.assertEqual(reg["tags"]["FSM"]["capital"], 684)
        self.assertEqual(reg["tags"]["MHL"]["capital"], 633)
        self.assertEqual(reg["tags"]["CVE"]["capital"], 702)
        self.assertIn(reg["tags"]["MRI"]["capital"], (638, 646))
        self.assertEqual(reg["tags"]["FWI"]["capital"], 694)
        self.assertFalse(reg["tags"]["INS"]["live_1933"])
        self.assertTrue(reg["tags"]["DEI"]["live_1933"])

        # 3. 3-tier security force, weapons, manpower & route autonomy helpers present
        eff = (mod / "common/scripted_effects/DHGE_v401_axis_puppets_effects.txt").read_text(encoding="utf-8")
        for fn in (
            "DHGE_v410_ensure_security_templates_effect",
            "DHGE_v410_grant_macro_security_force_effect",
            "DHGE_v410_grant_regional_security_force_effect",
            "DHGE_v410_grant_minor_security_force_effect",
            "DHGE_v410_apply_ger_route_autonomy_effect",
            "DHGE_v410_apply_sov_route_autonomy_effect",
            "DHGE_v410_apply_overlord_ideology_effect",
        ):
            self.assertIn(fn, eff)
        for eq in ("Small_Arms_equipment_1935", "Small_Arms_equipment_1916", "Artillery_equipment_1935", "Support_equipment_1"):
            self.assertIn(eq, eff)

        # 4. Lobby rule has GRANULAR_BALKANIZE; universal category gated by is_ai = no
        rule = (mod / "common/game_rules/DHGE_v401_axis_puppet_rule.txt").read_text(encoding="utf-8")
        self.assertIn("GRANULAR_BALKANIZE", rule)
        cat = (mod / "common/decisions/categories/DHGE_v410_global_puppets_cat.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_v410_universal_puppets_cat", cat)
        self.assertIn("is_ai = no", cat)
        cat_ax = (mod / "common/decisions/categories/DHGE_v401_axis_puppets_cat.txt").read_text(encoding="utf-8")
        self.assertIn("original_tag = GER", cat_ax.split("visible = {", 1)[1])

        # 5. Baked Patches 87-89 in mod/common/decisions/ & remaining puppet_unification wired in __init__.py
        self.assertIn("[v4.1.0 Patch 87]", (mod / "common/decisions/JAP_decisions.txt").read_text(encoding="utf-8"))
        self.assertIn("[v4.1.0 Patch 89]", (mod / "common/decisions/GER_decisions.txt").read_text(encoding="utf-8"))
        self.assertIn("DHGE_colony_freed_by_allies", (mod / "common/decisions/ENG_decisions.txt").read_text(encoding="utf-8"))
        self.assertIn("DHGE_german_trizone_merged", (mod / "common/decisions/_UN_decisions.txt").read_text(encoding="utf-8"))
        init_bp = (repo / "tools/base_patches/__init__.py").read_text(encoding="utf-8")
        self.assertIn("apply_puppet_unification_patches", init_bp)
        self.assertIn("verify_puppet_unification_patches", init_bp)

        # 6. Fixed JAP_tibet impassable 322 -> 1339, GER_ostindien dormant INS check, GER_brazil CN name
        v401 = (mod / "common/decisions/DHGE_v401_axis_puppets_decisions.txt").read_text(encoding="utf-8")
        tib_m = _re.search(r"^\tDHGE_v401_rel_JAP_tibet = \{.*?\n\t\}", v401, _re.M | _re.S)
        self.assertIsNotNone(tib_m)
        self.assertNotIn("322", tib_m.group(0))
        self.assertIn("1339", tib_m.group(0))
        cn401 = (mod / "localisation/simp_chinese/DHGE_v401_l_simp_chinese.yml").read_text(encoding="utf-8-sig")
        self.assertNotIn("新施瓦本", cn401)
        self.assertIn("德属南美-巴西总督区", cn401)

        # 7. Annexation post-release hook injects unified flag + garrison handover
        ann = (mod / "common/scripted_effects/DHGE_annexation_effects.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_v410_init_garrison_spawned", ann)
        self.assertIn("DHGE_managed_puppet", ann)

    def test_v420_live_fixes_art_flags_and_focus_pilot(self):
        import json as _json
        import re as _re
        import sys as _sys

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"
        tools_dir = repo / "tools"
        if str(tools_dir) not in _sys.path:
            _sys.path.insert(0, str(tools_dir))
        import check_mod as _cm
        from base_patches import puppet_unification as _pu

        # 1. All 20 Art-Batch A+B portraits exist; deferred LOK does NOT
        portraits_20 = (
            "AEF/aef_raphael_antonetti.png",
            "ALB/alb_ibrahim_bicakciu.png",
            "ALB/alb_mustafa_merlika_kruja.png",
            "ALB/alb_rexhep_mitrovica.png",
            "BLR/blr_wilhelm_kube.png",
            "DJI/dji_chapon_baissac.png",
            "FOZ/foz_marie_pierre_koenig.png",
            "GSU/gsu_shao_lizi.png",
            "KOR/kor_song_jin_woo.png",
            "LEB/leb_charles_debbas.png",
            "LEB/leb_damien_de_martel.png",
            "LEB/leb_henri_ponsot.png",
            "N4A/n4a_ye_ting.png",
            "NGA/nga_bernard_bourdillon.png",
            "NSG/nsg_xia_gong.png",
            "NYO/nyo_hisao_hayashi.png",
            "PAL/pal_harold_macmichael.png",
            "PHC/phc_jorge_b_vargas.png",
            "SCG/scg_yu_pinqing.png",
            "SOM/som_maurizio_rava.png",
        )
        for rel in portraits_20:
            self.assertTrue((mod / "gfx/leaders" / rel).is_file(), f"Missing portrait {rel}")
        self.assertEqual(list((mod / "gfx/leaders").rglob("*Voskoboinik*")), [])
        self.assertEqual(list((mod / "gfx/flags").rglob("LOK*")), [])

        # 2. Fixed PHC large flag & BRM_ENG small flag + zero cosmetic flag errors
        self.assertEqual((mod / "gfx/flags/PHC.tga").stat().st_size, 17074)
        self.assertEqual((mod / "gfx/flags/small/BRM_ENG.tga").stat().st_size, 298)
        self.assertEqual(_cm.check_cosmetic_flag_guard(mod, dh_dir=_cm.DEFAULT_DH_DIR), [])

        # 3. 10 1933 opening colonial cosmetic tags wired cleanly
        col_oa = (mod / "common/on_actions/DHGE_v220_colonial_on_actions.txt").read_text(encoding="utf-8")
        ax_oa = (mod / "common/on_actions/DHGE_v403_axis_puppets_on_actions.txt").read_text(encoding="utf-8")
        for ctag in (
            "ALG_HCFA", "DHGE_SYR_FRA", "DHGE_TUN_FRA", "DHGE_MOR_FRA", "DHGE_EGY_ENG",
            "TWG_GOVGEN", "DHGE_PHI_USA", "DHGE_ZNB_ENG", "DHGE_QAT_ENG", "DHGE_GRL_DEN",
        ):
            self.assertIn(ctag, col_oa)
            self.assertIn(ctag, ax_oa)

        # 4. Bug-fixed P1-5 & P1-1 / P1-3 / P1-4 / P2 runtime invariants
        self.assertNotIn("recruit_character", ax_oa)
        self.assertNotIn("any_country = {", ax_oa.split("# 1b.", 1)[1].split("# 2.", 1)[0])
        self.assertIn("DHGE_start_owner_@", ax_oa)
        self.assertIn("DHGE_v420_global_ho_ready", ax_oa)

        ax_dec = (mod / "common/decisions/DHGE_v401_axis_puppets_decisions.txt").read_text(encoding="utf-8")
        for tg in ("GND", "GXC", "SCP", "YUN", "GSU", "XIJ", "TIB"):
            self.assertRegex(
                ax_dec,
                rf"set_autonomy = \{{ target = {tg} autonomy_state = \S+ end_wars = yes \}}",
                f"Missing end_wars = yes on {tg}",
            )
            self.assertNotRegex(
                ax_dec,
                rf"set_autonomy = \{{ target = {tg} autonomy_state = \S+ end_wars = no \}}",
            )
        self.assertIn("DHGE_v401_rel_GER_rfr", ax_dec)

        vc = (mod / "events/DHGE_v303_vichy_colonies_events.txt").read_text(encoding="utf-8")
        tun_m = _re.search(r"set_country_flag = DHGE_v303_tun_axis_bridgehead.*?tun_bridgehead=1", vc, _re.S)
        self.assertIsNotNone(tun_m)
        self.assertIn("leave_faction = yes", tun_m.group(0))
        self.assertEqual(tun_m.group(0).count("end_wars = yes"), 2)

        asia = (mod / "common/on_actions/DHGE_v301_asia_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_AXIS_FRATRICIDE_FIXED", asia)
        self.assertIn("DHGE_JAP_SOV_EARLY_WAR_FIXED", asia)
        self.assertTrue((mod / "events/DHGE_v420_armistice_cleanup_events.txt").is_file())

        autowar = (mod / "common/on_actions/DHGE_v302_autowar_sov_on_actions.txt").read_text(encoding="utf-8")
        self.assertEqual(_cm.check_on_monthly_no_root_or_ally_inside_tag(mod), [])
        self.assertIn("add_to_faction = BUL", autowar)

        gsu = (mod / "common/national_focus/DHGE_gsu_focus.txt").read_text(encoding="utf-8")
        self.assertIn("NOT = { is_subject_of = JAP }", gsu)

        # 5. P2-1 Japan dynamic branch collapsing focus pilot
        jap = (mod / "common/national_focus/DHGE_jap_focus.txt").read_text(encoding="utf-8")
        self.assertIn("has_game_rule = { rule = obsolete_focus_branches_visibility option = HIDE }", jap)
        self.assertGreaterEqual(jap.count("mark_focus_tree_layout_dirty = yes"), 20)
        jap_ext = (mod / "common/national_focus/DHGE_v370_axis_asia_focus.txt").read_text(encoding="utf-8")
        self.assertGreaterEqual(jap_ext.count("allow_branch = {"), 6)

        # 6. Patch 92 (promoted into mod/events/_AI_Balancing.txt in v4.5.0 Sprint 3D), Patches 93-94 + ai_mode counts
        ai_bal = (mod / "events/_AI_Balancing.txt").read_text(encoding="utf-8")
        self.assertGreaterEqual(
            ai_bal.count("# [v4.2.0 Patch 92] guard AI Medium Tank Division spawn with Light/Inf fallback"),
            14,
        )
        pu_src = (tools_dir / "base_patches/puppet_unification.py").read_text(encoding="utf-8")
        self.assertIn(_pu._P93_MARKER, pu_src)
        self.assertIn(_pu._P94_MARKER, pu_src)
        reg = _json.loads((tools_dir / "puppet_registry.json").read_text(encoding="utf-8"))
        ai_counts: dict[str, int] = {}
        for it in reg["bespoke_v410"]:
            ai_counts[it["ai_mode"]] = ai_counts.get(it["ai_mode"], 0) + 1
        self.assertEqual(ai_counts, {"macro": 281, "historical": 34, "granular": 236, "never": 57})

    def test_v430_batch_d1_and_v420_live_fixes(self):
        import json as _json
        import re as _re
        import sys as _sys

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"
        tools_dir = repo / "tools"
        if str(tools_dir) not in _sys.path:
            _sys.path.insert(0, str(tools_dir))
        from base_patches import puppet_unification as _pu

        # 1. Art-Batch D-1: 196 cabinet PNGs (LOK excluded), 197 cabinet sprites, 45 SGUI PNGs & sprites
        cab_pngs = list((mod / "gfx/interface/ideas/Cabinet").rglob("*.png"))
        self.assertGreaterEqual(len(cab_pngs), 196)
        self.assertEqual(list((mod / "gfx/interface/ideas").rglob("*Voskoboinik*")), [])
        cab_gfx = (mod / "interface/DHGE_v430_batch_d_cabinet.gfx").read_text(encoding="utf-8-sig")
        self.assertEqual(len(_re.findall(r"name\s*=\s*\"GFX_idea_", cab_gfx)), 196)
        self.assertNotIn("Sharaf_bin_Rajeh", cab_gfx)
        self.assertNotIn("LOK_Konstantin_Voskoboinik", cab_gfx)

        sgui_pngs = list((mod / "gfx/interface/DHGE_redux").glob("DHGE_d_*.png"))
        self.assertEqual(len(sgui_pngs), 45)
        sgui_gfx = (mod / "interface/DHGE_v430_batch_d_sgui.gfx").read_text(encoding="utf-8-sig")
        self.assertEqual(len(_re.findall(r"name\s*=\s*\"GFX_DHGE_d_", sgui_gfx)), 45)

        base_map = _json.loads((tools_dir / "base_patches/v430_batch_d_base_cards.json").read_text(encoding="utf-8"))
        self.assertEqual(len(base_map), 64)
        self.assertEqual(sum(len(v) for v in base_map.values()), 107)

        # 2. Patches 95 in base_patches/puppet_unification.py & baked Patch 96 in GER_decisions.txt
        pu_src = (tools_dir / "base_patches/puppet_unification.py").read_text(encoding="utf-8")
        self.assertIn("_patch_v430_batch_d_base_cards", pu_src)
        self.assertIn(_pu._P95_MARKER, pu_src)
        ger_dec = (mod / "common/decisions/GER_decisions.txt").read_text(encoding="utf-8")
        self.assertIn("end_wars = yes", ger_dec)
        self.assertIn("keep VIC neutral & non-empty in GER_Fall_Anton", ger_dec)

        # 3. v420_live P1 fixes
        jap = (mod / "common/national_focus/DHGE_jap_focus.txt").read_text(encoding="utf-8-sig")
        self.assertIn("NOT = { date < 1935.1.1 }", jap)
        self.assertIn("NOT = { date < 1935.6.1 }", jap)
        self.assertIn("offset = { x = -10 y = 0", jap)
        self.assertIn("offset = { x = -5 y = 0", jap)

        asia = (mod / "common/on_actions/DHGE_v301_asia_on_actions.txt").read_text(encoding="utf-8-sig")
        self.assertIn("DHGE_v430_jap_era_44", asia)
        self.assertIn("DHGE_v301_hundred_regiments_fired", asia)
        self.assertIn("date < 1945.5.1", asia)

        eu = (mod / "common/on_actions/DHGE_v301_europe_on_actions.txt").read_text(encoding="utf-8-sig")
        self.assertIn("DHGE_v430_sov_moscow_bulwark", eu)
        self.assertIn("DHGE_SOV_RESERVES_MOBILIZED", eu)
        self.assertIn("sov_mp_k=[?SOV.manpower_k|0]", eu)
        self.assertIn("date > 1942.11.1 has_war_with = SOV has_manpower < 350000", eu)

        aw = (mod / "common/on_actions/DHGE_v302_autowar_sov_on_actions.txt").read_text(encoding="utf-8-sig")
        self.assertIn("DHGE_VICHY_ARMEE_DAFRIQUE_DEPLOYED", aw)
        self.assertIn("DHGE_v430_vichy_armistice_army_cap", aw)
        self.assertIn("DHGE_ZARUMILLA_PEACE", aw)
        self.assertIn("date < 1941.2.28", aw)
        self.assertIn("date < 1940.11.15", aw)

        # 4. P2/P3 invariants & UTF-8 BOM loc
        ponsot_blk = (mod / "common/characters/DHGE_v420_batch_b_characters.txt").read_text(encoding="utf-8-sig").split("DHGE_v420_LEB_Henri_Ponsot", 1)[1].split("DHGE_v420_LEB_Damien_de_Martel", 1)[0]
        self.assertNotIn("social_liberalism", ponsot_blk)
        self.assertIn("has_character = DEI_AT_van_Starkenborgh_Stachouwer", (mod / "common/national_focus/DHGE_dei_focus.txt").read_text(encoding="utf-8-sig"))
        self.assertIn("DHGE_v430_perf_cap_MEN", (mod / "common/ai_strategy/DHGE_v280_perf_div_caps.txt").read_text(encoding="utf-8-sig"))
        ax_dec = (mod / "common/decisions/DHGE_v401_axis_puppets_decisions.txt").read_text(encoding="utf-8-sig")
        hkg_blk = ax_dec.split("DHGE_v401_rel_JAP_hkg =", 1)[1].split("DHGE_v401_rel_JAP_brunei", 1)[0]
        self.assertNotIn("1036", hkg_blk)
        rmo_blk = ax_dec.split("DHGE_v401_rel_GER_rmo =", 1)[1].split("DHGE_v401_rel_GER_rka", 1)[0]
        self.assertIn("242 =", rmo_blk)

        for rel in ("mod/localisation/english/DHGE_v430_l_english.yml", "mod/localisation/simp_chinese/DHGE_v430_l_simp_chinese.yml"):
            raw = (repo / rel).read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), rel)
            self.assertIn("DHGE_v430_sov_moscow_bulwark:", raw[3:].decode("utf-8"))

    def test_v440_pre_batch_c1_flags_hog_and_jap_model_b(self):
        import hashlib as _hashlib
        import re as _re
        import struct as _struct
        import sys as _sys

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"
        sa = repo / "release_standalone" / "ShatteredDawn"
        tools_dir = repo / "tools"
        if str(tools_dir) not in _sys.path:
            _sys.path.insert(0, str(tools_dir))
        from base_patches import puppet_unification as _pu

        # 1. Art-Batch C-1 + C-2: all 25 portrait PNGs present
        c_portraits = [
            "GER/GER_Louis_Ferdinand.png", "GER/GER_Hjalmar_Schacht.png", "GER/GER_Claus_von_Stauffenberg.png",
            "GER/GER_August_Thalheimer.png", "GER/GER_Ernst_Niekisch.png", "GER/GER_Karl_Otto_Paetel.png",
            "USA/USA_Smedley_Butler.png", "USA/USA_Charles_Lindbergh.png", "USA/USA_Howard_Scott.png",
            "USA/USA_Charles_Coughlin.png", "USA/USA_William_Z_Foster.png", "USA/USA_Robert_La_Follette_Jr.png",
            "USA/USA_Upton_Sinclair.png",
            "SOV/SOV_Vladimir_Kirillovich.png", "SOV/SOV_Anton_Denikin.png", "SOV/SOV_Pyotr_Krasnov.png",
            "SOV/SOV_Grigory_Zinoviev.png", "SOV/SOV_Lev_Kamenev.png",
            "ENG/ENG_Arthur_Horner.png", "ENG/ENG_Ernest_Bevin.png", "ENG/ENG_Sylvia_Pankhurst.png",
            "FRA/FRA_Louis_Napoleon.png", "FRA/FRA_Georges_Valois.png", "FRA/FRA_Henri_Comte_de_Paris.png",
            "FRA/FRA_Jean_Duc_de_Guise.png",
        ]
        for rel_p in c_portraits:
            self.assertTrue((mod / "gfx/leaders" / rel_p).is_file(), rel_p)

        # 2. 44 sprites (25 C-1/C-2 + 19 C-3), 6 fixed wrong/generic faces in C-1/C-2, 16 new C-1/C-2 reserves, Patch 97 & 98
        c_gfx = (mod / "interface/DHGE_v440_batch_c_portraits.gfx").read_text(encoding="utf-8")
        self.assertEqual(len(_re.findall(r'name\s*=\s*"GFX_portrait_', c_gfx)), 44)
        self.assertIn("GFX_portrait_GER_Ernst_Niekisch", (mod / "common/characters/DHGE_red_characters.txt").read_text(encoding="utf-8"))
        usa_chr = (mod / "common/characters/DHGE_usa_v13_characters.txt").read_text(encoding="utf-8")
        self.assertIn("GFX_portrait_USA_Charles_Lindbergh", usa_chr)
        self.assertIn("GFX_portrait_USA_Charles_Coughlin", usa_chr)
        sov12_chr = (mod / "common/characters/DHGE_sov_v12_characters.txt").read_text(encoding="utf-8")
        self.assertIn("GFX_portrait_SOV_Grigory_Zinoviev", sov12_chr)
        self.assertIn("GFX_portrait_SOV_Lev_Kamenev", sov12_chr)
        self.assertIn("GFX_portrait_SOV_Pyotr_Krasnov", (mod / "common/characters/DHGE_v260_shell_fill.txt").read_text(encoding="utf-8"))
        self.assertIn("GFX_portrait_SOV_Anton_Denikin", (mod / "common/characters/DHGE_sov_characters.txt").read_text(encoding="utf-8"))
        self.assertIn("GFX_portrait_ENG_Ernest_Bevin", (mod / "common/characters/DHGE_v320_cabinet_ministers.txt").read_text(encoding="utf-8"))

        c_chr = (mod / "common/characters/DHGE_v440_batch_c_characters.txt").read_text(encoding="utf-8")
        reserves_by_file = {
            "GER - Germany.txt": ["DHGE_v440_GER_Louis_Ferdinand", "DHGE_v440_GER_Claus_von_Stauffenberg", "DHGE_v440_GER_August_Thalheimer", "DHGE_v440_GER_Karl_Otto_Paetel"],
            "USA - USA.txt": ["DHGE_v440_USA_Smedley_Butler", "DHGE_v440_USA_Howard_Scott", "DHGE_v440_USA_William_Z_Foster", "DHGE_v440_USA_Robert_La_Follette_Jr", "DHGE_v440_USA_Upton_Sinclair"],
            "SOV - Soviet union.txt": ["DHGE_v440_SOV_Vladimir_Kirillovich"],
            "ENG - Britain.txt": ["DHGE_v440_ENG_Arthur_Horner", "DHGE_v440_ENG_Sylvia_Pankhurst"],
            "FRA - France.txt": ["DHGE_v440_FRA_Louis_Napoleon", "DHGE_v440_FRA_Georges_Valois", "DHGE_v440_FRA_Henri_Comte_de_Paris", "DHGE_v440_FRA_Jean_Duc_de_Guise"],
        }
        self.assertEqual(sum(len(v) for v in reserves_by_file.values()), 16)
        for hname, cids in reserves_by_file.items():
            htxt = (mod / "history/countries" / hname).read_text(encoding="utf-8")
            for cid in cids:
                self.assertIn(cid, c_chr)
                self.assertIn(f"recruit_character = {cid}", htxt)

        pu_src = (tools_dir / "base_patches/puppet_unification.py").read_text(encoding="utf-8")
        self.assertIn(_pu._P97_MARKER, pu_src)
        self.assertIn(_pu._P98_MARKER, pu_src)

        # 3. 5 opening colonial flags (uncompressed 32bpp bottom-left TGA = 21,654 B, distinct from base)
        flag_pairs = [
            ("DHGE_EGY_ENG", "EGY_authoritarian"),
            ("DHGE_PHI_USA", "PHI_authoritarian"),
            ("DHGE_QAT_ENG", "QAT_authoritarian"),
            ("DHGE_GRL_DEN", "GRL_authoritarian"),
            ("TWG_GOVGEN", "TWG"),
        ]
        for stem, base in flag_pairs:
            total_b = 0
            for sub in ("", "medium/", "small/"):
                raw = (mod / f"gfx/flags/{sub}{stem}.tga").read_bytes()
                total_b += len(raw)
                id_l, cm_t, im_t, _, _, _, _, _, _, _, bpp, desc = _struct.unpack("<BBBHHBHHHHBB", raw[:18])
                self.assertEqual((id_l, cm_t, im_t, bpp, desc), (0, 0, 2, 32, 0x08), f"{sub}{stem}")
                bp_mod = mod / f"gfx/flags/{sub}{base}.tga"
                bp_sa = sa / f"gfx/flags/{sub}{base}.tga"
                bp = bp_mod if bp_mod.is_file() else (bp_sa if bp_sa.is_file() else None)
                if bp is not None:
                    self.assertNotEqual(
                        _hashlib.sha256(raw).hexdigest(),
                        _hashlib.sha256(bp.read_bytes()).hexdigest(),
                        f"{sub}{stem} matches {base}",
                    )
            self.assertEqual(total_b, 21654, stem)

        # 4. v4.4.1 Decision 5A: Duplicate HoG badge removed cleanly while War-End banner & BOM tooltip stay intact
        hog_gui = (mod / "interface/DHGE_hog_and_warend.gui").read_text(encoding="utf-8")
        hog_sgui = (mod / "common/scripted_guis/DHGE_hog_and_warend_gui.txt").read_text(encoding="utf-8")
        self.assertNotIn("DHGE_hog_badge_window", hog_gui)
        self.assertNotIn("DHGE_hog_badge_gui", hog_sgui)
        self.assertIn("DHGE_warend_banner_window", hog_gui)
        self.assertIn("DHGE_warend_banner_gui", hog_sgui)
        for lang in ("english", "simp_chinese"):
            p = mod / f"localisation/{lang}/DHGE_v260_ui_l_{lang}.yml"
            raw = p.read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), lang)
            tt_line = [ln for ln in raw[3:].decode("utf-8").splitlines() if "DHGE_HOG_BADGE_TT:0" in ln][0]
            self.assertIn("[This.leader_name_two]", tt_line)
            self.assertIn("[This.leader_title_two]", tt_line)
            self.assertNotIn("[Root.leader_", tt_line)

        # 5. JAP focus tree Model-B AST invariant: 0 focuses combine allow_branch + prerequisite, <= 42 visible at 1933-01
        jap_fp = mod / "common/national_focus/DHGE_jap_focus.txt"
        jap_raw = jap_fp.read_bytes()
        self.assertFalse(jap_raw.startswith(b"\xef\xbb\xbf"))
        jap_txt = jap_raw.decode("utf-8")
        depth = 0
        for ln in jap_txt.splitlines():
            sc = _re.sub(r"#.*$", "", ln)
            depth += sc.count("{") - sc.count("}")
        self.assertEqual(depth, 0)

        def _extract(s: str, kw: str):
            out = []
            i = 0
            pat = _re.compile(rf"(?m)^[ \t]*{kw}\s*=\s*\{{")
            while True:
                m = pat.search(s, i)
                if not m:
                    break
                st = m.start()
                d = 0
                j = m.end() - 1
                ic = False
                while j < len(s):
                    c = s[j]
                    if c == "#":
                        ic = True
                    elif c == "\n":
                        ic = False
                    elif not ic:
                        if c == "{":
                            d += 1
                        elif c == "}":
                            d -= 1
                            if d == 0:
                                out.append(s[st : j + 1])
                                break
                    j += 1
                i = j + 1
            return out

        nodes = {}
        for blk in _extract(jap_txt, r"(?:focus|shared_focus)"):
            mid = _re.search(r"(?m)^\s*id\s*=\s*([A-Za-z0-9_]+)", blk)
            if not mid:
                continue
            fid = mid.group(1)
            ab = _extract(blk, "allow_branch")
            prs = [_re.findall(r"\bfocus\s*=\s*([A-Za-z0-9_]+)", pb) for pb in _extract(blk, "prerequisite")]
            self.assertFalse(bool(ab and prs), f"{fid} combines allow_branch and prerequisite")
            nodes[fid] = (ab[0] if ab else None, prs)

        vis = set(nodes.keys())
        chg = True
        while chg:
            chg = False
            for fid in list(vis):
                ab, prs = nodes[fid]
                if not prs and ab:
                    # Evaluate 1933-01-01 Model-B visibility: hide date-gated (>=1935), flag-gated, or completed-focus-gated branches
                    ab1 = _re.sub(r"\s+", " ", ab)
                    if "has_game_rule" not in ab1 or any(k in ab1 for k in ("date <", "date >", "has_country_flag", "has_completed_focus = DHGE_JAP_kodoha_north", "has_completed_focus = DHGE_JAP_toseiha_south", "has_completed_focus = DHGE_JAP_taisho_democracy", "has_completed_focus = DHGE_JAP_strike_southern_resource_v13")):
                        if "NOT = { has_completed_focus =" not in ab1 or "OR =" in ab1 or "if =" not in ab1:
                            vis.remove(fid)
                            chg = True
                elif prs:
                    for grp in prs:
                        if not any(g in vis for g in grp):
                            vis.remove(fid)
                            chg = True
                            break
        self.assertLessEqual(len(vis), 42, f"Expected <=42 visible at 1933-01 under Model B, got {len(vis)}")

        # 6. Optional Perf Companion generator pins exact SHA-256 constants
        perf_src = (tools_dir / "build_optional_perf_addon.py").read_text(encoding="utf-8")
        self.assertIn("8a450eee6cc76a43848689f18a22abfdfccc53d0bd2f5aa7cfe6e2122e1784f0", perf_src)
        self.assertIn("7bb0b750d3e253c370e5f01291be1d510c1f9a3b0f1701ea179a3cb19247a3df", perf_src)

    def test_v431_hotfix_invariants(self):
        import sys as _sys

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"
        tools_dir = repo / "tools"
        if str(tools_dir) not in _sys.path:
            _sys.path.insert(0, str(tools_dir))

        # 1. GER must never occupy Dutch East Indies (4 layers)
        hol_focus = (mod / "common/national_focus/DHGE_hol_focus.txt").read_text(encoding="utf-8-sig")
        hol_bat = hol_focus.split("id = DHGE_HOL_v260_continue_war_in_batavia", 1)[1].split("focus = {", 1)[0]
        self.assertNotIn("has_war = yes", hol_bat)

        wnord = (mod / "events/DHGE_v260_wnord_events.txt").read_text(encoding="utf-8-sig")
        wn8_a = wnord.split("name = DHGE_v260_wnord.8.a", 1)[1].split("option = {", 1)[0]
        self.assertIn("factor = 0 is_historical_focus_on = yes", wn8_a)

        ax_dec = (mod / "common/decisions/DHGE_v401_axis_puppets_decisions.txt").read_text(encoding="utf-8-sig")
        ost_blk = ax_dec.split("DHGE_v401_rel_GER_ostindien =", 1)[1].split("complete_effect =", 1)[0]
        self.assertIn("modifier = { factor = 0 is_historical_focus_on = yes }", ost_blk)
        self.assertIn("JAP = { exists = yes has_capitulated = no NOT = { has_war_with = ROOT } }", ost_blk)

        hot_ai = (mod / "common/ai_strategy/DHGE_v431_hotfix_ai.txt").read_text(encoding="utf-8-sig")
        self.assertIn("type = invade id = DEI value = -500", hot_ai)
        self.assertIn("type = conquer id = INS value = -200", hot_ai)
        self.assertIn("type = protect id = BRC value = 120", hot_ai)
        self.assertIn("type = protect id = NYO value = 100", hot_ai)

        # 2. P1-2 / P1-3 / P1-4 / P2 / P3 script invariants
        aw = (mod / "common/on_actions/DHGE_v302_autowar_sov_on_actions.txt").read_text(encoding="utf-8-sig")
        self.assertIn("date > 1941.3.1", aw)
        self.assertIn("DHGE_HOL_DEI_RESTORED", aw)
        self.assertIn("DHGE_GER_DEI_CONTROL_CLEARED", aw)
        self.assertIn("DHGE_TELEMETRY_VICHY_ARMY", aw)
        self.assertIn("DHGE_v431_neutral_deferred", aw)
        self.assertIn("set_rule = { can_join_factions = yes }", aw.split("DHGE_v431_neutral_deferred", 1)[1])

        asia = (mod / "common/on_actions/DHGE_v301_asia_on_actions.txt").read_text(encoding="utf-8-sig")
        self.assertIn("ITA = { is_ai = yes exists = yes is_in_faction_with = GER", asia)
        vin_blk = asia.split("NOT = { has_global_flag = DHGE_v301_comm_vin_formed }", 1)[1].split("DHGE_china_collab.27", 1)[0]
        self.assertNotIn("VIN = { is_subject_of = JAP }", vin_blk)
        self.assertIn("DHGE_NYO_GARRISON_DEPLOYED", asia)

        eu = (mod / "common/on_actions/DHGE_v301_europe_on_actions.txt").read_text(encoding="utf-8-sig")
        bulwark_blk = eu.split("Moscow-Volga Bulwark", 1)[1].split("add_ideas = DHGE_v430_sov_moscow_bulwark", 1)[0]
        self.assertIn("date > 1941.10.15", bulwark_blk)
        self.assertIn("206 = { is_controlled_by = SOV }", bulwark_blk)
        v430_ideas = (mod / "common/ideas/DHGE_v430_ideas.txt").read_text(encoding="utf-8-sig")
        self.assertIn("date > 1941.10.15", v430_ideas)

        voj_blk = ax_dec.split("DHGE_v401_rel_HUN_voj =", 1)[1].split("complete_effect =", 1)[0]
        self.assertIn("has_war_with = YUG", voj_blk)
        reg_dec = (mod / "common/decisions/DHGE_v410_regionals_puppets.txt").read_text(encoding="utf-8-sig")
        ser_blk = reg_dec.split("DHGE_v410_rel_HUN_serbia =", 1)[1].split("complete_effect =", 1)[0]
        self.assertIn("has_war_with = YUG", ser_blk)

        lba_oa = (mod / "common/on_actions/DHGE_v304_on_actions.txt").read_text(encoding="utf-8-sig")
        self.assertIn("DHGE_ITA_COLONY_AUTONOMY_CLAMPED", lba_oa)
        eff_403 = (mod / "common/scripted_effects/DHGE_v403_axis_puppets_effects.txt").read_text(encoding="utf-8-sig")
        self.assertIn("cap=7", eff_403)
        self.assertNotIn("[RND.Capital.GetName]", eff_403)

        # 3. Patch 82b / 82c guards (promoted into mod/events/ITA_events.txt in v4.5.0 Sprint 3E)
        ita_ev = (mod / "events/ITA_events.txt").read_text(encoding="utf-8-sig")
        self.assertIn("[v4.3.1 Patch 82b]", ita_ev)
        self.assertIn("[v4.3.1 Patch 82c]", ita_ev)

    def test_v440_combat_support_manpower_and_batch_c3(self):
        import re as _re
        import sys as _sys
        import tempfile as _tempfile

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"
        sa = repo / "release_standalone" / "ShatteredDawn"
        tools_dir = repo / "tools"
        if str(tools_dir) not in _sys.path:
            _sys.path.insert(0, str(tools_dir))
        import check_mod as _cm
        from base_patches import puppet_unification as _pu

        # 1. 27 Tier-1 overrides exist and are allowlisted in ALLOWED_COLLISION_PATHS
        tier1_rel = [
            "common/units/support_anti_air.txt",
            "common/units/support_anti_tank.txt",
            "common/units/support_armor.txt",
            "common/units/support_artillery.txt",
            "common/units/support_desert_company.txt",
            "common/units/support_engineers.txt",
            "common/units/support_field_hospital.txt",
            "common/units/support_logistics.txt",
            "common/units/support_maintenance.txt",
            "common/units/support_military_police.txt",
            "common/units/support_recon.txt",
            "common/units/support_signal.txt",
            "common/units/support_snow_company.txt",
            "common/units/unit_armored_car.txt",
            "common/units/unit_artillery.txt",
            "common/units/unit_cavalry.txt",
            "common/units/unit_heavy_armor.txt",
            "common/units/unit_infantry.txt",
            "common/units/unit_light_armor.txt",
            "common/units/unit_medium_armor.txt",
            "common/units/unit_spaa.txt",
            "common/units/unit_sp_artillery.txt",
            "common/units/unit_schutzstaffel_battalions.txt",
            "common/units/unit_super_heavy.txt",
            "common/units/unit_tank_destroyers.txt",
            "common/units/_hq.txt",
            "common/units/equipment/land_infantry_eq.txt",
        ]
        self.assertEqual(len(tier1_rel), 27)
        for rel_l in tier1_rel:
            self.assertIn(rel_l, _cm.ALLOWED_COLLISION_PATHS, rel_l)
            matched = [p for p in mod.rglob("*") if p.is_file() and p.relative_to(mod).as_posix().lower() == rel_l]
            self.assertEqual(len(matched), 1, f"Missing Tier-1 file: {rel_l}")

        # 2. Support companies & battalion manpower recalibration (max_strength preserved)
        eng = (mod / "common/units/SUPPORT_Engineers.txt").read_text(encoding="utf-8")
        self.assertIn("manpower = 260", eng)
        self.assertIn("casualty_trickleback = 0.0", eng)
        self.assertNotIn("casualty_trickleback = -0.01", eng)
        self.assertIn("max_strength = 2", eng)

        fh = (mod / "common/units/SUPPORT_Field_Hospital.txt").read_text(encoding="utf-8")
        self.assertIn("manpower = 280", fh)
        self.assertIn("casualty_trickleback = 0.34", fh)
        self.assertIn("experience_loss_factor = -0.18", fh)
        self.assertIn("Motorized_equipment = 15", fh)
        self.assertIn("max_strength = 2", fh)

        logi = (mod / "common/units/SUPPORT_Logistics.txt").read_text(encoding="utf-8")
        self.assertIn("manpower = 250", logi)
        self.assertIn("supply_consumption_factor = -0.14", logi)
        self.assertIn("fuel_consumption_factor = -0.08", logi)
        self.assertIn("max_strength = 1", logi)

        sig = (mod / "common/units/SUPPORT_Signal.txt").read_text(encoding="utf-8")
        self.assertIn("manpower = 200", sig)
        self.assertIn("initiative = 0.15", sig)
        self.assertIn("max_strength = 1", sig)

        maint = (mod / "common/units/SUPPORT_Maintenance.txt").read_text(encoding="utf-8")
        self.assertIn("manpower = 200", maint)
        self.assertIn("max_strength = 1", maint)

        inf = (mod / "common/units/UNIT_Infantry.txt").read_text(encoding="utf-8")
        self.assertRegex(inf, r"(?s)garrison\s*=\s*\{.*?max_strength\s*=\s*30.*?manpower\s*=\s*550")
        self.assertRegex(inf, r"(?s)militia\s*=\s*\{.*?max_strength\s*=\s*20.*?manpower\s*=\s*550")
        self.assertRegex(inf, r"(?s)\binfantry\s*=\s*\{.*?max_strength\s*=\s*25.*?manpower\s*=\s*750")

        # 3. Small_Arms defense boost & combat/AI defines
        eq_txt = (mod / "common/units/equipment/LAND_Infantry_eq.txt").read_text(encoding="utf-8")
        expected_sa = {
            "1900": (4.2, 10.5),
            "1916": (4.9, 12.5),
            "1935": (6.3, 16.0),
            "1939": (8.4, 20.5),
            "1942": (10.5, 25.0),
            "1945": (14.0, 31.0),
            "1952": (17.5, 37.0),
        }
        for yr, (sa_v, def_v) in expected_sa.items():
            m = _re.search(rf"(?s)Small_Arms_equipment_{yr}\s*=\s*\{{(.*?)\n\t\}}", eq_txt)
            self.assertIsNotNone(m, yr)
            blk = m.group(1)
            m_sa = _re.search(r"soft_attack\s*=\s*([0-9.]+)", blk)
            m_def = _re.search(r"defense\s*=\s*([0-9.]+)", blk)
            self.assertEqual(float(m_sa.group(1)), sa_v, yr)
            self.assertEqual(float(m_def.group(1)), def_v, yr)
            self.assertGreaterEqual(float(m_def.group(1)) / float(m_sa.group(1)), 2.1, yr)

        cdef = (mod / "common/defines/DHGE_combat_defines.lua").read_text(encoding="utf-8")
        for line in (
            "LAND_COMBAT_STR_DAMAGE_MODIFIER = 0.034",
            "LAND_COMBAT_ORG_DAMAGE_MODIFIER = 0.068",
            "LAND_AIR_COMBAT_STR_DAMAGE_MODIFIER = 0.018",
            "EQUIPMENT_COMBAT_LOSS_FACTOR = 0.58",
            "ENCIRCLED_DISBAND_MANPOWER_FACTOR = 0.15",
            "GARRISON_MANPOWER_LOST_BY_ATTACK = 0.010",
        ):
            self.assertIn(line, cdef)

        adef = (mod / "common/defines/DHGE_ai_defines.lua").read_text(encoding="utf-8")
        for line in (
            "PLAN_VALUE_TO_EXECUTE = -0.05",
            "CANCEL_COMBAT_MIN_DURATION_HOURS = 24",
            "STR_UNIT_NORMAL = 0.68",
            "ORG_UNIT_WEAK = 0.36",
            "STR_UNIT_WEAK = 0.45",
        ):
            self.assertIn(line, adef)

        # 4. 14 AI templates (185 support blocks, <=8 entries, 0 dup DIV_HQ) + DHGE_v440_support_ai.txt
        tpl_files = sorted((mod / "common/ai_templates").glob("*.txt"))
        self.assertEqual(len(tpl_files), 14)
        sup_blocks = []
        counts = {"engineer": 0, "logistics_company": 0, "field_hospital": 0, "signal_company": 0, "maintenance_company": 0}
        for tf in tpl_files:
            txt = tf.read_text(encoding="utf-8")
            sc = _re.sub(r"#.*", "", txt)
            self.assertEqual(sc.count("{"), sc.count("}"), tf.name)
            for m in _re.finditer(r"support\s*=\s*\{([^}]*)\}", sc):
                body = m.group(1)
                entries = _re.findall(r"([A-Za-z0-9_]+)\s*=\s*1", body)
                self.assertLessEqual(len(entries), 8, f"{tf.name}: {entries}")
                hq_entries = [e for e in entries if e.startswith("dhge_div_hq_")]
                self.assertLessEqual(len(hq_entries), 1, f"{tf.name} duplicate HQ: {hq_entries}")
                for k in counts:
                    if k in entries:
                        counts[k] += 1
                sup_blocks.append(entries)
        self.assertEqual(len(sup_blocks), 185)
        self.assertGreaterEqual(counts["engineer"], 175)
        self.assertGreaterEqual(counts["logistics_company"], 170)
        self.assertGreaterEqual(counts["field_hospital"], 165)
        self.assertGreaterEqual(counts["signal_company"], 165)
        self.assertGreaterEqual(counts["maintenance_company"], 80)

        sai = (mod / "common/ai_strategy/DHGE_v440_support_ai.txt").read_text(encoding="utf-8")
        self.assertIn("id = support_equipment", sai)
        self.assertIn("id = Motorized_equipment", sai)

        # 5. v431_live fixes (CHI/PRC/WJW + SE#16/21 + HoG)
        asia_id = (mod / "common/ideas/DHGE_v302_asia_ideas.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_v440_chi_protracted_defense", asia_id)
        chi_oa = (mod / "common/on_actions/DHGE_china_detail_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_v440_chi_protracted_defense", chi_oa)
        chi_id = (mod / "common/ideas/DHGE_china_detail_ideas.txt").read_text(encoding="utf-8")
        self.assertIn("army_core_defence_factor = 0.65", chi_id)
        self.assertIn("surrender_limit = 0.35", chi_id)
        for lang in ("english", "simp_chinese"):
            yp = mod / f"localisation/{lang}/DHGE_v303_asia_l_{lang}.yml"
            yraw = yp.read_bytes()
            self.assertTrue(yraw.startswith(b"\xef\xbb\xbf"), lang)
            self.assertIn("DHGE_v440_chi_protracted_defense:0", yraw[3:].decode("utf-8"))

        ax_dec = (mod / "common/decisions/DHGE_v401_axis_puppets_decisions.txt").read_text(encoding="utf-8")
        self.assertNotIn("date < ", ax_dec)
        wjw_blk = ax_dec.split("DHGE_v401_rel_JAP_wjw =", 1)[1].split("complete_effect =", 1)[0]
        self.assertIn("DHGE_v440_wjw_political_ready", wjw_blk)
        igr_blk = ax_dec.split("DHGE_v401_rel_ITA_igr =", 1)[1].split("complete_effect =", 1)[0]
        self.assertIn("GRE = { exists = yes has_capitulated = no }", igr_blk)
        thr_blk = ax_dec.split("DHGE_v401_rel_BUL_thrace =", 1)[1].split("complete_effect =", 1)[0]
        self.assertIn("is_historical_focus_on = yes", thr_blk)

        se_oa = (mod / "common/on_actions/DHGE_v250_superevents_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("date > 1937.11.1", se_oa)
        se16_blk = se_oa.split("DHGE_se_fired_16", 2)[1].split("set_global_flag = DHGE_se_fired_16", 1)[0]
        self.assertIn("is_historical_focus_on = no", se16_blk)

        ef_ai = (mod / "common/ai_strategy/DHGE_v302_eastfront_med_ai.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_v440_GER_Phoney_War_Maginot_Hold", ef_ai)
        self.assertIn("DHGE_v440_GER_1941_Southern_Winter_Restraint", ef_ai)
        cb_blk = ef_ai.split("DHGE_v302_GER_Case_Blue_South_Spearhead =", 1)[1].split("abort_when_not_enabled", 1)[0]
        self.assertIn("date > 1942.5.1", cb_blk)

        v430_id = (mod / "common/ideas/DHGE_v430_ideas.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_v440_sov_don_volga_bulwark", v430_id)
        self.assertIn("DHGE_v440_gre_pindus_winter_defense", v430_id)
        nb_ai = (mod / "common/ai_strategy/DHGE_v440_neutral_border_focus.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_v440_neutral_border_SWI", nb_ai)
        ax_oa = (mod / "common/on_actions/DHGE_v403_axis_puppets_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_LIBERATED_TAG_CLEANED", ax_oa)
        self.assertIn("ETH_Haile_Selassie", ax_oa)
        aw_oa = (mod / "common/on_actions/DHGE_v302_autowar_sov_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("on_monthly_PRU", aw_oa)
        self.assertIn("DHGE_ZARUMILLA_PEACE src=on_monthly_PRU", aw_oa)
        gb_oa = (mod / "common/on_actions/DHGE_global_blocs_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("on_war_relation_added", gb_oa)
        maj_dec = (mod / "common/decisions/DHGE_v410_majors_puppets.txt").read_text(encoding="utf-8")
        mri_blk = maj_dec.split("DHGE_v410_rel_USA_marianas =", 1)[1].split("complete_effect =", 1)[0]
        self.assertIn("is_historical_focus_on = yes", mri_blk)

        # 6. Art-Batch C-3: 19 PNGs, 44 GFX sprites, 10 character blocks fixed, 10 reserves, 8 recruits, Patch 99
        c3_pngs = [
            "ITA/ITA_Dino_Grandi.png", "ITA/ITA_Antonio_Gramsci.png", "ITA/ITA_Umberto_II.png",
            "ITA/ITA_Julius_Evola.png", "ITA/ITA_Carlo_Rosselli.png",
            "JAP/JAP_Kita_Ikki.png", "JAP/JAP_Nosaka_Sanzo.png", "JAP/JAP_Ugaki_Kazushige.png", "JAP/JAP_Minobe_Tatsukichi.png",
            "CHI/CHI_Chen_Jiongming.png", "CHI/CHI_Liu_Shaoqi.png", "CHI/CHI_Xiang_Ying.png", "CHI/CHI_Zhang_Junmai.png",
            "IND/IND_Mohandas_Gandhi.png", "IND/IND_Vallabhbhai_Patel.png",
            "BRM/BRM_Aung_San.png", "BRM/BRM_Ne_Win.png",
            "PHI/PHI_Emilio_Aguinaldo.png", "PHI/PHI_Luis_Taruc.png",
        ]
        self.assertEqual(len(c3_pngs), 19)
        for rel_p in c3_pngs:
            self.assertTrue((mod / "gfx/leaders" / rel_p).is_file(), rel_p)

        face_checks = [
            ("common/characters/DHGE_v300_coldwar_leaders.txt", "GFX_portrait_JAP_Nosaka_Sanzo"),
            ("common/characters/DHGE_v300_coldwar_leaders.txt", "GFX_portrait_IND_Vallabhbhai_Patel"),
            ("common/characters/DHGE_east_asia_tags_characters.txt", "GFX_portrait_JAP_Ugaki_Kazushige"),
            ("common/characters/DHGE_v250_major_advisors.txt", "GFX_portrait_CHI_Liu_Shaoqi"),
            ("common/characters/DHGE_v302_n4a_chars.txt", "GFX_portrait_CHI_Xiang_Ying"),
            ("common/characters/DHGE_v303_asia_collab_chars.txt", "GFX_portrait_BRM_Aung_San"),
            ("common/characters/DHGE_v303_asia_collab_chars.txt", "GFX_portrait_CHI_Xiang_Ying"),
            ("common/characters/DHGE_raj_v13_characters.txt", "GFX_portrait_IND_Mohandas_Gandhi"),
            ("common/characters/DHGE_raj_v13_characters.txt", "GFX_portrait_IND_Vallabhbhai_Patel"),
            ("common/characters/DHGE_phi_characters.txt", "GFX_portrait_PHI_Luis_Taruc"),
        ]
        for rel_f, spr in face_checks:
            self.assertIn(spr, (mod / rel_f).read_text(encoding="utf-8"), f"{spr} in {rel_f}")

        c_chr = (mod / "common/characters/DHGE_v440_batch_c_characters.txt").read_text(encoding="utf-8")
        c3_reserves = [
            "DHGE_v440_ITA_Antonio_Gramsci", "DHGE_v440_ITA_Umberto_II",
            "DHGE_v440_ITA_Julius_Evola", "DHGE_v440_ITA_Carlo_Rosselli",
            "DHGE_v440_JAP_Kita_Ikki", "DHGE_v440_JAP_Minobe_Tatsukichi",
            "DHGE_v440_CHI_Chen_Jiongming", "DHGE_v440_CHI_Zhang_Junmai",
            "DHGE_v440_BRM_Ne_Win", "DHGE_v440_PHI_Emilio_Aguinaldo",
        ]
        for cid in c3_reserves:
            self.assertIn(cid, c_chr)
            for lang in ("english", "simp_chinese"):
                yp = mod / f"localisation/{lang}/DHGE_v440_batch_c_l_{lang}.yml"
                yraw = yp.read_bytes()
                self.assertTrue(yraw.startswith(b"\xef\xbb\xbf"), lang)
                self.assertIn(f"{cid}:0", yraw[3:].decode("utf-8"))

        for hname, cids in {
            "ITA - Italy.txt": c3_reserves[:4],
            "JAP - Japan.txt": c3_reserves[4:6],
            "CHI - China.txt": c3_reserves[6:8],
        }.items():
            htxt = (mod / "history/countries" / hname).read_text(encoding="utf-8")
            for cid in cids:
                self.assertIn(f"recruit_character = {cid}", htxt)

        pu_src = (tools_dir / "base_patches/puppet_unification.py").read_text(encoding="utf-8")
        self.assertIn(_pu._P99_MARKER, pu_src)
        if (sa / "common/characters/ITA.txt").is_file() and (sa / "common/characters/JAP.txt").is_file():
            self.assertEqual(_pu.verify_puppet_unification_patches(sa), [])
        with _tempfile.TemporaryDirectory() as td:
            tp = Path(td)
            (tp / "common/characters").mkdir(parents=True)
            (tp / "common/characters/ITA.txt").write_text(
                'characters = {\n\tITA_Dino_Grandi = {\n\t\tportraits = {\n\t\t\tarmy = { small = "GFX_idea_Dino_Grandi" }\n\t\t}\n\t}\n}\n',
                encoding="utf-8",
            )
            (tp / "common/characters/JAP.txt").write_text(
                f'{_pu._P95_MARKER}\ncharacters = {{\n\tJAP_Ugaki_Kazushige = {{\n\t\tportraits = {{\n\t\t\tarmy = {{ small = "GFX_idea_Ugaki_Kazushige" }}\n\t\t}}\n\t}}\n}}\n',
                encoding="utf-8",
            )
            self.assertEqual(_pu._patch_v440_c3_ita_jap_large_portraits(tp), 2)
            self.assertEqual(_pu._patch_v440_c3_ita_jap_large_portraits(tp), 0)
            self.assertEqual(_pu.verify_puppet_unification_patches(tp), [])
            self.assertIn(_pu._P99_MARKER, (tp / "common/characters/ITA.txt").read_text(encoding="utf-8"))
            self.assertIn(_pu._P99_MARKER, (tp / "common/characters/JAP.txt").read_text(encoding="utf-8"))

    def test_v441_hotfix_and_manpower_laws(self):
        import re as _re
        import struct as _struct
        import sys as _sys

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"
        tools_dir = repo / "tools"
        if str(tools_dir) not in _sys.path:
            _sys.path.insert(0, str(tools_dir))
        import check_mod as _cm

        # 1. Deferred BUL white peace & ITA/subject war-entry isolation
        eu_oa = (mod / "common/on_actions/DHGE_v301_europe_on_actions.txt").read_text(encoding="utf-8")
        war_rel_blk = eu_oa.split("on_war_relation_added =", 1)[1].split("\ton_capitulation =", 1)[0]
        self.assertNotIn("white_peace = SOV", war_rel_blk)
        self.assertIn("DHGE_v301_eu.8", war_rel_blk)
        self.assertIn("DHGE_v301_eu.9", war_rel_blk)
        self.assertIn("DHGE_v301_eu.10", war_rel_blk)
        eu_ev = (mod / "events/DHGE_v301_europe_events.txt").read_text(encoding="utf-8")
        for eid in ("DHGE_v301_eu.8", "DHGE_v301_eu.9", "DHGE_v301_eu.10"):
            self.assertIn(f"id = {eid}", eu_ev)

        # 2. ITA & subjects war-entry isolation + autonomy clamp + on_subject_free
        thea = (mod / "common/ai_strategy/DHGE_ai_theaters_europe.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_AI_ITA_Subjects_War_Entry_Gate", thea)
        self.assertIn("date < 1940.6.9", thea)
        noaw = (mod / "common/ai_strategy/DHGE_v301_no_autowar.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_v441_Axis_Dont_Call_BUL_Vs_West", noaw)
        v304_oa = (mod / "common/on_actions/DHGE_v304_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("on_subject_free", v304_oa)
        self.assertIn("add_autonomy_score = { value = -600 }", v304_oa)
        self.assertIn("end_wars = yes", v304_oa)

        # 3. Axis puppet scrubber overlord exemption & ETH verification
        ax_oa = (mod / "common/on_actions/DHGE_v403_axis_puppets_on_actions.txt").read_text(encoding="utf-8")
        self.assertGreaterEqual(ax_oa.count("original_tag = GER\n\t\t\t\t\t\t\t\toriginal_tag = ITA\n\t\t\t\t\t\t\t\toriginal_tag = JAP"), 3)
        self.assertIn("DHGE_LIBERATED_TAG_CLEANED tag=ETH", ax_oa)

        # 4. Scaled recruitment / economic / domestic / labor laws (+ Patch 27 intact)
        rec = (mod / "common/ideas/_Recruitment_Laws.txt").read_text(encoding="utf-8-sig")
        for needle in ("conscription = 0.010", "conscription = 0.018", "conscription = 0.030", "conscription = 0.042", "conscription = 0.060", "conscription = 0.078", "conscription = 0.140"):
            self.assertIn(needle, rec)
        econ = (mod / "common/ideas/_Economic_Policy.txt").read_text(encoding="utf-8-sig")
        self.assertIn("[Shattered Dawn v2.4.1 Patch 27]", econ)
        self.assertIn("conscription_factor = -0.12", econ)
        dom = (mod / "common/ideas/_Domestic_Policy.txt").read_text(encoding="utf-8-sig")
        self.assertIn("conscription_factor = 0.06", dom)
        exp_laws = (mod / "common/ideas/DHGE_expanded_laws.txt").read_text(encoding="utf-8")
        lab_blk = exp_laws.split("DHGE_law_labor_total_conscription =", 1)[1].split("DHGE_law_", 1)[0]
        self.assertIn("conscription_factor = -0.04", lab_blk)

        # 5. Duplicate HoG badge removed
        self.assertNotIn("DHGE_hog_badge_gui", (mod / "common/scripted_guis/DHGE_hog_and_warend_gui.txt").read_text(encoding="utf-8"))
        self.assertNotIn("DHGE_hog_badge_window", (mod / "interface/DHGE_hog_and_warend.gui").read_text(encoding="utf-8"))

        # 6. GND/NCG/WJW/Transnistria gating (still 0 date < in decisions)
        ax_dec = (mod / "common/decisions/DHGE_v401_axis_puppets_decisions.txt").read_text(encoding="utf-8")
        self.assertNotIn("date < ", ax_dec)
        gnd_blk = ax_dec.split("DHGE_v401_rel_JAP_south_china =", 1)[1].split("complete_effect =", 1)[0]
        self.assertIn("is_historical_focus_on = yes country_exists = CHI CHI = { has_capitulated = no }", gnd_blk)
        ncg_blk = ax_dec.split("DHGE_v401_rel_JAP_ncg =", 1)[1].split("complete_effect =", 1)[0]
        self.assertIn("DHGE_v441_ncg_political_ready", ncg_blk)
        ho_blk = ax_dec.split("DHGE_v401_handover_axis_puppets =", 1)[1].split("clr_country_flag", 1)[0]
        self.assertIn("has_cosmetic_tag = DHGE_ROM_TRANSNISTRIA", ho_blk)

        # 7. YUG defeat gates & ITA Albania peacetime guard
        maj = (mod / "common/decisions/DHGE_v410_majors_puppets.txt").read_text(encoding="utf-8")
        for dname in ("DHGE_v410_rel_ITA_macedonia", "DHGE_v410_rel_ITA_slovenia"):
            blk = maj.split(f"{dname} =", 1)[1].split("complete_effect =", 1)[0]
            self.assertIn("YUG = { has_capitulated = yes }", blk, dname)
        alb_blk = maj.split("DHGE_v410_rel_ITA_albania =", 1)[1].split("complete_effect =", 1)[0]
        self.assertIn("is_historical_focus_on = yes has_war = no", alb_blk)
        ger_exp = (mod / "common/decisions/DHGE_v410_ger_expanded_puppets.txt").read_text(encoding="utf-8")
        self.assertIn("YUG = { has_capitulated = yes }", ger_exp.split("DHGE_v410_rel_GER_slowenien =", 1)[1].split("complete_effect =", 1)[0])
        reg = (mod / "common/decisions/DHGE_v410_regionals_puppets.txt").read_text(encoding="utf-8")
        self.assertIn("YUG = { has_capitulated = yes }", reg.split("DHGE_v410_rel_BUL_macedonia =", 1)[1].split("complete_effect =", 1)[0])

        # 8. CHI protracted defense 0.08 + SHD/GND/FUJ/HCP in warlords
        chi_oa = (mod / "common/on_actions/DHGE_china_detail_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("surrender_progress > 0.08", chi_oa)
        for tag in ("SHD", "GND", "FUJ", "HCP"):
            self.assertIn(f"original_tag = {tag}", chi_oa)
        asia_id = (mod / "common/ideas/DHGE_v302_asia_ideas.txt").read_text(encoding="utf-8")
        self.assertIn("army_core_defence_factor = 0.28", asia_id)

        # 9. HF-07..HF-18 checks
        cw_eq = (mod / "common/units/equipment/zzz_DHGE_v280_late_coldwar_eq.txt").read_text(encoding="utf-8")
        self.assertIn("defense = 46.0", cw_eq)
        trn = (mod / "common/terrain/00_terrain.txt").read_text(encoding="utf-8-sig").replace("\r\n", "\n")
        self.assertIn("attack = -0.15\n\t\t\t\tmovement = -0.10\n\t\t\t\tdefence = -0.15", trn)
        ger_f = (mod / "common/national_focus/GER_focus.txt").read_text(encoding="utf-8-sig")
        sch_blk = ger_f.split("id = DHGE_GER_v35_ic_schacht_1", 1)[1].split("cost =", 1)[0]
        self.assertIn("x = 20", sch_blk)
        self.assertIn("non_damaged_building_level", ger_f)
        wr = (mod / "common/scripted_effects/_War_Room_Operations_scripted_effects.txt").read_text(encoding="utf-8-sig")
        self.assertIn("type = Floating_Harbor_equipment_1", wr)
        self.assertNotIn("type = floating_harbor_equipment\n", wr)
        fra_f = (mod / "common/national_focus/DHGE_fra_focus.txt").read_text(encoding="utf-8")
        self.assertIn("has_character = FRA_Paul_Baudoin", fra_f)
        ach = (mod / "common/achievements/DHGE_v380_achievements.txt").read_text(encoding="utf-8-sig")
        ach_ids = _re.findall(r"^(DHGE_[A-Za-z0-9_]+)\s*=\s*\{", ach, _re.M)
        self.assertEqual(len(ach_ids), 41)
        self.assertIn("DHGE_nat_61_shattered_dawn_1970", ach_ids)

        # 10. uno medium/small TGA valid headers & dimensions
        for sub, exp_w, exp_h in (("medium", 41, 26), ("small", 10, 7)):
            raw = (mod / f"gfx/flags/{sub}/uno.tga").read_bytes()
            hdr = _struct.unpack("<BBBHHBHHHHBB", raw[:18])
            self.assertEqual((hdr[2], hdr[8], hdr[9], hdr[10], hdr[11] & 0x20), (2, exp_w, exp_h, 32, 0), sub)

        # 11. All 7 newly promoted files allowlisted
        for rel_l in (
            "common/ideas/_domestic_policy.txt",
            "common/ideas/_economic_policy.txt",
            "common/ideas/_recruitment_laws.txt",
            "common/scripted_effects/_war_room_operations_scripted_effects.txt",
            "common/terrain/00_terrain.txt",
            "common/units/equipment/air_attack_aircraft.txt",
            "events/aus_events.txt",
        ):
            self.assertIn(rel_l, _cm.ALLOWED_COLLISION_PATHS, rel_l)

    def test_v450_sprint1_perf_navy_wires_and_combat_t2(self):
        import re as _re
        import sys as _sys

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"
        tools_dir = repo / "tools"
        if str(tools_dir) not in _sys.path:
            _sys.path.insert(0, str(tools_dir))
        import check_mod as _cm

        # 1. Perf guards & daily map-mode elimination
        tpl_oa = (mod / "common/on_actions/DHGE_ai_templates_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("NOT = { has_country_flag = DH_Country_Optimised }", tpl_oa)
        dh_mon = (mod / "common/on_actions/DH_on_monthly.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_un_decol_month_lock", dh_mon)
        self.assertIn("# [v4.1.0 Patch 91] mark decolonized tags as freed", dh_mon)
        dh_mm = (mod / "common/map_modes/DH_Map_Modes.txt").read_text(encoding="utf-8")
        self.assertNotIn("update_daily = yes", dh_mm)
        self.assertGreaterEqual(dh_mm.count("update_daily = no"), 13)

        # 2. ai_equipment radar pairing + CA/BC/SS + ai_navy + expanded neutral borders
        dhge_ae = (mod / "common/ai_equipment/DHGE_ai_equipment.txt").read_text(encoding="utf-8")
        for sym in (
            "DHGE_CV_1940_NoRadar",
            "DHGE_DD_1940_ASW_NoRadar",
            "DHGE_DD_1945_Escort_NoRadar",
            "DHGE_CL_1940_NoRadar",
            "DHGE_CL_1945_NoRadar",
            "DHGE_BB_1940_NoRadar",
            "DHGE_SHBB_1945_NoRadar",
            "DHGE_CA_1940_Radar",
            "DHGE_BC_1940_Radar",
            "DHGE_SS_1940_Ocean",
        ):
            self.assertIn(sym, dhge_ae, sym)
        tf = (mod / "common/ai_navy/taskforce/DHGE_ai_taskforces.txt").read_text(encoding="utf-8")
        fl = (mod / "common/ai_navy/fleet/DHGE_ai_fleets.txt").read_text(encoding="utf-8")
        for s_txt in (tf, fl):
            sc = _re.sub(r"#.*", "", s_txt)
            self.assertEqual(sc.count("{"), sc.count("}"))
        self.assertIn("DHGE_Carrier_Strike", tf)
        self.assertIn("DHGE_carrier_strike_fleet", fl)
        nb = (mod / "common/ai_strategy/DHGE_v440_neutral_border_focus.txt").read_text(encoding="utf-8")
        # SPR & VIC removed in v4.7.0-s3b (v460_live P0-2a: non-existent static tags in DH caused 1,816 error.log lines)
        for tag in ("SPA", "D01", "SAU", "PER", "ARG", "CHL"):
            self.assertIn(f"tag = {tag}", nb)
        self.assertNotIn("tag = VIC", nb)
        self.assertNotIn("tag = SPR", nb)

        # 3. Eight Cold War / fiscal broken wires fixed
        for p in mod.rglob("*.txt"):
            t = p.read_text(encoding="utf-8-sig", errors="ignore")
            self.assertNotIn("DHGE_act2_started", t, str(p))
            self.assertNotIn("DHGE_v340_space_stage", t, str(p))
            self.assertNotIn("DHGE_v320_mefo_debt", t, str(p))
        v320_oa = (mod / "common/on_actions/DHGE_v320_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_v320_treasury_policy_dm", v320_oa)
        cw_dec = (mod / "common/decisions/DHGE_v340_coldwar_decisions.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_space_stage < 9", cw_dec)
        self.assertIn("DHGE_v300_econ_spheres_cat", cw_dec)
        cw_ev = (mod / "events/DHGE_v340_coldwar_events.txt").read_text(encoding="utf-8")
        self.assertNotIn("GFX_report_AUS_Anschluss_Vote", cw_ev)
        self.assertIn("DHGE_v290_treaty_hotline_signed", cw_ev)
        self.assertIn("DHGE_v290_escalate_defcon_effect", cw_ev)
        cw_eff = (mod / "common/scripted_effects/DHGE_v290_cw_engines_effects.txt").read_text(encoding="utf-8")
        recalc_blk = cw_eff.split("DHGE_v290_recalc_superpowers_effect =", 1)[1].split("set_variable = { global.DHGE_cw_track_id = 1 }", 1)[0]
        self.assertIn("has_global_flag = Victory_In_Europe_Day", recalc_blk)

        # 4. Land Combat Tier-2 + promoted allowlist
        cdef = (mod / "common/defines/DHGE_combat_defines.lua").read_text(encoding="utf-8")
        self.assertIn("ARMOR_VS_AVERAGE = 0.28", cdef)
        self.assertIn("PIERCING_THRESHOLDS", cdef)
        self.assertIn("max_organisation = 5", (mod / "common/units/UNIT_Medium_Armor.txt").read_text(encoding="utf-8"))
        self.assertIn("supply_consumption = 0.28", (mod / "common/units/UNIT_Medium_Armor.txt").read_text(encoding="utf-8"))
        smod = (mod / "common/modifiers/00_static_modifiers.txt").read_text(encoding="utf-8")
        self.assertIn("attrition = 0.35", smod)
        self.assertIn("ground_attack_factor = -0.65", smod)
        trn = (mod / "common/terrain/00_terrain.txt").read_text(encoding="utf-8-sig")
        atoll_blk = trn.split("atoll = {", 1)[1].split("water_fjords = {", 1)[0]
        self.assertIn("combat_width = 60", atoll_blk)
        self.assertIn("combat_support_width = 30", atoll_blk)

        for rel_l in (
            "common/on_actions/dh_on_monthly.txt",
            "common/map_modes/dh_map_modes.txt",
            "common/modifiers/00_static_modifiers.txt",
            "common/ai_equipment/light_cruiser_role.txt",
            "common/ai_equipment/destroyer_role.txt",
            "common/ai_equipment/heavy_cruiser_role.txt",
            "common/ai_equipment/battleship_role.txt",
        ):
            self.assertIn(rel_l, _cm.ALLOWED_COLLISION_PATHS, rel_l)

    def test_v450_sprint2_wave1_decouple_hq_and_mios(self) -> None:
        import json as _json
        import re as _re
        import sys as _sys

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"
        tools_dir = repo / "tools"
        if str(tools_dir) not in _sys.path:
            _sys.path.insert(0, str(tools_dir))
        import check_mod as _cm
        import dh_base_patch_specs as _bps

        # 1. descriptor_template.json (106 normalized sorted replace_paths; equipmentdesigner unlocked for NSB/BBA 0-byte vanilla sprites)
        tpl = _json.loads((tools_dir / "descriptor_template.json").read_text(encoding="utf-8"))
        rps = tpl["replace_paths"]
        self.assertEqual(len(rps), 106)
        self.assertEqual(len({r.lower() for r in rps}), 106)
        self.assertIn("gfx/interface/equipmentdesigner/graphic_db", rps)
        self.assertNotIn("gfx/interface/equipmentdesigner", rps)
        self.assertNotIn("gfx/interface/equipmentdesigner/tanks/designer", rps)
        self.assertFalse(any(r.endswith("/") for r in rps))
        for req_rp in (
            "common/equipment_groups",
            "common/units/names_railway_guns",
            "common/doctrines/subdoctrines/air",
            "common/doctrines/subdoctrines/land",
            "common/doctrines/subdoctrines/sea",
            "common/doctrines/subdoctrines/special_forces",
            "common/factions/icons",
            "common/factions/member_upgrades",
            "common/factions/member_upgrades/member_groups",
            "common/factions/rules/groups",
            "common/factions/upgrades/groups",
            "common/raids/categories",
        ):
            self.assertIn(req_rp, rps)

        # 2. Stale collision paths removed & Wave-1 promoted files intact (BOM-free, balanced)
        for stale in ("gfx/fx/mapname.shader", "gfx/fonts/mapdh_0.dds", "gfx/fonts/mapdh_3.fnt"):
            self.assertNotIn(stale, _cm.ALLOWED_COLLISION_PATHS)
        for rel in (
            "common/units/_AIR.txt",
            "common/units/_SEA.txt",
            "common/units/equipment/modules/00_ship_modules.txt",
            "common/doctrines/folders/doctrine_folders.txt",
            "common/factions/goals/faction_manifests.txt",
            "common/on_actions/00_on_actions.txt",
            "common/defines/01_DH.lua",
            "events/BUL_events.txt",
            "events/FIN_events.txt",
            "common/decisions/_Occupation_GER_decisions.txt",
            "common/decisions/_Formable_Nations_decisions.txt",
        ):
            raw = (mod / rel).read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"BOM in promoted {rel}")
            if rel.endswith(".txt"):
                nc = _re.sub(r"#[^\n]*", "", raw.decode("utf-8"))
                self.assertEqual(nc.count("{"), nc.count("}"), f"Unbalanced braces in {rel}")

        # 3. Retired Wave-1 patches removed; Patch 0 moved into base_patches
        for retired in (
            "_patch_dh_on_daily",
            "_patch_factions_120_rules_and_manifests",
            "_patch_v401_ger_rks_wartime",
            "_patch_diplo_action_sgui",
            "_patch_aircraft_missing_nodes",
            "_patch_sov_vlasov_decision_guard",
        ):
            self.assertFalse(hasattr(_bps, retired), f"Retired patch still exported: {retired}")
        self.assertIn("has_trait = winter_specialist", (mod / "common/decisions/SOV_decisions.txt").read_text(encoding="utf-8"))

        # 4. Army HQ P0 fixes (skill_bonus_factor 0.12, 5 enable_ability hooks, hq_armored_car, 9 tech unlocks, MAX_HQS=2)
        hq_txt = (mod / "common/units/_HQ.txt").read_text(encoding="utf-8")
        self.assertIn("skill_bonus_factor = 0.12", hq_txt)
        for ab in ("deeper_dig_in", "defense_in_depth", "extra_medics", "front_overrun", "rotating_reserves"):
            self.assertIn(f"enable_ability = {{ {ab} }}", hq_txt)
        self.assertIn("hq_armored_car = {", hq_txt)
        self.assertNotIn("La Resistance", hq_txt.split("hq_armored_car = {", 1)[1])

        tech_blob = "\n".join(
            (mod / "common/technologies" / tf).read_text(encoding="utf-8")
            for tf in ("LAND_Support_Companies.txt", "LAND_Armor.txt", "LAND_Special_Forces.txt")
        )
        for hq_u in (
            "hq_engineer", "hq_recon", "hq_military_police", "hq_maintenance",
            "hq_field_hospital", "hq_logistics", "hq_signal", "hq_motorized", "hq_paratrooper",
        ):
            self.assertRegex(tech_blob, rf"enable_subunits\s*=\s*\{{[^}}]*\b{hq_u}\b")
        dh_lua = (mod / "common/defines/01_DH.lua").read_text(encoding="utf-8")
        self.assertIn("NDefines.NAI.MAX_DEPLOYED_ARMY_HQS = 2", dh_lua)

        # 5. equipment_groups (18), MIOs (39 regional + 14 generic + 8 weights), unit_modifiers, EN/CN loc parity
        eg_txt = (mod / "common/equipment_groups/DHGE_equipment_groups.txt").read_text(encoding="utf-8")
        self.assertNotRegex(eg_txt, r"(airframe|tank_chassis)")
        self.assertEqual(len(_re.findall(r"^dhge_eq_[a-z0-9_]+\s*=\s*\{", eg_txt, _re.M)), 18)

        reg_txt = (mod / "common/military_industrial_organization/organizations/DHGE_v450_regional_mios.txt").read_text(encoding="utf-8")
        gen_txt = (mod / "common/military_industrial_organization/organizations/DHGE_v450_generic_mios.txt").read_text(encoding="utf-8")
        self.assertEqual(len(_re.findall(r"^DHGE_[a-z0-9_]+_mio\s*=\s*\{", reg_txt, _re.M)), 39)
        self.assertEqual(len(_re.findall(r"^DHGE_generic_[a-z0-9_]+_mio\s*=\s*\{", gen_txt, _re.M)), 14)

        abw_txt = (mod / "common/military_industrial_organization/ai_bonus_weights/DHGE_v450_ai_bonus_weights.txt").read_text(encoding="utf-8")
        for arch in ("fighter_equipment", "Attacker_equipment", "medium_armor_equipment", "DD_equipment", "BB_equipment"):
            self.assertIn(f"{arch} = {{", abw_txt)

        um_txt = (mod / "common/units/unit_modifiers/unit_modifiers.txt").read_text(encoding="utf-8")
        for bad_u in ("camelry", "irregular_infantry", "blackshirt_assault_battalion", "artillery_brigade"):
            self.assertNotIn(bad_u, um_txt)
        for good_u in ("modifier_army_sub_unit_infantry_attack_factor", "modifier_army_sub_unit_medium_armor_attack_factor"):
            self.assertIn(good_u, um_txt)

        en_raw = (mod / "localisation/english/DHGE_v450_engine_p0_l_english.yml").read_bytes()
        cn_raw = (mod / "localisation/simp_chinese/DHGE_v450_engine_p0_l_simp_chinese.yml").read_bytes()
        self.assertTrue(en_raw.startswith(b"\xef\xbb\xbf") and cn_raw.startswith(b"\xef\xbb\xbf"))
        en_keys = set(_re.findall(r"^\s+([A-Za-z0-9_]+):\d+\s+\"", en_raw[3:].decode("utf-8"), _re.M))
        cn_keys = set(_re.findall(r"^\s+([A-Za-z0-9_]+):\d+\s+\"", cn_raw[3:].decode("utf-8"), _re.M))
        self.assertEqual(en_keys, cn_keys)
        self.assertGreaterEqual(len(en_keys), 350)

    def test_v450_sprint3a_sgui_almanac_observer_audio_routing(self):
        import re as _re
        from collections import Counter as _Counter

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        # 1. 45/45 Art-Batch D-1 sprites wired & 0 GFX_tiled_* remaining in DHGE_*.gui
        gfx_txt = (mod / "interface/DHGE_v430_batch_d_sgui.gfx").read_text(encoding="utf-8-sig")
        d1_sprites = set(_re.findall(r'name\s*=\s*"(GFX_DHGE_d_[^"]+)"', gfx_txt))
        self.assertEqual(len(d1_sprites), 45)
        gui_files = sorted((mod / "interface").glob("DHGE_*.gui"))
        self.assertGreater(len(gui_files), 20)
        all_gui = "\n".join(fp.read_text(encoding="utf-8-sig") for fp in gui_files)
        used_d1 = set(_re.findall(r'\b(GFX_DHGE_d_[A-Za-z0-9_]+)\b', all_gui))
        self.assertEqual(d1_sprites - used_d1, set())
        for fp in gui_files:
            txt = fp.read_text(encoding="utf-8-sig")
            self.assertNotIn("GFX_tiled_", txt, f"GFX_tiled_ left in {fp.name}")

        # 2. World Almanac Tab 5 (Casualties & War Cost) + array cleanup
        alm_gui = (mod / "interface/DHGE_almanac.gui").read_text(encoding="utf-8-sig")
        alm_sgui = (mod / "common/scripted_guis/DHGE_almanac_gui.txt").read_text(encoding="utf-8-sig")
        alm_eff = (mod / "common/scripted_effects/DHGE_v260_almanac_effects.txt").read_text(encoding="utf-8-sig")
        alm_loc = (mod / "common/scripted_localisation/DHGE_v260_almanac_loc.txt").read_text(encoding="utf-8-sig")
        for tok in ("DHGE_alm_tab_5_btn", "DHGE_alm_cas_panel", "DHGE_alm_bench_btn", "DHGE_alm_cas_grid", "DHGE_alm_cas_entry"):
            self.assertIn(tok, alm_gui)
        self.assertIn("DHGE_alm_tab_5_btn_click", alm_sgui)
        self.assertIn("DHGE_alm_cas_panel_visible", alm_sgui)
        self.assertIn("DHGE_v260_almanac_sample_cas", alm_eff)
        self.assertIn("casualties_k", alm_eff)
        self.assertIn("clear_array = DHGE_alm_cas_tags", alm_eff)
        self.assertIn("DHGE_GetAlmanacHistBench", alm_loc)

        # 3. Observer HUD silencer (zero invalid is_observer anywhere in mod/) & SE dispatcher fixes
        rules_txt = (mod / "common/game_rules/DHGE_v220_game_rules.txt").read_text(encoding="utf-8-sig")
        for tok in ("DHGE_rule_observer_hud", "DHGE_OBS_SILENT_TOAST", "DHGE_OBS_FULL_MODALS", "DHGE_OBS_MINIMAL_TICKER"):
            self.assertIn(tok, rules_txt)
        for sub in ("common", "events", "interface"):
            for fp in sorted((mod / sub).rglob("*")):
                if fp.is_file() and fp.suffix.lower() in (".txt", ".gui"):
                    code = _re.sub(r"#[^\n]*", "", fp.read_text(encoding="utf-8-sig", errors="replace"))
                    self.assertNotRegex(code, r"\bis_observer\b", f"Invalid is_observer in {fp.relative_to(mod)}")
        redux_eff = (mod / "common/scripted_effects/DHGE_redux_ui_effects.txt").read_text(encoding="utf-8-sig")
        self.assertIn("DHGE_play_super_event_sound_v380_effect = yes", redux_eff)
        self.assertLess(
            redux_eff.index("DHGE_se_id > 80"),
            redux_eff.index("DHGE_se_id > 60"),
        )
        v380_eff = (mod / "common/scripted_effects/DHGE_v380_superevents_effects.txt").read_text(encoding="utf-8-sig")
        self.assertIn("clear_variable = global.DHGE_se_pending", v380_eff)

        # 4. 95/95 Super-Event WAV zero-byte remap (max count <= 2, total 120 slots)
        se_paths = (
            mod / "common/scripted_effects/DHGE_redux_ui_effects.txt",
            mod / "common/scripted_effects/DHGE_v290_superevents_effects.txt",
            mod / "common/scripted_effects/DHGE_v300_superevents_effects.txt",
            mod / "common/scripted_effects/DHGE_v380_superevents_effects.txt",
        )
        counts = _Counter()
        for sp in se_paths:
            counts.update(_re.findall(r'scoped_sound_effect\s*=\s*"(EVENTSOUND_[^"]+)"', sp.read_text(encoding="utf-8")))
        self.assertEqual(sum(counts.values()), 120)
        self.assertEqual(len(counts), 95)
        self.assertLessEqual(max(counts.values()), 2)

        # 5. P0 Puppet & Country Focus Routing
        self.assertIn("tag = MBF", (mod / "common/national_focus/DHGE_commissariat_focus.txt").read_text(encoding="utf-8"))
        asia_txt = (mod / "common/national_focus/DHGE_asia_regional_focus.txt").read_text(encoding="utf-8")
        self.assertIn("add = 22", asia_txt)
        self.assertIn("tag = PHC", asia_txt)
        self.assertIn("tag = BRC", asia_txt)
        self.assertNotIn("tag = AHD", asia_txt)
        self.assertIn("is_subject_of = ITA", (mod / "common/national_focus/DHGE_axis_collab_focus.txt").read_text(encoding="utf-8"))
        raj_txt = (mod / "common/national_focus/DHGE_raj_focus.txt").read_text(encoding="utf-8")
        self.assertRegex(raj_txt, r"add\s*=\s*30\s+tag\s*=\s*AHD")
        isr_txt = (mod / "common/national_focus/DHGE_act2_yalta_isr_focus.txt").read_text(encoding="utf-8")
        self.assertRegex(isr_txt, r"add\s*=\s*35\s+original_tag\s*=\s*ISR")

        # 6. EN/CN BOM & key parity for DHGE_v450_sprint3a_l_*.yml
        en_raw = (mod / "localisation/english/DHGE_v450_sprint3a_l_english.yml").read_bytes()
        cn_raw = (mod / "localisation/simp_chinese/DHGE_v450_sprint3a_l_simp_chinese.yml").read_bytes()
        self.assertTrue(en_raw.startswith(b"\xef\xbb\xbf") and cn_raw.startswith(b"\xef\xbb\xbf"))
        en_keys = set(_re.findall(r"^\s+([A-Za-z0-9_]+):\d+\s+\"", en_raw[3:].decode("utf-8"), _re.M))
        cn_keys = set(_re.findall(r"^\s+([A-Za-z0-9_]+):\d+\s+\"", cn_raw[3:].decode("utf-8"), _re.M))
        self.assertEqual(en_keys, cn_keys)
        self.assertGreaterEqual(len(en_keys), 35)

    def test_v450_sprint3b_model_b_ger_and_focus_guards(self):
        import hashlib as _hashlib
        import json as _json
        import re as _re
        import check_mod as _cm
        from pdx_parser import children_of as _children_of, parse_file as _parse_file

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        # 1. Three permanent focus CI guards pass cleanly on real mod/
        self.assertEqual(_cm.check_focus_model_b_guard(mod), [])
        self.assertEqual(_cm.check_puppet_tree_routing_guard(mod), [])
        self.assertEqual(_cm.check_shadow_focus_tree_guard(mod), [])

        # 2. Negative fixture assertions for focus-model-b-guard & shadow-focus-tree-guard
        with tempfile.TemporaryDirectory() as tmp:
            fake_mod = Path(tmp)
            nf_dir = fake_mod / "common/national_focus"
            ev_dir = fake_mod / "events"
            nf_dir.mkdir(parents=True)
            ev_dir.mkdir(parents=True)
            (nf_dir / "DHGE_bad_dual.txt").write_text(
                "focus_tree = {\n"
                "\tid = DHGE_bad_tree\n"
                "\tfocus = {\n"
                "\t\tid = DHGE_bad_dual_node\n"
                "\t\tallow_branch = { always = yes }\n"
                "\t\tprerequisite = { focus = DHGE_root }\n"
                "\t}\n"
                "}\n",
                encoding="utf-8",
            )
            (ev_dir / "DHGE_bad_shadow.txt").write_text(
                "country_event = {\n"
                "\tid = DHGE_bad_shadow.1\n"
                "\toption = {\n"
                "\t\tload_focus_tree = { tree = USA_focus keep_completed = no }\n"
                "\t}\n"
                "}\n",
                encoding="utf-8",
            )
            mb_errs = _cm.check_focus_model_b_guard(fake_mod)
            self.assertEqual(len(mb_errs), 1)
            self.assertIn("[focus-model-b-guard]", mb_errs[0])
            sh_errs = _cm.check_shadow_focus_tree_guard(fake_mod)
            self.assertEqual(len(sh_errs), 1)
            self.assertIn("[shadow-focus-tree-guard]", sh_errs[0])

        # 3. All 4 v340-v370 shared focus files have 0 unguarded root shared_focuses
        for fn in (
            "DHGE_v340_yalta_expansion_focus.txt",
            "DHGE_v350_ger_alt_expansion.txt",
            "DHGE_v360_four_majors_focus.txt",
            "DHGE_v370_axis_asia_focus.txt",
        ):
            fp = mod / "common/national_focus" / fn
            unguarded = []
            for n in _parse_file(fp):
                if n.key == "shared_focus" and isinstance(n.value, list):
                    cks = {c.key for c in _children_of(n)}
                    if "prerequisite" not in cks and "allow_branch" not in cks:
                        unguarded.append(n.line)
            self.assertEqual(unguarded, [], f"Unguarded shared_focus roots in {fn}: {unguarded}")

        # 4. GER_focus.txt cabinet inlay mounted, 0 cost >= 60, and receipt sha256 synced
        ger_fp = mod / "common/national_focus/GER_focus.txt"
        ger_bytes = ger_fp.read_bytes()
        self.assertFalse(ger_bytes.startswith(b"\xef\xbb\xbf"))
        ger_txt = ger_bytes.decode("utf-8")
        self.assertIn("DHGE_ger_cabinet_inlay_window", ger_txt)
        long_costs = [int(c) for c in _re.findall(r"^\t\tcost\s*=\s*(\d+)\b", ger_txt, _re.M) if int(c) >= 60]
        self.assertEqual(long_costs, [])
        rec = _json.loads((repo / "baseline/override_receipts.json").read_text(encoding="utf-8"))
        ger_rec = rec["overrides"]["common/national_focus/GER_focus.txt"]
        self.assertEqual(_hashlib.sha256(ger_bytes).hexdigest(), ger_rec["current_sha256"])

        # 5. Human-only monthly layout dirty refresh in DHGE_v250_superevents_on_actions.txt
        se_oa = (mod / "common/on_actions/DHGE_v250_superevents_on_actions.txt").read_text(encoding="utf-8")
        self.assertRegex(se_oa, r"on_monthly\s*=\s*\{\s*effect\s*=\s*\{\s*if\s*=\s*\{\s*limit\s*=\s*\{\s*is_ai\s*=\s*no\s*\}\s*mark_focus_tree_layout_dirty\s*=\s*yes")

    def test_v450_sprint3c_v441_live_p0_p3_fixes(self):
        import json as _json
        import re as _re
        import sys as _sys

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"
        if str(repo / "tools") not in _sys.path:
            _sys.path.insert(0, str(repo / "tools"))
        import check_mod as _cm  # noqa: E402

        # 1. WJW political gate + partition sweep CHI-defeated + cooldown + contiguous catch-all
        pup_eff = (mod / "common/scripted_effects/DHGE_v403_axis_puppets_effects.txt").read_text(encoding="utf-8")
        self.assertIn("has_global_flag = DHGE_v440_wjw_political_ready", pup_eff)
        self.assertIn("has_global_flag = DHGE_v450_jap_china_sweep_cd", pup_eff)
        self.assertIn("DHGE_v450_install_jap_warlord_collab_leader_effect = yes", pup_eff)
        self.assertIn("DHGE_v450_ita_igr_fallback_effect = {", pup_eff)
        self.assertIn("OR = { NOT = { country_exists = NOR } NOR = { has_capitulated = yes } }", pup_eff)

        pup_oa = (mod / "common/on_actions/DHGE_v403_axis_puppets_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("set_global_flag = { flag = DHGE_v450_jap_china_sweep_cd value = 1 days = 10 }", pup_oa)
        self.assertIn("DHGE_ETH_AXIS_PUPPET_RESTORED", pup_oa)
        self.assertIn("overlord = { end_puppet = ETH }", pup_oa)

        # 2. Collaborator leaders scripted effect covers all 5 warlord clients cleanly
        ldr_eff = (mod / "common/scripted_effects/DHGE_v450_china_collab_leader_effects.txt").read_text(encoding="utf-8")
        for cid in ("GXC_Li_Zongren", "SCP_Liu_Xiang", "YUN_Long_Yun", "XIJ_Sheng_Shicai", "DHGE_GXC_Huang_Dawei", "DHGE_SCP_Zhou_Shichang", "DHGE_YUN_Miao_Bin", "DHGE_GSU_Ma_Liang", "DHGE_XIJ_Takayoshi_Matsumuro"):
            self.assertIn(cid, ldr_eff)

        # 3. Middle East breakthrough excludes IRQ & historical Turkey neutrality
        v304_oa = (mod / "common/on_actions/DHGE_v304_on_actions.txt").read_text(encoding="utf-8")
        me_sec = v304_oa.split("# 2. Axis Middle East Breakthrough", 1)[1].split("# 2b.", 1)[0]
        self.assertNotIn("is_in_faction_with = GER", me_sec)
        strat_ev = (mod / "events/DHGE_v304_strategic_reactions_events.txt").read_text(encoding="utf-8")
        self.assertIn("date < 1944.6.1", strat_ev)

        # 4. AOI excluded from DHGE_ANNEX_DECISION + NOR surrender_limit lowered
        annex_dec = (mod / "common/decisions/DHGE_annexations_decisions.txt").read_text(encoding="utf-8")
        self.assertIn("original_tag = AOI", annex_dec)
        nor_ideas = (mod / "common/ideas/DHGE_nor_ideas.txt").read_text(encoding="utf-8")
        self.assertIn("surrender_limit = -0.10", nor_ideas)

        # 5. Promoted JAP.txt & _System_events.txt allowlisted, receipted, 0 MTTH & dispatcher active
        self.assertIn("common/ideas/jap.txt", _cm.ALLOWED_COLLISION_PATHS)
        self.assertIn("events/_system_events.txt", _cm.ALLOWED_COLLISION_PATHS)
        jap_ideas = (mod / "common/ideas/JAP.txt").read_text(encoding="utf-8")
        self.assertIn("conscription = 0.005", jap_ideas)
        sys_ev = (mod / "events/_System_events.txt").read_text(encoding="utf-8")
        self.assertNotIn("mean_time_to_happen", sys_ev)
        self.assertTrue((mod / "common/on_actions/DHGE_v450_system_events_on_actions.txt").is_file())

        # 6. Vichy hard cap & verified North Africa prioritize_location IDs
        vic_ideas = (mod / "common/ideas/DHGE_v430_ideas.txt").read_text(encoding="utf-8")
        self.assertIn("conscription_factor = -0.95", vic_ideas)
        self.assertIn("DHGE_v450_ger_ploesti_cutoff", vic_ideas)
        v302_oa = (mod / "common/on_actions/DHGE_v302_autowar_sov_on_actions.txt").read_text(encoding="utf-8")
        for loc_id in ("1145", "13878", "7069", "13668", "7180", "4948"):
            self.assertIn(f"prioritize_location = {loc_id}", v302_oa)
        self.assertIn("eject_allies_neutral", v302_oa)

        # 7. Fuel telemetry, reworked fuel laws, scaled req_ploesti_oil & 01_DH.lua buffers
        wb_oa = (mod / "common/on_actions/DHGE_war_balance_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_TELEMETRY_FUEL", wb_oa)
        self.assertIn("fuel_k=[?fuel_k|1]", wb_oa)
        self.assertIn("rlaw=[?DHGE_tel_rlaw|0]", wb_oa)
        exp_laws = (mod / "common/ideas/DHGE_expanded_laws.txt").read_text(encoding="utf-8")
        fuel_laws_sec = exp_laws.split("DHGE_law_fuel_voluntary", 1)[1].split("# 3. 4-Tier Recruit", 1)[0]
        self.assertNotIn("fuel_gain_factor", fuel_laws_sec)
        exp_dec = (mod / "common/decisions/DHGE_v301_ger_exploit_decisions.txt").read_text(encoding="utf-8")
        self.assertIn("add_fuel = 6000", exp_dec)
        lua_01 = (mod / "common/defines/01_DH.lua").read_text(encoding="utf-8")
        self.assertIn("WANTED_MAX_FUEL_BUFFER_IN_DAYS_FOR_ARMY_MAX_CONSUMPTION = 120", lua_01)

        # 8. JAP naval dockyard focus, subject trade opinion & P3 SE16 / EQG / motorized texture / 172 CN tech loc
        con_ai = (mod / "common/ai_strategy/DHGE_ai_construction.txt").read_text(encoding="utf-8")
        self.assertIn("type = building_target id = air_base value = 4", con_ai)
        self.assertTrue((mod / "common/opinion_modifiers/DHGE_v450_trade_opinions.txt").is_file())
        self.assertIn("is_historical_focus_on = no\n\t\t\t\t\t\t\thas_country_flag = DHGE_USA_garner_revolt_active", (mod / "common/on_actions/DHGE_v250_superevents_on_actions.txt").read_text(encoding="utf-8"))
        mot_dds = mod / "gfx/interface/archetype_motorized_equipment.dds"
        self.assertTrue(mot_dds.is_file() and mot_dds.read_bytes()[:4] == b"DDS ")

        # All 172 keys previously in zzz_DHGE_tech_cn_fill are consolidated into the 6 promoted CN replace/_*.yml files
        for fn in (
            "_Research_l_simp_chinese.yml",
            "_Technologies_Air_l_simp_chinese.yml",
            "_Technologies_Armor_l_simp_chinese.yml",
            "_Technologies_Artillery_l_simp_chinese.yml",
            "_Technologies_Infantry_l_simp_chinese.yml",
            "_Technologies_Naval_l_simp_chinese.yml",
        ):
            rp = f"localisation/simp_chinese/replace/{fn}"
            self.assertIn(rp.lower(), _cm.ALLOWED_REPLACE_LOC_PATHS)
        _, _, res_vals = _cm.parse_loc_file_with_values(mod / "localisation/simp_chinese/replace/_Research_l_simp_chinese.yml")
        self.assertEqual(res_vals.get("Recon_1900"), "侦察连")
        self.assertEqual(res_vals.get("Analytical_Engine_Computing_Unit"), "分析机计算单元")

    def test_v450_sprint3d_mtth_ci_guards_and_scorecard(self):
        import json as _json
        import re as _re
        import struct as _struct
        import sys as _sys
        import tempfile as _tempfile
        from pathlib import Path as _Path

        tools_dir = _Path(__file__).resolve().parent
        if str(tools_dir) not in _sys.path:
            _sys.path.insert(0, str(tools_dir))
        import check_mod as _cm
        import parse_live_telemetry as _plt
        from base_patches import puppet_unification as _pu

        repo = tools_dir.parent
        mod = repo / "mod"

        # 1. Zero mean_time_to_happen in mod/events/*.txt & exact 41+1 dispatches
        for p in sorted((mod / "events").glob("*.txt")):
            nc = "\n".join(ln.split("#", 1)[0] for ln in p.read_text(encoding="utf-8-sig").splitlines())
            self.assertNotIn("mean_time_to_happen", nc, f"Leftover MTTH in {p.name}")

        sys_oa = (mod / "common/on_actions/DHGE_v450_system_events_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("id = SYSTEM_Economic_Laws.3", sys_oa)

        base_oa = (mod / "common/on_actions/DHGE_v450_base_mtth_on_actions.txt").read_text(encoding="utf-8")
        ev_calls = _re.findall(r"(?:country_event|news_event)\s*=\s*\{\s*id\s*=\s*([^\s}]+)", base_oa)
        unique_evs = set(ev_calls)
        self.assertEqual(len(unique_evs), 41)
        self.assertIn("AUS_Politics.5", unique_evs)
        self.assertEqual(len({e for e in unique_evs if e.startswith("JAP_SOV_")}), 9)
        self.assertEqual(len({e for e in unique_evs if e.startswith("Political.")}), 14)
        self.assertEqual(len({e for e in unique_evs if e.startswith("GER_SOV_War.")}), 2)
        self.assertEqual(len({e for e in unique_evs if e.startswith("AI_Divisions.")}), 15)

        spa_txt = (mod / "events/SPA_events.txt").read_text(encoding="utf-8")
        self.assertIn("industrial_complex > 0", spa_txt)
        gsw_txt = (mod / "events/GER_SOV_War_events.txt").read_text(encoding="utf-8")
        self.assertIn("has_non_aggression_pact_with = JAP", gsw_txt)
        self.assertFalse(hasattr(_pu, "_patch_v420_ai_tank_template_fallback"))

        # 2. Synthetic unit tests for all 11 new §9.6 CI guards
        with _tempfile.TemporaryDirectory() as tmp:
            troot = _Path(tmp)
            tmod = troot / "mod"
            (tmod / "common/national_focus").mkdir(parents=True)
            (tmod / "common/ai_equipment").mkdir(parents=True)
            (tmod / "common/units/equipment/modules").mkdir(parents=True)
            (tmod / "common/defines").mkdir(parents=True)
            (tmod / "common/ai_strategy").mkdir(parents=True)
            (tmod / "common/on_actions").mkdir(parents=True)
            (tmod / "common/scripted_guis").mkdir(parents=True)
            (tmod / "events").mkdir(parents=True)
            (tmod / "gfx/fonts").mkdir(parents=True)
            (tmod / "gfx/interface").mkdir(parents=True)
            (tmod / "localisation/simp_chinese").mkdir(parents=True)
            (troot / "tools/base_patches").mkdir(parents=True)

            # Focus coord collision + allow_branch + density budget
            (tmod / "common/national_focus/DHGE_v450_bad.txt").write_text(
                "focus_tree = {\n"
                "\tid = test_tree\n"
                "\tfocus = { id = F1 x = 2 y = 0 cost = 60 completion_reward = { add_political_power = 10 } }\n"
                "\tfocus = { id = F2 x = 2 y = 0 cost = 60 completion_reward = { add_political_power = 10 } }\n"
                "\tfocus = { id = F3 x = 4 y = 21 cost = 35 completion_reward = {} }\n"
                "\tfocus = { id = F4 x = 6 y = 0 allow_branch = { tag = NFL } completion_reward = { army_experience = 5 } }\n"
                "\tfocus = { id = F5 x = 6 y = 0 allow_branch = { tag = RHD } completion_reward = { navy_experience = 5 } }\n"
                "}\n",
                encoding="utf-8",
            )
            c_errs = _cm.check_focus_coord_collision_guard(tmod)
            self.assertEqual(len(c_errs), 1)
            self.assertIn("['F1', 'F2']", c_errs[0])
            d_errs = _cm.check_focus_density_budget_guard(tmod)
            self.assertTrue(any("empty completion_reward" in e for e in d_errs))
            self.assertTrue(any("stat_only ratio" in e for e in d_errs))
            self.assertTrue(any("cost>=60 ratio" in e for e in d_errs))
            self.assertTrue(any("y_max=21" in e for e in d_errs))

            # ai_equipment_slots
            (tmod / "common/units/equipment/sea_test.txt").write_text(
                "equipments = {\n"
                "\tship_hull_light = {\n"
                "\t\tmodule_slots = {\n"
                "\t\t\tslot_a = { allowed_module_categories = { cat_light } }\n"
                "\t\t}\n"
                "\t}\n"
                "\tDD_1 = { parent = ship_hull_light module_slots = { slot_a = inherit } }\n"
                "}\n",
                encoding="utf-8",
            )
            (tmod / "common/units/equipment/modules/00_ship_modules.txt").write_text(
                "equipment_modules = {\n"
                "\tmod_ok = { category = cat_light }\n"
                "\tmod_bad = { category = cat_heavy }\n"
                "}\n",
                encoding="utf-8",
            )
            (tmod / "common/ai_equipment/test_eq.txt").write_text(
                "dd_grp = {\n\tV1 = {\n\t\ttarget_variant = {\n\t\t\ttype = DD_1\n\t\t\tmodules = { slot_a = mod_bad }\n\t\t}\n\t}\n}\n",
                encoding="utf-8",
            )
            eq_errs = _cm.check_ai_equipment_slots(tmod)
            self.assertEqual(len(eq_errs), 1)
            self.assertIn("mod_bad", eq_errs[0])

            # defines_duplicates
            (tmod / "common/defines/01_DH.lua").write_text("NDefines.NMilitary.TEST_VAL = -1.0\n", encoding="utf-8")
            (tmod / "common/defines/DHGE_a.lua").write_text(
                "NDefines.NMilitary.TEST_VAL = 1.0\nNDefines.NMilitary.DUP_SAME = 2\nNDefines.NMilitary.DUP_SAME = 3\n",
                encoding="utf-8",
            )
            (tmod / "common/defines/DHGE_b.lua").write_text("NDefines.NMilitary.TEST_VAL = 2.0\n", encoding="utf-8")
            def_errs = _cm.check_defines_duplicates(tmod)
            self.assertTrue(any("same file" in e for e in def_errs))
            self.assertTrue(any("cross-file duplicate" in e for e in def_errs))
            self.assertTrue(any("sign flip" in e for e in def_errs))

            # ai_strategy_min_factories_sum
            (tmod / "common/ai_strategy/test_ais.txt").write_text(
                "strat_over = {\n"
                "\tai_strategy = { type = equipment_production_min_factories_archetype id = fighter_equipment value = 30 }\n"
                "\tai_strategy = { type = equipment_production_min_factories_archetype id = fighter_equipment value = 25 }\n"
                "}\n",
                encoding="utf-8",
            )
            self.assertEqual(len(_cm.check_ai_strategy_min_factories_sum(tmod)), 1)

            # error_log_regression
            err_fp = troot / "error.log"
            err_fp.write_text(
                "[01:00:00][1936.01.01.01]: AI tried to post an invalid command: foo\n"
                "[01:00:00][1936.01.01.01]: Dropped command: bar\n"
                "[01:00:00][1936.01.01.01]: Steam overlay not initialized\n"
                "[01:00:00][1936.01.01.01]: Invalid scope in events/DHGE_test.txt line 12\n",
                encoding="utf-8",
            )
            er_cls = _cm.check_error_log_regression(err_fp)
            self.assertFalse(er_cls["ok"])
            self.assertEqual(er_cls["counts"]["engine_ai_invalid"], 1)
            self.assertEqual(er_cls["counts"]["engine_cmd_drop"], 1)
            self.assertEqual(er_cls["counts"]["external_env"], 1)
            self.assertEqual(er_cls["counts"]["mod_script_error"], 1)

            # mtth & on_actions perf
            (tmod / "events/bad.txt").write_text("country_event = { id = bad.1 mean_time_to_happen = { days = 5 } }\n", encoding="utf-8")
            (tmod / "common/on_actions/bad_oa.txt").write_text("on_actions = { on_daily = { effect = {} } }\n", encoding="utf-8")
            perf_errs = _cm.check_mtth_and_on_actions_perf(tmod)
            self.assertEqual(len(perf_errs), 2)

            # encoding & DDS headers (BOM + fake DDS + NPOT mipmap)
            (tmod / "events/bom.txt").write_bytes(b"\xef\xbb\xbfcountry_event = {}\n")
            (tmod / "localisation/simp_chinese/bad_l_simp_chinese.yml").write_bytes(b'l_simp_chinese:\n k:0 "x"\n')
            (tmod / "gfx/interface/fake.dds").write_bytes(b"NOTDDS")
            npot_hdr = bytearray(128)
            npot_hdr[0:4] = b"DDS "
            _struct.pack_into("<III", npot_hdr, 12, 100, 120, 128)  # h=100, w=120 NPOT
            _struct.pack_into("<I", npot_hdr, 28, 4)  # mipMapCount=4 (>1)
            (tmod / "gfx/interface/npot_mip.dds").write_bytes(bytes(npot_hdr))
            enc_errs = _cm.check_encoding_and_dds_headers(tmod)
            self.assertEqual(len(enc_errs), 4)

            # sgui hygiene
            (tmod / "common/scripted_guis/DHGE_bad_sgui.txt").write_text(
                "scripted_gui = {\n\tbad_win = {\n\t\tupdate_daily = yes\n\t\tai_enabled = { always = yes }\n\t}\n}\n",
                encoding="utf-8",
            )
            sg_errs = _cm.check_sgui_hygiene_guard(tmod)
            self.assertTrue(len(sg_errs) >= 3)

            # cjk font glyph guard (20013='中', miss '测', allow legacy '瞭')
            (tmod / "gfx/fonts/fzyh_16.fnt").write_text("char id=20013 x=0 y=0\n", encoding="utf-8")
            (tmod / "localisation/simp_chinese/cjk_l_simp_chinese.yml").write_bytes(
                b"\xef\xbb\xbf" + 'l_simp_chinese:\n K_OK:0 "中瞭测"\n'.encode("utf-8")
            )
            cjk_errs = _cm.check_cjk_font_glyph_guard(tmod)
            self.assertEqual(len(cjk_errs), 1)
            self.assertIn("测", cjk_errs[0])
            self.assertNotIn("瞭", cjk_errs[0])

            # replace_path + patch/verifier parity
            (troot / "tools/descriptor_template.json").write_text(
                _json.dumps({"replace_paths": ["common/abilities/", "common/abilities/"]}),
                encoding="utf-8",
            )
            (troot / "tools/base_patches/__init__.py").write_text(
                "def apply_all_base_patches(out_mod):\n\t_patch_foo(out_mod)\ndef verify_all_base_patches(out_mod):\n\treturn []\n",
                encoding="utf-8",
            )
            rp_errs = _cm.check_replace_path_and_patch_verifier_guard(tmod, project_root=troot)
            self.assertTrue(any("descriptor_template.json" in e for e in rp_errs))
            self.assertTrue(any("_patch_foo" in e for e in rp_errs))

            # 3. Telemetry 2.0 historical_milestones.json & dual-track scorecard
            ms_data = _json.loads((repo / "tools/historical_milestones.json").read_text(encoding="utf-8"))
            self.assertEqual(sum(int(m["points"]) for m in ms_data["milestones"]), 100)

            run_dir = troot / "run_demo"
            (run_dir / "logs_final").mkdir(parents=True)
            (run_dir / "hoi4_perf_accel_days.csv").write_text(
                "date,ms\n1940-01-01,600\n1940-01-02,300\n",
                encoding="utf-8",
            )
            (run_dir / "logs_final/error.log").write_text(
                "[01:00:00][1940.06.01.01]: Steam cloud ok\n",
                encoding="utf-8",
            )
            (run_dir / "logs_final/game.log").write_text(
                "[01:00:00][1937.07.15.01]: DHGE_DECLARE_WAR initiator=JAP target=CHI date=1\n"
                "[01:00:05][1942.02.01.01]: DHGE_TELEMETRY_ANNUAL date=1 GER divs=50\n",
                encoding="utf-8",
            )
            sc = _plt.compute_scorecard(run_dir)
            self.assertEqual(sc["max_score"], 100)
            self.assertEqual(sc["dual_track_speed"]["track"], "hoi4_perf_accel_days.csv")
            self.assertAlmostEqual(sc["dual_track_speed"]["month_start_spike"], 2.0, places=2)
            self.assertIn("Telemetry 2.0 Scorecard", _plt.render_scorecard_markdown(sc))

        v441_dir = repo / "tests/runs/v441_live"
        if v441_dir.is_dir():
            sc_live = _plt.compute_scorecard(v441_dir)
            self.assertEqual(sc_live["max_score"], 100)
            self.assertGreater(sc_live["score"], 0)
            self.assertLessEqual(sc_live["score"], 100)

    def test_v450_sprint3e_zero_base_mtth(self):
        import re as _re
        import sys as _sys
        from pathlib import Path as _Path

        tools_dir = _Path(__file__).resolve().parent
        if str(tools_dir) not in _sys.path:
            _sys.path.insert(0, str(tools_dir))
        import check_mod as _cm
        import base_patches as _bp

        repo = tools_dir.parent
        mod = repo / "mod"
        sa_ev = repo / "release_standalone/ShatteredDawn/events"

        promoted_8 = (
            "_UN_events.txt",
            "CHI_events.txt",
            "ENG_events.txt",
            "FRA_events.txt",
            "GER_events.txt",
            "ITA_events.txt",
            "JAP_events.txt",
            "USA_events.txt",
        )
        for fn in promoted_8:
            fp = mod / "events" / fn
            self.assertTrue(fp.is_file(), f"Missing promoted {fn}")
            raw = fp.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"BOM in {fn}")
            nc = "\n".join(ln.split("#", 1)[0] for ln in raw.decode("utf-8").splitlines())
            self.assertNotIn("mean_time_to_happen", nc, f"Leftover MTTH in {fn}")

        # Zero MTTH across ALL non-overridden standalone events as well
        if sa_ev.is_dir():
            mod_ev_names = {p.name.lower() for p in (mod / "events").glob("*.txt")}
            for sp in sorted(sa_ev.glob("*.txt")):
                if sp.name.lower() not in mod_ev_names:
                    s_nc = "\n".join(
                        ln.split("#", 1)[0]
                        for ln in sp.read_text(encoding="utf-8-sig", errors="replace").splitlines()
                    )
                    self.assertNotIn("mean_time_to_happen", s_nc, f"Non-overridden SA MTTH in {sp.name}")

        oa_txt = (mod / "common/on_actions/DHGE_v450_major_mtth_on_actions.txt").read_text(encoding="utf-8")
        ev_calls = _re.findall(r"(country_event|news_event)\s*=\s*\{\s*id\s*=\s*([^\s}]+)", oa_txt)
        self.assertEqual(len(ev_calls), 22)
        self.assertEqual(len({eid for _, eid in ev_calls}), 22)
        self.assertEqual(sum(1 for kind, _ in ev_calls if kind == "news_event"), 7)
        self.assertEqual(sum(1 for kind, _ in ev_calls if kind == "country_event"), 15)

        # JAP_Panay_Incident.1 triggers for USA, never under JAP
        usa_sec = oa_txt.split("limit = { original_tag = USA }", 1)[1].split("limit = { has_country_flag = USA_Cash_and_Carry }", 1)[0]
        self.assertIn("id = JAP_Panay_Incident.1", usa_sec)

        ger_txt = (mod / "events/GER_events.txt").read_text(encoding="utf-8")
        ger_nc = "\n".join(ln.split("#", 1)[0] for ln in ger_txt.splitlines())
        self.assertNotIn("create_import", ger_nc)
        self.assertIn("has_idea = GER_Kurt_von_Schleicher_Deputy", ger_txt.split("\n\tid = GER_Reichskanzler_Hitler.5", 1)[1].split("\n}", 1)[0])

        un_txt = (mod / "events/_UN_events.txt").read_text(encoding="utf-8")
        self.assertNotIn("party_popularity@fascism", un_txt)

        usa_txt = (mod / "events/USA_events.txt").read_text(encoding="utf-8")
        for adv_id in ("USA_John_Nance_Garner_Deputy", "USA_Charles_L_McNary_Deputy"):
            self.assertIn(f"has_idea = {adv_id}", usa_txt)
        self.assertEqual(_cm.check_advisor_slot_and_deactivate_guard(mod), [])

        for retired in (
            "_patch_v303_chi_fujian_isolation",
            "_patch_v303_jap_indochina_vin_clean_peace",
            "_patch_anschluss_historical_peace",
            "_patch_v302_usa_trinity_test_site",
            "_patch_v301_egy_flip_guard",
        ):
            self.assertFalse(hasattr(_bp, retired), f"{retired} still in base_patches.__init__")

    def test_v450_sprint4_dxt1_rk_flags_and_version(self):
        import hashlib as _hashlib
        import json as _json
        import struct as _struct
        import sys as _sys
        from pathlib import Path as _Path

        tools_dir = _Path(__file__).resolve().parent
        if str(tools_dir) not in _sys.path:
            _sys.path.insert(0, str(tools_dir))
        import build_standalone_release as _bsr

        repo = tools_dir.parent
        mod = repo / "mod"

        self.assertEqual(_bsr.VERSION, "4.9.1")
        self.assertIn('version="4.9.1"', (mod / "descriptor.mod").read_text(encoding="utf-8"))
        tag_reg = _json.loads((repo / "tools/tag_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(tag_reg["mod_version"], "v4.9.1")
        pup_reg = _json.loads((repo / "tools/puppet_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(pup_reg["version"], "4.9.1")

        # All 12 loadingscreens must be single-mip 1920x1080 DXT1 DDS (1,036,928 bytes)
        for i in range(1, 13):
            lp = mod / "gfx/loadingscreens" / f"DHGE_load_{i:02d}.dds"
            self.assertTrue(lp.is_file(), f"Missing loadingscreen {lp}")
            data = lp.read_bytes()
            self.assertEqual(len(data), 1036928, f"Unexpected DXT1 byte size in {lp.name}: {len(data)}")
            self.assertEqual(data[:4], b"DDS ", f"Bad DDS magic in {lp.name}")
            h, w = _struct.unpack_from("<II", data, 12)
            mip_cnt = _struct.unpack_from("<I", data, 28)[0]
            fourcc = data[84:88]
            caps1 = _struct.unpack_from("<I", data, 108)[0]
            self.assertEqual((w, h), (1920, 1080))
            self.assertIn(mip_cnt, (0, 1))
            self.assertEqual(fourcc, b"DXT1")
            self.assertTrue(caps1 & 0x1000)

        # All 11 RK flag sets (33 files) must be 32-bit bottom-left uncompressed TGA with 11 distinct hashes
        rk_tags = ("RBF", "RKA", "RKS", "RMO", "RND", "RNR", "ROS", "RSB", "RTU", "RUK", "RUR")
        large_hashes = set()
        for tag in rk_tags:
            for sub, exp_w, exp_h in (("", 82, 52), ("medium", 41, 26), ("small", 10, 7)):
                fp = (mod / "gfx/flags" / sub / f"{tag}.tga") if sub else (mod / "gfx/flags" / f"{tag}.tga")
                self.assertTrue(fp.is_file(), f"Missing RK flag {fp}")
                raw = fp.read_bytes()
                self.assertEqual(raw[2], 2, f"Not uncompressed truecolor TGA: {fp}")
                w, h = _struct.unpack_from("<HH", raw, 12)
                self.assertEqual((w, h), (exp_w, exp_h), f"Bad dims in {fp}")
                self.assertEqual(raw[16], 32, f"Not 32-bit TGA: {fp}")
                self.assertEqual(raw[17] & 0x20, 0, f"Top-left TGA forbidden: {fp}")
                self.assertEqual(len(raw), 18 + exp_w * exp_h * 4)
                if not sub:
                    large_hashes.add(_hashlib.sha256(raw).hexdigest())
        self.assertEqual(len(large_hashes), len(rk_tags))

    def test_v460_sprint1_wave2_decouple(self):
        import sys as _sys
        from pathlib import Path as _Path

        tools_dir = _Path(__file__).resolve().parent
        if str(tools_dir) not in _sys.path:
            _sys.path.insert(0, str(tools_dir))
        import base_patches as _bp

        repo = tools_dir.parent
        mod = repo / "mod"
        sa = repo / "release_standalone/ShatteredDawn"

        if sa.is_dir():
            for sub in ("events", "common/decisions", "common/decisions/categories", "common/ideas"):
                leftover = [
                    p.relative_to(sa).as_posix()
                    for p in (sa / sub).rglob("*.txt")
                    if not (mod / p.relative_to(sa)).exists()
                ]
                self.assertEqual(leftover, [], f"Non-overridden {sub} files remain in standalone: {leftover[:5]}")

        for rel in (
            "map/adjacency_rules.txt",
            "common/national_focus/01_DH_titlebar_styles.txt",
            "common/national_focus/generic_focus.txt",
            "common/national_focus/united_nations_shared.txt",
        ):
            fp = mod / rel
            self.assertTrue(fp.is_file(), f"Missing Wave-2 promoted file: {rel}")
            self.assertFalse(fp.read_bytes().startswith(b"\xef\xbb\xbf"), f"BOM in {rel}")

        for ep in sorted((mod / "events").rglob("*.txt")):
            nc = "\n".join(l.split("#", 1)[0] for l in ep.read_text(encoding="utf-8").splitlines())
            self.assertNotIn("mean_time_to_happen", nc, f"Unexpected MTTH in {ep.name}")

        sov_ev = (mod / "events/SOV_events.txt").read_text(encoding="utf-8")
        for line_tok in ("has_government = SOV", "has_government = USA"):
            self.assertNotIn(line_tok, sov_ev)

        for retired in (
            "_patch_scw_faction_lock",
            "_patch_v220_colonial_events",
            "_patch_jap_collab_decisions_and_rng_scope",
            "_patch_v210_europe_and_act2_fixes",
            "_patch_v303_danish_straits_overlord_guard",
            "_patch_v302_sov_events_and_nuke_test",
            "_patch_v310_united_nations_shared_mount",
            "_patch_v401_eth_exile_guard",
        ):
            self.assertFalse(hasattr(_bp, retired), f"{retired} still exported on base_patches")

    def test_v460_batch_d2_art_integration(self):
        import csv as _csv
        import re as _re
        import struct as _struct
        from pathlib import Path as _Path

        repo = _Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        cab_gfx = (mod / "interface/DHGE_batch_d2_cabinet.gfx").read_text(encoding="utf-8")
        cab_paths = _re.findall(r'texturefile\s*=\s*"([^"]+)"', cab_gfx)
        self.assertEqual(len(cab_paths), 39)
        for rel in cab_paths:
            fp = mod / rel
            self.assertTrue(fp.is_file(), f"Missing D-2 cabinet card {rel}")
            raw = fp.read_bytes()
            self.assertEqual(raw[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual(_struct.unpack(">II", raw[16:24]), (53, 65))

        repoint_tsv = repo / "work/art_v4_batch_d2/repoint_small_cards.tsv"
        if repoint_tsv.is_file():
            with repoint_tsv.open("r", encoding="utf-8", newline="") as fh:
                repoints = [r for r in _csv.DictReader(fh, delimiter="\t") if r["change"] == "repoint"]
            self.assertEqual(len(repoints), 50)
            for r in repoints:
                clines = (repo / r["character_file"]).read_text(encoding="utf-8").splitlines()
                line_txt = clines[int(r["small_line"]) - 1]
                self.assertIn(r["new_small"], line_txt)
                self.assertNotIn("GFX_idea_Generic_Minister", line_txt)

        aut_pngs = sorted((mod / "gfx/interface/autonomy").glob("DHGE_aut_d2_*.png"))
        self.assertEqual(len(aut_pngs), 22)
        for ap in aut_pngs:
            raw = ap.read_bytes()
            self.assertEqual(raw[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual(_struct.unpack(">II", raw[16:24]), (35, 35))

        aut_gfx_blob = "\n".join(
            (mod / "interface" / fn).read_text(encoding="utf-8")
            for fn in (
                "DHGE_mil_autonomy.gfx",
                "DHGE_v210_autonomy_icons.gfx",
                "DHGE_v220_colonial_autonomy_icons.gfx",
                "DHGE_v280_sys.gfx",
            )
        )
        for ap in aut_pngs:
            self.assertIn(f"gfx/interface/autonomy/{ap.name}", aut_gfx_blob)

        ban_gfx = (mod / "interface/DHGE_batch_d2_banners.gfx").read_text(encoding="utf-8")
        ban_sprites = _re.findall(r'name\s*=\s*"(GFX_DHGE_hdr_d2_[^"]+)"', ban_gfx)
        ban_paths = _re.findall(r'texturefile\s*=\s*"([^"]+)"', ban_gfx)
        self.assertEqual(len(ban_sprites), 8)
        self.assertEqual(len(ban_paths), 8)
        for rel in ban_paths:
            fp = mod / rel
            self.assertTrue(fp.is_file(), f"Missing D-2 banner {rel}")
            raw = fp.read_bytes()
            self.assertEqual(raw[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual(_struct.unpack(">II", raw[16:24]), (488, 82))

        cat_blob = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in (mod / "common/decisions/categories").glob("*.txt"))
        credits_txt = (repo / "docs/HISTORICAL_PHOTO_CREDITS.txt").read_text(encoding="utf-8")
        for spr in ban_sprites:
            self.assertIn(f"picture = {spr}", cat_blob)
            self.assertIn(spr, credits_txt)

    def test_v460_sprint2_air_scientists_laws(self):
        import json as _json
        import re as _re
        from pathlib import Path as _Path

        repo = _Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        dh_lua = (mod / "common/defines/01_DH.lua").read_text(encoding="utf-8")
        self.assertIn("ANTI_AIR_PLANE_DAMAGE_FACTOR = 0.55", dh_lua)

        combat_lua = (mod / "common/defines/DHGE_combat_defines.lua").read_text(encoding="utf-8")
        for sym in (
            "LAND_AIR_COMBAT_MAX_PLANES_PER_ENEMY_WIDTH = 2",
            "LAND_AIR_COMBAT_ORG_DAMAGE_MODIFIER = 0.026",
            "ENEMY_AIR_SUPERIORITY_IMPACT = -0.25",
            "DISRUPTION_FACTOR = 6.5",
            "ESCORT_FACTOR = 3.0",
            "ANTI_AIR_PLANE_DAMAGE_CHANCE = 0.06",
            "AA_INDUSTRY_AIR_DAMAGE_FACTOR = -0.08",
            "DETECT_CHANCE_FROM_NIGHT = -0.40",
            "CAS_NIGHT_ATTACK_FACTOR = 0.15",
            "AIR_SUPPLY_CONVERSION_SCALE = 0.05",
            "MAX_MONTHLY_MASTERY_GAIN = 28.0",
            "TRAINING_MASTERY_GAIN_FACTOR = 0.06",
            "MASTERY_BANK_MAX = 300.0",
        ):
            self.assertIn(sym, combat_lua)

        fighters = (mod / "common/units/equipment/AIR_Fighters.txt").read_text(encoding="utf-8")
        self.assertIn("Fighter_equipment_1945", fighters)
        self.assertIn("air_range = 1300", fighters)
        for rel_val, fuel_val in (("0.72", "0.34"), ("0.82", "0.38"), ("0.88", "0.42")):
            self.assertIn(f"reliability = {rel_val}", fighters)
            self.assertIn(f"fuel_consumption = {fuel_val}", fighters)

        electronics = (mod / "common/technologies/Electronics.txt").read_text(encoding="utf-8")
        self.assertIn("Air_Radar_Application", electronics)
        self.assertIn("air_night_penalty = -0.14", electronics)
        self.assertIn("air_night_penalty = -0.10", electronics)

        tq_ideas = (mod / "common/ideas/DHGE_v460_training_quality.txt").read_text(encoding="utf-8")
        for t in ("t1", "t2", "t3", "t4"):
            self.assertIn(f"DHGE_air_navy_quality_{t}", tq_ideas)
        self.assertIn("air_accidents_factor = -0.20", tq_ideas)
        self.assertIn("air_accidents_factor = 0.25", tq_ideas)

        tq_oa = (mod / "common/on_actions/DHGE_v460_training_quality_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("on_startup", tq_oa)
        self.assertIn("on_monthly", tq_oa)
        self.assertIn("DH_Country_Optimised", tq_oa)
        self.assertNotIn("on_daily", _re.sub(r"#[^\n]*", "", tq_oa))

        sc_fp = mod / "common/state_category/state_category.txt"
        self.assertFalse(sc_fp.read_bytes().startswith(b"\xef\xbb\xbf"))
        sc_txt = sc_fp.read_text(encoding="utf-8")
        self.assertIn("air_base = 2", sc_txt)
        self.assertIn("naval_base = 3", sc_txt)
        self.assertIn("naval_base = 6", sc_txt)
        self.assertIn("air_base = 4", sc_txt)

        v250_sci = (mod / "common/characters/DHGE_v250_scientists.txt").read_text(encoding="utf-8")
        kt_match = _re.search(r"DHGE_sci_GER_Kurt_Tank\s*=\s*\{.*?\n\t\}", v250_sci, _re.S)
        self.assertIsNotNone(kt_match)
        self.assertNotIn("specialization_naval", kt_match.group(0))

        traits_txt = (mod / "common/scientist_traits/DHGE_scientist_traits.txt").read_text(encoding="utf-8")
        for tr in (
            "scientist_trait_bright",
            "scientist_trait_resourceful",
            "scientist_trait_bombs_expert",
            "scientist_trait_guidance_systems_expert",
            "scientist_trait_schrodingers_trait",
        ):
            self.assertIn(f"{tr} =", traits_txt)

        s2_sci_txt = (mod / "common/characters/DHGE_v460_scientists_naval_land.txt").read_text(encoding="utf-8")
        s2_ids = _re.findall(r"^\t(DHGE_sci_[A-Za-z0-9_]+)\s*=", s2_sci_txt, _re.M)
        v250_ids = set(_re.findall(r"^\t(DHGE_sci_[A-Za-z0-9_]+)\s*=", v250_sci, _re.M))
        self.assertEqual(len(s2_ids), 24)
        self.assertEqual(len(set(s2_ids)), 24)
        self.assertEqual(set(s2_ids) & v250_ids, set())
        self.assertEqual(len(_re.findall(r"\bspecialization_naval\s*=", s2_sci_txt)), 14)
        self.assertEqual(len(_re.findall(r"\bspecialization_land\s*=", s2_sci_txt)), 10)
        defined_traits = set(_re.findall(r"^(scientist_trait_[A-Za-z0-9_]+)\s*=", traits_txt, _re.M))
        for tr_blk in _re.findall(r"\btraits\s*=\s*\{([^}]*)\}", s2_sci_txt):
            for tok in tr_blk.split():
                self.assertIn(tok, defined_traits)

        hist_blob = "\n".join(
            p.read_text(encoding="utf-8", errors="ignore")
            for p in (mod / "history/countries").glob("*.txt")
        )
        for sid in s2_ids:
            self.assertIn(f"recruit_character = {sid}", hist_blob)

        occ_txt = (mod / "common/occupation_laws/occupation_laws.txt").read_text(encoding="utf-8")
        occ_laws = _re.findall(r"^([A-Za-z0-9_]+)\s*=\s*\{", occ_txt, _re.M)
        dhge_occ = [x for x in occ_laws if x.startswith("DHGE_occ_")]
        self.assertEqual(len(occ_laws), 22)
        self.assertEqual(len(dhge_occ), 10)
        dhge_occ_tail = occ_txt[occ_txt.index("DHGE_occ_provisional_protectorate"):]
        for ai_blk in _re.findall(r"\tai_will_do\s*=\s*\{(.*?)\n\}", dhge_occ_tail, _re.S):
            stripped = _re.sub(r"FROM\s*=\s*\{[^}]*\}", "", ai_blk, flags=_re.S)
            self.assertNotIn("has_government", stripped)
            self.assertNotIn("has_war", stripped)

        ts_00 = (mod / "common/technology_sharing/00_tech_sharing_groups.txt").read_text(encoding="utf-8")
        ts_s2 = (mod / "common/technology_sharing/DHGE_v460_tech_sharing_groups.txt").read_text(encoding="utf-8")
        self.assertEqual(len(_re.findall(r"^technology_sharing_group\s*=", ts_00, _re.M)), 10)
        self.assertEqual(len(_re.findall(r"^technology_sharing_group\s*=", ts_s2, _re.M)), 25)

        en_fp = mod / "localisation/english/DHGE_v460_sprint2_l_english.yml"
        cn_fp = mod / "localisation/simp_chinese/DHGE_v460_sprint2_l_simp_chinese.yml"
        self.assertTrue(en_fp.read_bytes().startswith(b"\xef\xbb\xbf"))
        self.assertTrue(cn_fp.read_bytes().startswith(b"\xef\xbb\xbf"))
        en_keys = _re.findall(r"^ ([A-Za-z0-9_]+):0 ", en_fp.read_text(encoding="utf-8-sig"), _re.M)
        cn_keys = _re.findall(r"^ ([A-Za-z0-9_]+):0 ", cn_fp.read_text(encoding="utf-8-sig"), _re.M)
        self.assertEqual(len(en_keys), 116)
        self.assertEqual(en_keys, cn_keys)

        check_mod_txt = (repo / "tools/check_mod.py").read_text(encoding="utf-8")
        receipts = _json.loads((repo / "baseline/override_receipts.json").read_text(encoding="utf-8"))["overrides"]
        for rel in (
            "common/state_category/state_category.txt",
            "common/technology_sharing/00_tech_sharing_groups.txt",
            "history/countries/HOL - Holland.txt",
            "history/countries/POL - Poland.txt",
            "history/countries/SWE - Sweden.txt",
        ):
            fp = mod / rel
            self.assertTrue(fp.is_file(), f"Missing promoted file {rel}")
            self.assertFalse(fp.read_bytes().startswith(b"\xef\xbb\xbf"), f"Unexpected BOM in {rel}")
            self.assertIn(rel.lower(), check_mod_txt)
            self.assertEqual(receipts[rel]["status"], "promoted_from_sa_v460_s2")

    def test_v460_sprint3a_facilities_slots_locations(self):
        import json as _json
        import re as _re
        from pathlib import Path as _Path

        repo = _Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        bmap = mod / "map/buildings.txt"
        self.assertTrue(bmap.is_file())
        self.assertFalse(bmap.read_bytes().startswith(b"\xef\xbb\xbf"))
        b_lines = bmap.read_text(encoding="utf-8").splitlines()
        counts: dict[str, int] = {}
        for ln in b_lines:
            ps = ln.split(";")
            if len(ps) >= 2:
                counts[ps[1]] = counts.get(ps[1], 0) + 1
        self.assertEqual(counts.get("supply_node"), 13331)
        self.assertEqual(counts.get("radar_station"), 1815)
        self.assertEqual(counts.get("special_project_facility_spawn"), 13331)
        self.assertEqual(counts.get("stronghold_network"), 1815)

        cm_txt = (repo / "tools/check_mod.py").read_text(encoding="utf-8")
        self.assertIn('"map/buildings.txt"', cm_txt)
        rec = _json.loads((repo / "baseline/override_receipts.json").read_text(encoding="utf-8"))["overrides"]
        self.assertEqual(rec["map/buildings.txt"]["status"], "promoted_from_sa_v460_s3a")

        bld_txt = (mod / "common/buildings/00_buildings.txt").read_text(encoding="utf-8")
        sh_blk = _re.search(r"stronghold_network\s*=\s*\{.*?\n\t\}", bld_txt, _re.S)
        self.assertIsNotNone(sh_blk)
        self.assertIn('dlc_allowed = { has_dlc = "Gotterdammerung" }', sh_blk.group(0))
        self.assertNotIn("always = no", sh_blk.group(0))

        ind_txt = (mod / "common/technologies/Industry_And_Resources.txt").read_text(encoding="utf-8")
        hlt_blk = _re.search(r"Heavy_Load_Transport_Trucks\s*=\s*\{.*?\n\t\}", ind_txt, _re.S)
        self.assertIsNotNone(hlt_blk)
        self.assertIn("building = stronghold_network", hlt_blk.group(0))

        oa_fp = mod / "common/on_actions/DHGE_v460_world_facilities_on_actions.txt"
        self.assertTrue(oa_fp.is_file())
        self.assertFalse(oa_fp.read_bytes().startswith(b"\xef\xbb\xbf"))
        oa_txt = oa_fp.read_text(encoding="utf-8")
        self.assertIn("DHGE_v460_world_facilities_init", oa_txt)
        self.assertNotIn("on_daily", _re.sub(r"#[^\n]*", "", oa_txt))

        fac_hits = _re.findall(
            r"(\d+)\s*=\s*\{\s*add_building_construction\s*=\s*\{\s*type\s*=\s*(land_facility|air_facility|naval_facility)\s+level\s*=\s*1\s+province\s*=\s*(\d+)",
            oa_txt,
        )
        self.assertEqual(len(fac_hits), 16)
        self.assertEqual(len({int(s) for s, _, _ in fac_hits}), 16)
        self.assertEqual(sum(1 for _, t, _ in fac_hits if t == "land_facility"), 5)
        self.assertEqual(sum(1 for _, t, _ in fac_hits if t == "air_facility"), 4)
        self.assertEqual(sum(1 for _, t, _ in fac_hits if t == "naval_facility"), 7)

        dam_hits = _re.findall(
            r"(\d+)\s*=\s*\{\s*if\s*=\s*\{\s*limit\s*=\s*\{\s*hydro_power\s*<\s*1\s*\}\s*add_building_construction\s*=\s*\{\s*type\s*=\s*hydro_power",
            oa_txt,
        )
        self.assertEqual(len(dam_hits), 10)
        self.assertIn("809", dam_hits)

        sl_prov = _re.findall(r"(\d+)\s*=\s*\{\s*strategic_province_location\s*=\s*\{\s*(\w+)\s*=\s*(\d+)\s*\}\s*\}", oa_txt)
        sl_state = _re.findall(r"(\d+)\s*=\s*\{\s*strategic_state_location\s*=\s*\{\s*(\w+)\s*=\s*(\d+)\s*\}\s*\}", oa_txt)
        self.assertEqual(len(sl_prov), 42)
        self.assertEqual(len(sl_state), 6)

        coastal = {
            int(l.split(";")[0])
            for l in (repo / "release_standalone/ShatteredDawn/map/definition.csv").read_text(encoding="utf-8", errors="ignore").splitlines()
            if len(l.split(";")) >= 6 and l.split(";")[5].strip().lower() == "true"
        }
        state_map: dict[int, tuple[bool, set[int]]] = {}
        for base in (repo / "release_standalone/ShatteredDawn/history/states", mod / "history/states"):
            if not base.is_dir():
                continue
            for fp in base.glob("*.txt"):
                t = fp.read_text(encoding="utf-8-sig", errors="ignore")
                mid = _re.search(r"\bid\s*=\s*(\d+)", t)
                if not mid:
                    continue
                mprovs = _re.search(r"\bprovinces\s*=\s*\{([^}]*)\}", t)
                provs = {int(x) for x in mprovs.group(1).split()} if mprovs else set()
                state_map[int(mid.group(1))] = ("set_demilitarized_zone = yes" in t, provs)

        for sid_s, ftype, pid_s in fac_hits:
            dmz, provs = state_map[int(sid_s)]
            self.assertFalse(dmz, f"Facility placed in DMZ state {sid_s}")
            self.assertIn(int(pid_s), provs)
            if ftype == "naval_facility":
                self.assertIn(int(pid_s), coastal)
        for sid_s, key, pid_s in sl_prov + sl_state:
            _, provs = state_map[int(sid_s)]
            self.assertIn(int(pid_s), provs)
            if key in ("natural_harbor", "defensible_coastline"):
                self.assertIn(int(pid_s), coastal)

        ai_txt = (mod / "common/ai_strategy/DHGE_v460_facility_ai.txt").read_text(encoding="utf-8")
        ai_nc = _re.sub(r"#[^\n]*", "", ai_txt)
        self.assertIn("DH_Country_Optimised", ai_nc)
        self.assertNotIn(">=", ai_nc)
        self.assertNotIn("<=", ai_nc)
        for bid in ("land_facility", "air_facility", "naval_facility", "nuclear_facility", "stronghold_network"):
            self.assertIn(f"id = {bid}", ai_nc)

    def test_v460_sprint3b_raids_sp_rewards(self):
        import re as _re
        from pathlib import Path as _Path

        repo = _Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        rc_txt = (mod / "common/raids/categories/DHGE_v460_raid_categories.txt").read_text(encoding="utf-8")
        for cat in ("dhge_paratrooper_raids", "dhge_land_infiltration_raids", "dhge_naval_commando_raids"):
            self.assertIn(f"{cat} =", rc_txt)
        rgfx = (mod / "interface/DHGE_v460_raids.gfx").read_text(encoding="utf-8")
        for cat in ("dhge_paratrooper_raids", "dhge_land_infiltration_raids", "dhge_naval_commando_raids"):
            self.assertIn(f"GFX_raid_category_small_{cat}", rgfx)
            self.assertIn(f"GFX_raid_unit_icon_{cat}", rgfx)

        v240_r = (mod / "common/raids/DHGE_v240_raids.txt").read_text(encoding="utf-8")
        self.assertIn("raid_reduce_project_progress_ratio = 0.15", v240_r)
        self.assertIn("raid_reduce_project_progress_ratio = 0.25", v240_r)
        self.assertIn("raid_reduce_project_progress_ratio = 0.35", v240_r)
        self.assertIn("injure_scientist_for_days = 45", v240_r)

        na_fp = mod / "common/raids/DHGE_v460_non_air_raids.txt"
        self.assertFalse(na_fp.read_bytes().startswith(b"\xef\xbb\xbf"))
        na_txt = na_fp.read_text(encoding="utf-8")
        na_nc = _re.sub(r"#[^\n]*", "", na_txt)
        self.assertNotIn(">=", na_nc)
        self.assertNotIn("<=", na_nc)
        self.assertNotIn("plane_loss", na_nc)
        r_ids = _re.findall(r"^\t(dhge_[a-z0-9_]+)\s*=\s*\{", na_txt, _re.M)
        self.assertEqual(len(r_ids), 12)
        self.assertEqual(len(set(r_ids)), 12)
        self.assertEqual(len(_re.findall(r"\bcategory = dhge_paratrooper_raids\b", na_nc)), 4)
        self.assertEqual(len(_re.findall(r"\bcategory = dhge_land_infiltration_raids\b", na_nc)), 4)
        self.assertEqual(len(_re.findall(r"\bcategory = dhge_naval_commando_raids\b", na_nc)), 4)
        self.assertIn("battalion_types", na_nc)
        self.assertIn("raid_reduce_project_progress_ratio = 0.35", na_nc)
        for rid in r_ids:
            self.assertIn(f"GFX_raid_type_icon_{rid}", rgfx)

        rew_dir = mod / "common/special_projects/prototype_rewards"
        v460_rew = (rew_dir / "DHGE_v460_prototype_rewards.txt").read_text(encoding="utf-8")
        v460_rew_ids = _re.findall(r"^(dhge_sp_v460_[a-z0-9_]+)\s*=\s*\{", v460_rew, _re.M)
        self.assertEqual(len(v460_rew_ids), 32)
        all_rew_ids = _re.findall(r"^(dhge_sp_[a-z0-9_]+)\s*=\s*\{", "\n".join(p.read_text(encoding="utf-8") for p in sorted(rew_dir.glob("*.txt"))), _re.M)
        self.assertEqual(len(all_rew_ids), 42)

        sp_dir = mod / "common/special_projects/projects"
        v460_sp = (sp_dir / "DHGE_v460_projects.txt").read_text(encoding="utf-8")
        v460_sp_ids = _re.findall(r"^(sp_dhge_v460_[a-z0-9_]+)\s*=\s*\{", v460_sp, _re.M)
        self.assertEqual(len(v460_sp_ids), 13)
        all_sp_ids = _re.findall(r"^(sp_[a-z0-9_]+)\s*=\s*\{", "\n".join(p.read_text(encoding="utf-8") for p in sorted(sp_dir.glob("*.txt"))), _re.M)
        self.assertEqual(len(all_sp_ids), 44)
        self.assertEqual(len(_re.findall(r"complexity = sp_complexity\.", v460_sp)), 13)
        self.assertIn("Multi_Charge_Large_Caliber_Gun = 1", v460_sp)

        dec_txt = (mod / "common/decisions/DHGE_v380_special_projects_decisions.txt").read_text(encoding="utf-8")
        self.assertEqual(len(_re.findall(r'NOT = \{ has_dlc = "Gotterdammerung" \}', dec_txt)), 12)

        en_fp = mod / "localisation/english/DHGE_v460_sprint3b_l_english.yml"
        cn_fp = mod / "localisation/simp_chinese/DHGE_v460_sprint3b_l_simp_chinese.yml"
        self.assertTrue(en_fp.read_bytes().startswith(b"\xef\xbb\xbf"))
        self.assertTrue(cn_fp.read_bytes().startswith(b"\xef\xbb\xbf"))
        en_keys = _re.findall(r"^ ([A-Za-z0-9_]+):0 ", en_fp.read_text(encoding="utf-8-sig"), _re.M)
        cn_keys = _re.findall(r"^ ([A-Za-z0-9_]+):0 ", cn_fp.read_text(encoding="utf-8-sig"), _re.M)
        self.assertEqual(len(en_keys), 185)
        self.assertEqual(en_keys, cn_keys)

    def test_v460_sprint4a_east_asia_n4a_uf_supply(self):
        import json as _json
        import re as _re
        from pathlib import Path as _Path

        repo = _Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        na_txt = (mod / "common/raids/DHGE_v460_non_air_raids.txt").read_text(encoding="utf-8")
        self.assertEqual(len(_re.findall(r"visible\s*=\s*\{\s*has_tech = Static_Line\s*\}", na_txt)), 4)
        self.assertNotIn("has_tech = paratroopers", na_txt)

        sn_fp = mod / "map/supply_nodes.txt"
        self.assertTrue(sn_fp.is_file())
        self.assertFalse(sn_fp.read_bytes().startswith(b"\xef\xbb\xbf"))
        sn_provs = [int(ln.split()[1]) for ln in sn_fp.read_text(encoding="utf-8").splitlines() if ln.strip()]
        self.assertEqual(len(sn_provs), 850)
        self.assertEqual(len(set(sn_provs)), 850)
        for p in (6638, 10404, 16694, 1196, 1976, 12356, 13933, 7425):
            self.assertIn(p, sn_provs)
        for forb in (11801, 7633, 7222, 12036, 4196, 4169):
            self.assertNotIn(forb, sn_provs)

        cm_txt = (repo / "tools/check_mod.py").read_text(encoding="utf-8")
        self.assertIn('"map/supply_nodes.txt"', cm_txt)
        rec = _json.loads((repo / "baseline/override_receipts.json").read_text(encoding="utf-8"))["overrides"]
        self.assertEqual(rec["map/supply_nodes.txt"]["status"], "promoted_from_sa_v460_s4a")

        n4a_txt = (mod / "common/national_focus/DHGE_n4a_focus.txt").read_text(encoding="utf-8")
        self.assertFalse((mod / "common/national_focus/DHGE_n4a_focus.txt").read_bytes().startswith(b"\xef\xbb\xbf"))
        n4a_ids = _re.findall(r"^\t\tid = (DHGE_N4A_[A-Za-z0-9_]+)", n4a_txt, _re.M)
        self.assertEqual(len(n4a_ids), 76)
        self.assertEqual(len(set(n4a_ids)), 76)
        for grp in ("wannan", "jiangnan", "eastward", "rebuild", "cheqiao", "economy", "front", "liberate"):
            for i in range(1, 5):
                self.assertIn(f"DHGE_N4A_{grp}_{i}", n4a_ids)
        self.assertIn("shared_focus = DHGE_UF_joint_root", n4a_txt)
        self.assertNotIn("cost = 60", n4a_txt)

        ev_txt = (mod / "events/DHGE_v460_n4a_events.txt").read_text(encoding="utf-8")
        evs = _re.findall(r"^country_event\s*=\s*\{", ev_txt, _re.M)
        self.assertEqual(len(evs), 16)
        self.assertEqual(len(_re.findall(r"\bis_triggered_only = yes\b", _re.sub(r"#[^\n]*", "", ev_txt))), 16)
        self.assertNotIn("mean_time_to_happen", _re.sub(r"#[^\n]*", "", ev_txt))

        self.assertIn("DHGE_n4a_yanan_bop =", (mod / "common/bop/DHGE_v460_n4a_bop.txt").read_text(encoding="utf-8"))
        self.assertIn("DHGE_n4a_wannan_countdown_mission =", (mod / "common/decisions/DHGE_v460_n4a_missions.txt").read_text(encoding="utf-8"))

        uf_txt = (mod / "common/national_focus/DHGE_v460_united_front_joint_focus.txt").read_text(encoding="utf-8")
        self.assertEqual(len(_re.findall(r"^shared_focus\s*=\s*\{", uf_txt, _re.M)), 1)
        self.assertEqual(len(_re.findall(r"^joint_focus\s*=\s*\{", uf_txt, _re.M)), 23)
        self.assertIn("x = 8", uf_txt)
        for fn in (
            "DHGE_chi_focus.txt",
            "DHGE_prc_focus.txt",
            "DHGE_n4a_focus.txt",
            "DHGE_shx_focus.txt",
            "DHGE_gxc_focus.txt",
            "DHGE_gnd_focus.txt",
            "DHGE_yun_focus.txt",
            "DHGE_scp_focus.txt",
            "DHGE_xij_focus.txt",
            "DHGE_china_warlords_focus.txt",
        ):
            self.assertIn("shared_focus = DHGE_UF_joint_root", (mod / "common/national_focus" / fn).read_text(encoding="utf-8"))

        en_fp = mod / "localisation/english/DHGE_v460_sprint4a_l_english.yml"
        cn_fp = mod / "localisation/simp_chinese/DHGE_v460_sprint4a_l_simp_chinese.yml"
        self.assertTrue(en_fp.read_bytes().startswith(b"\xef\xbb\xbf"))
        self.assertTrue(cn_fp.read_bytes().startswith(b"\xef\xbb\xbf"))
        en_keys = _re.findall(r"^ ([A-Za-z0-9_.]+):0 ", en_fp.read_text(encoding="utf-8-sig"), _re.M)
        cn_keys = _re.findall(r"^ ([A-Za-z0-9_.]+):0 ", cn_fp.read_text(encoding="utf-8-sig"), _re.M)
        self.assertEqual(len(en_keys), 232)
        self.assertEqual(en_keys, cn_keys)

    def test_v460_sprint4b_east_asia_warlords_sgui(self) -> None:
        import re as _re

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        # 1. FUJ (36f), NWB (32f), HCP (28f)
        for fn, tag, exp_n in (
            ("DHGE_fuj_focus.txt", "FUJ", 36),
            ("DHGE_nwb_focus.txt", "NWB", 32),
            ("DHGE_hcp_focus.txt", "HCP", 28),
        ):
            fp = mod / "common/national_focus" / fn
            self.assertFalse(fp.read_bytes().startswith(b"\xef\xbb\xbf"))
            txt = fp.read_text(encoding="utf-8")
            fids = _re.findall(rf"^\t\tid = (DHGE_{tag}_[A-Za-z0-9_]+)", txt, _re.M)
            self.assertEqual(len(fids), exp_n)
            self.assertEqual(len(set(fids)), exp_n)
            self.assertIn("add = 35", txt)
            self.assertIn("shared_focus = DHGE_UF_joint_root", txt)
            self.assertIn("shared_focus = DHGE_CUNIF_constitutional_charter", txt)
            self.assertNotIn("cost = 60", txt)

        # 2. GSU/NEA/NAJ dirty + UF mount + offset
        naj_ev = (mod / "events/DHGE_naj_events.txt").read_text(encoding="utf-8")
        dirty_hits = _re.findall(r"set_country_flag = DHGE_naj_act4_loaded\s+mark_focus_tree_layout_dirty = yes", naj_ev)
        self.assertEqual(len(dirty_hits), 2)
        for fn in ("DHGE_gsu_focus.txt", "DHGE_nea_focus.txt", "DHGE_naj_focus.txt"):
            self.assertIn("shared_focus = DHGE_UF_joint_root", (mod / "common/national_focus" / fn).read_text(encoding="utf-8"))
        uf_txt = (mod / "common/national_focus/DHGE_v460_united_front_joint_focus.txt").read_text(encoding="utf-8")
        self.assertIn("y = 11", uf_txt)
        self.assertIn("original_tag = NEA", uf_txt)
        self.assertIn("original_tag = NAJ", uf_txt)

        # 3. SHX BoP + 19 East Asia Ideas
        self.assertIn("DHGE_shx_threeway_bop =", (mod / "common/bop/DHGE_v460_shx_bop.txt").read_text(encoding="utf-8"))
        ideas_txt = (mod / "common/ideas/DHGE_v460_eastasia_ideas.txt").read_text(encoding="utf-8")
        idea_ids = _re.findall(r"^\t\t(DHGE_v460_[A-Za-z0-9_]+)\s*=\s*\{", ideas_txt, _re.M)
        self.assertEqual(len(idea_ids), 19)

        # 4. Warlord Alignment SGUI + Batch D-1 cabinet panel
        sgui_txt = (mod / "common/scripted_guis/DHGE_v460_warlord_alignment_gui.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_warlord_alignment_ui =", sgui_txt)
        self.assertIn("dirty = DHGE_wl_gui_dirty", sgui_txt)
        self.assertIn("ai_enabled = { always = no }", sgui_txt)
        gui_txt = (mod / "interface/DHGE_v460_warlord_alignment.gui").read_text(encoding="utf-8")
        self.assertIn("GFX_DHGE_d_cabinet_panel", gui_txt)

        # 5. Branch (18) + Six Warlord (48) events (comment-stripped), 0 MTTH, 0 on_daily
        for efn, exp_cnt in (
            ("DHGE_v460_branch_warlords_events.txt", 18),
            ("DHGE_v460_six_warlords_events.txt", 48),
        ):
            etxt = _re.sub(r"#[^\n]*", "", (mod / "events" / efn).read_text(encoding="utf-8"))
            self.assertEqual(len(_re.findall(r"^country_event\s*=\s*\{", etxt, _re.M)), exp_cnt)
            self.assertEqual(len(_re.findall(r"\bis_triggered_only = yes\b", etxt)), exp_cnt)
            self.assertNotIn("mean_time_to_happen", etxt)

        oa_txt = _re.sub(r"#[^\n]*", "", (mod / "common/on_actions/DHGE_v460_warlord_alignment_on_actions.txt").read_text(encoding="utf-8"))
        self.assertNotIn("on_daily", oa_txt)

        # 6. BOM & 538 EN/CN loc keys
        en4b = mod / "localisation/english/DHGE_v460_sprint4b_l_english.yml"
        cn4b = mod / "localisation/simp_chinese/DHGE_v460_sprint4b_l_simp_chinese.yml"
        self.assertTrue(en4b.read_bytes().startswith(b"\xef\xbb\xbf"))
        self.assertTrue(cn4b.read_bytes().startswith(b"\xef\xbb\xbf"))
        en4b_keys = _re.findall(r"^ ([A-Za-z0-9_.]+):0 ", en4b.read_text(encoding="utf-8-sig"), _re.M)
        cn4b_keys = _re.findall(r"^ ([A-Za-z0-9_.]+):0 ", cn4b.read_text(encoding="utf-8-sig"), _re.M)
        self.assertEqual(len(en4b_keys), 538)
        self.assertEqual(en4b_keys, cn4b_keys)

    def test_v460_sprint5_d2a_and_rc_closeout(self) -> None:
        import csv as _csv
        import json as _json
        import re as _re
        import tools.build_standalone_release as _bsr

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        self.assertEqual(_bsr.VERSION, "4.9.1")
        self.assertIn('version="4.9.1"', (mod / "descriptor.mod").read_text(encoding="utf-8"))

        gfx_fp = mod / "interface/DHGE_v460_batch_d2a_cabinet.gfx"
        self.assertFalse(gfx_fp.read_bytes().startswith(b"\xef\xbb\xbf"))
        gfx_txt = gfx_fp.read_text(encoding="utf-8")
        sprites = _re.findall(r'name\s*=\s*"(GFX_idea_DHGE_d2a_[^"]+)"', gfx_txt)
        textures = _re.findall(r'texturefile\s*=\s*"([^"]+)"', gfx_txt)
        self.assertEqual(len(sprites), 30)
        self.assertEqual(len(set(sprites)), 30)
        self.assertEqual(len(textures), 30)
        for tex in textures:
            png_fp = mod / tex
            self.assertTrue(png_fp.name.startswith("DHGE_d2a_"), f"Missing DHGE_d2a_ prefix: {tex}")
            self.assertTrue(png_fp.is_file(), f"Missing D-2a PNG: {tex}")
            self.assertTrue(png_fp.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"), f"Invalid PNG header: {tex}")

        tsv_fp = repo / "docs/receipts/DHGE_v460_Batch_D2a_Cabinet_Cards.tsv"
        self.assertTrue(tsv_fp.is_file())
        with tsv_fp.open("r", encoding="utf-8", newline="") as fh:
            rows = list(_csv.DictReader(fh, delimiter="\t"))
        self.assertEqual(len(rows), 30)

        bs_fp = repo / "baseline/build_state.json"
        self.assertFalse(bs_fp.read_bytes().startswith(b"\xef\xbb\xbf"))
        bs = _json.loads(bs_fp.read_text(encoding="utf-8"))
        self.assertEqual(bs["version"], "4.9.1")
        self.assertEqual(bs["remaining_patch_functions"], 46)
        self.assertEqual(len(bs["obsolete_base_focus_trees"]), 9)
        self.assertEqual(bs["obsolete_base_focus_trees_total_refs"], 482)

    def test_v470_sprint1_econ3_naval2_qol(self) -> None:
        import re as _re

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        # 1. Economy 3.0 ideas, scripted effects, singleton on_monthly (0 on_daily), scripted loc
        ideas_txt = (mod / "common/ideas/DHGE_v470_economy_ideas.txt").read_text(encoding="utf-8")
        self.assertEqual(len(_re.findall(r"^\t\t(DHGE_v470_[A-Za-z0-9_]+)\s*=\s*\{", ideas_txt, _re.M)), 9)

        eff_txt = _re.sub(r"#[^\n]*", "", (mod / "common/scripted_effects/DHGE_v470_economy_effects.txt").read_text(encoding="utf-8"))
        for tok in (
            "DHGE_v470_update_treasury_effect =",
            "DHGE_v470_tick_lend_lease_effect =",
            "DHGE_v470_tick_autofiscal_effect =",
            "DHGE_v470_tick_autocore_effect =",
            "DHGE_gdp",
            "DHGE_debt_to_gdp",
            "DHGE_ll_debt_to_USA",
            "DHGE_v320_econ_cg",
            "DHGE_v320_treasury_policy_dm",
            "DHGE_autofiscal_mode",
        ):
            self.assertIn(tok, eff_txt)
        self.assertNotIn(">=", eff_txt)
        self.assertNotIn("<=", eff_txt)

        oa_txt = _re.sub(r"#[^\n]*", "", (mod / "common/on_actions/DHGE_v470_economy_on_actions.txt").read_text(encoding="utf-8"))
        self.assertNotIn("on_daily", oa_txt)
        self.assertIn("DHGE_v470_econ_monthly_lock", oa_txt)
        self.assertIn("days = 25", oa_txt)
        self.assertIn("DHGE_AUTO_MEDAL_PLAYER_AUTO", oa_txt)

        sloc_txt = (mod / "common/scripted_localisation/DHGE_v470_economy_sloc.txt").read_text(encoding="utf-8")
        for fn in ("DHGE_GetEconomyRegimeBadge", "DHGE_GetAutoFiscalModeText", "DHGE_GetAutoCoreModeText"):
            self.assertIn(f"name = {fn}", sloc_txt)

        # 2. Economy 3.0 decisions (MEFO mission + 4 gold rollovers + Bretton Woods + Clearing) & 8 events (0 MTTH)
        dec_txt = _re.sub(r"#[^\n]*", "", (mod / "common/decisions/DHGE_v470_economy_decisions.txt").read_text(encoding="utf-8"))
        for did in (
            "DHGE_v470_autofiscal_cycle_dec =",
            "DHGE_v470_mefo_maturity_mission =",
            "DHGE_v470_mefo_gold_aus_dec =",
            "DHGE_v470_mefo_gold_cze_dec =",
            "DHGE_v470_mefo_gold_pol_dec =",
            "DHGE_v470_mefo_gold_fra_dec =",
            "DHGE_v470_emergency_war_bond_tranche =",
            "DHGE_v470_settle_lend_lease_dec =",
            "DHGE_v470_bretton_woods_dec =",
            "DHGE_v470_join_bretton_woods_dec =",
            "DHGE_v470_axis_clearing_dec =",
        ):
            self.assertIn(did, dec_txt)
        self.assertNotIn(">=", dec_txt)
        self.assertNotIn("<=", dec_txt)

        ev_txt = _re.sub(r"#[^\n]*", "", (mod / "events/DHGE_v470_economy_events.txt").read_text(encoding="utf-8"))
        self.assertEqual(len(_re.findall(r"^country_event\s*=\s*\{", ev_txt, _re.M)), 8)
        self.assertEqual(len(_re.findall(r"\bis_triggered_only = yes\b", ev_txt)), 8)
        self.assertNotIn("mean_time_to_happen", ev_txt)

        v300_dec = (mod / "common/decisions/DHGE_v300_econ_decol_decisions.txt").read_text(encoding="utf-8")
        self.assertGreaterEqual(v300_dec.count("add_money_with_tooltip_effect = yes"), 10)

        # 3. Naval 2.0 defines (in-place in 01_DH.lua + non-duplicate additions in DHGE_combat_defines.lua) & Naval AI
        dh_lua = (mod / "common/defines/01_DH.lua").read_text(encoding="utf-8")
        self.assertIn("NDefines.NNavy.SUB_DETECTION_CHANCE_BASE = 4.5", dh_lua)
        self.assertIn("NDefines.NNavy.CONVOY_EFFICIENCY_LOSS_MODIFIER = 1.45", dh_lua)
        self.assertIn("NDefines.NNavy.CONVOY_EFFICIENCY_REGAIN_AFTER_DAYS = 7", dh_lua)

        cbt_lua = (mod / "common/defines/DHGE_combat_defines.lua").read_text(encoding="utf-8")
        for key in (
            "NDefines.NNavy.SUBMARINE_BASE_TORPEDO_REVEAL_CHANCE = 0.08",
            "NDefines.NNavy.CONVOY_DEFENSE_MAX_CONVOY_TO_SHIP_RATIO = 8.0",
            "NDefines.NNavy.SHORE_BOMBARDMENT_CAP = 0.40",
            "NDefines.NAir.NAVAL_STRIKE_CARRIER_MULTIPLIER = 9.5",
            "NDefines.NNavy.FUEL_COST_MULT = 0.14",
        ):
            self.assertIn(key, cbt_lua)

        nai_txt = _re.sub(r"#[^\n]*", "", (mod / "common/ai_strategy/DHGE_v470_naval_ai.txt").read_text(encoding="utf-8"))
        self.assertEqual(len(_re.findall(r"^DHGE_v470_AI_[A-Za-z0-9_]+\s*=\s*\{", nai_txt, _re.M)), 5)
        self.assertNotIn(">=", nai_txt)
        self.assertNotIn("<=", nai_txt)

        # 4. QoL 2.0: Compliance batch + auto-core toggle, MAX_NUM_AUTOMEDALS=12, Auto-Medal rule, STT SANDBOX_FULL
        comp_txt = (mod / "common/decisions/DHGE_v260_compliance_decisions.txt").read_text(encoding="utf-8")
        for cid in ("DHGE_v470_batch_semi_integrate_dec =", "DHGE_v470_batch_core_integrate_dec =", "DHGE_v470_toggle_autocore_dec ="):
            self.assertIn(cid, comp_txt)

        qol_lua = (mod / "common/defines/DHGE_qol_defines.lua").read_text(encoding="utf-8")
        self.assertIn("NDefines.NMilitary.MAX_NUM_AUTOMEDALS = 12", qol_lua)
        self.assertIn("NDefines.NMilitary.GENERATE_AI_DIV_COMMAND_HISTORY_ENTRIES = false", qol_lua)

        gr_txt = (mod / "common/game_rules/DHGE_v230_game_rules.txt").read_text(encoding="utf-8")
        self.assertIn("name = DHGE_STT_SANDBOX_FULL", gr_txt)
        self.assertIn("DHGE_rule_auto_medal =", gr_txt)
        self.assertIn("name = DHGE_AUTO_MEDAL_PLAYER_AUTO", gr_txt)

        stt_txt = (mod / "common/scripted_guis/DHGE_state_transfer_gui.txt").read_text(encoding="utf-8")
        self.assertGreaterEqual(stt_txt.count("DHGE_STT_SANDBOX_FULL"), 10)

        # 5. BOM & 103 1:1 EN/CN keys + BOM on edited v320 loc
        en_s1 = mod / "localisation/english/DHGE_v470_sprint1_l_english.yml"
        cn_s1 = mod / "localisation/simp_chinese/DHGE_v470_sprint1_l_simp_chinese.yml"
        self.assertTrue(en_s1.read_bytes().startswith(b"\xef\xbb\xbf"))
        self.assertTrue(cn_s1.read_bytes().startswith(b"\xef\xbb\xbf"))
        en_keys = _re.findall(r"^ ([A-Za-z0-9_.]+):0 ", en_s1.read_text(encoding="utf-8-sig"), _re.M)
        cn_keys = _re.findall(r"^ ([A-Za-z0-9_.]+):0 ", cn_s1.read_text(encoding="utf-8-sig"), _re.M)
        self.assertEqual(len(en_keys), 103)
        self.assertEqual(en_keys, cn_keys)
        self.assertTrue((mod / "localisation/english/DHGE_v320_l_english.yml").read_bytes().startswith(b"\xef\xbb\xbf"))
        self.assertTrue((mod / "localisation/simp_chinese/DHGE_v320_l_simp_chinese.yml").read_bytes().startswith(b"\xef\xbb\xbf"))

    def test_v470_sprint2_faction_card_and_1933_crises(self) -> None:
        import re as _re

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        # 1. Unified DHGE_faction_card effects (8 majors, floor > 30, reversion to 60, hysteresis 30-40, 180d lease, FRA gauge)
        eff = _re.sub(r"#[^\n]*", "", (mod / "common/scripted_effects/DHGE_v470_faction_card_effects.txt").read_text(encoding="utf-8"))
        for tag in ("GER", "SOV", "CHI", "ENG", "FRA", "ITA", "JAP", "USA"):
            self.assertIn(f"original_tag = {tag}", eff)
        for tok in (
            "DHGE_fc_reg_loyalty < 30",
            "DHGE_fc_reg_loyalty > 39.9",
            "DHGE_fc_reg_loyalty > 30",
            "DHGE_fc_f1 < 59.5",
            "DHGE_fc_lease_timer",
            "days = 180",
            "DHGE_fra_collapse_pressure",
            "DHGE_inner_circle_mod",
        ):
            self.assertIn(tok, eff)
        self.assertNotIn(">=", eff)
        self.assertNotIn("<=", eff)

        # 2. On-actions: zero on_daily, 25d singleton lock
        oa = _re.sub(r"#[^\n]*", "", (mod / "common/on_actions/DHGE_v470_faction_card_on_actions.txt").read_text(encoding="utf-8"))
        self.assertNotIn("on_daily", oa)
        self.assertIn("DHGE_v470_fc_monthly_lock", oa)
        self.assertIn("days = 25", oa)

        # 3. SGUI hygiene & D-1 obsidian-brass GUI
        sgui = (mod / "common/scripted_guis/DHGE_v470_faction_card_gui.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_faction_card_ui =", sgui)
        self.assertIn("dirty = DHGE_fc_dirty", sgui)
        self.assertIn("ai_enabled = { always = no }", sgui)
        self.assertEqual(sgui.count("_click = {"), 6)
        self.assertGreaterEqual(sgui.count("add_to_variable = { DHGE_fc_dirty = 1 }"), 6)
        self.assertNotIn("meta_effect", sgui)
        self.assertNotIn("meta_trigger", sgui)

        gui = (mod / "interface/DHGE_v470_faction_card.gui").read_text(encoding="utf-8")
        for spr in ("GFX_DHGE_d_cabinet_panel", "GFX_DHGE_d_cabinet_slot", "GFX_DHGE_d_cabinet_plaque", "GFX_DHGE_d_coldwar_crisis_fill"):
            self.assertIn(spr, gui)

        # 4. Five 1933 120d crisis missions & 12 triggered-only events (0 MTTH)
        dec = _re.sub(r"#[^\n]*", "", (mod / "common/decisions/DHGE_v470_1933_crises_decisions.txt").read_text(encoding="utf-8"))
        for mid in (
            "DHGE_v470_c33_usa_bank_holiday =",
            "DHGE_v470_c33_eng_ottawa_strain =",
            "DHGE_v470_c33_fra_budget_storm =",
            "DHGE_v470_c33_sov_grain_crunch =",
            "DHGE_v470_c33_ger_enabling_clock =",
        ):
            self.assertIn(mid, dec)
        self.assertEqual(dec.count("days_mission_timeout = 120"), 5)
        self.assertNotIn(">=", dec)
        self.assertNotIn("<=", dec)

        ev = _re.sub(r"#[^\n]*", "", (mod / "events/DHGE_v470_council_events.txt").read_text(encoding="utf-8"))
        self.assertEqual(len(_re.findall(r"^country_event\s*=\s*\{", ev, _re.M)), 12)
        self.assertEqual(len(_re.findall(r"\bis_triggered_only = yes\b", ev)), 12)
        self.assertNotIn("mean_time_to_happen", ev)

        # 5. Ideas (8) & BOM loc (153 1:1 EN/CN keys)
        ideas = (mod / "common/ideas/DHGE_v470_council_ideas.txt").read_text(encoding="utf-8")
        self.assertEqual(len(_re.findall(r"^\t\tDHGE_(?:fc|v470)_[A-Za-z0-9_]+\s*=\s*\{", ideas, _re.M)), 8)

        en_s2 = mod / "localisation/english/DHGE_v470_sprint2_l_english.yml"
        cn_s2 = mod / "localisation/simp_chinese/DHGE_v470_sprint2_l_simp_chinese.yml"
        self.assertTrue(en_s2.read_bytes().startswith(b"\xef\xbb\xbf"))
        self.assertTrue(cn_s2.read_bytes().startswith(b"\xef\xbb\xbf"))
        en_keys = _re.findall(r"^ ([A-Za-z0-9_.]+):0 ", en_s2.read_text(encoding="utf-8-sig"), _re.M)
        cn_keys = _re.findall(r"^ ([A-Za-z0-9_.]+):0 ", cn_s2.read_text(encoding="utf-8-sig"), _re.M)
        self.assertEqual(len(en_keys), 153)
        self.assertEqual(en_keys, cn_keys)

    def test_v470_sprint3_puppets_and_quotas(self) -> None:
        import re as _re

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        # 1. Dedicated puppet focus trees + 4 regional RK allow_branch submodules (276 nodes total)
        expected = {
            "DHGE_vic_focus.txt": 64,
            "DHGE_mbf_focus.txt": 40,
            "DHGE_ahd_focus.txt": 48,
            "DHGE_phc_brc_focus.txt": 64,
            "DHGE_rk_regional_submodules.txt": 60,
        }
        tot = 0
        for fn, cnt in expected.items():
            txt = _re.sub(r"#[^\n]*", "", (mod / "common/national_focus" / fn).read_text(encoding="utf-8"))
            found = len(_re.findall(r"^\s*(?:focus|shared_focus)\s*=\s*\{", txt, _re.M))
            self.assertEqual(found, cnt, f"Unexpected node count in {fn}: {found}")
            self.assertNotIn(">=", txt)
            self.assertNotIn("<=", txt)
            tot += found
        self.assertEqual(tot, 276)

        rk_main = (mod / "common/national_focus/DHGE_commissariat_focus.txt").read_text(encoding="utf-8")
        for sf in ("DHGE_RKSUB_EAST_root", "DHGE_RKSUB_WEST_root", "DHGE_RKSUB_MED_root", "DHGE_RKSUB_ATL_root"):
            self.assertIn(f"shared_focus = {sf}", rk_main)

        rk_sub = (mod / "common/national_focus/DHGE_rk_regional_submodules.txt").read_text(encoding="utf-8")
        self.assertEqual(rk_sub.count("allow_branch = {"), 4)

        # 2. Ideas (18), shared overlord quotas + WJW polish + BRC 1945.3 Aung San mission, 16 events (0 MTTH)
        ideas = (mod / "common/ideas/DHGE_v470_puppet_ideas.txt").read_text(encoding="utf-8")
        self.assertEqual(len(_re.findall(r"^\t\tDHGE_v470_[A-Za-z0-9_]+\s*=\s*\{", ideas, _re.M)), 18)

        dec = _re.sub(r"#[^\n]*", "", (mod / "common/decisions/DHGE_v470_overlord_quota_decisions.txt").read_text(encoding="utf-8"))
        for did in (
            "DHGE_v470_quota_resource_tithe =",
            "DHGE_v470_quota_machinery_levy =",
            "DHGE_v470_quota_auxiliary_garrison =",
            "DHGE_v470_quota_autonomy_concession =",
            "DHGE_v470_wjw_currency_stabilize =",
            "DHGE_v470_wjw_jiangnan_arsenal =",
            "DHGE_v470_brc_aung_san_defection_mission =",
        ):
            self.assertIn(did, dec)

        ev = _re.sub(r"#[^\n]*", "", (mod / "events/DHGE_v470_puppet_events.txt").read_text(encoding="utf-8"))
        self.assertEqual(len(_re.findall(r"^country_event\s*=\s*\{", ev, _re.M)), 16)
        self.assertEqual(len(_re.findall(r"\bis_triggered_only = yes\b", ev)), 16)
        self.assertNotIn("mean_time_to_happen", ev)
        self.assertIn("DHGE_v470_brc_defected_1945", ev)

        # 3. BOM & 652 1:1 EN/CN keys
        en_s3 = mod / "localisation/english/DHGE_v470_sprint3_l_english.yml"
        cn_s3 = mod / "localisation/simp_chinese/DHGE_v470_sprint3_l_simp_chinese.yml"
        self.assertTrue(en_s3.read_bytes().startswith(b"\xef\xbb\xbf"))
        self.assertTrue(cn_s3.read_bytes().startswith(b"\xef\xbb\xbf"))
        en_keys = _re.findall(r"^ ([A-Za-z0-9_.]+):0 ", en_s3.read_text(encoding="utf-8-sig"), _re.M)
        cn_keys = _re.findall(r"^ ([A-Za-z0-9_.]+):0 ", cn_s3.read_text(encoding="utf-8-sig"), _re.M)
        self.assertEqual(len(en_keys), 654)
        self.assertEqual(en_keys, cn_keys)

    def test_v470_sprint3b_v460_live_fixes_and_guards(self) -> None:
        import sys as _sys
        import tempfile as _tempfile

        tools_dir = Path(__file__).resolve().parent
        if str(tools_dir) not in _sys.path:
            _sys.path.insert(0, str(tools_dir))
        import check_mod as _cm
        import parse_live_telemetry as _plt

        repo = tools_dir.parent
        mod = repo / "mod"

        # 1. Real mod passes all 6 new v460_live regression guards with 0 errors
        g_errs = _cm.check_v460_live_regression_guards(mod, game_dir=_cm.DEFAULT_GAME_DIR)
        self.assertEqual(g_errs, [], f"Regression guards failed: {g_errs}")

        pop = (mod / "interface/popupwindow.gui").read_text(encoding="utf-8")
        self.assertIn('name = "facility_captured_popup_window"', pop)
        self.assertIn('name = "project_research_completed"', pop)
        self.assertIn('spriteType = "GFX_agency_popup_bg"', pop.split('name = "paper_background"', 1)[1][:220])

        # 2. P0/P1/P2/P3 live-run spot assertions
        asia_oa = (mod / "common/on_actions/DHGE_v301_asia_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("has_resistance = yes\n\t\t\t\t\t\t\t\t\t\t\tOR = { is_core_of = CHI is_core_of = N4A is_core_of = PRC }", asia_oa)
        bw = (mod / "events/DHGE_v460_branch_warlords_events.txt").read_text(encoding="utf-8")
        self.assertIn("add_equipment_to_stockpile = { type = Small_Arms_equipment_1935 amount = 600 producer = NWB }", bw)
        self.assertIn("add_equipment_to_stockpile = { type = Small_Arms_equipment_1935 amount = 550 producer = HCP }", bw)
        swl = (mod / "events/DHGE_v460_six_warlords_events.txt").read_text(encoding="utf-8")
        self.assertEqual(swl.count("DHGE_V460_SWL id="), 48)
        se_eff = (mod / "common/scripted_effects/DHGE_v380_superevents_effects.txt").read_text(encoding="utf-8")
        self.assertNotIn('DHGE_se_id = 87 } } scoped_sound_effect = "EVENTSOUND_Roosevelts_Death"', se_eff)
        ap_oa = (mod / "common/on_actions/DHGE_v403_axis_puppets_on_actions.txt").read_text(encoding="utf-8")
        self.assertGreaterEqual(ap_oa.count("original_tag = SPA"), 3)
        self.assertIn("OR = { is_historical_focus_on = no date > 1940.1.1 }", asia_oa)

        # 3. Synthetic negative test confirming each of the 6 guards catches bad input
        with _tempfile.TemporaryDirectory() as tmp:
            tmod = Path(tmp)
            (tmod / "interface").mkdir(parents=True)
            (tmod / "common/decisions").mkdir(parents=True)
            (tmod / "common/special_projects/projects").mkdir(parents=True)
            (tmod / "common/military_industrial_organization/organizations").mkdir(parents=True)
            (tmod / "events").mkdir(parents=True)
            (tmod / "interface/popupwindow.gui").write_text('guiTypes = { containerWindowType = { name = "only_one" } }\n', encoding="utf-8")
            (tmod / "interface/DHGE_bad.gui").write_text(
                'guiTypes = {\n'
                '  containerWindowType = {\n'
                '    name = "w"\n'
                '    instantTextBoxType = { name = "t" iconType = { name = "bad_nest" } }\n'
                '    iconType = { name = "i" size = { width = 10 height = 10 } }\n'
                '    buttonType = { name = "b" size = { width = 20 height = 20 } }\n'
                '  }\n'
                '}\n',
                encoding="utf-8",
            )
            (tmod / "common/decisions/bad.txt").write_text("cat = { d = { available = { political_power > 20 } } }\n", encoding="utf-8")
            (tmod / "events/bad.txt").write_text("country_event = {\n a\n d\n d\n e\n q\n p\n}\n", encoding="utf-8")
            (tmod / "common/special_projects/projects/bad.txt").write_text(
                "sp_x = { resource_cost = { resources = { oil = 2 } } ai_will_do = { modifier = { FROM = { is_major = yes } } } }\n",
                encoding="utf-8",
            )
            (tmod / "common/military_industrial_organization/organizations/bad.txt").write_text(
                "m = { trait = { equipment_bonus = { limit_to_equipment_type = { submarine } } } }\n",
                encoding="utf-8",
            )
            bad_errs = "\n".join(_cm.check_v460_live_regression_guards(tmod, game_dir=None))
            for tag in (
                "[gui-vanilla-window-guard]",
                "illegally nested inside",
                "iconType does not support",
                "buttonType size must use",
                "[bare-political-power-guard]",
                "[char-split-effect-guard]",
                "oil is illegal",
                "use ROOT = { ... }",
                "[mio-limit-placement-guard]",
            ):
                self.assertIn(tag, bad_errs)

        # 4. Scorecard marks future unmet windowed milestones as NOT_REACHED on partial runs (v460_live P3)
        v460_dir = repo / "tests/runs/v460_live"
        if v460_dir.is_dir():
            sc460 = _plt.compute_scorecard(v460_dir)
            by_title = {m["title"]: m["status"] for m in sc460["milestones"]}
            self.assertEqual(by_title.get("Operation Barbarossa Declared (GER -> SOV, 1941-1942)"), "NOT_REACHED")
            self.assertEqual(by_title.get("Pacific War Outbreak (JAP -> USA or ENG, 1941-1942)"), "NOT_REACHED")
            self.assertEqual(by_title.get("Fall of France (FRA Capitulates in 1940-1941)"), "NOT_REACHED")

    def test_v470_sprint4_dehollow_and_ui(self) -> None:
        import check_mod as _cm
        import hashlib as _hashlib
        import json as _json
        import re as _re
        from pdx_parser import children_of as _children_of, get_nodes as _get_nodes, parse_file as _parse_file

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        # 1. All 450 v310-v370 focuses have 0 remaining pure-numeric hollow completion_rewards
        simple_keys = {
            "add_political_power", "add_stability", "add_war_support",
            "army_experience", "navy_experience", "air_experience",
            "add_command_power", "add_manpower", "add_popularity",
            "custom_effect_tooltip", "log",
        }
        v3_files = (
            "DHGE_v310_term_focus_pilot.txt",
            "DHGE_v320_wave1_term_focuses.txt",
            "DHGE_v340_yalta_expansion_focus.txt",
            "DHGE_v350_ger_alt_expansion.txt",
            "DHGE_v360_four_majors_focus.txt",
            "DHGE_v370_axis_asia_focus.txt",
        )
        total_v3 = 0
        hollow_v3 = []
        for fn in v3_files:
            def _walk(ns, _fn=fn):
                nonlocal total_v3
                for n in ns:
                    if n.key in ("focus", "shared_focus") and isinstance(n.value, list):
                        total_v3 += 1
                        ch = _children_of(n)
                        fid = str(_get_nodes(ch, "id")[0].value).strip('"') if _get_nodes(ch, "id") else "?"
                        cr = _get_nodes(ch, "completion_reward")
                        if not cr or not isinstance(cr[0].value, list):
                            hollow_v3.append(f"{_fn}:{fid}")
                        else:
                            rkeys = [c.key for c in _children_of(cr[0]) if c.key]
                            if all(k in simple_keys for k in rkeys):
                                hollow_v3.append(f"{_fn}:{fid}")
                    elif isinstance(n.value, list):
                        _walk(n.value, _fn)
            _walk(_parse_file(mod / "common/national_focus" / fn))
        self.assertEqual(total_v3, 450)
        self.assertEqual(hollow_v3, [], f"Hollow v310-v370 focuses left: {hollow_v3[:8]}")

        # 16 themed timed ideas present
        dh_ideas = (mod / "common/ideas/DHGE_v470_dehollow_ideas.txt").read_text(encoding="utf-8")
        self.assertEqual(len(_re.findall(r"^\t\tDHGE_v470_dh_[a-z0-9_]+\s*=\s*\{", dh_ideas, _re.M)), 16)

        # 2. GER_focus.txt has 24 guarded DHGE_bop_GER inline hooks + synced receipt sha256
        ger_fp = mod / "common/national_focus/GER_focus.txt"
        ger_bytes = ger_fp.read_bytes()
        ger_txt = ger_bytes.decode("utf-8")
        self.assertEqual(ger_txt.count("add_power_balance_value = { id = DHGE_bop_GER"), 24)
        rec = _json.loads((repo / "baseline/override_receipts.json").read_text(encoding="utf-8"))
        self.assertEqual(_hashlib.sha256(ger_bytes).hexdigest(), rec["overrides"]["common/national_focus/GER_focus.txt"]["current_sha256"])

        # 3. Subject Manager 2.0 attached to DHGE_v320_puppets_cat + clean SGUI hygiene
        cats = (mod / "common/decisions/categories/DHGE_v320_categories.txt").read_text(encoding="utf-8")
        self.assertIn("scripted_gui = DHGE_subject_manager_ui", cats)
        for rel in (
            "common/scripted_guis/DHGE_v470_subject_manager_gui.txt",
            "common/scripted_guis/DHGE_v470_topbar_drawer_gui.txt",
            "common/scripted_guis/DHGE_v470_autohub_ext_gui.txt",
        ):
            st = (mod / rel).read_text(encoding="utf-8")
            self.assertIn("dirty =", st, rel)
            self.assertIn("ai_enabled = { always = no }", st, rel)
            self.assertNotIn("meta_effect", st, rel)
            self.assertNotIn("meta_trigger", st, rel)

        # 4. Topbar 7->3 drawer consolidation keeps deadzone clear & gates 4 legacy topbar SGUIs
        self.assertEqual(_cm.check_topbar_deadzone_guard(mod), [])
        for sg in (
            "DHGE_achievements_gui.txt",
            "DHGE_almanac_gui.txt",
            "DHGE_guides_gui.txt",
            "DHGE_theater_warroom_gui.txt",
        ):
            self.assertIn("DHGE_tb_compact = 1", (mod / "common/scripted_guis" / sg).read_text(encoding="utf-8"), sg)

        # 5. HTD presets 85..96 present & ZERO DHGE_hsd_*
        htd_loc = (mod / "common/scripted_localisation/DHGE_v240_htd_loc.txt").read_text(encoding="utf-8")
        for i in range(85, 97):
            self.assertIn(f"DHGE_HTD_P{i}_NAME", htd_loc)
            self.assertIn(f"DHGE_HTD_P{i}_META", htd_loc)
        self.assertNotIn("DHGE_hsd_", htd_loc)

        # 6. BOM 1:1 EN/CN sprint4 loc parity
        en_raw = (mod / "localisation/english/DHGE_v470_sprint4_l_english.yml").read_bytes()
        cn_raw = (mod / "localisation/simp_chinese/DHGE_v470_sprint4_l_simp_chinese.yml").read_bytes()
        self.assertTrue(en_raw.startswith(b"\xef\xbb\xbf"))
        self.assertTrue(cn_raw.startswith(b"\xef\xbb\xbf"))
        en_keys = _re.findall(r"^\s+([A-Za-z0-9_.\-]+):\d+\s+\"", en_raw.decode("utf-8-sig"), _re.M)
        cn_keys = _re.findall(r"^\s+([A-Za-z0-9_.\-]+):\d+\s+\"", cn_raw.decode("utf-8-sig"), _re.M)
        self.assertEqual(en_keys, cn_keys)
        self.assertEqual(len(en_keys), 123)

    def test_v470_sprint5_wave3_and_phase_t1(self) -> None:
        import json as _json
        import re as _re
        from pdx_parser import children_of as _children_of, parse_file as _parse_file

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"
        sa = repo / "release_standalone" / "ShatteredDawn"

        # 1. Wave-3a: 100% top-level equipment files + land/air/naval upgrades owned in mod/
        expected_land = (
            "LAND_AA.txt", "LAND_AT.txt", "LAND_Armor_Heavy.txt", "LAND_Armor_Light.txt",
            "LAND_Armor_Modern.txt", "LAND_Armored_Cars.txt", "LAND_Mechanized.txt",
            "LAND_Motorized.txt", "LAND_Railway_Gun.txt", "LAND_Support_eq.txt",
            "LAND_Trains.txt", "LAND_Utility_Helicopters.txt",
        )
        rec = _json.loads((repo / "baseline/override_receipts.json").read_text(encoding="utf-8"))
        for fn in expected_land:
            fp = mod / "common/units/equipment" / fn
            self.assertTrue(fp.is_file(), f"Missing promoted {fn}")
            self.assertFalse(fp.read_bytes().startswith(b"\xef\xbb\xbf"), f"BOM in {fn}")
            self.assertIn(f"common/units/equipment/{fn}", rec["overrides"])
        if (sa / "common/units/equipment").is_dir():
            sa_eq = {p.name for p in (sa / "common/units/equipment").glob("*.txt")}
            mod_eq = {p.name for p in (mod / "common/units/equipment").glob("*.txt")}
            self.assertEqual(sa_eq - mod_eq, set(), f"Unpromoted equipment files: {sorted(sa_eq - mod_eq)}")

        # 2. Phase T-1 + T-2: land_upgrades (7 classic 8-level + 2 NSB 20-level) & air_upgrades (11 classic 8-level)
        lu_lv = [int(x) for x in _re.findall(r"\bmax_level\s*=\s*(\d+)", (mod / "common/units/equipment/upgrades/land_upgrades.txt").read_text(encoding="utf-8"))]
        self.assertEqual(lu_lv.count(8), 7, f"land_upgrades classic levels={lu_lv}")
        self.assertEqual(lu_lv.count(20), 2, f"land_upgrades NSB levels={lu_lv}")
        au_lv = [int(x) for x in _re.findall(r"\bmax_level\s*=\s*(\d+)", (mod / "common/units/equipment/upgrades/air_upgrades.txt").read_text(encoding="utf-8"))]
        self.assertEqual(len(au_lv), 11)
        self.assertTrue(all(lv == 8 for lv in au_lv), f"air_upgrades levels={au_lv}")

        # 3. Phase T-1: +12 additive Tier-6 Cold War MtG ship modules (88 + 10 + 12 = 110 total), all tech-wired
        def _mod_ids(fp: Path) -> list[str]:
            out: list[str] = []
            for n in _parse_file(fp):
                if n.key == "equipment_modules" and isinstance(n.value, list):
                    for ch in _children_of(n):
                        if ch.key and ch.key != "limit" and isinstance(ch.value, list):
                            out.append(ch.key)
            return out

        m_base = _mod_ids(mod / "common/units/equipment/modules/00_ship_modules.txt")
        m_v270 = _mod_ids(mod / "common/units/equipment/modules/DHGE_v270_ship_modules.txt")
        m_v470 = _mod_ids(mod / "common/units/equipment/modules/DHGE_v470_ship_modules.txt")
        self.assertEqual(len(m_base), 88)
        self.assertEqual(len(m_v270), 10)
        self.assertEqual(len(m_v470), 12)
        self.assertEqual(len(set(m_base) | set(m_v270) | set(m_v470)), 110)

        tech_blob = "\n".join(
            (mod / "common/technologies" / tf).read_text(encoding="utf-8")
            for tf in ("Electronics.txt", "SEA_Capital_Ships.txt", "SEA_Screens.txt")
        )
        for mid in m_v470:
            self.assertIn(mid, tech_blob, f"Ship module {mid} not wired to any tech")

        # 4. Phase T-1: 8 unified designer-prep equipment groups (zero non-existent tank_chassis/airframe refs)
        pg_txt = (mod / "common/equipment_groups/DHGE_v470_designer_prep_groups.txt").read_text(encoding="utf-8")
        self.assertEqual(len(_re.findall(r"^dhge_prep_[a-z0-9_]+\s*=\s*\{", pg_txt, _re.M)), 8)
        pg_code = _re.sub(r"#[^\n]*", "", pg_txt)
        self.assertNotRegex(pg_code, r"(tank_chassis|airframe)")

        # 5. BOM 1:1 EN/CN sprint5 loc parity
        en_raw = (mod / "localisation/english/DHGE_v470_sprint5_l_english.yml").read_bytes()
        cn_raw = (mod / "localisation/simp_chinese/DHGE_v470_sprint5_l_simp_chinese.yml").read_bytes()
        self.assertTrue(en_raw.startswith(b"\xef\xbb\xbf") and cn_raw.startswith(b"\xef\xbb\xbf"))
        en_keys = _re.findall(r"^\s+([A-Za-z0-9_.\-]+):\d+\s+\"", en_raw.decode("utf-8-sig"), _re.M)
        cn_keys = _re.findall(r"^\s+([A-Za-z0-9_.\-]+):\d+\s+\"", cn_raw.decode("utf-8-sig"), _re.M)
        self.assertEqual(en_keys, cn_keys)
        self.assertEqual(len(en_keys), 32)

    def test_v480_sprint1_v470_live_fixes_and_portraits(self) -> None:
        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        # 1. Verified small (53x65) portrait rewires incl. JAP Ogura & Takahashi; surname mismatch Ye_Peng excluded
        jap_cab = (mod / "common/characters/DHGE_v320_cabinet_ministers.txt").read_text(encoding="utf-8")
        self.assertIn("GFX_idea_Ogura_Masatsune", jap_cab)
        self.assertIn("GFX_idea_Takahashi_Korekiyo", jap_cab)
        wjw_min = (mod / "common/characters/DHGE_v280_minor_chars.txt").read_text(encoding="utf-8")
        self.assertNotIn("GFX_idea_Deng_Ye_Peng", wjw_min)

        # 2. SE #1-#40 mismatched audio permuted (#19 Marco Polo -> Second_Sino_Japanese_War, #17 != Pearl Harbor)
        se_txt = (mod / "common/scripted_effects/DHGE_redux_ui_effects.txt").read_text(encoding="utf-8")
        self.assertIn('DHGE_se_id = 19 } } scoped_sound_effect = "EVENTSOUND_Second_Sino_Japanese_War"', se_txt)
        self.assertIn('DHGE_se_id = 29 } } scoped_sound_effect = "EVENTSOUND_Attack_on_Pearl_Harbor"', se_txt)
        self.assertNotIn('DHGE_se_id = 17 } } scoped_sound_effect = "EVENTSOUND_Attack_on_Pearl_Harbor"', se_txt)

        # 3. N4A protected from premature NRG/WJW ownership annexation in all 3 collaborator scripts
        for rel in (
            "events/DHGE_china_collab_events.txt",
            "events/DHGE_china_detail_events.txt",
            "common/decisions/DHGE_china_collab_decisions.txt",
        ):
            t = (mod / rel).read_text(encoding="utf-8")
            self.assertIn("is_owned_by = N4A N4A = { has_war_with = JAP }", t, rel)
            self.assertIn("set_state_controller_to = NRG", t, rel)

        # 4. Partisan AI unlocked & has_resistance = yes guarded
        v330 = (mod / "common/decisions/DHGE_v330_decisions.txt").read_text(encoding="utf-8")
        self.assertIn("original_tag = PRC", v330)
        self.assertIn("has_resistance = yes", v330)
        self.assertIn("Small_Arms_equipment_1935", v330)

        # 5. Pre-war MIL inflation recalibration (Tier 0 neutral, no AI free CIV spawn, USA/ENG/FRA/ITA brakes)
        econ = (mod / "common/scripted_effects/DHGE_v470_economy_effects.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_v320_econ_bld = 0.0", econ)
        self.assertIn("money_to_gain = -1200", econ)
        bal = (mod / "common/ai_strategy/DHGE_v470_live_balance_ai.txt").read_text(encoding="utf-8")
        for blk in (
            "DHGE_v470_AI_USA_Peacetime_Mil_Restraint",
            "DHGE_v480_AI_USA_Peacetime_Mil_HardBrake",
            "DHGE_v480_AI_ENG_Prewar_Mil_Restraint",
            "DHGE_v480_AI_ENG_Prewar_Mil_HardBrake",
            "DHGE_v480_AI_FRA_Prewar_Mil_Restraint",
            "DHGE_v480_AI_ITA_Prewar_Mil_Restraint",
        ):
            self.assertIn(f"{blk} =", bal)

    def test_v480_sprint1b_ctd_and_mio_gfx(self) -> None:
        """v4.8.0-s1b: Facility need_detection=no CTD bypass, MIO department icon aliases, SCW EQG & NOR surrender."""
        import re as _re
        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        # 1. All 4 Special Project facilities use need_detection = no (no need_detection = yes left)
        bld = _re.sub(r"#[^\n]*", "", (mod / "common/buildings/00_buildings.txt").read_text(encoding="utf-8"))
        self.assertNotRegex(bld, r"\bneed_detection\s*=\s*yes\b")
        self.assertEqual(len(_re.findall(r"\bneed_detection\s*=\s*no\b", bld)), 4)

        # 2. MIO department icon aliases cover the 3 v470_live spammed keys + all core DH archetypes
        gfx_fp = mod / "interface/DHGE_v480_mio_department_icons.gfx"
        self.assertTrue(gfx_fp.is_file())
        self.assertFalse(gfx_fp.read_bytes().startswith(b"\xef\xbb\xbf"))
        gtxt = gfx_fp.read_text(encoding="utf-8")
        sprites = _re.findall(r'name\s*=\s*"([^"]+)"', gtxt)
        self.assertEqual(len(sprites), len(set(sprites)), "Duplicate sprite name in MIO aliases")
        self.assertGreaterEqual(len(sprites), 90)
        for req in (
            "GFX_military_industrial_organization_Attacker_equipment",
            "GFX_military_industrial_organization_tac_bomber_equipment",
            "GFX_military_industrial_organization_strat_bomber_equipment",
            "GFX_military_industrial_organization_light_armor_equipment",
            "GFX_military_industrial_organization_medium_armor_equipment",
            "GFX_military_industrial_organization_fighter_equipment",
            "GFX_military_industrial_organization_DD_equipment",
        ):
            self.assertIn(req, sprites)

        # 3. SPA EQG release guarded against mid-SCW firing; NOR Weserubung surrender_limit tightened
        mp = (mod / "common/decisions/DHGE_v410_majors_puppets.txt").read_text(encoding="utf-8")
        m_eqg = _re.search(r"DHGE_v410_rel_SPA_guinea\s*=\s*\{.*?ai_will_do", mp, _re.S)
        self.assertIsNotNone(m_eqg)
        self.assertIn("has_civil_war = no", m_eqg.group(0))
        nor = (mod / "common/ideas/DHGE_nor_ideas.txt").read_text(encoding="utf-8")
        self.assertIn("surrender_limit = -0.10", nor)

    def test_v480_sprint2_nsb_tank_designer(self) -> None:
        """v4.8.0-s2 (Phase T-2): Dual-mode NSB Tank Designer (88 modules, 31 DIY chassis, 292 blueprints, AI roles, BOM loc)."""
        import re as _re
        import sys as _sys
        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"
        tools_dir = repo / "tools"
        if str(tools_dir) not in _sys.path:
            _sys.path.insert(0, str(tools_dir))
        import check_mod as _cm

        # 1. Game rule DHGE_rule_designer_mode present
        gr = (mod / "common/game_rules/DHGE_v230_game_rules.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_rule_designer_mode =", gr)
        self.assertIn("DHGE_DESIGNER_AUTO_DLC", gr)
        self.assertIn("DHGE_DESIGNER_CLASSIC_ONLY", gr)

        # 2. land_upgrades.txt keeps 7 classic 8-level tracks + adds 2 NSB 20-level tracks with DH tech gates
        lu = (mod / "common/units/equipment/upgrades/land_upgrades.txt").read_text(encoding="utf-8")
        self.assertIn("tank_nsb_engine_upgrade =", lu)
        self.assertIn("tank_nsb_armor_upgrade =", lu)
        self.assertNotIn("engine_tech_1", lu)
        self.assertNotIn("armor_tech_1", lu)

        # 3. DHGE_v480_tank_modules.txt gated on NSB, >=80 modules, 100% unlocked in LAND_Armor.txt
        tm_fp = mod / "common/units/equipment/modules/DHGE_v480_tank_modules.txt"
        self.assertFalse(tm_fp.read_bytes().startswith(b"\xef\xbb\xbf"))
        tm = tm_fp.read_text(encoding="utf-8")
        self.assertIn('limit = { has_dlc = "No Step Back" }', tm)
        mids = [m for m in _re.findall(r"^\t([A-Za-z0-9_]+)\s*=\s*\{", tm, _re.M) if m != "limit"]
        self.assertGreaterEqual(len(mids), 80)
        la = (mod / "common/technologies/LAND_Armor.txt").read_text(encoding="utf-8")
        for mid in mids:
            self.assertIn(mid, la, f"Tank module {mid} missing from LAND_Armor.txt")

        # 4. zzz_DHGE_v480_tank_diy_eq.txt defines >=37 DIY chassis on native DH archetypes (zero non-DH tank_chassis archetype)
        eq_fp = mod / "common/units/equipment/zzz_DHGE_v480_tank_diy_eq.txt"
        self.assertFalse(eq_fp.read_bytes().startswith(b"\xef\xbb\xbf"))
        eq = eq_fp.read_text(encoding="utf-8")
        cids = _re.findall(r"^\t(dhge_[a-z]+_diy_\d+)\s*=\s*\{", eq, _re.M)
        self.assertGreaterEqual(len(cids), 37)
        for cid in cids:
            self.assertIn(cid, la, f"DIY chassis {cid} missing from LAND_Armor.txt")

        # 5. Blueprints GUI defines windows for every DIY chassis + 7 archetypes without iconType size=
        bp_fp = mod / "interface/equipmentdesigner/tanks/DHGE_v480_tank_blueprints.gui"
        self.assertTrue(bp_fp.is_file())
        bp = bp_fp.read_text(encoding="utf-8")
        for cid in cids:
            self.assertIn(f'name = "equipment_designer_{cid}"', bp)

        # 6. Multi-domain check_ai_equipment_slots passes cleanly with zero errors
        slot_errs = _cm.check_ai_equipment_slots(mod)
        self.assertEqual(slot_errs, [], f"ai_equipment slot errors: {slot_errs[:5]}")

        # 7. BOM EN/CN loc parity (138 keys)
        en_raw = (mod / "localisation/english/DHGE_v480_tank_designer_l_english.yml").read_bytes()
        cn_raw = (mod / "localisation/simp_chinese/DHGE_v480_tank_designer_l_simp_chinese.yml").read_bytes()
        self.assertTrue(en_raw.startswith(b"\xef\xbb\xbf"))
        self.assertTrue(cn_raw.startswith(b"\xef\xbb\xbf"))
        ek = set(_re.findall(r"^\s*([A-Za-z0-9_.-]+):\d*\s*\"", en_raw.decode("utf-8-sig"), _re.M))
        ck = set(_re.findall(r"^\s*([A-Za-z0-9_.-]+):\d*\s*\"", cn_raw.decode("utf-8-sig"), _re.M))
        self.assertEqual(ek, ck)
        self.assertGreaterEqual(len(ek), 130)

    def test_v480_sprint3_bba_plane_designer(self) -> None:
        """v4.8.0-s3 (Phase T-3): Dual-mode BBA Plane Designer (89 modules, 50 DIY airframes, 447 blueprints, thrust>=weight, AI roles, BOM loc)."""
        import re as _re
        import sys as _sys
        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"
        tools_dir = repo / "tools"
        if str(tools_dir) not in _sys.path:
            _sys.path.insert(0, str(tools_dir))
        import check_mod as _cm

        # 1. DHGE_v480_plane_modules.txt gated on BBA, >=85 modules, 100% unlocked across AIR_{Light,Heavy}_Aircraft.txt
        pm_fp = mod / "common/units/equipment/modules/DHGE_v480_plane_modules.txt"
        self.assertFalse(pm_fp.read_bytes().startswith(b"\xef\xbb\xbf"))
        pm = pm_fp.read_text(encoding="utf-8")
        self.assertIn('limit = { has_dlc = "By Blood Alone" }', pm)
        mids = [m for m in _re.findall(r"^\t([A-Za-z0-9_]+)\s*=\s*\{", pm, _re.M) if m != "limit"]
        self.assertGreaterEqual(len(mids), 85)
        air_techs = (
            (mod / "common/technologies/AIR_Light_Aircraft.txt").read_text(encoding="utf-8")
            + "\n"
            + (mod / "common/technologies/AIR_Heavy_Aircraft.txt").read_text(encoding="utf-8")
        )
        for mid in mids:
            self.assertIn(mid, air_techs, f"Plane module {mid} missing from AIR tech trees")

        # 2. zzz_DHGE_v480_plane_diy_eq.txt defines >=54 DIY airframes on native DH archetypes, all tech-wired
        aeq_fp = mod / "common/units/equipment/zzz_DHGE_v480_plane_diy_eq.txt"
        self.assertFalse(aeq_fp.read_bytes().startswith(b"\xef\xbb\xbf"))
        aeq = aeq_fp.read_text(encoding="utf-8")
        aids = _re.findall(r"^\t(dhge_[a-z_]+_diy_\d+)\s*=\s*\{", aeq, _re.M)
        self.assertGreaterEqual(len(aids), 54)
        for aid in aids:
            self.assertIn(aid, air_techs, f"DIY airframe {aid} missing from AIR tech trees")

        # 3. Blueprint GUI covers all 50 airframes
        bp = (mod / "interface/equipmentdesigner/planes/DHGE_v480_plane_blueprints.gui").read_text(encoding="utf-8")
        for aid in aids:
            self.assertIn(f'name = "equipment_designer_{aid}"', bp)

        # 4. Multi-domain check_ai_equipment_slots validates ship + tank + plane roles cleanly
        self.assertEqual(_cm.check_ai_equipment_slots(mod), [])

        # 5. Day-1 on_startup seed includes both tank & plane (zero on_daily)
        oa = (mod / "common/on_actions/DHGE_v480_designer_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_v480_tank_diy_seed_done", oa)
        self.assertIn("DHGE_v480_plane_diy_seed_done", oa)
        self.assertNotIn("on_daily", _re.sub(r"#[^\n]*", "", oa))

        # 6. BOM EN/CN loc parity (194 keys)
        en_raw = (mod / "localisation/english/DHGE_v480_plane_designer_l_english.yml").read_bytes()
        cn_raw = (mod / "localisation/simp_chinese/DHGE_v480_plane_designer_l_simp_chinese.yml").read_bytes()
        self.assertTrue(en_raw.startswith(b"\xef\xbb\xbf"))
        self.assertTrue(cn_raw.startswith(b"\xef\xbb\xbf"))
        ek = set(_re.findall(r"^\s*([A-Za-z0-9_.-]+):\d*\s*\"", en_raw.decode("utf-8-sig"), _re.M))
        ck = set(_re.findall(r"^\s*([A-Za-z0-9_.-]+):\d*\s*\"", cn_raw.decode("utf-8-sig"), _re.M))
        self.assertEqual(ek, ck)
        self.assertGreaterEqual(len(ek), 190)

    def test_v480_sprint4_ai2_perf_and_peace(self) -> None:
        """v4.8.0-s4: 7 Pacific AI areas, AI 2.0 staging/fuel/lend-lease, anti-enclave peace AI, perf & difficulty rules."""
        import re as _re
        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        pa = (mod / "common/ai_areas/DHGE_v480_pacific_areas.txt").read_text(encoding="utf-8")
        for an in (
            "dhge_pac_hawaii_midway",
            "dhge_pac_solomons_ng",
            "dhge_pac_gilbert_marshall",
            "dhge_pac_marianas_palau",
            "dhge_pac_philippines",
            "dhge_pac_iwo_okinawa",
            "dhge_pac_home_islands",
        ):
            self.assertIn(f"{an} =", pa)

        for rel in (
            "common/ai_strategy/DHGE_v480_ai2_theaters.txt",
            "common/ai_strategy/DHGE_v480_ai_fuel_governor.txt",
            "common/ai_strategy/DHGE_v480_ai_lend_lease.txt",
        ):
            fp = mod / rel
            self.assertTrue(fp.is_file(), rel)
            t = _re.sub(r"#[^\n]*", "", fp.read_text(encoding="utf-8"))
            self.assertNotIn(">=", t, rel)
            self.assertNotIn("<=", t, rel)

        pc = (mod / "common/peace_conference/ai_peace/DHGE_peace_ai.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_pc_v480_anti_enclave =", pc)
        self.assertIn("ai_desire = -600", pc)
        self.assertIn("DHGE_pc_v480_anti_dup_puppet =", pc)
        self.assertIn("ai_desire = -500", pc)

        gr = (mod / "common/game_rules/DHGE_v230_game_rules.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_rule_perf_mode =", gr)
        self.assertIn("DHGE_rule_ai_difficulty =", gr)

        oa = (mod / "common/on_actions/DHGE_v480_perf_difficulty_on_actions.txt").read_text(encoding="utf-8")
        self.assertNotIn("on_daily", _re.sub(r"#[^\n]*", "", oa))
        self.assertIn("DHGE_v480_perf_diff_cd", oa)

        en_raw = (mod / "localisation/english/DHGE_v480_ai2_perf_l_english.yml").read_bytes()
        cn_raw = (mod / "localisation/simp_chinese/DHGE_v480_ai2_perf_l_simp_chinese.yml").read_bytes()
        self.assertTrue(en_raw.startswith(b"\xef\xbb\xbf") and cn_raw.startswith(b"\xef\xbb\xbf"))
        self.assertEqual(
            set(_re.findall(r"^\s*([A-Za-z0-9_.-]+):\d*\s*\"", en_raw.decode("utf-8-sig"), _re.M)),
            set(_re.findall(r"^\s*([A-Za-z0-9_.-]+):\d*\s*\"", cn_raw.decode("utf-8-sig"), _re.M)),
        )

    def test_v480_sprint5_refineries_joints_and_sp(self) -> None:
        """v4.8.0-s5: 3 resource refineries, logistics defines, 5 joint_focus trees (+40f), 8 faction goals, 4 Cold War SPs."""
        import re as _re
        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        bld = (mod / "common/buildings/00_buildings.txt").read_text(encoding="utf-8")
        ind = (mod / "common/technologies/Industry_And_Resources.txt").read_text(encoding="utf-8")
        rai = (mod / "common/ai_strategy/DHGE_v480_refinery_ai.txt").read_text(encoding="utf-8")
        for rname in ("dhge_steel_refinery", "dhge_aluminium_refinery", "dhge_rubber_refinery"):
            self.assertIn(f"{rname} =", bld)
            self.assertIn(f"building = {rname}", ind)
            self.assertIn(f"id = {rname}", rai)
        self.assertIn("resource@steel < -16", rai)
        self.assertIn("resource@aluminium < -16", rai)
        self.assertIn("resource@rubber < -16", rai)

        ed = (mod / "common/defines/DHGE_economy_defines.lua").read_text(encoding="utf-8")
        self.assertIn("MILITARY_FACTORY_COHERENCY_BONUS = 500", ed)
        self.assertIn("PRODUCTION_RESOURCE_LACK_PENALTY = -0.05", ed)
        self.assertIn("RAILWAY_CONVERSION_COOLDOWN = 13", ed)

        jf = (mod / "common/national_focus/DHGE_v480_joint_trees.txt").read_text(encoding="utf-8")
        self.assertEqual(len(_re.findall(r"^shared_focus\s*=\s*\{", jf, _re.M)), 5)
        self.assertEqual(len(_re.findall(r"^joint_focus\s*=\s*\{", jf, _re.M)), 35)

        fg = (mod / "common/factions/goals/DHGE_v480_faction_goals.txt").read_text(encoding="utf-8")
        self.assertEqual(len(_re.findall(r"^faction_goal_dhge_v480_[a-z_]+\s*=\s*\{", fg, _re.M)), 8)

        sp = (mod / "common/special_projects/projects/DHGE_v480_designer_projects.txt").read_text(encoding="utf-8")
        self.assertEqual(len(_re.findall(r"^sp_dhge_v480_[a-z0-9_]+\s*=\s*\{", sp, _re.M)), 4)
        self.assertNotIn("oil =", sp)
        self.assertIn("ROOT = { is_major = yes }", sp)

        en_raw = (mod / "localisation/english/DHGE_v480_s5_content_l_english.yml").read_bytes()
        cn_raw = (mod / "localisation/simp_chinese/DHGE_v480_s5_content_l_simp_chinese.yml").read_bytes()
        self.assertTrue(en_raw.startswith(b"\xef\xbb\xbf") and cn_raw.startswith(b"\xef\xbb\xbf"))
        ek = set(_re.findall(r"^\s*([A-Za-z0-9_.-]+):\d*\s*\"", en_raw.decode("utf-8-sig"), _re.M))
        ck = set(_re.findall(r"^\s*([A-Za-z0-9_.-]+):\d*\s*\"", cn_raw.decode("utf-8-sig"), _re.M))
        self.assertEqual(ek, ck)
        self.assertGreaterEqual(len(ek), 130)

    def test_v480_sprint6_v470_live_deep_fixes(self):
        """v4.8.0-s6: v470_live deep fixes — DH base whitelist, NAJ+China resistance, GND 1936, LBA guard, 1933 crisis PP, 23 large portraits, SE#17."""
        import re as _re
        import tempfile as _tf
        from tools import check_mod as _cm

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        # 1. Telemetry whitelist: frozen DH _Diplomatic_action_scripted_gui.txt context_type ignored, real DHGE error still caught
        with _tf.TemporaryDirectory() as td:
            ef = Path(td) / "error.log"
            ef.write_text(
                "[11:48:00][1933.01.01.01]: common/scripted_guis/_Diplomatic_action_scripted_gui.txt:3: Unknown context_type\n"
                "[11:48:00][1933.01.01.01]: common/scripted_guis/_Diplomatic_action_scripted_gui.txt:4: Unknown context_type\n",
                encoding="utf-8",
            )
            res = _cm.check_error_log_regression(ef)
            self.assertTrue(res["ok"])
            self.assertEqual(res["counts"]["mod_script_error"], 0)
            self.assertEqual(res["counts"]["other_engine"], 2)

            ef2 = Path(td) / "error2.log"
            ef2.write_text(
                "[11:48:00][1933.01.01.01]: common/events/DHGE_test.txt:1: Unknown effect foo\n",
                encoding="utf-8",
            )
            res2 = _cm.check_error_log_regression(ef2)
            self.assertFalse(res2["ok"])
            self.assertEqual(res2["counts"]["mod_script_error"], 1)

        # 2. NAJ wartime emergence + underground survival + annex guard + perf exclusion
        naj_oa = (mod / "common/on_actions/DHGE_naj_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_naj_wartime_uprising_spawned", naj_oa)
        self.assertIn("DHGE_NAJ_WARTIME_UPRISING", naj_oa)
        v304_oa = (mod / "common/on_actions/DHGE_v304_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_NAJ_GUERRILLA_UNDERGROUND", v304_oa)
        perf_oa = (mod / "common/on_actions/DHGE_v480_perf_difficulty_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("original_tag = NAJ", perf_oa)
        for p in (
            "common/decisions/DHGE_china_collab_decisions.txt",
            "events/DHGE_china_collab_events.txt",
            "events/DHGE_china_detail_events.txt",
        ):
            self.assertIn("is_owned_by = NAJ", (mod / p).read_text(encoding="utf-8"))

        # 3. Behind-enemy-lines Chinese resistance events + on_actions + BOM loc + Hundred Regiments hook
        cres_ev = (mod / "events/DHGE_v480_china_resistance_events.txt").read_text(encoding="utf-8")
        for eid in ("DHGE_v480_cres.1", "DHGE_v480_cres.2", "DHGE_v480_cres.3", "DHGE_v480_cres.4"):
            self.assertIn(f"id = {eid}", cres_ev)
        cres_ev_nc = _re.sub(r"#[^\n]*", "", cres_ev)
        self.assertNotIn("mean_time_to_happen", cres_ev_nc)
        cres_oa = (mod / "common/on_actions/DHGE_v480_china_resistance_on_actions.txt").read_text(encoding="utf-8")
        cres_oa_nc = _re.sub(r"#[^\n]*", "", cres_oa)
        self.assertNotIn("on_daily", cres_oa_nc)
        self.assertIn("DHGE_v480_cres.1", cres_oa)
        asia_oa = (mod / "common/on_actions/DHGE_v301_asia_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("id = DHGE_v480_cres.3", asia_oa)
        en_c = (mod / "localisation/english/DHGE_v480_china_resistance_l_english.yml").read_bytes()
        cn_c = (mod / "localisation/simp_chinese/DHGE_v480_china_resistance_l_simp_chinese.yml").read_bytes()
        self.assertTrue(en_c.startswith(b"\xef\xbb\xbf") and cn_c.startswith(b"\xef\xbb\xbf"))
        self.assertEqual(
            set(_re.findall(r"^\s*([A-Za-z0-9_.-]+):\d*\s*\"", en_c.decode("utf-8-sig"), _re.M)),
            set(_re.findall(r"^\s*([A-Za-z0-9_.-]+):\d*\s*\"", cn_c.decode("utf-8-sig"), _re.M)),
        )

        # 4. GND historical 1936 survival guard
        chi_ev = (mod / "events/DHGE_phase1_chi_events.txt").read_text(encoding="utf-8")
        self.assertIn("is_historical_focus_on = yes date < 1936.5.1", chi_ev)

        # 5. LBA/ITA colony pre-1940-06 call_allies AI block + immediate re-anchor in eu.10
        wj_ai = (mod / "common/ai_strategy/DHGE_v241_west_jap_ai.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_v480_ITA_Colonies_Hold_Off_WW2", wj_ai)
        self.assertIn("DHGE_v480_GER_No_Call_ITA_Colonies_Early", wj_ai)
        eu_ev = (mod / "events/DHGE_v301_europe_events.txt").read_text(encoding="utf-8")
        self.assertIn("src=eu10_immediate", eu_ev)

        # 6. 1933 crisis PP recalibration + FRA resolve PP parity + Fall Gelb calibration
        c33 = (mod / "common/decisions/DHGE_v470_1933_crises_decisions.txt").read_text(encoding="utf-8")
        self.assertNotIn("cost = 25", c33)
        self.assertNotIn("cost = 20", c33)
        self.assertEqual(len(_re.findall(r"\bcost = 10\b", c33)), 10)
        cev = (mod / "events/DHGE_v470_council_events.txt").read_text(encoding="utf-8")
        self.assertIn("add_timed_idea = { idea = DHGE_v470_fra_republic_steady days = 365 }\n\t\tadd_political_power = 30", cev)
        ef_id = (mod / "common/ideas/DHGE_v302_ef_med_ideas.txt").read_text(encoding="utf-8")
        self.assertIn("army_core_defence_factor = -0.10", ef_id)

        # 7. Remaining 23 GFX_P_* large portraits wired (BNB Brooke, BHC Sobhuza, RBR Joyce, etc.) & SE #17 1936 title
        sf = (mod / "common/characters/DHGE_v260_shell_fill.txt").read_text(encoding="utf-8")
        self.assertIn('large = "GFX_P_SWK_Charles_Vyner_Brooke_0"', sf)
        self.assertIn('large = "GFX_P_SWZ_Sobhuza_II_0"', sf)
        self.assertIn('large = "GFX_P_ENG_William_Joyce_0"', sf)
        se_cn = (mod / "localisation/simp_chinese/DHGE_redux_ui_l_simp_chinese.yml").read_text(encoding="utf-8-sig")
        se_en = (mod / "localisation/english/DHGE_redux_ui_l_english.yml").read_text(encoding="utf-8-sig")
        self.assertIn('DHGE_SE_17_TITLE:0 "昭和维新：二二六风暴"', se_cn)
        self.assertIn('DHGE_SE_17_TITLE:0 "Showa Restoration: The February Crisis"', se_en)


    def test_v481_live_fixes_and_art_batches_ef(self) -> None:
        """v4.8.1: 0 any_of empty, 100% pure NSB/BBA DLC hide, 91 script_enums, P1-P3 live fixes, Art-Batch E (100) + F (253)."""
        import csv as _csv
        import re as _re
        import tempfile as _tf
        from tools import check_mod as _cm

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        # 1. Zero empty inside any_of across ai_equipment + CI guard rejects synthetic empty
        for fn in ("DHGE_v480_tank_roles.txt", "DHGE_v480_plane_roles.txt"):
            txt = (mod / "common/ai_equipment" / fn).read_text(encoding="utf-8")
            self.assertNotRegex(txt, r"any_of\s*=\s*\{[^}]*\bempty\b")
        with _tf.TemporaryDirectory() as td:
            tm = Path(td)
            (tm / "common/ai_equipment").mkdir(parents=True)
            (tm / "common/units/equipment/modules").mkdir(parents=True)
            (tm / "common/units/equipment/modules/m.txt").write_text("equipment_modules = {}\n", encoding="utf-8")
            (tm / "common/ai_equipment/t.txt").write_text(
                "ai_eq = { r = { target_variant = { type = foo modules = { s = { any_of = { a empty } } } } } }\n",
                encoding="utf-8",
            )
            errs = _cm.check_ai_equipment_slots(tm)
            self.assertTrue(any("uses forbidden 'empty' inside any_of" in e for e in errs))

        # 2. All 3 refineries show_on_map = 0, all 91 DIY ids in script_enums.txt, pure DLC hide on legacy lines
        bld = (mod / "common/buildings/00_buildings.txt").read_text(encoding="utf-8")
        for rname in ("dhge_steel_refinery", "dhge_aluminium_refinery", "dhge_rubber_refinery"):
            m_b = _re.search(rf"{rname}\s*=\s*\{{.*?show_on_map\s*=\s*0", bld, _re.S)
            self.assertIsNotNone(m_b, rname)
        senum = (mod / "common/script_enums.txt").read_text(encoding="utf-8")
        for cid in ("dhge_lspg_diy_1938", "dhge_htd_diy_1943", "dhge_hspaa_diy_1943", "dhge_fb_diy_1945"):
            self.assertIn(cid, senum)
        for leg in ("common/units/equipment/LAND_Armor_Light.txt", "common/units/equipment/AIR_Fighters.txt"):
            self.assertIn("DHGE_DESIGNER_CLASSIC_ONLY", (mod / leg).read_text(encoding="utf-8"))
        doa = (mod / "common/on_actions/DHGE_v480_designer_on_actions.txt").read_text(encoding="utf-8")
        self.assertNotIn("DHGE_TANK_DIY_", doa)
        self.assertIn("1926型轻型坦克", doa)
        self.assertIn("1933型主力战斗机", doa)

        # 3. China subject-warlord cap, NAJ faction+forts, PRC underground guard, SE#112 gate, FRA/SCW/ENG/SOM/ITA/Partisan fixes
        ul = (mod / "common/scripted_effects/DHGE_unit_limit_effects.txt").read_text(encoding="utf-8")
        self.assertIn("Tier 2E-Primary", ul)
        self.assertIn("Tier 2E-Frontier", ul)
        naj = (mod / "common/on_actions/DHGE_naj_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("add_to_faction = NAJ", naj)
        self.assertIn("type = bunker", naj)
        v304 = (mod / "common/on_actions/DHGE_v304_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_PRC_GUERRILLA_UNDERGROUND", v304)
        seoa = (mod / "common/on_actions/DHGE_v380_superevents_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("has_global_flag = DHGE_n4a_wannan_done", seoa)
        eu = (mod / "common/on_actions/DHGE_v301_europe_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("BEL = { has_capitulated = yes }", eu)
        ef = (mod / "common/ideas/DHGE_v302_ef_med_ideas.txt").read_text(encoding="utf-8")
        self.assertIn("date > 1938.2.1", ef)
        self.assertIn("date > 1938.11.1", ef)
        mp = (mod / "common/decisions/DHGE_v410_majors_puppets.txt").read_text(encoding="utf-8")
        self.assertIn("NOT = { has_war_with = D01 }", mp)
        self.assertIn("modifier = { factor = 0 has_war_with = ENG }", mp)
        ai2 = (mod / "common/ai_strategy/DHGE_v480_ai2_theaters.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_v480_ENG_Hold_Off_Italy_Invasion_Early", ai2)
        ita_f = (mod / "common/national_focus/DHGE_ita_focus.txt").read_text(encoding="utf-8")
        m_alb = _re.search(r"id = DHGE_ITA_annex_albania_1939.*?completion_reward", ita_f, _re.S)
        self.assertIsNotNone(m_alb)
        self.assertIn("factor = 150", m_alb.group(0))

        # 4. Art-Batch E (80 DDS posters #41-#120 + 20 PNG banners + 20 category pictures + provenance)
        se_dds = sorted((mod / "gfx/interface/DHGE_superevents").glob("DHGE_se_*.dds"))
        self.assertEqual(len(se_dds), 80)
        for p in se_dds:
            self.assertEqual(p.stat().st_size, 92928)
        self.assertGreaterEqual(len(list((mod / "gfx/interface/DHGE_superevents").glob("*.png"))), 18)
        self.assertEqual(len(list((mod / "gfx/interface/decision_headers").glob("DHGE_hdr_e_*.png"))), 20)
        self.assertTrue((mod / "interface/DHGE_batch_e_banners.gfx").is_file())
        cred = (repo / "docs/HISTORICAL_PHOTO_CREDITS.txt").read_text(encoding="utf-8")
        self.assertIn("## Current Release Status (`v4.9.1`)", cred)
        self.assertIn("DHGE_se_120_first_satellite.dds", cred)

        # 5. Art-Batch F (183 achievement DDS + 35 focus PNGs + 20 SP DDS + 15 MIO DDS + 4 .gfx + 70 wired keys)
        ach_dds = list((mod / "gfx/achievements").glob("*.dds"))
        self.assertEqual(len(ach_dds), 183)
        self.assertEqual(len(list((mod / "gfx/interface/goals/DHGE_batch_f").glob("*.png"))), 35)
        self.assertEqual(len(list((mod / "gfx/interface/special_project/project_icons/DHGE_batch_f").glob("*.dds"))), 44)
        self.assertEqual(len(list((mod / "gfx/interface/ideas/DHGE_batch_f").glob("*.dds"))), 172)
        for gf in (
            "DHGE_batch_f_goals.gfx",
            "DHGE_batch_f_goals_shine.gfx",
            "DHGE_batch_f_special_projects.gfx",
            "DHGE_batch_f_mios.gfx",
        ):
            self.assertTrue((mod / "interface" / gf).is_file(), gf)
        tsv = repo / "work/art_v4_batch_f/wiring_batch_f.tsv"
        if tsv.is_file():
            with tsv.open("r", encoding="utf-8") as fh:
                for row in _csv.DictReader(fh, delimiter="\t"):
                    self.assertIn(f"icon = {row['new_icon']}", (repo / row["mod_file"]).read_text(encoding="utf-8"))


    def test_v490_coldwar2_tech_and_art_f2_f3(self) -> None:
        """v4.9.0: Art-Batch F2+F3 (44/44 SP & 172/172 MIO), Cold War 2.0 + UNSC P5, 20 crises, 36 NATO/WP joint focuses, 1946-1968 tech/eq/subdoctrines/names."""
        import re as _re
        import json as _json

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        # 1. Art-Batch F2 + F3 bespoke coverage (44/44 SP & 172/172 MIO + 3 new .gfx)
        self.assertEqual(len(list((mod / "gfx/interface/special_project/project_icons/DHGE_batch_f").glob("*.dds"))), 44)
        self.assertEqual(len(list((mod / "gfx/interface/ideas/DHGE_batch_f").glob("*.dds"))), 172)
        for gf in ("DHGE_batch_f2_special_projects.gfx", "DHGE_batch_f2_mios.gfx", "DHGE_batch_f3_mios.gfx", "DHGE_v490_tech_eq.gfx"):
            self.assertTrue((mod / "interface" / gf).is_file(), gf)

        # 2. Cold War Act II 2.0 Engine, UNSC P5 Chamber, 20 Crisis Events & 36 NATO/WP Joint Focuses
        cw2_eff = (mod / "common/scripted_effects/DHGE_v490_coldwar2_effects.txt").read_text(encoding="utf-8")
        for sym in (
            "DHGE_v490_px_apply_3pole_shift_effect",
            "DHGE_v490_px_apply_map_settlement_effect",
            "DHGE_vol_cap_@PREV",
            "DHGE_v490_unsc_propose_effect",
            "DHGE_v490_unsc_veto_effect",
            "DHGE_v490_unsc_boycott_effect",
            "DHGE_v490_cwc_monthly_dispatch_effect",
        ):
            self.assertIn(sym, cw2_eff, sym)
        cw2_code = "\n".join(ln.split("#", 1)[0] for ln in cw2_eff.splitlines())
        self.assertNotIn("meta_effect", cw2_code)
        self.assertNotIn("meta_trigger", cw2_code)

        cw_ev = (mod / "events/DHGE_v490_coldwar_crises_events.txt").read_text(encoding="utf-8")
        self.assertEqual(len(_re.findall(r"(?m)^\tid\s*=\s*DHGE_v490_cwc\.\d+", cw_ev)), 20)
        cw_ev_code = "\n".join(ln.split("#", 1)[0] for ln in cw_ev.splitlines())
        self.assertNotIn("mean_time_to_happen", cw_ev_code)

        cw_jf = (mod / "common/national_focus/DHGE_v490_coldwar_joint_trees.txt").read_text(encoding="utf-8")
        self.assertEqual(len(_re.findall(r"(?m)^(?:shared_focus|joint_focus)\s*=\s*\{", cw_jf)), 36)
        for ytag, root in (
            ("usa", "DHGE_JF_nato_root"), ("eng", "DHGE_JF_nato_root"), ("fra", "DHGE_JF_nato_root"),
            ("wgr", "DHGE_JF_nato_root"), ("ita", "DHGE_JF_nato_root"),
            ("sov", "DHGE_JF_wp_root"), ("pol", "DHGE_JF_wp_root"), ("egr", "DHGE_JF_wp_root"),
        ):
            ytxt = (mod / f"common/national_focus/DHGE_act2_yalta_{ytag}_focus.txt").read_text(encoding="utf-8")
            self.assertIn(f"shared_focus = {root}", ytxt, ytag)

        # 3. 1946-1968 Tech/Equipment Closure (14 eq, 12 capstones -> 792 techs, 3 subdoctrines, 4 SP spirits, railway/CW names)
        eq490 = (mod / "common/units/equipment/zzz_DHGE_v490_postwar_eq.txt").read_text(encoding="utf-8")
        senum = (mod / "common/script_enums.txt").read_text(encoding="utf-8")
        for eq_id in (
            "Artillery_equipment_1948", "Artillery_equipment_1958",
            "Anti_Aircraft_Gun_equipment_1945", "Anti_Aircraft_Gun_equipment_1952",
            "Rocket_Artillery_equipment_1948", "Motorized_Rocket_equipment_1958",
            "dhge_spg_equipment_1958", "dhge_ffg_equipment_1961", "dhge_lph_equipment_1961",
            "dhge_mbt_equipment_1967", "dhge_small_arms_equipment_1967",
            "dhge_attack_heli_equipment_1967", "dhge_fighter_equipment_1967", "dhge_ssn_equipment_1968",
        ):
            self.assertIn(f"{eq_id} = {{", eq490, eq_id)
            self.assertIn(eq_id, senum, eq_id)

        cat = _json.loads((repo / "baseline/dh_catalog.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(cat["summary"]["technologies_total"], 792)
        self.assertEqual(cat["summary"]["equipment_archetypes"], 56)

        for sub_rel, sub_id in (
            ("common/doctrines/subdoctrines/air/DHGE_v490_air_subdoctrines.txt", "dhge_subdoc_night_air_defense"),
            ("common/doctrines/subdoctrines/sea/DHGE_v490_sea_subdoctrines.txt", "dhge_subdoc_wolfpack_raiding"),
            ("common/doctrines/subdoctrines/land/DHGE_v490_land_subdoctrines.txt", "dhge_subdoc_combined_arms_siege"),
        ):
            self.assertIn(sub_id, (mod / sub_rel).read_text(encoding="utf-8"), sub_id)

        self.assertTrue((mod / "common/units/names_railway_guns/DHGE_railway_gun_names.txt").is_file())
        self.assertTrue((mod / "common/units/names_ships/DHGE_v490_cw_major_ship_names.txt").is_file())
        self.assertTrue((mod / "common/units/names/DHGE_v490_cw_air_names.txt").is_file())

        # 4. BOM EN/CN localisation parity for both v4.9.0 loc files
        for stem in ("DHGE_v490_coldwar2", "DHGE_v490_tech_eq"):
            en_b = (mod / f"localisation/english/{stem}_l_english.yml").read_bytes()
            cn_b = (mod / f"localisation/simp_chinese/{stem}_l_simp_chinese.yml").read_bytes()
            self.assertTrue(en_b.startswith(b"\xef\xbb\xbf") and cn_b.startswith(b"\xef\xbb\xbf"), stem)
            en_k = set(_re.findall(r"^\s*([A-Za-z0-9_.-]+):\d*\s*\"", en_b.decode("utf-8-sig"), _re.M))
            cn_k = set(_re.findall(r"^\s*([A-Za-z0-9_.-]+):\d*\s*\"", cn_b.decode("utf-8-sig"), _re.M))
            self.assertEqual(en_k, cn_k, stem)

        # 5. Steam Workshop BBCode size (< 5.5 KB) & zero backticks
        for bb in ("docs/workshop/STEAM_WORKSHOP_CN.bbcode", "docs/workshop/STEAM_WORKSHOP_EN.bbcode"):
            raw = (repo / bb).read_bytes()
            self.assertLess(len(raw), 5500, bb)
            self.assertNotIn(b"`", raw, bb)

    def test_v491_pre_soak_hotfix_td05_and_wave3b0(self) -> None:
        import json as _json
        import re as _re

        import check_mod as _cm
        import parse_live_telemetry as _plt

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        # 1. All 16 Cold War fixed tank/plane tiers carry NSB/BBA can_be_produced gating
        eq280 = (mod / "common/units/equipment/zzz_DHGE_v280_late_coldwar_eq.txt").read_text(encoding="utf-8")
        eq490 = (mod / "common/units/equipment/zzz_DHGE_v490_postwar_eq.txt").read_text(encoding="utf-8")
        self.assertEqual(eq280.count("can_be_produced = {"), 13)
        self.assertEqual(eq490.count("can_be_produced = {"), 3)
        self.assertIn("ship_airplane_launcher", eq490)
        self.assertIn("ship_sub_snorkel", eq490)
        self.assertIn("dhge_ship_sub_anechoic_snorkel", eq490)

        # 2. HTD presets 85..96 unlocked
        htd_gui = (mod / "common/scripted_guis/DHGE_htd_presets_gui.txt").read_text(encoding="utf-8")
        for vid in range(85, 97):
            self.assertIn(f"check_variable = {{ v = {vid} }}", htd_gui)

        # 3. Cold War 2.0 telemetry + cwc.20 VNS fix + UNSC AI pulse + polarity gating
        cwc_ev = (mod / "events/DHGE_v490_coldwar_crises_events.txt").read_text(encoding="utf-8")
        self.assertEqual(cwc_ev.count('log = "DHGE_CW2_CRISIS'), 40)
        self.assertIn("VNS = { exists = yes }", cwc_ev)
        cw2_eff = (mod / "common/scripted_effects/DHGE_v490_coldwar2_effects.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_v490_unsc_ai_cd", cw2_eff)
        self.assertIn("global.DHGE_unsc_ticks_left", cw2_eff)
        self.assertIn("global.DHGE_cw_track_id = 1", cw2_eff)
        self.assertIn("DHGE_UNSC_RES action=propose", cw2_eff)
        self.assertIn("DHGE_PX_SETTLE victor=", cw2_eff)

        # 4. UI fixes + TD-05 49 icons + Redux SE Gallery 120
        cw_gui = (mod / "interface/DHGE_act2_coldwar_gui.gui").read_text(encoding="utf-8")
        self.assertIn("DHGE_cw_roster_scroll_box", cw_gui)
        self.assertIn('verticalScrollbar = "right_vertical_slider"', cw_gui)
        cw_sgui = (mod / "common/scripted_guis/DHGE_act2_coldwar_gui.txt").read_text(encoding="utf-8")
        self.assertIn("frame = global.DHGE_defcon_level", cw_sgui)
        self.assertIn("DHGE_act2_cw_crisis_bar_fill_visible", cw_sgui)
        boards_gui = (mod / "interface/DHGE_v20_boards.gui").read_text(encoding="utf-8")
        self.assertNotIn('shortcut = "ESCAPE"', boards_gui)
        self.assertEqual(len(list((mod / "gfx/interface/ideologies").glob("*.dds"))), 49)
        self.assertIn("DHGE_SE_120_GALLERY", (mod / "common/scripted_localisation/DHGE_redux_ui_loc.txt").read_text(encoding="utf-8"))

        # 5. Gate 2 perf quick-wins & zero invalid ai_check_interval tokens
        self.assertIn("has_variable = show_war_room_window", (mod / "common/on_actions/DH_on_daily.txt").read_text(encoding="utf-8"))
        self.assertIn("DHGE_last_infl_val", (mod / "common/on_actions/DH_on_weekly.txt").read_text(encoding="utf-8"))
        self.assertIn("DHGE_v491_perf_cap_SOV_postwar_peace", (mod / "common/ai_strategy/DHGE_v280_perf_div_caps.txt").read_text(encoding="utf-8"))
        self.assertNotIn("ai_check_interval", (mod / "common/decisions/DHGE_v410_majors_puppets.txt").read_text(encoding="utf-8"))

        # 6. Gate 4 strict AST anti-hollowness guard + focus_density_freeze.json + Telemetry 2.0 profiles
        self.assertTrue((repo / "baseline/focus_density_freeze.json").is_file())
        self.assertEqual(_cm.check_focus_density_budget_guard(mod), [])
        ms_data = _json.loads((repo / "tools/historical_milestones.json").read_text(encoding="utf-8"))
        self.assertIn("act2_coldwar_1945_1968", ms_data.get("profiles", {}))
        self.assertIn("DHGE_CW2_CRISIS", _plt._V302_TELEMETRY_PREFIXES)

        # 7. Wave 3b-0 empty husks deleted + 46 patches
        self.assertFalse((repo / "tools/base_patches/allies_west.py").exists())
        self.assertFalse((repo / "tools/base_patches/v401_fixes.py").exists())
        stats = collect_live_mod_stats(mod)
        self.assertGreater(stats["idea_icons"], 1500)
        self.assertLess(stats["events"], 11500)


if __name__ == "__main__":
    unittest.main(verbosity=2)
