"""Phase 3 (lane POLFIN): politics and finance tabs of the strategic hub; their decisions become AI-only.

    python -X utf8 tools/test_v680_POLFIN.py
"""

from __future__ import annotations

import hashlib
import re
import sys
import unittest
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
MOD = PROJECT_ROOT / "mod"
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import test_v660_gui_fit as fit  # noqa: E402
from _paths import skip_unless_assets, skip_unless_worktree_eol  # noqa: E402
import test_v670_S as style  # noqa: E402

GUI = "interface/DHGE_v680_polfin.gui"
SGUI = "common/scripted_guis/DHGE_v680_polfin_gui.txt"
EFFECTS = "common/scripted_effects/DHGE_v680_polfin_effects.txt"
TRIGGERS = "common/scripted_triggers/DHGE_v680_polfin_triggers.txt"
LOC = {
    "simp_chinese": "localisation/simp_chinese/DHGE_v680_polfin_l_simp_chinese.yml",
    "english": "localisation/english/DHGE_v680_polfin_l_english.yml",
}
LANE_FILES = [GUI, SGUI, EFFECTS, TRIGGERS, *LOC.values()]
WINDOWS = {"DHGE_v680_pol_tab_window": 1, "DHGE_v680_fin_tab_window": 2}
DEC = "common/decisions/"
DELETED = {
    "DHGE_v230_laws_toggle_hide_dec": "DHGE_v230_expanded_laws_decisions",
    "DHGE_v230_laws_toggle_show_dec": "DHGE_v230_expanded_laws_decisions",
    "DHGE_v470_autofiscal_cycle_dec": "DHGE_v470_economy_decisions",
}
# The category's own visible block, which the hub button has to respect as well.
NOT_OPTIMISED = "NOT = { has_country_flag = DH_Country_Optimised }"
NOT_PASSIVE = "NOT = { has_idea = DHGE_colonial_passive_admin }"
CAT_GATES = {
    "DHGE_v230_expanded_laws_decisions": [NOT_OPTIMISED, NOT_PASSIVE],
    "DHGE_v270_interest_groups_decisions": ["check_variable = { num_owned_states > 0 }", NOT_OPTIMISED, NOT_PASSIVE],
    "DHGE_v260_major_contracts_decisions": [NOT_OPTIMISED],
}
# (decision, file, hub id, PP cost, cooldown-flag days (None = once), then sha1[:12] fingerprints taken
# from the files before the move: ai_will_do, complete_effect (without log), visible + available
# (without is_ai and the old player collapse flag)).
MOVED = [
    ("DHGE_v230_expedite_mob_transition_dec", "DHGE_v230_expanded_laws_decisions", "pol_mob_expedite", 40, 180, "ff6732e56268", "4da41bf51972", "b1eeddc51370"),
    ("DHGE_enact_fuel_unrestricted_dec", "DHGE_v230_expanded_laws_decisions", "pol_fuel_unrestricted", 25, 60, "c3056573932e", "fdbfa857a7b0", "7e45162b2003"),
    ("DHGE_enact_fuel_voluntary_dec", "DHGE_v230_expanded_laws_decisions", "pol_fuel_voluntary", 35, 60, "c1d04a556421", "d33b8bf434cd", "ad9daf7caca4"),
    ("DHGE_enact_fuel_rationed_dec", "DHGE_v230_expanded_laws_decisions", "pol_fuel_rationed", 50, 60, "680aaccc9128", "77953dba2364", "4f69cf4b8af6"),
    ("DHGE_enact_fuel_emergency_dec", "DHGE_v230_expanded_laws_decisions", "pol_fuel_emergency", 65, 90, "1e3c0ffcc0e0", "d589e0d6458d", "acfa5438b299"),
    ("DHGE_enact_training_minimal_dec", "DHGE_v230_expanded_laws_decisions", "pol_train_minimal", 35, 90, "a873e66c61d1", "af104ade3bb8", "6025de3c43d3"),
    ("DHGE_enact_training_standard_dec", "DHGE_v230_expanded_laws_decisions", "pol_train_standard", 25, 60, "2f6b8b432736", "f1338a7862ac", "3a556f3efec9"),
    ("DHGE_enact_training_thorough_dec", "DHGE_v230_expanded_laws_decisions", "pol_train_thorough", 50, 90, "a27f5f50ea82", "0b1f5ea19881", "78a0b19a6dfa"),
    ("DHGE_enact_training_elite_dec", "DHGE_v230_expanded_laws_decisions", "pol_train_elite", 75, 120, "c997131ae6e2", "f81dff760447", "c3db518bc855"),
    ("DHGE_enact_press_free_dec", "DHGE_v230_expanded_laws_decisions", "pol_press_free", 35, 90, "c997131ae6e2", "1f23efa83ca7", "186148d0ddfd"),
    ("DHGE_enact_press_wartime_censor_dec", "DHGE_v230_expanded_laws_decisions", "pol_press_censor", 45, 90, "e4cb34e9e79e", "b40956725f98", "2e3a402219fe"),
    ("DHGE_enact_press_state_security_dec", "DHGE_v230_expanded_laws_decisions", "pol_press_security", 60, 120, "c997131ae6e2", "ef923011237c", "ada708941bee"),
    ("DHGE_enact_colonial_autonomy_dec", "DHGE_v230_expanded_laws_decisions", "pol_col_autonomy", 45, 120, "b130f49d1ec8", "4362c299d259", "b2fdb9963b85"),
    ("DHGE_enact_colonial_direct_rule_dec", "DHGE_v230_expanded_laws_decisions", "pol_col_direct", 40, 120, "c997131ae6e2", "be9d8d3d144c", "205a250e5a84"),
    ("DHGE_enact_colonial_extraction_dec", "DHGE_v230_expanded_laws_decisions", "pol_col_extraction", 55, 120, "c997131ae6e2", "6a1e8a45e1bd", "c914351cd838"),
    ("DHGE_enact_labor_peacetime_dec", "DHGE_v230_expanded_laws_decisions", "pol_labor_peacetime", 30, 90, "d8d1a6fece25", "20e42d4c3df8", "58ee499cced9"),
    ("DHGE_enact_labor_extended_shifts_dec", "DHGE_v230_expanded_laws_decisions", "pol_labor_shifts", 50, 90, "0005c5520755", "ebbe7df93b0b", "22c8a136d38b"),
    ("DHGE_enact_labor_total_conscription_dec", "DHGE_v230_expanded_laws_decisions", "pol_labor_conscription", 75, 120, "081f99778a29", "43a15f3b81aa", "c3f35ac9a4d5"),
    ("DHGE_v270_ig_ind_consult", "DHGE_v270_interest_groups_decisions", "pol_ig_ind_consult", 20, 180, "076efb526ea3", "40cdeca8e533", "7ee56a9111e3"),
    ("DHGE_v270_ig_ind_subsidize", "DHGE_v270_interest_groups_decisions", "pol_ig_ind_subsidize", 25, 180, "51d20d5e0db3", "0ec9c257a0e8", "3bd5bbd2c6e6"),
    ("DHGE_v270_ig_ind_coopt", "DHGE_v270_interest_groups_decisions", "pol_ig_ind_coopt", 40, 180, "7bfbcea295ac", "9c64033c5be8", "ec8fe1b2f479"),
    ("DHGE_v270_ig_ind_curb", "DHGE_v270_interest_groups_decisions", "pol_ig_ind_curb", 25, 180, "623a06e48fe9", "d81ae44f8541", "b9880a923f8a"),
    ("DHGE_v270_ig_mil_consult", "DHGE_v270_interest_groups_decisions", "pol_ig_mil_consult", 20, 180, "741e5bdeba2a", "23d5245be4fe", "86439513b714"),
    ("DHGE_v270_ig_mil_subsidize", "DHGE_v270_interest_groups_decisions", "pol_ig_mil_subsidize", 25, 180, "bf163ffe981d", "072e65c85e98", "caf44cb93020"),
    ("DHGE_v270_ig_mil_coopt", "DHGE_v270_interest_groups_decisions", "pol_ig_mil_coopt", 40, 180, "02ef04dfd62f", "6d805272a21f", "026611368409"),
    ("DHGE_v270_ig_mil_curb", "DHGE_v270_interest_groups_decisions", "pol_ig_mil_curb", 25, 180, "c1a917057c15", "b721f6d60ae0", "4d500a329168"),
    ("DHGE_v270_ig_lab_consult", "DHGE_v270_interest_groups_decisions", "pol_ig_lab_consult", 20, 180, "2c1d1cd6c81b", "e749de89a174", "d8f27a946438"),
    ("DHGE_v270_ig_lab_subsidize", "DHGE_v270_interest_groups_decisions", "pol_ig_lab_subsidize", 25, 180, "a68f6b27011f", "4453abcb5b8f", "606baa97a275"),
    ("DHGE_v270_ig_lab_coopt", "DHGE_v270_interest_groups_decisions", "pol_ig_lab_coopt", 40, 180, "7bfbcea295ac", "0d646da7e4e2", "acf8a021c156"),
    ("DHGE_v270_ig_lab_curb", "DHGE_v270_interest_groups_decisions", "pol_ig_lab_curb", 25, 180, "8d8a70cf8223", "d434bbdbd9af", "bab784123acf"),
    ("DHGE_v270_ig_int_consult", "DHGE_v270_interest_groups_decisions", "pol_ig_int_consult", 20, 180, "076efb526ea3", "8d2ffb6d5245", "e668f8a99e09"),
    ("DHGE_v270_ig_int_subsidize", "DHGE_v270_interest_groups_decisions", "pol_ig_int_subsidize", 25, 180, "ceaf299c2b7b", "a483d1e6aa81", "ec88287675ac"),
    ("DHGE_v270_ig_int_coopt", "DHGE_v270_interest_groups_decisions", "pol_ig_int_coopt", 40, 180, "02ef04dfd62f", "a1679d77168e", "ff26ae7d69eb"),
    ("DHGE_v270_ig_int_curb", "DHGE_v270_interest_groups_decisions", "pol_ig_int_curb", 25, 180, "5ee437bc5bb5", "0f756bcbca80", "e3efd33afb0f"),
    # v6.6: the tier feeds one cabinet recalculation. See test_v660a_cabinet for the per-tier deltas.
    ("DHGE_v320_cab_promote_tier", "DHGE_v320_cabinet_puppets_decisions", "pol_cab_promote", 75, 365, "c21905d52e50", "324a9d595c07", "811f7bdfdc59"),
    ("DHGE_v320_cab_synergy_charter", "DHGE_v320_cabinet_puppets_decisions", "pol_cab_charter", 50, 270, "259136a07d50", "2066d389d73e", "0cc607fd6c06"),
    ("DHGE_v330_cab_coalition_motion", "DHGE_v330_decisions", "pol_cab_coalition", 40, 365, "3b7ec523ed84", "55f77cace8c3", "a6313c176e43"),
    ("DHGE_v330_cab_inner_purge", "DHGE_v330_decisions", "pol_cab_purge", 50, 365, "72d1e449515f", "f18bbf402475", "12b60d599c3f"),
    ("DHGE_v330_partisan_rail_security", "DHGE_v330_decisions", "pol_rail_security", 25, 270, "016e55c78f6f", "5df1224d0322", "94fdd6ddad78"),
    ("DHGE_v320_presc_keynesian", "DHGE_v320_economy_decisions", "fin_presc_keynesian", 35, None, "b2e88ebc384a", "5d56874c606c", "757e8a94ca4b"),
    ("DHGE_v320_presc_gold_orthodox", "DHGE_v320_economy_decisions", "fin_presc_gold", 35, None, "c5c2d88e4d4b", "939cde32caef", "7596fd7b6b95"),
    ("DHGE_v320_presc_mefo_credit", "DHGE_v320_economy_decisions", "fin_presc_mefo", 35, None, "b280b9f33321", "ec6e2cbb1032", "a9e9af3f2846"),
    ("DHGE_v320_presc_five_year_surge", "DHGE_v320_economy_decisions", "fin_presc_fiveyear", 35, None, "5998e0beea28", "feb4288e1d86", "09ee789b7093"),
    ("DHGE_v320_presc_takahashi", "DHGE_v320_economy_decisions", "fin_presc_takahashi", 35, None, "a598b4c8c568", "25797262abfb", "948c69667a4d"),
    ("DHGE_v320_issue_war_bonds", "DHGE_v320_economy_decisions", "fin_war_bonds", 25, 240, "a2e0bbbba7ab", "7a7cdc6b534d", "65881f77da4e"),
    ("DHGE_v470_emergency_war_bond_tranche", "DHGE_v470_economy_decisions", "fin_war_bond_tranche", 35, 300, "6676621fc0c9", "cd84387b72cb", "0bf41bbde90a"),
    ("DHGE_v320_redeem_sovereign_bonds", "DHGE_v320_economy_decisions", "fin_redeem", 15, 180, "4a0601b2a245", "a81472eea874", "caa056eac37a"),
    ("DHGE_v320_imf_emergency_restructure", "DHGE_v320_economy_decisions", "fin_imf", 50, 365, "8059bb8224be", "5d5374f88011", "6d8071fb056a"),
    ("DHGE_v320_surplus_infra_grant", "DHGE_v320_economy_decisions", "fin_infra_grant", 20, 180, "93021fec537d", "9e87f82923e2", "fa96dfa644d9"),
    ("DHGE_v320_surplus_factory_stimulus", "DHGE_v320_economy_decisions", "fin_factory", 25, 240, "79f3b0df4e20", "e7a47270d237", "bf74c2fc4c79"),
    ("DHGE_v320_research_grant_funding", "DHGE_v320_economy_decisions", "fin_research", 20, 240, "166de1d4210c", "369308a95432", "57d7e4e2437d"),
    ("DHGE_v320_spot_arms_purchase", "DHGE_v320_economy_decisions", "fin_arms", 15, 180, "6dfe107582fa", "77a68f5c0584", "594b9df5b5a8"),
    ("DHGE_v320_merchant_convoy_charter", "DHGE_v320_economy_decisions", "fin_convoy", 15, 180, "427992888d28", "2e17d61ecb2d", "56ccbb0cb6d4"),
    ("DHGE_v320_strategic_fuel_stockpile", "DHGE_v320_economy_decisions", "fin_fuel", 15, 180, "f093da84f6e5", "00dfff05283f", "de7759cc4fdc"),
    ("DHGE_v320_wartime_rationing_decree", "DHGE_v320_economy_decisions", "fin_rationing", 20, 365, "c487d56d6593", "fbd177988dde", "dc7d5f6b6867"),
    ("DHGE_v320_allied_treasury_lend_lease", "DHGE_v320_economy_decisions", "fin_ally_grant", 20, 180, "62551c7c19da", "baab00897074", "603f9994ca92"),
    ("DHGE_v470_settle_lend_lease_dec", "DHGE_v470_economy_decisions", "fin_settle_ll", 15, 180, "3e1857767499", "599bd6561eda", "2e3ef3a537d4"),
    ("DHGE_v470_join_bretton_woods_dec", "DHGE_v470_economy_decisions", "fin_bretton_woods", 25, None, "61a4d6913f82", "290986e73799", "9aae32170f33"),
    ("DHGE_v470_axis_clearing_dec", "DHGE_v470_economy_decisions", "fin_axis_clearing", 40, None, "b9e8f5df3034", "c5259ff9f247", "55755bb72487"),
    ("DHGE_ger_war_bonds_90d", "DHGE_v260_major_contracts_decisions", "fin_ger_war_bonds_90d", 25, 210, "6385624dac59", "cd34c258720f", "cbd1600b1456"),
    ("DHGE_ger_contract_krupp", "DHGE_v260_major_contracts_decisions", "fin_ger_contract_krupp", 25, 180, "cddb97bf9e4b", "da39a3ee5e6b", "d175c5249596"),
    ("DHGE_ger_contract_henschel_porsche", "DHGE_v260_major_contracts_decisions", "fin_ger_contract_henschel_porsche", 25, 180, "0c73aba3fd19", "da39a3ee5e6b", "198127be176d"),
    ("DHGE_ger_contract_messerschmitt_junkers", "DHGE_v260_major_contracts_decisions", "fin_ger_contract_messerschmitt_junkers", 25, 180, "311dfd646587", "da39a3ee5e6b", "dfee906109f6"),
    ("DHGE_ger_contract_blohm_voss", "DHGE_v260_major_contracts_decisions", "fin_ger_contract_blohm_voss", 25, 180, "3b8d87cd6fe0", "da39a3ee5e6b", "c78563b697db"),
    ("DHGE_sov_war_bonds_90d", "DHGE_v260_major_contracts_decisions", "fin_sov_war_bonds_90d", 25, 210, "6385624dac59", "5f4c820b3922", "037c62dd3332"),
    ("DHGE_sov_contract_uvz", "DHGE_v260_major_contracts_decisions", "fin_sov_contract_uvz", 25, 180, "cddb97bf9e4b", "da39a3ee5e6b", "f3ceb13a17bd"),
    ("DHGE_sov_contract_kirov_tula", "DHGE_v260_major_contracts_decisions", "fin_sov_contract_kirov_tula", 25, 180, "0c73aba3fd19", "da39a3ee5e6b", "0556378cc0b1"),
    ("DHGE_sov_contract_ilyushin_mig", "DHGE_v260_major_contracts_decisions", "fin_sov_contract_ilyushin_mig", 25, 180, "fa373a1ccbfa", "da39a3ee5e6b", "459a9f5e1920"),
    ("DHGE_sov_contract_nevsky", "DHGE_v260_major_contracts_decisions", "fin_sov_contract_nevsky", 25, 180, "bfc3eda289ec", "da39a3ee5e6b", "067e74c44c8b"),
    ("DHGE_eng_war_bonds_90d", "DHGE_v260_major_contracts_decisions", "fin_eng_war_bonds_90d", 25, 210, "6385624dac59", "68758eca7448", "67410a349620"),
    ("DHGE_eng_contract_vickers", "DHGE_v260_major_contracts_decisions", "fin_eng_contract_vickers", 25, 180, "414ce94c7547", "da39a3ee5e6b", "5845c7b776c3"),
    ("DHGE_eng_contract_rolls_royce", "DHGE_v260_major_contracts_decisions", "fin_eng_contract_rolls_royce", 25, 180, "619f20e5a331", "da39a3ee5e6b", "5337cb49173f"),
    ("DHGE_eng_contract_supermarine_hawker", "DHGE_v260_major_contracts_decisions", "fin_eng_contract_supermarine_hawker", 25, 180, "619f20e5a331", "da39a3ee5e6b", "e22bd1ab4f9b"),
    ("DHGE_eng_contract_shipyards", "DHGE_v260_major_contracts_decisions", "fin_eng_contract_shipyards", 25, 180, "0c73aba3fd19", "da39a3ee5e6b", "9053ca6de0ae"),
    ("DHGE_jap_war_bonds_90d", "DHGE_v260_major_contracts_decisions", "fin_jap_war_bonds_90d", 25, 210, "e4ea7277a642", "2e9d0d6816b9", "287dc919c8c4"),
    ("DHGE_jap_contract_mitsubishi", "DHGE_v260_major_contracts_decisions", "fin_jap_contract_mitsubishi", 25, 180, "3acf9dec1ffa", "da39a3ee5e6b", "e315f0258467"),
    ("DHGE_jap_contract_nakajima", "DHGE_v260_major_contracts_decisions", "fin_jap_contract_nakajima", 25, 180, "350a1dc0ec3c", "da39a3ee5e6b", "9430d56bf9dc"),
    ("DHGE_jap_contract_kawasaki", "DHGE_v260_major_contracts_decisions", "fin_jap_contract_kawasaki", 25, 180, "3acf9dec1ffa", "da39a3ee5e6b", "e3852e4089d4"),
    ("DHGE_jap_contract_osaka_sumitomo", "DHGE_v260_major_contracts_decisions", "fin_jap_contract_osaka_sumitomo", 25, 180, "350a1dc0ec3c", "da39a3ee5e6b", "5708917d1792"),
]


