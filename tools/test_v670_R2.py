"""Plan 2.6 (lane R2): more routes on the four-stage library, preparations instead of one-click puppets,
pact negotiations, satellite pressure, focus forks, legacy confirm event, wartime emergency borrowing.

    python -X utf8 tools/test_v670_R2.py
"""

from __future__ import annotations

import hashlib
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
import test_v670_R1 as r1  # noqa: E402
from pdx_parser import parse_text  # noqa: E402

read, block, event_block, options = r1.read, r1.block, r1.event_block, r1.options
P2_IDS = [r["rid"] for r in rt.ROUTES_P2]
DEC = "common/decisions"

# 6.6 C: guard timed preparations, stale crises and decision cleanup across all routes.
# sha256 of the R1 outputs before this lane touched the generator: rendering only the R1 table must reproduce them.
R1_SHA = {
    # Fix pack added v690 UI theme dirty refresh to begin_effect / end_attempt_effect; was 067c7e2e...
    rt.OUT_EFFECTS: "944f5052c68d097dc679aa70e624314a236edfbba83553f7e1e6c973bca616ff",
    # Fix pack replaced dead kirov/tukhachevsky flags with bukharin/redarmy; was 9e99792c...
    rt.OUT_TRIGGERS: "fb3cac44625d3b0b8314a95367debd83ba6ada22504bab1ca76604527c5a6437",
    rt.OUT_EVENTS: "13eb15da51cd6b5a9063f0513661d80b81b7bc4b6bcdcb87d249265b5ac11f5f",
    # Lane V2 added the AI reach guard to GER_red and SOV_white (two modifier lines); was 34d9b478...
    # v6.8.0 added the once-per-game roll gate to the five German entries (one modifier line each); was 36cf73bc...
    # Fix pack replaced dead kirov/tukhachevsky flags with bukharin/redarmy; was 9c0ddd3e...
    # v6.5.0 added a start guard to the GER_mil entry (one line each in decisions and categories); was c6f07a70... and c825bd33...
    rt.OUT_DECISIONS: "25d0e949a9e9a3f3adacd4e7eba93f11c512ecd1ac1b701b92d51f712c049c8e",
    # Fix pack replaced dead kirov/tukhachevsky flags with bukharin/redarmy; was 62d30a4a...
    rt.OUT_CATEGORIES: "cacfb47cb81e648570aa5e388a7f7175a42f765d431d757ab8e8aaa6d928259f",
    rt.OUT_RULES: "80c304a8356ba0ef9e2cec52c96259273dc4975200d7a0a989f31d0f341c6373",
    # The entry text of GER_wei lost three characters, so its full stop no longer stands alone; was 276b3509...
    rt.OUT_LOC_CN: "38da80953e3a8d1d9c562527bc217fdd86d5d9f73a4856937c2c6fa94123934d",
    rt.OUT_LOC_EN: "88df0fa806fa6cfa0e4efd956f3d2e114d6bc8701f45dc74b96bbc7486ef8a22",
}

# The six one-click route decisions this lane converted (route-swap scanner, Phase 1 baseline).
CONVERTED = {
    "DHGE_CWL_proclaim_beiyang_china", "DHGE_CWL_proclaim_federal_china", "DHGE_collab_dec_ncpc_reorg",
    "DHGE_eth_adopt_mena_expansion", "DHGE_pol_adopt_cee_expansion", "DHGE_rk_dec_spark_uprising",
}
ROUTE_SCAN_BEFORE = 15
ROUTE_SCAN_AFTER = 9

