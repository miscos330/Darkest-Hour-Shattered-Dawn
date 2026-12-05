"""Comprehensive binary pdxmesh locator + skeleton joint auditor across ALL gfx/entities/*.asset.

Audits every entity in a standalone release (release_standalone/ShatteredDawn/gfx/entities/*.asset)
and mod overlay (mod/gfx/entities/*.asset), PLUS every downstream VAN/INT_DLC/DLC entity whose
`clone = "..."` inheritance chain touches a REL/MOD entity, against binary .mesh files (both
[locator entries and [skeleton bones, plus entity-defined virtual locator = { name = "..." }
blocks) across:
  1. Optional vanilla HOI4 install (--vanilla-dir or HOI4_VANILLA_DIR env var), including
     integrated_dlc/* and dlc/* (loose folders and .zip archives)
  2. Standalone release directory (--standalone-dir, defaults to <repo>/release_standalone/ShatteredDawn)
  3. Mod overlay directory (--mod-dir, defaults to <repo>/mod)

Resolves full `clone = "..."` inheritance chains (both `pdxmesh`, unioned multi-state `state`
event nodes, `attach`/`add_attachment` nodes, attach target entities, and virtual `locator` blocks)
with comment stripping, unquoted identifier support, and exact nested-brace matching.
"""

from __future__ import annotations

import argparse
import collections
import json
import os
import pathlib
import re
import struct
import zipfile
from dataclasses import dataclass, field

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
DEFAULT_STANDALONE_DIR = REPO_ROOT / "release_standalone" / "ShatteredDawn"
DEFAULT_MOD_DIR = REPO_ROOT / "mod"


def _default_vanilla_dir() -> pathlib.Path | None:
    env_val = os.environ.get("HOI4_VANILLA_DIR", "").strip()
    if env_val:
        return pathlib.Path(env_val)
    return None


def strip_comments(text: str) -> str:
    return re.sub(r"#[^\n]*", "", text)


def find_matching_brace(text: str, open_idx: int) -> int:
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
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return i
        i += 1
    return -1


_IDENT_RE = r'"([^"]+)"|([A-Za-z0-9_./|-]+)'


def _extract_attr(text: str, key: str) -> str | None:
    m = re.search(rf"\b{key}\s*=\s*(?:{_IDENT_RE})", text)
    if not m:
        return None
    return m.group(1) if m.group(1) is not None else m.group(2)


def _extract_all_attr(text: str, key: str) -> set[str]:
    out: set[str] = set()
    for m in re.finditer(rf"\b{key}\s*=\s*(?:{_IDENT_RE})", text):
        val = m.group(1) if m.group(1) is not None else m.group(2)
        if val:
            out.add(val)
    return out


def _strip_nested_braces(blk: str) -> str:
    top_chars: list[str] = []
    dep = 0
    in_s = False
    for ch in blk:
        if ch == '"':
            in_s = not in_s
        if not in_s:
            if ch == "{":
                dep += 1
                continue
            if ch == "}":
                dep = max(0, dep - 1)
                continue
        if dep == 0:
            top_chars.append(ch)
    return "".join(top_chars)


def parse_pdxmesh_nodes(data: bytes) -> tuple[set[str], set[str]] | None:
    """Exact binary @@b@ pdxmesh parser returning (locators, skeleton_bones)."""
    if not data.startswith(b"@@b@"):
        return None
    pos = 4
    n = len(data)
    stack: list[str] = []
    locators: set[str] = set()
    bones: set[str] = set()
    while pos < n:
        ch = data[pos]
        if ch == 0x5B:  # '['
            depth = 0
            while pos < n and data[pos] == 0x5B:
                depth += 1
                pos += 1
            end = data.index(0, pos)
            name = data[pos:end].decode("utf-8", errors="replace")
            pos = end + 1
            stack = stack[: depth - 1]
            stack.append(name)
            if len(stack) == 2 and stack[0] == "locator":
                locators.add(name)
            elif len(stack) >= 2 and stack[-2] == "skeleton":
                bones.add(name)
        elif ch == 0x21:  # '!'
            pos += 1
            plen = data[pos]
            pos += 1 + plen
            ptype = chr(data[pos])
            pos += 1
            count = struct.unpack_from("<I", data, pos)[0]
            pos += 4
            if ptype in ("i", "f"):
                pos += count * 4
            elif ptype == "s":
                for _ in range(count):
                    slen = struct.unpack_from("<I", data, pos)[0]
                    pos += 4 + slen
            else:
                return None
        else:
            return None
    return locators, bones


