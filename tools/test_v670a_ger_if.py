"""Comprehensive offline verification for v6.7.0-A (German Alt-History Flagship Rework)."""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MOD = ROOT / 'mod'
TOOLS = ROOT / 'tools'
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import test_v670_S as sl  # noqa: E402
from tools.pdx_parser import children_of, first_scalar, get_nodes, parse_file, walk_nodes  # noqa: E402

FOCUS_FILE = MOD / 'common/national_focus/DHGE_v350_ger_alt_expansion.txt'
OP_FILE = MOD / 'common/opinion_modifiers/DHGE_v670a_ger_if_opinions.txt'
IDEA_FILE = MOD / 'common/ideas/DHGE_v670a_ger_if_ideas.txt'
EVT_FILE = MOD / 'events/DHGE_v670a_ger_if_events.txt'
CAT_FILE = MOD / 'common/decisions/categories/DHGE_v670a_ger_if_cat.txt'
DEC_FILE = MOD / 'common/decisions/DHGE_v670a_ger_if_decisions.txt'
ZH_FILE = MOD / 'localisation/simp_chinese/DHGE_v670a_ger_if_l_simp_chinese.yml'
EN_FILE = MOD / 'localisation/english/DHGE_v670a_ger_if_l_english.yml'

ROUTES = [
    ('WEI_papen', 'papen', 1, 'AUS'),
    ('WEI_schleicher', 'schleicher', 2, 'ITA'),
    ('MIL_rupprecht', 'rupprecht', 3, 'CZE'),
    ('MIL_louis', 'louis', 4, 'POL'),
    ('RED_kpo', 'kpo', 5, 'POL'),
    ('RED_eurocomm', 'eurocomm', 6, 'FRA'),
    ('SA_strasser', 'strasser', 7, 'CZE'),
    ('SA_rohm', 'rohm', 8, 'POL'),
]

GENERIC_FILLER = (
    'DHGE_v470_dh_state_reform',
    'DHGE_v470_dh_fiscal_discipline',
    'DHGE_v470_dh_welfare_compact',
    'DHGE_v470_dh_doctrine_modernization',
    'DHGE_v470_dh_industrial_drive',
)

# Modifiers where negative value is GOOD (so flip sign to evaluate net benefit)
INVERTED_GOOD_MODS = {'consumer_goods_factor', 'training_time_factor', 'supply_consumption_factor'}
LOC_RE = re.compile(r'^\s*([A-Za-z0-9_.\-]+):\d*\s*"(.*)"\s*(?:#.*)?$')


def parse_loc(path: Path) -> dict[str, str]:
    out = {}
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        m = LOC_RE.match(line)
        if m:
            out[m.group(1)] = m.group(2)
    return out


