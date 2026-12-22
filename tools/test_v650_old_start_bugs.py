"""Old bugs in the 1933/1946/1950 starts: card-to-balance direction, leftover treaty zones, Leticia.

DHGE_SCRIPT_ROOT points the checks at another script tree, e.g. work/start_gate/base_v640, where they must fail.
"""
from __future__ import annotations

import operator
import os
import re
import sys
import unittest
from functools import cache
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from tools.pdx_parser import children_of, first_scalar, get_nodes, parse_file, walk_nodes  # noqa: E402

ROOT = Path(os.environ.get("DHGE_SCRIPT_ROOT", REPO / "mod"))
STARTS = {"1933": (1933, 1, 1), "1938": (1938, 9, 28), "1946": (1946, 1, 1), "1950": (1950, 1, 1)}
LATER = ("1946", "1950")
RHINELAND = {"42", "51", "806", "807", "808", "809", "961", "1160", "1498"}
SHANGHAI = "868"
STRAITS = {"341", "1264"}
LETICIA = "1430"

# tag: (label of f1, label of f2, side of f1, side of f2, left icon, right icon); -1 is the left side of the balance.
BLOCS = {
    "GER": ("Wehrmacht", "Party & Security", 1, -1, "chancellery", "highcommand"),
    "SOV": ("Politburo", "Red Army Stavka", -1, 1, "party", "redarmy"),
    "CHI": ("Whampoa Army", "Party Bureau", -1, -1, "central", "provincial"),
    "ENG": ("Conservatives", "Imperial Staff", -1, 1, "westminster", "crown"),
    "FRA": ("Radicals & Left", "Armee Command", -1, 1, "popular", "republic"),
    "ITA": ("Grand Council", "Crown & Army", -1, -1, "council", "duce"),
    "JAP": ("Imperial Army", "Imperial Navy", -1, 1, "army", "navy_diet"),
    "USA": ("Senate Bloc", "House Budget", 1, 1, "executive", "congress"),
}
OPS = {"<": operator.lt, ">": operator.gt}


@cache
def tree(rel):
    return parse_file(ROOT / rel)


def one(nodes, key):
    node, = get_nodes(nodes, key)
    return node


def day(text):
    return tuple(int(x) for x in text.split("."))


def start_guard(node, start):
    """Decide a limit by its start-date conditions; everything else is assumed to hold."""
    if node.key == "has_start_date":
        return OPS[node.op](start, day(node.value))
    if node.key in ("limit", "AND", "OR", "NOT"):
        seen = [r for r in (start_guard(c, start) for c in children_of(node)) if r is not None]
        if not seen:
            return None
        if node.key == "OR":
            return any(seen)
        return not all(seen) if node.key == "NOT" else all(seen)
    return None


def reachable(nodes, start, scope=()):
    """Yield (scope path, effect) of an effect block for one start date."""
    taken = False
    for node in nodes:
        if node.key in ("if", "else_if", "else"):
            if node.key == "if":
                taken = False
            limits = get_nodes(children_of(node), "limit")
            result = start_guard(limits[0], start) if limits else None
            if result is False or (node.key != "if" and taken):
                continue
            taken = taken or result is True
            yield from reachable([c for c in children_of(node) if c.key != "limit"], start, scope)
        elif isinstance(node.value, list):
            yield scope, node
            yield from reachable(node.value, start, scope + (node.key,))
        else:
            yield scope, node


@cache
def startup_effects(name):
    found = []
    for path in sorted((ROOT / "common/on_actions").glob("*.txt")):
        for actions in get_nodes(parse_file(path), "on_actions"):
            for hook in get_nodes(children_of(actions), "on_startup"):
                for effect in get_nodes(children_of(hook), "effect"):
                    found += reachable(children_of(effect), STARTS[name])
    return found


def zones(name):
    """States whose zone an on_startup block sets: {state: {yes/no}}."""
    out = {}
    for scope, node in startup_effects(name):
        if node.key == "set_demilitarized_zone" and scope and scope[-1].isdigit():
            out.setdefault(scope[-1], set()).add(node.value)
    return out


