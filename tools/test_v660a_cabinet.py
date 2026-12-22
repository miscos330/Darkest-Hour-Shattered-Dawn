"""Cabinet benefit composition and delayed settlement, read from live Clausewitz scripts."""
from pathlib import Path
import unittest

from tools.pdx_parser import children_of, first_scalar, get_nodes, parse_file, walk_nodes

MOD = Path(__file__).resolve().parents[1] / "mod"
RECALC = "DHGE_v660_cab_recalculate_effect"
POLICY = "DHGE_v660_cab_policy"
TIER = "DHGE_v320_cab_tier"
FOCUS = "DHGE_v660_cab_focus_ic"
FACTIONS = "DHGE_v470_fc_initialized"


def one(node, key):
    match, = get_nodes(children_of(node), key)
    return match


def event_options(group, number):
    event_id = f"DHGE_v{group}_ev.{number}"
    event, = (n for n in parse_file(MOD / f"events/DHGE_v{group}_events.txt")
              if first_scalar(children_of(n), "id") == event_id)
    return get_nodes(children_of(event), "option")


def apply_cabinet(block, state):
    """Replay just this effect's arithmetic. Reject unknown operations."""
    taken = False
    for n in children_of(block):
        if n.key in ("if", "else_if"):
            if n.key == "else_if" and taken:
                continue
            limit, = children_of(one(n, "limit"))
            if get_nodes(children_of(limit), "has_dynamic_modifier"):
                continue
            if limit.key == "NOT":
                taken = one(limit, "has_variable").value not in state
            elif limit.key in ("has_country_flag", "has_variable"):
                taken = limit.value in state
            elif limit.key == "check_variable":
                expr, = children_of(limit)
                assert expr.op in ("=", ">")
                value = state.get(expr.key, 0)
                taken = value == float(expr.value) if expr.op == "=" else value > float(expr.value)
            else:
                raise AssertionError(limit)
            if taken:
                apply_cabinet(n, state)
        elif n.key == "clamp_temp_variable":
            key = one(n, "var").value
            state[key] = max(float(one(n, "min").value), min(float(one(n, "max").value), state[key]))
        elif n.key not in ("limit", "add_dynamic_modifier", "else"):
            field, = children_of(n)
            k, v = field.key, field.value
            x = state[v] if v in state else float(v)
            if n.key in ("set_variable", "set_temp_variable"):
                state[k] = x
            elif n.key in ("multiply_variable", "multiply_temp_variable"):
                state[k] *= x
            elif n.key == "subtract_from_temp_variable":
                state[k] -= x
            elif n.key == "add_to_variable":
                state[k] += x
            else:
                raise AssertionError(n.key)


class Cabinet(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = MOD / "common/scripted_effects"
        cls.effects = {n.key: n for n in parse_file(path / "DHGE_v680_polfin_effects.txt")}
        cls.sync, = get_nodes(parse_file(path / "DHGE_v470_faction_card_effects.txt"), "DHGE_v470_fc_sync_modifier_effect")

    def test_recalculation(self):
        state = {TIER: 1}
        for avg, tier, policy, focus, expected in [
            (None, 1, 0, 0, (.03, 0, .025, .04, .015)),
            (55, 1, 0, 0, (.03, 0, .025, .04, .015)),
            (65, 1, 0, 0, (.05, .014, .037, .056, .022)),
            (65, 2, 1, .03, (.08, -.006, .122, .096, .037)),
            (65, 2, 2, .03, (.12, .044, .082, .096, .037)),
            (55, 3, 3, .07, (.09, 0, .145, .16, .07)),
        ]:
            if avg is not None:
                state.update({FACTIONS: 1, "DHGE_fc_avg": avg, POLICY: policy, TIER: tier, FOCUS: focus})
            for _ in range(2):
                apply_cabinet(self.effects[RECALC], state)
                for key, val in zip(("pp", "stab", "ic", "cp", "res"), expected):
                    self.assertAlmostEqual(state["DHGE_v320_cab_" + key], val, msg=(avg, tier, policy, key))

    def test_sources(self):
        promote = self.effects["DHGE_v680_pol_cab_promote_effect"]
        self.assertEqual(one(one(promote, "add_to_variable"), TIER).value, "1")
        self.assertEqual(one(promote, RECALC).value, "yes")
        self.assertEqual([n.value for n in walk_nodes([self.sync]) if n.key == RECALC], ["yes"])
        self.assertFalse(any(n.key and n.key.startswith("DHGE_v320_cab_") for n in walk_nodes([self.sync])))
        ger = parse_file(MOD / "common/national_focus/GER_focus.txt")
        self.assertEqual(sorted(n.value for n in walk_nodes(ger) if n.key == FOCUS), ["0.03", "0.04"])
        self.assertEqual(sum(n.key == RECALC for n in walk_nodes(ger)), 2)
        for i, option in enumerate(event_options(320, 10), 1):
            self.assertEqual([n.value for n in walk_nodes([option]) if n.key == POLICY], [str(i)])
            self.assertEqual([n.value for n in walk_nodes([option]) if n.key == RECALC], ["yes"])

    def test_paid_choices(self):
        gui = parse_file(MOD / "common/scripted_guis/DHGE_v680_polfin_gui.txt")
        for hub, option, prepaid, extra in (
            ("coalition", event_options(330, 3)[0], 40, 45),
            ("charter", event_options(320, 10)[2], 50, 25),
        ):
            key = f"DHGE_v680_pol_cab_{hub}"
            click, = [n for n in walk_nodes(gui) if n.key == key + "_btn_click"]
            self.assertEqual(one(one(click, "if"), "add_political_power").value, str(-prepaid))
            paid = one(option, "if")
            for gate in (one(option, "trigger"), one(paid, "limit")):
                check = one(gate, "has_political_power")
                self.assertEqual(check.op, ">")
                self.assertEqual([v for v in (0, extra - 1, extra) if v > float(check.value)], [extra])
            self.assertEqual(one(paid, "add_political_power").value, str(-extra))
            stale = one(option, "else_if")
            self.assertEqual(one(one(stale, "limit"), "has_country_flag").value, key + "_cd")
            self.assertEqual(one(stale, "clr_country_flag").value, key + "_cd")
            self.assertEqual(one(stale, "add_political_power").value, str(prepaid))
        narrow = event_options(330, 3)[1]
        self.assertEqual(one(narrow, "add_political_power").value, "40")
        self.assertEqual(one(narrow, "add_stability").value, "-0.02")
        self.assertEqual(one(narrow, "add_war_support").value, "0.03")
