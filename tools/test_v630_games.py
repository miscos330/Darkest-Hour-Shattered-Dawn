"""v6.3.0 lane GAMES: Olympics and World's Fairs become choice events; dated Games events run through 1980.

    python -X utf8 tools/test_v630_games.py

Fixture tests prove each scanner fails a bad input and passes a good one; live-tree tests run the same scanners on
the lane files. Nothing here starts the game: whether the events show the right options, and whether PP really
stays flat after a choice, needs a live test.
"""

from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
MOD = PROJECT_ROOT / "mod"
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import check_mod  # noqa: E402
from _paths import CHECK_WORKTREE_EOL  # noqa: E402
from pdx_parser import children_of, first_scalar, parse_text, strip_quotes, walk_nodes  # noqa: E402

try:
    import test_v670_S as style  # noqa: E402
except ImportError:
    style = None

NS = "DHGE_v630_games"
EVT_REL = "events/DHGE_v630_games_events.txt"
OA_REL = "common/on_actions/DHGE_v630_games_on_actions.txt"
EFF_REL = "common/scripted_effects/DHGE_v630_games_effects.txt"
TRG_REL = "common/scripted_triggers/DHGE_v630_games_triggers.txt"
OPN_REL = "common/opinion_modifiers/DHGE_v630_games_opinions.txt"
HUB_EFF_REL = "common/scripted_effects/DHGE_v680_hub_effects.txt"
LOC_EN_REL = "localisation/english/DHGE_v630_games_l_english.yml"
LOC_CN_REL = "localisation/simp_chinese/DHGE_v630_games_l_simp_chinese.yml"
HUB_LOC_EN_REL = "localisation/english/DHGE_v680_hub_l_english.yml"
HUB_LOC_CN_REL = "localisation/simp_chinese/DHGE_v680_hub_l_simp_chinese.yml"
SCRIPT_RELS = (EVT_REL, OA_REL, EFF_REL, TRG_REL, OPN_REL)

# Hub button -> (event, host tag). The host sees host options; everyone else sees showcase / team / boycott.
HUB_EVENTS = {
    "olympics_1936": (1, "GER"), "worldfair_1939": (2, "USA"), "olympics_1948": (3, "ENG"),
    "olympics_1952": (4, "FIN"), "olympics_1956": (5, "AST"), "worldfair_1958": (6, "BEL"),
    "olympics_1960": (7, "ITA"), "olympics_1964": (8, "JAP"),
}
DATED_EVENTS = (10, 11, 12, 13, 14, 15, 16, 17, 18)
NEWS_EVENTS = (12, 15, 16, 18)
# Set only when the Soviet Union chooses to intervene (cw.9 option a, or the Act III fallback act3.12). The older
# storm333_1979_started flag is set when the question is sent, before the choice, so it must not key the boycott.
AFGHAN_FLAG = "DHGE_v610_kabul_intervened"
STORM_FLAG = "DHGE_v610_storm333_1979_started"
BOYCOTT_JOINED_FLAG = "DHGE_v630_games_moscow_boycott_joined"
# Set only where the Soviet takeover in Kabul really happens (DHGE_v630_act3c_afghan_intervention_effect); .17 says
# "Soviet troops have entered Afghanistan" only then.
PUPPET_FLAG = "DHGE_v630_act3c_afghan_soviet_puppet"
GFX_REL = "interface/DHGE_v630_games_pictures.gfx"
HUB_TRG_REL = "common/scripted_triggers/DHGE_v680_hub_triggers.txt"
# Pictures the review rejected for these events (wrong country, era or flag).
REJECTED_PICTURES = {
    "GFX_report_event_royal_parade", "GFX_report_event_DEN_celebration", "GFX_report_event_generic_italian_celebration",
    "GFX_report_event_japanese_parade", "GFX_news_event_olympics_1940", "GFX_report_event_crowd_in_prague",
    "GFX_report_event_communists_cheer",
}
# Event -> picture chosen after looking at it: Berlin and New York crops of their own news photographs; the
# post-war Games share a flag-free crop of packed stands, Expo 58 a crop of an exhibition hall with visitors.
EVENT_PICTURES = {
    1: "GFX_report_DHGE_v630_games_berlin_1936", 2: "GFX_report_DHGE_v630_games_new_york_1939",
    3: "GFX_report_DHGE_v630_games_stadium", 4: "GFX_report_DHGE_v630_games_stadium",
    5: "GFX_report_DHGE_v630_games_stadium", 6: "GFX_report_DHGE_v630_games_expo",
    7: "GFX_report_DHGE_v630_games_stadium", 8: "GFX_report_DHGE_v630_games_stadium",
    18: "GFX_news_DHGE_v630_games_stadium",
}
# Hub button -> (opens, closes): shown only in games started before the Games, and only until about a year on.
HUB_WINDOWS = {
    "olympics_1936": ("1936.8.1", "1937.1.1"), "worldfair_1939": ("1939.4.1", "1941.1.1"),
    "olympics_1948": ("1948.7.1", "1949.1.1"), "olympics_1952": ("1952.7.1", "1953.1.1"),
    "olympics_1956": ("1956.11.1", "1957.1.1"), "worldfair_1958": ("1958.4.1", "1959.1.1"),
    "olympics_1960": ("1960.8.1", "1961.1.1"), "olympics_1964": ("1964.10.1", "1965.1.1"),
}
BOOKMARK_1950_FLAG = "DHGE_v630_1950_bookmark_active"
LOC_LINE_RE = re.compile(r'^\s*([A-Za-z0-9_.\-]+):\d*\s*"(.*)"\s*(?:#.*)?$')
TAG_RE = re.compile(r"^[A-Z][A-Z0-9]{2}$")
NOT_TAGS = {"AND", "NOT", "ROOT", "FROM", "PREV", "THIS", "OR"}
BANNED_PUBLIC_RE = re.compile(r"\bTNO\b|\bKR\b|\bKX\b|\bAI\b|人工智能|作者|贡献者|\bauthor\b|\bcontributor\b", re.I)


