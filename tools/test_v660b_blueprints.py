"""Fourth-generation historical designs: source unlocks, mount types and charging gates."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

from tools import build_v600_gen4_tech_doctrines as gen
from tools.pdx_parser import children_of, first_scalar, get_nodes, parse_file, walk_nodes


MOD = Path(__file__).resolve().parents[1] / 'mod'
EFFECTS = 'common/scripted_effects/DHGE_v240_htd_effects.txt'
GUI = 'common/scripted_guis/DHGE_htd_presets_gui.txt'
LOC = 'common/scripted_localisation/DHGE_v240_htd_loc.txt'


def one(n, key):
    result, = get_nodes(children_of(n), key)
    return result


def scalar(n, key):
    return first_scalar(children_of(n), key)


def definitions(folder):
    return {n.key: n for f in (MOD / 'common' / folder).glob('*.txt')
            for block in parse_file(f) for n in children_of(block)}


class Blueprints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.eq = definitions('units/equipment')
        cls.modules = definitions('units/equipment/modules')
        cls.grants = {}
        for tech, node in definitions('technologies').items():
            for field in children_of(node):
                if field.key in ('enable_equipment_modules', 'enable_equipments'):
                    for asset in children_of(field):
                        cls.grants[asset.key] = tech
        cls.gates = {n.key: n for n in parse_file(MOD / 'common/scripted_triggers/DHGE_v660b_htd.txt')}
        apply, = get_nodes(parse_file(MOD / EFFECTS), 'DHGE_htd_apply_preset_effect')
        cls.branches = {int(scalar(one(one(n, 'limit'), 'check_variable'), 'DHGE_htd_target_id')): n
                        for n in get_nodes(children_of(apply), 'else_if')}

    def test_regenerate_and_localize(self):
        with TemporaryDirectory() as folder, patch.object(gen, 'MOD', Path(folder)):
            for rel in (GUI, LOC, EFFECTS):
                dest = gen.MOD / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes((MOD / rel).read_bytes())
            en, cn = {}, {}
            gen.patch_htd_103_114(en, cn)
            for rel in (GUI, LOC, EFFECTS):
                self.assertEqual((MOD / rel).read_bytes(), (gen.MOD / rel).read_bytes(), rel)
            for lang, mapping in (('english', en), ('simp_chinese', cn)):
                loc = (MOD / f'localisation/{lang}/DHGE_v600_gen4_l_{lang}.yml').read_text('utf-8-sig')
                for k, v in mapping.items():
                    self.assertIn(f' {k}:0 "{v}"', loc)

    def test_slots_and_unlocked_components(self):
        for pid in range(103, 115):
            with self.subTest(pid=pid):
                action = self.branches[pid]
                key, = [n.key for n in children_of(one(action, 'limit')) if n.key.endswith('_can_apply')]
                ready = self.gates[key.replace('_can_apply', '_ready')]
                techs = {n.value for n in walk_nodes([ready]) if n.key == 'has_tech'}
                for design in get_nodes(walk_nodes([action]), 'create_equipment_variant'):
                    name = scalar(design, 'type')
                    self.assertIn(self.grants[name], techs)
                    eq = self.eq[name]
                    if get_nodes(children_of(design), 'upgrades'):
                        chassis = self.eq[scalar(eq, 'archetype')]
                        permitted = {n.key for n in children_of(one(chassis, 'upgrades'))}
                        self.assertTrue({n.key for n in children_of(one(design, 'upgrades'))} <= permitted)
                        continue
                    while not children_of(one(eq, 'module_slots')):
                        eq = self.eq[scalar(eq, 'parent')]
                    mounts = {n.key: n for n in children_of(one(eq, 'module_slots'))}
                    fitted = children_of(one(design, 'modules'))
                    self.assertTrue({k for k, v in mounts.items() if scalar(v, 'required') == 'yes'}
                                    <= {n.key for n in fitted})
                    for n in fitted:
                        slot = mounts[n.key]
                        if isinstance(slot.value, str):
                            slot = mounts[slot.value]
                        self.assertIn(self.grants[n.value], techs)
                        self.assertIn(scalar(self.modules[n.value], 'category'),
                                      [x.key for x in children_of(one(slot, 'allowed_module_categories'))])

    def test_click_and_status_match_effect(self):
        buttons, = get_nodes(walk_nodes(parse_file(MOD / GUI)), 'DHGE_htd_apply_btn_click_enabled')
        status, = [n for n in parse_file(MOD / LOC) if scalar(n, 'name') == 'DHGE_GetHtdPresetStatus']
        for pid in range(103, 115):
            with self.subTest(pid=pid):
                branch = self.branches[pid]
                cond = one(branch, 'limit')
                flag = f'DHGE_v660b_htd_built_{pid}'
                gate, = [n.key for n in children_of(cond) if n.key.endswith('_can_apply')]
                button, = [n for n in children_of(one(buttons, 'OR'))
                           if scalar(one(n, 'check_variable'), 'v') == str(pid)]
                for condition in (button, cond):
                    self.assertEqual(scalar(condition, gate), 'yes')
                    self.assertEqual(scalar(one(condition, 'NOT'), 'has_country_flag'), flag)
                labels = [n for n in get_nodes(children_of(status), 'text')
                          if any(s.key == 'v' and s.value == str(pid) for s in walk_nodes([n]))]
                self.assertEqual(scalar(labels[0], 'localization_key'), 'DHGE_HTD_BUILT')
                self.assertEqual(scalar(one(labels[0], 'trigger'), 'has_country_flag'), flag)
                self.assertEqual(scalar(one(labels[-2], 'trigger'), gate), 'yes')
                self.assertEqual(scalar(one(labels[-1], 'trigger'), gate.replace('_can_apply', '_ready')), 'yes')
                paid = children_of(branch)[-1]
                self.assertEqual(scalar(paid, 'set_country_flag'), flag)
                self.assertTrue(get_nodes(walk_nodes([one(paid, 'limit')]), 'has_design_based_on'))
                xp, = [n for n in walk_nodes([branch]) if n.key.endswith('_experience')]
                self.assertEqual(xp.value, '-5')
                self.assertIn(xp, children_of(paid))
                self.assertLess(max(n.start for n in walk_nodes([branch])
                                    if n.key == 'create_equipment_variant'), paid.start)
                check, = get_nodes(walk_nodes([self.gates[gate]]), 'has_' + xp.key)
                self.assertEqual((check.op, check.value), ('<', '5'))

    def test_cas_modes(self):
        branch = self.branches[111]
        create, fixed = get_nodes(walk_nodes([branch]), 'create_equipment_variant')
        self.assertEqual(scalar(create, 'type'), 'dhge_cas_diy_1961')
        self.assertEqual(scalar(fixed, 'type'), 'dhge_cas_equipment_1961')
        self.assertEqual(scalar(one(create, 'modules'), 'fixed_main_weapon_slot'), 'dhge_air_30mm_gatling_pod_1976')
        self.assertEqual(scalar(one(create, 'modules'), 'fixed_auxiliary_weapon_slot_1'), 'dhge_air_agm_maverick_1976')
        for design in (create, fixed):
            chassis = self.eq[scalar(self.eq[scalar(design, 'type')], 'archetype')]
            self.assertIn('cas', [v.key for v in children_of(one(chassis, 'allow_mission_type'))])
        ready = self.gates['DHGE_v660b_htd_cas_ready']
        self.assertEqual([n.value for n in get_nodes(children_of(ready), 'has_tech')],
                         ['DHGE_Armored_CAS_A10_Su25_1976', 'DHGE_Supersonic_CAS_1961'])
        self.assertEqual(scalar(one(ready, 'OR'), 'DHGE_v660b_htd_plane_designer'), 'no')
        self.assertEqual(scalar(one(ready, 'OR'), 'has_tech'), 'DHGE_Mach2_Fighter_1958')
