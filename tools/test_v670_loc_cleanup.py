#!/usr/bin/env python3
"""Offline gate test for v670 localisation cleanup."""

from __future__ import annotations

import json
import os
import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
MOD_DIR = REPO_ROOT / "mod"
SIMP_DIR = MOD_DIR / "localisation" / "simp_chinese"
ENG_DIR = MOD_DIR / "localisation" / "english"
BACKUP_MANIFEST = REPO_ROOT / "work" / "v670_loc_cleanup" / "backup_sha256.json"
BACKUP_ROOT = REPO_ROOT / "work" / "v670_loc_cleanup" / "backup"

MODIFIED_FILES = [
    "mod/localisation/simp_chinese/DHGE_v470_sprint2_l_simp_chinese.yml",
    "mod/localisation/english/DHGE_v470_sprint2_l_english.yml",
    "mod/localisation/simp_chinese/DHGE_act2_engine_l_simp_chinese.yml",
    "mod/localisation/simp_chinese/DHGE_act2_europe_l_simp_chinese.yml",
    "mod/localisation/simp_chinese/DHGE_act2_eastasia_l_simp_chinese.yml",
    "mod/localisation/simp_chinese/DHGE_act2_global_l_simp_chinese.yml",
    "mod/localisation/simp_chinese/DHGE_act2_russia_l_simp_chinese.yml",
    "mod/localisation/simp_chinese/DHGE_cosmetic_l_simp_chinese.yml",
    "mod/localisation/simp_chinese/DHGE_fin_l_simp_chinese.yml",
    "mod/localisation/simp_chinese/DHGE_phase_f_l_simp_chinese.yml",
    "mod/localisation/simp_chinese/DHGE_sd_l_simp_chinese.yml",
    "mod/localisation/simp_chinese/DHGE_v230_tags_formables_l_simp_chinese.yml",
    "mod/localisation/simp_chinese/DHGE_v290_axis_ger_l_simp_chinese.yml",
    "mod/localisation/simp_chinese/DHGE_v401_l_simp_chinese.yml",
    "mod/localisation/simp_chinese/DHGE_v410_global_puppets_l_simp_chinese.yml",
    "mod/localisation/simp_chinese/DHGE_v420_l_simp_chinese.yml",
    "mod/localisation/simp_chinese/DHGE_v600_gen4_l_simp_chinese.yml",
    "mod/localisation/simp_chinese/DHGE_v630_1950_l_simp_chinese.yml",
    "mod/localisation/simp_chinese/DHGE_v660d_tech_sharing_l_simp_chinese.yml",
    "mod/localisation/simp_chinese/DHGE_china_l_simp_chinese.yml",
    "mod/localisation/simp_chinese/DHGE_phase1_chi_l_l_simp_chinese.yml",
    "mod/localisation/simp_chinese/countries_l_simp_chinese.yml",
    "mod/localisation/simp_chinese/GER_l_simp_chinese.yml",
]

# The file under the vanilla name only blocks vanilla's file since 26 December 2026; its texts stand in replace/.
MOVED_FILES = {
    "mod/localisation/simp_chinese/countries_l_simp_chinese.yml": "mod/localisation/simp_chinese/replace/countries_l_simp_chinese.yml",
}

# Texts written later for windows of these files.
NEW_KEYS = {
    "mod/localisation/simp_chinese/GER_l_simp_chinese.yml": {"GER_Molotov_Ribbentrop.4.d_sov"},
}

# Sentences that were written anew and name the country once instead of twice.
DROPPED_BRACKETS = {"GER_Danzig_or_War.1.d": {"[GER.GetNameDef]"}}