def sha(s: str) -> str:
    return hashlib.sha1(s.encode()).hexdigest()[:12]


def read(rel: str) -> str:
    raw = (MOD / rel).read_bytes()
    return (raw[3:] if raw.startswith(b"\xef\xbb\xbf") else raw).decode("utf-8").replace("\r\n", "\n")


def uncomment(text: str) -> str:
    return re.sub(r"#[^\n]*", "", text)


def block(text: str, key: str) -> str | None:
    """Body of the first `key = { ... }` (brace-matched), comments ignored."""
    text = uncomment(text)
    m = re.search(rf"(?m)(?<![A-Za-z0-9_.]){re.escape(key)}\s*=\s*\{{", text)
    if not m:
        return None
    depth, i = 0, m.end() - 1
    for j in range(i, len(text)):
        c = text[j]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return text[i + 1:j]
    return None


def top_level(body: str) -> str:
    """Only the depth-0 statements of a block body."""
    while re.search(r"\{[^{}]*\}", body):
        body = re.sub(r"\{[^{}]*\}", "", body)
    return body


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def lines(body: str | None) -> list[str]:
    """A block body as normalised depth-0 statements: `key op value` or `key op { ... }`."""
    toks = re.findall(r"\{|\}|[<>]=?|=|[^\s{}<>=]+", uncomment(body or ""))
    out, i = [], 0
    while i < len(toks):
        key, op = toks[i], toks[i + 1]
        j = i + 2
        if toks[j] == "{":
            depth = 0
            while True:
                depth += toks[j] == "{"
                depth -= toks[j] == "}"
                j += 1
                if depth == 0:
                    break
        else:
            j += 1
        out.append(" ".join(toks[i:j]))
        i = j
    return out


