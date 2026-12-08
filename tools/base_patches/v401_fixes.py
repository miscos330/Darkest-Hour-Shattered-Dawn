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

# Patch 81: _Occupation_GER_decisions.txt (unlock wartime RMO/RKA/RTU/RUR/RSB + AI weight)
_P81_MARKER = "# [v4.0.1 Patch 81] wartime RK formation enabled"
_P81_OLD_NOT_WAR = "\t\t\tNOT = { has_war_with = SOV } # No contested states integration yet, would break the war if established during"
_P81_NEW_NOT_WAR = f"\t\t\t{_P81_MARKER}\n\t\t\talways = yes"
_P81_OLD_AI = (
    "\t\tai_will_do = {\n"
    "\t\t\tfactor = 1\n"
    "\t\t\tmodifier = {\n"
    "\t\t\t\tfactor = 2000\n"
    "\t\t\t\thas_global_flag = GER_Victory_in_the_East\n"
    "\t\t\t}\n"
    "\t\t}"
)
_P81_NEW_AI = (
    "\t\tai_will_do = {\n"
    "\t\t\tfactor = 60\n"
    "\t\t\tmodifier = {\n"
    "\t\t\t\tfactor = 0\n"
    "\t\t\t\thas_game_rule = { rule = DHGE_rule_axis_puppet_ai option = PLAYER_ONLY }\n"
    "\t\t\t}\n"
    "\t\t\tmodifier = {\n"
    "\t\t\t\tfactor = 50\n"
    "\t\t\t\thas_global_flag = GER_Victory_in_the_East\n"
    "\t\t\t}\n"
    "\t\t}"
)

