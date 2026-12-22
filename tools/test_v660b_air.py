"""Check the actual aircraft production gates, variant identities and module unlocks."""
from pathlib import Path
import unittest

from tools.pdx_parser import children_of, first_scalar, get_nodes, parse_file, walk_nodes

COMMON = Path(__file__).resolve().parents[1] / "mod/common"


def one(node, key):
    match, = get_nodes(children_of(node), key)
    return match


def field(node, key):
    return first_scalar(children_of(node), key)


class AircraftLines(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.triggers = {n.key: n for name in ("air", "htd")
                        for n in parse_file(COMMON / f"scripted_triggers/DHGE_v660b_{name}.txt")}
        effects = parse_file(COMMON / "scripted_effects/DHGE_auto_production_effects.txt")
        cls.variants, = get_nodes(effects, "DHGE_ap_auto_variants_effect")
        cls.dispatch, = get_nodes(effects, "DHGE_ap_spawn_line_dispatch")

    def ready(self, kind, tech, *, bba=True, classic=False, designs=(), flags=(), tier=0):
        def ok(n):
            key, value = n.key, n.value
            if key in self.triggers:
                return all(map(ok, children_of(self.triggers[key]))) == (value == "yes")
            if key == "OR":
                return any(map(ok, children_of(n)))
            if key == "AND":
                return all(map(ok, children_of(n)))
            if key == "NOT":
                child, = children_of(n)
                return not ok(child)
            if key == "has_dlc":
                self.assertEqual(value, '"By Blood Alone"')
                return bba
            if key == "has_game_rule":
                self.assertEqual(field(n, "option"), "DHGE_DESIGNER_CLASSIC_ONLY")
                return classic
            if key == "check_variable":
                level, = children_of(n)
                role = "ftr" if kind == "fighter" else "cas"
                self.assertEqual((level.key, level.op), (f"DHGE_ap_var_{role}_tier", "="))
                return int(level.value) == tier
            return value in {"has_tech": tech, "has_design_based_on": designs, "has_country_flag": flags}[key]
        return all(map(ok, children_of(self.triggers["DHGE_v660b_can_produce_" + kind])))

    def test_designer_requires_known_model_and_buildable_design(self):
        for kind, tech, archetype in (("fighter", "Fighter_1940", "fighter_equipment"),
                                      ("cas", "Attacker_1940", "Attacker_equipment")):
            self.assertTrue(self.ready(kind, {tech}, bba=False))
            self.assertTrue(self.ready(kind, {tech}, classic=True))
            self.assertFalse(self.ready(kind, {tech}, designs={archetype}))
            self.assertFalse(self.ready(kind, {tech}, tier=2))
            self.assertFalse(self.ready(kind, {tech}, tier=2, designs={"infantry_equipment"}))
            self.assertTrue(self.ready(kind, {tech}, tier=2, designs={archetype}))
            self.assertFalse(self.ready(kind, set(), tier=2, designs={archetype}))

    def test_gen4_paths_and_missing_engines(self):
        for kind, tech, card, archetype, tier in (
                ("cas", {"DHGE_Armored_CAS_A10_Su25_1976", "DHGE_Supersonic_CAS_1961"},
                 111, "Attacker_equipment", 3),
                ("fighter", {"DHGE_Gen4_Multirole_Fighter_1978", "Fighter_1950"},
                 107, "fighter_equipment", 7)):
            stamp = {f"DHGE_v660b_htd_built_{card}"}
            self.assertFalse(self.ready(kind, tech, flags=stamp, designs={archetype}))
            full = tech | {"DHGE_Mach2_Fighter_1958"}
            self.assertTrue(self.ready(kind, full, flags=stamp, designs={archetype}))
            self.assertTrue(self.ready(kind, full, tier=tier, designs={archetype}))
            self.assertFalse(self.ready(kind, full, flags=stamp))
        self.assertFalse(self.ready("cas", {"DHGE_Armored_CAS_A10_Su25_1976"}, bba=False))

    def test_production_identifies_real_versions(self):
        htd = parse_file(COMMON / "scripted_effects/DHGE_v240_htd_effects.txt")
        designs = {(field(n, "type"), field(n, "name")) for n in walk_nodes([self.variants, *htd])
                   if n.key == "create_equipment_variant"}
        for kind, prefix, late in (("fighter", "dhge_ftr_diy_", "dhge_fighter_equipment_1978"),
                                   ("cas", "dhge_cas_diy_", "dhge_cas_equipment_1961")):
            gate = "DHGE_v660b_can_produce_" + kind
            branch, = [n for n in children_of(self.dispatch) if n.key in ("if", "else_if")
                       and get_nodes(children_of(one(n, "limit")), gate)]
            found = set()
            for effect in walk_nodes([branch]):
                if effect.key != "add_equipment_production":
                    continue
                eq = one(effect, "equipment")
                model, name = field(eq, "type"), field(eq, "version_name")
                found.add(model)
                if "_diy_" in model:
                    self.assertTrue(model.startswith(prefix))
                    self.assertTrue(name)
                else:
                    self.assertTrue(model.lower().startswith(("fighter_equipment_", "dhge_fighter_equipment_")
                                                            if kind == "fighter" else
                                                            ("attacker_equipment_", "dhge_cas_equipment_")))
                if name:
                    self.assertIn((model, name), designs)
            self.assertIn(late, found)
            self.assertIn(prefix + ("1978" if kind == "fighter" else "1961"), found)

    def test_experience_and_tier_follow_design_check(self):
        checked = 0
        for branch in children_of(self.variants):
            costs = get_nodes(walk_nodes([branch]), "air_experience")
            if not costs:
                continue
            cost, = costs
            nodes = list(walk_nodes([branch]))
            variants = get_nodes(nodes, "create_equipment_variant")
            self.assertEqual(len(variants), 2)
            self.assertFalse(get_nodes(nodes, "mark_older_equipment_obsolete"))
            self.assertLess(variants[-1].end, cost.start)
            post, = [n for n in get_nodes(children_of(branch), "if")
                     if n.start < cost.start and cost.end < n.end]
            guards = get_nodes(walk_nodes([one(post, "limit")]), "has_design_based_on")
            expected = [field(v, "type") for v in variants]
            if "dhge_cas_equipment_1961" in expected:
                self.assertEqual([g.value for g in guards], ["Attacker_equipment", "fighter_bomber_equipment"])
            else:
                archetype = "fighter_equipment" if expected[0].startswith("dhge_ftr") else "Attacker_equipment"
                self.assertEqual([g.value for g in guards], [archetype])
            self.assertTrue(any(n.key in ("DHGE_ap_var_ftr_tier", "DHGE_ap_var_cas_tier")
                                for n in walk_nodes([post])))
            checked += 1
        self.assertEqual(checked, 10)

    def test_auto_design_requires_its_modules(self):
        unlocked = {}
        for path in (COMMON / "technologies").glob("*.txt"):
            for root in parse_file(path):
                for tech in children_of(root):
                    for group in children_of(tech):
                        if group.key in ("enable_equipments", "enable_equipment_modules"):
                            unlocked.setdefault(tech.key, set()).update(c.key for c in children_of(group))
        count = 0
        for branch in children_of(self.variants):
            if branch.key not in ("if", "else_if"):
                continue
            for design in get_nodes(walk_nodes([branch]), "create_equipment_variant"):
                model = field(design, "type")
                if not model.startswith(("dhge_cas_diy_", "dhge_ftr_diy_")):
                    continue
                count += 1
                conditions = list(walk_nodes([one(branch, "limit")]))
                for gate in list(conditions):
                    if gate.key in ("DHGE_v660b_htd_fighter_ready", "DHGE_v660b_htd_cas_ready"):
                        conditions.extend(walk_nodes(children_of(self.triggers[gate.key])))
                techs = {n.value for n in conditions if n.key == "has_tech"}
                parts = {n.value for n in children_of(one(design, "modules"))}
                self.assertFalse(({model} | parts) - set().union(*(unlocked[t] for t in techs)), model)
        self.assertEqual(count, 10)
