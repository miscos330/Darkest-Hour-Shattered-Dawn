"""Plan 2.5 (lane R1): four-stage route library and the converted path entries.

    python -X utf8 tools/test_v670_R1.py
"""

from __future__ import annotations

import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
MOD = PROJECT_ROOT / "mod"
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import build_v670_routes as rt  # noqa: E402
import check_mod  # noqa: E402
from pdx_parser import parse_text  # noqa: E402

try:
    import test_v670_S as style  # noqa: E402
except ImportError:  # the style lane's linter is optional for the structural tests
    style = None

LOC_RE = re.compile(r'^\s*([A-Za-z0-9_.\-]+):\d*\s*"(.*)"\s*$')
PP_GAIN_RE = re.compile(r"\badd_political_power\s*=\s*(\d+(?:\.\d+)?)")
ROUTE_IDS = [r["rid"] for r in rt.ROUTES]


def read(rel: str) -> str:
    raw = (MOD / rel).read_bytes()
    return (raw[3:] if raw.startswith(b"\xef\xbb\xbf") else raw).decode("utf-8")


def block(text: str, key: str) -> str | None:
    """Body of the first `key = { ... }` (brace-matched), comments ignored."""
    m = re.search(rf"(?m)(?<![A-Za-z0-9_.]){re.escape(key)}\s*=\s*\{{", text)
    if not m:
        return None
    depth, i = 0, m.end() - 1
    for j in range(i, len(text)):
        c = text[j]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return text[i + 1:j]
    return None


def event_block(text: str, eid: str) -> str:
    for m in re.finditer(r"(?m)^country_event\s*=\s*\{", text):
        body = block(text[m.start():], "country_event") or ""
        if re.search(rf"\bid\s*=\s*{re.escape(eid)}\s*\n", body):
            return body
    raise AssertionError(f"event {eid} not found")


def options(ev: str) -> list[str]:
    out, pos = [], 0
    while True:
        m = re.search(r"(?m)^\toption\s*=\s*\{", ev[pos:])
        if not m:
            return out
        body = block(ev[pos + m.start():], "option") or ""
        out.append(body)
        pos += m.end()


def effects_text() -> str:
    return read(rt.OUT_EFFECTS)


def expand(body: str, depth: int = 0) -> str:
    """Inline DHGE_rt_* scripted effects (the library calls its own pieces)."""
    if depth > 5:
        return body
    eff = effects_text()
    out = body
    for name in sorted(set(re.findall(r"\b(DHGE_rt_[A-Za-z0-9_]+_effect)\s*=\s*yes", body))):
        inner = block(eff, name)
        if inner is not None:
            out += "\n" + expand(inner, depth + 1)
    return out


def loc(lang: str) -> dict[str, str]:
    rel = rt.OUT_LOC_CN if lang == "cn" else rt.OUT_LOC_EN
    return {m.group(1): m.group(2) for line in read(rel).splitlines() if (m := LOC_RE.match(line))}


def route_items(mod_dir: Path) -> list[str]:
    return check_mod._v660_route_items(check_mod._V660Index(mod_dir))[0]


# ---------------------------------------------------------------- library and generator
class TestLibrary(unittest.TestCase):
    def test_generator_reproduces_files(self):
        for rel, text in rt.outputs().items():
            with self.subTest(file=rel):
                self.assertEqual((MOD / rel).read_bytes(), text.encode("utf-8"))

    def test_generator_is_deterministic(self):
        self.assertEqual(rt.outputs(), rt.outputs())

    def test_encodings(self):
        for rel in rt.outputs():
            raw = (MOD / rel).read_bytes()
            with self.subTest(file=rel):
                self.assertNotIn(b"\r\n", raw)
                if rel.endswith(".yml"):
                    self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
                else:
                    raw.decode("ascii")

    def test_files_parse_and_braces_balance(self):
        for rel in rt.outputs():
            if rel.endswith(".yml"):
                continue
            text = read(rel)
            with self.subTest(file=rel):
                self.assertEqual(text.count("{"), text.count("}"))
                self.assertTrue(parse_text(text))

    def test_shared_pieces(self):
        eff, trg = effects_text(), read(rt.OUT_TRIGGERS)
        for name in ("DHGE_rt_cw_size_effect", "DHGE_rt_give_up_cost_effect", "DHGE_rt_SOV_white_government_effect"):
            self.assertIsNotNone(block(eff, name), name)
        for name in ("DHGE_rt_four_stage", "DHGE_rt_legacy"):
            self.assertIsNotNone(block(trg, name), name)
        give_up = block(eff, "DHGE_rt_give_up_cost_effect") or ""
        val = float(re.search(r"add_stability\s*=\s*(-?[\d.]+)", give_up).group(1))
        self.assertTrue(-0.05 <= val <= -0.02, val)
        self.assertNotIn("add_political_power", give_up)
        size = block(eff, "DHGE_rt_cw_size_effect") or ""
        self.assertIn("clamp_variable = { var = DHGE_rt_cw_size min = 0.25 max = 0.6 }", size)

    def test_at_least_six_routes(self):
        self.assertGreaterEqual(len(rt.ROUTES), 6)
        self.assertEqual(len(set(ROUTE_IDS)), len(ROUTE_IDS))
        self.assertEqual(len({r["block"] for r in rt.ROUTES}), len(rt.ROUTES))


