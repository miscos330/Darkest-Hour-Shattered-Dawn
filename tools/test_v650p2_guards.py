"""Regression for repeated Prussian Guard recruitment after a template is lost."""
import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
from pdx_parser import children_of, first_scalar, get_nodes, parse_file, parse_text


TEMPLATE = "Preussische Garde-Division"


def block(nodes, key):
    node, = get_nodes(nodes, key)
    return children_of(node)


class PrussianGuards(unittest.TestCase):
    def setUp(self):
        file = TOOLS.parent / "mod/common/scripted_effects/DHGE_mil_effects.txt"
        self.effect = block(parse_file(file), "DHGE_mil_spawn_guards_effect")
        init, deploy = get_nodes(self.effect, "if")
        self.init = children_of(init)
        self.deploy = children_of(deploy)

    def test_live_template_checked_before_creation_and_deployment(self):
        # A one-shot flag survives a rename or deletion of this unlocked template.
        missing = block(block(self.init, "limit"), "NOT")
        self.assertEqual(first_scalar(missing, "has_template"), TEMPLATE)
        self.assertFalse(get_nodes(missing, "has_country_flag"))
        ready = block(self.deploy, "limit")
        self.assertEqual(first_scalar(ready, "has_template"), TEMPLATE)
        self.assertEqual(first_scalar(block(ready, "1057"), "is_owned_and_controlled_by"), "ROOT")

    def test_same_template_both_named_divisions(self):
        template = block(self.init, "division_template")
        self.assertEqual(first_scalar(template, "name"), TEMPLATE)
        self.assertEqual(first_scalar(template, "is_locked"), "no")
        regiments = block(template, "regiments")
        self.assertEqual([unit.key for unit in regiments], ["infantry"] * 6 + ["artillery_battalion"] * 2)
        units = get_nodes(block(self.deploy, "1057"), "create_unit")
        self.assertEqual(len(units), 2)
        for n, unit in enumerate(units, 1):
            self.assertEqual(first_scalar(children_of(unit), "owner"), "ROOT")
            payload = first_scalar(children_of(unit), "division")
            division = parse_text(payload.replace(r'\"', '"'))
            self.assertEqual(first_scalar(division, "division_template"), TEMPLATE)
            self.assertEqual(first_scalar(division, "name"), f"{n}. {TEMPLATE}")
            self.assertEqual(first_scalar(division, "start_experience_factor"), "0.45")


if __name__ == "__main__":
    unittest.main()