class CardCoupling(unittest.TestCase):
    def test_labels_and_sides(self):
        """The table above is the evidence; it must follow the live labels and balance sides."""
        loc = (ROOT / "localisation/english/DHGE_v470_sprint2_l_english.yml").read_text(encoding="utf-8-sig")
        balances = {}
        for rel in ("majors", "v3_west", "v3_med"):
            for node in tree(f"common/bop/DHGE_bop_{rel}.txt"):
                balances[node.key] = children_of(node)
        for tag, (f1, f2, _, _, left, right) in BLOCS.items():
            with self.subTest(tag=tag):
                self.assertIn(f'DHGE_FC_B1_{tag}:0 "{f1}"', loc)
                self.assertIn(f'DHGE_FC_B2_{tag}:0 "{f2}"', loc)
                bop = balances[f"DHGE_bop_{tag}"]
                icons = {first_scalar(children_of(s), "id"): first_scalar(children_of(s), "icon") for s in get_nodes(bop, "side")}
                self.assertEqual(icons[first_scalar(bop, "left_side")], f"GFX_DHGE_bop_{tag}_{left}")
                self.assertEqual(icons[first_scalar(bop, "right_side")], f"GFX_DHGE_bop_{tag}_{right}")

    def test_monthly_push_follows_the_dominant_bloc(self):
        tick = one(tree("common/scripted_effects/DHGE_v470_faction_card_effects.txt"), "DHGE_v470_fc_monthly_tick_effect")
        found = {}
        for gate in walk_nodes(children_of(tick)):
            if gate.key != "if" or not get_nodes(children_of(gate), "limit"):
                continue
            balance = get_nodes(children_of(one(children_of(gate), "limit")), "has_power_balance")
            if not balance:
                continue
            tag = first_scalar(children_of(balance[0]), "id").removeprefix("DHGE_bop_")
            for branch in children_of(gate):
                if branch.key not in ("if", "else_if"):
                    continue
                checks = [children_of(c)[0] for c in get_nodes(children_of(one(children_of(branch), "limit")), "check_variable")]
                self.assertEqual({(c.op, c.value) for c in checks}, {(">", "65"), ("<", "45")})
                strong, = [c.key for c in checks if c.op == ">"]
                push = children_of(one(children_of(branch), "add_power_balance_value"))
                self.assertEqual(first_scalar(push, "id"), f"DHGE_bop_{tag}")
                found[tag, strong] = float(first_scalar(push, "value"))
        want = {}
        for tag, (_, _, side1, side2, _, _) in BLOCS.items():
            want[tag, "DHGE_fc_f1"], want[tag, "DHGE_fc_f2"] = side1 * 0.015, side2 * 0.015
        self.assertEqual(found, want)

    def test_german_focus_credits_match_their_balance_push(self):
        """A focus that strengthens the high command credits the Wehrmacht card, not the party card."""
        seen = 0
        for focus in walk_nodes(tree("common/national_focus/GER_focus.txt")):
            if focus.key != "focus" or not isinstance(focus.value, list):
                continue
            inner = list(walk_nodes(focus.value))
            blocs = {children_of(n)[0].key for n in inner if n.key == "add_to_variable"} & {"DHGE_fc_f1", "DHGE_fc_f2"}
            if not blocs:
                continue
            pushes = [float(first_scalar(children_of(n), "value")) for n in inner if n.key == "add_power_balance_value"
                      and first_scalar(children_of(n), "id") == "DHGE_bop_GER"]
            with self.subTest(focus=first_scalar(focus.value, "id")):
                self.assertTrue(pushes)
                self.assertEqual({"DHGE_fc_f1" if p > 0 else "DHGE_fc_f2" for p in pushes}, blocs)
            seen += 1
        self.assertEqual(seen, 21)

    def test_german_crisis_credits(self):
        crises = (ROOT / "common/decisions/DHGE_v470_1933_crises_decisions.txt").read_text(encoding="utf-8-sig")
        potsdam = crises[crises.index("DHGE_v470_c33_ger_potsdam_dec = {"):crises.index("DHGE_v470_c33_ger_schacht_dec = {")]
        self.assertEqual(re.findall(r"DHGE_fc_f\d", potsdam), ["DHGE_fc_f1"])