def load_loc(rel: str) -> dict[str, str]:
    out = {}
    for ln in read(rel).split("\n")[1:]:
        m = re.match(r'^\s+([A-Za-z0-9_.\-]+):\d*\s*"(.*)"\s*$', ln)
        if m:
            out[m.group(1)] = m.group(2)
    return out


# ------------------------------------------------------------------ scanners
def element_names(gui_text: str) -> set[str]:
    return set(re.findall(r'\bname\s*=\s*"(\w+)"', uncomment(gui_text)))


def missing_windows(sgui_text: str, gui_text: str) -> list[str]:
    names = element_names(gui_text)
    return [w for w in re.findall(r'\bwindow_name\s*=\s*"(\w+)"', uncomment(sgui_text)) if w not in names]


def gui_entries(sgui_text: str) -> list[str]:
    """Keys of every scripted GUI's triggers and effects blocks."""
    out = []
    for win in lines(block(sgui_text, "scripted_gui")):
        body = win[win.index("{") + 1:-1]
        for sec in ("triggers", "effects"):
            out += [s.split(" ", 1)[0] for s in lines(block(body, sec))]
    return out


def unknown_element_keys(sgui_text: str, gui_text: str) -> list[str]:
    """triggers/effects entries whose element is not in the .gui (or whose suffix is unknown)."""
    names = element_names(gui_text)
    out = []
    for key in gui_entries(sgui_text):
        el = re.sub(r"_(click_enabled|visible|click)$", "", key)
        if el == key or el not in names:
            out.append(key)
    return out


