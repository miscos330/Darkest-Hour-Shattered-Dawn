"""Domain base-patch module: v401_fixes (Shattered Dawn v4.0.1 Live-Test P1/P2/P3 & RK Unlock Patches).

Patches 81-84:
  - Patch 81: common/decisions/_Occupation_GER_decisions.txt — allow RMO/RKA/RTU/RUR/RSB to be formed
              during wartime occupation (not locked behind NOT = { has_war_with = SOV }) and raise
              base ai_will_do factor from 1 so historical/alt AI releases eastern RKs once anchor cities fall.
  - Patch 82: events/ITA_events.txt — gate ITA_Fall_of_Fascism.1 (prevent premature 1942-08 defection on a
              single stray landing), emit DHGE_ITA_ARMISTICE telemetry & SE #48 in ITA_Fall_of_Fascism.3,
              and cleanly peace ETH with ENG before ETH_Exile.1 fires.
  - Patch 83: events/ETH_events.txt — guard ETH_Exile.1 add_to_faction against adding ETH while at war
              with ENG / already in an enemy faction.
  - Patch 84: events/ENG_events.txt — guard retired ENG_Stanley_Baldwin (retire_character /
              add_country_leader_role) and remove ENG_George_V_Deputy before retire_character = ENG_George_V.
"""

from __future__ import annotations

import re
from pathlib import Path

from ._common import _check_braces_balanced, _read_text_meta, _write_text_meta

# Patch 83: events/ETH_events.txt (ETH_Exile.1 safe add_to_faction)
_P83_MARKER = "# [v4.0.1 Patch 83] safe ETH add_to_faction"
_P83_OLD = "\t\tfaction_leader = {\n\t\t\tadd_to_faction = ETH\n\t\t}"
_P83_NEW = (
    f"\t\t{_P83_MARKER}\n"
    "\t\tif = {\n"
    "\t\t\tlimit = { country_exists = ETH }\n"
    "\t\t\tETH = {\n"
    "\t\t\t\tif = { limit = { is_subject = yes NOT = { is_subject_of = ROOT } } OVERLORD = { end_puppet = ETH } }\n"
    "\t\t\t\tif = { limit = { is_in_faction = yes NOT = { is_in_faction_with = ROOT } } leave_faction = yes }\n"
    "\t\t\t\tif = { limit = { has_war_with = ROOT } white_peace = ROOT }\n"
    "\t\t\t}\n"
    "\t\t\tif = {\n"
    "\t\t\t\tlimit = { ETH = { is_in_faction = no NOT = { has_war_with = ROOT } } }\n"
    "\t\t\t\tfaction_leader = {\n"
    "\t\t\t\t\tif = { limit = { NOT = { has_war_with = ETH } } add_to_faction = ETH }\n"
    "\t\t\t\t}\n"
    "\t\t\t}\n"
    "\t\t}"
)

def _patch_v401_eth_exile_guard(out_mod: Path) -> int:
    fp = out_mod / "events/ETH_events.txt"
    if not fp.is_file():
        return 0
    text, _, nl = _read_text_meta(fp)
    if _P83_MARKER in text or _P83_OLD not in text:
        return 0
    new_text = text.replace(_P83_OLD, _P83_NEW, 1)
    assert _check_braces_balanced(new_text), "[Patch 83] ETH_events.txt unbalanced braces"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v401_eth_exile_guard(out_mod: Path) -> list[str]:
    fp = out_mod / "events/ETH_events.txt"
    if not fp.is_file():
        return []
    text, _, _ = _read_text_meta(fp)
    return [] if _P83_MARKER in text else ["[Patch 83] ETH_events.txt missing safe ETH add_to_faction guard"]


# Patch 85 (v4.0.3): common/decisions/GER_decisions.txt — guard add_resistance = 20 in GER_Plunder_* with has_resistance = yes
_P85_MARKER = "# [v4.0.3 Patch 85] has_resistance guard"
_P85_OLD = "\t\t\t\tadd_resistance = 20"
_P85_NEW = f"\t\t\t\t{_P85_MARKER}\n\t\t\t\tif = {{ limit = {{ has_resistance = yes }} add_resistance = 20 }}"


