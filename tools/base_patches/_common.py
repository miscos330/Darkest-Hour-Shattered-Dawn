"""Idempotent post-merge base-layer patches for Darkest Hour: Shattered Dawn (v3.0.3).

Called automatically by ``tools/build_standalone_release.py``:
  - ``apply_all_base_patches(out_mod: Path) -> int``
  - ``verify_all_base_patches(out_mod: Path) -> list[str]``

Design invariants:
  1. 100% idempotent: a second call to ``apply_all_base_patches(out_mod)`` makes
     zero file writes and returns ``0``.
  2. Silently skips any target file/directory absent from ``out_mod`` so minimal
     synthetic fixtures in ``tools/test_tools.py`` stay green.
  3. Preserves original encoding/BOM (``.yml`` UTF-8 with BOM; ``.txt``/``.gui``/
     ``.gfx`` UTF-8 without BOM) and line endings (CRLF vs LF).
"""

from __future__ import annotations

import re
from pathlib import Path

UTF8_BOM = b"\xef\xbb\xbf"

FALLBACK_MINISTER_SPRITE = "GFX_idea_Generic_Minister"


# ---------------------------------------------------------------------------
# Encoding- and newline-preserving I/O helpers
# ---------------------------------------------------------------------------

def _read_text_meta(fp: Path) -> tuple[str, bool, str]:
    """Return (text_lf, has_bom, newline_seq)."""
    raw = fp.read_bytes()
    has_bom = raw.startswith(UTF8_BOM)
    body = raw[len(UTF8_BOM) :] if has_bom else raw
    nl = "\r\n" if b"\r\n" in body else "\n"
    text = body.decode("utf-8", errors="replace").replace("\r\n", "\n")
    return text, has_bom, nl


def _write_text_meta(fp: Path, text_lf: str, *, force_bom: bool, nl: str) -> None:
    payload = text_lf.replace("\n", nl).encode("utf-8")
    if force_bom:
        payload = UTF8_BOM + payload
    fp.write_bytes(payload)


