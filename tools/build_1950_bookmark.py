"""Deterministic generator for the native 1950.1.1 "Shattered Order" bookmark.

Tripolar Axis-Victory Cold War (TNO x The Man in the High Castle synthesis):
  1. Preserves every 1933.1.1 baseline AND every 1946.1.1 Yalta Cold War block untouched.
  2. Appends idempotent dated `1950.1.1 = { ... }` blocks inside `history = { ... }`
     across all affected states (including every state touched by `1946.1.1` whose 1950
     owner or core set differs), writing `baseline/bookmark_1950_states.json` and
     pruning newly promoted states from `baseline/assets_base_lock.json`.
  3. Appends idempotent `1950.1.1 = { ... }` country history blocks that recruit the 1950-only
     Act II / 1950 character templates inside the dated block (never at top level, so the 1933 and
     1946 rosters stay untouched), and refreshes `baseline/override_receipts.json` hashes if tracked.
  4. Generates 24 verified 1950 frontline OOBs (`mod/history/units/DHGE_1950_<TAG>.txt`)
     using real victory-point/land provinces extracted from owned 1950 state files.
  5. Renders the 260x72 RGBA uncompressed DDS banner `mod/gfx/interface/DHGE_select_date_1950.dds`.
"""

from __future__ import annotations

import hashlib
import json
import re
import struct
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
MOD_DIR = ROOT / "mod"
BASE_STATES_DIR = ROOT / "release_standalone" / "ShatteredDawn" / "history" / "states"
MOD_STATES_DIR = MOD_DIR / "history" / "states"
MOD_COUNTRIES_DIR = MOD_DIR / "history" / "countries"
MOD_UNITS_DIR = MOD_DIR / "history" / "units"
MANIFEST_1946_PATH = ROOT / "baseline" / "bookmark_1946_states.json"
MANIFEST_1950_PATH = ROOT / "baseline" / "bookmark_1950_states.json"
ASSETS_LOCK_PATH = ROOT / "baseline" / "assets_base_lock.json"
OVERRIDE_RECEIPTS_PATH = ROOT / "baseline" / "override_receipts.json"
DDS_OUT_PATH = MOD_DIR / "gfx" / "interface" / "DHGE_select_date_1950.dds"

MARK46_START = "# [DHGE_1946_BOOKMARK_START]"
MARK46_END = "# [DHGE_1946_BOOKMARK_END]"
MARK50_START = "# [DHGE_1950_BOOKMARK_START]"
MARK50_END = "# [DHGE_1950_BOOKMARK_END]"
REC50_START = "# [DHGE_1950_RECRUIT_START]"
REC50_END = "# [DHGE_1950_RECRUIT_END]"

NW_PERMANENT_LOWER = {
    "history/states/283-lanzhou.txt",
    "history/states/744-guanzhong.txt",
    "history/states/756-qinling.txt",
    "history/states/828-qingyang.txt",
    "history/states/920-gannan.txt",
}

# 1946-only occupation/partition cores that must be scrubbed on 1950.1.1
YALTA_1946_ONLY_CORES = {"UOZ", "BOZ", "FOZ", "WGR", "EGR", "SAR", "TRS", "DPR", "KOR", "VNS", "LAO", "CAM"}
# Surviving 1950 tags whose 1946 (Yalta) territorial gains the Axis-victory settlement overturned:
# the Western Russian Front rump keeps no Soviet claim on the Baltics, eastern Poland, Bessarabia,
# Karelia, Konigsberg or Sakhalin/Kurils. Cores of tags that own no state in 1950 (POL) go as well.
OVERTURNED_1946_CLAIMANTS = {"SOV"}

# Exact 137 Shattered Russian + Central Asian states (parity with DHGE_act2_setup_post_bitter_peace_russia_effect)
KAZ_STATES = [402, 404, 406, 407, 583, 587, 588, 589, 590, 938, 939, 1284, 1285, 1286, 1572, 1713, 1785]
UZB_STATES = [405, 585, 926, 927, 928, 1714, 1812]
TMS_STATES = [584, 922, 923, 1179, 1223, 1459, 1809, 1810, 1811]
KYR_STATES = [586, 732, 1497]
TAJ_STATES = [742, 924, 925]
VYK_STATES = [400, 399, 1265]
VGC_STATES = [251, 580, 1486]
URM_STATES = [398, 651, 652, 1587]
SVD_STATES = [653, 572]
TYU_STATES = [403, 582, 577, 579, 1781, 1782, 1783, 1784]
OMK_STATES = [571]
NVS_STATES = [570, 40, 654, 1793, 1794]
TMK_STATES = [578, 569, 1756, 1757]
KRS_STATES = [568, 565, 1792, 1800, 1801, 516, 576, 1578, 1668, 1702, 1703, 1704, 1706, 1707]
IRK_STATES = [566, 564, 1787, 1788, 1789, 1790, 574, 1584, 1633, 1634, 1659, 1660]
FES_STATES = [563, 1631, 1632, 1795, 1796]
AMR_STATES = [408, 409, 560, 561, 1058, 1375, 1786, 1797, 655, 657]
MGD_STATES = [1697, 562, 575, 1698, 1699, 637, 1358, 1359, 644, 1585, 1628, 1705, 567]
SOV_WRRF_STATES = [397, 1717, 1718, 1719, 1720, 1490, 1716, 1805, 1806, 262, 1629, 1715, 1804, 1562]

# Exact 68 African Reichskommissariat states (parity with DHGE_act2_setup_african_rks_effect)
RZA_STATES = [
    295, 297, 538, 539, 660, 718, 789, 790, 797, 1180,
    1185, 1186, 1187, 1196, 1199, 1200, 1202, 1203, 1376, 1377,
    1378, 1379, 1380, 1381, 1382, 1749, 1750, 1751, 1752, 1753,
]
ROF_STATES = [
    544, 545, 546, 547, 548, 791, 792, 796, 1215, 1235,
    1236, 1237, 1238, 1239, 1241, 1242, 1243, 1257, 1259, 1260,
    1261, 1262, 1303, 1304, 1305,
]
RSW_STATES = [540, 541, 952, 953, 1054, 1093, 1345, 1346, 1347, 1348, 1349, 1350, 1558]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def strip_marker_block(text: str, start_mark: str, end_mark: str) -> str:
    pattern = re.compile(
        r"\r?\n?[ \t]*" + re.escape(start_mark) + r".*?" + re.escape(end_mark) + r"[ \t]*\r?\n?",
        re.S,
    )
    return pattern.sub("\n", text)


TRAILING_BLANK_LINES_RE = re.compile(r"(?:\n[ \t]*)+\Z")


def pre1950_sha256(text: str) -> str:
    """Hash of a state file as this generator found it: the 1950 block removed, blank lines and trailing
    whitespace dropped.

    bookmark_1950_states.json records it as base_sha256. It must not hash
    release_standalone/.../history/states: the standalone build copies mod/ over that folder, so after one
    build the "base" there is this generator's own previous output and the hash would change on every run.
    The pristine DH Workshop copy is not used either, because a 1950 state is built on the 1946 block
    and other mod/ edits, and --check must run without the Workshop install. This hash changes exactly
    when the text the 1950 block is added to changes, and is the same on every rerun.
    """
    body = strip_marker_block(text, MARK50_START, MARK50_END)
    canon = "\n".join(ln.rstrip() for ln in body.splitlines() if ln.strip())
    return sha256_bytes(canon.encode("utf-8"))


def with_1950_block(raw: str, body: list[str]) -> str:
    """Replace any 1950 block in a state file with ``1950.1.1 = { <body> }`` at the end of ``history``.

    The result is a fixed point: feeding it back in with the same body returns the same text.
    strip_marker_block leaves the newlines around a removed block, so the whitespace-only lines before
    the insertion point are dropped and exactly one blank line is put back; the last content line keeps
    its own bytes.
    """
    raw = strip_marker_block(raw, MARK50_START, MARK50_END)
    lines = [f"\t\t{MARK50_START}", "\t\t1950.1.1 = {"]
    lines += [f"\t\t\t{ln}" for ln in body]
    lines += ["\t\t}", f"\t\t{MARK50_END}"]
    block = "\n" + "\n".join(lines) + "\n\t"
    close_idx = find_history_close_index(raw)
    return TRAILING_BLANK_LINES_RE.sub("", raw[:close_idx]) + "\n" + block + raw[close_idx:]


def find_history_close_index(text: str) -> int:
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


def parse_state_full(text: str) -> tuple[int, str, str, set[str], list[int], list[int], set[str]]:
    """Return (sid, owner33, owner_before_1950, cores_added_1946, provs, vps, cores_before_1946)."""
    no_50 = strip_marker_block(text, MARK50_START, MARK50_END)
    # Extract 1946 block if present
    m46 = re.search(re.escape(MARK46_START) + r"(.*?)" + re.escape(MARK46_END), no_50, re.S)
    owner46 = ""
    cores46: set[str] = set()
    if m46:
        b46_clean = re.sub(r"#[^\n]*", "", m46.group(1))
        mo46 = re.search(r"\bowner\s*=\s*([A-Z0-9]{3})", b46_clean)
        if mo46:
            owner46 = mo46.group(1)
        cores46 = set(re.findall(r"\badd_core_of\s*=\s*([A-Z0-9]{3})", b46_clean))

    pre_46 = strip_marker_block(no_50, MARK46_START, MARK46_END)
    pre_clean = re.sub(r"#[^\n]*", "", pre_46)
    m_id = re.search(r"\bid\s*=\s*(\d+)", pre_clean)
    if not m_id:
        raise ValueError("State file missing id")
    sid = int(m_id.group(1))
    m_own = re.search(r"\bowner\s*=\s*([A-Z0-9]{3})", pre_clean)
    owner33 = m_own.group(1) if m_own else ""
    m_prv = re.search(r"\bprovinces\s*=\s*\{([^}]*)\}", pre_clean, re.S)
    provs = [int(x) for x in re.findall(r"\d+", m_prv.group(1))] if m_prv else []
    vps = [int(x) for x in re.findall(r"victory_points\s*=\s*\{\s*(\d+)\s+\d+", pre_clean)]
    cores_pre46 = set(re.findall(r"\badd_core_of\s*=\s*([A-Z0-9]{3})", pre_clean))
    owner_before_50 = owner46 if owner46 else owner33
    return sid, owner33, owner_before_50, cores46, provs, vps, cores_pre46