# Old decisions that must only show under DHGE_RT_MODE = LEGACY (file -> decision-name regex).
LEGACY_GATED = {
    "DHGE_phase3_warlords_decisions.txt": r"DHGE_CWL_(proclaim_federal_china|proclaim_beiyang_china|claim_nanjing_mandate)",
    "DHGE_phase5_decisions.txt": r"DHGE_pol_adopt_cee_expansion",
    "DHGE_phase6_decisions.txt": r"DHGE_(eth_adopt_mena_expansion|rk_dec_spark_uprising)",
    "DHGE_naj_decisions.txt": r"DHGE_naj_dec_trigger_august_uprising",
    "DHGE_v300_econ_decol_decisions.txt": r"DHGE_v300_dec_found_(nato|wto)",
    "DHGE_v330_decisions.txt": r"DHGE_v330_east_europe_satellization",
    "DHGE_china_collab_decisions.txt": r"DHGE_collab_dec_(merge_sdg_nrg|unite_mengjiang|ncpc_reorg|transfer_occupied_\w+)",
    "DHGE_v510_china_resistance_decisions.txt": r"DHGE_v510_dec_form_(lsw|lpa)",
    "DHGE_sov_decisions.txt": r"DHGE_SOV_establish_(ssr|gov)_\w+",
    "DHGE_china_decisions.txt": r"DHGE_PRC_establish_apr_\w+",
    "DHGE_pacific_decisions.txt": r"DHGE_JAP_establish_cpr_\w+",
    "DHGE_west_decisions.txt": r"DHGE_FRA_establish_sis_\w+",
    "DHGE_v220_colonial_decisions.txt": r"DHGE_col_jap_assign_\w+",
    "DHGE_v360_four_majors_decisions.txt": r"DHGE_v360_dec_usa_2acw_flashpoint",
}
LEGACY_COUNT = 3 + 1 + 2 + 1 + 2 + 1 + 5 + 2 + 14 + 4 + 4 + 4 + 4 + 1


def decisions_in(rel: str, pattern: str) -> dict[str, str]:
    text = read(f"{DEC}/{rel}")
    out = {}
    for m in re.finditer(r"(?m)^\t(" + pattern + r")\s*=\s*\{", text):
        out[m.group(1)] = block(text[m.start():], m.group(1)) or ""
    return out


def prep_decisions() -> dict[str, str]:
    text = read(rt.OUT_PREP_DECISIONS)
    return {m.group(1): block(text[m.start():], m.group(1)) or ""
            for m in re.finditer(r"(?m)^\t(DHGE_rt_[A-Za-z0-9_]+)\s*=\s*\{", text)}


# ---------------------------------------------------------------- a small scanner: one-click puppets
SET_AUTONOMY_RE = re.compile(r"\bset_autonomy\s*=")


def one_click_puppets(decisions_text: str) -> list[str]:
    """Decisions that set a subject's autonomy at once: no days_remove/mission and not legacy-only."""
    out = []
    for m in re.finditer(r"(?m)^\t([A-Za-z0-9_]+)\s*=\s*\{", decisions_text):
        body = block(decisions_text[m.start():], m.group(1)) or ""
        eff = block(body, "complete_effect") or ""
        if not SET_AUTONOMY_RE.search(eff):
            continue
        if re.search(r"\b(days_remove|days_mission_timeout)\s*=", body):
            continue
        if "DHGE_rt_legacy = yes" in (block(body, "visible") or ""):
            continue
        out.append(m.group(1))
    return out


FIX_PUPPET_ONE_CLICK = """DHGE_fx_cat = {
\tDHGE_fx_puppet = {
\t\tvisible = { has_country_flag = X }
\t\tcost = 25
\t\tcomplete_effect = { set_autonomy = { target = POL autonomy_state = autonomy_puppet } }
\t}
}
"""
FIX_PUPPET_PREPARED = """DHGE_fx_cat = {
\tDHGE_fx_puppet_old = {
\t\tvisible = { DHGE_rt_legacy = yes has_country_flag = X }
\t\tcost = 25
\t\tcomplete_effect = { set_autonomy = { target = POL autonomy_state = autonomy_puppet } }
\t}
\tDHGE_fx_puppet_prep = {
\t\ttargets = { POL }
\t\tcost = 40
\t\tdays_remove = 30
\t\tcomplete_effect = { FROM = { set_country_flag = pending } }
\t\tremove_effect = { FROM = { country_event = { id = DHGE_fx.2 } } }
\t}
}
"""

# Route-swap scanner fixtures for the legacy confirm pattern.
FIX_WRAP_EVENT = """add_namespace = DHGE_fx
country_event = {
\tid = DHGE_fx.1
\tis_triggered_only = yes
\toption = { name = a set_cosmetic_tag = X }
\toption = { name = b add_stability = -0.02 }
}
country_event = {
\tid = DHGE_fx.3
\tis_triggered_only = yes
\toption = { name = a set_cosmetic_tag = X }
}
"""
FIX_WRAP_PASS = """DHGE_fx_cat = {
\tDHGE_fx_wrapped = {
\t\tcost = 25
\t\tcomplete_effect = { set_country_flag = lg country_event = { id = DHGE_fx.1 } }
\t}
}
"""
FIX_WRAP_FAIL = """DHGE_fx_cat = {
\tDHGE_fx_single_option = {
\t\tcost = 25
\t\tcomplete_effect = { country_event = { id = DHGE_fx.3 } }
\t}
}
"""


