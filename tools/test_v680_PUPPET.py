"""Phase 3 lane PUPPET: Subjects tab (附庸) puppet browser, generator fold-back, AI-only release decisions.

Spec: docs/反馈/战略中枢设计_20261218.md sections 6 and 7.5.

    python -X utf8 tools/test_v680_PUPPET.py
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
MOD = PROJECT_ROOT / "mod"
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import check_mod  # noqa: E402
from _paths import CHECK_WORKTREE_EOL, skip_unless_assets  # noqa: E402
import generate_global_puppets as gen  # noqa: E402
import test_v660_gui_fit as gf  # noqa: E402
import test_v670_S as style  # noqa: E402

GUI = "interface/DHGE_v680_pup.gui"
SGUI = "common/scripted_guis/DHGE_v680_pup_gui.txt"
EFF = "common/scripted_effects/DHGE_v680_pup_effects.txt"
GEN_EFF = "common/scripted_effects/DHGE_v680_pup_gen_effects.txt"
GEN_TRG = "common/scripted_triggers/DHGE_v680_pup_gen_triggers.txt"
LOC = {lang: f"localisation/{lang}/DHGE_v680_pup_l_{lang}.yml" for lang in ("simp_chinese", "english")}
DEC_FILES = (
    "common/decisions/DHGE_v410_ger_expanded_puppets.txt",
    "common/decisions/DHGE_v410_majors_puppets.txt",
    "common/decisions/DHGE_v410_regionals_puppets.txt",
)
UNIV_DEC = "common/decisions/DHGE_v410_universal_puppets.txt"
REGISTRY = PROJECT_ROOT / "tools" / "puppet_registry.json"
# Every file the generator writes, relative to the project root.
GENERATED = (
    "mod/common/decisions/categories/DHGE_v410_global_puppets_cat.txt",
    "mod/common/decisions/DHGE_v410_ger_expanded_puppets.txt",
    "mod/common/decisions/DHGE_v410_majors_puppets.txt",
    "mod/common/decisions/DHGE_v410_regionals_puppets.txt",
    "mod/common/decisions/DHGE_v410_universal_puppets.txt",
    "mod/" + GEN_TRG,
    "mod/" + GEN_EFF,
    "mod/localisation/english/DHGE_v410_global_puppets_l_english.yml",
    "mod/localisation/simp_chinese/DHGE_v410_global_puppets_l_simp_chinese.yml",
    "tools/puppet_registry.json",
)
# Files this lane created or edited (spec 7.2 ownership table).
OWNED = (
    "mod/" + GUI, "mod/" + SGUI, "mod/" + EFF, "mod/" + GEN_EFF, "mod/" + GEN_TRG,
    "mod/" + LOC["simp_chinese"], "mod/" + LOC["english"], "tools/test_v680_PUPPET.py",
    "tools/generate_global_puppets.py", "tools/puppet_registry.json",
    "mod/common/decisions/DHGE_v410_universal_puppets.txt", "mod/common/decisions/DHGE_v410_majors_puppets.txt",
    "mod/common/decisions/DHGE_v410_regionals_puppets.txt", "mod/common/decisions/DHGE_v410_ger_expanded_puppets.txt",
    "mod/common/decisions/categories/DHGE_v410_global_puppets_cat.txt",
    "mod/localisation/english/DHGE_v410_global_puppets_l_english.yml",
    "mod/localisation/simp_chinese/DHGE_v410_global_puppets_l_simp_chinese.yml",
)
PAGE = 14
COST = 15
# Buttons that share a spot; their visible triggers must be exact complements, so only one shows at a time.
EXCLUSIVE = {frozenset(("DHGE_v680_pup_dirshow_btn", "DHGE_v680_pup_dirhide_btn"))}
DIR_FLAG = "DHGE_ally_dir_shown"
DIR_DEC = "common/decisions/DHGE_ally_directives_decisions.txt"
DIR_CAT = "common/decisions/categories/DHGE_v230_qol_categories.txt"
LOC_RE = re.compile(r'^\s*([A-Za-z0-9_.\-]+):\d*\s*"(.*)"\s*(?:#.*)?$')


def read(rel: str) -> str:
    raw = (MOD / rel).read_bytes()
    return (raw[3:] if raw.startswith(b"\xef\xbb\xbf") else raw).decode("utf-8").replace("\r\n", "\n")


# The two conditions that keep this content out of the 1950 start. The tests below compare what is left without them.
GATE_1950 = ("NOT = { AND = { has_global_flag = DHGE_s50_world OR = { has_game_rule = { rule = DHGE_M50_MODE option = M50_MANUAL } "
             "has_game_rule = { rule = DHGE_M50_MODE option = M50_AUTO } } } }")


def without_1950_gate(text: str) -> str:
    return text.replace(GATE_1950, "").replace("has_start_date < 1949.12.31", "")


def ungated(rel: str) -> str:
    """The file without the 1950 gate, which stands on the line of the opening brace."""
    return re.sub(r"\{[ \t]+\n", "{\n", without_1950_gate(read(rel)))


def strip_comments(text: str) -> str:
    return re.sub(r"#[^\n]*", "", text)


def top_blocks(text: str, indent: str = "") -> dict[str, str]:
    """name -> body of every `name = {` block opened at exactly `indent` (closing brace at the same indent)."""
    lines = text.replace("\r\n", "\n").split("\n")
    out: dict[str, str] = {}
    pat = re.compile(rf"^{re.escape(indent)}([A-Za-z0-9_]+) = \{{$")
    i = 0
    while i < len(lines):
        m = pat.match(lines[i])
        if m:
            j = lines.index(f"{indent}}}", i + 1)
            out[m.group(1)] = "\n".join(lines[i + 1:j])
            i = j + 1
        else:
            i += 1
    return out


def loc_values(text: str) -> dict[str, str]:
    out = {}
    for ln in text.splitlines():
        m = LOC_RE.match(ln)
        if m:
            out[m.group(1)] = m.group(2)
    return out


def all_loc(lang: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for p in sorted((MOD / "localisation" / lang).rglob("*.yml")):
        out.update(loc_values(p.read_text(encoding="utf-8-sig", errors="replace")))
    return out


# ---------------------------------------------------------------- scanners
def sgui_window_names(sgui_text: str) -> list[str]:
    return re.findall(r'\bwindow_name\s*=\s*"([^"]+)"', strip_comments(sgui_text))


def gui_element_names(gui_text: str) -> set[str]:
    return set(re.findall(r'\bname\s*=\s*"([^"]+)"', strip_comments(gui_text)))


def missing_windows(sgui_text: str, gui_text: str) -> list[str]:
    """(a) window_name values of a scripted GUI that no element of the .gui defines."""
    names = gui_element_names(gui_text)
    return [w for w in sgui_window_names(sgui_text) if w not in names]


def undefined_sprites(gui_text: str, defined: set[str]) -> list[str]:
    """(b) spriteType / quadTextureSprite values not defined in any .gfx."""
    used = re.findall(r'\b(?:spriteType|quadTextureSprite)\s*=\s*"([^"]+)"', strip_comments(gui_text))
    return sorted({s for s in used if s not in defined})


def gui_loc_keys(gui_text: str) -> set[str]:
    body = strip_comments(gui_text)
    return set(re.findall(r'\b(?:text|buttonText|pdx_tooltip)\s*=\s*"([A-Za-z0-9_]+)"', body))


def loc_problems(keys: set[str], zh: dict[str, str], en: dict[str, str], styled: set[str]) -> list[str]:
    """(c) keys missing in either language, and style-guide breaks of the keys this lane wrote."""
    out = []
    for k in sorted(keys):
        if k not in zh:
            out.append(f"{k}: no simp_chinese text")
        if k not in en:
            out.append(f"{k}: no english text")
    for k in sorted(styled & keys):
        if k in zh:
            out += [f"{k}: zh {v}" for v in style.style_violations(zh[k], "界面")]
        if k in en:
            out += [f"{k}: en {v}" for v in style.english_violations(en[k], "界面")]
            if re.search(r"[一-鿿]", en[k]):
                out.append(f"{k}: CJK in english")
        for word in ("Claude", "AI-assisted", "作者", "贡献者", "第二幕", "一键", "兜底", "休眠", "DIY", "TAG"):
            for lang, val in (("zh", zh.get(k, "")), ("en", en.get(k, ""))):
                if word in re.sub(r"\[[^\]]*\]", "", val):
                    out.append(f"{k}: {lang} uses {word}")
    return out


def ai_only_problems(decisions: dict[str, str], effects: set[str]) -> list[str]:
    """(d) a release decision must open its visible with is_ai = yes (AI only), keep a non-zero ai_will_do and
    call a defined shared release effect."""
    out = []
    for name, body in decisions.items():
        vis = re.search(r"\n?\t\tvisible = \{\n(.*?)\n\t\t\}", "\n" + body, re.S)
        if not vis or vis.group(1).split("\n")[0].strip() != "is_ai = yes":
            out.append(f"{name}: visible does not start with is_ai = yes")
        elif re.search(r"^\t\t\tis_ai = no$", vis.group(1), re.M):
            out.append(f"{name}: visible also has a bare is_ai = no")
        m = re.search(r"\bfactor = (\d+)", body.split("ai_will_do", 1)[-1]) if "ai_will_do" in body else None
        if not m or int(m.group(1)) == 0:
            out.append(f"{name}: ai_will_do missing or zero")
        calls = re.findall(r"\b(DHGE_v680_pup_rel_[A-Za-z0-9_]+_effect) = yes", body)
        if len(calls) != 1 or calls[0] not in effects:
            out.append(f"{name}: complete_effect does not call one defined release effect")
    return out


def missing_gui_paths(options: list[dict], scan: str, dispatch: str, triggers: set[str], effects: set[str]) -> list[str]:
    """(e) every release (moved decision or universal) needs a check, an effect, a list entry and a dispatch branch."""
    out = []
    listed = set(re.findall(r"DHGE_v680_pup_t_opt = (\d+) \}", scan))
    branch = {
        int(m.group(1)): m.group(2)
        for m in re.finditer(r"check_variable = \{ DHGE_v680_pup_sel = (\d+) \} (DHGE_v680_pup_can_[A-Za-z0-9_]+_trigger) = yes has_political_power", dispatch)
    }
    for o in options:
        oid, key = o["option_id"], o["key"]
        if f"DHGE_v680_pup_can_{key}_trigger" not in triggers:
            out.append(f"{key}: no check trigger")
        if f"DHGE_v680_pup_rel_{key}_effect" not in effects:
            out.append(f"{key}: no release effect")
        if str(oid) not in listed:
            out.append(f"{key}: not in the list scan")
        if branch.get(oid) != f"DHGE_v680_pup_can_{key}_trigger":
            out.append(f"{key}: no dispatch branch for option {oid}")
    return out


def bad_interface_names(paths: list[str]) -> list[str]:
    """(f) interface files this lane writes must be new DHGE_v680_* files, never vanilla-named ones."""
    return [p for p in paths if "/interface/" in p and not re.match(r"^DHGE_v680_[A-Za-z0-9_]+\.(gui|gfx)$", Path(p).name)]


def clicks_without_dirty(sgui_text: str) -> list[str]:
    """Click effects that do not bump the hub's shared dirty variable (the tab would not refresh)."""
    effects = re.search(r"(?:^|\n)\t\teffects = \{\n(.*?)\n\t\t\}\n", sgui_text, re.S)
    if not effects:
        return ["<no effects block>"]
    out = []
    for name, body in top_blocks(effects.group(1), "\t\t\t").items():
        if "add_to_variable = { DHGE_v680_hub_dirty = 1 }" not in body:
            out.append(name)
    return out


