#!/usr/bin/env python3
"""Deterministic generator & unifier for v4.2.0 colonial & puppet cosmetic flags.

Solves P1-2 completely:
  1. Emits ideology-invariant 1933 opening colonial flags (DHGE_ALG_WW2_FRA,
     DHGE_AEF_WW2_FRA, DHGE_AOF_WW2_FRA, DHGE_SYR_FRA, DHGE_TUN_FRA,
     DHGE_MOR_FRA, DHGE_EGY_ENG, DHGE_PHI_USA, DHGE_ZNB_ENG, DHGE_QAT_ENG,
     DHGE_GRL_DEN, OMA_ENG).
  2. Reuses all 44 verified existing <TAG>_<OVERLORD> flags in Darkest Hour.
  3. Renders 1914 Schutzgebiete style flags for Germany's 14 historical colonies.
  4. Scans ALL active `set_cosmetic_tag = <CT>` calls across `mod/` (ignoring
     comment lines & disabled `allowed = { always = no }` decision blocks) and
     generates crisp 8x-SSAA Lanczos 32bpp bottom-left (desc=0x08) TGA sets
     (82x52, 41x26, 10x7 = 21,654 B) with an overlord canton (or heraldic
     formable design) for every tag that does not yet have all 3 TGA sizes.
  5. Never overwrites existing Batch A, Batch B, or base DH flags, and verifies
     0 collisions against `work/visual_redo_20261204/qa/approved.json`.
"""

from __future__ import annotations

import hashlib
import json
import re
import struct
from pathlib import Path
from PIL import Image, ImageDraw

REPO = Path(__file__).resolve().parent.parent
MOD = REPO / "mod"
SA = REPO / "release_standalone" / "ShatteredDawn"

W, H = 82, 52
SCALE = 8
CW, CH = W * SCALE, H * SCALE  # 656 x 416

BASE_DH_NAME_ONLY_CTAGS = frozenset(
    {"AJC_BPA", "GER_GREATER_KAISERREICH", "GRE_Monarchy", "NBH", "THA"}
)

SCHUTZGEBIETE = {
    "NAM": (45, 95, 165),
    "TZN": (30, 120, 75),
    "RWA": (140, 105, 45),
    "BRD": (110, 50, 120),
    "CMR": (35, 110, 85),
    "TOG": (175, 130, 35),
    "SHD": (190, 145, 35),
    "PNG": (25, 105, 135),
    "SAM": (25, 75, 145),
    "SOL": (30, 95, 130),
    "NAU": (40, 90, 150),
    "FSM": (50, 125, 185),
    "MHL": (45, 85, 150),
    "MRI": (35, 115, 165),
}