class V670AGermanIFTests(unittest.TestCase):
    def test_all_8_routes_hooked_and_filler_removed(self):
        nodes = {first_scalar(children_of(n), 'id'): n for n in parse_file(FOCUS_FILE)}
        self.assertEqual(len(nodes), 48)
        for route, nick, idx, _target in ROUTES:
            base = f'DHGE_GER_ALT_{route}_'
            for step in ('2', '3', '4', '5', '6'):
                cr_txt = FOCUS_FILE.read_text(encoding='utf-8-sig')
                m = re.search(rf'id = {base}{step}\b.*?\tcompletion_reward = \{{(.*?)\n\t\}}', cr_txt, re.S)
                self.assertIsNotNone(m, f'Missing reward for {base}{step}')
                body = m.group(1)
                for filler in GENERIC_FILLER:
                    self.assertNotIn(filler, body, f'Generic filler {filler} left in {base}{step}')
            # Node 4 fires mid event
            n4 = nodes[base + '4']
            n4_ids = [c.value for c in walk_nodes(children_of(n4)) if c.key == 'id']
            self.assertIn(f'DHGE_v670a_ger_mid.{idx}', n4_ids)
            # Node 6 fires compact event FIRST, ending event AFTER
            n6 = nodes[base + '6']
            n6_cr = get_nodes(children_of(n6), 'completion_reward')[0]
            n6_ids = [c.value for c in walk_nodes(children_of(n6_cr)) if c.key == 'id']
            self.assertEqual(n6_ids[0], f'DHGE_compact.{idx}')
            self.assertIn(f'DHGE_v670a_ger_end.{idx}', n6_ids[1:])

    def test_every_route_has_8_pillars_and_balanced_dual_endings(self):
        idea_root = parse_file(IDEA_FILE)[0]
        ideas = {n.key: n for n in children_of(get_nodes(children_of(idea_root), 'country')[0])}
        dec_cat = parse_file(DEC_FILE)[0]
        decs = {n.key: n for n in children_of(dec_cat)}
        evts = {first_scalar(children_of(n), 'id'): n for n in parse_file(EVT_FILE) if n.key == 'country_event'}
        self.assertEqual(len(evts), 16)
        self.assertEqual(len(decs), 16)

        op_root = parse_file(OP_FILE)[0]
        ops = {n.key for n in children_of(op_root)}
        self.assertGreaterEqual(len(ops), 12)

        for _route, nick, idx, target in ROUTES:
            mid = evts[f'DHGE_v670a_ger_mid.{idx}']
            end = evts[f'DHGE_v670a_ger_end.{idx}']
            mid_opts = get_nodes(children_of(mid), 'option')
            end_opts = get_nodes(children_of(end), 'option')
            self.assertEqual(len(mid_opts), 2)
            self.assertEqual(len(end_opts), 2)

            # Mid event applies backlash idea, crisis flag, and opinion modifier
            mid_vals = [c.value for c in walk_nodes(children_of(mid)) if isinstance(c.value, str)]
            self.assertTrue(any(v.startswith(f'DHGE_v670a_backlash_{nick}_') for v in mid_vals), nick)
            self.assertIn(f'DHGE_v670a_{nick}_crisis_active', mid_vals)
            self.assertTrue(any(v in ops for v in mid_vals), f'No opinion modifier in mid.{idx}')

            # Recovery decision removes backlash debuff and clears crisis flag
            rec = decs[f'DHGE_v670a_recover_{nick}']
            rec_nodes = list(walk_nodes(children_of(rec)))
            self.assertTrue(any(c.key == 'remove_ideas' and isinstance(c.value, str) and c.value.startswith(f'DHGE_v670a_backlash_{nick}_') for c in rec_nodes))
            self.assertTrue(any(c.key == 'clr_country_flag' and c.value == f'DHGE_v670a_{nick}_crisis_active' for c in rec_nodes))

            # War-goal decision checks target, date > 1936.1.1, and DHGE_WARGOAL log
            wg_txt = DEC_FILE.read_text(encoding='utf-8-sig')
            wm = re.search(rf'\tDHGE_v670a_wargoal_{nick} = \{{(.*?)\n\t\}}', wg_txt, re.S)
            self.assertIsNotNone(wm)
            wbody = wm.group(1)
            self.assertIn('date > 1936.1.1', wbody)
            self.assertIn(f'target={target}', wbody)
            self.assertIn('DHGE_WARGOAL', wbody)
            self.assertIn(f'target = {target}', wbody)

            # Dual ending ideas: every single ending must have BOTH a positive AND a negative effect
            end_ideas = [c.value for c in walk_nodes(children_of(end)) if c.key == 'add_ideas']
            self.assertEqual(len(end_ideas), 2, nick)
            for eid in end_ideas:
                self.assertIn(eid, ideas, eid)
                mod_blk = get_nodes(children_of(ideas[eid]), 'modifier')[0]
                effs = [float(m.value) * (-1 if m.key in INVERTED_GOOD_MODS else 1) for m in children_of(mod_blk)]
                self.assertGreater(max(effs), 0, f'Ending {eid} lacks positive modifier')
                self.assertLess(min(effs), 0, f'Ending {eid} is pure-buff (lacks negative trade-off)')

    def test_zero_performance_debt_and_guards(self):
        for p in (OP_FILE, IDEA_FILE, EVT_FILE, CAT_FILE, DEC_FILE):
            raw = p.read_bytes()
            self.assertFalse(raw.startswith(b'\xef\xbb\xbf'), f'Unexpected BOM in {p.name}')
            code = '\n'.join(l.split('#', 1)[0] for l in raw.decode('utf-8').splitlines())
            for banned in ('on_daily', 'meta_effect', 'meta_trigger', 'recruit_character', 'mean_time_to_happen'):
                self.assertNotIn(banned, code, f'{banned} found in {p.name}')
            self.assertIsNone(re.search(r'has_government\s*=\s*(fascism|communism|neutrality)\b', code), p.name)

        evt_code = '\n'.join(l.split('#', 1)[0] for l in EVT_FILE.read_text(encoding='utf-8').splitlines())
        n_evt = len(re.findall(r'^country_event\s*=\s*\{', evt_code, re.M))
        n_trig = len(re.findall(r'\bis_triggered_only\s*=\s*yes\b', evt_code))
        self.assertEqual(n_evt, n_trig)

        cat_code = CAT_FILE.read_text(encoding='utf-8')
        self.assertIn('has_start_date < 1934.1.1', cat_code)
        dec_code = DEC_FILE.read_text(encoding='utf-8')
        self.assertEqual(dec_code.count('has_start_date < 1934.1.1'), 16)

    def test_bilingual_loc_symmetry_and_style_gate(self):
        zh_raw = ZH_FILE.read_bytes()
        en_raw = EN_FILE.read_bytes()
        for label, raw in (('zh', zh_raw), ('en', en_raw)):
            self.assertTrue(raw.startswith(b'\xef\xbb\xbf'), f'Missing BOM: {label}')
            self.assertFalse(raw.startswith(b'\xef\xbb\xbf\xef\xbb\xbf'), f'Double BOM: {label}')
        zh = parse_loc(ZH_FILE)
        en = parse_loc(EN_FILE)
        self.assertEqual(set(zh), set(en))
        self.assertGreaterEqual(len(zh), 150)

        for k in zh:
            if k == 'DHGE_v670a_ger_if_cat':
                kind = '界面'
            elif k == 'DHGE_v670a_ger_if_cat_desc':
                kind = '类别描述'
            elif k.endswith('_desc'):
                kind = '决议描述'
            elif re.search(r'\.\d+\.t$', k):
                kind = '事件标题'
            elif re.search(r'\.\d+\.d$', k):
                kind = '事件描述'
            elif re.search(r'\.\d+\.[ab]$', k):
                kind = '事件选项'
            elif k.startswith(('DHGE_v670a_recover_', 'DHGE_v670a_wargoal_')):
                kind = '决议名'
            else:
                continue
            self.assertEqual(sl.style_violations(zh[k], kind), [], f'ZH {k}: {zh[k]!r}')
            self.assertEqual(sl.english_violations(en[k], kind), [], f'EN {k}: {en[k]!r}')

    def test_no_bare_flags_in_available_and_branch_flags_localized(self):
        zh = parse_loc(ZH_FILE)
        en = parse_loc(EN_FILE)
        for fk in ('DHGE_wei_republic_active', 'DHGE_mil_coup_active', 'DHGE_red_revolution_active', 'DHGE_sa_coup_active'):
            self.assertIn(fk, zh, f'Missing ZH loc for {fk}')
            self.assertIn(fk, en, f'Missing EN loc for {fk}')
        text = '\n'.join(l.split('#', 1)[0] for l in DEC_FILE.read_text(encoding='utf-8').splitlines())
        pos = 0
        while True:
            m = re.search(r'\bavailable\s*=\s*\{', text[pos:])
            if not m:
                break
            start = pos + m.end() - 1
            depth = 0
            end = start
            for idx in range(start, len(text)):
                if text[idx] == '{':
                    depth += 1
                elif text[idx] == '}':
                    depth -= 1
                    if depth == 0:
                        end = idx + 1
                        break
            block = text[start:end]
            pos = end
            self.assertIsNone(re.search(r'\bhas_(country|global)_flag\b', block), f'Bare flag in available: {block!r}')

    def test_recovery_gates_and_category_desc_wrap(self):
        zh = parse_loc(ZH_FILE)
        en = parse_loc(EN_FILE)
        self.assertIn(r'\n', zh['DHGE_v670a_ger_if_cat_desc'])
        self.assertIn(r'\n', en['DHGE_v670a_ger_if_cat_desc'])
        self.assertEqual(zh['DHGE_v670a_backlash_louis_officer_fronde'], '老派军官暗潮')
        text = DEC_FILE.read_text(encoding='utf-8')
        for m in re.finditer(r'^\t(DHGE_v670a_recover_[a-z0-9_]+)\s*=\s*\{(.*?)\n\t\}', text, re.M | re.S):
            name, body = m.group(1), m.group(2)
            vis = re.search(r'visible\s*=\s*\{(.*?)\n\t\t\}', body, re.S).group(1)
            av = re.search(r'available\s*=\s*\{(.*?)\n\t\t\}', body, re.S).group(1)
            self.assertNotIn('has_stability < 0.45', vis, name)
            self.assertNotIn('_crisis_active', vis, name)
            self.assertIn('has_idea = DHGE_v670a_backlash_', vis, name)
            self.assertIn('has_specific_amount_of_money = yes', av, name)
            self.assertNotIn('has_political_power', av, name)


if __name__ == '__main__':
    unittest.main(verbosity=2)