class MeshVFS:
    """Case-insensitive VFS index of all .mesh files across vanilla, DLCs, REL, and MOD."""

    def __init__(
        self,
        rel_root: pathlib.Path,
        mod_root: pathlib.Path,
        vanilla_root: pathlib.Path | None,
    ) -> None:
        # rel_lower -> ("file", Path) or ("zip", Path, member_name)
        self.index: dict[str, tuple] = {}
        self._node_cache: dict[str, tuple[set[str], set[str]] | None] = {}
        self._build_index(rel_root, mod_root, vanilla_root)

    def _add_dir(self, root: pathlib.Path) -> None:
        gfx_dir = root / "gfx"
        if not gfx_dir.is_dir():
            return
        for fp in sorted(gfx_dir.rglob("*.mesh")):
            rel_l = fp.relative_to(root).as_posix().lower()
            self.index[rel_l] = ("file", fp)

    def _add_dlc_parent(self, parent: pathlib.Path) -> None:
        if not parent.is_dir():
            return
        for sub in sorted(parent.iterdir()):
            if not sub.is_dir():
                continue
            self._add_dir(sub)
            for zfp in sorted(sub.glob("*.zip")):
                try:
                    with zipfile.ZipFile(zfp) as zf:
                        for nm in zf.namelist():
                            if nm.lower().endswith(".mesh"):
                                self.index[nm.replace("\\", "/").lower()] = ("zip", zfp, nm)
                except zipfile.BadZipFile:
                    pass

    def _build_index(
        self,
        rel_root: pathlib.Path,
        mod_root: pathlib.Path,
        vanilla_root: pathlib.Path | None,
    ) -> None:
        if vanilla_root is not None and vanilla_root.is_dir():
            self._add_dir(vanilla_root)
            self._add_dlc_parent(vanilla_root / "integrated_dlc")
            self._add_dlc_parent(vanilla_root / "dlc")
        if rel_root.is_dir():
            self._add_dir(rel_root)
        if mod_root.is_dir():
            self._add_dir(mod_root)

    def get_nodes(self, mesh_rel: str) -> tuple[set[str], set[str]] | None:
        norm = mesh_rel.replace("\\", "/").lstrip("/").lower()
        if not norm.startswith("gfx/"):
            norm = "gfx/" + norm
        if norm in self._node_cache:
            return self._node_cache[norm]
        entry = self.index.get(norm)
        if entry is None:
            self._node_cache[norm] = None
            return None
        if entry[0] == "file":
            data = entry[1].read_bytes()
        else:
            with zipfile.ZipFile(entry[1]) as zf:
                data = zf.read(entry[2])
        res = parse_pdxmesh_nodes(data)
        self._node_cache[norm] = res
        return res


@dataclass
class EntityDef:
    name: str
    layer: str
    relpath: str
    pdxmesh: str | None = None
    clone: str | None = None
    virtual_locators: set[str] = field(default_factory=set)
    # state_name -> set of event node names (unioned across repeated state blocks)
    state_nodes: dict[str, set[str]] = field(default_factory=dict)
    # attach node names (non-'name' keys inside attach = { ... } / add_attachment = { ... })
    attach_nodes: set[str] = field(default_factory=set)
    # attach node name -> attached target entity name
    attach_targets: dict[str, str] = field(default_factory=dict)


