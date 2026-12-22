"""Validate the actual two-level endonym dispatch, including unlisted state IDs."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pdx_parser import children_of, first_scalar, get_nodes, parse_file, walk_nodes


COMMON = Path(__file__).resolve().parents[1] / "mod/common"


def choose(branches, variable, state):
    for i, branch in enumerate(branches, 1):
        body = children_of(branch)
        if branch.key == "else":
            return body, i - 1
        limit, = get_nodes(body, "limit")
        check, = children_of(limit)
        assert check.key == "check_variable"
        value, = children_of(check)
        assert value.key == variable and value.op == "<"
        if state < int(value.value):
            return body[1:], i
    return [], len(branches)


class EndonymDispatch(unittest.TestCase):
    def test_state_ranges(self):
        for version, suffix, count, vp_count in (("260", "", 160, 217), ("280", "_v2", 67, 76)):
            prefix = f"DHGE_v{version}_"
            file = prefix + "endonyms" + suffix
            entry = prefix + "apply_state_endonyms" + suffix
            hooks = parse_file(COMMON / "on_actions" / (file + "_on_actions.txt"))
            self.assertEqual([n.key for n in children_of(hooks[0])], ["on_state_control_changed"])
            scope, = [n for n in walk_nodes(hooks) if n.key == "FROM.FROM"]
            self.assertEqual(first_scalar(children_of(scope), entry), "yes")

            effects = parse_file(COMMON / "scripted_effects" / (file + "_effects.txt"))
            root, = get_nodes(effects, entry)
            setter, *halves = children_of(root)
            variable = prefix + "endo_state_id"
            self.assertEqual(setter.key, "set_temp_variable")
            self.assertEqual(first_scalar(children_of(setter), variable), "THIS.id")
            self.assertEqual([n.key for n in halves], ["if", "else_if"])

            groups, states, provinces = {}, {}, set()
            for effect in effects:
                if not effect.key.startswith(prefix + "endo_states_"):
                    continue
                ids = []
                for branch in children_of(effect):
                    self.assertEqual(branch.key, "else_if" if ids else "if")
                    limit, = get_nodes(children_of(branch), "limit")
                    state = int(first_scalar(children_of(limit), "state"))
                    self.assertNotIn(state, states)
                    states[state] = effect.key
                    ids.append(state)
                    self.assertEqual(first_scalar(children_of(branch), prefix + "classify_controller"), "yes")
                    for cmd in walk_nodes(children_of(branch)):
                        if cmd.key == "set_province_name":
                            provinces.add(int(first_scalar(children_of(cmd), "id")))
                groups[effect.key] = ids
            self.assertEqual((len(states), len(provinces)), (count, vp_count))
            self.assertFalse({3151, 3529} & provinces)
            for state in [*range(0, max(states) + 2), 10000]:
                half, outer = choose(halves, variable, state)
                call, inner = choose(half, variable, state)
                group = None
                if call:
                    cmd, = call
                    self.assertEqual(cmd.value, "yes")
                    group = cmd.key
                ids = groups[group] if group else []
                self.assertEqual(group if state in ids else None, states.get(state), (version, state))
                self.assertLessEqual(outer + inner + len(ids), 21)
