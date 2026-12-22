"""Comprehensive offline verification for v6.7.0-B (Soviet Alt-History Flagship Rework)."""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MOD = ROOT / 'mod'
TOOLS = ROOT / 'tools'
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import test_v670_S as sl  # noqa: E402
from tools.pdx_parser import children_of, first_scalar, get_nodes, parse_file, walk_nodes  # noqa: E402

RED_FOCUS_FILE = MOD / 'common/national_focus/DHGE_sov_red_focus.txt'
WHITE_FOCUS_FILE = MOD / 'common/national_focus/DHGE_sov_white_focus.txt'
V360_FOCUS_FILE = MOD / 'common/national_focus/DHGE_v360_four_majors_focus.txt'
SOV_EVENTS_REF = MOD / 'events/DHGE_sov_events.txt'

OP_FILE = MOD / 'common/opinion_modifiers/DHGE_v670b_sov_if_opinions.txt'
IDEA_FILE = MOD / 'common/ideas/DHGE_v670b_sov_if_ideas.txt'
EVT_FILE = MOD / 'events/DHGE_v670b_sov_if_events.txt'
CAT_FILE = MOD / 'common/decisions/categories/DHGE_v670b_sov_if_cat.txt'
DEC_FILE = MOD / 'common/decisions/DHGE_v670b_sov_if_decisions.txt'
ZH_FILE = MOD / 'localisation/simp_chinese/DHGE_v670b_sov_if_l_simp_chinese.yml'
EN_FILE = MOD / 'localisation/english/DHGE_v670b_sov_if_l_english.yml'

# (nick, idx, path_flag, target, focus_key, mid_focus, end_focus)
ROUTES = [
    ('stalin', 1, 'DHGE_sov_path_stalin', 'POL', 'red', 'DHGE_SOV_red_army_officer_purge', 'DHGE_SOV_fortress_of_socialism_victory'),
    ('bukharin', 2, 'DHGE_sov_path_bukharin', 'FIN', 'red', 'DHGE_SOV_constitutional_soviet_federation', 'DHGE_SOV_prosperous_union'),
    ('trotsky', 3, 'DHGE_sov_path_trotsky', 'GER', 'red', 'DHGE_SOV_red_guard_militia_reform', 'DHGE_SOV_world_soviet_union'),
    ('redarmy', 4, 'DHGE_sov_path_redarmy', 'ROM', 'red', 'DHGE_SOV_vasilevsky_operational_planning', 'DHGE_SOV_red_bonaparte_hegemony'),
    ('tsar', 5, 'DHGE_sov_white_path_tsar', 'TUR', 'white', 'DHGE_SOV_holy_league_pact', 'DHGE_SOV_third_rome'),
    ('republic', 6, 'DHGE_sov_white_path_republic', 'POL', 'white', 'DHGE_SOV_arsenal_of_eastern_liberty', 'DHGE_SOV_beacon_of_steppe'),
    ('denikin', 7, 'DHGE_sov_white_path_denikin', 'GER', 'white', 'DHGE_SOV_denikin_border_redemption', 'DHGE_SOV_united_indivisible_triumph'),
    ('rodzaevsky', 8, 'DHGE_sov_white_path_rodzaevsky', 'MAN', 'white', 'DHGE_SOV_vonsiatsky_leader_duel', 'DHGE_SOV_steel_russia'),
]

V360_1933_BRANCHES = {
    'DHGE_V360_SOV_R_kirov': ('DHGE_sov_path_bukharin', 'DHGE_sov_kirov_survived'),
    'DHGE_V360_SOV_R_bukharin': ('DHGE_sov_path_bukharin',),
    'DHGE_V360_SOV_R_trotsky': ('DHGE_sov_path_trotsky',),
    'DHGE_V360_SOV_R_tukh': ('DHGE_sov_path_redarmy',),
    'DHGE_V360_SOV_W_eurasia': ('DHGE_sov_white_path_denikin', 'DHGE_sov_white_path_rodzaevsky'),
    'DHGE_V360_SOV_W_nts': ('DHGE_sov_white_path_republic', 'DHGE_sov_white_path_denikin'),
    'DHGE_V360_SOV_W_romanov': ('DHGE_sov_white_path_tsar',),
}

