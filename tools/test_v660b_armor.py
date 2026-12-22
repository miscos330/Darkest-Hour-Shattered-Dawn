"""Check actual armor line requests and their production-ready design sources."""
from pathlib import Path
import unittest

from tools.pdx_parser import children_of, first_scalar, get_nodes, parse_file, walk_nodes


COMMON = Path(__file__).resolve().parents[1] / "mod/common"
PRODUCTION = COMMON / "scripted_effects/DHGE_auto_production_effects.txt"


def one(node, key):
    item, = get_nodes(children_of(node), key)
    return item


def scalar(node, key):
    return first_scalar(children_of(node), key)


def matches(node, techs, flags, tier, designer, designs):
    def check(n):
        key, value = n.key, n.value
        if key in ("AND", "OR", "NOT", "limit") or n is node:
            result = (any if key == "OR" else all)(check(c) for c in value)
            return not result if key == "NOT" else result
        if key == "has_tech":
            return value in techs
        if key == "has_design_based_on":
            return value in designs
        if key == "has_country_flag":
            return value in flags
        if key == "check_variable":
            return tier == int(one(n, "DHGE_ap_var_mt_tier").value)
        if key == "DHGE_v660b_htd_tank_designer":
            return designer == (value == "yes")
        return matches(TRIGGERS[key], techs, flags, tier, designer, designs) == (value == "yes")

    return check(node)


TRIGGERS = {
    n.key: n for src in ("armor", "htd")
    for n in parse_file(COMMON / f"scripted_triggers/DHGE_v660b_{src}.txt")
}


class ArmorProduction(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scripts = {n.key: n for n in parse_file(PRODUCTION)}
        cls.dispatch = scripts["DHGE_ap_spawn_line_dispatch"]
        cls.variants = scripts["DHGE_ap_auto_variants_effect"]
        cls.cards = parse_file(COMMON / "scripted_effects/DHGE_v240_htd_effects.txt")

    def test_mode_and_model_guards(self):
        for kind, tech, number in (("light", "Light_Tank_1936", 35), ("medium", "DHGE_Gen4_MBT_1978", 103)):
            gate = TRIGGERS[f"DHGE_v660b_can_produce_{kind}_tank"]
            techs = {tech}
            self.assertTrue(matches(gate, techs, set(), 0, False, set()))
            self.assertFalse(matches(gate, set(), set(), 0, False, set()))
            designs = {kind + "_armor_equipment"}
            flags = {f"DHGE_v660b_htd_built_{number}"}
            if kind == "medium":
                self.assertFalse(matches(gate, techs, flags, 0, True, designs))
                techs.update(("DHGE_Composite_Armor_Autoloader_1964", "DHGE_MBT_Gen3_1961", "DHGE_MBT_Composite_1967"))
            self.assertFalse(matches(gate, techs, set(), 0, True, designs))
            self.assertFalse(matches(gate, techs, flags, 0, True, set()))
            self.assertTrue(matches(gate, techs, flags, 0, True, designs))
            if kind == "medium":
                self.assertTrue(matches(gate, techs, set(), 9, True, designs))

    def test_requests_reference_real_designs(self):
        def versions(nodes):
            return {(scalar(n, "type"), scalar(n, "name")) for n in walk_nodes(nodes)
                    if n.key == "create_equipment_variant"}
        known = versions(self.cards) | versions([self.variants])
        named = set()
        for kind, code in (("light", "lt"), ("medium", "mt")):
            gate = f"DHGE_v660b_can_produce_{kind}_tank"
            branch, = [n for n in children_of(self.dispatch)
                       if n.key in ("if", "else_if") and scalar(one(n, "limit"), gate) == "yes"]
            for n in get_nodes(walk_nodes([branch]), "add_equipment_production"):
                equipment = one(n, "equipment")
                model, name = scalar(equipment, "type"), scalar(equipment, "version_name")
                if "_diy_" in model:
                    self.assertTrue(model.startswith(f"dhge_{code}_diy_"), model)
                    self.assertTrue(name)
                if name:
                    self.assertIn((model, name), known)
                    named.add((model, name))
        self.assertIn(("dhge_lt_diy_1939", "LT vz. 38"), named)
        self.assertIn(("dhge_mt_diy_1978", "M1 Abrams (1978)"), named)
        self.assertIn(("dhge_mt_diy_1978", "1978型第四代主战坦克"), named)

    def test_automatic_designs_require_unlocked_chassis_and_modules(self):
        unlocks = {}
        for f in ("LAND_Armor", "DHGE_v600_gen4_techs"):
            for tech in children_of(parse_file(COMMON / f"technologies/{f}.txt")[0]):
                for group in children_of(tech):
                    if group.key in ("enable_equipments", "enable_equipment_modules"):
                        for item in children_of(group):
                            unlocks.setdefault(item.key, set()).add(tech.key)
        seen = set()
        for branch in children_of(self.variants):
            if branch.key not in ("if", "else_if"):
                continue
            models = [e for e in get_nodes(walk_nodes([branch]), "create_equipment_variant")
                      if scalar(e, "type").startswith("dhge_mt_diy_")]
            for design in models:
                seen.add(scalar(design, "type"))
                limit = one(branch, "limit")
                techs = {e.value for e in walk_nodes([limit]) if e.key == "has_tech"}
                if scalar(limit, "DHGE_v660b_htd_tank_ready") == "yes":
                    techs.update(e.value for e in walk_nodes([TRIGGERS["DHGE_v660b_htd_tank_ready"]])
                                 if e.key == "has_tech")
                modules = children_of(one(design, "modules"))
                for item in [scalar(design, "type"), *(m.value for m in modules)]:
                    self.assertTrue(unlocks[item] & techs, (item, design.line))
                self.assertFalse(get_nodes(walk_nodes([branch]), "mark_older_equipment_obsolete"))
                after, = [n for n in get_nodes(children_of(branch), "if")
                          if scalar(one(n, "limit"), "has_design_based_on") == "medium_armor_equipment"]
                self.assertGreater(after.start, design.end)
                self.assertEqual(len(get_nodes(walk_nodes([after]), "army_experience")), 1)
                self.assertEqual(len(get_nodes(walk_nodes([branch]), "army_experience")), 1)
        self.assertEqual(len(seen), 9)