# ---------------------------------------------------------------- per-route four stages
class TestRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dec = read(rt.OUT_DECISIONS)
        cls.ev = read(rt.OUT_EVENTS)
        cls.eff = effects_text()
        cls.cat = read(rt.OUT_CATEGORIES)

    def test_stage1_unlock_guards(self):
        for r in rt.ROUTES:
            p = r["rid"]
            entry = block(self.dec, f"DHGE_rt_{p}_start")
            with self.subTest(route=p):
                self.assertIsNotNone(entry)
                vis = block(entry, "visible") or ""
                self.assertIn("DHGE_rt_four_stage = yes", vis)
                self.assertIn("DHGE_act1_live = yes", vis)
                self.assertTrue(re.search(r"has_completed_focus|has_focus_tree|date\s*<", vis), "needs a focus or date unlock")
                cat = block(self.cat, f"DHGE_rt_{p}_cat") or ""
                self.assertIn("DHGE_rt_four_stage = yes", cat)

    def test_1933_routes_keep_phase1_window(self):
        for p in ("GER_wei", "GER_red"):
            vis = block(block(self.dec, f"DHGE_rt_{p}_start") or "", "visible") or ""
            for needle in ("NOT = { has_country_flag = DHGE_act2_ger_1933_suppressed }", "date < 1934.1.1"):
                with self.subTest(route=p, needle=needle):
                    self.assertIn(needle, vis)

    def test_stage2_mission_and_steps(self):
        for r in rt.ROUTES:
            p = r["rid"]
            mission = block(self.dec, f"DHGE_rt_{p}_mission") or ""
            with self.subTest(route=p):
                days = int(re.search(r"days_mission_timeout\s*=\s*(\d+)", mission).group(1))
                self.assertTrue(60 <= days <= 120, days)
                self.assertIn("activation = { always = no }", mission)
                self.assertIn("timeout_effect", mission)
                self.assertIn(f"activate_mission = DHGE_rt_{p}_mission", expand(f"DHGE_rt_{p}_begin_effect = yes"))
                timeout = expand(f"DHGE_rt_{p}_timeout_effect = yes")
                if r["retry"]:
                    self.assertIn(f"DHGE_rt_{p}_cooldown", timeout)
                steps = re.findall(rf"\bDHGE_rt_{p}_step\d+\s*=\s*\{{", self.dec)
                self.assertTrue(2 <= len(steps) <= 3, len(steps))
                for s in r["steps"]:
                    body = block(self.dec, f"DHGE_rt_{p}_step{s['sid']}") or ""
                    self.assertIn(f"has_active_mission = DHGE_rt_{p}_mission", body)
                    self.assertRegex(body, r"days_remove\s*=\s*\d+")
                    self.assertIn(f"add_to_variable = {{ {r['support_var']} =", body)
                    self.assertIn(f"add_to_variable = {{ DHGE_rt_{p}_opp =", body)
                    self.assertGreater(s["cost"], 0)

    def test_steps_can_reach_peaceful(self):
        for r in rt.ROUTES:
            best = r["s0"] + (r["bonus"][1] if r["bonus"] else 0) + sum(s["support"] for s in r["steps"])
            plain = r["s0"] + sum(s["support"] for s in r["steps"])
            with self.subTest(route=r["rid"]):
                self.assertGreaterEqual(best, rt.PEACEFUL_AT)
                self.assertGreaterEqual(plain, rt.FORCED_AT)

    def test_stage3_crisis_three_outcomes(self):
        for r in rt.ROUTES:
            p = r["rid"]
            ev = event_block(self.ev, f"DHGE_rt.{r['block']}1")
            opts = options(ev)
            with self.subTest(route=p):
                self.assertEqual(len(opts), 3)
                peace, force, give_up = opts
                self.assertIn(f"DHGE_rt_{p}_can_peaceful = yes", peace)
                self.assertIn(f"DHGE_rt_{p}_can_force = yes", force)
                fx = expand(force)
                self.assertIn("start_civil_war", fx)
                self.assertIn("size = DHGE_rt_cw_size", fx)
                self.assertRegex(fx, r"states\s*=\s*\{\s*\d")
                gx = expand(give_up)
                self.assertIn("DHGE_rt_give_up_cost_effect = yes", gx)
                self.assertRegex(gx, r"add_stability\s*=\s*-0\.0[2-5]")
                for o in (peace, force):
                    self.assertIn(f"DHGE_rt_{p}_react_effect = yes", expand(o))

    def test_civil_war_before_transition(self):
        for r in rt.ROUTES:
            body = block(self.eff, f"DHGE_rt_{r['rid']}_forced_effect") or ""
            with self.subTest(route=r["rid"]):
                self.assertLess(body.index("start_civil_war"), body.index(f"DHGE_rt_{r['rid']}_transition_effect"))

    def test_no_pp_refund_anywhere(self):
        for rel in (rt.OUT_DECISIONS, rt.OUT_EVENTS, rt.OUT_EFFECTS):
            with self.subTest(file=rel):
                self.assertEqual(PP_GAIN_RE.findall(read(rel)), [])

    def test_stage4_calls_existing_enter_tree(self):
        calls = {"GER_wei": "DHGE_wei_enter_tree_effect", "GER_red": "DHGE_red_enter_tree_effect",
                 "GER_mil": "DHGE_mil_enter_tree_effect", "GER_fin": "DHGE_fin_enter_tree_effect"}
        for p, name in calls.items():
            with self.subTest(route=p):
                self.assertIn(f"{name} = yes", block(self.eff, f"DHGE_rt_{p}_transition_effect") or "")
                self.assertTrue(any(name in read(f) for f in (
                    f"common/scripted_effects/DHGE_{p[4:]}_effects.txt",)), "enter_tree effect must still exist")
        sa = block(self.eff, "DHGE_rt_GER_sa_transition_effect") or ""
        self.assertIn("set_country_flag = SA_Coup_Unlocked", sa)

    def test_sov_white_flips_government(self):
        tr = expand("DHGE_rt_SOV_white_transition_effect = yes")
        self.assertIn("ruling_party = authoritarian", tr)
        self.assertIn("load_focus_tree = { tree = DHGE_SOV_white_tree keep_completed = yes }", tr)
        self.assertLess(tr.index("DHGE_rt_SOV_white_government_effect"), tr.index("load_focus_tree"))
        cn, en = loc("cn"), loc("en")
        for key in ("SOV_RUS", "SOV_RUS_DEF", "SOV_RUS_ADJ"):
            self.assertIn(key, cn)
            self.assertIn(key, en)

    def test_ai_weights(self):
        for r in rt.ROUTES:
            p = r["rid"]
            entry = block(self.dec, f"DHGE_rt_{p}_start") or ""
            ai = block(entry, "ai_will_do") or ""
            mission = block(self.dec, f"DHGE_rt_{p}_mission") or ""
            ev = event_block(self.ev, f"DHGE_rt.{r['block']}1")
            with self.subTest(route=p):
                self.assertIn("factor = 0", ai)
                self.assertIn("is_historical_focus_on = no", ai)
                self.assertIn(f"DHGE_rt_{p}_can_peaceful = yes", block(mission, "ai_will_do") or "")
                self.assertIn("ai_chance = { base = 0 }", options(ev)[1])


