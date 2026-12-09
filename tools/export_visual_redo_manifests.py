"""Read-only visual asset roster & guardrail exporter for Shattered Dawn Full Visual Overhaul.

Scans mod/ and release_standalone/ShatteredDawn/ strictly READ-ONLY (never mutates
mod/, release_standalone/, or _cold_backup/) and initializes the isolated Claude visual
workspace at work/visual_redo_20261204/ with:
  - rosters/focus_icons_all.tsv        (all unique focus icons in mod/, ranked by refs + CN titles)
  - rosters/idea_icons_all.tsv         (all unique idea/BUFF icons in mod/, ranked by refs + CN titles)
  - rosters/decision_icons_all.tsv     (all unique decision & category icons/banners in mod/)
  - rosters/transparencecheck_textures.json  (exact lossless-required texture list)
  - rosters/gui_hardcoded_widgets.json (core .gui widget name baseline to prevent CTD deletions)
  - pack_root/descriptor.mod           (thin zero-replace_path overlay descriptor for live testing)
  - qa/approved.json & manifest.json   (empty initial schemas if not yet created)

Usage:
  python -X utf8 tools/export_visual_redo_manifests.py
"""

from __future__ import annotations

import collections
import csv
import json
import re
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
MOD = ROOT / "mod"
STANDALONE = ROOT / "release_standalone" / "ShatteredDawn"
import sys as _sys
if str(Path(__file__).resolve().parent) not in _sys.path:
    _sys.path.insert(0, str(Path(__file__).resolve().parent))
from _paths import DEFAULT_GAME_DIR as VANILLA  # noqa: E402
WORK = ROOT / "work" / "visual_redo_20261204"

SPRITE_BLOCK_RE = re.compile(
    r"(?:spriteType|corneredTileSpriteType|frameAnimatedSpriteType|progressbartype|maskedShieldType)\s*=\s*\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}",
    re.I | re.S,
)
NAME_RE = re.compile(r'\bname\s*=\s*"([^"]+)"', re.I)
TEX_RE = re.compile(r'\b(?:texturefile|textureFile1|textureFile2)\s*=\s*"([^"]+)"', re.I)
TRANSP_RE = re.compile(r"\btransparencecheck\s*=\s*yes\b", re.I)
LOC_LINE_RE = re.compile(r'^\s*([A-Za-z0-9_.\-]+):\d*\s*"((?:[^"\\]|\\.)*)"')


def load_cn_loc() -> dict[str, str]:
    loc: dict[str, str] = {}
    for base in (STANDALONE / "localisation", MOD / "localisation"):
        if not base.is_dir():
            continue
        for fp in sorted(base.rglob("*_l_simp_chinese.yml")):
            try:
                txt = fp.read_text(encoding="utf-8-sig", errors="ignore")
            except OSError:
                continue
            for ln in txt.splitlines():
                m = LOC_LINE_RE.match(ln)
                if m:
                    loc[m.group(1)] = m.group(2)
    return loc


def scan_gfx_sprites() -> tuple[dict[str, str], dict[str, list[str]]]:
    """Return (sprite_name -> normalized vfs texturefile, transparencecheck_tex -> [sprite_names])."""
    sprite_to_tex: dict[str, str] = {}
    transp_tex: dict[str, list[str]] = collections.defaultdict(list)
    # Load Vanilla first, then Standalone overrides (matches real HOI4 VFS precedence)
    for base in (VANILLA, STANDALONE):
        if not (base / "interface").is_dir():
            continue
        for fp in sorted((base / "interface").rglob("*.gfx")):
            txt = fp.read_text(encoding="utf-8-sig", errors="ignore")
            txt = re.sub(r"#[^\n]*", "", txt)
            for m in SPRITE_BLOCK_RE.finditer(txt):
                body = m.group(1)
                nm = NAME_RE.search(body)
                texs = TEX_RE.findall(body)
                if not nm or not texs:
                    continue
                sname = nm.group(1)
                norm_tex = texs[0].replace("\\", "/").lstrip("/")
                sprite_to_tex[sname] = norm_tex
                if TRANSP_RE.search(body):
                    for t in texs:
                        nt = t.replace("\\", "/").lstrip("/").lower()
                        if sname not in transp_tex[nt]:
                            transp_tex[nt].append(sname)
    return sprite_to_tex, dict(sorted(transp_tex.items()))