# Patch 82: events/ITA_events.txt (ITA_Fall_of_Fascism.1 timing guard + .3 telemetry/SE #48/ETH peace)
_P82_MARKER_1 = "# [v4.0.1 Patch 82] prevent premature 1942 Italian defection"
_P82_OLD_1 = (
    "\t\t\t\tis_in_faction = yes\n"
    "\t\t\t}\n"
    "\t\t}\n"
    "\t\tNOT = {\n"
    "\t\t\thas_global_flag = GER_Victory_in_the_East\n"
    "\t\t\thas_global_flag = Fall_of_the_UK\n"
    "\t\t}"
)
_P82_V401_DATED_1 = (
    "\t\tOR = {\n"
    "\t\t\tsurrender_progress > 0.25\n"
    "\t\t\tNOT = { 2 = { is_controlled_by = ITA } }\n"
    "\t\t\tAND = {\n"
    "\t\t\t\tdate > 1943.6.15\n"
    "\t\t\t\tOR = {\n"
    "\t\t\t\t\tNOT = { 115 = { is_controlled_by = ITA } }\n"
    "\t\t\t\t\tsurrender_progress > 0.12\n"
    "\t\t\t\t}\n"
    "\t\t\t}\n"
    "\t\t\tAND = {\n"
    "\t\t\t\tis_historical_focus_on = no\n"
    "\t\t\t\tsurrender_progress > 0.15\n"
    "\t\t\t}\n"
    "\t\t}"
)
_P82_LOGIC_CORE = (
    "\t\tOR = {\n"
    "\t\t\tsurrender_progress > 0.22\n"
    "\t\t\tNOT = { 2 = { is_controlled_by = ITA } }\n"
    "\t\t\tAND = {\n"
    "\t\t\t\tNOT = { 115 = { is_controlled_by = ITA } }\n"
    "\t\t\t\tNOT = { 448 = { is_controlled_by_ROOT_or_ally = yes } }\n"
    "\t\t\t\tsurrender_progress > 0.10\n"
    "\t\t\t}\n"
    "\t\t}"
)
_P82_V431_MARKER = "# [v4.3.1 Patch 82b] require FRA fallen (or mid-1942+) & real 1943+ / severe mainland collapse"
_P82_LOGIC_V431 = (
    f"\t\t{_P82_V431_MARKER}\n"
    "\t\tOR = {\n"
    "\t\t\tAND = {\n"
    "\t\t\t\tis_historical_focus_on = yes\n"
    "\t\t\t\tOR = {\n"
    "\t\t\t\t\tNOT = { country_exists = FRA }\n"
    "\t\t\t\t\tFRA = { has_capitulated = yes }\n"
    "\t\t\t\t\tdate > 1942.6.1\n"
    "\t\t\t\t}\n"
    "\t\t\t\tOR = {\n"
    "\t\t\t\t\tsurrender_progress > 0.45\n"
    "\t\t\t\t\tAND = {\n"
    "\t\t\t\t\t\tNOT = { 115 = { is_controlled_by = ITA } }\n"
    "\t\t\t\t\t\tNOT = { 2 = { is_controlled_by = ITA } }\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t\tAND = {\n"
    "\t\t\t\t\t\tdate > 1943.5.1\n"
    "\t\t\t\t\t\tOR = {\n"
    "\t\t\t\t\t\t\tNOT = { 115 = { is_controlled_by = ITA } }\n"
    "\t\t\t\t\t\t\tsurrender_progress > 0.12\n"
    "\t\t\t\t\t\t}\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t}\n"
    "\t\t\t}\n"
    "\t\t\tAND = {\n"
    "\t\t\t\tis_historical_focus_on = no\n"
    "\t\t\t\tOR = {\n"
    "\t\t\t\t\tsurrender_progress > 0.25\n"
    "\t\t\t\t\tNOT = { 2 = { is_controlled_by = ITA } }\n"
    "\t\t\t\t}\n"
    "\t\t\t}\n"
    "\t\t}"
)
_P82_CASSIBILE_MARKER = "# [v4.3.1 Patch 82c] cancel delayed Cassibile armistice if ITA recovered mainland pre-1943.5"
_P82_OLD_CASSIBILE_HEAD = (
    "news_event = { # Cassibile Armistice\n"
    "\tid = ITA_Fall_of_Fascism.3\n"
    "\ttitle = ITA_Fall_of_Fascism.3.t\n"
    "\tdesc = ITA_Fall_of_Fascism.3.d\n"
    "\tpicture = GFX_news_ITA_Armistice_of_Cassibile\n"
    "\tis_triggered_only = yes\n"
    "\tmajor = yes\n"
)
_P82_NEW_CASSIBILE_HEAD = (
    _P82_OLD_CASSIBILE_HEAD
    + f"\t{_P82_CASSIBILE_MARKER}\n"
    "\ttrigger = {\n"
    "\t\tOR = {\n"
    "\t\t\tis_historical_focus_on = no\n"
    "\t\t\tdate > 1943.5.1\n"
    "\t\t\tNOT = { 2 = { is_controlled_by = ITA } }\n"
    "\t\t\tNOT = { 115 = { is_controlled_by = ITA } }\n"
    "\t\t\tITA = { surrender_progress > 0.15 }\n"
    "\t\t}\n"
    "\t}\n"
)
_P82_NEW_1 = (
    "\t\t\t\tis_in_faction = yes\n"
    "\t\t\t}\n"
    "\t\t}\n"
    f"\t\t{_P82_MARKER_1}\n"
    + _P82_LOGIC_V431
    + "\n\t\tNOT = {\n"
    "\t\t\thas_global_flag = GER_Victory_in_the_East\n"
    "\t\t\thas_global_flag = Fall_of_the_UK\n"
    "\t\t}"
)
_P82_OLD_3 = (
    "\t\t\t\t\tENG = {\n"
    "\t\t\t\t\t\tfaction_leader = {\n"
    "\t\t\t\t\t\t\tadd_to_faction = ITA\n"
    "\t\t\t\t\t\t}\n"
    "\t\t\t\t\t\tcountry_event = ETH_Exile.1\n"
    "\t\t\t\t\t}"
)
_P82_NEW_3 = (
    "\t\t\t\t\tlog = \"DHGE_ITA_ARMISTICE source=ITA_Fall_of_Fascism.3 date=[GetDateText]\"\n"
    "\t\t\t\t\tset_global_flag = { flag = DHGE_ita_armistice_recent value = 1 days = 7 }\n"
    "\t\t\t\t\tJAP = { if = { limit = { exists = yes } country_event = { id = DHGE_v420_arm.1 hours = 1 } } }\n"
    "\t\t\t\t\tif = { limit = { NOT = { has_global_flag = DHGE_se_48_fired } } DHGE_fire_super_event_48 = yes }\n"
    "\t\t\t\t\tif = {\n"
    "\t\t\t\t\t\tlimit = { country_exists = ETH ETH = { has_war_with = ENG } }\n"
    "\t\t\t\t\t\tETH = { if = { limit = { is_in_faction = yes } leave_faction = yes } white_peace = ENG }\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t\tENG = {\n"
    "\t\t\t\t\t\tfaction_leader = {\n"
    "\t\t\t\t\t\t\tadd_to_faction = ITA\n"
    "\t\t\t\t\t\t}\n"
    "\t\t\t\t\t\tcountry_event = ETH_Exile.1\n"
    "\t\t\t\t\t}"
)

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

# Patch 84: events/ENG_events.txt (Stanley Baldwin retired guards + George V Deputy cleanup)
_P84_MARKER_RET = "# [v4.0.1 Patch 84] Baldwin retire guard"
_P84_OLD_RET = "\t\tretire_character = ENG_Stanley_Baldwin"
_P84_NEW_RET = f"\t\t{_P84_MARKER_RET}\n\t\tif = {{ limit = {{ has_character = ENG_Stanley_Baldwin }} retire_character = ENG_Stanley_Baldwin }}"

