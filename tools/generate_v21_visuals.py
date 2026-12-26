"""Deterministic visual asset generator for Shattered Dawn v2.1.0 — Direction A.

Direction A: "Shattered Dawn Archival War-Room"
Palette tokens unified with v1.0.0 frontend (mod/gfx/interface/DHGE_frontend/):
  - Obsidian-Slate surfaces: #0C1018 (recessed/tooltip), #14181F (panel), #1C222C (header)
  - Brushed Antique Brass:   #846834 (muted), #907038 (hairline), #C5A467 (primary), #E4C070 (highlight)
  - Framed Imperial Crimson: #601C18 / #6C201C bounded by #C5A467 (primary CTA only)
  - Archival Ivory text/VP:  #EAE2D0 / #E8E1D3

Generates:
  1. colors  -> mod/common/countries/colors.txt (32 calibrated tags + East Asia contrast + HSV clamp)
  2. terrain -> 14 DDS files in mod/map/terrain/ (6-face cubemap, bathymetry water, 12-mip FOW, mipmapped borders)
  3. font    -> mod/gfx/fonts/mapdh_{0..3}.{dds,fnt} (NotoSerifSC SemiBold, all 7,020 glyphs in 4x 2048x2048 DXT5)
  4. hud     -> all 46 Direction A HUD chrome & VP .dds files in mod/gfx/interface/

Usage:
  python -X utf8 tools/generate_v21_visuals.py [--steps colors,terrain,font,hud]
"""

from __future__ import annotations

import argparse
import colorsys
import io
import math
import re
import struct
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MOD_DIR = PROJECT_ROOT / "mod"
RAW_DIR = PROJECT_ROOT / "_cold_backup" / "ShatteredDawn_v202_raw"
import sys as _sys
if str(Path(__file__).resolve().parent) not in _sys.path:
    _sys.path.insert(0, str(Path(__file__).resolve().parent))
from _paths import DEFAULT_GAME_DIR as VAN_DIR  # noqa: E402
FONTS_WIN_DIR = Path(r"C:\Windows\Fonts")

# ---------------------------------------------------------------------------
# DDS Binary Encoders (2D single/multi-mip DXT1/DXT5 & 6-face Cubemap)
# ---------------------------------------------------------------------------

def _encode_dxt_blocks(im: Image.Image, fmt: str) -> bytes:
    buf = io.BytesIO()
    im.convert("RGBA").save(buf, format="DDS", pixel_format=fmt)
    return buf.getvalue()[128:]


def save_dds_2d(path: Path, im: Image.Image, fmt: str = "DXT5", num_mips: int = 1) -> None:
    """Save a 2D image as DXT1/DXT5 DDS with exact header dimensions and mip chain."""
    path.parent.mkdir(parents=True, exist_ok=True)
    cur = im.convert("RGBA")
    w, h = cur.size
    payload = bytearray()
    for m in range(num_mips):
        mw = max(1, w >> m)
        mh = max(1, h >> m)
        mip_im = cur if m == 0 else cur.resize((mw, mh), Image.Resampling.LANCZOS)
        payload.extend(_encode_dxt_blocks(mip_im, fmt))
    bpb = 8 if fmt == "DXT1" else 16
    linear_sz = max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * bpb
    flags = 0x00081007 | (0x00020000 if num_mips > 1 else 0)  # CAPS|HEIGHT|WIDTH|PF|LINEARSIZE|(MIPMAPCOUNT)
    caps = 0x00401008 if num_mips > 1 else 0x00001000         # (COMPLEX|MIPMAP)|TEXTURE
    hdr = struct.pack(
        "<4s7I44s2I4s5I4I4s",
        b"DDS ", 124, flags, h, w, linear_sz, 0, num_mips,
        b"\x00" * 44,
        32, 0x4, fmt.encode("ascii"), 0, 0, 0, 0, 0,
        caps, 0, 0, 0, b"\x00" * 4,
    )
    path.write_bytes(hdr + bytes(payload))


def save_dds_cubemap(path: Path, faces: list[Image.Image], fmt: str = "DXT1", num_mips: int = 9) -> None:
    """Save a 6-face (+X, -X, +Y, -Y, +Z, -Z) DDS cubemap with full mip chain."""
    assert len(faces) == 6
    path.parent.mkdir(parents=True, exist_ok=True)
    w, h = faces[0].size
    payload = bytearray()
    for face in faces:
        cur = face.convert("RGBA")
        assert cur.size == (w, h)
        for m in range(num_mips):
            mw = max(1, w >> m)
            mh = max(1, h >> m)
            mip_im = cur if m == 0 else cur.resize((mw, mh), Image.Resampling.LANCZOS)
            payload.extend(_encode_dxt_blocks(mip_im, fmt))
    bpb = 8 if fmt == "DXT1" else 16
    linear_sz = max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * bpb
    flags = 0x000A1007   # CAPS|HEIGHT|WIDTH|PIXELFORMAT|MIPMAPCOUNT|LINEARSIZE
    caps = 0x0040100A    # COMPLEX|TEXTURE|MIPMAP (matches Vanilla reflection.dds)
    caps2 = 0x0000FE00   # DDSCAPS2_CUBEMAP | ALL 6 FACES
    hdr = struct.pack(
        "<4s7I44s2I4s5I4I4s",
        b"DDS ", 124, flags, h, w, linear_sz, 0, num_mips,
        b"\x00" * 44,
        32, 0x4, fmt.encode("ascii"), 0, 0, 0, 0, 0,
        caps, caps2, 0, 0, b"\x00" * 4,
    )
    path.write_bytes(hdr + bytes(payload))


# ---------------------------------------------------------------------------
# Step 1: Nation Colors Calibration (mod/common/countries/colors.txt)
# ---------------------------------------------------------------------------

DIRECTION_A_COLORS: dict[str, tuple[int, int, int]] = {
    # 32 calibrated major/regional tags from ui_map_report.md Section 5
    "GER": (78, 86, 94),     # Prussian Feldgrau slate
    "ENG": (168, 74, 78),    # Imperial rose-crimson
    "FRA": (66, 98, 148),    # Horizon steel-blue
    "SOV": (134, 52, 50),    # Deep Soviet brick-crimson
    "ITA": (84, 124, 82),    # Classic Italian sage-olive
    "POL": (186, 118, 122),  # Historical muted rose-pink
    "CZE": (86, 136, 146),   # Muted Bohemian teal
    "AUS": (196, 190, 176),  # Warm Habsburg parchment-ivory
    "HUN": (156, 108, 72),   # Warm ochre-copper
    "ROM": (188, 158, 84),   # Burnished wheat-gold
    "YUG": (94, 96, 142),    # Slate-indigo violet
    "BUL": (102, 128, 74),   # Olive-moss
    "GRE": (96, 144, 176),   # Aegean sky-slate
    "SWI": (174, 88, 86),    # Muted Alpine vermilion
    "BEL": (174, 152, 88),   # Khaki-mustard
    "HOL": (182, 120, 68),   # Burnt Dutch amber
    "SWE": (70, 122, 152),   # Nordic fjord-blue
    "NOR": (146, 78, 90),    # Muted Nordic claret
    "FIN": (188, 198, 210),  # Frosted birch-silver
    "SPA": (194, 166, 102),  # Warm Castilian ochre
    "TUR": (168, 112, 96),   # Anatolian terracotta-rose
    "IRQ": (158, 134, 94),   # Mesopotamian sand-ochre
    "SYR": (134, 106, 126),  # Levantine dusty plum
    "PER": (98, 132, 118),   # Persian celadon-jade
    "SAU": (72, 118, 86),    # Arabian cypress-green
    "EGY": (194, 156, 90),   # Desert sandstone-gold
    "JAP": (196, 144, 132),  # Soft sakura-parchment
    "CHI": (186, 154, 88),   # Classic KMT archival gold-ochre
    "PRC": (162, 60, 54),    # Yan'an crimson
    "RAJ": (186, 116, 74),   # Saffron-terracotta
    "USA": (76, 116, 164),   # Liberty navy-slate
    "CAN": (158, 84, 78),    # Harmonized Dominion maple-rose
    # East Asian neighbor contrast polish around CHI (every neighbor dE_RGB > 57)
    "GSU": (118, 128, 104),  # Hexi Corridor jade-moss
    "MAN": (192, 98, 62),    # Imperial amber-terracotta
    "NEA": (144, 86, 102),   # Northeastern muted plum-rose
}


def _clamp_rgb_hsv(r: int, g: int, b: int, max_s: float = 0.68, max_v: float = 0.86) -> tuple[int, int, int]:
    h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
    s2 = min(s, max_s)
    v2 = min(v, max_v)
    r2, g2, b2 = colorsys.hsv_to_rgb(h, s2, v2)
    return int(round(r2 * 255)), int(round(g2 * 255)), int(round(b2 * 255))


def generate_colors() -> None:
    """Calibrate mod/common/countries/colors.txt preserving all tags & comments."""
    src = RAW_DIR / "common" / "countries" / "colors.txt"
    dst = MOD_DIR / "common" / "countries" / "colors.txt"
    if not src.is_file():
        src = dst
    lines = src.read_text(encoding="utf-8-sig").splitlines(keepends=True)

    tag_hdr_re = re.compile(r"^([A-Z0-9]{3})\s*=\s*\{")
    rgb_re = re.compile(r"(color(?:_ui)?\s*=\s*rgb\s*\{\s*)(\d+)\s+(\d+)\s+(\d+)(\s*\})")
    hsv_re = re.compile(r"(color(?:_ui)?\s*=\s*hsv\s*\{\s*)([0-9.]+)\s+([0-9.]+)\s+([0-9.]+)(\s*\})")

    out_lines: list[str] = []
    cur_tag: str | None = None
    calibrated_tags: set[str] = set()
    clamped_count = 0

    for line in lines:
        # Split code vs trailing comment so comments are NEVER mutated
        hash_idx = line.find("#")
        code = line if hash_idx == -1 else line[:hash_idx]
        comment = "" if hash_idx == -1 else line[hash_idx:]

        m_tag = tag_hdr_re.match(code.strip())
        if m_tag:
            cur_tag = m_tag.group(1)

        if cur_tag is not None:
            if cur_tag in DIRECTION_A_COLORS:
                cr, cg, cb = DIRECTION_A_COLORS[cur_tag]
                def _sub_cal(m: re.Match[str]) -> str:
                    calibrated_tags.add(cur_tag)  # type: ignore[arg-type]
                    return f"{m.group(1)}{cr} {cg} {cb}{m.group(5)}"
                new_code = rgb_re.sub(_sub_cal, code)
                if new_code == code and hsv_re.search(code):
                    new_code = hsv_re.sub(
                        lambda m: f"{m.group(1).replace('hsv', 'rgb')}{cr} {cg} {cb}{m.group(5)}",
                        code,
                    )
                    calibrated_tags.add(cur_tag)
                code = new_code
            else:
                def _sub_rgb(m: re.Match[str]) -> str:
                    nonlocal clamped_count
                    r, g, b = int(m.group(2)), int(m.group(3)), int(m.group(4))
                    r2, g2, b2 = _clamp_rgb_hsv(r, g, b, max_s=0.68, max_v=0.86)
                    if (r2, g2, b2) != (r, g, b):
                        clamped_count += 1
                    return f"{m.group(1)}{r2} {g2} {b2}{m.group(5)}"

                def _sub_hsv(m: re.Match[str]) -> str:
                    nonlocal clamped_count
                    h, s, v = float(m.group(2)), float(m.group(3)), float(m.group(4))
                    s2, v2 = min(s, 0.68), min(v, 0.86)
                    if s2 != s or v2 != v:
                        clamped_count += 1
                    return f"{m.group(1)}{h:.3f} {s2:.3f} {v2:.3f}{m.group(5)}"

                code = rgb_re.sub(_sub_rgb, code)
                code = hsv_re.sub(_sub_hsv, code)

        if "}" in code and not tag_hdr_re.match(code.strip()) and code.strip() == "}":
            cur_tag = None

        out_lines.append(code + comment)

    dst.write_bytes("".join(out_lines).encode("utf-8"))
    print(f"[colors] Wrote {dst} (explicitly calibrated={len(calibrated_tags)} tags, HSV-clamped={clamped_count} lines)")


