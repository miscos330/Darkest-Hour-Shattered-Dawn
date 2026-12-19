"""v6.3.0 Act III consequences: six history chains that change the map, governments and the UN seat.

    python -X utf8 tools/test_v630_act3c.py

Offline checks only: the generator reproduces its outputs, every hook reaches an effect that exists, every effect
entry point is gated to the historical Cold War and to one run, every event and loc key exists in both languages,
and the Zhenbao/Afghanistan double fire between the Act III pulse and the v6.1.0 crisis chains is closed.
"""

from __future__ import annotations

import contextlib
import io
import re
import sys
import unittest
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import build_v550_act3 as gen  # noqa: E402
import dhge_v630_event_pictures as pics  # noqa: E402

MOD = PROJECT_ROOT / "mod"
EVENTS = "events/DHGE_v630_act3_consequences_events.txt"
EFFECTS = "common/scripted_effects/DHGE_v630_act3_consequences_effects.txt"
TRIGGERS = "common/scripted_triggers/DHGE_v630_act3_consequences_triggers.txt"
GUARDS = "common/scripted_triggers/DHGE_v630_act3c_war_guards_triggers.txt"
IDEAS = "common/ideas/DHGE_v630_act3_ideas.txt"
DECISIONS = "common/decisions/DHGE_v630_act3_decisions.txt"
LOC = {lang: f"localisation/{lang}/DHGE_v630_act3c_l_{lang}.yml" for lang in ("english", "simp_chinese")}
ACT3_EVENTS = "events/DHGE_v550_act3_1975_1980_events.txt"
ACT3_EFFECTS = "common/scripted_effects/DHGE_v550_act3_effects.txt"
V610_EVENTS = "events/DHGE_v610_cw_crises_events.txt"
V610_LOC = {lang: f"localisation/{lang}/DHGE_v610_cw_crises_l_{lang}.yml" for lang in ("english", "simp_chinese")}
GUARD_1950 = "NOT = { has_global_flag = DHGE_v630_1950_bookmark_active }"
HIST = "DHGE_v630_act3c_historical_track = yes"

ENTRY_EFFECTS = (
    "DHGE_v630_act3c_unsc_seat_effect",
    "DHGE_v630_act3c_carnation_democracy_effect",
    "DHGE_v630_act3c_lusophone_release_effect",
    "DHGE_v630_act3c_saigon_start_effect",
    "DHGE_v630_act3c_saigon_fall_effect",
    "DHGE_v630_act3c_sino_viet_war_effect",
    "DHGE_v630_act3c_iran_revolution_effect",
    "DHGE_v630_act3c_afghan_intervention_effect",
)


def read(rel: str) -> str:
    return (MOD / rel).read_text(encoding="utf-8-sig")


def strip_comments(text: str) -> str:
    out = []
    for ln in text.splitlines():
        quoted = False
        for i, ch in enumerate(ln):
            if ch == '"':
                quoted = not quoted
            elif ch == "#" and not quoted:
                ln = ln[:i]
                break
        out.append(ln)
    return "\n".join(out)