_P84_MARKER_ADD = "# [v4.0.1 Patch 84] Baldwin leader role guard"
_P84_OLD_ADD = (
    "\t\telse = {\n"
    "\t\t\tadd_country_leader_role = {\n"
    "\t\t\t\tcharacter = ENG_Stanley_Baldwin"
)
_P84_NEW_ADD = (
    f"\t\telse_if = {{ {_P84_MARKER_ADD}\n"
    "\t\t\tlimit = { has_character = ENG_Stanley_Baldwin }\n"
    "\t\t\tadd_country_leader_role = {\n"
    "\t\t\t\tcharacter = ENG_Stanley_Baldwin"
)

_P84_MARKER_GV = "# [v4.0.1 Patch 84] George V Deputy cleanup"
_P84_OLD_GV = "\t\tretire_character = ENG_George_V\n\t\tadd_ideas = ENG_Edward_VIII_Deputy"
_P84_NEW_GV = (
    f"\t\t{_P84_MARKER_GV}\n"
    "\t\tif = { limit = { has_idea = ENG_George_V_Deputy } remove_ideas = ENG_George_V_Deputy }\n"
    "\t\tif = { limit = { has_character = ENG_George_V } retire_character = ENG_George_V }\n"
    "\t\tadd_ideas = ENG_Edward_VIII_Deputy"
)


def _patch_v401_ger_rks_wartime(out_mod: Path) -> int:
    fp = out_mod / "common/decisions/_Occupation_GER_decisions.txt"
    if not fp.is_file():
        return 0
    text, _, nl = _read_text_meta(fp)
    new_text = text
    if _P81_OLD_NOT_WAR in new_text:
        new_text = new_text.replace(_P81_OLD_NOT_WAR, _P81_NEW_NOT_WAR)
    _old_v401_date = "\t\t\tOR = { NOT = { has_war_with = SOV } date > 1941.10.1 }"
    if _old_v401_date in new_text:
        new_text = new_text.replace(_old_v401_date, "\t\t\talways = yes")
    if _P81_OLD_AI in new_text:
        new_text = new_text.replace(_P81_OLD_AI, _P81_NEW_AI)
    # Also catch any bare NOT = { has_war_with = SOV } right after available = { inside RMO/RKA/RTU/RUR/RSB
    if _P81_MARKER not in new_text:
        new_text = re.sub(
            r"(\t\t\t)NOT\s*=\s*\{\s*has_war_with\s*=\s*SOV\s*\}[^\n]*",
            f"\\1{_P81_MARKER}\n\\1always = yes",
            new_text,
        )
    if new_text == text:
        return 0
    assert _check_braces_balanced(new_text), "[Patch 81] _Occupation_GER_decisions.txt unbalanced braces"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v401_ger_rks_wartime(out_mod: Path) -> list[str]:
    fp = out_mod / "common/decisions/_Occupation_GER_decisions.txt"
    if not fp.is_file():
        return []
    text, _, _ = _read_text_meta(fp)
    errs: list[str] = []
    if _P81_MARKER not in text:
        errs.append("[Patch 81] _Occupation_GER_decisions.txt missing wartime RK unlock marker")
    if _P81_OLD_AI in text:
        errs.append("[Patch 81] _Occupation_GER_decisions.txt still has factor = 1 RK ai_will_do")
    return errs