# ---------------------------------------------------------------------------
# Step 2: 14 Map Terrain / Ocean / Cubemap / Border DDS Files
# ---------------------------------------------------------------------------

def _edt_1d_rows(f: np.ndarray) -> np.ndarray:
    """Exact 1D squared Euclidean distance transform along axis=1 (Felzenszwalb-Huttenlocher)."""
    h, w = f.shape
    out = np.empty_like(f, dtype=np.float32)
    v = np.empty(w, dtype=np.int32)
    z = np.empty(w + 1, dtype=np.float64)
    inf = 1e18
    for row in range(h):
        fr = f[row]
        k = 0
        v[0] = 0
        z[0] = -inf
        z[1] = inf
        for q in range(1, w):
            fq = float(fr[q])
            if fq >= 1e15:
                continue
            while True:
                vk = int(v[k])
                fvk = float(fr[vk])
                s = ((fq + q * q) - (fvk + vk * vk)) / (2.0 * (q - vk))
                if s <= z[k]:
                    k -= 1
                    if k < 0:
                        k = 0
                        break
                else:
                    break
            k += 1
            v[k] = q
            z[k] = s
            z[k + 1] = inf
        k = 0
        for q in range(w):
            while z[k + 1] < q:
                k += 1
            vk = int(v[k])
            dq = q - vk
            out[row, q] = dq * dq + fr[vk]
    return out


def compute_coastal_distance_field(is_land: np.ndarray) -> np.ndarray:
    """Exact Euclidean distance in pixels from every ocean cell to nearest land cell (horizontal world wrap)."""
    h, w = is_land.shape
    # Pad horizontally by 128px on each side for exact East-West world wraparound
    pad = 128
    land_pad = np.concatenate([is_land[:, -pad:], is_land, is_land[:, :pad]], axis=1)
    # 1D pass along vertical (columns) first using fast vectorized forward/backward sweep?
    # Better: exact 1D squared distance along columns (vertical) is just linear distance to nearest 1!
    inf = np.float32(1e16)
    col_d = np.where(land_pad, np.float32(0.0), inf)
    # Exact 1D distance along y (since source is binary 0/inf, linear forward+backward pass is exact!)
    for y in range(1, h):
        col_d[y] = np.minimum(col_d[y], col_d[y - 1] + 1.0)
    for y in range(h - 2, -1, -1):
        col_d[y] = np.minimum(col_d[y], col_d[y + 1] + 1.0)
    col_d2 = np.where(col_d < 1e8, col_d * col_d, inf)
    # Exact 1D squared EDT along x via parabola lower envelope
    d2 = _edt_1d_rows(col_d2)
    dist = np.sqrt(np.maximum(d2[:, pad:pad + w], 0.0)).astype(np.float32)
    return dist


def _smooth_noise_2d(h: int, w: int, grid_h: int, grid_w: int, seed: int) -> np.ndarray:
    """Seamless horizontally-wrapping bicubic value noise in [0, 1]."""
    rng = np.random.default_rng(seed)
    base = rng.random((grid_h, grid_w), dtype=np.float32)
    # Tile horizontally by +2 cols for seamless wrap
    ext = np.concatenate([base[:, -1:], base, base[:, :1]], axis=1)
    im = Image.fromarray((ext * 255.0).astype(np.uint8), mode="L")
    up_w = int(round(w * (grid_w + 2) / grid_w))
    up = im.resize((up_w, h), Image.Resampling.BICUBIC)
    arr = np.asarray(up, dtype=np.float32) / 255.0
    x0 = int(round(w / grid_w))
    return arr[:, x0:x0 + w]


def _generate_reflection_cubemap(out_path: Path) -> None:
    """Generate genuine 6-face sky cubemap reflection.dds (256x256, caps2=0xFE00, mips=9, DXT1)."""
    sz = 256
    u = np.linspace(-1.0, 1.0, sz, dtype=np.float32)
    v = np.linspace(-1.0, 1.0, sz, dtype=np.float32)
    uu, vv = np.meshgrid(u, v)

    # DDS cubemap face direction vectors: +X, -X, +Y, -Y, +Z, -Z
    face_dirs = [
        (np.ones_like(uu), -vv, -uu),   # +X right
        (-np.ones_like(uu), -vv, uu),   # -X left
        (uu, np.ones_like(uu), vv),     # +Y top (zenith)
        (uu, -np.ones_like(uu), -vv),   # -Y bottom (nadir)
        (uu, -vv, np.ones_like(uu)),    # +Z front
        (-uu, -vv, -np.ones_like(uu)),  # -Z back
    ]

    # Archival warm-mist sky palette (Direction A)
    horizon = np.array([106.0, 116.0, 128.0], dtype=np.float32)  # #6A7480 warm horizon mist
    zenith = np.array([37.0, 50.0, 68.0], dtype=np.float32)      # #253244 deep archival zenith
    nadir = np.array([26.0, 38.0, 52.0], dtype=np.float32)       # #1A2634 deep slate nadir
    sun_tint = np.array([165.0, 152.0, 132.0], dtype=np.float32) # warm muted archival sun glow
    sun_dir = np.array([-0.42, 0.48, 0.77], dtype=np.float32)
    sun_dir /= np.linalg.norm(sun_dir)

    faces: list[Image.Image] = []
    for dx, dy, dz in face_dirs:
        norm = np.sqrt(dx * dx + dy * dy + dz * dz) + 1e-8
        nx, ny, nz = dx / norm, dy / norm, dz / norm

        # Sky gradient from horizon (ny=0) to zenith (ny=1) / nadir (ny=-1)
        up_t = np.clip(ny, 0.0, 1.0) ** 0.65
        dn_t = np.clip(-ny, 0.0, 1.0) ** 0.55
        sky = horizon * (1.0 - up_t[..., None]) + zenith * up_t[..., None]
        col = np.where(
            ny[..., None] >= 0.0,
            sky,
            horizon * (1.0 - dn_t[..., None]) + nadir * dn_t[..., None],
        )

        # Subtle soft sun atmospheric haze & high wispy cloud sheen
        sun_dot = np.clip(nx * sun_dir[0] + ny * sun_dir[1] + nz * sun_dir[2], 0.0, 1.0)
        glow = (sun_dot ** 10.0) * 0.32 + (sun_dot ** 3.0) * 0.12
        col = col * (1.0 - glow[..., None]) + sun_tint * glow[..., None]

        # Subtle azimuthal cloud band modulation near upper horizon
        band = np.exp(-((ny - 0.16) / 0.20) ** 2) * (0.5 + 0.5 * np.sin(nx * 5.0 + nz * 3.5))
        col = np.clip(col + band[..., None] * 10.0, 0.0, 255.0).astype(np.uint8)
        alpha = np.full((sz, sz, 1), 255, dtype=np.uint8)
        faces.append(Image.fromarray(np.concatenate([col, alpha], axis=2), mode="RGBA"))

    save_dds_cubemap(out_path, faces, fmt="DXT1", num_mips=9)
    print(f"[terrain] Wrote cubemap {out_path.name} ({out_path.stat().st_size:,} B, 6x256x256 DXT1 mips=9 caps2=0xFE00)")


def _generate_border_ribbon(
    out_paths: list[Path],
    width: int,
    height: int,
    num_mips: int,
    rgb: tuple[int, int, int],
    max_alpha: int,
    core_half_px: float,
    feather_px: float,
) -> None:
    """Generate continuous (zero dashes!) antialiased dark-ink border ribbon with full mip chain."""
    y = np.arange(height, dtype=np.float32) + 0.5
    cy = height * 0.5
    dist = np.abs(y - cy)
    t = np.clip((dist - core_half_px) / max(feather_px, 0.5), 0.0, 1.0)
    # Cubic smoothstep falloff
    profile = 1.0 - (t * t * (3.0 - 2.0 * t))
    alpha_row = np.clip(np.round(profile * max_alpha), 0, 255).astype(np.uint8)

    arr = np.empty((height, width, 4), dtype=np.uint8)
    arr[:, :, 0] = rgb[0]
    arr[:, :, 1] = rgb[1]
    arr[:, :, 2] = rgb[2]
    arr[:, :, 3] = alpha_row[:, None]
    im = Image.fromarray(arr, mode="RGBA")

    for p in out_paths:
        save_dds_2d(p, im, fmt="DXT5", num_mips=num_mips)
    print(f"[terrain] Wrote {len(out_paths)}x {out_paths[0].name}.. ({width}x{height} DXT5 mips={num_mips}, {out_paths[0].stat().st_size:,} B ea)")