def iter_layer_text_files(
    rel_root: pathlib.Path,
    mod_root: pathlib.Path,
    vanilla_root: pathlib.Path | None,
    sub: str,
    exts: tuple[str, ...],
):
    """Yield (layer, relpath, text) in VFS load order (VAN -> INT_DLC -> DLC -> REL -> MOD)."""

    def _walk_dir(layer: str, base: pathlib.Path):
        target = base / sub
        if not target.is_dir():
            return
        for fp in sorted(target.rglob("*")):
            if fp.is_file() and fp.suffix.lower() in exts:
                relp = fp.relative_to(base).as_posix()
                yield (layer, relp, fp.read_text(encoding="utf-8-sig", errors="ignore"))

    if vanilla_root is not None and vanilla_root.is_dir():
        yield from _walk_dir("VAN", vanilla_root)
        for dname, lname in (("integrated_dlc", "INT_DLC"), ("dlc", "DLC")):
            pdir = vanilla_root / dname
            if not pdir.is_dir():
                continue
            for sub_dir in sorted(pdir.iterdir()):
                if not sub_dir.is_dir():
                    continue
                yield from _walk_dir(lname, sub_dir)
                for zfp in sorted(sub_dir.glob("*.zip")):
                    try:
                        with zipfile.ZipFile(zfp) as zf:
                            for nm in sorted(zf.namelist()):
                                nm_norm = nm.replace("\\", "/")
                                if nm_norm.lower().startswith(sub.lower() + "/") and any(
                                    nm_norm.lower().endswith(ext) for ext in exts
                                ):
                                    yield (
                                        lname,
                                        nm_norm,
                                        zf.read(nm).decode("utf-8-sig", errors="ignore"),
                                    )
                    except zipfile.BadZipFile:
                        pass
    if rel_root.is_dir():
        yield from _walk_dir("REL", rel_root)
    if mod_root.is_dir():
        yield from _walk_dir("MOD", mod_root)


def parse_pdxmeshes(text: str, out_map: dict[str, str]) -> None:
    nc = strip_comments(text)
    i = 0
    while True:
        m = re.search(r"\bpdxmesh\s*=\s*\{", nc[i:])
        if not m:
            break
        open_idx = i + m.end() - 1
        close_idx = find_matching_brace(nc, open_idx)
        if close_idx < 0:
            break
        blk = nc[open_idx + 1 : close_idx]
        i = close_idx + 1
        top = _strip_nested_braces(blk)
        mname = _extract_attr(top, "name")
        mfile = _extract_attr(top, "file")
        if mname and mfile:
            out_map[mname] = mfile


def _parse_attach_block(b_body: str, edef: EntityDef) -> None:
    for k, v in re.findall(r'([A-Za-z0-9_."|/-]+)\s*=\s*("[^"]*"|[A-Za-z0-9_./|-]+)', b_body):
        k_clean = k.strip('"')
        v_clean = v.strip('"')
        if k_clean.lower() != "name":
            edef.attach_nodes.add(k_clean)
            if v_clean:
                edef.attach_targets[k_clean] = v_clean


def _parse_add_attachment_block(b_body: str, edef: EntityDef) -> None:
    nds = _extract_all_attr(b_body, "node") | _extract_all_attr(b_body, "locator")
    ent = _extract_attr(b_body, "entity")
    for nd in nds:
        edef.attach_nodes.add(nd)
        if ent:
            edef.attach_targets[nd] = ent