def read(rel: str) -> str:
    return (MOD / rel).read_text(encoding="utf-8-sig")


def nodes_of(rel: str) -> list:
    return parse_text(read(rel))


def load_loc(rel: str) -> dict[str, str]:
    out = {}
    for line in read(rel).splitlines()[1:]:
        m = LOC_LINE_RE.match(line)
        if m:
            out[m.group(1)] = m.group(2)
    return out


def events_by_id(nodes: list) -> dict[str, object]:
    return {first_scalar(children_of(n), "id"): n for n in nodes if n.key in ("country_event", "news_event")}


def positive_pp(nodes: list) -> list[int]:
    """Lines of every add_political_power with a positive (or non-numeric) amount anywhere in the tree."""
    out = []
    for n in walk_nodes(nodes):
        if n.key == "add_political_power" and isinstance(n.value, str):
            try:
                if float(strip_quotes(n.value)) > 0:
                    out.append(n.line)
            except ValueError:
                out.append(n.line)
    return out


def option_trigger_text(opt) -> str:
    trig = [c for c in children_of(opt) if c.key == "trigger"]
    return " ".join(norm_text(c) for c in trig)


def norm_text(node) -> str:
    def flat(n) -> str:
        if isinstance(n.value, list):
            return f"{n.key} = {{ " + " ".join(flat(c) for c in n.value) + " }"
        return f"{n.key} {n.op} {n.value}" if n.key is not None else str(n.value)
    return " ".join(flat(c) for c in children_of(node)) if isinstance(node.value, list) else flat(node)


def always_option_problems(event, host: str | None) -> list[str]:
    """Every country that can receive the event has an option it can always take (no money check)."""
    opts = [o for o in children_of(event) if o.key == "option"]
    free = [option_trigger_text(o) for o in opts if "has_specific_amount_of_money" not in option_trigger_text(o)]
    if host is None:
        return [] if any(t == "" for t in free) else ["no option without a trigger"]
    out = []
    if not any(t == f"original_tag = {host}" for t in free):
        out.append(f"host {host} has no free option")
    if not any(t == f"NOT = {{ original_tag = {host} }}" for t in free):
        out.append(f"non-hosts of {host} have no free option")
    return out


def unguarded_tags(text: str) -> list[str]:
    """Tags opened as a scope (TAG = { ... }) without a country_exists = TAG guard anywhere in the same file."""
    nodes = parse_text(text)
    scoped = {n.key for n in walk_nodes(nodes) if n.key and TAG_RE.match(n.key) and isinstance(n.value, list)} - NOT_TAGS
    return sorted(t for t in scoped if f"country_exists = {t}" not in text)


def on_daily_hooks(text: str) -> list[str]:
    return re.findall(r"\bon_daily\w*\s*=", re.sub(r"#[^\n]*", "", text))


def mutex_problems(text: str) -> list[str]:
    """on_monthly guarded by a global flag that it sets for 25 days before doing any work."""
    nodes = parse_text(re.sub(r"#[^\n]*", "", text))
    monthly = [n for n in walk_nodes(nodes) if n.key == "on_monthly"]
    if not monthly:
        return ["no on_monthly"]
    flat = norm_text(monthly[0])
    m = re.search(r"NOT = \{ has_global_flag = (\w+) \}", flat)
    if not m:
        return ["no global-flag mutex in the limit"]
    if f"set_global_flag = {{ flag = {m.group(1)} value = 1 days = 25 }}" not in flat:
        return [f"mutex {m.group(1)} is not set for 25 days"]
    return []


def file_format_problems(rel: str, raw: bytes) -> list[str]:
    out = []
    if rel.endswith(".yml"):
        if not raw.startswith(b"\xef\xbb\xbf"):
            out.append("yml without BOM")
        if b"\r\n" in raw:
            out.append("yml with CRLF (loc files here are LF)")
    else:
        if raw.startswith(b"\xef\xbb\xbf"):
            out.append("txt with BOM")
        if raw.count(b"\n") != raw.count(b"\r\n"):
            out.append("txt not CRLF throughout")
    return out