def probe_image(vfs_path: str) -> tuple[bool, int, int, str]:
    if not vfs_path:
        return False, 0, 0, ""
    fp = STANDALONE / vfs_path
    if not fp.is_file():
        fp = VANILLA / vfs_path
    if not fp.is_file():
        return False, 0, 0, ""
    try:
        with Image.open(fp) as im:
            return True, im.size[0], im.size[1], im.mode
    except Exception:
        return True, 0, 0, "UNREADABLE_PIL"


def export_focus_icons(sprite_to_tex: dict[str, str], cn_loc: dict[str, str], out_tsv: Path) -> int:
    counts: collections.Counter[str] = collections.Counter()
    files_by_icon: dict[str, collections.Counter[str]] = collections.defaultdict(collections.Counter)
    sample_focuses: dict[str, list[str]] = collections.defaultdict(list)

    focus_id_re = re.compile(r"(?m)^\s*id\s*=\s*([A-Za-z0-9_]+)")
    icon_re = re.compile(r"(?m)^\s*icon\s*=\s*([A-Za-z0-9_]+)")

    for fp in sorted((MOD / "common" / "national_focus").glob("*.txt")):
        txt = re.sub(r"#[^\n]*", "", fp.read_text(encoding="utf-8-sig", errors="ignore"))
        cur_fid = ""
        for ln in txt.splitlines():
            m_id = focus_id_re.match(ln)
            if m_id:
                cur_fid = m_id.group(1)
                continue
            m_ic = icon_re.match(ln)
            if m_ic:
                ic = m_ic.group(1)
                counts[ic] += 1
                files_by_icon[ic][fp.stem] += 1
                if cur_fid and len(sample_focuses[ic]) < 4 and cur_fid not in sample_focuses[ic]:
                    sample_focuses[ic].append(cur_fid)

    out_tsv.parent.mkdir(parents=True, exist_ok=True)
    with out_tsv.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow([
            "rank", "sprite_name", "ref_count", "resolved_vfs_path", "exists",
            "width", "height", "mode", "top_focus_files", "sample_focus_ids", "sample_cn_titles",
        ])
        for rank, (sprite, cnt) in enumerate(counts.most_common(), 1):
            vfs = sprite_to_tex.get(sprite, "")
            exists, iw, ih, mode = probe_image(vfs)
            top_files = ",".join(f"{k}({v})" for k, v in files_by_icon[sprite].most_common(4))
            fids = sample_focuses[sprite]
            cn_titles = " | ".join(cn_loc.get(fid, "") for fid in fids if cn_loc.get(fid))
            w.writerow([rank, sprite, cnt, vfs, int(exists), iw, ih, mode, top_files, ",".join(fids), cn_titles])
    return len(counts)