def parse_entities(layer: str, relpath: str, text: str, out_entities: dict[str, EntityDef]) -> None:
    nc = strip_comments(text)
    i = 0
    while True:
        m = re.search(r"(?<![A-Za-z0-9_])entity\s*=\s*\{", nc[i:])
        if not m:
            break
        open_idx = i + m.end() - 1
        close_idx = find_matching_brace(nc, open_idx)
        if close_idx < 0:
            break
        blk = nc[open_idx + 1 : close_idx]
        i = close_idx + 1

        top = _strip_nested_braces(blk)
        ename = _extract_attr(top, "name")
        if not ename:
            continue
        epdxmesh = _extract_attr(top, "pdxmesh")
        eclone = _extract_attr(top, "clone")

        edef = EntityDef(
            name=ename,
            layer=layer,
            relpath=relpath,
            pdxmesh=epdxmesh,
            clone=eclone,
        )

        j = 0
        while j < len(blk):
            bm = re.search(r"\b(locator|state|attach|add_attachment|event)\s*=\s*\{", blk[j:])
            if not bm:
                break
            kind = bm.group(1)
            b_open = j + bm.end() - 1
            b_close = find_matching_brace(blk, b_open)
            if b_close < 0:
                break
            b_body = blk[b_open + 1 : b_close]
            j = b_close + 1
            if kind == "locator":
                lname = _extract_attr(b_body, "name")
                if lname:
                    edef.virtual_locators.add(lname)
            elif kind == "attach":
                _parse_attach_block(b_body, edef)
            elif kind == "add_attachment":
                _parse_add_attachment_block(b_body, edef)
            elif kind == "event":
                ev_nodes = _extract_all_attr(b_body, "node")
                if ev_nodes:
                    edef.state_nodes.setdefault("__entity_event", set()).update(ev_nodes)
            elif kind == "state":
                state_top = _strip_nested_braces(b_body)
                sname = _extract_attr(state_top, "name") or _extract_attr(b_body, "name") or f"__anon_{b_open}"
                nodes = _extract_all_attr(b_body, "node")
                sj = 0
                while sj < len(b_body):
                    sm = re.search(r"\b(attach|add_attachment)\s*=\s*\{", b_body[sj:])
                    if not sm:
                        break
                    skind = sm.group(1)
                    s_open = sj + sm.end() - 1
                    s_close = find_matching_brace(b_body, s_open)
                    if s_close < 0:
                        break
                    s_body = b_body[s_open + 1 : s_close]
                    sj = s_close + 1
                    if skind == "attach":
                        _parse_attach_block(s_body, edef)
                    elif skind == "add_attachment":
                        _parse_add_attachment_block(s_body, edef)
                edef.state_nodes.setdefault(sname, set()).update(nodes)

        out_entities[ename] = edef


def resolve_entity(
    ename: str, entities: dict[str, EntityDef], seen: set[str] | None = None
) -> tuple[
    str | None,
    set[str],
    dict[str, tuple[set[str], str]],
    dict[str, str],
    dict[str, tuple[str, str]],
    bool,
]:
    """Return (eff_pdxmesh, eff_virtual_locators, eff_states, eff_attach, eff_attach_targets, touches_rel_mod)."""
    if seen is None:
        seen = set()
    if ename in seen or ename not in entities:
        return None, set(), {}, {}, {}, False
    seen.add(ename)
    e = entities[ename]
    if e.clone:
        p_mesh, p_vlocs, p_states, p_attach, p_targets, p_touches = resolve_entity(e.clone, entities, seen)
    else:
        p_mesh, p_vlocs, p_states, p_attach, p_targets, p_touches = None, set(), {}, {}, {}, False

    eff_mesh = e.pdxmesh if e.pdxmesh is not None else p_mesh
    eff_vlocs = set(p_vlocs) | set(e.virtual_locators)
    eff_states = dict(p_states)
    for sname, snodes in e.state_nodes.items():
        eff_states[sname] = (set(snodes), ename)
    eff_attach = dict(p_attach)
    for anode in e.attach_nodes:
        eff_attach[anode] = ename
    eff_attach_targets = dict(p_targets)
    for anode, tgt in e.attach_targets.items():
        eff_attach_targets[anode] = (tgt, ename)
    touches_rel_mod = (e.layer in ("REL", "MOD")) or p_touches
    return eff_mesh, eff_vlocs, eff_states, eff_attach, eff_attach_targets, touches_rel_mod