def compute_desired_1950_world(
    state_meta: dict[int, tuple[str, str, set[str], list[int], list[int], Path]]
) -> dict[int, tuple[str, list[str]]]:
    """Compute desired (owner_1950, add_cores_1950) for every state that changes from 1933 or 1946."""
    desired: dict[int, tuple[str, list[str]]] = {}

    def assign(sids: list[int] | set[int], owner: str, cores: list[str] | None = None) -> None:
        c_list = list(cores or [])
        for s in sids:
            if s in state_meta:
                desired[s] = (owner, c_list)

    # Default baseline: start from 1933 owner (Automatically reverses 1946-only partitions like UOZ/BOZ/FOZ/EGR/DPR/VNS!)
    for sid, (owner33, _, _, _, _, _) in state_meta.items():
        desired[sid] = (owner33, [])

    # --- 1. Greater Germanic Reich (GER: 43 core + Austria + Sudeten + Alsace-Moselle + Wartheland/Danzig + Gotenland) ---
    for sid, (owner33, _, _, _, _, _) in state_meta.items():
        if owner33 in ("GER", "AUS", "DNZ", "LUX"):
            desired[sid] = ("GER", ["GER"])
    assign([806, 69, 72, 74, 1406, 28, 1169, 802, 804, 188], "GER", ["GER"])
    assign([86, 87, 97, 98, 766, 798, 810, 1175, 102, 765, 137, 196], "GER", [])
    assign([85, 86, 766, 798], "GER", ["GER"])

    # --- 2. Ordensstaat Burgund (OBG: 16 contiguous states from Antwerp/Calais/Ost-Paris to Jura/Dijon) ---
    assign(
        [17, 18, 27, 29, 762, 763, 847, 1022, 1023, 1024, 1027, 6, 34, 964, 1204, 1553],
        "OBG",
        ["OBG"],
    )

    # --- 3. European Reichskommissariate & Collaborator States ---
    assign([9, 75, 1105], "PBM", ["PBM"])
    assign([70, 71, 1107, 1108, 1383], "SLO", ["SLO"])
    assign([664, 73, 1106, 45, 770, 1384], "HUN", ["HUN"])
    assign([10, 88, 89, 90, 91, 92, 886, 1170, 1428, 1489], "GGP", ["GGP"])
    assign([7, 35, 36, 960, 1118, 1128, 1145], "RND", ["RND"])
    for sid, (owner33, _, _, _, _, _) in state_meta.items():
        if owner33 == "NOR":
            desired[sid] = ("RNR", ["RNR"] if sid == 110 else [])
    # Denmark protectorate vs Atlantic TOFA islands
    assign([101, 841, 1323, 1693, 1695, 1696, 309, 695, 1150, 1153, 1552], "USA", [])
    assign([337], "ENG", [])

    # RK Britannien (RBR: Great Britain), United Ireland (IRE), & Free British Exile in Ottawa (1650)
    assign(
        [120, 121, 122, 123, 125, 126, 127, 128, 129, 130, 131, 132, 133, 136, 338, 801, 859, 942, 1172, 1712],
        "RBR",
        ["RBR"],
    )
    assign([119, 1281, 1282, 1283], "IRE", ["IRE"])
    assign([1650], "ENG", ["ENG"])

    # RK Ostland (ROS: Baltics except Memel 188 + Western/Soviet Belarus)
    for sid, (owner33, _, _, _, _, _) in state_meta.items():
        if owner33 in ("EST", "LAT", "LIT") and sid != 188:
            desired[sid] = ("ROS", ["ROS"] if sid == 12 else [])
    assign([94, 95, 96, 805, 885, 1171, 194, 204, 206, 207, 241, 1176], "ROS", [])

    # RK Ukraine (RUK) + Greater Romania (Transnistria/Odessa)
    assign(
        [93, 1499, 193, 197, 198, 199, 200, 201, 202, 203, 221, 225, 226, 227, 228, 259, 1143, 1331],
        "RUK",
        ["RUK"] if True else [],
    )
    assign([192, 1144], "ROM", [])

    # Greater Finland (East Karelia & Kola)
    assign([213, 215, 216, 1231, 1473, 1474, 1623, 1708], "FIN", [])

    # RK Kaukasien (RKA)
    assign(
        [
            229, 230, 231, 232, 233, 234, 235, 236, 237, 891, 892, 893, 894,
            1251, 1252, 1253, 1254, 1255, 1351, 1352, 1353, 1354, 1355, 1475, 1649,
        ],
        "RKA",
        ["RKA"],
    )

    # Shattered Russia (14 Warlords + 5 Central Asian Republics = 137 states)
    rus_137_set = set()
    for tag, sids in [
        ("KAZ", KAZ_STATES), ("UZB", UZB_STATES), ("TMS", TMS_STATES), ("KYR", KYR_STATES), ("TAJ", TAJ_STATES),
        ("VYK", VYK_STATES), ("VGC", VGC_STATES), ("URM", URM_STATES),
        ("SVD", SVD_STATES), ("TYU", TYU_STATES), ("OMK", OMK_STATES),
        ("NVS", NVS_STATES), ("TMK", TMK_STATES), ("KRS", KRS_STATES),
        ("IRK", IRK_STATES), ("FES", FES_STATES), ("AMR", AMR_STATES), ("MGD", MGD_STATES),
        ("SOV", SOV_WRRF_STATES),
    ]:
        rus_137_set.update(sids)
        assign(sids, tag, [tag])

    # Remaining Western/European 1933 SOV states -> RK Moskowien (RMO, capital 219 Moscow)
    assigned_sov = (
        rus_137_set
        | {137, 196, 194, 204, 206, 207, 241, 1176}
        | {192, 1144, 193, 197, 198, 199, 200, 201, 202, 203, 221, 225, 226, 227, 228, 259, 1143, 1331}
        | {213, 215, 216, 1231, 1473, 1474, 1623, 1708}
        | {
            229, 230, 231, 232, 233, 234, 235, 236, 237, 891, 892, 893, 894,
            1251, 1252, 1253, 1254, 1255, 1351, 1352, 1353, 1354, 1355, 1475, 1649,
        }
    )
    for sid, (owner33, _, _, _, _, _) in state_meta.items():
        if owner33 == "SOV" and sid not in assigned_sov:
            desired[sid] = ("RMO", ["RMO"] if sid == 219 else [])

    # --- 4. Mediterranean Imperium (ITA), Balkans & Middle East ---
    for sid, (owner33, _, _, _, _, _) in state_meta.items():
        if owner33 == "ETH":
            desired[sid] = ("ITA", [])
    assign([1, 735, 846, 116, 183, 268, 269, 103, 105, 1085, 1090, 1091, 1404, 454, 820, 821, 822, 823], "ITA", [])
    assign([818, 890, 1088], "ALB", ["ALB"])
    assign([104, 109, 978, 1084, 1086, 1087, 1089, 1228, 1570], "CRO", ["CRO"])
    assign([107, 108, 772, 819, 958, 1092], "SER", ["SER"])
    assign([106, 184, 77], "BUL", ["BUL"])
    assign([118], "SPA", ["SPA"])
    assign([803], "TUR", ["TUR"])
    assign([553, 554, 677, 680, 848, 940, 943, 945, 1008], "SYR", ["SYR"])
    assign([773, 549, 551, 840, 850, 853, 1268, 1269, 1270, 1271, 1273, 1274, 1275, 1278, 1279, 1663, 1747], "EGY", [])

    # --- 5. Three African Reichskommissariate (68 states) + Southern African Shield ---
    assign(RZA_STATES, "RZA", ["RZA"])
    assign(ROF_STATES, "ROF", ["ROF"])
    assign(RSW_STATES, "RSW", ["RSW"])
    assign([542, 799, 1051, 1798, 1799], "SAF", [])

    # --- 6. Greater East Asia Co-Prosperity Sphere vs Free China Interior ---
    # Imperial Japan direct territories & Pacific Honolulu line (incl. Hawaii 629 & Aleutians 650!)
    assign(
        [
            591, 743, 1036, 336, 333, 1004, 1005, 1006, 1007, 1009, 1010, 1011, 1302, 1319, 1420, 1571,
            629, 630, 631, 632, 638, 650, 422, 281,
            634, 639, 642, 643, 711, 712, 721, 727, 734, 1220, 1308, 1314, 1315, 1316, 1630,
        ],
        "JAP",
        [],
    )
    # Corporate State of Guangdong (GND: 8 Pearl River + HK/Macau/Zhanjiang ports)
    assign([592, 593, 326, 729, 728, 1094, 1516, 832], "GND", ["GND"])
    # Manchukuo + Rehe
    assign([610], "MAN", ["MAN"])
    # Mengjiang (6 states)
    assign([611, 612, 826, 621, 746, 827], "MEN", ["MEN"])
    # Nanjing Reorganized National Government (WJW: East, North & Central China)
    for sid, (owner33, _, _, _, _, _) in state_meta.items():
        if owner33 == "CHI":
            desired[sid] = ("WJW", ["WJW"])
    assign(
        [
            861, 862, 902, 909, 1525,  # former southern soviet pockets
            597, 1034, 1446,  # Shandong (except 743 Qingdao IJN base)
            608, 609, 614, 1559,  # Beiping, Tianjin, Hebei
            615, 825, 905, 1541,  # Shanxi
            602, 750,  # Hunan
            594, 599, 1320,  # Guangxi
        ],
        "WJW",
        ["WJW"],
    )
    # Free China Resistance Citadel (CHI: Chongqing, Sichuan, Xikang, Guizhou, Yunnan, Qinghai)
    for sid, (owner33, _, _, _, _, _) in state_meta.items():
        if owner33 in ("SCP", "XIK", "GUZ", "YUN", "QIH"):
            desired[sid] = ("CHI", ["CHI"])
    assign([901], "CHI", ["CHI"])
    # Northwest Anti-Japanese Guerrilla Zone (PRC: Yan'an, Shaanxi, Gansu, Ningxia)
    for sid, (owner33, _, _, _, _, _) in state_meta.items():
        if owner33 in ("YUL", "NWB", "GSU", "NXA"):
            desired[sid] = ("PRC", ["PRC"])
    # Consolidate TNG into XIJ (Xinjiang Border Directorate)
    for sid, (owner33, _, _, _, _, _) in state_meta.items():
        if owner33 == "TNG":
            desired[sid] = ("XIJ", ["XIJ"])
    # Second Philippine Republic (PHC)
    for sid, (owner33, _, _, _, _, _) in state_meta.items():
        if owner33 == "PHI":
            desired[sid] = ("PHC", ["PHC"])
    # State of Burma (BRC) + Thai Shan gains (SIA) + Azad Hind (AHD) + Pondicherry -> RAJ
    assign([288, 640, 906, 1307, 1531, 1532, 1533, 1534, 1537, 1538, 1539, 1540, 1542, 1592, 1603], "BRC", ["BRC"])
    assign([1535, 1536], "SIA", [])
    assign([430, 431, 432, 434, 733, 1341, 1342, 1343, 1344, 1369, 1370, 1371, 1372, 1373, 1374, 1618], "AHD", ["AHD"])
    assign([320, 1366, 1367, 1368], "RAJ", ["RAJ"])

    return desired


