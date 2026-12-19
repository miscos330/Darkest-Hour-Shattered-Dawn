"""v6.3.0: damage_building on a randomly picked state must only pick states that have the building.

    python -X utf8 -m unittest tools/test_v630_damage_building_guard.py

The 1933 observe run (tests/runs/20261219_v630perf) logged "Failed to find building for damage effect"
at 1940.10.10.01, the same tick as "DHGE_PARTISAN_OP kind=rail_war actor=FRA": the partisan rail-war
decision picked a random enemy-controlled non-core state and damaged its infrastructure, and some states
(Spitsbergen, Jan Mayen, Saharan and outback wastes) have no infrastructure at all. Vanilla guards the
same pattern with `infrastructure > 0` (common/decisions/CHI_decisions.txt, AST.txt).

Rule checked here, statically over mod/: a damage_building without an explicit state/province, placed
inside a random_*state iterator, needs a `<type> >` guard in that iterator's limit or in an `if` limit
between the iterator and the effect. Nothing here needs the game install.

No allowances: the three exile-sabotage strikes in events/_UN_events.txt (UN_Decision.10) were the last
offenders. They guarded on industrial_complex but damaged arms_factory, and their SOV-core pick could land
on a zero-infrastructure waste (Franz Josef Land, Novaya Zemlya); both were fixed in v6.3.0 round 2.
"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))

import pdx_parser  # noqa: E402

MOD = TOOLS.parent / "mod"
RANDOM_STATE_ITER = re.compile(r"^random_(?:controlled_state|owned_state|state|neighbor_state|core_state|owned_controlled_state)$")


def _limit_guards(node: pdx_parser.Node, building: str) -> bool:
    for lim in pdx_parser.get_nodes(pdx_parser.children_of(node), "limit"):
        for sub in pdx_parser.walk_nodes(pdx_parser.children_of(lim)):
            if sub.key == building and sub.op in (">", ">="):
                return True
    return False


def _excludes_rail_sabotage(conds: list[pdx_parser.Node]) -> bool:
    for neg in pdx_parser.get_nodes(conds, "NOT"):
        for dm in pdx_parser.get_nodes(pdx_parser.children_of(neg), "has_dynamic_modifier"):
            if pdx_parser.first_scalar(pdx_parser.children_of(dm), "modifier") == "DHGE_v330_rail_sabotage_dm":
                return True
    return False


def _unguarded(nodes: list[pdx_parser.Node], path: list[pdx_parser.Node]) -> list[tuple[str, int]]:
    out: list[tuple[str, int]] = []
    for node in nodes:
        if not isinstance(node.value, list):
            continue
        if node.key == "damage_building":
            kids = pdx_parser.children_of(node)
            building = pdx_parser.strip_quotes(pdx_parser.first_scalar(kids, "type"))
            explicit = pdx_parser.get_nodes(kids, "state") or pdx_parser.get_nodes(kids, "province")
            for anc in reversed(path):
                if anc.key == "if" and _limit_guards(anc, building):
                    break
                if anc.key and RANDOM_STATE_ITER.match(anc.key):
                    if building and not explicit and not _limit_guards(anc, building):
                        out.append((building, node.line))
                    break
            continue
        out.extend(_unguarded(node.value, path + [node]))
    return out


def scan(mod: Path) -> dict[str, list[tuple[str, int]]]:
    found: dict[str, list[tuple[str, int]]] = {}
    for path in sorted(mod.rglob("*.txt")):
        text, _ = pdx_parser.read_text_lossless(path)
        if "damage_building" not in text:
            continue
        hits = _unguarded(pdx_parser.parse_text(text), [])
        if hits:
            found[path.relative_to(mod).as_posix()] = hits
    return found


class DamageBuildingGuardTest(unittest.TestCase):
    def test_parser_flags_the_v630_regression(self):
        bad = """
        d = { complete_effect = { random_enemy_country = { random_controlled_state = {
            limit = { NOT = { is_core_of = PREV } }
            damage_building = { type = infrastructure damage = 1 }
        } } } }
        """
        good = bad.replace("NOT = { is_core_of = PREV }", "NOT = { is_core_of = PREV } infrastructure > 0")
        if_guard = """
        d = { random_owned_state = { if = { limit = { arms_factory > 0 } damage_building = { type = arms_factory damage = 1 } } } }
        """
        self.assertEqual([b for b, _ in _unguarded(pdx_parser.parse_text(bad), [])], ["infrastructure"])
        self.assertEqual(_unguarded(pdx_parser.parse_text(good), []), [])
        self.assertEqual(_unguarded(pdx_parser.parse_text(if_guard), []), [])
        # The UN_Decision.10 shape: a guard on one building type does not cover damage to another.
        mismatched = if_guard.replace("arms_factory > 0", "industrial_complex > 0")
        self.assertEqual([b for b, _ in _unguarded(pdx_parser.parse_text(mismatched), [])], ["arms_factory"])

    def test_partisan_rail_war_guards_infrastructure(self):
        text, _ = pdx_parser.read_text_lossless(MOD / "common/decisions/DHGE_v330_decisions.txt")
        nodes = pdx_parser.parse_text(text)
        decision = next(n for n in pdx_parser.walk_nodes(nodes) if n.key == "DHGE_v330_partisan_rail_war")
        kids = pdx_parser.children_of(decision)
        effect = pdx_parser.get_nodes(kids, "complete_effect")[0]
        enemy = pdx_parser.get_nodes(pdx_parser.children_of(effect), "random_enemy_country")[0]
        self.assertTrue(_limit_guards(enemy, "infrastructure"), "enemy pick must have a state with infrastructure")
        state = pdx_parser.get_nodes(pdx_parser.children_of(enemy), "random_controlled_state")[0]
        self.assertTrue(_limit_guards(state, "infrastructure"), "state pick must have infrastructure")
        visible = pdx_parser.get_nodes(kids, "visible")[0]
        # visible must filter exactly like the effect, or the 25 PP is spent with no valid target.
        vis_enemy = pdx_parser.get_nodes(pdx_parser.children_of(visible), "any_enemy_country")[0]
        vis_state = pdx_parser.get_nodes(pdx_parser.children_of(vis_enemy), "any_controlled_state")[0]
        vis_kids = pdx_parser.children_of(vis_state)
        self.assertTrue(
            any(n.key == "infrastructure" and n.op == ">" for n in vis_kids),
            "visible must not offer the decision when no target state has infrastructure",
        )
        self.assertTrue(
            _excludes_rail_sabotage(vis_kids),
            "visible must skip states already under DHGE_v330_rail_sabotage_dm, as the effect does",
        )
        self.assertTrue(_excludes_rail_sabotage(pdx_parser.children_of(pdx_parser.get_nodes(pdx_parser.children_of(state), "limit")[0])))

    def test_no_unguarded_random_state_damage_building(self):
        problems = [
            f"{rel}:{line}: damage_building type={building} without a '{building} >' guard"
            for rel, hits in scan(MOD).items()
            for building, line in hits
        ]
        self.assertEqual(problems, [], "\n".join(problems))


if __name__ == "__main__":
    unittest.main()