REBUILD_CALL = re.compile(r"\b(DHGE_v680_pup_(?:rebuild|scan)_effect) = yes")


def rebuild_outside_clicks(files: dict[str, str]) -> list[str]:
    """The list scan may run only from the tab's click paths, never from on_actions, events or daily code."""
    allowed = {
        "common/scripted_guis/DHGE_v680_pup_gui.txt", "common/scripted_effects/DHGE_v680_pup_effects.txt",
        "common/scripted_effects/DHGE_v680_pup_gen_effects.txt",
        # The hub calls DHGE_v680_pup_open_effect, which rebuilds once, when tab 3 is shown.
        "common/scripted_effects/DHGE_v680_hub_effects.txt",
    }
    return sorted(rel for rel, text in files.items() if REBUILD_CALL.search(strip_comments(text)) and rel not in allowed)


def slot_indexes(text: str) -> set[int]:
    return {int(n) for n in re.findall(r"\bDHGE_v680_pup_(?:opt|slot|tier|kind)(\d+)\b", text)}


def pp_mismatches(dispatch: str, sgui_text: str, cost: int) -> list[str]:
    """Each release branch checks and charges exactly the decision cost; the button checks it too."""
    out = []
    branches = re.findall(r"has_political_power > ([\d.]+) \}\n\t\t\tadd_political_power = -(\d+)\n", dispatch)
    if not branches:
        out.append("no release branch")
    for gate, charge in branches:
        if float(gate) < cost - 0.01 - 1e-9 or float(gate) >= cost or int(charge) != cost:
            out.append(f"branch checks {gate} / charges {charge}, decision costs {cost}")
    enabled = re.search(r"DHGE_v680_pup_release_btn_click_enabled = \{(.*?)\n\t\t\t\}", sgui_text, re.S)
    if not enabled or f"has_political_power > {cost - 0.01:.2f}" not in enabled.group(1):
        out.append("release button does not check the cost")
    return out