def route_items_in(decisions: str, events: str) -> list[str]:
    tmp = Path(tempfile.mkdtemp(prefix="r2_route_"))
    try:
        for rel, text in (("common/decisions/fx.txt", decisions), ("common/decisions/categories/fx.txt", r1.FIX_CAT),
                          ("events/fx.txt", events)):
            fp = tmp / rel
            fp.parent.mkdir(parents=True, exist_ok=True)
            fp.write_text(text, encoding="utf-8")
        return r1.route_items(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ---------------------------------------------------------------- generator
class TestGenerator(unittest.TestCase):
    def test_generator_reproduces_files(self):
        for rel, text in rt.outputs().items():
            with self.subTest(rel=rel):
                self.assertEqual((MOD / rel).read_bytes(), text.encode("utf-8"))

    def test_r1_output_is_unchanged_when_rendered_alone(self):
        saved = (rt.ALL_ROUTES, rt.ROUTES_P2, rt.P2_LOC, rt.p2_events, rt.p2_shared_effects)
        try:
            rt.ALL_ROUTES, rt.ROUTES_P2, rt.P2_LOC = list(rt.ROUTES), [], []
            rt.p2_events, rt.p2_shared_effects = (lambda: []), (lambda: "")
            outs = rt.outputs()
        finally:
            rt.ALL_ROUTES, rt.ROUTES_P2, rt.P2_LOC, rt.p2_events, rt.p2_shared_effects = saved
        for rel, sha in R1_SHA.items():
            with self.subTest(rel=rel):
                self.assertEqual(hashlib.sha256(outs[rel].encode("utf-8")).hexdigest(), sha)

    def test_p2_files_ascii_lf_and_parse(self):
        for rel in (rt.OUT_PREP_DECISIONS, rt.OUT_PREP_EFFECTS, rt.OUT_FORKS):
            raw = (MOD / rel).read_bytes()
            with self.subTest(rel=rel):
                self.assertNotIn(b"\r\n", raw)
                raw.decode("ascii")
                self.assertEqual(raw.count(b"{"), raw.count(b"}"))
                parse_text(raw.decode("ascii"))

    def test_one_library(self):
        """P2 routes go through the same emitters: one events file, one triggers file, shared busy flag."""
        trig, eff = read(rt.OUT_TRIGGERS), read(rt.OUT_EFFECTS)
        for p in P2_IDS:
            with self.subTest(route=p):
                self.assertIn(f"DHGE_rt_{p}_can_peaceful = {{", trig)
                self.assertIn("set_country_flag = DHGE_rt_busy", block(eff, f"DHGE_rt_{p}_begin_effect"))
        self.assertEqual(len({r["block"] for r in rt.ALL_ROUTES}), len(rt.ALL_ROUTES))


# ---------------------------------------------------------------- four-stage routes
class TestP2Routes(unittest.TestCase):
    dec = read(rt.OUT_DECISIONS)
    ev = read(rt.OUT_EVENTS)
    eff = read(rt.OUT_EFFECTS)

    def test_mission_steps_and_reach(self):
        for r in rt.ROUTES_P2:
            p = r["rid"]
            with self.subTest(route=p):
                m = block(self.dec, f"DHGE_rt_{p}_mission")
                days = int(re.search(r"days_mission_timeout\s*=\s*(\d+)", m).group(1))
                self.assertTrue(60 <= days <= 120)
                self.assertEqual(len(r["steps"]), 3)
                self.assertGreaterEqual(r["s0"] + sum(s["support"] for s in r["steps"]), rt.PEACEFUL_AT)
                self.assertIn(f"cost = {rt.ENTRY_COST}", block(self.dec, f"DHGE_rt_{p}_start"))

    def test_crisis_has_three_outcomes(self):
        for r in rt.ROUTES_P2:
            with self.subTest(route=r["rid"]):
                self.assertEqual(len(options(event_block(self.ev, rt.ev(r, 1)))), 3)

    def test_civil_war_routes_use_start_civil_war_first(self):
        for p in ("CWL", "RK"):
            body = block(self.eff, f"DHGE_rt_{p}_forced_effect")
            with self.subTest(route=p):
                self.assertEqual(body.count("start_civil_war = {"), len(rt.IDEOLOGIES))
                self.assertIn("states_filter = { has_state_flag = DHGE_rt_cw_state }", body)
                self.assertLess(body.index("start_civil_war"), body.index(f"DHGE_rt_{p}_transition_effect"))
                self.assertIn("num_of_controlled_states > 1", block(read(rt.OUT_TRIGGERS), f"DHGE_rt_{p}_can_force"))

    def test_mark_states_effect_clears_flags(self):
        self.assertIn("for_loop_effect", block(self.eff, "DHGE_rt_mark_cw_states_effect"))
        for p in ("CWL", "RK"):
            self.assertIn("clr_state_flag = DHGE_rt_cw_state", block(self.eff, f"DHGE_rt_{p}_forced_effect"))

    def test_usa_secession_keeps_real_tags_and_moves_troops(self):
        body = block(read(rt.OUT_PREP_EFFECTS), "DHGE_rt_USA_secession_effect")
        for tag in ("CSA", "TEX", "PSA", "NEN"):
            self.assertIn(f"{tag} = {{", body)
        self.assertEqual(body.count("transfer_units_fraction"), 3)
        self.assertIn("DHGE_rt_USA_secession_effect = yes", block(self.eff, "DHGE_rt_USA_forced_effect"))

    def test_warlord_reactions_include_roc_and_japan(self):
        ev = event_block(self.ev, "DHGE_rt.72")
        self.assertIn("create_wargoal = { type = annex_everything target = FROM }", ev)
        self.assertIn("DHGE_WARGOAL", ev)
        self.assertIn("tag = CHI", ev)
        self.assertIn("tag = JAP", ev)
        self.assertIn("tag = CHI tag = JAP", block(self.eff, "DHGE_rt_CWL_react_effect"))

    def test_naj_reactions_reach_roc_japan_manchukuo(self):
        lim = block(self.eff, "DHGE_rt_NAJ_react_effect")
        for tag in ("JAP", "MAN", "CHI", "SOV"):
            self.assertIn(f"tag = {tag}", lim)

    def test_transitions_reuse_existing_payloads(self):
        self.assertIn(f"DHGE_rt.{rt.EV_CWL_OUTCOME}", block(self.eff, "DHGE_rt_CWL_transition_effect"))
        self.assertIn("DHGE_rk.4", block(self.eff, "DHGE_rt_RK_transition_effect"))
        self.assertIn("DHGE_naj.55", block(self.eff, "DHGE_rt_NAJ_transition_effect"))
        out = event_block(self.ev, f"DHGE_rt.{rt.EV_CWL_OUTCOME}")
        self.assertEqual(len(options(out)), 3)
        self.assertIn("controls_state = 608", out)
        self.assertIn("controls_state = 613", out)

    def test_no_pp_gain_in_new_files(self):
        for rel in (rt.OUT_PREP_DECISIONS, rt.OUT_PREP_EFFECTS, rt.OUT_EFFECTS, rt.OUT_EVENTS):
            self.assertIsNone(r1.PP_GAIN_RE.search(read(rel)), rel)

    def test_startup_guards(self):
        cwl = block(self.dec, "DHGE_rt_CWL_start")
        self.assertIn("num_of_controlled_states > 12", cwl)
        for p in ("NAJ", "USA"):
            self.assertIn("DHGE_act1_live = yes", block(self.dec, f"DHGE_rt_{p}_start"))
        self.assertIn("ai_will_do = { factor = 0 }", block(self.dec, "DHGE_rt_USA_start"))


# ---------------------------------------------------------------- preparations
class TestPreparations(unittest.TestCase):
    preps = prep_decisions()

    def test_reorganizations_take_a_month_and_ask_the_target(self):
        ev = event_block(read(rt.OUT_EVENTS), f"DHGE_rt.{rt.EV_REORG}")
        for r in rt.REORGS:
            fid, autonomy = r[0], r[6]
            body = self.preps[f"DHGE_rt_reorg_{fid}"]
            with self.subTest(family=fid):
                self.assertIn(f"days_remove = {rt.REORG_DAYS}", body)
                self.assertGreater(int(re.search(r"cost\s*=\s*(\d+)", body).group(1)), 25)
                self.assertIn(f"DHGE_rt.{rt.EV_REORG}", block(body, "remove_effect"))
                self.assertNotIn("set_autonomy", block(body, "complete_effect"))
                self.assertIn(f"autonomy_state = {autonomy}", ev)
        self.assertEqual(len(options(ev)), 2)

    def test_single_preparations_have_time_and_cost(self):
        for s in rt.SINGLE_PREPS:
            body = self.preps[s[0]]
            with self.subTest(prep=s[0]):
                self.assertRegex(body, r"days_remove = (2\d|[3-9]\d)")
                self.assertGreaterEqual(int(re.search(r"cost\s*=\s*(\d+)", body).group(1)), 10)
                if re.search(r"date > 19[34]", body):
                    self.assertIn("DHGE_act1_live = yes", body)

    def test_handover_gate_is_set_and_cleared(self):
        old = decisions_in("DHGE_china_collab_decisions.txt", r"DHGE_collab_dec_transfer_occupied_\w+")
        for side in ("north", "yangtze"):
            flag = f"DHGE_rt_handover_{side}_ready"
            body = old[f"DHGE_collab_dec_transfer_occupied_{side}"]
            with self.subTest(side=side):
                self.assertIn(f"OR = {{ DHGE_rt_legacy = yes has_country_flag = {flag} }}", block(body, "visible"))
                self.assertIn(f"clr_country_flag = {flag}", block(body, "complete_effect"))
                self.assertIn(f"set_country_flag = {flag}", self.preps[f"DHGE_rt_JAP_handover_{side}_prep"])

    def test_old_one_click_decisions_only_under_legacy(self):
        n = 0
        for rel, pat in LEGACY_GATED.items():
            for key, body in decisions_in(rel, pat).items():
                n += 1
                with self.subTest(decision=key):
                    self.assertIn("DHGE_rt_legacy = yes", block(body, "visible") or "")
        self.assertEqual(n, LEGACY_COUNT)

    def test_puppet_scanner_fixtures(self):
        self.assertEqual(one_click_puppets(FIX_PUPPET_ONE_CLICK), ["DHGE_fx_puppet"])
        self.assertEqual(one_click_puppets(FIX_PUPPET_PREPARED), [])

    def test_puppet_scanner_live(self):
        for rel in ("DHGE_sov_decisions.txt", "DHGE_china_decisions.txt", "DHGE_pacific_decisions.txt",
                    "DHGE_west_decisions.txt", "DHGE_v220_colonial_decisions.txt"):
            with self.subTest(rel=rel):
                left = [k for k in one_click_puppets(read(f"{DEC}/{rel}"))
                        if re.match(r"DHGE_(SOV_establish|PRC_establish|JAP_establish|FRA_establish|col_jap_assign)", k)]
                self.assertEqual(left, [])
        self.assertEqual(one_click_puppets(read(rt.OUT_PREP_DECISIONS)), [])


# ---------------------------------------------------------------- pacts and satellites
class TestPacts(unittest.TestCase):
    preps = prep_decisions()
    jump = read("common/scripted_effects/DHGE_v300_yalta_jumpstart_effects.txt")

    def test_same_calendar_gate_as_phase1(self):
        for pid, months, tt in (("nato", 38, "DHGE_v300_dec_found_nato_timing_tt"),
                                ("wto", 110, "DHGE_v300_dec_found_wto_timing_tt")):
            start = self.preps[f"DHGE_rt_{pid}_start"]
            with self.subTest(pact=pid):
                self.assertIn(f"tooltip = {tt} check_variable = {{ global.DHGE_yalta_months > {months} }}", start)
                self.assertIn(f"modifier = {{ add = 80 check_variable = {{ global.DHGE_yalta_months > {months} }} }}", start)

    def test_invitations_cover_the_old_member_lists(self):
        for pid, eff in (("nato", "DHGE_v300_setup_nato_faction_effect"), ("wto", "DHGE_v300_setup_wto_faction_effect")):
            old = set(re.findall(r"tag = ([A-Z]{3})", block(self.jump, eff)))
            invite = self.preps[f"DHGE_rt_{pid}_invite"]
            targets = set(re.search(r"targets = \{([^}]*)\}", invite).group(1).split())
            with self.subTest(pact=pid):
                self.assertTrue(targets <= old)
                self.assertEqual(old - targets - {"USA"}, set())

    def test_mission_needs_three_acceptances_and_founds_with_members_only(self):
        eff = read(rt.OUT_PREP_EFFECTS)
        for pid, founded in (("nato", "DHGE_v300_nato_founded"), ("wto", "DHGE_v300_wto_founded")):
            m = self.preps[f"DHGE_rt_{pid}_mission"]
            f = block(eff, f"DHGE_rt_{pid}_found_effect")
            with self.subTest(pact=pid):
                self.assertIn(f"DHGE_rt_{pid}_yes > {rt.PACT_MIN - 1}", m)
                self.assertIn(f"days_mission_timeout = {rt.PACT_DAYS}", m)
                self.assertIn(f"set_global_flag = {founded}", f)
                self.assertIn(f"has_country_flag = DHGE_rt_{pid}_yes", f)
                self.assertNotRegex(f, r"tag = (POL|BEL)\b")

    def test_satellite_pressure_is_timed_and_answered(self):
        body = self.preps["DHGE_rt_SOV_pressure"]
        self.assertIn("days_remove = 60", body)
        self.assertIn("OR = { DHGE_act1_live = yes has_global_flag = DHGE_act2_yalta_active }", body)
        self.assertNotIn("set_politics", body)
        ev = event_block(read(rt.OUT_EVENTS), f"DHGE_rt.{rt.EV_PRESSURE}")
        opts = options(ev)
        self.assertEqual(len(opts), 3)
        self.assertIn("set_politics", opts[0])
        self.assertIn("communist > 0.5", opts[0])
        self.assertIn("NOT = { communist > 0.5 }", opts[2])


# ---------------------------------------------------------------- forks and legacy confirm
class TestForksAndLegacy(unittest.TestCase):
    def test_forks_are_in_the_base_trees(self):
        for tree, fid in (("DHGE_pol_focus.txt", "DHGE_rt_POL_cee_fork"), ("DHGE_eth_focus.txt", "DHGE_rt_ETH_mena_fork")):
            with self.subTest(fork=fid):
                self.assertIn(f"shared_focus = {fid}", read(f"common/national_focus/{tree}"))
                f = block(read(rt.OUT_FORKS), "shared_focus")
                self.assertIsNotNone(f)
        forks = read(rt.OUT_FORKS)
        self.assertIn("completion_reward = { DHGE_rt_POL_cee_fork_effect = yes }", forks)
        self.assertIn("completion_reward = { DHGE_rt_ETH_mena_fork_effect = yes }", forks)

    def test_legacy_wraps_go_through_confirm_event(self):
        flags = {f for f, _ in rt.LEGACY_WRAPS}
        found = set()
        for rel, pat in LEGACY_GATED.items():
            for key, body in decisions_in(rel, pat).items():
                eff = block(body, "complete_effect") or ""
                m = re.search(r"set_country_flag = (DHGE_rt_lg_\w+)", eff)
                if m:
                    found.add(m.group(1))
                    self.assertIn(f"DHGE_rt.{rt.EV_LEGACY}", eff, key)
        self.assertEqual(found, flags)
        opts = options(event_block(read(rt.OUT_EVENTS), f"DHGE_rt.{rt.EV_LEGACY}"))
        self.assertEqual(len(opts), 2)
        self.assertFalse(set(check_mod._V660_ROUTE_KEYS) & set(re.findall(r"\b(\w+)\s*=", opts[1])))

    def test_route_scanner_fixtures(self):
        self.assertEqual(route_items_in(FIX_WRAP_PASS, FIX_WRAP_EVENT), [])
        self.assertEqual(route_items_in(FIX_WRAP_FAIL, FIX_WRAP_EVENT), ["DHGE_fx_single_option: set_cosmetic_tag"])

    def test_route_scanner_live(self):
        items = r1.route_items(MOD)
        names = {x.split(":")[0] for x in items}
        self.assertFalse(names & CONVERTED)
        self.assertFalse({n for n in names if n.startswith("DHGE_rt_")})
        self.assertLessEqual(len(items), ROUTE_SCAN_AFTER)


# ---------------------------------------------------------------- wartime emergency borrowing
class TestAutofiscal(unittest.TestCase):
    def test_emergency_borrowing_branch(self):
        eff = read("common/scripted_effects/DHGE_v470_economy_effects.txt").replace("\r\n", "\n")
        tick = block(eff, "DHGE_v470_tick_autofiscal_effect")
        i = tick.index("Wartime emergency borrowing")
        branch = block(tick[i:], "else_if")
        for needle in ("has_war = yes", "check_variable = { money < 100 }", "has_stability > 0.30",
                       "money_to_gain = 350", "add_to_variable = { current_loans_sum = 200 }"):
            self.assertIn(needle, branch)
        self.assertLess(tick.index("current_loans_sum = 250"), i)
        self.assertLess(i, tick.index("DHGE_autofiscal_mode = 2 }\n\t\t\t\t\tNOT"))


# ---------------------------------------------------------------- text
class TestText(unittest.TestCase):
    cn, en = r1.loc("cn"), r1.loc("en")

    def p2_keys(self) -> list[str]:
        keys = [k for k, _, _ in rt.P2_LOC]
        for r in rt.ROUTES_P2:
            keys += [k for k in self.cn if k.startswith(f"DHGE_rt_{r['rid']}_") or k.startswith(rt.ev(r, 0)[:-1])]
        return sorted(set(keys))

    def test_every_new_reference_has_text(self):
        need = set()
        prep, eff = read(rt.OUT_PREP_DECISIONS), read(rt.OUT_PREP_EFFECTS)
        for k in re.findall(r"(?m)^\t(DHGE_rt_[A-Za-z0-9_]+)\s*=\s*\{", prep):
            need |= {k, k + "_desc"}
        need |= set(re.findall(r"(?:tooltip)\s*=\s*(DHGE_rt_[A-Za-z0-9_]+)", prep + eff + read(rt.OUT_EFFECTS)))
        need |= set(re.findall(r"(?m)^\tid = (DHGE_rt_\w+)", read(rt.OUT_FORKS)))
        need |= {k + "_desc" for k in re.findall(r"(?m)^\tid = (DHGE_rt_\w+)", read(rt.OUT_FORKS))}
        self.assertEqual(sorted(need - set(self.cn)), [])
        self.assertEqual(sorted(need - set(self.en)), [])

    def test_style_and_english(self):
        if r1.style is None:
            self.skipTest("style linter not present")
        for k in self.p2_keys():
            kind = r1.loc_kind(k)
            with self.subTest(key=k, kind=kind):
                self.assertEqual(r1.style.style_violations(self.cn[k], kind), [])
                self.assertEqual(r1.style.english_violations(self.en[k], kind), [])

    def test_focus_names_short(self):
        for fid, *_ in rt.FORKS:
            self.assertLessEqual(len(re.findall(r"[一-鿿]", self.cn[fid])), 10)

    def test_entry_texts_state_the_risks(self):
        for r in rt.ROUTES_P2:
            t = self.cn[f"DHGE_rt_{r['rid']}_start_desc"]
            with self.subTest(route=r["rid"]):
                self.assertIn("放弃", t)
                self.assertTrue("内战" in t or "仓促" in t)

    def test_history_spot_checks(self):
        nato = set(rt.PACTS[0][5]) | {"USA"}
        self.assertEqual(len(nato), 12)  # the twelve signatories of 4 April 1949
        self.assertEqual(set(rt.PACTS[1][5]) | {"SOV"}, {"SOV", "POL", "CZE", "HUN", "ROM", "BUL", "ALB", "EGR"})
        self.assertNotIn("十七度", "".join(self.cn.values()))
        self.assertIn("军统", self.cn["DHGE_rt_CHI_lpa_prep_desc"])


# ---------------------------------------------------------------- lane V2: adversarial review regressions
def forced_ai_unreachable(routes: list[dict], decisions_text: str) -> list[str]:
    """Routes whose crisis gives the forced option AI weight but whose mission the AI only presses at the peaceful
    threshold: the forced branch can never be taken by the AI, and a half-ready AI times out forever."""
    bad = []
    for r in routes:
        if r.get("crisis_ai", (100, 0, 10))[1] == 0:
            continue
        ai = block(block(decisions_text, f"DHGE_rt_{r['rid']}_mission") or "", "ai_will_do") or ""
        if f"DHGE_rt_{r['rid']}_ready = yes" not in ai:
            bad.append(r["rid"])
    return bad


class TestV2Review(unittest.TestCase):
    preps = prep_decisions()

    def test_forced_ai_scanner_fixtures(self):
        naj = next(r for r in rt.ROUTES_P2 if r["rid"] == "NAJ")
        bare = "DHGE_rt_NAJ_mission = {\n\tai_will_do = {\n\t\tfactor = 0\n" \
               "\t\tmodifier = { add = 100 DHGE_rt_NAJ_can_peaceful = yes }\n\t}\n}\n"
        self.assertEqual(forced_ai_unreachable([naj], bare), ["NAJ"])
        self.assertEqual(forced_ai_unreachable(rt.ALL_ROUTES, read(rt.OUT_DECISIONS)), [])

    def test_naj_rises_with_the_soviet_offensive(self):
        ai = block(block(read(rt.OUT_DECISIONS), "DHGE_rt_NAJ_mission") or "", "ai_will_do") or ""
        self.assertIn("DHGE_rt_NAJ_can_peaceful = yes", ai)
        self.assertIn("DHGE_rt_NAJ_ready = yes OR = { SOV = { has_war_with = JAP } SOV = { has_war_with = MAN } }", ai)

    def test_pact_ai_waits_for_every_invitation(self):
        for p in rt.PACTS:
            pid, targets = p[0], p[5]
            start, mission = self.preps[f"DHGE_rt_{pid}_start"], self.preps[f"DHGE_rt_{pid}_mission"]
            ai = block(mission, "ai_will_do") or ""
            with self.subTest(pact=pid):
                for t in targets:
                    self.assertIn(f"{t} = {{ has_country_flag = DHGE_rt_{pid}_asked }}", ai)
                self.assertIn(f"set_country_flag = {{ flag = DHGE_rt_{pid}_talks days = {rt.PACT_AI_WAIT} value = 1 }}",
                              start)
                self.assertIn(f"NOT = {{ has_country_flag = DHGE_rt_{pid}_talks }}", ai)
                self.assertLess(rt.PACT_AI_WAIT, rt.PACT_DAYS)
                self.assertNotIn("NOT = { NOT =", ai)

    def test_late_acceptance_joins_the_founded_pact(self):
        ev = read(rt.OUT_EVENTS)
        for p in rt.PACTS:
            pid, ev_id, founded = p[0], p[7], p[10]
            a = options(event_block(ev, f"DHGE_rt.{ev_id}"))[0]
            with self.subTest(pact=pid):
                self.assertIn(f"has_global_flag = {founded}", a)
                self.assertIn("FROM = { add_to_faction = ROOT }", a)
                self.assertIn("NOT = { is_in_faction_with = FROM }", a)

    def test_milestone_events_do_not_found_the_pacts_in_one_click(self):
        """DHGE_act2_yalta.39 (month 39) and .76 (month 114) found NATO / the Warsaw Pact with the whole old member
        list in one click; under the default rule they would land three days after the negotiation opens."""
        jump = read("common/scripted_effects/DHGE_v300_yalta_jumpstart_effects.txt")
        for month, eid in ((39, "DHGE_act2_yalta.39"), (114, "DHGE_act2_yalta.76")):
            line = next(x for x in jump.splitlines() if f"id = {eid} " in x)
            with self.subTest(event=eid):
                self.assertIn(f"global.DHGE_yalta_months = {month} }} DHGE_rt_legacy = yes }}", line)
        ev = read("events/DHGE_act2_yalta_events.txt")
        for eid, eff in (("DHGE_act2_yalta.39", "DHGE_v300_setup_nato_faction_effect"),
                         ("DHGE_act2_yalta.76", "DHGE_v300_setup_wto_faction_effect")):
            self.assertIn(f"{eff} = yes", event_block(ev, eid))
        # every other one-click founder is legacy-only or the pre-founded 1949 jumpstart
        callers = []
        for fp in sorted(MOD.rglob("*.txt")):
            text = fp.read_text(encoding="utf-8-sig", errors="replace")
            if "DHGE_v300_setup_nato_faction_effect = yes" in text or "DHGE_v300_setup_wto_faction_effect = yes" in text:
                callers.append(fp.name)
        self.assertEqual(sorted(set(callers)), ["DHGE_act2_yalta_events.txt", "DHGE_v300_econ_decol_decisions.txt",
                                                "DHGE_v300_yalta_jumpstart_effects.txt"])


if __name__ == "__main__":
    unittest.main()
