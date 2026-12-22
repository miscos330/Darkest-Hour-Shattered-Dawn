"""Comprehensive offline verification for v6.7.0-C (China Alt-History Flagship Rework)."""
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

CHI_FOCUS_FILE = MOD / 'common/national_focus/DHGE_chi_focus.txt'
PRC_FOCUS_FILE = MOD / 'common/national_focus/DHGE_prc_focus.txt'
V370_FOCUS_FILE = MOD / 'common/national_focus/DHGE_v370_axis_asia_focus.txt'
CHI_EVENTS_REF = MOD / 'events/DHGE_v280_china_events.txt'
CHI_EVENTS_REF2 = MOD / 'events/DHGE_china_events.txt'

OP_FILE = MOD / 'common/opinion_modifiers/DHGE_v670c_chi_if_opinions.txt'
IDEA_FILE = MOD / 'common/ideas/DHGE_v670c_chi_if_ideas.txt'
EVT_FILE = MOD / 'events/DHGE_v670c_chi_if_events.txt'
CAT_FILE = MOD / 'common/decisions/categories/DHGE_v670c_chi_if_cat.txt'
DEC_FILE = MOD / 'common/decisions/DHGE_v670c_chi_if_decisions.txt'
ZH_FILE = MOD / 'localisation/simp_chinese/DHGE_v670c_chi_if_l_simp_chinese.yml'
EN_FILE = MOD / 'localisation/english/DHGE_v670c_chi_if_l_english.yml'

# (nick, idx, path_flag, target, focus_key, mid_focus, end_focus)
ROUTES = [
    ('chiang', 1, 'DHGE_CHI_chiang_active', 'MAN', 'chi', 'DHGE_CHI_centralize_provinces', 'DHGE_CHI_may_fifth_draft_debate'),
    ('wang', 2, 'DHGE_CHI_wang_active', 'JAP', 'chi', 'DHGE_CHI_party_army_reform', 'DHGE_CHI_independent_asia'),
    ('soong', 3, 'DHGE_CHI_soong_active', 'JAP', 'chi', 'DHGE_CHI_united_national_front', 'DHGE_CHI_peoples_republic_sun'),
    ('liberal', 4, 'DHGE_CHI_liberal_active', 'MAN', 'chi', 'DHGE_CHI_constitutional_assembly', 'DHGE_CHI_pacific_democracy_pact'),
    ('mao', 5, 'DHGE_PRC_mao_active', 'CHI', 'prc', 'DHGE_PRC_new_democracy', 'DHGE_PRC_red_star_over_china'),
    ('wangming', 6, 'DHGE_PRC_wangming_active', 'JAP', 'prc', 'DHGE_PRC_soviet_advisors', 'DHGE_PRC_urban_vanguard'),
    ('zhou', 7, 'DHGE_PRC_zhou_active', 'MAN', 'prc', 'DHGE_PRC_democratic_coalition', 'DHGE_PRC_sino_soviet_pact'),
    ('guotao', 8, 'DHGE_PRC_guotao_active', 'CHI', 'prc', 'DHGE_PRC_iron_command', 'DHGE_PRC_steel_red_army'),
]

V370_CHI_PRC_BRANCHES = {
    'DHGE_V370_CHI_falken': ('DHGE_CHI_chiang_active', 'DHGE_CHI_wang_active'),
    'DHGE_V370_CHI_chenfed': ('DHGE_CHI_liberal_active',),
    'DHGE_V370_CHI_kmtleft': ('DHGE_CHI_soong_active',),
    'DHGE_V370_CHI_sinosov': ('DHGE_CHI_chiang_active', 'DHGE_CHI_soong_active'),
    'DHGE_V370_CHI_factions': ('DHGE_CHI_chiang_active', 'DHGE_CHI_wang_active'),
    'DHGE_V370_PRC_zunyimao': ('DHGE_PRC_mao_active', 'DHGE_prc_mobile_line_chosen', 'DHGE_prc_zunyi_held'),
    'DHGE_V370_PRC_zunyiwang': ('DHGE_PRC_wangming_active', 'DHGE_prc_braun_line_chosen'),
    'DHGE_V370_PRC_zunyizhang': ('DHGE_PRC_guotao_active', 'DHGE_prc_guotao_ascendant'),
    'DHGE_V370_PRC_libwar': ('DHGE_PRC_mao_active', 'DHGE_PRC_guotao_active', 'DHGE_prc_act4_loaded', 'DHGE_prc_manchuria_cadres_dispatched'),
    'DHGE_V370_PRC_dixie': ('DHGE_PRC_mao_active', 'DHGE_PRC_zhou_active', 'DHGE_prc_dixie_fired'),
}

