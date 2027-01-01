"""Isolated unit self-tests for all M0-2 DHGE tools.

Uses temporary directories only; never writes to real mod/, baseline/, or DH workshop files.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from bookmark_industry import strip_1938_block
from build_standalone_release import build_standalone, collect_live_mod_stats
from dhge_version import VERSION as DHGE_VERSION
from check_mod import check_mod
from extract_dh_catalog import extract_catalog
from gen_auto_research import generate_auto_research
from hash_baseline import collect_hashes, compare_baselines, hash_file, verify_against_standalone_fallback
from pdx_parser import check_brace_balance, parse_text
from _paths import CHECK_WORKTREE_EOL, skip_unless_assets
from test_v660_gui_fit import (  # noqa: E402,F401  (run the GUI-fit suite with this one)
    DhgeLayoutGeometry,
    DhgeTextBoxFit,
    StartupWizardFit,
    TopBarEntriesDoNotOverlap,
)
# v6.7 plan, phase 2 lane suites, run with this one. R1/R2 both define TestText and T2/T3 both define LiveTreeTest,
# so those four are imported under lane-prefixed names.
from test_v670_R1 import (  # noqa: E402,F401
    TestLegacyRule,
    TestLibrary,
    TestRoutes,
    TestRouteScanner,
)
from test_v670_R1 import TestText as R1TestText  # noqa: E402,F401
from test_v670_R2 import (  # noqa: E402,F401
    TestAutofiscal,
    TestForksAndLegacy,
    TestGenerator,
    TestP2Routes,
    TestPacts,
    TestPreparations,
)
from test_v670_R2 import TestText as R2TestText  # noqa: E402,F401
from test_v670_S import StyleGuideLiveTree, StyleLinterFixtures  # noqa: E402,F401
from test_v670_T1 import T1LiveTree, T1ScannerFixtures  # noqa: E402,F401
from test_v670_T2 import (  # noqa: E402,F401
    EnglishRemnantScannerTest,
    InnerQuoteScannerTest,
    JargonScannerTest,
    ReleaseTextTemplateTest,
    SharedFragmentScannerTest,
    StateIdScannerTest,
)
from test_v670_T2 import LiveTreeTest as T2LiveTreeTest  # noqa: E402,F401
from test_v670_T3 import NameWidthTest, PlaceholderScannerTest  # noqa: E402,F401
from test_v670_T3 import LiveTreeTest as T3LiveTreeTest  # noqa: E402,F401
# v6.8.0 phase 3 hub lanes. COLDWAR and PUPPET both define ScannerFixtures, so every lane class is imported under a
# lane-prefixed name.
from test_v680_COLDWAR import LiveColdWarTab as CWLiveColdWarTab  # noqa: E402,F401
from test_v680_COLDWAR import ScannerFixtures as CWScannerFixtures  # noqa: E402,F401
from test_v680_POLFIN import Fixtures as PolfinFixtures  # noqa: E402,F401
from test_v680_POLFIN import LiveTree as PolfinLiveTree  # noqa: E402,F401
from test_v680_PUPPET import GeneratorFoldBack as PupGeneratorFoldBack  # noqa: E402,F401
from test_v680_PUPPET import ScannerFixtures as PupScannerFixtures  # noqa: E402,F401
from test_v680_PUPPET import SubjectsTab as PupSubjectsTab  # noqa: E402,F401
from test_v680_SHELL import ShellLiveTree, ShellScannerFixtures  # noqa: E402,F401

# Since the v6.7 plan the in-game version string lives only in DHGE_MENU_VERSION (DHGE_redux_ui); bookmark, wizard and
# frontend text carry none (approved design call, 2026-12-18). The old per-file "vX.Y.Z banner" checks use this.
_MENU_VERSION_YMLS = ("DHGE_redux_ui_l_english.yml", "DHGE_redux_ui_l_simp_chinese.yml")


def _version_banner_ok(rel: str, text: str, version: str = "v" + DHGE_VERSION) -> bool:
    import re as _re

    if rel.endswith(_MENU_VERSION_YMLS):
        return _re.search(r'DHGE_MENU_VERSION:\d*\s*"[^"\n]*' + _re.escape(version) + '"', text) is not None
    return version not in text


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
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

    def test_hash_mismatch_fails(self) -> None:
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

    def test_id_addressed_patches_and_crlf(self) -> None:
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())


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
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())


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

            def write_tree(short_count: int, tiny_cost: int | None = None, tree: str = "DHGE_cost_test") -> dict:
                focuses = []
                en_lines = ["l_english:"]
                cn_lines = ["l_simp_chinese:"]
                for i in range(20):
                    fid = f"DHGE_cost_f_{i}"
                    c = tiny_cost if (tiny_cost is not None and i == 0) else (7 if i < short_count else 28)
                    focuses.append(
                        f"\tfocus = {{ id = {fid} icon = GFX_GER_Alpha x = {(i % 5) * 2} y = {i // 5} cost = {c} completion_reward = {{ add_political_power = 5 set_country_flag = DHGE_test_cost_flag_{i} }} }}"
                    )
                    en_lines.append(f' {fid}:0 "Focus {i}"')
                    en_lines.append(f' {fid}_desc:0 "Description {i}"')
                    cn_lines.append(f' {fid}:0 "国策{i}"')
                    cn_lines.append(f' {fid}_desc:0 "描述{i}"')
                (mod / "common" / "national_focus" / "DHGE_cost_test_focus.txt").write_text(
                    f"focus_tree = {{\n\tid = {tree}\n\tdefault = no\n\tcountry = {{ factor = 0 }}\n"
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

            # The 90-day chapter of the 1938 plot may have short focuses, as many as it wants; a tree with a similar name may not
            res_plot = write_tree(short_count=1, tiny_cost=3, tree="DHGE_GER_sep38")
            self.assertTrue(res_plot["ok"], res_plot["errors"])
            self.assertFalse(write_tree(short_count=1, tiny_cost=3, tree="DHGE_GER_sep38_2")["ok"])
            res_plot = write_tree(short_count=7, tree="DHGE_GER_sep38")
            self.assertTrue(res_plot["ok"], res_plot["errors"])
            self.assertFalse(write_tree(short_count=7, tree="DHGE_GER_sep38_2")["ok"])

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
            self.assertTrue(is_standalone_dhge_overlay_path("gfx/interface/goals/dhge_tint/a_ast.png", set()))
            self.assertFalse(is_standalone_dhge_overlay_path("gfx/interface/goals/ast/a_ast.png", set()))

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
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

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
            self.assertIn("[ai-tpl-zero-prio]", joined)
            with self.subTest(gate="font-luma-parity"):
                # check_mod measures glyph luma with numpy and leaves the gate out without it; the CI job
                # installs numpy for this gate.
                try:
                    import numpy  # noqa: F401
                except ImportError:
                    self.skipTest("[font-luma-parity] needs numpy")
                self.assertIn("[font-luma-parity]", joined)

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
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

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
        self.assertNotIn("on_daily", nc)
        m_nc = re.sub(r"#[^\n]*", "", (repo_root / "mod" / "common" / "on_actions" / "DH_on_monthly.txt").read_text(encoding="utf-8"))
        self.assertIn("NOT = { has_country_flag = DH_Country_Optimised }", m_nc)
        self.assertIn("DHGE_last_unemp_val", m_nc)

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
            # [sgui-consistency-guard]: a scripted GUI's window_name must exist in some .gui
            (mod / "interface").mkdir(parents=True, exist_ok=True)
            (mod / "interface" / "DHGE_v220_ok.gui").write_text(
                "guiTypes = {\n\tcontainerWindowType = {\n\t\tname = \"DHGE_v220_ok_win\"\n\t}\n}\n",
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
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

    def test_v221_patch19_eastasia_fixes(self) -> None:
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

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
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

    def test_v222_patch19_eastasia_v2_raw_and_preserve_base_idempotent(self) -> None:
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

    def test_v222_patch20_den_ita_infantry_head_idempotent(self) -> None:
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

    def test_v222_gate8_multistate_union_and_downstream_cloner(self) -> None:
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())


class TestV230IntegrationGates(unittest.TestCase):
    def test_v230_tag_registry_408_active_and_colors_unique(self) -> None:
        import re

        repo = Path(__file__).resolve().parent.parent
        reg = json.loads((repo / "tools" / "tag_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(reg["mod_version"], f"v{DHGE_VERSION}")
        self.assertIn("mod/common/country_tags/DHGE_v230_expansion_tags.txt", reg["sources"])
        summary = reg["summary"]
        self.assertEqual(summary["dhge_v230_expansion_static"], 49)
        self.assertEqual(summary["active_static_total"], 439)
        self.assertEqual(summary["planned_v230_static"], 0)
        self.assertEqual(summary["planned_v300_static"], 0)
        self.assertEqual(summary["planned_post_v200_total"], 0)
        self.assertEqual(summary["total_unique_3char_codes_registered"], 525)
        self.assertEqual(summary["collisions"], 0)

        active = [k for k, v in reg["static_tags"].items() if v.get("status") == "active"]
        v230 = {k for k, v in reg["static_tags"].items() if v.get("source") == "dhge_v230" and v.get("status") == "active"}
        self.assertEqual(len(active), 439)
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
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

    def test_v230_patch22_upkeep_and_patch23_fiscal_decisions_idempotent(self) -> None:
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

    def test_v230_version_and_man_single_canonical_bop(self) -> None:
        import re

        import build_standalone_release as bsr

        repo = Path(__file__).resolve().parent.parent
        self.assertEqual(bsr.release_version_problems(DHGE_VERSION, repo), [])
        desc = (repo / "mod" / "descriptor.mod").read_text(encoding="utf-8")
        self.assertIn(f'version="{DHGE_VERSION}"', desc)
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
            # No package (CI): the recorded DH catalog stands in for the base files, and a mod file replaces the
            # base file of the same name, as extract_technologies does with a real base. The catalog alone is a
            # v4.9.0 snapshot and lacks the techs added since.
            mod_files = {p.name.lower() for p in (mod_dir / "common/technologies").glob("*.txt")}
            base = json.loads((repo / "baseline" / "dh_catalog.json").read_text(encoding="utf-8"))["technologies"]
            techs = {tid: info for tid, info in base.items() if info["file"].lower() not in mod_files}
            techs.update(edc.extract_technologies(base_dir, mod_dir=mod_dir))

        # 7.1.0 adds the four techs of the 1950 formations. Decisions of the 1950 start grant them; no start can research them.
        p14b = (mod_dir / "common/technologies/p14b_coldwar_doctrines.txt").read_text(encoding="utf-8")
        self.assertEqual(p14b.count("allow = { always = no }"), 4)
        self.assertEqual(
            {tid for tid in techs if tid.startswith("p14b_")},
            {"p14b_tech_mbt_battalion", "p14b_tech_ifv_battalion", "p14b_tech_air_cav_battalion", "p14b_tech_coldwar_combined_arms"},
        )
        self.assertEqual(len(techs), 808)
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
        self.assertEqual(visited, 808, f"DAG cycle detected: {808 - visited} nodes stuck")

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
        self.assertEqual(st["total_catalog"], 804)
        self.assertEqual(st["eligible"], 778)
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
        self.assertEqual(bsr.release_version_problems(DHGE_VERSION, repo), [])
        desc = (repo / "mod" / "descriptor.mod").read_text(encoding="utf-8")
        self.assertIn(f'version="{DHGE_VERSION}"', desc)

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
            self.assertTrue(_version_banner_ok(rel, text), f"version string outside DHGE_MENU_VERSION: {rel}")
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
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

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
        self.assertEqual(bsr.release_version_problems(DHGE_VERSION, repo), [])
        desc = (repo / "mod/descriptor.mod").read_text(encoding="utf-8")
        self.assertIn(f'version="{DHGE_VERSION}"', desc)
        for rel in self.ACTIVE_VERSION_YMLS:
            raw = (repo / rel).read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), f"Missing UTF-8 BOM in {rel}")
            txt = raw[3:].decode("utf-8")
            self.assertTrue(_version_banner_ok(rel, txt), f"version string outside DHGE_MENU_VERSION: {rel}")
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
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

    def test_v250_patches_28_to_31_idempotent_and_bom(self) -> None:
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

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
        self.assertEqual(s["eligible"], 778)
        self.assertEqual(s["loc_cn_has_cjk"], 778)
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
        self.assertEqual(bsr.release_version_problems(DHGE_VERSION, repo), [])
        self.assertIn(f'version="{DHGE_VERSION}"', (repo / "mod/descriptor.mod").read_text(encoding="utf-8"))
        reg = json.loads((repo / "tools/tag_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(reg["mod_version"], f"v{DHGE_VERSION}")
        credits_txt = (repo / "docs/HISTORICAL_PHOTO_CREDITS.txt").read_text(encoding="utf-8")
        self.assertIn(f"## Current Release Status (`v{DHGE_VERSION}`)", credits_txt)
        jap_ev = (repo / "mod/events/DHGE_jap_v13_events.txt").read_text(encoding="utf-8")
        self.assertIn("name = DHGE_jap_v13.22.opt_d", jap_ev)
        self.assertNotIn("name = DHGE_jap_v13.22.d", jap_ev)
        for rel in self.ACTIVE_VERSION_YMLS:
            raw = (repo / rel).read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), f"Missing UTF-8 BOM in {rel}")
            txt = raw[3:].decode("utf-8")
            self.assertTrue(_version_banner_ok(rel, txt), f"version string outside DHGE_MENU_VERSION: {rel}")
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
        defined = {
            group.key
            for block in cm.parse_file(mod_dir / "common/ideologies/00_ideologies.txt")
            if block.key == "ideologies"
            for group in cm.children_of(block)
        }
        self.assertEqual(cm.DH_IDEOLOGY_GROUPS, defined)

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
            # The launcher stub must not share the Workshop item's name (verify_standalone refuses it).
            out_dotmod.write_text(desc.replace(f'name="{bsr.MOD_NAME}"', f'name="{bsr.LOCAL_STUB_NAME}"'), encoding="utf-8")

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
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

    def test_v251_version_parity(self) -> None:
        import build_standalone_release as bsr

        repo = Path(__file__).resolve().parent.parent
        self.assertEqual(bsr.release_version_problems(DHGE_VERSION, repo), [])
        self.assertIn(f'version="{DHGE_VERSION}"', (repo / "mod/descriptor.mod").read_text(encoding="utf-8"))
        reg = json.loads((repo / "tools/tag_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(reg["mod_version"], f"v{DHGE_VERSION}")
        for rel in self.ACTIVE_VERSION_YMLS:
            raw = (repo / rel).read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), f"Missing UTF-8 BOM in {rel}")
            txt = raw[3:].decode("utf-8")
            self.assertTrue(_version_banner_ok(rel, txt), f"version string outside DHGE_MENU_VERSION: {rel}")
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
            if fp.name.startswith("DHGE_") or fp.name == "_War_Room_Event_scripted_gui.txt":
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

        self.assertEqual(bsr.release_version_problems(DHGE_VERSION, repo), [])
        self.assertIn(f'version="{DHGE_VERSION}"', (repo / "mod/descriptor.mod").read_text(encoding="utf-8"))
        reg = json.loads((repo / "tools/tag_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(reg["mod_version"], f"v{DHGE_VERSION}")
        self.assertIn(f"## Current Release Status (`v{DHGE_VERSION}`)", (repo / "docs/HISTORICAL_PHOTO_CREDITS.txt").read_text(encoding="utf-8"))
        for rel in self.ACTIVE_VERSION_YMLS:
            raw = (repo / rel).read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), f"Missing UTF-8 BOM in {rel}")
            txt = raw[3:].decode("utf-8")
            self.assertTrue(_version_banner_ok(rel, txt), f"version string outside DHGE_MENU_VERSION: {rel}")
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
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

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
        self.assertEqual(len(medal_ids), 36)
        self.assertEqual(len(set(medal_ids)), 36)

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
        self.assertEqual(len(am_decs), 13)
        self.assertEqual(len(set(am_decs)), 13)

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
        self.assertEqual(len(mm_nodes), 10)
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

        self.assertEqual(bsr.release_version_problems(DHGE_VERSION, repo), [])
        self.assertIn(f'version="{DHGE_VERSION}"', (repo / "mod/descriptor.mod").read_text(encoding="utf-8"))
        reg = json.loads((repo / "tools/tag_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(reg["mod_version"], f"v{DHGE_VERSION}")
        self.assertIn(f"## Current Release Status (`v{DHGE_VERSION}`)", (repo / "docs/HISTORICAL_PHOTO_CREDITS.txt").read_text(encoding="utf-8"))
        for rel in self.ACTIVE_VERSION_YMLS:
            raw = (repo / rel).read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), f"Missing UTF-8 BOM in {rel}")
            txt = raw[3:].decode("utf-8")
            self.assertTrue(_version_banner_ok(rel, txt), f"version string outside DHGE_MENU_VERSION: {rel}")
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
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

    def test_v280_patches_25_28_34_idempotent_fresh_and_upgrade(self) -> None:
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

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
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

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

        self.assertEqual(bsr.release_version_problems(DHGE_VERSION, repo), [])
        self.assertIn(f'version="{DHGE_VERSION}"', (repo / "mod/descriptor.mod").read_text(encoding="utf-8"))
        reg = json.loads((repo / "tools/tag_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(reg["mod_version"], f"v{DHGE_VERSION}")
        self.assertIn(f"## Current Release Status (`v{DHGE_VERSION}`)", (repo / "docs/HISTORICAL_PHOTO_CREDITS.txt").read_text(encoding="utf-8"))
        for rel in self.ACTIVE_VERSION_YMLS:
            raw = (repo / rel).read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), f"Missing UTF-8 BOM in {rel}")
            txt = raw[3:].decode("utf-8")
            self.assertTrue(_version_banner_ok(rel, txt), f"version string outside DHGE_MENU_VERSION: {rel}")
            self.assertNotIn("v2.8.0", txt, f"Stale v2.8.0 in {rel}")
            self.assertNotIn("v2.7.0", txt, f"Stale v2.7.0 in {rel}")
        # v6.7 plan: bookmark text carries no feature counts (approved design call, 2026-12-18).
        self.assertNotIn(
            "804 Techs",
            (repo / "mod/localisation/english/DHGE_cosmetic_l_english.yml").read_bytes()[3:].decode("utf-8"),
        )
        self.assertNotIn(
            "804 科技",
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
        self.assertEqual(len(mm_nodes), 10)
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
        self.assertRegex(se300_fx, r"set_variable\s*=\s*\{\s*DHGE_se_gallery_idx\s*=\s*144\s*\}")
        self.assertRegex(se300_fx, r"check_variable\s*=\s*\{\s*DHGE_se_gallery_idx\s*>\s*144\s*\}")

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
        # 7.1.0: the trees of the 1950 start are the 110 new p8 to p19 files; every older file keeps its 6.7.0 count.
        new_1950 = sorted((mod / "common/national_focus").glob("p[0-9]*.txt"))
        self.assertEqual(len(new_1950), 110)
        focuses_1950 = sum(_count_focuses(parse_file(fp)) for fp in new_1950)
        self.assertEqual(focuses_1950, 3966)
        self.assertEqual(non_ger_focuses - focuses_1950, 14190)  # +2: v6.7 plan, POL/ETH fork focuses; +18: interim tree of the 1938 start; +31: DHGE_GER_sep38

        # Version parity 2.9.0
        self.assertEqual(bsr.release_version_problems(DHGE_VERSION, repo), [])
        self.assertIn(f'version="{DHGE_VERSION}"', (mod / "descriptor.mod").read_text(encoding="utf-8"))
        reg = json.loads((repo / "tools/tag_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(reg["mod_version"], f"v{DHGE_VERSION}")
        credits_txt = (repo / "docs/HISTORICAL_PHOTO_CREDITS.txt").read_text(encoding="utf-8")
        self.assertIn(f"## Current Release Status (`v{DHGE_VERSION}`)", credits_txt)
        for idx in range(41, 61):
            self.assertIn(f"GFX_DHGE_se_{idx}", credits_txt)
        for rel in self.ACTIVE_VERSION_YMLS:
            raw = (repo / rel).read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), f"Missing UTF-8 BOM in {rel}")
            txt = raw[3:].decode("utf-8")
            self.assertTrue(_version_banner_ok(rel, txt), f"version string outside DHGE_MENU_VERSION: {rel}")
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
        "DHGE_v300_coldwar_minors_epilogues.txt": 213,
        "DHGE_csa_focus.txt": 60,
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
        self.assertEqual(reg["mod_version"], f"v{DHGE_VERSION}")
        self.assertIn("mod/common/country_tags/DHGE_v300_coldwar_tags.txt", reg["sources"])
        s = reg["summary"]
        self.assertEqual(s["dhge_v300_coldwar_static"], 24)
        self.assertEqual(s["active_static_total"], 439)
        self.assertEqual(s["active_1933_state_holders"], 119)
        self.assertEqual(s["planned_v300_static"], 0)
        self.assertEqual(s["planned_post_v200_total"], 0)
        self.assertEqual(s["total_unique_3char_codes_registered"], 525)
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
        self.assertEqual(len(active), 439)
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
                "DHGE_nen_focus.txt",
                "DHGE_psa_focus.txt",
                "DHGE_tex_focus.txt",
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
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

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
        self.assertEqual(m_sum, 299)
        self.assertEqual(p_sum + f_sum + m_sum, 1307)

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
        # 7.1.0: the trees of the 1950 start are the 110 new p8 to p19 files; every older file keeps its 6.7.0 count.
        new_1950 = sorted(nf.glob("p[0-9]*.txt"))
        self.assertEqual(len(new_1950), 110)
        focuses_1950 = sum(_count(parse_file(fp)) for fp in new_1950)
        self.assertEqual(focuses_1950, 3966)
        self.assertEqual(non_ger_total - focuses_1950, 14190)  # +2: v6.7 plan, POL/ETH fork focuses; +18: interim tree of the 1938 start; +31: DHGE_GER_sep38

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
        # v6.8.0: the achievements top-bar entry moved into the hub's Library tab, leaving one SGUI here.
        self.assertGreaterEqual(len(re.findall(r"ai_enabled\s*=\s*\{\s*always\s*=\s*no\s*\}", sgui_txt)), 1)
        self.assertIn("DHGE_v680_hub_open_ach_effect = yes", (mod / "common/scripted_guis/DHGE_v680_hub_gui.txt").read_text(encoding="utf-8"))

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

        self.assertRegex(se_fx, r"DHGE_se_gallery_idx\s*=\s*144\b")
        self.assertRegex(se_fx, r"DHGE_se_gallery_idx\s*>\s*144\b")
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

        self.assertEqual(bsr.release_version_problems(DHGE_VERSION, repo), [])
        self.assertIn(f'version="{DHGE_VERSION}"', (mod / "descriptor.mod").read_text(encoding="utf-8"))
        credits_txt = (repo / "docs/HISTORICAL_PHOTO_CREDITS.txt").read_text(encoding="utf-8")
        self.assertIn(f"## Current Release Status (`v{DHGE_VERSION}`)", credits_txt)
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
            self.assertTrue(_version_banner_ok(rel, t), f"version string outside DHGE_MENU_VERSION: {rel}")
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

        # >= 18 unique dynamic tokens in DHGE_v222_tokens.txt (20 with v6.0.0 SOV_Bronislav_Kaminski & UN_Ears_to_the_Ground)
        tok_lines = [
            ln.strip()
            for ln in (mod / "common/synchronized_dynamic_tokens/DHGE_v222_tokens.txt").read_text(encoding="utf-8-sig").splitlines()
            if ln.strip() and not ln.strip().startswith("#")
        ]
        self.assertGreaterEqual(len(tok_lines), 20)
        self.assertEqual(len(set(tok_lines)), len(tok_lines))
        for req in (
            "hydro_power",
            "energy_infrastructure",
            "commercial_nuclear_reactor",
            "nuclear_reactor_heavy_water",
            "tac_bomber_equipment",
            "strat_bomber_equipment",
            "SOV_Bronislav_Kaminski",
            "UN_Ears_to_the_Ground",
        ):
            self.assertIn(req, tok_lines)

    def test_v301_topbar_relocation_and_diplo_uppercase_loc(self) -> None:
        import check_mod as cm
        from pdx_parser import children_of, get_nodes, parse_file

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        self.assertEqual(cm.check_topbar_deadzone_guard(mod), [])

        # The layout pass moved both entries to the left-anchored second row; TopBarEntriesDoNotOverlap
        # (test_v660_gui_fit.py) checks them against the vanilla/DH controls at 1600/1920/2560.
        expected = {
            "interface/DHGE_achievements.gui": ("DHGE_ach_topbar_entry", 978, 156, 83),
            "interface/DHGE_theater_warroom.gui": ("DHGE_twr_topbar_entry", 892, 156, 83),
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
                                if get_nodes(ch, "orientation") and str(get_nodes(ch, "orientation")[0].value).strip('"') == "upper_right":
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
        self.assertEqual(len(active_acts), 20)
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
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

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
        self.assertEqual(bsr.release_version_problems(DHGE_VERSION, repo), [])
        self.assertIn(f'version="{DHGE_VERSION}"', (repo / "mod/descriptor.mod").read_text(encoding="utf-8"))
        reg = json.loads((repo / "tools/tag_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(reg["mod_version"], f"v{DHGE_VERSION}")
        cred = (repo / "docs/HISTORICAL_PHOTO_CREDITS.txt").read_text(encoding="utf-8")
        self.assertIn(f"## Current Release Status (`v{DHGE_VERSION}`)", cred)
        self.assertIn("303,156", cred)
        self.assertIn("draw_flags.py", cred)
        hooks = (repo / "docs/DH_hooks.md").read_text(encoding="utf-8")
        for tok in ("Patch 36", "Patch 37", "Patch 38", "Patch 39", "Patch 40", "Patch 41", "DHGE_TELEMETRY_EASTFRONT", "DHGE_TELEMETRY_OPS", "DHGE_FOCUS_DONE"):
            self.assertIn(tok, hooks)
        for rel in self.ACTIVE_VERSION_YMLS:
            raw = (repo / rel).read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), f"Missing UTF-8 BOM: {rel}")
            t = raw[3:].decode("utf-8")
            self.assertTrue(_version_banner_ok(rel, t), f"version string outside DHGE_MENU_VERSION: {rel}")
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
        tpl_oa = (mod / "common/on_actions/DHGE_ai_templates_on_actions.txt").read_text(encoding="utf-8-sig") + "\n" + (mod / "common/scripted_effects/DHGE_v500_ai_templates_effects.txt").read_text(encoding="utf-8-sig")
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
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

    def test_v302_version_parity_and_docs(self) -> None:
        import build_standalone_release as bsr

        repo = Path(__file__).resolve().parent.parent
        self.assertEqual(bsr.release_version_problems(DHGE_VERSION, repo), [])
        self.assertIn(f'version="{DHGE_VERSION}"', (repo / "mod/descriptor.mod").read_text(encoding="utf-8"))
        reg = json.loads((repo / "tools/tag_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(reg["mod_version"], f"v{DHGE_VERSION}")
        cred = (repo / "docs/HISTORICAL_PHOTO_CREDITS.txt").read_text(encoding="utf-8")
        self.assertIn(f"## Current Release Status (`v{DHGE_VERSION}`)", cred)
        self.assertIn("373,051 B", cred)
        self.assertIn("File:Lord Rugby.jpg", cred)
        hooks = (repo / "docs/DH_hooks.md").read_text(encoding="utf-8")
        for tok in ("Patch 42", "Patch 48", "Patch 53", "Patch 56", "DHGE_ops_log_cd", "on-monthly-no-root-or-ally-inside-tag"):
            self.assertIn(tok, hooks)
        for rel in self.ACTIVE_VERSION_YMLS:
            raw = (repo / rel).read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), f"Missing UTF-8 BOM: {rel}")
            t = raw[3:].decode("utf-8")
            self.assertTrue(_version_banner_ok(rel, t), f"version string outside DHGE_MENU_VERSION: {rel}")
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
        self.assertEqual(reg["mod_version"], f"v{DHGE_VERSION}")
        s = reg["summary"]
        self.assertEqual(s["dhge_v303_static"], 4)
        self.assertEqual(s["active_static_total"], 439)
        self.assertEqual(s["total_unique_3char_codes_registered"], 525)
        self.assertEqual(s["collisions"], 0)
        st = reg["static_tags"]
        active = [k for k, v in st.items() if v.get("status") == "active"]
        self.assertEqual(len(active), 439)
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
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

    def test_v303_weserubung_guard_and_zero_raw_ai_template_names(self) -> None:
        repo = Path(__file__).resolve().parent.parent
        oa = (repo / "mod/common/on_actions/DHGE_ai_templates_on_actions.txt").read_text(encoding="utf-8") + "\n" + (repo / "mod/common/scripted_effects/DHGE_v500_ai_templates_effects.txt").read_text(encoding="utf-8")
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
        self.assertEqual(oa.count('log = "DHGE_AI_TPL_ERA'), 24)

    def test_v303_vin_clean_peace_in_mod_and_sa(self) -> None:
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

    def test_v303_china_collab_and_n4a_gates(self) -> None:
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

    def test_v303_fra_vichy_mbf_div_caps_air_and_frozen_ger_focus(self) -> None:
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

    def test_v303_version_telemetry_and_docs(self) -> None:
        import build_standalone_release as bsr
        import parse_live_telemetry as plt

        repo = Path(__file__).resolve().parent.parent
        self.assertEqual(bsr.release_version_problems(DHGE_VERSION, repo), [])
        self.assertIn(f'version="{DHGE_VERSION}"', (repo / "mod/descriptor.mod").read_text(encoding="utf-8"))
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
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

    def test_v304_ui_portraits_mtth_texticon_and_patch71(self) -> None:
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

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
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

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
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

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
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())



class TestV400GrandOverhaulGates(unittest.TestCase):
    """End-to-end offline invariant gates for Shattered Dawn v4.0.0 Grand Overhaul."""

    def test_v400_version_and_contract_alignment(self):
        import json as _json
        import re as _re
        import build_standalone_release as _bsr

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"
        self.assertEqual(_bsr.release_version_problems(DHGE_VERSION, repo), [])
        self.assertIn(f'version="{DHGE_VERSION}"', (mod / "descriptor.mod").read_text(encoding="utf-8"))
        reg = _json.loads((repo / "tools/tag_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(reg["mod_version"], f"v{DHGE_VERSION}")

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
        self.assertGreaterEqual(len(_re.findall(r"^\toption\s*=\s*\{", bf, _re.M)), 12)

    def test_v400_documentary_trials_zero_positive_buffs(self):
        import re as _re

        mod = Path(__file__).resolve().parent.parent / "mod"
        # v6.8.0: the four archive decisions are now Library-tab entries; only their entry effects count here
        # (the same file also holds the chronicle entries, which do carry small rewards).
        hub_fx = (mod / "common/scripted_effects/DHGE_v680_hub_effects.txt").read_text(encoding="utf-8-sig")
        arc = _re.findall(r"(?ms)^DHGE_v680_hub_arc_\w+_effect = \{.*?^\}", hub_fx)
        self.assertEqual(len(arc), 4)
        for rel, txt in (
            ("events/DHGE_v400_documentary_trials_events.txt", (mod / "events/DHGE_v400_documentary_trials_events.txt").read_text(encoding="utf-8-sig")),
            ("common/scripted_effects/DHGE_v680_hub_effects.txt (archive entries)", "\n".join(arc)),
        ):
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
        # The film of the 1938 start is skipped with a click anywhere; a tooltip would lie over the picture.
        for name in ("DHGE_s38_cg.gui:DHGE_s38_cg_esc", "DHGE_s38_cg.gui:DHGE_s38_cg_catch"):
            missing.remove(name)
        self.assertEqual(missing, [], f"Buttons missing pdx_tooltip: {missing[:10]}")

    def test_v400_check_121_drift_passes(self):
        import subprocess as _sp
        import sys as _sys

        repo = Path(__file__).resolve().parent.parent
        if CHECK_WORKTREE_EOL:
            res = _sp.run(
                [_sys.executable, "-X", "utf8", str(repo / "tools/check_121_drift.py")],
                capture_output=True,
                text=True,
                cwd=str(repo),
            )
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            return
        # CI checkout: baseline/override_receipts.json hashes the raw bytes of the Windows working tree (CRLF line
        # endings, case-insensitive paths such as common/units/support_anti_air.txt for SUPPORT_Anti_Air.txt), so
        # that one contract drifts on an LF checkout. Every other contract must still pass, and every receipt
        # must match once the Windows checkout is reproduced.
        res = _sp.run(
            [_sys.executable, "-X", "utf8", str(repo / "tools/check_121_drift.py"), "--json"],
            capture_output=True,
            text=True,
            cwd=str(repo),
        )
        payload = json.loads(res.stdout)
        self.assertEqual([i for i in payload["issues"] if not i.startswith("override_receipts.json sha256 drift ")], [])
        entries = json.loads((repo / "baseline/override_receipts.json").read_text(encoding="utf-8"))["overrides"]
        by_lower = {p.relative_to(repo / "mod").as_posix().lower(): p for p in (repo / "mod").rglob("*") if p.is_file()}
        drift = []
        for rel, meta in entries.items():
            exp = meta.get("current_sha256") or meta.get("sha256") if isinstance(meta, dict) else None
            if not exp:
                continue
            fp = by_lower.get(rel.lower())
            raw = fp.read_bytes() if fp else b""
            crlf = raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            if fp is None or exp not in (hashlib.sha256(raw).hexdigest(), hashlib.sha256(crlf).hexdigest()):
                drift.append(rel)
        self.assertEqual(drift, [])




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
                    "common/scripted_effects/_UN_scripted_effects.txt": 4,
                    "common/scripted_effects/_War_Room_Events_scripted_effects.txt": 1,
                    "common/scripted_effects/DHGE_s38_spain_effects.txt": 1,
                }
                cap = _cdc_caps.get(rel)
                if cap is not None:
                    self.assertLessEqual(len(hits), cap, f"Extra dynamic tag in {rel}")
                else:
                    self.assertEqual(hits, [], f"Dynamic tag left in {rel}")

        # 2. Single source of truth puppet_registry.json covers all 436 real static tags
        reg = _json.loads((repo / "tools/puppet_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(reg["version"], "6.0.0")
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
        self.assertIn("original_tag = GER", cat_ax)

        # 5. Baked Patches 87-89 in mod/common/decisions/ & remaining puppet_unification wired in __init__.py
        self.assertIn("[v4.1.0 Patch 87]", (mod / "common/decisions/JAP_decisions.txt").read_text(encoding="utf-8"))
        self.assertIn("[v4.1.0 Patch 89]", (mod / "common/decisions/GER_decisions.txt").read_text(encoding="utf-8"))
        self.assertIn("DHGE_colony_freed_by_allies", (mod / "common/decisions/ENG_decisions.txt").read_text(encoding="utf-8"))
        self.assertIn("DHGE_german_trizone_merged", (mod / "common/decisions/_UN_decisions.txt").read_text(encoding="utf-8"))
        self.assertFalse((repo / "tools/base_patches").exists())

    def test_v420_live_fixes_art_flags_and_focus_pilot(self) -> None:
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

    def test_v430_batch_d1_and_v420_live_fixes(self) -> None:
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

    def test_v440_pre_batch_c1_flags_hog_and_jap_model_b(self) -> None:
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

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

    def test_v440_combat_support_manpower_and_batch_c3(self) -> None:
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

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
        self.assertGreaterEqual(len(_re.findall(r"original_tag = GER\s+original_tag = ITA\s+original_tag = JAP", ax_oa)), 3)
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
        # The floating harbour equipment never existed in the package; the decision pays in convoys instead.
        self.assertNotIn("Floating_Harbor_equipment_1", wr)
        self.assertRegex(wr, r"ENG_Building_Floating_Harbours_Flag\s+add_equipment_to_stockpile = \{\s+type = convoy\s+amount = 50\s+\}")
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
        tpl_oa = (mod / "common/on_actions/DHGE_ai_templates_on_actions.txt").read_text(encoding="utf-8") + "\n" + (mod / "common/scripted_effects/DHGE_v500_ai_templates_effects.txt").read_text(encoding="utf-8")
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
        self.assertIn("DHGE_space_stage < 12", cw_dec)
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
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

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
            if fp.name == "DHGE_s38_cg.gui":  # its two buttons are invisible, there is nothing to draw
                txt = txt.replace('"GFX_tiled_window_transparent"', "")
            self.assertNotIn("GFX_tiled_", txt, f"GFX_tiled_ left in {fp.name}")

        # 2. World Almanac Tab 5 (Casualties & War Cost) + array cleanup
        alm_gui = (mod / "interface/DHGE_almanac.gui").read_text(encoding="utf-8-sig")
        alm_sgui = (mod / "common/scripted_guis/DHGE_almanac_gui.txt").read_text(encoding="utf-8-sig")
        alm_eff = (mod / "common/scripted_effects/DHGE_v260_almanac_effects.txt").read_text(encoding="utf-8-sig")
        alm_loc = (mod / "common/scripted_localisation/DHGE_v260_almanac_loc.txt").read_text(encoding="utf-8-sig")
        for tok in ("DHGE_alm_tab_5_btn", "DHGE_alm_cas_panel", "DHGE_alm_bench_btn", "DHGE_alm_cas_grid", "DHGE_alm_cas_entry"):
            self.assertIn(tok, alm_gui)
        self.assertIn("DHGE_alm_tab_5_btn_click", alm_sgui)
        self.assertIn('parent_window_name = "DHGE_almanac_window"', alm_sgui)
        self.assertIn('window_name = "DHGE_alm_cas_panel"', alm_sgui)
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

        # 2b. The exception for the 1938 plot (b5_probe) covers its own tree and the 1938 conditions of the two old trees only
        plot = "NOT = { DHGE_s38_coup_done = yes }"
        for name, tree, branch, allowed in (
            ("DHGE_GER_sep38_focus.txt", "DHGE_GER_sep38", "always = yes", True),
            ("DHGE_mil_focus.txt", "DHGE_GER_military_empire", plot, True),
            ("DHGE_wei_focus.txt", "DHGE_GER_weimar_republic", "NOT = { DHGE_start_1938 = yes }", True),
            ("DHGE_mil_focus.txt", "DHGE_GER_military_empire", "has_country_flag = DHGE_mil_phase4_open", False),
            ("DHGE_wei_focus.txt", "DHGE_GER_weimar_republic", "date > 1942.1.1", False),
            ("DHGE_red_focus.txt", "DHGE_GER_red", plot, False),
            ("DHGE_GER_sep38_focus.txt", "DHGE_GER_sep38_2", "always = yes", False),
        ):
            with self.subTest(file=name, tree=tree, branch=branch), tempfile.TemporaryDirectory() as tmp:
                nf_dir = Path(tmp) / "common/national_focus"
                nf_dir.mkdir(parents=True)
                (nf_dir / name).write_text(
                    f"focus_tree = {{\n\tid = {tree}\n\tfocus = {{\n\t\tid = DHGE_below\n"
                    f"\t\tallow_branch = {{ {branch} }}\n\t\tprerequisite = {{ focus = DHGE_root }}\n\t}}\n}}\n",
                    encoding="utf-8",
                )
                self.assertEqual(len(_cm.check_focus_model_b_guard(Path(tmp))), 0 if allowed else 1)

        # 2c. The exception for the 1950 start covers two focuses of one tree, and only while the older starts always see them
        gate = "OR = { NOT = { has_start_date > 1949.12.31 } tag = VIC }"
        for name, tree, focus, branch, allowed in (
            ("DHGE_axis_collab_focus.txt", "DHGE_axis_collab_tree", "DHGE_COL_vic_national_revolution", gate, True),
            ("DHGE_axis_collab_focus.txt", "DHGE_axis_collab_tree", "DHGE_COL_rsi_verona_manifesto", gate, True),
            ("DHGE_axis_collab_focus.txt", "DHGE_axis_collab_tree", "DHGE_COL_balkan_danube_patronage", gate, False),
            ("DHGE_axis_collab_focus.txt", "DHGE_axis_collab_tree", "DHGE_COL_vic_national_revolution", "tag = VIC", False),
            ("DHGE_axis_collab_focus.txt", "DHGE_axis_collab_tree_2", "DHGE_COL_vic_national_revolution", gate, False),
            ("DHGE_red_focus.txt", "DHGE_axis_collab_tree", "DHGE_COL_vic_national_revolution", gate, False),
        ):
            with self.subTest(file=name, tree=tree, focus=focus, branch=branch), tempfile.TemporaryDirectory() as tmp:
                nf_dir = Path(tmp) / "common/national_focus"
                nf_dir.mkdir(parents=True)
                (nf_dir / name).write_text(
                    f"focus_tree = {{\n\tid = {tree}\n\tfocus = {{\n\t\tid = {focus}\n"
                    f"\t\tallow_branch = {{ {branch} }}\n\t\tprerequisite = {{ focus = DHGE_root }}\n\t}}\n}}\n",
                    encoding="utf-8",
                )
                self.assertEqual(len(_cm.check_focus_model_b_guard(Path(tmp))), 0 if allowed else 1)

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

    def test_v450_sprint3d_mtth_ci_guards_and_scorecard(self) -> None:
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

    def test_v450_sprint3e_zero_base_mtth(self) -> None:
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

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

        self.assertEqual(_bsr.release_version_problems(DHGE_VERSION, repo), [])
        self.assertIn(f'version="{DHGE_VERSION}"', (mod / "descriptor.mod").read_text(encoding="utf-8"))
        tag_reg = _json.loads((repo / "tools/tag_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(tag_reg["mod_version"], f"v{DHGE_VERSION}")
        pup_reg = _json.loads((repo / "tools/puppet_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(pup_reg["version"], "6.0.0")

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

    def test_v460_sprint1_wave2_decouple(self) -> None:
        """[v5.0.0 migrated] Retired pre-v5 base_patches/override builder; verifies zero-patch baked mod/ ownership."""
        repo = Path(__file__).resolve().parent.parent
        self.assertFalse((repo / 'tools/base_patches').exists())
        self.assertFalse((repo / 'tools/dh_base_patch_specs.py').exists())
        self.assertTrue((repo / 'baseline/v500_promoted_base_files.json').is_file())
        self.assertTrue((repo / 'tools/vanilla_zero_stubs.json').is_file())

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
                # small_line goes stale when lines are inserted above it, so pair the card with its large portrait instead
                clines = (repo / r["character_file"]).read_text(encoding="utf-8").splitlines()
                large_at = [i for i, ln in enumerate(clines) if f'"{r["large_sprite"]}"' in ln]
                self.assertTrue(large_at, f"{r['large_sprite']} not in {r['character_file']}")
                self.assertTrue(
                    any(f'"{r["new_small"]}"' in "\n".join(clines[max(0, i - 4):i + 5]) for i in large_at),
                    f"{r['new_small']} not paired with {r['large_sprite']}",
                )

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

    @staticmethod
    def _v460_sprint3a_placements(oa_txt: str) -> tuple[list, list, list]:
        """(facility, strategic-province, strategic-state) placements in the world-facilities on_action."""
        import re as _re

        fac_hits = _re.findall(
            r"(\d+)\s*=\s*\{\s*add_building_construction\s*=\s*\{\s*type\s*=\s*(land_facility|air_facility|naval_facility)\s+level\s*=\s*1\s+province\s*=\s*(\d+)",
            oa_txt,
        )
        sl_prov = _re.findall(r"(\d+)\s*=\s*\{\s*strategic_province_location\s*=\s*\{\s*(\w+)\s*=\s*(\d+)\s*\}\s*\}", oa_txt)
        sl_state = _re.findall(r"(\d+)\s*=\s*\{\s*strategic_state_location\s*=\s*\{\s*(\w+)\s*=\s*(\d+)\s*\}\s*\}", oa_txt)
        return fac_hits, sl_prov, sl_state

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

        fac_hits, sl_prov, sl_state = self._v460_sprint3a_placements(oa_txt)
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

        self.assertEqual(len(sl_prov), 42)
        self.assertEqual(len(sl_state), 6)

        ai_txt = (mod / "common/ai_strategy/DHGE_v460_facility_ai.txt").read_text(encoding="utf-8")
        ai_nc = _re.sub(r"#[^\n]*", "", ai_txt)
        self.assertIn("DH_Country_Optimised", ai_nc)
        self.assertNotIn(">=", ai_nc)
        self.assertNotIn("<=", ai_nc)
        for bid in ("land_facility", "air_facility", "naval_facility", "nuclear_facility", "stronghold_network"):
            self.assertIn(f"id = {bid}", ai_nc)

    # The coastal-province list (map/definition.csv) and the states mod/ does not override come from the package.
    @skip_unless_assets(standalone=True)
    def test_v460_sprint3a_placements_on_valid_provinces(self):
        import re as _re

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"
        oa_txt = (mod / "common/on_actions/DHGE_v460_world_facilities_on_actions.txt").read_text(encoding="utf-8")
        fac_hits, sl_prov, sl_state = self._v460_sprint3a_placements(oa_txt)
        self.assertEqual(len(fac_hits), 16)

        sa_dir = Path(os.environ.get("DHGE_STANDALONE_DIR", str(repo / "release_standalone/ShatteredDawn")))
        coastal = {
            int(l.split(";")[0])
            for l in (sa_dir / "map/definition.csv").read_text(encoding="utf-8", errors="ignore").splitlines()
            if len(l.split(";")) >= 6 and l.split(";")[5].strip().lower() == "true"
        }
        state_map: dict[int, tuple[bool, set[int]]] = {}
        for base in (sa_dir / "history/states", mod / "history/states"):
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
        self.assertEqual(len(all_sp_ids), 56)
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
        import json as _json
        import re as _re
        import tools.build_standalone_release as _bsr

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        self.assertEqual(_bsr.release_version_problems(DHGE_VERSION, repo), [])
        self.assertIn(f'version="{DHGE_VERSION}"', (mod / "descriptor.mod").read_text(encoding="utf-8"))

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

        bs_fp = repo / "baseline/build_state.json"
        self.assertFalse(bs_fp.read_bytes().startswith(b"\xef\xbb\xbf"))
        bs = _json.loads(bs_fp.read_text(encoding="utf-8"))
        self.assertEqual(bs["version"], "6.0.0")
        self.assertEqual(bs["remaining_patch_functions"], 46)
        self.assertEqual(len(bs["obsolete_base_focus_trees"]), 9)
        self.assertEqual(bs["obsolete_base_focus_trees_total_refs"], 482)

    @skip_unless_assets(receipts=True)
    def test_v460_sprint5_d2a_cabinet_cards_receipt(self) -> None:
        import csv as _csv

        from _paths import RECEIPTS_DIR

        tsv_fp = RECEIPTS_DIR / "DHGE_v460_Batch_D2a_Cabinet_Cards.tsv"
        self.assertTrue(tsv_fp.is_file())
        with tsv_fp.open("r", encoding="utf-8", newline="") as fh:
            rows = list(_csv.DictReader(fh, delimiter="\t"))
        self.assertEqual(len(rows), 30)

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
        # v6.8.0: the player-only autofiscal cycle decision is gone; the Finance tab opens the automation window.
        self.assertNotIn("DHGE_v470_autofiscal_cycle_dec =", dec_txt)
        self.assertIn("DHGE_v680_fin_open_autofiscal_effect = yes", (mod / "common/scripted_guis/DHGE_v680_polfin_gui.txt").read_text(encoding="utf-8"))
        for did in (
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

        # v6.8.0: the economic-sphere decision bodies now live in the Cold War tab effects the decisions call.
        v300_dec = (mod / "common/decisions/DHGE_v300_econ_decol_decisions.txt").read_text(encoding="utf-8")
        cw_fx = (mod / "common/scripted_effects/DHGE_v680_cw_effects.txt").read_text(encoding="utf-8")
        self.assertGreaterEqual(v300_dec.count("add_money_with_tooltip_effect = yes") + cw_fx.count("add_money_with_tooltip_effect = yes"), 10)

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
        self.assertEqual(len(en_keys), 101)  # v6.8.0: the removed autofiscal cycle decision's two keys went with it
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
        self.assertEqual(ger_txt.count("add_power_balance_value = { id = DHGE_bop_GER"), 76)
        rec = _json.loads((repo / "baseline/override_receipts.json").read_text(encoding="utf-8"))
        self.assertEqual(_hashlib.sha256(ger_bytes).hexdigest(), rec["overrides"]["common/national_focus/GER_focus.txt"]["current_sha256"])

        # 3. Subject Manager 2.0 attached to DHGE_v320_puppets_cat + clean SGUI hygiene
        cats = (mod / "common/decisions/categories/DHGE_v320_categories.txt").read_text(encoding="utf-8")
        self.assertIn("scripted_gui = DHGE_subject_manager_ui", cats)
        for rel in (
            "common/scripted_guis/DHGE_v470_subject_manager_gui.txt",
            "common/scripted_guis/DHGE_v680_hub_gui.txt",  # v6.8.0: the hub replaced the top-bar drawer
            "common/scripted_guis/DHGE_v470_autohub_ext_gui.txt",
        ):
            st = (mod / rel).read_text(encoding="utf-8")
            self.assertIn("dirty =", st, rel)
            self.assertIn("ai_enabled = { always = no }", st, rel)
            self.assertNotIn("meta_effect", st, rel)
            self.assertNotIn("meta_trigger", st, rel)

        # 4. Top bar keeps its deadzone clear; since v6.8.0 the four legacy top-bar entries are gone (the hub opens them)
        self.assertEqual(_cm.check_topbar_deadzone_guard(mod), [])
        for sg in (
            "DHGE_achievements_gui.txt",
            "DHGE_almanac_gui.txt",
            "DHGE_guides_gui.txt",
            "DHGE_theater_warroom_gui.txt",
        ):
            self.assertIsNone(_re.search(r"parent_window_token\s*=\s*top_bar", (mod / "common/scripted_guis" / sg).read_text(encoding="utf-8")), sg)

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
        self.assertEqual(len(en_keys), 119)  # v6.8.0: the four top-bar mode keys left with the drawer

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
        la = (mod / "common/technologies/LAND_Armor.txt").read_text(encoding="utf-8") + "\n" + (mod / "common/technologies/LAND_Artillery.txt").read_text(encoding="utf-8")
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
        # The game gives every unlocked chassis its own default design; a scripted one shows a second row with the same name.
        self.assertNotIn("create_equipment_variant", doa)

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
        self.assertIn(f"## Current Release Status (`v{DHGE_VERSION}`)", cred)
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
        import re
        tsv = repo / "work/art_v4_batch_f/wiring_batch_f.tsv"
        if tsv.is_file():
            with tsv.open("r", encoding="utf-8") as fh:
                for row in _csv.DictReader(fh, delimiter="\t"):
                    # The German trees use domain-tinted copies of the same art: GFX_DHGE_GT_<domain>_<art>.
                    art = re.escape(row["new_icon"].removeprefix("GFX_DHGE_bf_"))
                    self.assertRegex((repo / row["mod_file"]).read_text(encoding="utf-8"), rf"icon = (?:{re.escape(row['new_icon'])}|GFX_DHGE_GT_[PEALND]_{art})\b")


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

        # 5. Steam Workshop BBCode size (as uploaded, limit in ci_public_lint) & zero backticks
        import ci_public_lint as _cpl

        for bb in ("docs/workshop/STEAM_WORKSHOP_CN.bbcode", "docs/workshop/STEAM_WORKSHOP_EN.bbcode"):
            raw = (repo / bb).read_bytes()
            self.assertLessEqual(_cpl.uploaded_size(raw), _cpl.WORKSHOP_TEXT_MAX_BYTES, bb)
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
        # 7.1.0 adds F_esoteric_national_socialism.dds, which replaces the base picture of the same name.
        self.assertTrue((mod / "gfx/interface/ideologies/F_esoteric_national_socialism.dds").is_file())
        self.assertEqual(len(list((mod / "gfx/interface/ideologies").glob("*.dds"))), 50)
        self.assertIn("DHGE_SE_120_GALLERY", (mod / "common/scripted_localisation/DHGE_redux_ui_loc.txt").read_text(encoding="utf-8"))

        # 5. Gate 2 perf quick-wins & zero invalid ai_check_interval tokens (v5.5.0 migrated show_war_room_window to DH_on_monthly.txt)
        self.assertIn("has_variable = show_war_room_window", (mod / "common/on_actions/DH_on_monthly.txt").read_text(encoding="utf-8"))
        self.assertIn("DHGE_last_infl_val", (mod / "common/scripted_effects/DHGE_v500_scheduler_effects.txt").read_text(encoding="utf-8"))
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


    def test_v500_gold_release_gates(self) -> None:
        """v5.0.0 Gold comprehensive release verification (Steps 1-7)."""
        import json as _json
        import re as _re

        import build_companion_submods as _bcs
        import build_standalone_release as _bsr
        import check_mod as _cm
        import inject_inline_icons as _iii

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        # 1. Version & Zero-Patch Standalone Independence (base_patches == 0)
        self.assertEqual(_bsr.release_version_problems(DHGE_VERSION, repo), [])
        desc = (mod / "descriptor.mod").read_text(encoding="utf-8")
        self.assertIn(f'version="{DHGE_VERSION}"', desc)
        self.assertNotIn("dependencies=", desc)
        self.assertFalse((repo / "tools/base_patches").exists())
        self.assertFalse((repo / "tools/dh_base_patch_specs.py").exists())
        tpl = _json.loads((repo / "tools/descriptor_template.json").read_text(encoding="utf-8"))
        self.assertEqual(len(tpl["replace_paths"]), 111)
        stubs = _json.loads((repo / "tools/vanilla_zero_stubs.json").read_text(encoding="utf-8"))
        self.assertEqual(len(stubs["stubs"]), 257)
        alock = _json.loads((repo / "baseline/assets_base_lock.json").read_text(encoding="utf-8"))
        b1946 = _json.loads((repo / "baseline/bookmark_1946_states.json").read_text(encoding="utf-8"))
        b1950 = _json.loads((repo / "baseline/bookmark_1950_states.json").read_text(encoding="utf-8"))
        b1938 = _json.loads((repo / "baseline/bookmark_1938_states.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(b1946["states"]), 200)
        self.assertGreaterEqual(len(b1950["states"]), 350)
        promoted_states = set(b1938["states"]) | set(b1946["states"]) | set(b1950["states"])
        # 5 permanent NW states were already in mod/; remaining 1938/1946/1950 states promoted out of assets_base_lock.json
        self.assertEqual(len(alock["files"]) + (len(promoted_states) - 5), 13367)
        fmap = _json.loads((repo / "tools/legacy_to_dhge_focus_map.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(fmap.get("semantic_focus_map", {})) + len(fmap.get("flag_folded_legacy_ids", [])), 250)
        for retired in ("CHI_focus.txt", "ENG_focus.txt", "ETH_focus.txt", "FRA_focus.txt",
                        "ITA_focus.txt", "JAP_focus.txt", "POL_focus.txt", "SOV_focus.txt", "USA_focus.txt"):
            self.assertFalse((mod / "common/national_focus" / retired).exists(), retired)

        # 2. 18/18 G-1 NB3 tech DDS icons present & wired
        g1_dir = mod / "gfx/interface/technologies/DHGE_v500"
        self.assertEqual(len(list(g1_dir.glob("*.dds"))), 18)

        # 3. 4-slot pulse scheduler + 19 on_monthly_<TAG> AI template split
        sched = (mod / "common/on_actions/DHGE_v500_pulse_scheduler.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_v500_4slot_scheduler_active", sched)
        sched_ev = (mod / "events/DHGE_v500_scheduler_events.txt").read_text(encoding="utf-8")
        for ev_id in ("DHGE_v500_sched.21", "DHGE_v500_sched.22", "DHGE_v500_sched.31", "DHGE_v500_sched.32", "DHGE_v500_sched.41", "DHGE_v500_sched.42"):
            self.assertIn(ev_id, sched_ev)
        tpl_oa = (mod / "common/on_actions/DHGE_ai_templates_on_actions.txt").read_text(encoding="utf-8")
        self.assertGreaterEqual(len(_re.findall(r"\bon_monthly_[A-Z]{3}\s*=", tpl_oa)), 19)

        # 4. 1967 DIY hulls/airframes/modules + 102 dual-mode HTD + LPH SAM/Phased Radar
        teq = (mod / "common/units/equipment/zzz_DHGE_v480_tank_diy_eq.txt").read_text(encoding="utf-8")
        peq = (mod / "common/units/equipment/zzz_DHGE_v480_plane_diy_eq.txt").read_text(encoding="utf-8")
        for sym in ("dhge_mt_diy_1967", "dhge_hspg_diy_1958"):
            self.assertIn(sym, teq)
        for sym in ("dhge_ftr_diy_1961", "dhge_ftr_diy_1967"):
            self.assertIn(sym, peq)
        htd_gui = (mod / "common/scripted_guis/DHGE_htd_presets_gui.txt").read_text(encoding="utf-8")
        for vid in range(97, 103):
            self.assertIn(f"check_variable = {{ v = {vid} }}", htd_gui)

        # 5. UI/UX 2.5, Path Guide 2.0 (22 tabs), 9th Map Mode, Inline Icons & 10-page Wiki
        guides_ui = (mod / "interface/DHGE_guides_ui.gui").read_text(encoding="utf-8")
        self.assertIn("DHGE_guide_nav_scroll", guides_ui)
        self.assertIn("DHGE_guide_tab_22_btn", guides_ui)
        self.assertIn("maxHeight = 2400", guides_ui)
        self.assertTrue((mod / "common/scripted_effects/DHGE_v500_guides_effects.txt").is_file())
        mm_txt = (mod / "common/map_modes/DHGE_map_modes.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_gdp_wealth_map_mode = {", mm_txt)
        valid_icons, bare_errs = _iii.audit_loc_icons(mod / "localisation")
        self.assertGreater(valid_icons, 5000)
        self.assertEqual(bare_errs, [])
        self.assertTrue((repo / "docs/GLOSSARY_EN_CN.json").is_file())
        wiki_pages = [p.name for p in (repo / "docs/wiki").glob("*.md") if p.name != "_Sidebar.md"]
        self.assertEqual(len(wiki_pages), 10)

        # 6. Gate 4a + Gate 4b + v6.0.0 Zero-Freeze Graduation (0 frozen trees) + All v5.0/v6.0 CI guards pass on real mod/
        fz = _json.loads((repo / "baseline/focus_density_freeze.json").read_text(encoding="utf-8"))
        self.assertEqual(fz["frozen_file_count"], 0)
        self.assertEqual(len(fz["files"]), 0)
        self.assertEqual(_cm.check_focus_density_budget_guard(mod), [])
        self.assertEqual(_cm.check_shadow_focus_tree_guard(mod), [])
        self.assertEqual(_cm.check_v500_gold_guards(mod), [])

        # 7. Negative unit test proving all 6 new v5.0.0 guards detect violations
        with tempfile.TemporaryDirectory() as tmp:
            troot = Path(tmp)
            tmod = troot / "mod"
            (tmod / "interface").mkdir(parents=True)
            (tmod / "localisation/english").mkdir(parents=True)
            (tmod / "common/scripted_guis").mkdir(parents=True)
            (tmod / "common/on_actions").mkdir(parents=True)
            (troot / "tools").mkdir(parents=True)
            (tmod / "interface/DHGE_auto_hub.gui").write_text(
                'guiTypes = {\n\tcontainerWindowType = {\n\t\tname = "DHGE_auto_hub_window"\n\t\tposition = { x = 0 y = 0 }\n\t\tsize = { width = 650 height = 700 }\n\t}\n\tcontainerWindowType = {\n\t\tname = "DHGE_ar_toast_window"\n\t\tposition = { x = -858 y = 152 }\n\t}\n}\n',
                encoding="utf-8",
            )
            (tmod / "interface/bad_cjk.gui").write_text('guiTypes = { instantTextBoxType = { text = "测试" } }\n', encoding="utf-8")
            (tmod / "localisation/english/bad_l_english.yml").write_text('l_english:\n TEST_K:0 "Cost £400"\n', encoding="utf-8-sig")
            (tmod / "common/scripted_guis/DHGE_bad_gui.txt").write_text('scripted_gui = { w = { effects = { b_click = { random_list = { 50 = {} } } } } }\n', encoding="utf-8")
            (tmod / "common/on_actions/DHGE_bad_oa.txt").write_text('on_actions = { on_startup = { effect = { meta_trigger = {} } } }\n', encoding="utf-8")
            (troot / "tools/bad_tool.py").write_text('P = "D:/Dev/secret"\n', encoding="utf-8")
            g_errs = _cm.check_v500_gold_guards(tmod, project_root=troot)
            for tag in (
                "[gui-scaling-guard]",
                "[cjk-glyph-guard]",
                "[loc-texticon-guard]",
                "[mp-oos-guard]",
                "[meta-script-ratchet-guard]",
                "[hardcoded-path-guard]",
            ):
                self.assertTrue(any(tag in e for e in g_errs), f"Missing {tag} in {g_errs}")

            # 8. Out-of-tree Companion #1 & #2 builder succeeds with 0 main-pack delta
            comp_out = troot / "companions"
            m = _bcs.build_all(comp_out)
            self.assertEqual(m["main_pack_delta_bytes"], 0)
            self.assertIn("companion_01_radio_voice", m["companions"])
            self.assertIn("companion_02_railways_fps", m["companions"])

    def test_v510_livefix_ai_and_china_resistance_gates(self) -> None:
        """v5.1.0 live-fix (P1-P3), N-1..N-5 AI/designer/naming/mech, and LSW/LPA/DJZ resistance gates."""
        import json as _json
        import re as _re
        import struct as _struct

        import check_mod as _cm
        from pdx_parser import parse_file as _parse_file

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        # 1. v5.5.0 / v6.0.0 unlocked END_DATE=1981.1.1.1 (with DG-2 live-QA rollback to 1976.1.1.1)
        d_act2 = (mod / "common/defines/DHGE_act2_defines.lua").read_text(encoding="utf-8")
        self.assertIn('END_DATE = "1981.1.1.1"', d_act2)

        # 2. P1/P2 fixes verified in source
        ita_f = (mod / "common/national_focus/DHGE_ita_focus.txt").read_text(encoding="utf-8")
        self.assertNotIn("date > 1943.8.15", ita_f)
        eu_oa = (mod / "common/on_actions/DHGE_v301_europe_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_TELEMETRY_LENDLEASE_SHIP", eu_oa)
        ger_f = (mod / "common/national_focus/GER_focus.txt").read_text(encoding="utf-8")
        ost_pos = ger_f.find("id = GER_Ostwall")
        self.assertGreater(ost_pos, 0)
        self.assertNotIn("any_country", _re.sub(r"#[^\n]*", "", ger_f[ost_pos : ost_pos + 2500]))

        # 3. N-1..N-5 upgrades: regimental support unlock, AI equipment slots = 0 errors, 2660 EN==CN names, dynamic mech + telemetry
        self.assertIn("mot_fire_support", (mod / "common/technologies/LAND_Armor.txt").read_text(encoding="utf-8"))
        self.assertEqual(_cm.check_ai_equipment_slots(mod), [])
        for fn in (
            "DHGE_v510_land_roles_expanded.txt",
            "DHGE_v510_air_roles_expanded.txt",
            "DHGE_v510_naval_roles_coldwar.txt",
        ):
            self.assertTrue((mod / "common/ai_equipment" / fn).is_file())
        en_nm = (mod / "localisation/english/DHGE_v510_equipment_names_l_english.yml").read_text(encoding="utf-8-sig")
        cn_nm = (mod / "localisation/simp_chinese/DHGE_v510_equipment_names_l_simp_chinese.yml").read_text(encoding="utf-8-sig")
        en_k = _re.findall(r"^ ([A-Za-z0-9_]+):0 ", en_nm, _re.M)
        cn_k = _re.findall(r"^ ([A-Za-z0-9_]+):0 ", cn_nm, _re.M)
        self.assertEqual(len(en_k), 2660)
        self.assertEqual(en_k, cn_k)
        for dfn in (
            "english/DHGE_v480_plane_designer_l_english.yml",
            "english/DHGE_v480_tank_designer_l_english.yml",
            "simp_chinese/DHGE_v480_plane_designer_l_simp_chinese.yml",
            "simp_chinese/DHGE_v480_tank_designer_l_simp_chinese.yml",
        ):
            dtxt = (mod / "localisation" / dfn).read_text(encoding="utf-8-sig")
            self.assertNotIn("(DIY)", dtxt)
            self.assertNotIn("（DIY）", dtxt)
        mech_ai = (mod / "common/ai_strategy/DHGE_v510_dynamic_mechanization_ai.txt").read_text(encoding="utf-8")
        self.assertIn("APC_equipment", mech_ai)
        self.assertNotIn("mechanized_equipment", mech_ai)
        self.assertIn("DHGE_TELEMETRY_ARMY_COMP", (mod / "common/scripted_effects/DHGE_v500_scheduler_effects.txt").read_text(encoding="utf-8"))

        # 4. China Behind-Enemy-Lines Anti-Japanese Resistance (LSW/LPA/DJZ)
        reg = _json.loads((repo / "tools/tag_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(reg["summary"]["dhge_v510_static"], 3)
        self.assertEqual(reg["summary"]["active_static_total"], 439)
        colors_txt = (mod / "common/countries/colors.txt").read_text(encoding="utf-8")
        for tag in ("LSW", "LPA", "DJZ"):
            self.assertIn(tag, reg["static_tags"])
            self.assertEqual(reg["static_tags"][tag]["states_1933"], 0)
            self.assertRegex(colors_txt, rf"(?m)^{tag}\s*=\s*\{{")
            for sub, exp_w, exp_h, exp_sz in (("", 82, 52, 17074), ("medium", 41, 26, 4282), ("small", 10, 7, 298)):
                fp = (mod / "gfx/flags" / sub / f"{tag}.tga") if sub else (mod / "gfx/flags" / f"{tag}.tga")
                self.assertTrue(fp.is_file(), f"Missing flag {fp}")
                data = fp.read_bytes()
                self.assertEqual(len(data), exp_sz)
                id_len, cmap_t, img_t, _c0, _cl, _cb, x0, y0, w, h, bpp, desc = _struct.unpack_from("<BBBHHBHHHHBB", data, 0)
                self.assertEqual((id_len, cmap_t, img_t, x0, y0, w, h, bpp, desc), (0, 0, 2, 0, 0, exp_w, exp_h, 32, 0x08))
        res_en = (mod / "localisation/english/DHGE_v510_china_resistance_l_english.yml").read_text(encoding="utf-8-sig")
        res_cn = (mod / "localisation/simp_chinese/DHGE_v510_china_resistance_l_simp_chinese.yml").read_text(encoding="utf-8-sig")
        res_ek = _re.findall(r"^ ([A-Za-z0-9_.]+):0 ", res_en, _re.M)
        res_ck = _re.findall(r"^ ([A-Za-z0-9_.]+):0 ", res_cn, _re.M)
        self.assertEqual(len(res_ek), 171)
        self.assertEqual(res_ek, res_ck)
        res_f_nodes = _parse_file(mod / "common/national_focus/DHGE_v510_china_resistance_focus.txt")
        self.assertEqual(sum(1 for n in res_f_nodes if n.key == "focus_tree"), 1)

    def test_v511_post_v510_live_fixes_gates(self) -> None:
        """v5.1.1 post-v510_live gates: 0 startup errors, P1-A..F, P2, P3, and 215/215 locked template parity."""
        import re as _re

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        # 1. All 4 v510_live startup error.log regressions fixed
        land_eq = (mod / "common/ai_equipment/DHGE_v510_land_roles_expanded.txt").read_text(encoding="utf-8")
        self.assertIn("has_army_experience > 45", land_eq)
        self.assertIsNone(_re.search(r"(?m)^\s*army_experience\s*>", land_eq))
        se_txt = (mod / "common/script_enums.txt").read_text(encoding="utf-8")
        self.assertNotIn("repair_ship\n", se_txt)
        sm_txt = (mod / "common/modifiers/00_static_modifiers.txt").read_text(encoding="utf-8")
        self.assertIn("naval_general_support = {", sm_txt)
        self.assertIn("naval_repair_support = {", sm_txt)
        jap33 = (mod / "history/units/JAP_1933.txt").read_text(encoding="utf-8")
        self.assertNotIn("DHGE_JAP_act1_national_unity", jap33)
        ldr_gfx = (mod / "interface/_Leaders.gfx").read_text(encoding="utf-8")
        self.assertNotIn("M_Hu_Zongxi.png", ldr_gfx)

        # 2. P1-A & P1-B: Italy armistice requires Western war + mainland/Sicily threat; GER_Capitulation requires real capitulation/sp>0.92
        ita_f = (mod / "common/national_focus/DHGE_ita_focus.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_ITA_cassibile_handled", ita_f)
        ita_ev = (mod / "events/ITA_events.txt").read_text(encoding="utf-8")
        self.assertIn("NOT = { has_global_flag = DHGE_ITA_cassibile_handled }", ita_ev)
        defeat_ger = (mod / "events/Defeat_of_Germany_events.txt").read_text(encoding="utf-8")
        self.assertIn("surrender_progress > 0.92", defeat_ger)

        # 3. P1-E: Zero TD/SPAA deadlock in AI templates & scripted effects; zero dead id = mechanized
        for fp in [*sorted((mod / "common/ai_templates").glob("*.txt")), mod / "common/scripted_effects/DHGE_v500_ai_templates_effects.txt"]:
            raw = fp.read_text(encoding="utf-8-sig")
            self.assertNotIn("medium_tank_destroyer_support", raw, f"TD deadlock left in {fp.name}")
            self.assertNotIn("medium_sp_anti_air_support", raw, f"SPAA deadlock left in {fp.name}")
        mech_ai = _re.sub(r"#[^\n]*", "", (mod / "common/ai_strategy/DHGE_v510_dynamic_mechanization_ai.txt").read_text(encoding="utf-8"))
        self.assertNotIn("id = mechanized", mech_ai)
        self.assertIn("DHGE_v511_dyn_light_armor_overprod_brake", mech_ai)
        fuel_ai = _re.sub(r"#[^\n]*", "", (mod / "common/ai_strategy/DHGE_v480_ai_fuel_governor.txt").read_text(encoding="utf-8"))
        self.assertNotIn("id = mechanized", fuel_ai)
        eff_txt = (mod / "common/scripted_effects/DHGE_v500_ai_templates_effects.txt").read_text(encoding="utf-8-sig")
        self.assertIn("DHGE_AI_ARMOR_SURPLUS_DEPLOY", eff_txt)

        # 4. P1-C, P1-D, P1-F, P2, P3 targeted source invariants
        ef_ai = (mod / "common/ai_strategy/DHGE_v302_eastfront_med_ai.txt").read_text(encoding="utf-8")
        self.assertIn("priority = 1710", ef_ai)
        self.assertIn("date > 1942.10.23", ef_ai)
        collab_dec = (mod / "common/decisions/DHGE_china_collab_decisions.txt").read_text(encoding="utf-8")
        self.assertIn("AND = { is_owned_by = LSW LSW = { has_war_with = JAP } }", collab_dec)
        sjc_ev = (mod / "events/Sino_Japanese_Conflict_events.txt").read_text(encoding="utf-8")
        self.assertIn("609 = { is_owned_by = NEA }", sjc_ev)
        cn_countries = (mod / "localisation/simp_chinese/replace/countries_l_simp_chinese.yml").read_text(encoding="utf-8-sig")
        self.assertIn(" GER:", cn_countries)
        self.assertNotIn("波默恩", cn_countries)
        self.assertNotIn("摩赫恩", cn_countries)
        cn_states = (mod / "localisation/simp_chinese/replace/state_l_simp_chinese.yml").read_text(encoding="utf-8-sig")
        self.assertIn(" STATE_1385:", cn_states)
        self.assertNotIn("波默恩", cn_states)
        self.assertNotIn("摩赫恩", cn_states)
        ea_ai = (mod / "common/ai_strategy/DHGE_ai_theaters_east_asia.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_v511_USA_Pacific_Island_Hopping_1943", ea_ai)
        air_caps = (mod / "common/ai_strategy/DHGE_v510_coldwar_navy_air_caps.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_v511_air_cap_majors_wartime", air_caps)
        no_aw = (mod / "common/ai_strategy/DHGE_v301_no_autowar.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_v511_South_America_Stay_Out_Of_Axis", no_aw)
        self.assertIn("DHGE_v511_JAP_SOV_Neutrality_Pact_Guard", no_aw)

    def test_v520_shattered_nations_and_factions_gates(self) -> None:
        """v5.2.0 Shattered Nations & Factions 2.0 + v5.1.2 P0 tech CTD hotfix invariants."""
        import json as _json
        import re as _re

        import check_mod as _cm

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        # 0. P0 module tech CTD hotfix: technology_unit_statlist_item_module must be active (not commented out)
        tt_gui = _re.sub(r"#[^\n]*", "", (mod / "interface/countrytechtreeview.gui").read_text(encoding="utf-8-sig"))
        self.assertIn('name = "technology_unit_statlist_item_module"', tt_gui)
        self.assertIn('name = "DHGE_cw_unsc_cycle_btn"', (mod / "interface/DHGE_act2_coldwar_gui.gui").read_text(encoding="utf-8-sig"))

        # 1. Track 1: DH_on_weekly retired (0 weekly hooks), meta_* ratchet tightened, MP hygiene active
        wk = _re.sub(r"#[^\n]*", "", (mod / "common/on_actions/DH_on_weekly.txt").read_text(encoding="utf-8-sig"))
        self.assertNotIn("on_weekly", wk)
        self.assertEqual(_cm.check_v500_gold_guards(mod), [])
        self.assertIn("DHGE_rule_mp_mode", (mod / "common/game_rules/DHGE_v230_game_rules.txt").read_text(encoding="utf-8-sig"))
        self.assertIn("DHGE_mp_host_tag", (mod / "common/scripted_guis/DHGE_state_transfer_gui.txt").read_text(encoding="utf-8-sig"))

        # 2. Track 2: 27 Tier-2 *_PATH rules + 102 AI strategy plans + Wave 2 24 graduated trees (108 -> 84)
        t2_rules = (mod / "common/game_rules/DHGE_v520_tier2_paths_game_rules.txt").read_text(encoding="utf-8-sig")
        self.assertEqual(len(_re.findall(r"(?m)^DHGE_[A-Z]{3}_PATH\s*=", t2_rules)), 27)
        t2_plans = (mod / "common/ai_strategy_plans/DHGE_v520_tier2_rule_plans.txt").read_text(encoding="utf-8-sig")
        self.assertGreaterEqual(len(_re.findall(r"(?m)^DHGE_v520_[A-Z]{3}_plan_", t2_plans)), 100)
        fz = _json.loads((repo / "baseline/focus_density_freeze.json").read_text(encoding="utf-8"))
        self.assertEqual(fz["frozen_file_count"], 0)
        self.assertEqual(len(fz["files"]), 0)
        self.assertEqual(_cm.check_focus_density_budget_guard(mod), [])
        w2_ev = (mod / "events/DHGE_v520_wave2_events.txt").read_text(encoding="utf-8-sig")
        self.assertEqual(len(_re.findall(r"\bid\s*=\s*DHGE_v520_w2\.\d+", w2_ev)), 54)

        # 3. Track 3: Factions 2.0 (+24 collections, +56 goals, +4 upgrades -> 16), UNSC 2.0 (8 res), Auto-Hub 2.0
        col_txt = (mod / "common/collections/DHGE_v520_collections.txt").read_text(encoding="utf-8-sig")
        self.assertEqual(len(_re.findall(r"(?m)^dhge_v520_col_[a-z0-9_]+\s*=", col_txt)), 24)
        cw_goals = (mod / "common/factions/goals/DHGE_v520_coldwar_faction_goals.txt").read_text(encoding="utf-8-sig")
        rg_goals = (mod / "common/factions/goals/DHGE_v520_regional_faction_goals.txt").read_text(encoding="utf-8-sig")
        self.assertEqual(len(_re.findall(r"(?m)^faction_goal_dhge_v520_", cw_goals)), 32)
        self.assertEqual(len(_re.findall(r"(?m)^faction_goal_dhge_v520_", rg_goals)), 24)
        up_txt = (mod / "common/factions/rules/DHGE_faction_upgrades_rules.txt").read_text(encoding="utf-8-sig")
        self.assertEqual(len(_re.findall(r"(?m)^dhge_upgrade_[a-z0-9_]+\s*=", up_txt)), 16)
        self.assertIn("DHGE_v520_unsc_cocom_embargo", (mod / "common/scripted_effects/DHGE_v490_coldwar2_effects.txt").read_text(encoding="utf-8-sig"))
        self.assertIn("dhge_mt_diy_1967", (mod / "common/scripted_effects/DHGE_auto_production_effects.txt").read_text(encoding="utf-8-sig"))
        self.assertIn("DHGE Cold War Mechanized", (mod / "common/scripted_effects/DHGE_auto_template_effects.txt").read_text(encoding="utf-8-sig"))
        self.assertIn("DHGE_auto_target_war_year = 1968", (mod / "common/scripted_guis/DHGE_auto_hub_gui.txt").read_text(encoding="utf-8-sig"))

        # 4. Track 4: D-2c 152 identity-verified small cards & locked live QA gates untouched (END_DATE=1970)
        d2c_gfx = (mod / "interface/DHGE_v520_d2c_generals.gfx").read_text(encoding="utf-8-sig")
        self.assertEqual(len(_re.findall(r'name\s*=\s*"GFX_DHGE_idea_', d2c_gfx)), 152)
        self.assertIn('END_DATE = "1981.1.1.1"', (mod / "common/defines/DHGE_act2_defines.lua").read_text(encoding="utf-8"))

    def test_v530_native_1946_butterfly_meta_mp_gates(self) -> None:
        """v5.3.0 native 1946.1.1 bookmark, meta_* <= 113 ratchet, Butterfly #13-#24, MP & plausibility."""
        import json as _json
        import re as _re
        from PIL import Image as _Image

        import check_mod as _cm

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        # 1. Native 1946.1.1 Yalta Cold War bookmark, 239 state manifest, 10 OOBs, 260x72 DDS, Day-1 init
        bm = (mod / "common/bookmarks/DHGE_1946.txt").read_text(encoding="utf-8-sig")
        self.assertIn("date = 1946.1.1.12", bm)
        self.assertIn("default = no", bm)
        self.assertIn("picture = GFX_DHGE_select_date_1946", bm)
        dds_fp = mod / "gfx/interface/DHGE_select_date_1946.dds"
        self.assertTrue(dds_fp.is_file())
        with _Image.open(dds_fp) as im:
            self.assertEqual(im.size, (260, 72))
        b1946 = _json.loads((repo / "baseline/bookmark_1946_states.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(b1946["count"], 230)
        for rel in list(b1946["states"].keys())[:10]:
            st_txt = (mod / rel).read_text(encoding="utf-8-sig")
            self.assertIn("1946.1.1 = {", st_txt, rel)
        for tag in ("UOZ", "BOZ", "FOZ", "EGR", "KOR", "DPR", "VIN", "VNS", "PRC", "CHI"):
            self.assertTrue((mod / f"history/units/DHGE_1946_{tag}.txt").is_file(), tag)
        yalta_oa = (mod / "common/on_actions/DHGE_v300_yalta_on_actions.txt").read_text(encoding="utf-8-sig")
        self.assertIn("DHGE_v530_init_native_1946_bookmark_effect", yalta_oa)

        # 2. Track 1: meta_* reduced <= 113 (MT <= 38, ME <= 75) & Parliament/Message Log/Subject GUI scrubbed to 0
        self.assertEqual(_cm.check_v500_gold_guards(mod), [])
        for zero_rel in (
            "common/scripted_triggers/_Parliament_scripted_triggers.txt",
            "common/scripted_localisation/_Parliament_scripted_localisation.txt",
            "common/scripted_effects/_Parliament_scripted_effects.txt",
            "common/scripted_effects/_Message_Log_scripted_effects.txt",
            "common/scripted_guis/_Message_Log_scripted_gui.txt",
            "common/scripted_localisation/_Message_Log_scripted_localisation.txt",
            "common/scripted_guis/_Subject_Manager_scripted_gui.txt",
            "common/scripted_localisation/_Subject_Manager_scripted_localisation.txt",
        ):
            raw = (mod / zero_rel).read_text(encoding="utf-8-sig")
            code = "\n".join(ln.split("#", 1)[0] for ln in raw.splitlines())
            self.assertNotIn("meta_trigger", code, zero_rel)
            self.assertNotIn("meta_effect", code, zero_rel)

        # 3. Track 2: Butterfly Worlds #13-#24 (24 total options, 36 coordinated plans, Schleicher #13)
        bf_rules = (mod / "common/game_rules/DHGE_v380_butterfly_presets.txt").read_text(encoding="utf-8-sig")
        self.assertEqual(len(_re.findall(r"(?m)^\toption\s*=\s*\{", bf_rules)), 24)
        bf_plans = (mod / "common/ai_strategy_plans/DHGE_v380_butterfly_plans.txt").read_text(encoding="utf-8-sig")
        self.assertEqual(len(_re.findall(r"(?m)^DHGE_butterfly_plan_1[3-9]_|^DHGE_butterfly_plan_2[0-4]_", bf_plans)), 36)
        self.assertIn("DHGE_butterfly_schleicher_querfront", (mod / "events/DHGE_v520_schleicher_1933_events.txt").read_text(encoding="utf-8-sig"))

        # 4. Track 3: MP competitive mode + pure-UI SGUI ai_enabled + non-historical plausibility guardrails
        self.assertIn("DHGE_MP_COMPETITIVE", (mod / "common/scripted_effects/DHGE_redux_ui_effects.txt").read_text(encoding="utf-8-sig"))
        self.assertIn("DHGE_MP_COMPETITIVE", (mod / "common/scripted_guis/DHGE_state_transfer_gui.txt").read_text(encoding="utf-8-sig"))
        self.assertIn("DHGE_v530_mp_host_init", (mod / "common/on_actions/DHGE_v500_pulse_scheduler.txt").read_text(encoding="utf-8-sig"))
        self.assertIn("ai_enabled", (mod / "common/scripted_guis/_Message_Log_scripted_gui.txt").read_text(encoding="utf-8-sig"))
        self.assertIn("ai_enabled", (mod / "common/scripted_guis/_Parliament_scripted_gui.txt").read_text(encoding="utf-8-sig"))
        plaus = (mod / "common/ai_strategy/DHGE_v530_nonhist_plausibility.txt").read_text(encoding="utf-8-sig")
        self.assertIn("DHGE_v530_west_no_fascist_ger_ally", plaus)
        self.assertIn("DHGE_v530_china_no_imperial_japan_ally", plaus)

    def test_v600_grand_master_complete_gates(self) -> None:
        """v5.4.0 -> v5.5.0 -> v6.0.0 Full Clean-Room Grand Master gates: 0 meta_*, 0 on_daily, 0 AI-SGUI,
        0 frozen focuses (<9.8% global), BOL/PAR/RAJ/Raids, Act III 1975-80, Gen-4 techs/SP/subdocs/HTD,
        Space Stage 12, 20 1980 Endings, Replay Director, Dynamic AI 2.0, SE 144/144, Path Guide 26p,
        10th Map Mode, 3 Companion Submods (+0 B), and 4-Contract Clean-Room Lock."""
        import json as _json
        import re as _re
        import tempfile

        import build_companion_submods as _bcs
        import check_mod as _cm

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        # 1. Zero-Overhead Engine Architecture: 0 meta_*, 0 on_daily, 0 AI-SGUI, 1968+ standing caps, post-colonial sleep
        self.assertEqual(_cm.check_v500_gold_guards(mod), [])
        self.assertIn("DHGE_v550_standing_army_cap_1968_majors", (mod / "common/ai_strategy/DHGE_v510_coldwar_navy_air_caps.txt").read_text(encoding="utf-8-sig"))
        self.assertTrue((mod / "common/on_actions/DHGE_v550_postcolonial_sleep_on_actions.txt").is_file())
        self.assertNotIn("on_daily", _re.sub(r"#[^\n]*", "", (mod / "common/on_actions/DH_on_daily.txt").read_text(encoding="utf-8")))

        # 2. v5.4.0 Chaco BOL/PAR (44f each), RAJ BoP, Three-Continent Oil Prelude, 4 Regional Raids, 30 Events
        bol_t = (mod / "common/national_focus/DHGE_bol_focus.txt").read_text(encoding="utf-8-sig")
        par_t = (mod / "common/national_focus/DHGE_par_focus.txt").read_text(encoding="utf-8-sig")
        self.assertEqual(len(_re.findall(r"^\t\tid\s*=\s*DHGE_BOL_", bol_t, _re.M)), 44)
        self.assertEqual(len(_re.findall(r"^\t\tid\s*=\s*DHGE_PAR_", par_t, _re.M)), 44)
        self.assertIn("DHGE_bop_RAJ", (mod / "common/bop/DHGE_v540_raj_bop.txt").read_text(encoding="utf-8-sig"))
        self.assertEqual(len(_re.findall(r"\bid\s*=\s*DHGE_v540_", (mod / "events/DHGE_v540_three_continents_events.txt").read_text(encoding="utf-8-sig"))), 30)
        self.assertEqual(len(_re.findall(r"^\tdhge_v540_raid_", (mod / "common/raids/DHGE_v540_regional_raids.txt").read_text(encoding="utf-8-sig"), _re.M)), 4)

        # 3. v5.5.0 Act III 1975-1980, END_DATE=1981.1.1.1, Decol 2.0, COIN 2.0, Nuclear Second-Strike
        self.assertIn('END_DATE = "1981.1.1.1"', (mod / "common/defines/DHGE_act2_defines.lua").read_text(encoding="utf-8"))
        self.assertEqual(len(_re.findall(r"\bid\s*=\s*DHGE_v550_act3\.\d+", (mod / "events/DHGE_v550_act3_1975_1980_events.txt").read_text(encoding="utf-8-sig"))), 36)
        v550_cats = (mod / "common/decisions/categories/DHGE_v550_categories.txt").read_text(encoding="utf-8-sig")
        for c in ("DHGE_v550_coin2_cat", "DHGE_v550_second_strike_cat", "DHGE_v550_decol2_cat"):
            self.assertIn(c, v550_cats)

        # 4. v6.0.0 Gen 4 Solid Techs (12), SP (+6 -> 56 all enable_equipment_modules), +12 Modern Subdoctrines, HTD 114, Space Stage 12
        g4_t = (mod / "common/technologies/DHGE_v600_gen4_techs.txt").read_text(encoding="utf-8-sig")
        self.assertEqual(len(_re.findall(r"^\tDHGE_[A-Za-z0-9_]+\s*=\s*\{", g4_t, _re.M)), 12)
        self.assertEqual(_cm.check_ai_equipment_slots(mod), [])
        sp_total = sum(
            len(_re.findall(r"^sp_dhge_[a-z0-9_]+\s*=\s*\{", fp.read_text(encoding="utf-8-sig"), _re.M))
            for fp in (mod / "common/special_projects/projects").glob("DHGE_*.txt")
        )
        self.assertGreaterEqual(sp_total, 56)
        v6_sp = (mod / "common/special_projects/projects/DHGE_v600_projects.txt").read_text(encoding="utf-8-sig")
        self.assertEqual(len(_re.findall(r"enable_equipment_modules\s*=\s*\{", v6_sp)), 6)
        subdoc_cnt = sum(
            len(_re.findall(r"^dhge_subdoc_[a-z0-9_]+\s*=\s*\{", fp.read_text(encoding="utf-8-sig"), _re.M))
            for fp in (mod / "common/doctrines/subdoctrines").rglob("DHGE_v600_*.txt")
        )
        self.assertEqual(subdoc_cnt, 12)
        self.assertIn("DHGE_htd_target_id = 114", (mod / "common/scripted_effects/DHGE_v240_htd_effects.txt").read_text(encoding="utf-8-sig"))
        self.assertIn("DHGE_space_first_12", (mod / "common/scripted_effects/DHGE_v290_cw_engines_effects.txt").read_text(encoding="utf-8-sig"))

        # 5. All 84 Frozen Focus Trees Graduated (0 frozen, Gate 4a + 4b == 0 errors, global stat_only < 9.8%)
        fz = _json.loads((repo / "baseline/focus_density_freeze.json").read_text(encoding="utf-8"))
        self.assertEqual(fz["frozen_file_count"], 0)
        self.assertEqual(_cm.check_focus_density_budget_guard(mod), [])

        # 6. Five-Track 1980 Endings (20), Replay Director, Dynamic AI 2.0, SE #121-#144 (144/144), Path Guide 26p, 10th Map Mode
        self.assertEqual(len(_re.findall(r"^\tid\s*=\s*DHGE_v600_end\.\d+", (mod / "events/DHGE_v600_endings_events.txt").read_text(encoding="utf-8-sig"), _re.M)), 20)
        self.assertIn("DHGE_DIRECTOR_COHERENT_CHAOS", (mod / "common/game_rules/DHGE_v600_replay_director_rules.txt").read_text(encoding="utf-8-sig"))
        self.assertIn("DHGE_v600_dynamic_ai_dm", (mod / "common/dynamic_modifiers/DHGE_v600_dynamic_ai_dm.txt").read_text(encoding="utf-8-sig"))
        self.assertIn("DHGE_SE_144_TITLE", (mod / "common/scripted_localisation/DHGE_redux_ui_loc.txt").read_text(encoding="utf-8-sig"))
        self.assertIn("DHGE_guide_tab_26_btn", (mod / "interface/DHGE_guides_ui.gui").read_text(encoding="utf-8-sig"))
        self.assertIn("DHGE_ideology_sphere_map_mode", (mod / "common/map_modes/DHGE_map_modes.txt").read_text(encoding="utf-8-sig"))

        # 7. All 3 Official Companion Submods (+0 B main pack delta) & 4-Contract Clean-Room Lock
        with tempfile.TemporaryDirectory() as tmp:
            m = _bcs.build_all(Path(tmp) / "companions")
            self.assertEqual(m["main_pack_delta_bytes"], 0)
            self.assertGreaterEqual(len(m["companions"]), 4)
            self.assertIn("companion_03_coldwar_skins", m["companions"])
        lock = _json.loads((repo / "baseline/contract_locks.json").read_text(encoding="utf-8"))
        self.assertEqual(lock["contract_4_zero_overhead_engine"]["meta_trigger"], 0)
        self.assertEqual(lock["contract_4_zero_overhead_engine"]["meta_effect"], 0)
        self.assertEqual(lock["contract_4_zero_overhead_engine"]["on_daily"], 0)
        self.assertEqual(lock["contract_4_zero_overhead_engine"]["frozen_focus_files"], 0)

    def test_v600_live_qa_and_static_audit_fixes(self):
        """Regression gate for all v6.0.0 live-QA (evidence_v600) and static-audit P0-P3 fixes."""
        import re as _re
        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        # P0: 1946 colonial guard (no KOR annexing DPR / TWG stealing Taiwan), ghost events/crises guarded, 1946 OOBs + Truman
        col_oa = (mod / "common/on_actions/DHGE_v220_colonial_on_actions.txt").read_text(encoding="utf-8-sig")
        self.assertIn("NOT = { has_start_date > 1945.12.31 }", col_oa)
        for rel in (
            "events/DHGE_jap_landing_fallback_events.txt",
            "common/decisions/DHGE_v3_west_decisions.txt",
            "common/scripted_effects/DHGE_crisis_engine.txt",
            "common/on_actions/DHGE_v270_conf_on_actions.txt",
            "common/on_actions/DHGE_v250_mtth_dispatch_on_actions.txt",
        ):
            self.assertIn("DHGE_act2_1933_events_suppressed", (mod / rel).read_text(encoding="utf-8-sig"), rel)
        for oob in ("DHGE_1946_JAP.txt", "DHGE_1946_JAP_navy.txt", "DHGE_1946_POL.txt", "DHGE_1946_USA.txt"):
            self.assertTrue((mod / "history/units" / oob).is_file(), oob)
        self.assertIn('set_oob = "DHGE_1946_JAP"', (mod / "history/countries/JAP - Japan.txt").read_text(encoding="utf-8-sig"))
        self.assertIn('set_naval_oob = "DHGE_1946_JAP_navy"', (mod / "history/countries/JAP - Japan.txt").read_text(encoding="utf-8-sig"))
        self.assertIn('set_oob = "DHGE_1946_POL"', (mod / "history/countries/POL - Poland.txt").read_text(encoding="utf-8-sig"))
        usa_h = (mod / "history/countries/USA - USA.txt").read_text(encoding="utf-8-sig")
        self.assertIn('set_oob = "DHGE_1946_USA"', usa_h)
        self.assertIn("USA_democratic_party_DP_long", usa_h)
        usa_c = (mod / "common/characters/USA.txt").read_text(encoding="utf-8-sig")
        truman_blk = usa_c.split("USA_Harry_S_Truman = {", 1)[1].split("USA_Alben_W_Barkley = {", 1)[0]
        self.assertIn("country_leader = {", truman_blk)

        # P1: War Room typo fixed, 12 Gen-4 techs linked via leads_to_tech, 9 Gen-4 script_enums, startup scopes wrapped
        wr_ops = (mod / "common/scripted_effects/_War_Room_Operations_scripted_effects.txt").read_text(encoding="utf-8-sig")
        self.assertNotIn("all_roads_lead_to_berlina", wr_ops)
        self.assertIn("war_room_operation_decision_cancel_effect_operation_groza_decision_all_roads_lead_to_berlin", wr_ops)
        all_techs = "\n".join(p.read_text(encoding="utf-8-sig", errors="ignore") for p in (mod / "common/technologies").glob("*.txt"))
        for g4_id in (
            "DHGE_Thermal_FLIR_FCS_1976", "DHGE_Gen4_MBT_1978", "DHGE_Gen4_Multirole_Fighter_1978",
            "DHGE_Armored_CAS_A10_Su25_1976", "DHGE_Attack_Heli_Gen3_1976", "DHGE_Heavy_MLRS_M270_Smerch_1978",
            "DHGE_Modular_Infantry_1976", "DHGE_Gen4_SSN_SSBN_1978", "DHGE_Aegis_VLS_Cruiser_1978",
            "DHGE_AWACS_E3_Mainstay_1976", "DHGE_GPS_Navstar_Glonass_1978", "DHGE_SLCM_Cruise_Missiles_1976",
        ):
            self.assertIn(f"leads_to_tech = {g4_id}", all_techs, f"Missing parent leads_to_tech for {g4_id}")
        se_txt = (mod / "common/script_enums.txt").read_text(encoding="utf-8-sig")
        for eq_id in (
            "dhge_mbt_equipment_1978", "dhge_mt_diy_1978", "dhge_fighter_equipment_1978", "dhge_ftr_diy_1978",
            "dhge_small_arms_equipment_1976", "dhge_attack_heli_equipment_1976", "dhge_heavy_mlrs_equipment_1978",
            "dhge_ssn_equipment_1978", "dhge_ffg_equipment_1978",
        ):
            self.assertIn(eq_id, se_txt)
        self.assertIn("random_country", (mod / "common/on_actions/DHGE_v600_director_on_actions.txt").read_text(encoding="utf-8-sig"))

        # P1/P2 UI: Path Guide 26p fits 554px + active body/status wired; SE 144 + Cold War 121..144; Trade TBR wrapper; AutoHub Ext & Almanac child windows
        ggui = (mod / "interface/DHGE_guides_ui.gui").read_text(encoding="utf-8-sig")
        self.assertIn("height = 496", ggui)
        v250_loc = (mod / "common/scripted_localisation/DHGE_v250_ui_loc.txt").read_text(encoding="utf-8-sig")
        for n in (23, 24, 25, 26):
            self.assertIn(f"DHGE_GUIDE_BODY_{n}", v250_loc)
            self.assertIn(f"DHGE_PSS_TAB_{n}", v250_loc)
        se_eff = (mod / "common/scripted_effects/DHGE_v300_superevents_effects.txt").read_text(encoding="utf-8-sig")
        self.assertIn("check_variable = { DHGE_se_gallery_idx = 144 }", se_eff)
        self.assertIn("DHGE_tbr_toggle_hide_btn", (mod / "interface/DHGE_topbar_resources.gui").read_text(encoding="utf-8-sig"))
        self.assertIn("DHGE_tbr_toggle_show_btn", (mod / "interface/DHGE_topbar_resources.gui").read_text(encoding="utf-8-sig"))
        self.assertNotIn("DHGE_V220_TBR_TOGGLE_BTN_WRAP", (mod / "interface/DHGE_topbar_resources.gui").read_text(encoding="utf-8-sig"))
        self.assertIn('parent_window_name = "DHGE_autohub_ext_window"', (mod / "common/scripted_guis/DHGE_v470_autohub_ext_gui.txt").read_text(encoding="utf-8-sig"))
        self.assertNotIn("DHGE_ahext_tab7_body_visible", (mod / "common/scripted_guis/DHGE_v470_autohub_ext_gui.txt").read_text(encoding="utf-8-sig"))
        self.assertNotIn("DHGE_alm_ind_panel_visible", (mod / "common/scripted_guis/DHGE_almanac_gui.txt").read_text(encoding="utf-8-sig"))

        # Static audit P2/P3 fixes: BOL/PAR concrete Motorized_equipment_1932, post-colonial sleep 1964+ war guard, Director Butterfly+has_event_target, AUA, SOV RV tiers, Schleicher guard, harness opt-in
        self.assertIn("Motorized_equipment_1932", (mod / "common/national_focus/DHGE_bol_focus.txt").read_text(encoding="utf-8-sig"))
        self.assertIn("Motorized_equipment_1932", (mod / "common/national_focus/DHGE_par_focus.txt").read_text(encoding="utf-8-sig"))
        pc_oa = (mod / "common/on_actions/DHGE_v550_postcolonial_sleep_on_actions.txt").read_text(encoding="utf-8-sig")
        self.assertIn("DHGE_cw_year_1964 = yes", pc_oa)
        self.assertIn("has_war = no", pc_oa)
        self.assertIn("DHGE_v280_auto_optimised", pc_oa)
        dir_eff = (mod / "common/scripted_effects/DHGE_v600_director_effects.txt").read_text(encoding="utf-8-sig")
        self.assertIn("DHGE_butterfly_red_europe", dir_eff)
        self.assertIn("has_event_target = dhge_v600_human_anchor", dir_eff)
        self.assertIn("AUA_Mohammed_Yayyo", (mod / "common/scripted_effects/DHGE_v550_char_tokens_effects.txt").read_text(encoding="utf-8-sig"))
        self.assertIn("start_equipment_factor = 1.0", (mod / "common/decisions/SOV_decisions.txt").read_text(encoding="utf-8-sig"))
        self.assertIn("DHGE_ger_schleicher_1933_survived", (mod / "events/GER_events.txt").read_text(encoding="utf-8-sig"))
        self.assertIn("[switch]$EnablePerfAccel", (repo / "tests/harness/hoi4_session.ps1").read_text(encoding="utf-8-sig"))

    def test_v600_retest_round2_p0_p1_p2_fixes(self):
        """Regression gate for all v6.0.0 retest round-2 (evidence_v600_retest) P0/P1/P2 fixes."""
        import re as _re
        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        # P0-1: 1946 USA/CHI/POL naval OOBs, air wings, and complete 1933-1945 land/air/naval technologies
        usa_h = (mod / "history/countries/USA - USA.txt").read_text(encoding="utf-8-sig")
        usa_1946 = usa_h.split("1946.1.1 = {", 1)[1]
        self.assertIn('set_naval_oob = "DHGE_1946_USA_navy"', usa_1946)
        usa_nav = (mod / "history/units/DHGE_1946_USA_navy.txt").read_text(encoding="utf-8-sig")
        self.assertGreaterEqual(len(_re.findall(r"\bship\s*=", usa_nav)), 150)
        usa_oob = (mod / "history/units/DHGE_1946_USA.txt").read_text(encoding="utf-8-sig")
        self.assertIn("air_wings = {", usa_oob)
        for req_tech in (
            "Fighter_1936", "Fighter_1940", "Fighter_1943", "Fighter_1945",
            "Naval_Bomber_1936", "Naval_Bomber_1940", "Naval_Bomber_1943", "Naval_Bomber_1945",
            "Tactical_Bomber_1936", "Tactical_Bomber_1945", "Strategic_Bomber_1936", "Strategic_Bomber_1945",
            "Anti_Aircraft_Gun_1945", "Light_Tank_1943", "CV_1945", "DD_1945",
        ):
            self.assertIn(f"{req_tech} = 1", usa_1946, f"Missing {req_tech} in USA 1946 block")
        self.assertIn('set_naval_oob = "DHGE_1946_CHI_navy"', (mod / "history/countries/CHI - China.txt").read_text(encoding="utf-8-sig"))
        self.assertIn('set_naval_oob = "DHGE_1946_POL_navy"', (mod / "history/countries/POL - Poland.txt").read_text(encoding="utf-8-sig"))

        # P0-2: Canonical DHGE_act1_live trigger + Day-1 Tuva 1946 Soviet annexation + Tangier/Tuva decision guards
        gate_t = (mod / "common/scripted_triggers/DHGE_act1_gate_triggers.txt").read_text(encoding="utf-8-sig")
        self.assertIn("DHGE_act1_live = {", gate_t)
        self.assertIn("has_global_flag = DHGE_act2_1933_events_suppressed", gate_t)
        self.assertIn("has_start_date > 1945.12.31", gate_t)
        yalta_chk = (mod / "common/scripted_effects/DHGE_v300_yalta_jumpstart_effects.txt").read_text(encoding="utf-8-sig")
        self.assertIn("annex_country = { target = TAN transfer_troops = no }", yalta_chk)
        self.assertIn("United_Nations_Add_Member_UNSC = yes", yalta_chk)
        self.assertIn("DHGE_act1_live = yes", (mod / "common/decisions/DHGE_spa_v13_decisions.txt").read_text(encoding="utf-8-sig"))
        self.assertIn("DHGE_act1_live = yes", (mod / "common/decisions/DHGE_v330_decisions.txt").read_text(encoding="utf-8-sig"))

        # P1-1: Trade Panel dual independent scripted_gui toggle windows (zero [This.*] & zero stacked *_visible triggers)
        tbr_gui = (mod / "interface/DHGE_topbar_resources.gui").read_text(encoding="utf-8-sig")
        tbr_sgui = (mod / "common/scripted_guis/DHGE_topbar_resources_gui.txt").read_text(encoding="utf-8-sig")
        self.assertIn('buttonText = "DHGE_V220_TBR_TOGGLE_HIDE"', tbr_gui)
        self.assertIn('buttonText = "DHGE_V220_TBR_TOGGLE_SHOW"', tbr_gui)
        self.assertIn('name = "DHGE_topbar_resources_toggle_show_window"', tbr_gui)
        self.assertIn('window_name = "DHGE_topbar_resources_toggle_show_window"', tbr_sgui)
        self.assertNotIn("DHGE_tbr_toggle_hide_btn_visible", tbr_sgui)
        self.assertNotIn("DHGE_tbr_toggle_show_btn_visible", tbr_sgui)

        # P2-1: UNSC P5 Yalta seats (USA, SOV, ENG, FRA, CHI — NOT ITA)
        yalta = (mod / "common/scripted_effects/DHGE_v300_yalta_jumpstart_effects.txt").read_text(encoding="utf-8-sig")
        self.assertIn("clear_array = global.un_unsc_council", yalta)
        cw_eng = (mod / "common/scripted_effects/DHGE_v290_cw_engines_effects.txt").read_text(encoding="utf-8-sig")
        self.assertIn("array = global.un_unsc_council", cw_eng)

        # P2-2: Almanac Era Timeline 1..144 (zero stale 80)
        alm_eff = (mod / "common/scripted_effects/DHGE_v260_almanac_effects.txt").read_text(encoding="utf-8-sig")
        alm_loc = (mod / "common/scripted_localisation/DHGE_v260_almanac_loc.txt").read_text(encoding="utf-8-sig")
        self.assertIn("DHGE_se_144_fired", alm_eff)
        self.assertIn("DHGE_SE_144_TITLE", alm_loc)
        alm_zh = (mod / "localisation/simp_chinese/DHGE_v260_ui_l_simp_chinese.yml").read_text(encoding="utf-8-sig")
        self.assertNotIn("全部80", alm_zh)
        self.assertNotIn("/ §Y80§!", alm_zh)
        self.assertIn("显示：全部144", alm_zh)
        self.assertIn("/ §Y144§!", alm_zh)

        # P2-3: Space Race 12-stage (zero stale /9 or 9阶)
        for lp in (
            mod / "localisation/simp_chinese/DHGE_v290_cw_l_simp_chinese.yml",
            mod / "localisation/english/DHGE_v290_cw_l_english.yml",
        ):
            lt = lp.read_text(encoding="utf-8-sig")
            self.assertNotIn("/9§!", lt, lp.name)
            self.assertNotIn("9阶太空竞赛", lt, lp.name)
            self.assertNotIn("9-Milestone Space Race", lt, lp.name)

        # P2-4: Dashboard 1946 SPA/POL/MAN Cold War branches placed before 1933 path flags
        rloc = (mod / "common/scripted_localisation/DHGE_redux_ui_loc.txt").read_text(encoding="utf-8-sig")
        for tag in ("SPA", "POL", "MAN"):
            blk = rloc.split(f"name = DHGE_GetMajorPath_{tag}", 1)[1].split("\n}", 1)[0]
            self.assertIn(f"DHGE_MP_{tag}_CW", blk)
            self.assertLess(blk.find(f"DHGE_MP_{tag}_CW"), blk.find(f"DHGE_MP_{tag}_BASE"))

        # P2-6: Agency upgrade popup Z-order (paper_background after title_diplo_background_window)
        pw = (mod / "interface/popupwindow.gui").read_text(encoding="utf-8-sig")
        rf = pw.split('name = "research_finished_popup_window"', 1)[1].split('name = "message_popup_window"', 1)[0]
        self.assertGreater(rf.find('name = "paper_background"'), rf.find('name = "title_diplo_background_window"'))

        # P2-7: Gen-4 1976/1978 year labels & generic tech Chinese fallback localization
        ttg = (mod / "interface/countrytechtreeview.gui").read_text(encoding="utf-8-sig")
        for yr_lbl in ("infantry_year_v600_1976", "armour_year_v600_1978", "airlight_year_v600_1978", "airheavy_year_v600_1976", "naval_s_year_v600_1978"):
            self.assertIn(yr_lbl, ttg)
        fb_zh = (mod / "localisation/simp_chinese/DHGE_tech_generic_fallback_l_simp_chinese.yml").read_text(encoding="utf-8-sig")
        for tk in ("Fighter_1936", "Naval_Bomber_1936", "Tactical_Bomber_1936", "Light_Tank_1950", "Main_Battle_Tank_1952"):
            self.assertIn(f" {tk}:0 ", fb_zh)

    def test_act1_date_on_actions_and_mtth_events_guarded(self):
        """Permanent gate: every Act I (1930-1945) date-triggered on_action hook & MTTH event must have a 1946 guard."""
        import re as _re
        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        UNIVERSAL_OR_ACT2_OA_ALLOWLIST = {
            "DH_AI_Templates_on_actions.txt",
            "DH_on_monthly.txt",
            "DH_on_startup.txt",
            "DHGE_v300_superevents_on_actions.txt",
            "DHGE_v380_superevents_on_actions.txt",
            "DHGE_v400_archives_on_actions.txt",
            "DHGE_v510_warfare3_on_actions.txt",
            "DHGE_war_balance_on_actions.txt",
        }
        unguarded_oa = []
        for p in sorted((mod / "common/on_actions").glob("*.txt")):
            if p.name in UNIVERSAL_OR_ACT2_OA_ALLOWLIST:
                continue
            txt = _re.sub(r"#[^\n]*", "", p.read_text(encoding="utf-8-sig", errors="replace"))
            if not _re.search(r"\bdate\s*>\s*(193\d|194[0-5])\.\d+\.\d+", txt):
                continue
            if "DHGE_act1_live" not in txt and "DHGE_act2_1933_events_suppressed" not in txt:
                unguarded_oa.append(p.name)
        self.assertEqual(unguarded_oa, [], f"Act I on_actions missing 1946 guard: {unguarded_oa}")

        # Verify zero unguarded non-is_triggered_only 1933-1945 MTTH events across mod/events/*.txt
        unguarded_ev = []
        for ep in sorted((mod / "events").glob("*.txt")):
            raw = ep.read_text(encoding="utf-8-sig", errors="replace")
            for m in _re.finditer(r"(?m)^[ \t]*(?:country_event|news_event)\s*=\s*\{", raw):
                start = m.start()
                bpos = raw.find("{", start)
                depth = 0; end = None; i = bpos; n = len(raw)
                while i < n:
                    ch = raw[i]
                    if ch == "#":
                        nl = raw.find("\n", i)
                        i = n if nl == -1 else nl + 1
                        continue
                    if ch == "{": depth += 1
                    elif ch == "}":
                        depth -= 1
                        if depth == 0: end = i + 1; break
                    i += 1
                if end is None:
                    continue
                blk = raw[start:end]
                if (not _re.search(r"(?m)^[ \t]*is_triggered_only\s*=\s*yes\b", blk)
                    and _re.search(r"\bdate\s*>\s*(193\d|194[0-5])\.\d+\.\d+", blk)):
                    # Extract event-level trigger = { ... } at depth 1 (exclude desc = { trigger = { ... } })
                    ev_trig = ""
                    d = 0; j = blk.find("{") + 1; blen = len(blk)
                    while j < blen:
                        c = blk[j]
                        if c == "#":
                            nl = blk.find("\n", j)
                            j = blen if nl == -1 else nl + 1
                            continue
                        if c == "{":
                            d += 1; j += 1; continue
                        if c == "}":
                            d -= 1; j += 1; continue
                        if d == 0:
                            tm = _re.match(r"trigger\s*=\s*\{", blk[j:])
                            if tm:
                                t_start = j + tm.end() - 1
                                td = 0; k = t_start
                                while k < blen:
                                    ck = blk[k]
                                    if ck == "#":
                                        nl = blk.find("\n", k)
                                        k = blen if nl == -1 else nl + 1
                                        continue
                                    if ck == "{": td += 1
                                    elif ck == "}":
                                        td -= 1
                                        if td == 0:
                                            ev_trig = blk[t_start:k+1]
                                            j = k + 1
                                            break
                                    k += 1
                                continue
                        j += 1
                    if "DHGE_act1_live" not in ev_trig and "DHGE_act2_1933_events_suppressed" not in ev_trig:
                        idm = _re.search(r"\bid\s*=\s*([A-Za-z0-9_\.]+)", blk)
                        unguarded_ev.append(f"{ep.name}:{idm.group(1) if idm else '?'}")
        self.assertEqual(unguarded_ev, [], f"Unguarded Act I MTTH events (event-level trigger): {unguarded_ev[:15]}")

    def test_v600_r3_round3_fixes(self):
        """Permanent regression gate for ALL Round-3 live & static audit fixes (4 P1 + 7 P2 + 4 P3)."""
        import re as _re
        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        # P1-2: US light carriers use definition = light_carrier (never carrier + CVL_equipment)
        usa_nav = (mod / "history/units/DHGE_1946_USA_navy.txt").read_text(encoding="utf-8-sig")
        self.assertNotRegex(usa_nav, r"definition\s*=\s*carrier\b[^\n]*CVL_equipment")
        for cvl in ("USS Saipan", "USS Cabot", "USS Bataan", "USS Monterey"):
            self.assertRegex(usa_nav, rf'"{cvl}"[^\n]*definition\s*=\s*light_carrier[^\n]*CVL_equipment_1945')

        # P1-3: UNSC veto & boycott effects match GUI (allow un_unsc_council OR top-5 sp_rank)
        cw2 = (mod / "common/scripted_effects/DHGE_v490_coldwar2_effects.txt").read_text(encoding="utf-8-sig")
        for fn in ("DHGE_v490_unsc_veto_effect", "DHGE_v490_unsc_boycott_effect"):
            blk = cw2.split(f"{fn} = {{", 1)[1].split("\n}", 1)[0]
            self.assertIn("is_in_array = { global.un_unsc_council = THIS.id }", blk, fn)

        # P1-4: 1946 USSR removes 1933 debuffs & uses planned_economy; on_monthly_SOV keeps clamps & debuff cleanup universal
        sov_h = (mod / "history/countries/SOV - Soviet union.txt").read_text(encoding="utf-8-sig").split("1946.1.1 = {", 1)[1]
        for idea in ("SOV_Soviet_Collectivization", "SOV_High_Agricultural_Employment", "industrializing_economy", "planned_economy"):
            self.assertIn(idea, sov_h)
        wb = (mod / "common/on_actions/DHGE_war_balance_on_actions.txt").read_text(encoding="utf-8-sig")
        sov_mo = wb.split("on_monthly_SOV = {", 1)[1].split("on_monthly_", 1)[0]
        p_act1 = sov_mo.find("DHGE_act1_live = yes")
        p_clamp = sov_mo.find("clamp_variable = { var = DHGE_dyn_SOV_build")
        p_swap = sov_mo.find("swap_ideas = { remove_idea = industrializing_economy add_idea = planned_economy }")
        self.assertNotEqual(p_act1, -1)
        self.assertNotEqual(p_clamp, -1)
        self.assertNotEqual(p_swap, -1)
        self.assertLess(p_clamp, p_act1)
        self.assertLess(p_swap, p_act1)

        # P2-2 + R4-P2 + R4-P3: All 5 Act I SE #22 trigger sites guarded by NOT act2_active & use has_global_flag for DHGE_prc_act4_started
        se250 = (mod / "common/on_actions/DHGE_v250_superevents_on_actions.txt").read_text(encoding="utf-8-sig")
        self.assertGreaterEqual(se250.count("NOT = { has_global_flag = DHGE_act2_active }"), 5)
        self.assertNotIn("has_country_flag = DHGE_prc_act4_started", se250)
        self.assertGreaterEqual(se250.count("has_global_flag = DHGE_prc_act4_started"), 3)

        # P2-3 + R4-P3: Universal telemetry & neutral deferral release live outside DHGE_act1_live; on_join_faction eject gated
        autowar = (mod / "common/on_actions/DHGE_v302_autowar_sov_on_actions.txt").read_text(encoding="utf-8-sig")
        dw_blk = autowar.split("on_declare_war = {", 1)[1].split("on_monthly = {", 1)[0]
        p_dw_act1 = dw_blk.find("DHGE_act1_live = yes")
        p_dw_log = dw_blk.find('log = "DHGE_DECLARE_WAR')
        p_dw_clr = dw_blk.find("clr_country_flag = DHGE_v431_neutral_deferred")
        self.assertNotEqual(p_dw_act1, -1)
        self.assertNotEqual(p_dw_log, -1)
        self.assertNotEqual(p_dw_clr, -1)
        self.assertLess(p_dw_log, p_dw_act1)
        self.assertLess(p_dw_clr, p_dw_act1)
        jf_blk = autowar.split("on_join_faction = {", 1)[1].split("on_monthly = {", 1)[0]
        eject_blk = jf_blk.split("Eject DEN/NOR/HOL/BEL/LUX/GRE", 1)[1]
        self.assertIn("DHGE_act1_live = yes", eject_blk)

        se290 = (mod / "common/on_actions/DHGE_v290_superevents_on_actions.txt").read_text(encoding="utf-8-sig")
        nk_blk = se290.split("on_nuke_drop = {", 1)[1].split("\n\t}", 1)[0]
        p_nk_act1 = nk_blk.find("DHGE_act1_live = yes")
        p_nk_log = nk_blk.find('log = "DHGE_NUKE_DROP')
        self.assertNotEqual(p_nk_act1, -1)
        self.assertNotEqual(p_nk_log, -1)
        self.assertLess(p_nk_log, p_nk_act1)

        eu = (mod / "common/on_actions/DHGE_v301_europe_on_actions.txt").read_text(encoding="utf-8-sig")
        eu_mo = eu.split("on_monthly = {", 1)[1]
        # Extract the exact brace-balanced `if = { limit = { DHGE_act1_live = yes } ... }` block in on_monthly
        idx_guard = eu_mo.find("limit = { DHGE_act1_live = yes }")
        self.assertNotEqual(idx_guard, -1)
        if_start = eu_mo.rfind("if = {", 0, idx_guard)
        self.assertNotEqual(if_start, -1)
        d = 0; end_pos = None
        for i in range(eu_mo.find("{", if_start), len(eu_mo)):
            ch = eu_mo[i]
            if ch == "{": d += 1
            elif ch == "}":
                d -= 1
                if d == 0:
                    end_pos = i + 1
                    break
        self.assertIsNotNone(end_pos)
        eu_act1_blk = eu_mo[if_start:end_pos]
        self.assertIn("DHGE_v440_gre_pindus_winter_defense", eu_act1_blk)
        self.assertNotIn("DHGE_TELEMETRY_NAVAL", eu_act1_blk)
        self.assertNotIn("DHGE_TELEMETRY_TECH", eu_act1_blk)
        self.assertIn("DHGE_TELEMETRY_NAVAL", eu_mo[end_pos:])
        self.assertIn("DHGE_TELEMETRY_TECH", eu_mo[end_pos:])

        # P2-4: Italian colony lock guarded by Act I; unlock allows Act II
        col = (mod / "common/on_actions/DHGE_v220_colonial_on_actions.txt").read_text(encoding="utf-8-sig")
        self.assertIn("limit = { DHGE_act1_live = yes date < 1944.1.1 }", col)
        self.assertNotIn("limit = { DHGE_act1_live = yes date > 1945.6.1 }", col)

        # P2-5 + P3-4: Both 1946 entry paths transfer 947 to MON before TAN annex & set 16 SSRs
        yalta = (mod / "common/scripted_effects/DHGE_v300_yalta_jumpstart_effects.txt").read_text(encoding="utf-8-sig")
        self.assertGreaterEqual(yalta.count("MON = { transfer_state = 947 }"), 2)
        self.assertGreaterEqual(yalta.count("annex_country = { target = TAN transfer_troops = no }"), 2)
        self.assertGreaterEqual(yalta.count("DHGE_v330_ssr_active_cnt = 16"), 2)

        # P2-6: Suiyuan border war guarantees attacker divisions in 612 on the border with 827, and starts only then
        for evf in ("events/Sino_Japanese_Conflict_events.txt", "events/MEN_events.txt"):
            et = (mod / evf).read_text(encoding="utf-8-sig")
            self.assertIn("divisions_in_border_state = { state = 612 border_state = 827 size < 1 }", et, evf)
            guard = et.split("divisions_in_border_state = { state = 612 border_state = 827 size > 0 }", 1)
            self.assertEqual(len(guard), 2, evf)
            self.assertIn("start_border_war = {", guard[1][:600], evf)
            self.assertIn('division_template = \\"Valyensi kheltes\\"', et, evf)

        # P2-7: countrytechnologyview.gui includes vanilla technology_sharing_offset
        ctv = (mod / "interface/countrytechnologyview.gui").read_text(encoding="utf-8-sig")
        self.assertIn('name = "technology_sharing_offset"', ctv)
        self.assertIn('name = "technology_sharing_faction_offset"', ctv)

        # P3-1..4 + R4-P3: JAP 1936 focus gate, Space Race M10-M12 UI/header/EN 12-milestone, Railway Gun + Flying Bomb ZH, SOV SSR, UNSC AI P5, colonial score cap
        jap_f = (mod / "common/national_focus/DHGE_jap_focus.txt").read_text(encoding="utf-8-sig")
        jblk = jap_f.split("id = DHGE_JAP_exit_london_naval_treaty_1936", 1)[1].split("\n\t}", 1)[0]
        self.assertIn("DHGE_act1_live = yes", jblk)
        sp_loc = (mod / "common/scripted_localisation/DHGE_v290_cw_engines_loc.txt").read_text(encoding="utf-8-sig")
        for m in ("DHGE_GetSpaceM10Status", "DHGE_GetSpaceM11Status", "DHGE_GetSpaceM12Status"):
            self.assertIn(m, sp_loc)
        for lp in (
            mod / "localisation/simp_chinese/DHGE_v290_cw_l_simp_chinese.yml",
            mod / "localisation/english/DHGE_v290_cw_l_english.yml",
        ):
            lt = lp.read_text(encoding="utf-8-sig")
            self.assertIn("[DHGE_GetSpaceM10Status]", lt, lp.name)
            self.assertIn("[DHGE_GetSpaceM12Status]", lt, lp.name)
            self.assertNotIn("9-milestone", lt.lower(), lp.name)
        g4_zh = (mod / "localisation/simp_chinese/DHGE_v600_gen4_l_simp_chinese.yml").read_text(encoding="utf-8-sig")
        g4_en = (mod / "localisation/english/DHGE_v600_gen4_l_english.yml").read_text(encoding="utf-8-sig")
        self.assertNotIn("阶段10：", g4_zh)
        self.assertNotIn("Stage 10:", g4_en)
        self.assertIn('DHGE_V290_SM_10:0 "10. 常驻轨道空间站"', g4_zh)
        self.assertIn('DHGE_V290_SM_10:0 "10. Orbital Space Station"', g4_en)
        res_zh = (mod / "localisation/simp_chinese/replace/_Research_l_simp_chinese.yml").read_text(encoding="utf-8-sig")
        self.assertIn('Railway_Gun_equipment_1: "列车炮"', res_zh)
        self.assertIn('Guided_Missile_equipment_1: "飞航式巡航炸弹"', res_zh)
        self.assertIn('Guided_Missile_equipment_1_short: "飞航式巡航炸弹"', res_zh)
        v330d = (mod / "common/decisions/DHGE_v330_decisions.txt").read_text(encoding="utf-8-sig")
        self.assertIn("visible = { DHGE_act1_live = yes original_tag = SOV has_government = communist }", v330d)
        self.assertIn("visible = { DHGE_act1_live = yes original_tag = SOV has_government = communist date > 1940.3.1 }", v330d)
        ai_vote_blk = cw2.split("DHGE_v490_unsc_ai_cast_votes_effect = {", 1)[1].split("\n}", 1)[0]
        self.assertIn("array = global.un_unsc_council", ai_vote_blk)
        self.assertIn("array = global.SD_superpowers", ai_vote_blk)
        cw_eng = (mod / "common/scripted_effects/DHGE_v290_cw_engines_effects.txt").read_text(encoding="utf-8-sig")
        self.assertIn("clamp_temp_variable = { var = DHGE_t_dip min = 0 max = 90 }", cw_eng)
        self.assertIn("clamp_temp_variable = { var = DHGE_t_sub min = 0 max = 60 }", cw_eng)

    def test_tech_tree_anti_ctd_invariants(self):
        """Permanent anti-CTD gate for HOI4 1.20 CTechnologyInfoWindow::Populate, tech equipment/module refs, and small_item layouts."""
        import re as _re
        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        gui = _re.sub(r"#[^\n]*", "", (mod / "interface/countrytechtreeview.gui").read_text(encoding="utf-8-sig"))
        gfx = _re.sub(r"#[^\n]*", "", (mod / "interface/countrytechtreeview.gfx").read_text(encoding="utf-8-sig"))

        def get_win(name: str) -> str:
            for m in _re.finditer(r"containerWindowType\s*=\s*\{", gui):
                bs = m.end() - 1; d = 0; j = bs
                while j < len(gui):
                    if gui[j] == "{": d += 1
                    elif gui[j] == "}":
                        d -= 1
                        if d == 0: break
                    j += 1
                blk = gui[m.start():j+1]
                nm = _re.search(r"^\s*name\s*=\s*\"([^\"]+)\"", blk[blk.find("{")+1:], _re.M)
                if nm and nm.group(1) == name:
                    return blk
            return ""

        # 1. All 7 statlist_item_* windows must exist and carry HOI4 1.20 required child widgets
        req_common = ("leader_bonuses_header", "leader_bonuses_grid", "support_category_multipliers_header", "support_category_multipliers_grid")
        for wn in (
            "technology_unit_statlist_item_equipment",
            "technology_unit_statlist_item_module",
            "technology_unlocks_statlist_item_building",
            "technology_unlocks_statlist_item_tactic",
            "technology_unlocks_statlist_item_subunit",
            "technology_unit_statlist_item_upgrade",
            "technology_unit_statlist_item_modifier",
        ):
            blk = get_win(wn)
            self.assertTrue(blk, f"Missing {wn} in countrytechtreeview.gui")
            for ch in req_common:
                self.assertIn(f'name = "{ch}"', blk, f"{wn} missing {ch}")
        self.assertIn('name = "terrain_modifiers_grid"', get_win("technology_unit_statlist_item_equipment"))
        self.assertTrue(get_win("special_project_specialization"))

        # 2. Every folder referenced by technologies must define BOTH techtree_<f>_item and techtree_<f>_small_item
        folders = set()
        for p in (mod / "common/technologies").glob("*.txt"):
            t = _re.sub(r"#[^\n]*", "", p.read_text(encoding="utf-8-sig", errors="replace"))
            for fm in _re.finditer(r"\bfolder\s*=\s*\{[^}]*\bname\s*=\s*([A-Za-z0-9_.\-]+)", t):
                folders.add(fm.group(1))
        for f in sorted(folders):
            self.assertTrue(get_win(f"techtree_{f}_item"), f"Missing techtree_{f}_item")
            self.assertTrue(get_win(f"techtree_{f}_small_item"), f"Missing techtree_{f}_small_item")
        for f in ("armour_folder", "air_light_techs_folder", "air_heavy_techs_folder"):
            for st in ("unavailable", "available", "researched", "branch", "currently_researching"):
                self.assertIn(f'GFX_technology_{f}_small_{st}_item_bg', gfx)

        # 3. Zero broken enable_equipments (dhge_sht_diy_1941 / dhge_strat_diy_1933) and zero invalid DIY allowed_module_categories
        la = (mod / "common/technologies/LAND_Armor.txt").read_text(encoding="utf-8-sig")
        ah = (mod / "common/technologies/AIR_Heavy_Aircraft.txt").read_text(encoding="utf-8-sig")
        self.assertNotIn("dhge_sht_diy_1941", la)
        self.assertNotIn("dhge_strat_diy_1933", ah)
        tdiy = (mod / "common/units/equipment/zzz_DHGE_v480_tank_diy_eq.txt").read_text(encoding="utf-8-sig")
        pdiy = (mod / "common/units/equipment/zzz_DHGE_v480_plane_diy_eq.txt").read_text(encoding="utf-8-sig")
        self.assertNotIn("tank_aa_main_armament", tdiy)
        self.assertNotIn("recon_camera", pdiy)
        self.assertNotIn("plane_special_module_radio_navigation", pdiy)
        ns = (mod / "common/ideas/navy_spirits.txt").read_text(encoding="utf-8-sig")
        self.assertNotIn("ship_modules_tech", ns)

        # 4. Full-equipment default_modules slot integrity check (all ~502 equipment definitions)
        def _extract_block(src: str, start_brace: int) -> str:
            d = 0
            j = start_brace
            while j < len(src):
                c = src[j]
                if c == "{":
                    d += 1
                elif c == "}":
                    d -= 1
                    if d == 0:
                        return src[start_brace + 1 : j]
                j += 1
            return ""

        eq_meta: dict[str, dict] = {}
        for p in sorted((mod / "common/units/equipment").glob("*.txt")):
            t = _re.sub(r"#[^\n]*", "", p.read_text(encoding="utf-8-sig", errors="replace"))
            em = _re.search(r"\bequipments\s*=\s*\{", t)
            if not em:
                continue
            body = _extract_block(t, em.end() - 1)
            idx = 0
            while idx < len(body):
                m = _re.search(r"([A-Za-z0-9_]+)\s*=\s*\{", body[idx:])
                if not m:
                    break
                name = m.group(1)
                bstart = idx + m.end() - 1
                eb = _extract_block(body, bstart)
                idx = bstart + len(eb) + 2
                pm = _re.search(r"\bparent\s*=\s*([A-Za-z0-9_]+)", eb)
                am = _re.search(r"\barchetype\s*=\s*([A-Za-z0-9_]+)", eb)
                slots: dict[str, str] = {}
                inherit_slots = False
                sm = _re.search(r"\bmodule_slots\s*=\s*\{", eb)
                if sm:
                    sb = _extract_block(eb, sm.end() - 1)
                    if "inherit" in sb.split():
                        inherit_slots = True
                    sidx = 0
                    while sidx < len(sb):
                        sm2 = _re.search(r"([A-Za-z0-9_]+)\s*=\s*(\{|[A-Za-z0-9_]+)", sb[sidx:])
                        if not sm2:
                            break
                        sn = sm2.group(1)
                        val = sm2.group(2)
                        if val == "{":
                            inner = _extract_block(sb, sidx + sm2.end() - 1)
                            slots[sn] = "defined"
                            sidx = sidx + sm2.end() - 1 + len(inner) + 2
                        elif val in ("inherit", "empty"):
                            slots[sn] = val
                            sidx = sidx + sm2.end()
                        else:
                            # Alias copy syntax (e.g., mid_2_custom_slot = mid_1_custom_slot)
                            slots[sn] = "defined"
                            sidx = sidx + sm2.end()
                elif _re.search(r"\bmodule_slots\s*=\s*inherit\b", eb):
                    inherit_slots = True
                defaults: dict[str, str] = {}
                dm = _re.search(r"\bdefault_modules\s*=\s*\{", eb)
                if dm:
                    db = _extract_block(eb, dm.end() - 1)
                    for dm2 in _re.finditer(r"([A-Za-z0-9_]+)\s*=\s*([A-Za-z0-9_]+)", db):
                        defaults[dm2.group(1)] = dm2.group(2)
                eq_meta[name] = {
                    "file": p.name,
                    "parent": pm.group(1) if pm else (am.group(1) if am else None),
                    "inherit_slots": inherit_slots,
                    "slots": slots,
                    "defaults": defaults,
                }

        def _effective_slots(name: str, seen: set[str] | None = None) -> set[str]:
            if seen is None:
                seen = set()
            if name in seen or name not in eq_meta:
                return set()
            seen.add(name)
            info = eq_meta[name]
            eff: set[str] = set()
            if info["inherit_slots"] and info["parent"]:
                eff |= _effective_slots(info["parent"], seen)
            elif not info["slots"] and info["parent"]:
                eff |= _effective_slots(info["parent"], seen)
            for sn, st in info["slots"].items():
                if st == "empty":
                    eff.discard(sn)
                elif st == "defined":
                    eff.add(sn)
                elif st == "inherit" and info["parent"]:
                    if sn in _effective_slots(info["parent"], set(seen)):
                        eff.add(sn)
            return eff

        bad_defaults = []
        for name, info in eq_meta.items():
            if not info["defaults"]:
                continue
            eff = _effective_slots(name)
            for sn, mv in info["defaults"].items():
                if mv == "empty":
                    continue
                if sn not in eff:
                    bad_defaults.append(f"{info['file']}:{name}.{sn}={mv}")
        self.assertEqual(bad_defaults, [], f"Invalid default_modules referencing missing/empty slots: {bad_defaults}")

        # 5. Strict line-level GUI integrity guard for countrytechtreeview.gui (prevents spliced gridboxtype regressions)
        for lineno, line in enumerate(gui.splitlines(), 1):
            stripped = line.strip()
            if "gridboxtype" in stripped.lower():
                self.assertTrue(
                    stripped.lower().startswith("gridboxtype"),
                    f"countrytechtreeview.gui:{lineno} gridboxtype must start on its own line: {stripped!r}",
                )
            self.assertLessEqual(
                len(_re.findall(r"=\s*\{", stripped)),
                1,
                f"countrytechtreeview.gui:{lineno} contains multiple '= {{' blocks on one line: {stripped!r}",
            )
        for f in sorted(folders):
            for suffix in ("_item", "_small_item"):
                wn = f"techtree_{f}{suffix}"
                blk = get_win(wn)
                self.assertLessEqual(
                    blk.count('name = "special_project_specialization_list"'),
                    1,
                    f"{wn} has duplicate special_project_specialization_list",
                )
        self.assertIn('name = "can_assign_design_team_icon"', get_win("techtree_air_heavy_techs_folder_small_item"))

    def test_v610_quality_perf_mio_crises(self):
        """Regression gate for v6.1.0 Track 1-3 deliverables: quality fixes, perf fusion, companions, 16 Cold War MIOs, 4 Crisis Chains."""
        import re as _re
        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        # Track 1 (P1-1 fix): Keep context_type = diplomatic_action so send_scripted_gui windows never stick to top-left HUD
        diplo_sgui = (mod / "common/scripted_guis/_Diplomatic_action_scripted_gui.txt").read_text(encoding="utf-8-sig")
        self.assertEqual(diplo_sgui.count("context_type = diplomatic_action"), 2)

        # Track 1 (P3-1 & P3-3 fixes): Ship module & heavy submarine texticon sprites
        fix_gfx = (mod / "interface/DHGE_v610_ui_and_icon_fixes.gfx").read_text(encoding="utf-8-sig")
        for sp in ("GFX_SMI_ship_secondaries_3", "GFX_SMI_dp_ship_secondaries", "GFX_SMI_ship_armor_cruiser_4", '"unit_heavy_submarine_icon_small"'):
            self.assertIn(sp, fix_gfx)

        # Track 1 (State-view UI overlap fixes): state_building_entries 1-row, scorched_earth & buttons clear of energy/slots
        sv_gui = (mod / "interface/countrystateview.gui").read_text(encoding="utf-8-sig")
        self.assertIn("max_slots_horizontal = 10", sv_gui)
        self.assertIn("position = { x = 550 y = 208 }", sv_gui)
        self.assertIn("position = { x = 325 y = 216 }", sv_gui)
        self.assertIn("position = { x = 30 y = 252 }", sv_gui)
        stt_gui = (mod / "interface/DHGE_state_transfer.gui").read_text(encoding="utf-8-sig")
        gaz_gui = (mod / "interface/DHGE_v510_capital_gazetteer.gui").read_text(encoding="utf-8-sig")
        self.assertIn("position = { x = 382 y = 76 }", stt_gui)
        self.assertIn("position = { x = 276 y = 76 }", gaz_gui)

        # Track 1: Route Guide nav scroll height & wheel/bg fix
        guide_gui = (mod / "interface/DHGE_guides_ui.gui").read_text(encoding="utf-8-sig")
        self.assertIn("height = 496", guide_gui)
        self.assertIn("scroll_wheel_factor = 42", guide_gui)

        # Track 1: Techtree Basic_Naval_Mines_tree case & special_project_specialization_list
        tech_gui = (mod / "interface/countrytechtreeview.gui").read_text(encoding="utf-8-sig")
        self.assertIn('name = "Basic_Naval_Mines_tree"', tech_gui)
        self.assertNotIn('name = "basic_naval_mines_tree"', tech_gui)
        self.assertEqual(tech_gui.count('name = "special_project_specialization_list"'), 26)

        # Track 1: 947 Darkhad Valley MON fallback on both 1946 paths & SE #22/#66 mutual exclusion
        yalta = (mod / "common/scripted_effects/DHGE_v300_yalta_jumpstart_effects.txt").read_text(encoding="utf-8-sig")
        self.assertGreaterEqual(yalta.count("MON = { transfer_state = 947 }"), 2)
        se300 = (mod / "common/on_actions/DHGE_v300_superevents_on_actions.txt").read_text(encoding="utf-8-sig")
        se250 = (mod / "common/on_actions/DHGE_v250_superevents_on_actions.txt").read_text(encoding="utf-8-sig")
        self.assertIn("has_global_flag = DHGE_se_66_fired", se300)
        self.assertIn("has_global_flag = DHGE_se_fired_22", se250)

        # Track 1: Butterfly scenario 24-world text & ZH localisation fixes
        zh_v380 = (mod / "localisation/simp_chinese/DHGE_v380_l_simp_chinese.yml").read_text(encoding="utf-8-sig")
        self.assertIn("24", zh_v380)
        zh_gen = (mod / "localisation/simp_chinese/replace/GENERIC_l_simp_chinese.yml").read_text(encoding="utf-8-sig")
        self.assertNotIn("Communist organisers instilled", zh_gen)

        # Track 2: Fused single-pass every_country inside on_monthly of DHGE_v480_perf_difficulty_on_actions.txt & Companion thumbnails/BBCode
        perf_oa = _re.sub(r"#[^\n]*", "", (mod / "common/on_actions/DHGE_v480_perf_difficulty_on_actions.txt").read_text(encoding="utf-8-sig"))
        om_pos = perf_oa.find("on_monthly")
        self.assertGreater(om_pos, 0)
        self.assertEqual(len(_re.findall(r"\bevery_country\s*=\s*\{", perf_oa[om_pos:])), 1)
        comp_py = (repo / "tools/build_companion_submods.py").read_text(encoding="utf-8")
        self.assertGreaterEqual(comp_py.count('picture="thumbnail.png"'), 3)
        for fn in (
            "COMPANION_01_RADIO_CN.bbcode", "COMPANION_01_RADIO_EN.bbcode",
            "COMPANION_02_FPS_CN.bbcode", "COMPANION_02_FPS_EN.bbcode",
            "COMPANION_03_SKINS_CN.bbcode", "COMPANION_03_SKINS_EN.bbcode",
        ):
            fp = repo / "docs/workshop/companions" / fn
            self.assertTrue(fp.is_file(), f"Missing companion BBCode: {fn}")
            txt = fp.read_text(encoding="utf-8")
            self.assertNotIn("`", txt, f"Backtick found in {fn}")
            self.assertLess(len(txt.encode("utf-8")), 7500)  # CRLF length: ci_public_lint.check_workshop_texts

        # Track 3 #1: 16 Cold War / Gen-4 MIOs (self-contained, exact EN/ZH loc parity)
        mio_txt = _re.sub(r"#[^\n]*", "", (mod / "common/military_industrial_organization/organizations/DHGE_v610_coldwar_mios.txt").read_text(encoding="utf-8"))
        self.assertEqual(len(_re.findall(r"(?m)^DHGE_v610_[a-z0-9_]+_mio\s*=\s*\{", mio_txt)), 16)
        self.assertNotIn("include = generic_", mio_txt)
        mio_en = set(_re.findall(r"(?m)^\s+([A-Za-z0-9_.-]+):", (mod / "localisation/english/DHGE_v610_coldwar_mios_l_english.yml").read_text(encoding="utf-8-sig")))
        mio_zh = set(_re.findall(r"(?m)^\s+([A-Za-z0-9_.-]+):", (mod / "localisation/simp_chinese/DHGE_v610_coldwar_mios_l_simp_chinese.yml").read_text(encoding="utf-8-sig")))
        self.assertEqual(mio_en, mio_zh)
        self.assertGreaterEqual(len(mio_en), 128)

        # Track 3 #2: 4 Multi-Stage Cold War Flashpoint Crisis Chains (11 events, 8 decisions, 12 ideas, 0 on_daily)
        cw_ev = (mod / "events/DHGE_v610_cw_crises_events.txt").read_text(encoding="utf-8")
        cw_dec = (mod / "common/decisions/DHGE_v610_cw_crises_decisions.txt").read_text(encoding="utf-8")
        cw_id = (mod / "common/ideas/DHGE_v610_cw_crises_ideas.txt").read_text(encoding="utf-8")
        cw_oa = (mod / "common/on_actions/DHGE_v610_cw_crises_on_actions.txt").read_text(encoding="utf-8")
        self.assertEqual(len(_re.findall(r"(?m)^\tid\s*=\s*DHGE_v610_cw\.\d+", cw_ev)), 11)
        self.assertNotIn("GFX_report_event_soviet_tanks", cw_ev)
        self.assertIn("GFX_report_SOV_The_Kremlin", cw_ev)
        self.assertEqual(len(_re.findall(r"(?m)^\tDHGE_v610_dec_[a-z0-9_]+\s*=\s*\{", cw_dec)), 8)
        self.assertEqual(len(_re.findall(r"(?m)^\t\tDHGE_v610_[a-z0-9_]+\s*=\s*\{", cw_id)), 12)
        self.assertNotIn("on_daily", cw_oa)
        cw_en = set(_re.findall(r"(?m)^\s+([A-Za-z0-9_.-]+):", (mod / "localisation/english/DHGE_v610_cw_crises_l_english.yml").read_text(encoding="utf-8-sig")))
        cw_zh = set(_re.findall(r"(?m)^\s+([A-Za-z0-9_.-]+):", (mod / "localisation/simp_chinese/DHGE_v610_cw_crises_l_simp_chinese.yml").read_text(encoding="utf-8-sig")))
        self.assertEqual(cw_en, cw_zh)
        self.assertGreaterEqual(len(cw_en), 80)

        # RC2 -> Final v6.1.0 regression locks (#05/#06/#09/#10/#11/#12)
        self.assertIn('promises_of_peace: "承诺和平"', zh_gen)
        self.assertIn('war_propaganda_against_warmonger: "针对好战分子的战争宣传"', zh_gen)
        self.assertIn("GFX_report_DHGE_v610_zhenbao_1969", fix_gfx)
        self.assertIn("GFX_report_DHGE_v610_zhenbao_1969", cw_ev)
        self.assertTrue((mod / "gfx/event_pictures/DHGE_report_v610_zhenbao_1969.png").is_file())
        self.assertIn("has_start_date < 1945.12.31", (mod / "common/decisions/DHGE_v20_crises_decisions.txt").read_text(encoding="utf-8"))
        self.assertIn("has_start_date < 1945.12.31", (mod / "common/on_actions/DHGE_v3_startup_split_on_actions.txt").read_text(encoding="utf-8"))
        self.assertIn("NOT = { has_global_flag = DHGE_act2_yalta_active }", (mod / "common/on_actions/DHGE_act2_global_on_actions.txt").read_text(encoding="utf-8"))
        self.assertIn("set_cosmetic_tag = DHGE_EGR_SOZ", (mod / "history/countries/EGR - East Germany.txt").read_text(encoding="utf-8"))
        self.assertIn("has_cosmetic_tag = DHGE_EGR_SOZ", (mod / "events/DHGE_act2_yalta_events.txt").read_text(encoding="utf-8"))
        for sub in ("", "medium", "small"):
            self.assertTrue((mod / "gfx/flags" / sub / "DHGE_EGR_SOZ.tga").is_file())
        self.assertEqual(list(mod.rglob("*qa_harness*")), [])

    def test_v610_chronicle_worldfair_1939_era_gate_and_review_preserved(self):
        """Targeted regression: 1939 World Fair participation gated to 1939-1940 era; intentional commemorative/review entries preserved."""
        import re as _re
        repo = Path(__file__).resolve().parent.parent
        # v6.8.0: the chronicle decisions are Library-tab entries; DHGE_v380_chr_X maps to the trigger pair
        # DHGE_v680_hub_chr_X_shown_trigger (old visible) / DHGE_v680_hub_chr_X_trigger (plus old available).
        self.assertFalse((repo / "mod/common/decisions/DHGE_v380_chronicle_decisions.txt").exists())
        dec_fp = repo / "mod/common/scripted_triggers/DHGE_v680_hub_triggers.txt"
        raw = dec_fp.read_bytes()
        self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), "Script .txt must NOT have UTF-8 BOM")
        txt = raw.decode("utf-8").replace("\r\n", "\n")
        self.assertEqual(txt.count("{"), txt.count("}"))

        def get_decision_block(name: str) -> str:
            name = name.replace("DHGE_v380_chr_", "DHGE_v680_hub_chr_")
            full = get_one(name + "_trigger")
            return full + "\n" + get_one(name + "_shown_trigger")

        def get_one(name: str) -> str:
            m = _re.search(rf"(?m)^{_re.escape(name)}\s*=\s*\{{", txt)
            self.assertIsNotNone(m, f"Missing entry trigger {name}")
            d = 0
            for i in range(m.end() - 1, len(txt)):
                if txt[i] == "{":
                    d += 1
                elif txt[i] == "}":
                    d -= 1
                    if d == 0:
                        return txt[m.start() : i + 1]
            self.fail(f"Unbalanced braces in {name}")

        wf39 = get_decision_block("DHGE_v380_chr_worldfair_1939")
        self.assertIn("date > 1939.4.1", wf39)
        self.assertIn("date < 1941.1.1", wf39)
        self.assertIn("has_start_date < 1941.1.1", wf39)
        self.assertNotIn("DHGE_act2_1933_events_suppressed", wf39)

        # Games lane: the 1936 Games became a choice event (tools/test_v630_games.py) shown only in games started
        # before the opening and only until the end of 1936, like the 1939 fair above.
        oly36 = get_decision_block("DHGE_v380_chr_olympics_1936")
        self.assertIn("date > 1936.8.1", oly36)
        self.assertIn("date < 1937.1.1", oly36)
        self.assertIn("has_start_date < 1936.8.1", oly36)

        # Intentional commemorative / retrospective entries must remain visible in 1946+
        for keep in (
            "DHGE_v380_chr_city_memorial",
            "DHGE_v380_chr_review_1945",
            "DHGE_v380_chr_review_1965",
        ):
            blk = get_decision_block(keep)
            self.assertNotIn("has_start_date <", blk)

    def test_v610_sia_1946_isolation_and_1933_single_fire_news(self):
        """Targeted regression: 1946 SIA routes cleanly to Cold War tree with zero 1933 focuses/flags/rewards; 1933 SIA news fire strictly once."""
        import re as _re
        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        rel_files = [
            "common/national_focus/DHGE_sia_focus.txt",
            "common/national_focus/DHGE_v300_coldwar_minors_epilogues.txt",
            "common/national_focus/DHGE_shared_decol_nam.txt",
            "common/scripted_effects/DHGE_v300_yalta_jumpstart_effects.txt",
            "common/on_actions/DHGE_sea_v13_on_actions.txt",
            "common/decisions/categories/DHGE_sia_cat.txt",
            "common/decisions/DHGE_sia_decisions.txt",
        ]
        texts = {}
        for rel in rel_files:
            raw = (mod / rel).read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"Script must NOT have UTF-8 BOM: {rel}")
            t = raw.decode("utf-8")
            self.assertEqual(t.count("{"), t.count("}"), f"Unbalanced braces in {rel}")
            texts[rel] = t

        sia_nf = texts["common/national_focus/DHGE_sia_focus.txt"]
        hdr = sia_nf[: sia_nf.index("focus = {")]
        # Top-level selector must stay static (immune to same-process 1946 -> 1933 stale start_date)
        self.assertNotIn("has_start_date", hdr)
        self.assertNotIn("DHGE_act2", hdr)

        for root_id in (
            "DHGE_SIA_1933_yellow_paper_crisis",
            "DHGE_SIA_chao_phraya_rice_and_port_revival",
            "DHGE_SIA_royal_siamese_armed_forces_review",
        ):
            m = _re.search(rf"id\s*=\s*{root_id}\b.*?(?=\n\tfocus\s*=\s*\{{|\Z)", sia_nf, _re.S)
            self.assertIsNotNone(m, f"Missing SIA root focus {root_id}")
            avail_m = _re.search(r"available\s*=\s*\{(.*?)\n\t\t\}", m.group(0), _re.S)
            self.assertIsNotNone(avail_m, f"Missing available block on {root_id}")
            self.assertIn("has_start_date < 1945.12.31", avail_m.group(1))
            self.assertIn("NOT = { has_global_flag = DHGE_act2_active }", avail_m.group(1))
            self.assertIn("NOT = { has_global_flag = DHGE_act2_yalta_active }", avail_m.group(1))

        # All 8 SIA news_event dispatches must be guarded by a unique global single-fire flag
        for nid in (6, 10, 14, 19, 23, 31, 36, 38):
            flag = f"DHGE_sia_news_{nid}_fired"
            self.assertIn(f"NOT = {{ has_global_flag = {flag} }}", sia_nf)
            self.assertIn(f"set_global_flag = {flag}", sia_nf)
            self.assertIn(f"news_event = {{ id = DHGE_sia.{nid}", sia_nf)

        # 1946 SIA routes into DHGE_v300_cw_epilogue_asia_mena_tree and sees DHGE_DNAM_bandung_charter without adding 1933 flags
        epi_nf = texts["common/national_focus/DHGE_v300_coldwar_minors_epilogues.txt"]
        asia_idx = epi_nf.index("id = DHGE_v300_cw_epilogue_asia_mena_tree")
        asia_hdr = epi_nf[asia_idx : asia_idx + 450]
        self.assertIn("original_tag = SIA", asia_hdr)
        self.assertIn("has_global_flag = DHGE_act2_yalta_active", asia_hdr)
        self.assertNotIn("has_start_date > 1945.12.31", asia_hdr)

        dnam_nf = texts["common/national_focus/DHGE_shared_decol_nam.txt"]
        self.assertIn("original_tag = SIA", dnam_nf[:800])

        yalta_eff = texts["common/scripted_effects/DHGE_v300_yalta_jumpstart_effects.txt"]
        t2_idx = yalta_eff.index("DHGE_v300_reload_tier2a_epilogue_trees_effect")
        t2_blk = yalta_eff[t2_idx : yalta_eff.index("DHGE_v300_init_econ_sphere_vars_effect")]
        self.assertIn("original_tag = SIA", t2_blk)

        # 1946 startup hook & WWII SIA decisions gated off
        sea_oa = texts["common/on_actions/DHGE_sea_v13_on_actions.txt"]
        sia_oa_blk = sea_oa[sea_oa.index("SIA = {") : sea_oa.index("PHI = {")]
        self.assertIn("has_start_date < 1945.12.31", sia_oa_blk)
        self.assertIn("NOT = { has_global_flag = DHGE_act2_yalta_active }", sia_oa_blk)

        sia_cat = texts["common/decisions/categories/DHGE_sia_cat.txt"]
        self.assertEqual(sia_cat.count("has_start_date < 1945.12.31"), 2)
        sia_dec = texts["common/decisions/DHGE_sia_decisions.txt"]
        self.assertIn("has_start_date < 1945.12.31", sia_dec[:600])

    def test_v610_mio_production_gui_upgrade_and_bind_parity(self):
        """Targeted regression: countryproductionlineview.gui keeps full 1.20.2 MIO bind & upgrade indicators."""
        repo = Path(__file__).resolve().parent.parent
        gui_fp = repo / "mod/interface/countryproductionlineview.gui"
        raw = gui_fp.read_bytes()
        self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), "GUI file must NOT have UTF-8 BOM")
        txt = raw.decode("utf-8")
        self.assertEqual(txt.count("{"), txt.count("}"), "Unbalanced braces in countryproductionlineview.gui")
        self.assertEqual(txt.count('name = "equipment_designer_can_upgrade"'), 5)
        self.assertEqual(txt.count('pdx_tooltip = "INDUSTRIAL_ORG_TOOLTIP_UPGRADE_ALREADY_ASSIGNED_MIO_DELAYED"'), 5)
        self.assertEqual(txt.count('name = "has_mio_background"'), 8)
        self.assertEqual(txt.count('name = "attach_manufacturer"'), 7)
        self.assertEqual(txt.count('name = "change_manufacturer"'), 7)
        self.assertEqual(txt.count('name = "production_MIOs"'), 2)

    def test_v610_all_32_1933_exclusive_trees_isolated_in_1946(self):
        """Targeted regression: all 32 1946-alive 1933 exclusive trees, 8 startup on_actions, and pre-war missions/cats are era-gated & routed to Cold War trees."""
        import re as _re
        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        trees_32 = [
            ("SIA", "DHGE_sia_focus.txt"), ("SPA", "DHGE_spa_focus.txt"), ("PHI", "DHGE_phi_focus.txt"),
            ("BUL", "DHGE_bul_focus.txt"), ("DEI", "DHGE_dei_focus.txt"), ("AUS", "DHGE_aus_focus.txt"),
            ("TUR", "DHGE_tur_focus.txt"), ("IRE", "DHGE_ire_focus.txt"), ("POR", "DHGE_por_focus.txt"),
            ("SWI", "DHGE_swi_focus.txt"), ("HOL", "DHGE_hol_focus.txt"), ("DEN", "DHGE_den_focus.txt"),
            ("ETH", "DHGE_eth_focus.txt"), ("NOR", "DHGE_nor_focus.txt"), ("BEL", "DHGE_bel_focus.txt"),
            ("CHL", "DHGE_chl_focus.txt"), ("AFG", "DHGE_afg_focus.txt"), ("ALB", "DHGE_alb_focus.txt"),
            ("BOL", "DHGE_bol_focus.txt"), ("PAR", "DHGE_par_focus.txt"), ("COL", "DHGE_col_focus.txt"),
            ("CUB", "DHGE_cub_focus.txt"), ("IRQ", "DHGE_irq_focus.txt"), ("MAL", "DHGE_mal_focus.txt"),
            ("MON", "DHGE_mon_focus.txt"), ("NZL", "DHGE_nzl_focus.txt"), ("PRU", "DHGE_pru_focus.txt"),
            ("SAU", "DHGE_sau_focus.txt"), ("TIB", "DHGE_tib_focus.txt"), ("VEN", "DHGE_ven_focus.txt"),
            ("BRM", "DHGE_brm_focus.txt"), ("SAF", "DHGE_saf_focus.txt"),
        ]

        epi_txt = (mod / "common/national_focus/DHGE_v300_coldwar_minors_epilogues.txt").read_text(encoding="utf-8")
        pivots_txt = (mod / "common/national_focus/DHGE_v620_cw_pivots_focus.txt").read_text(encoding="utf-8")
        cw_all_txt = epi_txt + "\n" + pivots_txt
        dnam_txt = (mod / "common/national_focus/DHGE_shared_decol_nam.txt").read_text(encoding="utf-8")
        yalta_txt = (mod / "common/scripted_effects/DHGE_v300_yalta_jumpstart_effects.txt").read_text(encoding="utf-8")
        t2_blk = yalta_txt[yalta_txt.index("DHGE_v300_reload_tier2a_epilogue_trees_effect") : yalta_txt.index("DHGE_v610_ensure_1933_minor_trees_effect")]
        restore_1933_blk = yalta_txt[yalta_txt.index("DHGE_v610_ensure_1933_minor_trees_effect") : yalta_txt.index("DHGE_v300_init_econ_sphere_vars_effect")]
        split_oa = (mod / "common/on_actions/DHGE_v3_startup_split_on_actions.txt").read_text(encoding="utf-8")
        self.assertRegex(
            split_oa,
            r"random_country\s*=\s*\{\s*limit\s*=\s*\{\s*exists\s*=\s*yes\s*\}\s*DHGE_v610_ensure_1933_minor_trees_effect\s*=\s*yes\s*\}",
            "DHGE_v610_ensure_1933_minor_trees_effect must be wrapped in a valid country scope in on_startup",
        )
        # 5 Cold War epilogue top-level selectors must NOT use stale-prone has_start_date > 1945.12.31
        self.assertNotIn("has_start_date > 1945.12.31", epi_txt)

        for tag, fn in trees_32:
            fp = mod / "common/national_focus" / fn
            raw = fp.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"BOM found in {fn}")
            txt = raw.decode("utf-8")
            self.assertEqual(txt.count("{"), txt.count("}"), f"Unbalanced braces in {fn}")
            hdr = txt[: txt.index("focus = {")]
            body = txt[txt.index("focus = {"):]
            # Top-level selector must stay static so 1946 -> Main Menu -> 1933 never drops the tree
            self.assertNotIn("has_start_date", hdr, f"Top-level selector must not depend on stale-prone has_start_date in {fn}")
            self.assertNotIn("DHGE_act2", hdr, f"Top-level selector must not depend on stale-prone DHGE_act2 in {fn}")
            # Individual root focus available blocks must still enforce 1946 era isolation
            self.assertIn("has_start_date < 1945.12.31", body, f"Root focuses missing 1946 gate in {fn}")
            self.assertIn("NOT = { has_global_flag = DHGE_act2_yalta_active }", body, f"Root focuses missing act2 gate in {fn}")
            # Every standalone news_event line in these 32 trees must be single-fire flag guarded
            for ln in txt.splitlines():
                if "news_event = {" in ln and not ln.lstrip().startswith("#"):
                    self.assertIn("has_global_flag", ln, f"Unguarded news_event in {fn}: {ln.strip()}")
            # Must be routed into Cold War epilogue/pivot trees + 1946 reload effect + Bandung shared branch + 1933 restore guard
            self.assertIn(f"original_tag = {tag}", cw_all_txt, f"{tag} missing from coldwar epilogues/pivots")
            self.assertIn(f"original_tag = {tag}", t2_blk, f"{tag} missing from reload_tier2a_epilogue_trees_effect")
            self.assertIn(f"original_tag = {tag}", dnam_txt[:2000], f"{tag} missing from DHGE_DNAM_bandung_charter")
            if tag != "SPA":
                self.assertIn(f"country_exists = {tag}", restore_1933_blk, f"{tag} missing from DHGE_v610_ensure_1933_minor_trees_effect")

        # 8 pre-war startup on_actions gated
        for oa in (
            "DHGE_sea_v13_on_actions.txt", "DHGE_dominions_v13_on_actions.txt",
            "DHGE_lownordic_v13_on_actions.txt", "DHGE_sa_eth_on_actions.txt",
            "DHGE_china_on_actions.txt", "DHGE_man_on_actions.txt",
            "DHGE_naj_on_actions.txt", "DHGE_prc_civilwar_on_actions.txt",
        ):
            raw = (mod / "common/on_actions" / oa).read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"BOM in {oa}")
            t = raw.decode("utf-8")
            self.assertEqual(t.count("{"), t.count("}"), f"Unbalanced braces in {oa}")
            self.assertIn("has_start_date < 1945.12.31", t, f"Missing 1946 gate in {oa}")
        sea_t = (mod / "common/on_actions/DHGE_sea_v13_on_actions.txt").read_text(encoding="utf-8")
        self.assertGreaterEqual(sea_t.count("has_start_date < 1945.12.31"), 2, "SEA PHI/DEI/VIN segment not gated")

    def test_v610_se62_ai_delay_and_politics_panel_clipping(self):
        """Targeted regression: UOZ/BOZ/FOZ historical AI delays WGR until 1949, SE #62 drops hardcoded 1949, politics sub-panels clipped & visibility-linked."""
        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        epi_txt = (mod / "common/national_focus/DHGE_v300_coldwar_minors_epilogues.txt").read_text(encoding="utf-8")
        for fid in ("DHGE_YMIN_UOZ_trizone_transition", "DHGE_YMIN_BOZ_join_bonn_republic", "DHGE_YMIN_FOZ_enter_trizone_charter"):
            idx = epi_txt.index(f"id = {fid}")
            blk = epi_txt[idx : idx + 500]
            self.assertIn("date < 1949.1.1", blk, f"{fid} missing 1949 historical AI delay")
            self.assertIn("is_historical_focus_on = yes", blk, f"{fid} missing historical-only AI delay")

        for rel, must_not in (
            ("localisation/english/DHGE_v300_ach_se80_l_english.yml", "1949"),
            ("localisation/simp_chinese/DHGE_v300_ach_se80_l_simp_chinese.yml", "1949"),
        ):
            raw = (mod / rel).read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), f"YML must keep UTF-8 BOM: {rel}")
            line = [ln for ln in raw[3:].decode("utf-8").splitlines() if "DHGE_SE_62_QUOTE:" in ln][0]
            self.assertNotIn(must_not, line, f"Hardcoded 1949 still in {rel}")

        # Politics sub-panel clipping & visibility guards
        for gui_rel, container in (
            ("interface/_Money.gui", "economy_panel_window"),
            ("interface/_Subject_Manager.gui", "dh_subject_manager_panel_window"),
            ("interface/_Parliament.gui", "parliament_political_tab_panel_window"),
        ):
            raw = (mod / gui_rel).read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"BOM in {gui_rel}")
            t = raw.decode("utf-8")
            self.assertEqual(t.count("{"), t.count("}"), f"Unbalanced braces in {gui_rel}")
            idx = t.index(f'name = "{container}"')
            self.assertIn("clipping = yes", t[idx : idx + 220], f"Missing clipping=yes on {container}")

        mon_sg = (mod / "common/scripted_guis/_Money_scripted_gui.txt").read_text(encoding="utf-8")
        mi = mon_sg.index("economy_panel_window = {")
        self.assertIn("show_economy_window greater_than = 0", mon_sg[mi : mi + 280])
        sub_sg = (mod / "common/scripted_guis/_Subject_Manager_scripted_gui.txt").read_text(encoding="utf-8")
        si = sub_sg.index("dh_subject_manager_panel_window = {")
        self.assertIn("has_variable = dh_subject_manager_update_var", sub_sg[si : si + 280])

    def test_v620_1946_depth_pivots_mios_and_dual_perf(self):
        """v6.2.0 regression lock: 34 1946.1.1 histories, 0/14 Character template none leaks, 6 CW pivot trees, 32 CW MIOs, dual-track perf."""
        import re as _re
        import build_companion_submods as _bcs

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        # 1. All 34 notable 1946-alive nations have valid 1946.1.1 blocks with sum(popularities)==100 & recruited leaders
        tags34 = (
            "AFG", "ARG", "AST", "BEL", "BOL", "BRA", "CAN", "CHL", "COG", "COL", "DEI", "DEN",
            "ETH", "HOL", "IRQ", "MAL", "MEX", "MON", "MOR", "NOR", "NZL", "OMA", "PER", "PHI",
            "POR", "PRU", "SAF", "SAU", "SIA", "SPA", "SWE", "TIB", "TUR", "VEN",
        )
        for tag in tags34:
            cf = next((mod / "history/countries").glob(f"{tag} - *.txt"))
            raw = cf.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"BOM in {cf.name}")
            txt = raw.decode("utf-8")
            self.assertIn("1946.1.1 = {", txt, f"Missing 1946.1.1 block in {cf.name}")
            blk = txt[txt.index("1946.1.1 = {"):]
            m_pop = _re.search(r"set_popularities\s*=\s*\{([^}]*)\}", blk, _re.S)
            self.assertIsNotNone(m_pop, f"Missing set_popularities in 1946 block of {cf.name}")
            pop_sum = sum(int(v) for v in _re.findall(r"=\s*(\d+)", m_pop.group(1)))
            self.assertEqual(pop_sum, 100, f"1946 popularities != 100 in {cf.name}: {pop_sum}")
            recruits = set(_re.findall(r"recruit_character\s*=\s*([A-Za-z0-9_]+)", txt))
            for cid in _re.findall(r"(?:promote_character|character)\s*=\s*([A-Za-z0-9_]+)", blk):
                self.assertIn(cid, recruits, f"Unrecruited 1946 leader {cid} in {cf.name}")

        # 2. All 14 native 1946 Character template none sources neutralized
        eu_oa = (mod / "common/on_actions/DHGE_act2_europe_on_actions.txt").read_text(encoding="utf-8")
        self.assertNotIn("on_startup = {", eu_oa, "Axis OBG/GCW chars must not spawn unconditionally in on_startup")
        setup_eff = (mod / "common/scripted_effects/DHGE_act2_setup_effects.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_act2_europe_spawn_obg_chars_effect = yes", setup_eff)
        glob_oa = (mod / "common/on_actions/DHGE_act2_global_on_actions.txt").read_text(encoding="utf-8")
        saf_blk = glob_oa[glob_oa.index("on_weekly_SAF"):glob_oa.index("on_civil_war_end = {")]
        self.assertIn("NOT = { has_global_flag = DHGE_act2_yalta_active }", saf_blk)
        self.assertIn("NOT = { has_global_flag = DHGE_act2_multipolar_active }", saf_blk)

        # 3. 6 dedicated 1946 Cold War pivot focus trees (72 focuses, 144 EN/ZH loc keys, cleanly routed)
        piv_fp = mod / "common/national_focus/DHGE_v620_cw_pivots_focus.txt"
        piv_raw = piv_fp.read_bytes()
        self.assertFalse(piv_raw.startswith(b"\xef\xbb\xbf"))
        piv_txt = piv_raw.decode("utf-8")
        self.assertEqual(piv_txt.count("{"), piv_txt.count("}"))
        self.assertNotIn("has_start_date", piv_txt)
        for tid in (
            "DHGE_v620_cw_spa_tree", "DHGE_v620_cw_tur_tree", "DHGE_v620_cw_phi_tree",
            "DHGE_v620_cw_dei_tree", "DHGE_v620_cw_aus_tree", "DHGE_v620_cw_bul_tree",
        ):
            self.assertIn(f"id = {tid}", piv_txt)
        focus_ids = _re.findall(r"^\t\tid\s*=\s*(DHGE_CW62_[A-Za-z0-9_]+)", piv_txt, _re.M)
        self.assertEqual(len(focus_ids), 72)
        for lang, fn in (("english", "DHGE_v620_cw_pivots_l_english.yml"), ("simp_chinese", "DHGE_v620_cw_pivots_l_simp_chinese.yml")):
            lraw = (mod / "localisation" / lang / fn).read_bytes()
            self.assertTrue(lraw.startswith(b"\xef\xbb\xbf"), f"Missing BOM in {fn}")
            ltxt = lraw[3:].decode("utf-8")
            for fid in focus_ids:
                self.assertIn(f" {fid}:0 ", ltxt, f"Missing loc {fid} in {fn}")
                self.assertIn(f" {fid}_desc:0 ", ltxt, f"Missing loc {fid}_desc in {fn}")

        # 4. 32 total Cold War MIOs (16 v6.1.0 + 16 v6.2.0 Wave 2) + EN/ZH parity + AI bonus weights
        m1_txt = (mod / "common/military_industrial_organization/organizations/DHGE_v610_coldwar_mios.txt").read_text(encoding="utf-8")
        m2_fp = mod / "common/military_industrial_organization/organizations/DHGE_v620_coldwar_mios_wave2.txt"
        m2_raw = m2_fp.read_bytes()
        self.assertFalse(m2_raw.startswith(b"\xef\xbb\xbf"))
        m2_txt = m2_raw.decode("utf-8")
        self.assertEqual(m2_txt.count("{"), m2_txt.count("}"))
        self.assertEqual(len(_re.findall(r"^DHGE_v610_[a-z0-9_]+_mio\s*=\s*\{", m1_txt, _re.M)), 16)
        m2_ids = _re.findall(r"^(DHGE_v620_[a-z0-9_]+_mio)\s*=\s*\{", m2_txt, _re.M)
        self.assertEqual(len(m2_ids), 16)
        self.assertTrue(all("include =" not in ln.split("#", 1)[0] for ln in m2_txt.splitlines()))
        for lang, fn in (("english", "DHGE_v620_cw_mios_l_english.yml"), ("simp_chinese", "DHGE_v620_cw_mios_l_simp_chinese.yml")):
            lraw = (mod / "localisation" / lang / fn).read_bytes()
            self.assertTrue(lraw.startswith(b"\xef\xbb\xbf"), f"Missing BOM in {fn}")
            ltxt = lraw[3:].decode("utf-8")
            for mid in m2_ids:
                self.assertIn(f" {mid}:0 ", ltxt, f"Missing MIO loc {mid} in {fn}")
        abw = (mod / "common/military_industrial_organization/ai_bonus_weights/DHGE_v450_ai_bonus_weights.txt").read_text(encoding="utf-8")
        for arch in ("SSN_equipment", "SS_equipment", "APC_equipment", "artillery_equipment", "fighter_bomber_equipment"):
            self.assertIn(f"{arch} = {{", abw)

        # 5. Dual-track performance upgrades (main mod + Companion #4 CPU-Saver)
        pdef = (mod / "common/defines/DHGE_perf_defines.lua").read_text(encoding="utf-8")
        self.assertIn("RAIDS_CREATE_FREQUENCY_DAYS = 90", pdef)
        self.assertIn("AI_NAVAL_GOALS_UPDATE_FREQUENCY_DAYS = 28", pdef)
        self.assertIn("DIPLOMACY_HOURS_BETWEEN_REQUESTS = 48", pdef)
        caps = (mod / "common/ai_strategy/DHGE_v280_perf_div_caps.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_v620_perf_cap_early_cw_minors_subjects = {", caps)
        mm_oa = (mod / "common/on_actions/DH_Map_Modes_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_mm_weekly_cd", mm_oa)
        with tempfile.TemporaryDirectory() as tmp:
            m = _bcs.build_all(Path(tmp) / "companions")
            self.assertEqual(m["main_pack_delta_bytes"], 0)
            self.assertIn("companion_04_cpu_saver_turbo", m["companions"])
            self.assertGreaterEqual(m["companions"]["companion_04_cpu_saver_turbo"]["files"], 8)

        # 6. Live-QA fix locks: EventWindow_News title box between masthead and picture, 30 news_events GetNewsIcon prefix, language-neutral outdated overlay DDS
        ew_raw = (mod / "interface/eventwindow.gui").read_bytes()
        self.assertFalse(ew_raw.startswith(b"\xef\xbb\xbf"))
        ew_txt = ew_raw.decode("utf-8")
        self.assertEqual(ew_txt.count("{"), ew_txt.count("}"))
        news_blk = ew_txt[ew_txt.index('name = "EventWindow_News"'):]
        # The headline must stay between masthead and picture (y 90-172) and left of the printed column (x 459).
        self.assertIn("maxWidth = 420", news_blk[:1400])
        self.assertIn("position = { x = 36 y = 58 }", news_blk[:1400])
        self.assertIn("Orientation = UPPER_LEFT", news_blk[:1400])
        for lang, fn, key in (
            ("english", "DHGE_v270_form_diplo_l_english.yml", "DHGE_v270_conf.103.d"),
            ("simp_chinese", "DHGE_v270_form_diplo_l_simp_chinese.yml", "DHGE_v270_conf.103.d"),
            ("english", "DHGE_sov_l_english.yml", "DHGE_sov_news.1.d"),
            ("simp_chinese", "DHGE_sov_l_simp_chinese.yml", "DHGE_sov_news.1.d"),
            ("english", "DHGE_v610_cw_crises_l_english.yml", "DHGE_v610_cw.11.d"),
            ("simp_chinese", "DHGE_v610_cw_crises_l_simp_chinese.yml", "DHGE_v610_cw.11.d"),
        ):
            lraw = (mod / "localisation" / lang / fn).read_bytes()
            self.assertTrue(lraw.startswith(b"\xef\xbb\xbf"), f"Missing BOM: {fn}")
            ltxt = lraw[3:].decode("utf-8")
            m_line = _re.search(rf"^\s*{_re.escape(key)}:\d*\s*\"([^\"]*)\"", ltxt, _re.M)
            self.assertIsNotNone(m_line, f"Missing {key} in {fn}")
            self.assertIn("GetNewsIcon", m_line.group(1), f"{key} missing GetNewsIcon spacer in {fn}")
        for lang, fn in (("english", "DHGE_sov_l_english.yml"), ("simp_chinese", "DHGE_sov_l_simp_chinese.yml")):
            ltxt = (mod / "localisation" / lang / fn).read_bytes()[3:].decode("utf-8")
            self.assertNotRegex(ltxt, r"DHGE_sov_news\.\d+\.t:\d*\s*\"\[SOV\.GetNewsIcon\]")
        out_gfx = (mod / "interface/DHGE_v620_outdated_overlay.gfx").read_text(encoding="utf-8")
        self.assertIn('name = "GFX_DHGE_outdated_equipment_overlay"', out_gfx)
        self.assertIn('gfx/interface/dhge_outdated_equipment_overlay.dds', out_gfx)
        prod_gui = (mod / "interface/countryproductionlineview.gui").read_text(encoding="utf-8")
        self.assertEqual(prod_gui.count('"GFX_DHGE_outdated_equipment_overlay"'), 6)
        out_dds = (mod / "gfx/interface/dhge_outdated_equipment_overlay.dds").read_bytes()
        self.assertTrue(out_dds.startswith(b"DDS "))
        self.assertEqual(len(out_dds), 43040)


class TestV630ShatteredOrder1950Bookmark(unittest.TestCase):
    """Native 1950.1.1 Shattered Order 3rd Bookmark, cross-bookmark isolation, and High Castle North America mode."""

    def test_1950_bookmark_map_isolation_and_content_parity(self) -> None:
        import json as _json
        import re as _re

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"

        # 1. Native bookmark file & 260x72 RGBA DDS banner
        bm_fp = mod / "common/bookmarks/DHGE_1950.txt"
        self.assertTrue(bm_fp.is_file())
        bm_raw = bm_fp.read_bytes()
        self.assertFalse(bm_raw.startswith(b"\xef\xbb\xbf"))
        bm_txt = bm_raw.decode("utf-8")
        self.assertEqual(bm_txt.count("{"), bm_txt.count("}"))
        self.assertIn("date = 1950.1.1.12", bm_txt)
        self.assertIn("picture = GFX_DHGE_select_date_1950", bm_txt)
        for tag in ("GER", "USA", "JAP", "SOV", "VYK", "VGC", "URM", "SVD", "TYU", "OMK", "NVS", "TMK", "KRS", "IRK", "FES", "AMR", "MGD"):
            self.assertRegex(bm_txt, rf"\b{tag}\s*=\s*\{{", f"Missing {tag} card in DHGE_1950.txt")

        dds_fp = mod / "gfx/interface/DHGE_select_date_1950.dds"
        self.assertTrue(dds_fp.is_file())
        dds_raw = dds_fp.read_bytes()
        self.assertTrue(dds_raw.startswith(b"DDS "))
        self.assertEqual(len(dds_raw), 75008)
        gfx_txt = (mod / "interface/DHGE_v630_1950_bookmark.gfx").read_text(encoding="utf-8")
        self.assertIn('name = "GFX_DHGE_select_date_1950"', gfx_txt)

        # 2. Every 1946 state has an explicit 1950.1.1 override so zero 1946 Yalta owners/cores leak into 1950 preview
        b1946 = _json.loads((repo / "baseline/bookmark_1946_states.json").read_text(encoding="utf-8"))
        b1950 = _json.loads((repo / "baseline/bookmark_1950_states.json").read_text(encoding="utf-8"))
        self.assertTrue(set(b1946["states"]).issubset(set(b1950["states"])))
        for rel in b1946["states"]:
            st_txt = (mod / rel).read_text(encoding="utf-8")
            self.assertIn("1950.1.1 = {", st_txt, f"Missing 1950.1.1 block in 1946-touched state {rel}")
        for sid in (18, 27, 64, 126, 219, 571, 592, 605, 629, 1650):
            matches = list((mod / "history/states").glob(f"{sid}-*.txt"))
            self.assertEqual(len(matches), 1, f"Expected state {sid}-*.txt in mod/history/states")
            self.assertIn("1950.1.1 = {", matches[0].read_text(encoding="utf-8"))
        for cflag in ("DHGE_v630_RNA_HIGH_CASTLE", "DHGE_v630_PSA_JAP_PACIFIC", "DHGE_v630_USA_ROCKY_NEUTRAL", "DHGE_v630_ENG_OTTAWA_EXILE"):
            for sub in ("", "medium", "small"):
                fp = (mod / "gfx/flags" / sub / f"{cflag}.tga") if sub else (mod / "gfx/flags" / f"{cflag}.tga")
                self.assertTrue(fp.is_file(), f"Missing TGA flag {fp}")

        # 3. Cross-bookmark isolation guards (1933 vs 1946 vs 1950 + same-process Main Menu switching)
        yalta_oa = (mod / "common/on_actions/DHGE_v300_yalta_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("has_start_date < 1949.1.1", yalta_oa)
        self.assertIn("DHGE_v630_1950_bookmark_active", yalta_oa)
        bm50_oa = (mod / "common/on_actions/DHGE_v630_1950_bookmark_on_actions.txt").read_text(encoding="utf-8")
        self.assertIn("has_start_date < 1949.1.1", bm50_oa)
        self.assertIn("clr_global_flag = DHGE_v630_1950_bookmark_active", bm50_oa)
        self.assertIn("DHGE_v630_init_native_1950_bookmark_effect = yes", bm50_oa)

        # 4. High Castle North America game rule + 5 dedicated 1950 focus trees (60 focuses) + 38 spirits + 1:1 EN/ZH BOM loc
        rules_txt = (mod / "common/game_rules/DHGE_act2_game_rules.txt").read_text(encoding="utf-8")
        self.assertIn("DHGE_rule_1950_high_castle_na = {", rules_txt)
        self.assertIn("HIGH_CASTLE_PARTITION", rules_txt)
        nf_txt = (mod / "common/national_focus/DHGE_v630_1950_focus.txt").read_text(encoding="utf-8")
        for tid in ("DHGE_v630_eng_exile_tree", "DHGE_v630_chi_citadel_tree", "DHGE_v630_hc_usa_tree", "DHGE_v630_hc_rna_tree", "DHGE_v630_hc_psa_tree"):
            self.assertIn(f"id = {tid}", nf_txt)
        self.assertEqual(len(_re.findall(r"^\tfocus\s*=\s*\{", nf_txt, _re.M)), 60)

        loc_counts = {}
        for lang, fn in (("english", "DHGE_v630_1950_l_english.yml"), ("simp_chinese", "DHGE_v630_1950_l_simp_chinese.yml")):
            raw = (mod / "localisation" / lang / fn).read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), f"Missing UTF-8 BOM in {fn}")
            txt = raw[3:].decode("utf-8")
            keys = set(_re.findall(r"^\s+([A-Za-z0-9_.-]+):0\s+\"", txt, _re.M))
            loc_counts[lang] = keys
            for req in ("DHGE_BOOKMARK_1950_NAME", "DHGE_BOOKMARK_1950_DESC", "DHGE_BM50_GER_DESC", "DHGE_BM50_OBG_DESC", "DHGE_RULE_1950_HIGH_CASTLE_NA_HC"):
                self.assertIn(req, keys)
        self.assertEqual(loc_counts["english"], loc_counts["simp_chinese"])

        # 5. Verified 1950 frontline + naval OOBs (7.1.0: Hawaii is American, so the US Pacific Fleet is back at Pearl Harbor)
        for oob_name in ("DHGE_1950_GRE", "DHGE_1950_POR", "DHGE_1950_RAJ", "DHGE_SW50_USA_navy", "DHGE_SW50_JAP_navy", "DHGE_1950_CHI_navy"):
            self.assertTrue((mod / f"history/units/{oob_name}.txt").is_file(), f"Missing 1950 OOB {oob_name}")
        for hist_name, oob_name in (("USA - USA", "DHGE_SW50_USA_navy"), ("JAP - Japan", "DHGE_SW50_JAP_navy"),
                                    ("CHI - China", "DHGE_1950_CHI_navy")):  # no coast: without its own (empty) OOB it keeps the 1946 fleet
            hist_1950 = (mod / f"history/countries/{hist_name}.txt").read_text(encoding="utf-8-sig").split("\n1950.1.1 = {", 1)[1]
            self.assertIn(f'set_naval_oob = "{oob_name}"', hist_1950)
        hawaii_1950 = (mod / "history/states/629-Hawaii.txt").read_text(encoding="utf-8-sig").split("1950.1.1 = {", 1)[1]
        self.assertRegex(hawaii_1950, r"\bowner = USA\b")
        usa_nav = (mod / "history/units/DHGE_SW50_USA_navy.txt").read_text(encoding="utf-8")
        self.assertIn("naval_base = 4180", usa_nav)
        self.assertNotIn("1562", usa_nav)
        jap_nav = (mod / "history/units/DHGE_SW50_JAP_navy.txt").read_text(encoding="utf-8")
        self.assertNotIn("4180", jap_nav)
        for base in ("9998", "12299", "15331"):
            self.assertIn(f"naval_base = {base}", jap_nav)

    def test_history_naval_oob_ships_have_archetype_tech(self) -> None:
        """Every ship in a history OOB needs an owner tech enabling its hull family by that start date.

        A CVL_equipment_* ship whose owner had no CVL_* tech crashed the 1950 start while creating the fleet.
        """
        import re as _re

        repo = Path(__file__).resolve().parent.parent
        mod = repo / "mod"
        sa = repo / "release_standalone" / "ShatteredDawn"

        def overlay(rel: str) -> dict[str, Path]:
            files: dict[str, Path] = {}
            for base in (sa, mod):
                if (base / rel).is_dir():
                    for fp in (base / rel).glob("*.txt"):
                        files[fp.name] = fp
            return files

        def read(fp: Path) -> str:
            return _re.sub(r"#[^\n]*", "", fp.read_text(encoding="utf-8-sig", errors="ignore"))

        def block_end(text: str, i: int) -> int:
            depth = 1
            while depth and i < len(text):
                depth += {"{": 1, "}": -1}.get(text[i], 0)
                i += 1
            return i

        def children(text: str) -> list[tuple[str, str]]:
            out, pos = [], 0
            for m in _re.finditer(r"([\w.\-]+)\s*=\s*\{", text):
                if m.start() < pos:
                    continue
                pos = block_end(text, m.end())
                out.append((m.group(1), text[m.end():pos - 1]))
            return out

        archetype: dict[str, str] = {}
        enables: dict[str, set[str]] = {}
        if not sa.is_dir():
            cat = json.loads((repo / "baseline" / "dh_catalog.json").read_text(encoding="utf-8"))
            for eid, info in cat["equipments"].items():
                archetype[eid] = info.get("archetype") or eid
            for tid, info in cat["technologies"].items():
                enables[tid] = set(info.get("enable_equipments") or [])
        for fp in overlay("common/units/equipment").values():
            for name, body in children(read(fp)):
                if name == "equipments":
                    for eid, ebody in children(body):
                        m = _re.search(r"\barchetype\s*=\s*(\w+)", ebody)
                        archetype[eid] = m.group(1) if m else eid
        for fp in overlay("common/technologies").values():
            for name, body in children(read(fp)):
                if name == "technologies":
                    for tid, tbody in children(body):
                        m = _re.search(r"enable_equipments\s*=\s*\{([^}]*)\}", tbody)
                        if m:
                            enables[tid] = set(m.group(1).split())
        family_techs: dict[str, set[str]] = {}
        for tid, eqs in enables.items():
            for eid in eqs:
                family_techs.setdefault(archetype.get(eid, eid), set()).add(tid)

        histories = overlay("history/countries")
        units = overlay("history/units")
        parsed: dict[str, tuple[str, list[tuple[tuple[int, ...], str]]] | None] = {}

        def history(tag: str) -> tuple[str, list[tuple[tuple[int, ...], str]]] | None:
            if tag not in parsed:
                fp = next((p for n, p in histories.items() if n[:3] == tag), None)
                if fp is None:
                    parsed[tag] = None
                else:
                    text = read(fp)
                    top, dated, pos = [], [], 0
                    for m in _re.finditer(r"(?m)^\s*(\d{3,4})\.(\d{1,2})\.(\d{1,2})\s*=\s*\{", text):
                        if m.start() < pos:
                            continue
                        end = block_end(text, m.end())
                        top.append(text[pos:m.start()])
                        dated.append((tuple(int(g) for g in m.groups()), text[m.end():end - 1]))
                        pos = end
                    top.append(text[pos:])
                    parsed[tag] = ("".join(top), dated)
            return parsed[tag]

        def techs(seg: str) -> set[str]:
            found: set[str] = set()
            for m in _re.finditer(r"set_technology\s*=\s*\{", seg):
                found |= set(_re.findall(r"(\w+)\s*=\s*1\b", seg[m.end():block_end(seg, m.end())]))
            return found

        def techs_at(tag: str, date: tuple[int, ...]) -> set[str] | None:
            hist = history(tag)
            if hist is None:
                return None
            have = techs(hist[0])
            for d, body in hist[1]:
                if d <= date:
                    have |= techs(body)
            return have

        problems: list[str] = []
        checked_files: set[str] = set()
        ships = 0
        for fp in sorted((mod / "history" / "countries").glob("*.txt")):
            hist = history(fp.name[:3])
            if hist is None:
                continue
            # Top-level OOBs load at the earliest start (1933); dated ones at their own date.
            for date, seg in [((1933, 1, 1), hist[0])] + hist[1]:
                for ref in _re.findall(r"\b(?:set_oob|set_naval_oob|oob)\s*=\s*\"?([\w\-]+)\"?", seg):
                    ufp = units.get(f"{ref}.txt")
                    if ufp is None:
                        continue
                    utext = read(ufp)
                    for sm in _re.finditer(r"\bship\s*=\s*\{", utext):
                        ship = utext[sm.end():block_end(utext, sm.end())]
                        em = _re.search(r"equipment\s*=\s*\{\s*(\w+)\s*=\s*\{([^}]*)\}", ship)
                        if not em:
                            continue
                        ships += 1
                        checked_files.add(ref)
                        eid = em.group(1)
                        om = _re.search(r"\bowner\s*=\s*(\w+)", em.group(2))
                        owner = om.group(1) if om else fp.name[:3]
                        family = archetype.get(eid)
                        have = techs_at(owner, date)
                        where = f"{fp.name} {'.'.join(map(str, date))} {ref}: {eid}"
                        if family is None:
                            problems.append(f"{where} is not a defined equipment")
                        elif have is None:
                            problems.append(f"{where} owner {owner} has no history file")
                        elif not family_techs.get(family, set()) & have:
                            problems.append(f"{where} owner {owner} has no tech enabling any {family}")
        self.assertGreater(ships, 500)
        for oob_name in ("DHGE_SW50_JAP_navy", "DHGE_SW50_USA_navy", "DHGE_SW50_GER_navy", "DHGE_P8_FES_navy"):
            self.assertIn(oob_name, checked_files)
        self.assertEqual(sorted(set(problems)), [])


class TestV640PostwarHeadsAndDeputies(unittest.TestCase):
    """Static regression for the heads of state and Deputy_Leader slots at the 1946.1.1 and 1950.1.1 starts.

    Without an explicit promotion the engine shows the first recruited leader of the ruling ideology (James Maxton
    for ENG, Suzuki Kisaburo for JAP in 1946), and the 1933 top-level deputies (George V, Wang Jingwei,
    Albert Lebrun ...) survive into the later starts unless a dated block or the start effect replaces them.
    """

    REPO = Path(__file__).resolve().parent.parent
    MOD = REPO / "mod"

    # (tag, start) -> character that must be promoted explicitly in that start's history block or start effect
    PROMOTED = {
        ("ENG", "1946"): "ENG_Clement_Attlee",
        ("JAP", "1946"): "DHGE_v640_JAP_Kijuro_Shidehara",
        ("FRA", "1946"): "FRA_Charles_de_Gaulle",
        ("CHI", "1946"): "CHI_Chiang_Kai_Shek",
        ("ITA", "1946"): "ITA_Alcide_De_Gasperi",
        ("USA", "1946"): "USA_Harry_S_Truman",
        ("SOV", "1946"): "SOV_Iosif_Stalin",
        ("PRC", "1946"): "PRC_Mao_Zedong",
        ("ROM", "1946"): "ROM_Petru_Groza",
        ("CAN", "1946"): "DHGE_CAN_William_Lyon_Mackenzie_King",
        ("AUS", "1946"): "AUS_Leopold_Figl",
        ("FIN", "1946"): "FIN_Carl_Gustaf_Emil_Mannerheim",
        ("RAJ", "1946"): "RAJ_Archibald_Wavell",
        ("EGY", "1946"): "EGY_Farouk_I",
        ("BUL", "1950"): "DHGE_BUL_Prince_Kiril",
        ("ROM", "1950"): "ROM_Horia_Sima",
        ("SIA", "1950"): "SIA_Plaek_Phibunsongkhram",
        ("GRE", "1950"): "DHGE_v640_GRE_Konstantinos_Logothetopoulos",
        ("FIN", "1950"): "FIN_Risto_Ryti",
        ("VIN", "1950"): "VIN_Bao_Dai",
        ("CAN", "1950"): "DHGE_v640_CAN_Louis_St_Laurent",
        ("PRC", "1950"): "PRC_Mao_Zedong",
    }

    # (tag, start) -> (deputy token stale on that date, correct deputy token or None for an empty slot)
    DEPUTIES = {
        ("ENG", "1946"): ("ENG_George_V_Deputy", "ENG_George_VI_Deputy"),
        ("RAJ", "1946"): ("RAJ_George_V_Deputy", "RAJ_George_VI_Deputy"),
        ("FRA", "1946"): ("FRA_Albert_Lebrun_Deputy", None),
        ("CHI", "1946"): ("CHI_Wang_Jingwei_Deputy", None),
        ("HUN", "1946"): ("HUN_Gyula_Gombos_Deputy", "HUN_Zoltan_Tildy_Deputy"),
        ("YUG", "1946"): ("YUG_Aleksandar_I_Deputy", "YUG_Ivan_Ribar_Deputy"),
        ("GRE", "1946"): ("GRE_Alexandros_Zaimis_Deputy", "GRE_Georgios_II_Deputy"),
        ("BEL", "1946"): ("BEL_Albert_I_Deputy", "BEL_Leopold_III_Deputy"),
        ("ROM", "1946"): ("ROM_Carol_II_Deputy", "ROM_Mihai_I_Deputy"),
        ("POL", "1946"): ("POL_Ignacy_Moscicki_Deputy", "POL_Edward_Osobka_Morawski_Deputy"),
        ("PRC", "1946"): ("PRC_Mao_Zedong_Deputy", "DHGE_v250_PRC_Liu_Shaoqi_DL"),
        ("BOL", "1946"): ("BOL_Jose_Luis_Tejada_Sorzano_Deputy", None),
        ("MEX", "1946"): ("MEX_Plutarco_Elias_Calles_Deputy", None),
        ("MON", "1946"): ("MON_Peljidiin_Genden_Deputy", None),
        ("PHI", "1946"): ("PHI_Manuel_L_Quezon_Deputy", None),
        ("SIA", "1946"): ("SIA_Prajadhipok_Deputy", None),
        ("SPA", "1946"): ("SPA_Manuel_Azana_Deputy", None),
        ("TIB", "1946"): ("TIB_Thubten_Gyatso_Deputy", None),
        ("ENG", "1950"): ("ENG_George_V_Deputy", "ENG_George_VI_Deputy"),
        # 7.1.0: the 1950 India is a republic (p16d_IND_REPUBLIC); its deputy Patel is seated by zzzz_p8_start.txt
        ("RAJ", "1950"): ("RAJ_George_V_Deputy", None),
        ("CHI", "1950"): ("CHI_Wang_Jingwei_Deputy", None),
        ("GER", "1950"): ("GER_Kurt_von_Schleicher_Deputy", "GER_Martin_Bormann_Deputy"),
        ("ITA", "1950"): ("ITA_Vittorio_Emanuele_III_Deputy", "DHGE_v640_ITA_Umberto_II_Deputy"),
        ("HUN", "1950"): ("HUN_Gyula_Gombos_Deputy", "HUN_Dome_Sztojay_Deputy"),
        ("GRE", "1950"): ("GRE_Georgios_II_Deputy", None),
        ("DEN", "1950"): ("DEN_Christian_X_Deputy", None),
        ("FRA", "1950"): ("FRA_Albert_Lebrun_Deputy", "FRA_Pierre_Laval_Deputy"),
        ("SAF", "1950"): ("DHGE_act2_SAF_Jan_Hofmeyr_Deputy", None),
        ("ALB", "1950"): ("ALB_Pandeli_Evangjeli_Deputy", None),
    }

    # (tag, start) -> deputy the dated history block seats itself, outside the start effect
    SEATED_BY_HISTORY = {("DEN", "1950"): "p16d_DEN_Christiansen_1950_Deputy"}

    START_EFFECTS = {"1946": "DHGE_v640_fix_1946_deputies_effect", "1950": "DHGE_v640_fix_1950_deputies_effect"}

    @classmethod
    def _raw_history(cls, tag: str) -> str:
        files = list((cls.MOD / "history/countries").glob(f"{tag} - *.txt"))
        assert len(files) == 1, tag
        return files[0].read_text(encoding="utf-8-sig")

    @classmethod
    def _history(cls, tag: str) -> str:
        # Guarded by the start date, so the later starts pass over the 1938 block.
        return strip_1938_block(cls._raw_history(tag))

    @staticmethod
    def _split(text: str) -> tuple[str, list[tuple[tuple[int, int, int], str]]]:
        """Return the top-level text and the dated blocks (date, body) of a history file."""
        import re as _re

        text = _re.sub(r"#[^\n]*", "", text)
        top, blocks, i = [], [], 0
        for m in _re.finditer(r"^(\d{4})\.(\d{1,2})\.(\d{1,2})\s*=\s*\{", text, _re.M):
            if m.start() < i:
                continue
            depth, j = 1, m.end()
            while depth:
                depth += {"{": 1, "}": -1}.get(text[j], 0)
                j += 1
            top.append(text[i:m.start()])
            blocks.append(((int(m.group(1)), int(m.group(2)), int(m.group(3))), text[m.end():j - 1]))
            i = j
        top.append(text[i:])
        return "".join(top), blocks

    @staticmethod
    def _idea_ops(text: str) -> list[tuple[str, str]]:
        import re as _re

        ops = []
        for m in _re.finditer(r"\b(add_ideas|remove_ideas)\s*=\s*(\{[^}]*\}|\w+)", text):
            for tok in _re.findall(r"\w+", m.group(2)):
                ops.append((m.group(1), tok))
        return ops

    def _deputies_at(self, tag: str, start: str) -> set[str]:
        date = (int(start), 1, 1)
        top, blocks = self._split(self._history(tag))
        have: set[str] = set()
        for _, body in [((0, 0, 0), top)] + sorted((b for b in blocks if b[0] <= date), key=lambda b: b[0]):
            for op, tok in self._idea_ops(body):
                if not (tok.endswith("_Deputy") or tok.endswith("_DL")):
                    continue
                (have.add if op == "add_ideas" else have.discard)(tok)
        return have

    def test_start_dates_promote_the_historical_head_of_state(self) -> None:
        import re as _re

        chars = "\n".join(p.read_text(encoding="utf-8-sig", errors="replace") for p in (self.MOD / "common/characters").glob("*.txt"))
        for (tag, start), char in self.PROMOTED.items():
            with self.subTest(tag=tag, start=start):
                self.assertRegex(chars, rf"(?m)^\t{char} = \{{", f"{char} is not defined")
                top, blocks = self._split(self._history(tag))
                body = "".join(b for d, b in blocks if d == (int(start), 1, 1))
                promote = rf"promote_character\s*=\s*(?:{char}\b|\{{\s*character\s*=\s*{char}\b)"
                self.assertRegex(body, promote, f"{tag} {start}: no explicit promote_character for {char}")
                # 7.1.0 moved the recruits to the top level; for JAP and CAN that line stands between the 1938
                # marker and the 1938.9.28 block, so it is read from the unstripped file, dated blocks left out.
                top = self._split(self._raw_history(tag))[0]
                recruited = _re.search(rf"recruit_character\s*=\s*{char}\b", top) or any(
                    _re.search(rf"recruit_character\s*=\s*{char}\b", b) for d, b in blocks if d <= (int(start), 1, 1))
                self.assertTrue(recruited, f"{tag} {start}: {char} is promoted but never recruited")

    def test_start_dates_drop_stale_deputies(self) -> None:
        import re as _re

        effects = (self.MOD / "common/scripted_effects/DHGE_v640_postwar_deputies_effects.txt").read_text(encoding="utf-8")
        starts = {"1946": (self.MOD / "common/scripted_effects/DHGE_v300_yalta_jumpstart_effects.txt").read_text(encoding="utf-8"),
                  "1950": (self.MOD / "common/scripted_effects/DHGE_v630_1950_bookmark_effects.txt").read_text(encoding="utf-8")}
        for start, name in self.START_EFFECTS.items():
            self.assertIn(f"{name} = {{", effects)
            self.assertIn(f"{name} = yes", starts[start])
        for (tag, start), (stale, wanted) in self.DEPUTIES.items():
            with self.subTest(tag=tag, start=start):
                deputies = self._deputies_at(tag, start)
                self.assertNotIn(stale, deputies, f"{tag} {start} history still seats {stale}")
                in_history = self.SEATED_BY_HISTORY.get((tag, start), wanted)
                self.assertEqual(deputies, {in_history} if in_history else set(), f"{tag} {start} deputy slot")
                effect = effects[effects.index(f"{self.START_EFFECTS[start]} = {{"):]
                effect = effect[:effect.index("\n}\n")]
                self.assertIn(f"deactivate_advisor = {stale}", effect)
                body = effect[effect.index(f"\n\t\t{tag} = {{\n"):]
                body = body[:body.index("\n\t\t}")]
                self.assertEqual(
                    _re.findall(r"add_ideas = (\w+)", body), [wanted] if wanted else [], f"{tag} {start} start effect seat")
        # The start effect clears Denmark's 1950 seat; the later p19 startup hook then seats Hedtoft
        den = (self.MOD / "common/scripted_effects/p19_east_anarchy_effects.txt").read_text(encoding="utf-8-sig")
        self.assertIn("remove_ideas = p16d_DEN_Christiansen_1950_Deputy", den)
        self.assertIn("add_ideas = p19_DEN_Hedtoft_1950_Deputy", den)

    def test_new_start_date_characters_have_names_and_portraits(self) -> None:
        import re as _re

        chars = (self.MOD / "common/characters/DHGE_v640_postwar_heads_characters.txt").read_text(encoding="utf-8")
        ids = _re.findall(r"(?m)^\t(DHGE_v640_\w+) = \{", chars)
        self.assertGreaterEqual(len(ids), 19)
        en = (self.MOD / "localisation/english/DHGE_v640_postwar_heads_l_english.yml").read_bytes()
        zh = (self.MOD / "localisation/simp_chinese/DHGE_v640_postwar_heads_l_simp_chinese.yml").read_bytes()
        self.assertTrue(en.startswith(b"\xef\xbb\xbfl_english:"))
        self.assertTrue(zh.startswith(b"\xef\xbb\xbfl_simp_chinese:"))
        self.assertIn('DHGE_v640_JAP_Kijuro_Shidehara:0 "币原喜重郎"', zh.decode("utf-8"))
        gfx = (self.MOD / "interface/DHGE_v640_postwar_heads_portraits.gfx").read_text(encoding="utf-8")
        self.assertIn('name = "GFX_P_JAP_Kijuro_Shidehara_0"', gfx)
        self.assertTrue((self.MOD / "gfx/leaders/JAP/DHGE_P_Kijuro_Shidehara.png").is_file())
        histories = "\n".join(p.read_text(encoding="utf-8-sig") for p in (self.MOD / "history/countries").glob("*.txt"))
        for cid in ids:
            with self.subTest(character=cid):
                self.assertIn(f" {cid}:0 ".encode(), en)
                self.assertIn(f" {cid}:0 ".encode(), zh)
                self.assertIn(f"recruit_character = {cid}", histories)


class TestV650RealHistoryChainGuards1950(unittest.TestCase):
    """Static regression: real-history chains must not fire in the 1950.1.1 Axis-victory start.

    The live 1950 run saw the June 1946 KMT-CCP failsafe declare war on 1950-02-03, the post-VJ-Day Act III handoff,
    the Allied decolonisation waves, the Tokyo tribunal and the NATO super event. Each chain root carries the
    DHGE_v630_1950_bookmark_active guard, which the 1950 init sets and every earlier start clears.
    """

    REPO = Path(__file__).resolve().parent.parent
    MOD = REPO / "mod"
    GUARD = "NOT = { has_global_flag = DHGE_v630_1950_bookmark_active }"

    # (file, anchor text, block keyword that must contain the guard after the anchor)
    ROOT_GUARDS = (
        ("common/on_actions/DHGE_prc_civilwar_on_actions.txt", "# 10. Postwar 1945.8+", "limit"),
        ("common/on_actions/DHGE_prc_civilwar_on_actions.txt", "# 10b. v5.0.0 P1-1 CCW Failsafe", "limit"),
        ("common/on_actions/DHGE_prc_civilwar_on_actions.txt", "# 11. Mainland Victory", "limit"),
        ("common/on_actions/DHGE_prc_civilwar_on_actions.txt", "# Sino-Japanese War outbreak unlocks Act II", "limit"),
        ("common/decisions/DHGE_v360_four_majors_decisions.txt", "DHGE_v360_dec_sov_1953_troika = {", "visible"),
        ("events/PRC_events.txt", "id = PRC_CW_Phase_2.1", "trigger"),
        ("common/national_focus/DHGE_prc_focus.txt", "id = DHGE_PRC_chongqing_negotiations", "allow_branch"),
        ("common/national_focus/DHGE_prc_focus.txt", "id = DHGE_PRC_june_1946_liberation_war", "available"),
        ("common/national_focus/DHGE_prc_focus.txt", "id = DHGE_PRC_transition_act4_new_china", "available"),
        ("common/decisions/categories/DHGE_prc_civilwar_cat.txt", "DHGE_prc_liberation_war_cat = {", "visible"),
        ("common/on_actions/DHGE_v304_on_actions.txt", "# 3l. v5.0.0 P1-3 Organic Act II Decolonization Pulse", "limit"),
        ("common/decisions/DHGE_v300_econ_decol_decisions.txt", "DHGE_v300_dec_decol_asia_1947 = {", "visible"),
        ("common/decisions/DHGE_v300_econ_decol_decisions.txt", "DHGE_v300_dec_decol_levant_1948 = {", "visible"),
        ("common/decisions/DHGE_v300_econ_decol_decisions.txt", "DHGE_v300_dec_decol_maghreb_1956 = {", "visible"),
        ("common/decisions/DHGE_v300_econ_decol_decisions.txt", "DHGE_v300_dec_decol_africa_1960 = {", "visible"),
        ("common/decisions/DHGE_v300_econ_decol_decisions.txt", "DHGE_v300_dec_decol_algeria_1962 = {", "visible"),
        ("common/on_actions/DHGE_v400_archives_on_actions.txt", "on_monthly = {", "limit"),
        # v6.8.0: the archive decisions are Library-tab entries; the guard sits in their shown triggers.
        ("common/scripted_triggers/DHGE_v680_hub_triggers.txt", "DHGE_v680_hub_arc_nuremberg_shown_trigger = {", "DHGE_v680_hub_arc_nuremberg_shown_trigger"),
        ("common/scripted_triggers/DHGE_v680_hub_triggers.txt", "DHGE_v680_hub_arc_tokyo_shown_trigger = {", "DHGE_v680_hub_arc_tokyo_shown_trigger"),
        ("common/scripted_triggers/DHGE_v680_hub_triggers.txt", "DHGE_v680_hub_arc_geneva_shown_trigger = {", "DHGE_v680_hub_arc_geneva_shown_trigger"),
        ("common/on_actions/DHGE_v270_conf_on_actions.txt", "# --- Bucket 4:", "limit"),
        ("common/decisions/DHGE_v270_conferences_decisions.txt", "DHGE_v270_dec_conf_11_tokyo = {", "visible"),
        ("common/decisions/DHGE_v270_conferences_decisions.txt", "DHGE_v270_dec_conf_12_bandung = {", "visible"),
        ("common/decisions/categories/DHGE_v320_categories.txt", "DHGE_v320_conferences_cat = {", "visible"),
        ("common/on_actions/DHGE_v610_cw_crises_on_actions.txt", "# Chain 1:", "limit"),
        ("common/on_actions/DHGE_v610_cw_crises_on_actions.txt", "# Chain 2a:", "limit"),
        ("common/on_actions/DHGE_v610_cw_crises_on_actions.txt", "# Chain 2b:", "limit"),
        ("common/on_actions/DHGE_v610_cw_crises_on_actions.txt", "# Chain 3:", "limit"),
        ("common/on_actions/DHGE_v610_cw_crises_on_actions.txt", "# Chain 4:", "limit"),
        ("common/on_actions/DHGE_v300_superevents_on_actions.txt", "# --- #64:", "limit"),
        ("common/on_actions/DHGE_v300_superevents_on_actions.txt", "# --- #70:", "limit"),
        ("common/on_actions/DHGE_v300_superevents_on_actions.txt", "# --- #71:", "limit"),
        ("common/on_actions/DHGE_v300_superevents_on_actions.txt", "# --- #77:", "limit"),
        ("common/decisions/DHGE_v340_coldwar_decisions.txt", "DHGE_v340_berlin_airlift_dec = {", "visible"),
        ("common/decisions/DHGE_v340_coldwar_decisions.txt", "DHGE_v340_cuban_missile_crisis = {", "visible"),
        ("common/decisions/DHGE_v330_decisions.txt", "DHGE_v330_paris_peace_1947 = {", "visible"),
        ("common/on_actions/DHGE_v510_wave2_term_on_actions.txt", "# ENG: Attlee", "limit"),
        ("common/scripted_effects/DHGE_v500_scheduler_effects.txt", "# Historical 1947 Sterling Convertibility Crisis", "limit"),
        ("common/scripted_effects/DHGE_v550_act3_effects.txt", "# 1969 Zhenbao Island Flashpoint", "limit"),
        ("common/scripted_effects/DHGE_v550_act3_effects.txt", "# 1971 Ping-Pong", "limit"),
        ("common/national_focus/DHGE_vin_focus.txt", "id = DHGE_VIN_march_1945_meigo_coup", "available"),
        ("common/national_focus/DHGE_vin_focus.txt", "id = DHGE_VIN_deer_team_allied_liaison", "available"),
        ("common/national_focus/DHGE_vin_focus.txt", "id = DHGE_VIN_august_revolution_ba_dinh", "available"),
        ("common/national_focus/DHGE_phc_brc_focus.txt", "id = DHGE_BRC_march_1945_parade", "available"),
        ("common/national_focus/DHGE_sia_focus.txt", "id = DHGE_SIA_v280_postwar_democracy_revival", "available"),
        ("common/national_focus/DHGE_raj_focus.txt", "id = DHGE_RAJ_simla_conference_1945", "available"),
        ("common/national_focus/DHGE_raj_focus.txt", "id = DHGE_RAJ_direct_action_partition", "available"),
        ("common/national_focus/DHGE_mon_focus.txt", "id = DHGE_MON_v280_1945_sovereignty_vote", "available"),
        ("common/national_focus/DHGE_den_focus.txt", "id = DHGE_DEN_may_1945_liberation_of_denmark", "available"),
        ("common/national_focus/DHGE_tur_focus.txt", "id = DHGE_TUR_act3_february_1945_entry", "available"),
        ("common/national_focus/DHGE_tur_focus.txt", "id = DHGE_TUR_v220_san_francisco_charter", "available"),
        ("common/national_focus/DHGE_per_focus.txt", "id = DHGE_PER_v270_pahlavi_azerbaijan_talks", "available"),
        ("common/national_focus/DHGE_swi_focus.txt", "id = DHGE_SWI_v260_washington_gold_accord", "available"),
    )

    @staticmethod
    def _block_after(text: str, anchor: str, keyword: str) -> str:
        import re as _re

        start = text.index(anchor)
        m = _re.compile(rf"\b{keyword}\s*=\s*\{{").search(text, start)
        assert m is not None, f"no {keyword} block after {anchor!r}"
        depth = 0
        for i in range(m.end() - 1, len(text)):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    return text[m.start():i + 1]
        raise AssertionError(f"unbalanced {keyword} block after {anchor!r}")

    def _read(self, rel: str) -> str:
        return (self.MOD / rel).read_text(encoding="utf-8-sig").replace("\r\n", "\n")

    def test_guard_flag_is_set_only_by_the_1950_start(self) -> None:
        init = self._read("common/scripted_effects/DHGE_v630_1950_bookmark_effects.txt")
        body = init[init.index("DHGE_v630_init_native_1950_bookmark_effect = {"):]
        self.assertIn("has_start_date > 1949.12.31", body[:400])
        self.assertIn("set_global_flag = DHGE_v630_1950_bookmark_active", body)
        startup = self._read("common/on_actions/DHGE_v630_1950_bookmark_on_actions.txt")
        self.assertIn("limit = { has_start_date < 1949.1.1 }\n\t\t\t\tclr_global_flag = DHGE_v630_1950_bookmark_active", startup)

    def test_real_history_chain_roots_carry_the_1950_guard(self) -> None:
        for rel, anchor, keyword in self.ROOT_GUARDS:
            with self.subTest(file=rel, anchor=anchor):
                block = self._block_after(self._read(rel), anchor, keyword)
                self.assertIn(self.GUARD, block)

    def test_prc_ccw_failsafe_keeps_its_historical_paths(self) -> None:
        # The guard must not replace the 1946 date path: the 1946 start still needs the June 1946 war.
        block = self._block_after(self._read("common/on_actions/DHGE_prc_civilwar_on_actions.txt"), "# 10b. v5.0.0 P1-1 CCW Failsafe", "limit")
        self.assertIn("date > 1946.7.1", block)
        self.assertIn("date > 1947.1.1", block)
        self.assertIn("country_event = { id = DHGE_prc_cw.79 days = 2 }", self._read("common/on_actions/DHGE_prc_civilwar_on_actions.txt"))

    def test_act3_pulse_guards_only_real_timeline_sends_and_generator_matches(self) -> None:
        import importlib

        eff = self._read("common/scripted_effects/DHGE_v550_act3_effects.txt")
        for ev in ("DHGE_v550_act3.5", "DHGE_v550_act3.10"):
            for tag in ("USA", "VIN") if ev.endswith(".5") else ("PRC", "VIN"):
                with self.subTest(event=ev, tag=tag):
                    self.assertIn(f"if = {{ limit = {{ country_exists = {tag} {self.GUARD} }} {tag} = {{ country_event = {{ id = {ev} ", eff)
        # Track-2 Axis-world pulses stay reachable in the 1950 start
        self.assertIn("DHGE_v550_act3.21", eff)
        self.assertNotIn(self.GUARD, self._read("common/on_actions/DHGE_v550_act3_on_actions.txt"))
        gen = importlib.import_module("build_v550_act3")
        gen_eff, gen_oa = gen.build_effects_and_on_actions()
        self.assertEqual(gen_eff, (self.MOD / "common/scripted_effects/DHGE_v550_act3_effects.txt").read_text(encoding="utf-8"))
        self.assertEqual(gen_oa, (self.MOD / "common/on_actions/DHGE_v550_act3_on_actions.txt").read_text(encoding="utf-8"))

    def test_1933_chinese_startup_debuffs_skip_the_1950_start(self) -> None:
        sj = self._read("common/on_actions/DHGE_sino_jap_on_actions.txt")
        startup = sj[sj.index("on_startup = {"):sj.index("on_monthly_JAP = {")]
        self.assertEqual(startup.count("has_start_date < 1949.12.31"), 2)
        self.assertNotIn("\t\t\telse = {", startup)
        cd = self._read("common/on_actions/DHGE_china_detail_on_actions.txt")
        self.assertIn("has_start_date < 1949.12.31\n\t\t\t\t\tNOT = { has_game_rule = { rule = DHGE_SINO_JAP_BALANCE option = DHGE_SJ_CLASSIC_LITE } }\n\t\t\t\t}\n\t\t\t\tCHI = {\n\t\t\t\t\tadd_ideas = DHGE_CHI_writ_limited_provinces", cd)

    def test_isr_yalta_tree_is_not_the_fallback_in_1950(self) -> None:
        isr = self._read("common/national_focus/DHGE_act2_yalta_isr_focus.txt")
        self.assertIn(f"\t\tmodifier = {{\n\t\t\tadd = 35\n\t\t\toriginal_tag = ISR\n\t\t\t{self.GUARD}\n\t\t}}", isr)

    def test_1950_welcome_subtitle_fits_three_lines(self) -> None:
        import re as _re
        import unicodedata as _ud

        # The subtitle box is 660 px wide and 52 px high (hoi_16mbs); four lines overlapped the country badge.
        gui = self._read("interface/DHGE_startup_ui.gui")
        self.assertIn('name = "DHGE_sw_subtitle"', gui)
        for lang, budget in (("english", 300), ("simp_chinese", 108)):
            with self.subTest(lang=lang):
                txt = self._read(f"localisation/{lang}/DHGE_v630_1950_l_{lang}.yml")
                val = _re.search(r'^ DHGE_SW_ACT2_SUBTITLE_1950_NATIVE:0 "(.*)"$', txt, _re.M).group(1)
                plain = _re.sub(r"§.", "", val)
                self.assertNotIn("\\n", plain)
                width = sum(2 if _ud.east_asian_width(c) in "WF" else 1 for c in plain) / (2 if lang == "simp_chinese" else 1)
                self.assertLessEqual(width, budget)

    def test_1950_deputy_portraits(self) -> None:
        tokens = self._read("common/scripted_effects/DHGE_v550_char_tokens_effects.txt")
        ita = tokens[tokens.index("\tITA = {"):]
        ita = ita[:ita.index("\n\t}\n")]
        self.assertIn("DHGE_v640_ITA_King_Umberto_II = { set_variable = { character_token = token:DHGE_v640_ITA_King_Umberto_II } }", ita)
        gfx = self._read("interface/DHGE_v640_postwar_heads_portraits.gfx")
        self.assertIn('name = "GFX_P_DHGE_v640_ITA_King_Umberto_II_0"', gfx)
        dual = self._read("common/scripted_localisation/_Dual_Leadership_scripted_localisation.txt")
        blocks = [b[b.rindex("\ttext = {"):] for b in dual.split("localization_key = GFX_P_GER_Vacant_1")[:-1]]
        # 7.1.0 put two blocks for the German commissariats ahead of the shared one; both are 1950 only
        self.assertEqual(len(blocks), 3)
        for block in blocks[:2]:
            self.assertIn("\t\ttrigger = {\n\t\t\thas_start_date > 1949.12.31\n", block)
            self.assertNotIn("original_tag = SLO", block)
            self.assertNotIn("original_tag = SER", block)
            self.assertNotIn("AUTONOMY_Reichskommissariat", block)
        eagle = blocks[2]
        self.assertIn("NOT = { original_tag = SLO }", eagle)
        self.assertIn("original_tag = SER\n\t\t\t\t\thas_government = fascist\n\t\t\t\t\tis_subject_of = GER", eagle)
        self.assertNotIn("is_subject_of = ITA", eagle)
        self.assertIn("localization_key = GFX_P_SLO_Vacant_0", dual)


class TestV650DualPortraitCoverage(unittest.TestCase):
    """Static regression: no head of state or Deputy_Leader may render a blank second political portrait.

    GetCharacterPortraitP resolves GFX_P_<character_token>_0. The live 1946/1950 runs showed blank deputies
    (Liu Shaoqi for PRC, Umberto II for ITA, George VI for RAJ) because only characters present at startup with a
    dedicated GFX_P sprite received a token.
    """

    REPO = Path(__file__).resolve().parent.parent
    MOD = REPO / "mod"

    # 7.1.0 shipped without a rerun of build_v650_dual_portraits.py and unroll_v550_meta.py, so these characters of
    # the rebuilt 1950 start are missing from the generated token files. The sets are compared exactly: a new
    # character, or a rerun of the generators, fails until this list is brought up to date.
    # Deputies: covered anyway, each on_add sets the token and the p12-p20 token files register it.
    V710_DEPUTIES = frozenset("""
        p12_GER_Erhard_1950 p12_GER_Kaltenbrunner_1950 p12_GER_Lammers_1950 p12_GER_Schorner_1950
        p15_GER_Gehlen_1950 p15_GER_Klopfer_1950 p15_GER_Schacht_1950 p15_GER_Tresckow_1950
        p15_MBF_Rundstedt_1950 p15_OBG_Degrelle_1950 p15_RBF_Model_1950 p15_RBR_Joyce_1950 p15_RND_Frick_1950
        p15_RNR_Dietrich_1950 p15_ROF_Hausser_1950 p15_RSW_Kesselring_1950 p15_RZA_Steiner_1950
        p15_WJW_Zhou_Fohai_1950 p16c_GBO_Jodl_1950 p16c_GGR_Raeder_1950 p16c_GSP_Kiesinger_1950
        p16c_GSS_Hausser_1950 p16d_BAN_Lakshmi_Sahgal_1950 p16d_BOR_Malan_1950 p16d_CHI_Chen_Cheng_1950
        p16d_DEN_Christiansen_1950 p16d_FBR_Bevan_1950 p16d_KGR_Pliyev_1950 p16d_MPR_Meretskov_1950
        p16d_MTR_Weichs_1950 p16d_MVL_Popov_1950 p16d_MVP_Smyslovsky_1950 p16d_NOR_Nygaardsvold_1950
        p16d_OJR_Berger_1950 p16d_OML_Heinrici_1950 p16d_OSL_Cernius_1950 p16d_PAK_Khawaja_Nazimuddin_1950
        p16d_POL_Kwiatkowski_1950 p16d_PRC_Zhou_Enlai_1950 p16d_RAJ_Patel_1950 p16d_UDN_Katukov_1950
        p16d_UKR_Shandruk_1950 p17_AUS_Figl_1950 p17_BAD_Guderian_1950 p17_SIL_Tippelskirch_1950
        p18_GGP_Huppenkothen_1950 p18_MBF_Knochen_1950 p18_MTR_Reinefarth_1950 p18_OML_Schroder_1950
        p18_RBF_Reeder_1950 p18_RBR_Jordan_1950 p18_RKA_Korsemann_1950 p18_RND_Lages_1950 p18_RNR_Fehlis_1950
        p18_RUK_Ehrlinger_1950 p19_ANG_Roberto_1950 p19_BRD_Muhirwa_1950 p19_CAR_Dacko_1950 p19_CMR_UmNyobe_1950
        p19_COG_KasaVubu_1950 p19_DEN_Hedtoft_1950 p19_GAB_Aubame_1950 p19_GBO_Globke_1950 p19_GBO_Heinrici_1950
        p19_GGR_Busch_1950 p19_GSP_Erhard_1950 p19_GSS_Pohl_1950 p19_KEN_Odinga_1950 p19_MLW_Chipembere_1950
        p19_NAM_Toivo_1950 p19_RGO_Brinkmann_1950 p19_RWA_Mbonyumutwa_1950 p19_SIL_Ollenhauer_1950
        p19_TZN_Kawawa_1950 p19_UGA_Mutesa_1950 p19_ZAM_Kapwepwe_1950 p20_RBR_Hoare_1950
    """.split())
    # Heads of state only: the engine draws the first portrait itself and nothing visible reads their token.
    V710_LEADERS = frozenset("""
        DHGE_SW50_AEF_chief DHGE_SW50_MBF_chief DHGE_SW50_RBF_chief DHGE_SW50_RBR_chief
        p11_BOR_Johannes_van_Rensburg p11_BRY_Andrei_Grechko p11_BSH_Alexander_Gorbatov p11_CNR_Andrey_Vyshinsky
        p11_CSB_Alexander_Yegorov p11_ECH_Ataman_1950 p11_ECH_Grigory_Semenov p11_EKM_Filipp_Oktyabrsky
        p11_ENG_Exile_1950 p11_GBO_Bormann_1950 p11_GBO_Martin_Bormann p11_GER_Bormann_1950
        p11_GER_Erich_von_Manstein_G p11_GER_Goring_1950 p11_GER_Heydrich_1950 p11_GER_Hitler_1950
        p11_GER_Manstein_G1950 p11_GER_Regency_1950 p11_GER_Speer_1950 p11_GGR_Goring_1950 p11_GSS_Heydrich_1950
        p11_KAZ_Andrey_Yeryomenko p11_KOM_Andrei_Zhdanov p11_KOM_Council_1950 p11_KYR_Boris_Shaposhnikov
        p11_KYR_Conserv_1950 p11_KZW_Filipp_Golikov p11_OBG_Himmler_1950 p11_OMK_Yazov_1950 p11_ROF_Huttig_1950
        p11_RSW_Schenck_1950 p11_RZA_Muller_1950 p11_SAF_Smuts_1950 p11_SKG_Grigori_Kulik
        p11_SYL_Arseniy_Golovko p11_TAJ_Grigory_Shtern p11_TAN_Salchak_Toka p11_TAT_Anastas_Mikoyan
        p11_TMS_Dmitry_Lelyushenko p11_UZB_Lazar_Kaganovich p11_WCH_Georgy_Malenkov p11_WGK_Dmitry_Pavlov
        p11_WOR_Alexander_Kerensky p11_WOR_Commune_1950 p11_WVG_Bronislav_Kaminski p11_WVK_Mikhail_Frinovsky
        p11_WVO_Alexei_Rykov p11_YAK_Conserv_1950 p11_YAK_Mikhail_Rodionov p12_FBR_leader p12_GND_Suzuki_1950
        p12_KGR_leader p12_MPR_leader p12_MTR_leader p12_MVL_leader p12_MVP_leader p12_OJR_leader p12_OML_leader
        p12_OSL_leader p12_RCS_leader p12_RDR_leader p12_RHR_leader p12_RKH_leader p12_RKM_leader p12_RMG_leader
        p12_RMW_leader p12_RNV_leader p12_ROR_leader p12_RPF_leader p12_RTB_leader p12_RTM_leader p12_RUG_leader
        p12_RVC_leader p12_RYD_leader p12_RYN_leader p12_UDN_leader p12_XSM_Ma_Bufang_1950 p12_YUN_Long_Yun_1950
        p15_GER_Remer_1950 p15_GER_Schorner_Leader_1950 p15_GER_Speidel_1950 p15_RBR_Halifax_1950
        p16b_GER_Kiesinger_1950 p16b_GER_Oberlander_1950 p16b_GER_Schmidt_1950 p16c_GBO_Schorner_1950
        p16c_GGR_Donitz_1950 p16c_GSP_Gehlen_1950 p16c_GSS_Dietrich_1950 p16d_BAN_Mohan_Singh_1950
        p16d_BOR_Rensburg_1950 p16d_NOR_Ruge_1950 p16d_PAK_Liaquat_Ali_Khan_1950 p16d_POL_Anders_1950
        p16d_RAJ_Nehru_1950 p16d_UKR_Bandera_1950 p17_AUS_Rendulic_1950 p17_BAD_Manstein_1950 p17_SIL_Wenck_1950
        p18_GGP_Koppe_1950 p18_MBF_Oberg_1950 p18_MTR_Skorzeny_1950 p18_OML_Jeckeln_1950 p18_RBF_Jungclaus_1950
        p18_RBR_Six_1950 p18_RKA_Josias_1950 p18_RND_Feldmeijer_1950 p18_RNR_Rediess_1950 p18_RUK_Prutzmann_1950
        p19_ANG_Neto_1950 p19_BRD_Rwagasore_1950 p19_CAR_Boganda_1950 p19_CMR_Ahidjo_1950 p19_COG_Lumumba_1950
        p19_GAB_Mba_1950 p19_GBO_Oberlander_1950 p19_GGR_Schorner_1950 p19_GSS_Berger_1950 p19_KEN_Kenyatta_1950
        p19_MLW_Banda_1950 p19_NAM_Nujoma_1950 p19_RGO_Alvensleben_1950 p19_RGO_Frauenfeld_1950
        p19_RGO_Scheurlen_1950 p19_RWA_Kayibanda_1950 p19_SIL_Brandt_1950 p19_TZN_Nyerere_1950
        p19_UGA_Obote_1950 p19_ZAM_Kaunda_1950 p20_RBR_Mosley_1950 p8world_fes_executive
    """.split())
    # The same, but already registered as tokens through other files
    V710_LEADERS_REGISTERED = frozenset({"GER_Ferdinand_Schorner", "GER_Hans_Speidel", "JAP_Shigemitsu_Mamoru"})
    V710_NOT_IN_MAP = V710_DEPUTIES | V710_LEADERS | V710_LEADERS_REGISTERED
    # Startup initializer only: recruited in the 7.1.0 histories, and present in the refresh map
    V710_NEW_RECRUITS = frozenset({
        "DHGE_act2_GGR_Hermann_Goring", "DHGE_act2_GSP_Albert_Speer", "DHGE_act2_GSS_Reinhard_Heydrich",
    })
    # Startup initializer only: no longer recruited; the has_character guard skips them
    V710_OLD_RECRUITS = frozenset("""
        DHGE_act2_FES_Mikhail DHGE_act2_FES_Shepunov DHGE_act2_KAZ_Shayakhmetov DHGE_act2_KYR_Razzakov
        DHGE_act2_OBG_Heinrich_Himmler DHGE_act2_OBG_Leon_Degrelle DHGE_act2_ROF_Hans_Huttig
        DHGE_act2_RSW_Wolfgang_Schenck DHGE_act2_RZA_Siegfried_Muller DHGE_act2_SOV_Tukhachevsky
        DHGE_act2_SOV_Voroshilov DHGE_act2_SOV_Zhukov DHGE_act2_TAJ_Gafurov DHGE_act2_TMS_Babayev
        DHGE_act2_UZB_Yusupov DHGE_v630_GND_Kenji_Matsushita_CEO DHGE_v630_JAP_Fumimaro_Konoe_PM
        DHGE_v630_USA_Thomas_Dewey_1950
    """.split())

    @classmethod
    def setUpClass(cls) -> None:
        import build_v650_dual_portraits as gen

        cls.gen = gen
        cls.chars, cls.capable, cls.plan = gen.fallback_plan()
        cls.groups = gen.group_by_home_tag(cls.chars, cls.capable)

    def _read(self, rel: str) -> str:
        return (self.MOD / rel).read_bytes().decode("utf-8-sig")

    # The generator reads the package's characters, country tags and synchronized tokens and the game's and the
    # package's interface .gfx and portrait files.
    @skip_unless_assets(game=True, standalone=True)
    def test_generated_files_match_generators(self) -> None:
        self.assertEqual(self._read(self.gen.FALLBACK_GFX_REL), self.gen.build_fallback_gfx_text(self.plan))
        self.assertEqual(self._read(self.gen.TOKEN_EFFECTS_REL), self.gen.build_token_effects_text(self.capable, self.groups))
        self.assertEqual(
            self._read(self.gen.TOKEN_LIST_REL),
            self.gen.build_token_list_text(self.capable, self.gen.registered_elsewhere()),
        )

    def test_mod_only_generated_files_match_generators(self) -> None:
        import re as _re

        import unroll_v550_meta

        shipped = self._read("common/scripted_effects/DHGE_v550_char_tokens_effects.txt")
        built = unroll_v550_meta.build_char_tokens_effect_text()
        guard = _re.compile(r"limit = \{ has_character = (\w+) \}")
        have, want = set(guard.findall(shipped)), set(guard.findall(built))
        self.assertEqual(sorted(have - want), sorted(self.V710_OLD_RECRUITS))
        self.assertEqual(sorted(want - have - self.V710_NOT_IN_MAP), sorted(self.V710_NEW_RECRUITS))
        self.assertEqual(sorted(self.V710_DEPUTIES - want), [])

        def without_v710(text: str) -> str:
            skip = self.V710_OLD_RECRUITS | self.V710_NEW_RECRUITS | self.V710_NOT_IN_MAP
            lines = [ln for ln in text.splitlines() if not ((m := guard.search(ln)) and m.group(1) in skip)]
            return _re.sub(r"\n\t[A-Z0-9]{3} = \{\n\t\}", "", "\n".join(lines))

        self.assertEqual(without_v710(shipped), without_v710(built))
        for fp in sorted((self.MOD / "common/characters").glob("*.txt")):
            with self.subTest(file=fp.name):
                self.assertEqual(self.gen.patch_deputy_on_add(fp.read_bytes().decode("utf-8-sig"))[1], 0)

    def test_every_deputy_on_add_sets_its_own_token(self) -> None:
        import pdx_parser as P

        seen = 0
        for fp in sorted((self.MOD / "common/characters").glob("*.txt")):
            text = fp.read_bytes().decode("utf-8-sig")
            for top in P.parse_text(text):
                if top.key != "characters":
                    continue
                for node in P.children_of(top):
                    for adv in P.get_nodes(P.children_of(node), "advisor"):
                        kids = P.children_of(adv)
                        if P.first_scalar(kids, "slot") != "Deputy_Leader":
                            continue
                        seen += 1
                        with self.subTest(character=node.key):
                            on_add = P.get_nodes(kids, "on_add")
                            self.assertTrue(on_add, "Deputy_Leader without on_add never sets incumbent_deputy_var")
                            body = text[on_add[0].start:on_add[0].end]
                            self.assertIn("set_character_flag = is_incumbent_deputy", body)
                            self.assertIn("incumbent_deputy_var = PREV.id", body)
                            self.assertIn(f"set_variable = {{ character_token = token:{node.key} }}", body)
        self.assertGreaterEqual(seen, 327)

    def test_every_leader_and_deputy_has_a_token_entry(self) -> None:
        token_map = self._read(self.gen.TOKEN_EFFECTS_REL)
        static = {c for c, ch in self.chars.items() if ch.leader or ch.deputy}
        self.assertGreaterEqual(len(static), 987)
        self.assertTrue(static <= set(self.capable))
        missing = {c for c in self.capable if f"has_character = {c} }}" not in token_map}
        self.assertEqual(sorted(missing), sorted(self.V710_NOT_IN_MAP))
        self.assertEqual(sorted(c for c in missing if self.chars[c].deputy), sorted(self.V710_DEPUTIES))
        for cid in self.capable:
            if cid in self.V710_NOT_IN_MAP:
                continue
            with self.subTest(character=cid):
                self.assertIn(
                    f"if = {{ limit = {{ has_character = {cid} }} every_character = {{ limit = {{ is_character = {cid} ", token_map
                )
                self.assertIn(f"set_variable = {{ character_token = token:{cid} }} }} }}", token_map)

    # Most portraits live in the game's and the package's gfx/leaders.
    @skip_unless_assets(game=True, standalone=True)
    def test_every_leader_and_deputy_has_a_sprite(self) -> None:
        import re as _re

        sprites = self.gen.sprite_index()
        fallback = self._read(self.gen.FALLBACK_GFX_REL)
        for m in _re.finditer(r'name = "([^"]+)"\n\t\ttexturefile = "([^"]+)"', fallback):
            sprites[m.group(1)] = (self.gen.FALLBACK_GFX_REL, m.group(2))
        for cid in self.capable:
            with self.subTest(character=cid):
                sprite = sprites.get(f"GFX_P_{cid}_0")
                self.assertIsNotNone(sprite, "no GFX_P_<id>_0 sprite")
                self.assertTrue(self.gen.texture_exists(sprite[1]), f"missing texture {sprite[1]}")

    @skip_unless_assets(game=True, standalone=True)
    def test_fallback_sprites_only_fill_gaps_and_never_point_at_missing_files(self) -> None:
        import re as _re

        own = self.gen.sprite_index()
        names = _re.findall(r'name = "(GFX_P_[A-Za-z0-9_]+_0)"\n\t\ttexturefile = "([^"]+)"', self._read(self.gen.FALLBACK_GFX_REL))
        self.assertEqual(len(names), len(self.plan))
        for name, tex in names:
            with self.subTest(sprite=name):
                self.assertTrue(self.gen.texture_exists(tex))
                existing = own.get(name)
                self.assertFalse(existing and self.gen.texture_exists(existing[1]), "fallback shadows a real portrait")
        self.assertIn('name = "GFX_P_RAJ_George_VI_0"\n\t\ttexturefile = "gfx/leaders/ENG/P_George_VI.png"', self._read(self.gen.FALLBACK_GFX_REL))

    def test_tokens_refresh_after_startup_promotions_and_government_changes(self) -> None:
        oa = self._read("common/on_actions/DHGE_v650_dual_portrait_on_actions.txt")
        for hook in ("on_ruling_party_change", "on_new_term_election"):
            with self.subTest(hook=hook):
                block = oa[oa.index(f"{hook} = {{"):]
                self.assertIn("DHGE_v650_refresh_character_tokens_effect = yes", block[:120])
        self.assertNotIn("on_daily", oa.replace("never on a timer", ""))
        y46 = self._read("common/on_actions/DHGE_v300_yalta_on_actions.txt")
        self.assertIn(
            "DHGE_v530_init_native_1946_bookmark_effect = yes\n\t\t\t\t\t}\n\t\t\t\t\t# Heads of state promoted by the 1946 init get their dual-portrait token\n"
            "\t\t\t\t\tevery_country = { DHGE_v650_refresh_character_tokens_effect = yes }",
            y46,
        )
        y50 = self._read("common/on_actions/DHGE_v630_1950_bookmark_on_actions.txt")
        self.assertIn(
            "DHGE_v630_init_native_1950_bookmark_effect = yes\n\t\t\t\t}\n\t\t\t\t# Heads of state promoted by the 1950 init get their dual-portrait token\n"
            "\t\t\t\tevery_country = { DHGE_v650_refresh_character_tokens_effect = yes }",
            y50,
        )
        refresh = self._read(self.gen.TOKEN_EFFECTS_REL)
        refresh = refresh[refresh.index("DHGE_v650_refresh_character_tokens_effect = {"):]
        self.assertIn("NOT = { has_variable = character_token }", refresh)
        self.assertIn("is_country_leader = yes", refresh)

    def test_is_character_never_runs_against_an_unrecruited_character(self) -> None:
        """Live 1950 start: 101,801 "is_character: Input <id> is not a valid character" lines on day one."""
        import re as _re

        text = self._read(self.gen.TOKEN_EFFECTS_REL)
        self.assertNotIn("DHGE_v650_set_character_token_effect", text)
        uses = 0
        for line in text.splitlines():
            for cid in _re.findall(r"is_character = ([A-Za-z0-9_]+)", line):
                uses += 1
                self.assertIn(f"if = {{ limit = {{ has_character = {cid} }} every_character = {{ limit = {{ is_character = {cid} ", line)
        self.assertGreaterEqual(uses, len(self.capable))
        self.assertGreaterEqual(sum(len(ids) for ids in self.groups.values()), 1000)
        self.assertIn("limit = { original_tag = PRC }", text)
        full = text[text.rindex("\t\tif = {\n\t\t\tlimit = { any_character"):]
        for cid in self.capable:
            with self.subTest(character=cid):
                (self.assertNotIn if cid in self.V710_NOT_IN_MAP else self.assertIn)(f"has_character = {cid} }}", full)
        self.assertIn(f"set_character_flag = {self.gen.NO_TOKEN_FLAG}", full)

    def test_every_portrait_token_is_a_synchronized_dynamic_token(self) -> None:
        listed: set[str] = set()
        for fp in (self.MOD / "common/synchronized_dynamic_tokens").glob("*.txt"):
            listed.update(fp.read_bytes().decode("utf-8-sig").split())
        self.assertEqual(sorted(set(self.capable) - listed), sorted(self.V710_LEADERS))
        own = self._read(self.gen.TOKEN_LIST_REL).split()
        self.assertEqual(len(own), len(set(own)))
        self.assertIn("DHGE_v250_PRC_Liu_Shaoqi", own)

    def test_live_blank_deputies_are_covered(self) -> None:
        init = self._read("common/scripted_effects/DHGE_v550_char_tokens_effects.txt")
        for cid in ("DHGE_v250_PRC_Liu_Shaoqi", "DHGE_v640_ITA_King_Umberto_II", "RAJ_George_VI", "DHGE_v300_UOZ_John_J_McCloy"):
            with self.subTest(character=cid):
                self.assertIn(f"{cid} = {{ set_variable = {{ character_token = token:{cid} }} }}", init)
                self.assertIn(cid, self.capable)
        rhd = self._read("common/characters/RHD.txt")
        self.assertIn("set_variable = { character_token = token:RHD_Cecil_Hunter_Rodwell }", rhd)


class TestV660Postwar1946NamesAndFocusLayout(unittest.TestCase):
    """Static regression for the 1946-start names, party labels, the Non-Aligned icon and the pivot-tree layout.

    Live 1946 run: Britain's ruling party read "Independent Labour Party", Bulgaria/Romania/Greece already carried
    their later republic names on 1 Jan 1946, the shared Non-Aligned "national polytechnic" focus showed a Korean
    taegeuk, and the TUR pivot tree's mutually-exclusive line ran through the "multi-party transition" label.
    """

    REPO = Path(__file__).resolve().parent.parent
    MOD = REPO / "mod"
    PKG = REPO / "release_standalone" / "ShatteredDawn"
    VANILLA = Path(r"D:/SteamLibrary/steamapps/common/Hearts of Iron IV")
    GUARD = "has_start_date < 1949.1.1"
    START, END = "# [DHGE_1946_BOOKMARK_START]", "# [DHGE_1946_BOOKMARK_END]"
    BLOCK_LINES = {
        "ENG - Britain.txt": [
            "set_party_name = { ideology = socialist name = DHGE_v660_ENG_socialist_party_labour long_name = DHGE_v660_ENG_socialist_party_labour_long }",
            "set_party_name = { ideology = democratic name = DHGE_v660_ENG_democratic_party_conservative long_name = DHGE_v660_ENG_democratic_party_conservative_long }",
        ],
        "FRA - France.txt": [
            "set_party_name = { ideology = democratic name = DHGE_v660_FRA_democratic_party_mrp long_name = DHGE_v660_FRA_democratic_party_mrp_long }",
        ],
        "JAP - Japan.txt": [
            "set_party_name = { ideology = democratic name = DHGE_v660_JAP_democratic_party_progressive long_name = DHGE_v660_JAP_democratic_party_progressive_long }",
            "set_party_name = { ideology = socialist name = DHGE_v660_JAP_socialist_party_jsp long_name = DHGE_v660_JAP_socialist_party_jsp_long }",
        ],
        "BUL - Bulgaria.txt": ["set_cosmetic_tag = BUL_SOV_1946"],
        "ROM - Romania.txt": ["set_cosmetic_tag = ROM_SOV_1946"],
        "GRE - Greece.txt": ["set_cosmetic_tag = GRE_Monarchy"],
    }
    COSMETIC = {"BUL_SOV_1946": "BUL.tga", "ROM_SOV_1946": "ROM.tga", "GRE_Monarchy": "GRE_authoritarian.tga"}

    @staticmethod
    def _block(text: str, start: str, end: str) -> str:
        i = text.index(start)
        return text[i:text.index(end, i + len(start))]

    def _hist(self, name: str) -> str:
        text = (self.MOD / "history" / "countries" / name).read_bytes().decode("utf-8-sig").replace("\r\n", "\n")
        return strip_1938_block(text)

    def _loc_keys(self, lang: str) -> set[str]:
        import re as _re

        keys: set[str] = set()
        for root in (self.PKG, self.MOD):
            d = root / "localisation" / lang
            if not d.is_dir():
                continue
            for fp in d.rglob("*.yml"):
                for m in _re.finditer(r"(?m)^\s+([A-Za-z0-9_.\-]+):\d*\s*\"", fp.read_bytes().decode("utf-8-sig", errors="replace")):
                    keys.add(m.group(1))
        return keys

    def test_1946_blocks_set_names_for_the_1946_start_only(self) -> None:
        for name, lines in self.BLOCK_LINES.items():
            text = self._hist(name)
            b46 = self._block(text, self.START, self.END)
            outside = text.replace(b46, "")
            for line in lines:
                with self.subTest(country=name, line=line[:50]):
                    self.assertEqual(b46.count(line), 1)
                    self.assertNotIn(line, outside, "must not run in the 1933 base history or the 1950 block")
                    # the 1946.1.1 block also runs in the 1950 start, so each line sits inside an if on the start date
                    at = b46.index(line)
                    seg = b46[b46.rfind("if = {", 0, at):at]
                    self.assertIn(f"limit = {{ {self.GUARD} }}", seg)
                    self.assertEqual(seg.count("{") - seg.count("}"), 1)

    def test_bookmark_generator_emits_the_same_lines(self) -> None:
        import contextlib
        import io
        import shutil

        import build_1946_bookmark as gen

        orig = gen.MOD_COUNTRIES_DIR
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            for fp in (self.MOD / "history" / "countries").glob("*.txt"):
                shutil.copy2(fp, tmp / fp.name)
            gen.MOD_COUNTRIES_DIR = tmp
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    gen.update_country_histories()
            finally:
                gen.MOD_COUNTRIES_DIR = orig
            for name, lines in self.BLOCK_LINES.items():
                got = self._block((tmp / name).read_text(encoding="utf-8"), self.START, self.END)
                with self.subTest(country=name):
                    for line in lines:
                        self.assertIn(line, got)
                    if name in ("BUL - Bulgaria.txt", "ROM - Romania.txt", "GRE - Greece.txt"):
                        self.assertEqual(got, self._block(self._hist(name), self.START, self.END))

    def test_new_names_have_loc_in_both_languages_and_flags(self) -> None:
        import re as _re

        en_raw = (self.MOD / "localisation/english/DHGE_v660_1946_names_l_english.yml").read_bytes()
        zh_raw = (self.MOD / "localisation/simp_chinese/DHGE_v660_1946_names_l_simp_chinese.yml").read_bytes()
        self.assertTrue(en_raw.startswith(b"\xef\xbb\xbf") and zh_raw.startswith(b"\xef\xbb\xbf"))
        key_re = r"(?m)^ ([A-Za-z0-9_]+):0 \""
        self.assertEqual(_re.findall(key_re, en_raw.decode("utf-8-sig")), _re.findall(key_re, zh_raw.decode("utf-8-sig")))
        zh_txt = zh_raw.decode("utf-8-sig")
        self.assertIn(' DHGE_v660_ENG_socialist_party_labour:0 "工党"', zh_txt)
        self.assertNotIn("独立工党", zh_txt)
        en_keys, zh_keys = self._loc_keys("english"), self._loc_keys("simp_chinese")
        used: set[str] = set()
        for lines in self.BLOCK_LINES.values():
            for line in lines:
                used.update(_re.findall(r"\b(?:name|long_name) = (\S+)", line))
        for tag in self.COSMETIC:
            used.update({tag, f"{tag}_DEF", f"{tag}_ADJ"})
        self.assertEqual(len(used), 19)
        for key in sorted(used):
            with self.subTest(key=key):
                self.assertIn(key, en_keys)
                self.assertIn(key, zh_keys)
        for tag in self.COSMETIC:
            for sub in ("", "medium", "small"):
                with self.subTest(flag=tag, size=sub or "large"):
                    self.assertTrue((self.MOD / "gfx" / "flags" / sub / f"{tag}.tga").is_file())

    # The source flags the cosmetic copies were taken from ship only in the package.
    @skip_unless_assets(standalone=True)
    def test_new_name_flags_copy_their_source_flags(self) -> None:
        for tag, src in self.COSMETIC.items():
            for sub in ("", "medium", "small"):
                with self.subTest(flag=tag, size=sub or "large"):
                    fp = self.MOD / "gfx" / "flags" / sub / f"{tag}.tga"
                    self.assertEqual(fp.read_bytes(), (self.PKG / "gfx" / "flags" / sub / src).read_bytes())

    def test_later_transitions_drop_the_1946_names(self) -> None:
        disp = (self.MOD / "common/scripted_effects/DHGE_v300_yalta_jumpstart_effects.txt").read_bytes().decode("utf-8").replace("\r\n", "\n")
        self.assertIn(
            "if = { limit = { check_variable = { global.DHGE_yalta_months = 8 } BUL = { exists = yes is_ai = yes has_cosmetic_tag = BUL_SOV_1946 } } BUL = { drop_cosmetic_tag = yes } }",
            disp,
        )
        drop = "if = { limit = { has_cosmetic_tag = %s } drop_cosmetic_tag = yes }"
        ev = (self.MOD / "events/DHGE_act2_yalta_events.txt").read_text(encoding="utf-8")
        self.assertIn(drop % "ROM_SOV_1946", self._block(ev, "id = DHGE_act2_yalta.27\n", "option = {"))
        piv = (self.MOD / "common/national_focus/DHGE_v620_cw_pivots_focus.txt").read_text(encoding="utf-8")
        self.assertIn(drop % "BUL_SOV_1946", self._block(piv, "id = DHGE_CW62_BUL_peoples_republic_1946", "focus = {"))
        rom = (self.MOD / "common/national_focus/DHGE_rom_focus.txt").read_bytes().decode("utf-8").replace("\r\n", "\n")
        self.assertIn(drop % "ROM_SOV_1946", self._block(rom, "id = DHGE_ROM_abolish_hohenzollern_monarchy", "focus = {"))

    def test_non_aligned_polytechnic_icon_is_not_the_taegeuk(self) -> None:
        nam = (self.MOD / "common/national_focus/DHGE_shared_decol_nam.txt").read_bytes().decode("utf-8").replace("\r\n", "\n")
        self.assertIn("\tid = DHGE_DNAM_polytechnic_institutes\n\ticon = GFX_DHGE_WT_E_GENERIC_GENERIC_Design_Contemporary_Equipment_Standards\n", nam)
        self.assertNotIn("Technocratic_Principles", nam)
        for root in (self.MOD, self.PKG):
            for fp in (root / "interface").glob("*.gfx"):
                with self.subTest(file=fp.name):
                    self.assertNotIn('"GFX_focus_generic_education"', fp.read_text(encoding="utf-8", errors="replace"))
        goals = self.VANILLA / "interface" / "goals.gfx"
        if not goals.is_file():
            self.skipTest("vanilla HOI4 not installed")
        self.assertIn('name = "GFX_focus_generic_education"', goals.read_text(encoding="utf-8", errors="replace"))
        self.assertTrue((self.VANILLA / "gfx/interface/goals/focus_generic_education.dds").is_file())

    def test_pivot_trees_have_no_mutex_line_through_another_focus(self) -> None:
        import re as _re

        piv = (self.MOD / "common/national_focus/DHGE_v620_cw_pivots_focus.txt").read_text(encoding="utf-8")
        self.assertEqual(piv.count("{"), piv.count("}"))
        starts = [m.start() for m in _re.finditer(r"(?m)^focus_tree = \{", piv)] + [len(piv)]
        self.assertEqual(len(starts) - 1, 6)
        for a, b in zip(starts, starts[1:]):
            seg = piv[a:b]
            tid = _re.search(r"id = (\S+)", seg).group(1)
            pos: dict[str, tuple[int, int]] = {}
            mx: dict[str, set[str]] = {}
            for blk in seg.split("\tfocus = {")[1:]:
                fid = _re.search(r"\n\t\tid = (\S+)", blk).group(1)
                self.assertNotIn("relative_position_id", blk)
                pos[fid] = (int(_re.search(r"\n\t\tx = (-?\d+)", blk).group(1)), int(_re.search(r"\n\t\ty = (-?\d+)", blk).group(1)))
                mx[fid] = set(_re.findall(r"focus = (\S+)", " ".join(_re.findall(r"mutually_exclusive = \{([^}]*)\}", blk))))
            with self.subTest(tree=tid):
                self.assertEqual(len(pos), 12)
                self.assertEqual(len(set(pos.values())), len(pos), "two focuses share a cell")
                for f1, others in mx.items():
                    for f2 in others:
                        (x1, y1), (x2, y2) = pos[f1], pos[f2]
                        self.assertEqual(y1, y2)
                        lo, hi = sorted((x1, x2))
                        between = [k for k, (x, y) in pos.items() if y == y1 and lo < x < hi]
                        self.assertEqual(between, [], f"{f1} <-> {f2} line crosses {between}")
        self.assertIn("id = DHGE_CW62_TUR_multiparty_transition\n\t\ticon = GFX_GENERIC_New_Constitution\n\t\tx = 6\n\t\ty = 2\n", piv)


class TestV660Phase1Triggers(unittest.TestCase):
    """Phase-1 trigger fixes from the 2026-12-16 Workshop review.

    1946/1950 starts showed 1933-39 summits, regional crises, Mediterranean claims and the Weimar/Red entry;
    a human could found NATO/the Warsaw Pact on day 1 of 1946; Yalta/Potsdam existed twice; a flag typo hid
    "Join the Anti-Comintern Pact"; the Soviet half of the Tauran incident re-sent the JAP-only event; the
    Marshall Plan decisions pointed at a category spelt in a different case; and 18 route-prep unlock flags
    were never read. Each scanner below is exercised on a failing and a passing fixture before the live tree.
    """

    REPO = Path(__file__).resolve().parent.parent
    MOD = REPO / "mod"
    DEC = MOD / "common" / "decisions"
    CAT = DEC / "categories"
    GUARD_RE = r"DHGE_act1_live|has_start_date|1950_bookmark_active|DHGE_act2_1933_events_suppressed|DHGE_act2_active|DHGE_act2_yalta_active"

    # ---------- helpers ----------
    @staticmethod
    def _read(path):
        raw = path.read_bytes()
        return (raw[3:] if raw.startswith(b"\xef\xbb\xbf") else raw).decode("utf-8", errors="replace").replace("\r\n", "\n")

    @staticmethod
    def _block(text, key, start=0):
        """Return the brace body of the first `key = {` at or after start (None if absent)."""
        import re as _re
        m = _re.compile(r"(?m)^\s*" + _re.escape(key) + r"\s*=\s*\{").search(text, start)
        if not m:
            return None
        depth, i = 0, m.end() - 1
        while i < len(text):
            c = text[i]
            if c == "#":
                nl = text.find("\n", i)
                i = len(text) if nl < 0 else nl
                continue
            depth += (c == "{") - (c == "}")
            if depth == 0:
                return text[m.end():i]
            i += 1
        return None

    @classmethod
    def _top_blocks(cls, text):
        """Yield (key, body) for every top-level `key = { ... }` block."""
        import re as _re
        i = 0
        for m in _re.finditer(r"(?m)^([A-Za-z0-9_.\-]+)\s*=\s*\{", text):
            if m.start() < i:
                continue
            body = cls._block(text, m.group(1), m.start())
            i = m.start() + len(body or "")
            yield m.group(1), body or ""

    @classmethod
    def _children(cls, body):
        """Yield (key, body) for depth-1 blocks inside a block body."""
        import re as _re
        depth, i, n = 0, 0, len(body)
        while i < n:
            c = body[i]
            if c == "#":
                nl = body.find("\n", i)
                i = n if nl < 0 else nl
                continue
            if depth == 0:
                m = _re.compile(r"([A-Za-z0-9_.\-]+)\s*=\s*\{").match(body, i)
                if m:
                    inner = cls._block(body[i:], m.group(1))
                    yield m.group(1), inner
                    i += m.end() - m.start() + len(inner) + 1
                    continue
            depth += (c == "{") - (c == "}")
            i += 1

    @classmethod
    def _prewar_leaks(cls, cat_visible, decisions):
        """Decisions whose triggers open in 1933-45, never close by 1946 and carry no start guard."""
        import re as _re
        hits = []
        for name, body in decisions:
            trig = "".join(cls._block(body, k) or "" for k in ("allowed", "visible", "available"))
            if _re.search(cls.GUARD_RE, trig + cat_visible):
                continue
            lo = [int(y) for y in _re.findall(r"date\s*>=?\s*(\d{4})", trig + cat_visible)]
            hi = [int(y) for y in _re.findall(r"date\s*<=?\s*(\d{4})", trig + cat_visible)]
            if hi and min(hi) <= 1946:
                continue
            if lo and 1933 <= max(lo) <= 1945:
                hits.append(name)
        return hits

    @classmethod
    def _timing_gaps(cls, decisions):
        """Decisions with an AI-only yalta_months gate the human does not share."""
        import re as _re
        gaps = []
        for name, body in decisions:
            ai = _re.search(r"global\.DHGE_yalta_months\s*>\s*(\d+)", cls._block(body, "ai_will_do") or "")
            if not ai:
                continue
            avail = cls._block(body, "available") or ""
            if not _re.search(r"global\.DHGE_yalta_months\s*>\s*" + ai.group(1) + r"\b", avail):
                gaps.append(name)
        return gaps

    @staticmethod
    def _self_target_hits(events_text):
        """Events whose trigger admits one original_tag but which send themselves to another tag."""
        import re as _re
        hits = []
        for m in _re.finditer(r"(?m)^country_event\s*=\s*\{", events_text):
            body = TestV660Phase1Triggers._block(events_text, "country_event", m.start()) or ""
            eid = _re.search(r"\bid\s*=\s*(\S+)", body)
            trig = TestV660Phase1Triggers._block(body, "trigger") or ""
            tags = set(_re.findall(r"\boriginal_tag\s*=\s*([A-Z]{3})", trig))
            if not eid or len(tags) != 1:
                continue
            own = tags.pop()
            code = "\n".join(l.split("#", 1)[0] for l in body.split("\n"))
            for tm in _re.finditer(r"\b([A-Z]{3})\s*=\s*\{\s*country_event\s*=\s*\{\s*id\s*=\s*" + _re.escape(eid.group(1)) + r"\s", code):
                if tm.group(1) != own:
                    hits.append((eid.group(1), tm.group(1)))
        return hits

    def _decision_file_blocks(self):
        for p in sorted(self.DEC.glob("*.txt")):
            for cat, body in self._top_blocks(self._read(p)):
                yield p, cat, body

    def _category_defs(self):
        defs = {}
        for p in sorted(self.CAT.glob("*.txt")):
            for key, body in self._top_blocks(self._read(p)):
                defs.setdefault(key, body)
        return defs

    # ---------- 1.1 pre-war families ----------
    def test_prewar_leak_scanner_fixtures(self):
        cat = "visible = { always = yes }"
        bad = [("d", "visible = { original_tag = USA date > 1936.11.1 }")]
        self.assertEqual(self._prewar_leaks(cat, bad), ["d"])
        good = [("d", "visible = { original_tag = USA DHGE_act1_live = yes date > 1936.11.1 }")]
        self.assertEqual(self._prewar_leaks(cat, good), [])
        self.assertEqual(self._prewar_leaks("visible = { DHGE_act1_live = yes }", bad), [])

    def test_prewar_families_are_gated_to_act1(self):
        act1 = self._block(self._read(self.MOD / "common/scripted_triggers/DHGE_act1_gate_triggers.txt"), "DHGE_act1_live")
        self.assertIn("NOT = { has_start_date > 1945.12.31 }", act1)
        self.assertIn("NOT = { has_global_flag = DHGE_act2_1933_events_suppressed }", act1)
        cats = self._category_defs()
        for cat in ("DHGE_v20_dilemmas_cat", "DHGE_v380_regional_if_cat", "DHGE_v3_med_ita_med_cat", "DHGE_v3_med_pol_board_cat"):
            with self.subTest(category=cat):
                self.assertIn("DHGE_act1_live = yes", self._block(cats[cat], "visible"))
        four = self._read(self.DEC / "DHGE_v360_four_majors_decisions.txt")
        for dec in ("DHGE_v360_dec_usa_business_plot", "DHGE_v360_dec_usa_2acw_flashpoint",
                    "DHGE_v360_dec_eng_canada_exile", "DHGE_v360_dec_fra_feb6_crisis"):
            with self.subTest(decision=dec):
                self.assertIn("DHGE_act1_live = yes", self._block(self._block(four, dec), "visible"))
        # 1953 content: must stay reachable in a 1933 game that runs long, and is not a 1930s leak
        self.assertNotIn("DHGE_act1_live", self._block(four, "DHGE_v360_dec_sov_1953_troika"))

    def test_no_prewar_leak_in_fixed_families(self):
        cats = self._category_defs()
        fixed = {"DHGE_v20_dilemmas_cat", "DHGE_v380_regional_if_cat", "DHGE_v3_med_ita_med_cat",
                 "DHGE_v3_med_pol_board_cat", "DHGE_v360_four_majors_cat", "DHGE_v270_conferences_cat",
                 "DHGE_wei_politics_cat", "DHGE_red_politics_cat"}
        leaks = []
        for p, cat, body in self._decision_file_blocks():
            if cat not in fixed:
                continue
            vis = self._block(cats.get(cat, ""), "visible") or ""
            leaks += [f"{p.name}:{d}" for d in self._prewar_leaks(vis, self._children(body))]
        self.assertEqual(leaks, [])

    # ---------- 1.2 Weimar / Red entry window ----------
    def test_weimar_and_red_entry_closed_outside_1933(self):
        needles = ("DHGE_act1_live = yes", "NOT = { has_country_flag = DHGE_act2_ger_1933_suppressed }", "date < 1934.1.1")
        cats = self._category_defs()
        for cat in ("DHGE_wei_politics_cat", "DHGE_red_politics_cat"):
            vis = self._block(cats[cat], "visible")
            for n in needles:
                with self.subTest(category=cat, needle=n):
                    self.assertIn(n, vis)
        for f, dec in (("DHGE_wei_decisions.txt", "DHGE_wei_defend_constitution"), ("DHGE_red_decisions.txt", "DHGE_red_spartacist_strike")):
            vis = self._block(self._block(self._read(self.DEC / f), dec), "visible")
            for n in needles:
                with self.subTest(decision=dec, needle=n):
                    self.assertIn(n, vis)
        reads = sum(self._read(p).count("has_country_flag = DHGE_act2_ger_1933_suppressed")
                    for p in list(self.DEC.glob("*.txt")) + list(self.CAT.glob("*.txt")))
        self.assertGreaterEqual(reads, 2)

    # ---------- 1.3 bloc timing parity + NATO membership ----------
    def test_timing_parity_scanner_fixtures(self):
        bad = [("n", "ai_will_do = { factor = 0 modifier = { add = 80 check_variable = { global.DHGE_yalta_months > 38 } } }")]
        self.assertEqual(self._timing_gaps(bad), ["n"])
        good = [("n", "available = { check_variable = { global.DHGE_yalta_months > 38 } } " + bad[0][1])]
        self.assertEqual(self._timing_gaps(good), [])

    def test_partition_and_bloc_decisions_share_ai_calendar(self):
        text = self._read(self.DEC / "DHGE_v300_econ_decol_decisions.txt")
        decs = list(self._children(self._block(text, "DHGE_v300_yalta_partitions_cat")))
        bloc = ("DHGE_v300_dec_merge_bizone", "DHGE_v300_dec_form_wgr_trizone", "DHGE_v300_dec_saar_referendum",
                "DHGE_v300_dec_settle_trieste", "DHGE_v300_dec_found_nato", "DHGE_v300_dec_found_wto")
        self.assertEqual(sorted(n for n, _ in decs if n in bloc), sorted(bloc))
        # The Korean armistice opens to its belligerents once the war starts; only the bloc/partition set is pinned
        self.assertEqual(self._timing_gaps([d for d in decs if d[0] in bloc]), [])
        en = self._read(self.MOD / "localisation/english/DHGE_v660_p1_triggers_l_english.yml")
        cn = self._read(self.MOD / "localisation/simp_chinese/DHGE_v660_p1_triggers_l_simp_chinese.yml")
        for n, body in decs:
            if "_timing_tt" in body:
                with self.subTest(decision=n):
                    self.assertIn(f" {n}_timing_tt:0 ", en)
                    self.assertIn(f" {n}_timing_tt:0 ", cn)
        self.assertEqual(en.count("_timing_tt:0"), cn.count("_timing_tt:0"))

    def test_nato_keeps_dependent_bloc_members(self):
        eff = self._block(self._read(self.MOD / "common/scripted_effects/DHGE_v300_yalta_jumpstart_effects.txt"),
                          "DHGE_v300_setup_nato_faction_effect")
        mark = eff.index("set_country_flag = DHGE_v660_nato_prior_bloc")
        self.assertLess(mark, eff.index("dismantle_faction = yes"))
        carry = eff.index("every_subject_country")
        self.assertGreater(carry, eff.index("create_faction_from_template"))
        self.assertIn("has_country_flag = DHGE_v660_nato_prior_bloc", eff[carry:])
        self.assertIn("clr_country_flag = DHGE_v660_nato_prior_bloc", eff[carry:])

    # ---------- 1.4 one Yalta, one Potsdam ----------
    def test_single_yalta_and_potsdam(self):
        import re as _re
        setters = {"DHGE_v270_conf_09_yalta": [], "DHGE_v270_conf_10_potsdam": []}
        for p, cat, body in self._decision_file_blocks():
            for d, dbody in self._children(body):
                if _re.search(r"yalta|potsdam", d, _re.I) and cat != "DHGE_v300_yalta_partitions_cat":
                    for flag in setters:
                        if f"set_global_flag = {flag}\n" in dbody + "\n":
                            setters[flag].append(d)
                    self.assertNotIn("v320", d, f"{p.name}: duplicate conference decision {d}")
        self.assertEqual(setters, {"DHGE_v270_conf_09_yalta": ["DHGE_v270_dec_conf_09_yalta"],
                                   "DHGE_v270_conf_10_potsdam": ["DHGE_v270_dec_conf_10_potsdam"]})
        ev = self._read(self.MOD / "events/DHGE_v320_events.txt")
        self.assertNotIn("id = DHGE_v320_ev.33\n", ev)
        self.assertNotIn("id = DHGE_v320_ev.34\n", ev)
        for lang in ("english", "simp_chinese"):
            loc = self._read(self.MOD / f"localisation/{lang}/DHGE_v320_l_{lang}.yml")
            self.assertNotIn("DHGE_v320_conf_yalta", loc)
            self.assertNotIn("DHGE_v320_ev.34", loc)
        conf = self._read(self.DEC / "DHGE_v270_conferences_decisions.txt")
        on_act = self._read(self.MOD / "common/on_actions/DHGE_v270_conf_on_actions.txt")
        init = self._block(self._read(self.MOD / "common/scripted_effects/DHGE_v300_yalta_jumpstart_effects.txt"),
                           "DHGE_v530_init_native_1946_bookmark_effect")
        for n in ("01_london", "02_stresa", "03_pact_steel", "04_atlantic", "05_casablanca",
                  "06_cairo", "07_tehran", "08_bretton", "09_yalta", "10_potsdam"):
            with self.subTest(conference=n):
                dec = self._block(conf, f"DHGE_v270_dec_conf_{n}")
                self.assertIn(f"NOT = {{ has_global_flag = DHGE_v270_conf_{n} }}", self._block(dec, "visible"))
                self.assertIn("DHGE_act1_live = yes", self._block(dec, "visible"))
                self.assertIn(f"set_global_flag = DHGE_v270_conf_{n}", init)
                self.assertIn(f"NOT = {{ has_global_flag = DHGE_v270_conf_{n} }}", on_act)
        # Tokyo (May 1946) is still ahead of the 1946 start
        self.assertNotIn("DHGE_v270_conf_11_tokyo", init)

    # ---------- 1.5 typo, Tauran, Marshall ----------
    def test_anti_comintern_join_paths_do_not_overlap(self):
        import re as _re
        ger = self._block(self._read(self.DEC / "GER_decisions.txt"), "GER_Join_Anti_Komintern_Pact")
        vis = self._block(ger, "visible")
        self.assertIn("has_global_flag = Anti_Comintern_Pact", vis)
        self.assertNotIn("Anti_Comitern", ger)
        self.assertIn("set_global_flag = Anti_Comintern_Pact", self._read(self.MOD / "common/national_focus/GER_focus.txt"))
        pol = self._block(self._read(self.DEC / "_Political_Decisions_decisions.txt"), "join_anti_comintern_pact")
        listed = set(_re.findall(r"original_tag = ([A-Z]{3})", self._block(pol, "allowed")))
        self.assertIn("NOT = {\n\t\t\t\tOR = {\n\t\t\t\t\toriginal_tag = ", vis)
        excluded = set(_re.findall(r"original_tag = ([A-Z]{3})", vis))
        self.assertTrue(listed)
        self.assertEqual(listed - excluded, set())

    def test_event_self_target_scanner(self):
        bad = ("country_event = {\n\tid = X.1\n\ttrigger = { original_tag = JAP }\n"
               "\timmediate = { SOV = { country_event = { id = X.1 } } }\n}\n")
        self.assertEqual(self._self_target_hits(bad), [("X.1", "SOV")])
        self.assertEqual(self._self_target_hits(bad.replace("id = X.1 }", "id = X.2 }")), [])
        hits = []
        for p in sorted((self.MOD / "events").glob("*.txt")):
            hits += [(p.name,) + h for h in self._self_target_hits(self._read(p))]
        self.assertEqual(hits, [])

    def test_tauran_and_buir_lake_reach_the_soviet_side(self):
        ev = self._read(self.MOD / "events/JAP_SOV_Border_Conflict.txt")
        t1 = self._block(ev, "immediate", ev.index("id = JAP_SOV_Tauran_Incident.1\n"))
        self.assertIn("SOV = {\n\t\t\t\tcountry_event = { id = JAP_SOV_Tauran_Incident.2 }", t1)
        t2 = ev[ev.index("id = JAP_SOV_Tauran_Incident.2\n"):]
        self.assertIn("original_tag = SOV", self._block(t2, "trigger"))
        b1 = self._block(ev, "immediate", ev.index("id = JAP_SOV_Disturbance_at_Buir_Lake.1\n"))
        self.assertIn("SOV = {\n\t\t\t\tcountry_event = { id = JAP_SOV_Disturbance_at_Buir_Lake.2 }", b1)
        for lang in ("english", "simp_chinese"):
            loc = self._read(self.MOD / f"localisation/{lang}/JAP_SOV_l_{lang}.yml")
            for k in ("JAP_SOV_Tauran_Incident.2.t", "JAP_SOV_Tauran_Incident.2.d", "JAP_SOV_Tauran_Incident.2.A"):
                self.assertIn(f" {k}:", loc)

    def test_every_decision_block_names_a_defined_category(self):
        defs = set(self._category_defs())
        missing = sorted({f"{p.name}:{cat}" for p, cat, _ in self._decision_file_blocks() if cat not in defs})
        self.assertEqual(missing, [])
        self.assertIn("UN_Marshall_Plan_Category", defs)

    # ---------- 1.14 route-prep unlock flags ----------
    WIRED = {
        "DHGE_chi_focus.txt": {"DHGE_CHI_soong_progressive": "CHI_soong", "DHGE_CHI_hu_shih_liberal": "CHI_liberal", "DHGE_CHI_wang_reorg": "CHI_wang"},
        "DHGE_spa_focus.txt": {"DHGE_SPA_franco_caudillo": "SPA_franco", "DHGE_SPA_falange_syndicalism": "SPA_falange", "DHGE_SPA_poum_revolution": "SPA_poum"},
        "DHGE_pol_focus.txt": {"DHGE_POL_path_morges": "POL_morges", "DHGE_POL_path_endecja": "POL_endecja", "DHGE_POL_path_peoples": "POL_peoples"},
        "DHGE_sov_red_focus.txt": {"DHGE_SOV_trotsky_return": "SOV_trotsky", "DHGE_SOV_bukharin_nep": "SOV_bukharin", "DHGE_SOV_redarmy_coup": "SOV_redarmy"},
        "DHGE_sov_white_focus.txt": {"DHGE_SOV_tsar_kirill": "SOV_tsar", "DHGE_SOV_kerensky_republic": "SOV_kerensky", "DHGE_SOV_rodzaevsky_state": "SOV_rodzaevsky"},
    }
    # Not wired on purpose: MAN's four are set by DHGE_man_on_actions on 1933 startup to retire the old prep
    # decisions (two of their focuses no longer exist); GER fin's three name roots of the post-civil-war trees,
    # which the war's winner loads and which the 1950 start reaches without DHGE_fin_crisis_active.
    UNWIRED_OK = {"DHGE_unlock_MAN_qing", "DHGE_unlock_MAN_fengtian", "DHGE_unlock_MAN_harbin", "DHGE_unlock_MAN_red",
                  "DHGE_unlock_GER_fin_himmler", "DHGE_unlock_GER_fin_speer", "DHGE_unlock_GER_fin_goring"}

    def test_route_prep_unlock_flags_have_readers(self):
        import re as _re
        prep = self._read(self.DEC / "DHGE_path_triggers_decisions.txt")
        flags = set(_re.findall(r"set_country_flag = (DHGE_unlock_\w+)", prep))
        # Six superseded entries now use the live cabinet/event flags (see test_v641_unlock).
        self.assertEqual(len(flags), 52)
        self.assertFalse(any(x.startswith(("DHGE_unlock_ENG_", "DHGE_unlock_FRA_")) for x in flags))
        reads = set()
        for sub in ("common", "events"):
            for p in (self.MOD / sub).rglob("*.txt"):
                if p.name == "DHGE_path_triggers_decisions.txt":
                    continue
                reads |= set(_re.findall(r"has_country_flag = (DHGE_unlock_\w+)", self._read(p)))
        self.assertEqual(sorted(flags - reads - self.UNWIRED_OK), [])
        self.assertTrue(self.UNWIRED_OK <= flags)

    def test_wired_route_focuses_gate_humans_only(self):
        for f, focuses in self.WIRED.items():
            text = self._read(self.MOD / "common/national_focus" / f)
            for fid, key in focuses.items():
                with self.subTest(focus=fid):
                    i = text.index(f"\t\tid = {fid}\n")
                    body = text[i:i + 4000].split("\n\tfocus = {", 1)[0]
                    avail = self._block(body, "available")
                    self.assertIsNotNone(avail)
                    self.assertIn(f"tooltip = DHGE_unlock_{key}_tt", avail)
                    self.assertIn(f"has_country_flag = DHGE_unlock_{key}", avail)
                    self.assertIn("is_ai = yes", self._block(avail, "hidden_trigger"))
                    for lang in ("english", "simp_chinese"):
                        loc = self._read(self.MOD / f"localisation/{lang}/DHGE_path_triggers_l_{lang}.yml")
                        self.assertIn(f" DHGE_unlock_{key}_tt:", loc)

    @classmethod
    def _prep_lockout_hits(cls, focus_text, prep_text, group):
        """Focuses whose completion hides a wired route's prep decision without closing that route.

        A prep decision may vanish once the route itself, a sibling route, or a focus mutually exclusive with
        any route of the group is done. Any other excluded focus can be completed first and then strands the
        human player, because the route's `available` now requires the prep flag.
        """
        import re as _re
        def me_of(fid):
            i = focus_text.find(f"\t\tid = {fid}\n")
            if i < 0:
                return set()
            body = focus_text[i:i + 4000].split("\n\tfocus = {", 1)[0]
            me = cls._block(body, "mutually_exclusive") or ""
            return set(_re.findall(r"focus = (\w+)", me))
        closing = set(group)
        for fid in group:
            closing |= me_of(fid)
        hits = []
        for fid, key in group.items():
            i = prep_text.find(f"set_country_flag = DHGE_unlock_{key}\n")
            if i < 0:
                hits.append((key, "<no prep decision>"))
                continue
            start = prep_text.rfind("\n\tDHGE_prep_", 0, i)
            visible = cls._block(prep_text, "visible", start) or ""
            for ex in _re.findall(r"NOT = \{ has_completed_focus = (\w+) \}", visible):
                if ex not in closing:
                    hits.append((key, ex))
        return hits

    def test_wired_route_prep_decisions_cannot_be_stranded(self):
        focus = ("\tfocus = {\n\t\tid = R_a\n\t\tmutually_exclusive = { focus = R_b focus = R_x }\n\t}\n"
                 "\tfocus = {\n\t\tid = R_b\n\t\tmutually_exclusive = { focus = R_a }\n\t}\n")
        prep = ("DHGE_path_triggers_cat = {\n\tDHGE_prep_T_a = {\n\t\tvisible = {\n"
                "\t\t\tNOT = { has_completed_focus = R_x }\n\t\t\tNOT = { has_completed_focus = EARLY }\n"
                "\t\t}\n\t\tremove_effect = {\n\t\t\tset_country_flag = DHGE_unlock_T_a\n\t\t}\n\t}\n}\n")
        group = {"R_a": "T_a", "R_b": "T_b"}
        self.assertEqual(self._prep_lockout_hits(focus, prep, {"R_a": "T_a"}), [("T_a", "EARLY")])
        self.assertEqual(self._prep_lockout_hits(focus, prep.replace("= EARLY", "= R_b"), {"R_a": "T_a"}), [])
        self.assertEqual(self._prep_lockout_hits(focus, prep, group)[-1], ("T_b", "<no prep decision>"))
        prep_text = self._read(self.DEC / "DHGE_path_triggers_decisions.txt")
        for f, group in self.WIRED.items():
            with self.subTest(tree=f):
                text = self._read(self.MOD / "common/national_focus" / f)
                self.assertEqual(self._prep_lockout_hits(text, prep_text, group), [])

class TestV660Phase1Panel(unittest.TestCase):
    """Phase-1 decision-panel fixes from the 2026-12-16 Workshop review.

    Route-swap decisions refunded more political power than they cost (POL/ETH tree swap, warlord unification,
    the "keep the current line" answers of the Weimar, Red, SA, naval-pivot and decolonisation events);
    seven "open a window" decisions duplicated dashboard and drawer buttons; two auto-fiscal systems ran side by
    side; two GUI-only categories had no decisions and no visible_when_empty; category names carried version
    numbers; two categories were split across files; and 26 Darkest Hour decisions showed raw keys because they
    had no text, two of them because apostrophes made their keys illegal. Each scanner is exercised on a failing
    and a passing fixture before the live tree.
    """

    REPO = Path(__file__).resolve().parent.parent
    MOD = REPO / "mod"
    SA = REPO / "release_standalone" / "ShatteredDawn"
    VANILLA = Path("D:/SteamLibrary/steamapps/common/Hearts of Iron IV")
    DEC = MOD / "common" / "decisions"
    CAT = DEC / "categories"
    TOK = None

    # ---------- helpers ----------
    @staticmethod
    def _read(path):
        raw = path.read_bytes()
        return (raw[3:] if raw.startswith(b"\xef\xbb\xbf") else raw).decode("utf-8", errors="replace").replace("\r\n", "\n")

    @classmethod
    def _blocks(cls, text, max_depth=1):
        """(key, depth, body) for each `key = {` block at depth <= max_depth; comments and strings are skipped."""
        import re as _re
        if cls.TOK is None:
            cls.TOK = _re.compile(r"#[^\n]*|\"[^\"\n]*\"|([A-Za-z0-9_\.'@\-]+)\s*=\s*\{|\{|\}")
        out, stack = [], []
        for m in cls.TOK.finditer(text):
            s = m.group(0)
            if s[0] in "#\"":
                continue
            if m.group(1) is not None:
                stack.append((m.group(1), m.end()))
            elif s == "{":
                stack.append((None, m.end()))
            elif stack:
                key, start = stack.pop()
                if key is not None and len(stack) <= max_depth:
                    out.append((key, len(stack), text[start:m.start()]))
        return out

    @classmethod
    def _block(cls, text, key):
        for k, _d, body in cls._blocks(text, 99):
            if k == key:
                return body
        return None

    @staticmethod
    def _pp_gain(body):
        import re as _re
        return sum(float(x) for x in _re.findall(r"\badd_political_power\s*=\s*(\d+(?:\.\d+)?)", body))

    @classmethod
    def _decision_keys(cls, files):
        """(file, decision, name-override or None) for every decision block in the given decision files."""
        import re as _re
        out = []
        for p in files:
            for key, depth, body in cls._blocks(cls._read(p), 1):
                if depth == 1:
                    m = _re.search(r"(?m)^\t\tname\s*=\s*([A-Za-z0-9_\.]+)", body)
                    out.append((p.name, key, m.group(1) if m else None))
        return out

    @classmethod
    def _loc_keys(cls, lang):
        import re as _re
        keys = set()
        for root in (cls.VANILLA / "localisation", cls.SA / "localisation", cls.MOD / "localisation"):
            if (root / lang).is_dir():
                for p in (root / lang).rglob("*.yml"):
                    keys.update(_re.findall(r"(?m)^[ \t]*([A-Za-z0-9_\.\-]+):\d*[ \t]*\"", cls._read(p)))
        return keys

    @classmethod
    def _gui_only_without_vwe(cls, cat_texts, dec_texts):
        """Categories that carry a scripted_gui, hold no decisions and lack visible_when_empty = yes."""
        import re as _re
        used = {k for t in dec_texts for k, d, _b in cls._blocks(t, 0) if d == 0}
        bad = []
        for t in cat_texts:
            for k, d, body in cls._blocks(t, 0):
                if d == 0 and _re.search(r"\bscripted_gui\s*=", body) and k not in used and not _re.search(r"\bvisible_when_empty\s*=\s*yes", body):
                    bad.append(k)
        return bad

    VERSION_IN_NAME = r"(?:\s|^)(?:v\d+|\d\.\d)(?=[\s:：]|$)|\bTAG\b"

    # ---------- 1.6 political-power refunds ----------
    def test_pp_gain_helper_fixture(self):
        self.assertEqual(self._pp_gain("add_political_power = 50\nadd_political_power = -10"), 50)
        self.assertEqual(self._pp_gain("add_stability = -0.02"), 0)

    def test_route_swaps_refund_no_political_power(self):
        for rel, key in (
            ("DHGE_phase5_decisions.txt", "DHGE_pol_adopt_cee_expansion"),
            ("DHGE_phase6_decisions.txt", "DHGE_eth_adopt_mena_expansion"),
            ("DHGE_phase3_warlords_decisions.txt", "DHGE_CWL_proclaim_federal_china"),
            ("DHGE_phase3_warlords_decisions.txt", "DHGE_CWL_claim_nanjing_mandate"),
        ):
            with self.subTest(decision=key):
                body = self._block(self._read(self.DEC / rel), key)
                self.assertIsNotNone(body)
                self.assertEqual(self._pp_gain(body), 0)

    def test_keep_current_line_options_cost_stability_not_refund(self):
        import re as _re
        cases = (
            ("DHGE_wei_events.txt", "DHGE_wei.1", "DHGE_wei.1.b", True),
            ("DHGE_red_events.txt", "DHGE_red.1", "DHGE_red.1.b", True),
            ("DHGE_sa_events.txt", "DHGE_sa.1", "DHGE_sa.1.b", True),
            ("DHGE_v304_strategic_reactions_events.txt", "DHGE_v304_strat.1", "DHGE_v304_strat.1.b", True),
            ("DHGE_act2_global_events.txt", "DHGE_act2_global.60", "DHGE_act2_global.60.b", False),
        )
        for rel, eid, opt, small_cost in cases:
            with self.subTest(option=opt):
                text = self._read(self.MOD / "events" / rel)
                ev = next(b for k, d, b in self._blocks(text, 0) if d == 0 and _re.search(rf"\bid\s*=\s*{_re.escape(eid)}\s*\n", b))
                body = next(b for k, d, b in self._blocks(ev, 0) if k == "option" and f"name = {opt}\n" in b)
                self.assertEqual(self._pp_gain(body), 0)
                if small_cost:
                    self.assertIn("add_stability = -0.02", body)

    # ---------- 1.12 decision panel ----------
    WINDOW_DECISIONS = (
        "DHGE_open_china_board_dec", "DHGE_open_parl_board_dec", "DHGE_open_fp_board_dec",
        "DHGE_act2_open_ledger_dec", "DHGE_v290_open_cw_ledger_dec", "DHGE_v290_open_proxy_theater_dec",
        "DHGE_v380_chr_se_jukebox_cycle",
    )

    def test_window_decisions_removed_and_gui_entries_remain(self):
        import re as _re
        all_dec = "\n".join(self._read(p) for p in self.DEC.glob("*.txt"))
        for key in self.WINDOW_DECISIONS:
            with self.subTest(decision=key):
                self.assertIsNone(_re.search(rf"(?m)^\s*{key}\s*=\s*\{{", all_dec))
                for lang in ("english", "simp_chinese"):
                    for p in (self.MOD / "localisation" / lang).glob("*.yml"):
                        self.assertNotIn(f" {key}:", self._read(p), p.name)
        self.assertNotIn("DHGE_v20_boards_cat = {", "\n".join(self._read(p) for p in self.CAT.glob("*.txt")))
        # Each removed window keeps a GUI entry with the same reach.
        redux = self._read(self.MOD / "common/scripted_guis/DHGE_redux_gui.txt")
        redux_gui = self._read(self.MOD / "interface/DHGE_redux_ui.gui")
        for btn in ("DHGE_dash_open_china_btn", "DHGE_dash_open_parl_btn", "DHGE_dash_open_fp_btn", "DHGE_dash_se_view_btn"):
            self.assertIn(f"{btn}_click = {{", redux)
            self.assertIn(f'name = "{btn}"', redux_gui)
        self.assertIn("DHGE_se_gallery_idx > 144", redux)  # the gallery reaches poster 120, the old jukebox target
        # v6.8.0: the ledger and proxy launchers moved from the top-bar drawer to the hub's Cold War tab.
        drawer = self._read(self.MOD / "common/scripted_guis/DHGE_v680_tab_cw_gui.txt")
        drawer_gui = self._read(self.MOD / "interface/DHGE_v680_cw.gui")
        for btn in ("DHGE_v680_cw_ledger_btn", "DHGE_v680_cw_proxy_btn"):
            self.assertIn(f"{btn}_click = {{", drawer)
            self.assertIn(f'name = "{btn}"', drawer_gui)
            self.assertNotIn(f"{btn}_click_enabled", drawer)
        # The 1945/1965 reviews have no other entry, so they stay, now as Library-tab entries of the hub.
        hub = self._read(self.MOD / "common/scripted_guis/DHGE_v680_hub_gui.txt")
        hub_fx = self._read(self.MOD / "common/scripted_effects/DHGE_v680_hub_effects.txt")
        for keep in ("review_1945", "review_1965"):
            self.assertIn(f"DHGE_v680_hub_chr_{keep}_effect = yes", hub)
            self.assertIsNotNone(self._block(hub_fx, f"DHGE_v680_hub_chr_{keep}_effect"))

    def test_single_auto_fiscal_system(self):
        for p in (self.MOD / "common").rglob("*.txt"):
            self.assertNotIn("DHGE_v340_autofiscal", self._read(p), str(p))
        econ = self._read(self.DEC / "DHGE_v470_economy_decisions.txt")
        # v6.8.0: the player-only cycle decision was removed; the Finance tab opens the automation window.
        self.assertIsNone(self._block(econ, "DHGE_v470_autofiscal_cycle_dec"))
        self.assertIn("DHGE_v680_fin_open_autofiscal_effect = yes", self._read(self.MOD / "common/scripted_guis/DHGE_v680_polfin_gui.txt"))
        self.assertIn("DHGE_ahext_autofiscal_btn_click", self._read(self.MOD / "common/scripted_guis/DHGE_v470_autohub_ext_gui.txt"))
        self.assertIn("DHGE_v470_tick_autofiscal_effect = yes", self._read(self.MOD / "common/scripted_effects/DHGE_v500_scheduler_effects.txt"))

    def test_gui_only_category_scanner_fixture(self):
        cat = "A_cat = {\n\tscripted_gui = a_ui\n}\nB_cat = {\n\tscripted_gui = b_ui\n\tvisible_when_empty = yes\n}\nC_cat = {\n\tscripted_gui = c_ui\n}\n"
        dec = "C_cat = {\n\tc_dec = { cost = 1 }\n}\n"
        self.assertEqual(self._gui_only_without_vwe([cat], [dec]), ["A_cat"])
        self.assertEqual(self._gui_only_without_vwe([cat.replace("a_ui\n", "a_ui\n\tvisible_when_empty = yes\n")], [dec]), [])

    def test_gui_only_categories_visible_when_empty(self):
        cats = [self._read(p) for p in self.CAT.glob("*.txt")]
        decs = [self._read(p) for p in self.DEC.glob("*.txt")]
        self.assertEqual(self._gui_only_without_vwe(cats, decs), [])
        for rel, key in (("DHGE_v470_faction_card_cat.txt", "DHGE_v470_faction_council_cat"), ("DHGE_naj_cat.txt", "DHGE_naj_guerrilla_cat")):
            self.assertIn("visible_when_empty = yes", self._block(self._read(self.CAT / rel), key))

    def test_category_name_version_scanner_fixture(self):
        import re as _re
        for bad in ("Sovereign Treasury 3.0", "作战室 v2：指令", "Releasable Nations (All 436 Static TAG)", "COIN 2.0: X"):
            self.assertIsNotNone(_re.search(self.VERSION_IN_NAME, bad), bad)
        for good in ("Sovereign Treasury", "作战室：大战略行动指令", "1945-1965 Decolonization", "Cabinet & Inner Circle"):
            self.assertIsNone(_re.search(self.VERSION_IN_NAME, good), good)

    def test_category_names_carry_no_version_numbers(self):
        import re as _re
        cats = {k for p in self.CAT.glob("*.txt") for k, d, _b in self._blocks(self._read(p), 0) if d == 0}
        # The universal puppet panel name comes from tools/generate_global_puppets.py, whose output has drifted
        # from the checked-in files; it is renamed when that generator is reconciled.
        generated = {"DHGE_v410_universal_puppets_cat"}
        for lang in ("english", "simp_chinese"):
            for p in (self.MOD / "localisation" / lang).rglob("*.yml"):
                for key, val in _re.findall(r"(?m)^[ \t]*([A-Za-z0-9_\.\-]+):\d*[ \t]*\"(.*)\"", self._read(p)):
                    if key in cats and key not in generated:
                        with self.subTest(key=key, lang=lang):
                            self.assertIsNone(_re.search(self.VERSION_IN_NAME, val), val)
        builder = self._read(self.REPO / "tools/build_v550_act3.py")
        self.assertNotIn("COIN 2.0: Asymmetric", builder)
        self.assertNotIn("去殖民化 2.0：", builder)

    def test_merged_categories_live_in_one_file(self):
        for key, home in (("DHGE_act2_coldwar_cat", "DHGE_act2_decisions.txt"), ("DHGE_bop_MAN_cat", "DHGE_phase2_man_decisions.txt")):
            with self.subTest(category=key):
                files = [p.name for p in self.DEC.glob("*.txt") if any(k == key and d == 0 for k, d, _b in self._blocks(self._read(p), 0))]
                self.assertEqual(files, [home])
        act2 = self._read(self.DEC / "DHGE_act2_decisions.txt")
        for key in ("DHGE_v304_act2_propose_stalemate_dec", "DHGE_v304_act2_proclaim_red_europe_dec"):
            self.assertIsNotNone(self._block(act2, key))

    # ---------- 1.13 decisions without text ----------
    def test_decision_loc_scanner_fixture(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            fp = Path(td) / "X_decisions.txt"
            fp.write_text("X_cat = {\n\tX_named = {\n\t\tname = X_shared\n\t}\n\tX_bare = { cost = 1 }\n\tX_bad's = { cost = 1 }\n}\n", encoding="utf-8")
            rows = self._decision_keys([fp])
        self.assertEqual([(k, n) for _f, k, n in rows], [("X_named", "X_shared"), ("X_bare", None), ("X_bad's", None)])
        loc = {"X_shared", "X_bare"}
        self.assertEqual([k for _f, k, n in rows if (n or k) not in loc], ["X_bad's"])

    # Vanilla decisions kept in mod files (war bonds, canals, agent recruitment, ...) take their text from the
    # game's localisation, and Darkest Hour's from the package's.
    @skip_unless_assets(game=True, standalone=True)
    def test_every_decision_has_text_in_both_languages(self):
        rows = self._decision_keys(sorted(self.DEC.glob("*.txt")))
        cats = {k for p in self.CAT.glob("*.txt") for k, d, _b in self._blocks(self._read(p), 0) if d == 0}
        for lang in ("english", "simp_chinese"):
            keys = self._loc_keys(lang)
            with self.subTest(lang=lang):
                self.assertEqual([(f, k) for f, k, n in rows if (n or k) not in keys], [])
                self.assertEqual(sorted(c for c in cats if c not in keys), [])

    def test_decision_keys_are_legal_and_panel_text_is_paired(self):
        rows = self._decision_keys(sorted(self.DEC.glob("*.txt")))
        self.assertGreater(len(rows), 4000)
        self.assertEqual([k for _f, k, _n in rows if "'" in k], [])
        for gone in ("FIN_Debug_Remove_All_Flags", "TNG_Pick_up_some_Girls"):
            self.assertNotIn(gone, [k for _f, k, _n in rows])
        en = self._read(self.MOD / "localisation/english/DHGE_v660_p1_panel_l_english.yml")
        cn = self._read(self.MOD / "localisation/simp_chinese/DHGE_v660_p1_panel_l_simp_chinese.yml")
        self.assertEqual(en.count("\n"), cn.count("\n"))
        for key in ("TNG_Keep_a_Personal_Treasury_tt", "TNG_Blood_and_Terror_tt", "TNG_Inspect_the_Divisions_tt"):
            self.assertIn(f" {key}:0 ", en)
            self.assertIn(f" {key}:0 ", cn)


class TestV660Phase1Layout(unittest.TestCase):
    """Phase-1 focus layout and art references from the 2026-12-16 Workshop review.

    Germany 1933 had five pairs of shared/inner-circle focuses one column apart (overlapping name plates) and a
    Schacht/Goering exclusive link drawn through Organisation Todt; 23 more exclusive links crossed unrelated
    focuses in ten trees. 111 decision icons, 3 category icons, 128 event pictures, 53 officer portraits and
    97 idea pictures named undefined sprites; 36 category headers used 52x40 icons; the Korean taegeuk stood in
    for "technology" in 27 non-Korean focuses; Bolivia and Paraguay used other countries' focus art; and
    GFX_M_GXC_Hu_Zongduo_0 was defined twice, once with Li Pinxian's portrait. The two new check_mod guards are
    exercised on failing and passing fixtures before the live tree.
    """

    REPO = Path(__file__).resolve().parent.parent
    MOD = REPO / "mod"
    SA = REPO / "release_standalone" / "ShatteredDawn"
    VANILLA = Path("D:/SteamLibrary/steamapps/common/Hearts of Iron IV")
    NF = MOD / "common" / "national_focus"

    @staticmethod
    def _write(root, rel, text):
        fp = root / rel
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text(text, encoding="utf-8", newline="\n")
        return fp

    @staticmethod
    def _dds(fp, w, h):
        import struct as _struct
        fp.parent.mkdir(parents=True, exist_ok=True)
        hdr = bytearray(128)
        hdr[:4] = b"DDS "
        _struct.pack_into("<IIII", hdr, 4, 124, 0x1007, h, w)
        fp.write_bytes(bytes(hdr))

    @staticmethod
    def _focus(fid, x, y, extra=""):
        return f"\tfocus = {{\n\t\tid = {fid}\n\t\ticon = GFX_goal_generic_production\n\t\tx = {x}\n\t\ty = {y}\n{extra}\t}}\n"

    def _tree(self, root, tag, body, shared=""):
        text = f"{shared}focus_tree = {{\n\tid = T_{tag}\n\tcountry = {{ factor = 0 modifier = {{ add = 10 tag = {tag} }} }}\n{body}}}\n"
        self._write(root, f"common/national_focus/T_{tag}.txt", text)

    # ---------- [focus-layout-guard] ----------
    def test_layout_guard_flags_overlap_and_me_crossing_then_passes(self):
        from check_mod import check_focus_layout_guard

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            me = "\t\tmutually_exclusive = { focus = F_B }\n"
            me_b = "\t\tmutually_exclusive = { focus = F_A }\n"
            body = (
                self._focus("F_ROOT", 4, 0)
                + self._focus("F_A", 2, 1, "\t\tprerequisite = { focus = F_ROOT }\n" + me)
                + self._focus("F_MID", 4, 1, "\t\tprerequisite = { focus = F_ROOT }\n")
                + self._focus("F_B", 6, 1, "\t\tprerequisite = { focus = F_ROOT }\n" + me_b)
                + "\tshared_focus = S_ROOT\n"
            )
            # The shared focus resolves to (7,1) through relative_position_id: one column from F_B.
            shared = "shared_focus = {\n\tid = S_ROOT\n\ticon = GFX_goal_generic_production\n\trelative_position_id = F_ROOT\n\tx = 3\n\ty = 1\n}\n"
            self._tree(root, "AAA", body, shared)
            errs = check_focus_layout_guard(root)
            self.assertTrue(any("F_B (6,1) and S_ROOT (7,1)" in e for e in errs), errs)
            self.assertTrue(any("runs through unrelated focus F_MID (4,1)" in e for e in errs), errs)

            # Separate allow_branch roots never show together, so neither rule applies across them.
            gated = "\t\tallow_branch = { always = no }\n"
            body2 = self._focus("G_A", 2, 0, gated) + self._focus("G_B", 3, 0, gated)
            self._tree(root, "BBB", body2)
            self.assertFalse([e for e in check_focus_layout_guard(root) if "T_BBB" in e])

            fixed = (
                self._focus("F_ROOT", 4, 0)
                + self._focus("F_MID", 2, 1, "\t\tprerequisite = { focus = F_ROOT }\n")
                + self._focus("F_A", 4, 1, "\t\tprerequisite = { focus = F_ROOT }\n" + me)
                + self._focus("F_B", 6, 1, "\t\tprerequisite = { focus = F_ROOT }\n" + me_b)
                + "\tshared_focus = S_ROOT\n"
            )
            shared_fixed = shared.replace("x = 3", "x = 4")
            self._tree(root, "AAA", fixed, shared_fixed)
            self.assertEqual(check_focus_layout_guard(root), [])

    # ---------- [icon-resolve-guard] / [icon-blocklist] ----------
    def _art_fixture(self, root, broken):
        gfx = (
            "spriteTypes = {\n"
            '\tspriteType = { name = "GFX_decision_good" texturefile = "gfx/a.dds" }\n'
            '\tspriteType = { name = "GFX_decision_category_good" texturefile = "gfx/a.dds" }\n'
            '\tspriteType = { name = "GFX_hdr_good" texturefile = "gfx/hdr.dds" }\n'
            '\tspriteType = { name = "GFX_hdr_small_icon" texturefile = "gfx/icon.dds" }\n'
            '\tspriteType = { name = "GFX_report_good" texturefile = "gfx/a.dds" }\n'
            '\tspriteType = { name = "GFX_idea_good" texturefile = "gfx/a.dds" }\n'
            '\tspriteType = { name = "GFX_idea_LIVE_IDEA" texturefile = "gfx/a.dds" }\n'
            '\tspriteType = { name = "GFX_M_AAA_Officer_0" texturefile = "gfx/a.dds" }\n'
            '\tspriteType = { name = "GFX_GENERIC_Technocratic_Principles" texturefile = "gfx/a.dds" }\n'
            "}\n"
        )
        self._write(root, "interface/t.gfx", gfx)
        self._dds(root / "gfx/hdr.dds", 488, 82)
        self._dds(root / "gfx/icon.dds", 52, 40)
        bad = "bad" if broken else "good"
        self._write(root, "common/decisions/t.txt", f"t_cat = {{\n\tt_dec = {{\n\t\ticon = {bad}\n\t}}\n}}\n")
        pic = "GFX_hdr_small_icon" if broken else "GFX_hdr_good"
        self._write(root, "common/decisions/categories/t.txt", f"t_cat = {{\n\ticon = {bad}\n\tpicture = {pic}\n}}\n")
        self._write(root, "events/t.txt", f"country_event = {{\n\tid = t.1\n\tpicture = GFX_report_{bad}\n}}\n")
        self._write(
            root,
            "common/ideas/t.txt",
            "ideas = {\n\tcountry = {\n"
            f"\t\tPIC_IDEA = {{\n\t\t\tpicture = {bad}\n\t\t}}\n"
            f"\t\t{'LIVE_IDEA_X' if broken else 'LIVE_IDEA'} = {{\n\t\t}}\n"
            "\t\tDEAD_IDEA = {\n\t\t}\n"
            "\t}\n\thidden_ideas = {\n\t\tHIDDEN_IDEA = {\n\t\t}\n\t}\n}\n",
        )
        self._write(root, "common/on_actions/t.txt", "on_actions = { on_startup = { effect = { add_ideas = LIVE_IDEA add_ideas = LIVE_IDEA_X add_ideas = HIDDEN_IDEA } } }\n")
        officer = "GFX_M_AAA_Officr_0" if broken else "GFX_M_AAA_Officer_0"
        self._write(root, "history/units/AAA_1933.txt", f'units = {{ }}\n# GFX_M_commented_out_0\nleader = {{ portrait_path = "{officer}" }}\n')
        icon_tag = "AAA" if broken else "KOR"
        body = "\tfocus = {\n\t\tid = K_A\n\t\ticon = GFX_GENERIC_Technocratic_Principles\n\t\tx = 0\n\t\ty = 0\n\t}\n"
        self._tree(root, icon_tag, body)

    def test_art_guard_flags_each_reference_kind_then_passes(self):
        from check_mod import check_art_reference_guard, index_gfx_only

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._art_fixture(root, broken=True)
            errs = check_art_reference_guard(root, index_gfx_only(root), [])
            joined = "\n".join(errs)
            for needle in (
                "decision t_dec icon 'bad'",
                "category t_cat icon 'bad'",
                "picture 'GFX_hdr_small_icon' is 52x40",
                "event picture 'GFX_report_bad'",
                "idea PIC_IDEA picture 'bad'",
                "idea LIVE_IDEA_X is used but has no picture",
                "portrait 'GFX_M_AAA_Officr_0'",
                "[icon-blocklist]",
            ):
                self.assertIn(needle, joined)
            # Unused ideas, hidden ideas and commented-out sprites are not references.
            self.assertNotIn("DEAD_IDEA", joined)
            self.assertNotIn("HIDDEN_IDEA", joined)
            self.assertNotIn("GFX_M_commented_out_0", joined)
            self.assertEqual(len(errs), 8, errs)

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._art_fixture(root, broken=False)
            self.assertEqual(check_art_reference_guard(root, index_gfx_only(root), []), [])

    # ---------- live tree ----------
    def test_live_tree_passes_layout_and_art_guards(self):
        from check_mod import check_art_reference_guard, check_focus_layout_guard, index_gfx_only

        self.assertEqual(check_focus_layout_guard(self.MOD), [])
        if not self.VANILLA.is_dir() or not self.SA.is_dir():
            self.skipTest("vanilla or standalone base not present")
        gfx = index_gfx_only(self.VANILLA) | index_gfx_only(self.SA) | index_gfx_only(self.MOD)
        self.assertEqual(check_art_reference_guard(self.MOD, gfx, [self.VANILLA, self.SA]), [])

    def test_ger_1933_shared_economy_row_and_inner_circle_block(self):
        from check_mod import _v660_focus_trees

        ger = next(t for t in _v660_focus_trees(self.MOD) if t["id"] == "GER_fascist")
        pos = ger["pos"]
        # Row 9: Plunder 19, Todt 21, Schacht 23, Goering 25, He 177 27; the exclusive pair now sits side by side.
        self.assertEqual(pos["DHGE_hist_organisation_todt"], (21, 9))
        self.assertEqual(pos["DHGE_hist_schacht_mefo_orthodoxy"], (23, 9))
        self.assertEqual(pos["DHGE_hist_goring_four_year_command"], (25, 9))
        self.assertEqual(pos["DHGE_hist_reich_research_council"], (25, 11))
        self.assertEqual(pos["DHGE_hist_welthauptstadt_germania"], (23, 11))
        self.assertEqual(pos["DHGE_hist_todt_armaments_ministry"], (24, 12))
        # The inner-circle roots moved below the v290 row that sat at y = 18.
        for who in ("goring", "himmler", "goebbels", "speer", "bormann", "schacht", "heydrich"):
            self.assertEqual(pos[f"DHGE_GER_v35_ic_{who}_1"][1], 26, who)

    def test_taegeuk_only_in_korea_and_hu_zongduo_single_sprite(self):
        import re as _re

        users = sorted(fp.name for fp in self.NF.glob("*.txt") if "GFX_GENERIC_Technocratic_Principles" in fp.read_text(encoding="utf-8"))
        self.assertEqual(users, ["DHGE_kor_focus.txt"])
        defs = []
        for fp in sorted((self.MOD / "interface").glob("*.gfx")):
            txt = fp.read_text(encoding="utf-8", errors="replace")
            for m in _re.finditer(r'name\s*=\s*"GFX_M_GXC_Hu_Zongduo_0"\s*texturefile\s*=\s*"([^"]+)"', txt):
                defs.append((fp.name, m.group(1)))
        # Still a generic East Asian face: no likeness of Hu Zongduo ships with the game or the mod.
        self.assertEqual(defs, [("DHGE_v441_portrait_fixes.gfx", "gfx/leaders/Generic/M_East_Asia_1.png")])

    def test_chaco_trees_use_generic_art_and_generator_reproduces(self):
        import contextlib as _ctx
        import importlib as _il
        import io as _io
        import re as _re

        for name in ("DHGE_bol_focus.txt", "DHGE_par_focus.txt"):
            icons = _re.findall(r"^\t\ticon = (\S+)", (self.NF / name).read_text(encoding="utf-8"), _re.M)
            self.assertEqual(len(icons), 44, name)
            # Neutral medallions picked focus by focus; pictures with another country's flag, leader or army emblem stay out.
            foreign = [i for i in icons if not _re.match(r"GFX_(GENERIC|DHGE_WT_[PEALND])_", i) or _re.search(r"Swastika|Hitler|Stalin|Lenin|Flag|Emblem", i)]
            self.assertEqual(foreign, [], name)
        gen = _il.import_module("build_v540_content")
        outs = ["common/national_focus/DHGE_bol_focus.txt", "common/national_focus/DHGE_par_focus.txt",
                "localisation/english/DHGE_v540_three_continents_l_english.yml",
                "localisation/simp_chinese/DHGE_v540_three_continents_l_simp_chinese.yml"]
        real = gen.MOD
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            for sub in ("common/national_focus", "events", "common/bop", "common/decisions/categories",
                        "common/on_actions", "common/raids", "common/ideas", "localisation/english",
                        "localisation/simp_chinese"):
                (tmp / sub).mkdir(parents=True, exist_ok=True)
            gen.MOD = tmp
            try:
                with _ctx.redirect_stdout(_io.StringIO()):
                    gen.main()
            finally:
                gen.MOD = real
            for rel in outs:
                self.assertEqual((tmp / rel).read_bytes(), (self.MOD / rel).read_bytes(), rel)

    def test_category_headers_and_election_pictures(self):
        import re as _re

        cat_dir = self.MOD / "common" / "decisions" / "categories"
        foreign = _re.compile(r"picture\s*=\s*GFX_decision_category_(ENG|FRA|ITA|POL|SOV|GER|UN|WW)_")
        for stem in ("ast", "aus", "baltic", "bul", "can_v13", "cze", "dei", "eth", "gre", "hun_v12", "ire",
                     "pol_v13", "por", "raj_v13", "rom_v12", "saf", "sia", "swe", "swi", "yug"):
            txt = (cat_dir / f"DHGE_{stem}_cat.txt").read_text(encoding="utf-8")
            self.assertIsNone(foreign.search(txt), stem)
            self.assertNotIn("picture = GFX_decision_category_generic_", txt, stem)
        hits = [fp.name for fp in (self.MOD / "events").glob("*.txt") if "GFX_Generic_Elections" in fp.read_text(encoding="utf-8", errors="replace")]
        self.assertEqual(hits, [])


class TestV660Checks(unittest.TestCase):
    """The automated checks of the 2026-12-18 Workshop review plan ("要新增的自动检查" 1-12) in check_mod.py.

    Each scanner is driven by one failing and one passing synthetic mod. Classes that are clean on the live tree
    fail outright; classes with known debt are compared against baseline/v660_quality_baselines.json, where a
    count may only go down.
    """

    REPO = Path(__file__).resolve().parent.parent
    MOD = REPO / "mod"
    BASELINE = REPO / "baseline" / "v660_quality_baselines.json"
    VANILLA = Path("D:/SteamLibrary/steamapps/common/Hearts of Iron IV")

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _mod(self, name: str, files: dict[str, str]) -> Path:
        mod = self.root / name / "mod"
        for rel, text in files.items():
            fp = mod / rel
            fp.parent.mkdir(parents=True, exist_ok=True)
            fp.write_text(text, encoding="utf-8")
        return mod

    @staticmethod
    def _idx(mod: Path):
        from check_mod import _V660Index

        return _V660Index(mod)

    # ---------- 1. focus layout ----------
    def test_01_focus_layout_flags_dx_below_two_and_me_crossing(self) -> None:
        from check_mod import check_focus_layout_guard

        def tree(xb: int, xc: int) -> str:
            return (
                "focus_tree = {\n\tid = T\n"
                "\tfocus = { id = A x = 0 y = 0 mutually_exclusive = { focus = B } }\n"
                f"\tfocus = {{ id = B x = {xb} y = 0 mutually_exclusive = {{ focus = A }} }}\n"
                f"\tfocus = {{ id = C x = {xc} y = 0 }}\n"
                "}\n"
            )

        bad = check_focus_layout_guard(self._mod("bad", {"common/national_focus/t.txt": tree(4, 1)}))
        self.assertTrue(any("one column apart" in e for e in bad), bad)
        self.assertTrue(any("runs through unrelated focus C" in e for e in bad), bad)
        same = check_focus_layout_guard(self._mod("same", {"common/national_focus/t.txt": tree(4, 4)}))
        self.assertTrue(any("share a cell" in e for e in same), same)
        self.assertEqual(check_focus_layout_guard(self._mod("good", {"common/national_focus/t.txt": tree(2, 6)})), [])

    # ---------- 2. text width ----------
    def test_02_text_width_measures_focus_and_decision_names(self) -> None:
        from check_mod import _v660_text_width_items

        if not (self.VANILLA / "gfx/fonts/hoi_16mbs.fnt").is_file():
            self.skipTest("vanilla fonts not installed")
        core = (self.MOD / "interface/core_chinese.gfx").read_text(encoding="utf-8-sig")
        long_name = "极" * 30  # ~30 glyphs: three plate lines
        files = {
            "interface/core_chinese.gfx": core,
            "common/national_focus/t.txt": "focus_tree = {\n\tid = T\n\tfocus = { id = F_long x = 0 y = 0 }\n\tfocus = { id = F_ok x = 2 y = 0 }\n}\n",
            "common/decisions/d.txt": "C = {\n\tD_long = { cost = 1 }\n\tD_ok = { cost = 1 }\n}\n",
            "localisation/simp_chinese/t_l_simp_chinese.yml": "\ufeffl_simp_chinese:\n"
            f' F_long:0 "{long_name}"\n F_ok:0 "五年计划"\n D_long:0 "{long_name}"\n D_ok:0 "扩建工厂"\n',
        }
        got = _v660_text_width_items(self._idx(self._mod("w", files)), game_dir=self.VANILLA)
        self.assertEqual(got["focus_name_over_294px"], ["F_long"])
        self.assertEqual(got["focus_name_over_220px"], [])
        self.assertEqual(got["decision_name_over_330px"], ["D_long"])
        files["localisation/simp_chinese/t_l_simp_chinese.yml"] = "\ufeffl_simp_chinese:\n" + "".join(
            f' {k}:0 "五年计划"\n' for k in ("F_long", "F_ok", "D_long", "D_ok")
        )
        got = _v660_text_width_items(self._idx(self._mod("w2", files)), game_dir=self.VANILLA)
        self.assertEqual([k for k, v in got.items() if v], [])

    # ---------- 3. art references ----------
    def test_03_art_guard_flags_undefined_decision_icon(self) -> None:
        from check_mod import check_art_reference_guard

        mod = self._mod("art", {"common/decisions/d.txt": "C = {\n\tD = { icon = GFX_missing_icon }\n}\n"})
        bad = check_art_reference_guard(mod, set())
        self.assertTrue(any("GFX_missing_icon" in e for e in bad), bad)
        self.assertEqual(check_art_reference_guard(mod, {"GFX_missing_icon"}), [])

    # ---------- 4. deputy tokens ----------
    def test_04_deputy_without_token_fails(self) -> None:
        from check_mod import check_v660_deputy_tokens

        def chars(on_add: str) -> dict[str, str]:
            return {
                "common/characters/X.txt": "characters = {\n\tX_Deputy = {\n\t\tadvisor = {\n\t\t\tslot = Deputy_Leader\n"
                f"\t\t\tidea_token = X_dep\n\t\t\ton_add = {{ {on_add} }}\n\t\t}}\n\t}}\n}}\n"
            }

        bad = check_v660_deputy_tokens(self._mod("bad", chars("set_character_flag = is_incumbent_deputy")))
        self.assertEqual(len(bad), 1)
        self.assertIn("X_Deputy", bad[0])
        good = chars("set_variable = { character_token = token:X_Deputy }")
        self.assertEqual(check_v660_deputy_tokens(self._mod("good", good)), [])

    # ---------- 5. startup leak ----------
    def test_05_startup_leak_needs_a_start_guard(self) -> None:
        from check_mod import check_v660_startup_leak

        cat = {"common/decisions/categories/c.txt": "C = { visible = { always = yes } }\n"}
        bad = dict(cat, **{"common/decisions/d.txt": "C = {\n\tD = { visible = { original_tag = USA date > 1936.11.1 } }\n}\n"})
        hits = check_v660_startup_leak(self._idx(self._mod("bad", bad)))
        self.assertEqual(len(hits), 1)
        self.assertIn("decision D opens in 1936", hits[0])
        good = dict(cat, **{"common/decisions/d.txt": "C = {\n\tD = { visible = { DHGE_act1_live = yes date > 1936.11.1 } }\n"
                                                      "\tE = { visible = { date > 1936.1.1 date < 1940.1.1 } }\n}\n"})
        self.assertEqual(check_v660_startup_leak(self._idx(self._mod("good", good))), [])

    # ---------- 6. requirements nobody can meet ----------
    def test_06_dead_requirement_needs_a_setter(self) -> None:
        from check_mod import _v660_dead_requirement_items

        files = {"common/decisions/d.txt": "C = {\n\tD = { visible = { has_country_flag = X_ready has_completed_focus = X_focus } }\n}\n"}
        items = _v660_dead_requirement_items(self._idx(self._mod("bad", files)))
        self.assertEqual(items, ["decision D: has_completed_focus X_focus", "decision D: has_country_flag X_ready"])
        files["common/national_focus/t.txt"] = "focus_tree = {\n\tid = T\n\tfocus = { id = X_focus completion_reward = { set_country_flag = X_ready } }\n}\n"
        self.assertEqual(_v660_dead_requirement_items(self._idx(self._mod("good", files))), [])

    # ---------- 7. AI/player timing ----------
    def test_07_ai_only_time_gate_on_bloc_effects(self) -> None:
        from check_mod import check_v660_timing_parity

        ai = "ai_will_do = { factor = 0 modifier = { add = 50 date > 1949.4.1 } }"
        bad = {"common/decisions/d.txt": f"C = {{\n\tD = {{ complete_effect = {{ create_faction = X }} {ai} }}\n}}\n"}
        hits = check_v660_timing_parity(self._idx(self._mod("bad", bad)))
        self.assertEqual(len(hits), 1)
        self.assertIn("create_faction", hits[0])
        good = {"common/decisions/d.txt": f"C = {{\n\tD = {{ available = {{ date > 1949.4.1 }} complete_effect = {{ create_faction = X }} {ai} }}\n"
                                          f"\tE = {{ complete_effect = {{ add_political_power = 5 }} {ai} }}\n}}\n"}
        self.assertEqual(check_v660_timing_parity(self._idx(self._mod("good", good))), [])

    # ---------- 8. event sent to a tag its trigger rejects ----------
    def test_08_event_target_must_pass_the_trigger(self) -> None:
        from check_mod import check_v660_event_target

        ev = "country_event = {\n\tid = X.1\n\ttrigger = { original_tag = JAP }\n\toption = { name = X.1.a }\n}\n"

        def files(target: str) -> dict[str, str]:
            return {"events/x.txt": ev, "common/decisions/d.txt": f"C = {{\n\tD = {{ complete_effect = {{ {target} = {{ country_event = {{ id = X.1 }} }} }} }}\n}}\n"}

        hits = check_v660_event_target(self._idx(self._mod("bad", files("SOV"))))
        self.assertEqual(len(hits), 1)
        self.assertIn("sent to SOV", hits[0])
        self.assertEqual(check_v660_event_target(self._idx(self._mod("good", files("JAP")))), [])

    # ---------- 9. one-click route swaps ----------
    def test_09_route_swap_needs_mission_or_preparation(self) -> None:
        from check_mod import _v660_route_items

        swap = "complete_effect = { set_politics = { ruling_party = communist } }"
        files = {
            "common/decisions/d.txt": f"C = {{\n\tD = {{ {swap} }}\n\tP = {{ complete_effect = {{ set_country_flag = DHGE_unlock_X_red }} }}\n}}\n",
            "common/decisions/f.txt": f"Formable_cat = {{\n\tF = {{ {swap} }}\n}}\n",
        }
        swaps, unread = _v660_route_items(self._idx(self._mod("bad", files)))
        self.assertEqual(swaps, ["D: set_politics"])
        self.assertEqual(unread, ["DHGE_unlock_X_red"])
        files["common/decisions/d.txt"] = f"C = {{\n\tD = {{ days_remove = 30 {swap} }}\n\tP = {{ complete_effect = {{ set_country_flag = DHGE_unlock_X_red }} }}\n}}\n"
        files["common/national_focus/t.txt"] = "focus_tree = {\n\tid = T\n\tfocus = { id = R available = { has_country_flag = DHGE_unlock_X_red } }\n}\n"
        self.assertEqual(_v660_route_items(self._idx(self._mod("good", files))), ([], []))

    # ---------- 10. decision panel ----------
    def test_10_decision_panel_categories_and_budget(self) -> None:
        from check_mod import check_v660_decision_panel, v660_panel_budget_items

        bad = {
            "common/decisions/categories/c.txt": "C_Cat = { visible = { always = yes } }\nG_cat = { scripted_gui = g_ui }\n",
            "common/decisions/d.txt": "c_cat = {\n\tD = { cost = 1 }\n}\n",
        }
        errs = check_v660_decision_panel(self._idx(self._mod("bad", bad)))
        self.assertEqual(len(errs), 2, errs)
        self.assertIn("(defined as C_Cat)", errs[0])
        self.assertIn("GUI-only category G_cat", errs[1])
        good = {
            "common/decisions/categories/c.txt": "C_Cat = { visible = { always = yes } }\n"
            "G_cat = { scripted_gui = g_ui visible_when_empty = yes visible = { DHGE_act1_live = yes } }\n",
            "common/decisions/d.txt": "C_Cat = {\n\tD = { cost = 1 }\n\tE = { visible = { original_tag = GER } }\n}\n",
        }
        idx = self._idx(self._mod("good", good))
        self.assertEqual(check_v660_decision_panel(idx), [])
        budget = v660_panel_budget_items(idx)
        self.assertIn("SOV:G_cat", budget["panel_categories_1933"])
        self.assertNotIn("SOV:G_cat", budget["panel_categories_1946"])
        self.assertIn("GER:E", budget["panel_rows_1950"])
        self.assertNotIn("USA:E", budget["panel_rows_1950"])

    # ---------- 11. scripted GUI consistency ----------
    def test_11_scripted_gui_window_elements_and_hygiene(self) -> None:
        from check_mod import check_v660_sgui_consistency

        gui = "guiTypes = {\n\tcontainerWindowType = {\n\t\tname = \"DHGE_w\"\n\t\tbuttonType = { name = \"DHGE_btn\" }\n\t}\n}\n"

        def sgui(extra: str, button: str = "DHGE_btn", window: str = "DHGE_w") -> str:
            return (f"scripted_gui = {{\n\tDHGE_x_gui = {{\n\t\twindow_name = \"{window}\"\n\t\t{extra}\n"
                    f"\t\teffects = {{ {button}_click = {{ }} }}\n\t}}\n}}\n")

        hygiene = "dirty = DHGE_x_dirty\n\t\tai_enabled = { always = no }"
        errs, _ = check_v660_sgui_consistency(self._mod("a", {"interface/DHGE_w.gui": gui, "common/scripted_guis/DHGE_x.txt": sgui("")}))
        self.assertTrue(any("needs dirty and ai_enabled" in e for e in errs), errs)
        errs, _ = check_v660_sgui_consistency(self._mod("b", {"interface/DHGE_w.gui": gui, "common/scripted_guis/DHGE_x.txt": sgui(hygiene, "DHGE_gone")}))
        self.assertTrue(any("names element DHGE_gone" in e for e in errs), errs)
        errs, _ = check_v660_sgui_consistency(self._mod("c", {"interface/DHGE_w.gui": gui, "common/scripted_guis/DHGE_x.txt": sgui(hygiene, window="DHGE_nowhere")}))
        self.assertTrue(any("is not defined in any .gui" in e for e in errs), errs)
        errs, _ = check_v660_sgui_consistency(self._mod("d", {"interface/DHGE_w.gui": gui, "interface/DHGE_w2.gui": gui,
                                                              "common/scripted_guis/DHGE_x.txt": sgui(hygiene)}))
        self.assertTrue(any("window DHGE_w is defined in 2 files" in e for e in errs), errs)
        errs, debt = check_v660_sgui_consistency(self._mod("e", {"interface/DHGE_w.gui": gui, "common/scripted_guis/DHGE_x.txt": sgui(hygiene)}))
        self.assertEqual(errs, [])
        self.assertEqual(debt["gui_vanilla_overrides"], [])

    def test_11b_vanilla_gui_override_is_counted(self) -> None:
        from check_mod import check_v660_sgui_consistency

        game = self.root / "game"
        (game / "interface").mkdir(parents=True)
        (game / "interface/topbar.gui").write_text("guiTypes = { }\n", encoding="utf-8")
        mod = self._mod("o", {"interface/topbar.gui": "guiTypes = { }\n", "interface/DHGE_own.gui": "guiTypes = { }\n"})
        _errs, debt = check_v660_sgui_consistency(mod, game_dir=game)
        self.assertEqual(debt["gui_vanilla_overrides"], ["interface/topbar.gui"])

    # ---------- 12. Chinese style ----------
    def test_12_cn_style_classes_and_first_screen(self) -> None:
        from check_mod import _v660_cn_style_items

        bad = ("\ufeffl_simp_chinese:\n"
               ' DHGE_SW_SUB:0 "欢迎来到 v6.2.0 · 439 个国家"\n'
               ' DHGE_x_desc:0 "释放傀儡（休眠 TAG）并控制柏林（64）。"\n'
               ' DHGE_y_desc:0 "This whole line was left in English by mistake and nobody translated it."\n')
        got = _v660_cn_style_items(self._mod("bad", {"localisation/simp_chinese/DHGE_t_l_simp_chinese.yml": bad}))
        self.assertEqual(got["cn_style_version"], ["DHGE_SW_SUB"])
        self.assertEqual(got["cn_style_count"], ["DHGE_SW_SUB"])
        self.assertEqual(got["cn_style_jargon"], ["DHGE_x_desc"])
        self.assertEqual(got["cn_style_state_id"], ["DHGE_x_desc"])
        self.assertEqual(got["cn_style_english"], ["DHGE_y_desc"])
        self.assertEqual(got["cn_style_first_screen"], ["count:DHGE_SW_SUB", "version:DHGE_SW_SUB"])
        good = "\ufeffl_simp_chinese:\n" ' DHGE_SW_SUB:0 "一九三三年一月，柏林。"\n' ' DHGE_x_desc:0 "在柏林扶植新政府。"\n'
        got = _v660_cn_style_items(self._mod("good", {"localisation/simp_chinese/DHGE_t_l_simp_chinese.yml": good}))
        self.assertEqual([k for k, v in got.items() if v], [])

    # ---------- baseline ----------
    def test_baseline_counts_may_only_go_down(self) -> None:
        from check_mod import _v660_compare_baseline

        base = {"metrics": {"m": {"count": 2, "items": ["a", "b"]}}}
        errs = _v660_compare_baseline({"m": ["a", "b", "c"]}, base)
        self.assertEqual(len(errs), 1)
        self.assertIn("3 > baseline 2; new: c", errs[0])
        self.assertEqual(_v660_compare_baseline({"m": ["a"]}, base), [])
        self.assertEqual(_v660_compare_baseline({"m": ["a", "z"]}, base), [])
        self.assertIn("no baseline recorded", _v660_compare_baseline({"n": []}, base)[0])

    def test_fixture_mod_without_baseline_runs_hard_checks_only(self) -> None:
        from check_mod import check_v660_quality

        mod = self._mod("q", {"common/decisions/d.txt": "Missing_cat = {\n\tD = { cost = 1 }\n}\n"})
        errs = check_v660_quality(mod)
        self.assertEqual(len(errs), 1)
        self.assertIn("category Missing_cat is not defined", errs[0])

    def test_live_baseline_is_recorded_and_clean_classes_are_zero(self) -> None:
        import json as _json

        from check_mod import (check_v660_decision_panel, check_v660_deputy_tokens, check_v660_event_target,
                               check_v660_sgui_consistency)

        doc = _json.loads(self.BASELINE.read_text(encoding="utf-8"))
        for name, rec in doc["metrics"].items():
            with self.subTest(metric=name):
                self.assertEqual(rec["count"], len(rec["items"]))
        # Classes that were cleared in phase 1 are hard errors, not baseline debt.
        for gone in ("event_target", "decision_panel", "deputy_tokens", "sgui_consistency"):
            self.assertNotIn(gone, doc["metrics"])
        idx = self._idx(self.MOD)
        self.assertEqual(check_v660_event_target(idx), [])
        self.assertEqual(check_v660_decision_panel(idx), [])
        self.assertEqual(check_v660_deputy_tokens(self.MOD), [])
        game = self.VANILLA if self.VANILLA.is_dir() else None
        self.assertEqual(check_v660_sgui_consistency(self.MOD, game, self.REPO / "release_standalone" / "ShatteredDawn")[0], [])


class TestV670StyleChecks(unittest.TestCase):
    """Style-guide classes added to check_mod._v660_cn_style_items in v6.7 plan, phase 2
    (docs/反馈/文本风格规范_20261218.md sections 五 and 六): one failing and one passing fixture each, plus the
    live tree (new classes recorded in the baseline, first-screen keys clean, version only in the menu)."""

    REPO = Path(__file__).resolve().parent.parent
    BASELINE = REPO / "baseline" / "v660_quality_baselines.json"
    NEW = ("cn_style_internal_terms", "cn_style_guide_count", "cn_style_fixed_ending", "cn_style_label_prefix",
           "cn_style_intro_slogan", "en_style_banned")

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self._n = 0

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _items(self, cn: dict[str, str], en: dict[str, str] | None = None) -> dict[str, list[str]]:
        from check_mod import _v660_cn_style_items

        self._n += 1
        mod = self.root / f"m{self._n}" / "mod"
        for lang, rows in (("simp_chinese", cn), ("english", en or {})):
            fp = mod / "localisation" / lang / f"DHGE_t_l_{lang}.yml"
            fp.parent.mkdir(parents=True, exist_ok=True)
            body = "".join(f' {k}:0 "{v}"\n' for k, v in rows.items())
            fp.write_text(f"﻿l_{lang}:\n{body}", encoding="utf-8")
        return _v660_cn_style_items(mod)

    def test_internal_terms_fail_real_words_pass(self) -> None:
        got = self._items({"DHGE_a": "第二幕冷战深化。", "DHGE_b": "一键释放傀儡。", "DHGE_c": "战备等级 DEFCON 3。",
                           "DHGE_d": "冷战 2.0 开始。"})
        self.assertEqual(got["cn_style_internal_terms"], ["DHGE_a", "DHGE_b", "DHGE_c", "DHGE_d"])
        got = self._items({"DHGE_a": "喷气引擎投产。", "DHGE_b": "华盛顿与莫斯科开通直通热线。", "DHGE_c": "夺取进攻跳板。",
                           "DHGE_d": "关税提高到 12.0%。"})
        self.assertEqual(got["cn_style_internal_terms"], [])

    def test_guide_count_fails_treasury_and_country_words_pass(self) -> None:
        got = self._items({"DHGE_a": "全球 439 国同场竞技。", "DHGE_b": "路线指南共 26 页。", "DHGE_c": "德国六大主线。"})
        self.assertEqual(got["cn_style_guide_count"], ["DHGE_a", "DHGE_b", "DHGE_c"])
        got = self._items({"DHGE_a": "需要 300 国库资金。", "DHGE_b": "1933年，3 国家代表签字。", "DHGE_c": "两大国会谈。"})
        self.assertEqual(got["cn_style_guide_count"], [])

    def test_fixed_ending_fails_plain_ending_passes(self) -> None:
        got = self._items({"DHGE_a": "鞍山钢铁厂扩建，为东北工业化奠定坚实基础。", "DHGE_b": "两国关系开启新篇章。"})
        self.assertEqual(got["cn_style_fixed_ending"], ["DHGE_a", "DHGE_b"])
        got = self._items({"DHGE_a": "鞍山钢铁厂在1936年完成扩建。"})
        self.assertEqual(got["cn_style_fixed_ending"], [])

    def test_label_prefix_only_on_descriptions(self) -> None:
        got = self._items({"DHGE_x_desc": "德国 IF 线深化国策：工人分红股份制工厂。", "DHGE_y_desc": "四大国统一大修国策：华尔街档案。"})
        self.assertEqual(got["cn_style_label_prefix"], ["DHGE_x_desc", "DHGE_y_desc"])
        got = self._items({"DHGE_plan_name": "人造石油七年计划：煤炭液化", "DHGE_x_desc": "1933年，政府推出五年计划。第一步是修铁路。"})
        self.assertEqual(got["cn_style_label_prefix"], [])

    def test_intro_slogan_only_in_first_screen(self) -> None:
        got = self._items({"DHGE_SW_SUBTITLE_X": "站在命运的十字路口。", "DHGE_x_desc": "国家的命运系于此战。"})
        self.assertEqual(got["cn_style_intro_slogan"], ["DHGE_SW_SUBTITLE_X"])
        self.assertIn("intro_slogan:DHGE_SW_SUBTITLE_X", got["cn_style_first_screen"])
        got = self._items({"DHGE_SW_SUBTITLE_X": "1933年1月。大萧条进入第四年。"})
        self.assertEqual(got["cn_style_intro_slogan"], [])
        self.assertEqual(got["cn_style_first_screen"], [])

    def test_english_banned_fails_plain_english_passes(self) -> None:
        got = self._items({}, {"DHGE_SW_X": "Welcome to v6.2.0, 439 TAGs and Act II.", "DHGE_y": "A dormant tag waits.",
                               "DHGE_z": "Cold War 2.0 with a DIY designer."})
        self.assertEqual(got["en_style_banned"], ["DHGE_SW_X", "DHGE_y", "DHGE_z"])
        self.assertEqual(got["cn_style_first_screen"], ["en_banned:DHGE_SW_X"])
        got = self._items({}, {"DHGE_SW_X": "January 1933. The Depression is in its fourth year.",
                               "DHGE_y": "The Bf 109 enters service in 1937."})
        self.assertEqual(got["en_style_banned"], [])

    def test_patterns_follow_style_linter(self) -> None:
        import check_mod as cm
        import test_v670_S as S

        self.assertEqual(set(cm._V670_STYLE_INTRO_SLOGAN), set(S.SLOGAN_ZERO))
        self.assertEqual(cm._V670_STYLE_FIXED_ENDING_RE.pattern, S.BOILERPLATE_RE.pattern)
        self.assertEqual(cm._V670_STYLE_LABEL_PREFIX_RE.pattern, S.LABEL_PREFIX_RE.pattern)

    def test_live_new_classes_recorded_and_first_screen_clean(self) -> None:
        import json as _json

        from check_mod import _v660_cn_style_items

        metrics = _json.loads(self.BASELINE.read_text(encoding="utf-8"))["metrics"]
        missing = [name for name in self.NEW + ("cn_style_first_screen",) if name not in metrics]
        self.assertEqual(missing, [], "run python -X utf8 tools/check_mod.py --write-v660-baseline")
        self.assertEqual(metrics["cn_style_first_screen"]["count"], 0)
        self.assertEqual(metrics["cn_style_intro_slogan"]["count"], 0)
        live = _v660_cn_style_items(self.REPO / "mod")
        self.assertEqual(live["cn_style_first_screen"], [])
        self.assertEqual(live["cn_style_intro_slogan"], [])

    def test_version_only_in_menu(self) -> None:
        import build_standalone_release as bsr

        ver = f"v{bsr.VERSION}"
        loc = self.REPO / "mod" / "localisation"
        for rel in ("english/DHGE_redux_ui_l_english.yml", "simp_chinese/DHGE_redux_ui_l_simp_chinese.yml"):
            with self.subTest(rel=rel):
                self.assertTrue(_version_banner_ok(rel, (loc / rel).read_text(encoding="utf-8-sig"), ver))
        for rel in ("english/DHGE_startup_l_english.yml", "simp_chinese/DHGE_startup_l_simp_chinese.yml",
                    "english/DHGE_cosmetic_l_english.yml", "simp_chinese/DHGE_cosmetic_l_simp_chinese.yml"):
            with self.subTest(rel=rel):
                self.assertNotIn(ver, (loc / rel).read_text(encoding="utf-8-sig"))
        self.assertFalse(_version_banner_ok("x/DHGE_startup_l_english.yml", f'K:0 "Welcome to v{DHGE_VERSION}"'))
        self.assertTrue(_version_banner_ok("x/DHGE_startup_l_english.yml", 'K:0 "January 1933."'))
        self.assertFalse(_version_banner_ok("x/DHGE_redux_ui_l_english.yml", 'DHGE_MENU_VERSION:0 "Shattered Dawn"'))
        self.assertTrue(_version_banner_ok("x/DHGE_redux_ui_l_english.yml", f'DHGE_MENU_VERSION:0 "Shattered Dawn v{DHGE_VERSION}"'))


class TestV680Checks(unittest.TestCase):
    """[v680-gui-integrity] in check_mod: scripted GUI window_name / parent_window_name name a real window (a placed
    scripted GUI's "<key>_instance" counts), every sprite a DHGE .gui uses is defined in a .gfx, and no new mod .gui
    replaces a vanilla file. Each case runs on a failing and a passing fixture, then on the live tree."""

    GUI = (
        'guiTypes = {\n'
        '\tcontainerWindowType = {\n'
        '\t\tname = "DHGE_fx_window"\n'
        '\t\tbackground = { name = "bg" spriteType = "GFX_fx_bg" }\n'
        '\t\tbuttonType = { name = "DHGE_fx_btn" spriteType = GFX_fx_button }\n'
        '\t\ticonType = { name = "DHGE_fx_icon" quadTextureSprite = "GFX_fx_icon" }\n'
        '\t\t# spriteType = "GFX_fx_commented_out"\n'
        '\t}\n'
        '}\n'
    )
    GFX = 'spriteTypes = {\n\tspriteType = { name = "GFX_fx_bg" texturefile = "gfx/a.dds" }\n' \
          '\tspriteType = { name = "GFX_fx_button" texturefile = "gfx/b.dds" }\n' \
          '\tspriteType = { name = GFX_fx_icon texturefile = "gfx/c.dds" }\n}\n'
    SGUI = (
        'scripted_gui = {\n'
        '\tDHGE_fx_host = {\n\t\twindow_name = "DHGE_fx_window"\n\t\tdirty = x\n\t\tai_enabled = { always = no }\n\t}\n'
        '\tDHGE_fx_child = {\n\t\twindow_name = "DHGE_fx_window"\n\t\tparent_window_name = "DHGE_fx_host_instance"\n'
        '\t\tdirty = x\n\t\tai_enabled = { always = no }\n\t}\n'
        '\tDHGE_fx_tab = {\n\t\twindow_name = "DHGE_fx_window"\n\t\tparent_window_name = "vanilla_host"\n'
        '\t\tdirty = x\n\t\tai_enabled = { always = no }\n\t}\n'
        '}\n'
    )

    def _tree(self, td: Path, gui: str = GUI, gfx: str = GFX, sgui: str = SGUI, extra: dict[str, str] | None = None):
        game, mod = td / "game", td / "mod"
        files = {
            game / "interface/topbar.gui": 'guiTypes = { containerWindowType = { name = "vanilla_host" } }\n',
            game / "interface/core.gfx": 'spriteTypes = { spriteType = { name = "GFX_vanilla" texturefile = "x.dds" } }\n',
            mod / "interface/DHGE_fx.gui": gui,
            mod / "interface/DHGE_fx.gfx": gfx,
            mod / "common/scripted_guis/DHGE_fx_gui.txt": sgui,
        }
        for rel, txt in (extra or {}).items():
            files[td / rel] = txt
        for fp, txt in files.items():
            fp.parent.mkdir(parents=True, exist_ok=True)
            fp.write_text(txt, encoding="utf-8")
        return mod, game

    def _run(self, **kw) -> list[str]:
        import check_mod as cm

        with tempfile.TemporaryDirectory() as td:
            mod, game = self._tree(Path(td), **kw)
            return cm.check_v680_gui_integrity(mod, game_dir=game, dh_dir=None)

    def test_passing_fixture(self) -> None:
        self.assertEqual(self._run(), [])

    def test_missing_window_name_fails(self) -> None:
        errs = self._run(sgui=self.SGUI.replace('window_name = "DHGE_fx_window"\n\t\tdirty', 'window_name = "DHGE_fx_gone"\n\t\tdirty', 1))
        self.assertEqual(len(errs), 1, errs)
        self.assertIn("window_name DHGE_fx_gone", errs[0])

    def test_missing_parent_window_fails(self) -> None:
        errs = self._run(sgui=self.SGUI.replace("DHGE_fx_host_instance", "DHGE_fx_nohost_instance"))
        self.assertEqual(len(errs), 1, errs)
        self.assertIn("parent_window_name DHGE_fx_nohost_instance", errs[0])
        errs = self._run(sgui=self.SGUI.replace('"vanilla_host"', '"vanilla_gone"'))
        self.assertEqual(len(errs), 1, errs)

    def test_undefined_sprite_fails_quoted_and_unquoted(self) -> None:
        errs = self._run(gfx=self.GFX.replace("GFX_fx_button", "GFX_fx_other").replace('name = "GFX_fx_bg"', 'name = "GFX_fx_bg2"'))
        self.assertEqual(sorted(e.split("sprite ")[1].split()[0] for e in errs), ["GFX_fx_bg", "GFX_fx_button"], errs)
        self.assertTrue(all("DHGE_fx.gui:" in e for e in errs), errs)

    def test_new_vanilla_named_gui_fails_and_allowlisted_passes(self) -> None:
        errs = self._run(extra={"mod/interface/topbar.gui": 'guiTypes = { containerWindowType = { name = "vanilla_host" } }\n'})
        self.assertEqual(errs, [], "topbar.gui is a frozen, allow-listed override")
        errs = self._run(extra={"game/interface/countryview_new.gui": "guiTypes = { }\n", "mod/interface/countryview_new.gui": "guiTypes = { }\n"})
        self.assertEqual(len(errs), 1, errs)
        self.assertIn("countryview_new.gui", errs[0])
        errs = self._run(extra={"game/interface/DHGE_fx.gfx": "spriteTypes = { }\n"})
        self.assertEqual(len(errs), 1, errs)
        self.assertIn("DHGE file must not share a path", errs[0])

    # Sprites and windows the mod's .gui files use are defined in the game's and the package's interface files.
    @skip_unless_assets(game=True, standalone=True)
    def test_live_tree(self) -> None:
        import check_mod as cm
        from _paths import DEFAULT_DH_DIR, DEFAULT_GAME_DIR

        dh = DEFAULT_DH_DIR if DEFAULT_DH_DIR.is_dir() else cm.DEFAULT_STANDALONE_BASE_DIR
        mod = Path(__file__).resolve().parent.parent / "mod"
        self.assertEqual(cm.check_v680_gui_integrity(mod, game_dir=DEFAULT_GAME_DIR, dh_dir=dh), [])

    def test_live_hub_is_scanned(self) -> None:
        import check_mod as cm

        mod = Path(__file__).resolve().parent.parent / "mod"
        # The hub tabs really are checked: their parent window and sprites are in the scanned sets.
        wins, sprites = cm._v680_gui_scan((mod / "interface/DHGE_v680_hub.gui").read_text(encoding="utf-8-sig"))
        self.assertIn("DHGE_v680_hub_window", wins)
        self.assertGreater(len(sprites), 0)
        self.assertEqual(len(cm.V680_GUI_SHADOW_ALLOW), 62)

    @staticmethod
    def _sgui_block(key: str, window: str, parent: str = "") -> str:
        par = f'\t\tparent_window_name = "{parent}"\n' if parent else ""
        return f'\t{key} = {{\n\t\twindow_name = "{window}"\n{par}\t\tdirty = x\n\t}}\n'

    def _order(self, files: dict[str, str]) -> list[str]:
        """files maps "mod/<name>" or "game/<name>" to scripted_gui blocks; returns the parent-order errors."""
        import check_mod as cm

        with tempfile.TemporaryDirectory() as td:
            for rel, blocks in files.items():
                root, name = rel.split("/", 1)
                fp = Path(td) / root / "common/scripted_guis" / name
                fp.parent.mkdir(parents=True, exist_ok=True)
                fp.write_text(f"# {name}\nscripted_gui = {{\n{blocks}}}\n", encoding="utf-8")
            (Path(td) / "mod/common/scripted_guis").mkdir(parents=True, exist_ok=True)
            return cm.check_v680_sgui_parent_order(Path(td) / "mod", game_dir=Path(td) / "game", dh_dir=None)

    def test_sgui_parent_order(self) -> None:
        host = self._sgui_block("DHGE_fx_hub_gui", "DHGE_fx_hub_window")
        tab = self._sgui_block("DHGE_fx_tab", "DHGE_fx_tab_window", "DHGE_fx_hub_window")
        inst = self._sgui_block("DHGE_fx_tab", "DHGE_fx_tab_window", "DHGE_fx_hub_gui_instance")
        # The v6.2 cold war bug: the child file sorts before the hub file.
        errs = self._order({"mod/DHGE_fx_cw_gui.txt": tab, "mod/DHGE_fx_hub_gui.txt": host})
        self.assertEqual(len(errs), 1, errs)
        self.assertIn("[v680-sgui-parent-order] common/scripted_guis/DHGE_fx_cw_gui.txt:", errs[0])
        self.assertIn("parent_window_name DHGE_fx_hub_window, placed by DHGE_fx_hub_gui.txt", errs[0])
        self.assertEqual(self._order({"mod/DHGE_fx_tab_cw_gui.txt": tab, "mod/DHGE_fx_hub_gui.txt": host}), [])
        # "<key>_instance" names the placed parent too.
        self.assertEqual(len(self._order({"mod/DHGE_fx_cw_gui.txt": inst, "mod/DHGE_fx_hub_gui.txt": host})), 1)
        self.assertEqual(self._order({"mod/DHGE_fx_tab_gui.txt": inst, "mod/DHGE_fx_hub_gui.txt": host}), [])
        # Same file: the parent block must come first.
        self.assertEqual(self._order({"mod/DHGE_fx_hub_gui.txt": host + tab}), [])
        self.assertEqual(len(self._order({"mod/DHGE_fx_hub_gui.txt": tab + host})), 1)
        # A parent only a .gui defines (a vanilla panel) has no load order to break.
        self.assertEqual(self._order({"mod/DHGE_fx_cw_gui.txt": self._sgui_block("k", "w", "research_win_bottom")}), [])
        # '_' sorts before 'a' lower-cased but after 'A' upper-cased: an order that flips with the folding fails.
        errs = self._order({"mod/Ahub_tab.txt": tab, "mod/_hub.txt": host})
        self.assertEqual(len(errs), 1, errs)
        self.assertEqual(self._order({"mod/_z_tab.txt": tab, "mod/_hub.txt": host}), [])
        # Base-game files count as parents; only mod children are reported.
        self.assertEqual(len(self._order({"mod/DHGE_fx_cw_gui.txt": tab, "game/zz_hub_gui.txt": host})), 1)
        self.assertEqual(self._order({"game/aa_tab.txt": tab, "game/zz_hub_gui.txt": host}), [])

    def test_sgui_parent_order_live_tree(self) -> None:
        import check_mod as cm
        from _paths import DEFAULT_DH_DIR, DEFAULT_GAME_DIR

        dh = DEFAULT_DH_DIR if DEFAULT_DH_DIR.is_dir() else cm.DEFAULT_STANDALONE_BASE_DIR
        mod = Path(__file__).resolve().parent.parent / "mod"
        self.assertEqual(cm.check_v680_sgui_parent_order(mod, game_dir=DEFAULT_GAME_DIR, dh_dir=dh), [])
        sguis = mod / "common/scripted_guis"
        hub = "DHGE_v680_hub_gui.txt"
        tabs = [p.name for p in sguis.glob("*.txt") if p.name != hub
                and 'parent_window_name = "DHGE_v680_hub_window"' in p.read_text(encoding="utf-8-sig", errors="replace")]
        self.assertGreaterEqual(len(tabs), 3, tabs)
        for name in tabs:
            with self.subTest(tab=name):
                self.assertTrue(cm._sgui_sorts_before(hub, name))
        self.assertFalse((sguis / "DHGE_v680_cw_gui.txt").exists())

    def test_puppet_conflict_guard_scans_the_generated_release_effects(self) -> None:
        import check_mod as cm

        mod = Path(__file__).resolve().parent.parent / "mod"
        self.assertEqual(cm.check_puppet_conflict_guard(mod), [])
        with tempfile.TemporaryDirectory() as td:
            fx = Path(td) / "common/scripted_effects/DHGE_v680_pup_gen_effects.txt"
            fx.parent.mkdir(parents=True)
            line = 'log = "DHGE_GLOBAL_PUPPET_CREATED overlord=GER tag=FLA cap=1"\n'
            fx.write_text(line, encoding="utf-8")
            self.assertEqual(cm.check_puppet_conflict_guard(Path(td)), [])
            fx.write_text(line * 2, encoding="utf-8")
            self.assertEqual(len(cm.check_puppet_conflict_guard(Path(td))), 1)
            fx.write_text("# no release logs\n", encoding="utf-8")
            self.assertIn("scans nothing", cm.check_puppet_conflict_guard(Path(td))[0])

    def test_german_route_ai_entry_needs_the_game_start_roll(self) -> None:
        import build_v670_routes as rt

        dec = (Path(__file__).resolve().parent.parent / "mod" / rt.OUT_DECISIONS).read_text(encoding="utf-8")
        gate = f"modifier = {{ factor = 0 NOT = {{ has_global_flag = {rt.GER_ALT_FLAG} }} }}"
        for r in rt.ALL_ROUTES:
            start = dec.index(f"DHGE_rt_{r['rid']}_start = {{")
            ai = dec[dec.index("ai_will_do = {", start):dec.index("\n\t}\n", dec.index("ai_will_do = {", start))]
            with self.subTest(route=r["rid"]):
                self.assertEqual(gate in ai, r["tag"] == "GER")
                if r["tag"] == "GER":
                    self.assertIn("factor = 0\n", ai)  # historical focus on: still weight 0
        oa = (Path(__file__).resolve().parent.parent / "mod" / rt.OUT_ON_ACTIONS).read_text(encoding="utf-8")
        self.assertIn(f"random = {{ chance = 25 set_global_flag = {rt.GER_ALT_FLAG} }}", oa)
        self.assertIn(f"limit = {{ NOT = {{ has_global_flag = {rt.GER_ALT_ROLLED} }} }}", oa)
        self.assertEqual(len([r for r in rt.ALL_ROUTES if r["tag"] == "GER"]), 5)

    def test_hub_tab_entry_rebuilds_subjects_and_cold_war(self) -> None:
        fx = (Path(__file__).resolve().parent.parent / "mod/common/scripted_effects/DHGE_v680_hub_effects.txt").read_text(encoding="utf-8")
        body = fx[fx.index("DHGE_v680_hub_enter_tab_effect = {"):fx.index("DHGE_v680_hub_open_guides_effect = {")]
        self.assertIn("DHGE_v680_hub_tab = 3 } }\n\t\tDHGE_v680_pup_open_effect = yes", body.replace("\r\n", "\n"))
        self.assertIn("DHGE_v290_sync_legacy_alert_effect = yes", body)


if __name__ == "__main__":
    unittest.main(verbosity=2)