# ---------------------------------------------------------------- legacy rule and old entries
class TestLegacyRule(unittest.TestCase):
    OLD = (
        ("common/decisions/DHGE_wei_decisions.txt", "DHGE_wei_defend_constitution"),
        ("common/decisions/DHGE_red_decisions.txt", "DHGE_red_spartacist_strike"),
        ("common/decisions/DHGE_sa_decisions.txt", "DHGE_sa_trigger_coup_crisis"),
        ("common/decisions/DHGE_mil_decisions.txt", "DHGE_mil_trigger_putsch_crisis"),
        ("common/decisions/DHGE_fin_decisions.txt", "DHGE_fin_trigger_succession_crisis"),
        ("common/decisions/DHGE_sov_decisions.txt", "DHGE_SOV_white_countercoup_switch"),
    )

    def test_rule_has_default_and_legacy(self):
        rules = read(rt.OUT_RULES)
        body = block(rules, "DHGE_RT_MODE") or ""
        self.assertIn("name = DEFAULT", block(body, "default") or "")
        self.assertIn("name = LEGACY", block(body, "option") or "")
        self.assertIn('group = "RULE_GROUP_COUNTRY_PATHS"', body)

    def test_old_entries_only_under_legacy(self):
        for rel, key in self.OLD:
            vis = block(block(read(rel), key) or "", "visible") or ""
            with self.subTest(decision=key):
                self.assertIn("DHGE_rt_legacy = yes", vis)

    def test_old_weimar_red_keep_phase1_guards(self):
        for rel, key in self.OLD[:2]:
            vis = block(block(read(rel), key) or "", "visible") or ""
            for needle in ("DHGE_act1_live = yes", "NOT = { has_country_flag = DHGE_act2_ger_1933_suppressed }", "date < 1934.1.1"):
                with self.subTest(decision=key, needle=needle):
                    self.assertIn(needle, vis)

    def test_sov_legacy_goes_through_confirm_event(self):
        body = block(read("common/decisions/DHGE_sov_decisions.txt"), "DHGE_SOV_white_countercoup_switch") or ""
        eff = block(body, "complete_effect") or ""
        self.assertIn("country_event = { id = DHGE_rt.64 }", eff)
        self.assertNotIn("load_focus_tree", eff)
        a, b = options(event_block(read(rt.OUT_EVENTS), "DHGE_rt.64"))
        self.assertIn("DHGE_rt_SOV_white_transition_effect = yes", a)
        self.assertEqual(PP_GAIN_RE.findall(b), [])
        self.assertIn("add_stability = -0.02", b)

    def test_sa_crisis_event_routes_into_mission(self):
        ev = event_block(read("events/DHGE_sa_events.txt"), "DHGE_sa.1")
        a = options(ev)[0]
        self.assertIn("DHGE_rt_GER_sa_begin_effect = yes", a)
        self.assertIn("DHGE_rt_legacy = yes", a)
        self.assertIn("set_country_flag = SA_Coup_Unlocked", a)

    def test_white_focus_flips_communist_government(self):
        text = read("common/national_focus/DHGE_sov_white_focus.txt")
        m = re.search(r"id\s*=\s*DHGE_SOV_counter_revolution\b", text)
        self.assertIsNotNone(m)
        reward = block(text[m.start():], "completion_reward") or ""
        self.assertIn("if = { limit = { has_government = communist } DHGE_rt_SOV_white_government_effect = yes }", reward)