def run_generator_sandbox(out_dir: Path) -> subprocess.CompletedProcess:
    """Run the generator with every write redirected into out_dir; reads still come from the project."""
    runner = out_dir / "_runner.py"
    runner.write_text(textwrap.dedent(f"""
        import builtins, importlib.util, pathlib, sys
        REPO = pathlib.Path(r"{PROJECT_ROOT}").resolve()
        SB = pathlib.Path(r"{out_dir}").resolve()
        _wt, _wb, _mk, _open = pathlib.Path.write_text, pathlib.Path.write_bytes, pathlib.Path.mkdir, builtins.open
        def redirect(p):
            p = pathlib.Path(p).resolve()
            try:
                return SB / p.relative_to(REPO)
            except ValueError:
                return p
        def write_text(self, *a, **k):
            t = redirect(self); _mk(t.parent, parents=True, exist_ok=True); return _wt(t, *a, **k)
        def write_bytes(self, *a, **k):
            t = redirect(self); _mk(t.parent, parents=True, exist_ok=True); return _wb(t, *a, **k)
        def mkdir(self, *a, **k):
            return _mk(redirect(self), *a, **k)
        def guarded_open(f, mode="r", *a, **k):
            if any(c in mode for c in "wax+") and str(pathlib.Path(f).resolve()).lower().startswith(str(REPO).lower()):
                raise RuntimeError("write outside the sandbox: " + str(f))
            return _open(f, mode, *a, **k)
        pathlib.Path.write_text, pathlib.Path.write_bytes, pathlib.Path.mkdir = write_text, write_bytes, mkdir
        builtins.open = guarded_open
        spec = importlib.util.spec_from_file_location("ggp", REPO / "tools" / "generate_global_puppets.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        sys.exit(mod.main())
    """), encoding="utf-8")
    return subprocess.run([sys.executable, "-X", "utf8", str(runner)], capture_output=True, text=True, timeout=600)