def block(text: str, anchor: str) -> str:
    """The brace block opened by the first '{' at or after ``anchor``."""
    start = text.index(anchor)
    open_at = text.index("{", start)
    depth = 0
    for i in range(open_at, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
    raise AssertionError(f"unbalanced block at {anchor!r}")


def top_blocks(text: str) -> dict[str, str]:
    """Top-level ``name = { ... }`` blocks of a script file (comments stripped)."""
    text = strip_comments(text)
    out: dict[str, str] = {}
    for m in re.finditer(r"(?m)^([A-Za-z0-9_]+)\s*=\s*\{", text):
        out[m.group(1)] = block(text, m.group(0))
    return out


def events_by_id(text: str) -> dict[str, str]:
    text = strip_comments(text)
    out: dict[str, str] = {}
    for m in re.finditer(r"(?m)^(?:country|news)_event\s*=\s*\{", text):
        body = _block_at(text, m.start())
        eid = re.search(r"\bid\s*=\s*([\w.]+)", body).group(1)
        out[eid] = body
    return out


def _block_at(text: str, start: int) -> str:
    open_at = text.index("{", start)
    depth = 0
    for i in range(open_at, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
    raise AssertionError("unbalanced")


def options(event_body: str) -> list[str]:
    return [_block_at(event_body, m.start()) for m in re.finditer(r"(?m)^\toption\s*=\s*\{", event_body)]


def loc_keys(rel: str) -> dict[str, str]:
    return dict(re.findall(r'(?m)^ ([A-Za-z0-9_.\-]+):\d* "(.*)"$', read(rel)))


class TestGenerator(unittest.TestCase):
    def test_check_reproduces_all_outputs(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            rc = gen._cli(["--check"])
        self.assertEqual(rc, 0, buf.getvalue())
        self.assertIn("8 identical, 0 not reproduced", buf.getvalue())

    def test_pictures_follow_the_table(self):
        evs = events_by_id(read(ACT3_EVENTS))
        self.assertEqual(len(evs), 36)
        want = pics.theme_pictures("act3_1969_1980", [f"DHGE_v550_act3.{i}" for i in range(1, 37)])
        for eid, body in evs.items():
            with self.subTest(event=eid):
                self.assertEqual(re.findall(r"\bpicture\s*=\s*(\S+)", body), [want[eid]])
        self.assertNotIn(pics.PLACEHOLDER, read(ACT3_EVENTS))
        src = (SCRIPT_DIR / "build_v550_act3.py").read_text(encoding="utf-8")
        self.assertNotIn(pics.PLACEHOLDER, src)
        self.assertNotIn("VERIFIED_PIC", src)

    def test_generator_drops_the_fps_wording(self):
        src = (SCRIPT_DIR / "build_v550_act3.py").read_text(encoding="utf-8")
        self.assertNotIn("FPS-safe federated partnership", src)
        self.assertNotIn("帧率友好", src)

    def test_hooks_name_generated_events_only(self):
        self.assertEqual(sorted(gen.HOOKS), [2, 5, 7, 10, 11, 12])


class TestHooks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ev = events_by_id(read(ACT3_EVENTS))

    def _immediate(self, eid: str) -> str:
        body = self.ev[eid]
        return _block_at(body, body.index("\timmediate"))

    def test_immediate_hooks(self):
        for eid, eff in (("DHGE_v550_act3.2", "DHGE_v630_act3c_unsc_seat_effect"),
                         ("DHGE_v550_act3.5", "DHGE_v630_act3c_saigon_start_effect"),
                         ("DHGE_v550_act3.11", "DHGE_v630_act3c_iran_revolution_effect")):
            with self.subTest(event=eid):
                self.assertIn(f"hidden_effect = {{ {eff} = yes }}", self._immediate(eid))
        for eid in ("DHGE_v550_act3.1", "DHGE_v550_act3.7", "DHGE_v550_act3.10", "DHGE_v550_act3.12"):
            self.assertNotIn("immediate", self.ev[eid])

    def test_option_hooks(self):
        a7, b7 = options(self.ev["DHGE_v550_act3.7"])
        self.assertIn("DHGE_v630_act3c_carnation_democracy_effect = yes", a7)
        self.assertIn("DHGE_v630_act3c_lusophone_release_effect = yes", a7)
        self.assertNotIn("carnation_democracy", b7)
        self.assertIn("DHGE_v630_act3c_lusophone_release_effect = yes", b7)
        a10, b10 = options(self.ev["DHGE_v550_act3.10"])
        self.assertIn("DHGE_v630_act3c_sino_viet_war_effect = yes", a10)
        self.assertIn("DHGE_v630_act3c_sino_viet_vin_lessons_effect = yes", a10)
        self.assertIn("modifier = { factor = 10 tag = PRC DHGE_v630_act3c_historical_track = yes }", a10)
        # option a's rewards (the war's lessons, or the smaller deployment reward) live inside the effects
        self.assertNotIn("army_experience", a10)
        self.assertNotIn("DHGE_v550_mountain_combat_lessons", a10)
        self.assertNotIn("sino_viet", b10)
        a12, b12 = options(self.ev["DHGE_v550_act3.12"])
        # the SOV's option a is the intervention: the same flag as DHGE_v610_cw.9 option a, then the puppet effect,
        # called without hidden_effect so its own (honest) tooltip shows
        self.assertRegex(a12, r"if = \{\s*limit = \{ tag = SOV \}\s*set_global_flag = DHGE_v610_kabul_intervened\s*"
                              r"DHGE_v630_act3c_afghan_intervention_effect = yes\s*\}")
        self.assertNotIn("hidden_effect = { DHGE_v630_act3c_afghan_intervention_effect", a12)
        self.assertNotIn("custom_effect_tooltip = DHGE_v610_cw.9.a_tt", a12)
        self.assertNotIn("afghan_intervention", b12)
        self.assertNotIn("kabul_intervened", b12)

    def test_saigon_aid_option_is_usa_only_and_one_shot(self):
        opts = options(self.ev["DHGE_v550_act3.5"])
        self.assertEqual(len(opts), 3)
        aid = opts[2]
        self.assertIn("name = DHGE_v630_act3c.saigon_aid", aid)
        trig = _block_at(aid, aid.index("trigger"))
        for cond in ("tag = USA", "has_global_flag = DHGE_v630_act3c_saigon_pending",
                     "NOT = { has_global_flag = DHGE_v630_act3c_saigon_aid }",
                     "NOT = { has_global_flag = DHGE_v630_act3c_saigon_fallen }", "country_exists = VNS"):
            self.assertIn(cond, trig)
        self.assertIn("DHGE_v630_act3c_saigon_aid_effect = yes", aid)

    def test_kabul_flag_set_by_both_intervention_paths(self):
        """The 1980 Moscow boycott keys on DHGE_v610_kabul_intervened, so both Afghan paths must set it."""
        setters = []
        for rel in (ACT3_EVENTS, V610_EVENTS):
            for eid, body in events_by_id(read(rel)).items():
                for opt in options(body):
                    if "set_global_flag = DHGE_v610_kabul_intervened" in opt:
                        setters.append(eid)
        self.assertEqual(sorted(setters), ["DHGE_v550_act3.12", "DHGE_v610_cw.9"])

    def test_v610_storm333_option_a_hook(self):
        evs = events_by_id(read(V610_EVENTS))
        self.assertEqual(len(evs), 11)
        a9, b9 = options(evs["DHGE_v610_cw.9"])
        self.assertIn("set_global_flag = DHGE_v610_kabul_intervened", a9)
        self.assertIn("DHGE_v630_act3c_afghan_intervention_effect = yes", a9)
        # the tooltip comes from the effect, which knows whether the puppet will happen
        self.assertNotIn("hidden_effect = { DHGE_v630_act3c_afghan_intervention_effect", a9)
        self.assertNotIn("custom_effect_tooltip = DHGE_v610_cw.9.a_tt", a9)
        self.assertNotIn("afghan", b9)
        self.assertNotIn("kabul_intervened", b9)
        en, zh = (loc_keys(V610_LOC[l]) for l in ("english", "simp_chinese"))
        self.assertIn("DHGE_v610_cw.9.a_tt", en)
        self.assertIn("DHGE_v610_cw.9.a_tt", zh)
        self.assertEqual(set(en), set(zh))


class TestDoubleFire(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pulse = strip_comments(read(ACT3_EFFECTS))
        cls.raw = read(ACT3_EFFECTS)

    def _if_after(self, comment: str) -> str:
        start = self.raw.index(comment)
        return _block_at(self.raw, self.raw.index("if = {", start))

    def test_zhenbao_skips_and_claims(self):
        blk = self._if_after("# 1969 Zhenbao Island Flashpoint")
        lim = _block_at(blk, blk.index("limit"))
        self.assertIn("NOT = { has_global_flag = DHGE_v610_zhenbao_1969_started }", lim)
        self.assertIn(GUARD_1950, lim)
        self.assertIn("OR = { has_global_flag = DHGE_act2_jumpstart date > 1969.4.1 }", lim)
        self.assertIn("set_global_flag = DHGE_v610_zhenbao_1969_started", blk[len(lim):])

    def test_afghanistan_moved_out_of_the_1979_batch(self):
        e11 = self._if_after("# 1979 Iranian Revolution")
        self.assertNotIn("DHGE_v550_act3.12", e11)
        blk = self._if_after("# 1979 Intervention in Afghanistan")
        lim = _block_at(blk, blk.index("limit"))
        self.assertIn("NOT = { has_global_flag = DHGE_v610_storm333_1979_started }", lim)
        self.assertIn("NOT = { has_global_flag = DHGE_v550_e12_fired }", lim)
        self.assertIn("date > 1980.1.1", lim)
        self.assertIn("set_global_flag = DHGE_v610_storm333_1979_started", blk[len(lim):])
        self.assertEqual(self.pulse.count("id = DHGE_v550_act3.12 "), 2)
        self.assertEqual(self.pulse.count("id = DHGE_v550_act3.1 "), 2)

    def test_v610_dispatcher_still_reads_the_claimed_flags(self):
        oa = read("common/on_actions/DHGE_v610_cw_crises_on_actions.txt")
        self.assertIn("NOT = { has_global_flag = DHGE_v610_zhenbao_1969_started }", oa)
        self.assertIn("NOT = { has_global_flag = DHGE_v610_storm333_1979_started }", oa)


class TestEffects(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.eff = top_blocks(read(EFFECTS))
        cls.trig = top_blocks(read(TRIGGERS))

    def test_entry_points_gated_and_one_shot(self):
        for name in ENTRY_EFFECTS:
            with self.subTest(effect=name):
                body = self.eff[name]
                lim = _block_at(body, body.index("limit"))
                gate = lim
                if "DHGE_v630_act3c_sino_viet_war_in_play = yes" in lim:
                    # the 1979 war shares its gate with Hanoi's option a (DHGE_v630_act3c_sino_viet_war_in_play)
                    gate += top_blocks(read(GUARDS))["DHGE_v630_act3c_sino_viet_war_in_play"]
                self.assertIn(HIST, gate)
                flag = re.search(r"NOT = \{ has_global_flag = (\w+) \}", gate).group(1)
                self.assertIn(f"set_global_flag = {flag}", body[len(lim):])

    def test_historical_track_trigger(self):
        t = self.trig["DHGE_v630_act3c_historical_track"]
        self.assertIn(GUARD_1950, t)
        for track in (2, 3, 4):
            self.assertIn(f"NOT = {{ check_variable = {{ global.DHGE_cw_track_id = {track} }} }}", t)
        self.assertRegex(t, r"OR = \{\s*NOT = \{ check_variable = \{ global.DHGE_cw_track_id = 5 \} \}\s*has_global_flag = DHGE_cw_track_5_locked\s*\}")
        for flag in ("DHGE_act2_tripolar", "DHGE_act2_bipolar", "DHGE_act2_multipolar_active", "DHGE_trackc_sino_soviet"):
            self.assertIn(f"NOT = {{ has_global_flag = {flag} }}", t)
        # every Track-C flag the mod sets is excluded
        setters = set()
        for fp in (MOD / "events").glob("*.txt"):
            setters |= set(re.findall(r"set_global_flag = (DHGE_trackc_\w+)", fp.read_text(encoding="utf-8-sig", errors="replace")))
        self.assertTrue(setters)
        for flag in setters:
            self.assertIn(f"NOT = {{ has_global_flag = {flag} }}", t)
        # single-trigger NOTs only (a multi-trigger NOT is a NOR and easy to misread)
        for m in re.finditer(r"NOT = \{([^{}]*)\}", t):
            self.assertEqual(len(re.findall(r"=", m.group(1))), 1, m.group(0))

    def test_unsc_seat_sets_the_flag_the_roster_reads(self):
        body = self.eff["DHGE_v630_act3c_unsc_seat_effect"]
        self.assertIn("set_global_flag = DHGE_unsc_prc_seated", body)
        self.assertIn("CHI = { United_Nations_Remove_Member_UNSC = yes }", body)
        self.assertIn("PRC = { United_Nations_Add_Member_UNSC = yes }", body)
        roster = read("common/scripted_effects/DHGE_v290_cw_engines_effects.txt")
        self.assertIn("NOT = { has_global_flag = DHGE_unsc_prc_seated }", roster)

    def test_lusophone_release_checks_ownership_and_existence(self):
        body = self.eff["DHGE_v630_act3c_lusophone_release_effect"]
        self.assertIn("NOT = { has_game_rule = { rule = DHGE_rule_decol_mode option = OFF } }", body)
        for tag in ("ANG", "MZB", "GNB"):
            with self.subTest(tag=tag):
                m = re.search(r"limit = \{\s*NOT = \{ country_exists = %s \}\s*any_owned_state = \{ is_core_of = %s \}\s*\}\s*release = %s" % (tag, tag, tag), body)
                self.assertIsNotNone(m)
        self.assertIn("set_politics = { ruling_party = democratic elections_allowed = yes }", self.eff["DHGE_v630_act3c_carnation_democracy_effect"])

    def test_sino_viet_war_is_limited_and_ends(self):
        war = self.eff["DHGE_v630_act3c_sino_viet_war_effect"]
        self.assertIn("declare_war_on = { target = VIN type = take_state_focus generator = { 997 } }", war)
        outer = _block_at(war, war.index("limit = {"))
        self.assertIn("tag = PRC", outer)
        self.assertIn("DHGE_v630_act3c_sino_viet_war_in_play = yes", outer)
        in_play = top_blocks(read(GUARDS))["DHGE_v630_act3c_sino_viet_war_in_play"]
        for cond in ("NOT = { has_global_flag = DHGE_v630_act3c_sino_viet_started }", HIST, "country_exists = PRC",
                     "country_exists = VIN", "997 = { is_owned_by = VIN }", "NOT = { is_in_faction_with = VIN }",
                     "NOT = { has_war_with = VIN }", "VIN = { is_subject = no }"):
            self.assertIn(cond, in_play)
        self.assertIn("is_subject = no", _block_at(in_play, in_play.index("PRC = {")))
        self.assertIn("country_event = { id = DHGE_v630_act3c.7 days = 30 }", war)
        self.assertIn("log = \"DHGE_WAR_DECL", war)
        # the declaration sits behind the containment guard; otherwise the campaign is called off without a war
        guard_at = war.index("limit = { DHGE_v630_act3c_sino_viet_war_contained = yes }")
        guarded = _block_at(war, war.rindex("if = {", 0, guard_at))
        self.assertIn("declare_war_on", guarded)
        self.assertIn("country_event = { id = DHGE_v630_act3c.7 days = 30 }", guarded)
        self.assertEqual(war.count("declare_war_on"), 1)
        other = _block_at(war, war.index("else = {"))
        self.assertNotIn("declare_war_on", other)
        self.assertNotIn("DHGE_v630_act3c.7", other)
        self.assertIn("custom_effect_tooltip = DHGE_v630_act3c.sino_viet_called_off_tt", other)
        self.assertIn("log = \"DHGE_V630_ACT3C sino_viet_called_off", other)
        # the rewards of act3.10 option a: only in the branch that fights, which sets the "fought" flag
        for s in ("set_global_flag = DHGE_v630_act3c_sino_viet_fought", "army_experience = 35",
                  "add_timed_idea = { idea = DHGE_v550_mountain_combat_lessons days = 365 }"):
            self.assertIn(s, guarded)
            self.assertNotIn(s, other)
        self.assertEqual(war.count("army_experience = 35"), 1, "China's share")
        vin = _block_at(guarded, guarded.index("VIN = {\n"))
        # Hanoi took 20 when it deployed; the war adds the other 15 and the spirit, 35 in all like China
        self.assertRegex(vin, r"limit = \{ has_country_flag = DHGE_v630_act3c_vin_lessons_pending \}\s*"
                              r"clr_country_flag = DHGE_v630_act3c_vin_lessons_pending\s*army_experience = 15\s*"
                              r"add_timed_idea = \{ idea = DHGE_v550_mountain_combat_lessons days = 365 \}")
        # Close-out finding 1: option a is never empty for China. A called-off campaign and every world where the
        # scripted war is not in play (another track, no Dong Bac, a subject, an existing war) pay the deployment
        self.assertIn("DHGE_v630_act3c_sino_viet_border_deploy_effect = yes", other)
        tail = war[war.index("else_if = {"):]
        self.assertRegex(tail, r"^else_if = \{\s*limit = \{ tag = PRC \}\s*"
                               r"DHGE_v630_act3c_sino_viet_border_deploy_effect = yes\s*\}")
        self.assertNotIn("declare_war_on", tail)
        self.assertIn("country_event = { id = DHGE_v630_act3c.6 days = 1 }", vin)
        peace = self.eff["DHGE_v630_act3c_sino_viet_ceasefire_effect"]
        self.assertIn("VIN = { white_peace = PRC }", peace)
        self.assertIn("clr_country_flag = DHGE_v630_act3c_prc_prewar_enemy", peace)
        ev7 = events_by_id(read(EVENTS))["DHGE_v630_act3c.7"]
        self.assertIn("DHGE_v630_act3c_sino_viet_ceasefire_effect = yes", _block_at(ev7, ev7.index("\timmediate")))

    def test_vin_lessons_wait_for_a_real_war(self):
        eff = self.eff["DHGE_v630_act3c_sino_viet_vin_lessons_effect"]
        first = _block_at(eff, eff.index("if = {"))
        self.assertIn("tag = VIN", first)
        self.assertIn("has_global_flag = DHGE_v630_act3c_sino_viet_fought", first)
        self.assertIn("army_experience = 35", first)
        pending = _block_at(eff, eff.index("else_if = {"))
        # Close-out finding 1: the pending share is promised only while the scripted war can still come
        self.assertIn("tag = VIN", pending)
        self.assertIn("DHGE_v630_act3c_sino_viet_war_in_play = yes", pending)
        self.assertIn("set_country_flag = DHGE_v630_act3c_vin_lessons_pending", pending)
        self.assertIn("custom_effect_tooltip = DHGE_v630_act3c.sino_viet_lessons_pending_tt", pending)
        self.assertIn("army_experience = 20", pending)
        self.assertNotIn("mountain_combat_lessons", pending)
        # everywhere else (called off, another track, no Dong Bac, ...) Hanoi gets the deployment reward
        rest = eff[eff.index("else_if = {", eff.index("else_if = {") + 1):]
        self.assertRegex(rest, r"^else_if = \{\s*limit = \{ tag = VIN \}\s*"
                               r"DHGE_v630_act3c_sino_viet_border_deploy_effect = yes\s*\}\s*\}\s*$")
        self.assertNotIn("else = {", eff)

    def test_border_deploy_reward_is_honest_and_not_a_war_reward(self):
        dep = self.eff["DHGE_v630_act3c_sino_viet_border_deploy_effect"]
        self.assertIn("custom_effect_tooltip = DHGE_v630_act3c.sino_viet_border_deploy_tt", dep)
        self.assertIn("army_experience = 20", dep)
        for word in ("mountain_combat_lessons", "declare_war_on", "set_global_flag", "set_country_flag"):
            self.assertNotIn(word, dep)
        callers = [n for n, b in self.eff.items() if "DHGE_v630_act3c_sino_viet_border_deploy_effect = yes" in b]
        self.assertEqual(sorted(callers), ["DHGE_v630_act3c_sino_viet_vin_lessons_effect",
                                           "DHGE_v630_act3c_sino_viet_war_effect"])
        en, zh = loc_keys(LOC["english"]), loc_keys(LOC["simp_chinese"])
        # neutral wording: an overlord, a guarantor or a subject is not an ally; a deployment is not a war
        self.assertNotRegex(en["DHGE_v630_act3c.sino_viet_called_off_tt"], r"(?i)\ballies\b")
        self.assertNotIn("盟友", zh["DHGE_v630_act3c.sino_viet_called_off_tt"])
        self.assertIn("Other countries would be drawn into the war", en["DHGE_v630_act3c.sino_viet_called_off_tt"])
        self.assertIn("No new war breaks out", en["DHGE_v630_act3c.sino_viet_border_deploy_tt"])
        self.assertIn("没有爆发新的战争", zh["DHGE_v630_act3c.sino_viet_border_deploy_tt"])
        self.assertIn("a further 15 army experience", en["DHGE_v630_act3c.sino_viet_lessons_pending_tt"])
        self.assertIn("再获得15点陆军经验", zh["DHGE_v630_act3c.sino_viet_lessons_pending_tt"])
        self.assertNotRegex(en["DHGE_v630_act3c.sino_viet_lessons_pending_tt"], r"nothing to gain")

    def test_sino_soviet_split_takes_an_ai_china_out_of_the_soviet_faction(self):
        brk = self.eff["DHGE_v630_act3c_sino_soviet_break_effect"]
        lim = _block_at(brk, brk.index("limit"))
        for cond in (HIST, "country_exists = PRC", "country_exists = SOV", "is_ai = yes", "is_faction_leader = no",
                     "is_in_faction_with = SOV"):
            self.assertIn(cond, lim)
        self.assertIn("PRC = { leave_faction = yes }", brk[len(lim):])
        self.assertEqual(brk.count("leave_faction"), 1)
        # called where the split breaks out: option a of cw.4 (Moscow breaks with Beijing) and super event #78
        cw = events_by_id(read(V610_EVENTS))["DHGE_v610_cw.4"]
        a4, b4 = options(cw)
        self.assertIn("DHGE_v630_act3c_sino_soviet_break_effect = yes", a4)
        self.assertNotIn("sino_soviet_break", b4)
        # Close-out finding 2: on the historical track an AI Soviet Union always makes the historical break
        self.assertRegex(b4, r"ai_chance = \{\s*base = 20\s*(?:#[^\n]*\s*)?"
                             r"modifier = \{ factor = 0 DHGE_v630_act3c_historical_track = yes \}\s*\}")
        se = top_blocks((MOD / "common/scripted_effects/DHGE_v300_superevents_effects.txt").read_text(encoding="utf-8"))
        self.assertIn("DHGE_v630_act3c_sino_soviet_break_effect = yes", se["DHGE_fire_super_event_78"])
        callers = [p.name for p in (MOD / "common").rglob("*.txt")
                   if "DHGE_v630_act3c_sino_soviet_break_effect = yes" in p.read_text(encoding="utf-8-sig", errors="replace")]
        callers += [p.name for p in (MOD / "events").rglob("*.txt")
                    if "DHGE_v630_act3c_sino_soviet_break_effect = yes" in p.read_text(encoding="utf-8-sig", errors="replace")]
        self.assertEqual(sorted(callers), ["DHGE_v300_superevents_effects.txt", "DHGE_v610_cw_crises_events.txt"])

    def test_saigon_annexes_ai_only(self):
        fall = self.eff["DHGE_v630_act3c_saigon_fall_effect"]
        self.assertRegex(fall, r"limit = \{ VNS = \{ is_ai = yes \} \}\s*log = \"[^\"]*\"\s*annex_country = \{ target = VNS transfer_troops = yes \}")
        # a human South Vietnam: war only when nobody else is drawn in, otherwise the offensive halts without a war
        self.assertEqual(fall.count("declare_war_on"), 1)
        self.assertRegex(fall, r"limit = \{\s*NOT = \{ has_war_with = VNS \}\s*DHGE_v630_act3c_saigon_war_contained = yes\s*\}\s*"
                               r"log = \"DHGE_WAR_DECL[^\"]*\"\s*declare_war_on = \{ target = VNS type = annex_everything \}")
        halt = fall[fall.rindex("else_if"):]
        self.assertNotIn("declare_war_on", halt)
        self.assertIn("custom_effect_tooltip = DHGE_v630_act3c.saigon_halted_tt", halt)
        self.assertIn("set_global_flag = DHGE_v630_act3c_saigon_halted", halt)
        # the fall waits 30 days: an unanswered DHGE_v550_act3.5 closes after 13 days, so the USA has chosen by then
        start = self.eff["DHGE_v630_act3c_saigon_start_effect"]
        self.assertIn("country_event = { id = DHGE_v630_act3c.3 days = 30 }", start)
        self.assertNotIn("days = 14", start)
        aid = self.eff["DHGE_v630_act3c_saigon_aid_effect"]
        self.assertIn("country_event = { id = DHGE_v630_act3c.4 days = 180 }", aid)
        self.assertEqual(len(re.findall(r"send_equipment = \{[^}]*target = VNS", aid)), 3)
        ev3 = events_by_id(read(EVENTS))["DHGE_v630_act3c.3"]
        a3, c3, b3 = options(ev3)
        self.assertIn("NOT = { has_global_flag = DHGE_v630_act3c_saigon_aid }", a3)
        self.assertIn("NOT = { DHGE_v630_act3c_saigon_offensive_blocked = yes }", a3)
        self.assertIn("DHGE_v630_act3c_saigon_fall_effect = yes", a3)
        self.assertIn("name = DHGE_v630_act3c.3.c", c3)
        self.assertIn("DHGE_v630_act3c_saigon_offensive_blocked = yes", c3)
        self.assertIn("DHGE_v630_act3c_saigon_fall_effect = yes", c3)
        self.assertNotIn("saigon_fall_effect", b3)
        # the first matching desc wins: the halted and the war texts come before the surrender text
        descs = re.findall(r"text = (DHGE_v630_act3c\.3\.\w+)", ev3)
        self.assertEqual(descs, ["DHGE_v630_act3c.3.d_halt", "DHGE_v630_act3c.3.d_war", "DHGE_v630_act3c.3.d",
                                 "DHGE_v630_act3c.3.d_aid"])
        ev4 = events_by_id(read(EVENTS))["DHGE_v630_act3c.4"]
        a4, b4 = options(ev4)
        self.assertIn("NOT = { DHGE_v630_act3c_saigon_offensive_blocked = yes }", a4)
        self.assertIn("name = DHGE_v630_act3c.4.b", b4)
        self.assertIn("DHGE_v630_act3c_saigon_offensive_blocked = yes", b4)
        self.assertIn("text = DHGE_v630_act3c.4.d_halt", ev4)

    def test_war_guards(self):
        g = top_blocks(read(GUARDS))
        self.assertEqual(sorted(g), ["DHGE_v630_act3c_afghan_takeover_possible", "DHGE_v630_act3c_saigon_offensive_blocked",
                                     "DHGE_v630_act3c_saigon_war_contained", "DHGE_v630_act3c_sino_viet_war_contained",
                                     "DHGE_v630_act3c_sino_viet_war_in_play"])
        for name, side, target in (("DHGE_v630_act3c_saigon_war_contained", "VIN", "VNS"),
                                   ("DHGE_v630_act3c_sino_viet_war_contained", "PRC", "VIN")):
            with self.subTest(trigger=name):
                body = g[name]
                self.assertIn(f"tag = {side}", body)
                self.assertIn(f"country_exists = {target}", body)
                head = body[:body.index(f"{target} = {{")]
                self.assertIn("is_subject = no", head)
                self.assertIn(f"NOT = {{ any_country = {{ NOT = {{ tag = {side} }} has_war_together_with = {side} }} }}", head)
                tgt = _block_at(body, body.index(f"{target} = {{"))
                self.assertIn("is_subject = no", tgt)
                # Subjects of either side may join (Laos and Cambodia with Hanoi); the annexation decisions often
                # leave a puppet, and a has-subjects check would call the historical war off for good
                self.assertNotIn("any_subject_country", body)
                self.assertIn(f"NOT = {{ any_country = {{ NOT = {{ tag = {target} }} has_war_together_with = {target} }} }}", tgt)
                if side == "VIN":
                    self.assertIn("is_in_faction = no", head)
                    self.assertIn("is_in_faction = no", tgt)
                    self.assertIn(f"NOT = {{ any_country = {{ has_guaranteed = {target} }} }}", tgt)
                else:
                    # 1979: only a faction partner, a guarantor other than China, an overlord or a co-belligerent
                    # would be dragged in; a faction with no other member drags nobody
                    self.assertNotIn("is_in_faction = no", body)
                    self.assertIn(f"NOT = {{ any_other_country = {{ is_in_faction_with = {side} }} }}", head)
                    self.assertIn(f"NOT = {{ any_other_country = {{ is_in_faction_with = {target} }} }}", tgt)
                    self.assertIn(f"NOT = {{ any_country = {{ NOT = {{ tag = {side} }} has_guaranteed = {target} }} }}", tgt)
        blocked = g["DHGE_v630_act3c_saigon_offensive_blocked"]
        self.assertIn("VNS = { is_ai = no }", blocked)
        self.assertIn("NOT = { DHGE_v630_act3c_saigon_war_contained = yes }", blocked)
        afg = g["DHGE_v630_act3c_afghan_takeover_possible"]
        for cond in ("country_exists = AFG", "is_ai = yes", "NOT = { has_war_with = SOV }", "is_subject = no",
                     "is_subject_of = SOV"):
            self.assertIn(cond, afg)

    def test_iran_and_afghanistan(self):
        per = self.eff["DHGE_v630_act3c_iran_revolution_effect"]
        self.assertIn("set_politics = { ruling_party = authoritarian elections_allowed = no }", per)
        self.assertIn("ideology = theocracy_auth", per)
        self.assertIn("leave_faction = yes", per)
        # no random generic portrait: the neutral vacant silhouette, explicitly
        self.assertEqual(re.findall(r"picture = (\S+)", per), ["GFX_P_Vacant"])
        self.assertIn("add_timed_idea = { idea = DHGE_v630_act3c_oil_shock_1979 days = 365 }", per)
        afg = self.eff["DHGE_v630_act3c_afghan_intervention_effect"]
        self.assertEqual(re.findall(r"picture = (\S+)", afg), ["GFX_P_Vacant"])
        # the puppet tooltip shows only in the branch that really makes the puppet; the other branch says so plainly
        lim = _block_at(afg, afg.index("limit"))
        self.assertIn("DHGE_v630_act3c_afghan_takeover_possible = yes", lim)
        took = afg[:afg.index("else_if")]
        self.assertIn("custom_effect_tooltip = DHGE_v610_cw.9.a_tt", took)
        self.assertIn("puppet = AFG", took)
        other = afg[afg.index("else_if"):]
        self.assertIn("custom_effect_tooltip = DHGE_v630_act3c.afghan_no_puppet_tt", other)
        for word in ("puppet = AFG", "set_politics", "DHGE_v610_cw.9.a_tt", "set_global_flag"):
            self.assertNotIn(word, other)
        self.assertIn("set_politics = { ruling_party = communist elections_allowed = no }", afg)
        self.assertIn("puppet = AFG", afg)
        # a player's Afghanistan is not taken over: is_ai = yes lives in the guard (test_war_guards)
        self.assertIn("add_timed_idea = { idea = DHGE_v630_act3c_afg_mujahideen_insurgency", afg)
        self.assertIn("add_timed_idea = { idea = DHGE_v630_act3c_sov_afghan_quagmire", afg)
        self.assertIn("set_global_flag = DHGE_v630_act3c_afghan_soviet_puppet", afg)

    def test_mozambique_shows_the_frelimo_flag(self):
        body = self.eff["DHGE_v630_act3c_lusophone_release_effect"]
        mzb = _block_at(body, body.index("MZB = {"))
        self.assertIn("set_politics = { ruling_party = communist elections_allowed = no }", mzb)
        self.assertRegex(mzb, r"limit = \{ has_cosmetic_tag = MZB_POR \}\s*drop_cosmetic_tag = yes")
        ang = _block_at(body, body.index("ANG = {"))
        self.assertRegex(ang, r"limit = \{ has_cosmetic_tag = ANG_POR \}\s*drop_cosmetic_tag = yes")

    def test_every_tag_is_existence_checked_and_defined(self):
        text = (strip_comments(read(EFFECTS)) + strip_comments(read(DECISIONS)) + strip_comments(read(TRIGGERS))
                + strip_comments(read(GUARDS)))
        # scoped or acted-on tags; a bare "tag = X" comparison needs no existence check
        tags = set(re.findall(r"\b([A-Z]{3})\s*=\s*\{", text)) | set(re.findall(r"\b(?:release|puppet|target)\s*=\s*([A-Z]{3})\b", text))
        tags -= {"NOT", "AND"}
        defined = set()
        for fp in (MOD / "common" / "country_tags").glob("*.txt"):
            defined |= set(re.findall(r"(?m)^([A-Z][A-Z0-9]{2})\s*=", fp.read_text(encoding="utf-8-sig", errors="replace")))
        for tag in sorted(tags):
            with self.subTest(tag=tag):
                self.assertIn(tag, defined)
                if tag == "CHI":
                    continue  # removal from the UN array must also run for a CHI that no longer exists
                self.assertIn(f"country_exists = {tag}", text)


class TestEventsAndLoc(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.events = events_by_id(read(EVENTS))
        cls.en = loc_keys(LOC["english"])
        cls.zh = loc_keys(LOC["simp_chinese"])

    def test_twelve_events_all_fired(self):
        self.assertEqual(sorted(self.events, key=lambda e: int(e.rsplit(".", 1)[1])),
                         [f"DHGE_v630_act3c.{i}" for i in range(1, 13)])
        sources = read(EFFECTS) + read(EVENTS)
        for eid in self.events:
            with self.subTest(event=eid):
                self.assertRegex(sources, rf"country_event = \{{ id = {re.escape(eid)} days = \d+ \}}")
                self.assertNotIn(pics.PLACEHOLDER, self.events[eid])

    def test_pla_withdrawal_picture_is_era_neutral(self):
        # report_event_chinese_soldiers shows 1930s National Revolutionary Army troops; the 1979 withdrawal uses a
        # wrecked building with nobody in uniform in shot
        pics7 = re.findall(r"\bpicture\s*=\s*(\S+)", self.events["DHGE_v630_act3c.7"])
        self.assertEqual(pics7, ["GFX_report_event_generic_ruins"])
        self.assertNotIn("GFX_report_event_chinese_soldiers", read(EVENTS))
        # the February 1979 crossing (.6) is no longer shown with the snowy 1969 Zhenbao photograph
        pics6 = re.findall(r"\bpicture\s*=\s*(\S+)", self.events["DHGE_v630_act3c.6"])
        self.assertEqual(pics6, ["GFX_report_event_generic_ruins"])
        self.assertNotIn("zhenbao", strip_comments(read(EVENTS)))

    def test_called_events_exist(self):
        for eid in re.findall(r"id = (DHGE_v630_act3c\.\d+)", read(EFFECTS)):
            self.assertIn(eid, self.events)

    def test_loc_complete_in_both_languages(self):
        self.assertEqual(set(self.en), set(self.zh))
        used = set()
        for eid, body in self.events.items():
            used |= set(re.findall(r"(?:title|desc|text|name|custom_effect_tooltip)\s*=\s*(DHGE_[\w.]+)", body))
        for rel in (EFFECTS, ACT3_EVENTS):
            used |= {k for k in re.findall(r"(?:name|custom_effect_tooltip|long_name)\s*=\s*(DHGE_v630_act3c[\w.]+)", read(rel))}
        used |= set(re.findall(r"(?m)^\t\t(DHGE_v630_act3c_\w+)\s*=\s*\{", read(IDEAS)))
        used |= {k + "_desc" for k in re.findall(r"(?m)^\t\t(DHGE_v630_act3c_\w+)\s*=\s*\{", read(IDEAS))}
        used |= {"DHGE_v630_dec_arm_the_mujahideen", "DHGE_v630_dec_arm_the_mujahideen_desc"}
        used.discard("DHGE_v610_cw.9.a_tt")
        missing = sorted(k for k in used if k not in self.en)
        self.assertEqual(missing, [])
        for key, val in self.zh.items():
            with self.subTest(key=key):
                self.assertTrue(val.strip())
                if not key.endswith(("_irp",)):
                    self.assertRegex(val, r"[一-鿿]")

    def test_no_forbidden_words(self):
        for rel in LOC.values():
            text = read(rel)
            self.assertIsNone(re.search(r"\b(TNO|KR|KX)\b", text))
            self.assertIsNone(re.search(r"(?i)\b(AI|ChatGPT|Claude|Gemini|LLM)\b", text))

    def test_ideas_used_and_decision_wired(self):
        ideas = re.findall(r"(?m)^\t\t(DHGE_v630_act3c_\w+)\s*=\s*\{", read(IDEAS))
        self.assertEqual(len(ideas), 4)
        eff = read(EFFECTS)
        for idea in ideas:
            self.assertIn(f"idea = {idea}", eff)
        dec = read(DECISIONS)
        self.assertTrue(dec.lstrip("﻿").splitlines()[1].startswith("DHGE_v610_cw_crises_cat = {"))
        self.assertIn("allowed = { original_tag = USA }", dec)
        self.assertIn("DHGE_v630_act3c_arm_mujahideen_effect = yes", dec)
        self.assertIn("has_global_flag = DHGE_v630_act3c_afghan_soviet_puppet", dec)
        self.assertIn("DHGE_v630_act3c_pakistan_conduit = yes", dec)

    def test_file_format(self):
        for rel in (EVENTS, EFFECTS, TRIGGERS, GUARDS, IDEAS, DECISIONS):
            raw = (MOD / rel).read_bytes()
            with self.subTest(file=rel):
                self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
                self.assertNotIn(b"\r\n", raw)
                self.assertNotIn(b"on_daily", raw)
                self.assertNotRegex(raw.decode("utf-8"), r"(?m)^ +\S")
                txt = strip_comments(raw.decode("utf-8"))
                self.assertEqual(txt.count("{"), txt.count("}"))
        for rel in list(LOC.values()) + list(V610_LOC.values()):
            raw = (MOD / rel).read_bytes()
            with self.subTest(file=rel):
                self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
                self.assertNotIn(b"\r\n", raw)


if __name__ == "__main__":
    unittest.main(verbosity=1)