def generate_terrain() -> None:
    """Generate all 14 Direction A terrain/ocean/cubemap/border DDS files in mod/map/terrain/."""
    t_dir = MOD_DIR / "map" / "terrain"
    t_dir.mkdir(parents=True, exist_ok=True)

    # 1. Sky reflection cubemap
    _generate_reflection_cubemap(t_dir / "reflection.dds")

    # 2. Exact sea/land mask from DH provinces.bmp + definition.csv (5632x2304 -> 2816x1152)
    def_lines = (RAW_DIR / "map" / "definition.csv").read_text(encoding="utf-8", errors="ignore").splitlines()
    sea_codes_list: list[int] = []
    for line in def_lines:
        parts = line.strip().split(";")
        if len(parts) >= 5 and parts[0].isdigit() and parts[4].lower() == "sea":
            sea_codes_list.append((int(parts[1]) << 16) | (int(parts[2]) << 8) | int(parts[3]))
    sea_codes = np.array(sea_codes_list, dtype=np.int32)

    prov_im = Image.open(RAW_DIR / "map" / "provinces.bmp").convert("RGB")
    p_arr = np.asarray(prov_im)
    p_code = (
        (p_arr[:, :, 0].astype(np.int32) << 16)
        | (p_arr[:, :, 1].astype(np.int32) << 8)
        | p_arr[:, :, 2].astype(np.int32)
    )
    is_sea_full = np.isin(p_code, sea_codes)
    # Downsample 2x2 cleanly to 2816x1152 (a half-res texel is land if any of its 4 subpixels is land)
    H, W = 1152, 2816
    is_land_half = ~is_sea_full.reshape(H, 2, W, 2).all(axis=(1, 3))

    print("[terrain] Computing exact Euclidean coastal bathymetry distance field (2816x1152)...")
    dist = compute_coastal_distance_field(is_land_half)

    # Blend subtle organic ocean floor variation + heightmap bathy cue
    hm = np.asarray(Image.open(RAW_DIR / "map" / "heightmap.bmp"), dtype=np.float32)
    hm_half = hm.reshape(H, 2, W, 2).mean(axis=(1, 3))
    hm_bathy = np.clip((95.0 - hm_half) / 12.0, 0.0, 1.0)

    n_coarse = _smooth_noise_2d(H, W, 36, 88, seed=1933)
    n_med = _smooth_noise_2d(H, W, 96, 220, seed=1945)
    n_fine = _smooth_noise_2d(H, W, 240, 560, seed=1950)
    bathy_noise = (n_coarse * 0.55 + n_med * 0.30 + n_fine * 0.15) - 0.5

    # Distance-to-depth curve: shallow shelf (0..18px) -> slope (18..75px) -> abyssal (>75px)
    eff_dist = np.maximum(dist + bathy_noise * 10.0, 0.0)
    t_shelf = np.clip(eff_dist / 16.0, 0.0, 1.0) ** 0.75
    t_abyss = np.clip((eff_dist - 10.0) / 85.0, 0.0, 1.0) ** 0.70

    c_coastal = np.array([39.0, 65.0, 86.0], dtype=np.float32)   # #274156 shallow continental shelf
    c_mid = np.array([25.0, 44.0, 63.0], dtype=np.float32)       # #192C3F mid pelagic slate
    c_abyss = np.array([17.0, 30.0, 45.0], dtype=np.float32)     # #111E2D abyssal slate-indigo

    water_rgb = c_coastal * (1.0 - t_shelf[..., None]) + c_mid * t_shelf[..., None]
    water_rgb = water_rgb * (1.0 - t_abyss[..., None]) + c_abyss * t_abyss[..., None]

    # Subtle bathymetric contour step & open-ocean current modulation
    contour = np.exp(-((eff_dist - 14.0) / 2.2) ** 2) * 3.5 + np.exp(-((eff_dist - 38.0) / 3.5) ** 2) * 2.0
    water_rgb += (bathy_noise[..., None] * 6.0) + contour[..., None] - hm_bathy[..., None] * 2.5

    # Paint land pixels with coastal shelf color so linear filtering across coasts never bleeds dark abyss
    water_rgb[is_land_half] = c_coastal

    water_rgba = np.empty((H, W, 4), dtype=np.uint8)
    water_rgba[:, :, :3] = np.clip(np.round(water_rgb), 0, 255).astype(np.uint8)
    water_rgba[:, :, 3] = 255

    w0_im = Image.fromarray(water_rgba, mode="RGBA")
    w1_im = w0_im.resize((1408, 576), Image.Resampling.LANCZOS)
    w2_im = w0_im.resize((704, 288), Image.Resampling.LANCZOS)

    save_dds_2d(t_dir / "colormap_water_0.dds", w0_im, fmt="DXT5", num_mips=1)
    save_dds_2d(t_dir / "colormap_water_1.dds", w1_im, fmt="DXT5", num_mips=1)
    save_dds_2d(t_dir / "colormap_water_2.dds", w2_im, fmt="DXT5", num_mips=1)
    print(
        f"[terrain] Wrote colormap_water_{{0,1,2}}.dds: "
        f"{(t_dir/'colormap_water_0.dds').stat().st_size:,} / "
        f"{(t_dir/'colormap_water_1.dds').stat().st_size:,} / "
        f"{(t_dir/'colormap_water_2.dds').stat().st_size:,} B"
    )

    # 3. fow_rgb_waterspec_a.dds (2816x1152 DXT5, full 12 mipmaps)
    fow_n1 = _smooth_noise_2d(H, W, 28, 68, seed=2101)
    fow_n2 = _smooth_noise_2d(H, W, 90, 210, seed=2102)
    fow_n3 = _smooth_noise_2d(H, W, 240, 560, seed=2103)
    fow_v = fow_n1 * 0.50 + fow_n2 * 0.35 + fow_n3 * 0.15
    # Warm parchment-mist Fog of War RGB (90..135)
    fow_r = np.clip(92.0 + fow_v * 42.0, 90.0, 135.0)
    fow_g = np.clip(91.0 + fow_v * 40.0, 90.0, 133.0)
    fow_b = np.clip(90.0 + fow_v * 37.0, 90.0, 130.0)

    # Water specular roughness Alpha (32..96): calmer/glossier near coasts (~34..48), varied swell in open sea (~48..92)
    wave_n1 = _smooth_noise_2d(H, W, 44, 108, seed=2201)
    wave_n2 = _smooth_noise_2d(H, W, 160, 380, seed=2202)
    coast_calm = np.clip(dist / 36.0, 0.0, 1.0)
    spec_a = 34.0 + coast_calm * 24.0 + (wave_n1 * 0.65 + wave_n2 * 0.35) * (16.0 + coast_calm * 20.0)
    spec_a = np.clip(spec_a, 32.0, 96.0)

    fow_rgba = np.empty((H, W, 4), dtype=np.uint8)
    fow_rgba[:, :, 0] = np.round(fow_r).astype(np.uint8)
    fow_rgba[:, :, 1] = np.round(fow_g).astype(np.uint8)
    fow_rgba[:, :, 2] = np.round(fow_b).astype(np.uint8)
    fow_rgba[:, :, 3] = np.round(spec_a).astype(np.uint8)
    save_dds_2d(t_dir / "fow_rgb_waterspec_a.dds", Image.fromarray(fow_rgba, mode="RGBA"), fmt="DXT5", num_mips=12)
    print(f"[terrain] Wrote fow_rgb_waterspec_a.dds (2816x1152 DXT5 mips=12, {(t_dir/'fow_rgb_waterspec_a.dds').stat().st_size:,} B)")

    # 4. Country, State, Province border ribbons (continuous, antialiased, full mipmaps)
    _generate_border_ribbon(
        [t_dir / f"border_country_{i}.dds" for i in range(3)],
        width=256, height=128, num_mips=9,
        rgb=(22, 21, 24), max_alpha=225, core_half_px=13.0, feather_px=6.0,
    )
    _generate_border_ribbon(
        [t_dir / f"border_state_{i}.dds" for i in range(3)],
        width=128, height=64, num_mips=8,
        rgb=(28, 27, 30), max_alpha=115, core_half_px=5.0, feather_px=4.0,
    )
    _generate_border_ribbon(
        [t_dir / f"border_province_{i}.dds" for i in range(3)],
        width=64, height=32, num_mips=7,
        rgb=(24, 24, 26), max_alpha=75, core_half_px=2.0, feather_px=2.0,
    )


# ---------------------------------------------------------------------------
# Step 3: NotoSerifSC SemiBold CJK Map Font (mod/gfx/fonts/mapdh_{0..3}.{dds,fnt})
# ---------------------------------------------------------------------------

def _load_font_with_weight(path: Path, size: int, weight: int | None = None) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(path), size)
    if weight is not None:
        try:
            f.set_variation_by_axes([weight])
        except Exception:
            pass
    return f


def _glyph_signature(font: ImageFont.FreeTypeFont, ch: str) -> bytes:
    mask = font.getmask(ch, mode="L")
    return bytes(mask)


def generate_map_font() -> None:
    """Bake NotoSerifSC-VF.ttf (wght=600) across all 7,020 mapdh codepoints into 4x 2048x2048 DXT5."""
    out_dir = MOD_DIR / "gfx" / "fonts"
    out_dir.mkdir(parents=True, exist_ok=True)

    # Collect all 7,020 unique codepoints across legacy mapdh_0..3.fnt
    codepoints_set: set[int] = set()
    for i in range(4):
        txt = (RAW_DIR / "gfx" / "fonts" / f"mapdh_{i}.fnt").read_text(encoding="utf-8", errors="ignore")
        codepoints_set.update(int(m) for m in re.findall(r"char id=(\d+)", txt))
    codepoints = sorted(codepoints_set)
    print(f"[font] Baking {len(codepoints)} unique codepoints with NotoSerifSC-VF.ttf (wght=600)...")

    font_size = 44
    stroke_w = 2
    primary = _load_font_with_weight(FONTS_WIN_DIR / "NotoSerifSC-VF.ttf", font_size, weight=600)
    fallbacks: list[ImageFont.FreeTypeFont] = []
    for cand, wgt in [("NotoSansSC-VF.ttf", 500), ("msyh.ttc", None), ("simsun.ttc", None)]:
        fp = FONTS_WIN_DIR / cand
        if fp.is_file():
            try:
                fallbacks.append(_load_font_with_weight(fp, font_size, weight=wgt))
            except Exception:
                pass

    notdef_sig = _glyph_signature(primary, "\u0378")  # unassigned codepoint for .notdef detection
    ascent, descent = primary.getmetrics()
    y_trim = 8  # trim Noto top vertical padding so lineHeight=56, base=43 matches HOI4 ratio cleanly
    line_height = (ascent + descent) - y_trim
    base_val = ascent - y_trim

    # Measure every glyph and choose primary vs fallback font
    glyph_meta: list[tuple[int, int, int, int, int, int, int, ImageFont.FreeTypeFont]] = []
    fallback_used = 0
    for cp in codepoints:
        ch = chr(cp)
        f_use = primary
        if cp > 0x20 and _glyph_signature(primary, ch) == notdef_sig:
            for fb in fallbacks:
                fb_notdef = _glyph_signature(fb, "\u0378")
                if _glyph_signature(fb, ch) != fb_notdef:
                    f_use = fb
                    fallback_used += 1
                    break

        xadv = max(1, int(round(f_use.getlength(ch))))
        if cp == 0x20 or ch.isspace():
            glyph_meta.append((cp, 4, 4, 0, 0, 0, max(xadv, 12), f_use))
            continue

        bb = f_use.getbbox(ch, stroke_width=stroke_w)
        if not bb or bb[2] <= bb[0] or bb[3] <= bb[1]:
            glyph_meta.append((cp, 4, 4, 0, 0, 0, xadv, f_use))
            continue
        left, top, right, bottom = bb
        gw = right - left
        gh = bottom - top
        glyph_meta.append((cp, gw, gh, left, top, 1, xadv, f_use))

    # Height-sorted shelf packing across 4 pages of 2048x2048 (spacing=1)
    ATLAS_W, ATLAS_H = 2048, 2048
    sorted_glyphs = sorted(glyph_meta, key=lambda g: (-g[2], -g[1], g[0]))
    placements: list[list[tuple[int, int, int, int, int, int, int, int, int, ImageFont.FreeTypeFont]]] = [
        [] for _ in range(4)
    ]

    page, cx, cy, row_h = 0, 1, 1, 0
    for cp, gw, gh, left, top, drawable, xadv, f_use in sorted_glyphs:
        if cx + gw + 1 > ATLAS_W:
            cx = 1
            cy += row_h + 1
            row_h = 0
        if cy + gh + 1 > ATLAS_H:
            page += 1
            cx, cy, row_h = 1, 1, 0
            if page >= 4:
                raise RuntimeError(f"Font atlas overflow at codepoint U+{cp:04X} (size={font_size})")
        placements[page].append((cp, cx, cy, gw, gh, left, top, drawable, xadv, f_use))
        cx += gw + 1
        if gh > row_h:
            row_h = gh

    fill_rgba = (234, 226, 208, 255)    # #EAE2D0 warm archival ivory
    stroke_rgba = (16, 18, 22, 240)     # #101216 charcoal-ink halo

    total_dds_bytes = 0
    for p_idx in range(4):
        atlas = Image.new("RGBA", (ATLAS_W, ATLAS_H), (0, 0, 0, 0))
        draw = ImageDraw.Draw(atlas)

        # Sort entries by codepoint in .fnt output (matching standard BMFont convention)
        entries = sorted(placements[p_idx], key=lambda e: e[0])
        fnt_lines = [
            f'info face="Noto Serif SC SemiBold" size={font_size} bold=0 italic=0 charset="" unicode=1 stretchH=100 smooth=1 aa=1 padding=0,0,0,0 spacing=1,1 outline={stroke_w}',
            f"common lineHeight={line_height} base={base_val} scaleW={ATLAS_W} scaleH={ATLAS_H} pages=4 packed=0 alphaChnl=1 redChnl=0 greenChnl=0 blueChnl=0",
            f"chars count={len(codepoints)}",
        ]

        for cp, px, py, gw, gh, left, top, drawable, xadv, f_use in entries:
            if drawable:
                # Draw at (px - left, py - top) so glyph bbox lands cleanly inside [px..px+gw, py..py+gh]
                draw.text(
                    (px - left, py - top),
                    chr(cp),
                    font=f_use,
                    fill=fill_rgba,
                    stroke_width=stroke_w,
                    stroke_fill=stroke_rgba,
                )
                xoff = left
                yoff = top - y_trim
            else:
                xoff = 0
                yoff = 0
            fnt_lines.append(
                f"char id={cp:<5d} x={px:<5d} y={py:<5d} width={gw:<5d} height={gh:<5d} "
                f"xoffset={xoff:<5d} yoffset={yoff:<5d} xadvance={xadv:<5d} page={p_idx:<2d} chnl=15"
            )

        dds_path = out_dir / f"mapdh_{p_idx}.dds"
        fnt_path = out_dir / f"mapdh_{p_idx}.fnt"
        save_dds_2d(dds_path, atlas, fmt="DXT5", num_mips=1)
        fnt_path.write_bytes(("\n".join(fnt_lines) + "\n").encode("utf-8"))
        total_dds_bytes += dds_path.stat().st_size
        print(f"[font]   mapdh_{p_idx}: {len(entries)} glyphs, dds={dds_path.stat().st_size:,} B, fnt={fnt_path.stat().st_size:,} B")

    print(f"[font] Complete: {len(codepoints)} glyphs packed (fallback={fallback_used}), total DDS={total_dds_bytes/1_000_000:.2f} MB")