# ---------------------------------------------------------------- route-swap scanner
FIX_CAT = "DHGE_fx_cat = { icon = generic_political_actions }\n"
FIX_ONE_CLICK = """DHGE_fx_cat = {
\tDHGE_fx_switch = {
\t\tcost = 25
\t\tcomplete_effect = { load_focus_tree = { tree = X keep_completed = yes } }
\t}
}
"""
FIX_FOUR_STAGE = """DHGE_fx_cat = {
\tDHGE_fx_start = {
\t\tcost = 25
\t\tcomplete_effect = { activate_mission = DHGE_fx_mission }
\t}
\tDHGE_fx_mission = {
\t\tactivation = { always = no }
\t\tdays_mission_timeout = 90
\t\tselectable_mission = yes
\t\tcomplete_effect = { country_event = { id = DHGE_fx.1 } }
\t}
}
"""
FIX_EVENT = """add_namespace = DHGE_fx
country_event = {
\tid = DHGE_fx.1
\tis_triggered_only = yes
\toption = { name = a load_focus_tree = { tree = X keep_completed = yes } }
\toption = { name = b add_stability = -0.03 }
}
"""


class TestRouteScanner(unittest.TestCase):
    def _mini(self, decisions: str) -> list[str]:
        tmp = Path(tempfile.mkdtemp(prefix="r1_route_"))
        try:
            for rel, text in (("common/decisions/fx.txt", decisions), ("common/decisions/categories/fx.txt", FIX_CAT),
                              ("events/fx.txt", FIX_EVENT)):
                fp = tmp / rel
                fp.parent.mkdir(parents=True, exist_ok=True)
                fp.write_text(text, encoding="utf-8")
            return route_items(tmp)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_fixture_one_click_swap_fails(self):
        self.assertEqual(self._mini(FIX_ONE_CLICK), ["DHGE_fx_switch: load_focus_tree"])

    def test_fixture_four_stage_passes(self):
        self.assertEqual(self._mini(FIX_FOUR_STAGE), [])

    def test_live_tree_has_no_converted_route_swaps(self):
        items = route_items(MOD)
        names = {x.split(":")[0] for x in items}
        self.assertFalse({n for n in names if n.startswith("DHGE_rt_")})
        self.assertNotIn("DHGE_SOV_white_countercoup_switch", names)
        self.assertLessEqual(len(items), 15)