def export_idea_icons(sprite_to_tex: dict[str, str], cn_loc: dict[str, str], out_tsv: Path) -> int:
    counts: collections.Counter[str] = collections.Counter()
    files_by_pic: dict[str, collections.Counter[str]] = collections.defaultdict(collections.Counter)
    sample_ideas: dict[str, list[str]] = collections.defaultdict(list)

    mod_custom_ideas = {p.stem.lower() for p in (MOD / "gfx" / "interface" / "ideas").rglob("*") if p.is_file()}
    pic_re = re.compile(r"(?m)^\s*picture\s*=\s*([A-Za-z0-9_]+)")
    blk_re = re.compile(r"^\t\t([A-Za-z0-9_]+)\s*=\s*\{")

    for fp in sorted((MOD / "common" / "ideas").glob("*.txt")):
        txt = re.sub(r"#[^\n]*", "", fp.read_text(encoding="utf-8-sig", errors="ignore"))
        cur_idea = ""
        for ln in txt.splitlines():
            m_b = blk_re.match(ln)
            if m_b and m_b.group(1) not in {"allowed", "allowed_civil_war", "modifier", "targeted_modifier", "equipment_bonus", "research_bonus", "rule", "on_add", "on_remove", "cancel", "available", "visible"}:
                cur_idea = m_b.group(1)
            m_p = pic_re.match(ln)
            if m_p:
                pic = m_p.group(1)
                counts[pic] += 1
                files_by_pic[pic][fp.stem] += 1
                if cur_idea and len(sample_ideas[pic]) < 4 and cur_idea not in sample_ideas[pic]:
                    sample_ideas[pic].append(cur_idea)

    out_tsv.parent.mkdir(parents=True, exist_ok=True)
    with out_tsv.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow([
            "rank", "picture_key", "sprite_name", "ref_count", "bucket",
            "resolved_vfs_path", "exists", "width", "height", "mode",
            "top_idea_files", "sample_idea_ids", "sample_cn_titles",
        ])
        for rank, (pic, cnt) in enumerate(counts.most_common(), 1):
            sprite = pic if pic.startswith("GFX_") else f"GFX_idea_{pic}"
            vfs = sprite_to_tex.get(sprite, "")
            if not vfs and not pic.startswith("GFX_"):
                vfs = sprite_to_tex.get(f"GFX_{pic}", "")
            exists, iw, ih, mode = probe_image(vfs)
            bucket = "DHGE_custom" if (pic.lower().startswith("dhge_") or pic.lower() in mod_custom_ideas) else "DH_or_Vanilla"
            top_files = ",".join(f"{k}({v})" for k, v in files_by_pic[pic].most_common(4))
            iids = sample_ideas[pic]
            cn_titles = " | ".join(cn_loc.get(iid, "") for iid in iids if cn_loc.get(iid))
            w.writerow([rank, pic, sprite, cnt, bucket, vfs, int(exists), iw, ih, mode, top_files, ",".join(iids), cn_titles])
    return len(counts)


def export_decision_icons(sprite_to_tex: dict[str, str], out_tsv: Path) -> int:
    counts: collections.Counter[tuple[str, str]] = collections.Counter()
    icon_re = re.compile(r"(?m)^\s*icon\s*=\s*([A-Za-z0-9_]+)")
    pic_re = re.compile(r"(?m)^\s*picture\s*=\s*([A-Za-z0-9_]+)")
    for fp in sorted((MOD / "common" / "decisions").rglob("*.txt")):
        txt = re.sub(r"#[^\n]*", "", fp.read_text(encoding="utf-8-sig", errors="ignore"))
        is_cat = fp.parent.name.lower() == "categories"
        for m in icon_re.findall(txt):
            counts[("category_icon" if is_cat else "decision_icon", m)] += 1
        for m in pic_re.findall(txt):
            counts[("category_picture" if is_cat else "decision_picture", m)] += 1

    out_tsv.parent.mkdir(parents=True, exist_ok=True)
    with out_tsv.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow(["rank", "kind", "key", "sprite_name", "ref_count", "resolved_vfs_path", "exists", "width", "height", "mode"])
        for rank, ((kind, key), cnt) in enumerate(counts.most_common(), 1):
            if kind == "decision_icon":
                sprite = key if key.startswith("GFX_") else f"GFX_decision_{key}"
            elif kind == "category_icon":
                sprite = key if key.startswith("GFX_") else f"GFX_decision_category_{key}"
            else:
                sprite = key if key.startswith("GFX_") else f"GFX_{key}"
            vfs = sprite_to_tex.get(sprite, "")
            if not vfs:
                vfs = sprite_to_tex.get(f"GFX_decision_{key}", "") or sprite_to_tex.get(key, "")
            exists, iw, ih, mode = probe_image(vfs)
            w.writerow([rank, kind, key, sprite, cnt, vfs, int(exists), iw, ih, mode])
    return len(counts)


