"""Generate Auto-Research scripts from active technologies, preserving catalog slot IDs.

Upgrades over v1:
  - Cleans DAG self-loops (e.g., DH Production_Scheduling) and validates topological order
  - Partitions researchable techs into 8 domain buckets (B1..B8) so runtime scoring
    scans only the top-ranked bucket(s) (<=45 can_research checks instead of 480)
  - Unblocks DH's 18 verified strategic XOR techs via explicit policy guards while still
    skipping unrecognized XOR forks (preserving unit-test & future-update safety)
  - Compacts generated effects from ~1.2 MB down to ~280-350 KB and unifies obsolete
    2y/3y pickers into a single picker
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
import sys as _sys
if str(Path(__file__).resolve().parent) not in _sys.path:
    _sys.path.insert(0, str(Path(__file__).resolve().parent))
from _paths import DEFAULT_DH_CN_DIR, DEFAULT_DH_DIR  # noqa: E402

if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from extract_dh_catalog import extract_technologies
from pdx_parser import check_brace_balance

BASE_TECH_COST_DAYS = 90.0
# HOI4 1.20 00_defines.lua:712 BASE_YEAR_AHEAD_PENALTY_FACTOR = 2 (~2.8x average for up to 1y ahead)
AHEAD1_COST_MULT = 2.8
BUCKET_SIZE = 50

# 12 domain buckets (v2.4.0 — 1:1 with the 12 visible tech files, chunked <= BUCKET_SIZE = 50):
# 1=Industry/Resources, 2=Electronics/Radar/Rail, 3=Land Infantry, 4=Land Artillery/AT/AA/SAM,
# 5=Land Armor/Mot/Mech, 6=Support Companies, 7=Special Forces, 8=Light Aircraft,
# 9=Heavy Aircraft, 10=Rocketry & Nuclear, 11=Naval Screens & Subs, 12=Naval Capital Ships
DOMAIN_COUNT = 12
FILE_TO_DOMAIN: dict[str, int] = {
    "Industry_And_Resources.txt": 1,
    "Electronics.txt": 2,
    "LAND_Infantry.txt": 3,
    "LAND_Artillery.txt": 4,
    "LAND_Armor.txt": 5,
    "LAND_Support_Companies.txt": 6,
    "LAND_Special_Forces.txt": 7,
    "AIR_Light_Aircraft.txt": 8,
    "AIR_Heavy_Aircraft.txt": 9,
    "Rocketry_And_Nuclear.txt": 10,
    "SEA_Screens.txt": 11,
    "SEA_Capital_Ships.txt": 12,
}

# Mixed-domain extensions use their actual tree page. Sub-techs without a page
# inherit their domain from the original single-domain file.
FOLDER_TO_DOMAIN = {
    "industry_folder": 1,
    "electronics_folder": 2,
    "infantry_folder": 3,
    "artillery_folder": 4,
    "armour_folder": 5,
    "support_folder": 6,
    "spec_ops_folder": 7,
    "air_light_techs_folder": 8,
    "air_heavy_techs_folder": 9,
    "rocketry_folder": 10,
    "naval_screens_folder": 11,
    "naval_capital_folder": 12,
}

# Verified DH 1.1.1.6 strategic XOR techs -> policy trigger condition.
# Unrecognized XOR techs (including synthetic test fixtures) remain skipped.
KNOWN_XOR_POLICY: dict[str, str] = {
    "Mass_Production": "check_variable = { DHGE_ar_xor_ind_eff = 1 }",
    "Skilled_Workforce": "check_variable = { DHGE_ar_xor_ind_eff = 2 }",
    "Concentrated_Industry": "check_variable = { DHGE_ar_xor_ind_eff = 1 }",
    "Dispersed_Industry": "check_variable = { DHGE_ar_xor_ind_eff = 2 }",
    "Centralized_Power_Grid": "check_variable = { DHGE_ar_xor_ind_eff = 1 }",
    "Distributed_Power_Generation": "check_variable = { DHGE_ar_xor_ind_eff = 2 }",
    "Serial_Production": "check_variable = { DHGE_ar_xor_ind_eff = 1 }",
    "Parallel_Production": "check_variable = { DHGE_ar_xor_ind_eff = 2 }",
    "Bespoke_Design": "check_variable = { DHGE_ar_xor_ind_eff = 1 }",
    "Modular_Design": "check_variable = { DHGE_ar_xor_ind_eff = 2 }",
    "Recon_In_Force": "check_variable = { DHGE_ar_xor_ind_eff = 1 }",
    "Recon_By_Fire": "check_variable = { DHGE_ar_xor_ind_eff = 2 }",
    "Study_Cold_Environment": "check_variable = { DHGE_ar_xor_climate = 1 }",
    "Weather_Company_Snow_1939": "check_variable = { DHGE_ar_xor_climate = 1 }",
    "Cold_Environment_Training": "check_variable = { DHGE_ar_xor_climate = 1 }",
    "Study_Hot_Environment": "check_variable = { DHGE_ar_xor_climate = 2 }",
    "Weather_Company_Desert_1939": "check_variable = { DHGE_ar_xor_climate = 2 }",
    "Hot_Environment_Training": "check_variable = { DHGE_ar_xor_climate = 2 }",
}

HIGH_ROI_TECH_PREFIXES = (
    "Small_Arms_",
    "Heavy_Weapons_",
    "Artillery_19",
    "Anti_Tank_Gun_",
    "Anti_Aircraft_Gun_",
    "Medium_Tank_",
    "Light_Tank_193",
    "Motorized_19",
    "APC_",
    "Fighter_19",
    "Attacker_19",
    "DHGE_MBT_Gen",
    "DHGE_SAM_Battery_",
    "DHGE_IFV_",
    "DHGE_SSN_",
)

CORE_SUPPORT_TECHS = {
    "Support_Company",
    "Engineers",
    "Pioneers",
    "Armoured_Engineers",
    "Recon_1900",
    "Recon_1916",
    "Logistics_Company_1900",
    "Maintenance_Company_1900",
    "Signal_Company_1914",
    "Field_Hospital_1900",
    "Military_Police_1900",
    "Mountain_Warfare",
    "Naval_Landing_Forces",
    "Static_Line",
    "Radio_Broadcasting",
    "Decimetric_Radar",
    "Basic_Computing_Machine",
    "Electromechanical_Relay_Computer",
    "Stored_Program_Computer",
    "Accounting_Machine",
    "Oil_Distillation",
    "Early_Synthetic_Rubber_Production",
    "Early_Synthetic_Oil_Production",
}

LOW_PRIO_KEYWORDS = (
    "Plowing",
    "Tractors",
    "Agricultural",
    "Pasteurization",
    "Weather_Company",
    "Study_Hot",
    "Study_Cold",
    "Pillboxes",
    "Bunkers",
    "Blockhouses",
    "Hedgehogs",
    "Dragons_Teeth",
    "Trench_Warfare",
    "Super_Heavy",
    "Suicide",
)


def load_loc_map(loc_root: Path | None) -> dict[str, str]:
    mapping: dict[str, str] = {}
    if not loc_root or not loc_root.is_dir():
        return mapping
    pat = re.compile(r'^\s+([A-Za-z0-9_]+):\d*\s+"((?:[^"\\]|\\.)*)"')
    for fp in sorted(loc_root.rglob("*.yml")):
        text = fp.read_text(encoding="utf-8-sig", errors="replace")
        for line in text.splitlines():
            m = pat.match(line)
            if m:
                mapping[m.group(1)] = m.group(2)
    return mapping


def resolve_tech_loc_key(tid: str, equip_list: list[str], en_keys: set[str], cn_keys: set[str]) -> str:
    # All countries share this label. Prefer the tree title over a national equipment name.
    for key in [tid, *equip_list]:
        if (not en_keys or key in en_keys) and (not cn_keys or key in cn_keys):
            return key
    return tid


TIER0_CORE_TECHS = {
    "Concentrated_Industry",
    "Dispersed_Industry",
    "Mass_Production",
    "Skilled_Workforce",
    "Moving_Assembly_Line",
    "Industrial_Management",
    "Production_Scheduling",
    "Construction_Site_Management",
    "Basic_Construction_Machines",
    "Contemporary_Construction_Standards",
    "Small_Arms_1935",
    "Small_Arms_1939",
    "Artillery_1935",
    "Anti_Tank_Gun_1935",
    "Motorized_1932",
    "Support_Company",
    "Medium_Tank_1936",
    "Fighter_1936",
}


def compute_intra_priority(tid: str, info: dict) -> tuple[int, bool]:
    """Return (priority_tier 0..5, allow_ahead1).

    Tier 0: Research speed multipliers & foundational industry/construction/core weapons
            (prevents Distributed_Power_Generation from jumping ahead of Mass_Production/Industry).
    Tier 1: Core factory output/efficiency, support/computing techs, primary equipment lines.
    Tier 2: Power grid / energy consumption, construction speed, fuel/resource, other equipment unlocks.
    """
    mods = info.get("key_modifiers") or {}
    if any(k in tid for k in LOW_PRIO_KEYWORDS):
        return 5, False
    if "research_speed_factor" in mods:
        return 0, True
    if tid in TIER0_CORE_TECHS:
        return 0, True
    if any(
        k in mods
        for k in (
            "industrial_capacity_factory",
            "industrial_capacity_factory_powered",
            "production_factory_max_efficiency_factor",
            "production_factory_efficiency_gain_factor",
        )
    ):
        return 1, True
    if tid in CORE_SUPPORT_TECHS:
        return 1, tid in (
            "Basic_Computing_Machine",
            "Electromechanical_Relay_Computer",
            "Stored_Program_Computer",
            "Radio_Broadcasting",
            "Oil_Distillation",
            "Early_Synthetic_Rubber_Production",
            "Early_Synthetic_Oil_Production",
        )
    if tid.startswith(HIGH_ROI_TECH_PREFIXES):
        return 1, True
    if any(
        k in mods
        for k in (
            "factory_energy_consumption",
            "energy_gain_factor",
            "production_speed_industrial_complex_factor",
            "production_speed_arms_factory_factor",
            "local_resources_factor",
            "fuel_gain_factor",
            "fuel_gain_factor_from_states",
        )
    ):
        return 2, False
    if info.get("enable_equipments") or info.get("enable_subunits"):
        return 2, False
    return 3, False


def compute_topo_depth(eligible_ids: set[str], techs_map: dict[str, dict]) -> tuple[dict[str, int], int]:
    """Compute DAG topological depth per tech (stripping self-loops and breaking any cycle safely)."""
    indeg: dict[str, int] = {tid: 0 for tid in eligible_ids}
    children: dict[str, list[str]] = defaultdict(list)
    self_loops = 0

    for tid in eligible_ids:
        prereqs = techs_map[tid].get("prerequisites") or []
        for pre in prereqs:
            if pre == tid:
                self_loops += 1
                continue
            if pre in eligible_ids:
                children[pre].append(tid)
                indeg[tid] += 1

    depth: dict[str, int] = {tid: 0 for tid in eligible_ids}
    q = deque(sorted(tid for tid, d in indeg.items() if d == 0))
    visited = 0
    while q:
        cur = q.popleft()
        visited += 1
        for nxt in children[cur]:
            if depth[nxt] < depth[cur] + 1:
                depth[nxt] = depth[cur] + 1
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                q.append(nxt)

    # Fallback depth for any node inside an upstream DH cycle
    if visited < len(eligible_ids):
        for tid in eligible_ids:
            if indeg[tid] > 0:
                depth[tid] = 99
    return depth, self_loops


def select_eligible_techs(
    catalog: dict,
    en_keys: set[str] | None = None,
    cn_keys: set[str] | None = None,
) -> tuple[list[dict], dict]:
    techs_map = catalog.get("technologies", {})
    eligible: list[dict] = []
    skipped_hidden = 0
    skipped_xor = 0
    included_xor = 0
    skipped_allow = 0
    skipped_no_cost = 0
    en_set = en_keys or set()
    cn_set = cn_keys or set()

    for tid, info in techs_map.items():
        if info.get("is_hidden_file"):
            skipped_hidden += 1
            continue
        xor_list = info.get("xor") or []
        xor_cond = ""
        if xor_list:
            if tid in KNOWN_XOR_POLICY:
                xor_cond = KNOWN_XOR_POLICY[tid]
                included_xor += 1
            else:
                skipped_xor += 1
                continue
        if info.get("has_allow_block"):
            skipped_allow += 1
            continue
        rc = info.get("research_cost")
        if not isinstance(rc, (int, float)) or rc <= 0:
            skipped_no_cost += 1
            continue
        start_year = info.get("start_year")
        year_int = int(start_year) if isinstance(start_year, int) else 1900
        fn = info.get("file", "")
        eqs = info.get("enable_equipments", []) or []
        folders = info.get("folders") or []
        domain = FOLDER_TO_DOMAIN.get(folders[0]) if folders else FILE_TO_DOMAIN.get(fn)
        if domain is None:
            raise ValueError(f"Unknown technology domain for {tid}: {fn}, {folders}")
        intra_prio, allow_ahead1 = compute_intra_priority(tid, info)
        eligible.append(
            {
                "tech_id": tid,
                "loc_key": resolve_tech_loc_key(tid, eqs, en_set, cn_set),
                "file": fn,
                "domain": domain,
                "start_year": year_int,
                "research_cost": float(rc),
                "base_days": int(math.ceil(float(rc) * BASE_TECH_COST_DAYS)),
                "intra_prio": intra_prio,
                "allow_ahead1": allow_ahead1,
                "xor_cond": xor_cond,
            }
        )

    el_ids = {x["tech_id"] for x in eligible}
    topo_depth, self_loops = compute_topo_depth(el_ids, techs_map)
    for item in eligible:
        item["topo_depth"] = topo_depth.get(item["tech_id"], 0)

    # Deterministic ordering: domain -> era -> intra_prio -> topo_depth -> tech_id
    eligible.sort(
        key=lambda x: (
            x["domain"],
            max(x["start_year"], 1933),
            x["intra_prio"],
            x["topo_depth"],
            x["start_year"],
            x["tech_id"],
        )
    )
    for idx, item in enumerate(eligible, 1):
        item["num_id"] = idx

    domain_counts = {str(d): sum(1 for x in eligible if x["domain"] == d) for d in range(1, DOMAIN_COUNT + 1)}
    stats = {
        "total_catalog": len(techs_map),
        "eligible": len(eligible),
        "included_xor": included_xor,
        "skipped_hidden": skipped_hidden,
        "skipped_xor": skipped_xor,
        "skipped_allow": skipped_allow,
        "skipped_no_cost": skipped_no_cost,
        "self_loops_cleaned": self_loops,
        "domain_count": DOMAIN_COUNT,
        "bucket_size": BUCKET_SIZE,
        "domain_counts": domain_counts,
    }
    return eligible, stats


def _date_gate_inline(start_year: int, mode: str) -> str:
    if mode == "normal":
        # Shared by Mode A normal (DHGE_ar_yr_cap = cur_yr) and Mode B obsolete (cur_yr - gap)
        if start_year <= 1930:
            return ""
        return f"check_variable = {{ DHGE_ar_yr_cap > {start_year - 1} }} "
    if mode == "ahead1":
        if start_year <= 1934:
            return ""
        return f"date > {start_year - 2}.12.31 date < {start_year}.1.1 "
    raise ValueError(f"Unknown mode: {mode}")


def _emit_compact_bucketed_dispatch(
    effect_name: str,
    var_name: str,
    items: list[dict],
    body_fn,
    prefix_lines: list[str] | None = None,
) -> list[str]:
    lines = [f"{effect_name} = {{"]
    for pl in prefix_lines or []:
        lines.append(f"\t{pl}")
    if not items:
        lines.append("}")
        return lines

    buckets = [items[i : i + BUCKET_SIZE] for i in range(0, len(items), BUCKET_SIZE)]
    for b_idx, bucket in enumerate(buckets):
        kw = "if" if b_idx == 0 else "else_if"
        lo = bucket[0]["num_id"]
        hi = bucket[-1]["num_id"]
        lines.append(
            f"\t{kw} = {{ limit = {{ "
            f"check_variable = {{ var = {var_name} value = {lo} compare = greater_than_or_equals }} "
            f"check_variable = {{ var = {var_name} value = {hi} compare = less_than_or_equals }} "
            f"}}"
        )
        for i_idx, item in enumerate(bucket):
            ikw = "if" if i_idx == 0 else "else_if"
            body = body_fn(item)
            lines.append(
                f"\t\t{ikw} = {{ limit = {{ check_variable = {{ {var_name} = {item['num_id']} }} }} {body} }}"
            )
        lines.append("\t}")
    lines.append("}")
    return lines


def _emit_compact_picker(
    effect_name: str,
    items: list[dict],
    date_mode: str,
    cost_mult: float = 1.0,
) -> list[str]:
    lines = [
        f"{effect_name} = {{",
        "\tset_temp_variable = { DHGE_ar_pid = 0 }",
        "\tset_temp_variable = { DHGE_ar_pc = 0 }",
    ]
    chunks = [items[i : i + BUCKET_SIZE] for i in range(0, len(items), BUCKET_SIZE)]
    for c_idx, chunk in enumerate(chunks):
        indent = "\t" if c_idx == 0 else "\t\t"
        if c_idx > 0:
            lines.append("\tif = { limit = { check_variable = { DHGE_ar_pid = 0 } }")
        for idx, item in enumerate(chunk):
            kw = "if" if idx == 0 else "else_if"
            tid = item["tech_id"]
            nid = item["num_id"]
            cost = int(math.ceil(item["base_days"] * cost_mult))
            gate = _date_gate_inline(item["start_year"], date_mode)
            xcond = f"{item['xor_cond']} " if item.get("xor_cond") else ""
            lines.append(
                f"{indent}{kw} = {{ limit = {{ "
                f"NOT = {{ has_tech = {tid} }} "
                f"NOT = {{ is_researching_technology = {tid} }} "
                f"NOT = {{ check_variable = {{ DHGE_ar_x1 = {nid} }} }} "
                f"NOT = {{ check_variable = {{ DHGE_ar_x2 = {nid} }} }} "
                f"NOT = {{ check_variable = {{ DHGE_ar_x3 = {nid} }} }} "
                f"NOT = {{ check_variable = {{ DHGE_ar_x4 = {nid} }} }} "
                f"{xcond}{gate}can_research = {tid} }} "
                f"set_temp_variable = {{ DHGE_ar_pid = {nid} }} "
                f"set_temp_variable = {{ DHGE_ar_pc = {cost} }} }}"
            )
        if c_idx > 0:
            lines.append("\t}")
    lines.append("}")
    return lines


def build_effects_text(eligible: list[dict]) -> str:
    parts: list[str] = [
        "# Auto-generated v3 (v2.4.0) by tools/gen_auto_research.py from active technology definitions.",
        "# 12 domain buckets (chunked <= 50) + 18 strategic XOR gates + DAG topological order + compact footprint.",
        "# Do not hand-edit; regenerate whenever Darkest Hour updates.",
        "",
    ]

    # 1. Grant tech by numeric ID (compact bucketed)
    parts.extend(
        _emit_compact_bucketed_dispatch(
            "DHGE_ar_grant_tech_by_id",
            "DHGE_ar_gid",
            eligible,
            lambda it: f"set_technology = {{ {it['tech_id']} = 1 popup = no }}",
        )
    )
    parts.append("")

    # 2. Check conflict (already researched or player manually researching)
    parts.extend(
        _emit_compact_bucketed_dispatch(
            "DHGE_ar_check_slot_conflict_by_id",
            "DHGE_ar_cid",
            eligible,
            lambda it: (
                f"if = {{ limit = {{ OR = {{ has_tech = {it['tech_id']} "
                f"is_researching_technology = {it['tech_id']} }} }} "
                f"set_temp_variable = {{ DHGE_ar_cf = 1 }} }}"
            ),
            prefix_lines=["set_temp_variable = { DHGE_ar_cf = 0 }"],
        )
    )
    parts.append("")

    # 3. 12 Domain bucket pickers (each tech appears ONCE across B1..B12, chunked <= BUCKET_SIZE)
    for dom in range(1, DOMAIN_COUNT + 1):
        sub = [x for x in eligible if x["domain"] == dom]
        sub.sort(
            key=lambda x: (
                max(x["start_year"], 1933),
                x["intra_prio"],
                x["topo_depth"],
                x["start_year"],
                x["tech_id"],
            )
        )
        parts.extend(_emit_compact_picker(f"DHGE_ar_pick_b{dom}_normal", sub, "normal"))
        parts.append("")

    # 4. High-ROI Ahead-of-Time picker (real 2.8x duration cost per 00_defines.lua:712)
    ahead_pool = [x for x in eligible if x["allow_ahead1"] and x["start_year"] >= 1935]
    ahead_pool.sort(
        key=lambda x: (
            x["start_year"],
            x["domain"],
            x["intra_prio"],
            x["topo_depth"],
            x["tech_id"],
        )
    )
    parts.extend(_emit_compact_picker("DHGE_ar_pick_ahead1", ahead_pool, "ahead1", cost_mult=AHEAD1_COST_MULT))
    parts.append("")

    return "\n".join(parts)


def build_scripted_loc_text(eligible: list[dict]) -> str:
    lines = [
        "# Auto-generated v3 by tools/gen_auto_research.py from active technology definitions.",
        "# Reuses native Darkest Hour tech localization keys.",
        "",
    ]
    for loc_name, var_name in (
        ("DHGE_GetArSlot1TechName", "DHGE_ar_s1_tech_id"),
        ("DHGE_GetArSlot2TechName", "DHGE_ar_s2_tech_id"),
        ("DHGE_GetArSlot3TechName", "DHGE_ar_s3_tech_id"),
        ("DHGE_GetArSlot4TechName", "DHGE_ar_s4_tech_id"),
        ("DHGE_GetArLastDoneTechName", "DHGE_ar_last_done_id"),
        ("DHGE_GetArObsoleteTechName", "DHGE_ar_sb_tech_id"),
    ):
        lines.append("defined_text = {")
        lines.append(f"\tname = {loc_name}")
        for item in eligible:
            lines.append(
                f'\ttext = {{ trigger = {{ check_variable = {{ {var_name} = {item["num_id"]} }} }} '
                f'localization_key = "{item["loc_key"]}" }}'
            )
        lines.append('\ttext = { localization_key = "DHGE_AUTO_IDLE" }')
        lines.append("}")
        lines.append("")
    return "\n".join(lines)


def generate_auto_research(
    catalog_path: Path,
    effects_out: Path,
    loc_out: Path,
    manifest_out: Path,
    dh_dir: Path | None = None,
    dh_cn_dir: Path | None = None,
    mod_dir: Path | None = None,
) -> dict:
    if mod_dir is None and catalog_path.resolve() == PROJECT_ROOT / "baseline" / "dh_catalog.json":
        mod_dir = PROJECT_ROOT / "mod"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    en_map = load_loc_map(dh_dir / "localisation" / "english") if dh_dir else {}
    cn_map = load_loc_map(dh_cn_dir / "localisation" / "simp_chinese") if dh_cn_dir else {}
    if mod_dir:
        en_map.update(load_loc_map(mod_dir / "localisation" / "english"))
        cn_map.update(load_loc_map(mod_dir / "localisation" / "simp_chinese"))
    en_keys = set(en_map.keys())
    cn_keys = set(cn_map.keys())
    if mod_dir and (mod_dir / "common/technologies").is_dir():
        # The baseline fixes the numeric IDs stored in ongoing research slots.
        # Pick order is sorted separately and uses the effective definitions.
        legacy, _ = select_eligible_techs(catalog)
        ids = {row["tech_id"]: row["num_id"] for row in legacy}
        current = extract_technologies(mod_dir)
        eligible, stats = select_eligible_techs({"technologies": current}, en_keys, cn_keys)
        for row in eligible:
            row["num_id"] = ids.setdefault(row["tech_id"], len(ids) + 1)
        eligible.sort(key=lambda row: row["num_id"])
    else:
        eligible, stats = select_eligible_techs(catalog, en_keys, cn_keys)
    stats["loc_resolved_in_dh_cn"] = (
        sum(1 for x in eligible if x["loc_key"] in cn_keys) if cn_keys else len(eligible)
    )
    stats["loc_cn_has_cjk"] = (
        sum(1 for x in eligible if re.search(r"[\u4e00-\u9fff]", cn_map.get(x["loc_key"], "")))
        if cn_map
        else 0
    )
    stats["loc_cn_same_as_en"] = (
        sum(
            1
            for x in eligible
            if x["loc_key"] in cn_map
            and x["loc_key"] in en_map
            and cn_map[x["loc_key"]] == en_map[x["loc_key"]]
        )
        if (cn_map and en_map)
        else 0
    )

    effects_text = build_effects_text(eligible)
    loc_text = build_scripted_loc_text(eligible)

    ok_e, errs_e = check_brace_balance(effects_text)
    if not ok_e:
        raise RuntimeError(f"Generated effects failed brace balance: {errs_e}")
    ok_l, errs_l = check_brace_balance(loc_text)
    if not ok_l:
        raise RuntimeError(f"Generated scripted_loc failed brace balance: {errs_l}")

    effects_out.parent.mkdir(parents=True, exist_ok=True)
    loc_out.parent.mkdir(parents=True, exist_ok=True)
    manifest_out.parent.mkdir(parents=True, exist_ok=True)

    effects_out.write_bytes(effects_text.encode("utf-8"))
    loc_out.write_bytes(loc_text.encode("utf-8"))

    manifest = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "catalog_path": str(catalog_path),
        "effects_out": str(effects_out),
        "loc_out": str(loc_out),
        "stats": stats,
        "techs": eligible,
    }
    manifest_out.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate DHGE v3 Auto-Research scripts from DH catalog.")
    parser.add_argument("--catalog", type=Path, default=PROJECT_ROOT / "baseline" / "dh_catalog.json")
    parser.add_argument("--dh-dir", type=Path, default=DEFAULT_DH_DIR)
    parser.add_argument("--dh-cn-dir", type=Path, default=DEFAULT_DH_CN_DIR)
    parser.add_argument("--mod-dir", type=Path, default=None, help="Effective standalone mod directory for technologies and localisation.")
    parser.add_argument(
        "--write-mod",
        action="store_true",
        help="Write generated scripts directly into mod/ (default writes preview under baseline/gen_preview/).",
    )
    args = parser.parse_args()

    if args.write_mod:
        effects_out = PROJECT_ROOT / "mod" / "common" / "scripted_effects" / "DHGE_auto_research_gen_effects.txt"
        loc_out = PROJECT_ROOT / "mod" / "common" / "scripted_localisation" / "DHGE_auto_research_gen_loc.txt"
    else:
        preview = PROJECT_ROOT / "baseline" / "gen_preview"
        effects_out = preview / "DHGE_auto_research_gen_effects.txt"
        loc_out = preview / "DHGE_auto_research_gen_loc.txt"

    manifest_out = (PROJECT_ROOT / "baseline" if args.write_mod else preview) / "auto_research_manifest.json"
    manifest = generate_auto_research(
        args.catalog, effects_out, loc_out, manifest_out, args.dh_dir, args.dh_cn_dir, args.mod_dir
    )
    s = manifest["stats"]
    print(
        f"[OK] Generated v3 auto-research scripts (mode={'mod' if args.write_mod else 'preview'}, "
        f"eligible={s['eligible']}, included_xor={s['included_xor']}, skipped_xor={s['skipped_xor']}, "
        f"skipped_hidden={s['skipped_hidden']}, skipped_allow={s['skipped_allow']}, "
        f"self_loops_cleaned={s['self_loops_cleaned']}, "
        f"effects_bytes={effects_out.stat().st_size}, loc_bytes={loc_out.stat().st_size})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
