"""Comprehensive offline verification for v6.6.0-D (Scientists, Academies, Facilities & Cooperation)."""
from __future__ import annotations

import glob
import os
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MOD = ROOT / 'mod'
TOOLS = ROOT / 'tools'
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import test_v670_S as style_linter  # noqa: E402

TS_FILE = MOD / 'common/technology_sharing/DHGE_v460_tech_sharing_groups.txt'
TS_DEC = MOD / 'common/decisions/DHGE_v660d_tech_sharing_decisions.txt'
TS_ON = MOD / 'common/on_actions/DHGE_v660d_tech_sharing_on_actions.txt'
TS_ZH = MOD / 'localisation/simp_chinese/DHGE_v660d_tech_sharing_l_simp_chinese.yml'
TS_EN = MOD / 'localisation/english/DHGE_v660d_tech_sharing_l_english.yml'

ACAD_CAT = MOD / 'common/decisions/categories/DHGE_v660d_academia_cat.txt'
ACAD_IDEAS = MOD / 'common/ideas/DHGE_v660d_academia_ideas.txt'
ACAD_LOC = MOD / 'common/scripted_localisation/DHGE_v660d_academia_loc.txt'
ACAD_EFF = MOD / 'common/scripted_effects/DHGE_v660d_academia_effects.txt'
ACAD_DEC = MOD / 'common/decisions/DHGE_v660d_academia_decisions.txt'
ACAD_EVT = MOD / 'events/DHGE_v660d_academia_events.txt'
ACAD_ZH = MOD / 'localisation/simp_chinese/DHGE_v660d_academia_l_simp_chinese.yml'
ACAD_EN = MOD / 'localisation/english/DHGE_v660d_academia_l_english.yml'

TAL_ON = MOD / 'common/on_actions/DHGE_v660d_talent_on_actions.txt'
TAL_EVT = MOD / 'events/DHGE_v660d_talent_events.txt'

SCI_V250 = MOD / 'common/characters/DHGE_v250_scientists.txt'
SCI_V460 = MOD / 'common/characters/DHGE_v460_scientists_naval_land.txt'
SCI_ON = MOD / 'common/on_actions/DHGE_v250_scientists_on_actions.txt'
SCI_EVT = MOD / 'events/DHGE_v250_scientist_events.txt'
FAC_ON = MOD / 'common/on_actions/DHGE_v460_world_facilities_on_actions.txt'
HIST_ITA = MOD / 'history/countries/ITA - Italy.txt'
HIST_USA = MOD / 'history/countries/USA - USA.txt'
HIST_DIR = MOD / 'history/countries'
STATES_DIR = MOD / 'history/states'
SP_DIR = MOD / 'common/special_projects/projects'
ST_DIR = MOD / 'common/scientist_traits'

LOC_RE = re.compile(r'^\s*([A-Za-z0-9_.\-]+):\d*\s*"(.*)"\s*(?:#.*)?$')


def parse_loc(path: Path) -> dict[str, str]:
    out = {}
    raw = path.read_text(encoding='utf-8-sig')
    for line in raw.splitlines():
        m = LOC_RE.match(line)
        if m:
            out[m.group(1)] = m.group(2)
    return out


def extract_block(text: str, marker: str) -> str:
    idx = text.find(marker)
    assert idx >= 0, f'Block marker not found: {marker}'
    brace = text.find('{', idx)
    assert brace >= 0
    depth = 0
    for i in range(brace, len(text)):
        if text[i] == '{':
            depth += 1
        elif text[i] == '}':
            depth -= 1
            if depth == 0:
                return text[idx:i + 1]
    raise AssertionError(f'Unclosed block for {marker}')


def find_state_file(state: str) -> Path | None:
    """The file the game loads: mod/ holds only the states it changes, the packaged base has the rest."""
    for folder in (STATES_DIR, ROOT / 'release_standalone/ShatteredDawn/history/states'):
        matches = [*folder.glob(f'{state}-*.txt'), *folder.glob(f'{state} *.txt')]
        if matches:
            return matches[0]
    return None


