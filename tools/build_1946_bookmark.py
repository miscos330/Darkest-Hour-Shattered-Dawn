"""Deterministic generator for the native 1946.1.1 "Yalta Cold War" bookmark.

Zero-regression architecture:
  1. Preserves every 1933.1.1 state and country baseline untouched.
  2. Appends idempotent dated `1946.1.1 = { ... }` blocks inside `history = { ... }`
     for the exact verified Yalta/Potsdam/Korea/Indochina/Japan/China partition states,
     writing `baseline/bookmark_1946_states.json` and pruning promoted states from
     `baseline/assets_base_lock.json` so `mod/` and `assets_base_lock.json` stay disjoint.
  3. Wraps 1933-only wars/events/obsolete-puppets in `if = { limit = { has_start_date < 1936.01.02 } ... }`
     and appends idempotent `1946.1.1 = { ... }` blocks to 32 core 1946 countries.
  4. Generates 10 verified 1946 frontline OOBs (`mod/history/units/DHGE_1946_<TAG>.txt`)
     using real victory-point/land provinces extracted from owned 1946 state files. The USA, JAP and POL
     land files and every `DHGE_1946_<TAG>_navy.txt` are written by hand; the country blocks only load them.
     Countries that ceded provinces get `DHGE_1946_<TAG>.txt` from their 1933 file (MOVED_UNITS_1946).
  5. Renders the 260x72 RGBA uncompressed DDS banner `mod/gfx/interface/DHGE_select_date_1946.dds`.
"""

from __future__ import annotations

import argparse
import io
import json
import re
import sys
from collections import Counter
from contextlib import redirect_stdout
from pathlib import Path

if __package__:
    from .bookmark_industry import (
        MARK38_START, load_1938_state_rels, place_dated_block, preserve_industry_route, strip_1938_block,
    )
    from .build_1950_bookmark import pre1950_sha256
    from .build_v640_frontend import write_year
    from .dhge_v630_gencheck import Overlay, capture_writes, run_check
else:
    from bookmark_industry import (
        MARK38_START, load_1938_state_rels, place_dated_block, preserve_industry_route, strip_1938_block,
    )
    from build_1950_bookmark import pre1950_sha256
    from build_v640_frontend import write_year
    from dhge_v630_gencheck import Overlay, capture_writes, run_check

ROOT = Path(__file__).resolve().parent.parent
MOD_DIR = ROOT / "mod"
BASE_STATES_DIR = ROOT / "release_standalone" / "ShatteredDawn" / "history" / "states"
MOD_STATES_DIR = MOD_DIR / "history" / "states"
MOD_COUNTRIES_DIR = MOD_DIR / "history" / "countries"
MOD_UNITS_DIR = MOD_DIR / "history" / "units"
MANIFEST_PATH = ROOT / "baseline" / "bookmark_1946_states.json"
MANIFEST_1938_PATH = ROOT / "baseline" / "bookmark_1938_states.json"
ASSETS_LOCK_PATH = ROOT / "baseline" / "assets_base_lock.json"
DDS_OUT_PATH = MOD_DIR / "gfx" / "interface" / "DHGE_select_date_1946.dds"

STATE_MARK_START = "# [DHGE_1946_BOOKMARK_START]"
STATE_MARK_END = "# [DHGE_1946_BOOKMARK_END]"
MARK50_START = "# [DHGE_1950_BOOKMARK_START]"
C1933_MARK_START = "# [DHGE_1933_ONLY_START]"
C1933_MARK_END = "# [DHGE_1933_ONLY_END]"

# Verified 1946.1.1 state partition (exact parity with DHGE_v300_yalta_jumpstart_effects.txt)
UOZ_STATES = [50, 52, 53, 54, 55, 961, 1471, 1523, 1586]
BOZ_STATES = [51, 56, 57, 58, 59, 809, 1044, 1182, 1183, 1505, 1579]
FOZ_STATES = [42, 807, 808, 962, 1160, 1498]
EGR_STATES = [60, 61, 62, 64, 65, 812, 1057, 1225, 1385]
POL_ODER_NEISSE_STATES = [63, 66, 67, 68, 85, 768, 1120, 1436]
SOV_EUROPE_STATES = [
    5,  # Konigsberg / Kaliningrad
    89, 91, 93, 94, 95, 96, 805, 885, 1170, 1171, 1499,  # Poland Kresy
    73, 1106,  # Carpathian Ruthenia
    146, 147, 722, 1129, 1130,  # Finland 1944/1947
    78, 80, 835, 836,  # Bessarabia / N. Bukovina
    537, 555,  # Sakhalin / Kurils
]
SOV_NOCORE_STATES = [745]  # Port Arthur / Dalian base
BUL_STATES = [77]
YUG_STATES = [163, 813, 814, 815, 1419]
GRE_STATES = [164]
ALB_STATES = [980]
TRS_STATES = [811]
DPR_STATES = [527, 816, 979, 982, 983]
KOR_STATES = [525, 817, 984, 985, 986, 987, 988, 1356, 1357]
VNS_STATES = [286, 873, 993, 994]
LAO_STATES = [670, 870, 871, 1001, 1003]
CAM_STATES = [741, 872, 998, 1000]
CHI_TAIWAN_STATES = [524, 1526]
CHI_KTW_STATES = [728]
USA_TRUST_STATES = [526, 633, 645, 646, 647, 648, 684, 1312, 1313]
PRC_EXTRA_STATES = [622, 609, 610]
BALTIC_1933_OWNERS = {"EST", "LAT", "LIT"}
CHINA_WARLORD_OWNERS = {
    "NEA", "SHX", "GND", "GUZ", "YUN", "SCP", "XIK", "NXA", "SHD",
    "TNG", "GXC", "GSU", "NWB", "YUL", "HNN", "QIH", "XIJ",
}


def strip_marker_block(text: str, start_mark: str, end_mark: str) -> str:
    pattern = re.compile(
        r"\r?\n?[ \t]*" + re.escape(start_mark) + r".*?" + re.escape(end_mark) + r"[ \t]*\r?\n?",
        re.S,
    )
    return pattern.sub("\n", text)


def pre1946_sha256(text: str) -> str:
    """Hash of a state file without any dated block; bookmark_1946_states.json records it as base_sha256.

    It must not hash release_standalone/.../history/states, for the reason given in pre1950_sha256.
    """
    return pre1950_sha256(strip_marker_block(text, STATE_MARK_START, STATE_MARK_END))


def find_history_close_index(text: str) -> int:
    """Return index of the closing '}' of the top-level `history = { ... }` block in a state file."""
    m = re.search(r"\bhistory\s*=\s*\{", text)
    if not m:
        raise ValueError("No `history = {` block found in state file")
    i = m.end()
    depth = 1
    n = len(text)
    in_comment = False
    in_quote = False
    while i < n:
        ch = text[i]
        if in_comment:
            if ch == "\n":
                in_comment = False
        elif in_quote:
            if ch == '"':
                in_quote = False
        else:
            if ch == "#":
                in_comment = True
            elif ch == '"':
                in_quote = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return i
        i += 1
    raise ValueError("Unclosed `history = {` block in state file")


def parse_state_meta(text: str) -> tuple[int, str, list[int], list[int]]:
    clean = re.sub(r"#[^\n]*", "", text)
    m_id = re.search(r"\bid\s*=\s*(\d+)", clean)
    if not m_id:
        raise ValueError("State file missing id")
    sid = int(m_id.group(1))
    # First owner = inside history (1933 baseline, ignoring any 1938 or 1946 block)
    pre_1946 = strip_marker_block(strip_1938_block(text), STATE_MARK_START, STATE_MARK_END)
    pre_clean = re.sub(r"#[^\n]*", "", pre_1946)
    m_own = re.search(r"\bowner\s*=\s*([A-Z0-9]{3})", pre_clean)
    owner = m_own.group(1) if m_own else ""
    m_prv = re.search(r"\bprovinces\s*=\s*\{([^}]*)\}", pre_clean, re.S)
    provs = [int(x) for x in re.findall(r"\d+", m_prv.group(1))] if m_prv else []
    vps = [int(x) for x in re.findall(r"victory_points\s*=\s*\{\s*(\d+)\s+\d+", pre_clean)]
    return sid, owner, provs, vps


