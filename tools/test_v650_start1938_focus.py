"""The focus tree DHGE_GER_sep38 from day 9 on: layout, conditions, hiding, rewards by number, spirits, pictures, texts."""

from __future__ import annotations

import re
import struct
import tempfile
import unittest
from functools import lru_cache
from pathlib import Path

from tools import check_mod
from tools._paths import DEFAULT_DH_DIR, DEFAULT_GAME_DIR, skip_unless_assets
from tools.pdx_parser import Node, parse_file, strip_quotes

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / "mod"
GAME = DEFAULT_GAME_DIR
DH = DEFAULT_DH_DIR if DEFAULT_DH_DIR.is_dir() else check_mod.DEFAULT_STANDALONE_BASE_DIR
TREE = "common/national_focus/DHGE_GER_sep38_focus.txt"
EFFECTS = "common/scripted_effects/DHGE_s38_focus_effects.txt"
IDEAS = "common/ideas/DHGE_s38_table_ideas.txt"
EVENTS = "events/DHGE_s38_ger_focus.txt"
NAMES = "common/scripted_localisation/DHGE_s38_focus.txt"
PICTURES = "interface/DHGE_s38_pictures.gfx"
LANGS = ("simp_chinese", "english")
P = "DHGE_GER_s38_"
S = "DHGE_s38_"

# days, place, parent, the other side
FOCUSES = {
    "root": (1, (12, 0), None, ()), "one_order": (3, (12, 1), "root", ()),
    "stay_put": (3, (0, 2), "one_order", ("twenty_km",)), "twenty_km": (5, (2, 2), "one_order", ("stay_put",)),
    "september_paper": (3, (4, 2), "one_order", ()), "commission": (5, (4, 3), "september_paper", ()),
    "to_london": (7, (4, 4), "commission", ()),
    "skulls_off": (5, (6, 2), "one_order", ("new_tunic",)), "new_tunic": (4, (8, 2), "one_order", ("skulls_off",)),
    "drawer": (4, (10, 2), "one_order", ()), "cabinet": (2, (12, 2), "one_order", ()),
    "halder_list": (3, (10, 3), "cabinet", ("schacht_desk", "twenty_pages")),
    "schacht_desk": (3, (12, 3), "cabinet", ("halder_list", "twenty_pages")),
    "twenty_pages": (3, (14, 3), "cabinet", ("halder_list", "schacht_desk")),
    "third_line": (7, (9, 4), "cabinet", ()), "suspend": (5, (11, 4), "cabinet", ()),
    "workers_in": (7, (13, 4), "cabinet", ()), "vienna": (5, (15, 4), "cabinet", ()),
    "repeal": (10, (11, 5), "suspend", ()), "four_year_plan": (7, (15, 2), "one_order", ()),
    "open_gate": (4, (17, 2), "one_order", ()), "every_name": (7, (16, 3), "open_gate", ()),
    "election_law": (10, (18, 3), "open_gate", ("martial_again",)), "martial_again": (3, (20, 3), None, ("election_law",)),
    "state_name": (1, (19, 4), None, ()), "open_trial": (10, (19, 2), "one_order", ("certificate",)),
    "certificate": (5, (21, 2), "one_order", ("open_trial",)), "who_fired": (5, (23, 2), "one_order", ()),
    "officers_testify": (7, (22, 3), None, ()), "fritsch_file": (5, (25, 2), "one_order", ()),
    "say_it": (3, (27, 2), "one_order", ()),
}


def child(node: Node | list, key: str):
    items = node if isinstance(node, list) else node.value
    found = [n.value for n in items if n.key == key]
    return strip_quotes(found[0]) if found and isinstance(found[0], str) else found[0] if found else None


@lru_cache(maxsize=None)
def nodes(rel: str) -> tuple[Node, ...]:
    return tuple(parse_file(MOD / rel))


@lru_cache(maxsize=None)
def named(folder: str) -> dict[str, list]:
    return {n.key: n.value for p in sorted((MOD / folder).glob("DHGE_s*.txt")) for n in parse_file(p) if isinstance(n.value, list)}


