"""Extract Darkest Hour technologies, sub-units, equipments, terrains, doctrines, buildings, and key defines.

Produces a structured JSON catalog in baseline/dh_catalog.json so automation
modules (auto-research, auto-templates, auto-production, auto-construction)
and offline checks use verified DH IDs rather than hardcoded guesses.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
import sys as _sys
if str(Path(__file__).resolve().parent) not in _sys.path:
    _sys.path.insert(0, str(Path(__file__).resolve().parent))
from _paths import DEFAULT_DH_DIR  # noqa: E402

if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from pdx_parser import children_of, first_scalar, get_nodes, parse_file, strip_quotes

DEFINE_KEYS = (
    "NDefines.NFocus.FOCUS_POINT_DAYS",
    "NDefines.NGame.START_DATE",
    "NDefines.NGame.END_DATE",
    "NDefines.NBuildings.MAX_SHARED_SLOTS",
    "NDefines.NMilitary.MAX_DIVISION_SUPPORT_WIDTH",
    "NDefines.NProduction.MAX_CIV_FACTORIES_PER_LINE",
    "NDefines.NProduction.BASE_FACTORY_SPEED",
    "NDefines.NProduction.POWERED_FACTORY_SPEED",
    "NDefines.NProduction.BASE_FACTORY_SPEED_MIL",
    "NDefines.NProduction.POWERED_FACTORY_SPEED_MIL",
    "NDefines.NProduction.BASE_FACTORY_SPEED_NAV",
    "NDefines.NProduction.POWERED_FACTORY_SPEED_NAV",
    "NDefines.NProduction.RESOURCE_TO_ENERGY_COEFFICIENT",
    "NDefines.NProduction.BASE_ENERGY_COST",
    "NDefines.NProduction.ENERGY_SCALING_COST_BY_FACTORY_COUNT",
)


def parse_number(raw: str | None) -> int | float | str | None:
    if raw is None:
        return None
    s = strip_quotes(raw)
    try:
        return int(s)
    except ValueError:
        pass
    try:
        return float(s)
    except ValueError:
        return s


def extract_defines(dh_dir: Path) -> dict[str, int | float | str]:
    defines_path = dh_dir / "common" / "defines" / "01_DH.lua"
    out: dict[str, int | float | str] = {}
    if not defines_path.is_file():
        return out
    text = defines_path.read_text(encoding="utf-8", errors="replace")
    for key in DEFINE_KEYS:
        m = re.search(rf"^\s*{re.escape(key)}\s*=\s*([^\r\n-]+?)(?:\s*--.*)?$", text, re.MULTILINE)
        if m:
            out[key] = parse_number(m.group(1).strip())
    return out


def _iter_merged_txt(dh_dir: Path, rel_subdir: str, mod_dir: Path | None = None) -> list[Path]:
    """Return sorted .txt paths from dh_dir/rel_subdir overlaid by mod_dir/rel_subdir (case-insensitive filename override)."""
    merged: dict[str, Path] = {}
    base_sub = dh_dir / rel_subdir
    if base_sub.is_dir():
        for fp in sorted(base_sub.glob("*.txt")):
            merged[fp.name.lower()] = fp
    if mod_dir is not None:
        mod_sub = mod_dir / rel_subdir
        if mod_sub.is_dir():
            for fp in sorted(mod_sub.glob("*.txt")):
                merged[fp.name.lower()] = fp
    return sorted(merged.values(), key=lambda p: p.name.lower())


def extract_technologies(dh_dir: Path, mod_dir: Path | None = None) -> dict[str, dict]:
    techs: dict[str, dict] = {}
    files = _iter_merged_txt(dh_dir, "common/technologies", mod_dir)
    if not files:
        return techs

    for fp in files:
        nodes = parse_file(fp)
        is_hidden_file = fp.name.startswith("_")
        for block in get_nodes(nodes, "technologies"):
            for item in children_of(block):
                if not item.key or item.key.startswith("@") or not isinstance(item.value, list):
                    continue
                tid = item.key
                kids = children_of(item)
                leads_to: list[str] = []
                for p in get_nodes(kids, "path"):
                    target = first_scalar(children_of(p), "leads_to_tech")
                    # Strip self-loops such as DH Production_Scheduling -> Production_Scheduling
                    if target and target != tid:
                        leads_to.append(target)

                dependencies: list[str] = []
                for dep_block in get_nodes(kids, "dependencies"):
                    for dep_node in children_of(dep_block):
                        if dep_node.key and dep_node.key != tid:
                            dependencies.append(dep_node.key)

                categories: list[str] = []
                for cat_block in get_nodes(kids, "categories"):
                    for c in children_of(cat_block):
                        if c.key:
                            categories.append(c.key)

                folders: list[str] = []
                for f_block in get_nodes(kids, "folder"):
                    fname = first_scalar(children_of(f_block), "name")
                    if fname:
                        folders.append(fname)

                enable_subunits: list[str] = []
                for su_block in get_nodes(kids, "enable_subunits"):
                    for su in children_of(su_block):
                        if su.key:
                            enable_subunits.append(su.key)

                enable_equipments: list[str] = []
                for eq_block in get_nodes(kids, "enable_equipments"):
                    for eq in children_of(eq_block):
                        if eq.key:
                            enable_equipments.append(eq.key)

                xor_techs: list[str] = []
                for x_block in [n for n in kids if n.key and n.key.lower() == "xor"]:
                    for x in children_of(x_block):
                        if x.key:
                            xor_techs.append(x.key)

                # Capture key scalar industrial/research/energy modifiers for scoring
                key_mods: dict[str, int | float | str] = {}
                for mk in (
                    "research_speed_factor",
                    "industrial_capacity_factory",
                    "industrial_capacity_dockyard",
                    "industrial_capacity_factory_powered",
                    "production_factory_max_efficiency_factor",
                    "production_factory_efficiency_gain_factor",
                    "production_factory_start_efficiency_factor",
                    "factory_energy_consumption",
                    "energy_gain_factor",
                    "local_resources_factor",
                    "fuel_gain_factor",
                    "fuel_gain_factor_from_states",
                    "global_building_slots_factor",
                    "production_speed_industrial_complex_factor",
                    "production_speed_arms_factory_factor",
                    "production_speed_infrastructure_factor",
                ):
                    mv = parse_number(first_scalar(kids, mk))
                    if mv is not None:
                        key_mods[mk] = mv

                techs[tid] = {
                    "id": tid,
                    "file": fp.name,
                    "is_hidden_file": is_hidden_file,
                    "start_year": parse_number(first_scalar(kids, "start_year")),
                    "research_cost": parse_number(first_scalar(kids, "research_cost")),
                    "folders": folders,
                    "categories": categories,
                    "leads_to": leads_to,
                    "dependencies": dependencies,
                    "prerequisites": [],
                    "xor": sorted(set(xor_techs)),
                    "enable_subunits": enable_subunits,
                    "enable_equipments": enable_equipments,
                    "has_allow_block": bool(get_nodes(kids, "allow")),
                    "key_modifiers": key_mods,
                }

    # Populate reverse prerequisite links from leads_to and explicit dependencies (ignoring self-loops)
    for tid, info in techs.items():
        for nxt in info["leads_to"]:
            if nxt in techs and nxt != tid and tid not in techs[nxt]["prerequisites"]:
                techs[nxt]["prerequisites"].append(tid)
        for dep in info["dependencies"]:
            if dep in techs and dep != tid and dep not in info["prerequisites"]:
                info["prerequisites"].append(dep)

    for info in techs.values():
        info["prerequisites"].sort()

    return techs


def extract_sub_units(dh_dir: Path, mod_dir: Path | None = None) -> dict[str, dict]:
    units: dict[str, dict] = {}
    files = _iter_merged_txt(dh_dir, "common/units", mod_dir)
    if not files:
        return units

    for fp in files:
        nodes = parse_file(fp)
        for block in get_nodes(nodes, "sub_units"):
            for item in children_of(block):
                if not item.key or not isinstance(item.value, list):
                    continue
                uid = item.key
                kids = children_of(item)
                categories = [
                    c.key for cat_b in get_nodes(kids, "categories") for c in children_of(cat_b) if c.key
                ]
                types = [
                    t.key for t_b in get_nodes(kids, "type") for t in children_of(t_b) if t.key
                ]
                needs: dict[str, int | float | str] = {}
                for nb in get_nodes(kids, "need"):
                    for nk in children_of(nb):
                        if nk.key and isinstance(nk.value, str):
                            val = parse_number(nk.value)
                            if val is not None:
                                needs[nk.key] = val
                units[uid] = {
                    "id": uid,
                    "file": fp.name,
                    "group": first_scalar(kids, "group"),
                    "active": first_scalar(kids, "active"),
                    "divisional": first_scalar(kids, "divisional"),
                    "combat_width": parse_number(first_scalar(kids, "combat_width")),
                    "manpower": parse_number(first_scalar(kids, "manpower")),
                    "can_be_parachuted": first_scalar(kids, "can_be_parachuted") == "yes",
                    "types": types,
                    "categories": categories,
                    "is_regimental_support": "category_regimental_support_battalions" in categories,
                    "need": needs,
                }
    return units


def extract_equipments(dh_dir: Path, mod_dir: Path | None = None) -> dict[str, dict]:
    equipments: dict[str, dict] = {}
    files = _iter_merged_txt(dh_dir, "common/units/equipment", mod_dir)
    if not files:
        return equipments

    for fp in files:
        nodes = parse_file(fp)
        for block in get_nodes(nodes, "equipments"):
            for item in children_of(block):
                if not item.key or not isinstance(item.value, list):
                    continue
                eid = item.key
                kids = children_of(item)
                type_tags: list[str] = []
                for tn in get_nodes(kids, "type"):
                    if isinstance(tn.value, str):
                        type_tags.append(strip_quotes(tn.value))
                    elif isinstance(tn.value, list):
                        type_tags.extend(c.key for c in children_of(tn) if c.key)
                upgrades = [
                    u.key for ub in get_nodes(kids, "upgrades") for u in children_of(ub) if u.key
                ]
                resources: dict[str, int | float | str] = {}
                for rb in get_nodes(kids, "resources"):
                    for rk in children_of(rb):
                        if rk.key and isinstance(rk.value, str):
                            rv = parse_number(rk.value)
                            if rv is not None:
                                resources[rk.key] = rv
                equipments[eid] = {
                    "id": eid,
                    "file": fp.name,
                    "is_archetype": first_scalar(kids, "is_archetype") == "yes",
                    "archetype": first_scalar(kids, "archetype"),
                    "parent": first_scalar(kids, "parent"),
                    "year": parse_number(first_scalar(kids, "year")),
                    "build_cost_ic": parse_number(first_scalar(kids, "build_cost_ic")),
                    "types": type_tags,
                    "upgrades": upgrades,
                    "resources": resources,
                }
    return equipments


def extract_terrains(dh_dir: Path) -> dict[str, dict]:
    t_path = dh_dir / "common" / "terrain" / "00_terrain.txt"
    terrains: dict[str, dict] = {}
    if not t_path.is_file():
        return terrains

    nodes = parse_file(t_path)
    for block in get_nodes(nodes, "categories"):
        for item in children_of(block):
            if not item.key or not isinstance(item.value, list):
                continue
            kids = children_of(item)
            cw = parse_number(first_scalar(kids, "combat_width"))
            csw = parse_number(first_scalar(kids, "combat_support_width"))
            if cw is not None or csw is not None:
                terrains[item.key] = {
                    "id": item.key,
                    "combat_width": cw,
                    "combat_support_width": csw,
                }
    return terrains


def extract_doctrines(dh_dir: Path, mod_dir: Path | None = None) -> dict[str, dict]:
    out: dict[str, dict] = {"grand_doctrines": {}, "tracks": {}}
    for fp in _iter_merged_txt(dh_dir, "common/doctrines/grand_doctrines", mod_dir):
        for n in parse_file(fp):
            if n.key and isinstance(n.value, list):
                kids = children_of(n)
                out["grand_doctrines"][n.key] = {
                    "id": n.key,
                    "file": fp.name,
                    "folder": first_scalar(kids, "folder"),
                }

    for fp in _iter_merged_txt(dh_dir, "common/doctrines/tracks", mod_dir):
        for n in parse_file(fp):
            if n.key and isinstance(n.value, list):
                out["tracks"][n.key] = {"id": n.key, "file": fp.name}

    return out


def extract_buildings(dh_dir: Path, mod_dir: Path | None = None) -> dict[str, dict]:
    mod_b = (mod_dir / "common" / "buildings" / "00_buildings.txt") if mod_dir else None
    b_path = mod_b if (mod_b and mod_b.is_file()) else (dh_dir / "common" / "buildings" / "00_buildings.txt")
    buildings: dict[str, dict] = {}
    if not b_path.is_file():
        return buildings

    nodes = parse_file(b_path)
    for block in get_nodes(nodes, "buildings"):
        for item in children_of(block):
            if not item.key or not isinstance(item.value, list):
                continue
            bid = item.key
            kids = children_of(item)
            level_cap = get_nodes(kids, "level_cap")
            cap_kids = children_of(level_cap[0]) if level_cap else []
            buildings[bid] = {
                "id": bid,
                "base_cost": parse_number(first_scalar(kids, "base_cost")),
                "base_cost_conversion": parse_number(first_scalar(kids, "base_cost_conversion")),
                "shares_slots": first_scalar(cap_kids, "shares_slots") == "yes",
                "state_max": parse_number(first_scalar(cap_kids, "state_max")),
                "province_max": parse_number(first_scalar(cap_kids, "province_max")),
                "group_by": first_scalar(cap_kids, "group_by"),
                "infrastructure_construction_effect": first_scalar(kids, "infrastructure_construction_effect") == "yes",
            }
    return buildings


def extract_catalog(dh_dir: Path, mod_dir: Path | None = None) -> dict:
    defines = extract_defines(dh_dir)
    technologies = extract_technologies(dh_dir, mod_dir=mod_dir)
    sub_units = extract_sub_units(dh_dir, mod_dir=mod_dir)
    equipments = extract_equipments(dh_dir, mod_dir=mod_dir)
    terrains = extract_terrains(dh_dir)
    doctrines = extract_doctrines(dh_dir, mod_dir=mod_dir)
    buildings = extract_buildings(dh_dir, mod_dir=mod_dir)

    visible_techs = sum(1 for t in technologies.values() if not t["is_hidden_file"])
    reg_support = sum(1 for u in sub_units.values() if u["is_regimental_support"])
    archetypes = sum(1 for e in equipments.values() if e["is_archetype"])
    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "dh_dir": str(dh_dir),
        "summary": {
            "defines_count": len(defines),
            "technologies_total": len(technologies),
            "technologies_researchable_files": visible_techs,
            "sub_units_total": len(sub_units),
            "regimental_support_units": reg_support,
            "equipments_total": len(equipments),
            "equipment_archetypes": archetypes,
            "terrains_total": len(terrains),
            "grand_doctrines_total": len(doctrines["grand_doctrines"]),
            "doctrine_tracks_total": len(doctrines["tracks"]),
            "buildings_total": len(buildings),
        },
        "defines": defines,
        "technologies": technologies,
        "sub_units": sub_units,
        "equipments": equipments,
        "terrains": terrains,
        "doctrines": doctrines,
        "buildings": buildings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract Darkest Hour tech/unit/equipment/terrain/doctrine/building/define catalog.")
    parser.add_argument("--dh-dir", type=Path, default=DEFAULT_DH_DIR)
    parser.add_argument("--mod-dir", type=Path, default=None, help="Optional mod overlay directory merged on top of --dh-dir.")
    parser.add_argument("--output", type=Path, default=PROJECT_ROOT / "baseline" / "dh_catalog.json")
    args = parser.parse_args()

    catalog = extract_catalog(args.dh_dir, mod_dir=args.mod_dir)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    s = catalog["summary"]
    print(
        f"[OK] Wrote {args.output} "
        f"(defines={s['defines_count']}, techs={s['technologies_total']} "
        f"[non-hidden={s['technologies_researchable_files']}], "
        f"sub_units={s['sub_units_total']} [reg_support={s['regimental_support_units']}], "
        f"equipments={s['equipments_total']} [archetypes={s['equipment_archetypes']}], "
        f"terrains={s['terrains_total']}, doctrines={s['grand_doctrines_total']}/{s['doctrine_tracks_total']}, "
        f"buildings={s['buildings_total']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
