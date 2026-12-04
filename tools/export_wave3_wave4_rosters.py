"""Export Wave 3 offline art roster & Wave 4 key portraits roster (strictly read-only on mod/standalone)."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
MOD = ROOT / "mod"
STANDALONE = ROOT / "release_standalone" / "ShatteredDawn"
WORK = ROOT / "work" / "visual_redo_20261204"
ROSTERS = WORK / "rosters"

IMG_EXTS = {".png", ".dds", ".tga"}
KEY_PORTRAIT_TAGS = {
    "CHI", "PRC", "NEA", "NAJ", "MAN", "GSU", "SHX", "GXC", "YUN", "XSM", "SIK",
    "GER", "SOV", "JAP", "USA", "ENG", "FRA", "ITA",
}


def probe(fp: Path) -> tuple[int, int, str]:
    try:
        with Image.open(fp) as im:
            return im.size[0], im.size[1], im.mode
    except Exception:
        return 0, 0, "NON_PIL_OR_DX10"


def main() -> int:
    ROSTERS.mkdir(parents=True, exist_ok=True)
    approved_l: set[str] = set()
    ap_file = WORK / "qa" / "approved.json"
    if ap_file.is_file():
        obj = json.loads(ap_file.read_text(encoding="utf-8"))
        for it in obj.get("approved", []):
            p = it["path"] if isinstance(it, dict) else str(it)
            approved_l.add(p.replace("\\", "/").lstrip("/").lower())

    tc_l: set[str] = set()
    tc_file = ROSTERS / "transparencecheck_textures.json"
    if tc_file.is_file():
        tc_l = {k.lower() for k in json.loads(tc_file.read_text(encoding="utf-8")).get("textures", {}).keys()}

    # Wave 3 offline art categories
    wave3_specs: list[tuple[str, Path, bool]] = [
        ("3a_bop", STANDALONE / "gfx/interface/bop", True),
        ("3a_autonomy", STANDALONE / "gfx/interface/autonomy", True),
        ("3b_counters", STANDALONE / "gfx/interface/counters", True),
        ("3b_maparrows", STANDALONE / "gfx/maparrows", True),
        ("3b_cities", STANDALONE / "gfx/cities", True),
        ("3c_dhge_superevents", STANDALONE / "gfx/interface/DHGE_superevents", True),
        ("3c_dh_superevents", STANDALONE / "gfx/interface/super_events", True),
        ("3c_dhge_events", MOD / "gfx/event_pictures", False),
        ("3c_loadingscreens", STANDALONE / "gfx/loadingscreens", True),
    ]

    w3_rows: list[list[object]] = []
    seen_w3: set[str] = set()
    counts_w3: dict[str, int] = {}

    for batch, folder, is_standalone in wave3_specs:
        if not folder.is_dir():
            continue
        base = STANDALONE if is_standalone else MOD
        for fp in sorted(folder.rglob("*")):
            if not fp.is_file() or fp.suffix.lower() not in IMG_EXTS:
                continue
            rel = fp.relative_to(base).as_posix()
            rel_l = rel.lower()
            if rel_l in seen_w3:
                continue
            seen_w3.add(rel_l)
            w, h, mode = probe(fp)
            counts_w3[batch] = counts_w3.get(batch, 0) + 1
            w3_rows.append([
                batch, rel, fp.suffix.lower(), fp.stat().st_size,
                w, h, mode, int(rel_l in tc_l), int(rel_l in approved_l),
            ])

    # Also include onmap_victorypoints_strip.dds in 3b_vp
    vp_fp = STANDALONE / "gfx/interface/onmap_victorypoints_strip.dds"
    if vp_fp.is_file():
        rel = "gfx/interface/onmap_victorypoints_strip.dds"
        w, h, mode = probe(vp_fp)
        counts_w3["3b_vp"] = 1
        w3_rows.append(["3b_vp", rel, ".dds", vp_fp.stat().st_size, w, h, mode, int(rel.lower() in tc_l), int(rel.lower() in approved_l)])

    out_w3 = ROSTERS / "wave3_offline_art_roster.tsv"
    with out_w3.open("w", encoding="utf-8-sig", newline="") as f:
        wr = csv.writer(f, delimiter="\t")
        wr.writerow(["batch", "vfs_path", "ext", "bytes", "width", "height", "mode", "is_transparencecheck", "already_approved"])
        wr.writerows(w3_rows)

    # Wave 4 key portraits (China line + major powers)
    w4_rows: list[list[object]] = []
    by_tag: dict[str, int] = {}
    leaders_dir = STANDALONE / "gfx/leaders"
    if leaders_dir.is_dir():
        for tag_dir in sorted(leaders_dir.iterdir()):
            if not tag_dir.is_dir():
                continue
            tag = tag_dir.name.upper()
            if tag not in KEY_PORTRAIT_TAGS:
                continue
            for fp in sorted(tag_dir.rglob("*")):
                if not fp.is_file() or fp.suffix.lower() not in IMG_EXTS:
                    continue
                rel = fp.relative_to(STANDALONE).as_posix()
                w, h, mode = probe(fp)
                by_tag[tag] = by_tag.get(tag, 0) + 1
                w4_rows.append([tag, rel, fp.suffix.lower(), fp.stat().st_size, w, h, mode, int(rel.lower() in approved_l)])

    out_w4 = ROSTERS / "wave4_key_portraits_roster.tsv"
    with out_w4.open("w", encoding="utf-8-sig", newline="") as f:
        wr = csv.writer(f, delimiter="\t")
        wr.writerow(["tag", "vfs_path", "ext", "bytes", "width", "height", "mode", "already_approved"])
        wr.writerows(w4_rows)

    print(f"[export_wave3_wave4_rosters] wave3_total={len(w3_rows)} breakdown={counts_w3}")
    print(f"[export_wave3_wave4_rosters] wave4_key_portraits={len(w4_rows)} tags={by_tag}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