def _patch_v401_ita_armistice_guard(out_mod: Path) -> int:
    fp = out_mod / "events/ITA_events.txt"
    if not fp.is_file():
        return 0
    text, _, nl = _read_text_meta(fp)
    new_text = text
    if _P82_MARKER_1 not in new_text and _P82_OLD_1 in new_text:
        new_text = new_text.replace(_P82_OLD_1, _P82_NEW_1, 1)
    if _P82_V401_DATED_1 in new_text:
        new_text = new_text.replace(_P82_V401_DATED_1, _P82_LOGIC_V431, 1)
    if _P82_V431_MARKER not in new_text and _P82_LOGIC_CORE in new_text:
        new_text = new_text.replace(_P82_LOGIC_CORE, _P82_LOGIC_V431, 1)
    if _P82_CASSIBILE_MARKER not in new_text and _P82_OLD_CASSIBILE_HEAD in new_text:
        new_text = new_text.replace(_P82_OLD_CASSIBILE_HEAD, _P82_NEW_CASSIBILE_HEAD, 1)
    if "DHGE_ITA_ARMISTICE source=ITA_Fall_of_Fascism.3" not in new_text and _P82_OLD_3 in new_text:
        new_text = new_text.replace(_P82_OLD_3, _P82_NEW_3, 1)
    if "DHGE_ITA_ARMISTICE source=ITA_Fall_of_Fascism.3" in new_text and "DHGE_v420_arm.1" not in new_text:
        new_text = new_text.replace(
            "\t\t\t\t\tlog = \"DHGE_ITA_ARMISTICE source=ITA_Fall_of_Fascism.3 date=[GetDateText]\"\n",
            "\t\t\t\t\tlog = \"DHGE_ITA_ARMISTICE source=ITA_Fall_of_Fascism.3 date=[GetDateText]\"\n"
            "\t\t\t\t\tset_global_flag = { flag = DHGE_ita_armistice_recent value = 1 days = 7 }\n"
            "\t\t\t\t\tJAP = { if = { limit = { exists = yes } country_event = { id = DHGE_v420_arm.1 hours = 1 } } }\n",
            1,
        )
    if new_text == text:
        return 0
    assert _check_braces_balanced(new_text), "[Patch 82] ITA_events.txt unbalanced braces"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v401_ita_armistice_guard(out_mod: Path) -> list[str]:
    fp = out_mod / "events/ITA_events.txt"
    if not fp.is_file():
        return []
    text, _, _ = _read_text_meta(fp)
    errs: list[str] = []
    if _P82_MARKER_1 not in text:
        errs.append("[Patch 82] ITA_events.txt missing ITA_Fall_of_Fascism.1 timing guard")
    if _P82_V431_MARKER not in text:
        errs.append("[Patch 82] ITA_events.txt missing [v4.3.1 Patch 82b] FRA/collapse gate")
    if _P82_CASSIBILE_MARKER not in text:
        errs.append("[Patch 82] ITA_events.txt missing [v4.3.1 Patch 82c] Cassibile recovery guard")
    if "DHGE_ITA_ARMISTICE source=ITA_Fall_of_Fascism.3" not in text:
        errs.append("[Patch 82] ITA_events.txt missing DHGE_ITA_ARMISTICE telemetry / SE #48")
    if "DHGE_v420_arm.1" not in text:
        errs.append("[Patch 82] ITA_events.txt missing DHGE_v420_arm.1 post-armistice JAP-SOV cleanup hook")
    return errs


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


def _patch_v401_eng_character_guards(out_mod: Path) -> int:
    fp = out_mod / "events/ENG_events.txt"
    if not fp.is_file():
        return 0
    text, _, nl = _read_text_meta(fp)
    new_text = text
    if _P84_MARKER_RET not in new_text and _P84_OLD_RET in new_text:
        new_text = new_text.replace(_P84_OLD_RET, _P84_NEW_RET)
    if _P84_MARKER_ADD not in new_text and _P84_OLD_ADD in new_text:
        new_text = new_text.replace(_P84_OLD_ADD, _P84_NEW_ADD, 1)
    if _P84_MARKER_GV not in new_text and _P84_OLD_GV in new_text:
        new_text = new_text.replace(_P84_OLD_GV, _P84_NEW_GV, 1)
    if new_text == text:
        return 0
    assert _check_braces_balanced(new_text), "[Patch 84] ENG_events.txt unbalanced braces"
    _write_text_meta(fp, new_text, force_bom=False, nl=nl)
    return 1


def _verify_v401_eng_character_guards(out_mod: Path) -> list[str]:
    fp = out_mod / "events/ENG_events.txt"
    if not fp.is_file():
        return []
    text, _, _ = _read_text_meta(fp)
    errs: list[str] = []
    if _P84_MARKER_RET not in text:
        errs.append("[Patch 84] ENG_events.txt missing Baldwin retire guard")
    if _P84_MARKER_ADD not in text:
        errs.append("[Patch 84] ENG_events.txt missing Baldwin leader role guard")
    if _P84_MARKER_GV not in text:
        errs.append("[Patch 84] ENG_events.txt missing George V Deputy cleanup")
    return errs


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
        _patch_v401_ger_rks_wartime(out_mod)
        + _patch_v401_ita_armistice_guard(out_mod)
        + _patch_v401_eth_exile_guard(out_mod)
        + _patch_v401_eng_character_guards(out_mod)
        + _patch_v403_ger_plunder_resistance(out_mod)
        + _patch_v403_pru_ecu_war_direction(out_mod)
    )


def verify_v401_fix_patches(out_mod: Path) -> list[str]:
    errs: list[str] = []
    errs.extend(_verify_v401_ger_rks_wartime(out_mod))
    errs.extend(_verify_v401_ita_armistice_guard(out_mod))
    errs.extend(_verify_v401_eth_exile_guard(out_mod))
    errs.extend(_verify_v401_eng_character_guards(out_mod))
    errs.extend(_verify_v403_ger_plunder_resistance(out_mod))
    errs.extend(_verify_v403_pru_ecu_war_direction(out_mod))
    return errs


__all__ = [
    "apply_v401_fix_patches",
    "verify_v401_fix_patches",
]