def defined_sprites(gfx_texts: list[str]) -> set[str]:
    out = set()
    for t in gfx_texts:
        out |= {n.lower() for n in re.findall(r'\bname\s*=\s*"(GFX_\w+)"', uncomment(t))}
    return out


def gfx_texts() -> list[str]:
    roots = [MOD / "interface"] + ([Path(fit.VANILLA) / "interface"] if fit.VANILLA else [])
    return [p.read_text(encoding="utf-8-sig", errors="replace") for r in roots if r.is_dir() for p in r.rglob("*.gfx")]


def undefined_sprites(gui_text: str, defined: set[str]) -> list[str]:
    used = re.findall(r'\b(?:quadTextureSprite|spriteType)\s*=\s*"(\w+)"', uncomment(gui_text))
    return sorted({s for s in used if s.lower() not in defined})


def loc_keys(gui_text: str) -> set[str]:
    return set(re.findall(r'\b(?:buttonText|text|pdx_tooltip)\s*=\s*"(\w+)"', uncomment(gui_text)))


def missing_loc(keys: set[str], cn: dict[str, str], en: dict[str, str]) -> list[str]:
    return sorted(f"{lang}:{k}" for k in keys for lang, d in (("cn", cn), ("en", en)) if k not in d)


def style_hits(cn: dict[str, str], en: dict[str, str]) -> list[str]:
    out = []
    for k, v in cn.items():
        out += [f"cn:{k}:{h}" for h in style.style_violations(v, "界面")]
    for k, v in en.items():
        out += [f"en:{k}:{h}" for h in style.english_violations(v, "界面")]
    return out