class GamesFixtures(unittest.TestCase):
    def test_positive_pp_scanner(self):
        self.assertEqual(positive_pp(parse_text("option = { add_political_power = -50 add_stability = 0.02 }")), [])
        self.assertEqual(len(positive_pp(parse_text("option = { if = { limit = { always = yes } add_political_power = 25 } }"))), 1)
        self.assertEqual(len(positive_pp(parse_text("option = { add_political_power = var_pp }"))), 1)

    def test_always_option_scanner(self):
        good = parse_text("country_event = { option = { trigger = { original_tag = GER } } option = { trigger = { NOT = { original_tag = GER } } } }")[0]
        self.assertEqual(always_option_problems(good, "GER"), [])
        rich_only = parse_text(
            "country_event = { option = { trigger = { original_tag = GER } }"
            " option = { trigger = { NOT = { original_tag = GER } set_temp_variable = { amount_of_money_to_check = 100 }"
            " has_specific_amount_of_money = yes } } }")[0]
        self.assertEqual(always_option_problems(rich_only, "GER"), ["non-hosts of GER have no free option"])
        self.assertEqual(always_option_problems(parse_text("news_event = { option = { name = x } }")[0], None), [])
        self.assertTrue(always_option_problems(parse_text("news_event = { option = { trigger = { tag = GER } } }")[0], None))

    def test_unguarded_tag_scanner(self):
        self.assertEqual(unguarded_tags("x = { if = { limit = { country_exists = JAP } JAP = { add_stability = 0.01 } } }"), [])
        self.assertEqual(unguarded_tags("x = { JAP = { add_stability = 0.01 } }"), ["JAP"])

    def test_mutex_and_daily_scanners(self):
        good = ("on_actions = { on_monthly = { effect = { if = { limit = { NOT = { has_global_flag = L } }"
                " set_global_flag = { flag = L value = 1 days = 25 } x = yes } } } }")
        self.assertEqual(mutex_problems(good), [])
        self.assertTrue(mutex_problems(good.replace("days = 25", "days = 5")))
        self.assertTrue(mutex_problems("on_actions = { on_monthly = { effect = { x = yes } } }"))
        self.assertEqual(on_daily_hooks("on_actions = { on_monthly = { } }"), [])
        self.assertEqual(len(on_daily_hooks("on_actions = { on_daily_GER = { } }")), 1)

    def test_file_format_scanner(self):
        self.assertEqual(file_format_problems("a.txt", b"x\r\ny\r\n"), [])
        self.assertTrue(file_format_problems("a.txt", b"x\ny\r\n"))
        self.assertEqual(file_format_problems("a.yml", b"\xef\xbb\xbfl_english:\n"), [])
        self.assertTrue(file_format_problems("a.yml", b"l_english:\r\n"))