# Required blacklist terms (regex patterns). Note: "教团领(?!袖)" excludes historical
# vanilla English event term "塞努西教团领袖" (Senussi Order leader).
BLACKLIST_PATTERNS: list[tuple[str, str]] = [
    ("保安教团", r"保安教团"),
    ("教团国", r"教团国"),
    ("教团领", r"教团领(?!袖)"),
    ("教团暴政", r"教团暴政"),
    ("黑太阳", r"黑太阳"),
    ("极权修道院", r"极权修道院"),
    ("骑士团国", r"骑士团国"),
    ("骑士团省", r"骑士团省"),
    ("骑士团近卫", r"骑士团近卫"),
    ("神秘国社", r"神秘国社"),
    ("隐蔽影战", r"隐蔽影战"),
    ("暗影超级帝国", r"暗影超级帝国"),
    ("勃艮第教团", r"勃艮第教团"),
    ("占位国策", r"占位国策"),
    ("脚本停火", r"脚本停火"),
    ("脚本和谈", r"脚本和谈"),
    ("非脚本全面宣战", r"非脚本全面宣战"),
    ("脚本划界停火", r"脚本划界停火"),
    ("拉拢派系一", r"拉拢派系一"),
    ("拉拢派系二", r"拉拢派系二"),
    ("拉拢派系三", r"拉拢派系三"),
    ("全苏安全铁幕共和国", r"全苏安全铁幕共和国"),
    ("民族保安军团", r"民族保安军团"),
    ("帝国四年度", r"帝国四年度"),
    ("铁血元帅国", r"铁血元帅国"),
    ("决死复仇同盟", r"决死复仇同盟"),
    ("保安极权帝国", r"保安极权帝国"),
    ("保安秩序", r"保安秩序"),
    ("Monthly Maintenance:", r"Monthly Maintenance:"),
]

ENTRY_RE = re.compile(r'^\s+([A-Za-z0-9_.\-]+):(\d*)\s+"((?:[^"\\]|\\.)*)"\s*(?:#.*)?$')
DOLLAR_RE = re.compile(r"\$[A-Za-z0-9_.\-|+=% ]+\$")
BRACKET_RE = re.compile(r"\[[^\]]+\]")
ICON_RE = re.compile(r"£[A-Za-z0-9_.\-]+£")
COLOR_OPEN_RE = re.compile(r"§[A-Za-z0-9]")
COLOR_CLOSE_RE = re.compile(r"§!")


def parse_paradox_yml(path: Path) -> dict[str, str]:
    raw = path.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf"), f"Missing UTF-8 BOM: {path}"
    assert not raw.startswith(b"\xef\xbb\xbf\xef\xbb\xbf"), f"Duplicate UTF-8 BOM: {path}"
    text = raw[3:].decode("utf-8")
    lines = text.splitlines()
    assert lines, f"Empty file: {path}"

    header = lines[0].strip()
    if path.name.endswith("_l_simp_chinese.yml"):
        assert header == "l_simp_chinese:", f"Bad header in {path}: {header!r}"
    elif path.name.endswith("_l_english.yml"):
        assert header == "l_english:", f"Bad header in {path}: {header!r}"

    entries: dict[str, str] = {}
    for lineno, line in enumerate(lines[1:], start=2):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        m = ENTRY_RE.match(line)
        assert m, f"Invalid Paradox YML entry at {path}:{lineno}: {line!r}"
        key, _ver, val = m.groups()
        # Check color tag balance on non-comment values
        opens = len(COLOR_OPEN_RE.findall(val))
        closes = len(COLOR_CLOSE_RE.findall(val))
        assert opens == closes, (
            f"Unbalanced § color tags at {path}:{lineno} ({key}): opens={opens}, closes={closes}"
        )
        entries[key] = val
    return entries


def check_modified_files() -> None:
    assert BACKUP_MANIFEST.exists(), f"Missing backup manifest: {BACKUP_MANIFEST}"
    manifest = json.loads(BACKUP_MANIFEST.read_text(encoding="utf-8"))
    assert set(manifest["files"].keys()) == set(MODIFIED_FILES), "Backup manifest file list mismatch"

    for rel in MODIFIED_FILES:
        assert "DHGE_v670b_sov_if_" not in rel, f"Forbidden file touched: {rel}"
        curr_path = MOD_DIR / MOVED_FILES.get(rel, rel).removeprefix("mod/")
        bak_path = BACKUP_ROOT / rel
        assert curr_path.exists(), f"Missing modified file: {curr_path}"
        assert bak_path.exists(), f"Missing backup file: {bak_path}"

        curr_entries = parse_paradox_yml(curr_path)
        bak_entries = parse_paradox_yml(bak_path)

        if rel in MOVED_FILES:
            # replace/ holds more names, and some of the old ones stand in another file by now: none may be lost.
            elsewhere = {m[1] for path in SIMP_DIR.rglob("*.yml") for m in map(ENTRY_RE.match, path.read_text(encoding="utf-8-sig").splitlines()) if m}
            assert set(bak_entries) <= elsewhere, f"Lost names of {rel}: {set(bak_entries) - elsewhere}"
            bak_entries = {key: value for key, value in bak_entries.items() if key in curr_entries}
            curr_entries = {key: curr_entries[key] for key in bak_entries}
        assert set(curr_entries) - NEW_KEYS.get(rel, set()) == set(bak_entries), (
            f"Key set mismatch in {rel}: "
            f"added={set(curr_entries) - set(bak_entries)}, "
            f"removed={set(bak_entries) - set(curr_entries)}"
        )

        for key, old_val in bak_entries.items():
            new_val = curr_entries[key]
            if old_val == new_val:
                continue
            # All original $...$, [...], £...£ placeholders must be preserved
            for name, rx in (("$...$", DOLLAR_RE), ("£...£", ICON_RE)):
                assert sorted(rx.findall(old_val)) == sorted(rx.findall(new_val)), (
                    f"{name} placeholder mismatch in {rel} [{key}]: "
                    f"old={rx.findall(old_val)} new={rx.findall(new_val)}"
                )
            old_brackets = set(BRACKET_RE.findall(old_val))
            new_brackets = set(BRACKET_RE.findall(new_val))
            assert old_brackets - DROPPED_BRACKETS.get(key, set()) <= new_brackets, (
                f"[...] scope placeholder lost in {rel} [{key}]: "
                f"lost={old_brackets - new_brackets}"
            )