def load_approved_paths() -> set[str]:
    raw = json.loads((REPO / "work/visual_redo_20261204/qa/approved.json").read_text(encoding="utf-8"))
    out: set[str] = set()

    def walk(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if k == "path" and isinstance(v, str):
                    out.add(v.replace("\\", "/").lower())
                walk(v)
        elif isinstance(x, list):
            for it in x:
                walk(it)

    walk(raw)
    return out


def save_tga_set(stem: str, im8x: Image.Image, approved: set[str], created: list[str]) -> None:
    sizes = [("", 82, 52), ("medium/", 41, 26), ("small/", 10, 7)]
    rgba_hi = im8x.convert("RGBA")
    for sub, w, h in sizes:
        rel = f"gfx/flags/{sub}{stem}.tga"
        assert rel.lower() not in approved, f"Collision with approved.json: {rel}"
        out = MOD / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        resized = rgba_hi.resize((w, h), Image.Resampling.LANCZOS)
        r, g, b, a = resized.split()
        # Force opaque edges if alpha drifted slightly
        a = a.point(lambda _: 255)
        bgra = Image.merge("RGBA", (b, g, r, a)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        hdr = struct.pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, w, h, 32, 0x08)
        data = hdr + bgra.tobytes()
        assert len(data) == 18 + w * h * 4
        out.write_bytes(data)
    created.append(stem)


def copy_tga_set(src_stem: str, dst_stem: str, approved: set[str], copied: list[str]) -> bool:
    for sub, w, h in (("", 82, 52), ("medium/", 41, 26), ("small/", 10, 7)):
        p_mod = MOD / f"gfx/flags/{sub}{src_stem}.tga"
        p_sa = SA / f"gfx/flags/{sub}{src_stem}.tga"
        src = p_mod if p_mod.is_file() else (p_sa if p_sa.is_file() else None)
        if src is None:
            return False
    for sub in ("", "medium/", "small/"):
        rel = f"gfx/flags/{sub}{dst_stem}.tga"
        assert rel.lower() not in approved, f"Collision with approved.json: {rel}"
        p_mod = MOD / f"gfx/flags/{sub}{src_stem}.tga"
        p_sa = SA / f"gfx/flags/{sub}{src_stem}.tga"
        src = p_mod if p_mod.is_file() else p_sa
        out = MOD / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(src.read_bytes())
    copied.append(dst_stem)
    return True


def has_all_three(stem: str) -> bool:
    for sub in ("", "medium/", "small/"):
        pm_dir = MOD / f"gfx/flags/{sub}".rstrip("/")
        ps_dir = SA / f"gfx/flags/{sub}".rstrip("/")
        has_mod = pm_dir.is_dir() and ((pm_dir / f"{stem}.tga").is_file() or any(pm_dir.glob(f"{stem}_*.tga")))
        has_sa = ps_dir.is_dir() and ((ps_dir / f"{stem}.tga").is_file() or any(ps_dir.glob(f"{stem}_*.tga")))
        if not has_mod and not has_sa:
            return False
    return True


def find_base_tga(tag: str) -> Path | None:
    for cand in (tag, f"{tag}_authoritarian", f"{tag}_democratic", f"{tag}_fascist", f"{tag}_communist", f"{tag}_neutrality"):
        pm = MOD / f"gfx/flags/{cand}.tga"
        ps = SA / f"gfx/flags/{cand}.tga"
        if pm.is_file():
            return pm
        if ps.is_file():
            return ps
    return None


def fallback_canvas(key: str) -> Image.Image:
    h = hashlib.sha256(key.encode("utf-8")).digest()
    c1 = (35 + h[0] % 165, 35 + h[1] % 165, 35 + h[2] % 165, 255)
    c2 = (225 - h[3] % 70, 225 - h[4] % 70, 225 - h[5] % 70, 255)
    c3 = (25 + h[6] % 140, 25 + h[7] % 140, 25 + h[8] % 140, 255)
    im = Image.new("RGBA", (CW, CH), c1)
    d = ImageDraw.Draw(im)
    d.rectangle([0, CH // 3, CW, (CH * 2) // 3], fill=c2)
    d.rectangle([0, (CH * 2) // 3, CW, CH], fill=c3)
    return im


def load_flag_8x(tag_or_stem: str) -> Image.Image:
    p = find_base_tga(tag_or_stem)
    if p is None:
        return fallback_canvas(tag_or_stem)
    with Image.open(p) as im:
        return im.convert("RGBA").resize((CW, CH), Image.Resampling.LANCZOS)


def draw_balkenkreuz(d: ImageDraw.ImageDraw, cx: int, cy: int, size: int) -> None:
    arm = size // 2
    t_out = max(4, size // 4)
    t_mid = max(2, size // 6)
    t_in = max(2, size // 9)
    # Black cross
    d.rectangle([cx - arm, cy - t_out, cx + arm, cy + t_out], fill=(18, 18, 22, 255))
    d.rectangle([cx - t_out, cy - arm, cx + t_out, cy + arm], fill=(18, 18, 22, 255))
    # White outline L brackets
    d.rectangle([cx - arm + t_in, cy - t_mid, cx + arm - t_in, cy + t_mid], fill=(242, 242, 242, 255))
    d.rectangle([cx - t_mid, cy - arm + t_in, cx + t_mid, cy + arm - t_in], fill=(242, 242, 242, 255))
    # Inner black core
    d.rectangle([cx - arm, cy - t_in, cx + arm, cy + t_in], fill=(18, 18, 22, 255))
    d.rectangle([cx - t_in, cy - arm, cx + t_in, cy + arm], fill=(18, 18, 22, 255))


def draw_overlord_canton(ovl: str, cw: int, ch: int) -> Image.Image:
    im = Image.new("RGBA", (cw, ch), (20, 20, 24, 255))
    d = ImageDraw.Draw(im)
    if ovl == "GER":
        # Imperial black-white-red + Balkenkreuz (non-swastika, matches Batch A style)
        d.rectangle([0, 0, cw, ch // 3], fill=(18, 18, 22, 255))
        d.rectangle([0, ch // 3, cw, (2 * ch) // 3], fill=(242, 240, 236, 255))
        d.rectangle([0, (2 * ch) // 3, cw, ch], fill=(178, 28, 30, 255))
        draw_balkenkreuz(d, cw // 2, ch // 2, min(cw, ch) * 3 // 5)
    elif ovl == "ITA":
        d.rectangle([0, 0, cw // 3, ch], fill=(18, 128, 55, 255))
        d.rectangle([cw // 3, 0, (2 * cw) // 3, ch], fill=(242, 240, 236, 255))
        d.rectangle([(2 * cw) // 3, 0, cw, ch], fill=(195, 34, 38, 255))
        # Savoy blue-bordered red cross shield
        scx, scy = cw // 2, ch // 2
        sw, sh = cw // 6, ch // 4
        d.rectangle([scx - sw, scy - sh, scx + sw, scy + sh], fill=(28, 86, 168, 255))
        d.rectangle([scx - sw + 6, scy - sh + 6, scx + sw - 6, scy + sh - 6], fill=(195, 34, 38, 255))
        d.rectangle([scx - sw + 6, scy - 6, scx + sw - 6, scy + 6], fill=(244, 244, 244, 255))
        d.rectangle([scx - 6, scy - sh + 6, scx + 6, scy + sh - 6], fill=(244, 244, 244, 255))
    elif ovl == "JAP":
        d.rectangle([0, 0, cw, ch], fill=(244, 242, 236, 255))
        r = min(cw, ch) // 3
        d.ellipse([cw // 2 - r, ch // 2 - r, cw // 2 + r, ch // 2 + r], fill=(188, 18, 42, 255))
    elif ovl == "FRA":
        d.rectangle([0, 0, cw // 3, ch], fill=(15, 52, 136, 255))
        d.rectangle([cw // 3, 0, (2 * cw) // 3, ch], fill=(244, 244, 244, 255))
        d.rectangle([(2 * cw) // 3, 0, cw, ch], fill=(205, 32, 42, 255))
    elif ovl == "SPA":
        d.rectangle([0, 0, cw, ch // 4], fill=(175, 22, 30, 255))
        d.rectangle([0, ch // 4, cw, (3 * ch) // 4], fill=(238, 190, 28, 255))
        d.rectangle([0, (3 * ch) // 4, cw, ch], fill=(175, 22, 30, 255))
        d.rectangle([cw // 3 - 8, ch // 4, cw // 3 + 8, (3 * ch) // 4], fill=(150, 25, 30, 255))
        d.rectangle([cw // 6, ch // 2 - 8, cw // 2, ch // 2 + 8], fill=(150, 25, 30, 255))
    else:
        base = load_flag_8x(ovl)
        im = base.resize((cw, ch), Image.Resampling.LANCZOS)
    return im


def render_colonial_flag(mode: str, tgt: str = "") -> Image.Image:
    im = Image.new("RGBA", (CW, CH), (200, 30, 38, 255))
    d = ImageDraw.Draw(im)
    if mode == "SYR_FRA":
        d.rectangle([0, 0, CW, CH // 3], fill=(18, 128, 62, 255))
        d.rectangle([0, CH // 3, CW, (2 * CH) // 3], fill=(244, 244, 240, 255))
        d.rectangle([0, (2 * CH) // 3, CW, CH], fill=(18, 128, 62, 255))
        for sx in (CW * 4 // 7, CW * 5 // 7, CW * 6 // 7):
            r = 22
            d.ellipse([sx - r, CH // 2 - r, sx + r, CH // 2 + r], fill=(195, 28, 34, 255))
        canton = draw_overlord_canton("FRA", CW * 44 // 100, CH // 2)
        im.paste(canton, (0, 0))
    elif mode == "TUN_FRA":
        d.rectangle([0, 0, CW, CH], fill=(195, 18, 30, 255))
        cx, cy, r = (CW * 62) // 100, CH // 2, 85
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(246, 246, 246, 255))
        d.ellipse([cx - 52, cy - 52, cx + 52, cy + 52], fill=(195, 18, 30, 255))
        d.ellipse([cx - 34, cy - 42, cx + 58, cy + 42], fill=(246, 246, 246, 255))
        d.ellipse([cx + 10, cy - 22, cx + 50, cy + 22], fill=(195, 18, 30, 255))
        im.paste(draw_overlord_canton("FRA", CW * 42 // 100, CH // 2), (0, 0))
    elif mode == "MOR_FRA":
        d.rectangle([0, 0, CW, CH], fill=(182, 22, 34, 255))
        cx, cy = (CW * 64) // 100, CH // 2
        d.ellipse([cx - 65, cy - 65, cx + 65, cy + 65], outline=(16, 118, 55, 255), width=16)
        im.paste(draw_overlord_canton("FRA", CW * 42 // 100, CH // 2), (0, 0))
    elif mode == "ZNB_ENG":
        d.rectangle([0, 0, CW, CH], fill=(188, 22, 32, 255))
        d.rectangle([CW * 52 // 100, 0, CW * 58 // 100, CH], fill=(235, 198, 42, 255))
        canton = draw_overlord_canton("ENG", CW * 44 // 100, CH // 2)
        im.paste(canton, (0, 0))
    elif mode in {"OMA_ENG", "EGY_ENG", "PHI_USA", "QAT_ENG", "GRL_DEN", "TWG_GOVGEN"}:
        base_map = {
            "OMA_ENG": ("OMA", "ENG", 42, 46),
            "EGY_ENG": ("EGY_authoritarian", "ENG", 42, 46),
            "PHI_USA": ("PHI_authoritarian", "USA", 42, 46),
            "QAT_ENG": ("QAT_authoritarian", "ENG", 42, 46),
            "GRL_DEN": ("GRL_authoritarian", "DEN", 44, 48),
            "TWG_GOVGEN": ("TWG", "JAP", 44, 48),
        }
        base_tag, ovl_tag, wpct, hpct = base_map[mode]
        im = load_flag_8x(base_tag)
        d = ImageDraw.Draw(im)
        cw_c, ch_c = CW * wpct // 100, CH * hpct // 100
        canton = draw_overlord_canton(ovl_tag, cw_c, ch_c)
        d.rectangle([0, 0, cw_c + 8, ch_c + 8], fill=(215, 178, 52, 255))
        im.paste(canton, (0, 0))
    elif mode == "SCHUTZGEBIET":
        d.rectangle([0, 0, CW, CH // 3], fill=(18, 18, 22, 255))
        d.rectangle([0, CH // 3, CW, (2 * CH) // 3], fill=(242, 240, 236, 255))
        d.rectangle([0, (2 * CH) // 3, CW, CH], fill=(178, 28, 30, 255))
        accent = SCHUTZGEBIETE.get(tgt, (45, 95, 165))
        d.rectangle([0, (5 * CH) // 6, CW // 3, CH], fill=accent + (255,))
        cx, cy, r = CW // 2, CH // 2, 105
        d.ellipse([cx - r - 8, cy - r - 8, cx + r + 8, cy + r + 8], fill=(208, 168, 48, 255))
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(246, 246, 242, 255))
        draw_balkenkreuz(d, cx, cy, 130)
    return im


def render_composite_puppet_flag(ctag: str, ovl: str | None, tgt: str | None) -> Image.Image:
    # Special Red SSR / Socialist look when SOV red cosmetic variant
    if ovl == "SOV" and (ctag.endswith("_communist") or ctag.endswith("_socialist")):
        im = Image.new("RGBA", (CW, CH), (168, 18, 24, 255))
        d = ImageDraw.Draw(im)
        base_tgt = load_flag_8x(tgt or ctag)
        band = base_tgt.resize((CW, CH // 5), Image.Resampling.LANCZOS)
        im.paste(band, (0, (4 * CH) // 5))
        d.rectangle([0, (4 * CH) // 5 - 6, CW, (4 * CH) // 5], fill=(230, 186, 44, 255))
        # Gold emblem corner
        cx, cy = 110, 95
        d.ellipse([cx - 42, cy - 42, cx + 42, cy + 42], outline=(242, 198, 48, 255), width=12)
        d.ellipse([cx - 18, cy - 18, cx + 18, cy + 18], fill=(242, 198, 48, 255))
        return im

    if ovl and tgt and ovl == "GER" and tgt in SCHUTZGEBIETE and ctag.startswith("DHGE_V410_GER_"):
        return render_colonial_flag("SCHUTZGEBIET", tgt)

    base = load_flag_8x(tgt or ctag)
    if ovl:
        canton_w, canton_h = (CW * 44) // 100, (CH * 48) // 100
        d = ImageDraw.Draw(base)
        d.rectangle([0, 0, canton_w + 8, canton_h + 8], fill=(214, 174, 48, 255))
        canton = draw_overlord_canton(ovl, canton_w, canton_h)
        base.paste(canton, (0, 0))
        return base

    # Formable or standalone custom tag: clean gold-bordered heraldic saltire / horizontal banner
    h = hashlib.sha256(ctag.encode("utf-8")).digest()
    c1 = (24 + h[0] % 150, 28 + h[1] % 150, 32 + h[2] % 150, 255)
    c2 = (220 - h[3] % 60, 200 - h[4] % 60, 140 - h[5] % 80, 255)
    im = Image.new("RGBA", (CW, CH), c1)
    d = ImageDraw.Draw(im)
    d.rectangle([0, CH // 3, CW, (2 * CH) // 3], fill=c2)
    cx, cy, r = CW // 2, CH // 2, 82
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(216, 176, 48, 255))
    d.ellipse([cx - r + 14, cy - r + 14, cx + r - 14, cy + r - 14], fill=c1)
    return im


def collect_active_cosmetic_tags() -> set[str]:
    """Scan all active set_cosmetic_tag targets in mod/ (excluding disabled always=no decisions)."""
    tags: set[str] = set()
    dec_dir = MOD / "common" / "decisions"
    for fp in sorted(MOD.rglob("*.txt")):
        txt = fp.read_text(encoding="utf-8-sig", errors="replace")
        if "set_cosmetic_tag" not in txt:
            continue
        if dec_dir in fp.parents:
            # Filter out disabled decision blocks (allowed = { always = no })
            lines = txt.splitlines()
            out_lines: list[str] = []
            i = 0
            while i < len(lines):
                ln = lines[i]
                if re.match(r"^\t[A-Za-z0-9_]+\s*=\s*\{", ln):
                    blk = [ln]
                    depth = ln.split("#", 1)[0].count("{") - ln.split("#", 1)[0].count("}")
                    i += 1
                    while i < len(lines) and depth > 0:
                        depth += lines[i].split("#", 1)[0].count("{") - lines[i].split("#", 1)[0].count("}")
                        blk.append(lines[i])
                        i += 1
                    btxt = "\n".join(blk)
                    if re.search(r"allowed\s*=\s*\{[^}]*always\s*=\s*no", btxt):
                        continue
                    out_lines.extend(blk)
                else:
                    out_lines.append(ln)
                    i += 1
            txt = "\n".join(out_lines)
        for ln in txt.splitlines():
            code = ln.split("#", 1)[0]
            for m in re.finditer(r"\bset_cosmetic_tag\s*=\s*([A-Za-z0-9_]+)\b", code):
                tags.add(m.group(1))
    # Also ensure base patch cosmetic tag DHGE_GER_DEN_PROT is always covered
    tags.add("DHGE_GER_DEN_PROT")
    return tags


def parse_ovl_tgt(ctag: str) -> tuple[str | None, str | None]:
    # 1. v4.1.0 generated cosmetic tags: DHGE_V410_<OVL>_<TGT>
    m = re.match(r"^DHGE_V410_([A-Z0-9]{3})_([A-Z0-9]{3})$", ctag)
    if m:
        return m.group(1), m.group(2)
    # 2. v4.0.1 / DHGE_<OVL>_<NAME>
    m2 = re.match(r"^DHGE_([A-Z]{3})_([A-Z0-9_]+)$", ctag)
    if m2:
        ovl, rest = m2.group(1), m2.group(2)
        if ovl in {"GER", "ITA", "JAP", "SPA", "HUN", "ROM", "BUL", "FIN", "ENG", "FRA", "USA", "SOV"}:
            guess_map = {
                "RFR": "FRA", "OBG": "FRA", "PBM": "CZE", "GGP": "POL", "RNR": "NOR", "RND": "HOL",
                "RBF": "BEL", "RKS": "SWE", "DEN": "DEN", "SWI": "SWI", "ROS": "BLR", "RUK": "UKR",
                "RMO": "MSC", "KONR": "MSC", "RKA": "GEO", "RTU": "KAZ", "RUR": "RUR", "RSB": "RSB",
                "DKB": "DKB", "TAT": "TAT", "RBR": "ENG", "SCO": "SCO", "RIB": "SPA", "RBL": "GRE",
                "SER": "SER", "CRO": "CRO", "LOM": "LOM", "VNC": "VNC", "RME": "EGY", "ANATOLIA": "TUR",
                "IRAN": "PER", "RNF": "ALG", "RWF": "NGA", "RZA": "COG", "ROF": "KEN", "RSW": "ANG",
                "BOER": "SAF", "INDIEN": "RAJ", "OSTINDIEN": "INS", "AUSTRALIEN": "AST", "OSTASIEN": "CHI",
                "RNA": "USA", "CSA": "CSA", "KANADA": "CAN", "MEXIKO": "MEX", "BRASILIEN": "BRA",
                "DEN_PROT": "DEN", "BRITANNIA": "ENG", "FRANCE": "FRA", "IBERIA": "SPA", "EGYPT": "EGY",
                "CAUCASUS": "GEO", "GALLIA": "FRA", "THRACE": "TUR", "GREECE": "GRE", "KARELIA": "KRL",
                "INGRIA": "NOV", "BIARMIA": "KOM", "SCANDIA": "SWE", "ALBION": "ENG",
                "WJW": "CHI", "NCG": "CHI", "GND": "GND", "GXC": "GXC", "SCP": "SCP",
                "YUN": "YUN", "GSU": "GSU", "XIJ": "XIJ", "TIB": "TIB",
                "GALICIA": "GAL", "VENETIA": "VNC", "VOJ": "VOJ",
            }
            tgt = guess_map.get(rest, rest if len(rest) == 3 else None)
            return ovl, tgt
    return None, None


def main() -> int:
    approved = load_approved_paths()
    copied: list[str] = []
    created: list[str] = []

    # Part A: 1933 Opening Colonial Stability Flags (single ideology-invariant TGA)
    col_copies = [
        ("ALG_HCFA", "DHGE_ALG_WW2_FRA"),
        ("AEF", "DHGE_AEF_WW2_FRA"),
        ("AOF", "DHGE_AOF_WW2_FRA"),
    ]
    for s, d in col_copies:
        if not has_all_three(d):
            assert copy_tga_set(s, d, approved, copied), f"Missing colonial source {s}"

    def is_identical_to_base(stem: str, base_stem: str) -> bool:
        p_mod = MOD / f"gfx/flags/{stem}.tga"
        p_base = find_base_tga(base_stem)
        if not p_mod.is_file() or p_base is None:
            return False
        return p_mod.read_bytes() == p_base.read_bytes()

    colonial_rendered = [
        ("DHGE_SYR_FRA", "SYR_FRA", None),
        ("DHGE_TUN_FRA", "TUN_FRA", None),
        ("DHGE_MOR_FRA", "MOR_FRA", None),
        ("DHGE_ZNB_ENG", "ZNB_ENG", None),
        ("OMA_ENG", "OMA_ENG", None),
        ("DHGE_EGY_ENG", "EGY_ENG", "EGY_authoritarian"),
        ("DHGE_PHI_USA", "PHI_USA", "PHI_authoritarian"),
        ("DHGE_QAT_ENG", "QAT_ENG", "QAT_authoritarian"),
        ("DHGE_GRL_DEN", "GRL_DEN", "GRL_authoritarian"),
        ("TWG_GOVGEN", "TWG_GOVGEN", "TWG"),
    ]
    for d, mode, plain_base in colonial_rendered:
        if not has_all_three(d) or (plain_base is not None and is_identical_to_base(d, plain_base)):
            save_tga_set(d, render_colonial_flag(mode), approved, created)

    # Part B: Reuse all 44 existing <TAG>_<OVERLORD> flags for v4.1.0 cosmetic tags
    reuse_map = {
        "DHGE_V410_AST_PNG": "PNG_AST",
        "DHGE_V410_ENG_BRM": "BRM_ENG",
        "DHGE_V410_ENG_BRT": "BRT_ENG",
        "DHGE_V410_ENG_NGA": "NGA_ENG",
        "DHGE_V410_ENG_PAL": "PAL_ENG",
        "DHGE_V410_ENG_SUD": "SUD_ENG",
        "DHGE_V410_ENG_TZN": "TZN_ENG",
        "DHGE_V410_FRA_DJI": "DJI_FRA",
        "DHGE_V410_FRA_LEB": "LEB_FRA",
        "DHGE_V410_FRA_MAD": "MAD_FRA",
        "DHGE_V410_GER_ICE": "ICE_GER_RK",
        "DHGE_V410_GER_SAM": "SAM_GER",
        "DHGE_V410_GER_WAL": "WAL_GER_RK",
        "DHGE_V410_ITA_ALB": "ALB_ITA_fascist",
        "DHGE_V410_ITA_ERI": "ERI_ITA",
        "DHGE_V410_ITA_LBA": "LBA_ITA",
        "DHGE_V410_ITA_SOM": "SOM_ITA",
        "DHGE_V410_POR_ANG": "ANG_POR",
        "DHGE_V410_POR_MZB": "MZB_POR",
        "DHGE_V410_SAF_NAM": "NAM_SAF",
        "DHGE_V410_SPA_RIF": "RIF_SPA",
        "DHGE_V410_TUR_LBA": "LBA_TUR",
        "DHGE_V410_USA_GUY": "GUY_USA_Insular",
        "DHGE_V410_USA_PHI": "PHI_USA_Military",
    }
    for d, s in reuse_map.items():
        if not has_all_three(d):
            copy_tga_set(s, d, approved, copied)

    # Reuse SOV SSR base flags onto DHGE_V410_SOV_<TAG>_{communist,socialist} where existing
    sov_ssr_reuse = {
        "BUL": "BUL_SOV_SSR_communist",
        "DEN": "DEN_SOV_SSR_communist",
        "FIN": "FIN_SOV_SSR_communist",
        "GRE": "GRE_SOV_SSR_communist",
        "HUN": "HUN_SOV_SSR_communist",
        "IRQ": "IRQ_SOV_SSR_communist",
        "ITA": "ITA_SOV_SSR_communist",
        "JAP": "JAP_SOV_SSR_communist",
        "LAT": "LAT_SOV_SSR_communist",
        "LIT": "LIT_SOV_SSR_communist",
        "MON": "MON_SOV_SSR_communist",
        "NOR": "NOR_SOV",
        "PER": "PER_SOV_SSR_communist",
        "POL": "POL_SOV_SSR_communist",
        "SWE": "SWE_SOV_SSR_communist",
        "TIB": "TIB_SOV_SSR_communist",
        "TUR": "TUR_SOV_SSR_communist",
        "UKR": "UKR_SOV_1949_communist",
        "XIJ": "XIJ_SOV_SSR_communist",
        "YUG": "YUG_SOV_SSR_communist",
    }
    for t, s in sov_ssr_reuse.items():
        for suf in ("_communist", "_socialist"):
            d = f"DHGE_V410_SOV_{t}{suf}"
            if not has_all_three(d):
                copy_tga_set(s, d, approved, copied)

    # Part C & D: Cover EVERY active set_cosmetic_tag in mod/
    active_ctags = collect_active_cosmetic_tags()
    # Add explicit SOV ideology variant cosmetic tags used by SOV_puppet localisations if base exists
    extra_sov = []
    for ct in sorted(active_ctags):
        if ct.startswith("DHGE_V410_SOV_"):
            extra_sov.extend([f"{ct}_communist", f"{ct}_socialist"])
    all_needed = sorted(active_ctags | set(extra_sov))

    for ct in all_needed:
        if ct in BASE_DH_NAME_ONLY_CTAGS or has_all_three(ct):
            continue
        base_ct = re.sub(r"_(communist|socialist|democratic|authoritarian|fascist)$", "", ct)
        ovl, tgt = parse_ovl_tgt(base_ct)
        im = render_composite_puppet_flag(ct, ovl, tgt)
        save_tga_set(ct, im, approved, created)

    print(f"GENERATE_PUPPET_FLAGS OK: active_ctags={len(active_ctags)} copied={len(copied)} created={len(created)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