class V660DScienceTests(unittest.TestCase):
    def test_all_25_tech_sharing_groups_connected_and_fixed(self):
        ts_txt = TS_FILE.read_text(encoding='utf-8-sig')
        dec_txt = TS_DEC.read_text(encoding='utf-8-sig')
        on_txt = TS_ON.read_text(encoding='utf-8-sig')
        gids = re.findall(r'^\s*id\s*=\s*(DHGE_ts_\w+)', ts_txt, re.M)
        self.assertEqual(len(gids), 25)
        for gid in gids:
            self.assertIn(f'add_to_tech_sharing_group = {gid}', dec_txt, gid)
        # GER overlord fix
        rk_blk = extract_block(ts_txt, 'id = DHGE_ts_rk_colonial_infrastructure')
        self.assertIn('tag = GER', rk_blk)
        self.assertIn('num_subjects > 0', rk_blk)
        rk_dec = extract_block(dec_txt, 'DHGE_v660d_join_rk_colonial_infrastructure =')
        self.assertIn('tag = GER', rk_dec)
        # ENG Indian Ocean Commonwealth fix
        ioc_blk = extract_block(ts_txt, 'id = DHGE_ts_indian_ocean_commonwealth')
        self.assertIn('tag = ENG', ioc_blk)
        ioc_dec = extract_block(dec_txt, 'DHGE_v660d_join_indian_ocean_commonwealth =')
        self.assertIn('tag = ENG', ioc_dec)
        # 1946 nuclear liaison startup check matches alliance rule
        self.assertIn('is_in_faction_with = USA', on_txt)
        self.assertIn('is_in_faction_with = ENG', on_txt)
        # 3 deepened cooperation decisions present
        for d in ('DHGE_v660d_coop_joint_symposium', 'DHGE_v660d_coop_standard_gauges', 'DHGE_v660d_coop_guest_scholars'):
            self.assertIn(d, dec_txt)

    def test_88_scientists_unique_and_specializations_match(self):
        scis = []
        for sf in (SCI_V250, SCI_V460):
            txt = sf.read_text(encoding='utf-8-sig')
            for m in re.finditer(r'(DHGE_sci_\w+)\s*=\s*\{', txt):
                blk = extract_block(txt, f'{m.group(1)} =')
                traits = re.findall(r'traits\s*=\s*\{([^}]*)\}', blk)
                tlist = traits[0].split() if traits else []
                skills = re.findall(r'(specialization_\w+)\s*=\s*(\d+)', blk)
                scis.append((m.group(1), skills, tlist))
        self.assertEqual(len(scis), 88)

        # Cierva helicopter specialization fix
        cierva = [s for s in scis if s[0] == 'DHGE_sci_SPA_Juan_de_la_Cierva'][0]
        self.assertEqual([k for k, _ in cierva[1]], ['specialization_air'])

        # Project tag -> specialization map
        ptag_spec: dict[str, set[str]] = {}
        for pf in SP_DIR.glob('*.txt'):
            t = pf.read_text(encoding='utf-8-sig', errors='ignore')
            for m in re.finditer(r'(\bsp_\w+)\s*=\s*\{', t):
                b = extract_block(t, f'{m.group(1)} =')
                sp = re.search(r'specialization\s*=\s*(specialization_\w+)', b)
                if sp:
                    for tg in re.findall(r'sp_tag_\w+', b):
                        ptag_spec.setdefault(tg, set()).add(sp.group(1))
        trait_tags: dict[str, list[str]] = {}
        trait_specs: dict[str, set[str]] = {}
        for tf in ST_DIR.glob('*.txt'):
            t = tf.read_text(encoding='utf-8-sig', errors='ignore')
            for m in re.finditer(r'(\bscientist_trait_\w+)\s*=\s*\{', t):
                b = extract_block(t, f'{m.group(1)} =')
                tgs = re.findall(r'(sp_tag_\w+)_speed_factor', b)
                if tgs:
                    trait_tags[m.group(1)] = tgs
                sp_blk = re.search(r'specialization\s*=\s*\{([^}]*)\}', b)
                if sp_blk:
                    trait_specs[m.group(1)] = set(re.findall(r'specialization_\w+', sp_blk.group(1)))

        for cid, skills, tlist in scis:
            ss = {k for k, _ in skills}
            for tr in tlist:
                req = trait_specs.get(tr, set())
                if req:
                    self.assertTrue(ss & req, f'Trait spec mismatch {cid}: skills={skills} vs {tr} requires {req}')
                for tg in trait_tags.get(tr, []):
                    ps = ptag_spec.get(tg, set())
                    if ps:
                        self.assertTrue(ss & ps, f'Mismatch {cid}: {skills} vs {tr} ({ps})')

        # Unique recruit_character across history/countries/
        rec: dict[str, list[str]] = {}
        for hf in HIST_DIR.glob('*.txt'):
            t = hf.read_text(encoding='utf-8-sig', errors='ignore')
            for cid in re.findall(r'recruit_character\s*=\s*(DHGE_sci_\w+)', t):
                rec.setdefault(cid, []).append(hf.name)
        all_ids = {s[0] for s in scis}
        for cid in all_ids:
            self.assertEqual(len(rec.get(cid, [])), 1, f'{cid} -> {rec.get(cid)}')
        self.assertEqual(rec['DHGE_sci_USA_Enrico_Fermi'], ['ITA - Italy.txt'])

    def test_22_facilities_states_and_provinces_valid(self):
        fac_txt = FAC_ON.read_text(encoding='utf-8-sig')
        dec_txt = ACAD_DEC.read_text(encoding='utf-8-sig')
        # Check all add_building_construction blocks in facilities on_actions and CZE/SWE decisions
        pairs = re.findall(
            r'(\d+)\s*=\s*\{[^{}]*(?:\{[^{}]*\}[^{}]*)*add_building_construction\s*=\s*\{\s*type\s*=\s*(\w+_facility)\s+level\s*=\s*1\s+province\s*=\s*(\d+)',
            fac_txt + '\n' + dec_txt,
        )
        self.assertGreaterEqual(len(pairs), 22)
        for st, ftype, prov in pairs:
            state_file = find_state_file(st)
            self.assertIsNotNone(state_file, f'Missing state file for {st} ({ftype})')
            t = state_file.read_text(encoding='utf-8-sig', errors='ignore')
            pm = re.search(r'provinces\s*=\s*\{([^}]*)\}', t)
            provs = set(pm.group(1).split()) if pm else set()
            self.assertIn(prov, provs, f'Province {prov} not in state {st} ({ftype})')

    def test_zero_performance_debt_and_guards(self):
        for p in (TS_DEC, TS_ON, ACAD_CAT, ACAD_IDEAS, ACAD_LOC, ACAD_EFF, ACAD_DEC, ACAD_EVT, TAL_ON, TAL_EVT, SCI_ON, SCI_EVT):
            txt = p.read_text(encoding='utf-8-sig')
            code = '\n'.join(l.split('#', 1)[0] for l in txt.splitlines())
            self.assertNotIn('on_daily', code, f'on_daily found in {p.name}')
            self.assertNotIn('meta_effect', code, f'meta_effect found in {p.name}')
            self.assertNotIn('meta_trigger', code, f'meta_trigger found in {p.name}')
            self.assertNotIn('recruit_character', code, f'recruit_character found in {p.name}')
            bad_ideo = re.search(r'has_government\s*=\s*(fascism|communism|neutrality)\b', code)
            self.assertIsNone(bad_ideo, f'Invalid vanilla ideology token in {p.name}: {bad_ideo}')

        for ep in (ACAD_EVT, TAL_EVT, SCI_EVT):
            code = '\n'.join(l.split('#', 1)[0] for l in ep.read_text(encoding='utf-8-sig').splitlines())
            n_evt = len(re.findall(r'^country_event\s*=\s*\{', code, re.M))
            n_trig = len(re.findall(r'\bis_triggered_only\s*=\s*yes\b', code))
            self.assertEqual(n_evt, n_trig, f'Non-triggered event in {ep.name}: {n_evt} vs {n_trig}')
            self.assertNotIn('mean_time_to_happen', code, f'MTTH found in {ep.name}')

        # CHI wartime choice must not overlap 6.6 A Academia Sinica evacuation
        chi_blk = extract_block(ACAD_DEC.read_text(encoding='utf-8-sig'), 'DHGE_v660d_wartime_faculty_choice =')
        self.assertIn('NOT = { tag = CHI }', chi_blk)

        # Fermi exile checks USA not fascist before moving
        sci3 = extract_block(SCI_EVT.read_text(encoding='utf-8-sig'), 'id = DHGE_v250_sci.3')
        self.assertIn('NOT = { has_government = fascist }', sci3)
        # Osoaviakhim transfers a German scientist to SOV
        sci8 = extract_block(SCI_EVT.read_text(encoding='utf-8-sig'), 'id = DHGE_v250_sci.8')
        self.assertIn('target_country = SOV', sci8)

    def test_cross_era_scientist_startup_routing(self):
        on_txt = SCI_ON.read_text(encoding='utf-8-sig')
        for cid in (
            'DHGE_sci_USA_Enrico_Fermi',
            'DHGE_sci_HUN_John_von_Neumann',
            'DHGE_sci_CZE_Georg_Placzek',
            'DHGE_sci_GER_Wernher_von_Braun',
            'DHGE_sci_GER_Hans_von_Ohain',
            'DHGE_sci_GER_Hellmuth_Walter',
            'DHGE_sci_GER_Werner_Heisenberg',
            'DHGE_sci_GER_Konrad_Zuse',
            'DHGE_sci_GER_Kurt_Tank',
            'DHGE_sci_GER_Hermann_Burkhardt',
            'DHGE_sci_POL_Marian_Rejewski',
        ):
            self.assertIn(f'character = {cid}', on_txt, cid)
            self.assertIn(f'has_character = {cid}', on_txt, cid)

    def test_bilingual_symmetry_and_style_gate(self):
        for zh_p, en_p in ((TS_ZH, TS_EN), (ACAD_ZH, ACAD_EN)):
            zh_raw = zh_p.read_bytes()
            en_raw = en_p.read_bytes()
            self.assertTrue(zh_raw.startswith(b'\xef\xbb\xbf'), f'Missing BOM: {zh_p.name}')
            self.assertFalse(zh_raw.startswith(b'\xef\xbb\xbf\xef\xbb\xbf'), f'Double BOM: {zh_p.name}')
            self.assertTrue(en_raw.startswith(b'\xef\xbb\xbf'), f'Missing BOM: {en_p.name}')
            self.assertFalse(en_raw.startswith(b'\xef\xbb\xbf\xef\xbb\xbf'), f'Double BOM: {en_p.name}')
            zh = parse_loc(zh_p)
            en = parse_loc(en_p)
            self.assertEqual(set(zh), set(en), f'Key mismatch in {zh_p.name}')

            for k, v in zh.items():
                if k == 'DHGE_v660d_tech_sharing_cat_desc' or k == 'DHGE_v660d_academia_cat_desc':
                    kind = '类别描述'
                elif k.endswith('_desc'):
                    kind = '决议描述'
                elif re.search(r'\.\d+\.t$', k):
                    kind = '事件标题'
                elif re.search(r'\.\d+\.d$', k):
                    kind = '事件描述'
                elif re.search(r'\.\d+\.[ab]$', k):
                    kind = '事件选项'
                elif k.startswith(('DHGE_v660d_acad_name_', 'DHGE_v660d_acad_doc_')):
                    continue
                elif k.endswith('_cat'):
                    kind = '界面'
                elif k.startswith(('DHGE_v660d_join_', 'DHGE_v660d_coop_', 'DHGE_v660d_charter_',
                                   'DHGE_v660d_reorient_', 'DHGE_v660d_launch_', 'DHGE_v660d_grant_',
                                   'DHGE_v660d_facility_', 'DHGE_v660d_wartime_', 'DHGE_v660d_host_',
                                   'DHGE_v660d_cze_', 'DHGE_v660d_swe_')):
                    kind = '决议名'
                else:
                    continue
                errs = style_linter.style_violations(v, kind)
                self.assertEqual(errs, [], f'{zh_p.name} {k} ({kind}): {errs} -> {v!r}')

    def test_every_mission_token_in_scripts_is_synchronized(self):
        used = {}
        for folder in ('common', 'events'):
            for path in (MOD / folder).rglob('*.txt'):
                text = re.sub(r'#.*', '', path.read_text(encoding='utf-8-sig', errors='replace'))
                for tok in re.findall(r'\bdays_mission_timeout@(\w+)', text):
                    used.setdefault(tok, path.name)
        known = set()
        for path in (MOD / 'common/synchronized_dynamic_tokens').glob('*.txt'):
            known |= set(re.sub(r'#.*', '', path.read_text(encoding='utf-8-sig')).split())
        self.assertIn('DHGE_crisis_stage_timer', used)
        self.assertEqual({k: v for k, v in used.items() if k not in known}, {})

    def test_texticons_and_mission_sync_tokens(self):
        gfx_path = MOD / 'interface/DHGE_v660d_texticons.gfx'
        self.assertTrue(gfx_path.is_file(), f'Missing {gfx_path}')
        gfx_txt = gfx_path.read_text(encoding='utf-8-sig')
        for name in ('GFX_special_project_texticon', 'GFX_special_project_breakthrough_texticon'):
            self.assertIn(f'name = "{name}"', gfx_txt)

        tok_path = MOD / 'common/synchronized_dynamic_tokens/DHGE_v660d_mission_tokens.txt'
        self.assertTrue(tok_path.is_file(), f'Missing {tok_path}')
        toks = {ln.strip() for ln in tok_path.read_text(encoding='utf-8-sig').splitlines() if ln.strip() and not ln.strip().startswith('#')}
        expected_toks = {
            'DHGE_rt_GER_wei_mission',
            'DHGE_rt_GER_red_mission',
            'DHGE_rt_GER_mil_mission',
            'DHGE_rt_GER_fin_mission',
            'DHGE_rt_GER_sa_mission',
            'DHGE_rt_SOV_white_mission',
            'DHGE_rt_CWL_mission',
            'DHGE_rt_RK_mission',
            'DHGE_rt_NAJ_mission',
            'DHGE_rt_USA_mission',
            'DHGE_v660c_pol_deadline',
        }
        self.assertEqual(expected_toks - toks, set(), f'Missing sync tokens: {sorted(expected_toks - toks)}')

    def test_1950_eng_startup_template_guard(self):
        startup_path = MOD / 'common/on_actions/DH_on_startup.txt'
        self.assertTrue(startup_path.is_file(), f'Missing {startup_path}')
        startup_txt = startup_path.read_text(encoding='utf-8-sig')
        eng_oob_path = MOD / 'history/units/DHGE_1950_ENG.txt'
        self.assertTrue(eng_oob_path.is_file(), f'Missing {eng_oob_path}')
        eng_oob_txt = eng_oob_path.read_text(encoding='utf-8-sig')
        self.assertNotIn('name = "Infantry Division"', eng_oob_txt)

        guard_re = re.compile(
            r'ENG\s*=\s*\{\s*is_ai\s*=\s*no\s+has_template\s*=\s*"Infantry Division"\s*\}\s*\}\s*'
            r'ENG\s*=\s*\{\s*set_division_template_lock\s*=\s*\{\s*division_template\s*=\s*"Infantry Division"\s+is_locked\s*=\s*yes\s*\}\s*'
            r'add_units_to_division_template\s*=\s*\{\s*template_name\s*=\s*"Infantry Division"\s*regiments\s*=\s*\{[^{}]*\}\s*\}\s*'
            r'set_division_template_lock\s*=\s*\{\s*division_template\s*=\s*"Infantry Division"\s+is_locked\s*=\s*no\s*\}\s*\}',
            re.S,
        )
        startup_code = re.sub(r'#[^\n]*', '', startup_txt)
        self.assertRegex(startup_code, guard_re, 'the engine refuses an unlocked template, and the player must get it back unlocked')
        all_calls = re.findall(r'add_units_to_division_template\s*=\s*\{', startup_txt)
        self.assertEqual(len(all_calls), 1, f'Unexpected extra add_units_to_division_template calls: {len(all_calls)}')

    def test_no_bare_flag_in_decision_available(self):
        zh = parse_loc(ACAD_ZH)
        en = parse_loc(ACAD_EN)
        for dp in (ACAD_DEC, TS_DEC):
            text = '\n'.join(l.split('#', 1)[0] for l in dp.read_text(encoding='utf-8-sig').splitlines())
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
                # Strip custom_trigger_tooltip / hidden_trigger sub-blocks before scanning for bare flags
                stripped = block
                for wrapper in ('custom_trigger_tooltip', 'hidden_trigger'):
                    while True:
                        wm = re.search(rf'\b{wrapper}\s*=\s*\{{', stripped)
                        if not wm:
                            break
                        ws = wm.end() - 1
                        wd = 0
                        we = ws
                        for j in range(ws, len(stripped)):
                            if stripped[j] == '{':
                                wd += 1
                            elif stripped[j] == '}':
                                wd -= 1
                                if wd == 0:
                                    we = j + 1
                                    break
                        inner = stripped[ws:we]
                        if wrapper == 'custom_trigger_tooltip':
                            tm = re.search(r'\btooltip\s*=\s*([A-Za-z0-9_]+)', inner)
                            self.assertIsNotNone(tm, f'Missing tooltip key in {dp.name}')
                            tkey = tm.group(1)
                            self.assertIn(tkey, zh, f'Missing ZH tooltip {tkey}')
                            self.assertIn(tkey, en, f'Missing EN tooltip {tkey}')
                        stripped = stripped[:wm.start()] + stripped[we:]
                bare = re.search(r'\bhas_(country|global)_flag\b', stripped)
                self.assertIsNone(bare, f'Bare flag trigger in available block of {dp.name}: {block!r}')


if __name__ == '__main__':
    unittest.main(verbosity=2)