BRANCH_FLAGS = (
    'DHGE_CHI_chiang_active',
    'DHGE_CHI_wang_active',
    'DHGE_CHI_soong_active',
    'DHGE_CHI_liberal_active',
    'DHGE_PRC_mao_active',
    'DHGE_PRC_wangming_active',
    'DHGE_PRC_zhou_active',
    'DHGE_PRC_guotao_active',
    'DHGE_prc_mobile_line_chosen',
    'DHGE_prc_braun_line_chosen',
    'DHGE_prc_guotao_ascendant',
    'DHGE_prc_zunyi_held',
    'DHGE_prc_act4_loaded',
    'DHGE_prc_dixie_fired',
    'DHGE_prc_manchuria_cadres_dispatched',
)

ANCHORED_FOCUSES = (
    'DHGE_CHI_whampoa_central_bank',
    'DHGE_CHI_centralize_provinces',
    'DHGE_CHI_may_fifth_draft_debate',
    'DHGE_CHI_party_army_reform',
    'DHGE_CHI_united_national_front',
    'DHGE_CHI_constitutional_assembly',
    'DHGE_PRC_spine_border_economy',
    'DHGE_PRC_new_democracy',
    'DHGE_PRC_soviet_advisors',
    'DHGE_PRC_democratic_coalition',
    'DHGE_PRC_iron_command',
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


class V670CChinaIFTests(unittest.TestCase):
    def test_all_8_routes_hooked_and_v370_filler_removed(self):
        chi_nodes = focus_map(CHI_FOCUS_FILE)
        prc_nodes = focus_map(PRC_FOCUS_FILE)
        all_nodes = {**chi_nodes, **prc_nodes}

        for fid in ANCHORED_FOCUSES:
            self.assertIn(fid, all_nodes, f'Anchored focus missing: {fid}')

        for nick, idx, _flag, _target, fkey, mid_fid, end_fid in ROUTES:
            nodes = chi_nodes if fkey == 'chi' else prc_nodes
            self.assertIn(mid_fid, nodes, f'Missing mid focus {mid_fid}')
            self.assertIn(end_fid, nodes, f'Missing end focus {end_fid}')

            mid_node = nodes[mid_fid]
            end_node = nodes[end_fid]
            mid_cr = get_nodes(children_of(mid_node), 'completion_reward')[0]
            end_cr = get_nodes(children_of(end_node), 'completion_reward')[0]

            mid_ids = [c.value for c in walk_nodes(children_of(mid_cr)) if c.key == 'id']
            end_ids = [c.value for c in walk_nodes(children_of(end_cr)) if c.key == 'id']
            self.assertIn(f'DHGE_v670c_chi_mid.{idx}', mid_ids, nick)
            self.assertIn(f'DHGE_v670c_chi_end.{idx}', end_ids, nick)

            self.assertTrue(any(c.key == 'money_to_gain' and float(c.value) < 0 for c in walk_nodes(children_of(mid_cr))), nick)
            mid_avail = get_nodes(children_of(mid_node), 'available')[0]
            end_avail = get_nodes(children_of(end_node), 'available')[0]
            self.assertTrue(any(c.key == 'is_subject' and c.value == 'no' for c in walk_nodes(children_of(mid_avail))), nick)
            self.assertTrue(any(c.key == 'is_subject' and c.value == 'no' for c in walk_nodes(children_of(end_avail))), nick)

        # V370 shared focuses: 40 CHI/PRC nodes, 0 generic DHGE_v470_dh_* fillers, 72 other nodes preserved
        v370_nodes = focus_map(V370_FOCUS_FILE)
        cn_v370 = {fid: n for fid, n in v370_nodes.items() if fid.startswith(('DHGE_V370_CHI_', 'DHGE_V370_PRC_'))}
        other_v370 = {fid: n for fid, n in v370_nodes.items() if not fid.startswith(('DHGE_V370_CHI_', 'DHGE_V370_PRC_'))}
        self.assertEqual(len(cn_v370), 40)
        self.assertEqual(len(other_v370), 72)
        for fid, node in cn_v370.items():
            vals = [c.value for c in walk_nodes(children_of(node)) if isinstance(c.value, str)]
            fillers = [v for v in vals if v.startswith('DHGE_v470_dh_')]
            self.assertEqual(fillers, [], f'Generic filler left in {fid}: {fillers}')

    def test_v370_chi_prc_shared_branches_isolated(self):
        v370_nodes = focus_map(V370_FOCUS_FILE)
        for prefix, expected_flags in V370_CHI_PRC_BRANCHES.items():
            root = v370_nodes[f'{prefix}_1']
            ab = get_nodes(children_of(root), 'allow_branch')[0]
            ab_flags = {c.value for c in walk_nodes(children_of(ab)) if c.key == 'has_country_flag'}
            self.assertTrue(set(expected_flags).issubset(ab_flags), f'{prefix}_1 allow_branch missing {expected_flags}, got {ab_flags}')
            self.assertTrue(any(c.key == 'has_start_date' for c in walk_nodes(children_of(ab))), f'{prefix}_1 missing start_date guard')

            for step in range(1, 5):
                node = v370_nodes[f'{prefix}_{step}']
                av = get_nodes(children_of(node), 'available')[0]
                av_flags = {c.value for c in walk_nodes(children_of(av)) if c.key == 'has_country_flag'}
                self.assertTrue(set(expected_flags).issubset(av_flags), f'{prefix}_{step} available missing {expected_flags}, got {av_flags}')
                self.assertTrue(any(c.key == 'is_subject' and c.value == 'no' for c in walk_nodes(children_of(av))), f'{prefix}_{step}')

    def test_every_route_has_8_pillars_and_balanced_dual_endings(self):
        idea_root = parse_file(IDEA_FILE)[0]
        ideas = {n.key: n for n in children_of(get_nodes(children_of(idea_root), 'country')[0])}
        dec_cats = parse_file(DEC_FILE)
        decs = {}
        for cat_node in dec_cats:
            for d in children_of(cat_node):
                decs[d.key] = d
        evts = {first_scalar(children_of(n), 'id'): n for n in parse_file(EVT_FILE) if n.key == 'country_event'}
        self.assertEqual(len(evts), 16)
        self.assertEqual(len(decs), 16)

        op_root = parse_file(OP_FILE)[0]
        ops = {n.key: n for n in children_of(op_root)}
        self.assertGreaterEqual(len(ops), 18)
        for op_name, op_node in ops.items():
            self.assertEqual(first_scalar(children_of(op_node), 'months'), '36', op_name)
            self.assertEqual(first_scalar(children_of(op_node), 'decay'), '1', op_name)

        ref_pics = set(re.findall(r'picture\s*=\s*(GFX_[A-Za-z0-9_]+)', CHI_EVENTS_REF.read_text(encoding='utf-8-sig')))
        if CHI_EVENTS_REF2.is_file():
            ref_pics.update(re.findall(r'picture\s*=\s*(GFX_[A-Za-z0-9_]+)', CHI_EVENTS_REF2.read_text(encoding='utf-8-sig')))
        for eid, ev in evts.items():
            pic = first_scalar(children_of(ev), 'picture')
            self.assertIn(pic, ref_pics, f'Unverified picture {pic} in {eid}')

        wg_txt = DEC_FILE.read_text(encoding='utf-8')
        for nick, idx, path_flag, target, _fkey, _mid_fid, _end_fid in ROUTES:
            mid = evts[f'DHGE_v670c_chi_mid.{idx}']
            end = evts[f'DHGE_v670c_chi_end.{idx}']
            self.assertEqual(len(get_nodes(children_of(mid), 'option')), 2)
            self.assertEqual(len(get_nodes(children_of(end), 'option')), 2)

            mid_vals = [c.value for c in walk_nodes(children_of(mid)) if isinstance(c.value, str)]
            self.assertIn(path_flag, mid_vals)
            self.assertTrue(any(v.startswith(f'DHGE_v670c_backlash_{nick}_') for v in mid_vals), nick)
            self.assertIn(f'DHGE_v670c_{nick}_crisis_active', mid_vals)
            self.assertTrue(any(v in ops for v in mid_vals), f'No opinion modifier in mid.{idx}')

            rec = decs[f'DHGE_v670c_recover_{nick}']
            self.assertEqual(first_scalar(children_of(rec), 'fire_only_once'), 'yes')
            self.assertEqual(first_scalar(children_of(rec), 'days_remove'),
                             {'chiang': '21', 'wangming': '21', 'guotao': '21'}.get(nick, '30'))
            rec_nodes = list(walk_nodes(children_of(rec)))
            self.assertTrue(any(c.key == 'remove_ideas' and isinstance(c.value, str) and c.value.startswith(f'DHGE_v670c_backlash_{nick}_') for c in rec_nodes))
            self.assertTrue(any(c.key == 'clr_country_flag' and c.value == f'DHGE_v670c_{nick}_crisis_active' for c in rec_nodes))
            self.assertTrue(any(c.key == 'set_country_flag' and c.value == f'DHGE_v670c_{nick}_recovered' for c in rec_nodes))

            wm = re.search(rf'\tDHGE_v670c_wargoal_{nick} = \{{(.*?)\n\t\}}', wg_txt, re.S)
            self.assertIsNotNone(wm, f'Missing wargoal decision for {nick}')
            wbody = wm.group(1)
            self.assertIn('date > 1936.1.1', wbody)
            self.assertIn('is_subject = no', wbody)
            self.assertIn('has_stability > 0.45', wbody)
            self.assertIn(f'NOT = {{ has_idea = DHGE_v670c_backlash_{nick}_', wbody)
            self.assertIn(f'target={target}', wbody)
            self.assertIn('DHGE_WARGOAL', wbody)
            self.assertIn(f'target = {target}', wbody)

            end_ideas = [c.value for c in walk_nodes(children_of(end)) if c.key == 'add_ideas']
            self.assertEqual(end_ideas, [f'DHGE_v670c_end_{nick}_a', f'DHGE_v670c_end_{nick}_b'], nick)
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
        self.assertEqual(cat_code.count('has_start_date < 1934.1.1'), 2)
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
            if k in ('DHGE_v670c_chi_if_cat', 'DHGE_v670c_prc_if_cat'):
                kind = '界面'
            elif k in ('DHGE_v670c_chi_if_cat_desc', 'DHGE_v670c_prc_if_cat_desc'):
                kind = '类别描述'
            elif k.endswith('_desc'):
                kind = '决议描述'
            elif re.search(r'\.\d+\.t$', k):
                kind = '事件标题'
            elif re.search(r'\.\d+\.d$', k):
                kind = '事件描述'
            elif re.search(r'\.\d+\.[ab]$', k):
                kind = '事件选项'
            elif k.startswith(('DHGE_v670c_recover_', 'DHGE_v670c_wargoal_')):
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

    def test_recovery_gates_prc_tooltips_and_flag_loc(self):
        zh = parse_loc(ZH_FILE)
        en = parse_loc(EN_FILE)
        for ck in ('DHGE_v670c_chi_if_cat_desc', 'DHGE_v670c_prc_if_cat_desc'):
            self.assertIn(r'\n', zh[ck], ck)
            self.assertIn(r'\n', en[ck], ck)
        text = DEC_FILE.read_text(encoding='utf-8')
        for m in re.finditer(r'^\t(DHGE_v670c_recover_[a-z0-9_]+)\s*=\s*\{(.*?)\n\t\}', text, re.M | re.S):
            name, body = m.group(1), m.group(2)
            vis = re.search(r'visible\s*=\s*\{(.*?)\n\t\t\}', body, re.S).group(1)
            av = re.search(r'available\s*=\s*\{(.*?)\n\t\t\}', body, re.S).group(1)
            self.assertNotIn('has_stability < 0.45', vis, name)
            self.assertNotIn('_crisis_active', vis, name)
            self.assertIn('has_idea = DHGE_v670c_backlash_', vis, name)
            self.assertIn('has_specific_amount_of_money = yes', av, name)
            self.assertNotIn('has_political_power', av, name)
        prc_txt = (ROOT / 'mod/common/national_focus/DHGE_prc_focus.txt').read_text(encoding='utf-8')
        for tt in ('DHGE_unlock_PRC_wangming_tt', 'DHGE_unlock_PRC_zhou_tt', 'DHGE_unlock_PRC_guotao_tt'):
            self.assertIn(f'tooltip = {tt}', prc_txt)
        req_flags = [
            'DHGE_unlock_PRC_wangming', 'DHGE_unlock_PRC_zhou', 'DHGE_unlock_PRC_guotao',
            'DHGE_prc_peaceful_coalition_agreed', 'DHGE_act2_active',
            'DHGE_CHI_act3_loaded', 'DHGE_CHI_act4_loaded', 'DHGE_prc_act4_started',
            'DHGE_prc_fujian_event_fired', 'DHGE_prc_fujian_saved_soviet',
            'DHGE_prc_long_march_active', 'DHGE_prc_long_march_handled', 'DHGE_prc_long_march_started',
            'DHGE_prc_phase3_unlocked', 'DHGE_prc_phase4_unlocked', 'DHGE_prc_phase5_unlocked',
            'DHGE_v630_1950_bookmark_active', 'DHGE_xian_settled',
        ]
        for fk in req_flags:
            self.assertIn(fk, zh, f'Missing ZH {fk}')
            self.assertIn(fk, en, f'Missing EN {fk}')


if __name__ == '__main__':
    unittest.main(verbosity=2)