def build_state_overrides() -> dict[str, list[tuple[int, int]]]:
    """Write idempotent 1950.1.1 state blocks, update bookmark_1950_states.json & assets_base_lock.json."""
    base_state_files: dict[int, Path] = {}
    for fp in sorted(BASE_STATES_DIR.glob("*.txt")):
        txt = fp.read_text(encoding="utf-8-sig", errors="ignore")
        sid = parse_state_full(txt)[0]
        base_state_files[sid] = fp

    prev_1946_rels: set[str] = set()
    if MANIFEST_1946_PATH.is_file():
        b46 = json.loads(MANIFEST_1946_PATH.read_text(encoding="utf-8"))
        prev_1946_rels = set(b46.get("states", {}).keys())

    prev_1950_rels: set[str] = set()
    if MANIFEST_1950_PATH.is_file():
        b50 = json.loads(MANIFEST_1950_PATH.read_text(encoding="utf-8"))
        prev_1950_rels = set(b50.get("states", {}).keys())

    state_meta: dict[int, tuple[str, str, set[str], list[int], list[int], Path]] = {}
    cores_pre46_by_sid: dict[int, set[str]] = {}
    for sid, bfp in base_state_files.items():
        mfp = MOD_STATES_DIR / bfp.name
        src = mfp if mfp.is_file() else bfp
        txt = src.read_text(encoding="utf-8-sig", errors="ignore")
        _, owner33, owner_before_50, cores46, provs, vps, cores_pre46 = parse_state_full(txt)
        state_meta[sid] = (owner33, owner_before_50, cores46, provs, vps, src)
        cores_pre46_by_sid[sid] = cores_pre46

    desired = compute_desired_1950_world(state_meta)
    owners_1950 = {own for own, _ in desired.values()}

    MOD_STATES_DIR.mkdir(parents=True, exist_ok=True)
    manifest_states: dict[str, dict] = {}
    new_rels: set[str] = set()

    for sid in sorted(state_meta):
        owner33, owner_before_50, cores46, provs, vps, src_fp = state_meta[sid]
        own50, add_cores50 = desired[sid]
        overturned_46_cores = {
            c
            for c in cores46 - cores_pre46_by_sid[sid]
            if c not in owners_1950 or c in OVERTURNED_1946_CLAIMANTS
        }
        stale_46_cores = sorted(((cores46 & YALTA_1946_ONLY_CORES) | overturned_46_cores) - {own50} - set(add_cores50))
        needs_block = (own50 != owner_before_50) or bool(add_cores50) or bool(stale_46_cores)
        if not needs_block:
            # Strip any stale 1950 block if file is still in mod/
            mfp = MOD_STATES_DIR / src_fp.name
            if mfp.is_file():
                raw_m = mfp.read_text(encoding="utf-8-sig")
                if MARK50_START in raw_m:
                    cleaned = strip_marker_block(raw_m, MARK50_START, MARK50_END)
                    mfp.write_text(cleaned, encoding="utf-8", newline="\n")
            continue

        raw = src_fp.read_text(encoding="utf-8-sig")
        base_hash = pre1950_sha256(raw)
        body = [f"owner = {own50}"]
        body += [f"add_core_of = {c}" for c in add_cores50]
        body += [f"remove_core_of = {rc}" for rc in stale_46_cores]
        updated = with_1950_block(raw, body)
        out_fp = MOD_STATES_DIR / src_fp.name
        out_fp.write_text(updated, encoding="utf-8", newline="\n")

        rel = f"history/states/{src_fp.name}"
        new_rels.add(rel)
        manifest_states[rel] = {
            "id": sid,
            "owner_1933": owner33,
            "owner_before_1950": owner_before_50,
            "owner_1950": own50,
            "base_sha256": base_hash,
        }

    # Clean up any stale 1950-only state files that are NOT in 1946 manifest and NOT in NW permanent
    for old_rel in prev_1950_rels - new_rels:
        if old_rel not in prev_1946_rels and old_rel.lower() not in NW_PERMANENT_LOWER:
            old_fp = MOD_DIR / old_rel
            if old_fp.is_file():
                old_fp.unlink()
            # Restore into assets_base_lock if needed
            bfp = ROOT / "release_standalone" / "ShatteredDawn" / old_rel
            if ASSETS_LOCK_PATH.is_file() and bfp.is_file():
                alock = json.loads(ASSETS_LOCK_PATH.read_text(encoding="utf-8"))
                alock["files"][old_rel] = sha256_bytes(bfp.read_bytes())
                alock["count"] = len(alock["files"])
                ASSETS_LOCK_PATH.write_text(json.dumps(alock, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    manifest_payload = {
        "schema_version": 1,
        "bookmark": "DHGE_1950",
        "date": "1950.1.1",
        "count": len(manifest_states),
        "states": dict(sorted(manifest_states.items())),
    }
    MANIFEST_1950_PATH.write_text(
        json.dumps(manifest_payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )

    # Prune promoted states from baseline/assets_base_lock.json so mod/ and Tier-B lock remain 100% disjoint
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

    owner50_provs: dict[str, list[tuple[int, int]]] = {}
    for sid, (_, _, _, provs, vps, _) in sorted(state_meta.items()):
        own50 = desired[sid][0]
        if provs:
            pref = vps[0] if (vps and vps[0] in provs) else provs[0]
            owner50_provs.setdefault(own50, []).append((sid, pref))

    print(f"  1950 state overrides written: {len(manifest_states)} states across {len(owner50_provs)} live 1950 owners")
    return owner50_provs


TECH_PACK_1950 = """\tset_technology = {
\t\tSmall_Arms_1939 = 1
\t\tSmall_Arms_1942 = 1
\t\tInfantry_Kit_1935 = 1
\t\tInfantry_Kit_1942 = 1
\t\tHeavy_Weapons_1936 = 1
\t\tHeavy_Weapons_1942 = 1
\t\tArtillery_1935 = 1
\t\tArtillery_1942 = 1
\t\tSupport_Company = 1
\t\tRecon_1936 = 1
\t\tIndustrial_Management = 1
\t\tMass_Production = 1
\t\tTrain_1939 = 1
\t\tExperimental_Rocket_Engine = 1
\t\tRocket_Engine = 1
\t}"""

TECH_PACK_1950_SUPERPOWER = """\tset_technology = {
\t\tSmall_Arms_1939 = 1
\t\tSmall_Arms_1942 = 1
\t\tInfantry_Kit_1935 = 1
\t\tInfantry_Kit_1942 = 1
\t\tHeavy_Weapons_1936 = 1
\t\tHeavy_Weapons_1942 = 1
\t\tArtillery_1935 = 1
\t\tArtillery_1942 = 1
\t\tSupport_Company = 1
\t\tRecon_1936 = 1
\t\tIndustrial_Management = 1
\t\tMass_Production = 1
\t\tTrain_1939 = 1
\t\tExperimental_Rocket_Engine = 1
\t\tRocket_Engine = 1
\t\tAtomic_Research_Tech = 1
\t\tNuclear_Research_Tech = 1
\t\tControlled_Nuclear_Chain_Reaction = 1
\t\tNuclear_Reactor_Tech = 1
\t\tNuclear_Bomb_Tech = 1
\t}"""


def strip_top_level_recruits(txt: str) -> str:
    """Remove the legacy top-level `# [DHGE_1950_RECRUIT_START]..END` block (and the blank lines around it).

    Undated history lines run at every start date, so a top-level block leaked the 1950 characters
    into the 1933 and 1946 rosters. The recruits now live inside the 1950.1.1 block (add_1950_recruits).
    """
    return re.sub(
        r"\n*[ \t]*" + re.escape(REC50_START) + r".*?" + re.escape(REC50_END) + r"[ \t]*\n*",
        "\n\n",
        txt,
        flags=re.S,
    )


def add_1950_recruits(body: str, char_ids: list[str]) -> str:
    """Recruit the 1950-only characters at the top of the `1950.1.1 = {` block, ahead of its promote_character.

    Recruiting inside the dated block is the vanilla pattern for start-specific leaders
    (vanilla ENG 1939.1.1: `recruit_character` + `promote_character = ENG_neville_chamberlain`,
    who is recruited nowhere else), so the characters exist only in the 1950 start.
    """
    if not char_ids:
        return body
    head, sep, rest = body.partition("\n")
    return head + sep + "".join(f"\trecruit_character = {cid}\n" for cid in char_ids) + rest


def update_country_histories() -> None:
    """Recruit static Act II / 1950 characters cleanly and append idempotent 1950.1.1 country blocks."""
    # 1. 1950-only characters, recruited inside each file's 1950.1.1 block (see add_1950_recruits).
    #    Italy (Mussolini), Croatia (Pavelic), Serbia (Nedic) and Slovakia (Tiso) use their existing DH leaders.
    recruits_spec: dict[str, list[str]] = {
        "OBG - Order State of Burgundy.txt": [
            "DHGE_act2_OBG_Heinrich_Himmler",
            "DHGE_act2_OBG_Leon_Degrelle",
            "DHGE_act2_OBG_Ernst_Kaltenbrunner",
            "DHGE_act2_OBG_Sepp_Dietrich",
        ],
        "SOV - Soviet union.txt": [
            "DHGE_act2_SOV_Zhukov",
            "DHGE_act2_SOV_Tukhachevsky",
            "DHGE_act2_SOV_Voroshilov",
            "DHGE_act2_SOV_Akhromeyev",
        ],
        "VYK - Imperial Regency of Vyatka.txt": ["DHGE_act2_VYK_Vladimir", "DHGE_act2_VYK_Gul", "DHGE_act2_VYK_Shulgin"],
        "VGC - Volga Liberation Committee.txt": ["DHGE_act2_VGC_Vlasov", "DHGE_act2_VGC_Bunyachenko", "DHGE_act2_VGC_Zykov"],
        "URM - Cis-Ural Directorate.txt": ["DHGE_act2_URM_Zhdanov", "DHGE_act2_URM_Voznesensky", "DHGE_act2_URM_Suslov"],
        "SVD - Ural Military District.txt": ["DHGE_act2_SVD_Rokossovsky", "DHGE_act2_SVD_Batov", "DHGE_act2_SVD_Kuznetsov"],
        "TYU - West Siberian Gosplan.txt": ["DHGE_act2_TYU_Kaganovich", "DHGE_act2_TYU_Khrushchev", "DHGE_act2_TYU_Bulganin"],
        "OMK - League of Vengeance.txt": ["DHGE_act2_OMK_Karbyshev", "DHGE_act2_OMK_Yazov", "DHGE_act2_OMK_Lelyushenko"],
        "NVS - Siberian Industrial Federation.txt": ["DHGE_act2_NVS_Pokryshkin", "DHGE_act2_NVS_Shukshin", "DHGE_act2_NVS_Koryagin"],
        "TMK - Central Siberian Republic.txt": ["DHGE_act2_TMK_Pasternak", "DHGE_act2_TMK_Sakharov", "DHGE_act2_TMK_Shostakovich"],
        "KRS - Yenisei Popular Army.txt": ["DHGE_act2_KRS_Andreyev", "DHGE_act2_KRS_Govorov", "DHGE_act2_KRS_Galanskov"],
        "IRK - Soviet Presidium of Irkutsk.txt": ["DHGE_act2_IRK_Yagoda", "DHGE_act2_IRK_Sablin", "DHGE_act2_IRK_Bessonov"],
        "FES - Far Eastern Republic.txt": ["DHGE_act2_FES_Mikhail", "DHGE_act2_FES_Shepunov"],
        "AMR - Amur Nationalist State.txt": ["DHGE_act2_AMR_Rodzaevsky", "DHGE_act2_AMR_Okhotin"],
        "MGD - Magadan Pacific Republic.txt": ["DHGE_act2_MGD_Matkovsky", "DHGE_act2_MGD_Petlin", "DHGE_act2_MGD_WerBell"],
        "KAZ - Kazakhstan.txt": ["DHGE_act2_KAZ_Shayakhmetov"],
        "UZB - Uzbekistan.txt": ["DHGE_act2_UZB_Yusupov"],
        "TMS - Turkmenistan.txt": ["DHGE_act2_TMS_Babayev"],
        "KYR - Kyrgyzstan.txt": ["DHGE_act2_KYR_Razzakov"],
        "TAJ - Tajikistan.txt": ["DHGE_act2_TAJ_Gafurov"],
        "RZA - Reichskommissariat Zentralafrika.txt": ["DHGE_act2_RZA_Siegfried_Muller"],
        "ROF - Reichskommissariat Ostafrika.txt": ["DHGE_act2_ROF_Hans_Huttig"],
        "RSW - Reichskommissariat Sudwestafrika.txt": ["DHGE_act2_RSW_Wolfgang_Schenck"],
        "WJW - Reorganized China.txt": [
            "DHGE_act2_WJW_Chen_Gongbo",
            "DHGE_act2_WJW_Gao_Zongwu",
            "DHGE_act2_WJW_Zhou_Fohai",
            "DHGE_act2_WJW_Mei_Siping",
            "DHGE_act2_WJW_Ren_Yuandao",
        ],
        "GND - Guangdong.txt": ["DHGE_v630_GND_Kenji_Matsushita_CEO"],
        "JAP - Japan.txt": ["DHGE_v630_JAP_Fumimaro_Konoe_PM"],
        "USA - USA.txt": ["DHGE_v630_USA_Thomas_Dewey_1950"],
        "ENG - Britain.txt": ["DHGE_v630_ENG_Winston_Churchill_Exile"],
        "FRA - France.txt": ["DHGE_act2_COL_Philippe_Petain"],
        "RNA - Reichskommissariat Nordamerika.txt": ["DHGE_v630_RNA_John_Smith"],
        "PSA - Pacific States of America.txt": ["DHGE_v630_PSA_Nobusuke_Tagomi"],
        "ITA - Italy.txt": ["DHGE_v640_ITA_King_Umberto_II"],
        "GRE - Greece.txt": ["DHGE_v640_GRE_Konstantinos_Logothetopoulos"],
        "DEN - Denmark.txt": ["DHGE_DEN_Erik_Scavenius"],
        "DEI - Dutch East Indies.txt": ["DHGE_DEI_Sukarno"],
        "CAN - Canada.txt": ["DHGE_v640_CAN_Louis_St_Laurent"],
        "BUL - Bulgaria.txt": ["DHGE_BUL_Prince_Kiril"],
    }

    touched_files: set[Path] = set()
    for fp in sorted(MOD_COUNTRIES_DIR.glob("*.txt")):
        raw = fp.read_text(encoding="utf-8-sig")
        if REC50_START not in raw:
            continue
        fp.write_text(strip_top_level_recruits(raw.replace("\r\n", "\n")), encoding="utf-8", newline="\n")
        touched_files.add(fp)

    # 2. Dated 1950.1.1 country history blocks (cleanly overrides any 1946.1.1 Yalta politics/puppets/ideas!)
    blocks_1950: dict[str, str] = {
        "GER - Germany.txt": f"""1950.1.1 = {{
{TECH_PACK_1950_SUPERPOWER}
\tset_oob = "DHGE_1950_GER"
\tset_capital = {{ state = 1057 }}
\tdrop_cosmetic_tag = yes
\tset_research_slots = 5
\tset_stability = 0.56
\tset_war_support = 0.62
\tremove_ideas = {{
\t\tGER_A_State_Within_a_State
\t\tGER_The_Weimar_Era
\t\tGER_Destroyed_German_Spirit
\t\tGER_Treaty_of_Versailles
\t\tGER_Sino_German_Cooperation
\t}}
\tadd_ideas = {{
\t\tDHGE_act2_bloc_continental_pact
\t\tDHGE_act2_eur_victory_boom
\t\tDHGE_v630_ger_lowenzahn_deterrence
\t}}
\tset_politics = {{
\t\truling_party = fascist
\t\telections_allowed = no
\t}}
\tset_popularities = {{
\t\tfascist = 74
\t\tauthoritarian = 16
\t\tdemocratic = 5
\t\tsocialist = 3
\t\tcommunist = 2
\t}}
\tpromote_character = GER_Adolf_Hitler
\tpuppet = RBR
\tpuppet = RND
\tpuppet = RNR
\tpuppet = GGP
\tpuppet = PBM
\tpuppet = ROS
\tpuppet = RUK
\tpuppet = RMO
\tpuppet = RKA
\tpuppet = DEN
\tpuppet = FRA
\tpuppet = SLO
\tpuppet = RZA
\tpuppet = ROF
\tpuppet = RSW
\tadd_equipment_to_stockpile = {{ type = Small_Arms_equipment_1942 amount = 45000 producer = GER }}
\tadd_equipment_to_stockpile = {{ type = Artillery_equipment_1942 amount = 2400 producer = GER }}
\tadd_equipment_to_stockpile = {{ type = Support_equipment_1 amount = 1800 producer = GER }}
\t# Martin Bormann replaces the 1933 deputy Kurt von Schleicher (killed in 1934)
\tremove_ideas = GER_Kurt_von_Schleicher_Deputy
\tadd_ideas = GER_Martin_Bormann_Deputy
}}""",
        "OBG - Order State of Burgundy.txt": f"""1950.1.1 = {{
{TECH_PACK_1950_SUPERPOWER}
\tset_oob = "DHGE_1950_OBG"
\tset_capital = {{ state = 17 }}
\tset_research_slots = 4
\tset_stability = 0.50
\tset_war_support = 0.84
\tadd_ideas = {{
\t\tDHGE_act2_obg_secrecy_veil
\t\tDHGE_v630_obg_globalplan_shadow
\t}}
\tset_politics = {{
\t\truling_party = fascist
\t\telections_allowed = no
\t}}
\tset_popularities = {{
\t\tfascist = 86
\t\tauthoritarian = 10
\t\tdemocratic = 2
\t\tsocialist = 1
\t\tcommunist = 1
\t}}
\tpromote_character = DHGE_act2_OBG_Heinrich_Himmler
\tadd_equipment_to_stockpile = {{ type = Small_Arms_equipment_1942 amount = 16000 producer = GER }}
\tadd_equipment_to_stockpile = {{ type = Artillery_equipment_1942 amount = 750 producer = GER }}
\tadd_equipment_to_stockpile = {{ type = Support_equipment_1 amount = 650 producer = GER }}
}}""",
        "JAP - Japan.txt": f"""1950.1.1 = {{
{TECH_PACK_1950_SUPERPOWER}
\tset_oob = "DHGE_1950_JAP"
\t# Ship techs for DHGE_1950_JAP_navy: without CVL_* the game has no light-carrier variant and crashes creating the fleet
\tset_technology = {{
\t\tDD_1936 = 1
\t\tDD_1940 = 1
\t\tDD_1945 = 1
\t\tCL_1933 = 1
\t\tCL_1936 = 1
\t\tCL_1940 = 1
\t\tCL_1945 = 1
\t\tCA_1936 = 1
\t\tCA_1940 = 1
\t\tCA_1945 = 1
\t\tSS_1933 = 1
\t\tSS_1936 = 1
\t\tSS_1940 = 1
\t\tSS_1945 = 1
\t\tBB_1933 = 1
\t\tBB_1940 = 1
\t\tCV_1933 = 1
\t\tCV_1936 = 1
\t\tCV_1940 = 1
\t\tCV_1945 = 1
\t\tCVL_1940 = 1
\t\tCVL_1945 = 1
\t\tCV_Fighter_1933 = 1
\t\tCV_Fighter_1936 = 1
\t\tCV_Fighter_1940 = 1
\t\tCV_Fighter_1943 = 1
\t\tCV_Fighter_1945 = 1
\t\tCV_Attacker_1933 = 1
\t\tCV_Attacker_1936 = 1
\t\tCV_Attacker_1940 = 1
\t\tCV_Attacker_1943 = 1
\t\tCV_Attacker_1945 = 1
\t}}
\tset_research_slots = 5
\tset_stability = 0.58
\tset_war_support = 0.64
\tremove_ideas = {{
\t\tDHGE_v300_jap_scap_mandate
\t\tJAP_The_Fading_Ballot_Box
\t\tJAP_Divided_Command_System
\t}}
\tadd_ideas = {{
\t\tDHGE_act2_bloc_coprosperity
\t\tDHGE_act2_jap_bubble_crisis
\t\tDHGE_v630_jap_honolulu_hegemony
\t}}
\tset_politics = {{
\t\truling_party = authoritarian
\t\telections_allowed = no
\t}}
\tset_popularities = {{
\t\tauthoritarian = 54
\t\tfascist = 30
\t\tdemocratic = 10
\t\tsocialist = 4
\t\tcommunist = 2
\t}}
\tpromote_character = DHGE_v630_JAP_Fumimaro_Konoe_PM
\tset_naval_oob = "DHGE_1950_JAP_navy"
\tpuppet = MAN
\tpuppet = MEN
\tpuppet = WJW
\tpuppet = GND
\tpuppet = PHC
\tpuppet = BRC
\tpuppet = VIN
\tpuppet = DEI
\tpuppet = AHD
\tadd_equipment_to_stockpile = {{ type = Small_Arms_equipment_1942 amount = 36000 producer = JAP }}
\tadd_equipment_to_stockpile = {{ type = Artillery_equipment_1942 amount = 1800 producer = JAP }}
\tadd_equipment_to_stockpile = {{ type = Support_equipment_1 amount = 1400 producer = JAP }}
}}""",
        "USA - USA.txt": f"""1950.1.1 = {{
{TECH_PACK_1950_SUPERPOWER}
\tset_oob = "DHGE_1950_USA"
\tset_naval_oob = "DHGE_1950_USA_navy"
\tset_research_slots = 5
\tset_stability = 0.68
\tset_war_support = 0.52
\tdiplomatic_relation = {{ country = JAP relation = guarantee active = no }}
\tremove_ideas = {{
\t\tUSA_The_Great_Depression
\t\tUSA_the_Noble_Experiment
\t\tUSA_The_Lochner_Era
\t}}
\tadd_ideas = {{
\t\tDHGE_act2_bloc_tofa
\t\tDHGE_v630_usa_honolulu_scar
\t}}
\tset_party_name = {{
\t\tideology = democratic
\t\tlong_name = USA_democratic_party_long
\t\tname = USA_democratic_party
\t}}
\tset_politics = {{
\t\truling_party = democratic
\t\tlast_election = "1948.11.2"
\t\telection_frequency = 48
\t\telections_allowed = yes
\t}}
\tset_popularities = {{
\t\tdemocratic = 76
\t\tsocialist = 10
\t\tauthoritarian = 8
\t\tcommunist = 3
\t\tfascist = 3
\t}}
\tpromote_character = DHGE_v630_USA_Thomas_Dewey_1950
\tadd_equipment_to_stockpile = {{ type = Small_Arms_equipment_1942 amount = 48000 producer = USA }}
\tadd_equipment_to_stockpile = {{ type = Artillery_equipment_1942 amount = 2600 producer = USA }}
\tadd_equipment_to_stockpile = {{ type = Support_equipment_1 amount = 2000 producer = USA }}
}}""",
        "ITA - Italy.txt": f"""1950.1.1 = {{
{TECH_PACK_1950_SUPERPOWER}
\tset_oob = "DHGE_1950_ITA"
\tset_research_slots = 4
\tset_stability = 0.62
\tset_war_support = 0.55
\tadd_ideas = {{
\t\tDHGE_v630_ita_mare_nostrum_rift
\t}}
\tset_politics = {{
\t\truling_party = fascist
\t\telections_allowed = no
\t}}
\tset_popularities = {{
\t\tfascist = 62
\t\tauthoritarian = 18
\t\tdemocratic = 12
\t\tsocialist = 5
\t\tcommunist = 3
\t}}
\tpromote_character = ITA_Benito_Mussolini
\tpuppet = ALB
\tpuppet = CRO
\tpuppet = GRE
\tadd_equipment_to_stockpile = {{ type = Small_Arms_equipment_1942 amount = 24000 producer = ITA }}
\tadd_equipment_to_stockpile = {{ type = Artillery_equipment_1942 amount = 1100 producer = ITA }}
\tadd_equipment_to_stockpile = {{ type = Support_equipment_1 amount = 900 producer = ITA }}
\t# Umberto II is King after Vittorio Emanuele III's death on 28 Dec 1947
\tremove_ideas = ITA_Vittorio_Emanuele_III_Deputy
\tadd_ideas = DHGE_v640_ITA_Umberto_II_Deputy
}}""",
        "SOV - Soviet union.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_oob = "DHGE_1950_SOV"
\tset_capital = {{ state = 397 }}
\tset_cosmetic_tag = DHGE_act2_SOV_WRF
\tdismantle_faction = yes
\tend_puppet = MON
\tend_puppet = TAN
\tset_research_slots = 4
\tset_stability = 0.58
\tset_war_support = 0.80
\tadd_ideas = {{
\t\tDHGE_act2_rus_wrf_red_banner
\t\tDHGE_act2_rus_evac_industry
\t\tDHGE_act2_rus_warlord_cap_regional
\t}}
\tset_politics = {{
\t\truling_party = socialist
\t\telections_allowed = no
\t}}
\tset_popularities = {{
\t\tsocialist = 60
\t\tcommunist = 26
\t\tauthoritarian = 8
\t\tdemocratic = 4
\t\tfascist = 2
\t}}
\tpromote_character = DHGE_act2_SOV_Zhukov
\tadd_equipment_to_stockpile = {{ type = Small_Arms_equipment_1942 amount = 14000 producer = SOV }}
\tadd_equipment_to_stockpile = {{ type = Artillery_equipment_1942 amount = 620 producer = SOV }}
\tadd_equipment_to_stockpile = {{ type = Support_equipment_1 amount = 450 producer = SOV }}
}}""",
        "WJW - Reorganized China.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_oob = "DHGE_1950_WJW"
\tset_capital = {{ state = 613 }}
\tset_research_slots = 4
\tset_stability = 0.52
\tset_war_support = 0.56
\tadd_ideas = {{
\t\tDHGE_act2_wjw_unequal_treaty
\t\tDHGE_act2_wjw_army_restrictions
\t}}
\tset_politics = {{
\t\truling_party = authoritarian
\t\telections_allowed = no
\t}}
\tset_popularities = {{
\t\tauthoritarian = 56
\t\tfascist = 24
\t\tdemocratic = 10
\t\tsocialist = 6
\t\tcommunist = 4
\t}}
\tpromote_character = DHGE_act2_WJW_Chen_Gongbo
\tadd_equipment_to_stockpile = {{ type = Small_Arms_equipment_1942 amount = 18000 producer = JAP }}
\tadd_equipment_to_stockpile = {{ type = Artillery_equipment_1942 amount = 700 producer = JAP }}
\tadd_equipment_to_stockpile = {{ type = Support_equipment_1 amount = 500 producer = JAP }}
}}""",
        "GND - Guangdong.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_oob = "DHGE_1950_GND"
\tset_capital = {{ state = 592 }}
\tset_cosmetic_tag = DHGE_GND_CORPORATE
\tset_research_slots = 4
\tset_stability = 0.56
\tset_war_support = 0.38
\tremove_ideas = {{
\t\tGND_Chen_Jitang_Deputy
\t\tagrarian_economy
\t}}
\tadd_ideas = {{
\t\tDHGE_act2_gnd_corporate_charter
\t\tDHGE_act2_gnd_prosperity_stable
\t\tDHGE_v630_gnd_silicon_pearl
\t}}
\tset_politics = {{
\t\truling_party = fascist
\t\telections_allowed = no
\t}}
\tset_popularities = {{
\t\tfascist = 52
\t\tauthoritarian = 30
\t\tdemocratic = 10
\t\tsocialist = 5
\t\tcommunist = 3
\t}}
\tpromote_character = DHGE_v630_GND_Kenji_Matsushita_CEO
\tadd_equipment_to_stockpile = {{ type = Small_Arms_equipment_1942 amount = 8500 producer = JAP }}
\tadd_equipment_to_stockpile = {{ type = Support_equipment_1 amount = 380 producer = JAP }}
}}""",
        "CHI - China.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_oob = "DHGE_1950_CHI"
\tset_naval_oob = "DHGE_1950_CHI_navy"
\tset_capital = {{ state = 605 }}
\tset_research_slots = 4
\tset_stability = 0.56
\tset_war_support = 0.78
\tadd_ideas = {{
\t\tDHGE_v630_chi_southwest_bastion
\t}}
\tset_politics = {{
\t\truling_party = authoritarian
\t\telections_allowed = no
\t}}
\tset_popularities = {{
\t\tauthoritarian = 64
\t\tdemocratic = 16
\t\tsocialist = 10
\t\tcommunist = 8
\t\tfascist = 2
\t}}
\tpromote_character = CHI_Chiang_Kai_Shek
\tadd_equipment_to_stockpile = {{ type = Small_Arms_equipment_1942 amount = 16000 producer = USA }}
\tadd_equipment_to_stockpile = {{ type = Artillery_equipment_1942 amount = 640 producer = USA }}
\tadd_equipment_to_stockpile = {{ type = Support_equipment_1 amount = 480 producer = USA }}
}}""",
        "PRC - ComChina.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_oob = "DHGE_1950_PRC"
