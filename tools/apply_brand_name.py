"""One-command atomic brand renamer & Steam Workshop thumbnail.png generator for DHGE.

Usage (preview only):
    python -X utf8 tools/apply_brand_name.py --en "Darkest Hour: Shattered Dawn" --cn "至暗时刻：破碎黎明" --short "DHSD" --dry-run

Usage (apply across descriptor.mod, mod/localisation, README, CHANGELOG, docs/workshop, docs/wiki, and generate mod/thumbnail.png):
    python -X utf8 tools/apply_brand_name.py --en "Darkest Hour: Shattered Dawn" --cn "至暗时刻：破碎黎明" --short "DHSD"
"""

from __future__ import annotations

import argparse
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

ROOT = Path(__file__).resolve().parent.parent
MOD = ROOT / "mod"

OLD_EN = "DH Germany Expanded"
OLD_CN = "至暗时刻：德国扩展"

TARGET_DOCS = [
    ROOT / "README.md",
    ROOT / "README_EN.md",
    ROOT / "CHANGELOG.md",
    ROOT / "HANDOFF.md",
    ROOT / "docs/交接_给Claude_首版v10实测单.md",
    ROOT / "docs/workshop/STEAM_WORKSHOP_CN.bbcode",
    ROOT / "docs/workshop/STEAM_WORKSHOP_EN.bbcode",
    ROOT / "docs/workshop/STEAM_RELEASE_CHECKLIST.md",
    *sorted((ROOT / "docs/wiki").glob("*.md")),
]