def run_audit(
    rel_root: pathlib.Path,
    mod_root: pathlib.Path,
    vanilla_root: pathlib.Path | None,
) -> dict:
    vfs = MeshVFS(rel_root, mod_root, vanilla_root)

    mesh_to_file: dict[str, str] = {}
    for _layer, _relp, txt in iter_layer_text_files(rel_root, mod_root, vanilla_root, "gfx", (".gfx", ".asset")):
        if "pdxmesh" in txt:
            parse_pdxmeshes(txt, mesh_to_file)

    entities: dict[str, EntityDef] = {}
    for layer, relp, txt in iter_layer_text_files(rel_root, mod_root, vanilla_root, "gfx", (".asset",)):
        if "entity" in txt:
            parse_entities(layer, relp, txt, entities)

    rel_mod_entities = [e for e in entities.values() if e.layer in ("REL", "MOD")]

    findings_event: list[dict] = []
    findings_attach: list[dict] = []
    findings_attach_target: list[dict] = []
    unresolved_meshes: list[tuple[str, str, str]] = []
    downstream_van_dlc_cloners = 0

    for e in sorted(entities.values(), key=lambda x: (x.layer, x.relpath, x.name)):
        eff_mesh, eff_vlocs, eff_states, eff_attach, eff_attach_targets, touches_rel_mod = resolve_entity(
            e.name, entities
        )
        if not touches_rel_mod:
            continue
        is_rel_mod = e.layer in ("REL", "MOD")
        if not is_rel_mod:
            downstream_van_dlc_cloners += 1

        if is_rel_mod and eff_attach_targets:
            missing_targets: dict[str, dict[str, str]] = {}
            for anode, (tgt_ent, origin) in sorted(eff_attach_targets.items()):
                if tgt_ent not in entities:
                    missing_targets[anode] = {"target": tgt_ent, "origin": origin}
            if missing_targets:
                findings_attach_target.append(
                    {
                        "layer": e.layer,
                        "file": e.relpath,
                        "entity": e.name,
                        "clone": e.clone,
                        "missing_targets": missing_targets,
                    }
                )

        if not eff_mesh:
            continue
        if eff_mesh not in mesh_to_file:
            unresolved_meshes.append((e.relpath, e.name, eff_mesh))
            continue
        m_nodes = vfs.get_nodes(mesh_to_file[eff_mesh])
        if m_nodes is None:
            unresolved_meshes.append((e.relpath, e.name, f"{eff_mesh} -> {mesh_to_file[eff_mesh]} (file missing)"))
            continue
        locs, bones = m_nodes
        valid_nodes = locs | bones | eff_vlocs

        missing_ev: dict[str, list[str]] = collections.defaultdict(list)
        for _sname, (snodes, origin) in eff_states.items():
            for nd in sorted(snodes):
                if nd not in valid_nodes:
                    if origin not in missing_ev[nd]:
                        missing_ev[nd].append(origin)
        if missing_ev:
            findings_event.append(
                {
                    "layer": e.layer,
                    "file": e.relpath,
                    "entity": e.name,
                    "clone": e.clone,
                    "pdxmesh": eff_mesh,
                    "mesh_file": mesh_to_file[eff_mesh],
                    "missing": dict(missing_ev),
                    "mesh_locators": sorted(locs),
                    "mesh_bones_count": len(bones),
                }
            )

        missing_at: dict[str, str] = {}
        for anode, origin in sorted(eff_attach.items()):
            if anode not in valid_nodes:
                missing_at[anode] = origin
        if missing_at:
            findings_attach.append(
                {
                    "layer": e.layer,
                    "file": e.relpath,
                    "entity": e.name,
                    "clone": e.clone,
                    "pdxmesh": eff_mesh,
                    "mesh_file": mesh_to_file[eff_mesh],
                    "missing": missing_at,
                    "mesh_locators": sorted(locs),
                    "mesh_bones_count": len(bones),
                }
            )

    return {
        "total_mesh_files_indexed": len(vfs.index),
        "total_pdxmesh_defs": len(mesh_to_file),
        "total_entities": len(entities),
        "rel_mod_entities": len(rel_mod_entities),
        "downstream_van_dlc_cloners": downstream_van_dlc_cloners,
        "unresolved_meshes": unresolved_meshes,
        "findings_event": findings_event,
        "findings_attach": findings_attach,
        "findings_attach_target": findings_attach_target,
        "entities_meta": {
            k: {"layer": v.layer, "file": v.relpath, "pdxmesh": v.pdxmesh, "clone": v.clone}
            for k, v in entities.items()
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Audit binary .mesh locators/bones against gfx/entities/*.asset.")
    ap.add_argument(
        "--standalone-dir",
        "--rel",
        dest="standalone_dir",
        type=pathlib.Path,
        default=DEFAULT_STANDALONE_DIR,
        help="Path to standalone release mod directory (default: <repo>/release_standalone/ShatteredDawn).",
    )
    ap.add_argument(
        "--mod-dir",
        "--mod",
        dest="mod_dir",
        type=pathlib.Path,
        default=DEFAULT_MOD_DIR,
        help="Path to mod overlay directory (default: <repo>/mod).",
    )
    ap.add_argument(
        "--vanilla-dir",
        "--vanilla",
        dest="vanilla_dir",
        type=pathlib.Path,
        default=_default_vanilla_dir(),
        help="Optional path to base HOI4 installation directory (or set HOI4_VANILLA_DIR).",
    )
    ap.add_argument("--json-out", type=pathlib.Path, default=None, help="Optional JSON output report path.")
    args = ap.parse_args()

    res = run_audit(args.standalone_dir, args.mod_dir, args.vanilla_dir)
    print(
        f"Indexed: mesh_files={res['total_mesh_files_indexed']}, "
        f"pdxmesh_defs={res['total_pdxmesh_defs']}, "
        f"all_entities={res['total_entities']}, "
        f"rel_mod_entities={res['rel_mod_entities']}, "
        f"downstream_van_dlc_cloners={res['downstream_van_dlc_cloners']}"
    )
    print(f"Unresolved meshes (REL/MOD+cloners): {len(res['unresolved_meshes'])}")
    print(f"Entities with MISSING EVENT node= references: {len(res['findings_event'])}")
    print(f"Entities with MISSING ATTACH node references: {len(res['findings_attach'])}")
    print(f"Entities with MISSING ATTACH target entities: {len(res['findings_attach_target'])}")

    by_file = collections.Counter(f["file"] for f in res["findings_event"])
    print("\n--- Missing EVENT node= by file ---")
    for fn, cnt in by_file.most_common():
        print(f"  {cnt:4d}  {fn}")

    def _cat(relp: str) -> str:
        low = relp.lower()
        if "aircraft" in low or "plane" in low:
            return "aircraft"
        if "armor" in low or "tank" in low:
            return "tanks/armor"
        if "ship" in low or "naval" in low or "sub" in low:
            return "ships"
        if "vehicle" in low or "motor" in low or "mech" in low or "train" in low or "truck" in low:
            return "vehicles"
        if "infantry" in low or "cavalry" in low or "artillery" in low or "special" in low:
            return "infantry/artillery"
        if "building" in low or "landmark" in low:
            return "buildings"
        return "other"

    by_cat_total = collections.Counter(
        _cat(m["file"]) for m in res["entities_meta"].values() if m["layer"] in ("REL", "MOD")
    )
    by_cat_bad = collections.Counter(_cat(f["file"]) for f in res["findings_event"])
    print("\n--- Audited REL/MOD entities by category ---")
    for cat in sorted(by_cat_total):
        print(f"  {cat:20s}: audited={by_cat_total[cat]:4d}, broken_event_nodes={by_cat_bad[cat]:3d}")

    print("\n--- Detailed Missing EVENT node= findings ---")
    for f in res["findings_event"]:
        miss_str = ", ".join(f"{nd} (from {','.join(origs)})" for nd, origs in sorted(f["missing"].items()))
        print(
            f"  [{f['layer']}] {f['file']} | {f['entity']} (clone={f['clone']}) | "
            f"mesh={f['pdxmesh']} | MISSING=[{miss_str}] | HAS_LOC={f['mesh_locators']}"
        )

    if res["findings_attach"]:
        print("\n--- Detailed Missing ATTACH node findings ---")
        for f in res["findings_attach"]:
            miss_str = ", ".join(f"{nd} (from {orig})" for nd, orig in sorted(f["missing"].items()))
            print(
                f"  [{f['layer']}] {f['file']} | {f['entity']} (clone={f['clone']}) | "
                f"mesh={f['pdxmesh']} | MISSING_ATTACH=[{miss_str}] | HAS_LOC={f['mesh_locators']}"
            )

    if res["findings_attach_target"]:
        print("\n--- Detailed Missing ATTACH target entity findings ---")
        for f in res["findings_attach_target"]:
            miss_str = ", ".join(
                f"{nd}->{info['target']} (from {info['origin']})" for nd, info in sorted(f["missing_targets"].items())
            )
            print(f"  [{f['layer']}] {f['file']} | {f['entity']} (clone={f['clone']}) | MISSING_TARGETS=[{miss_str}]")

    if args.json_out:
        args.json_out.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"\nWrote JSON report to {args.json_out}")

    return (
        0
        if not res["findings_event"]
        and not res["findings_attach"]
        and not res["findings_attach_target"]
        and not res["unresolved_meshes"]
        else 1
    )


if __name__ == "__main__":
    raise SystemExit(main())