def check_blacklist_zero() -> None:
    compiled = [(label, re.compile(pat)) for label, pat in BLACKLIST_PATTERNS]
    hits: list[str] = []

    for yml_path in sorted(SIMP_DIR.rglob("*.yml")):
        if yml_path.name.startswith("DHGE_v670b_sov_if_"):
            continue
        text = yml_path.read_text(encoding="utf-8-sig")
        for lineno, line in enumerate(text.splitlines(), start=1):
            if line.lstrip().startswith("#"):
                continue
            for label, rx in compiled:
                if rx.search(line):
                    hits.append(f"[{label}] {yml_path.name}:{lineno}: {line.strip()}")

    assert not hits, f"Found {len(hits)} blacklisted hits:\n" + "\n".join(hits[:30])


def check_sprint2_dynamic_buttons() -> None:
    zh = parse_paradox_yml(SIMP_DIR / "DHGE_v470_sprint2_l_simp_chinese.yml")
    en = parse_paradox_yml(ENG_DIR / "DHGE_v470_sprint2_l_english.yml")
    for label, entries in (("zh", zh), ("en", en)):
        for i in (1, 2, 3):
            btn = entries[f"DHGE_FC_BTN_F{i}"]
            assert f"[Root.DHGE_GetFcBloc{i}Name]" in btn, f"{label} BTN_F{i} not dynamic: {btn!r}"
        assert "[Root.DHGE_GetFcBloc2Name]" in entries["DHGE_FC_BTN_F1_TT"], f"{label} F1_TT missing Bloc2"
        assert "[Root.DHGE_GetFcBloc3Name]" in entries["DHGE_FC_BTN_F2_TT"], f"{label} F2_TT missing Bloc3"
        assert "[Root.DHGE_GetFcBloc1Name]" in entries["DHGE_FC_BTN_F3_TT"], f"{label} F3_TT missing Bloc1"


def check_menu_version_intact() -> None:
    redux_ui = parse_paradox_yml(SIMP_DIR / "DHGE_redux_ui_l_simp_chinese.yml")
    ver = redux_ui.get("DHGE_MENU_VERSION", "")
    version = re.search(r'^VERSION = "([^"]+)"', (REPO_ROOT / "tools" / "dhge_version.py").read_text(encoding="utf-8"), re.M)[1]
    assert ver.endswith(f"v{version}"), f"DHGE_MENU_VERSION corrupted: {ver!r}"


class LocCleanupGateTests(unittest.TestCase):
    def test_01_modified_files_encoding_syntax_placeholders(self) -> None:
        check_modified_files()

    def test_02_blacklist_zero_hits(self) -> None:
        check_blacklist_zero()

    def test_03_sprint2_dynamic_buttons(self) -> None:
        check_sprint2_dynamic_buttons()

    def test_04_menu_version_intact(self) -> None:
        check_menu_version_intact()


def main() -> int:
    check_modified_files()
    check_blacklist_zero()
    check_sprint2_dynamic_buttons()
    check_menu_version_intact()
    print(f"PASS: {len(MODIFIED_FILES)} modified files validated (single UTF-8 BOM, syntax, placeholders, keys).")
    print(f"PASS: {len(BLACKLIST_PATTERNS)} blacklisted terms have 0 hits across {SIMP_DIR}.")
    print("PASS: DHGE_FC_BTN_F1/F2/F3 and tooltips use dynamic bloc names (zh + en).")
    print("PASS: DHGE_MENU_VERSION matches tools/dhge_version.py.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
