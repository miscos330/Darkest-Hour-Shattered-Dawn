"""Replay the CHI academy decisions from the parsed scripts, without a running game."""
from pathlib import Path
import re
import unittest

from tools.pdx_parser import children_of, first_scalar, get_nodes, parse_file, walk_nodes


MOD = Path(__file__).resolve().parents[1] / "mod"
P = "DHGE_v660a_academia"
FOCUS = "DHGE_CHI_academia_sinica"
UNIVERSITIES = "DHGE_CHI_act4_civic_universities_revival"


def one(n, key):
    child, = get_nodes(children_of(n), key)
    return child


def scalar(n, key):
    return first_scalar(children_of(n), key)


class Academy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tree, = parse_file(MOD / "common/national_focus/DHGE_chi_focus.txt")
        cls.focus, = [n for n in children_of(tree) if scalar(n, "id") == FOCUS]
        cat, = get_nodes(parse_file(MOD / "common/decisions/DHGE_china_decisions.txt"), "DHGE_chi_admin_cat")
        cls.decisions = {d.key: d for d in children_of(cat) if d.key.startswith(P)}
        cls.events = {scalar(n, "id"): n for src in ("DHGE_phase1_chi_events", P)
                      for n in parse_file(MOD / f"events/{src}.txt") if n.key == "country_event"}
        cls.recover, = parse_file(MOD / f"common/scripted_effects/{P}.txt")

    def setUp(self):
        self.flags = set()
        self.focuses = set()
        self.war = False
        self.year = 1933
        self.changes = []

    def matches(self, n):
        k, v = n.key, n.value
        if k == "has_country_flag":
            return v in self.flags
        if k == "has_completed_focus":
            return v in self.focuses
        if k == "has_start_date":
            date = (self.year, 1, 1)
            bound = tuple(map(int, v.split(".")))
            return date > bound if n.op == ">" else date < bound
        if k == "has_war":
            return self.war == (v == "yes")
        if k == "tag":
            return v == "CHI"
        if k == "NOT":
            return not any(map(self.matches, v))
        if k == "OR":
            return any(map(self.matches, v))
        self.assertIn(k, ("AND", "limit", "available", "visible", "activation", "trigger"))
        return all(map(self.matches, v))

    def apply(self, block):
        taken = False
        for n in children_of(block):
            key = n.key
            if key in ("if", "else_if"):
                if key == "if":
                    taken = False
                if not taken and self.matches(one(n, "limit")):
                    self.apply(n)
                    taken = True
            elif key == "set_country_flag":
                self.flags.add(n.value)
            elif key == "clr_country_flag":
                self.flags.discard(n.value)
            elif key == self.recover.key:
                self.apply(self.recover)
            elif key == "add_tech_bonus":
                self.changes.append(tuple(scalar(n, k) for k in ("category", "bonus", "uses")))
            elif key == "country_event":
                self.changes.append(scalar(n, "id"))
            elif key not in ("limit", "name", "ai_chance", "custom_effect_tooltip"):
                self.changes.append((key, n.value))

    def choose(self, event, index):
        ev = self.events[event]
        self.assertTrue(self.matches(one(ev, "trigger")))
        self.apply(get_nodes(children_of(ev), "option")[index])

    def publish(self, index):
        self.choose("DHGE_chi_exp.21", index)
        mission = self.decisions[P + "_project"]
        self.assertEqual(scalar(mission, "days_mission_timeout"), "70")
        self.assertTrue(self.matches(one(mission, "activation")))
        self.apply(one(mission, "timeout_effect"))
        self.assertFalse(self.matches(one(mission, "activation")))
        self.apply(one(mission, "timeout_effect"))

    def test_electronics_war_and_recovery(self):
        self.focuses.add(FOCUS)
        self.apply(one(self.focus, "completion_reward"))
        self.publish(0)
        self.assertEqual(self.changes, [("add_ideas", "DHGE_CHI_v12_academia_research"),
                                       ("electronics", "0.65", "2"), "DHGE_chi_exp.21",
                                       ("air_experience", "20"), ("radar_tech", "0.6", "1")])
        self.evacuate(0)
        d = self.decisions[P + "_return_instruments"]
        self.assertEqual(scalar(d, "days_remove"), "35")
        self.assertFalse(self.matches(one(d, "available")))
        self.war = False
        self.assertTrue(self.matches(one(d, "available")))
        self.changes.clear()
        self.war = True
        self.apply(one(d, "remove_effect"))
        self.assertEqual(self.changes, [("add_political_power", "25")])
        self.assertTrue(self.matches(one(d, "visible")))
        self.war = False
        self.focuses.add(UNIVERSITIES)
        self.apply(one(d, "remove_effect"))
        self.apply(one(d, "remove_effect"))
        self.assertFalse(self.matches(one(d, "visible")))
        self.assertEqual(self.changes[1:], [("radar_tech", "0.35", "1"), ("add_political_power", "25")])

    def evacuate(self, choice):
        d = self.decisions[P + "_evacuate"]
        self.war = True
        self.assertTrue(self.matches(one(d, "available")))
        self.apply(one(d, "complete_effect"))
        self.assertEqual(self.changes.pop(), P + ".1")
        self.choose(P + ".1", choice)
        self.assertFalse(self.matches(one(d, "visible")))

    def test_1946_direct_and_later_focus(self):
        d = self.decisions[P + "_reopen"]
        for self.year in (1933, 1950):
            self.assertFalse(self.matches(one(d, "visible")))
        self.year = 1946
        self.assertTrue(self.matches(one(d, "visible")))
        self.assertEqual(scalar(d, "cost"), "25")
        self.apply(one(d, "complete_effect"))
        self.publish(1)
        self.assertEqual(self.changes, ["DHGE_chi_exp.21", ("industry", "0.6", "1")])
        self.assertFalse(self.matches(one(d, "visible")))
        self.focuses.add(FOCUS)
        self.apply(one(self.focus, "completion_reward"))
        self.assertEqual(self.changes.count("DHGE_chi_exp.21"), 1)
        self.evacuate(1)
        self.war = False
        d = self.decisions[P + "_return_teachers"]
        self.assertEqual(scalar(d, "days_remove"), "14")
        self.assertTrue(self.matches(one(d, "visible")))
        self.assertFalse(self.matches(one(self.decisions[P + "_return_instruments"], "visible")))
        self.changes.clear()
        self.apply(one(d, "remove_effect"))
        self.apply(one(d, "remove_effect"))
        self.assertEqual(self.changes, [("add_stability", "0.02")])

    def test_late_peace_before_packing(self):
        self.focuses.add(UNIVERSITIES)
        d = self.decisions[P + "_reopen"]
        self.assertTrue(self.matches(one(d, "visible")))
        self.apply(one(d, "complete_effect"))
        self.publish(1)
        self.war = True
        ev = self.decisions[P + "_evacuate"]
        self.apply(one(ev, "complete_effect"))
        self.war = False
        self.choose(P + ".1", 0)
        self.assertTrue(self.matches(one(ev, "visible")))
        self.evacuate(0)
        self.war = False
        self.apply(self.recover)
        self.assertIn(("industry", "0.35", "1"), self.changes)

    def test_localized_academy_and_leads(self):
        loc = parse_file(MOD / f"common/scripted_localisation/{P}.txt")
        leads = {n.value for n in walk_nodes(loc) if n.key == "has_character"}
        self.assertEqual(leads, {"DHGE_sci_CHI_Yu_Dawei", "DHGE_sci_CHI_Wu_Dayou"})
        history = (MOD / "history/countries/CHI - China.txt").read_text("utf-8-sig")
        for lead in leads:
            self.assertIn("recruit_character = " + lead, history)
        for lang in ("simp_chinese", "english"):
            txt = (MOD / f"localisation/{lang}/{P}_l_{lang}.yml").read_text("utf-8-sig")
            keys = set(re.findall(r"(?m)^ (\S+):0 ", txt))
            self.assertTrue(set(self.decisions) <= keys)
            self.assertTrue({k + "_desc" for k in self.decisions} <= keys)
            self.assertTrue({n.value.strip('"') for n in walk_nodes(loc)
                             if n.key == "localization_key"} - leads <= keys)