\tset_capital = {{ state = 622 }}
\tdrop_cosmetic_tag = yes
\tset_research_slots = 3
\tset_stability = 0.68
\tset_war_support = 0.84
\tset_politics = {{
\t\truling_party = communist
\t\telections_allowed = no
\t}}
\tset_popularities = {{
\t\tcommunist = 78
\t\tsocialist = 12
\t\tdemocratic = 6
\t\tauthoritarian = 3
\t\tfascist = 1
\t}}
\tadd_equipment_to_stockpile = {{ type = Small_Arms_equipment_1942 amount = 11000 producer = PRC }}
\tadd_equipment_to_stockpile = {{ type = Artillery_equipment_1942 amount = 380 producer = PRC }}
\tpromote_character = {{ character = PRC_Mao_Zedong ideology = maoism }}
}}""",
        "ENG - Britain.txt": f"""1950.1.1 = {{
{TECH_PACK_1950_SUPERPOWER}
\tset_oob = "DHGE_1950_ENG"
\tset_capital = {{ state = 1650 }}
\tset_cosmetic_tag = DHGE_v630_ENG_OTTAWA_EXILE
\tdismantle_faction = yes
\tend_puppet = JOR
\tend_puppet = KUW
\tend_puppet = EGY
\tend_puppet = RHD
\tend_puppet = SWK
\tend_puppet = BRU
\tend_puppet = UAE
\tend_puppet = BHR
\tend_puppet = QAT
\tend_puppet = TON
\tend_puppet = ZNB
\tend_puppet = OMA
\tend_puppet = SWZ
\tend_puppet = RAJ
\tend_puppet = CAN
\tend_puppet = NFL
\tend_puppet = IRE
\tend_puppet = SAF
\tend_puppet = AST
\tend_puppet = NZL
\tset_research_slots = 4
\tset_stability = 0.62
\tset_war_support = 0.66
\tadd_ideas = {{
\t\tDHGE_v630_eng_crown_in_exile
\t}}
\tset_politics = {{
\t\truling_party = democratic
\t\tlast_election = "1947.6.12"
\t\telection_frequency = 60
\t\telections_allowed = yes
\t}}
\tset_popularities = {{
\t\tdemocratic = 58
\t\tsocialist = 28
\t\tauthoritarian = 10
\t\tcommunist = 2
\t\tfascist = 2
\t}}
\tpromote_character = DHGE_v630_ENG_Winston_Churchill_Exile
\tadd_equipment_to_stockpile = {{ type = Small_Arms_equipment_1942 amount = 12000 producer = USA }}
\tadd_equipment_to_stockpile = {{ type = Artillery_equipment_1942 amount = 450 producer = USA }}
\tadd_equipment_to_stockpile = {{ type = Support_equipment_1 amount = 400 producer = USA }}
}}""",
        "CAN - Canada.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_capital = {{ state = 276 }}
\tset_research_slots = 4
\tset_stability = 0.72
\tset_war_support = 0.54
\t# Prime Minister Louis St. Laurent (from 15 Nov 1948)
\tpromote_character = DHGE_v640_CAN_Louis_St_Laurent
}}""",
        "FRA - France.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_oob = "DHGE_1950_FRA"
