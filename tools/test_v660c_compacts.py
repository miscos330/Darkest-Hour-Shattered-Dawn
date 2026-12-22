"""Check each German compact from the shared tree through the deadline and the final vote."""
from pathlib import Path
import re
import unittest

from tools.pdx_parser import children_of, first_scalar, get_nodes, parse_file, walk_nodes


MOD = Path(__file__).resolve().parents[1] / "mod"
P = "DHGE_v660c_"
PAIRS = ("WEI_papen WEI_schleicher", "MIL_rupprecht MIL_louis", "RED_kpo RED_eurocomm", "SA_strasser SA_rohm")


def one(n, key):
    result, = get_nodes(children_of(n), key)
    return result


def values(n, key):
    return [c.value for c in walk_nodes(children_of(n)) if c.key == key]


def scalar(n, key):
    return first_scalar(children_of(n), key)


class GermanCompacts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tree = MOD / "common/national_focus"
        cls.focus = {scalar(n, "id"): n for n in parse_file(tree / "DHGE_v350_ger_alt_expansion.txt")}
        cls.policy = {n.key: n for n in children_of(one(parse_file(MOD / "common/ideas/DHGE_v660c_compacts.txt")[0], "country"))}
        category, = parse_file(MOD / "common/decisions/DHGE_v660c_compacts.txt")
        cls.decisions = {n.key: n for n in children_of(category)}
        cls.events = {scalar(n, "id"): n for n in parse_file(MOD / "events/DHGE_v660c_compacts.txt")
                      if n.key == "country_event"}
        cls.parents = {group: parse_file(tree / f"DHGE_{group}_focus.txt")[0]
                       for group in ("wei", "mil", "sa", "red")}

    def test_both_wings_required_and_no_overlaps(self):
        self.assertEqual(len(self.focus), 48)
        for pair in PAIRS:
            positions = {}
            for route in pair.split():
                group, nick = route.split("_")
                base = f"DHGE_GER_ALT_{route}_"
                parent = self.parents[group.lower()]
                root = self.focus[base+"1"]
                self.assertIn(base+"1", values(parent, "shared_focus"))
                other = next(key for key in pair.split() if key != route)
                self.assertEqual(values(one(root, "mutually_exclusive"), "focus"), [f"DHGE_GER_ALT_{other}_1"])
                pre, = values(one(root, "available"), "has_completed_focus")
                self.assertIn(pre, values(parent, "id"))
                for idx, prev in enumerate(([], [1], [1], [2], [3], [4, 5]), 1):
                    n = self.focus[base+str(idx)]
                    self.assertEqual(scalar(n, "cost"), "35")
                    links = get_nodes(children_of(n), "prerequisite")
                    self.assertEqual(len(links), len(prev))
                    self.assertCountEqual([one(link, "focus").value for link in links], [base+str(p) for p in prev])
                    px, py = positions.get(scalar(n, "relative_position_id"), (0, 0))
                    pos = px+int(scalar(n, "x")), py+int(scalar(n, "y"))
                    self.assertNotIn(pos, positions.values())
                    positions[base+str(idx)] = pos
                self.assertEqual(positions[base+"6"][0], positions[base+"1"][0])

    def setUp(self):
        self.flags, self.focuses, self.active = set(), set(), set()
        self.gains = []

    def match(self, node):
        k, v = node.key, node.value
        if k in ("trigger", "limit", "visible", "available"):
            return all(self.match(c) for c in v)
        if k == "OR":
            return any(self.match(c) for c in v)
        if k == "NOT":
            child, = v
            return not self.match(child)
        if k == "has_country_flag":
            return v in self.flags
        if k == "original_tag":
            return v == "GER"
        if k == "has_start_date":
            return node.op == "<" and v == "1934.1.1"
        if k == "has_active_mission":
            return v in self.active
        if k == "has_completed_focus":
            return v in self.focuses
        if k == "has_power_balance":
            return False
        self.fail(k)

    def apply(self, n):
        for x in children_of(n):
            k, v = x.key, x.value
            if k == "if":
                if self.match(one(x, "limit")):
                    self.apply(x)
            elif k == "hidden_effect":
                self.apply(x)
            elif k == "set_country_flag":
                self.flags.add(v)
            elif k == "clr_country_flag":
                self.flags.discard(v)
            elif k == "remove_mission":
                self.active.discard(v)
            elif k == "activate_mission":
                self.active.add(v)
            elif k == "add_timed_idea":
                self.gains.append((scalar(x, "idea"), scalar(x, "days")))
            elif k not in ("ai_chance", "trigger", "name", "limit", "custom_effect_tooltip"):
                self.gains.append(k)

    def open(self, route):
        self.setUp()
        base = "DHGE_GER_ALT_"+route+"_"
        prefix = P+route.split("_")[1]
        n = self.focus[base+"1"]
        self.flags.update(values(one(n, "available"), "has_country_flag"))
        self.apply(one(one(n, "completion_reward"), "hidden_effect"))
        mission = self.decisions[prefix+"_deadline"]
        self.assertEqual(self.active, {mission.key})
        self.assertEqual(scalar(mission, "days_mission_timeout"), "90")
        return base, prefix, mission

    def test_all_signatures_honour_breach_and_double_click(self):
        self.assertEqual((len(self.decisions), len(self.events), len(self.policy)), (24, 8, 16))
        for route in " ".join(PAIRS).split():
            for chosen, step in (("_left", "2"), ("_right", "3")):
                for honour in (True, False):
                    base, prefix, mission = self.open(route)
                    choice = self.decisions[prefix+chosen]
                    other = self.decisions[prefix+("_right" if chosen == "_left" else "_left")]
                    self.assertTrue(self.match(one(choice, "visible")))
                    self.assertFalse(self.match(one(choice, "available")))
                    self.focuses.add(base+step)
                    self.assertTrue(self.match(one(choice, "available")))
                    self.assertFalse(self.match(one(other, "available")))
                    self.assertEqual(scalar(choice, "cost"), "15")
                    self.apply(one(choice, "complete_effect"))
                    self.focuses.update([base+"2", base+"3"])
                    self.assertFalse(self.match(one(other, "visible")))
                    self.assertFalse(self.active)
                    self.gains.clear()
                    for node in (choice, other):
                        self.apply(one(node, "complete_effect"))
                    self.apply(one(mission, "timeout_effect"))
                    self.assertFalse(self.gains)
                    final = self.focus[base+"6"]
                    event = self.events[values(one(final, "completion_reward"), "id")[0]]
                    self.assertTrue(self.match(one(event, "trigger")))
                    options = [o for o in get_nodes(children_of(event), "option")
                               if all(self.match(t) for t in get_nodes(children_of(o), "trigger"))]
                    self.assertEqual(len(options), 2)
                    self.apply(options[0 if honour else 1])
                    self.assertTrue(self.gains)
                    if honour:
                        idea = choice.key+"_policy"
                        self.assertEqual(self.gains, [(idea, "365")])
                        mods = [float(m.value) * (-1 if m.key == "consumer_goods_factor" else 1)
                                for m in children_of(one(self.policy[idea], "modifier"))]
                        self.assertLess(min(mods), 0)
                        self.assertGreater(max(mods), 0)
                    self.assertFalse(self.match(one(event, "trigger")))
                    self.gains.clear()
                    for o in options:
                        self.apply(o)
                    self.assertFalse(self.gains)

    def test_expiry_and_change_of_cabinet(self):
        for route in " ".join(PAIRS).split():
            for change in (False, True):
                base, prefix, mission = self.open(route)
                if change:
                    self.flags.difference_update(values(one(self.focus[base+"1"], "available"), "has_country_flag"))
                    self.apply(one(mission, "cancel_effect"))
                self.apply(one(mission, "timeout_effect"))
                self.apply(one(mission, "timeout_effect"))
                self.assertEqual(self.gains, [] if change else ["add_stability"])
                self.focuses.add(base+"2")
                self.assertFalse(self.match(one(self.decisions[prefix+"_left"], "visible")))
                self.assertFalse(values(one(self.focus[base+"6"], "available"), "has_active_mission"))
                self.assertFalse(self.match(one(self.events[values(one(self.focus[base+"6"], "completion_reward"), "id")[0]], "trigger")))

    def test_bilingual_links(self):
        for lang in ("simp_chinese", "english"):
            loc = {}
            for f in ("v350", "v660c_compacts"):
                data = (MOD / f"localisation/{lang}/DHGE_{f}_l_{lang}.yml").read_text("utf-8-sig")
                loc.update(re.findall(r'^ ([\w.]+):\d*\s+"(.*)"', data, re.M))
            for key in (*self.focus, *self.decisions, *self.policy):
                self.assertTrue(loc[key] and loc[key+"_desc"])
                for field in (key, key+"_desc"):
                    for link in re.findall(r'\$([\w.]+)\$', loc[field]):
                        self.assertIn(link, loc)
            for n in self.events.values():
                for key in ("title", "desc", "name"):
                    for label in values(n, key):
                        self.assertIn(label, loc)