# A contract the Finance tab started stays visible to its owner while it runs:
# the click sets a 90-day `_act` flag before activate_decision.
ACT_OR_RE = re.compile(r"OR\s*=\s*\{\s*is_ai\s*=\s*yes\s+has_country_flag\s*=\s*DHGE_v680_fin_\w+_act\s*\}")


def not_ai_only(decision_body: str) -> list[str]:
    vis = block(decision_body, "visible")
    if vis is None:
        return ["no visible block"]
    vis = ACT_OR_RE.sub("is_ai = yes", vis)
    out = []
    if not re.search(r"\bis_ai\s*=\s*yes\b", top_level(vis)):
        out.append("visible lacks a top-level is_ai = yes")
    if re.search(r"\bis_ai\s*=\s*no\b", vis):
        out.append("visible still mentions is_ai = no")
    if re.search(r"\bis_ai\b", block(decision_body, "allowed") or ""):
        out.append("is_ai in allowed (checked once per game)")
    return out


FORBIDDEN_RE = re.compile(r"Claude|AI-assisted|作者|贡献者|\bv\d+\.\d+")


def forbidden_words(loc: dict[str, str]) -> list[str]:
    return sorted(k for k, v in loc.items() if FORBIDDEN_RE.search(v))


def clicks_without_dirty(sgui_text: str) -> list[str]:
    out = []
    for key in [k for k in gui_entries(sgui_text) if k.endswith("_click")]:
        if "add_to_variable = { DHGE_v680_hub_dirty = 1 }" not in norm(block(sgui_text, key) or ""):
            out.append(key)
    return out


def pp_problems(sgui_text: str, hub_id: str, cost: int, decision: str, timed: bool) -> list[str]:
    p = f"DHGE_v680_{hub_id}"
    need = f"has_political_power > {cost - 1}.99"
    out = []
    enabled = norm(block(sgui_text, f"{p}_btn_click_enabled") or "")
    if f"{p}_can_trigger = yes" not in enabled or need not in enabled:
        out.append(f"{p}: click_enabled lacks can_trigger or '{need}'")
    click = norm(block(sgui_text, f"{p}_btn_click") or "")
    limit = norm(block(click, "limit") or "")
    if f"{p}_can_trigger = yes" not in limit or need not in limit:
        out.append(f"{p}: click does not re-check conditions and cost")
    # activate_decision charges the decision's own cost; a manual charge on top bills the player twice.
    charges = re.findall(r"add_political_power = -\d", click)
    if timed and charges:
        out.append(f"{p}: click charges political power on top of the decision's own cost")
    if not timed and f"add_political_power = -{cost}" not in click:
        out.append(f"{p}: click does not charge {cost}")
    run = f"activate_decision = {decision}" if timed else f"{p}_effect = yes"
    if run not in click:
        out.append(f"{p}: click does not run '{run}'")
    return out


