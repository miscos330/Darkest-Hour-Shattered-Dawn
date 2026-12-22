"""USA 1940. Verify the actual choice gates and deliver the shipyard batch at most once."""
from pathlib import Path
import re
import unittest

from tools.pdx_parser import children_of, first_scalar, get_nodes, parse_file, walk_nodes

MOD = Path(__file__).resolve().parents[1] / "mod"
FOCUS = "DHGE_USA_lindbergh_america_first_rally"
P = "DHGE_v660c_usa_shipping"
OPEN = "DHGE_usa_v13.102"


def one(node, key):
    child, = get_nodes(children_of(node), key)
    return child


def field(node, key):
    return first_scalar(children_of(node), key)


class Shipping(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tree, = parse_file(MOD / "common/national_focus/DHGE_usa_focus.txt")
        cls.focuses = {field(n, "id"): n for n in get_nodes(children_of(tree), "focus")}
        cls.events = {field(n, "id"): n for name in ("DHGE_usa_v13_events", P)
                      for n in parse_file(MOD / f"events/{name}.txt") if n.key == "country_event"}
        cls.checks = {n.key: n for n in parse_file(MOD / f"common/scripted_triggers/{P}.txt")}

    def test_election_and_portrait(self):
        candidates = {FOCUS, "DHGE_USA_fdr_wallace_third_term", "DHGE_USA_willkie_bipartisan_republicans"}
        for key in candidates:
            n = self.focuses[key]
            self.assertEqual(field(one(n, "prerequisite"), "focus"), "DHGE_USA_1940_convention_showdown")
            excluded = {field(m, "focus") for m in get_nodes(children_of(n), "mutually_exclusive")}
            self.assertEqual(excluded, candidates - {key})
        reward = one(self.focuses[FOCUS], "completion_reward")
        self.assertEqual(field(one(reward, "country_event"), "id"), OPEN)
        faces = one(one(reward, "generate_character"), "portraits")
        for key in ("army", "civilian"):
            face = one(faces, key)
            self.assertEqual(field(face, "large"), "GFX_portrait_USA_Charles_Lindbergh")
            self.assertEqual(field(face, "small"), "GFX_idea_Charles_Lindbergh")
        self.assertEqual(field(self.events[OPEN], "fire_only_once"), "yes")
        self.assertFalse({"declare_war_on", "add_to_faction", "set_politics", "promote_character"} &
                         {n.key for n in walk_nodes([self.events[OPEN], self.events[P + ".1"]])})

    def setUp(self):
        self.flags = {"DHGE_USA_lindbergh_active"}
        self.state = {"USA": {"tag": "USA", "has_war": "no", "is_subject": "no", "has_capitulated": "no",
                              "DHGE_act1_live": "yes", "has_idea": "DHGE_USA_v13_america_first_fortress"},
                      "ENG": {"exists": "yes", "has_war": "yes", "has_capitulated": "no", "is_subject": "no"}}
        self.outcome = []

    def matches(self, block, tag="USA"):
        for n in children_of(block):
            if n.key == "NOT":
                ok = not self.matches(n, tag)
            elif n.key == "ENG":
                ok = self.matches(n, "ENG")
            elif n.key in self.checks:
                ok = self.matches(self.checks[n.key], tag) == (n.value == "yes")
            elif n.key == "has_country_flag":
                ok = n.value in self.flags
            else:
                ok = self.state[tag][n.key] == n.value
            if not ok:
                return False
        return True

    def apply(self, block, tag="USA"):
        for n in children_of(block):
            if n.key == "if":
                taken = self.matches(one(n, "limit"))
                if taken:
                    self.apply(n, tag)
            elif n.key == "else":
                if not taken:
                    self.apply(n, tag)
            elif n.key == "ENG":
                self.apply(n, "ENG")
            elif n.key == "add_equipment_to_stockpile":
                self.assertEqual(field(n, "producer"), "USA")
                self.outcome.append((tag, field(n, "type"), field(n, "amount")))
            elif n.key == "set_country_flag":
                self.flags.add(n.value)
            elif n.key == "clr_country_flag":
                self.flags.discard(n.value)
            elif n.key == "country_event":
                self.outcome.append((field(n, "id"), field(n, "days")))
            elif n.key in ("navy_experience", "add_stability", "add_political_power"):
                self.outcome.append((tag, n.key, n.value))
            elif n.key not in ("limit", "name", "trigger", "custom_effect_tooltip", "ai_chance"):
                self.fail(n.key)

    def choose(self, key):
        opening = self.events[OPEN]
        self.assertTrue(self.matches(one(opening, "trigger")))
        option, = [c for c in get_nodes(children_of(opening), "option") if field(c, "name") == OPEN + "." + key]
        self.assertTrue(all(self.matches(t) for t in get_nodes(children_of(option), "trigger")))
        self.apply(option)
        self.assertEqual(self.outcome, [(P + ".1", "30")])
        self.outcome.clear()

    def settle(self, report):
        event = self.events[P + ".1"]
        gate = one(event, "trigger")
        self.assertTrue(self.matches(gate))
        self.apply(one(event, "immediate"))
        self.assertFalse(self.matches(gate))
        self.assertNotIn(P + "_aid", self.flags)
        self.assertEqual(self.outcome.pop(), (P + f".{report}", None))

    def test_patrol_and_export(self):
        self.choose("a")
        self.settle(3)
        self.assertEqual(self.outcome, [("USA", "convoy_1", "12"), ("USA", "navy_experience", "10")])
        self.setUp()
        self.choose("b")
        self.settle(2)
        self.assertEqual(self.outcome, [("ENG", "convoy_1", "12"), ("USA", "add_political_power", "20"),
                                        ("USA", "add_stability", "0.01")])

    def test_lapsed_authority(self):
        for key in ("a", "b"):
            for invalid in ("DHGE_USA_1944_convention_live", "DHGE_USA_wallace_vp_1940", "DHGE_USA_willkie_1940"):
                self.setUp()
                self.choose(key)
                self.flags.add(invalid)
                self.settle(4)
                self.assertEqual(self.outcome, [("USA", "convoy_1", "12")])

    def test_export_rechecked(self):
        for tag, prop, value in (("USA", "has_war", "yes"), ("ENG", "exists", "no"), ("ENG", "has_war", "no"),
                                 ("ENG", "is_subject", "yes"), ("ENG", "has_capitulated", "yes")):
            self.setUp()
            self.choose("b")
            self.state[tag][prop] = value
            self.assertFalse(self.matches(self.checks[P + "_permitted"]))
            self.settle(4)
            self.assertEqual(self.outcome, [("USA", "convoy_1", "12")])

    def test_localisation(self):
        keys = {FOCUS, FOCUS + "_desc", P + "_tt"}
        for name in [OPEN, P + ".2", P + ".3", P + ".4"]:
            keys.update(n.value for n in walk_nodes([self.events[name]])
                        if n.key in ("name", "title", "desc", "custom_effect_tooltip"))
        for lang in ("simp_chinese", "english"):
            text = (MOD / f"localisation/{lang}/DHGE_usa_v13_l_{lang}.yml").read_text("utf-8-sig")
            pairs = dict(re.findall(r'^ ([\w.]+):0 "(.+)"$', text, re.M))
            self.assertFalse(keys - pairs.keys())
            self.assertNotEqual(pairs[FOCUS + "_desc"], pairs[OPEN + ".d"])