class TreatyZones(unittest.TestCase):
    def test_1933_state_files_still_carry_the_zones(self):
        states = ROOT / "history/states"
        for state in RHINELAND | {SHANGHAI}:
            path, = states.glob(f"{state}-*.txt")
            history = one(children_of(one(parse_file(path), "state")), "history")
            self.assertEqual(first_scalar(children_of(history), "set_demilitarized_zone"), "yes", path.name)

    def test_later_starts_clear_rhineland_and_shanghai_only(self):
        for name in LATER:
            with self.subTest(start=name):
                self.assertEqual(zones(name), {s: {"no"} for s in RHINELAND | {SHANGHAI}})

    def test_earlier_starts_keep_the_zones(self):
        self.assertEqual(zones("1933"), {SHANGHAI: {"yes"}})
        self.assertEqual(zones("1938"), {s: {"no"} for s in STRAITS})

    def test_same_states_as_the_remilitarisation_event(self):
        event, = [n for n in parse_file(ROOT / "events/GER_events.txt") if n.key in ("news_event", "country_event")
                  and first_scalar(children_of(n), "id") == "GER_Rhineland.6"]
        cleared = {n.key for n in walk_nodes(children_of(event)) if n.key and n.key.isdigit()
                   and get_nodes(children_of(n), "set_demilitarized_zone")}
        self.assertEqual(cleared, RHINELAND)

    def test_french_rearmament_plan_stays_out_of_later_starts(self):
        """With the zone gone, France (a German subject in 1950) would otherwise prepare war on Germany."""
        plan = one(tree("common/ai_strategy/FRA.txt"), "FRA_Germany_Took_Rhineland")
        enable = [n for n in children_of(one(children_of(plan), "enable")) if n.key == "has_start_date"]
        for name, start in STARTS.items():
            with self.subTest(start=name):
                live = all(OPS[n.op](start, day(n.value)) for n in enable)
                self.assertEqual(live, name not in LATER)


class Leticia(unittest.TestCase):
    def test_1933_front_is_untouched(self):
        self.assertEqual(self.handover("1933"), [])
        # The state file comes from the base mod, so a checkout without the frozen base has nothing more to read.
        paths = [p for r in (ROOT, REPO / "work/start_gate/base_v640") for p in (r / "history/states").glob(f"{LETICIA}-*.txt")]
        for path in paths[:1]:
            history = children_of(one(children_of(one(parse_file(path), "state")), "history"))
            self.assertEqual([first_scalar(history, k) for k in ("owner", "controller", "add_contested_owner")], ["COL", "PRU", "PRU"])

    def test_later_starts_return_it_to_colombia(self):
        for name in ("1938", *LATER):
            with self.subTest(start=name):
                self.assertEqual(self.handover(name), [((LETICIA,), "remove_contested_owner", "PRU"), (("COL",), "transfer_state", LETICIA)])

    @staticmethod
    def handover(name):
        return [(scope, n.key, n.value) for scope, n in startup_effects(name)
                if (n.key == "transfer_state" and n.value == LETICIA) or (scope and scope[-1] == LETICIA)]


class Hygiene(unittest.TestCase):
    def test_fixups_use_raw_dates_in_the_countryless_scope(self):
        actions = one(tree("common/on_actions/DHGE_v650_later_start_fixups_on_actions.txt"), "on_actions")
        self.assertEqual([h.key for h in children_of(actions)], ["on_startup"])
        gates = children_of(one(children_of(one(children_of(actions), "on_startup")), "effect"))
        self.assertEqual([[(n.key, n.op, n.value) for n in children_of(one(children_of(gate), "limit"))] for gate in gates],
                         [[("has_start_date", ">", "1945.12.31")],
                          [("has_start_date", ">", "1938.9.1"), ("has_start_date", "<", "1939.1.1")]])


if __name__ == "__main__":
    unittest.main()