\tset_capital = {{ state = 26 }}
\tset_cosmetic_tag = VIC
\tleave_faction = yes
\tend_puppet = TUN
\tset_research_slots = 4
\tset_stability = 0.48
\tset_war_support = 0.34
\tset_politics = {{
\t\truling_party = authoritarian
\t\telections_allowed = no
\t}}
\tset_popularities = {{
\t\tauthoritarian = 58
\t\tfascist = 24
\t\tdemocratic = 10
\t\tsocialist = 5
\t\tcommunist = 3
\t}}
\tpromote_character = DHGE_act2_COL_Philippe_Petain
\tadd_equipment_to_stockpile = {{ type = Small_Arms_equipment_1942 amount = 9500 producer = FRA }}
\t# Pierre Laval heads the Vichy government under Petain
\tremove_ideas = FRA_Albert_Lebrun_Deputy
\tadd_ideas = FRA_Pierre_Laval_Deputy
}}""",
        "RBR - Reichskommissariat Britannien.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_oob = "DHGE_1950_RBR"
\tset_capital = {{ state = 126 }}
\tset_research_slots = 4
\tset_stability = 0.42
\tset_war_support = 0.46
\tadd_ideas = {{
\t\tDHGE_v630_rbr_hmmlr_insurgency
\t}}
\tset_politics = {{
\t\truling_party = fascist
\t\telections_allowed = no
\t}}
\tset_popularities = {{
\t\tfascist = 52
\t\tauthoritarian = 20
\t\tdemocratic = 18
\t\tsocialist = 7
\t\tcommunist = 3
\t}}
\tpromote_character = DHGE_v260_RBR_Franz_Six
\tadd_equipment_to_stockpile = {{ type = Small_Arms_equipment_1942 amount = 11000 producer = GER }}
\tadd_equipment_to_stockpile = {{ type = Support_equipment_1 amount = 420 producer = GER }}
}}""",
        "RMO - Reichskommissariat Moskowien.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_oob = "DHGE_1950_RMO"
\tset_capital = {{ state = 219 }}
\tset_research_slots = 3
\tset_stability = 0.38
\tset_war_support = 0.58
\tset_politics = {{ ruling_party = fascist elections_allowed = no }}
\tset_popularities = {{ fascist = 62 authoritarian = 18 socialist = 10 communist = 6 democratic = 4 }}
\tpromote_character = RMO_Siegfried_Kasche
\tadd_equipment_to_stockpile = {{ type = Small_Arms_equipment_1942 amount = 14000 producer = GER }}
\tadd_equipment_to_stockpile = {{ type = Artillery_equipment_1942 amount = 520 producer = GER }}
}}""",
        "RUK - Reichskommissariat Ukraine.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_oob = "DHGE_1950_RUK"
\tset_capital = {{ state = 202 }}
\tset_research_slots = 3
\tset_stability = 0.36
\tset_war_support = 0.54
\tset_politics = {{ ruling_party = fascist elections_allowed = no }}
\tset_popularities = {{ fascist = 64 authoritarian = 18 democratic = 8 socialist = 6 communist = 4 }}
\tpromote_character = RUK_Erich_Koch
\tadd_equipment_to_stockpile = {{ type = Small_Arms_equipment_1942 amount = 11000 producer = GER }}
}}""",
        "ROS - Reichskommissariat Ostland.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_oob = "DHGE_1950_ROS"
\tset_capital = {{ state = 12 }}
\tset_research_slots = 3
\tset_stability = 0.46
\tset_war_support = 0.50
\tset_politics = {{ ruling_party = fascist elections_allowed = no }}
\tset_popularities = {{ fascist = 58 authoritarian = 22 democratic = 12 socialist = 5 communist = 3 }}
\tpromote_character = ROS_Hinrich_Lohse
\tadd_equipment_to_stockpile = {{ type = Small_Arms_equipment_1942 amount = 8500 producer = GER }}
}}""",
        "RKA - Reichskommissariat Kaukasus.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_oob = "DHGE_1950_RKA"
\tset_capital = {{ state = 229 }}
\tset_research_slots = 3
\tset_stability = 0.38
\tset_war_support = 0.60
\tset_politics = {{ ruling_party = fascist elections_allowed = no }}
\tset_popularities = {{ fascist = 66 authoritarian = 20 socialist = 6 communist = 4 democratic = 4 }}
\tpromote_character = RKA_Arno_Schickedanz
\tadd_equipment_to_stockpile = {{ type = Small_Arms_equipment_1942 amount = 7500 producer = GER }}
}}""",
        "GGP - Generalgouvernement Polen.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_oob = "DHGE_1950_GGP"
\tset_capital = {{ state = 10 }}
\tset_research_slots = 3
\tset_stability = 0.35
\tset_war_support = 0.50
\tset_politics = {{ ruling_party = fascist elections_allowed = no }}
\tset_popularities = {{ fascist = 60 authoritarian = 16 democratic = 14 socialist = 6 communist = 4 }}
\tpromote_character = GGP_Hans_Frank
\tadd_equipment_to_stockpile = {{ type = Small_Arms_equipment_1942 amount = 7000 producer = GER }}
}}""",
        "RND - Reichskommisariat Niederlande.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_capital = {{ state = 7 }}
\tset_research_slots = 3
\tset_politics = {{ ruling_party = fascist elections_allowed = no }}
\tset_popularities = {{ fascist = 58 authoritarian = 18 democratic = 16 socialist = 5 communist = 3 }}
}}""",
        "RNR - Reichskommisariat Norwegen.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_capital = {{ state = 110 }}
\tset_research_slots = 3
\tset_politics = {{ ruling_party = fascist elections_allowed = no }}
\tset_popularities = {{ fascist = 56 authoritarian = 18 democratic = 18 socialist = 5 communist = 3 }}
}}""",
        "HOL - Holland.txt": """1950.1.1 = {
\t# DEI owns 33 states in 1950 and must be free of its 1933 Dutch overlord before JAP takes it as a puppet
\tend_puppet = DEI
}""",
        "RZA - Reichskommissariat Zentralafrika.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_oob = "DHGE_1950_RZA"
\tset_capital = {{ state = 295 }}
\tset_research_slots = 3
\tset_stability = 0.44
\tset_war_support = 0.54
\tset_politics = {{ ruling_party = fascist elections_allowed = no }}
\tset_popularities = {{ fascist = 62 authoritarian = 24 democratic = 6 socialist = 5 communist = 3 }}
\tpromote_character = DHGE_act2_RZA_Siegfried_Muller
\tadd_equipment_to_stockpile = {{ type = Small_Arms_equipment_1942 amount = 6500 producer = GER }}
}}""",
        "ROF - Reichskommissariat Ostafrika.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_oob = "DHGE_1950_ROF"
\tset_capital = {{ state = 546 }}
\tset_research_slots = 3
\tset_stability = 0.40
\tset_war_support = 0.68
\tset_politics = {{ ruling_party = fascist elections_allowed = no }}
\tset_popularities = {{ fascist = 74 authoritarian = 16 democratic = 4 socialist = 4 communist = 2 }}
\tpromote_character = DHGE_act2_ROF_Hans_Huttig
\tadd_equipment_to_stockpile = {{ type = Small_Arms_equipment_1942 amount = 7000 producer = GER }}
}}""",
        "RSW - Reichskommissariat Sudwestafrika.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_oob = "DHGE_1950_RSW"
\tset_capital = {{ state = 541 }}
\tset_research_slots = 3
\tset_stability = 0.46
\tset_war_support = 0.56
\tset_politics = {{ ruling_party = fascist elections_allowed = no }}
\tset_popularities = {{ fascist = 60 authoritarian = 26 democratic = 8 socialist = 4 communist = 2 }}
\tpromote_character = DHGE_act2_RSW_Wolfgang_Schenck
\tadd_equipment_to_stockpile = {{ type = Small_Arms_equipment_1942 amount = 5500 producer = GER }}
}}""",
        "SAF - South Africa.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_oob = "DHGE_1950_SAF"
\tset_research_slots = 4
\tset_stability = 0.60
\tset_war_support = 0.62
\tset_politics = {{ ruling_party = democratic last_election = "1948.5.26" election_frequency = 60 elections_allowed = yes }}
\tset_popularities = {{ democratic = 52 authoritarian = 32 fascist = 8 socialist = 6 communist = 2 }}
\tadd_equipment_to_stockpile = {{ type = Small_Arms_equipment_1942 amount = 9500 producer = USA }}
\tadd_equipment_to_stockpile = {{ type = Artillery_equipment_1942 amount = 380 producer = USA }}
\t# Jan Hofmeyr died on 3 Dec 1948
\tremove_ideas = DHGE_act2_SAF_Jan_Hofmeyr_Deputy
\tclr_country_flag = DHGE_act2_saf_hofmeyr_active
}}""",
        "OMK - League of Vengeance.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_oob = "DHGE_1950_OMK"
\tset_capital = {{ state = 571 }}
\tset_research_slots = 3
\tset_stability = 0.54
\tset_war_support = 0.92
\tadd_ideas = {{
\t\tDHGE_v630_omk_great_trial_vow
\t\tDHGE_act2_rus_evac_industry
\t\tDHGE_act2_rus_warlord_cap_regional
\t}}
\tset_politics = {{ ruling_party = fascist elections_allowed = no }}
\tset_popularities = {{ fascist = 80 authoritarian = 14 communist = 3 socialist = 2 democratic = 1 }}
\tpromote_character = DHGE_act2_OMK_Karbyshev
\tadd_equipment_to_stockpile = {{ type = Small_Arms_equipment_1942 amount = 8000 producer = SOV }}
\tadd_equipment_to_stockpile = {{ type = Artillery_equipment_1942 amount = 340 producer = SOV }}
}}""",
        "TMK - Central Siberian Republic.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_oob = "DHGE_1950_TMK"
\tset_capital = {{ state = 578 }}
\tset_research_slots = 4
\tset_stability = 0.62
\tset_war_support = 0.54
\tadd_ideas = {{
\t\tDHGE_v630_tmk_four_salons
\t\tDHGE_act2_rus_evac_industry
\t\tDHGE_act2_rus_warlord_cap_regional
\t}}
\tset_politics = {{ ruling_party = democratic elections_allowed = yes }}
\tset_popularities = {{ democratic = 64 socialist = 18 authoritarian = 12 communist = 4 fascist = 2 }}
\tpromote_character = DHGE_act2_TMK_Pasternak
\tadd_equipment_to_stockpile = {{ type = Small_Arms_equipment_1942 amount = 6000 producer = SOV }}
}}""",
        "VYK - Imperial Regency of Vyatka.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_oob = "DHGE_1950_VYK"
\tset_capital = {{ state = 400 }}
\tset_research_slots = 3
\tset_politics = {{ ruling_party = authoritarian elections_allowed = no }}
\tset_popularities = {{ authoritarian = 62 democratic = 22 fascist = 8 socialist = 5 communist = 3 }}
\tpromote_character = DHGE_act2_VYK_Vladimir
}}""",
        "VGC - Volga Liberation Committee.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_oob = "DHGE_1950_VGC"