def build_state_overrides() -> tuple[dict[int, dict], dict[str, list[int]]]:
    """Build all 1946.1.1 state files, update manifest & assets_base_lock.json.

    Returns (state_changes_by_id, owner_1946_to_provinces).
    """
    # Index all states (prefer mod/history/states for already-owned NW states)
    all_state_files: dict[int, Path] = {}
    for fp in sorted(BASE_STATES_DIR.glob("*.txt")):
        txt = fp.read_text(encoding="utf-8-sig", errors="ignore")
        sid, _, _, _ = parse_state_meta(txt)
        all_state_files[sid] = fp

    # Preserve existing non-1946 mod/history/states (the 5 NW states) as source if already tracked
    prev_manifest_rels: set[str] = set()
    if MANIFEST_PATH.is_file():
        prev_data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        prev_manifest_rels = set(prev_data.get("states", {}).keys())

    # 5 permanent NW states always take mod/ as authoritative 1933 baseline
    nw_permanent = {
        "history/states/283-lanzhou.txt",
        "history/states/744-guanzhong.txt",
        "history/states/756-qinling.txt",
        "history/states/828-qingyang.txt",
        "history/states/920-gannan.txt",
    }

    state_meta: dict[int, tuple[str, list[int], list[int], Path]] = {}
    for sid, bfp in all_state_files.items():
        mfp = MOD_STATES_DIR / bfp.name
        rel_l = f"history/states/{bfp.name}".lower()
        src = mfp if mfp.is_file() else bfp
        txt = src.read_text(encoding="utf-8-sig", errors="ignore")
        _, owner33, provs, vps = parse_state_meta(txt)
        state_meta[sid] = (owner33, provs, vps, src)

    # Construct exact 1946.1.1 transition rules per state ID
    # Each entry: {owner, add_cores, remove_cores, remove_claims}
    rules: dict[int, dict] = {}

    def set_rule(
        sid: int,
        owner: str,
        add_cores: list[str] | None = None,
        remove_cores: list[str] | None = None,
        remove_claims: list[str] | None = None,
    ) -> None:
        rules[sid] = {
            "owner": owner,
            "add_cores": list(add_cores or []),
            "remove_cores": list(remove_cores or []),
            "remove_claims": list(remove_claims or []),
        }

    # 1. Germany 4-zone + Oder-Neisse + Saar (45 states)
    for sid in UOZ_STATES:
        set_rule(sid, "UOZ", ["UOZ", "WGR"])
    for sid in BOZ_STATES:
        set_rule(sid, "BOZ", ["BOZ", "WGR"])
    for sid in FOZ_STATES:
        set_rule(sid, "FOZ", ["FOZ", "WGR"])
    for sid in EGR_STATES:
        set_rule(sid, "EGR", ["EGR"])
    for sid in POL_ODER_NEISSE_STATES:
        set_rule(sid, "POL", ["POL"])
    set_rule(806, "SAR", ["SAR", "WGR"])

    # 2. Europe Yalta / Paris Peace + Baltics
    for sid in SOV_EUROPE_STATES:
        set_rule(sid, "SOV", ["SOV"])
    for sid in SOV_NOCORE_STATES:
        set_rule(sid, "SOV", [])
    for sid, (owner33, _, _, _) in state_meta.items():
        if owner33 in BALTIC_1933_OWNERS:
            set_rule(sid, "SOV", ["SOV"])
    for sid in BUL_STATES:
        set_rule(sid, "BUL", ["BUL"])
    for sid in YUG_STATES:
        set_rule(sid, "YUG", ["YUG"])
    for sid in GRE_STATES:
        set_rule(sid, "GRE", ["GRE"])
    for sid in ALB_STATES:
        set_rule(sid, "ALB", ["ALB"])
    for sid in TRS_STATES:
        set_rule(sid, "TRS", ["TRS"])

    # 3. Korea 38th Parallel (14 states)
    for sid in DPR_STATES:
        set_rule(sid, "DPR", ["DPR"])
    for sid in KOR_STATES:
        set_rule(sid, "KOR", ["KOR"])

    # 4. Indochina 17th Parallel (14 changed states; VIN keeps 671,995,996,997)
    for sid in VNS_STATES:
        set_rule(sid, "VNS", ["VNS"])
    for sid in LAO_STATES:
        set_rule(sid, "LAO", ["LAO"])
    for sid in CAM_STATES:
        set_rule(sid, "CAM", ["CAM"])
    for sid in CHI_KTW_STATES:
        set_rule(sid, "CHI", ["CHI"])

    # 5. Japan Postwar (Taiwan -> CHI, Pacific Trust -> USA)
    for sid in CHI_TAIWAN_STATES:
        set_rule(sid, "CHI", ["CHI"], remove_cores=["JAP", "TWG"], remove_claims=["JAP"])
    for sid in USA_TRUST_STATES:
        set_rule(sid, "USA", [])

    # 6. China 1946 Consolidation (Warlords -> CHI first, then MAN + 622/609/610 -> PRC)
    for sid, (owner33, _, _, _) in state_meta.items():
        if owner33 in CHINA_WARLORD_OWNERS:
            set_rule(sid, "CHI", ["CHI"])
    for sid, (owner33, _, _, _) in state_meta.items():
        if owner33 == "MAN":
            set_rule(sid, "PRC", ["PRC"])
    for sid in PRC_EXTRA_STATES:
        set_rule(sid, "PRC", ["PRC"])

    # Write updated state files into mod/history/states/
    MOD_STATES_DIR.mkdir(parents=True, exist_ok=True)
    manifest_states: dict[str, dict] = {}
    new_rels: set[str] = set()

    for sid in sorted(rules):
        if sid not in state_meta:
            raise KeyError(f"Unknown state id {sid} in 1946 partition")
        owner33, provs, vps, src_fp = state_meta[sid]
        spec = rules[sid]
        raw = src_fp.read_text(encoding="utf-8-sig")

        lines = [f"\t\t{STATE_MARK_START}", "\t\t1946.1.1 = {"]
        lines.append(f"\t\t\towner = {spec['owner']}")
        for c in spec["add_cores"]:
            lines.append(f"\t\t\tadd_core_of = {c}")
        for c in spec["remove_cores"]:
            lines.append(f"\t\t\tremove_core_of = {c}")
        for c in spec["remove_claims"]:
            lines.append(f"\t\t\tremove_claim_by = {c}")
        lines.append("\t\t}")
        lines.append(f"\t\t{STATE_MARK_END}")
        block = "\n".join(lines)

        updated = place_dated_block(raw, block, STATE_MARK_START, STATE_MARK_END, MARK50_START)
        if updated is None:
            close_idx = find_history_close_index(raw)
            updated = raw[:close_idx].rstrip(" \t") + f"\n{block}\n\t" + raw[close_idx:]
        out_fp = MOD_STATES_DIR / src_fp.name
        out_fp.write_text(updated, encoding="utf-8", newline="\n")

        rel = f"history/states/{src_fp.name}"
        new_rels.add(rel)
        manifest_states[rel] = {
            "id": sid,
            "owner_1933": owner33,
            "owner_1946": spec["owner"],
            "base_sha256": pre1946_sha256(raw),
        }

    # Remove any stale previously generated 1946-only state files not in new_rels and not in nw_permanent
    rels_1938 = load_1938_state_rels(MANIFEST_1938_PATH)
    for old_rel in prev_manifest_rels - new_rels:
        old_fp = MOD_DIR / old_rel
        if old_rel.lower() in nw_permanent or not old_fp.is_file():
            continue
        old_txt = old_fp.read_text(encoding="utf-8-sig")
        if old_rel.lower() in rels_1938 or MARK38_START in old_txt:
            old_fp.write_text(
                strip_marker_block(old_txt, STATE_MARK_START, STATE_MARK_END), encoding="utf-8", newline="\n"
            )
        else:
            old_fp.unlink()

    # Write manifest
    manifest_payload = {
        "schema_version": 1,
        "bookmark": "DHGE_1946",
        "date": "1946.1.1",
        "count": len(manifest_states),
        "states": dict(sorted(manifest_states.items())),
    }
    MANIFEST_PATH.write_text(
        json.dumps(manifest_payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )

    # Sync baseline/assets_base_lock.json so promoted states are removed from Tier-B lock
    if ASSETS_LOCK_PATH.is_file():
        alock = json.loads(ASSETS_LOCK_PATH.read_text(encoding="utf-8"))
        files_map = alock.get("files", {})
        removed = 0
        for rel in manifest_states:
            if rel in files_map:
                del files_map[rel]
                removed += 1
        alock["count"] = len(files_map)
        alock["files"] = files_map
        ASSETS_LOCK_PATH.write_text(
            json.dumps(alock, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        print(f"  assets_base_lock.json synced: removed={removed}, remaining={alock['count']}")

    # Compute final 1946 ownership -> list of (sid, preferred_prov) for OOB generation
    owner46_provs: dict[str, list[tuple[int, int]]] = {}
    for sid, (owner33, provs, vps, _) in sorted(state_meta.items()):
        own46 = rules[sid]["owner"] if sid in rules else owner33
        if provs:
            pref = vps[0] if (vps and vps[0] in provs) else provs[0]
            owner46_provs.setdefault(own46, []).append((sid, pref))

    print(f"  1946 state overrides written: {len(manifest_states)} states")
    return rules, owner46_provs


def wrap_exact_snippet(text: str, snippet: str) -> str:
    """Wrap an exact 1933-only snippet in `has_start_date < 1936.01.02` idempotently."""
    wrapped_marker = f"{C1933_MARK_START}\nif = {{\n\tlimit = {{ has_start_date < 1936.01.02 }}\n"
    if snippet not in text:
        return text
    # Check if already inside C1933_MARK_START..END
    idx = text.find(snippet)
    before = text[max(0, idx - 120):idx]
    if C1933_MARK_START in before:
        return text
    indented = "\n".join("\t" + l if l.strip() else l for l in snippet.splitlines())
    replacement = f"{wrapped_marker}{indented}\n}}\n{C1933_MARK_END}"
    return text.replace(snippet, replacement, 1)


def tech_pack(*rows: str) -> str:
    """A set_technology block from rows of "Family year year ...".

    A row without years is one undated technology, "A 1936 + B 1933 1936" lists two families together in
    order of year, and a "#" row is copied as a comment.
    """
    lines: list[str] = []
    for row in rows:
        if row.startswith("#"):
            lines.append(row)
            continue
        dated: list[tuple[str, str]] = []
        for part in row.split(" + "):
            family, *years = part.split()
            dated += [(year, f"{family}_{year}") for year in years] or [("", family)]
        lines += [f"{tech} = 1" for _, tech in sorted(dated, key=lambda item: item[0])]
    return "\n".join(["\tset_technology = {", *(f"\t\t{line}" for line in lines), "\t}"])


SUPPORT_TECHS = ("Support_Company", "Recon 1936")
# preserve_industry_route drops Mass_Production again for countries that start on the Skilled Workforce route.
INDUSTRY_TECHS = ("Industrial_Management", "Mass_Production", "Train 1939", "Experimental_Rocket_Engine", "Rocket_Engine")
REACTOR_TECHS = (
    "Atomic_Research_Tech", "Nuclear_Research_Tech", "Controlled_Nuclear_Chain_Reaction", "Nuclear_Reactor_Tech",
)

TECH_PACK_1945 = tech_pack(
    "Small_Arms 1939 1942",
    "Infantry_Kit 1935 1942",
    "Heavy_Weapons 1936 1942",
    "Artillery 1935 1942",
    *SUPPORT_TECHS,
    *INDUSTRY_TECHS,
)

TECH_PACK_1945_USA = tech_pack(
    "# Infantry & Support (1935-1945)",
    "Small_Arms 1935 1939 1942 1945",
    "Infantry_Kit 1935 1942 1945",
    "Heavy_Weapons 1936 1942 1945",
    "MANPATS_MANPADS 1936 1942 1944",
    "Night_Vision 1945",
    *SUPPORT_TECHS,
    "# Artillery, Anti-Air, Anti-Tank & Rockets (1935-1945)",
    "Artillery 1935 1942",
    "Anti_Tank_Gun 1935 1940 1942 1945",
    "Anti_Aircraft_Gun 1935 1940 1942 1945",
    "Rocket_Artillery 1940 1942 1945",
    "# Armor & Mechanized (1934-1945)",
    "Motorized 1938",
    "APC 1941 1943 1945",
    "Armored_Car 1936 1942 1945",
    "Light_Tank 1934 1936 1939 1943",
    "Medium_Tank 1936 1939 1941 1943 1945",
    "Heavy_Tank 1939 1941 1943 1945",
    "# Light & Carrier Aircraft (1933-1945)",
    "Fighter 1936 1940 1943 1945 + CV_Fighter 1933 1936 1940 1943 1945",
    "Fighter_Bomber 1933 1936 1940 1943 1945",
    "Attacker 1933 1936 1940 1943 1945 + CV_Attacker 1933 1936 1940 1943 1945",
    "Heavy_Fighter 1936 1940 1943 1945",
    "Torpedo_Bomber 1936 1940 1943",
    "# Heavy & Maritime Aircraft (1933-1945)",
    "Tactical_Bomber 1933 1936 1940 1943 1945",
    "Strategic_Bomber 1933 1936 1940 1943 1945",
    "Naval_Bomber 1936 1940 1943 1945",
    "# Naval Ships (1933-1945)",
    "DD 1936 1940 1945",
    "CL 1933 1936 1940 1945",
    "CA 1936 1940 1945",
    "SS 1933 1936 1940 1945",
    "BB 1933 1940",
    "CV 1933 1936 1940 1945",
    "CVL 1940 1945",
    "CVE 1940 1945",
    "# Industry, Rocketry & Nuclear",
    *INDUSTRY_TECHS,
    *REACTOR_TECHS,
    "Nuclear_Bomb_Tech",
)

TECH_PACK_1945_SOV = tech_pack(
    "Small_Arms 1935 1939 1942 1945",
    "Infantry_Kit 1935 1942 1945",
    "Heavy_Weapons 1936 1942 1945",
    "MANPATS_MANPADS 1936 1942",
    "Artillery 1935 1942",
    "Anti_Tank_Gun 1935 1940 1942 1945",
    "Anti_Aircraft_Gun 1935 1940 1942 1945",
    "Rocket_Artillery 1940 1942 1945",
    "Motorized 1938",
    "APC 1941 1943",
    "Light_Tank 1934 1936 1939 1943",
    "Medium_Tank 1936 1939 1941 1943 1945",
    "Heavy_Tank 1939 1941 1943 1945",
    "Fighter 1936 1940 1943 1945",
    "Fighter_Bomber 1933 1936 1940 1943 1945",
    "Attacker 1933 1936 1940 1943 1945",
    "Tactical_Bomber 1933 1936 1940 1943 1945",
    "Strategic_Bomber 1933 1936 1940",
    "Naval_Bomber 1936 1940",
    "DD 1936 1940",
    "CL 1933 1936 1940",
    "SS 1933 1936 1940 1945",
    *SUPPORT_TECHS,
    *INDUSTRY_TECHS,
    *REACTOR_TECHS,
)

TECH_PACK_1945_ENG = tech_pack(
    "Small_Arms 1935 1939 1942 1945",
    "Infantry_Kit 1935 1942 1945",
    "Heavy_Weapons 1936 1942 1945",
    "MANPATS_MANPADS 1936 1942",
    "Artillery 1935 1942",
    "Anti_Tank_Gun 1935 1940 1942 1945",
    "Anti_Aircraft_Gun 1935 1940 1942 1945",
    "Motorized 1938",
    "APC 1941 1943",
    "Light_Tank 1934 1936 1939",
    "Medium_Tank 1936 1939 1941 1943 1945",
    "Heavy_Tank 1939 1941 1943",
    "Fighter 1936 1940 1943 1945 + CV_Fighter 1933 1936 1940 1943 1945",
    "Fighter_Bomber 1933 1936 1940 1943 1945",
    "Attacker 1933 1936 1940 1943",
    "Heavy_Fighter 1936 1940 1943 1945",
    "Tactical_Bomber 1933 1936 1940 1943 1945",
    "Strategic_Bomber 1933 1936 1940 1943 1945",
    "Naval_Bomber 1936 1940 1943 1945",
    "DD 1936 1940 1945",
    "CL 1933 1936 1940 1945",
    "CA 1936 1940",
    "SS 1933 1936 1940",
    "BB 1933 1940",
    "CV 1933 1936 1940",
    "CVL 1940",
    "CVE 1940",
    *SUPPORT_TECHS,
    *INDUSTRY_TECHS,
    *REACTOR_TECHS,
)

TECH_PACK_1945_FRA = tech_pack(
    "Small_Arms 1935 1939 1942",
    "Infantry_Kit 1935 1942",
    "Heavy_Weapons 1936 1942",
    "Artillery 1935 1942",
    "Anti_Tank_Gun 1935 1940 1942",
    "Anti_Aircraft_Gun 1935 1940 1942",
    "Motorized 1938",
    "Light_Tank 1934 1936 1939",
    "Medium_Tank 1936 1939 1941 1943",
    "Fighter 1936 1940 1943",
    "Fighter_Bomber 1933 1936 1940",
    "Tactical_Bomber 1933 1936 1940",
    "Naval_Bomber 1936 1940",
    "DD 1936 1940",
    "CL 1933 1936",
    "SS 1933 1936",
    *SUPPORT_TECHS,
    *INDUSTRY_TECHS,
    *REACTOR_TECHS,
)

TECH_PACK_1945_POL = tech_pack(
    "Small_Arms 1935 1939 1942",
    "Infantry_Kit 1935 1942",
    "Heavy_Weapons 1936 1942",
    "Artillery 1935 1942",
    "Anti_Tank_Gun 1935 1940",
    "Anti_Aircraft_Gun 1935 1940",
    "Motorized 1938",
    "Medium_Tank 1936 1939 1941",
    "Fighter 1936 1940 1943",
    "Tactical_Bomber 1933 1936 1940",
    "DD 1936",
    "SS 1936",
    *SUPPORT_TECHS,
    *INDUSTRY_TECHS,
)

TECH_PACK_1945_CHI = tech_pack(
    "Small_Arms 1935 1939 1942",
    "Infantry_Kit 1935 1942",
    "Heavy_Weapons 1936 1942",
    "Artillery 1935 1942",
    "Anti_Tank_Gun 1935 1940",
    "Anti_Aircraft_Gun 1935 1940",
    "Motorized 1938",
    "Fighter 1936 1940 1943",
    "Tactical_Bomber 1933 1936 1940",
    "DD 1936 1940",
    "CL 1933",
    *SUPPORT_TECHS,
    *INDUSTRY_TECHS,
)


def update_country_histories() -> None:
    """Guard 1933-only wars/events/obsolete puppets & append 1946.1.1 blocks to 32 countries."""
    # 1. Guard 1933-only wars, scheduled events, and obsolete 1933 puppets
    guards_1933: dict[str, list[str]] = {
        "BOL - Bolivia.txt": [
            "declare_war_on = {\n\ttarget = PAR\n\ttype = annex_everything\n}",
        ],
        "PRU - Peru.txt": [
            "declare_war_on = { # 1932-1933 Leticia War\n\ttarget = COL\n\ttype = take_claimed_state\n\tgenerator = { 1430 }\n}",
        ],
        "USA - USA.txt": [
            "news_event = { id = USA_Flavor.1 days = 4 } # January 5, 1933\ncountry_event = { id = USA_FDR_Assassination.1 days = 45 } # February 15, 1933\nnews_event = { id = USA_Elections_1932.1 days = 62 } # March 4, 1933\nnews_event = { id = USA_Flavor.0 days = 184 } # July 4, 1933",
        ],
        "SOV - Soviet union.txt": [
            "add_timed_idea = {\n\tidea = SOV_The_Great_Soviet_Famine\n\tdays = 400\n}",
            "country_event = { id = SOV_Socialist_Competition.6 days = 365 }\ncountry_event = { id = SOV_Second_Year_Plan.10 days = 31 }",
        ],
        "ENG - Britain.txt": [
            "add_timed_idea = { idea = ENG_World_War_One_Reparations days = 1460 }\nnews_event = { id = ENG_Abdication_Crisis.1 days = 1114 } # 1936.1.19",
        ],
        "GER - Germany.txt": [
            "country_event = { id = GER_Reichskanzler_Hitler.1 days = 4 }\nnews_event = { id = GER_Flavor.1 days = 303 } # 2nd November 1933\nnews_event = { id = GER_Olympics.1 days = 1154 }",
        ],
        "JAP - Japan.txt": [
            "country_event = { id = JAP_Aizawa_Incident.6 days = 372 }",
            "set_autonomy = {\n\ttarget = MAN\n\tautonomous_state = AUTONOMY_Imperial_Protectorate\n}",
        ],
        "FRA - France.txt": [
            "set_autonomy = {\n\ttarget = VIN\n\tautonomous_state = AUTONOMY_Colony\n\tfreedom_level = 0.35\n}",
        ],
        "POL - Poland.txt": [
            "diplomatic_relation = {\n\tcountry = DNZ\n\trelation = docking_rights\n\tactive = yes\n}\nnews_event = {\n\tid = POL_Death_of_Pilsudski.1\n\tdays = 862\n}",
        ],
    }

    for fname, snippets in guards_1933.items():
        fp = MOD_COUNTRIES_DIR / fname
        txt = fp.read_text(encoding="utf-8-sig")
        norm = txt.replace("\r\n", "\n")
        for sn in snippets:
            if sn in norm:
                norm = wrap_exact_snippet(norm, sn)
            elif C1933_MARK_START not in norm:
                raise RuntimeError(f"Expected 1933 guard snippet not found in {fname}: {sn[:60]!r}")
        fp.write_text(norm, encoding="utf-8", newline="\n")

    # CHI - China.txt: wrap warlord set_autonomy + CHI_Civil_War.1 cleanly
    chi_fp = MOD_COUNTRIES_DIR / "CHI - China.txt"
    chi_txt = chi_fp.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    if C1933_MARK_START not in chi_txt:
        m_start = re.search(r"^set_autonomy\s*=\s*\{\n\ttarget = NEA", chi_txt, re.M)
        m_end = re.search(r"^country_event\s*=\s*\{\s*id\s*=\s*CHI_Civil_War\.1\s+hours\s*=\s*6\s*\}", chi_txt, re.M)
        if not m_start or not m_end:
            raise RuntimeError("Could not locate CHI warlord autonomy/civil war range")
        seg = chi_txt[m_start.start():m_end.end()]
        chi_txt = wrap_exact_snippet(chi_txt, seg)
        chi_fp.write_text(chi_txt, encoding="utf-8", newline="\n")

    # 2. Dated 1946.1.1 blocks for 32 core countries
    blocks_1946: dict[str, str] = {
        "USA - USA.txt": f"""1946.1.1 = {{
	set_oob = "DHGE_1946_USA"
	set_naval_oob = "DHGE_1946_USA_navy"
{TECH_PACK_1945_USA}
	add_equipment_to_stockpile = {{ type = CV_Fighter_equipment_1945 amount = 300 producer = USA }}
	add_equipment_to_stockpile = {{ type = CV_Attacker_equipment_1945 amount = 200 producer = USA }}
	add_equipment_to_stockpile = {{ type = CV_Naval_Bomber_equipment_1945 amount = 200 producer = USA }}
	set_research_slots = 5
	set_stability = 0.72
	set_war_support = 0.42
	remove_ideas = {{
		USA_The_Great_Depression
		USA_the_Noble_Experiment
		USA_The_Lochner_Era
		USA_Charles_Curtis_Deputy
	}}
	set_party_name = {{
		ideology = democratic
		long_name = USA_democratic_party_DP_long
		name = USA_democratic_party_DP
	}}
	set_politics = {{
		ruling_party = democratic
		last_election = "1944.11.7"
		election_frequency = 48
		elections_allowed = yes
	}}
	set_popularities = {{
		democratic = 74
		socialist = 12
		authoritarian = 8
		communist = 4
		fascist = 2
	}}
	retire_character = USA_Charles_Curtis
	promote_character = USA_Harry_S_Truman
	puppet = UOZ
	give_guarantee = JAP
	give_guarantee = KOR
	give_guarantee = VNS
}}""",
        "SOV - Soviet union.txt": f"""1946.1.1 = {{
{TECH_PACK_1945_SOV}
	set_research_slots = 5
	set_stability = 0.70
	set_war_support = 0.55
	remove_ideas = {{
		SOV_Aftermath_of_the_Ryutin_Affair
		SOV_Final_Phase_of_the_Decossackization
		SOV_Deficient_Economy
		SOV_General_Recruitment_Blocked
		SOV_Soviet_Collectivization
		SOV_High_Agricultural_Employment
		industrializing_economy
	}}
	add_ideas = {{
		planned_economy
	}}
	set_politics = {{
		ruling_party = communist
		elections_allowed = no
	}}
	set_popularities = {{
		communist = 84
		socialist = 8
		authoritarian = 5
		democratic = 2
		fascist = 1
	}}
	puppet = EGR
	give_guarantee = DPR
	promote_character = SOV_Iosif_Stalin
}}""",
        "ENG - Britain.txt": f"""1946.1.1 = {{
{TECH_PACK_1945_ENG}
	set_research_slots = 5
	set_stability = 0.68
	set_war_support = 0.35
	remove_ideas = {{
		ENG_World_War_One_Reparations
		ENG_Anglo_Irish_Trade_War_1
	}}
	set_politics = {{
		ruling_party = socialist
		last_election = "1945.7.5"
		election_frequency = 60
		elections_allowed = yes
	}}
	set_popularities = {{
		socialist = 48
		democratic = 40
		authoritarian = 6
		communist = 4
		fascist = 2
	}}
	puppet = BOZ
	# Labour governs from Jul 1945 and the Conservatives lead the opposition; there is no National Government after 1945.
	# 1946 start only: this dated block also runs in the 1950 start.
	if = {{
		limit = {{ has_start_date < 1949.1.1 }}
		set_party_name = {{ ideology = socialist name = DHGE_v660_ENG_socialist_party_labour long_name = DHGE_v660_ENG_socialist_party_labour_long }}
		set_party_name = {{ ideology = democratic name = DHGE_v660_ENG_democratic_party_conservative long_name = DHGE_v660_ENG_democratic_party_conservative_long }}
	}}
	# Clement Attlee (PM from 26 Jul 1945) heads the Labour government; George VI is King
	add_country_leader_role = {{
		character = ENG_Clement_Attlee
		promote_leader = yes
		country_leader = {{
			ideology = socialism
			traits = {{ POSITION_Prime_Minister SUBIDEOLOGY_Socialism }}
			expire = "1985.1.1.1"
		}}
	}}
	promote_character = {{ character = ENG_Clement_Attlee ideology = socialism }}
	remove_ideas = ENG_George_V_Deputy
	add_ideas = ENG_George_VI_Deputy
}}""",
        "FRA - France.txt": f"""1946.1.1 = {{
{TECH_PACK_1945_FRA}
	# The 1933 order of battle with the Hanoi division and the Haiphong ships at Saigon; the French commissioner's
	# government there lets them stay. 1946 start only.
	if = {{
		limit = {{ has_start_date < 1949.1.1 }}
		set_oob = "DHGE_1946_FRA"
		VNS = {{ give_military_access = FRA }}
		diplomatic_relation = {{ country = VNS relation = docking_rights active = yes }} # the scope country gets the rights
	}}
	set_research_slots = 4
	set_stability = 0.56
	set_war_support = 0.36
	remove_ideas = {{
		FRA_The_Third_Republic
		FRA_Scars_of_the_Great_War
		FRA_La_Der_des_Ders
		FRA_On_ne_Passe_Pas_Idea
	}}
	set_politics = {{
		ruling_party = democratic
		last_election = "1945.10.21"
		election_frequency = 60
		elections_allowed = yes
	}}
	set_popularities = {{
		democratic = 40
		socialist = 26
		communist = 24
		authoritarian = 8
		fascist = 2
	}}
	puppet = FOZ
	puppet = SAR
	# The 1945-46 tripartite coalition: the democratic slot is the MRP, not the pre-war Republican-Socialists. 1946 start only.
	if = {{
		limit = {{ has_start_date < 1949.1.1 }}
		set_party_name = {{ ideology = democratic name = DHGE_v660_FRA_democratic_party_mrp long_name = DHGE_v660_FRA_democratic_party_mrp_long }}
	}}
	# Charles de Gaulle chairs the Provisional Government (to 20 Jan 1946); no separate head of state
	add_country_leader_role = {{
		character = FRA_Charles_de_Gaulle
		promote_leader = yes
		country_leader = {{
			ideology = gaullism
			traits = {{ POSITION_Chairman }}
			expire = "1985.1.1.1"
		}}
	}}
	promote_character = {{ character = FRA_Charles_de_Gaulle ideology = gaullism }}
	remove_ideas = FRA_Albert_Lebrun_Deputy
}}""",
        "CHI - China.txt": f"""1946.1.1 = {{
{TECH_PACK_1945_CHI}
	set_oob = "DHGE_1946_CHI"
	set_naval_oob = "DHGE_1946_CHI_navy"
	set_capital = {{ state = 613 }}
	set_research_slots = 4
	set_stability = 0.48
	set_war_support = 0.54
	set_politics = {{
		ruling_party = authoritarian
		elections_allowed = yes
	}}
	set_popularities = {{
		authoritarian = 56
		democratic = 24
		socialist = 10
		communist = 8
		fascist = 2
	}}
	add_equipment_to_stockpile = {{ type = Small_Arms_equipment_1942 amount = 12000 producer = USA }}
	add_equipment_to_stockpile = {{ type = Artillery_equipment_1942 amount = 550 producer = USA }}
	# Chiang Kai-shek; no ROC vice president until 1948, so the deputy slot stays empty
	promote_character = CHI_Chiang_Kai_Shek
	remove_ideas = CHI_Wang_Jingwei_Deputy
}}""",
        "PRC - ComChina.txt": f"""1946.1.1 = {{
{TECH_PACK_1945}
	set_oob = "DHGE_1946_PRC"
	set_capital = {{ state = 622 }}
	set_cosmetic_tag = PRC_CPC
	set_research_slots = 4
	set_stability = 0.66
	set_war_support = 0.72
	remove_ideas = {{
		PRC_The_Quarantined_State
		PRC_Alone_Against_the_Old_World
	}}
	set_politics = {{
		ruling_party = communist
		elections_allowed = no
	}}
	set_popularities = {{
		communist = 80
		socialist = 12
		democratic = 5
		authoritarian = 2
		fascist = 1
	}}
	add_equipment_to_stockpile = {{ type = Small_Arms_equipment_1942 amount = 12000 producer = SOV }}
	add_equipment_to_stockpile = {{ type = Artillery_equipment_1942 amount = 600 producer = SOV }}
	# Mao Zedong leads the CPC; Liu Shaoqi is his deputy
	add_country_leader_role = {{
		character = PRC_Mao_Zedong
		promote_leader = yes
		country_leader = {{
			ideology = maoism
			traits = {{ POSITION_Chairman SUBIDEOLOGY_Maoism }}
			expire = "1985.1.1.1"
		}}
	}}
	promote_character = {{ character = PRC_Mao_Zedong ideology = maoism }}
	remove_ideas = PRC_Mao_Zedong_Deputy
	add_ideas = DHGE_v250_PRC_Liu_Shaoqi_DL
}}""",
        "JAP - Japan.txt": f"""1946.1.1 = {{
	set_oob = "DHGE_1946_JAP"
	set_naval_oob = "DHGE_1946_JAP_navy"
{TECH_PACK_1945}
	set_research_slots = 4
	set_stability = 0.52
	set_war_support = 0.15
	remove_ideas = {{
		JAP_The_Fading_Ballot_Box
		JAP_The_Military_Ascendant
		JAP_Rivalries_Of_War_Neutral
		JAP_Divided_Command_System
	}}
	add_ideas = {{
		DHGE_v300_jap_scap_mandate
	}}
	set_politics = {{
		ruling_party = democratic
		last_election = "1945.12.1"
		election_frequency = 48
		elections_allowed = yes
	}}
	set_popularities = {{
		democratic = 58
		socialist = 24
		authoritarian = 10
		communist = 6
		fascist = 2
	}}
	# Minseito and Shakai Taishuto were dissolved in 1940; their Nov 1945 successors are the Progressive and Socialist parties. 1946 start only.
	if = {{
		limit = {{ has_start_date < 1949.1.1 }}
		set_party_name = {{ ideology = democratic name = DHGE_v660_JAP_democratic_party_progressive long_name = DHGE_v660_JAP_democratic_party_progressive_long }}
		set_party_name = {{ ideology = socialist name = DHGE_v660_JAP_socialist_party_jsp long_name = DHGE_v660_JAP_socialist_party_jsp_long }}
	}}
	# Kijuro Shidehara, Prime Minister 9 Oct 1945 - 22 May 1946
	recruit_character = DHGE_v640_JAP_Kijuro_Shidehara
	promote_character = DHGE_v640_JAP_Kijuro_Shidehara
}}""",
        "ITA - Italy.txt": f"""1946.1.1 = {{
{TECH_PACK_1945}
	# The 1933 order of battle; units of provinces ceded by 1946 stand inside the new borders. 1946 start only.
	if = {{ limit = {{ has_start_date < 1949.1.1 }} set_oob = "DHGE_1946_ITA" }}
	set_research_slots = 4
	set_stability = 0.54
	set_war_support = 0.25
	remove_ideas = {{
		ITA_Birthplace_of_Fascism
		ITA_The_Corporatist_Experiment
		ITA_High_Command_Incompetence
		ITA_Carta_del_Lavoro
	}}
	set_politics = {{
		ruling_party = democratic
		last_election = "1945.12.10"
		election_frequency = 60
		elections_allowed = yes
	}}
	set_popularities = {{
		democratic = 46
		communist = 24
		socialist = 20
		authoritarian = 6
		fascist = 4
	}}
	promote_character = ITA_Alcide_De_Gasperi
}}""",
        "POL - Poland.txt": f"""1946.1.1 = {{
	set_oob = "DHGE_1946_POL"
	set_naval_oob = "DHGE_1946_POL_navy"
{TECH_PACK_1945_POL}
	set_research_slots = 4
	set_stability = 0.52
	set_war_support = 0.45
	remove_ideas = {{
		POL_May_Coup
	}}
	set_politics = {{
		ruling_party = communist
		elections_allowed = no
	}}
	set_popularities = {{
		communist = 58
		socialist = 18
		democratic = 14
		authoritarian = 8
		fascist = 2
	}}
	promote_character = POL_Boleslaw_Bierut
	# Edward Osobka-Morawski, Prime Minister of the Provisional Government of National Unity
	remove_ideas = POL_Ignacy_Moscicki_Deputy
	add_ideas = POL_Edward_Osobka_Morawski_Deputy
}}""",
        "AUS - Austria.txt": f"""1946.1.1 = {{
{TECH_PACK_1945}
	set_capital = {{ state = 1651 }}
	set_stability = 0.58
	set_war_support = 0.15
	add_ideas = {{
		DHGE_v300_aus_four_power_occupation
	}}
	set_politics = {{
		ruling_party = democratic
		last_election = "1945.11.25"
		election_frequency = 48
		elections_allowed = yes
	}}
	set_popularities = {{
		democratic = 48
		socialist = 40
		communist = 6
		authoritarian = 4
		fascist = 2
	}}
	# Chancellor Leopold Figl (from 20 Dec 1945); President Karl Renner
	add_country_leader_role = {{
		character = AUS_Leopold_Figl
		promote_leader = yes
		country_leader = {{
			ideology = christian_democracy
			traits = {{ POSITION_Chancellor }}
			expire = "1985.1.1.1"
		}}
	}}
	promote_character = {{ character = AUS_Leopold_Figl ideology = christian_democracy }}
	remove_ideas = AUS_Wilhelm_Miklas_Deputy
	add_ideas = AUS_Karl_Renner_Deputy
}}""",
        "UOZ - US Occupation Zone.txt": f"""1946.1.1 = {{
{TECH_PACK_1945}
	set_oob = "DHGE_1946_UOZ"
	set_capital = {{ state = 52 }}
	set_research_slots = 4
	set_stability = 0.58
	set_war_support = 0.28
	add_ideas = {{
		DHGE_v300_allied_occupation_zone
	}}
	set_politics = {{
		ruling_party = democratic
		elections_allowed = yes
	}}
	set_popularities = {{
		democratic = 58
		socialist = 22
		authoritarian = 12
		communist = 5
		fascist = 3
	}}
	add_equipment_to_stockpile = {{ type = Small_Arms_equipment_1942 amount = 2500 producer = USA }}
	add_equipment_to_stockpile = {{ type = Support_equipment_1 amount = 200 producer = USA }}
	add_equipment_to_stockpile = {{ type = Train_equipment_1 amount = 15 producer = USA }}
	# Gen. Joseph T. McNarney, Military Governor 26 Nov 1945 - 5 Jan 1947
	recruit_character = DHGE_v640_UOZ_Joseph_McNarney
	promote_character = DHGE_v640_UOZ_Joseph_McNarney
}}""",
        "BOZ - British Occupation Zone.txt": f"""1946.1.1 = {{
{TECH_PACK_1945}
	set_oob = "DHGE_1946_BOZ"
	set_capital = {{ state = 1183 }}
	set_research_slots = 4
	set_stability = 0.56
	set_war_support = 0.26
	add_ideas = {{
		DHGE_v300_allied_occupation_zone
	}}
	set_politics = {{
		ruling_party = democratic
		elections_allowed = yes
	}}
	set_popularities = {{
		democratic = 52
		socialist = 28
		authoritarian = 12
		communist = 5
		fascist = 3
	}}
	add_equipment_to_stockpile = {{ type = Small_Arms_equipment_1942 amount = 2500 producer = ENG }}
	add_equipment_to_stockpile = {{ type = Support_equipment_1 amount = 200 producer = ENG }}
	# Field Marshal Bernard Montgomery, Military Governor to 30 Apr 1946
	add_country_leader_role = {{
		character = DHGE_v300_BOZ_Bernard_Montgomery
		promote_leader = yes
		country_leader = {{
			ideology = social_conservatism
			traits = {{ POSITION_Military_Governor SUBIDEOLOGY_Social_Conservatism }}
			expire = "1985.1.1.1"
		}}
	}}
	promote_character = {{ character = DHGE_v300_BOZ_Bernard_Montgomery ideology = social_conservatism }}
}}""",
        "FOZ - French Occupation Zone.txt": f"""1946.1.1 = {{
{TECH_PACK_1945}
	set_oob = "DHGE_1946_FOZ"
	set_capital = {{ state = 807 }}
	set_research_slots = 3
	set_stability = 0.55
	set_war_support = 0.25
	add_ideas = {{
		DHGE_v300_allied_occupation_zone
	}}
	set_politics = {{
		ruling_party = democratic
		elections_allowed = yes
	}}
	set_popularities = {{
		democratic = 54
		socialist = 20
		authoritarian = 16
		communist = 7
		fascist = 3
	}}
	add_equipment_to_stockpile = {{ type = Small_Arms_equipment_1942 amount = 1800 producer = FRA }}
	# Gen. Marie-Pierre Koenig, French Commander-in-Chief in Germany 1945-1949
	add_country_leader_role = {{
		character = DHGE_v300_FOZ_Marie_Pierre_Koenig
		promote_leader = yes
		country_leader = {{
			ideology = gaullism
			traits = {{ POSITION_Military_Governor }}
			expire = "1985.1.1.1"
		}}
	}}
	promote_character = {{ character = DHGE_v300_FOZ_Marie_Pierre_Koenig ideology = gaullism }}
}}""",
        "EGR - East Germany.txt": f"""1946.1.1 = {{
{TECH_PACK_1945}
	set_oob = "DHGE_1946_EGR"
	set_capital = {{ state = 1057 }}
	set_cosmetic_tag = DHGE_EGR_SOZ
	set_research_slots = 4
	set_stability = 0.58
	set_war_support = 0.38
	add_ideas = {{
		DHGE_v300_berlin_quadripartite_status
	}}
	set_politics = {{
		ruling_party = communist
		elections_allowed = no
	}}
	set_popularities = {{
		communist = 64
		socialist = 18
		democratic = 10
		authoritarian = 6
		fascist = 2
	}}
	promote_character = DHGE_v300_EGR_Walter_Ulbricht
	add_equipment_to_stockpile = {{ type = Small_Arms_equipment_1942 amount = 4000 producer = SOV }}
	add_equipment_to_stockpile = {{ type = Artillery_equipment_1942 amount = 250 producer = SOV }}
	add_equipment_to_stockpile = {{ type = Support_equipment_1 amount = 300 producer = SOV }}
	add_equipment_to_stockpile = {{ type = Train_equipment_1 amount = 20 producer = SOV }}
}}""",
        "SAR - Saarland.txt": f"""1946.1.1 = {{
{TECH_PACK_1945}
	set_capital = {{ state = 806 }}
	set_politics = {{
		ruling_party = democratic
		elections_allowed = yes
	}}
	set_popularities = {{
		democratic = 60
		socialist = 22
		authoritarian = 12
		communist = 4
		fascist = 2
	}}
	# Gilbert Grandval, French Military Governor of the Saar
	recruit_character = DHGE_v640_SAR_Gilbert_Grandval
	promote_character = DHGE_v640_SAR_Gilbert_Grandval
}}""",
        "TRS - Trieste.txt": f"""1946.1.1 = {{
{TECH_PACK_1945}
	set_capital = {{ state = 811 }}
	add_ideas = {{
		DHGE_v300_trieste_free_territory
	}}
	set_politics = {{
		ruling_party = democratic
		elections_allowed = yes
	}}
	set_popularities = {{
		democratic = 50
		socialist = 22
		communist = 16
		authoritarian = 10
		fascist = 2
	}}
	# Allied Military Government, Zone A (Senior Civil Affairs Officer Alfred C. Bowman)
	recruit_character = DHGE_v640_TRS_Alfred_Bowman
	promote_character = DHGE_v640_TRS_Alfred_Bowman
}}""",
        "KOR - Korea.txt": f"""1946.1.1 = {{
{TECH_PACK_1945}
	set_oob = "DHGE_1946_KOR"
	set_capital = {{ state = 525 }}
	set_research_slots = 3
	set_stability = 0.52
	set_war_support = 0.56
	add_ideas = {{
		DHGE_v300_parallel_38_standoff
	}}
	set_politics = {{
		ruling_party = authoritarian
		elections_allowed = yes
	}}
	set_popularities = {{
		authoritarian = 46
		democratic = 34
		socialist = 12
		communist = 6
		fascist = 2
	}}
	promote_character = KOR_Kim_Ku
	add_equipment_to_stockpile = {{ type = Small_Arms_equipment_1942 amount = 4500 producer = USA }}
	add_equipment_to_stockpile = {{ type = Artillery_equipment_1942 amount = 220 producer = USA }}
	add_equipment_to_stockpile = {{ type = Support_equipment_1 amount = 250 producer = USA }}
}}""",
        "DPR - North Korea.txt": f"""1946.1.1 = {{
{TECH_PACK_1945}
	set_oob = "DHGE_1946_DPR"
	set_capital = {{ state = 527 }}
	set_research_slots = 3
	set_stability = 0.60
	set_war_support = 0.64
	add_ideas = {{
		DHGE_v300_parallel_38_standoff
	}}
	set_politics = {{
		ruling_party = communist
		elections_allowed = no
	}}
	set_popularities = {{
		communist = 76
		socialist = 12
		authoritarian = 8
		democratic = 3
		fascist = 1
	}}
	promote_character = DHGE_v300_DPR_Kim_Il_sung
	add_equipment_to_stockpile = {{ type = Small_Arms_equipment_1942 amount = 4500 producer = SOV }}
	add_equipment_to_stockpile = {{ type = Artillery_equipment_1942 amount = 240 producer = SOV }}
	add_equipment_to_stockpile = {{ type = Support_equipment_1 amount = 250 producer = SOV }}
}}""",
        "VIN - Vietnam.txt": f"""1946.1.1 = {{
{TECH_PACK_1945}
	set_oob = "DHGE_1946_VIN"
	set_capital = {{ state = 671 }}
	set_research_slots = 3
	set_stability = 0.60
	set_war_support = 0.68
	add_ideas = {{
		DHGE_v300_parallel_17_divide
	}}
	set_politics = {{
		ruling_party = communist
		elections_allowed = no
	}}
	set_popularities = {{
		communist = 72
		socialist = 16
		authoritarian = 6
		democratic = 4
		fascist = 2
	}}
	promote_character = VIN_Ho_Chi_Minh
	add_equipment_to_stockpile = {{ type = Small_Arms_equipment_1942 amount = 3200 producer = SOV }}
	add_equipment_to_stockpile = {{ type = Artillery_equipment_1942 amount = 160 producer = SOV }}
}}""",
        "VNS - South Vietnam.txt": f"""1946.1.1 = {{
{TECH_PACK_1945}
	set_oob = "DHGE_1946_VNS"
	set_capital = {{ state = 286 }}
	set_research_slots = 3
	set_stability = 0.50
	set_war_support = 0.50
	add_ideas = {{
		DHGE_v300_parallel_17_divide
	}}
	set_politics = {{
		ruling_party = authoritarian
		elections_allowed = yes
	}}
	set_popularities = {{
		authoritarian = 48
		democratic = 28
		socialist = 10
		communist = 12
		fascist = 2
	}}
	add_equipment_to_stockpile = {{ type = Small_Arms_equipment_1942 amount = 3200 producer = USA }}
	add_equipment_to_stockpile = {{ type = Support_equipment_1 amount = 200 producer = USA }}
	# Jean Cedile, French Commissioner of the Republic for Cochinchina
	recruit_character = DHGE_v640_VNS_Jean_Cedile
	promote_character = DHGE_v640_VNS_Jean_Cedile
}}""",
        "LAO - Laos.txt": """1946.1.1 = {
	set_capital = { state = 670 }
	set_politics = {
		ruling_party = authoritarian
		elections_allowed = yes
	}
	set_popularities = {
		authoritarian = 45
		democratic = 25
		communist = 18
		socialist = 10
		fascist = 2
	}
}""",
        "CAM - Cambodia.txt": """1946.1.1 = {
	set_capital = { state = 741 }
	set_politics = {
		ruling_party = authoritarian
		elections_allowed = yes
	}
	set_popularities = {
		authoritarian = 52
		democratic = 22
		socialist = 14
		communist = 10
		fascist = 2
	}
}""",
        "HUN - Hungary.txt": f"""1946.1.1 = {{
{TECH_PACK_1945}
	set_politics = {{ ruling_party = communist elections_allowed = no }}
	set_popularities = {{ communist = 52 socialist = 18 democratic = 20 authoritarian = 8 fascist = 2 }}
	# Zoltan Tildy, Smallholder Prime Minister from 15 Nov 1945
	remove_ideas = HUN_Gyula_Gombos_Deputy
	add_ideas = HUN_Zoltan_Tildy_Deputy
}}""",
        "ROM - Romania.txt": f"""1946.1.1 = {{
{TECH_PACK_1945}
	# The 1933 order of battle; units of provinces ceded by 1946 stand inside the new borders. 1946 start only.
	if = {{ limit = {{ has_start_date < 1949.1.1 }} set_oob = "DHGE_1946_ROM" }}
	set_politics = {{ ruling_party = communist elections_allowed = no }}
	set_popularities = {{ communist = 54 socialist = 18 democratic = 16 authoritarian = 10 fascist = 2 }}
	# Still the Kingdom of Romania under Michael I until 30 Dec 1947. 1946 start only.
	if = {{ limit = {{ has_start_date < 1949.1.1 }} set_cosmetic_tag = ROM_SOV_1946 }}
	# Petru Groza, Prime Minister from 6 Mar 1945; King Michael I (allowed through the authoritarian-minister flag only while he is seated)
	promote_character = ROM_Petru_Groza
	remove_ideas = ROM_Carol_II_Deputy
	set_country_flag = Allows_Authoritarian_Ministers
	add_ideas = ROM_Mihai_I_Deputy
	clr_country_flag = Allows_Authoritarian_Ministers
}}""",
        "BUL - Bulgaria.txt": f"""1946.1.1 = {{
{TECH_PACK_1945}
	set_politics = {{ ruling_party = communist elections_allowed = no }}
	set_popularities = {{ communist = 60 socialist = 16 democratic = 14 authoritarian = 8 fascist = 2 }}
	# Still the Tsardom of Bulgaria (regency for Simeon II) until the Sept 1946 referendum. 1946 start only.
	if = {{ limit = {{ has_start_date < 1949.1.1 }} set_cosmetic_tag = BUL_SOV_1946 }}
	# Kimon Georgiev, Fatherland Front Prime Minister
	remove_ideas = BUL_Nikola_Mushanov_Deputy
	add_ideas = BUL_Kimon_Georgiev_Deputy
}}""",
        "ALB - Albania.txt": """1946.1.1 = {
	set_politics = { ruling_party = communist elections_allowed = no }
	set_popularities = { communist = 70 socialist = 12 authoritarian = 10 democratic = 6 fascist = 2 }
	# No second figure of the 1946 government has a character yet; the Zog-era deputy is removed
	remove_ideas = ALB_Pandeli_Evangjeli_Deputy
}""",
        "YUG - Yugoslavia.txt": f"""1946.1.1 = {{
{TECH_PACK_1945}
	set_politics = {{ ruling_party = communist elections_allowed = no }}
	set_popularities = {{ communist = 66 socialist = 16 democratic = 10 authoritarian = 6 fascist = 2 }}
	promote_character = YUG_Josip_Broz_Tito
	# Ivan Ribar, President of the Presidium
	remove_ideas = YUG_Aleksandar_I_Deputy
	add_ideas = YUG_Ivan_Ribar_Deputy
}}""",
        "CZE - Czechia.txt": f"""1946.1.1 = {{
{TECH_PACK_1945}
	# The 1933 order of battle; units of provinces ceded by 1946 stand inside the new borders. 1946 start only.
	if = {{ limit = {{ has_start_date < 1949.1.1 }} set_oob = "DHGE_1946_CZE" }}
	set_politics = {{ ruling_party = socialist elections_allowed = yes }}
	set_popularities = {{ communist = 38 socialist = 24 democratic = 30 authoritarian = 6 fascist = 2 }}
	# President Edvard Benes; Prime Minister Zdenek Fierlinger
	add_country_leader_role = {{
		character = CZE_Edvard_Benes
		promote_leader = yes
		country_leader = {{
			ideology = socialism
			traits = {{ POSITION_President SUBIDEOLOGY_Socialism }}
			expire = "1985.1.1.1"
		}}
	}}
	promote_character = {{ character = CZE_Edvard_Benes ideology = socialism }}
	remove_ideas = CZE_Jan_Malypetr_Deputy
	add_ideas = CZE_Zdenek_Fierlinger_Deputy
}}""",
        "GRE - Greece.txt": f"""1946.1.1 = {{
{TECH_PACK_1945}
	set_politics = {{ ruling_party = democratic elections_allowed = yes }}
	set_popularities = {{ democratic = 44 authoritarian = 24 communist = 18 socialist = 12 fascist = 2 }}
	# Kingdom of Greece: the King is in exile under the Damaskinos regency until the Sept 1946 plebiscite. 1946 start only.
	if = {{ limit = {{ has_start_date < 1949.1.1 }} set_cosmetic_tag = GRE_Monarchy }}
	# Themistoklis Sofoulis, Prime Minister 22 Nov 1945 - 4 Apr 1946; King George II (in exile, regency of Archbishop Damaskinos)
	recruit_character = DHGE_GRE_Themistoklis_Sofoulis
	add_country_leader_role = {{
		character = DHGE_GRE_Themistoklis_Sofoulis
		promote_leader = yes
		country_leader = {{
			ideology = social_liberalism
			traits = {{ POSITION_Prime_Minister SUBIDEOLOGY_Social_Liberalism }}
			expire = "1985.1.1.1"
		}}
	}}
	promote_character = {{ character = DHGE_GRE_Themistoklis_Sofoulis ideology = social_liberalism }}
	remove_ideas = GRE_Alexandros_Zaimis_Deputy
	add_ideas = GRE_Georgios_II_Deputy
}}""",
        "FIN - Finland.txt": f"""1946.1.1 = {{
{TECH_PACK_1945}
	set_politics = {{ ruling_party = democratic elections_allowed = yes }}
	set_popularities = {{ democratic = 46 socialist = 28 communist = 16 authoritarian = 8 fascist = 2 }}
	# President C. G. E. Mannerheim (to 4 Mar 1946); Prime Minister J. K. Paasikivi
	add_country_leader_role = {{
		character = FIN_Carl_Gustaf_Emil_Mannerheim
		promote_leader = yes
		country_leader = {{
			ideology = national_conservatism
			traits = {{ POSITION_President SUBIDEOLOGY_National_Conservatism }}
			expire = "1985.1.1.1"
		}}
	}}
	promote_character = {{ character = FIN_Carl_Gustaf_Emil_Mannerheim ideology = national_conservatism }}
	remove_ideas = FIN_Toivo_Mikael_Kivimaki_Deputy
	add_ideas = FIN_Juho_Kusti_Paasikivi_Deputy
}}""",
        "RAJ - India.txt": f"""1946.1.1 = {{
{TECH_PACK_1945}
	set_research_slots = 4
	set_stability = 0.50
	set_war_support = 0.38
	# Viceroy Lord Wavell; King-Emperor George VI
	add_country_leader_role = {{
		character = RAJ_Archibald_Wavell
		promote_leader = yes
		country_leader = {{
			ideology = colonial_administration
			traits = {{ POSITION_Viceroy SUBIDEOLOGY_Colonial_Administration }}
			expire = "1985.1.1.1"
		}}
	}}
	promote_character = {{ character = RAJ_Archibald_Wavell ideology = colonial_administration }}
	remove_ideas = RAJ_George_V_Deputy
	add_ideas = RAJ_George_VI_Deputy
}}""",
        "EGY - Egypt.txt": f"""1946.1.1 = {{
{TECH_PACK_1945}
	set_research_slots = 3
	set_stability = 0.54
	set_war_support = 0.42
	# King Farouk I (Fuad I died in 1936)
	add_country_leader_role = {{
		character = EGY_Farouk_I
		promote_leader = yes
		country_leader = {{
			ideology = monarchism
			traits = {{ POSITION_King SUBIDEOLOGY_Monarchism }}
			expire = "1985.1.1.1"
		}}
	}}
	promote_character = {{ character = EGY_Farouk_I ideology = monarchism }}
}}""",
    }

    for fname, body in blocks_1946.items():
        fp = MOD_COUNTRIES_DIR / fname
        txt = fp.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
        body = preserve_industry_route(strip_marker_block(txt, STATE_MARK_START, STATE_MARK_END), body, (1946, 1, 1))
        block = f"{STATE_MARK_START}\n{body}\n{STATE_MARK_END}"
        updated = place_dated_block(txt, block, STATE_MARK_START, STATE_MARK_END, MARK50_START)
        if updated is None:
            updated = f"{txt.rstrip()}\n\n{block}\n"
        fp.write_text(updated, encoding="utf-8", newline="\n")

    print(f"  1946 country histories updated: {len(blocks_1946)} countries + 10 1933-only guards")


# tag -> state -> [(airframe, aircraft)]
AIR_WINGS_1946: dict[str, dict[int, list[tuple[str, int]]]] = {
    "CHI": {
        613: [("Fighter_equipment_1943", 100), ("Tactical_Bomber_equipment_1940", 40)],
        608: [("Fighter_equipment_1943", 40)],
    },
}
# tag -> [(equipment, factories, progress, efficiency)]
PRODUCTION_1946: dict[str, list[tuple[str, int, float, int]]] = {
    "CHI": [("Small_Arms_equipment_1942", 5, 0.30, 65), ("Artillery_equipment_1942", 2, 0.30, 60)],
}


def air_wing_lines(tag: str, bases: dict[int, list[tuple[str, int]]]) -> list[str]:
    lines = ["", "air_wings = {"]
    for state, wings in bases.items():
        lines.append(f"\t{state} = {{")
        lines += [f'\t\t{plane} = {{ owner = "{tag}" amount = {amount} }}' for plane, amount in wings]
        lines.append("\t}")
    return [*lines, "}"]


def production_lines(tag: str, orders: list[tuple[str, int, float, int]]) -> list[str]:
    lines = ["", "instant_effect = {"]
    for equipment, factories, progress, efficiency in orders:
        lines += [
            "\tadd_equipment_production = {",
            "\t\tequipment = {",
            f"\t\t\ttype = {equipment}",
            f'\t\t\tcreator = "{tag}"',
            "\t\t}",
            f"\t\trequested_factories = {factories}",
            f"\t\tprogress = {progress:.2f}",
            f"\t\tefficiency = {efficiency}",
            "\t}",
        ]
    return [*lines, "}"]


def generate_1946_oobs(owner46_provs: dict[str, list[tuple[int, int]]]) -> None:
    """Generate 10 verified 1946 frontline OOBs using real owned-state provinces."""
    # (tag, template_name, unit_prefix, count, preferred_state_ids, exp, equip)
    oob_specs = [
        ("UOZ", "OMGUS Constabulary Division", "US Zone Constabulary", 4, [52, 55, 50, 54], 0.35, 0.85),
        ("BOZ", "BAOR Rhine Garrison Division", "Rhine Garrison", 4, [1183, 51, 809, 59], 0.35, 0.85),
        ("FOZ", "French Zone Garrison Division", "Rhine Occupation", 3, [807, 42, 808], 0.30, 0.80),
        ("EGR", "Volkspolizei Garrison Division", "Eastern Zone Garrison", 6, [1057, 64, 65, 60, 61, 812], 0.35, 0.85),
        ("KOR", "ROK Constabulary Division", "ROK Infantry Division", 6, [525, 817, 987, 986, 985, 988], 0.30, 0.80),
        ("DPR", "KPA Rifle Division", "KPA Rifle Division", 6, [527, 983, 982, 816, 979, 527], 0.40, 0.85),
        ("VIN", "Viet Minh Main Force Division", "Viet Minh Division", 5, [671, 997, 996, 995, 671], 0.45, 0.80),
        ("VNS", "Vietnamese National Army Division", "South Vietnam Division", 4, [286, 873, 994, 993], 0.25, 0.80),
        ("PRC", "PLA Field Army Division", "PLA Field Division", 16, [622, 609, 610, 328, 714, 715, 716, 717], 0.55, 0.85),
        ("CHI", "NRA Regular Infantry Division", "NRA Infantry Division", 20, [613, 608, 614, 605, 592, 602, 597, 615, 524, 598], 0.35, 0.82),
    ]

    MOD_UNITS_DIR.mkdir(parents=True, exist_ok=True)
    for tag, tpl_name, unit_prefix, count, pref_sids, exp, equip in oob_specs:
        owned = dict(owner46_provs.get(tag, []))
        if not owned:
            raise RuntimeError(f"Tag {tag} owns 0 states in 1946!")
        fallback_provs = [p for _, p in owner46_provs[tag]]
        chosen_provs: list[int] = []
        for sid in pref_sids:
            if sid in owned:
                chosen_provs.append(owned[sid])
        if not chosen_provs:
            chosen_provs = fallback_provs[:max(1, count)]

        lines = [
            f"# Darkest Hour: Shattered Dawn (v5.3.0) — Native 1946.1.1 OOB for {tag}",
            "division_template = {",
            f'\tname = "{tpl_name}"',
            "\tregiments = {",
            "\t\tinfantry = { x = 0 y = 0 }",
            "\t\tinfantry = { x = 0 y = 1 }",
            "\t\tinfantry = { x = 0 y = 2 }",
            "\t\tinfantry = { x = 1 y = 0 }",
            "\t\tinfantry = { x = 1 y = 1 }",
            "\t\tinfantry = { x = 1 y = 2 }",
            "\t\tartillery_battalion = { x = 2 y = 0 }",
            "\t}",
            "\tsupport = {",
            "\t\tengineer = { x = 0 y = 0 }",
            "\t}",
            "}",
            "",
            "units = {",
        ]
        for idx in range(count):
            prov = chosen_provs[idx % len(chosen_provs)]
            lines.extend([
                "\tdivision = {",
                f'\t\tname = "{idx + 1}. {unit_prefix}"',
                f"\t\tlocation = {prov}",
                f'\t\tdivision_template = "{tpl_name}"',
                f"\t\tstart_experience_factor = {exp}",
                f"\t\tstart_equipment_factor = {equip}",
                "\t}",
            ])
        lines.append("}")
        if tag in AIR_WINGS_1946:
            lines += air_wing_lines(tag, AIR_WINGS_1946[tag])
        if tag in PRODUCTION_1946:
            lines += production_lines(tag, PRODUCTION_1946[tag])
        out_fp = MOD_UNITS_DIR / f"DHGE_1946_{tag}.txt"
        out_fp.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    print(f"  1946 frontline OOBs generated: {len(oob_specs)} files")


# tag -> province in <TAG>_1933.txt -> (province in 1946, its name): places that belong to another country by 1946.
MOVED_UNITS_1946: dict[str, dict[int, tuple[int, str]]] = {
    "ITA": {6626: (14578, "Treviso"), 11595: (3657, "Pordenone"), 11735: (14577, "Padua"), 7003: (11998, "Brindisi")},
    "ROM": {9548: (6584, "Moldavia, northern border"), 3704: (687, "Tulcea"), 6600: (11534, "Moldavia, north of Iasi"), 13679: (723, "Moldavia, south of Iasi")},
    "CZE": {13634: (6586, "Michalovce")},
    "FRA": {4075: (4401, "Saigon"), 4119: (4401, "Saigon")},
}
# The Aegean command has no base left in 1946.
RENAMED_UNITS_1946: dict[str, dict[str, str]] = {"ITA": {"Comando Navale Egeo": "Comando Marina Brindisi"}}


def generate_moved_1946_oobs() -> None:
    """The 1933 order of battle of countries that lost provinces by 1946, with those units moved inside the new borders."""
    for tag, moves in MOVED_UNITS_1946.items():
        text = (MOD_UNITS_DIR / f"{tag}_1933.txt").read_text(encoding="utf-8-sig").replace("\r\n", "\n")
        for old, (new, place) in moves.items():
            text, found = re.subn(rf"\b(location|naval_base)\s*=\s*{old}\b[^\n]*", rf"\1 = {new} # {place}", text)
            if not found:
                raise RuntimeError(f"{tag}_1933.txt has no unit in province {old}")
        for old_name, new_name in RENAMED_UNITS_1946.get(tag, {}).items():
            if f'"{old_name}"' not in text:
                raise RuntimeError(f"{tag}_1933.txt has no {old_name}")
            text = text.replace(f'"{old_name}"', f'"{new_name}"')
        header = (
            f"# Darkest Hour: Shattered Dawn — 1946.1.1 order of battle for {tag}.\n"
            f"# Made by tools/build_1946_bookmark.py from {tag}_1933.txt; change the units there and the places in the script.\n"
        )
        (MOD_UNITS_DIR / f"DHGE_1946_{tag}.txt").write_text(header + text.rstrip("\n") + "\n", encoding="utf-8", newline="\n")
    print(f"  1946 orders of battle taken over from 1933: {len(MOVED_UNITS_1946)} files")


def render_1946_bookmark_dds() -> None:
    write_year(1946, DDS_OUT_PATH)


def main() -> None:
    print("[build_1946_bookmark] Building native 1946.1.1 Yalta Cold War bookmark...")
    _, owner46_provs = build_state_overrides()
    update_country_histories()
    generate_1946_oobs(owner46_provs)
    generate_moved_1946_oobs()
    render_1946_bookmark_dds()
    print("[build_1946_bookmark] Done.")


def lines_lost(overlay: Overlay) -> dict[Path, list[str]]:
    """Script lines on disk that the captured run would not write back."""
    lost: dict[Path, list[str]] = {}
    for key, new in overlay.files.items():
        path = overlay.display[key]
        if path.suffix != ".txt" or not path.is_file():
            continue
        old = Counter(line.strip() for line in path.read_text(encoding="utf-8-sig").splitlines())
        kept = Counter(line.strip() for line in (new or b"").decode("utf-8-sig").splitlines())
        gone = [line for line in (old - kept).elements() if line]
        if gone:
            lost[path] = gone
    return lost


def _cli(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build the 1946.1.1 bookmark files.")
    ap.add_argument(
        "--check",
        action="store_true",
        help="regenerate in memory and compare with the files on disk; writes nothing, exits 1 on any difference",
    )
    ap.add_argument("--accept-loss", action="store_true", help="write even if script lines on disk would disappear")
    args = ap.parse_args(argv)
    if args.check:
        return run_check("build_1946_bookmark", main, ROOT,
                         required=((BASE_STATES_DIR, "reads the standalone state histories; build release_standalone/ShatteredDawn first"),))
    if not args.accept_loss:
        # 1946 blocks have been extended by hand before; a plain run would drop such lines without a word.
        with capture_writes(Overlay()) as overlay, redirect_stdout(io.StringIO()):
            main()
        lost = lines_lost(overlay)
        if lost:
            print("[build_1946_bookmark] REFUSED, nothing written: these lines exist only on disk. "
                  "Move them into this generator, or pass --accept-loss.", file=sys.stderr)
            for path, gone in sorted(lost.items()):
                print(f"  {path.relative_to(ROOT).as_posix()}: {len(gone)} lines, e.g. {gone[0]}", file=sys.stderr)
            return 1
    main()
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