# ---------------------------------------------------------------- scanner fixtures
class ScannerFixtures(unittest.TestCase):
    def test_missing_windows(self):
        sg = 'scripted_gui = { x = { window_name = "W_a" } y = { window_name = "W_b" } }'
        self.assertEqual(missing_windows(sg, 'guiTypes = { containerWindowType = { name = "W_a" } }'), ["W_b"])
        self.assertEqual(missing_windows(sg, 'guiTypes = { containerWindowType = { name = "W_a" } containerWindowType = { name = "W_b" } }'), [])

    def test_undefined_sprites(self):
        g = 'buttonType = { name = "b" spriteType = "GFX_x" } iconType = { name = "i" spriteType = "GFX_y" }'
        self.assertEqual(undefined_sprites(g, {"GFX_x"}), ["GFX_y"])
        self.assertEqual(undefined_sprites(g, {"GFX_x", "GFX_y"}), [])

    def test_loc_problems(self):
        keys = {"K_A", "K_B"}
        bad = loc_problems(keys, {"K_A": "一键释放439国！"}, {"K_A": "Release all TAGs"}, keys)
        self.assertTrue(any("K_B: no simp_chinese" in p for p in bad))
        self.assertTrue(any("K_A: zh" in p for p in bad))
        self.assertTrue(any("K_A: en" in p for p in bad))
        good = loc_problems(keys, {"K_A": "扶植为附庸", "K_B": "刷新"}, {"K_A": "Install as Subject", "K_B": "Refresh"}, keys)
        self.assertEqual(good, [])

    def test_ai_only_problems(self):
        good = (
            "\t\tvisible = {\n\t\t\tis_ai = yes\n\t\t\tNOT = { country_exists = X }\n\t\t}\n"
            "\t\tai_will_do = {\n\t\t\tfactor = 45\n\t\t}\n"
            "\t\tcomplete_effect = {\n\t\t\thidden_effect = { DHGE_v680_pup_rel_A_effect = yes }\n\t\t}"
        )
        self.assertEqual(ai_only_problems({"D": good}, {"DHGE_v680_pup_rel_A_effect"}), [])
        player = good.replace("is_ai = yes", "is_ai = no")
        self.assertTrue(ai_only_problems({"D": player}, {"DHGE_v680_pup_rel_A_effect"}))
        zero = good.replace("factor = 45", "factor = 0")
        self.assertTrue(ai_only_problems({"D": zero}, {"DHGE_v680_pup_rel_A_effect"}))
        self.assertTrue(ai_only_problems({"D": good}, set()))

    def test_missing_gui_paths(self):
        opts = [{"option_id": 7, "key": "GER_x"}]
        scan = "if = { limit = { DHGE_v680_pup_can_GER_x_trigger = yes } set_temp_variable = { DHGE_v680_pup_t_opt = 7 } }"
        disp = "limit = { check_variable = { DHGE_v680_pup_sel = 7 } DHGE_v680_pup_can_GER_x_trigger = yes has_political_power > 14.99 }"
        trg, eff = {"DHGE_v680_pup_can_GER_x_trigger"}, {"DHGE_v680_pup_rel_GER_x_effect"}
        self.assertEqual(missing_gui_paths(opts, scan, disp, trg, eff), [])
        self.assertEqual(len(missing_gui_paths(opts, "", disp.replace("= 7", "= 8"), set(), set())), 4)

    def test_bad_interface_names(self):
        self.assertEqual(bad_interface_names(["mod/interface/topbar.gui", "mod/interface/DHGE_v680_pup.gui"]), ["mod/interface/topbar.gui"])
        self.assertEqual(bad_interface_names(["mod/interface/DHGE_v680_pup.gui", "mod/common/x.txt"]), [])

    def test_clicks_without_dirty(self):
        sg = (
            "\t\teffects = {\n"
            "\t\t\tA_click = {\n\t\t\t\tx = yes\n\t\t\t\tadd_to_variable = { DHGE_v680_hub_dirty = 1 }\n\t\t\t}\n"
            "\t\t\tB_click = {\n\t\t\t\tx = yes\n\t\t\t}\n"
            "\t\t}\n"
        )
        self.assertEqual(clicks_without_dirty(sg), ["B_click"])
        self.assertEqual(clicks_without_dirty(sg.replace("\t\t\t\tx = yes\n\t\t\t}\n\t\t}", "\t\t\t\tadd_to_variable = { DHGE_v680_hub_dirty = 1 }\n\t\t\t}\n\t\t}")), [])

    def test_rebuild_outside_clicks(self):
        files = {"common/on_actions/x.txt": "on_daily = { DHGE_v680_pup_rebuild_effect = yes }",
                 "common/scripted_guis/DHGE_v680_pup_gui.txt": "DHGE_v680_pup_rebuild_effect = yes"}
        self.assertEqual(rebuild_outside_clicks(files), ["common/on_actions/x.txt"])
        files["common/on_actions/x.txt"] = "# DHGE_v680_pup_rebuild_effect = yes"
        self.assertEqual(rebuild_outside_clicks(files), [])

    def test_pp_mismatches(self):
        sg = "DHGE_v680_pup_release_btn_click_enabled = {\n\t\t\t\thas_political_power > 14.99\n\t\t\t}"
        good = "has_political_power > 14.99 }\n\t\t\tadd_political_power = -15\n"
        self.assertEqual(pp_mismatches(good, sg, 15), [])
        self.assertTrue(pp_mismatches(good.replace("-15", "-10"), sg, 15))
        self.assertTrue(pp_mismatches(good, sg.replace("14.99", "9"), 15))