def export_gui_widget_baseline(out_json: Path) -> int:
    """Record every widget name per .gui file in standalone so core engine bindings are never deleted."""
    widget_re = re.compile(r'\bname\s*=\s*"([^"]+)"')
    data: dict[str, list[str]] = {}
    gui_dir = STANDALONE / "interface"
    if gui_dir.is_dir():
        for fp in sorted(gui_dir.glob("*.gui")):
            txt = re.sub(r"#[^\n]*", "", fp.read_text(encoding="utf-8-sig", errors="ignore"))
            names = sorted(set(widget_re.findall(txt)))
            data[f"interface/{fp.name}"] = names
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return len(data)


def init_workspace_skeleton() -> None:
    for sub in [
        "raw/style_a", "raw/style_b", "raw/ui", "raw/map", "raw/goals",
        "raw/ideas", "raw/decisions", "raw/tech", "raw/scenes", "raw/portraits",
        "refs", "tools", "logs", "rosters",
        "qa/sheets", "qa/screenshots",
        "pack_root/interface", "pack_root/gfx/interface",
    ]:
        (WORK / sub).mkdir(parents=True, exist_ok=True)

    desc = WORK / "pack_root" / "descriptor.mod"
    if not desc.exists():
        desc.write_text(
            'version="2.2.0-dev"\n'
            'tags={\n'
            '\t"Graphics"\n'
            '}\n'
            'name="DHGE Visual Redo Dev Overlay"\n'
            'supported_version="1.20.*"\n',
            encoding="utf-8",
        )

    approved = WORK / "qa" / "approved.json"
    if not approved.exists():
        approved.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "selected_style": None,
                    "note": "Only Claude-verified pack_root relative VFS paths enter 'approved'; Gemini integrate_visual_redo.py reads ONLY this list.",
                    "approved": [],
                },
                ensure_ascii=False,
                indent=2,
            ) + "\n",
            encoding="utf-8",
        )

    manifest = WORK / "manifest.json"
    if not manifest.exists():
        manifest.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "workspace": "work/visual_redo_20261204",
                    "entries": [],
                },
                ensure_ascii=False,
                indent=2,
            ) + "\n",
            encoding="utf-8",
        )


def main() -> int:
    init_workspace_skeleton()
    cn_loc = load_cn_loc()
    sprite_to_tex, transp_tex = scan_gfx_sprites()

    n_focus = export_focus_icons(sprite_to_tex, cn_loc, WORK / "rosters" / "focus_icons_all.tsv")
    n_ideas = export_idea_icons(sprite_to_tex, cn_loc, WORK / "rosters" / "idea_icons_all.tsv")
    n_decs = export_decision_icons(sprite_to_tex, WORK / "rosters" / "decision_icons_all.tsv")

    transp_path = WORK / "rosters" / "transparencecheck_textures.json"
    transp_path.write_text(
        json.dumps(
            {
                "count": len(transp_tex),
                "rule": "NEVER DXT1/DXT5-compress any texture listed here (HOI4 transparencecheck = yes CPU alpha hit-test). Use lossless PNG RGBA or uncompressed A8R8G8B8 DDS.",
                "textures": transp_tex,
            },
            ensure_ascii=False,
            indent=2,
        ) + "\n",
        encoding="utf-8",
    )

    n_guis = export_gui_widget_baseline(WORK / "rosters" / "gui_hardcoded_widgets.json")

    print(
        f"[export_visual_redo_manifests] OK: workspace={WORK.as_posix()} | "
        f"focus_icons={n_focus}, idea_icons={n_ideas}, decision_icons={n_decs}, "
        f"transparencecheck_textures={len(transp_tex)}, gui_baselines={n_guis}, cn_loc={len(cn_loc)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