BRANCH_FLAGS = (
    'DHGE_SOV_red_active',
    'DHGE_SOV_white_active',
    'DHGE_sov_path_stalin',
    'DHGE_sov_path_bukharin',
    'DHGE_sov_path_trotsky',
    'DHGE_sov_path_redarmy',
    'DHGE_sov_white_path_tsar',
    'DHGE_sov_white_path_republic',
    'DHGE_sov_white_path_denikin',
    'DHGE_sov_white_path_rodzaevsky',
    'DHGE_SOV_hardline_chosen',
    'DHGE_sov_kirov_survived',
    'DHGE_sov_kirov_bukharin_path',
)

ANCHORED_FOCUSES = (
    'DHGE_SOV_bukharin_nep',
    'DHGE_SOV_kerensky_republic',
    'DHGE_SOV_redarmy_coup',
    'DHGE_SOV_rodzaevsky_state',
    'DHGE_SOV_trotsky_return',
    'DHGE_SOV_tsar_kirill',
    'DHGE_SOV_counter_revolution',
)

INVERTED_GOOD_MODS = {'consumer_goods_factor', 'training_time_factor', 'supply_consumption_factor'}
LOC_RE = re.compile(r'^\s*([A-Za-z0-9_.\-]+):\d*\s*"(.*)"\s*(?:#.*)?$')


def parse_loc(path: Path) -> dict[str, str]:
    out = {}
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        m = LOC_RE.match(line)
        if m:
            out[m.group(1)] = m.group(2)
    return out


def focus_map(path: Path) -> dict[str, object]:
    out = {}
    for n in walk_nodes(parse_file(path)):
        if n.key in ('focus', 'shared_focus') and isinstance(n.value, list):
            fid = first_scalar(children_of(n), 'id')
            if fid:
                out[fid] = n
    return out