# ---------------------------------------------------------------- live tree
class GeneratorFoldBack(unittest.TestCase):
    """Spec section 6: the generator reproduces every shipped output byte for byte."""

    @skip_unless_assets(standalone=True)
    def test_generator_reproduces_the_shipped_files(self):
        with tempfile.TemporaryDirectory() as td:
            res = run_generator_sandbox(Path(td))
            self.assertEqual(res.returncode, 0, res.stderr[-2000:])
            for rel in GENERATED:
                with self.subTest(file=rel):
                    self.assertEqual((Path(td) / rel).read_bytes(), (PROJECT_ROOT / rel).read_bytes(), f"{rel} drifted from the generator")

    def test_registry_counts_and_ids(self):
        reg = json.loads(REGISTRY.read_text(encoding="utf-8"))
        self.assertEqual(reg["version"], "6.0.0")
        st = reg["stats"]
        self.assertEqual((st["total_static_tags"], st["real_static_tags"], st["universal_count"]), (486, 436, 436))
        for tag in gen.EVENT_ONLY_TAGS:
            self.assertNotIn(tag, reg["tags"], "event-only resistance governments stay out of the release lists")
        ids = [b["option_id"] for b in reg["bespoke_v410"]] + [t["option_id"] for t in reg["tags"].values()]
        self.assertEqual(sorted(ids), list(range(1, len(ids) + 1)))
        self.assertEqual(st["browser_option_count"], len(ids))
        self.assertEqual(st["ai_only_decision_count"], sum(1 for b in reg["bespoke_v410"] if b["ai_mode"] != "never"))
        self.assertEqual(reg["tags"]["FES"]["capital"], 408)


def registry_options() -> list[dict]:
    reg = json.loads(REGISTRY.read_text(encoding="utf-8"))
    opts = [{"option_id": b["option_id"], "key": b["id"].removeprefix("DHGE_v410_rel_"), "ai": b["ai_mode"] != "never",
             "tt": f"{b['id']}_tt", "dec": b["id"]} for b in reg["bespoke_v410"]]
    opts += [{"option_id": t["option_id"], "key": f"U_{tag}", "ai": False, "tt": f"DHGE_v410_univ_rel_{tag}_tt", "dec": None}
             for tag, t in reg["tags"].items()]
    return opts