def _find_matching_brace(text: str, open_idx: int) -> int:
    """Find index of matching '}' for '{' at open_idx, ignoring # comments and strings."""
    depth = 0
    in_str = False
    esc = False
    i = open_idx
    n = len(text)
    while i < n:
        ch = text[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == "#":
                nl = text.find("\n", i)
                if nl == -1:
                    return -1
                i = nl
            elif ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return i
        i += 1
    return -1


def _strip_comments(text: str) -> str:
    return re.sub(r"#[^\n]*", "", text)


def _check_braces_balanced(text: str) -> bool:
    """Return True iff '{' and '}' are strictly balanced outside # comments and string literals."""
    depth = 0
    in_str = False
    esc = False
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == "#":
                nl = text.find("\n", i)
                if nl == -1:
                    break
                i = nl
            elif ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth < 0:
                    return False
        i += 1
    return depth == 0 and not in_str


def _comment_lines_block(block: str) -> str:
    out_lines: list[str] = []
    for ln in block.split("\n"):
        if not ln.strip():
            out_lines.append(ln)
        elif ln.lstrip().startswith("#"):
            out_lines.append(ln)
        else:
            lead = ln[: len(ln) - len(ln.lstrip(" \t"))]
            out_lines.append(f"{lead}# {ln[len(lead):]}")
    return "\n".join(out_lines)


# ---------------------------------------------------------------------------
# Patch 9: common/characters/ Small Portrait Fixes
#   - MAN.txt: small portrait for MAN_Zheng_Xiaoxu, MAN_Zhang_Jinghui, MAN_Yu_Zhishan
#     + fix broken GFX_idea_Aisin_Gioro_Xiqia & GFX_idea_Masayuki_Yokoyama
#   - CHI.txt: small portrait for CHI_Chen_Cheng, CHI_He_Yingqin, CHI_Chen_Shaokun, CHI_Dai_Li
#   - All non-DHGE common/characters/*.txt: inject small = "GFX_idea_Generic_Minister"
#     for any character defining advisor = { ... } lacking small =
# ---------------------------------------------------------------------------

def _inject_small_into_char_block(cblk: str, *, ensure_civilian: bool = False) -> str:
    """Inject small = GFX_idea_Generic_Minister into a character block safely."""
    nc = _strip_comments(cblk)
    has_small = bool(re.search(r"\bsmall\s*=", nc))
    if has_small and not ensure_civilian:
        return cblk

    pm = re.search(r"(?m)^([ \t]*portraits\s*=\s*\{)", cblk)
    if not pm:
        # Character lacks portraits = { ... } completely (e.g. DNZ_Julius_Hoppenrath)
        brace_pos = cblk.find("{")
        if brace_pos < 0:
            return cblk
        insert_str = (
            "\n\t\tportraits = {\n"
            "\t\t\tcivilian = {\n"
            f'\t\t\t\tsmall = "{FALLBACK_MINISTER_SPRITE}"\n'
            "\t\t\t}\n"
            "\t\t}"
        )
        return cblk[: brace_pos + 1] + insert_str + cblk[brace_pos + 1 :]

    p_open = cblk.index("{", pm.start())
    p_close = _find_matching_brace(cblk, p_open)
    if p_close < 0:
        return cblk

    pblk = cblk[p_open : p_close + 1]
    new_pblk = pblk

    # Inject small = into each existing sub-block (civilian / army / navy) that lacks small =
    sub_matches = list(re.finditer(r"(?m)^([ \t]*)(civilian|army|navy)\s*=\s*\{", new_pblk))
    if sub_matches:
        # Process from right to left so offsets stay valid
        has_civ = any(sm.group(2) == "civilian" for sm in sub_matches)
        for sm in reversed(sub_matches):
            s_open = new_pblk.index("{", sm.start())
            s_close = _find_matching_brace(new_pblk, s_open)
            if s_close < 0:
                continue
            sblk = new_pblk[s_open : s_close + 1]
            if not re.search(r"\bsmall\s*=", _strip_comments(sblk)):
                indent = sm.group(1)
                ins = f'\n{indent}\tsmall = "{FALLBACK_MINISTER_SPRITE}"'
                new_pblk = new_pblk[: s_open + 1] + ins + new_pblk[s_open + 1 :]
        if ensure_civilian and not has_civ:
            # Also add civilian = { small = ... } for army/navy chars dynamically granted political advisor roles
            civ_block = (
                "\n\t\t\tcivilian = {\n"
                f'\t\t\t\tsmall = "{FALLBACK_MINISTER_SPRITE}"\n'
                "\t\t\t}"
            )
            new_pblk = new_pblk[:1] + civ_block + new_pblk[1:]
    else:
        # Empty portraits = {}
        civ_block = (
            "\n\t\t\tcivilian = {\n"
            f'\t\t\t\tsmall = "{FALLBACK_MINISTER_SPRITE}"\n'
            "\t\t\t}"
        )
        new_pblk = new_pblk[:1] + civ_block + new_pblk[1:]

    if new_pblk == pblk:
        return cblk
    return cblk[:p_open] + new_pblk + cblk[p_close + 1 :]


def _collect_dynamic_advisor_targets(out_mod: Path) -> set[str]:
    """Collect all character IDs targeted by add_advisor_role anywhere in out_mod scripts."""
    targets: set[str] = set()
    scan_dirs = (
        out_mod / "common/national_focus",
        out_mod / "events",
        out_mod / "common/decisions",
        out_mod / "common/scripted_effects",
        out_mod / "common/on_actions",
    )
    for sdir in scan_dirs:
        if not sdir.is_dir():
            continue
        for fp in sdir.rglob("*.txt"):
            txt = fp.read_text(encoding="utf-8-sig", errors="ignore")
            if "add_advisor_role" not in txt:
                continue
            nc = _strip_comments(txt)
            for am in re.finditer(r"\badd_advisor_role\s*=\s*\{", nc):
                a_close = _find_matching_brace(nc, am.end() - 1)
                if a_close < 0:
                    continue
                cm = re.search(r"\bcharacter\s*=\s*([A-Za-z0-9_]+)", nc[am.end() - 1 : a_close + 1])
                if cm:
                    targets.add(cm.group(1))
    return targets

_BARBAROSSA_LAUNCH_AI_V221 = (
    "\t\t# [Shattered Dawn v2.2.1] Autonomous June 1941 Barbarossa War Room launch (prep cutoff at 1941.5.15 prevents pipeline starvation)\n"
    "\t\tai_will_do = {\n"
    "\t\t\tbase = 0\n"
    "\t\t\tmodifier = {\n"
    "\t\t\t\tadd = 2500\n"
    "\t\t\t\tset_temp_variable = { operation_id = 7 }\n"
    "\t\t\t\tis_war_room_operation_progress_phase_4_active = yes\n"
    "\t\t\t\tdate > 1941.6.1\n"
    "\t\t\t\tNOT = { surrender_progress > 0.05 }\n"
    "\t\t\t}\n"
    "\t\t\tmodifier = {\n"
    "\t\t\t\tadd = 2500\n"
    "\t\t\t\tdate > 1941.6.15\n"
    "\t\t\t\tNOT = { surrender_progress > 0.05 }\n"
    "\t\t\t}\n"
    "\t\t}"
)

_BARBAROSSA_LAUNCH_AI_RAW = (
    "\t\tai_will_do = {\n"
    "\t\t\tbase = 0\n"
    "\t\t\tmodifier = {\n"
    "\t\t\t\tadd = 100\n"
    "\t\t\t\tset_temp_variable = { operation_id = 7 }\n"
    "\t\t\t\tis_war_room_operation_progress_phase_4_active = yes\n"
    "\t\t\t\tNOT = { surrender_progress > 0.05 }\n"
    "\t\t\t}\n"
    "\t\t\tmodifier = {\n"
    "\t\t\t\tadd = 100\n"
    "\t\t\t\tdate > 1941.8.1\n"
    "\t\t\t\tNOT = { surrender_progress > 0.05 }\n"
    "\t\t\t}\n"
    "\t\t}"
)

_BARBAROSSA_LAUNCH_AI_V210_WITH_CMT = (
    "\t\t# [Shattered Dawn v2.1.0] Autonomous June 1941 Barbarossa War Room launch (outranks 600-weight prep decisions)\n"
    "\t\tai_will_do = {\n"
    "\t\t\tbase = 0\n"
    "\t\t\tmodifier = {\n"
    "\t\t\t\tadd = 1000\n"
    "\t\t\t\tset_temp_variable = { operation_id = 7 }\n"
    "\t\t\t\tis_war_room_operation_progress_phase_4_active = yes\n"
    "\t\t\t\tdate > 1941.6.1\n"
    "\t\t\t\tNOT = { surrender_progress > 0.05 }\n"
    "\t\t\t}\n"
    "\t\t\tmodifier = {\n"
    "\t\t\t\tadd = 1000\n"
    "\t\t\t\tdate > 1941.6.15\n"
    "\t\t\t\tNOT = { surrender_progress > 0.05 }\n"
    "\t\t\t}\n"
    "\t\t}"
)

_BARBAROSSA_LAUNCH_AI_V210_BARE = (
    "\t\tai_will_do = {\n"
    "\t\t\tbase = 0\n"
    "\t\t\tmodifier = {\n"
    "\t\t\t\tadd = 1000\n"
    "\t\t\t\tset_temp_variable = { operation_id = 7 }\n"
    "\t\t\t\tis_war_room_operation_progress_phase_4_active = yes\n"
    "\t\t\t\tdate > 1941.6.1\n"
    "\t\t\t\tNOT = { surrender_progress > 0.05 }\n"
    "\t\t\t}\n"
    "\t\t\tmodifier = {\n"
    "\t\t\t\tadd = 1000\n"
    "\t\t\t\tdate > 1941.6.15\n"
    "\t\t\t\tNOT = { surrender_progress > 0.05 }\n"
    "\t\t\t}\n"
    "\t\t}"
)


def _upgrade_barbarossa_launch_ai(text: str) -> str:
    """Upgrade operation_barbarossa_decision_launch_operation ai_will_do from base (100) or v2.1.0 (1000) to v2.2.1 (2500)."""
    m_bar = re.search(r"(?m)^[ \t]*operation_barbarossa_decision_launch_operation\s*=\s*\{", text)
    if not m_bar:
        return text
    b_open = text.index("{", m_bar.start())
    b_close = _find_matching_brace(text, b_open)
    if b_close <= 0:
        return text
    blk = text[m_bar.start() : b_close + 1]
    if _BARBAROSSA_LAUNCH_AI_V221 in blk:
        return text
    for old_ai in (
        _BARBAROSSA_LAUNCH_AI_V210_WITH_CMT,
        _BARBAROSSA_LAUNCH_AI_V210_BARE,
        _BARBAROSSA_LAUNCH_AI_RAW,
    ):
        if old_ai in blk:
            return text[: m_bar.start()] + blk.replace(old_ai, _BARBAROSSA_LAUNCH_AI_V221, 1) + text[b_close + 1 :]
    return text


# ---------------------------------------------------------------------------
# Patch 17 (v2.2.0 Colonial Split Compatibility):
#   Idempotent adaptation of upstream DH events so 1933 colonial subjects
#   (ALG, SYR, LBA, ERI, SOM, AEF, SUD, PGR, ADN, TWG, KWT, NYO, BNB, BRM)
#   never break historical DH triggers or effects:
#     17a. events/FRA_events.txt (4 hunks: FRA_Front_Populaire_1936.8, FRA_Hatay.1,
#          FRA_Africa_Commission.3, FFL_Operation_Torch.4)
#     17b. events/ITA_events.txt (5 hunks: ITA_Ethiopian_War.33, ITA_Colonial.4,
#          ITA_Colonial.5, ITA_Libyan_Concessions.1, ITA_Libyan_Concessions.2)
#     17c. events/_UN_events.txt (2 hunks: PGR & ADN liberation + UN membership)
#     17d. events/JAP_events.txt (2 hunks: JAP_Surrender.1 TWG/KWT/NYO,
#          JAP_Surrender.2 BNB)
#     17e. events/ENG_events.txt (1 hunk: ENG_Indian_Reform.2 BRM exists guard)
# ---------------------------------------------------------------------------

def _locate_event_span(text: str, event_id: str) -> tuple[int, int] | None:
    """Locate (start_idx, end_idx_inclusive) of top-level country_event/news_event definition by id."""
    pat = re.compile(
        rf"(?m)^(?:country_event|news_event|state_event)\s*=\s*\{{[^\n]*\n[ \t]*id\s*=\s*{re.escape(event_id)}\b"
    )
    m = pat.search(text)
    if not m:
        return None
    open_idx = text.index("{", m.start())
    close_idx = _find_matching_brace(text, open_idx)
    if close_idx < 0:
        return None
    return m.start(), close_idx


def _transform_event_block(text: str, event_id: str, fn) -> str:
    span = _locate_event_span(text, event_id)
    if span is None:
        return text
    s, e = span
    blk = text[s : e + 1]
    new_blk = fn(blk)
    if new_blk == blk:
        return text
    return text[:s] + new_blk + text[e + 1 :]


# ---------------------------------------------------------------------------
# Patch 18 (v2.2.1 Europe — Barbarossa War Room Launch & Greece Partition Guard):
#   - 18a (E-1): common/decisions/_War_Room_Operations_decisions.txt
#       * war_room_operation_category_7: cut off 33 optional prep decisions at
#         1941.5.15 (1941.4.20 for 50d protracted war), raise mandatory
#         otto & aufbau_ost to factor = 2000, launch_operation to add = 2500.
#   - 18b (E-2): common/scripted_effects/_War_Room_Operations_scripted_effects.txt
#       * log = "DHGE_WAR_ROOM_BARBAROSSA_LAUNCH date=[GetDateText]" on Op 7 launch.
#   - 18c (E-3): events/ITA_events.txt
#       * ITA_Invasion_of_Greece.4 trigger guard NOT = { has_global_flag = DHGE_greece_tripartite_partition_done }.
#   - 18d (Patch 18-C, v2.2.2): common/scripted_triggers/_War_Room_Operations_scripted_triggers.txt
#       * Belt-and-suspenders OR = { is_ai = yes AND = { ... } } money guard on initiate_aufbau_ost (humans unaffected).
# ---------------------------------------------------------------------------

def _locate_named_block(text: str, key: str, *, indent_pattern: str = r"[ \t]*") -> tuple[int, int] | None:
    m = re.search(rf"(?m)^{indent_pattern}{re.escape(key)}\s*=\s*\{{", text)
    if not m:
        return None
    open_idx = text.index("{", m.start())
    close_idx = _find_matching_brace(text, open_idx)
    if close_idx < 0:
        return None
    return m.start(), close_idx


def _replace_named_block(text: str, key: str, replacement: str, *, indent_pattern: str = "") -> str:
    span = _locate_named_block(text, key, indent_pattern=indent_pattern)
    if span is None:
        return text
    s, e = span
    if text[s : e + 1] == replacement:
        return text
    return text[:s] + replacement + text[e + 1 :]


def _gui_widget_depth1_text(nc: str, widget_name: str) -> str | None:
    """Return depth-1 text (excluding nested {...} children) inside the GUI widget named `widget_name`."""
    m = re.search(rf'name\s*=\s*"{re.escape(widget_name)}"', nc)
    if not m:
        return None
    open_idx = nc.rfind("{", 0, m.start())
    if open_idx == -1:
        return None
    depth = 0
    out: list[str] = []
    for ch in nc[open_idx:]:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                break
        elif depth == 1:
            out.append(ch)
    return "".join(out)


# ---------------------------------------------------------------------------
# Patch 42 (v3.0.2): events/SOV_events.txt
#   (a) SOV_Generals_Promotions.1..11: original_tag = SOV -> tag = SOV so dynamic
#       collab/civil-war tag D04 cannot steal fire_only_once & emit 32 scope errors.
#   (b) SOV_Generals_Promotions.7: guard Rokossovsky flag with has_character.
#   (c) SOV_Nuclear_Bomb.2: mark state 1785 (Semipalatinsk) nuclear_test_site.
# ---------------------------------------------------------------------------
def _patch_named_block(text: str, header_pattern: str, transform) -> str:
    m = re.search(header_pattern, text, re.M)
    if not m:
        return text
    brace = text.find("{", m.start())
    if brace < 0:
        return text
    end = _find_matching_brace(text, brace)
    if end < 0:
        return text
    old_blk = text[m.start() : end + 1]
    new_blk = transform(old_blk)
    if new_blk == old_blk:
        return text
    return text[: m.start()] + new_blk + text[end + 1 :]


def _v303_guard_sov_rb(m: re.Match[str]) -> str:
    btype, lvl = m.group(1), int(m.group(2))
    return (
        f"\t\t\t\tif = {{\n"
        f"\t\t\t\t\tlimit = {{ {btype} > {lvl - 1} }}\n"
        f"\t\t\t\t\tremove_building = {{\n"
        f"\t\t\t\t\t\ttype = {btype}\n"
        f"\t\t\t\t\t\tlevel = {lvl}\n"
        f"\t\t\t\t\t}}\n"
        f"\t\t\t\t}}"
    )


def _v303_wrap_leader_role(char: str, subideo: str, prefix: str, block: str) -> str:
    indented = "\n".join("\t" + ln for ln in block.split("\n"))
    guard = (
        f"can_be_country_leader = yes has_ideology = {subideo}"
        if char == "PRC_Mao_Zedong"
        else f"has_ideology = {subideo}"
    )
    return (
        f"{prefix}"
        f"\t\tif = {{\n"
        f"\t\t\tlimit = {{ {char} = {{ {guard} }} }}\n"
        f"\t\t\tpromote_character = {{ character = {char} ideology = {subideo} }}\n"
        f"\t\t}}\n"
        f"\t\telse = {{\n"
        f"{indented}\n"
        f"\t\t}}"
    )


def _v304_wrap_leader_role(char: str, subideo: str, indent: str, prefix: str, block: str) -> str:
    indented = "\n".join("\t" + ln for ln in block.split("\n"))
    return (
        f"{prefix}"
        f"{indent}if = {{\n"
        f"{indent}\tlimit = {{ {char} = {{ has_ideology = {subideo} }} }}\n"
        f"{indent}\tpromote_character = {{ character = {char} ideology = {subideo} }}\n"
        f"{indent}}}\n"
        f"{indent}else = {{\n"
        f"{indented}\n"
        f"{indent}}}"
    )
