"""v6.3.0 lane EGYMEXBOP: Egypt (Palace / Wafd / Free Officers) and Mexico (Cardenistas / Callistas) balance of power.

    python -X utf8 tools/test_v630_egymexbop.py
"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
MOD = PROJECT_ROOT / "mod"
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from _paths import DEFAULT_GAME_DIR, HAS_GAME, skip_unless_worktree_eol  # noqa: E402
from pdx_parser import children_of, first_scalar, get_nodes, parse_file, walk_nodes  # noqa: E402

BOP_FILES = {"DHGE_bop_EGY": "common/bop/DHGE_v270_mena_bop.txt", "DHGE_bop_MEX": "common/bop/DHGE_v270_amer_bop.txt"}
BOP_CATEGORY = {"DHGE_bop_EGY": "DHGE_egy_cat", "DHGE_bop_MEX": "DHGE_mex_cat"}
ON_ACTIONS = "common/on_actions/DHGE_v630_bop_init_on_actions.txt"
EVENTS = "events/DHGE_v630_egy_mex_events.txt"
LOC = {lang: f"localisation/{lang}/DHGE_v630_egy_mex_l_{lang}.yml" for lang in ("english", "simp_chinese")}
EGY_TREE = "common/national_focus/DHGE_egy_focus.txt"
EGY_YALTA_TREE = "common/national_focus/DHGE_act2_yalta_egy_focus.txt"
MEX_TREE = "common/national_focus/DHGE_mex_focus.txt"
ICON_GFX = "interface/DHGE_v630_egy_mex_bop.gfx"
# Each side's own medallion: Egyptian royal crown / 1919 crescent-and-cross; derrick and maize / sabres and sash.
SIDE_ICONS = {
    "DHGE_bop_EGY_left": ("GFX_DHGE_bop_EGY_palace", "gfx/interface/bop/DHGE_bop_EGY_palace.png"),
    "DHGE_bop_EGY_right": ("GFX_DHGE_bop_EGY_wafd", "gfx/interface/bop/DHGE_bop_EGY_wafd.png"),
    "DHGE_bop_MEX_left": ("GFX_DHGE_bop_MEX_cardenistas", "gfx/interface/bop/DHGE_bop_MEX_cardenistas.png"),
    "DHGE_bop_MEX_right": ("GFX_DHGE_bop_MEX_callistas", "gfx/interface/bop/DHGE_bop_MEX_callistas.png"),
}
# Report pictures, each looked at: a neutral cabinet table; British armoured cars in the Middle East; the Naguib
# portrait print; oil derricks; a ballot box. Rejected after looking: a treaty signing with Wehrmacht officers,
# the Bucharest royal palace, English "One Big Union" placards, the Iraqi Golden Square photograph.
EVENT_PICTURES = {
    "DHGE_v630_egy_mex.1": "GFX_report_GENERIC_Negotiations_2",
    "DHGE_v630_egy_mex.2": "GFX_report_event_ENG_middle_eastern_conflict",
    "DHGE_v630_egy_mex.3": "GFX_report_event_generic_riot",
    "DHGE_v630_egy_mex.4": "GFX_report_DHGE_v630_egy_naguib_1952",
    "DHGE_v630_egy_mex.5": "GFX_report_SOV_Major_New_Jobs_at_Oilfields",
    "DHGE_v630_egy_mex.6": "GFX_report_event_election_vote",
}
REJECTED_PICTURES = {"GFX_report_event_generic_sign_treaty1", "GFX_report_event_royal_palace",
                     "GFX_report_event_worker_protests", "GFX_report_IRQ_Golden_Square_Coup"}
NAGUIB_PICTURE = ("GFX_report_DHGE_v630_egy_naguib_1952", "gfx/event_pictures/DHGE_report_v630_egy_naguib_1952.png")
# Aftermath events -> the focus whose own event already narrates the act; the BoP event may only follow it.
FOCUS_GATES = {
    1: (EGY_TREE, "DHGE_EGY_1936_anglo_egyptian_treaty"),
    2: (EGY_TREE, "DHGE_EGY_1942_abdeen_palace_incident"),
    5: (MEX_TREE, "DHGE_MEX_march_18_oil_expropriation"),
}
FOCUS_SHIFTS = {
    EGY_TREE: ("DHGE_bop_EGY", {
        "DHGE_EGY_crossroads": -0.05,
        "DHGE_EGY_ec_misr_e": 0.04,
        "DHGE_EGY_restore_1923_constitution": 0.12,
        "DHGE_EGY_king_farouk_accession": -0.10,
        "DHGE_EGY_1936_anglo_egyptian_treaty": 0.06,
        "DHGE_EGY_1942_abdeen_palace_incident": 0.10,
        "DHGE_EGY_path_wafd": 0.12,
        "DHGE_EGY_black_book_parliament_crisis": -0.06,
        "DHGE_EGY_farouk_defies_lampson": -0.15,
        "DHGE_EGY_1936_military_academy_opening": 0.06,
    }),
    EGY_YALTA_TREE: ("DHGE_bop_EGY", {
        "DHGE_YF_EGY_suez_canal_authority": 0.05,
        "DHGE_YF_EGY_mahalla_cotton_textiles": 0.05,
    }),
    MEX_TREE: ("DHGE_bop_MEX", {
        "DHGE_MEX_six_year_plan_1934": -0.10,
        "DHGE_MEX_ctm_labor_mobilization": -0.08,
        "DHGE_MEX_exile_calles_1936": -0.20,
        "DHGE_MEX_cedillo_san_luis_crisis": 0.06,
        "DHGE_MEX_path_cardenas": -0.12,
        "DHGE_MEX_march_18_oil_expropriation": -0.10,
        "DHGE_MEX_1940_avila_camacho_pivot": 0.10,
        "DHGE_MEX_almazan_prun_victory": 0.18,
    }),
}
# Focuses that are themselves the Free Officers revolution: they end the Palace/Wafd balance.
REVOLUTION_FOCUSES = {EGY_TREE: "DHGE_EGY_free_officers_awakening", EGY_YALTA_TREE: "DHGE_YF_EGY_free_officers_1952"}
# Effects that would move Egypt toward the Axis or out of the British Middle East line.
ALIGNMENT_EFFECTS = {
    "add_to_faction", "join_faction", "create_faction", "leave_faction", "dismantle_faction", "declare_war_on",
    "create_wargoal", "give_military_access", "set_autonomy", "end_puppet", "puppet", "release", "release_puppet",
    "add_opinion_modifier", "add_relation_modifier", "diplomatic_relation", "give_guarantee",
}


def _nodes(rel: str):
    return parse_file(MOD / rel)


def _bop_block(bop: str):
    for n in _nodes(BOP_FILES[bop]):
        if n.key == bop:
            return n
    raise AssertionError(f"{bop} not defined in {BOP_FILES[bop]}")


def _ranges(bop_node):
    out = list(get_nodes(children_of(bop_node), "range"))
    for side in get_nodes(children_of(bop_node), "side"):
        out.extend(get_nodes(children_of(side), "range"))
    return out


def _loc_keys(rel: str) -> dict[str, str]:
    raw = (MOD / rel).read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf"), f"missing BOM: {rel}"
    keys: dict[str, str] = {}
    for line in raw[3:].decode("utf-8").splitlines()[1:]:
        m = re.match(r'^ ([A-Za-z0-9_.\-]+):0 "(.*)"\s*$', line)
        assert m, f"bad loc line in {rel}: {line!r}"
        keys[m.group(1)] = m.group(2)
    return keys


def _focus_rewards(rel: str) -> dict[str, list]:
    out: dict[str, list] = {}
    for tree in get_nodes(_nodes(rel), "focus_tree"):
        for f in get_nodes(children_of(tree), "focus"):
            fid = first_scalar(children_of(f), "id")
            out[fid] = [r for r in children_of(f) if r.key == "completion_reward"]
    return out


class TestBopDefinitions(unittest.TestCase):
    def test_both_bops_defined_once_and_bound_to_existing_categories(self) -> None:
        cats = set()
        for fp in (MOD / "common/decisions/categories").glob("*.txt"):
            cats.update(n.key for n in parse_file(fp) if isinstance(n.value, list))
        all_bops: dict[str, int] = {}
        for fp in (MOD / "common/bop").glob("*.txt"):
            for n in parse_file(fp):
                if isinstance(n.value, list):
                    all_bops[n.key] = all_bops.get(n.key, 0) + 1
        for bop, cat in BOP_CATEGORY.items():
            self.assertEqual(all_bops.get(bop), 1, bop)
            node = _bop_block(bop)
            self.assertEqual(first_scalar(children_of(node), "decision_category"), cat)
            self.assertIn(cat, cats)

    def test_sides_ranges_cover_minus_one_to_one_without_gaps(self) -> None:
        for bop in BOP_FILES:
            node = _bop_block(bop)
            kids = children_of(node)
            sides = [first_scalar(children_of(s), "id") for s in get_nodes(kids, "side")]
            self.assertEqual(sides, [f"{bop}_left", f"{bop}_right"])
            self.assertEqual(first_scalar(kids, "left_side"), f"{bop}_left")
            self.assertEqual(first_scalar(kids, "right_side"), f"{bop}_right")
            spans = sorted((float(first_scalar(children_of(r), "min")), float(first_scalar(children_of(r), "max")),
                            first_scalar(children_of(r), "id")) for r in _ranges(node))
            self.assertEqual(len(spans), 7)
            self.assertEqual(spans[0][0], -1.0)
            self.assertEqual(spans[-1][1], 1.0)
            for (_, hi, a), (lo, _, b) in zip(spans, spans[1:]):
                self.assertEqual(hi, lo, f"gap/overlap between {a} and {b}")
            expect = {f"{bop}_{s}" for s in ("mid", "left_low", "left_high", "left_extreme",
                                               "right_low", "right_high", "right_extreme")}
            self.assertEqual({s[2] for s in spans}, expect)
            init = float(first_scalar(kids, "initial_value"))
            self.assertTrue(-1.0 < init < 1.0)

    def test_range_modifiers_are_only_ones_existing_bops_already_use(self) -> None:
        known: set[str] = set()
        for fp in (MOD / "common/bop").glob("*.txt"):
            for top in parse_file(fp):
                if top.key in BOP_FILES or not isinstance(top.value, list):
                    continue
                for m in walk_nodes(children_of(top)):
                    if m.key == "modifier":
                        known.update(c.key for c in children_of(m))
        self.assertGreater(len(known), 20)
        for bop in BOP_FILES:
            for r in _ranges(_bop_block(bop)):
                for m in get_nodes(children_of(r), "modifier"):
                    for c in children_of(m):
                        self.assertIn(c.key, known, f"{bop} uses a modifier no existing BoP uses: {c.key}")

    def test_icons_are_own_medallions_not_foreign_symbols(self) -> None:
        from PIL import Image

        sprites: dict[str, list[str]] = {}
        for fp in (MOD / "interface").glob("*.gfx"):
            txt = fp.read_text(encoding="utf-8", errors="replace")
            for name, tex in re.findall(r'name\s*=\s*"(GFX_DHGE_bop_\w+)"\s*texture[Ff]ile\s*=\s*"([^"]+)"', txt):
                sprites.setdefault(name, []).append(tex)
        with Image.open(MOD / "gfx/interface/bop/DHGE_bop_USA_congress.png") as ref:
            ref_shape = (ref.size, ref.mode)
        seen = set()
        for bop in BOP_FILES:
            for side in get_nodes(children_of(_bop_block(bop)), "side"):
                sid = first_scalar(children_of(side), "id")
                icon = first_scalar(children_of(side), "icon")
                want_icon, want_tex = SIDE_ICONS[sid]
                self.assertEqual(icon, want_icon, sid)
                self.assertNotRegex(icon, r"_(ENG|FRA|SPA|ITA|GER|SOV|USA|JAP|CHI|PRC|MAN|POL)_", sid)
                self.assertEqual(sprites.get(icon), [want_tex], f"{icon} must be registered once, to its own file")
                with Image.open(MOD / want_tex) as im:
                    self.assertEqual((im.size, im.mode), ref_shape, want_tex)
                    self.assertEqual(im.size, (72, 88))
                seen.add(want_tex)
        self.assertEqual(len(seen), 4)
        gfx_txt = (MOD / ICON_GFX).read_text(encoding="utf-8")
        for _, tex in SIDE_ICONS.values():
            self.assertIn(f'"{tex}"', gfx_txt)

    def test_categories_show_the_bar_without_decisions(self) -> None:
        for bop, cat in BOP_CATEGORY.items():
            nodes = [n for fp in (MOD / "common/decisions/categories").glob("*.txt") for n in parse_file(fp) if n.key == cat]
            self.assertEqual(len(nodes), 1, cat)
            kids = children_of(nodes[0])
            self.assertEqual(first_scalar(kids, "visible_when_empty"), "yes", cat)
            vis = get_nodes(kids, "visible")
            self.assertEqual(len(vis), 1)
            hp = [n for n in walk_nodes(children_of(vis[0])) if n.key == "has_power_balance"]
            self.assertEqual([first_scalar(children_of(n), "id") for n in hp], [bop])
        # The Mexican balance is never removed by a revolution; its comment must not be the Egyptian one copied over.
        mex_comments = re.findall(r"#[^\n]*", (MOD / "common/decisions/categories/DHGE_mex_categories.txt").read_text(encoding="utf-8"))
        self.assertTrue(mex_comments)
        self.assertNotRegex(" ".join(mex_comments), r"1952|[Rr]evolution")

    def test_icons_keep_no_katana_pixels_inside_the_ring(self) -> None:
        # The ring was copied from DHGE_bop_JAP_army.png; its scabbard left dark-red pixels at x=60-62, y=53-57.
        from PIL import Image

        def lum(p):
            return 0.299 * p[0] + 0.587 * p[1] + 0.114 * p[2]

        for _, tex in SIDE_ICONS.values():
            with Image.open(MOD / tex) as im:
                self.assertEqual((im.format, im.mode, im.size), ("PNG", "RGBA", (72, 88)), tex)
                px = im.load()
                for y in range(51, 59):
                    for x in range(58, 63):  # disc side of the ring edge only
                        r, g, b, _ = px[x, y]
                        self.assertFalse(r > g * 1.45 and r > b + 4 and lum((r, g, b)) < 110,
                                         f"{tex}: dark-red pixel at ({x},{y}) = {(r, g, b)}")

    def test_no_range_fires_anything_on_activation(self) -> None:
        # The revolution is dispatched monthly with a date gate; an on_activate would fire before 1952.
        for bop in BOP_FILES:
            keys = {n.key for n in walk_nodes(children_of(_bop_block(bop)))}
            self.assertNotIn("on_activate", keys, bop)
            self.assertNotIn("on_deactivate", keys, bop)


class TestStartupAndDispatch(unittest.TestCase):
    def setUp(self) -> None:
        self.text = (MOD / ON_ACTIONS).read_text(encoding="utf-8")
        self.nc = re.sub(r"#[^\n]*", "", self.text)
        self.nodes = _nodes(ON_ACTIONS)

    def test_hooks_are_startup_and_tag_monthly_only(self) -> None:
        hooks = [h.key for oa in get_nodes(self.nodes, "on_actions") for h in children_of(oa)]
        self.assertEqual(hooks, ["on_startup", "on_monthly_EGY", "on_monthly_MEX"])
        self.assertNotIn("on_daily", self.nc)
        self.assertNotIn("mean_time_to_happen", self.nc)

    def test_startup_inits_1933_and_1946_but_not_1950(self) -> None:
        startup = get_nodes(children_of(get_nodes(self.nodes, "on_actions")[0]), "on_startup")[0]
        eff = get_nodes(children_of(startup), "effect")[0]
        top_if = children_of(eff)
        self.assertEqual([n.key for n in top_if], ["if"])
        limit = get_nodes(children_of(top_if[0]), "limit")[0]
        lim_txt = self.text[limit.value_start:limit.value_end]
        self.assertRegex(lim_txt, r"NOT = \{ has_start_date > 1949\.12\.31 \}")
        self.assertRegex(lim_txt, r"NOT = \{ has_global_flag = DHGE_v630_1950_bookmark_active \}")
        body = self.text[top_if[0].value_start:top_if[0].value_end]
        for tag, bop in (("EGY", "DHGE_bop_EGY"), ("MEX", "DHGE_bop_MEX")):
            self.assertIn(f"limit = {{ country_exists = {tag} }}", body)
            self.assertRegex(body, rf"set_power_balance = \{{\s*id = {bop}\s*left_side = {bop}_left\s*"
                                   rf"right_side = {bop}_right\s*set_default = yes\s*\}}")
            self.assertRegex(body, rf"limit = \{{ has_start_date > 1945\.12\.31 \}}\s*"
                                   rf"add_power_balance_value = \{{ id = {bop} value = -?0\.\d+ \}}")
        # 1950 flag really is the bookmark's global flag
        eff_txt = (MOD / "common/scripted_effects/DHGE_v630_1950_bookmark_effects.txt").read_text(encoding="utf-8")
        self.assertIn("set_global_flag = DHGE_v630_1950_bookmark_active", eff_txt)

    def test_startup_values_stay_inside_the_bar(self) -> None:
        for bop, shift in (("DHGE_bop_EGY", 0.55), ("DHGE_bop_MEX", -0.10)):
            self.assertIn(f"add_power_balance_value = {{ id = {bop} value = {shift:.2f} }}", self.text)
            init = float(first_scalar(children_of(_bop_block(bop)), "initial_value"))
            v1946 = round(init + shift, 2)
            self.assertTrue(-0.80 < v1946 < 0.80, f"{bop} 1946 start lands in an extreme range: {v1946}")
        # 1946 Egypt starts on the Wafd side but well short of the Free Officers range
        self.assertLess(round(-0.30 + 0.55, 2), 0.80)

    def test_every_dispatch_requires_the_bop_and_a_one_shot_flag(self) -> None:
        oa = get_nodes(self.nodes, "on_actions")[0]
        for hook, bop, ids in (("on_monthly_EGY", "DHGE_bop_EGY", (1, 2, 3, 4)), ("on_monthly_MEX", "DHGE_bop_MEX", (5, 6))):
            h = get_nodes(children_of(oa), hook)[0]
            outer = children_of(get_nodes(children_of(h), "effect")[0])
            self.assertEqual([n.key for n in outer], ["if"])
            lim_node = get_nodes(children_of(outer[0]), "limit")[0]
            lim = self.text[lim_node.value_start:lim_node.value_end]
            self.assertIn(f"has_power_balance = {{ id = {bop} }}", lim)
            self.assertIn("has_capitulated = no", lim)
            inner = [n for n in children_of(outer[0]) if n.key == "if"]
            self.assertEqual(len(inner), len(ids))
            for n, eid in zip(inner, ids):
                body = self.text[n.value_start:n.value_end]
                flags = re.findall(r"NOT = \{ has_country_flag = (DHGE_v630_\w+_sent) \}", body)
                self.assertEqual(len(flags), 1, body)
                self.assertIn(f"set_country_flag = {flags[0]}", body)
                self.assertIn(f"country_event = {{ id = DHGE_v630_egy_mex.{eid} ", body)
                if eid in (1, 2, 5, 6):
                    self.assertIn("DHGE_act1_live = yes", body, f"Act I event {eid} needs the 1946 guard")
                else:
                    self.assertNotIn("DHGE_act1_live", body, f"postwar event {eid} must also run from the 1946 start")
                if eid in FOCUS_GATES:
                    self.assertIn(f"has_completed_focus = {FOCUS_GATES[eid][1]}", body, eid)
                    self.assertNotRegex(body, r"\bdate [<>]", f"aftermath event {eid} follows its focus, not the calendar")

    def test_focus_gates_are_real_focuses_that_narrate_the_act_themselves(self) -> None:
        for eid, (tree, fid) in FOCUS_GATES.items():
            rw = _focus_rewards(tree).get(fid)
            self.assertIsNotNone(rw, fid)
            own = [first_scalar(children_of(n), "id") for r in rw for n in walk_nodes(children_of(r)) if n.key == "country_event"]
            self.assertTrue(own, f"{fid} fires no event of its own")
            self.assertNotIn(f"DHGE_v630_egy_mex.{eid}", own)

    def test_1940_election_needs_cardenas_in_office_and_no_avila_camacho_inauguration(self) -> None:
        m = re.search(r"if = \{\s*limit = \{((?:[^{}]|\{[^{}]*\})*)\}\s*set_country_flag = DHGE_v630_mex_ev6_sent", self.nc)
        self.assertIsNotNone(m)
        lim = m.group(1)
        self.assertIn("has_country_leader = { character = MEX_Lazaro_Cardenas ruling_only = yes }", lim)
        self.assertIn("NOT = { has_completed_focus = DHGE_MEX_1940_avila_camacho_pivot }", lim)
        # .6.d narrates the 7 July vote as past, so the window opens only after polling day
        self.assertIn("date > 1940.7.7", lim)
        self.assertNotRegex(lim, r"date > 1940\.[1-6]\.")
        self.assertIn("MEX_Lazaro_Cardenas = {", (MOD / "common/characters/MEX.txt").read_text(encoding="utf-8"))
        self.assertIn("DHGE_MEX_1940_avila_camacho_pivot", _focus_rewards(MEX_TREE))

    def test_revolution_needs_free_officers_range_and_1952(self) -> None:
        m = re.search(r"if = \{\s*limit = \{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}\s*set_country_flag = DHGE_v630_egy_ev4_sent", self.nc)
        self.assertIsNotNone(m)
        lim = m.group(1)
        # .4.d names Fuad II (born 16 January 1952) as king, and the republic was declared on 18 June 1953
        self.assertRegex(lim, r"date > 1952\.1\.16\s")
        self.assertRegex(lim, r"date < 1953\.6\.18\s")
        self.assertNotRegex(lim, r"date > 1952\.1\.(?!16\s)")
        self.assertIn("power_balance_value = { id = DHGE_bop_EGY value > 0.79 }", lim)
        self.assertIn("NOT = { has_country_flag = DHGE_v630_egy_revolution_done }", lim)
        self.assertIn("NOT = { has_government = socialist }", lim)
        # Free Officers range really starts at 0.80
        for r in _ranges(_bop_block("DHGE_bop_EGY")):
            if first_scalar(children_of(r), "id") == "DHGE_bop_EGY_right_extreme":
                self.assertEqual(float(first_scalar(children_of(r), "min")), 0.80)

    def test_tags_used_are_guarded(self) -> None:
        self.assertIn("country_exists = ENG", self.nc)
        self.assertIn("country_exists = ISR", self.nc)
        self.assertTrue((MOD / "history/countries/ISR - Israel.txt").is_file())
        self.assertNotRegex(self.nc, r"\b446 = \{", "the Abdeen aftermath no longer checks Cairo's controller")
        for tag in re.findall(r"\b([A-Z]{3}) = \{", self.nc):
            self.assertIn(tag, {"EGY", "MEX", "ENG", "NOT"}, f"unguarded scope {tag}")


class TestEvents(unittest.TestCase):
    def setUp(self) -> None:
        self.nodes = _nodes(EVENTS)
        self.events = {first_scalar(children_of(e), "id"): e for e in get_nodes(self.nodes, "country_event")}

    def test_six_events_with_trigger_and_loc_in_both_languages(self) -> None:
        self.assertEqual(sorted(self.events), [f"DHGE_v630_egy_mex.{i}" for i in range(1, 7)])
        en, cn = _loc_keys(LOC["english"]), _loc_keys(LOC["simp_chinese"])
        self.assertEqual(set(en), set(cn))
        for eid, ev in self.events.items():
            kids = children_of(ev)
            self.assertEqual(first_scalar(kids, "is_triggered_only"), "yes")
            bop = "DHGE_bop_EGY" if int(eid.rsplit(".", 1)[1]) <= 4 else "DHGE_bop_MEX"
            trig = get_nodes(kids, "trigger")
            self.assertTrue(trig and any(n.key == "has_power_balance" for n in walk_nodes(children_of(trig[0]))))
            for k in ("title", "desc"):
                self.assertIn(first_scalar(kids, k), en)
            opts = get_nodes(kids, "option")
            self.assertGreaterEqual(len(opts), 2)
            for o in opts:
                self.assertIn(first_scalar(children_of(o), "name"), en)
                used = {first_scalar(children_of(n), "id") for n in walk_nodes(children_of(o))
                        if n.key in ("add_power_balance_value", "remove_power_balance")}
                self.assertEqual(used, {bop}, f"{eid} option touches {used}")

    def test_no_egypt_option_changes_alignment(self) -> None:
        for i in range(1, 5):
            ev = self.events[f"DHGE_v630_egy_mex.{i}"]
            keys = {n.key for n in walk_nodes(children_of(ev))}
            self.assertFalse(keys & ALIGNMENT_EFFECTS, f"event {i}: {keys & ALIGNMENT_EFFECTS}")
            body = (MOD / EVENTS).read_text(encoding="utf-8")[ev.value_start:ev.value_end]
            self.assertNotRegex(body, r"\b(GER|ITA|JAP)\b")
            self.assertNotRegex(body, r"ruling_party = fascist")

    def test_revolution_ends_the_balance_and_sets_the_done_flag(self) -> None:
        ev = self.events["DHGE_v630_egy_mex.4"]
        for o in get_nodes(children_of(ev), "option"):
            keys = [n.key for n in children_of(o)]
            self.assertIn("remove_power_balance", keys)
            self.assertIn("set_country_flag", keys)
            self.assertEqual(first_scalar(children_of(o), "set_country_flag"), "DHGE_v630_egy_revolution_done")

    def test_naguib_takes_power_as_the_text_says(self) -> None:
        # The communique was read in Naguib's name and he led the government until 1954, so he - not Nasser - rules.
        en = _loc_keys(LOC["english"])
        desc = en["DHGE_v630_egy_mex.4.d"]
        self.assertIn("in the name of General Muhammad Naguib", desc)
        self.assertIn("General Naguib", desc.split("\\n\\n")[1])
        # Ali Maher was Prime Minister from 24 July to 7 September 1952, and Fuad II reigned until June 1953. Both
        # options make Naguib country leader at once, so the text says he leads in the officers' name - it does
        # not make him head of government yet, and the monarchy is not yet gone.
        cn = _loc_keys(LOC["simp_chinese"])["DHGE_v630_egy_mex.4.d"]
        self.assertIn("now leads the country in their name", desc)
        self.assertNotIn("will soon head the government", desc)
        self.assertIn("Fuad II", desc)
        self.assertNotRegex(desc, r"now heads|Palace is gone|monarchy is gone")
        self.assertIn("如今以他们的名义领导国家", cn)
        self.assertNotIn("不久将出掌政府", cn)
        self.assertIn("福阿德二世", cn)
        self.assertNotRegex(cn, r"如今主持政府|王宫已经倒下|君主制.*(结束|倒下)")
        ideologies = next(n for n in _nodes("common/ideologies/00_ideologies.txt") if n.key == "ideologies")
        auth = get_nodes(children_of(ideologies), "authoritarian")[0]
        auth_types = {t.key for t in children_of(get_nodes(children_of(auth), "types")[0])}
        traits = (MOD / "common/country_leader/00_traits.txt").read_text(encoding="utf-8")
        ev = self.events["DHGE_v630_egy_mex.4"]
        body = re.sub(r"#[^\n]*", "", (MOD / EVENTS).read_text(encoding="utf-8")[ev.value_start:ev.value_end])
        self.assertNotIn("Nasser", body)
        for o in get_nodes(children_of(ev), "option"):
            kids = children_of(o)
            keys = [n.key for n in kids]
            # the leader is created after the party is renamed and put in power, so he becomes its ruling leader
            self.assertLess(keys.index("set_party_name"), keys.index("create_country_leader"))
            self.assertLess(keys.index("set_politics"), keys.index("create_country_leader"))
            self.assertEqual(first_scalar(children_of(get_nodes(kids, "set_politics")[0]), "ruling_party"), "authoritarian")
            spn = children_of(get_nodes(kids, "set_party_name")[0])
            self.assertEqual(first_scalar(spn, "ideology"), "authoritarian")
            self.assertEqual(en[first_scalar(spn, "long_name")], "Revolutionary Command Council")
            self.assertIn(first_scalar(spn, "name"), en)
            ccl = children_of(get_nodes(kids, "create_country_leader")[0])
            self.assertEqual(en[first_scalar(ccl, "name")], "Muhammad Naguib")
            self.assertEqual(first_scalar(ccl, "picture"), "GFX_P_EGY_Mohamed_Naguib_0")
            self.assertEqual(first_scalar(ccl, "ideology"), "military_dictatorship")
            self.assertIn("military_dictatorship", auth_types)
            for tr in children_of(get_nodes(ccl, "traits")[0]):
                self.assertRegex(traits, rf"\n\t{tr.key} = \{{", tr.key)
            retired = [first_scalar(children_of(n), "retire_character") for n in get_nodes(kids, "if")]
            self.assertIn("EGY_Farouk_I", retired)
            self.assertNotIn("promote_character", {n.key for n in walk_nodes(kids)})
        leaders_gfx = (MOD / "interface/_Leaders.gfx").read_text(encoding="utf-8")
        self.assertRegex(leaders_gfx, r'name = "GFX_P_EGY_Mohamed_Naguib_0"\s*texturefile = "gfx/leaders/EGY/P_Mohamed_Naguib.png"')
        lock = (PROJECT_ROOT / "baseline/assets_base_lock.json").read_text(encoding="utf-8")
        self.assertIn('"gfx/leaders/EGY/P_Mohamed_Naguib.png"', lock)
        self.assertIn("EGY_Farouk_I = {", (MOD / "common/characters/EGY.txt").read_text(encoding="utf-8"))
        self.assertIn("DHGE_EGY_Muhammad_Naguib = {",
                      (MOD / "common/characters/DHGE_egy_v13_characters.txt").read_text(encoding="utf-8"))

    def test_aftermath_events_require_their_focus(self) -> None:
        for eid, (_, fid) in FOCUS_GATES.items():
            trig = get_nodes(children_of(self.events[f"DHGE_v630_egy_mex.{eid}"]), "trigger")[0]
            self.assertIn(fid, [first_scalar([n], "has_completed_focus") for n in children_of(trig)], eid)
        trig6 = get_nodes(children_of(self.events["DHGE_v630_egy_mex.6"]), "trigger")[0]
        hcl = [n for n in children_of(trig6) if n.key == "has_country_leader"]
        self.assertEqual(first_scalar(children_of(hcl[0]), "character"), "MEX_Lazaro_Cardenas")

    def test_pictures_exist(self) -> None:
        sprites = set()
        roots = [MOD / "interface"] + ([DEFAULT_GAME_DIR / "interface"] if HAS_GAME else [])
        for root in roots:
            for fp in root.glob("*.gfx"):
                sprites.update(re.findall(r'name\s*=\s*"(GFX_report_[A-Za-z0-9_]+)"', fp.read_text(encoding="utf-8", errors="replace")))
        for eid, ev in self.events.items():
            pic = first_scalar(children_of(ev), "picture")
            if pic in sprites or HAS_GAME:
                self.assertIn(pic, sprites, eid)

    def test_pictures_are_the_checked_ones(self) -> None:
        from PIL import Image

        for eid, ev in self.events.items():
            pic = first_scalar(children_of(ev), "picture")
            self.assertEqual(pic, EVENT_PICTURES[eid], eid)
            self.assertNotIn(pic, REJECTED_PICTURES, eid)
        name, tex = NAGUIB_PICTURE
        self.assertRegex((MOD / ICON_GFX).read_text(encoding="utf-8"), rf'name = "{name}"\s*textureFile = "{tex}"')
        with Image.open(MOD / tex) as im:
            self.assertEqual(im.size, (210, 176))


class TestLocalisation(unittest.TestCase):
    def test_bop_keys_and_parity(self) -> None:
        en, cn = _loc_keys(LOC["english"]), _loc_keys(LOC["simp_chinese"])
        self.assertEqual(list(en), list(cn))
        for bop in BOP_FILES:
            ids = {bop, f"{bop}_left", f"{bop}_right"} | {first_scalar(children_of(r), "id") for r in _ranges(_bop_block(bop))}
            for k in ids:
                self.assertIn(k, en)
                self.assertTrue(en[k] and cn[k], k)
        for k, v in cn.items():
            self.assertRegex(v, r"[一-鿿]", f"CN text not translated: {k}")

    def test_no_forbidden_words(self) -> None:
        for rel in LOC.values():
            for k, v in _loc_keys(rel).items():
                self.assertNotRegex(v, r"\b(TNO|KR|KX|AI|ChatGPT|Claude|Gemini)\b", k)
                self.assertNotRegex(v, r"人工智能")
                self.assertEqual(v.count("["), v.count("]"), k)

    def test_no_key_defined_elsewhere(self) -> None:
        mine = set(_loc_keys(LOC["english"]))
        for fp in (MOD / "localisation/english").rglob("*.yml"):
            if fp.name == Path(LOC["english"]).name:
                continue
            txt = fp.read_text(encoding="utf-8-sig", errors="replace")
            for k in re.findall(r"^ ([A-Za-z0-9_.\-]+):", txt, re.M):
                self.assertNotIn(k, mine, f"{k} duplicated in {fp.name}")


class TestFocusRewards(unittest.TestCase):
    def test_shifts_present_guarded_and_single(self) -> None:
        total = 0
        for rel, (bop, shifts) in FOCUS_SHIFTS.items():
            rewards = _focus_rewards(rel)
            text = (MOD / rel).read_text(encoding="utf-8")
            for fid, val in shifts.items():
                self.assertIn(fid, rewards, fid)
                adds = [n for r in rewards[fid] for n in walk_nodes(children_of(r)) if n.key == "add_power_balance_value"]
                self.assertEqual(len(adds), 1, fid)
                self.assertEqual(first_scalar(children_of(adds[0]), "id"), bop)
                self.assertAlmostEqual(float(first_scalar(children_of(adds[0]), "value")), val)
                total += 1
            guarded = re.findall(r"if = \{ limit = \{ has_power_balance = \{ id = (\w+) \} \} add_power_balance_value = \{ id = (\w+) ", text)
            unguarded = len(re.findall(r"add_power_balance_value = \{ id = " + bop, text)) - len(guarded)
            self.assertEqual(unguarded, 0, f"unguarded BoP write in {rel}")
            self.assertTrue(all(a == b == bop for a, b in guarded))
            self.assertEqual(len(guarded), len(shifts))
        self.assertEqual(total, 20)

    def test_revolution_focuses_end_the_balance(self) -> None:
        for rel, fid in REVOLUTION_FOCUSES.items():
            rw = _focus_rewards(rel)[fid]
            keys = [n.key for r in rw for n in walk_nodes(children_of(r))]
            self.assertIn("remove_power_balance", keys)
            flags = [first_scalar(children_of(r), "set_country_flag") for r in rw]
            self.assertIn("DHGE_v630_egy_revolution_done", flags)

    def test_yalta_revolution_focus_is_bypassed_once_the_revolution_happened(self) -> None:
        # The BoP event .4 (or the main tree's Free Officers focus) already narrated 1952; the Yalta focus would
        # replay the coup and Farouk's exile through its own event, so it is bypassed on the same country flag.
        fid = REVOLUTION_FOCUSES[EGY_YALTA_TREE]
        focus = next(f for t in get_nodes(_nodes(EGY_YALTA_TREE), "focus_tree") for f in get_nodes(children_of(t), "focus")
                     if first_scalar(children_of(f), "id") == fid)
        bypass = get_nodes(children_of(focus), "bypass")
        self.assertEqual(len(bypass), 1, fid)
        self.assertEqual([(n.key, n.value) for n in children_of(bypass[0])],
                         [("has_country_flag", "DHGE_v630_egy_revolution_done")])
        own = [first_scalar(children_of(n), "id") for r in _focus_rewards(EGY_YALTA_TREE)[fid]
               for n in walk_nodes(children_of(r)) if n.key == "country_event"]
        self.assertIn("DHGE_v300_yalta_f.41", own)
        # every other setter of the flag is a country-scope revolution: the .4 country_event and the main tree's focus
        events = {first_scalar(children_of(e), "id"): e for e in get_nodes(_nodes(EVENTS), "country_event")}
        self.assertIn("DHGE_v630_egy_mex.4", events)
        main = [first_scalar(children_of(r), "set_country_flag") for r in _focus_rewards(EGY_TREE)[REVOLUTION_FOCUSES[EGY_TREE]]]
        self.assertIn("DHGE_v630_egy_revolution_done", main)


class TestFileFormat(unittest.TestCase):
    @skip_unless_worktree_eol()
    def test_line_endings_match_neighbours(self) -> None:
        for rel in (EGY_TREE, EGY_YALTA_TREE, MEX_TREE, *BOP_FILES.values(), ON_ACTIONS, EVENTS, *LOC.values()):
            raw = (MOD / rel).read_bytes()
            crlf, lf = raw.count(b"\r\n"), raw.count(b"\n")
            self.assertTrue(crlf == 0 or crlf == lf, f"mixed line endings in {rel}")
        for rel in (ON_ACTIONS, EVENTS, *LOC.values()):
            self.assertNotIn(b"\r", (MOD / rel).read_bytes(), rel)

    def test_new_script_files_have_balanced_braces_and_tabs(self) -> None:
        for rel in (ON_ACTIONS, EVENTS):
            txt = re.sub(r"#[^\n]*", "", (MOD / rel).read_text(encoding="utf-8"))
            self.assertEqual(txt.count("{"), txt.count("}"), rel)
            self.assertNotRegex(txt, r"\n {2,}\S", f"space indentation in {rel}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
