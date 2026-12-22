"""Poland's commercial railway offer must not decide military alignment or pay twice."""
from pathlib import Path
import unittest

from tools.pdx_parser import children_of, first_scalar, get_nodes, parse_file, walk_nodes

MOD = Path(__file__).resolve().parents[1] / 'mod'
P = 'DHGE_v660c_pol_'
F = 'DHGE_V370_POL_'


def one(n, key):
    found, = get_nodes(children_of(n), key)
    return found


class Corridor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.focus = {first_scalar(n.value, 'id'): n for n in parse_file(
            MOD / 'common/national_focus/DHGE_v370_axis_asia_focus.txt') if n.key == 'shared_focus'}
        cls.scripts = {n.key: n for folder in ('scripted_effects', 'scripted_triggers') for n in
                       parse_file(MOD / f'common/{folder}/DHGE_v660c_pol_rail.txt')}
        cat, = parse_file(MOD / 'common/decisions/DHGE_v660c_pol_rail.txt')
        cls.mission = one(cat, P + 'deadline')
        cls.send = one(one(cat, P + 'seal'), 'complete_effect')
        cls.inspect = one(one(cat, P + 'inspect'), 'complete_effect')
        reply, *_ = parse_file(MOD / 'events/DHGE_v660c_pol_rail.txt')[1:]
        cls.accept, cls.refuse = get_nodes(reply.value, 'option')
        cls.start = one(cls.focus[F + 'beck_2'], 'completion_reward')

    def setUp(self):
        self.flags = set()
        self.money = {'POL': 0, 'GER': 0}
        self.active = False
        self.days = 45
        self.war = False
        self.port = True
        self.germany = True
        self.changes = []

    def valid(self, node, country):
        k, v = node.key, node.value
        if k in self.scripts and v == 'yes':
            return self.valid(self.scripts[k], country)
        if k in ('limit', 'POL', 'GER') or k in self.scripts:
            return all(self.valid(n, country if k not in ('GER', 'POL') else k) for n in v)
        if k == 'NOT':
            test, = v
            return not self.valid(test, country)
        if k == 'check_variable':
            self.assertEqual(one(node, 'days_mission_timeout@' + P + 'deadline').op, '>')
            return self.days > int(one(node, 'days_mission_timeout@' + P + 'deadline').value)
        return {'tag': country == v, 'DHGE_act1_live': True, 'controls_state': self.port and v == '798',
                'is_subject': v == 'no', 'has_capitulated': v == 'no', 'country_exists': self.germany,
                'has_country_flag': v in self.flags, 'has_active_mission': self.active, 'has_war_with': self.war}[k]

    def run_block(self, block, country='POL'):
        for n in block.value:
            k, v = n.key, n.value
            if k in ('if', 'else_if', 'else'):
                if k != 'if' and taken:
                    continue
                taken = k == 'else' or self.valid(one(n, 'limit'), country)
                if taken:
                    self.run_block(n, country)
            elif k in self.scripts:
                self.run_block(self.scripts[k], country)
            elif k in ('POL', 'GER'):
                self.run_block(n, k)
            elif k == 'set_country_flag':
                self.flags.add(v)
            elif k == 'clr_country_flag':
                self.flags.discard(v)
            elif k in ('activate_mission', 'remove_mission'):
                self.assertEqual(v, P + 'deadline')
                self.active = k == 'activate_mission'
            elif k == 'set_temp_variable':
                self.cash = int(one(n, 'money_to_gain').value)
            elif k == 'add_money_with_tooltip_effect':
                self.money[country] += self.cash
            elif k in ('add_stability', 'add_political_power', 'country_event'):
                self.changes.append((country, k, first_scalar(v, 'id') if k == 'country_event' else v))
            elif k not in ('name', 'custom_effect_tooltip', 'ai_chance', 'limit', 'log'):
                self.fail(k)

    def test_accept_once(self):
        self.run_block(self.start)
        self.run_block(self.send)
        self.run_block(self.inspect)
        self.run_block(self.accept, 'GER')
        self.run_block(self.refuse, 'GER')
        self.run_block(one(self.mission, 'timeout_effect'))
        self.assertEqual(self.money, {'POL': 220, 'GER': 80})
        self.assertFalse(self.active)
        self.assertEqual(self.changes, [('GER', 'country_event', 'DHGE_v660c_pol.1'),
                                        ('POL', 'country_event', 'DHGE_v660c_pol.2')])

    def test_no_offer_or_late_reply(self):
        for case in ('war', 'port', 'absent', 'expired', 'refused'):
            with self.subTest(case=case):
                self.setUp()
                self.germany = case != 'absent'
                self.run_block(self.start)
                self.run_block(self.send)
                self.war = case == 'war'
                self.port = case != 'port'
                if case == 'expired':
                    self.active = False
                    self.run_block(one(self.mission, 'timeout_effect'))
                if case == 'refused':
                    self.run_block(self.refuse, 'GER')
                self.run_block(self.accept, 'GER')
                self.run_block(one(self.mission, 'cancel_effect'))
                self.assertEqual(self.money, {'POL': 80, 'GER': 0})
                self.assertEqual(('GER', 'add_political_power', '10') in self.changes, case == 'refused')

    def test_domestic_and_deadline(self):
        self.run_block(self.start)
        self.days = 2
        self.run_block(self.send)
        self.assertFalse(self.changes)
        self.run_block(self.inspect)
        self.run_block(self.send)
        self.assertEqual(self.money, {'POL': 140, 'GER': 0})
        self.assertEqual(self.changes, [('POL', 'add_stability', '0.02')])

    def test_only_last_nodes_bind_alignment(self):
        for lane, other, required in [('beck', 'intermar', 'DHGE_POL_v23_beck_continental_pact'),
                                      ('intermar', 'beck', 'DHGE_POL_v23_intermarium_bloc')]:
            last = self.focus[F + lane + '_4']
            self.assertEqual(one(one(last, 'available'), 'has_completed_focus').value, required)
            self.assertEqual(one(one(last, 'mutually_exclusive'), 'focus').value, F + other + '_4')
            for i in (1, 2, 3):
                self.assertFalse(get_nodes(self.focus[F + lane + '_' + str(i)].value, 'mutually_exclusive'))
        for i in range(1, 5):
            branch = self.focus[F + 'cop_' + str(i)]
            self.assertFalse(any('beck' in str(n.value) or 'intermar' in str(n.value) for n in walk_nodes([branch])))