class GamesLiveTree(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.evt_text = read(EVT_REL)
        cls.events = events_by_id(parse_text(cls.evt_text))
        cls.eff_text = read(EFF_REL)
        cls.trg_text = read(TRG_REL)
        cls.oa_text = read(OA_REL)
        cls.hub_eff = read(HUB_EFF_REL)
        cls.en, cls.cn = load_loc(LOC_EN_REL), load_loc(LOC_CN_REL)
        cls.hub_en, cls.hub_cn = load_loc(HUB_LOC_EN_REL), load_loc(HUB_LOC_CN_REL)

    def test_file_formats(self):
        for rel in SCRIPT_RELS + (LOC_EN_REL, LOC_CN_REL):
            probs = file_format_problems(rel, (MOD / rel).read_bytes())
            # git sets line endings on CI checkouts; the BOM checks still run there.
            self.assertEqual([p for p in probs if CHECK_WORKTREE_EOL or "CRLF" not in p], [], rel)
        self.assertTrue(self.evt_text.startswith("# Darkest Hour: Shattered Dawn (v6.3.0)"))
        self.assertIn(f"add_namespace = {NS}", self.evt_text)
        for rel in SCRIPT_RELS:
            ok, errs = check_mod.check_brace_balance(read(rel)) if hasattr(check_mod, "check_brace_balance") else (True, [])
            self.assertTrue(ok, f"{rel}: {errs}")

    def test_every_event_defined_and_well_formed(self):
        want = [f"{NS}.{n}" for n, _h in HUB_EVENTS.values()] + [f"{NS}.{n}" for n in DATED_EVENTS]
        self.assertEqual(sorted(self.events), sorted(want))
        for eid, ev in self.events.items():
            kids = children_of(ev)
            self.assertEqual(first_scalar(kids, "is_triggered_only"), "yes", eid)
            self.assertEqual(first_scalar(kids, "title"), f"{eid}.t", eid)
            self.assertTrue(first_scalar(kids, "picture"), eid)
            self.assertNotIn("mean_time_to_happen", norm_text(ev), eid)
            opts = [o for o in kids if o.key == "option"]
            self.assertTrue(opts, eid)
            for o in opts:
                self.assertTrue(first_scalar(children_of(o), "name"), eid)
                self.assertTrue([c for c in children_of(o) if c.key == "ai_chance"], f"{eid}: option without ai_chance")
            n = int(eid.split(".")[1])
            self.assertEqual(ev.key == "news_event", n in NEWS_EVENTS, eid)
            if ev.key == "news_event":
                self.assertEqual(first_scalar(kids, "major"), "yes", eid)

    def test_no_option_or_effect_grants_pp(self):
        for rel in (EVT_REL, EFF_REL):
            self.assertEqual(positive_pp(nodes_of(rel)), [], rel)
        hub = parse_text(self.hub_eff)
        for key, (n, _host) in HUB_EVENTS.items():
            blk = [x for x in hub if x.key == f"DHGE_v680_hub_chr_{key}_effect"]
            self.assertEqual(len(blk), 1, key)
            body = norm_text(blk[0])
            self.assertIn(f"set_country_flag = DHGE_v680_hub_chr_{key}_done", body)
            self.assertIn(f"country_event = {{ id = {NS}.{n} }}", body)
            for gone in ("add_political_power", "add_money_with_tooltip_effect", "add_stability", "money_to_gain"):
                self.assertNotIn(gone, body, f"{key}: the hub button still pays out directly")

    def test_pp_refund_metric_has_no_lane_items_and_stays_under_baseline(self):
        items = check_mod._v660_pp_refund_items(check_mod._V660Index(MOD))
        mine = [x for x in items if "DHGE_v680_hub_chr_" in x or "v630_games" in x]
        self.assertEqual(mine, [])
        base = json.loads((PROJECT_ROOT / "baseline" / "v660_quality_baselines.json").read_text(encoding="utf-8"))
        # 1950 decisions the metric lists for another reason: it cannot see the cost of the steps before them (in brackets),
        # or the decision is free and the gain is the single peace settlement of a later event.
        chains_1950 = {
            "decision p8s_omk_meet",  # needs the advertisement of p8s_omk_notice (15) each time
            "decision p8w_urm_handover",  # 20 each; the 30 come once, with the third batch
            "decision p8war_envoy",  # free; 25 once, when the war aim is given up (p8_peace)
            "decision p8war_halt",  # the same single settlement after a war
            "decision p8war_standdown",  # the same single settlement
        }
        known = set(base["metrics"]["pp_refund_exceeds_cost"]["items"])
        self.assertEqual(sorted(set(items) - known - chains_1950), [])

    def test_every_event_has_an_always_available_option(self):
        for _key, (n, host) in HUB_EVENTS.items():
            self.assertEqual(always_option_problems(self.events[f"{NS}.{n}"], host), [], n)
        self.assertEqual(always_option_problems(self.events[f"{NS}.17"], "SOV"), [])
        for n in (10, 11, 12, 13, 14, 15, 16, 18):
            self.assertEqual(always_option_problems(self.events[f"{NS}.{n}"], None), [], n)

    def test_hub_events_offer_host_showcase_team_and_boycott(self):
        for _key, (n, host) in HUB_EVENTS.items():
            ev = self.events[f"{NS}.{n}"]
            names = [first_scalar(children_of(o), "name") for o in children_of(ev) if o.key == "option"]
            self.assertEqual(len(names), 5, n)
            for o in children_of(ev):
                if o.key != "option":
                    continue
                trig = option_trigger_text(o)
                body = norm_text(o)
                if "has_specific_amount_of_money" in trig:
                    m = re.search(r"amount_of_money_to_check = (\d+)", trig)
                    self.assertIsNotNone(m, n)
                    self.assertIn(f"money_to_gain = -{m.group(1)}", body, f"{n}: money gate and cost differ")
                if first_scalar(children_of(o), "name").endswith(("_boycott", "_stay_away")):
                    self.assertIn("add_war_support = 0.02", body.replace("DHGE_v630_games_boycott_effect = yes",
                                                                        "add_war_support = 0.02"), n)
                    self.assertIn(f"NOT = {{ original_tag = {host} }}", trig, n)

    def test_boycott_gates(self):
        def trig(n: int, name: str) -> str:
            ev = self.events[f"{NS}.{n}"]
            return next(option_trigger_text(o) for o in children_of(ev)
                        if o.key == "option" and first_scalar(children_of(o), "name") == name)
        self.assertIn("DHGE_v630_games_1956_crisis_trigger = yes", trig(5, f"{NS}_opt_boycott"))
        moscow = trig(17, f"{NS}.17.boycott")
        self.assertIn(f"has_global_flag = {AFGHAN_FLAG}", moscow)
        self.assertIn("NOT = { original_tag = SOV }", moscow)
        crisis = re.search(r"DHGE_v630_games_1956_crisis_trigger = \{(.*?)\n\}", self.trg_text, re.S).group(1)
        for flag in re.findall(r"has_global_flag = (\w+)", crisis):
            self.assertTrue(self._flag_is_set_somewhere(flag), flag)
        for focus in re.findall(r"has_completed_focus = (\w+)", crisis):
            self.assertTrue(self._defined_somewhere(rf"\bid = {focus}\b", "common/national_focus"), focus)
        self.assertTrue(self._flag_is_set_somewhere(AFGHAN_FLAG))

    def test_ger_1936_skip_matches_dh_history(self):
        self.assertIn("limit = { DHGE_v630_games_ger_1936_chain_ran_trigger = yes }", self.hub_eff)
        ger_hist = (MOD / "history/countries/GER - Germany.txt").read_text(encoding="utf-8-sig", errors="replace")
        gate = ger_hist.find("has_start_date < 1936.01.02")
        self.assertGreater(gate, 0, "GER history no longer gates its 1933-only events on has_start_date < 1936.01.02")
        self.assertIn("news_event = { id = GER_Olympics.1", ger_hist[gate:gate + 300],
                      "GER_Olympics.1 is no longer scheduled inside the 1933-only block")
        trig = re.search(r"DHGE_v630_games_ger_1936_chain_ran_trigger = \{(.*?)\n\}", self.trg_text, re.S).group(1)
        self.assertIn("original_tag = GER", trig)
        self.assertIn("has_start_date < 1936.1.2", trig)

    def test_monthly_pulse(self):
        self.assertEqual(on_daily_hooks(self.oa_text), [])
        self.assertEqual(mutex_problems(self.oa_text), [])
        self.assertIn("DHGE_v630_games_pulse_window_trigger = yes", self.oa_text)
        pulse = next(n for n in parse_text(self.eff_text) if n.key == "DHGE_v630_games_monthly_pulse_effect")
        branches = [c for c in children_of(pulse) if c.key == "if"]
        self.assertEqual(len(branches), 6)
        for b in branches:
            flat = norm_text(b)
            flag = re.search(r"NOT = \{ has_global_flag = (DHGE_v630_games_\w+_done) \}", flat)
            self.assertIsNotNone(flag, flat[:80])
            self.assertIn(f"set_global_flag = {flag.group(1)}", flat)
            self.assertRegex(flat, r"date > \d{4}\.\d+\.\d+ date < \d{4}\.\d+\.\d+", "every branch has a closed date window")
        flat = " ".join(norm_text(b) for b in branches)
        self.assertIn("JAP = { has_war_with = CHI }", flat)
        self.assertIn(f"has_global_flag = {AFGHAN_FLAG}", flat)
        self.assertIn("is_ai = no", flat)
        fired = set(re.findall(rf"id = {re.escape(NS)}\.(\d+)", flat))
        self.assertEqual(fired, {str(n) for n in DATED_EVENTS})

    def test_tags_guarded_and_real(self):
        tags = set(check_mod.load_country_tags(MOD)) if hasattr(check_mod, "load_country_tags") else None
        if tags is None:
            text = "\n".join(p.read_text(encoding="utf-8-sig", errors="replace")
                             for p in (MOD / "common/country_tags").glob("*.txt"))
            tags = set(re.findall(r"(?m)^\s*([A-Z][A-Z0-9]{2})\s*=", text))
        for rel in (EVT_REL, EFF_REL, TRG_REL):
            text = read(rel)
            self.assertEqual(unguarded_tags(text), [], rel)
            used = set(re.findall(r"\b(?:original_tag|country_exists|is_in_faction_with|has_war_with) = ([A-Z][A-Z0-9]{2})\b", text))
            used |= {n.key for n in walk_nodes(parse_text(text)) if n.key and TAG_RE.match(n.key)} - NOT_TAGS
            self.assertEqual(sorted(used - tags), [], rel)

    def test_1950_bookmark_flag_name(self):
        """The 1950 start needs no special case: every dated branch needs its own tags to exist, Tokyo 1940 is
        pre-1941, and the 1980 boycott follows the intervention flag wherever the Soviet choice happened."""
        oa = (MOD / "common/on_actions/DHGE_v610_cw_crises_on_actions.txt").read_text(encoding="utf-8-sig")
        chain4 = oa[oa.index("Chain 4"):]
        self.assertIn(f"NOT = {{ has_global_flag = {BOOKMARK_1950_FLAG} }}", chain4[:400])
        self.assertIn(f"set_global_flag = {STORM_FLAG}", chain4)
        self.assertNotIn(f"set_global_flag = {AFGHAN_FLAG}", chain4, "the on_action must not decide the intervention")

    def test_moscow_boycott_follows_the_soviet_choice(self):
        """Finding 2: the dispatch, the description and the boycott option need the intervention flag, which only
        an intervene option sets; the storm333 flag (set when cw.9 is sent) appears nowhere in the lane."""
        for text in (self.evt_text, self.eff_text):
            self.assertNotIn(STORM_FLAG, text)
        cw = (MOD / "events/DHGE_v610_cw_crises_events.txt").read_text(encoding="utf-8-sig")
        ev9 = next(n for n in parse_text(cw)
                   if n.key == "country_event" and first_scalar(children_of(n), "id") == "DHGE_v610_cw.9")
        setters = [first_scalar(children_of(o), "name") for o in children_of(ev9)
                   if o.key == "option" and f"set_global_flag = {AFGHAN_FLAG}" in norm_text(o)]
        self.assertEqual(setters, ["DHGE_v610_cw.9.a"], "only the intervene option of cw.9 sets the flag")
        # Review 2 finding 6: "troops have entered" only after the real takeover; the choice alone gets plainer text
        descs = [norm_text(d) for d in children_of(self.events[f"{NS}.17"]) if d.key == "desc"]
        self.assertEqual(descs, [f"text = {NS}.17.d trigger = {{ has_global_flag = {PUPPET_FLAG} }}",
                                 f"text = {NS}.17.d_intervened trigger = {{ NOT = {{ has_global_flag = {PUPPET_FLAG} }} }}"])
        effects = (MOD / "common/scripted_effects/DHGE_v630_act3_consequences_effects.txt").read_text(encoding="utf-8")
        self.assertEqual(effects.count(f"set_global_flag = {PUPPET_FLAG}"), 1)
        takeover = effects[effects.index("DHGE_v630_act3c_afghan_intervention_effect = {"):]
        takeover = takeover[:takeover.index("else_if")]
        self.assertIn(f"set_global_flag = {PUPPET_FLAG}", takeover)
        self.assertIn("puppet = AFG", takeover)
        for d in (self.en, self.cn):
            self.assertNotRegex(d[f"{NS}.17.d_intervened"], r"troops|entered|苏军|开进")
        # Close-out finding 7: Moscow is named once in the CN sentence; the condition names the Soviet Union
        self.assertIn("苏联不收手，就不派队参加今夏的莫斯科奥运会", self.cn[f"{NS}.17.d_intervened"])
        self.assertEqual(self.cn[f"{NS}.17.d_intervened"].count("莫斯科"), 1)
        self.assertNotIn(f"{NS}.17.d_calm", self.en, "review 2 finding 7: the unreachable text is gone")
        self.assertNotIn(f"{NS}.17.d_calm", self.evt_text)
        # Review 2 finding 12: the question goes out from Washington, not from a 1920s party congress
        self.assertEqual(first_scalar(children_of(self.events[f"{NS}.17"]), "picture"), "GFX_report_USA_Capitol")

    def test_moscow_opening_news_reports_only_a_real_us_boycott(self):
        """Finding 3: _boycott_done is set when the question is sent; .18 keys on a flag the USA's own boycott sets."""
        boy = next(o for o in children_of(self.events[f"{NS}.17"])
                   if o.key == "option" and first_scalar(children_of(o), "name") == f"{NS}.17.boycott")
        self.assertIn(f"if = {{ limit = {{ original_tag = USA }} set_global_flag = {BOYCOTT_JOINED_FLAG} }}", norm_text(boy))
        self.assertEqual(self.evt_text.count(f"set_global_flag = {BOYCOTT_JOINED_FLAG}"), 1)
        ev18 = norm_text(self.events[f"{NS}.18"])
        self.assertIn(f"text = {NS}.18.d trigger = {{ has_global_flag = {BOYCOTT_JOINED_FLAG} }}", ev18)
        self.assertNotIn("moscow_boycott_done", ev18)
        # Finding 5: "first Games in a socialist country" only while the Soviet Union is communist
        self.assertIn(f"text = {NS}.18.d_calm trigger = {{ NOT = {{ has_global_flag = {BOYCOTT_JOINED_FLAG} }} "
                      "SOV = { has_government = communist } }", ev18)
        self.assertIn(f"text = {NS}.18.d_open", ev18)
        for d in (self.en, self.cn):
            self.assertNotRegex(d[f"{NS}.18.d_open"] + d[f"{NS}.17.d_intervened"], r"socialist|社会主义")
            for k in (f"{NS}.17.d", f"{NS}.17.d_intervened"):
                self.assertNotRegex(d[k], r"1979|December|12月", "the intervention date depends on the game")

    def test_pictures_were_replaced_and_registered(self):
        """Finding 1: every rejected picture is gone; the new sprites resolve to files of the house sizes."""
        from PIL import Image
        gfx = (MOD / GFX_REL).read_text(encoding="utf-8")
        sprites = dict(re.findall(r'name = "(\w+)"\s*texturefile = "([^"]+)"', gfx))
        for eid, ev in self.events.items():
            self.assertNotIn(first_scalar(children_of(ev), "picture"), REJECTED_PICTURES, eid)
        for n, want in EVENT_PICTURES.items():
            self.assertEqual(first_scalar(children_of(self.events[f"{NS}.{n}"]), "picture"), want, n)
        for name in set(EVENT_PICTURES.values()):
            self.assertIn(name, sprites)
            with Image.open(MOD / sprites[name]) as im:
                size = im.size
            self.assertEqual(size, (397, 153) if name.startswith("GFX_news_") else (210, 176), name)

    def test_hub_buttons_close_and_need_an_earlier_start(self):
        """Finding 4: no 1936 choice in 1975 or on day one of a 1946/1950 start."""
        trg = parse_text((MOD / HUB_TRG_REL).read_text(encoding="utf-8"))
        for key, (opens, closes) in HUB_WINDOWS.items():
            shown = norm_text(next(n for n in trg if n.key == f"DHGE_v680_hub_chr_{key}_shown_trigger"))
            full = norm_text(next(n for n in trg if n.key == f"DHGE_v680_hub_chr_{key}_trigger"))
            start = re.search(r"has_start_date < (\d+)\.(\d+)\.(\d+)", shown)
            self.assertIsNotNone(start, key)
            o, c = tuple(map(int, opens.split("."))), tuple(map(int, closes.split(".")))
            # The New York fair ran two seasons (1939 and 1940), so a 1940 start still sees it open
            self.assertLessEqual(tuple(map(int, start.groups())), c if key == "worldfair_1939" else o, key)
            self.assertIn(f"date < {closes}", shown, key)
            self.assertIn(f"date > {opens}", full, key)
            self.assertIn(f"date < {closes}", full, key)
            self.assertLessEqual(c[0] - o[0], 2, f"{key}: window longer than the Games year and the next")

    def test_descriptions_follow_the_game(self):
        """Finding 5: guest lists and boycotts in the text need the matching state of the world."""
        def descs(n):
            return {first_scalar(children_of(d), "text"): norm_text(d)
                    for d in children_of(self.events[f"{NS}.{n}"]) if d.key == "desc"}
        d3 = descs(3)
        self.assertEqual(sorted(d3), [f"{NS}.3.d", f"{NS}.3.d_alt"])
        self.assertIn("NOT = { AND = { country_exists = GER GER = { has_government = fascist } } }", d3[f"{NS}.3.d"])
        self.assertIn("SOV = { has_government = communist }", d3[f"{NS}.3.d"])
        self.assertIn("NOT = { AND = {", d3[f"{NS}.3.d_alt"])
        # Review 2 finding 3: the guest list also needs the historical post-war world, not just a non-fascist
        # Germany (a Weimar federation that never lost a war passes the government checks)
        postwar = ("OR = { has_global_flag = DHGE_v530_native_1946_init_done AND = { "
                   "has_global_flag = Victory_In_Europe_Day has_global_flag = Victory_Over_Japan_Day } }")
        for k in (f"{NS}.3.d", f"{NS}.3.d_alt"):
            self.assertIn(postwar, d3[k], k)
        # Close-out finding 4: the hub button sends .3 to whoever clicks it, and the attend options are open to
        # the Soviet Union, Germany and Japan, so those three never read that they stayed away or were not invited
        guests = "NOT = { original_tag = SOV } NOT = { original_tag = GER } NOT = { original_tag = JAP }"
        self.assertIn(f"trigger = {{ {guests} NOT = {{ AND = {{ country_exists = GER", d3[f"{NS}.3.d"])
        self.assertIn(f"NOT = {{ AND = {{ {guests} NOT = {{ AND = {{ country_exists = GER", d3[f"{NS}.3.d_alt"])
        inner = d3[f"{NS}.3.d"].split("trigger = { ", 1)[1].rsplit(" }", 1)[0]
        self.assertIn(f"NOT = {{ AND = {{ {inner} }} }}", d3[f"{NS}.3.d_alt"], ".d_alt must mirror .d exactly")
        for flag in ("DHGE_v530_native_1946_init_done", "Victory_In_Europe_Day", "Victory_Over_Japan_Day"):
            self.assertTrue(self._flag_is_set_somewhere(flag), flag)
        d4 = descs(4)
        self.assertEqual(sorted(d4), [f"{NS}.4.d", f"{NS}.4.d_alt"])
        for s in ("country_exists = PRC", "CHI = { NOT = { has_government = communist } }", "SOV = { has_government = communist }"):
            self.assertIn(s, d4[f"{NS}.4.d"])
        d5 = descs(5)
        self.assertEqual(sorted(d5), sorted(f"{NS}.5.{k}" for k in ("d", "d_suez", "d_hungary", "d_calm")))
        suez, hung = "DHGE_YALTA_ENG_suez_crisis_1956", "DHGE_YALTA_SOV_hungary_crisis_1956"
        self.assertRegex(d5[f"{NS}.5.d_suez"], rf"{suez}.*NOT = \{{ AND = \{{ country_exists = SOV SOV = \{{ has_completed_focus = {hung}")
        self.assertRegex(d5[f"{NS}.5.d_hungary"], rf"{hung}.*NOT = \{{ OR = \{{.*{suez}")
        for lang in (self.en, self.cn):
            self.assertNotRegex(lang[f"{NS}.5.d_suez"], r"Hungary|Netherlands|匈牙利|荷兰")
            self.assertNotRegex(lang[f"{NS}.5.d_hungary"], r"Suez|Egypt|苏伊士|埃及")
            self.assertNotRegex(lang[f"{NS}.3.d_alt"], r"invited|Soviet|邀请|苏联")
            self.assertNotRegex(lang[f"{NS}.4.d_alt"], r"Soviet|China|苏联|中华")
            self.assertNotRegex(lang[f"{NS}.16.d_noroc"], r"Republic of China|中华民国")
        d16 = descs(16)
        self.assertIn("CHI = { NOT = { has_government = communist } }", d16[f"{NS}.16.d"])
        self.assertIn(f"{NS}.16.d_noroc", d16)
        pulse = next(n for n in parse_text(self.eff_text) if n.key == "DHGE_v630_games_monthly_pulse_effect")
        mexico = next(norm_text(c) for c in children_of(pulse) if c.key == "if" and "mexico_1968_done" in norm_text(c))
        self.assertRegex(mexico, r"NOT = \{ country_exists = CSA \}.*news_event = \{ id = DHGE_v630_games\.12")
        montreal = next(norm_text(c) for c in children_of(pulse) if c.key == "if" and "montreal_1976_done" in norm_text(c))
        self.assertIn("country_exists = NZL country_exists = SAF", montreal)

    def test_munich_death_toll(self):
        """Finding 7: two hostages died in the village, nine at Fürstenfeldbruck."""
        en, cn = self.en[f"{NS}.15.d"], self.cn[f"{NS}.15.d"]
        self.assertNotRegex(en, r"(?i)all eleven")
        self.assertNotIn("全部遇难", cn)
        for s in ("two", "nine", "Fürstenfeldbruck"):
            self.assertIn(s, en)
        for s in ("两名", "九名", "菲尔斯滕费尔德布鲁克"):
            self.assertIn(s, cn)

    def test_non_aligned_boycott_is_neutral(self):
        """Finding 8: only a boycott from the Western camp costs Soviet opinion and feeds the US proxy pool."""
        eff = next(n for n in parse_text(self.eff_text) if n.key == "DHGE_v630_games_boycott_effect")
        kids = children_of(eff)
        self.assertEqual([c.key for c in kids], ["add_war_support", "if", "else_if"], "no catch-all else")
        lim = norm_text(next(c for c in children_of(kids[2]) if c.key == "limit"))
        self.assertIn("DHGE_v630_games_western_bloc_trigger = yes", lim)
        self.assertIn("is_in_faction_with = USA", lim)
        self.assertNotIn("has_government = democratic", lim)
        west = norm_text(kids[2])
        self.assertIn("SOV = { add_opinion_modifier", west)
        self.assertIn("global.DHGE_cw_usa_proxy_pts", west)
        self.assertNotIn("SOV = { add_opinion_modifier", norm_text(kids[1]))
        # Review 2 finding 8: the Eastern branch mirrors it - Moscow or allied to Moscow, not merely communist
        east = norm_text(next(c for c in children_of(kids[1]) if c.key == "limit"))
        self.assertIn("DHGE_v630_games_eastern_bloc_trigger = yes", east)
        for s in ("original_tag = SOV", "is_in_faction_with = SOV", "is_subject_of = SOV"):
            self.assertIn(s, east)
        self.assertNotIn("has_government = communist", east)
        self.assertIn("USA = { add_opinion_modifier", norm_text(kids[1]))
        self.assertIn("global.DHGE_cw_sov_proxy_pts", norm_text(kids[1]))

    def test_references_resolve(self):
        opinions = set(re.findall(r"(?m)^\t(\w+) = \{", read(OPN_REL)))
        se = set(re.findall(r"(?m)^(\w+) = \{", self.eff_text))
        st = set(re.findall(r"(?m)^(\w+) = \{", self.trg_text))
        everything = self.evt_text + self.eff_text + self.trg_text + self.oa_text + self.hub_eff
        for m in re.findall(r"modifier = (DHGE_v630_\w+)", everything):
            self.assertIn(m, opinions)
        for m in set(re.findall(r"\b(DHGE_v630_games_\w+_effect) = yes", everything)):
            self.assertIn(m, se)
        for m in set(re.findall(r"\b(DHGE_v630_games_\w+_trigger) = yes", everything)):
            self.assertIn(m, st)
        for eid in set(re.findall(rf"id = ({re.escape(NS)}\.\d+)", everything)):
            self.assertIn(eid, self.events)

    def test_loc_complete_in_both_languages(self):
        keys = set()
        for ev in self.events.values():
            for n in walk_nodes(children_of(ev)):
                if n.key in ("title", "desc", "name", "text") and isinstance(n.value, str):
                    keys.add(strip_quotes(n.value))
        everything = self.evt_text + self.eff_text + self.hub_eff
        keys |= set(re.findall(r"custom_effect_tooltip = (DHGE_v630_\w+)", everything))
        keys |= set(re.findall(r"(?m)^\t(\w+) = \{", read(OPN_REL)))
        self.assertEqual(sorted(k for k in keys if k not in self.en), [])
        self.assertEqual(sorted(k for k in keys if k not in self.cn), [])
        self.assertEqual(sorted(self.en), sorted(self.cn), "both loc files hold the same keys")
        self.assertEqual(sorted(k for k in self.en if k not in keys), [], "no unused loc keys")
        for d in (self.en, self.cn):
            for k, v in d.items():
                self.assertIsNone(BANNED_PUBLIC_RE.search(v), k)

    @unittest.skipIf(style is None, "style linter (test_v670_S) not importable")
    def test_text_style(self):
        def kind(k: str) -> str:
            if k.endswith(".t"):
                return "事件标题"
            if re.search(r"\.d(_\w+)?$", k):
                return "事件描述"
            return "事件选项"
        for k, v in self.cn.items():
            if k.endswith("_tt") or k in ("DHGE_v630_games_goodwill", "DHGE_v630_games_boycott"):
                continue
            with self.subTest(key=k):
                self.assertEqual(style.style_violations(v, kind(k)), [])
                self.assertEqual(style.english_violations(self.en[k], kind(k)), [])

    def test_hub_tooltips_describe_the_choice(self):
        for key in HUB_EVENTS:
            k = f"DHGE_V680_HUB_CHR_{key.upper()}_TT"
            en, cn = self.hub_en[k], self.hub_cn[k]
            self.assertNotIn("political power", en.lower(), k)
            self.assertNotIn("政治点数", cn, k)
            self.assertEqual(en.count("\\n"), cn.count("\\n"), k)
            if style is not None:
                self.assertEqual(style.style_violations(cn, "界面"), [], k)
                self.assertEqual(style.english_violations(en, "界面"), [], k)
            # Finding 6: the boycott line says when a boycott is really offered; the window has an end
            self.assertNotIn("可办展示", cn, k)
            if key in ("olympics_1936", "worldfair_1939"):
                self.assertRegex(en, r"\\nOthers .*(boycott|stay away)\.", k)
                self.assertIn("非主办国", cn, k)
            elif key == "olympics_1956":
                self.assertIn("Suez or Hungarian crisis, or if the host is in the rival bloc", en, k)
                self.assertIn("对立阵营", cn, k)
            else:
                self.assertIn("only if the host is in the rival bloc", en, k)
                self.assertIn("对立阵营", cn, k)
            # Review 2 finding 4: every post-war Games offers a large or a regular team
            if key.startswith("olympics_") and key != "olympics_1936":
                self.assertIn("send a large team or a regular one", en.lower(), k)
                self.assertIn("可派大型或普通代表团", cn, k)
            closes = HUB_WINDOWS[key][1].split(".")[0]
            self.assertIn(f"{closes}年1月1日", cn, k)
            self.assertIn(f"January 1, {closes}", en, k)

    def _flag_is_set_somewhere(self, flag: str) -> bool:
        return self._defined_somewhere(rf"set_global_flag = {flag}\b", "common") or \
            self._defined_somewhere(rf"set_global_flag = {flag}\b", "events")

    @staticmethod
    def _defined_somewhere(pattern: str, sub: str) -> bool:
        rx = re.compile(pattern)
        return any(rx.search(p.read_text(encoding="utf-8-sig", errors="replace")) for p in (MOD / sub).rglob("*.txt"))


if __name__ == "__main__":
    unittest.main()