def load_font(paths: list[str], size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for p in paths:
        if Path(p).is_file():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def generate_workshop_thumbnail(en_name: str, cn_name: str, out_path: Path) -> None:
    """Create a crisp 600x600 (<500 KB) Steam Workshop thumbnail.png from the bespoke mainmenu cover."""
    src = MOD / "gfx/interface/DHGE_mainmenu_cover.png"
    if not src.is_file():
        src = MOD / "gfx/interface/DHGE_mainmenu_cover.dds"
    with Image.open(src) as im:
        im = im.convert("RGB")
        # Center-right square crop preserving dramatic focal area
        w, h = im.size
        side = min(w, h)
        left = int((w - side) * 0.65)
        crop = im.crop((left, 0, left + side, side)).resize((600, 600), Image.Resampling.LANCZOS)

    # Subtle bottom gradient vignette for crisp bilingual typography
    overlay = Image.new("RGBA", (600, 600), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    for y in range(340, 600):
        alpha = int(215 * ((y - 340) / 260.0) ** 1.25)
        od.line([(0, y), (600, y)], fill=(12, 11, 10, alpha))
    # Top subtle dark strip
    for y in range(0, 95):
        alpha = int(145 * (1.0 - y / 95.0))
        od.line([(0, y), (600, y)], fill=(12, 11, 10, alpha))

    # Crisp gold archival border
    od.rectangle([10, 10, 589, 589], outline=(198, 162, 92, 220), width=3)
    od.rectangle([16, 16, 583, 583], outline=(130, 102, 54, 160), width=1)

    composed = Image.alpha_composite(crop.convert("RGBA"), overlay)
    draw = ImageDraw.Draw(composed)

    f_en_lg = load_font([r"C:\Windows\Fonts\georgiab.ttf", r"C:\Windows\Fonts\timesbd.ttf", r"C:\Windows\Fonts\arialbd.ttf"], 34)
    f_cn_lg = load_font([r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\simhei.ttf"], 38)
    f_sub = load_font([r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\arial.ttf"], 18)

    # Top badge
    badge = "HOI4 1.20  •  DARKEST HOUR OVERHAUL  •  v1.0"
    bw = draw.textlength(badge, font=f_sub)
    draw.text(((600 - bw) / 2, 28), badge, font=f_sub, fill=(224, 194, 130, 240))

    # Fit EN title cleanly inside 540px
    en_size = 34
    while en_size > 20 and draw.textlength(en_name, font=f_en_lg) > 540:
        en_size -= 2
        f_en_lg = load_font([r"C:\Windows\Fonts\georgiab.ttf", r"C:\Windows\Fonts\timesbd.ttf"], en_size)
    ew = draw.textlength(en_name, font=f_en_lg)
    draw.text(((600 - ew) / 2 + 2, 434), en_name, font=f_en_lg, fill=(0, 0, 0, 220))
    draw.text(((600 - ew) / 2, 432), en_name, font=f_en_lg, fill=(246, 226, 176, 255))

    # Fit CN title cleanly inside 540px
    cn_size = 38
    while cn_size > 22 and draw.textlength(cn_name, font=f_cn_lg) > 540:
        cn_size -= 2
        f_cn_lg = load_font([r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\simhei.ttf"], cn_size)
    cw = draw.textlength(cn_name, font=f_cn_lg)
    draw.text(((600 - cw) / 2 + 2, 486), cn_name, font=f_cn_lg, fill=(0, 0, 0, 220))
    draw.text(((600 - cw) / 2, 484), cn_name, font=f_cn_lg, fill=(255, 255, 255, 255))

    sub_txt = "10 Major Powers  |  1,689 Focuses  |  30 Super-Events  |  EN & 中文"
    sw = draw.textlength(sub_txt, font=f_sub)
    draw.text(((600 - sw) / 2, 544), sub_txt, font=f_sub, fill=(214, 198, 166, 235))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    composed.convert("RGB").save(out_path, format="PNG", optimize=True)


def replace_in_file(fp: Path, pairs: list[tuple[str, str]], bom: bool, dry_run: bool) -> int:
    if not fp.is_file():
        return 0
    raw = fp.read_bytes()
    has_bom = raw.startswith(b"\xef\xbb\xbf")
    txt = raw[3:].decode("utf-8") if has_bom else raw.decode("utf-8")
    new_txt = txt
    hits = 0
    for old, new in pairs:
        c = new_txt.count(old)
        if c:
            new_txt = new_txt.replace(old, new)
            hits += c
    if hits and not dry_run:
        enc = "utf-8-sig" if (bom or has_bom) else "utf-8"
        fp.write_text(new_txt, encoding=enc, newline="\n")
    return hits


def main() -> int:
    ap = argparse.ArgumentParser(description="Atomically rename DHGE public brand across mod and docs.")
    ap.add_argument("--en", required=True, help="New official English brand name")
    ap.add_argument("--cn", required=True, help="New official Simplified Chinese brand name")
    ap.add_argument("--short", default="", help="Optional short Hub label (e.g., DHSD)")
    ap.add_argument("--dry-run", action="store_true", help="Preview counts without modifying files")
    args = ap.parse_args()

    pairs = [
        (OLD_EN, args.en),
        (OLD_CN, args.cn),
        ("至暗时刻·德国扩展", args.cn),
    ]
    if args.short:
        pairs.append(("DHGE Hub", f"{args.short} Hub"))

    total_files = 0
    total_hits = 0

    # 1. mod/descriptor.mod (+ ensure picture="thumbnail.png")
    desc_fp = MOD / "descriptor.mod"
    txt = desc_fp.read_text(encoding="utf-8")
    new_txt = txt.replace(f'name="{OLD_EN}"', f'name="{args.en}"')
    if 'picture="thumbnail.png"' not in new_txt:
        new_txt = new_txt.rstrip() + '\npicture="thumbnail.png"\n'
    if new_txt != txt:
        total_files += 1
        total_hits += 1
        if not args.dry_run:
            desc_fp.write_text(new_txt, encoding="utf-8", newline="\n")

    # 2. mod/localisation/*.yml (UTF-8 with BOM)
    for lang in ("english", "simp_chinese"):
        for fp in sorted((MOD / "localisation" / lang).glob("*.yml")):
            h = replace_in_file(fp, pairs, bom=True, dry_run=args.dry_run)
            if h:
                total_files += 1
                total_hits += h

    # 3. Public docs (UTF-8 without BOM)
    for fp in TARGET_DOCS:
        h = replace_in_file(fp, pairs, bom=False, dry_run=args.dry_run)
        if h:
            total_files += 1
            total_hits += h

    # 4. Steam Workshop thumbnail.png
    thumb_path = MOD / "thumbnail.png"
    if not args.dry_run:
        generate_workshop_thumbnail(args.en, args.cn, thumb_path)
        sz = thumb_path.stat().st_size
        print(f"[OK] Generated {thumb_path} ({sz:,} bytes, 600x600 PNG)")
    else:
        print(f"[DRY-RUN] Would generate {thumb_path} (600x600 PNG)")

    mode = "DRY-RUN" if args.dry_run else "APPLIED"
    print(f"[{mode}] Brand updated to EN='{args.en}' / CN='{args.cn}' across {total_files} files ({total_hits} replacements).")
    print("Note: If renaming away from 'DH Germany Expanded', also update the brand check string in tools/check_mod.py if desired.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