# ---------------------------------------------------------------------------
# Step 4: ALL 46 Direction A HUD Chrome + VP .dds Assets
# ---------------------------------------------------------------------------

# Palette Constants (Direction A — Archival War-Room, exact v1.0.0 frontend continuity)
COL_DEEP = (12, 16, 24)        # #0C1018 tooltip / recessed list
COL_TOOLTIP = (13, 17, 23)     # #0D1117 tooltip body
COL_PANEL = (20, 24, 31)       # #14181F standard obsidian-slate panel
COL_HEADER = (28, 34, 44)      # #1C222C elevated header / active surface
COL_ELEVATED = (34, 41, 53)    # #222935 button hover / top sheen
COL_BRASS_DARK = (112, 88, 46) # #70582E shadow brass bevel
COL_BRASS_MID = (144, 112, 56) # #907038 muted hairline brass
COL_BRASS = (197, 164, 103)    # #C5A467 primary brushed antique brass
COL_BRASS_HI = (228, 192, 112) # #E4C070 active/highlight antique gold
COL_CRIMSON = (96, 28, 24)     # #601C18 restrained framed imperial crimson CTA
COL_CRIMSON_HI = (118, 36, 30) # #76241E crimson highlight
COL_IVORY = (232, 225, 211)    # #E8E1D3 archival ivory


def _load_src_hud(rel: str) -> Image.Image:
    p_raw = RAW_DIR / rel
    if p_raw.is_file():
        return Image.open(p_raw).convert("RGBA")
    p_van = VAN_DIR / rel
    if p_van.is_file():
        return Image.open(p_van).convert("RGBA")
    raise FileNotFoundError(f"Source HUD texture not found in RAW or VAN: {rel}")


def _micro_grain(h: int, w: int, seed: int, amp: float = 2.5) -> np.ndarray:
    rng = np.random.default_rng(seed)
    # Subtle horizontal brushed-metal / slate grain
    g_raw = rng.normal(0.0, 1.0, (h, w)).astype(np.float32)
    g_horiz = (g_raw + np.roll(g_raw, 1, axis=1) + np.roll(g_raw, -1, axis=1)) / 3.0
    return (g_horiz * amp).astype(np.float32)