class V670BSovietIFTests(unittest.TestCase):
    def test_all_8_routes_hooked_and_v360_filler_removed(self):
        red_nodes = focus_map(RED_FOCUS_FILE)
        white_nodes = focus_map(WHITE_FOCUS_FILE)
        all_nodes = {**red_nodes, **white_nodes}

        for fid in ANCHORED_FOCUSES:
            self.assertIn(fid, all_nodes, f'Anchored focus missing: {fid}')

        for nick, idx, _flag, _target, fkey, mid_fid, end_fid in ROUTES:
            nodes = red_nodes if fkey == 'red' else white_nodes
            self.assertIn(mid_fid, nodes, f'Missing mid focus {mid_fid}')
            self.assertIn(end_fid, nodes, f'Missing end focus {end_fid}')

            mid_node = nodes[mid_fid]
            end_node = nodes[end_fid]
            mid_cr = get_nodes(children_of(mid_node), 'completion_reward')[0]
            end_cr = get_nodes(children_of(end_node), 'completion_reward')[0]

            mid_ids = [c.value for c in walk_nodes(children_of(mid_cr)) if c.key == 'id']
            end_ids = [c.value for c in walk_nodes(children_of(end_cr)) if c.key == 'id']
            self.assertIn(f'DHGE_v670b_sov_mid.{idx}', mid_ids, nick)
            self.assertIn(f'DHGE_v670b_sov_end.{idx}', end_ids, nick)

            # Ensure real fiscal cost and subject guard on hooked nodes
            self.assertTrue(any(c.key == 'money_to_gain' and float(c.value) < 0 for c in walk_nodes(children_of(mid_cr))), nick)
            mid_avail = get_nodes(children_of(mid_node), 'available')[0]
            end_avail = get_nodes(children_of(end_node), 'available')[0]
            self.assertTrue(any(c.key == 'is_subject' and c.value == 'no' for c in walk_nodes(children_of(mid_avail))), nick)
            self.assertTrue(any(c.key == 'is_subject' and c.value == 'no' for c in walk_nodes(children_of(end_avail))), nick)

        # V360 shared focuses: 32 SOV nodes, 0 generic DHGE_v470_dh_* fillers, 88 other-major nodes preserved
        v360_nodes = focus_map(V360_FOCUS_FILE)
        sov_v360 = {fid: n for fid, n in v360_nodes.items() if fid.startswith('DHGE_V360_SOV_')}
        other_v360 = {fid: n for fid, n in v360_nodes.items() if not fid.startswith('DHGE_V360_SOV_')}
        self.assertEqual(len(sov_v360), 32)
        self.assertEqual(len(other_v360), 88)
        for fid, node in sov_v360.items():
            vals = [c.value for c in walk_nodes(children_of(node)) if isinstance(c.value, str)]
            fillers = [v for v in vals if v.startswith('DHGE_v470_dh_')]
            self.assertEqual(fillers, [], f'Generic filler left in {fid}: {fillers}')

    def test_v360_sov_shared_branches_isolated(self):
        v360_nodes = focus_map(V360_FOCUS_FILE)
        for prefix, expected_flags in V360_1933_BRANCHES.items():
            root = v360_nodes[f'{prefix}_1']
            ab = get_nodes(children_of(root), 'allow_branch')[0]
            ab_flags = {c.value for c in walk_nodes(children_of(ab)) if c.key == 'has_country_flag'}
            self.assertTrue(set(expected_flags).issubset(ab_flags), f'{prefix}_1 allow_branch missing {expected_flags}')
            self.assertTrue(any(c.key == 'has_start_date' for c in walk_nodes(children_of(ab))), f'{prefix}_1 missing start_date guard')

            for step in range(1, 5):
                node = v360_nodes[f'{prefix}_{step}']
                av = get_nodes(children_of(node), 'available')[0]
                av_flags = {c.value for c in walk_nodes(children_of(av)) if c.key == 'has_country_flag'}
                self.assertTrue(set(expected_flags).issubset(av_flags), f'{prefix}_{step} available missing {expected_flags}')
                self.assertTrue(any(c.key == 'is_subject' and c.value == 'no' for c in walk_nodes(children_of(av))), f'{prefix}_{step}')

        # troika53 remains gated to 1951+ communist USSR
        tr1 = v360_nodes['DHGE_V360_SOV_R_troika53_1']
        tr1_ab = get_nodes(children_of(tr1), 'allow_branch')[0]
        self.assertTrue(any(c.key == 'has_government' and c.value == 'communist' for c in walk_nodes(children_of(tr1_ab))))
        self.assertTrue(any(c.key == 'date' and c.value == '1951.1.1' for c in walk_nodes(children_of(tr1_ab))))

    def test_every_route_has_8_pillars_and_balanced_dual_endings(self):
        idea_root = parse_file(IDEA_FILE)[0]
        ideas = {n.key: n for n in children_of(get_nodes(children_of(idea_root), 'country')[0])}
        dec_cat = parse_file(DEC_FILE)[0]
        decs = {n.key: n for n in children_of(dec_cat)}
        evts = {first_scalar(children_of(n), 'id'): n for n in parse_file(EVT_FILE) if n.key == 'country_event'}
        self.assertEqual(len(evts), 16)
        self.assertEqual(len(decs), 16)

        op_root = parse_file(OP_FILE)[0]
        ops = {n.key: n for n in children_of(op_root)}
        self.assertGreaterEqual(len(ops), 16)
        for op_name, op_node in ops.items():
            self.assertEqual(first_scalar(children_of(op_node), 'months'), '36', op_name)
            self.assertEqual(first_scalar(children_of(op_node), 'decay'), '1', op_name)

        # Verify all event pictures exist in DHGE_sov_events.txt
        ref_pics = set(re.findall(r'picture\s*=\s*(GFX_[A-Za-z0-9_]+)', SOV_EVENTS_REF.read_text(encoding='utf-8-sig')))
        for eid, ev in evts.items():
            pic = first_scalar(children_of(ev), 'picture')
            self.assertIn(pic, ref_pics, f'Unverified picture {pic} in {eid}')

        wg_txt = DEC_FILE.read_text(encoding='utf-8')
        for nick, idx, path_flag, target, _ffile, _mid_fid, _end_fid in ROUTES:
            mid = evts[f'DHGE_v670b_sov_mid.{idx}']
            end = evts[f'DHGE_v670b_sov_end.{idx}']
            self.assertEqual(len(get_nodes(children_of(mid), 'option')), 2)
            self.assertEqual(len(get_nodes(children_of(end), 'option')), 2)

            mid_vals = [c.value for c in walk_nodes(children_of(mid)) if isinstance(c.value, str)]
            self.assertIn(path_flag, mid_vals)
            self.assertTrue(any(v.startswith(f'DHGE_v670b_backlash_{nick}_') for v in mid_vals), nick)
            self.assertIn(f'DHGE_v670b_{nick}_crisis_active', mid_vals)
            self.assertTrue(any(v in ops for v in mid_vals), f'No opinion modifier in mid.{idx}')

            rec = decs[f'DHGE_v670b_recover_{nick}']
            self.assertEqual(first_scalar(children_of(rec), 'fire_only_once'), 'yes')
            self.assertEqual(first_scalar(children_of(rec), 'days_remove'), '45')
            rec_nodes = list(walk_nodes(children_of(rec)))
            self.assertTrue(any(c.key == 'remove_ideas' and isinstance(c.value, str) and c.value.startswith(f'DHGE_v670b_backlash_{nick}_') for c in rec_nodes))
            self.assertTrue(any(c.key == 'clr_country_flag' and c.value == f'DHGE_v670b_{nick}_crisis_active' for c in rec_nodes))
            self.assertTrue(any(c.key == 'set_country_flag' and c.value == f'DHGE_v670b_{nick}_recovered' for c in rec_nodes))

            wm = re.search(rf'\tDHGE_v670b_wargoal_{nick} = \{{(.*?)\n\t\}}', wg_txt, re.S)
            self.assertIsNotNone(wm)
            wbody = wm.group(1)
            self.assertIn('date > 1936.1.1', wbody)
            self.assertIn('is_subject = no', wbody)
            self.assertIn('has_stability > 0.45', wbody)
            self.assertIn(f'NOT = {{ has_idea = DHGE_v670b_backlash_{nick}_', wbody)
            self.assertIn(f'target={target}', wbody)
            self.assertIn('DHGE_WARGOAL', wbody)
            self.assertIn(f'target = {target}', wbody)

            end_ideas = [c.value for c in walk_nodes(children_of(end)) if c.key == 'add_ideas']
            self.assertEqual(end_ideas, [f'DHGE_v670b_end_{nick}_a', f'DHGE_v670b_end_{nick}_b'], nick)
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
        n_once = len(re.findall(r'\bfire_only_once\s*=\s*yes\b', evt_code))
        self.assertEqual(n_evt, 16)
        self.assertEqual(n_evt, n_trig)
        self.assertEqual(n_evt, n_once)

        cat_code = CAT_FILE.read_text(encoding='utf-8')
        self.assertIn('has_start_date < 1934.1.1', cat_code)
        dec_code = DEC_FILE.read_text(encoding='utf-8')
        self.assertEqual(dec_code.count('has_start_date < 1934.1.1'), 16)

    def test_bilingual_loc_symmetry_style_gate_and_branch_flags(self):
        zh_raw = ZH_FILE.read_bytes()
        en_raw = EN_FILE.read_bytes()
        for label, raw in (('zh', zh_raw), ('en', en_raw)):
            self.assertTrue(raw.startswith(b'\xef\xbb\xbf'), f'Missing BOM: {label}')
            self.assertFalse(raw.startswith(b'\xef\xbb\xbf\xef\xbb\xbf'), f'Double BOM: {label}')
        zh = parse_loc(ZH_FILE)
        en = parse_loc(EN_FILE)
        self.assertEqual(set(zh), set(en))
        self.assertGreaterEqual(len(zh), 150)

        for fk in BRANCH_FLAGS:
            self.assertIn(fk, zh, f'Missing ZH loc for {fk}')
            self.assertIn(fk, en, f'Missing EN loc for {fk}')

        for k in zh:
            if k == 'DHGE_v670b_sov_if_cat':
                kind = '界面'
            elif k == 'DHGE_v670b_sov_if_cat_desc':
                kind = '类别描述'
            elif k.endswith('_desc'):
                kind = '决议描述'
            elif re.search(r'\.\d+\.t$', k):
                kind = '事件标题'
            elif re.search(r'\.\d+\.d$', k):
                kind = '事件描述'
            elif re.search(r'\.\d+\.[ab]$', k):
                kind = '事件选项'
            elif k.startswith(('DHGE_v670b_recover_', 'DHGE_v670b_wargoal_')):
                kind = '决议名'
            else:
                continue
            self.assertEqual(sl.style_violations(zh[k], kind), [], f'ZH {k}: {zh[k]!r}')
            self.assertEqual(sl.english_violations(en[k], kind), [], f'EN {k}: {en[k]!r}')

        # Zero bare flags in any available = { ... } block of decisions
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

    def test_recovery_gates_loc_and_no_dead_flags(self):
        zh = parse_loc(ZH_FILE)
        en = parse_loc(EN_FILE)
        self.assertIn(r'\n', zh['DHGE_v670b_sov_if_cat_desc'])
        self.assertIn(r'\n', en['DHGE_v670b_sov_if_cat_desc'])
        text = DEC_FILE.read_text(encoding='utf-8')
        for m in re.finditer(r'^\t(DHGE_v670b_recover_[a-z0-9_]+)\s*=\s*\{(.*?)\n\t\}', text, re.M | re.S):
            name, body = m.group(1), m.group(2)
            vis = re.search(r'visible\s*=\s*\{(.*?)\n\t\t\}', body, re.S).group(1)
            av = re.search(r'available\s*=\s*\{(.*?)\n\t\t\}', body, re.S).group(1)
            self.assertNotIn('has_stability < 0.45', vis, name)
            self.assertNotIn('_crisis_active', vis, name)
            self.assertIn('has_idea = DHGE_v670b_backlash_', vis, name)
            self.assertIn('has_specific_amount_of_money = yes', av, name)
            self.assertNotIn('has_political_power', av, name)
        req_keys = [
            'DHGE_sov_red_army_purged',
            'DHGE_SOV_aero_b', 'DHGE_SOV_air_doc_b', 'DHGE_SOV_alksnis_air', 'DHGE_SOV_art_b',
            'DHGE_SOV_heavy_armor_b', 'DHGE_SOV_il2_b', 'DHGE_SOV_jet_b', 'DHGE_SOV_la_yak_b',
            'DHGE_SOV_mar_b', 'DHGE_SOV_mask_b', 'DHGE_SOV_mil_tech_b', 'DHGE_SOV_nuc_b',
            'DHGE_SOV_synth_b', 'DHGE_SOV_t34_b', 'DHGE_SOV_t54_b', 'DHGE_SOV_tool_import',
            'DHGE_SOV_vdv_b', 'DHGE_SOV_wint_b', 'DHGE_SOV_yak_b',
            'DHGE_SOV_w_air_b', 'DHGE_SOV_w_art_b', 'DHGE_SOV_w_elec_b', 'DHGE_SOV_w_fgt_b',
            'DHGE_SOV_w_ind_b', 'DHGE_SOV_w_mot_b', 'DHGE_SOV_w_nuc_b', 'DHGE_SOV_w_rad_b',
            'DHGE_SOV_w_tank_b',
        ]
        for k in req_keys:
            self.assertIn(k, zh, f'Missing ZH {k}')
            self.assertIn(k, en, f'Missing EN {k}')
        for rel in (
            'mod/common/decisions/DHGE_sov_decisions.txt',
            'mod/common/scripted_triggers/DHGE_rt_triggers.txt',
            'mod/common/decisions/DHGE_rt_decisions.txt',
        ):
            code = (ROOT / rel).read_text(encoding='utf-8')
            self.assertNotIn('DHGE_sov_path_kirov', code, rel)
            self.assertNotIn('DHGE_sov_path_tukhachevsky', code, rel)


if __name__ == '__main__':
    unittest.main(verbosity=2)