\tset_capital = {{ state = 251 }}
\tset_research_slots = 3
\tset_politics = {{ ruling_party = authoritarian elections_allowed = no }}
\tset_popularities = {{ authoritarian = 64 fascist = 18 democratic = 12 socialist = 4 communist = 2 }}
\tpromote_character = DHGE_act2_VGC_Vlasov
}}""",
        "URM - Cis-Ural Directorate.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_oob = "DHGE_1950_URM"
\tset_capital = {{ state = 398 }}
\tset_research_slots = 3
\tset_politics = {{ ruling_party = communist elections_allowed = no }}
\tset_popularities = {{ communist = 66 socialist = 18 authoritarian = 10 democratic = 4 fascist = 2 }}
\tpromote_character = DHGE_act2_URM_Zhdanov
}}""",
        "SVD - Ural Military District.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_oob = "DHGE_1950_SVD"
\tset_capital = {{ state = 653 }}
\tset_research_slots = 3
\tset_politics = {{ ruling_party = authoritarian elections_allowed = no }}
\tset_popularities = {{ authoritarian = 66 socialist = 14 democratic = 12 communist = 6 fascist = 2 }}
\tpromote_character = DHGE_act2_SVD_Rokossovsky
}}""",
        "TYU - West Siberian Gosplan.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_oob = "DHGE_1950_TYU"
\tset_capital = {{ state = 403 }}
\tset_research_slots = 3
\tset_politics = {{ ruling_party = communist elections_allowed = no }}
\tset_popularities = {{ communist = 74 socialist = 12 authoritarian = 8 democratic = 4 fascist = 2 }}
\tpromote_character = DHGE_act2_TYU_Kaganovich
}}""",
        "NVS - Siberian Industrial Federation.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_oob = "DHGE_1950_NVS"
\tset_capital = {{ state = 570 }}
\tset_research_slots = 3
\tset_politics = {{ ruling_party = authoritarian elections_allowed = yes }}
\tset_popularities = {{ authoritarian = 56 democratic = 26 socialist = 10 communist = 5 fascist = 3 }}
\tpromote_character = DHGE_act2_NVS_Pokryshkin
}}""",
        "KRS - Yenisei Popular Army.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_oob = "DHGE_1950_KRS"
\tset_capital = {{ state = 568 }}
\tset_research_slots = 3
\tset_politics = {{ ruling_party = authoritarian elections_allowed = no }}
\tset_popularities = {{ authoritarian = 60 socialist = 18 democratic = 14 communist = 6 fascist = 2 }}
\tpromote_character = DHGE_act2_KRS_Govorov
}}""",
        "IRK - Soviet Presidium of Irkutsk.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_oob = "DHGE_1950_IRK"
\tset_capital = {{ state = 566 }}
\tset_research_slots = 3
\tset_politics = {{ ruling_party = communist elections_allowed = no }}
\tset_popularities = {{ communist = 64 socialist = 22 authoritarian = 8 democratic = 4 fascist = 2 }}
\tpromote_character = DHGE_act2_IRK_Yagoda
}}""",
        "FES - Far Eastern Republic.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_oob = "DHGE_1950_FES"
\tset_capital = {{ state = 563 }}
\tset_research_slots = 3
\tset_politics = {{ ruling_party = authoritarian elections_allowed = no }}
\tset_popularities = {{ authoritarian = 64 fascist = 18 democratic = 10 socialist = 5 communist = 3 }}
\tpromote_character = DHGE_act2_FES_Mikhail
}}""",
        "AMR - Amur Nationalist State.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_oob = "DHGE_1950_AMR"
\tset_capital = {{ state = 408 }}
\tset_research_slots = 3
\tset_politics = {{ ruling_party = fascist elections_allowed = no }}
\tset_popularities = {{ fascist = 76 authoritarian = 16 democratic = 4 socialist = 2 communist = 2 }}
\tpromote_character = DHGE_act2_AMR_Rodzaevsky
}}""",
        "MGD - Magadan Pacific Republic.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_oob = "DHGE_1950_MGD"
\tset_capital = {{ state = 1697 }}
\tset_research_slots = 3
\tset_politics = {{ ruling_party = authoritarian elections_allowed = no }}
\tset_popularities = {{ authoritarian = 56 democratic = 22 fascist = 16 socialist = 4 communist = 2 }}
\tpromote_character = DHGE_act2_MGD_Matkovsky
}}""",
        # Override 1946 Yalta communist/Allied states that remain alive under Axis/Rome/Co-Prosperity in 1950!
        "HUN - Hungary.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_politics = {{ ruling_party = authoritarian elections_allowed = no }}
\tset_popularities = {{ authoritarian = 54 fascist = 28 democratic = 12 socialist = 4 communist = 2 }}
\t# Regent Horthy; Prime Minister Dome Sztojay
\tremove_ideas = HUN_Zoltan_Tildy_Deputy
\tadd_ideas = HUN_Dome_Sztojay_Deputy
}}""",
        "ROM - Romania.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_politics = {{ ruling_party = fascist elections_allowed = no }}
\tset_popularities = {{ fascist = 54 authoritarian = 30 democratic = 10 socialist = 4 communist = 2 }}
\t# Horia Sima leads the Legionary government; King Michael I stays in the deputy slot
\tadd_country_leader_role = {{
\t\tcharacter = ROM_Horia_Sima
\t\tpromote_leader = yes
\t\tcountry_leader = {{
\t\t\tideology = legionarism
\t\t\ttraits = {{ POSITION_Prime_Minister SUBIDEOLOGY_Legionarism }}
\t\t\texpire = "1985.1.1.1"
\t\t}}
\t}}
\tpromote_character = {{ character = ROM_Horia_Sima ideology = legionarism }}
}}""",
        "BUL - Bulgaria.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_politics = {{ ruling_party = authoritarian elections_allowed = no }}
\tset_popularities = {{ authoritarian = 60 fascist = 22 democratic = 12 socialist = 4 communist = 2 }}
\t# Prince Kiril heads the regency for Simeon II (Boris III died in 1943); regent Bogdan Filov
\tpromote_character = DHGE_BUL_Prince_Kiril
\tremove_ideas = BUL_Kimon_Georgiev_Deputy
\tadd_ideas = BUL_Bogdan_Filov_Deputy
}}""",
        "ALB - Albania.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_politics = {{ ruling_party = fascist elections_allowed = no }}
\tset_popularities = {{ fascist = 58 authoritarian = 24 democratic = 10 socialist = 4 communist = 4 }}
\t# Tefik Mborja leads the protectorate government
\tpromote_character = ALB_Tefik_Mborja
}}""",
        "GRE - Greece.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_politics = {{ ruling_party = authoritarian elections_allowed = no }}
\tset_popularities = {{ authoritarian = 52 fascist = 24 democratic = 14 socialist = 6 communist = 4 }}
\t# Konstantinos Logothetopoulos heads the Hellenic State; George II died on 1 Apr 1947
\tpromote_character = DHGE_v640_GRE_Konstantinos_Logothetopoulos
\tremove_ideas = GRE_Georgios_II_Deputy
}}""",
        "FIN - Finland.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_politics = {{ ruling_party = democratic elections_allowed = yes }}
\tset_popularities = {{ democratic = 48 authoritarian = 28 fascist = 12 socialist = 10 communist = 2 }}
\t# President Risto Ryti; Prime Minister Edwin Linkomies
\tadd_country_leader_role = {{
\t\tcharacter = FIN_Risto_Ryti
\t\tpromote_leader = yes
\t\tcountry_leader = {{
\t\t\tideology = classical_liberalism
\t\t\ttraits = {{ POSITION_President SUBIDEOLOGY_Classical_Liberalism }}
\t\t\texpire = "1985.1.1.1"
\t\t}}
\t}}
\tpromote_character = {{ character = FIN_Risto_Ryti ideology = classical_liberalism }}
\tremove_ideas = FIN_Juho_Kusti_Paasikivi_Deputy
\tadd_ideas = FIN_Edwin_Linkomies_Deputy
}}""",
        "DEN - Denmark.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_politics = {{ ruling_party = authoritarian elections_allowed = no }}
\tset_popularities = {{ authoritarian = 50 fascist = 22 democratic = 20 socialist = 6 communist = 2 }}
\t# Erik Scavenius heads the protectorate cabinet; Christian X died on 20 Apr 1947
\tadd_country_leader_role = {{
\t\tcharacter = DHGE_DEN_Erik_Scavenius
\t\tpromote_leader = yes
\t\tcountry_leader = {{
\t\t\tideology = authoritarian_conservatism
\t\t\ttraits = {{ POSITION_Prime_Minister SUBIDEOLOGY_Authoritarian_Conservatism }}
\t\t\texpire = "1985.1.1.1"
\t\t}}
\t}}
\tpromote_character = {{ character = DHGE_DEN_Erik_Scavenius ideology = authoritarian_conservatism }}
\tremove_ideas = DEN_Christian_X_Deputy
}}""",
        "CRO - Croatia.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_oob = "DHGE_1950_CRO"
\tset_capital = {{ state = 109 }}
\tset_politics = {{ ruling_party = fascist elections_allowed = no }}
\tset_popularities = {{ fascist = 62 authoritarian = 20 democratic = 10 socialist = 4 communist = 4 }}
\tpromote_character = CRO_Ante_Pavelic
}}""",
        "SER - Serbia.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_capital = {{ state = 107 }}
\tset_politics = {{ ruling_party = fascist elections_allowed = no }}
\tset_popularities = {{ fascist = 58 authoritarian = 22 democratic = 12 socialist = 4 communist = 4 }}
\tpromote_character = SER_Milan_Nedic
}}""",
        "SLO - Slovakia.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_capital = {{ state = 70 }}
\tset_politics = {{ ruling_party = fascist elections_allowed = no }}
\tset_popularities = {{ fascist = 64 authoritarian = 22 democratic = 8 socialist = 4 communist = 2 }}
\tpromote_character = SLO_Jozef_Tiso
}}""",
        "VIN - Vietnam.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_capital = {{ state = 671 }}
\tremove_ideas = {{ DHGE_v300_parallel_17_divide }}
\tset_politics = {{ ruling_party = authoritarian elections_allowed = no }}
\tset_popularities = {{ authoritarian = 54 fascist = 20 communist = 14 socialist = 8 democratic = 4 }}
\t# Emperor Bao Dai; Prime Minister Tran Trong Kim (the French Indochina name ends with French rule)
\tdrop_cosmetic_tag = yes
\tadd_country_leader_role = {{
\t\tcharacter = VIN_Bao_Dai
\t\tpromote_leader = yes
\t\tcountry_leader = {{
\t\t\tideology = monarchism
\t\t\ttraits = {{ POSITION_Emperor SUBIDEOLOGY_Monarchism }}
\t\t\texpire = "1985.1.1.1"
\t\t}}
\t}}
\tpromote_character = {{ character = VIN_Bao_Dai ideology = monarchism }}
\tadd_ideas = VIN_Tran_Trong_Kim_Deputy
}}""",
        "PHC - Philippine Executive Commission.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_capital = {{ state = 327 }}
\tset_politics = {{ ruling_party = authoritarian elections_allowed = no }}
\tset_popularities = {{ authoritarian = 56 fascist = 20 democratic = 16 socialist = 5 communist = 3 }}
\t# Jose P. Laurel, President of the Second Philippine Republic
\tpromote_character = {{ character = DHGE_v303_PHC_Jose_P_Laurel ideology = despotism }}
}}""",
        "BRC - State of Burma.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_capital = {{ state = 288 }}
\tset_politics = {{ ruling_party = authoritarian elections_allowed = no }}
\tset_popularities = {{ authoritarian = 58 fascist = 22 socialist = 10 democratic = 6 communist = 4 }}
}}""",
        "AHD - Azad Hind.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_oob = "DHGE_1950_AHD"
\tset_capital = {{ state = 431 }}
\tset_research_slots = 3
\tset_politics = {{ ruling_party = authoritarian elections_allowed = no }}
\tset_popularities = {{ authoritarian = 56 socialist = 22 fascist = 14 democratic = 5 communist = 3 }}
\t# Subhas Chandra Bose, Head of State of Azad Hind
\tadd_country_leader_role = {{
\t\tcharacter = DHGE_AHD_Subhas_Chandra_Bose
\t\tpromote_leader = yes
\t\tcountry_leader = {{
\t\t\tideology = military_dictatorship
\t\t\ttraits = {{ POSITION_Supreme_Leader SUBIDEOLOGY_Military_Dictatorship }}
\t\t\texpire = "1985.1.1.1"
\t\t}}
\t}}
\tpromote_character = {{ character = DHGE_AHD_Subhas_Chandra_Bose ideology = military_dictatorship }}
}}""",
        "DEI - Dutch East Indies.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_politics = {{ ruling_party = authoritarian elections_allowed = no }}
