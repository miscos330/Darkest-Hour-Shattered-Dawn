"""Read-only overlay validator & integrator for Shattered Dawn Full Visual Overhaul.

Mirrors the TW3K redo_20261203 contract:
  - Claude works exclusively in work/visual_redo_20261204/pack_root/ and approves
    verified VFS paths in work/visual_redo_20261204/qa/approved.json.
  - --verify-only validates pack_root/ (or approved entries) against all HOI4 1.20
    hard engine guardrails without touching mod/ or release_standalone/.
  - --apply copies ONLY approved.json entries into mod/ (recording a full rollback
    backup first), auto-generates _shine .gfx declarations for new focus icons in
    mod/interface/DHGE_visual_goals_shine.gfx, and reports any new paths that must
    be registered in tools/check_mod.py ALLOWED_COLLISION_PATHS.

Usage:
  python -X utf8 tools/integrate_visual_redo.py --verify-only [--all-pack-root]
  python -X utf8 tools/integrate_visual_redo.py --dry-run
  python -X utf8 tools/integrate_visual_redo.py --apply
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import struct
import sys
from pathlib import Path

from PIL import Image

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent
MOD = ROOT / "mod"
STANDALONE = ROOT / "release_standalone" / "ShatteredDawn"
import sys as _sys
if str(Path(__file__).resolve().parent) not in _sys.path:
    _sys.path.insert(0, str(Path(__file__).resolve().parent))
from _paths import DEFAULT_GAME_DIR as VANILLA  # noqa: E402
WORK = ROOT / "work" / "visual_redo_20261204"
PACK_ROOT = WORK / "pack_root"
ALLOWLIST_FILE = SCRIPT_DIR / "visual_redo_allowlist.txt"

if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from check_mod import ALLOWED_COLLISION_PATHS  # noqa: E402
from ci_public_lint import FORBIDDEN_PUBLIC_RE  # noqa: E402
from pdx_parser import check_brace_balance  # noqa: E402

WIDGET_NAME_RE = re.compile(r'\bname\s*=\s*"([^"]+)"')
SPRITE_NAME_RE = re.compile(r'\bname\s*=\s*"([^"]+)"', re.I)


def sha256_file(fp: Path) -> str:
    h = hashlib.sha256()
    with fp.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_dds_header(fp: Path) -> dict[str, int | str] | None:
    data = fp.read_bytes()
    if len(data) < 128 or data[:4] != b"DDS ":
        return None
    flags, height, width, _pitch, _depth, mip_count = struct.unpack_from("<6I", data, 8)
    pf_flags = struct.unpack_from("<I", data, 80)[0]
    fourcc = data[84:88].decode("ascii", errors="replace").rstrip("\x00")
    caps, caps2 = struct.unpack_from("<2I", data, 108)
    return {
        "flags": flags,
        "width": width,
        "height": height,
        "mip_count": mip_count,
        "pf_flags": pf_flags,
        "fourcc": fourcc,
        "caps": caps,
        "caps2": caps2,
    }


def load_rosters() -> tuple[set[str], dict[str, set[str]]]:
    transp_set: set[str] = set()
    tpath = WORK / "rosters" / "transparencecheck_textures.json"
    if tpath.is_file():
        obj = json.loads(tpath.read_text(encoding="utf-8"))
        transp_set = {k.lower() for k in obj.get("textures", {}).keys()}

    gui_widgets: dict[str, set[str]] = {}
    gpath = WORK / "rosters" / "gui_hardcoded_widgets.json"
    if gpath.is_file():
        raw = json.loads(gpath.read_text(encoding="utf-8"))
        gui_widgets = {k.lower(): set(v) for k, v in raw.items()}
    return transp_set, gui_widgets


def load_approved_entries() -> list[tuple[str, str]]:
    """Return list of (normalized_rel_path, expected_sha256_lower_or_empty)."""
    ap = WORK / "qa" / "approved.json"
    if not ap.is_file():
        return []
    obj = json.loads(ap.read_text(encoding="utf-8"))
    out: list[tuple[str, str]] = []
    for item in obj.get("approved", []):
        if isinstance(item, dict):
            p = str(item.get("path", ""))
            sha = str(item.get("sha256", "")).strip().lower()
        else:
            p = str(item)
            sha = ""
        p = p.replace("\\", "/").lstrip("/")
        if p and p != "descriptor.mod":
            out.append((p, sha))
    return out


def load_approved_paths() -> list[str]:
    return [p for p, _ in load_approved_entries()]


def collect_pack_root_paths() -> list[str]:
    if not PACK_ROOT.is_dir():
        return []
    out: list[str] = []
    for fp in sorted(PACK_ROOT.rglob("*")):
        if fp.is_file():
            rel = fp.relative_to(PACK_ROOT).as_posix()
            if rel != "descriptor.mod":
                out.append(rel)
    return out


def validate_paths(entries: list[tuple[str, str]]) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    transp_set, gui_widgets = load_rosters()

    for rel, expected_sha in entries:
        rel_l = rel.lower()
        fp = PACK_ROOT / rel
        if not fp.is_file():
            errors.append(f"[missing] approved path not found in pack_root: {rel}")
            continue
        if expected_sha:
            actual_sha = sha256_file(fp)
            if actual_sha != expected_sha:
                errors.append(f"[sha256-mismatch] {rel}: pack_root={actual_sha[:12]} != approved.json={expected_sha[:12]}")
                continue

        ext = fp.suffix.lower()
        if ext in {".gui", ".gfx", ".txt"}:
            raw = fp.read_bytes()
            if ext in {".gui", ".gfx"} and raw.startswith(b"\xef\xbb\xbf"):
                errors.append(f"[bom] {rel}: .gui/.gfx must be UTF-8 without BOM")
            txt = raw.decode("utf-8-sig", errors="replace")
            ok, b_errs = check_brace_balance(txt)
            if not ok:
                errors.append(f"[brace] {rel}: {b_errs[0]}")
            bm = FORBIDDEN_PUBLIC_RE.search(txt)
            if bm:
                errors.append(f"[public-lint] {rel}: forbidden token '{bm.group(0)}'")
            if ext == ".gui" and rel_l in gui_widgets:
                cur_names = set(WIDGET_NAME_RE.findall(re.sub(r"#[^\n]*", "", txt)))
                missing_w = sorted(gui_widgets[rel_l] - cur_names)
                if missing_w:
                    errors.append(
                        f"[gui-widget-deleted] {rel}: {len(missing_w)} baseline widget name(s) removed "
                        f"(move off-screen x=-9999 instead of deleting!): {missing_w[:8]}"
                    )

        elif ext == ".dds":
            hdr = parse_dds_header(fp)
            if hdr is None:
                errors.append(f"[dds-invalid] {rel}: invalid DDS magic/header")
                continue
            fourcc = str(hdr["fourcc"])
            if rel_l.startswith("gfx/fonts/") and fourcc in {"DXT1", "DXT3", "DXT5", "DX10"}:
                errors.append(f"[font-compressed] {rel}: font DDS MUST stay lossless uncompressed (got {fourcc})")
            if rel_l in transp_set and fourcc in {"DXT1", "DXT5"}:
                errors.append(f"[transparencecheck] {rel}: forbidden {fourcc} on transparencecheck=yes texture (use PNG or A8R8G8B8 DDS)")
            if rel_l == "map/terrain/reflection.dds" and (int(hdr["caps2"]) & 0xFE00) != 0xFE00:
                errors.append(f"[cubemap] {rel}: reflection.dds must be 6-face cubemap (caps2=0xfe00)")
            if rel_l == "map/terrain/fow_rgb_waterspec_a.dds" and int(hdr["mip_count"]) < 8:
                errors.append(f"[mipmaps] {rel}: fow_rgb_waterspec_a.dds requires full mip chain (>=8 mips, got {hdr['mip_count']})")

        elif ext == ".png":
            try:
                with Image.open(fp) as im:
                    im.load()
                    if rel_l.startswith("gfx/interface/goals/") and im.mode != "RGBA":
                        warnings.append(f"[alpha] {rel}: focus icon is {im.mode}, expected RGBA")
                    if rel_l.startswith("gfx/interface/ideas/") and im.mode != "RGBA":
                        warnings.append(f"[alpha] {rel}: idea/BUFF icon is {im.mode}, expected RGBA")
            except Exception as exc:
                errors.append(f"[png-invalid] {rel}: {exc}")

    return errors, warnings


def generate_goal_shines(applied_paths: list[str], dry_run: bool) -> int:
    """Auto-generate _shine sprite entries only for genuinely new goal sprites absent from Vanilla/Standalone/Mod."""
    existing_sprites_l: set[str] = set()
    existing_tex_l: set[str] = set()
    tex_re = re.compile(r'\btexturefile\s*=\s*"([^"]+)"', re.I)
    for base in (VANILLA / "interface", STANDALONE / "interface", MOD / "interface"):
        if not base.is_dir():
            continue
        for fp in base.rglob("*.gfx"):
            txt = fp.read_text(encoding="utf-8-sig", errors="ignore")
            for nm in SPRITE_NAME_RE.findall(txt):
                existing_sprites_l.add(nm.lower())
            for tx in tex_re.findall(txt):
                existing_tex_l.add(tx.replace("\\", "/").lstrip("/").lower())

    blocks: list[str] = []
    for rel in sorted(applied_paths):
        rel_l = rel.lower()
        if not rel_l.startswith("gfx/interface/goals/"):
            continue
        if Path(rel).suffix.lower() not in {".png", ".dds", ".tga"}:
            continue
        # 1:1 in-place texture override whose texturefile is already declared in existing .gfx needs no duplicate sprite!
        if rel_l in existing_tex_l:
            continue
        stem = Path(rel).stem
        base_sprite = stem if stem.startswith("GFX_") else f"GFX_{stem}"
        shine_sprite = f"{base_sprite}_shine"
        if base_sprite.lower() not in existing_sprites_l:
            blocks.append(
                f'\tSpriteType = {{\n'
                f'\t\tname = "{base_sprite}"\n'
                f'\t\ttexturefile = "{rel}"\n'
                f'\t}}\n'
            )
        if shine_sprite.lower() not in existing_sprites_l:
            blocks.append(
                f'\tSpriteType = {{\n'
                f'\t\tname = "{shine_sprite}"\n'
                f'\t\ttexturefile = "{rel}"\n'
                f'\t\teffectFile = "gfx/FX/buttonstate.lua"\n'
                f'\t\tanimation = {{\n'
                f'\t\t\tanimationmaskfile = "{rel}"\n'
                f'\t\t\tanimationtexturefile = "gfx/interface/goals/shine_overlay.dds"\n'
                f'\t\t\tanimationrotation = -90.0\n'
                f'\t\t\tanimationlooping = no\n'
                f'\t\t\tanimationtime = 0.75\n'
                f'\t\t\tanimationdelay = 0\n'
                f'\t\t\tanimationblendmode = "add"\n'
                f'\t\t\tanimationtype = "scrolling"\n'
                f'\t\t\tanimationrotationoffset = {{ x = 0.0 y = 0.0 }}\n'
                f'\t\t\tanimationtexturescale = {{ x = 1.0 y = 1.0 }}\n'
                f'\t\t}}\n'
                f'\t\tlegacy_lazy_load = no\n'
                f'\t}}\n'
            )

    if blocks and not dry_run:
        out_gfx = MOD / "interface" / "DHGE_visual_goals_shine.gfx"
        out_gfx.write_text(
            "spriteTypes = {\n" + "".join(blocks) + "}\n",
            encoding="utf-8",
        )
    return len(blocks)


def main() -> int:
    ap = argparse.ArgumentParser(description="Validate and integrate Claude's approved visual overhaul assets into mod/.")
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--verify-only", action="store_true", help="Validate without modifying mod/.")
    mode.add_argument("--dry-run", action="store_true", help="Validate approved.json and preview integration plan.")
    mode.add_argument("--apply", action="store_true", help="Copy approved.json entries into mod/ with rollback backup.")
    ap.add_argument("--all-pack-root", action="store_true", help="With --verify-only, scan all files in pack_root/ instead of only approved.json.")
    args = ap.parse_args()

    if args.verify_only and args.all_pack_root:
        approved_map = dict(load_approved_entries())
        entries = [(p, approved_map.get(p, "")) for p in collect_pack_root_paths()]
    else:
        entries = load_approved_entries()
    rel_paths = [p for p, _ in entries]
    errors, warnings = validate_paths(entries)

    for w in warnings:
        print(f"WARN  {w}")
    for e in errors:
        print(f"ERROR {e}")

    if errors:
        print(f"[integrate_visual_redo] FAIL: checked={len(rel_paths)}, errors={len(errors)}, warnings={len(warnings)}")
        return 1

    # Detect non-DHGE approved paths for ALLOWED_COLLISION_PATHS sync
    all_allowlist_entries: list[str] = sorted({
        rel.lower()
        for rel in rel_paths
        if not Path(rel).name.lower().startswith("dhge_")
    })
    new_collisions: list[str] = [
        rel_l for rel_l in all_allowlist_entries
        if rel_l not in ALLOWED_COLLISION_PATHS
    ]

    if args.verify_only or args.dry_run:
        shine_cnt = generate_goal_shines(rel_paths, dry_run=True)
        print(
            f"[integrate_visual_redo] PASS ({'verify-only' if args.verify_only else 'dry-run'}): "
            f"checked={len(rel_paths)}, warnings={len(warnings)}, auto_goal_sprites={shine_cnt}, "
            f"allowlist_total={len(all_allowlist_entries)}, new_collision_allowlist_needed={len(new_collisions)}"
        )
        return 0

    # --apply: record rollback snapshot before touching mod/
    rollback_dir = WORK / "qa" / "last_apply_backup"
    if rollback_dir.exists():
        shutil.rmtree(rollback_dir)
    rollback_dir.mkdir(parents=True, exist_ok=True)
    rollback_records: list[dict[str, str | bool]] = []
    post_mismatch: list[str] = []

    for rel, expected_sha in entries:
        src = PACK_ROOT / rel
        dst = MOD / rel
        existed = dst.is_file()
        prev_sha = ""
        if existed:
            prev_sha = sha256_file(dst)
            bkp = rollback_dir / rel
            bkp.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(dst, bkp)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        new_sha = sha256_file(dst)
        want_sha = expected_sha or sha256_file(src)
        if new_sha != want_sha:
            post_mismatch.append(f"{rel}: dst={new_sha[:12]} != expected={want_sha[:12]}")
        rollback_records.append({
            "path": rel,
            "existed_before": existed,
            "prev_sha256": prev_sha,
            "new_sha256": new_sha,
        })

    if post_mismatch:
        print(f"[integrate_visual_redo] FAIL: {len(post_mismatch)} post-copy SHA-256 mismatches: {post_mismatch[:5]}")
        return 1

    # Sync external visual redo allowlist loaded by tools/check_mod.py
    ALLOWLIST_FILE.write_text(
        "# Auto-generated by tools/integrate_visual_redo.py --apply from work/visual_redo_20261204/qa/approved.json\n"
        + "\n".join(all_allowlist_entries)
        + ("\n" if all_allowlist_entries else ""),
        encoding="utf-8",
    )

    shine_cnt = generate_goal_shines(rel_paths, dry_run=False)
    (WORK / "qa" / "last_apply_rollback.json").write_text(
        json.dumps({"applied_count": len(rollback_records), "files": rollback_records}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        f"[integrate_visual_redo] APPLIED: files={len(rollback_records)}, sha256_verified={len(rollback_records)}, "
        f"auto_goal_sprites={shine_cnt}, allowlist_written={len(all_allowlist_entries)} ({ALLOWLIST_FILE.name})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