def _patch_v403_ger_plunder_resistance(out_mod: Path) -> int:
    fp = out_mod / "common/decisions/GER_decisions.txt"
    if not fp.is_file():
        return 0
    text, _, nl = _read_text_meta(fp)
    if _P85_MARKER in text or _P85_OLD not in text:
        return 0
    new_text = re.sub(r"(?m)^\t\t\t\tadd_resistance = 20[ \t]*$", _P85_NEW, text)
    if new_text == text:
        return 0
    assert _check_braces_balanced(new_text), "[Patch 85] GER_decisions.txt unbalanced braces"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v403_ger_plunder_resistance(out_mod: Path) -> list[str]:
    fp = out_mod / "common/decisions/GER_decisions.txt"
    if not fp.is_file():
        return []
    text, _, _ = _read_text_meta(fp)
    if re.search(r"(?m)^\t\t\t\tadd_resistance = 20[ \t]*$", text):
        return ["[Patch 85] GER_decisions.txt still has unguarded add_resistance = 20"]
    return [] if _P85_MARKER in text else ["[Patch 85] GER_decisions.txt missing has_resistance guard marker"]


# Patch 86 (v4.0.3): events/PRU_events.txt — historical 1941 Zarumilla War direction (PRU declares on ECU for 1737)
_P86_MARKER = "# [v4.0.3 Patch 86] PRU initiates war vs ECU"
_P86_OLD = (
    "\t\t\tECU = {\n"
    "\t\t\t\tif = {\n"
    "\t\t\t\t\tlimit = { is_in_faction = no }\n"
    "\t\t\t\t\tset_country_flag = DHGE_ecu_pru_local_war\n"
    "\t\t\t\t\tset_rule = { can_join_factions = no }\n"
    "\t\t\t\t}\n"
    "\t\t\t\tdeclare_war_on = {\n"
    "\t\t\t\t\ttarget = PRU\n"
    "\t\t\t\t\ttype = take_state\n"
    "\t\t\t\t\tgenerator = {\n"
    "\t\t\t\t\t\t1736\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t}\n"
    "\t\t\t\tcountry_event = {\n"
    "\t\t\t\t\tid = PRU_Ecuador_War.2\n"
    "\t\t\t\t\tdays = 1\n"
    "\t\t\t\t}\n"
    "\t\t\t}"
)
_P86_NEW = (
    f"\t\t\t{_P86_MARKER}\n"
    "\t\t\tECU = {\n"
    "\t\t\t\tif = {\n"
    "\t\t\t\t\tlimit = { is_in_faction = no }\n"
    "\t\t\t\t\tset_country_flag = DHGE_ecu_pru_local_war\n"
    "\t\t\t\t\tset_rule = { can_join_factions = no }\n"
    "\t\t\t\t}\n"
    "\t\t\t\tcountry_event = {\n"
    "\t\t\t\t\tid = PRU_Ecuador_War.2\n"
    "\t\t\t\t\tdays = 1\n"
    "\t\t\t\t}\n"
    "\t\t\t}\n"
    "\t\t\tif = {\n"
    "\t\t\t\tlimit = { country_exists = ECU NOT = { has_war_with = ECU } }\n"
    "\t\t\t\tdeclare_war_on = {\n"
    "\t\t\t\t\ttarget = ECU\n"
    "\t\t\t\t\ttype = take_state\n"
    "\t\t\t\t\tgenerator = { 1737 }\n"
    "\t\t\t\t}\n"
    "\t\t\t}"
)


def _patch_v403_pru_ecu_war_direction(out_mod: Path) -> int:
    fp = out_mod / "events/PRU_events.txt"
    if not fp.is_file():
        return 0
    text, _, nl = _read_text_meta(fp)
    if _P86_MARKER in text or _P86_OLD not in text:
        return 0
    new_text = text.replace(_P86_OLD, _P86_NEW, 1)
    assert _check_braces_balanced(new_text), "[Patch 86] PRU_events.txt unbalanced braces"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v403_pru_ecu_war_direction(out_mod: Path) -> list[str]:
    fp = out_mod / "events/PRU_events.txt"
    if not fp.is_file():
        return []
    text, _, _ = _read_text_meta(fp)
    return [] if _P86_MARKER in text else ["[Patch 86] PRU_events.txt missing PRU->ECU war direction fix"]


def apply_v401_fix_patches(out_mod: Path) -> int:
    return (
        _patch_v401_eth_exile_guard(out_mod)
        + _patch_v403_ger_plunder_resistance(out_mod)
        + _patch_v403_pru_ecu_war_direction(out_mod)
    )


def verify_v401_fix_patches(out_mod: Path) -> list[str]:
    errs: list[str] = []
    errs.extend(_verify_v401_eth_exile_guard(out_mod))
    errs.extend(_verify_v403_ger_plunder_resistance(out_mod))
    errs.extend(_verify_v403_pru_ecu_war_direction(out_mod))
    return errs


__all__ = [
    "apply_v401_fix_patches",
    "verify_v401_fix_patches",
]