# ---------------------------------------------------------------- text
def loc_kind(key: str) -> str:
    if re.fullmatch(r"DHGE_rt\.\d+\.t", key):
        return "事件标题"
    if re.fullmatch(r"DHGE_rt\.\d+\.(d|d_peace|d_force)", key):
        return "事件描述"
    if re.fullmatch(r"DHGE_rt\.\d+\.[abc]|DHGE_rt_react\.[ab]", key):
        return "事件选项"
    if key.endswith("_cat_desc"):
        return "类别描述"
    if key.endswith("_desc") and key.startswith("DHGE_rt_"):
        return "决议描述"
    if key.endswith("_DESC"):
        return "规则描述"
    if key.endswith("_tt") or key.startswith("DHGE_RT_MODE_"):
        return "界面"
    return "决议名"


class TestText(unittest.TestCase):
    FORBIDDEN = re.compile(r"作者|原作者|贡献者|\bauthor\b|\bcontributor\b|Claude|\bAI\b|人工智能|\bTNO\b|\bKR\b|\bKX\b|测试", re.I)

    def test_both_languages_have_the_same_keys(self):
        self.assertEqual(set(loc("cn")), set(loc("en")))

    def test_every_referenced_key_has_text(self):
        cn = loc("cn")
        needed = set()
        dec, ev, eff = read(rt.OUT_DECISIONS), read(rt.OUT_EVENTS), effects_text()
        needed |= set(re.findall(r"(?m)^\t(DHGE_rt_[A-Za-z0-9_]+)\s*=\s*\{", dec))
        needed |= {k + "_desc" for k in re.findall(r"(?m)^\t(DHGE_rt_[A-Za-z0-9_]+)\s*=\s*\{", dec)}
        needed |= set(re.findall(r"(?m)^(DHGE_rt_[A-Za-z0-9_]+_cat)\s*=", read(rt.OUT_CATEGORIES)))
        needed |= set(re.findall(r"(?:title|desc|name|text)\s*=\s*(DHGE_rt[._][A-Za-z0-9_.]+)", ev))
        needed |= set(re.findall(r"tooltip\s*=\s*(DHGE_rt_[A-Za-z0-9_]+)", dec + eff))
        needed |= set(re.findall(r"custom_effect_tooltip\s*=\s*(DHGE_rt_[A-Za-z0-9_]+)", dec + eff))
        needed |= set(re.findall(r'"(DHGE_RT_MODE[A-Z_]*)"', read(rt.OUT_RULES)))
        self.assertEqual(sorted(needed - set(cn)), [])

    def test_no_forbidden_public_words(self):
        for lang in ("cn", "en"):
            for k, v in loc(lang).items():
                with self.subTest(lang=lang, key=k):
                    self.assertIsNone(self.FORBIDDEN.search(v))

    def test_no_identical_long_texts_across_routes(self):
        seen: dict[str, str] = {}
        for k, v in loc("cn").items():
            t = re.sub(r"§.|\[[^\]]*\]|\\n", "", v)
            if len(re.findall(r"[一-鿿]", t)) >= 20:
                self.assertNotIn(t, seen, f"{k} repeats {seen.get(t)}")
                seen[t] = k

    @unittest.skipIf(style is None, "style linter tools/test_v670_S.py not present")
    def test_style_guide_limits(self):
        en = loc("en")
        for k, v in loc("cn").items():
            kind = loc_kind(k)
            with self.subTest(key=k, kind=kind):
                self.assertEqual(style.style_violations(v, kind), [])
                self.assertEqual(style.english_violations(en[k], kind), [])


