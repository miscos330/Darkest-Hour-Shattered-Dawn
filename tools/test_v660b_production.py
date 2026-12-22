"""Replay actual land and air order branches. Stop at the engine's production command."""
from collections import defaultdict
import operator
from pathlib import Path
import unittest

from tools.pdx_parser import children_of, first_scalar, get_nodes, parse_file, strip_quotes, walk_nodes

MOD = Path(__file__).resolve().parents[1] / 'mod'
AP = 'DHGE_ap_'
B = 'DHGE_v660b_'
MILS = 'num_of_available_military_factories'


def one(n, key):
    node, = get_nodes(children_of(n), key)
    return node


class Orders(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.effects = {n.key: n for n in parse_file(MOD / 'common/scripted_effects/DHGE_auto_production_effects.txt')}
        cls.triggers = {n.key: n for f in (MOD / 'common/scripted_triggers').glob('DHGE_v660b_*.txt')
                        for n in parse_file(f)}
        cls.gui = parse_file(MOD / 'common/scripted_guis/DHGE_auto_hub_gui.txt')

    def setUp(self):
        self.v = defaultdict(int, DHGE_ap_enabled=1, DHGE_ap_auto_lines=1, num_of_available_military_factories=20)
        self.tech, self.flags, self.dlc, self.designs = set(), set(), set(), set()
        self.orders = []
        self.classic = False

    def number(self, value):
        return float(value) if value.lstrip('-').replace('.', '').isdigit() else self.v[value]

    def match(self, n):
        k, x = n.key, n.value
        if k in ('limit', 'AND') or (k in self.triggers and isinstance(x, list)):
            return all(self.match(c) for c in x)
        if k == 'OR':
            return any(self.match(c) for c in x)
        if k == 'NOT':
            child, = x
            return not self.match(child)
        if k in self.triggers:
            return self.match(self.triggers[k]) == (x == 'yes')
        if k in ('has_tech', 'has_country_flag', 'has_dlc', 'has_design_based_on'):
            return strip_quotes(x) in {'has_tech': self.tech, 'has_country_flag': self.flags,
                                       'has_dlc': self.dlc, 'has_design_based_on': self.designs}[k]
        if k == 'has_game_rule':
            self.assertEqual(one(n, 'option').value, 'DHGE_DESIGNER_CLASSIC_ONLY')
            return self.classic
        if k == 'check_variable' and get_nodes(x, 'var'):
            self.assertEqual(one(n, 'compare').value, 'less_than_or_equals')
            return self.v[one(n, 'var').value] <= self.number(one(n, 'value').value)
        if k in ('check_variable', 'has_equipment'):
            n, = x
        return {'=': operator.eq, '<': operator.lt, '>': operator.gt}[n.op](self.v[n.key], self.number(n.value))

    def apply(self, node):
        taken = False
        for n in children_of(node):
            k = n.key
            if k in ('limit', 'log', AP + 'sync_dockyards_effect', AP + 'sync_economy_modifier_effect'):
                continue
            if k in ('if', 'else_if', 'else'):
                if k != 'if' and taken:
                    continue
                taken = k == 'else' or self.match(one(n, 'limit'))
                if taken:
                    self.apply(n)
            elif k == 'while_loop_effect':
                for _ in range(4):
                    if not self.match(one(n, 'limit')):
                        break
                    self.apply(n)
                else:
                    self.fail('Unbounded military sweep')
            elif k in self.effects:
                self.apply(self.effects[k])
            elif k == 'set_country_flag':
                self.flags.add(one(n, 'flag').value if isinstance(n.value, list) else n.value)
            elif k == 'add_equipment_production':
                eq = children_of(one(n, 'equipment'))
                self.orders.append((first_scalar(eq, 'type'), first_scalar(eq, 'version_name'),
                                    int(one(n, 'requested_factories').value)))
            elif k == 'clamp_temp_variable':
                key = one(n, 'var').value
                self.v[key] = min(self.number(one(n, 'max').value), max(self.v[key], self.number(one(n, 'min').value)))
            else:
                self.assertIn(k, ('add_to_variable', 'add_to_temp_variable', 'subtract_from_variable',
                                  'subtract_from_temp_variable', 'set_variable', 'set_temp_variable'))
                value, = children_of(n)
                qty = self.number(value.value)
                if k.startswith('set_'):
                    self.v[value.key] = qty
                else:
                    self.v[value.key] += -qty if k.startswith('subtract') else qty

    def sweep(self, demand):
        self.v[AP + 'pick'] = 0
        self.v['DHGE_sig_top_deficit_cat'] = demand
        self.apply(self.effects[AP + 'weekly_idle_sweep_effect'])
        self.assertEqual(self.v[AP + 'requested_mils'], sum(o[2] for o in self.orders))
        self.assertEqual(self.v[AP + 'lines_spawned_total'], len(self.orders))
        self.assertEqual(self.v['DHGE_sig_top_deficit_cat'], demand)

    def click(self, kind):
        name = B + kind + '_btn_click'
        nodes = list(walk_nodes(self.gui))
        action, = get_nodes(nodes, name)
        enabled, = get_nodes(nodes, name + '_enabled')
        self.assertEqual(children_of(enabled)[0].key, children_of(one(one(action, 'if'), 'limit'))[0].key)
        self.apply(action)

    def test_no_model_no_accounting_and_retry(self):
        self.sweep(11)
        self.assertEqual(self.orders, [])
        self.assertFalse(self.flags)
        self.assertEqual(self.v[AP + 'retool_weeks'], 0)
        self.tech.add('Small_Arms_1916')
        self.sweep(11)
        self.assertEqual(self.orders, [('Small_Arms_equipment_1916', None, 1)])
        self.assertEqual(self.v[AP + 'ver_11'], 0)
        self.assertEqual(self.v[AP + 'ver_1'], 1)
        self.assertEqual(self.v[AP + 'last_cat'], 1)

    def test_delta_growth_caps_and_recovery(self):
        self.tech.update(('Fighter_1940', 'APC_1941', 'Artillery_1942'))
        self.sweep(8)
        self.v[MILS] = 35
        self.sweep(11)
        self.assertEqual(len(self.orders), 1)
        self.flags.remove(AP + 'requested_this_week')
        self.sweep(11)
        self.assertEqual([o[2] for o in self.orders], [1, 10, 5])
        self.assertEqual(self.v[AP + 'last_known_mils'], 35)
        self.flags.remove(AP + 'requested_this_week')
        for qty in (0, 12, 35):
            self.v[MILS] = qty
            self.sweep(4)
        self.assertEqual(len(self.orders), 3)
        self.v[MILS] = 38
        self.sweep(4)
        self.assertEqual(self.orders[-1], ('Artillery_equipment_1942', None, 3))

    def test_unfilled_growth_and_bounded_loop(self):
        self.tech.add('APC_1941')
        self.sweep(8)
        self.flags.remove(AP + 'requested_this_week')
        self.v[MILS] = 55
        self.sweep(8)
        self.assertEqual(self.v[AP + 'last_known_mils'], 25)
        self.assertEqual(self.v[AP + 'delta_mils'], 30)
        self.flags.remove(AP + 'requested_this_week')
        self.tech.update(('Small_Arms_1916', 'Heavy_Weapons_1916', 'Fighter_1940', 'Artillery_1942'))
        self.sweep(11)
        self.assertEqual(len(self.orders), 5)
        self.assertEqual(self.v[AP + 'delta_mils'], 5)

    def test_armor_categories_and_train(self):
        for cat,tech,model in [(8,'DHGE_IFV_Doctrine_1961','dhge_ifv_equipment_1961'),
                               (9,'Light_Tank_1939','Light_Tank_equipment_1939'),
                               (10,'DHGE_Gen4_MBT_1978','dhge_mbt_equipment_1978'),
                               (13,'DHGE_Attack_Heli_Gen3_1976','dhge_attack_heli_equipment_1976'),
                               (14,'Train_1910','Train_equipment_1')]:
            self.setUp()
            self.tech.add(tech)
            self.sweep(11)
            self.assertEqual(self.orders, [(model,None,1)])
            self.assertEqual(self.v[AP + 'last_cat'], cat)

    def test_classic_and_designer_111(self):
        self.dlc.add('By Blood Alone')
        self.tech.update(('DHGE_Armored_CAS_A10_Su25_1976', 'DHGE_Supersonic_CAS_1961', 'DHGE_Mach2_Fighter_1958'))
        self.flags.add(B + 'htd_built_111')
        self.click('cas')
        self.assertEqual(self.orders, [])
        self.designs.add('Attacker_equipment')
        self.click('cas')
        self.click('cas')
        self.assertEqual(self.orders, [('dhge_cas_diy_1961', 'A-10A Thunderbolt II (1976)', 1)])
        self.classic = True
        self.designs.add('fighter_bomber_equipment')
        self.flags.remove(AP + 'requested_this_week')
        self.click('cas')
        self.assertEqual(self.orders[-1], ('dhge_cas_equipment_1961','A-10A Thunderbolt II (1976)',1))

    def test_trial_and_auto_switches(self):
        self.tech.add('Fighter_1940')
        self.v[AP + 'enabled'] = 0
        self.click('fighter')
        self.v[AP + 'enabled'] = 1
        self.v[MILS] = 0
        self.click('fighter')
        self.v[AP + 'auto_lines'] = 0
        self.v[MILS] = 10
        self.sweep(11)
        self.assertFalse(self.orders)
        self.click('fighter')
        self.assertEqual(self.orders, [('Fighter_equipment_1940',None,1)])
        self.assertEqual(self.v[AP + 'last_request'], 1)
        self.assertEqual(self.v[AP + 'requested_mils'], 1)