@lru_cache(maxsize=None)
def loc(lang: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for path in (MOD / "localisation" / lang).glob("DHGE_s38_*.yml"):
        out |= dict(re.findall(r'^ (\S+?):\d* "(.*)"\s*$', path.read_text(encoding="utf-8-sig"), re.M))
    return out


def own_loc(lang: str) -> dict[str, str]:
    text = (MOD / f"localisation/{lang}/DHGE_s38_focus_l_{lang}.yml").read_text(encoding="utf-8-sig")
    return dict(re.findall(r'^ (\S+?):\d* "(.*)"\s*$', text, re.M))


FOCUS = {child(n, "id").removeprefix(P): n.value for n in child(list(nodes(TREE)), "focus_tree") if n.key == "focus"}
IDEA = {n.key: n.value for n in child(child(list(nodes(IDEAS)), "ideas"), "country")}
# Other parts of the plot answer these; here only the call counts.
FOREIGN = {"start_partition_effect", "needs_effect", "table_advance_effect", "neurath_minister_effect"}


class Germany:
    """Runs the effects of this part. Names carry no DHGE_s38_ prefix; an unknown effect or trigger is an error."""

    def __init__(self, *flags: str, done=(), ideas=(), war=False, **values: float):
        self.flags, self.globals, self.done, self.ideas, self.war = set(flags), {"coup_succeeded"}, set(done), dict.fromkeys(ideas, 0), war
        self.v = {"obey": 50, "credit": 40, "border": 60, "seat_gs": 50, "seat_wk3": 50, "seat_ost": 50, "seat_civ": 50,
                  "credit_gain": 0, "ss_stage": 2, "gor_stage": 0, **values}
        self.debt, self.temp, self.calls, self.booked = 70, {}, [], []
        self.pp = self.stability = self.manpower = 0.0
        self.templates = {"SS-Infanterie-Regiment (mot.)": 1, "SS-Verfügungstruppe": 3, "SS-Totenkopfstandarte": 2}
        self.advisors = {"GER_Walther_Funk_AM"}

    def __getitem__(self, name: str) -> float:
        return self.v.get(name, 0)

    # ---- triggers
    def true(self, block: list) -> bool:
        return all(self.one(n) for n in block)

    def one(self, n: Node) -> bool:
        k, v = n.key, n.value
        text = strip_quotes(v).removeprefix(S) if isinstance(v, str) else ""
        if k == "NOT":
            return not any(self.one(x) for x in v)
        if k == "OR":
            return any(self.one(x) for x in v)
        if k in ("AND", "custom_trigger_tooltip"):
            return self.true([x for x in v if x.key != "tooltip"])
        if k == "check_variable":
            (c,) = v
            left, right = self[c.key.removeprefix(S)], float(c.value)
            return {">": left > right, "<": left < right, "=": left == right}[c.op]
        if k == "has_country_flag":
            return text in self.flags
        if k == "has_global_flag":
            return text in self.globals
        if k == "has_completed_focus":
            return text.removeprefix(P) in self.done
        if k == "has_war_with":
            return self.war
        if k == "has_idea":
            return text in self.ideas or text in self.advisors
        if k == "has_template":
            return text in self.templates
        if k.startswith(S) and v == "yes":
            name = k.removeprefix(S)
            return {"lied": lambda: "lie" in self.flags and "confessed" not in self.flags, "godesberg": lambda: self["offer"] == 3,
                    "republic_barred": lambda: "godesberg_once" in self.flags,
                    "cabinet": lambda: "cabinet_formed" in self.flags, "coup_done": lambda: "coup_succeeded" in self.globals}[name]()
        raise AssertionError(f"trigger {k}")

    # ---- effects
    def run(self, block: list) -> "Germany":
        taken = False
        for n in block:
            k, v = n.key, n.value
            if k in ("if", "else_if", "else"):
                if k == "if":
                    taken = False
                if not taken and (k == "else" or self.true(child(v, "limit"))):
                    taken = True
                    self.run([x for x in v if x.key != "limit"])
            else:
                self.effect(k, v)
        return self

    def effect(self, k: str, v) -> None:
        text = strip_quotes(v).removeprefix(S) if isinstance(v, str) else ""
        if k == "hidden_effect":
            self.run(v)
        elif k in ("custom_effect_tooltip", "show_ideas_tooltip", "log"):
            pass
        elif k in ("set_country_flag", "clr_country_flag"):
            (self.flags.add if k[0] == "s" else self.flags.discard)(text)
        elif k == "add_to_variable":
            self.v[v[0].key.removeprefix(S)] = self[v[0].key.removeprefix(S)] + float(v[0].value)
        elif k == "set_variable":
            self.v[v[0].key.removeprefix(S)] = float(v[0].value)
        elif k == "set_temp_variable":
            self.temp[v[0].key.removeprefix(S)] = float(v[0].value)
        elif k == S + "credit_up_effect":
            gain = min(self.temp.pop("credit_change"), 40 - self["credit_gain"])
            self.v["credit"] += gain
            self.v["credit_gain"] += gain
        elif k == S + "debt_effect":
            self.debt += self.temp.pop("debt_change")
            self.calls.append(("debt", int(self.temp.pop("debt_reason"))))
        elif k == S + "refresh_effect":
            self.calls.append("refresh")
        elif k == "mark_focus_tree_layout_dirty":
            self.calls.append("layout")
        elif k == "add_political_power":
            self.pp += float(v)
        elif k == "add_stability":
            self.stability += float(v)
        elif k == "add_manpower":
            self.manpower += float(v)
        elif k == "add_ideas":
            self.ideas[text] = 0
        elif k == "add_timed_idea":
            self.ideas[child(v, "idea").removeprefix(S)] = int(child(v, "days"))
        elif k == "remove_ideas":
            del self.ideas[text]
        elif k == "country_event":
            self.booked.append((child(v, "id").rpartition(".")[2], int(child(v, "days"))))
        elif k == "reduce_focus_completion_cost":
            self.calls.append((child(v, "focus").removeprefix(P), int(child(v, "cost"))))
        elif k == "division_template":
            self.templates[child(v, "name")] = 0
        elif k == "every_country_division":
            new = child(child(v, "change_division_template"), "division_template")
            assert child(child(v, "limit"), "division_has_majority_template") == "SS_motorized"
            for old in ("SS-Infanterie-Regiment (mot.)", "SS-Verfügungstruppe"):
                self.templates[new] += self.templates[old]
                self.templates[old] = 0
        elif k == "delete_unit_template_and_units":
            assert child(v, "disband") == "yes"
            del self.templates[child(v, "division_template")]
        elif k == "deactivate_advisor":
            self.advisors.remove(text)
        elif k == "activate_advisor":
            self.advisors.add(text)
        elif k.startswith(S) and v == "yes":
            name = k.removeprefix(S)
            if name in FOREIGN:
                self.calls.append(name)
            else:
                self.run(named("common/scripted_effects")[k])
        else:
            raise AssertionError(f"effect {k}")

    def finish(self, name: str) -> "Germany":
        self.run(child(FOCUS[name], "completion_reward"))
        self.done.add(name)
        return self

    def shown(self) -> set[str]:
        hidden = {n for n, f in FOCUS.items() if child(f, "allow_branch") is not None and not self.true(child(f, "allow_branch"))}
        for name in FOCUSES:  # parents come first
            if FOCUSES[name][2] in hidden:
                hidden.add(name)
        return set(FOCUS) - hidden

    def open(self, name: str) -> bool:
        return self.true(child(FOCUS[name], "available") or [])


def change(ger: Germany, *names: str) -> tuple:
    start = Germany()
    return tuple(ger[n] - start[n] for n in names)


class TestTree(unittest.TestCase):
    def test_every_focus_of_the_design_book(self):
        self.assertEqual(set(FOCUS), set(FOCUSES))
        self.assertEqual(len(FOCUS), 31)
        for name, (days, place, parent, others) in FOCUSES.items():
            f = FOCUS[name]
            self.assertEqual((int(child(f, "cost")), (int(child(f, "x")), int(child(f, "y")))), (days, place), name)
            self.assertEqual([[strip_quotes(x.value).removeprefix(P) for x in n.value] for n in f if n.key == "prerequisite"], [[parent]] if parent else [], name)
            me = child(f, "mutually_exclusive")
            self.assertEqual(tuple(strip_quotes(x.value).removeprefix(P) for x in me or ()), others, name)
        self.assertEqual(len({place for _d, place, _p, _o in FOCUSES.values()}), 31)

    def test_layout_guards(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "mod" / TREE
            target.parent.mkdir(parents=True)
            target.write_bytes((MOD / TREE).read_bytes())
            for check in (check_mod.check_focus_layout_guard, check_mod.check_continuous_focus_box, check_mod.check_focus_density_budget_guard):
                self.assertEqual(check(Path(tmp) / "mod"), [], check.__name__)

    def test_the_cabinet_window_covers_no_focus(self):
        inlay = child(child(child(list(nodes(TREE)), "focus_tree"), "inlay_window"), "position")
        x, y = int(child(inlay, "x")), int(child(inlay, "y"))
        for name, (_d, (fx, fy), _p, _o) in FOCUSES.items():
            clear = fx * 96 + 213 <= x or fx * 96 + 47 >= x + 460 or fy * 130 + 141 <= y or fy * 130 + 16 >= y + 210
            self.assertTrue(clear, name)

    def test_what_is_shown(self):
        always = {"root", "one_order", "stay_put", "twenty_km", "september_paper", "commission", "to_london", "skulls_off", "new_tunic", "drawer",
                  "cabinet", "halder_list", "schacht_desk", "twenty_pages", "third_line", "suspend", "workers_in", "vienna", "repeal",
                  "open_gate", "every_name", "election_law", "martial_again", "state_name"}
        self.assertEqual(Germany("outcome_escaped").shown(), always)
        self.assertEqual(Germany("outcome_alive").shown(), always | {"open_trial", "certificate", "officers_testify"})
        self.assertEqual(Germany("outcome_alive", "word_ill", "lie").shown(), always | {"certificate", "say_it"})
        self.assertEqual(Germany("outcome_killed", "gestapo_yes", "goring_yes").shown(),
                         always | {"who_fired", "officers_testify", "fritsch_file", "four_year_plan"})
        self.assertEqual(Germany("outcome_escaped", "godesberg_once", offer=3).shown(), always - {"commission", "to_london", "election_law"})
        # Taking the terms back reopens the talks and London, never the republic.
        self.assertEqual(Germany("outcome_escaped", "godesberg_once", offer=1).shown(), always - {"election_law"})

    def test_a_choice_hides_the_other_side(self):
        for name, (_d, _pl, _pa, others) in FOCUSES.items():
            ger = Germany("outcome_alive").finish(name)
            if others:
                self.assertEqual(ger.shown() & set(others), set(), name)
                self.assertIn(name, ger.shown())
                self.assertIn("layout", ger.calls, name)
        ger = Germany("outcome_escaped", "lie").finish("say_it")
        self.assertIn("say_it", ger.shown())
        self.assertFalse(ger.open("say_it"))

    def test_conditions(self):
        peace, war = Germany(offer=1, day=20), Germany(offer=1, day=20, war=True)
        for name in ("stay_put", "twenty_km", "to_london"):
            self.assertEqual((peace.open(name), war.open(name)), (True, False), name)
        signed = Germany()
        signed.globals.add("cze_signed")
        self.assertFalse(signed.open("stay_put") or signed.open("twenty_km"))
        self.assertEqual([Germany(offer=n).open("september_paper") for n in (0, 1, 3)], [True, False, False])
        self.assertEqual([Germany(offer=n, border=b).open("commission") for n, b in ((0, 60), (1, 70), (1, 69), (2, 69))], [False, False, True, True])
        self.assertTrue(Germany("commission_started", offer=1, border=90).open("commission"))
        self.assertEqual([Germany(day=d).open("to_london") for d in (77, 78)], [True, False])
        self.assertEqual([Germany(day=d).open("martial_again") for d in (27, 28)], [False, True])
        self.assertEqual([Germany("outcome_alive", day=d).open("open_trial") for d in (66, 67)], [True, False])
        self.assertTrue(Germany("outcome_alive", "trial_started", day=70).open("open_trial"))
        self.assertFalse(Germany("outcome_escaped", day=20).open("open_trial"))
        self.assertFalse(Germany("outcome_alive", day=50, a_44=3).open("open_trial"))
        for name in ("third_line", "suspend", "workers_in", "vienna"):
            self.assertEqual((Germany().open(name), Germany("cabinet_formed").open(name)), (False, True), name)
        self.assertEqual([Germany(gor_stage=n).open("four_year_plan") for n in (0, 1)], [True, False])
        self.assertEqual([Germany("shots_examined", credit=c).open("officers_testify") for c in (54, 55)], [False, True])
        for flag in ("promise_immunity", "had_51", "had_92"):
            self.assertFalse(Germany("shots_examined", flag, credit=60).open("officers_testify"), flag)
        self.assertFalse(Germany(credit=60).open("officers_testify"))
        self.assertEqual([Germany(*f, day=d).open("state_name") for f, d in ((("route_republic",), 59), (("route_republic",), 60), (("route_military",), 60),
                                                                            ((), 60), (("route_republic", "caretaker"), 95))], [False, True, True, False, False])

    def test_a_started_focus_is_not_cancelled_by_the_calendar(self):
        for name in ("commission", "to_london", "open_trial", "officers_testify"):
            (flag,) = re.findall(r"has_country_flag = DHGE_s38_(\w+_started)", dump(child(FOCUS[name], "available")))
            self.assertIn(f"set_country_flag = DHGE_s38_{flag}", dump(child(FOCUS[name], "select_effect")))

    def test_every_condition_and_reward_is_explained(self):
        for name, f in FOCUS.items():
            for n in child(f, "available") or []:
                self.assertEqual(n.key, "custom_trigger_tooltip", name)
                self.assertIn(child(n, "tooltip"), own_loc("english"), name)
            self.assertNotEqual(re.findall(r"custom_effect_tooltip = \w+", dump(child(f, "completion_reward"))), [], name)


def dump(items) -> str:
    return " ".join(f"{n.key} {n.op or ''} {'{ ' + dump(n.value) + ' }' if isinstance(n.value, list) else n.value}" for n in items or [])


class TestRewards(unittest.TestCase):
    SEATS = ("obey", "credit", "border", "seat_gs", "seat_wk3", "seat_ost", "seat_civ")

    def test_numbers(self):
        want = {  # obey credit border gs wk3 ost civ, debt, political power, stability
            "stay_put": ((0, 0, 0, 0, 0, 0, 0), 0, 0, 0), "twenty_km": ((0, 0, -20, -5, 0, 0, 0), 0, 0, 0),
            "september_paper": ((0,) * 7, 0, 0, 0), "commission": ((0,) * 7, 0, -10, 0), "to_london": ((0,) * 7, 0, 0, 0),
            "skulls_off": ((0, 0, 0, 0, 10, 0, 0), 0, 0, 0), "new_tunic": ((0, -10, 0, 0, 0, -10, 0), 0, 0, 0),
            "drawer": ((0,) * 7, 0, 0, 0), "cabinet": ((0,) * 7, 0, 0, 0),
            "halder_list": ((3, 0, 0, 5, 0, 0, -5), 0, 0, 0), "schacht_desk": ((0, 0, 0, -5, 0, 0, 10), -4, 0, 0),
            "twenty_pages": ((0, 0, 0, -8, 0, 0, 12), 0, 15, 0), "third_line": ((0, 0, 0, -5, 0, 0, 0), -6, 0, 0),
            "suspend": ((-3, 3, 0, 0, 0, 0, 0), 0, -15, 0), "repeal": ((-10, 6, 0, -8, -8, 0, 0), 2, 0, 0),
            "workers_in": ((0, 0, 0, -3, 0, 0, 5), 0, 0, 0), "vienna": ((0,) * 7, 0, 0, 0),
            "four_year_plan": ((0,) * 7, -4, 0, 0), "open_gate": ((0, 0, 0, 0, 0, 0, 5), 0, 0, 0),
            "every_name": ((0, 3, 0, 0, 0, 0, 0), 0, 0, -0.03), "election_law": ((-5, 0, 0, 0, 0, 0, 10), 0, 0, 0),
            "martial_again": ((6, -6, 0, 0, 0, 0, -15), 0, 0, 0), "state_name": ((0,) * 7, 0, 0, 0),
            "open_trial": ((0, 6, 0, 0, 0, 0, 0), 0, 0, 0), "certificate": ((5, -5, 0, 0, 0, 0, 0), 0, 0, 0),
            "who_fired": ((0, 0, 0, 0, 10, -20, 0), 0, 0, 0), "officers_testify": ((0, 8, 0, -20, 0, 0, 0), 0, 0, 0),
            "fritsch_file": ((10, 0, 0, 0, 0, 0, 0), 0, 0, 0), "say_it": ((-5, -5, 0, 0, 0, 0, 0), 0, 0, 0),
        }
        self.assertEqual(want.keys() | {"root", "one_order"}, set(FOCUSES))
        for name, (seats, debt, pp, stability) in want.items():
            ger = Germany().finish(name)
            self.assertEqual((change(ger, *self.SEATS), ger.debt - 70, ger.pp, ger.stability), (seats, debt, pp, stability), name)
            text = loc("simp_chinese")[f"{P}{name}_fx_tt"]
            text = loc("simp_chinese").get(f"{S}commission_gain_line", "") if name == "commission" else text
            shown = sorted(int(n) for n in re.findall(r" ([+-]\d+)", text))
            real = [n for n in (*seats, debt, pp, round(stability * 100)) if n]
            real += {"stay_put": [1, 1], "state_name": [-15, -10], "repeal": []}.get(name, [])
            if name == "repeal":
                real.remove(-8)  # one number for two seats
            self.assertEqual(shown, sorted(real), name)

    def test_flags(self):
        want = {"stay_put": {"stay_put"}, "twenty_km": {"twenty_km"}, "september_paper": {"want_122"}, "skulls_off": {"ss_dissolved"},
                "new_tunic": {"ss_in_army"}, "drawer": {"drawer_done"}, "halder_list": {"cabinet_formed", "cabinet_halder"},
                "schacht_desk": {"cabinet_formed", "cabinet_schacht"}, "twenty_pages": {"cabinet_formed", "cabinet_goerdeler"},
                "suspend": {"law_suspended"}, "repeal": {"law_repealed"}, "workers_in": {"no_strikes"}, "vienna": {"want_121"},
                "election_law": {"route_republic"}, "martial_again": {"route_military"}, "state_name": {"name_pledged"},
                "open_trial": {"trial_open"}, "certificate": {"certified"}, "who_fired": {"shots_examined"},
                "fritsch_file": {"fritsch_done"}, "say_it": {"confessed", "m8_won"}}
        for name in set(FOCUSES) - {"root", "one_order"}:
            self.assertEqual(Germany().finish(name).flags, want.get(name, set()), name)

    def test_a_cabinet_after_halder_gives_no_civilian_bonus(self):
        self.assertEqual([Germany("halder_acting").finish(n)["seat_civ"] for n in ("halder_list", "schacht_desk", "twenty_pages")], [45, 50, 50])
        for lang in LANGS:
            for name in ("schacht_desk", "twenty_pages"):
                self.assertNotRegex(loc(lang)[f"{P}{name}_late_fx_tt"], r"文官信任 \+|ivilian trust \+")

    def test_the_other_variants(self):
        self.assertEqual(Germany(a_25=2).finish("open_trial")["credit"], 43)
        self.assertEqual(Germany("trial_open", a_25=2).finish("officers_testify")["credit"], 44)
        self.assertEqual(Germany(a_25=2).finish("officers_testify")["credit"], 48)
        self.assertEqual(Germany("cabinet_schacht").finish("workers_in")["seat_civ"], 52)
        for a_32, civ in ((0, 55), (1, 50), (2, 55), (3, 55)):  # .32a has released the politicals already
            self.assertEqual(Germany(a_32=a_32).finish("open_gate")["seat_civ"], civ, a_32)
        self.assertEqual(Germany(credit_gain=38).finish("repeal")["credit"], 42)
        for name, suffix, number in (("open_trial", "no_lawyer", "+3"), ("officers_testify", "no_lawyer", "+4"), ("workers_in", "schacht", "+2")):
            for lang in LANGS:
                self.assertIn(number, loc(lang)[f"{P}{name}_{suffix}_fx_tt"])

    def test_calls_to_the_other_parts(self):
        self.assertIn("start_partition_effect", Germany().finish("commission").calls)
        self.assertIn("needs_effect", Germany().finish("state_name").calls)
        self.assertIn("neurath_minister_effect", Germany().finish("halder_list").calls)
        self.assertEqual([("want_54" in Germany(day=d).finish("to_london").flags) for d in (40, 83, 84)], [False, False, True])
        self.assertEqual(Germany().finish("suspend").booked, [("970", 7)])
        event = {child(n, "id").rpartition(".")[2]: n.value for n in nodes(EVENTS) if n.key == "country_event"}
        self.assertEqual(set(event), {"970", "971", "972"})
        self.assertEqual({child(e, "hidden") for e in event.values()} | {child(e, "is_triggered_only") for e in event.values()}, {"yes"})
        asked = Germany().run(child(event["970"], "immediate"))
        self.assertEqual((asked.flags, asked.calls), ({"want_82"}, ["table_advance_effect"]))
        self.assertEqual(Germany("table_closed").run(child(event["970"], "immediate")).calls, [])

    def test_staying_at_the_border_costs_a_point_a_month(self):
        ger = Germany().finish("stay_put")
        self.assertEqual((ger["chips"], ger.booked), (1, [("971", d) for d in (30, 60, 90, 120)]))
        (month,) = (n for n in nodes(EVENTS) if n.key == "country_event" and child(n, "id").endswith(".971"))
        self.assertEqual(ger.run(child(month, "immediate")).debt, 71)
        self.assertIn(("debt", 10), ger.calls)
        for flags, war in ((("stay_put", "sudeten_transferred"), False), (("stay_put", "table_closed"), False), (("stay_put",), True)):
            self.assertEqual(Germany(*flags, war=war).run(child(month, "immediate")).debt, 70)

    def test_the_ss_regiments(self):
        ger = Germany().finish("skulls_off")
        self.assertEqual((ger["ss_stage"], ger.templates, ger.manpower), (0, {}, -300))
        ger = Germany().finish("new_tunic")
        self.assertEqual((ger["ss_stage"], ger.templates["Infanterie-Regiment (mot.) 1938"], ger.booked), (0, 4, [("972", 1)]))
        ger.run(named("common/scripted_effects")[S + "drop_ss_templates_effect"])
        self.assertEqual(ger.templates, {"Infanterie-Regiment (mot.) 1938": 4})
        units = (MOD / "history/units/DHGE_1938_GER.txt").read_text(encoding="utf-8-sig")
        for name in Germany().templates:
            self.assertEqual(units.count(f'division_template = "{name}"'), Germany().templates[name])

    def test_spirits_that_come_and_go(self):
        self.assertEqual(Germany(ideas=["racial_laws"]).finish("suspend").ideas, {"laws_suspended": 0})
        self.assertEqual(Germany(ideas=["racial_laws"]).finish("suspend").finish("repeal").ideas, {"laws_repealed": 0})
        self.assertEqual(Germany(ideas=["police_disorder"]).finish("drawer").ideas, {"police_disorder": 30})
        self.assertEqual(Germany(ideas=["martial_law"]).finish("martial_again").ideas, {"martial_law": 60})
        self.assertEqual(Germany().finish("third_line").ideas, {"third_line_stopped": 180})
        self.assertEqual(Germany().finish("four_year_plan").ideas, {"materials_disorder": 30})
        self.assertEqual(Germany(ideas=["unpaid_wages"]).finish("workers_in").ideas, {})
        ger = Germany().finish("schacht_desk")
        self.assertEqual(ger.advisors, {"GER_Hjalmar_Schacht_AM"})

    def test_the_route_that_was_announced_is_shorter(self):
        effect = named("common/scripted_effects")[S + "route_shorter_effect"]
        self.assertEqual(Germany(a_46=1).run(effect).calls, [("election_law", 3)])
        self.assertEqual(Germany(a_46=2).run(effect).calls, [("martial_again", 2)])
        self.assertEqual(Germany(a_46=3).run(effect).calls + Germany(a_46=1, done=["election_law"]).run(effect).calls, [])

    def test_every_value_change_is_clamped(self):
        for name in set(FOCUSES) - {"root", "one_order", "cabinet", "to_london"}:
            self.assertIn("refresh", Germany().finish(name).calls, name)


class TestSpiritsAndPictures(unittest.TestCase):
    IDS = ("laws_suspended", "laws_repealed", "three_signatures", "police_disorder", "martial_law", "retained_officials", "slow_admin", "austerity",
           "unpaid_wages", "production_cut", "conversion", "materials_disorder", "works_council", "loans_closed", "caretaker_spirit", "third_line_stopped")

    @skip_unless_assets(game=True)
    def test_every_spirit_has_a_sprite_and_a_text(self):
        self.assertEqual({S + i for i in self.IDS} | {f"{S}retained_officials_{n}" for n in range(2, 6)}, set(IDEA))
        gfx = "".join(p.read_text(encoding="utf-8-sig", errors="replace") for p in [*(MOD / "interface").glob("_*.gfx"), GAME / "interface/ideas.gfx"])
        sprites = set(re.findall(r'name\s*=\s*"(GFX_idea_\w+)"', gfx))
        for name, body in IDEA.items():
            self.assertIn(f"GFX_idea_{child(body, 'picture')}", sprites, name)
            self.assertIsNone(child(body, "available"), name)
            for lang in LANGS:
                self.assertIn(name, own_loc(lang))
                self.assertIn(f"{name}_desc", own_loc(lang))

    def test_the_laws_never_help(self):
        for name in ("laws_suspended", "laws_repealed"):
            self.assertFalse({n.key for n in child(IDEA[S + name], "modifier")} & {"stability_factor", "political_power_gain"})

    def test_numbers_named_by_the_design_book(self):
        def value(idea: str, key: str) -> float:
            return float(child(child(IDEA[S + idea], "modifier"), key))
        self.assertEqual(value("three_signatures", "political_power_factor"), -0.1)
        self.assertEqual(value("slow_admin", "political_power_factor"), -0.1)
        self.assertEqual([value(i, "industrial_capacity_factory") for i in ("production_cut", "third_line_stopped", "works_council")], [-0.08, -0.1, -0.03])
        for idea in ("austerity", "loans_closed"):  # DHGE_s38_tight_money counts their loss of output
            self.assertIsNone(child(child(IDEA[S + idea], "modifier"), "industrial_capacity_factory"))
        self.assertEqual([value("retained_officials" + s, "political_power_factor") for s in ("", "_2", "_3", "_4", "_5")], [0.05, 0.1, 0.15, 0.2, 0.25])

    def test_pictures(self):
        sprites = {child(n, "name"): child(n, "texturefile") for n in child(list(nodes(PICTURES)), "spriteTypes")}
        self.assertEqual(set(sprites), {f"GFX_report_DHGE_s38_{n}" for n in ("broken_window", "government_building", "camp_gate")})
        for path in sprites.values():
            head = (MOD / path).read_bytes()[:26]
            self.assertEqual((head[1:4], struct.unpack(">II", head[16:24]), head[25]), (b"PNG", (215, 176), 6), path)

    @skip_unless_assets(game=True, standalone=True)
    def test_focus_icons_exist(self):
        packages = [d / "interface" for d in (MOD, DH, GAME)]
        gfx = "".join(p.read_text(encoding="utf-8-sig", errors="replace") for d in packages for p in d.glob("*oal*.gfx"))
        sprites = set(re.findall(r'name\s*=\s*"?(GFX_\w+)"?', gfx))
        self.assertEqual({child(f, "icon") for f in FOCUS.values()} - sprites, set())


class TestTexts(unittest.TestCase):
    def test_both_languages_have_the_same_keys_and_marks(self):
        zh, en = (own_loc(lang) for lang in LANGS)
        self.assertEqual(list(zh), list(en))
        marks = r"\[[^\]]+\]|§.|\\n"
        for key in zh:
            self.assertEqual(sorted(re.findall(marks, zh[key])), sorted(re.findall(marks, en[key])), key)
            self.assertNotRegex(en[key], r"[\u3000-\u9fff]", key)
            self.assertNotIn("$", zh[key], key)
        for lang in LANGS:
            path = MOD / f"localisation/{lang}/DHGE_s38_focus_l_{lang}.yml"
            self.assertTrue(path.read_bytes().startswith(b"\xef\xbb\xbf"))
            keys = re.findall(r"^ (\S+?):", path.read_text(encoding="utf-8-sig"), re.M)
            self.assertEqual(len(keys), len(set(keys)))
            others = {k for p in path.parent.glob("*.yml") if p != path for k in re.findall(r"^ ?(DHGE_\S+?):", p.read_text(encoding="utf-8-sig"), re.M)}
            self.assertEqual(set(keys) & others, set())

    def test_every_key_used_exists_and_every_own_key_is_used(self):
        used = set()
        for rel in (TREE, NAMES):
            used |= set(re.findall(r"(?:tooltip|localization_key) = (DHGE_\w+)", (MOD / rel).read_text(encoding="utf-8")))
        names = {P + n + s for n in FOCUS for s in ("", "_desc")}
        for lang in LANGS:
            self.assertEqual((used | names) - loc(lang).keys(), set())
            self.assertEqual(own_loc(lang).keys() - used - names - {i + s for i in IDEA for s in ("", "_desc")}, set())
        text = (MOD / NAMES).read_text(encoding="utf-8")
        for name in set(re.findall(r"\[Root\.(\w+)\]", "".join(own_loc("english").values()))):
            self.assertIn(f"name = {name}\n", text)

    def test_length_and_tone(self):
        zh = loc("simp_chinese")
        for name in FOCUS:
            for text in ([zh[S + "commission_text_line"], zh[S + "commission_text_pause"]] if name == "commission" else [zh[f"{P}{name}_desc"]]):
                self.assertTrue(40 <= len(text) <= 120, (name, len(text)))
        for key, text in own_loc("simp_chinese").items():
            self.assertNotRegex(text, r"不是[^。]*而是|不仅|历史会|维茨勒本|——", key)

    @skip_unless_assets(game=True, standalone=True)  # measures with the real fonts
    def test_names_fit_their_plate(self):
        dh = check_mod.V660_FOCUS_NAME_PLATE_PX
        for lang in LANGS:
            font = (check_mod._V660Font if lang == "simp_chinese" else EnglishFont)([MOD, DH, GAME], "hoi_16mbs")
            for name in FOCUS:
                for text in ([loc(lang)[S + "commission_name_line"], loc(lang)[S + "commission_name_pause"]] if name == "commission" else [loc(lang)[P + name]]):
                    self.assertLessEqual(font.lines(text, dh), 2, (lang, text))


class EnglishFont(check_mod._V660Font):
    """The font chain of core_chinese.gfx is only for Chinese."""

    def _find(self, rel):
        return None if rel.endswith("core_chinese.gfx") else super()._find(rel)


class TestFiles(unittest.TestCase):
    def test_encoding_braces_and_names(self):
        for rel in (TREE, EFFECTS, IDEAS, EVENTS, NAMES, PICTURES):
            raw = (MOD / rel).read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), rel)
            text = re.sub(r"#[^\n]*", "", raw.decode("utf-8"))
            self.assertEqual(text.count("{"), text.count("}"), rel)
            self.assertNotRegex(text, r">=|<=|meta_effect|mean_time_to_happen|on_daily|recruit_character", rel)
            for name in re.findall(r"(?:set|has|clr)_(?:country|global)_flag = (\w+)", text):
                self.assertTrue(name.startswith("DHGE_"), name)
        self.assertEqual({k for k in named("common/scripted_effects") if k.startswith("DHGE_s38_focus_")} - {
            f"DHGE_s38_focus_{n}_effect" for n in FOCUS}, set())

    def test_the_plot_tree_may_have_short_focuses(self):
        self.assertIn("DHGE_GER_sep38", check_mod.SHORT_FOCUS_TREES)
        text = (ROOT / "tools/check_mod.py").read_text(encoding="utf-8")
        self.assertIn("len(f_nodes) >= 20 and tid not in SHORT_FOCUS_TREES and", text)


if __name__ == "__main__":
    unittest.main()