# ---------------------------------------------------------------- lane V2: adversarial review regressions
def unreachable_ai_entries(routes: list[dict], decisions_text: str) -> list[str]:
    """Routes whose AI may enter although its steps cannot reach the peaceful threshold (the AI only presses the
    mission there, so it pays entry and steps and times out): the entry needs a factor-0 guard on the bonus."""
    bad = []
    for r in routes:
        if r.get("ai_entry_lines") or rt.max_support(r, False) >= rt.PEACEFUL_AT:
            continue
        ai = block(block(decisions_text, f"DHGE_rt_{r['rid']}_start") or "", "ai_will_do") or ""
        if rt.max_support(r, True) >= rt.PEACEFUL_AT:
            guard = f"modifier = {{ factor = 0 NOT = {{ {r['bonus'][0]} }} }}"
        else:
            guard = "modifier = { factor = 0 always = yes }"
        if guard not in ai:
            bad.append(r["rid"])
    return bad


class TestV2Review(unittest.TestCase):
    dec = read(rt.OUT_DECISIONS)

    def _fixture(self, s0: int, bonus) -> dict:
        r = dict(next(x for x in rt.ROUTES if x["rid"] == "GER_red"))
        r.update({"rid": "FIX", "s0": s0, "bonus": bonus})
        return r

    def test_reach_guard_fixtures(self):
        unreachable = self._fixture(20, None)  # 20 + 40 < 70, no bonus
        needs_bonus = self._fixture(25, ("communist > 0.22", 8, "", ""))  # 65, 73 with bonus
        reachable = self._fixture(30, None)  # 70
        self.assertEqual(rt.reach_guard(unreachable), ["\tmodifier = { factor = 0 always = yes }"])
        self.assertEqual(rt.reach_guard(needs_bonus), ["\tmodifier = { factor = 0 NOT = { communist > 0.22 } }"])
        self.assertEqual(rt.reach_guard(reachable), [])
        # scanner: a decision text without the guard fails, the generated entry passes
        bare = "DHGE_rt_FIX_start = {\n\tai_will_do = {\n\t\tfactor = 0\n\t}\n}\n"
        self.assertEqual(unreachable_ai_entries([needs_bonus], bare), ["FIX"])
        good = "DHGE_rt_FIX_start = {\n" + "\n".join(rt.ai_entry(needs_bonus)) + "\n}\n"
        self.assertEqual(unreachable_ai_entries([needs_bonus], good), [])

    def test_live_ai_entries_can_reach_peaceful(self):
        self.assertEqual(unreachable_ai_entries(rt.ALL_ROUTES, self.dec), [])
        # the two routes that need their bonus: KPD above 22% (1933 history: 16%), stability below 45% (1933: 50%)
        guarded = {r["rid"] for r in rt.ROUTES if rt.max_support(r, False) < rt.PEACEFUL_AT}
        self.assertEqual(guarded, {"GER_red", "SOV_white"})

    def test_brown_revolution_ai_keeps_old_sa_entry(self):
        vis = block(block(read("common/decisions/DHGE_sa_decisions.txt"), "DHGE_sa_trigger_coup_crisis") or "",
                    "visible") or ""
        compact = re.sub(r"\s+", " ", re.sub(r"#[^\n]*", "", vis))
        self.assertIn("OR = { DHGE_rt_legacy = yes AND = { is_ai = yes has_game_rule = { rule = DHGE_GER_PATH "
                      "option = BROWN_REVOLUTION } } }", compact)
        # sa.1 option a still unlocks at once for any AI, so the forced path is unchanged
        a = options(event_block(read("events/DHGE_sa_events.txt"), "DHGE_sa.1"))[0]
        self.assertIn("is_ai = yes", block(a, "trigger") or "")
        self.assertIn("set_country_flag = SA_Coup_Unlocked", a)


if __name__ == "__main__":
    unittest.main()