class SubjectsTab(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gui = read(GUI)
        cls.sgui = read(SGUI)
        cls.eff = read(EFF)
        cls.gen_eff = read(GEN_EFF)
        cls.gen_trg = read(GEN_TRG)
        cls.effects = set(top_blocks(cls.eff)) | set(top_blocks(cls.gen_eff))
        cls.triggers = set(top_blocks(ungated(GEN_TRG)))
        cls.options = registry_options()

    # (a)
    def test_windows_exist(self):
        self.assertEqual(missing_windows(self.sgui, self.gui), [])
        self.assertEqual(sgui_window_names(self.sgui), ["DHGE_v680_pup_tab_window"])

    def test_hub_contract(self):
        sg = strip_comments(self.sgui)
        for line in ('parent_window_name = "DHGE_v680_hub_window"', "dirty = DHGE_v680_hub_dirty", "context_type = player_context",
                     "check_variable = { DHGE_v680_hub_open = 1 }", "check_variable = { DHGE_v680_hub_tab = 3 }",
                     "ai_enabled = { always = no }", "is_ai = no"):
            self.assertIn(line, sg)
        x, y, w, h, _ = gf.box(GUI, "DHGE_v680_pup_tab_window")
        self.assertEqual((x, y, w, h), (16, 96, 728, 488))
        self.assertNotIn("click_to_front", strip_comments(self.gui))
        self.assertIsNone(re.search(r"[一-鿿]", self.gui))
        hub = (MOD / "interface/DHGE_v680_hub.gui")
        self.assertTrue(hub.is_file(), "SHELL lane's hub window must exist")
        self.assertIn('name = "DHGE_v680_hub_window"', hub.read_text(encoding="utf-8-sig"))

    def test_trigger_and_effect_keys_name_elements(self):
        names = gui_element_names(self.gui)
        keys = re.findall(r"^\t\t\t(DHGE_v680_pup_[A-Za-z0-9_]+?)_(?:click_enabled|click|visible) = \{", self.sgui, re.M)
        self.assertTrue(keys)
        self.assertEqual([k for k in keys if k not in names], [])

    def test_no_container_visible(self):
        containers = set(re.findall(r'containerWindowType = \{\s*name = "([^"]+)"', self.gui))
        for c in containers:
            self.assertNotIn(f"{c}_visible", self.sgui)

    # (b)
    @skip_unless_assets(game=True, standalone=True)
    def test_sprites_defined(self):
        defined = check_mod.index_gfx_only(MOD) | check_mod.index_gfx_only(gf.BASE) | check_mod.index_gfx_only(gf.VANILLA)
        self.assertEqual(undefined_sprites(self.gui, defined), [])

    # (c)
    def test_loc_keys_both_languages_and_style(self):
        zh, en = all_loc("simp_chinese"), all_loc("english")
        own_zh, own_en = loc_values(read(LOC["simp_chinese"])), loc_values(read(LOC["english"]))
        self.assertEqual(set(own_zh), set(own_en))
        used = gui_loc_keys(self.gui) | set(re.findall(r"\btooltip = ([A-Za-z0-9_]+)", self.sgui))
        self.assertEqual(loc_problems(used, zh, en, set(own_zh)), [])
        self.assertEqual(sorted(set(own_zh) - used), [], "unused keys in the tab's loc files")
        tts = set(re.findall(r"custom_effect_tooltip = ([A-Za-z0-9_]+)", self.gen_eff))
        self.assertEqual(len(tts), len(self.options))
        self.assertEqual(loc_problems(tts, zh, en, set()), [])

    def test_loc_files_encoding(self):
        for rel in LOC.values():
            raw = (MOD / rel).read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), rel)
            if CHECK_WORKTREE_EOL:
                self.assertNotIn(b"\r\n", raw, rel)
        for rel in (GUI, SGUI, EFF, GEN_EFF, GEN_TRG):
            raw = (MOD / rel).read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), rel)
            if CHECK_WORKTREE_EOL:
                self.assertEqual(raw.count(b"\n"), raw.count(b"\r\n"), f"{rel} must be CRLF throughout")

    @skip_unless_assets(game=True, standalone=True)
    def test_text_fits(self):
        long_names = ({r"GetNameDef": "黑龙江—滨海民族复国政府"}, {r"GetNameDef": "Reichskommissariat Moskowien"})
        bad = []
        for name, d in gf.gui_index(GUI).items():
            if d["type"] != "instanttextboxtype":
                continue
            for samples in long_names:
                bad += gf.fit_report(GUI, name, samples)
        self.assertEqual(bad, [])
        for name, d in gf.gui_index(GUI).items():
            if d["type"] != "buttontype":
                continue
            w = gf.sprite_size(d["kv"]["spritetype"])[0]
            for lang in gf.LANGS:
                for samples in long_names:
                    for cand in gf.expand(d["kv"]["buttontext"], lang, samples):
                        with self.subTest(button=name, lang=lang):
                            self.assertEqual(len(gf.layout(cand, "hoi_16mbs", lang, w - 8)), 1, cand)

    @skip_unless_assets(game=True, standalone=True)
    def test_layout_inside_the_tab(self):
        rects = []
        for name, d in gf.gui_index(GUI).items():
            if name == "DHGE_v680_pup_tab_window":
                continue
            x, y, w, h, kv = gf.box(GUI, name)
            if d["type"] == "buttontype":
                w, h = gf.sprite_size(kv["spritetype"])
            self.assertLessEqual(x + w, 728, name)
            self.assertLessEqual(y + h, 488, name)
            rects.append((name, d["type"], (x, y, w, h)))
        buttons = [r for r in rects if r[1] == "buttontype"]
        for i, a in enumerate(buttons):
            for b in buttons[i + 1:]:
                if frozenset((a[0], b[0])) in EXCLUSIVE:
                    continue
                self.assertFalse(gf.overlap(a[2], b[2], slack=1.0), f"{a[0]} overlaps {b[0]}")
        # The orders toggle sits beside the title, clear of the title and the subtitle text.
        for name in ("DHGE_v680_pup_title", "DHGE_v680_pup_sub"):
            box = gf.box(GUI, name)[:4]
            for btn in ("DHGE_v680_pup_dirshow_btn", "DHGE_v680_pup_dirhide_btn"):
                x, y, _w, _h, kv = gf.box(GUI, btn)
                self.assertFalse(gf.overlap(box, (x, y) + tuple(gf.sprite_size(kv["spritetype"]))), f"{btn} overlaps {name}")

    # ally and subject orders: hidden from the decision panel until the tab's toggle shows them
    def test_ally_orders_hidden_until_toggled(self):
        sg = strip_comments(self.sgui)
        self.assertIn("DHGE_v680_pup_dirshow_btn_visible = { NOT = { has_country_flag = %s } }" % DIR_FLAG, sg)
        self.assertIn("DHGE_v680_pup_dirhide_btn_visible = { has_country_flag = %s }" % DIR_FLAG, sg)
        click = top_blocks(re.search(r"\n\t\teffects = \{\n(.*?)\n\t\t\}\n", self.sgui, re.S).group(1), "\t\t\t")
        self.assertIn(f"set_country_flag = {DIR_FLAG}", click["DHGE_v680_pup_dirshow_btn_click"])
        self.assertIn(f"clr_country_flag = {DIR_FLAG}", click["DHGE_v680_pup_dirhide_btn_click"])
        cat = top_blocks(strip_comments(read(DIR_CAT)))["DHGE_v230_ally_directives_cat"]
        self.assertRegex(cat, r"AND = \{\s*has_country_flag = %s\s*OR = \{\s*num_subjects > 0\s*is_in_faction = yes" % DIR_FLAG)
        decs = top_blocks(top_blocks(strip_comments(read(DIR_DEC)))["DHGE_v230_ally_directives_cat"] + "\n", "\t")
        self.assertNotIn("DHGE_ally_dir_hidden", read(DIR_DEC))
        for name, body in decs.items():
            self.assertIn("ai_will_do = { base = 0 }", body, name)
            if name == "DHGE_v230_starter_ships_self_dec":
                self.assertNotIn(DIR_FLAG, body)
                continue
            if name == "DHGE_ally_dir_toggle_hide":
                self.assertIn(f"clr_country_flag = {DIR_FLAG}", body)
            vis = top_blocks(body + "\n", "\t\t")["visible"]
            self.assertIn("is_ai = no", vis, name)
            self.assertRegex(vis, r"(?m)^\t\t\thas_country_flag = %s$" % DIR_FLAG, name)
            if "target_root_trigger" in body:
                root = top_blocks(body + "\n", "\t\t")["target_root_trigger"]
                self.assertIn(f"has_country_flag = {DIR_FLAG}", root, name)

    # (d)
    def test_moved_decisions_are_ai_only(self):
        decs = {}
        for rel in DEC_FILES:
            for cat, body in top_blocks(ungated(rel)).items():
                decs.update({k: v for k, v in top_blocks(body + "\n", "\t").items() if k.startswith("DHGE_v410_rel_")})
        self.assertEqual(ai_only_problems(decs, self.effects), [])
        want = {o["dec"] for o in self.options if o["dec"] and o["ai"]}
        self.assertEqual(set(decs), want, "every non player-only bespoke release stays as an AI decision")
        never = {o["dec"] for o in self.options if o["dec"] and not o["ai"]}
        self.assertFalse(never & set(decs), "player-only releases moved to the tab entirely")
        univ = strip_comments(read(UNIV_DEC))
        self.assertEqual(univ.strip(), "", "universal releases left the decision bar")
        cat = read("common/decisions/categories/DHGE_v410_global_puppets_cat.txt")
        ger_cat = top_blocks(cat)["DHGE_v410_ger_expanded_cat"]
        self.assertIn("\t\tis_ai = yes", ger_cat)
        for flag in ("DHGE_pup_univ_filter_on", "DHGE_pup_tab_", "DHGE_pup_ger_", "DHGE_pup_show_granular", "_tab_all", "toggle_granular"):
            for rel in DEC_FILES + (UNIV_DEC,):
                self.assertNotIn(flag, read(rel), f"filter toggle {flag} left in {rel}")

    # (e)
    def test_every_release_reachable_from_the_tab(self):
        scan = top_blocks(self.gen_eff)["DHGE_v680_pup_scan_effect"]
        dispatch = top_blocks(self.gen_eff)["DHGE_v680_pup_dispatch_effect"]
        self.assertEqual(missing_gui_paths(self.options, scan, dispatch, self.triggers, self.effects), [])
        for o in self.options:
            self.assertIn(f"custom_effect_tooltip = {o['tt']}", dispatch)
        self.assertIn('name = "DHGE_v680_pup_release_btn"', self.gui)
        click = top_blocks(re.search(r"\n\t\teffects = \{\n(.*?)\n\t\t\}\n", self.sgui, re.S).group(1), "\t\t\t")
        self.assertIn("DHGE_v680_pup_dispatch_effect = yes", click["DHGE_v680_pup_release_btn_click"])
        self.assertIn("DHGE_v680_pup_sel_can_trigger = yes", self.sgui)
        self.assertIn("DHGE_v680_pup_sel_can_trigger", self.triggers)

    def test_cost_matches_the_decisions(self):
        for rel in DEC_FILES:
            for cat, body in top_blocks(read(rel)).items():
                for name, dec in top_blocks(body + "\n", "\t").items():
                    if name.startswith("DHGE_v410_rel_"):
                        self.assertEqual(re.findall(r"^\t\tcost = (\d+)$", dec, re.M), [str(COST)], name)
        dispatch = top_blocks(self.gen_eff)["DHGE_v680_pup_dispatch_effect"]
        self.assertEqual(pp_mismatches(dispatch, self.sgui, COST), [])
        for o in self.options:
            rel = top_blocks(self.gen_eff)[f"DHGE_v680_pup_rel_{o['key']}_effect"]
            self.assertRegex(rel, r"set_country_flag = \{ flag = DHGE_v410_cd_\w+ value = 1 days = 30 \}", o["key"])

    # (f)
    def test_no_vanilla_named_interface_file(self):
        self.assertEqual(bad_interface_names(list(OWNED)), [])
        mine = sorted(p.name for p in (MOD / "interface").glob("DHGE_v680_pup*"))
        self.assertEqual(mine, ["DHGE_v680_pup.gui"])

    # bounded lists, rebuild only on clicks
    def test_lists_are_bounded(self):
        self.assertEqual(gen.PUP_PAGE_SIZE, PAGE)
        for text in (self.eff, self.sgui):
            self.assertEqual(slot_indexes(text), set(range(PAGE)))
        self.assertEqual({int(n) for n in re.findall(r'name = "DHGE_v680_pup_row(\d+)_btn"', self.gui)}, set(range(PAGE)))
        self.assertNotIn("add_to_array", self.eff + self.gen_eff)
        self.assertEqual(len(re.findall(r'name = "DHGE_v680_pup_row\d+_btn"', self.gui)), PAGE)

    def test_rebuild_runs_only_from_clicks(self):
        files = {}
        for sub in ("common", "events", "history"):
            for p in (MOD / sub).rglob("*.txt"):
                files[p.relative_to(MOD).as_posix()] = p.read_text(encoding="utf-8-sig", errors="replace")
        self.assertEqual(rebuild_outside_clicks(files), [])
        self.assertIsNone(re.search(r"\bupdate_daily\s*=\s*yes|\bmeta_effect\b", strip_comments(self.sgui)))

    def test_every_click_refreshes_the_hub(self):
        self.assertEqual(clicks_without_dirty(self.sgui), [])

    def test_scripted_references_defined(self):
        eff_defined = set()
        for p in (MOD / "common/scripted_effects").glob("*.txt"):
            eff_defined |= set(top_blocks(p.read_text(encoding="utf-8-sig", errors="replace")))
        trg_defined = set()
        for p in (MOD / "common/scripted_triggers").glob("*.txt"):
            trg_defined |= set(re.findall(r"^([A-Za-z0-9_]+) = \{", p.read_text(encoding="utf-8-sig", errors="replace"), re.M))
        for rel in (SGUI, EFF, GEN_EFF, GEN_TRG):
            for name in set(re.findall(r"\b(DHGE_[A-Za-z0-9_]+_effect) = yes", read(rel))):
                self.assertIn(name, eff_defined, f"{rel}: {name}")
            for name in set(re.findall(r"\b(DHGE_[A-Za-z0-9_]+_trigger) = yes", read(rel))):
                self.assertIn(name, trg_defined, f"{rel}: {name}")


if __name__ == "__main__":
    unittest.main(verbosity=1)
