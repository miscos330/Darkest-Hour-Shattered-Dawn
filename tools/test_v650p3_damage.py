"""State damage at settlement must target an existing building of the same type."""
from pathlib import Path
import unittest

from tools.pdx_parser import children_of, first_scalar, get_nodes, parse_file, parse_text, walk_nodes


MOD = Path(__file__).resolve().parents[1] / "mod"


def one(parent, key):
    result, = get_nodes(children_of(parent), key)
    return result


def unguarded(nodes):
    for parent in walk_nodes(nodes):
        effects = children_of(parent)
        for damage in get_nodes(effects, "damage_building"):
            building = first_scalar(children_of(damage), "type")
            # A check under NOT, OR or another state is not sufficient.
            if not any(n.key == building and n.op == ">" and n.value == "0"
                       for limit in get_nodes(effects, "limit") for n in children_of(limit)):
                yield damage.line, building


class DamageSettlement(unittest.TestCase):
    def test_direct_type_guard(self):
        for limit in ("infrastructure > 0", "NOT = { synthetic_refinery > 0 }",
                      "OR = { synthetic_refinery > 0 infrastructure > 0 }",
                      "334 = { synthetic_refinery > 0 }"):
            script = ("672 = { if = { limit = { " + limit + " } "
                      "damage_building = { type = synthetic_refinery damage = 1.0 } } }")
            self.assertEqual(list(unguarded(parse_text(script))), [(1, "synthetic_refinery")])

    def test_damage_effects_guarded_at_execution(self):
        problems = []
        for folder in ("events", "common/decisions", "common/national_focus",
                       "common/operations", "common/scripted_effects"):
            for path in (MOD / folder).rglob("DHGE*.txt"):
                if b"damage_building" in path.read_bytes():
                    problems.extend((path.name, line, name) for line, name in unguarded(parse_file(path)))
        self.assertEqual(problems, [])

    def test_palembang_targets_are_independent(self):
        decisions = parse_file(MOD / "common/decisions/DHGE_dei_decisions.txt")
        decision, = get_nodes(walk_nodes(decisions), "DHGE_DEI_dec_execute_oilfield_scorched_earth")
        effect = one(decision, "complete_effect")
        self.assertEqual(first_scalar(children_of(effect), "add_command_power"), "35")
        self.assertEqual(first_scalar(children_of(one(effect, "country_event")), "id"), "DHGE_dei.44")
        state, = get_nodes(walk_nodes([effect]), "672")
        for oil, roads in ((0, 0), (0, 1), (1, 0), (1, 1)):
            levels = {"synthetic_refinery": oil, "infrastructure": roads}
            damaged = []
            for branch in children_of(state):
                self.assertEqual(branch.key, "if")
                gate, = children_of(one(branch, "limit"))
                damage = one(branch, "damage_building")
                self.assertEqual(first_scalar(children_of(damage), "damage"), "1.0")
                if levels[gate.key] > int(gate.value):
                    damaged.append(first_scalar(children_of(damage), "type"))
            self.assertCountEqual(damaged, [building for building in levels if levels[building]])

    def test_landmark_cleanup_outside_damage_guard(self):
        decisions = parse_file(MOD / "common/decisions/DHGE_v270_landmarks_decisions.txt")
        sabotage, = get_nodes(walk_nodes(decisions), "DHGE_v270_landmark_sabotage")
        removal = one(sabotage, "remove_effect")
        cleanup = one(one(removal, "hidden_effect"), "FROM")
        self.assertEqual(first_scalar(children_of(cleanup), "clr_state_flag"), "DHGE_v270_lm_work_in_progress")
        self.assertTrue(get_nodes(walk_nodes([cleanup]), "set_state_flag"))