def buttons_without_tooltip(gui_text: str) -> list[str]:
    out = []
    for m in re.finditer(r"buttonType\s*=\s*\{", uncomment(gui_text)):
        body = block(uncomment(gui_text)[m.start():], "buttonType") or ""
        name = re.search(r'name\s*=\s*"(\w+)"', body)
        if not re.search(r'\bpdx_tooltip\s*=\s*"\w+"', body):
            out.append(name.group(1) if name else "?")
    return out


def bad_interface_names(rels: list[str], vanilla_names: set[str]) -> list[str]:
    out = []
    for rel in rels:
        if not rel.startswith("interface/"):
            continue
        name = rel.split("/")[-1]
        if not name.startswith("DHGE_v680_") or name.lower() in vanilla_names:
            out.append(rel)
    return out


def vanilla_interface_names() -> set[str]:
    d = Path(fit.VANILLA) / "interface" if fit.VANILLA else None
    if not d or not d.is_dir():
        return set()
    return {p.name.lower() for p in d.rglob("*") if p.suffix.lower() in (".gui", ".gfx")}


# ------------------------------------------------------------------ fixtures
class Fixtures(unittest.TestCase):
    def test_missing_windows(self):
        sg = 'x = { window_name = "A_win" }'
        self.assertEqual(missing_windows(sg, 'containerWindowType = { name = "B_win" }'), ["A_win"])
        self.assertEqual(missing_windows(sg, 'containerWindowType = { name = "A_win" }'), [])

    def test_unknown_element_keys(self):
        sg = "scripted_gui = { w = { visible = { x = 1 } triggers = { foo_btn_visible = { always = yes } } effects = { bar_click = { } } } }"
        self.assertEqual(unknown_element_keys(sg, 'name = "foo_btn"'), ["bar_click"])
        self.assertEqual(unknown_element_keys(sg, 'name = "foo_btn" name = "bar"'), [])

    def test_undefined_sprites(self):
        g = 'buttonType = { quadTextureSprite = "GFX_x" }'
        gfx = 'corneredTileSpriteType = { name = "GFX_x" borderSize = { x = 6 y = 6 } }'
        self.assertEqual(undefined_sprites(g, defined_sprites([gfx])), [])
        self.assertEqual(undefined_sprites(g, defined_sprites([gfx.replace("GFX_x", "GFX_z")])), ["GFX_x"])
        self.assertEqual(undefined_sprites(g, {"gfx_y"}), ["GFX_x"])
        self.assertEqual(undefined_sprites(g, {"gfx_x"}), [])

    def test_missing_loc_and_style(self):
        keys = loc_keys('buttonText = "K1" pdx_tooltip = "K2"')
        self.assertEqual(missing_loc(keys, {"K1": "a"}, {"K1": "a", "K2": "b"}), ["cn:K2"])
        self.assertEqual(missing_loc(keys, {"K1": "a", "K2": "b"}, {"K1": "a", "K2": "b"}), [])
        self.assertTrue(style_hits({"K": "一键兜底，第二幕开启"}, {}))
        self.assertTrue(style_hits({}, {"K": " ".join(["word"] * 30) + "."}))
        self.assertEqual(forbidden_words({"A": "Made by Claude.", "B": "制作：作者", "C": "Fine."}), ["A", "B"])
        self.assertEqual(style_hits({"K": "颁布这项法令。"}, {"K": "Enacts this law."}), [])

    def test_not_ai_only(self):
        self.assertTrue(not_ai_only("visible = { has_war = yes }"))
        self.assertTrue(not_ai_only("visible = { OR = { is_ai = yes has_war = yes } }"))
        self.assertTrue(not_ai_only("allowed = { is_ai = yes } visible = { is_ai = yes }"))
        self.assertTrue(not_ai_only("cost = 5"))
        self.assertEqual(not_ai_only("visible = { is_ai = yes has_war = yes }"), [])

    def test_clicks_without_dirty(self):
        bad = "scripted_gui = { w = { effects = { a_click = { set_variable = { x = 1 } } } } }"
        good = "scripted_gui = { w = { effects = { a_click = { add_to_variable = { DHGE_v680_hub_dirty = 1 } } } } }"
        self.assertEqual(clicks_without_dirty(bad), ["a_click"])
        self.assertEqual(clicks_without_dirty(good), [])

    def test_pp_problems(self):
        p = "DHGE_v680_pol_x"
        good = (f"{p}_btn_click_enabled = {{ {p}_can_trigger = yes has_political_power > 24.99 }}\n"
                f"{p}_btn_click = {{ if = {{ limit = {{ {p}_can_trigger = yes has_political_power > 24.99 }}"
                f" add_political_power = -25 {p}_effect = yes }} }}")
        self.assertEqual(pp_problems(good, "pol_x", 25, "D", False), [])
        self.assertEqual(len(pp_problems(good, "pol_x", 30, "D", False)), 3)
        self.assertEqual(len(pp_problems(good, "pol_x", 25, "D", True)), 2)
        timed = good.replace(f" add_political_power = -25 {p}_effect = yes", " activate_decision = D")
        self.assertEqual(pp_problems(timed, "pol_x", 25, "D", True), [])
        self.assertEqual(len(pp_problems(timed, "pol_x", 25, "D", False)), 2)
        unguarded = good.replace(" limit = {", " xlimit = {")
        self.assertEqual(len(pp_problems(unguarded, "pol_x", 25, "D", False)), 1)

    def test_buttons_without_tooltip(self):
        self.assertEqual(buttons_without_tooltip('buttonType = { name = "a" }'), ["a"])
        self.assertEqual(buttons_without_tooltip('buttonType = { name = "a" pdx_tooltip = "A_TT" }'), [])

    def test_bad_interface_names(self):
        self.assertEqual(bad_interface_names(["interface/topbar.gui"], {"topbar.gui"}), ["interface/topbar.gui"])
        self.assertEqual(bad_interface_names(["interface/DHGE_v680_x.gui"], {"dhge_v680_x.gui"}),
                         ["interface/DHGE_v680_x.gui"])
        self.assertEqual(bad_interface_names(["interface/DHGE_v680_x.gui", "common/x.txt"], {"topbar.gui"}), [])

    def test_lines(self):
        self.assertEqual(lines("a = b NOT = { c = d } e > 1"), ["a = b", "NOT = { c = d }", "e > 1"])
        self.assertEqual(lines("x = { y = { z = 1 } } date < 1940.1.1"), ["x = { y = { z = 1 } }", "date < 1940.1.1"])