\tset_popularities = {{ authoritarian = 60 fascist = 22 democratic = 10 socialist = 5 communist = 3 }}
\t# Sukarno heads the Japanese-sponsored Indonesian government
\tadd_country_leader_role = {{
\t\tcharacter = DHGE_DEI_Sukarno
\t\tpromote_leader = yes
\t\tcountry_leader = {{
\t\t\tideology = authoritarian_conservatism
\t\t\ttraits = {{ POSITION_President SUBIDEOLOGY_Authoritarian_Conservatism }}
\t\t\texpire = "1985.1.1.1"
\t\t}}
\t}}
\tpromote_character = {{ character = DHGE_DEI_Sukarno ideology = authoritarian_conservatism }}
}}""",
        "SIA - Siam.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_politics = {{ ruling_party = authoritarian elections_allowed = no }}
\tset_popularities = {{ authoritarian = 58 fascist = 26 democratic = 10 socialist = 4 communist = 2 }}
\t# Field Marshal Plaek Phibunsongkhram, Prime Minister again from 8 Apr 1948
\tadd_country_leader_role = {{
\t\tcharacter = SIA_Plaek_Phibunsongkhram
\t\tpromote_leader = yes
\t\tcountry_leader = {{
\t\t\tideology = military_dictatorship
\t\t\ttraits = {{ POSITION_Prime_Minister SUBIDEOLOGY_Military_Dictatorship }}
\t\t\texpire = "1985.1.1.1"
\t\t}}
\t}}
\tpromote_character = {{ character = SIA_Plaek_Phibunsongkhram ideology = military_dictatorship }}
}}""",
        "KAZ - Kazakhstan.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_capital = {{ state = 589 }}
\tset_politics = {{ ruling_party = authoritarian elections_allowed = no }}
\tset_popularities = {{ authoritarian = 62 socialist = 18 communist = 10 democratic = 8 fascist = 2 }}
\tpromote_character = DHGE_act2_KAZ_Shayakhmetov
}}""",
        "UZB - Uzbekistan.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_capital = {{ state = 405 }}
\tset_politics = {{ ruling_party = authoritarian elections_allowed = no }}
\tset_popularities = {{ authoritarian = 64 socialist = 16 communist = 10 democratic = 8 fascist = 2 }}
\tpromote_character = DHGE_act2_UZB_Yusupov
}}""",
        "TMS - Turkmenistan.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_capital = {{ state = 584 }}
\tset_politics = {{ ruling_party = authoritarian elections_allowed = no }}
\tset_popularities = {{ authoritarian = 66 socialist = 14 communist = 10 democratic = 8 fascist = 2 }}
\tpromote_character = DHGE_act2_TMS_Babayev
}}""",
        "KYR - Kyrgyzstan.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_capital = {{ state = 586 }}
\tset_politics = {{ ruling_party = democratic elections_allowed = yes }}
\tset_popularities = {{ democratic = 52 authoritarian = 26 socialist = 12 communist = 8 fascist = 2 }}
\tpromote_character = DHGE_act2_KYR_Razzakov
}}""",
        "TAJ - Tajikistan.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_capital = {{ state = 742 }}
\tset_politics = {{ ruling_party = authoritarian elections_allowed = no }}
\tset_popularities = {{ authoritarian = 62 socialist = 18 communist = 10 democratic = 8 fascist = 2 }}
\tpromote_character = DHGE_act2_TAJ_Gafurov
}}""",
        "GRE - Greece.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_oob = "DHGE_1950_GRE"
\tset_politics = {{ ruling_party = authoritarian elections_allowed = no }}
\tset_popularities = {{ authoritarian = 52 fascist = 24 democratic = 14 socialist = 6 communist = 4 }}
\t# Konstantinos Logothetopoulos heads the Hellenic State; George II died on 1 Apr 1947
\tpromote_character = DHGE_v640_GRE_Konstantinos_Logothetopoulos
\tremove_ideas = GRE_Georgios_II_Deputy
}}""",
        "POR - Portugal.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_oob = "DHGE_1950_POR"
\tset_politics = {{ ruling_party = authoritarian elections_allowed = no }}
\tset_popularities = {{ authoritarian = 64 fascist = 16 democratic = 12 socialist = 5 communist = 3 }}
}}""",
        "RAJ - India.txt": f"""1950.1.1 = {{
{TECH_PACK_1950}
\tset_oob = "DHGE_1950_RAJ"
\tset_politics = {{ ruling_party = democratic elections_allowed = yes }}
\tset_popularities = {{ democratic = 54 socialist = 20 authoritarian = 16 fascist = 6 communist = 4 }}
}}""",
        "RNA - Reichskommissariat Nordamerika.txt": """1950.1.1 = {
\tpromote_character = DHGE_v630_RNA_John_Smith
}""",
        "PSA - Pacific States of America.txt": """1950.1.1 = {
}""",
    }

    missing_blocks = sorted(set(recruits_spec) - set(blocks_1950))
    if missing_blocks:
        raise RuntimeError(f"1950 recruits without a 1950.1.1 block: {missing_blocks}")

    for fname, body in blocks_1950.items():
        body = add_1950_recruits(body, recruits_spec.get(fname, []))
        fp = MOD_COUNTRIES_DIR / fname
        if not fp.is_file():
            bfp = ROOT / "release_standalone" / "ShatteredDawn" / "history" / "countries" / fname
            if not bfp.is_file():
                raise FileNotFoundError(f"Missing country file for 1950 block: {fname}")
            fp.write_text(bfp.read_text(encoding="utf-8-sig"), encoding="utf-8", newline="\n")
        txt = fp.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
        txt = strip_marker_block(txt, MARK50_START, MARK50_END).rstrip()
        txt += f"\n\n{MARK50_START}\n{body}\n{MARK50_END}\n"
        fp.write_text(txt, encoding="utf-8", newline="\n")
        touched_files.add(fp)

    # Sync override_receipts.json if any touched country file is tracked there
    if OVERRIDE_RECEIPTS_PATH.is_file():
        rec_data = json.loads(OVERRIDE_RECEIPTS_PATH.read_text(encoding="utf-8"))
        ov_map = rec_data.get("overrides", {})
        synced_ov = 0
        for fp in touched_files:
            rel = fp.relative_to(MOD_DIR).as_posix()
            if rel in ov_map:
                raw_b = fp.read_bytes()
                ov_map[rel]["current_sha256"] = sha256_bytes(raw_b)
                ov_map[rel]["current_size_bytes"] = len(raw_b)
                synced_ov += 1
        if synced_ov:
            OVERRIDE_RECEIPTS_PATH.write_text(
                json.dumps(rec_data, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
                newline="\n",
            )
            print(f"  override_receipts.json synced for {synced_ov} tracked country files")

    print(f"  1950 country histories updated: {len(blocks_1950)} dated blocks + {len(recruits_spec)} character rosters")


def generate_1950_oobs(owner50_provs: dict[str, list[tuple[int, int]]]) -> None:
    """Generate 30 verified 1950 frontline OOBs using real owned-state provinces."""
    oob_specs = [
        ("GER", "Wehrmacht Infanterie-Division 1950", "Infanterie-Division", 36, [1057, 64, 52, 51, 58, 1651, 5, 86, 66, 137], 0.55, 0.95),
        ("OBG", "Ordens-Sicherheitsdivision", "Ordens-Division", 12, [17, 1027, 6, 762, 763, 27], 0.65, 0.98),
        ("JAP", "Imperial Guard Infantry Division", "Imperial Division", 28, [282, 531, 528, 525, 524, 336, 629, 591], 0.55, 0.94),
        ("USA", "US Regular Infantry Division", "US Infantry Division", 30, [784, 358, 395, 1052, 1637, 382, 375, 685], 0.50, 0.98),
        ("ITA", "Divisione Fanteria Imperiale", "Divisione Imperiale", 22, [2, 158, 159, 115, 448, 811, 116], 0.45, 0.92),
        ("SOV", "WRRF Guards Rifle Division", "Guards Rifle Division", 10, [397, 262, 1490, 1717, 1718], 0.65, 0.88),
        ("WJW", "Peace Preservation Regular Division", "Nanjing Infantry Division", 18, [613, 868, 608, 620, 597, 602], 0.38, 0.86),
        ("GND", "Corporate Security Brigade", "Guangdong Security Brigade", 8, [592, 326, 593, 729, 728], 0.40, 0.94),
        ("CHI", "Free China Mountain Division", "NRA Citadel Division", 20, [605, 863, 325, 603, 754], 0.55, 0.85),
        ("PRC", "Northwest Liberation Column", "Liberation Column", 12, [622, 744, 283, 616, 833], 0.65, 0.84),
        ("ENG", "Royal Exile Expeditionary Division", "Free British Division", 10, [1650, 696, 689, 274, 299], 0.55, 0.95),
        ("FRA", "Division d'Armistice", "Division Francaise", 10, [26, 16, 21, 19, 459], 0.35, 0.84),
        ("RBR", "Britannien-Sicherungsdivision", "Britannien Garrison", 9, [126, 128, 132, 121, 122], 0.40, 0.90),
        ("RMO", "Moskowien-Sicherungsdivision", "Moskowien Frontier Division", 12, [219, 195, 242, 217, 252, 249], 0.45, 0.88),
        ("RUK", "Ukraine-Sicherungsdivision", "Ukraine Garrison", 9, [202, 221, 226, 197, 93], 0.40, 0.88),
        ("ROS", "Ostland-Sicherungsdivision", "Ostland Garrison", 7, [12, 13, 11, 206, 805], 0.42, 0.90),
        ("RKA", "Kaukasus-Gebirgsdivision", "Kaukasus Security Division", 7, [229, 231, 234, 230], 0.45, 0.88),
        ("GGP", "Generalgouvernement-Wachdivision", "GGP Police Division", 6, [10, 88, 91, 92], 0.38, 0.88),
        ("RZA", "Zentralafrika-Schutztruppe", "Zentralafrika Brigade", 6, [295, 538, 718, 789], 0.35, 0.88),
        ("ROF", "Ostafrika-SS-Sicherungstruppe", "Ostafrika Security Brigade", 7, [546, 547, 544, 545], 0.48, 0.90),
        ("RSW", "Sudwest-Wachtruppe", "Sudwest Garrison", 5, [541, 540, 1347], 0.40, 0.88),
        ("SAF", "UDF Mobile Brigade", "South African Division", 9, [275, 681, 719], 0.45, 0.92),
        ("OMK", "Black League Reclamation Brigade", "Omsk Redemption Brigade", 8, [571], 0.72, 0.90),
        ("TMK", "Central Siberian Republican Brigade", "Tomsk Defense Brigade", 6, [578, 569], 0.42, 0.88),
        ("VYK", "Imperial Vyatka Regiment", "Vyatka Regiment", 5, [400, 399], 0.45, 0.85),
        ("VGC", "KONR Liberation Brigade", "Samara Brigade", 5, [251, 580], 0.48, 0.85),
        ("URM", "Cis-Ural Vanguard Brigade", "Ural Vanguard Brigade", 5, [398, 651], 0.45, 0.85),
        ("SVD", "Ural Military District Brigade", "Sverdlovsk Rifle Brigade", 6, [653, 572], 0.55, 0.88),
        ("TYU", "West Siberian Gosplan Brigade", "Tyumen Rifle Brigade", 6, [403, 582], 0.48, 0.86),
        ("NVS", "Novosibirsk Industrial Guard", "Novosibirsk Brigade", 6, [570, 654], 0.48, 0.90),
        ("KRS", "Yenisei Popular Brigade", "Krasnoyarsk Brigade", 6, [568, 576], 0.45, 0.86),
        ("IRK", "NKVD Presidium Rifle Brigade", "Irkutsk Brigade", 7, [566, 564], 0.50, 0.88),
        ("FES", "Transbaikal White Guard Brigade", "Chita Guard Brigade", 5, [563], 0.45, 0.84),
        ("AMR", "Amur Blackshirt Brigade", "Amur Brigade", 5, [408, 560], 0.45, 0.85),
        ("MGD", "Magadan Pacific Mercenary Brigade", "Magadan Brigade", 6, [1697, 562, 637], 0.52, 0.90),
        ("AHD", "Azad Hind Fauj Division", "INA Division", 7, [431, 430, 432], 0.48, 0.86),
        ("GRE", "Hellenic Garrison Division", "Hellenic Garrison", 5, [47, 186, 185, 731], 0.35, 0.84),
        ("CRO", "Domobranska Pjesacka Divizija", "Domobranska Divizija", 6, [109, 1084, 104, 1087], 0.35, 0.84),
        ("POR", "Divisao de Infantaria Metropolitana", "Divisao Portuguesa", 5, [112, 180, 181, 179], 0.38, 0.86),
        ("RAJ", "Indian Federation Infantry Division", "Federation Division", 14, [439, 429, 427, 425, 428], 0.44, 0.88),
    ]

    MOD_UNITS_DIR.mkdir(parents=True, exist_ok=True)
    for tag, tpl_name, unit_prefix, count, pref_sids, exp, equip in oob_specs:
        owned = dict(owner50_provs.get(tag, []))
        if not owned:
            raise RuntimeError(f"Tag {tag} owns 0 states in 1950!")
        fallback_provs = [p for _, p in owner50_provs[tag]]
        chosen_provs: list[int] = []
        for sid in pref_sids:
            if sid in owned:
                chosen_provs.append(owned[sid])
        if not chosen_provs:
            chosen_provs = fallback_provs[:max(1, count)]

        lines = [
            f"# Darkest Hour: Shattered Dawn (v6.3.0) — Native 1950.1.1 OOB for {tag}",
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
        out_fp = MOD_UNITS_DIR / f"DHGE_1950_{tag}.txt"
        out_fp.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    print(f"  1950 frontline OOBs generated: {len(oob_specs)} files")


def generate_1950_naval_oobs() -> None:
    """Generate verified 1950 naval OOBs for USA, JAP, and CHI so all fleets anchor at 1950-owned ports."""
    usa_1946 = MOD_UNITS_DIR / "DHGE_1946_USA_navy.txt"
    usa_txt = usa_1946.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    usa_txt = usa_txt.replace(
        "Native 1946.1.1 Postwar Active US Navy OOB",
        "Native 1950.1.1 Shattered Order US Navy OOB (Pacific Fleet rebased to San Diego)",
    )
    usa_txt = usa_txt.replace("4180 # Pearl Harbor", "1562 # San Diego")
    usa_txt = usa_txt.replace("= 4180", "= 1562")
    (MOD_UNITS_DIR / "DHGE_1950_USA_navy.txt").write_text(usa_txt, encoding="utf-8", newline="\n")

    chi_txt = (
        "# Darkest Hour: Shattered Dawn (v6.3.0) — Native 1950.1.1 Naval OOB for Landlocked Chongqing CHI\n"
        "units = {\n}\n"
    )
    (MOD_UNITS_DIR / "DHGE_1950_CHI_navy.txt").write_text(chi_txt, encoding="utf-8", newline="\n")

    jap_txt = """# Darkest Hour: Shattered Dawn (v6.3.0) — Native 1950.1.1 Imperial Japanese Navy Combined Fleet OOB