def _draw_deco_corners(
    arr: np.ndarray,
    x0: int,
    y0: int,
    x1: int,
    y1: int,
    arm: int = 8,
    col: tuple[int, int, int] = COL_BRASS,
    alpha: int = 255,
) -> None:
    """Draw crisp Art Deco L-bracket brass corner ticks inside [x0..x1, y0..y1]."""
    h, w, _ = arr.shape
    arm = max(2, min(arm, (x1 - x0) // 3, (y1 - y0) // 3))
    pts = [
        (x0, y0, 1, 1),
        (x1, y0, -1, 1),
        (x0, y1, 1, -1),
        (x1, y1, -1, -1),
    ]
    for cx, cy, sx, sy in pts:
        for d in range(arm):
            px, py = cx + sx * d, cy
            if 0 <= px < w and 0 <= py < h:
                arr[py, px, :3] = col
                arr[py, px, 3] = max(int(arr[py, px, 3]), alpha)
            px, py = cx, cy + sy * d
            if 0 <= px < w and 0 <= py < h:
                arr[py, px, :3] = col
                arr[py, px, 3] = max(int(arr[py, px, 3]), alpha)
        # Inner diagonal bevel pip
        bx, by = cx + sx * 2, cy + sy * 2
        if 0 <= bx < w and 0 <= by < h:
            arr[by, bx, :3] = COL_BRASS_HI
            arr[by, bx, 3] = max(int(arr[by, bx, 3]), alpha)


def _draw_rect_border(
    arr: np.ndarray,
    x0: int,
    y0: int,
    x1: int,
    y1: int,
    top_col: tuple[int, int, int],
    bot_col: tuple[int, int, int] | None = None,
    side_col: tuple[int, int, int] | None = None,
    alpha: int = 255,
) -> None:
    if bot_col is None:
        bot_col = top_col
    if side_col is None:
        side_col = tuple((a + b) // 2 for a, b in zip(top_col, bot_col))
    h, w, _ = arr.shape
    x0c, x1c = max(0, x0), min(w - 1, x1)
    y0c, y1c = max(0, y0), min(h - 1, y1)
    if x1c <= x0c or y1c <= y0c:
        return
    arr[y0c, x0c:x1c + 1, :3] = top_col
    arr[y0c, x0c:x1c + 1, 3] = alpha
    arr[y1c, x0c:x1c + 1, :3] = bot_col
    arr[y1c, x0c:x1c + 1, 3] = alpha
    arr[y0c + 1:y1c, x0c, :3] = side_col
    arr[y0c + 1:y1c, x0c, 3] = alpha
    arr[y0c + 1:y1c, x1c, :3] = side_col
    arr[y0c + 1:y1c, x1c, 3] = alpha


def _make_9slice_tile(
    src_rel: str,
    interior_rgb: tuple[int, int, int],
    frame_rgb: tuple[int, int, int],
    rim_outer: tuple[int, int, int],
    rim_inner: tuple[int, int, int] | None,
    frame_thickness: int,
    interior_alpha: int = 255,
    deco_corners: bool = True,
    blueprint_grid: bool = False,
    seed: int = 100,
) -> Image.Image:
    """Build a crisp obsidian-slate + brushed brass 9-slice tile preserving exact source shadow/alpha margin."""
    src_arr = np.asarray(_load_src_hud(src_rel))
    h, w, _ = src_arr.shape
    src_a = src_arr[:, :, 3]

    # Detect exact opaque bounding box from source alpha (preserves 3px/4px/5px drop-shadow margin!)
    opaque = src_a >= 220
    ys, xs = np.where(opaque)
    x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())

    out = np.zeros((h, w, 4), dtype=np.uint8)
    # Preserve exact original outer soft drop shadow in dark obsidian (0, 2, 6)
    shadow_mask = (src_a > 0) & (~opaque)
    out[shadow_mask, 0] = 4
    out[shadow_mask, 1] = 6
    out[shadow_mask, 2] = 10
    out[shadow_mask, 3] = src_a[shadow_mask]

    # Fill frame region
    grain = _micro_grain(h, w, seed, amp=2.2)
    yy = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    grad_shift = (0.5 - yy) * 5.0  # gentle vertical archival lighting

    fr = np.clip(frame_rgb[0] + grain + grad_shift, 0, 255)
    fg = np.clip(frame_rgb[1] + grain + grad_shift, 0, 255)
    fb = np.clip(frame_rgb[2] + grain + grad_shift, 0, 255)
    out[y0:y1 + 1, x0:x1 + 1, 0] = fr[y0:y1 + 1, x0:x1 + 1].astype(np.uint8)
    out[y0:y1 + 1, x0:x1 + 1, 1] = fg[y0:y1 + 1, x0:x1 + 1].astype(np.uint8)
    out[y0:y1 + 1, x0:x1 + 1, 2] = fb[y0:y1 + 1, x0:x1 + 1].astype(np.uint8)
    out[y0:y1 + 1, x0:x1 + 1, 3] = 255

    # Fill recessed interior
    ix0, iy0 = x0 + frame_thickness, y0 + frame_thickness
    ix1, iy1 = x1 - frame_thickness, y1 - frame_thickness
    if ix1 > ix0 and iy1 > iy0:
        ir = np.clip(interior_rgb[0] + grain * 0.8 + grad_shift * 0.5, 0, 255)
        ig = np.clip(interior_rgb[1] + grain * 0.8 + grad_shift * 0.5, 0, 255)
        ib = np.clip(interior_rgb[2] + grain * 0.8 + grad_shift * 0.5, 0, 255)
        out[iy0:iy1 + 1, ix0:ix1 + 1, 0] = ir[iy0:iy1 + 1, ix0:ix1 + 1].astype(np.uint8)
        out[iy0:iy1 + 1, ix0:ix1 + 1, 1] = ig[iy0:iy1 + 1, ix0:ix1 + 1].astype(np.uint8)
        out[iy0:iy1 + 1, ix0:ix1 + 1, 2] = ib[iy0:iy1 + 1, ix0:ix1 + 1].astype(np.uint8)
        out[iy0:iy1 + 1, ix0:ix1 + 1, 3] = interior_alpha

        if blueprint_grid:
            # Subtle cartographic war-room blueprint grid for Focus Tree / Diplomacy canvas
            for gx in range(ix0, ix1 + 1):
                if (gx - ix0) % 16 == 0:
                    out[iy0:iy1 + 1, gx, :3] = np.clip(out[iy0:iy1 + 1, gx, :3].astype(np.int16) + [7, 9, 13], 0, 255).astype(np.uint8)
            for gy in range(iy0, iy1 + 1):
                if (gy - iy0) % 16 == 0:
                    out[gy, ix0:ix1 + 1, :3] = np.clip(out[gy, ix0:ix1 + 1, :3].astype(np.int16) + [7, 9, 13], 0, 255).astype(np.uint8)
            # Subtle brass intersection pips every 32px
            for gy in range(iy0, iy1 + 1, 32):
                for gx in range(ix0, ix1 + 1, 32):
                    out[gy, gx, :3] = (44, 42, 36)

        # Recessed inner shadow along top/left edge of interior
        _draw_rect_border(out, ix0, iy0, ix1, iy1, (6, 8, 12), (18, 22, 28), (9, 12, 17), alpha=interior_alpha)

    # Outer brass rim
    rim_bot = tuple(max(0, int(c * 0.72)) for c in rim_outer)
    rim_side = tuple(max(0, int(c * 0.86)) for c in rim_outer)
    _draw_rect_border(out, x0, y0, x1, y1, rim_outer, rim_bot, rim_side, alpha=255)

    # Inner brass hairline
    if rim_inner is not None and frame_thickness >= 3:
        _draw_rect_border(
            out,
            x0 + frame_thickness - 1,
            y0 + frame_thickness - 1,
            x1 - frame_thickness + 1,
            y1 - frame_thickness + 1,
            rim_inner,
            tuple(max(0, int(c * 0.78)) for c in rim_inner),
            tuple(max(0, int(c * 0.88)) for c in rim_inner),
            alpha=255,
        )

    if deco_corners:
        _draw_deco_corners(out, x0, y0, x1, y1, arm=min(10, max(5, frame_thickness + 2)), col=COL_BRASS_HI)

    return Image.fromarray(out, mode="RGBA")


def _make_button_panel(
    w: int,
    h: int,
    base_rgb: tuple[int, int, int],
    top_rgb: tuple[int, int, int],
    border_rgb: tuple[int, int, int],
    inner_border_rgb: tuple[int, int, int] | None = None,
    left_bar_rgb: tuple[int, int, int] | None = None,
    alpha_mask: np.ndarray | None = None,
    deco_corners: bool = True,
    contour_border: bool = False,
    seed: int = 200,
) -> np.ndarray:
    """Create a sleek Art Deco obsidian/crimson/brass panel or button frame."""
    out = np.zeros((h, w, 4), dtype=np.uint8)
    t = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    grain = _micro_grain(h, w, seed, amp=1.8)

    for c in range(3):
        val = top_rgb[c] * (1.0 - t) + base_rgb[c] * t + grain
        out[:, :, c] = np.clip(np.round(val), 0, 255).astype(np.uint8)
    out[:, :, 3] = 255

    # Determine bounding box inside mask if transparent margins exist
    if alpha_mask is not None:
        opaque = alpha_mask >= 180
        if opaque.any():
            ys, xs = np.where(opaque)
            x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())
        else:
            x0, y0, x1, y1 = 0, 0, w - 1, h - 1
    else:
        opaque = np.ones((h, w), dtype=bool)
        x0, y0, x1, y1 = 0, 0, w - 1, h - 1

    # Top subtle specular highlight line
    if y1 - y0 >= 6:
        out[y0 + 1, x0 + 2:x1 - 1, :3] = np.clip(
            out[y0 + 1, x0 + 2:x1 - 1, :3].astype(np.int16) + 18, 0, 255
        ).astype(np.uint8)

    if left_bar_rgb is not None and x1 - x0 >= 12:
        out[y0 + 2:y1 - 1, x0 + 2:x0 + 5, :3] = left_bar_rgb

    if contour_border and alpha_mask is not None:
        # True silhouette-conforming 1px brushed-brass outer rim + 1px inner bevel for rounded pills/buttons
        def _erode1(m: np.ndarray) -> np.ndarray:
            e = (
                m
                & np.roll(m, 1, axis=0)
                & np.roll(m, -1, axis=0)
                & np.roll(m, 1, axis=1)
                & np.roll(m, -1, axis=1)
            )
            e[0, :] = False
            e[-1, :] = False
            e[:, 0] = False
            e[:, -1] = False
            return e

        e1 = _erode1(opaque)
        e2 = _erode1(e1)
        rim1 = opaque & (~e1)
        rim2 = e1 & (~e2)
        yy_f = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
        rim_shade = 1.05 - 0.30 * yy_f
        for c in range(3):
            col_c = np.clip(np.round(border_rgb[c] * rim_shade), 0, 255).astype(np.uint8)
            out[:, :, c] = np.where(rim1, col_c, out[:, :, c])
        if inner_border_rgb is not None:
            for c in range(3):
                out[:, :, c] = np.where(rim2, inner_border_rgb[c], out[:, :, c])
    else:
        # Rectangular Art Deco brushed brass bevel
        border_bot = tuple(max(0, int(c * 0.68)) for c in border_rgb)
        border_side = tuple(max(0, int(c * 0.84)) for c in border_rgb)
        _draw_rect_border(out, x0, y0, x1, y1, border_rgb, border_bot, border_side)
        if inner_border_rgb is not None and (x1 - x0) >= 8 and (y1 - y0) >= 8:
            _draw_rect_border(out, x0 + 1, y0 + 1, x1 - 1, y1 - 1, inner_border_rgb, inner_border_rgb, inner_border_rgb)
        if deco_corners and (x1 - x0) >= 20 and (y1 - y0) >= 16:
            _draw_deco_corners(out, x0, y0, x1, y1, arm=min(7, (y1 - y0) // 4), col=COL_BRASS_HI)

    if alpha_mask is not None:
        # Preserve original silhouette and smooth outer drop shadows
        shadow_m = (alpha_mask > 0) & (alpha_mask < 180)
        out[shadow_m, :3] = (5, 7, 11)
        out[:, :, 3] = alpha_mask

    return out


def _regrade_structural_hud(
    src_rel: str,
    tint_rgb: tuple[float, float, float] = (20.0, 25.0, 34.0),
    highlight_rgb: tuple[float, float, float] = (197.0, 164.0, 103.0),
    kill_red: bool = True,
    add_brass_edge: bool = True,
    frame_tints: list[tuple[tuple[float, float, float], tuple[float, float, float]]] | None = None,
    rim_from_first_frame: bool = False,
) -> Image.Image:
    """Re-grade complex shaped HUD sprites (pol_view_bg, topbar, stateview, theater, army bar)
    into Direction A Obsidian-Slate + Brushed Antique Brass while preserving 100% of original
    cutouts, recessed slots, bevel shading, and exact alpha silhouette."""
    src = np.asarray(_load_src_hud(src_rel))
    h, w, _ = src.shape
    out = np.empty_like(src)

    nf = len(frame_tints) if frame_tints else 1
    fw = w // nf

    for fi in range(nf):
        x_s, x_e = fi * fw, (fi + 1) * fw if fi < nf - 1 else w
        sub = src[:, x_s:x_e].astype(np.float32)
        a = sub[:, :, 3]
        r, g, b = sub[:, :, 0], sub[:, :, 1], sub[:, :, 2]

        # Perceptual luminance preserving exact original bevels, rivets, recessed slots & dividers
        lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0

        # Detect bright border/trim bevels vs dark slate body
        # Normalize luminance curve so dark DH brown/grey maps into crisp obsidian-slate #0C1018..#262E3B
        # and brighter bevels/trim ridges gently catch warm antique brass #907038..#C5A467
        base_t, hi_t = frame_tints[fi] if frame_tints else (tint_rgb, highlight_rgb)

        # Compute local gradient magnitude to catch panel bevel edges & divider seams
        gx = np.abs(np.diff(lum, axis=1, prepend=lum[:, :1]))
        gy = np.abs(np.diff(lum, axis=0, prepend=lum[:1, :]))
        edge_mag = np.clip((gx + gy) * 3.0, 0.0, 1.0)

        # Body slate curve: shadows stay deep (#090C12), midtones map smoothly to obsidian-slate
        body_scale = np.clip((lum ** 0.85) * 2.4, 0.25, 2.2)
        nr = base_t[0] * body_scale
        ng = base_t[1] * body_scale
        nb = base_t[2] * body_scale

        # Brushed antique-brass sheen on higher-luminance trim ridges & bevel highlights
        trim_w = np.clip((lum - 0.22) / 0.45, 0.0, 1.0) * (0.45 + 0.55 * edge_mag)
        if not add_brass_edge:
            trim_w *= 0.25
        nr = nr * (1.0 - trim_w) + hi_t[0] * (0.55 + 0.45 * lum) * trim_w
        ng = ng * (1.0 - trim_w) + hi_t[1] * (0.55 + 0.45 * lum) * trim_w
        nb = nb * (1.0 - trim_w) + hi_t[2] * (0.55 + 0.45 * lum) * trim_w

        # If kill_red is False, we could keep original hue; here we ALWAYS kill DH's muddy maroon/brown
        if not kill_red:
            pass

        # Crisp 1px antique-brass accent along the outer opaque silhouette boundary
        if add_brass_edge:
            # A frame whose alpha fades through 200 would get a rim line across its middle.
            op = (src[:, :fw, 3] if rim_from_first_frame else a) >= 200
            eroded = (
                op
                & np.roll(op, 1, axis=0)
                & np.roll(op, -1, axis=0)
                & np.roll(op, 1, axis=1)
                & np.roll(op, -1, axis=1)
            )
            # Don't wrap edges across image borders
            eroded[0, :] = False
            eroded[-1, :] = False
            eroded[:, 0] = False
            eroded[:, -1] = False
            rim = op & (~eroded)
            nr[rim] = nr[rim] * 0.25 + hi_t[0] * 0.75
            ng[rim] = ng[rim] * 0.25 + hi_t[1] * 0.75
            nb[rim] = nb[rim] * 0.25 + hi_t[2] * 0.75

        sub_out = np.empty((h, x_e - x_s, 4), dtype=np.uint8)
        sub_out[:, :, 0] = np.clip(np.round(nr), 0, 255).astype(np.uint8)
        sub_out[:, :, 1] = np.clip(np.round(ng), 0, 255).astype(np.uint8)
        sub_out[:, :, 2] = np.clip(np.round(nb), 0, 255).astype(np.uint8)
        sub_out[:, :, 3] = np.clip(np.round(a), 0, 255).astype(np.uint8)
        out[:, x_s:x_e] = sub_out

    return Image.fromarray(out, mode="RGBA")


def _generate_vp_strip(out_path: Path) -> None:
    """Generate Direction A Art Deco cartographic VP strip (580x27, 20 frames x 29x27).
    5 allegiances x 4 tiers:
      frames  0..4 : Capitals  (5-point star inside obsidian diamond with brushed brass rim)
      frames  5..9 : Major VP  (brass-rimmed Art Deco diamond/square badge)
      frames 10..14: Medium VP (muted brass-rimmed octagon)
      frames 15..19: Small VP  (crisp obsidian-rimmed ivory/allegiance dot)
    Allegiance order verified from Vanilla onmap_victorypoints_strip.dds:
      0=Enemy, 1=Allied, 2=Ours, 3=Neutral/Subject, 4=Other
    """
    nf, fw, fh = 20, 29, 27
    scale = 4  # 4x supersampled anti-aliasing!
    canvas = Image.new("RGBA", (nf * fw * scale, fh * scale), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)

    # Direction A archival allegiance colors (crisp contrast against muted map colors!)
    allegiance_fills = [
        (206, 86, 82, 255),    # 0 Enemy: archival crimson-vermilion
        (106, 162, 212, 255),  # 1 Allied: horizon steel-azure
        (232, 198, 114, 255),  # 2 Ours: radiant antique gold (matches v1.0.0 brass!)
        (214, 200, 164, 255),  # 3 Neutral: warm archival parchment-ivory
        (194, 194, 198, 255),  # 4 Other: brushed silver-ivory
    ]
    obsidian = (16, 20, 28, 245)
    shadow = (6, 8, 12, 160)
    brass_rim = (197, 164, 103, 255)
    brass_hi = (232, 202, 128, 255)
    dark_rim = (20, 24, 32, 255)

    for idx in range(nf):
        tier = idx // 5
        alg = idx % 5
        fill = allegiance_fills[alg]
        cx = (idx * fw + fw / 2.0) * scale
        cy = (fh / 2.0) * scale

        if tier == 0:
            # Capital: outer shadow diamond -> brass diamond -> obsidian diamond -> crisp 5-point star
            def _diamond(rad: float, dy: float = 0.0) -> list[tuple[float, float]]:
                return [(cx, cy - rad + dy), (cx + rad, cy + dy), (cx, cy + rad + dy), (cx - rad, cy + dy)]

            draw.polygon(_diamond(11.6 * scale, dy=1.2 * scale), fill=shadow)
            draw.polygon(_diamond(11.2 * scale), fill=brass_hi if alg == 2 else brass_rim)
            draw.polygon(_diamond(9.2 * scale), fill=obsidian)

            # 5-point star in allegiance color
            pts: list[tuple[float, float]] = []
            r_out, r_in = 6.6 * scale, 2.9 * scale
            for k in range(10):
                ang = -math.pi / 2.0 + k * math.pi / 5.0
                r = r_out if k % 2 == 0 else r_in
                pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
            draw.polygon(pts, fill=fill)

        elif tier == 1:
            # Major VP: Art Deco brass-rimmed square inside rotated accent frame
            r_s = 7.4 * scale
            draw.rectangle([cx - r_s, cy - r_s + 1.0 * scale, cx + r_s, cy + r_s + 1.0 * scale], fill=shadow)
            draw.rectangle([cx - r_s, cy - r_s, cx + r_s, cy + r_s], fill=brass_rim)
            r_in = 5.6 * scale
            draw.rectangle([cx - r_in, cy - r_in, cx + r_in, cy + r_in], fill=obsidian)
            r_core = 3.8 * scale
            draw.rectangle([cx - r_core, cy - r_core, cx + r_core, cy + r_core], fill=fill)

        elif tier == 2:
            # Medium VP: crisp brass-rimmed octagon
            def _oct(rad: float, dy: float = 0.0) -> list[tuple[float, float]]:
                return [
                    (cx + math.cos(math.pi / 8 + k * math.pi / 4) * rad, cy + dy + math.sin(math.pi / 8 + k * math.pi / 4) * rad)
                    for k in range(8)
                ]

            draw.polygon(_oct(6.2 * scale, dy=0.8 * scale), fill=shadow)
            draw.polygon(_oct(6.0 * scale), fill=brass_rim)
            draw.polygon(_oct(4.3 * scale), fill=obsidian)
            draw.polygon(_oct(3.0 * scale), fill=fill)

        else:
            # Small VP: refined obsidian-rimmed archival dot
            r_sh = 4.4 * scale
            draw.ellipse([cx - r_sh, cy - r_sh + 0.8 * scale, cx + r_sh, cy + r_sh + 0.8 * scale], fill=shadow)
            r_out = 4.2 * scale
            draw.ellipse([cx - r_out, cy - r_out, cx + r_out, cy + r_out], fill=dark_rim)
            r_rim = 3.2 * scale
            draw.ellipse([cx - r_rim, cy - r_rim, cx + r_rim, cy + r_rim], fill=brass_rim)
            r_in = 2.2 * scale
            draw.ellipse([cx - r_in, cy - r_in, cx + r_in, cy + r_in], fill=fill)

    final = canvas.resize((nf * fw, fh), Image.Resampling.LANCZOS)
    save_dds_2d(out_path, final, fmt="DXT5", num_mips=1)


def _generate_add_pol_idea_button(out_path: Path) -> None:
    """Generate Direction A 63x63 Art Deco octagonal beveled brass-obsidian advisor medallion."""
    src_a = np.asarray(_load_src_hud("gfx/interface/add_pol_idea_button.dds"))[:, :, 3]
    h, w = src_a.shape
    scale = 4
    canvas = Image.new("RGBA", (w * scale, h * scale), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    cx, cy = (w / 2.0) * scale, (h / 2.0) * scale

    def _oct(rad: float, dy: float = 0.0) -> list[tuple[float, float]]:
        return [
            (cx + math.cos(math.pi / 8 + k * math.pi / 4) * rad, cy + dy + math.sin(math.pi / 8 + k * math.pi / 4) * rad)
            for k in range(8)
        ]

    # Soft outer shadow -> outer brass bezel -> dark obsidian body -> inner thin brass ring -> subtle '+' emblem
    draw.polygon(_oct(27.5 * scale, dy=1.5 * scale), fill=(5, 7, 11, 140))
    draw.polygon(_oct(26.5 * scale), fill=(*COL_BRASS_DARK, 255))
    draw.polygon(_oct(25.2 * scale), fill=(*COL_BRASS, 255))
    draw.polygon(_oct(23.5 * scale), fill=(*COL_PANEL, 255))
    draw.polygon(_oct(20.5 * scale), fill=(*COL_DEEP, 255))
    draw.polygon(_oct(20.5 * scale), outline=(*COL_BRASS_MID, 220), width=scale)

    # Crisp muted-brass '+' center icon
    arm = 7.5 * scale
    th = 1.6 * scale
    draw.rectangle([cx - arm, cy - th, cx + arm, cy + th], fill=(*COL_BRASS, 235))
    draw.rectangle([cx - th, cy - arm, cx + th, cy + arm], fill=(*COL_BRASS, 235))

    im = canvas.resize((w, h), Image.Resampling.LANCZOS)
    save_dds_2d(out_path, im, fmt="DXT5", num_mips=1)


def _generate_closebutton(out_path: Path) -> None:
    """Generate Direction A 32x33 Art Deco obsidian-brass close button (kills maroon!)."""
    w, h = 32, 33
    arr = _make_button_panel(
        w, h,
        base_rgb=(18, 22, 29),
        top_rgb=(32, 38, 49),
        border_rgb=COL_BRASS,
        inner_border_rgb=(12, 16, 22),
        deco_corners=False,
        seed=301,
    )
    # Draw crisp antialiased ivory-gold 'X' at 4x supersample
    ov = Image.new("RGBA", (w * 4, h * 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    pad = 9.5 * 4
    d.line([(pad, pad + 2), (w * 4 - pad, h * 4 - pad + 2)], fill=(6, 8, 12, 200), width=11)
    d.line([(w * 4 - pad, pad + 2), (pad, h * 4 - pad + 2)], fill=(6, 8, 12, 200), width=11)
    d.line([(pad, pad), (w * 4 - pad, h * 4 - pad)], fill=(*COL_BRASS_HI, 255), width=9)
    d.line([(w * 4 - pad, pad), (pad, h * 4 - pad)], fill=(*COL_BRASS_HI, 255), width=9)
    ov_s = ov.resize((w, h), Image.Resampling.LANCZOS)
    base_im = Image.fromarray(arr, mode="RGBA")
    base_im.alpha_composite(ov_s)
    save_dds_2d(out_path, base_im, fmt="DXT5", num_mips=1)


def _generate_date_pause_textures() -> None:
    """Re-skin date_pause_button_bg.dds (206x28) & date_pause_button.dds (412x28, 2f)
    preserving EXACT transparent regions (97.6% / 98.4% transparent!) so date text is never obscured."""
    # date_pause_button_bg.dds: tiny play indicator triangle -> brushed antique gold #E4C070
    src_bg = np.asarray(_load_src_hud("gfx/interface/date_pause_button_bg.dds"))
    out_bg = np.zeros_like(src_bg)
    a_bg = src_bg[:, :, 3]
    m_bg = a_bg > 0
    lum_bg = (0.299 * src_bg[:, :, 0] + 0.587 * src_bg[:, :, 1] + 0.114 * src_bg[:, :, 2]) / 255.0
    out_bg[m_bg, 0] = np.clip(COL_BRASS_HI[0] * (0.55 + 0.55 * lum_bg[m_bg]), 0, 255).astype(np.uint8)
    out_bg[m_bg, 1] = np.clip(COL_BRASS_HI[1] * (0.55 + 0.55 * lum_bg[m_bg]), 0, 255).astype(np.uint8)
    out_bg[m_bg, 2] = np.clip(COL_BRASS_HI[2] * (0.55 + 0.55 * lum_bg[m_bg]), 0, 255).astype(np.uint8)
    out_bg[:, :, 3] = a_bg
    save_dds_2d(MOD_DIR / "gfx/interface/date_pause_button_bg.dds", Image.fromarray(out_bg, mode="RGBA"), "DXT5", 1)

    # date_pause_button.dds (412x28, 2 frames): frame 0 stays 100% transparent; frame 1 paused indicator -> refined crimson-gold
    src_p = np.asarray(_load_src_hud("gfx/interface/date_pause_button.dds"))
    out_p = np.zeros_like(src_p)
    a_p = src_p[:, :, 3]
    m_p = a_p > 0
    lum_p = (0.299 * src_p[:, :, 0] + 0.587 * src_p[:, :, 1] + 0.114 * src_p[:, :, 2]) / 255.0
    # Warm framed crimson-amber alert glow instead of harsh neon pink-red
    out_p[m_p, 0] = np.clip(198.0 * (0.6 + 0.45 * lum_p[m_p]), 0, 255).astype(np.uint8)
    out_p[m_p, 1] = np.clip(74.0 * (0.6 + 0.45 * lum_p[m_p]), 0, 255).astype(np.uint8)
    out_p[m_p, 2] = np.clip(58.0 * (0.6 + 0.45 * lum_p[m_p]), 0, 255).astype(np.uint8)
    out_p[:, :, 3] = a_p
    save_dds_2d(MOD_DIR / "gfx/interface/date_pause_button.dds", Image.fromarray(out_p, mode="RGBA"), "DXT5", 1)


def _generate_topbar_rings(out_path: Path) -> None:
    """Re-chrome topbar_box_rings_DH.dds (865x27, 93.9% transparent) from rusty red-brown #6E2C23
    into brushed antique brass #C5A467 with subtle vertical metallic sheen, preserving 100% alpha geometry."""
    src = np.asarray(_load_src_hud("gfx/interface/topbar/topbar_box_rings_DH.dds"))
    h, w, _ = src.shape
    a = src[:, :, 3]
    lum = (0.299 * src[:, :, 0] + 0.587 * src[:, :, 1] + 0.114 * src[:, :, 2]) / 255.0
    yy = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    sheen = 1.12 - 0.34 * yy  # brighter brushed antique gold along top bevel, deeper bronze below

    out = np.zeros_like(src)
    m = a > 0
    scale = (0.68 + 0.48 * lum) * sheen
    out[m, 0] = np.clip(COL_BRASS[0] * scale[m], 0, 255).astype(np.uint8)
    out[m, 1] = np.clip(COL_BRASS[1] * scale[m], 0, 255).astype(np.uint8)
    out[m, 2] = np.clip(COL_BRASS[2] * scale[m], 0, 255).astype(np.uint8)
    out[:, :, 3] = a
    save_dds_2d(out_path, Image.fromarray(out, mode="RGBA"), "DXT5", 1)


def generate_hud() -> None:
    """Generate ALL 46 Direction A HUD chrome & VP .dds files in mod/gfx/interface/."""
    g = MOD_DIR / "gfx" / "interface"
    count = 0

    def _save(rel: str, im: Image.Image, uncompressed: bool = False) -> None:
        nonlocal count
        if uncompressed:
            rgba = im.convert("RGBA")
            w, h = rgba.size
            arr = np.asarray(rgba, dtype=np.uint8)
            bgra = arr[:, :, [2, 1, 0, 3]].tobytes()
            hdr = bytearray(128)
            struct.pack_into("<4s7I", hdr, 0, b"DDS ", 124, 0x100F, h, w, w * 4, 0, 1)
            struct.pack_into("<2I4s5I", hdr, 76, 32, 0x41, b"\x00\x00\x00\x00", 32, 0x00FF0000, 0x0000FF00, 0x000000FF, 0xFF000000)
            struct.pack_into("<4I", hdr, 108, 0x1000, 0, 0, 0)
            out_p = MOD_DIR / rel
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_bytes(bytes(hdr) + bgra)
        else:
            save_dds_2d(MOD_DIR / rel, im, fmt="DXT5", num_mips=1)
        count += 1

    # ---- TIER 1: Universal Core Chrome (14 .dds) ----
    # 1. Tooltips: Deep obsidian #0D1117 (94% opaque) + 1px brushed brass hairline #9C7E46 (kills 47% maroon!)
    _save(
        "gfx/interface/tiles/tiles_dialog.dds",
        _make_9slice_tile(
            "gfx/interface/tiles/tiles_dialog.dds",
            interior_rgb=COL_TOOLTIP,
            frame_rgb=(20, 24, 32),
            rim_outer=(156, 126, 70),  # #9C7E46 brushed brass hairline
            rim_inner=None,
            frame_thickness=2,
            interior_alpha=240,
            deco_corners=True,
            seed=101,
        ),
    )

    # 2. Panel Header Bar (543x41): Elevated obsidian-slate #1C222C + brushed brass double-rule + corner ticks
    hdr_src = np.asarray(_load_src_hud("gfx/interface/header_bg.dds"))
    hdr_arr = _make_button_panel(
        hdr_src.shape[1], hdr_src.shape[0],
        base_rgb=(22, 27, 36),
        top_rgb=(36, 43, 56),
        border_rgb=COL_BRASS,
        inner_border_rgb=(14, 18, 25),
        alpha_mask=hdr_src[:, :, 3],
        deco_corners=True,
        seed=102,
    )
    # Add signature bottom antique-gold rule inside header
    hdr_arr[-3, 6:-6, :3] = COL_BRASS_MID
    _save("gfx/interface/header_bg.dds", Image.fromarray(hdr_arr, mode="RGBA"))

    # 3. Close button (32x33)
    _generate_closebutton(g / "closebutton.dds")
    count += 1

    # 4..11. 9-slice universal panel tiles (8 files)
    _save(
        "gfx/interface/tiles/tiled_plain_bg.dds",
        _make_9slice_tile(
            "gfx/interface/tiles/tiled_plain_bg.dds",
            interior_rgb=COL_PANEL, frame_rgb=(24, 29, 38),
            rim_outer=COL_BRASS_MID, rim_inner=COL_BRASS_DARK,
            frame_thickness=4, deco_corners=True, seed=104,
        ),
    )
    _save(
        "gfx/interface/tiles/tiled_plain_bg2.dds",
        _make_9slice_tile(
            "gfx/interface/tiles/tiled_plain_bg2.dds",
            interior_rgb=(17, 21, 28), frame_rgb=(22, 27, 36),
            rim_outer=(116, 92, 50), rim_inner=None,
            frame_thickness=3, deco_corners=False, seed=105,
        ),
    )
    _save(
        "gfx/interface/tiles/tiled_bg.dds",
        _make_9slice_tile(
            "gfx/interface/tiles/tiled_bg.dds",
            interior_rgb=(14, 18, 25), frame_rgb=COL_HEADER,
            rim_outer=COL_BRASS, rim_inner=COL_BRASS_MID,
            frame_thickness=8, deco_corners=True, seed=106,
        ),
    )
    _save(
        "gfx/interface/tiles/tiled_window_1b_border.dds",
        _make_9slice_tile(
            "gfx/interface/tiles/tiled_window_1b_border.dds",
            interior_rgb=COL_DEEP, frame_rgb=COL_HEADER,
            rim_outer=COL_BRASS_MID, rim_inner=COL_BRASS,
            frame_thickness=9, deco_corners=True, seed=107,
        ),
    )
    _save(
        "gfx/interface/tiles/tiled_window2_1b_border.dds",
        _make_9slice_tile(
            "gfx/interface/tiles/tiled_window2_1b_border.dds",
            interior_rgb=COL_PANEL, frame_rgb=COL_HEADER,
            rim_outer=COL_BRASS_MID, rim_inner=COL_BRASS,
            frame_thickness=9, deco_corners=True, seed=108,
        ),
    )
    _save(
        "gfx/interface/tiles/tiled_window2_1b_border_black.dds",
        _make_9slice_tile(
            "gfx/interface/tiles/tiled_window2_1b_border_black.dds",
            interior_rgb=COL_DEEP, frame_rgb=(22, 27, 36),
            rim_outer=COL_BRASS_DARK, rim_inner=COL_BRASS_MID,
            frame_thickness=9, deco_corners=True, seed=109,
        ),
    )
    _save(
        "gfx/interface/tiles/tiled_window_1b_thin_border.dds",
        _make_9slice_tile(
            "gfx/interface/tiles/tiled_window_1b_thin_border.dds",
            interior_rgb=(11, 15, 22), frame_rgb=(24, 30, 40),
            rim_outer=COL_BRASS, rim_inner=None,
            frame_thickness=4, deco_corners=True, seed=110,
        ),
    )
    _save(
        "gfx/interface/tiles/tiled_window_thin_border.dds",
        _make_9slice_tile(
            "gfx/interface/tiles/tiled_window_thin_border.dds",
            interior_rgb=(10, 14, 20), frame_rgb=(22, 27, 36),
            rim_outer=COL_BRASS_MID, rim_inner=None,
            frame_thickness=3, deco_corners=True, seed=111,
        ),
    )

    # 12..14. Standard 123x36 buttons (normal obsidian-brass, framed crimson CTA, muted disabled slate)
    btn_a = np.asarray(_load_src_hud("gfx/interface/button_123x34.dds"))[:, :, 3]
    _save(
        "gfx/interface/button_123x34.dds",
        Image.fromarray(
            _make_button_panel(
                123, 36, base_rgb=(23, 28, 37), top_rgb=(36, 43, 55),
                border_rgb=COL_BRASS, inner_border_rgb=(14, 18, 25),
                alpha_mask=btn_a, contour_border=True, seed=112,
            ),
            mode="RGBA",
        ),
    )
    _save(
        "gfx/interface/button_123x34_red.dds",
        Image.fromarray(
            _make_button_panel(
                123, 36, base_rgb=(76, 21, 19), top_rgb=(108, 32, 28),
                border_rgb=COL_BRASS, inner_border_rgb=(54, 16, 15),
                alpha_mask=btn_a, contour_border=True, seed=113,
            ),
            mode="RGBA",
        ),
    )
    _save(
        "gfx/interface/button_123x34_grey.dds",
        Image.fromarray(
            _make_button_panel(
                123, 36, base_rgb=(20, 23, 29), top_rgb=(28, 33, 41),
                border_rgb=(110, 102, 86), inner_border_rgb=(14, 16, 20),
                alpha_mask=btn_a, deco_corners=False, contour_border=True, seed=114,
            ),
            mode="RGBA",
        ),
    )

    # ---- TIER 2: Always-On HUD, Politics & VPs (15 .dds) ----
    # 15..16. Topbar shaped backgrounds (preserve exact cutouts; background_extended uses transparencecheck = yes -> MUST stay uncompressed A8R8G8B8!)
    _save("gfx/interface/topbar/background_extended.dds", _regrade_structural_hud("gfx/interface/topbar/background_extended.dds", (17.0, 21.0, 29.0), (197.0, 164.0, 103.0)), uncompressed=True)
    _save("gfx/interface/topbar/armyoverview_buttons_bg.dds", _regrade_structural_hud("gfx/interface/topbar/armyoverview_buttons_bg.dds", (18.0, 22.0, 30.0), (197.0, 164.0, 103.0)))

    # 17. Topbar box rings (865x27): kills rusty red-brown #6E2C23 -> brushed antique brass!
    _generate_topbar_rings(g / "topbar" / "topbar_box_rings_DH.dds")
    count += 1

    # 18..22. Topbar recessed stat boxes
    for box_name in [
        "topbar_small_box_DH.dds",
        "topbar_middle_box_DH.dds",
        "topbar_second_box_DH.dds",
        "topbar_long_box_DH.dds",
        "topbar_nuke_box.dds",
    ]:
        rel = f"gfx/interface/topbar/{box_name}"
        src_b = np.asarray(_load_src_hud(rel))
        arr_b = _make_button_panel(
            src_b.shape[1], src_b.shape[0],
            base_rgb=(11, 15, 22), top_rgb=(17, 22, 30),
            border_rgb=COL_BRASS_MID, inner_border_rgb=(7, 10, 15),
            alpha_mask=src_b[:, :, 3], deco_corners=False, seed=210 + count,
        )
        _save(rel, Image.fromarray(arr_b, mode="RGBA"))

    # 23..24. Date pause indicator textures (preserving exact transparent geometry!)
    _generate_date_pause_textures()
    count += 2

    # 25. Politics panel main background (547x534): structural regrade preserves portrait/flag/piechart slots!
    _save(
        "gfx/interface/pol_view_bg.dds",
        _regrade_structural_hud("gfx/interface/pol_view_bg.dds", (18.0, 22.0, 30.0), (197.0, 164.0, 103.0)),
    )

    # 26. National Focus CTA Button (711x83, 3 frames x 237x83): restrained framed imperial crimson + antique gold!
    ng_w, ng_h, ng_nf = 711, 83, 3
    ng_fw = ng_w // ng_nf
    ng_arr = np.zeros((ng_h, ng_w, 4), dtype=np.uint8)
    ng_specs = [
        # Frame 0: Normal — framed imperial crimson #601C18 bounded by antique brass #C5A467
        ((78, 22, 19), (108, 32, 28), COL_BRASS, (144, 112, 56)),
        # Frame 1: Hover / Highlight — elevated crimson-gold shimmer
        ((94, 28, 24), (128, 40, 34), COL_BRASS_HI, COL_BRASS),
        # Frame 2: Active / Selected — deep obsidian-slate + radiant gold trim
        ((24, 30, 40), (38, 46, 60), COL_BRASS_HI, COL_BRASS),
    ]
    for fi, (b_c, t_c, bd_c, ib_c) in enumerate(ng_specs):
        sub = _make_button_panel(
            ng_fw, ng_h, base_rgb=b_c, top_rgb=t_c,
            border_rgb=bd_c, inner_border_rgb=ib_c, deco_corners=True, seed=230 + fi,
        )
        # Double Art Deco inner hairline accent inset by 4px
        _draw_rect_border(sub, 4, 4, ng_fw - 5, ng_h - 5, COL_BRASS_DARK, COL_BRASS_DARK, COL_BRASS_DARK)
        ng_arr[:, fi * ng_fw:(fi + 1) * ng_fw] = sub
    _save("gfx/interface/add_national_goal_button.dds", Image.fromarray(ng_arr, mode="RGBA"))

    # 27. Politics advisor category header (526x67)
    cat_src = np.asarray(_load_src_hud("gfx/interface/category_header.dds"))
    cat_arr = _make_button_panel(
        cat_src.shape[1], cat_src.shape[0],
        base_rgb=(17, 21, 28), top_rgb=(26, 32, 42),
        border_rgb=COL_BRASS_MID, inner_border_rgb=(10, 14, 20),
        left_bar_rgb=COL_BRASS,
        alpha_mask=cat_src[:, :, 3], deco_corners=True, seed=240,
    )
    _save("gfx/interface/category_header.dds", Image.fromarray(cat_arr, mode="RGBA"))

    # 28. Advisor empty slot medallion (63x63): Art Deco octagonal obsidian + antique brass
    _generate_add_pol_idea_button(g / "add_pol_idea_button.dds")
    count += 1

    # 29. Victory Points strip (580x27, 20 frames x 29x27)
    _generate_vp_strip(g / "onmap_victorypoints_strip.dds")
    count += 1

    # ---- TIER 3: Secondary Panels (17 .dds) ----
    # 30..32. Focus Tree Nodes (164x54 each, true contour-conforming brushed brass pill outline!)
    f_alpha = np.asarray(_load_src_hud("gfx/interface/focus_unavailable_bg.dds"))[:, :, 3]
    _save(
        "gfx/interface/focus_unavailable_bg.dds",
        Image.fromarray(
            _make_button_panel(
                164, 54, base_rgb=(15, 18, 24), top_rgb=(25, 30, 40),
                border_rgb=(112, 100, 78), inner_border_rgb=(11, 14, 19),
                alpha_mask=f_alpha, deco_corners=False, contour_border=True, seed=310,
            ),
            mode="RGBA",
        ),
    )
    _save(
        "gfx/interface/focus_can_start_bg.dds",
        Image.fromarray(
            _make_button_panel(
                164, 54, base_rgb=(22, 28, 38), top_rgb=(36, 44, 58),
                border_rgb=COL_BRASS, inner_border_rgb=COL_BRASS_DARK,
                alpha_mask=f_alpha, deco_corners=False, contour_border=True, seed=311,
            ),
            mode="RGBA",
        ),
    )
    _save(
        "gfx/interface/focus_completed_bg.dds",
        Image.fromarray(
            _make_button_panel(
                164, 54, base_rgb=(36, 33, 25), top_rgb=(58, 51, 35),
                border_rgb=COL_BRASS_HI, inner_border_rgb=COL_BRASS,
                alpha_mask=f_alpha, deco_corners=False, contour_border=True, seed=312,
            ),
            mode="RGBA",
        ),
    )

    # 33. tiled_bg_very_small.dds (96x96): subtle war-room blueprint grid behind Focus Tree & Diplomacy!
    _save(
        "gfx/interface/tiles/tiled_bg_very_small.dds",
        _make_9slice_tile(
            "gfx/interface/tiles/tiled_bg_very_small.dds",
            interior_rgb=(14, 19, 27), frame_rgb=COL_HEADER,
            rim_outer=COL_BRASS_MID, rim_inner=COL_BRASS_DARK,
            frame_thickness=7, deco_corners=True, blueprint_grid=True, seed=313,
        ),
    )

    # 34..35. Decisions Chrome (kills maroon #AF1516 decision cards!)
    dcat_src = np.asarray(_load_src_hud("gfx/interface/decisionview/category_header_bg.dds"))
    _save(
        "gfx/interface/decisionview/category_header_bg.dds",
        Image.fromarray(
            _make_button_panel(
                dcat_src.shape[1], dcat_src.shape[0],
                base_rgb=(20, 25, 34), top_rgb=(32, 39, 52),
                border_rgb=COL_BRASS, inner_border_rgb=(12, 16, 22),
                left_bar_rgb=COL_BRASS_HI,
                alpha_mask=dcat_src[:, :, 3], deco_corners=True, seed=314,
            ),
            mode="RGBA",
        ),
    )

    ditem_src = np.asarray(_load_src_hud("gfx/interface/decisionview/decision_item_bg.dds"))
    di_h, di_w = ditem_src.shape[:2]
    di_fw = di_w // 3
    di_out = np.zeros_like(ditem_src)
    di_specs = [
        # Frame 0: Unavailable / passive dark obsidian
        ((15, 19, 26), (22, 27, 36), (92, 80, 56), (11, 14, 20), (88, 76, 52)),
        # Frame 1: Available / active — obsidian-slate + radiant antique brass (replaces harsh maroon #AF1516!)
        ((23, 29, 39), (34, 42, 55), COL_BRASS, (16, 20, 28), COL_BRASS_HI),
        # Frame 2: Mission / timed / selected — deep warm slate + bright gold accent
        ((28, 32, 40), (42, 46, 56), COL_BRASS_HI, COL_BRASS_DARK, (216, 174, 88)),
    ]
    for fi, (bc, tc, bdc, ibc, lbc) in enumerate(di_specs):
        a_sub = ditem_src[:, fi * di_fw:(fi + 1) * di_fw, 3]
        di_out[:, fi * di_fw:(fi + 1) * di_fw] = _make_button_panel(
            di_fw, di_h, base_rgb=bc, top_rgb=tc,
            border_rgb=bdc, inner_border_rgb=ibc, left_bar_rgb=lbc,
            alpha_mask=a_sub, deco_corners=False, seed=320 + fi,
        )
    _save("gfx/interface/decisionview/decision_item_bg.dds", Image.fromarray(di_out, mode="RGBA"))

    # 36..39. Theater Sidebar (multi-frame priority states harmonized to archival war-room palette)
    _save(
        "gfx/interface/theater/theater_group_bg.dds",
        _regrade_structural_hud(
            "gfx/interface/theater/theater_group_bg.dds",
            frame_tints=[
                ((20.0, 25.0, 34.0), (197.0, 164.0, 103.0)),  # f0 default obsidian-brass
                ((24.0, 30.0, 38.0), (168.0, 156.0, 130.0)),  # f1 low priority
                ((20.0, 34.0, 32.0), (138.0, 178.0, 136.0)),  # f2 medium archival sage
                ((20.0, 30.0, 44.0), (132.0, 168.0, 204.0)),  # f3 high steel-azure
                ((42.0, 22.0, 22.0), (212.0, 166.0, 96.0)),   # f4 critical framed crimson-brass
            ],
        ),
    )
    _save(
        "gfx/interface/theater/assign_group_button.dds",
        _regrade_structural_hud(
            "gfx/interface/theater/assign_group_button.dds",
            frame_tints=[
                ((20.0, 25.0, 34.0), (197.0, 164.0, 103.0)),
                ((22.0, 34.0, 28.0), (144.0, 180.0, 132.0)),
                ((20.0, 30.0, 44.0), (132.0, 168.0, 204.0)),
                ((44.0, 22.0, 22.0), (212.0, 166.0, 96.0)),
            ],
        ),
    )
    for td_rel in [
        "gfx/interface/theater/theatre_dropdown_middle.dds",
        "gfx/interface/theater/theatre_dropdown_bottom.dds",
    ]:
        _save(
            td_rel,
            _regrade_structural_hud(
                td_rel,
                frame_tints=[
                    ((18.0, 22.0, 30.0), (186.0, 154.0, 96.0)),
                    ((20.0, 33.0, 26.0), (138.0, 174.0, 128.0)),
                    ((19.0, 29.0, 42.0), (126.0, 162.0, 198.0)),
                    ((42.0, 22.0, 22.0), (206.0, 156.0, 92.0)),
                ],
            ),
        )

    # 40..43. Bottom Army / Unit Control Bar
    _save("gfx/interface/unitcontrol/army_group_bg.dds", _regrade_structural_hud("gfx/interface/unitcontrol/army_group_bg.dds", (19.0, 24.0, 32.0), (197.0, 164.0, 103.0)))
    _save("gfx/interface/unitcontrol/army_group_group_bg.dds", _regrade_structural_hud("gfx/interface/unitcontrol/army_group_group_bg.dds", (24.0, 28.0, 35.0), (222.0, 186.0, 110.0)))
    _save(
        "gfx/interface/unitcontrol/unit_entry_bg.dds",
        _regrade_structural_hud(
            "gfx/interface/unitcontrol/unit_entry_bg.dds",
            frame_tints=[
                ((15.0, 19.0, 26.0), (144.0, 116.0, 64.0)),   # f0 unselected
                ((26.0, 33.0, 44.0), (228.0, 192.0, 112.0)),  # f1 selected
            ],
            rim_from_first_frame=True,
        ),
    )
    ulh_src = np.asarray(_load_src_hud("gfx/interface/unitcontrol/unit_list_header.dds"))
    _save(
        "gfx/interface/unitcontrol/unit_list_header.dds",
        Image.fromarray(
            _make_button_panel(
                ulh_src.shape[1], ulh_src.shape[0],
                base_rgb=(20, 25, 34), top_rgb=(32, 39, 51),
                border_rgb=COL_BRASS, inner_border_rgb=(12, 16, 22),
                alpha_mask=ulh_src[:, :, 3], deco_corners=True, seed=340,
            ),
            mode="RGBA",
        ),
    )

    # 44..45. Mapmode Dock
    _save("gfx/interface/mapmode/mapmode_main_bg.dds", _regrade_structural_hud("gfx/interface/mapmode/mapmode_main_bg.dds", (17.0, 21.0, 29.0), (197.0, 164.0, 103.0)))
    _save("gfx/interface/mapmode/map_modes_bg.dds", _regrade_structural_hud("gfx/interface/mapmode/map_modes_bg.dds", (16.0, 20.0, 27.0), (197.0, 164.0, 103.0)))

    # 46. State View Panel (633x452)
    _save("gfx/interface/stateview/stateview_bg.dds", _regrade_structural_hud("gfx/interface/stateview/stateview_bg.dds", (18.0, 22.0, 30.0), (197.0, 164.0, 103.0)))

    assert count == 46, f"Expected 46 HUD+VP DDS files, wrote {count}"
    print(f"[hud] Complete: wrote all {count} Direction A HUD + VP .dds textures.")


# ---------------------------------------------------------------------------
# CLI Entry Point
# ---------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(description="Generate Shattered Dawn v2.1.0 Direction A visual assets.")
    parser.add_argument(
        "--steps",
        default="colors,terrain,hud",
        help="Comma-separated subset of steps: colors,terrain,hud (legacy font step excluded by default in v2.1.1)",
    )
    args = parser.parse_args()
    steps = [s.strip().lower() for s in args.steps.split(",") if s.strip()]

    if "colors" in steps:
        generate_colors()
    if "terrain" in steps:
        generate_terrain()
    if "font" in steps:
        generate_map_font()
    if "hud" in steps:
        generate_hud()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