# ------------------------------------------------------------------ live tree
class LiveTree(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gui = read(GUI)
        cls.sgui = read(SGUI)
        cls.eff = read(EFFECTS)
        cls.trig = read(TRIGGERS)
        cls.cn = load_loc(LOC["simp_chinese"])
        cls.en = load_loc(LOC["english"])
        cls.decs = {f: read(f"{DEC}{f}.txt") for f in {m[1] for m in MOVED} | set(DELETED.values())}

    def dec(self, key: str, file: str) -> str:
        body = block(self.decs[file], key)
        self.assertIsNotNone(body, key)
        return body

    # (a) every window exists, and the two tabs follow the hub contract
    def test_windows_exist_and_follow_hub_contract(self):
        self.assertEqual(missing_windows(self.sgui, self.gui), [])
        self.assertEqual(unknown_element_keys(self.sgui, self.gui), [])
        for win, tab in WINDOWS.items():
            body = norm(block(self.sgui, win) or "")
            self.assertIn(f'window_name = "{win}"', body)
            self.assertIn('parent_window_name = "DHGE_v680_hub_window"', body)
            self.assertIn("dirty = DHGE_v680_hub_dirty", body)
            self.assertIn("ai_enabled = { always = no }", body)
            self.assertIn("context_type = player_context", body)
            self.assertEqual(norm(block(body, "visible") or ""),
                             "is_ai = no check_variable = { DHGE_v680_hub_open = 1 } "
                             f"check_variable = {{ DHGE_v680_hub_tab = {tab} }}")
            win_gui = norm(self.gui[self.gui.index(f'name = "{win}"'):][:200])
            self.assertIn("position = { x = 16 y = 96 } size = { width = 728 height = 488 }", win_gui)
        self.assertEqual(clicks_without_dirty(self.sgui), [])
        self.assertEqual(buttons_without_tooltip(self.gui), [])
        # sub-pages switch only through element _visible: nested containers would ignore it
        self.assertEqual(uncomment(self.gui).count("containerWindowType"), 2)
        self.assertNotRegex(uncomment(self.sgui + self.eff), r"\b(meta_effect|update_daily|click_to_front|log\s*=)")

    # (b) sprites
    def test_sprites_defined(self):
        self.assertEqual(undefined_sprites(self.gui, defined_sprites(gfx_texts())), [])
        self.assertFalse((MOD / "interface/DHGE_v680_polfin.gfx").exists(), "no new sprite is needed")

    # (c) localisation
    def test_loc_both_languages_and_style(self):
        keys = loc_keys(self.gui)
        moved_names = {m[0] for m in MOVED}
        self.assertEqual(missing_loc(keys - moved_names, self.cn, self.en), [])
        # contract buttons reuse the decision names from the older loc files
        for k in keys & moved_names:
            self.assertIn(k, fit.load_loc("simp_chinese"), k)
            self.assertIn(k, fit.load_loc("english"), k)
        self.assertEqual(set(self.cn), set(self.en))
        self.assertEqual(style_hits(self.cn, self.en), [])
        self.assertEqual(forbidden_words(self.cn) + forbidden_words(self.en), [])
        for lang, rel in LOC.items():
            raw = (MOD / rel).read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), rel)
            self.assertNotIn(b"\r\n", raw, rel)
            self.assertTrue(read(rel).startswith(f"l_{lang}:"), rel)

    @skip_unless_assets(game=True, standalone=True)
    def test_labels_fit_their_boxes(self):
        bad = []
        lh = fit.line_height("hoi_16mbs")
        for m in re.finditer(r"(buttonType|instantTextBoxType) = \{(.*?)\n\t\t\}", self.gui, re.S):
            b = m.group(2)
            key = re.search(r'(?:buttonText|text) = "(\w+)"', b).group(1)
            if m.group(1) == "buttonType":
                w, max_lines = int(re.search(r"size = \{ x = (\d+)", b).group(1)) - 10, 1
            else:
                w = int(re.search(r"maxWidth = (\d+)", b).group(1))
                max_lines = max(1, int(re.search(r"maxHeight = (\d+)", b).group(1)) // lh)
            for lang in ("simp_chinese", "english"):
                v = fit.load_loc(lang)[key].replace("\\n", "\n")
                for cand in fit.expand(v, lang, None):
                    if len(fit.layout(cand, "hoi_16mbs", lang, w)) > max_lines:
                        bad.append(f"{lang}:{key}")
        self.assertEqual(bad, [])

    # (d) moved decisions: the AI keeps them unchanged, humans no longer see them
    def test_moved_decisions_ai_only_and_unchanged_for_ai(self):
        self.assertEqual(len(MOVED), 79)
        for dec, file, hub, cost, days, ai_fp, _, _ in MOVED:
            body = self.dec(dec, file)
            self.assertEqual(not_ai_only(body), [], dec)
            self.assertEqual(sha(norm(" ".join(lines(block(body, "ai_will_do"))))), ai_fp, f"{dec} ai_will_do")
            self.assertRegex(top_level(body), rf"\bcost\s*=\s*{cost}\b", dec)
            flag = f"DHGE_v680_{hub}_{'done' if days is None else 'cd'}"
            self.assertIn(f"NOT = {{ has_country_flag = {flag} }}", lines(block(body, "available")), dec)
            self.assertIn(f"DHGE_v680_{hub}_effect = yes", lines(block(body, "complete_effect")), dec)
            self.assertNotIn("DHGE_v230_laws_collapsed", body, dec)

    def test_effects_keep_the_old_result(self):
        for dec, _, hub, _, days, _, eff_fp, _ in MOVED:
            body = lines(block(self.eff, f"DHGE_v680_{hub}_effect"))
            flag = (f"set_country_flag = DHGE_v680_{hub}_done" if days is None else
                    f"set_country_flag = {{ flag = DHGE_v680_{hub}_cd value = 1 days = {days} }}")
            self.assertEqual(body[-1], flag, dec)
            self.assertEqual(sha(norm(" ".join(body[:-1]))), eff_fp, f"{dec} complete_effect")

    def test_hub_conditions_equal_decision_conditions(self):
        for dec, file, hub, _, days, _, _, cond_fp in MOVED:
            body = self.dec(dec, file)
            flag = f"NOT = {{ has_country_flag = DHGE_v680_{hub}_{'done' if days is None else 'cd'} }}"
            # AI-side speed gates repeated in visible (the cooldown flag) are not hub conditions.
            ai_gate = {"is_ai = yes", flag}
            vis = [s for s in lines(block(body, "visible")) if s not in ai_gate and not ACT_OR_RE.fullmatch(s)]
            avail = [s for s in lines(block(body, "available")) if s != flag]
            self.assertEqual(sha(norm(" ".join(vis + avail))), cond_fp, f"{dec} conditions drifted")
            want = CAT_GATES.get(file, []) + vis + avail + [flag]
            if re.search(r"\bdays_remove\b", top_level(body)):
                want.append(f"NOT = {{ has_decision = {dec} }}")
            self.assertEqual(lines(block(self.trig, f"DHGE_v680_{hub}_can_trigger")), want, dec)

    def test_timed_contracts_stay_visible_while_running(self):
        for dec, file, hub, _, _, _, _, _ in MOVED:
            body = self.dec(dec, file)
            if not re.search(r"\bdays_remove\b", top_level(body)):
                continue
            act = f"DHGE_v680_{hub}_act"
            self.assertIn(f"OR = {{ is_ai = yes has_country_flag = {act} }}", lines(block(body, "visible")), dec)
            click = norm(block(self.sgui, f"DHGE_v680_{hub}_btn_click") or "")
            want = f"set_country_flag = {{ flag = {act} value = 1 days = 90 }} activate_decision = {dec}"
            self.assertIn(want, click, dec)

    def test_deleted_player_toggles_gone(self):
        for key, file in DELETED.items():
            self.assertIsNone(block(self.decs[file], key), key)

    # (e) one hub button per moved decision, charging the decision's PP cost exactly once
    def test_every_moved_decision_has_a_button(self):
        names = element_names(self.gui)
        for dec, file, hub, cost, _, _, _, _ in MOVED:
            self.assertIn(f"DHGE_v680_{hub}_btn", names, dec)
            timed = bool(re.search(r"\bdays_remove\b", top_level(self.dec(dec, file))))
            self.assertEqual(pp_problems(self.sgui, hub, cost, dec, timed), [], dec)
            self.assertIn(f"§Y{cost}§!", self.cn[f"DHGE_V680_{hub.upper()}_TT"], dec)
            self.assertIn(f"§Y{cost}§!", self.en[f"DHGE_V680_{hub.upper()}_TT"], dec)

    def test_depression_options_hidden_from_ineligible_countries(self):
        # The decision's own visible gate (government or tag) hides a remedy, not greys it out.
        for dec, file, hub, _, _, _, _, _ in MOVED:
            if not hub.startswith("fin_presc_"):
                continue
            vis = [s for s in lines(block(self.dec(dec, file), "visible"))
                   if s != "is_ai = yes" and not s.startswith("date <") and "DHGE_v320_depression_rx_picked" not in s]
            self.assertTrue(vis, dec)
            shown = norm(block(self.sgui, f"DHGE_v680_{hub}_btn_visible") or "")
            for s in vis:
                self.assertIn(norm(s), shown, dec)

    def test_no_dynamic_lists(self):
        self.assertNotRegex(self.gui, r"gridboxType|listboxType|scrollbarType")
        self.assertNotRegex(self.sgui + self.eff + self.trig, r"\b(add_to_array|for_each_loop|while_loop_effect)\b")

    # (f) interface files
    @skip_unless_assets(game=True)
    def test_no_vanilla_named_interface_file(self):
        vanilla = vanilla_interface_names()
        self.assertTrue(vanilla, "vanilla interface folder not found")
        self.assertEqual(bad_interface_names(LANE_FILES, vanilla), [])
        for rel in LANE_FILES:
            self.assertTrue((MOD / rel).is_file(), rel)
        self.assertIsNone(re.search(r"[一-鿿]", self.gui), "raw CJK in a .gui file")


if __name__ == "__main__":
    unittest.main()