# Anchored at Yokosuka (9998), Pearl Harbor (4180), and Singapore (12299) using verified DH ship definitions.

units = {
\tfleet = {
\t\tname = "Rengo Kantai (Home Islands Fleet)"
\t\tnaval_base = 9998 # Yokosuka
\t\ttask_force = {
\t\t\tname = "1st Mobile Striking Force (Kido Butai)"
\t\t\tlocation = 9998 # Yokosuka
\t\t\tship = { name = "IJN Yamato" pride_of_the_fleet = yes definition = battleship equipment = { BB_equipment_1940 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Musashi" definition = battleship equipment = { BB_equipment_1940 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Shinano" definition = carrier equipment = { CV_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Taiho" definition = carrier equipment = { CV_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Zuikaku" definition = carrier equipment = { CV_equipment_1940 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Shokaku" definition = carrier equipment = { CV_equipment_1940 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Unryu" definition = light_carrier equipment = { CVL_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Amagi" definition = light_carrier equipment = { CVL_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Takao" definition = heavy_cruiser equipment = { CA_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Atago" definition = heavy_cruiser equipment = { CA_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Tone" definition = heavy_cruiser equipment = { CA_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Agano" definition = light_cruiser equipment = { CL_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Noshiro" definition = light_cruiser equipment = { CL_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Yahagi" definition = light_cruiser equipment = { CL_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Shimakaze" definition = destroyer equipment = { DD_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Akizuki" definition = destroyer equipment = { DD_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Teruzuki" definition = destroyer equipment = { DD_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Suzutsuki" definition = destroyer equipment = { DD_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Hatsuzuki" definition = destroyer equipment = { DD_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Yukikaze" definition = destroyer equipment = { DD_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t}
\t}

\tfleet = {
\t\tname = "4th Pacific Garrison Fleet (Hawaii)"
\t\tnaval_base = 4180 # Pearl Harbor
\t\ttask_force = {
\t\t\tname = "Pearl Harbor Carrier Squadron"
\t\t\tlocation = 4180 # Pearl Harbor
\t\t\tship = { name = "IJN Katsuragi" definition = carrier equipment = { CV_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Kasagi" definition = carrier equipment = { CV_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Nagato" definition = battleship equipment = { BB_equipment_1940 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Kongo" definition = battleship equipment = { BB_equipment_1940 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Myoko" definition = heavy_cruiser equipment = { CA_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Haguro" definition = heavy_cruiser equipment = { CA_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Oyodo" definition = light_cruiser equipment = { CL_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Sakawa" definition = light_cruiser equipment = { CL_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Fuyutsuki" definition = destroyer equipment = { DD_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Harutsuki" definition = destroyer equipment = { DD_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Yoizuki" definition = destroyer equipment = { DD_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Natsuzuki" definition = destroyer equipment = { DD_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Hanazuki" definition = destroyer equipment = { DD_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN I-400" definition = submarine equipment = { SS_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN I-401" definition = submarine equipment = { SS_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN I-402" definition = submarine equipment = { SS_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN I-201" definition = submarine equipment = { SS_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN I-202" definition = submarine equipment = { SS_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t}
\t}

\tfleet = {
\t\tname = "Southwest Area Fleet (Shonan)"
\t\tnaval_base = 12299 # Singapore
\t\ttask_force = {
\t\t\tname = "Malacca Strait Patrol Group"
\t\t\tlocation = 12299 # Singapore
\t\t\tship = { name = "IJN Junyo" definition = light_carrier equipment = { CVL_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Hiyo" definition = light_carrier equipment = { CVL_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Ashigara" definition = heavy_cruiser equipment = { CA_equipment_1940 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Nachi" definition = heavy_cruiser equipment = { CA_equipment_1940 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Kumano" definition = heavy_cruiser equipment = { CA_equipment_1940 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Suzuya" definition = heavy_cruiser equipment = { CA_equipment_1940 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Kitakami" definition = light_cruiser equipment = { CL_equipment_1940 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Oi" definition = light_cruiser equipment = { CL_equipment_1940 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Shigure" definition = destroyer equipment = { DD_equipment_1940 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Hibiki" definition = destroyer equipment = { DD_equipment_1940 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Ushio" definition = destroyer equipment = { DD_equipment_1940 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Kasumi" definition = destroyer equipment = { DD_equipment_1940 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Hatsushimo" definition = destroyer equipment = { DD_equipment_1940 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN Asashimo" definition = destroyer equipment = { DD_equipment_1940 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN I-58" definition = submarine equipment = { SS_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t\tship = { name = "IJN I-56" definition = submarine equipment = { SS_equipment_1945 = { amount = 1 owner = JAP } } }
\t\t}
\t}
}
"""
    (MOD_UNITS_DIR / "DHGE_1950_JAP_navy.txt").write_text(jap_txt, encoding="utf-8", newline="\n")
    print("  1950 naval OOBs generated: 3 files (USA, JAP, CHI)")


def write_uncompressed_bgra_dds(img: Image.Image, out_path: Path) -> None:
    rgba = img.convert("RGBA")
    w, h = rgba.size
    pitch = w * 4
    dw_flags = 0x1 | 0x2 | 0x4 | 0x1000 | 0x8
    ddpf_flags = 0x41
    header_parts = [
        b"DDS ",
        struct.pack("<7I", 124, dw_flags, h, w, pitch, 0, 0),
        b"\x00" * 44,
        struct.pack("<2I4s5I", 32, ddpf_flags, b"\x00\x00\x00\x00", 32, 0x00FF0000, 0x0000FF00, 0x000000FF, 0xFF000000),
        struct.pack("<5I", 0x1000, 0, 0, 0, 0),
    ]
    hdr = b"".join(header_parts)
    assert len(hdr) == 128
    r, g, b, a = rgba.split()
    bgra = Image.merge("RGBA", (b, g, r, a)).tobytes()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(hdr + bgra)


def render_1950_bookmark_dds() -> None:
    """Render a crisp 260x72 Tripolar 1950 'Shattered Order' bookmark banner matching 1933/1946 cards."""
    w, h = 260, 72
    img = Image.new("RGBA", (w, h), (16, 16, 20, 255))
    draw = ImageDraw.Draw(img)

    # Tripolar Cold War horizon: Burgundian/Reich iron-obsidian (left) -> TOFA midnight-blue (center) -> Imperial crimson-amber (right)
    for x in range(w):
        t = x / (w - 1)
        for y in range(h):
            vy = y / (h - 1)
            if t < 0.34:
                u = t / 0.34
                r = int(28 + 14 * u + 8 * (1 - vy))
                g = int(22 + 12 * u + 6 * (1 - vy))
                b = int(28 + 18 * u + 8 * (1 - vy))
            elif t < 0.66:
                u = (t - 0.34) / 0.32
                r = int(18 + 14 * u + 8 * (1 - vy))
                g = int(28 + 16 * (1 - abs(u - 0.5)) + 8 * (1 - vy))
                b = int(52 + 10 * (1 - u) + 12 * (1 - vy))
            else:
                u = (t - 0.66) / 0.34
                r = int(48 + 44 * u + 12 * (1 - vy))
                g = int(22 + 14 * u + 6 * (1 - vy))
                b = int(22 + 6 * (1 - u) + 6 * (1 - vy))
            edge = min(x / 18.0, (w - 1 - x) / 18.0, y / 10.0, (h - 1 - y) / 10.0, 1.0)
            factor = 0.62 + 0.38 * edge
            img.putpixel((x, y), (int(r * factor), int(g * factor), int(b * factor), 255))

    # Subtle CRT / radar scanlines & tripolar meridian dividers
    for gy in range(8, h - 6, 4):
        draw.line([(6, gy), (w - 6, gy)], fill=(190, 205, 220, 14), width=1)
    for gx in (88, 172):
        draw.line([(gx, 8), (gx, h - 8)], fill=(216, 176, 92, 105), width=1)

    # Double brass/gunmetal frame matching DHGE_select_date_1933.dds & DHGE_select_date_1946.dds
    draw.rectangle([(0, 0), (w - 1, h - 1)], outline=(14, 16, 22, 255), width=2)
    draw.rectangle([(2, 2), (w - 3, h - 3)], outline=(188, 152, 84, 220), width=1)
    draw.rectangle([(4, 4), (w - 5, h - 5)], outline=(42, 46, 56, 185), width=1)

    font_big = None
    font_sub = None
    for cand in ("georgiab.ttf", "timesbd.ttf", "arialbd.ttf", "segoeuib.ttf"):
        try:
            font_big = ImageFont.truetype(cand, 30)
            font_sub = ImageFont.truetype(cand, 11)
            break
        except OSError:
            continue
    if font_big is None:
        font_big = ImageFont.load_default()
        font_sub = ImageFont.load_default()

    title = "1950"
    subtitle = "SHATTERED ORDER"
    tb = draw.textbbox((0, 0), title, font=font_big)
    tw = tb[2] - tb[0]
    tx = (w - tw) // 2
    ty = 9
    draw.text((tx + 2, ty + 2), title, font=font_big, fill=(6, 8, 12, 230))
    draw.text((tx, ty), title, font=font_big, fill=(246, 226, 178, 255))

    sb = draw.textbbox((0, 0), subtitle, font=font_sub)
    sw = sb[2] - sb[0]
    sx = (w - sw) // 2
    sy = 47
    draw.text((sx + 1, sy + 1), subtitle, font=font_sub, fill=(6, 8, 12, 230))
    draw.text((sx, sy), subtitle, font=font_sub, fill=(218, 184, 118, 255))

    # Flanking tripolar atomic/eclipse emblems
    for cx in (28, w - 28):
        cy = 35
        draw.ellipse([(cx - 8, cy - 8), (cx + 8, cy + 8)], outline=(214, 178, 98, 195), width=1)
        draw.polygon([(cx, cy - 5), (cx + 5, cy), (cx, cy + 5), (cx - 5, cy)], fill=(238, 214, 158, 210))

    write_uncompressed_bgra_dds(img, DDS_OUT_PATH)
    print(f"  Rendered {DDS_OUT_PATH.relative_to(ROOT)} ({w}x{h}, {DDS_OUT_PATH.stat().st_size} B)")


def main() -> None:
    print("[build_1950_bookmark] Building native 1950.1.1 'Shattered Order' Tripolar bookmark...")
    owner50_provs = build_state_overrides()
    update_country_histories()
    generate_1950_oobs(owner50_provs)
    generate_1950_naval_oobs()
    render_1950_bookmark_dds()
    print("[build_1950_bookmark] Done.")


def _cli(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser(description="Build the 1950.1.1 'Shattered Order' bookmark files.")
    ap.add_argument(
        "--check",
        action="store_true",
        help="regenerate in memory and compare with the files on disk; writes nothing, exits 1 on any difference",
    )
    args = ap.parse_args(argv)
    if args.check:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from dhge_v630_gencheck import run_check

        return run_check("build_1950_bookmark", main, ROOT,
                         required=((BASE_STATES_DIR, "reads the standalone state histories; build release_standalone/ShatteredDawn first"),))
    main()
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
