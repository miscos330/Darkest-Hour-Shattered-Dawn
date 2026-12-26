#!/usr/bin/env python3
"""Deterministic art builder for UI Overhaul Phase 1 (v6.9.0 "1930s State Archive").

Generates and verifies all 73 UI assets across three workstreams:
  - Workstream A: 16 high-hierarchy 9-slice window kit textures under mod/gfx/interface/DHGE_redux/
  - Workstream B: 40 original country/regime theme banners under mod/gfx/interface/DHGE_themes/
  - Workstream C: 17 focus node backgrounds, style titlebars, and decision category headers

Usage:
  python -B -X utf8 tools/build_v690_ui_overhaul.py          # generate/upgrade all 73 assets
  python -B -X utf8 tools/build_v690_ui_overhaul.py --check  # verify existence, dims, determinism & <1.0 MB budget
"""

from __future__ import annotations

import argparse
import hashlib
import io
import math
import sys
from pathlib import Path
from typing import Callable

import numpy as np
from PIL import Image, ImageDraw

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from dds_header import with_length_field  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent
MOD_GFX = REPO_ROOT / "mod" / "gfx" / "interface"
BUDGET_BYTES = 1_000_000  # strictly < 1.0 MB

# 1930s State Archive palette
NAVY_DEEP = (21, 35, 43)       # #15232B
NAVY_MID = (27, 45, 54)        # #1B2D36
NAVY_WELL = (14, 24, 30)       # #0E181E
PARCHMENT = (239, 227, 201)    # #EFE3C9
INK = (38, 39, 37)             # #262725
BRASS = (215, 180, 119)        # #D7B477
BRASS_BRIGHT = (236, 207, 150) # #ECCF96
BRONZE = (134, 117, 85)        # #867555
STEEL_HI = (81, 96, 97)        # #516061
STEEL_MUTED = (62, 80, 88)     # #3E5058
CRIMSON = (143, 57, 43)        # #8F392B
BURGUNDY = (94, 31, 24)        # #5E1F18

THEME_SLUGS: tuple[str, ...] = (
    # 15 major country / regime themes
    "ger_weimar",
    "ger_reich",
    "ger_kaiser",
    "ger_red",
    "sov_red",
    "sov_white",
    "usa",
    "eng_crown",
    "eng_red",
    "fra_rep",
    "fra_red",
    "jap_imp",
    "chi_roc",
    "chi_prc",
    "ita_kingdom",
    # 5 universal Darkest Hour ideology fallbacks
    "generic_democratic",
    "generic_communist",
    "generic_fascist",
    "generic_authoritarian",
    "generic_socialist",
)


def _rgba(rgb: tuple[int, int, int], a: int = 255) -> tuple[int, int, int, int]:
    return (rgb[0], rgb[1], rgb[2], a)


def _mix(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(round(c1[0] + (c2[0] - c1[0]) * t)),
        int(round(c1[1] + (c2[1] - c1[1]) * t)),
        int(round(c1[2] + (c2[2] - c1[2]) * t)),
    )


def _grain_field(h: int, w: int, seed: int, sigma: float = 1.6, tileable: bool = False) -> np.ndarray:
    rng = np.random.default_rng(seed)
    if tileable:
        # Low-amplitude periodic subtle grain so 9-slice tilingCenter=yes stays seamless.
        base = rng.normal(0.0, sigma, (h, w))
        yy, xx = np.mgrid[:h, :w]
        wave = 0.8 * np.sin(2.0 * math.pi * yy / max(h, 1)) + 0.5 * np.cos(2.0 * math.pi * xx / max(w, 1))
        return base + wave
    return rng.normal(0.0, sigma, (h, w))


def _vertical_grad_rgba(
    w: int,
    h: int,
    top_rgb: tuple[int, int, int],
    bot_rgb: tuple[int, int, int],
    seed: int = 0,
    sigma: float = 1.1,
    tileable: bool = False,
) -> Image.Image:
    t = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    arr = np.zeros((h, w, 4), dtype=np.float32)
    for c in range(3):
        arr[:, :, c] = top_rgb[c] * (1.0 - t) + bot_rgb[c] * t
    if sigma > 0:
        g = _grain_field(h, w, seed, sigma=sigma, tileable=tileable)
        arr[:, :, :3] += g[:, :, None]
    arr[:, :, 3] = 255.0
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGBA")


def _draw_rivet(draw: ImageDraw.ImageDraw, cx: int, cy: int) -> None:
    draw.rectangle((cx - 1, cy - 1, cx + 1, cy + 1), fill=_rgba((26, 22, 16)))
    draw.point((cx, cy), fill=_rgba(BRASS))
    draw.point((cx - 1, cy - 1), fill=_rgba(BRASS_BRIGHT))
    draw.point((cx + 1, cy + 1), fill=_rgba((58, 49, 34)))


def _draw_star(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    r_outer: float,
    r_inner: float,
    fill: tuple[int, int, int, int],
    outline: tuple[int, int, int, int] | None = None,
    points: int = 5,
    angle_deg: float = -90.0,
) -> None:
    verts = []
    for i in range(points * 2):
        r = r_outer if i % 2 == 0 else r_inner
        a = math.radians(angle_deg + i * (180.0 / points))
        verts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    draw.polygon(verts, fill=fill, outline=outline)


def _draw_cog(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    r_outer: float,
    r_inner: float,
    teeth: int,
    fill: tuple[int, int, int, int],
    hole_fill: tuple[int, int, int, int],
) -> None:
    verts = []
    step = 2.0 * math.pi / teeth
    for i in range(teeth):
        a0 = i * step
        for frac, rad in ((0.0, r_inner), (0.18, r_outer), (0.50, r_outer), (0.68, r_inner)):
            a = a0 + frac * step
            verts.append((cx + math.cos(a) * rad, cy + math.sin(a) * rad))
    draw.polygon(verts, fill=fill)
    r_hole = r_inner * 0.56
    draw.ellipse((cx - r_hole, cy - r_hole, cx + r_hole, cy + r_hole), fill=hole_fill)


# =====================================================================
# Workstream A — High-Hierarchy 9-Slice Window Kit (16 PNGs)
# =====================================================================

def make_panel(w: int, h: int, tint: tuple[int, int, int], seed: int) -> Image.Image:
    # Center [8:w-8, 8:h-8] stays tileable (uniform base + gentle periodic grain)
    arr = np.zeros((h, w, 4), dtype=np.float32)
    arr[:, :, 0] = tint[0]
    arr[:, :, 1] = tint[1]
    arr[:, :, 2] = tint[2]
    arr[:, :, :3] += _grain_field(h, w, seed, sigma=1.35, tileable=True)[:, :, None]
    arr[:, :, 3] = 255.0
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGBA")
    d = ImageDraw.Draw(im)

    # Outer dark ink edge (0), bronze bezel (1), brass/steel inner bevel (2..3), inner recessed rule (6)
    d.rectangle((0, 0, w - 1, h - 1), outline=_rgba((10, 16, 20)))
    d.rectangle((1, 1, w - 2, h - 2), outline=_rgba(BRONZE))
    d.line((2, 2, w - 3, 2), fill=_rgba(STEEL_HI))
    d.line((2, 2, 2, h - 3), fill=_rgba(STEEL_HI))
    d.line((2, h - 3, w - 3, h - 3), fill=_rgba((13, 22, 28)))
    d.line((w - 3, 2, w - 3, h - 3), fill=_rgba((13, 22, 28)))
    d.rectangle((3, 3, w - 4, h - 4), outline=_rgba(_mix(tint, BRONZE, 0.25)))
    d.rectangle((6, 6, w - 7, h - 7), outline=_rgba(_mix(tint, STEEL_MUTED, 0.45)))

    # 4 corner brass rivets inside the 8x8 border corners
    for cx, cy in ((4, 4), (w - 5, 4), (4, h - 5), (w - 5, h - 5)):
        _draw_rivet(d, cx, cy)
    # Soft 1px transparent outermost corners for crisp anti-aliased window silhouette
    for px, py in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        im.putpixel((px, py), (10, 16, 20, 0))
    return im


def make_header(w: int, h: int, top_rgb: tuple[int, int, int], bot_rgb: tuple[int, int, int], seed: int) -> Image.Image:
    im = _vertical_grad_rgba(w, h, top_rgb, bot_rgb, seed=seed, sigma=0.9)
    d = ImageDraw.Draw(im)
    # 1px top highlight, bronze side caps, crisp 2px brass bottom rule, 2px drop shadow
    d.rectangle((0, 0, w - 1, h - 3), outline=_rgba(BRONZE))
    d.line((1, 1, w - 2, 1), fill=_rgba(_mix(top_rgb, STEEL_HI, 0.65)))
    d.line((1, h - 4, w - 2, h - 4), fill=_rgba(BRASS_BRIGHT))
    d.line((1, h - 3, w - 2, h - 3), fill=_rgba(BRASS))
    d.line((0, h - 2, w - 1, h - 2), fill=_rgba((8, 12, 16), 210))
    d.line((0, h - 1, w - 1, h - 1), fill=_rgba((8, 12, 16), 110))
    # Subtle brass corner accents inside 6x6 corners
    for x in (2, w - 3):
        d.line((x, 3, x, h - 6), fill=_rgba(BRONZE))
    return im


def make_slot(w: int, h: int, seed: int) -> Image.Image:
    im = _vertical_grad_rgba(w, h, NAVY_WELL, (19, 31, 38), seed=seed, sigma=0.9, tileable=True)
    d = ImageDraw.Draw(im)
    # Muted steel frame + 2px top/left inner recessed shadow + bottom/right catchlight
    d.rectangle((0, 0, w - 1, h - 1), outline=_rgba((9, 15, 19)))
    d.rectangle((1, 1, w - 2, h - 2), outline=_rgba(STEEL_MUTED))
    d.line((2, 2, w - 3, 2), fill=_rgba((6, 11, 14)))
    d.line((2, 3, w - 3, 3), fill=_rgba((9, 16, 20)))
    d.line((2, 2, 2, h - 3), fill=_rgba((7, 13, 17)))
    d.line((3, 3, 3, h - 4), fill=_rgba((10, 17, 22)))
    d.line((2, h - 3, w - 3, h - 3), fill=_rgba(STEEL_HI))
    d.line((w - 3, 2, w - 3, h - 3), fill=_rgba(STEEL_HI))
    for cx, cy in ((4, 4), (w - 5, 4), (4, h - 5), (w - 5, h - 5)):
        d.point((cx, cy), fill=_rgba(BRONZE))
    return im


def make_plaque(w: int, h: int, seed: int) -> Image.Image:
    im = _vertical_grad_rgba(w, h, (36, 57, 68), NAVY_MID, seed=seed, sigma=0.8)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w - 1, h - 1), outline=_rgba(BRONZE))
    d.line((1, 1, w - 2, 1), fill=_rgba(_mix(BRASS, STEEL_HI, 0.5)))
    d.line((1, 2, w - 2, 2), fill=_rgba((46, 70, 82)))
    d.line((1, h - 2, w - 2, h - 2), fill=_rgba((12, 20, 25)))
    for cx in (3, w - 4):
        d.line((cx, 4, cx, h - 5), fill=_rgba(BRASS))
    return im


def make_btn(
    w: int,
    h: int,
    top_rgb: tuple[int, int, int],
    bot_rgb: tuple[int, int, int],
    accent: bool,
    seed: int,
) -> Image.Image:
    im = _vertical_grad_rgba(w, h, top_rgb, bot_rgb, seed=seed, sigma=0.85)
    d = ImageDraw.Draw(im)
    if accent:
        # Crimson-to-burgundy primary/active CTA with brass frame + 2px gold bottom active bar
        d.rectangle((0, 0, w - 1, h - 1), outline=_rgba((40, 18, 14)))
        d.rectangle((1, 1, w - 2, h - 2), outline=_rgba(BRASS))
        d.line((2, 2, w - 3, 2), fill=_rgba(_mix(top_rgb, PARCHMENT, 0.40)))
        d.line((2, 3, w - 3, 3), fill=_rgba(_mix(top_rgb, BRASS, 0.22)))
        d.line((2, h - 4, w - 3, h - 4), fill=_rgba(BRASS_BRIGHT))
        d.line((2, h - 3, w - 3, h - 3), fill=_rgba(BRASS))
        for cx in (4, w - 5):
            d.point((cx, 4), fill=_rgba(BRASS_BRIGHT))
    else:
        # Beveled slate-steel secondary button
        d.rectangle((0, 0, w - 1, h - 1), outline=_rgba((11, 17, 21)))
        d.rectangle((1, 1, w - 2, h - 2), outline=_rgba(BRONZE))
        d.line((2, 2, w - 3, 2), fill=_rgba(_mix(top_rgb, PARCHMENT, 0.28)))
        d.line((2, 2, 2, h - 4), fill=_rgba(STEEL_HI))
        d.line((2, h - 4, w - 3, h - 4), fill=_rgba((18, 28, 34)))
        d.line((2, h - 3, w - 3, h - 3), fill=_rgba((10, 16, 20)))
        for cx in (3, w - 4):
            d.point((cx, 3), fill=_rgba(BRASS))
    for px, py in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        im.putpixel((px, py), (10, 16, 20, 0))
    return im


def make_econ_ledger(w: int, h: int, seed: int) -> Image.Image:
    im = _vertical_grad_rgba(w, h, (238, 226, 199), (221, 206, 175), seed=seed, sigma=1.4, tileable=True)
    d = ImageDraw.Draw(im)
    # Subtle horizontal archival ledger ruling inside interior
    for y in range(11, h - 8, 8):
        d.line((8, y, w - 9, y), fill=_rgba((188, 173, 144)))
    d.rectangle((0, 0, w - 1, h - 1), outline=_rgba((56, 47, 34)))
    d.rectangle((1, 1, w - 2, h - 2), outline=_rgba(BRONZE))
    d.rectangle((2, 2, w - 3, h - 3), outline=_rgba((246, 237, 216)))
    d.rectangle((5, 5, w - 6, h - 6), outline=_rgba((172, 155, 123)))
    for cx, cy in ((3, 3), (w - 4, 3), (3, h - 4), (w - 4, h - 4)):
        d.point((cx, cy), fill=_rgba(CRIMSON))
    return im


def make_topbar_btn(w: int, h: int, seed: int) -> Image.Image:
    # Exact 94x31 hub entry badge matching DH topbar bevels
    im = _vertical_grad_rgba(w, h, (50, 68, 78), (22, 35, 43), seed=seed, sigma=0.9)
    d = ImageDraw.Draw(im)
    # Subtle crimson state-archive ribbon bar along left/bottom accents
    d.rectangle((2, 2, 6, h - 4), fill=_rgba(CRIMSON))
    d.rectangle((w - 7, 2, w - 3, h - 4), fill=_rgba(CRIMSON))
    d.line((7, 2, w - 8, 2), fill=_rgba((102, 122, 130)))
    # Double beveled bronze + brass border
    d.rectangle((0, 0, w - 1, h - 1), outline=_rgba((10, 15, 19)))
    d.rectangle((1, 1, w - 2, h - 2), outline=_rgba(BRASS))
    d.rectangle((2, 2, w - 3, h - 3), outline=_rgba(BRONZE))
    d.line((3, h - 4, w - 4, h - 4), fill=_rgba(BRASS_BRIGHT))
    d.line((2, h - 3, w - 3, h - 3), fill=_rgba((114, 92, 57)))
    d.line((1, h - 2, w - 2, h - 2), fill=_rgba((14, 21, 26)))
    for cx, cy in ((4, 4), (w - 5, 4), (4, h - 5), (w - 5, h - 5)):
        _draw_rivet(d, cx, cy)
    for px, py in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        im.putpixel((px, py), (10, 15, 19, 0))
    return im


# =====================================================================
# Workstream B — 20 Original Country/Regime Theme Banners (40 PNGs)
# =====================================================================

THEME_SPECS: dict[str, dict] = {
    "ger_weimar": {
        "stripes": [(24, 26, 29), (154, 42, 34), (218, 174, 72)],
        "bg_tint": (36, 34, 30),
        "emblem": "weimar_diamond",
        "accent": (224, 184, 92),
    },
    "ger_reich": {
        "stripes": [(142, 30, 28), (34, 38, 42), (186, 152, 92)],
        "bg_tint": (44, 25, 25),
        "emblem": "iron_cross",
        "accent": (215, 180, 119),
    },
    "ger_kaiser": {
        "stripes": [(22, 25, 28), (232, 224, 208), (156, 36, 32)],
        "bg_tint": (32, 34, 38),
        "emblem": "kaiser_cross",
        "accent": (222, 188, 120),
    },
    "ger_red": {
        "stripes": [(146, 26, 26), (112, 22, 22), (218, 176, 84)],
        "bg_tint": (48, 22, 22),
        "emblem": "red_cog_star",
        "accent": (228, 188, 96),
    },
    "sov_red": {
        "stripes": [(154, 28, 24), (124, 22, 20), (222, 180, 82)],
        "bg_tint": (54, 22, 20),
        "emblem": "sov_star",
        "accent": (232, 192, 94),
    },
    "sov_white": {
        "stripes": [(232, 226, 212), (42, 78, 134), (158, 42, 36)],
        "bg_tint": (28, 42, 58),
        "emblem": "white_crest",
        "accent": (218, 184, 118),
    },
    "usa": {
        "stripes": [(32, 56, 98), (158, 42, 38), (236, 226, 204)],
        "bg_tint": (26, 40, 62),
        "emblem": "usa_stars",
        "accent": (239, 227, 201),
    },
    "eng_crown": {
        "stripes": [(28, 48, 92), (156, 36, 38), (216, 178, 102)],
        "bg_tint": (26, 38, 58),
        "emblem": "crown_cross",
        "accent": (224, 188, 112),
    },
    "eng_red": {
        "stripes": [(150, 32, 28), (116, 28, 24), (214, 172, 96)],
        "bg_tint": (48, 24, 22),
        "emblem": "syndie_torch",
        "accent": (226, 186, 106),
    },
    "fra_rep": {
        "stripes": [(36, 72, 132), (234, 228, 214), (164, 44, 40)],
        "bg_tint": (26, 42, 62),
        "emblem": "fra_cockade",
        "accent": (218, 186, 116),
    },
    "fra_red": {
        "stripes": [(148, 30, 30), (42, 42, 46), (208, 166, 92)],
        "bg_tint": (44, 24, 26),
        "emblem": "commune_star",
        "accent": (224, 182, 102),
    },
    "jap_imp": {
        "stripes": [(166, 34, 34), (234, 224, 202), (196, 154, 78)],
        "bg_tint": (48, 24, 24),
        "emblem": "rising_sun",
        "accent": (226, 188, 108),
    },
    "chi_roc": {
        "stripes": [(34, 68, 128), (236, 232, 220), (166, 40, 36)],
        "bg_tint": (26, 42, 64),
        "emblem": "white_sun",
        "accent": (240, 236, 224),
    },
    "chi_prc": {
        "stripes": [(158, 32, 26), (186, 126, 46), (228, 192, 96)],
        "bg_tint": (52, 24, 20),
        "emblem": "prc_star",
        "accent": (236, 198, 102),
    },
    "ita_kingdom": {
        "stripes": [(42, 108, 66), (232, 226, 212), (162, 42, 38)],
        "bg_tint": (26, 48, 62),
        "emblem": "savoy_cross",
        "accent": (218, 184, 112),
    },
    "generic_democratic": {
        "stripes": [(38, 76, 122), (74, 114, 152), (226, 214, 186)],
        "bg_tint": (24, 42, 58),
        "emblem": "compass_star",
        "accent": (222, 194, 134),
    },
    "generic_communist": {
        "stripes": [(148, 30, 26), (112, 24, 22), (218, 178, 86)],
        "bg_tint": (50, 22, 22),
        "emblem": "red_cog_star",
        "accent": (228, 188, 96),
    },
    "generic_fascist": {
        "stripes": [(54, 46, 42), (132, 38, 30), (176, 144, 88)],
        "bg_tint": (40, 28, 26),
        "emblem": "shield_chevron",
        "accent": (212, 176, 112),
    },
    "generic_authoritarian": {
        "stripes": [(44, 56, 66), (112, 54, 44), (196, 162, 102)],
        "bg_tint": (32, 40, 48),
        "emblem": "crown_diamond",
        "accent": (218, 184, 120),
    },
    "generic_socialist": {
        "stripes": [(154, 52, 56), (186, 98, 48), (228, 188, 104)],
        "bg_tint": (48, 28, 30),
        "emblem": "torch_wheel",
        "accent": (232, 194, 112),
    },
}


def _draw_theme_emblem(
    d: ImageDraw.ImageDraw,
    emblem: str,
    cx: float,
    cy: float,
    r: float,
    accent: tuple[int, int, int],
    stripes: list[tuple[int, int, int]],
) -> None:
    # Subtle dark slate archival roundel backing
    d.ellipse((cx - r - 3, cy - r - 3, cx + r + 3, cy + r + 3), fill=_rgba((16, 26, 32), 235), outline=_rgba(BRASS), width=2)
    d.ellipse((cx - r + 1, cy - r + 1, cx + r - 1, cy + r - 1), outline=_rgba(BRONZE), width=1)

    if emblem == "weimar_diamond":
        pts = [(cx, cy - r * 0.78), (cx + r * 0.65, cy), (cx, cy + r * 0.78), (cx - r * 0.65, cy)]
        d.polygon(pts, fill=_rgba(stripes[1]), outline=_rgba(accent))
        _draw_star(d, cx, cy, r * 0.42, r * 0.18, _rgba(accent), points=6)
    elif emblem == "iron_cross":
        w1, w2 = r * 0.24, r * 0.48
        arm = r * 0.78
        poly = [
            (cx - w2, cy - arm), (cx + w2, cy - arm), (cx + w1, cy - w1),
            (cx + arm, cy - w2), (cx + arm, cy + w2), (cx + w1, cy + w1),
            (cx + w2, cy + arm), (cx - w2, cy + arm), (cx - w1, cy + w1),
            (cx - arm, cy + w2), (cx - arm, cy - w2), (cx - w1, cy - w1),
        ]
        d.polygon(poly, fill=_rgba((26, 29, 32)), outline=_rgba(accent))
        d.ellipse((cx - r * 0.16, cy - r * 0.16, cx + r * 0.16, cy + r * 0.16), fill=_rgba(accent))
    elif emblem == "kaiser_cross":
        d.ellipse((cx - r * 0.82, cy - r * 0.82, cx + r * 0.82, cy + r * 0.82), fill=_rgba(stripes[1]))
        w1, w2, arm = r * 0.20, r * 0.42, r * 0.72
        poly = [
            (cx - w2, cy - arm), (cx + w2, cy - arm), (cx + w1, cy - w1),
            (cx + arm, cy - w2), (cx + arm, cy + w2), (cx + w1, cy + w1),
            (cx + w2, cy + arm), (cx - w2, cy + arm), (cx - w1, cy + w1),
            (cx - arm, cy + w2), (cx - arm, cy - w2), (cx - w1, cy - w1),
        ]
        d.polygon(poly, fill=_rgba((20, 22, 26)), outline=_rgba(stripes[2]))
    elif emblem in ("red_cog_star", "commune_star"):
        _draw_cog(d, cx, cy, r * 0.82, r * 0.62, 8, _rgba(accent), _rgba(stripes[0]))
        _draw_star(d, cx, cy, r * 0.48, r * 0.20, _rgba(BRASS_BRIGHT))
    elif emblem in ("sov_star", "prc_star"):
        d.ellipse((cx - r * 0.84, cy - r * 0.84, cx + r * 0.84, cy + r * 0.84), fill=_rgba(stripes[0]))
        _draw_star(d, cx, cy, r * 0.72, r * 0.29, _rgba(accent), outline=_rgba((120, 24, 18)))
        if emblem == "prc_star":
            _draw_star(d, cx, cy, r * 0.34, r * 0.14, _rgba(stripes[0]))
    elif emblem == "white_crest":
        d.ellipse((cx - r * 0.82, cy - r * 0.82, cx + r * 0.82, cy + r * 0.82), fill=_rgba(stripes[1]))
        d.polygon([(cx, cy - r * 0.70), (cx + r * 0.58, cy), (cx, cy + r * 0.70), (cx - r * 0.58, cy)],
                  fill=_rgba(stripes[0]), outline=_rgba(accent))
        d.line((cx - r * 0.42, cy, cx + r * 0.42, cy), fill=_rgba(stripes[2]), width=3)
        d.line((cx, cy - r * 0.42, cx, cy + r * 0.42), fill=_rgba(stripes[2]), width=3)
    elif emblem == "usa_stars":
        d.ellipse((cx - r * 0.84, cy - r * 0.84, cx + r * 0.84, cy + r * 0.84), fill=_rgba(stripes[0]))
        for dx, dy, sr in ((-0.34, 0.16, 0.28), (0.34, 0.16, 0.28), (0.0, -0.32, 0.34)):
            _draw_star(d, cx + dx * r, cy + dy * r, r * sr, r * sr * 0.42, _rgba(accent))
    elif emblem == "crown_cross":
        d.ellipse((cx - r * 0.84, cy - r * 0.84, cx + r * 0.84, cy + r * 0.84), fill=_rgba(stripes[0]))
        d.line((cx - r * 0.62, cy - r * 0.62, cx + r * 0.62, cy + r * 0.62), fill=_rgba(PARCHMENT), width=3)
        d.line((cx - r * 0.62, cy + r * 0.62, cx + r * 0.62, cy - r * 0.62), fill=_rgba(PARCHMENT), width=3)
        d.rectangle((cx - r * 0.82, cy - r * 0.18, cx + r * 0.82, cy + r * 0.18), fill=_rgba(stripes[1]))
        d.rectangle((cx - r * 0.18, cy - r * 0.82, cx + r * 0.18, cy + r * 0.82), fill=_rgba(stripes[1]))
        d.polygon([(cx, cy - r * 0.36), (cx + r * 0.32, cy), (cx, cy + r * 0.36), (cx - r * 0.32, cy)], fill=_rgba(accent))
    elif emblem in ("syndie_torch", "torch_wheel"):
        _draw_cog(d, cx, cy, r * 0.82, r * 0.64, 10, _rgba(accent), _rgba(stripes[0]))
        # Stylized vertical torch handle + diamond flame
        d.rectangle((cx - r * 0.10, cy - r * 0.05, cx + r * 0.10, cy + r * 0.56), fill=_rgba(BRASS_BRIGHT))
        d.polygon([(cx, cy - r * 0.58), (cx + r * 0.26, cy - r * 0.10), (cx, cy + r * 0.08), (cx - r * 0.26, cy - r * 0.10)],
                  fill=_rgba(PARCHMENT))
    elif emblem == "fra_cockade":
        for rad, col in ((0.84, stripes[2]), (0.58, stripes[1]), (0.32, stripes[0])):
            d.ellipse((cx - r * rad, cy - r * rad, cx + r * rad, cy + r * rad), fill=_rgba(col))
    elif emblem == "rising_sun":
        d.ellipse((cx - r * 0.84, cy - r * 0.84, cx + r * 0.84, cy + r * 0.84), fill=_rgba(stripes[1]))
        for i in range(12):
            a0 = math.radians(i * 30.0 - 6.0)
            a1 = math.radians(i * 30.0 + 6.0)
            d.polygon(
                [(cx, cy), (cx + math.cos(a0) * r * 0.82, cy + math.sin(a0) * r * 0.82),
                 (cx + math.cos(a1) * r * 0.82, cy + math.sin(a1) * r * 0.82)],
                fill=_rgba(stripes[0]),
            )
        d.ellipse((cx - r * 0.36, cy - r * 0.36, cx + r * 0.36, cy + r * 0.36), fill=_rgba(stripes[0]))
    elif emblem == "white_sun":
        d.ellipse((cx - r * 0.84, cy - r * 0.84, cx + r * 0.84, cy + r * 0.84), fill=_rgba(stripes[0]))
        _draw_star(d, cx, cy, r * 0.72, r * 0.38, _rgba(accent), points=12)
        d.ellipse((cx - r * 0.34, cy - r * 0.34, cx + r * 0.34, cy + r * 0.34), fill=_rgba(stripes[0]))
        d.ellipse((cx - r * 0.26, cy - r * 0.26, cx + r * 0.26, cy + r * 0.26), fill=_rgba(accent))
    elif emblem == "savoy_cross":
        d.ellipse((cx - r * 0.84, cy - r * 0.84, cx + r * 0.84, cy + r * 0.84), fill=_rgba((46, 98, 152)))
        d.rectangle((cx - r * 0.56, cy - r * 0.62, cx + r * 0.56, cy + r * 0.52), fill=_rgba(stripes[2]), outline=_rgba(accent), width=2)
        d.rectangle((cx - r * 0.44, cy - r * 0.14, cx + r * 0.44, cy + r * 0.14), fill=_rgba(stripes[1]))
        d.rectangle((cx - r * 0.14, cy - r * 0.48, cx + r * 0.14, cy + r * 0.40), fill=_rgba(stripes[1]))
    elif emblem == "compass_star":
        _draw_star(d, cx, cy, r * 0.78, r * 0.24, _rgba(accent), points=8)
        d.ellipse((cx - r * 0.22, cy - r * 0.22, cx + r * 0.22, cy + r * 0.22), fill=_rgba(stripes[0]), outline=_rgba(accent))
    elif emblem == "shield_chevron":
        pts = [(cx - r * 0.58, cy - r * 0.62), (cx + r * 0.58, cy - r * 0.62),
               (cx + r * 0.58, cy + r * 0.12), (cx, cy + r * 0.74), (cx - r * 0.58, cy + r * 0.12)]
        d.polygon(pts, fill=_rgba(stripes[1]), outline=_rgba(accent))
        d.polygon([(cx - r * 0.38, cy - r * 0.26), (cx, cy + r * 0.18), (cx + r * 0.38, cy - r * 0.26),
                   (cx + r * 0.38, cy - r * 0.02), (cx, cy + r * 0.42), (cx - r * 0.38, cy - r * 0.02)],
                  fill=_rgba(accent))
    else:  # crown_diamond
        pts = [(cx, cy - r * 0.76), (cx + r * 0.66, cy), (cx, cy + r * 0.76), (cx - r * 0.66, cy)]
        d.polygon(pts, fill=_rgba(stripes[1]), outline=_rgba(accent))
        d.polygon([(cx - r * 0.38, cy + r * 0.16), (cx - r * 0.38, cy - r * 0.18),
                   (cx - r * 0.14, cy - r * 0.02), (cx, cy - r * 0.32),
                   (cx + r * 0.14, cy - r * 0.02), (cx + r * 0.38, cy - r * 0.18),
                   (cx + r * 0.38, cy + r * 0.16)], fill=_rgba(accent))


def make_theme_banner(slug: str, w: int, h: int, variant_seed: int) -> Image.Image:
    spec = THEME_SPECS[slug]
    stripes = spec["stripes"]
    bg_tint = spec["bg_tint"]
    accent = spec["accent"]

    # 2x supersampling for razor-sharp diagonals and roundel emblems at 1080p/4K
    S = 2
    W, H = w * S, h * S
    seed = (sum(ord(ch) * (i + 1) for i, ch in enumerate(slug)) * 131 + variant_seed) & 0xFFFFFFFF

    # Horizontal blend from deep slate #15232B on left into regime archival tint on right
    xs = np.linspace(0.0, 1.0, W, dtype=np.float32)[None, :]
    ys = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
    blend_x = np.clip((xs - 0.10) / 0.55, 0.0, 1.0)
    top_right = _mix(bg_tint, (255, 255, 255), 0.10)
    bot_right = _mix(bg_tint, (0, 0, 0), 0.22)

    arr = np.zeros((H, W, 4), dtype=np.float32)
    for c in range(3):
        right_col = top_right[c] * (1.0 - ys) + bot_right[c] * ys
        left_col = NAVY_DEEP[c] * (1.0 - 0.18 * ys)
        arr[:, :, c] = left_col * (1.0 - blend_x) + right_col * blend_x
    arr[:, :, :3] += _grain_field(H, W, seed, sigma=1.1)[:, :, None]
    arr[:, :, 3] = 255.0

    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGBA")
    d = ImageDraw.Draw(im)

    # Diagonal archival sash stripes (right-center zone, crisp parallel bands)
    band_w = int(W * 0.075)
    slant = int(H * 0.65)
    start_x = int(W * 0.44)
    for idx, col in enumerate(stripes):
        x0 = start_x + idx * (band_w + 4)
        poly = [(x0 + slant, 4), (x0 + slant + band_w, 4), (x0 + band_w, H - 5), (x0, H - 5)]
        d.polygon(poly, fill=_rgba(col, 228))
        # Fine brass divider along leading edge of stripe
        d.line([(x0 + slant, 4), (x0, H - 5)], fill=_rgba(BRASS, 165), width=2)

    # Subtle horizontal archival hairline rules on the left fade area
    for ry in (int(H * 0.34), int(H * 0.66)):
        d.line((int(W * 0.12), ry, int(W * 0.42), ry), fill=_rgba(BRONZE, 95), width=1)

    # Distinctive right-side geometric emblem roundel
    emblem_r = H * 0.36
    emblem_cx = W - H * 0.62
    emblem_cy = H * 0.50
    _draw_theme_emblem(d, spec["emblem"], emblem_cx, emblem_cy, emblem_r, accent, stripes)

    # Metallic brass archival double frame
    d.rectangle((0, 0, W - 1, H - 1), outline=_rgba((10, 16, 20)), width=2)
    d.rectangle((2, 2, W - 3, H - 3), outline=_rgba(BRONZE), width=2)
    d.line((4, 4, W - 5, 4), fill=_rgba(BRASS_BRIGHT), width=2)
    d.line((4, H - 5, W - 5, H - 5), fill=_rgba((24, 34, 40)), width=2)
    # Right corner brass brackets
    d.line((W - 18, 4, W - 5, 4), fill=_rgba(BRASS_BRIGHT), width=3)
    d.line((W - 5, 4, W - 5, 18), fill=_rgba(BRASS_BRIGHT), width=3)
    d.line((W - 18, H - 5, W - 5, H - 5), fill=_rgba(BRASS), width=3)
    d.line((W - 5, H - 18, W - 5, H - 5), fill=_rgba(BRASS), width=3)

    # Smooth left-edge alpha feather into #15232B header bar (first ~14% fades cleanly from 0 -> 255)
    out = im.resize((w, h), resample=Image.Resampling.LANCZOS)
    out_arr = np.array(out, dtype=np.float32)
    fade_cols = max(20, int(w * 0.14))
    ramp = np.linspace(0.0, 1.0, fade_cols, dtype=np.float32) ** 0.75
    out_arr[:, :fade_cols, 3] *= ramp[None, :]
    return Image.fromarray(np.clip(out_arr, 0, 255).astype(np.uint8), mode="RGBA")


# =====================================================================
# Workstream C — Focus State Hierarchy & Decision Headers (17 files)
# =====================================================================

def _focus_arch_mask(W: int, H: int) -> Image.Image:
    """HOI4 arched focus plaque silhouette (curved crest for icon + wide title banner)."""
    mask = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(mask)
    # Curved dome crest where focus icon rests (top half)
    d.ellipse((int(W * 0.12), 2, int(W * 0.88), int(H * 0.92)), fill=255)
    # Main horizontal title placard spanning full width in lower 60%
    d.rounded_rectangle((2, int(H * 0.44), W - 3, H - 5), radius=int(H * 0.14), fill=255)
    # Shoulder flares smoothly joining dome to title bar
    d.polygon([
        (int(W * 0.18), int(H * 0.22)), (int(W * 0.82), int(H * 0.22)),
        (W - 4, int(H * 0.50)), (4, int(H * 0.50)),
    ], fill=255)
    return mask


def make_focus_bg(state: str, seed: int) -> Image.Image:
    w, h = 164, 54
    S = 2
    W, H = w * S, h * S

    if state == "unavailable":
        top_rgb, bot_rgb = (30, 36, 42), (18, 23, 28)
        frame_outer, frame_inner, pip = (58, 66, 72), (38, 45, 51), (78, 86, 92)
    elif state == "can_start":
        top_rgb, bot_rgb = (34, 62, 74), (20, 38, 46)
        frame_outer, frame_inner, pip = BRASS_BRIGHT, BRASS, PARCHMENT
    else:  # completed
        top_rgb, bot_rgb = (40, 72, 58), (22, 44, 36)
        frame_outer, frame_inner, pip = (238, 208, 144), (176, 142, 82), (248, 230, 182)

    base = _vertical_grad_rgba(W, H, top_rgb, bot_rgb, seed=seed, sigma=1.2)
    d = ImageDraw.Draw(base)

    # Subtle lower title band well for high text legibility
    band_y0 = int(H * 0.46)
    band_y1 = H - 7
    band_fill = _mix(bot_rgb, (8, 12, 16), 0.35 if state == "unavailable" else 0.22)
    d.rounded_rectangle((6, band_y0, W - 7, band_y1), radius=10, fill=_rgba(band_fill))

    # State-differentiated metallic bezel & embossing
    bw = 4 if state != "unavailable" else 2
    d.rounded_rectangle((4, band_y0 - 2, W - 5, band_y1 + 2), radius=12, outline=_rgba(frame_outer), width=bw)
    if state == "completed":
        # Rich double-embossed oxidized brass / emerald-gold frame + corner diamonds
        d.rounded_rectangle((10, band_y0 + 3, W - 11, band_y1 - 3), radius=8, outline=_rgba(frame_inner), width=2)
        for sx in (18, W - 19):
            cy = (band_y0 + band_y1) // 2
            d.polygon([(sx, cy - 8), (sx + 6, cy), (sx, cy + 8), (sx - 6, cy)], fill=_rgba(pip))
    elif state == "can_start":
        # Crisp top brass highlight bar + side brass studs
        d.line((18, band_y0 + 2, W - 19, band_y0 + 2), fill=_rgba(pip), width=2)
        for sx in (14, W - 15):
            cy = (band_y0 + band_y1) // 2
            d.ellipse((sx - 4, cy - 4, sx + 4, cy + 4), fill=_rgba(pip))
    else:
        # Subtle recessed line for unavailable
        d.line((16, band_y0 + 2, W - 17, band_y0 + 2), fill=_rgba(frame_inner), width=1)

    # Top dome crest ring accent
    d.arc((int(W * 0.14), 4, int(W * 0.86), int(H * 0.88)), 200, 340, fill=_rgba(frame_outer), width=3 if state != "unavailable" else 2)

    mask = _focus_arch_mask(W, H)
    base.putalpha(mask)
    return base.resize((w, h), resample=Image.Resampling.LANCZOS)


TITLEBAR_STYLES: dict[str, dict] = {
    "crimson": {
        "unavailable": ((44, 24, 24), (26, 14, 15), (78, 52, 50), (96, 68, 64)),
        "can_start":   ((126, 44, 34), (82, 26, 22), BRASS, BRASS_BRIGHT),
        "completed":   ((106, 36, 28), (64, 22, 18), (238, 206, 138), (248, 228, 178)),
    },
    "imperial": {
        "unavailable": ((38, 34, 28), (22, 20, 17), (76, 68, 54), (96, 86, 68)),
        "can_start":   ((96, 74, 40), (56, 42, 24), BRASS, BRASS_BRIGHT),
        "completed":   ((86, 68, 36), (48, 38, 20), (242, 212, 142), (252, 232, 182)),
    },
    "republic": {
        "unavailable": ((28, 36, 44), (17, 22, 28), (62, 74, 84), (82, 94, 104)),
        "can_start":   ((44, 72, 96), (26, 44, 62), BRASS, BRASS_BRIGHT),
        "completed":   ((38, 66, 84), (22, 42, 54), (236, 208, 144), (248, 228, 180)),
    },
    "vanguard": {
        "unavailable": ((34, 36, 36), (20, 22, 22), (68, 72, 70), (88, 92, 90)),
        "can_start":   ((64, 68, 64), (38, 42, 40), (218, 172, 98), (238, 198, 128)),
        "completed":   ((54, 64, 56), (30, 40, 34), (236, 204, 136), (248, 226, 174)),
    },
}


def make_style_titlebar(style: str, state: str, seed: int) -> Image.Image:
    w, h = 164, 54
    top_rgb, bot_rgb, border_rgb, hi_rgb = TITLEBAR_STYLES[style][state]
    im = _vertical_grad_rgba(w, h, top_rgb, bot_rgb, seed=seed, sigma=1.15)
    d = ImageDraw.Draw(im)

    # Dark top/bottom architectural header grooves (preserving subtle translucent groove at y=4)
    d.rectangle((0, 0, w - 1, h - 1), outline=_rgba((10, 14, 18)))
    d.rectangle((1, 1, w - 2, h - 2), outline=_rgba(border_rgb))
    d.line((2, 2, w - 3, 2), fill=_rgba(hi_rgb))
    d.line((2, h - 3, w - 3, h - 3), fill=_rgba(_mix(bot_rgb, (0, 0, 0), 0.45)))

    if state == "unavailable":
        # Muted matte recess
        d.rectangle((3, 5, w - 4, h - 5), outline=_rgba(_mix(top_rgb, (0, 0, 0), 0.25)))
    elif state == "can_start":
        # High-contrast brass bevel + luminous top sheen + side accent pips
        d.rectangle((2, 2, w - 3, h - 3), outline=_rgba(border_rgb))
        d.line((6, 4, w - 7, 4), fill=_rgba(hi_rgb, 210))
        d.line((6, h - 4, w - 7, h - 4), fill=_rgba(border_rgb))
        for sx in (6, w - 7):
            d.rectangle((sx - 1, 16, sx + 1, h - 17), fill=_rgba(hi_rgb))
    else:  # completed
        # Double gilded embossed frame + corner laurel diamonds
        d.rectangle((2, 2, w - 3, h - 3), outline=_rgba(hi_rgb))
        d.rectangle((4, 4, w - 5, h - 5), outline=_rgba(border_rgb))
        d.line((6, h - 3, w - 7, h - 3), fill=_rgba(hi_rgb))
        for cx, cy in ((8, 8), (w - 9, 8), (8, h - 9), (w - 9, h - 9)):
            d.polygon([(cx, cy - 3), (cx + 3, cy), (cx, cy + 3), (cx - 3, cy)], fill=_rgba(hi_rgb))

    # Preserve subtle notched outer 1px corners
    for px, py in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        im.putpixel((px, py), (10, 14, 18, 0))
    return im


def make_category_header_526x67(seed: int) -> Image.Image:
    w, h = 526, 67
    im = _vertical_grad_rgba(w, h, (35, 54, 65), NAVY_DEEP, seed=seed, sigma=1.15)
    d = ImageDraw.Draw(im)

    # Subtle warm archival vignette on right third
    arr = np.array(im, dtype=np.float32)
    xs = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    glow = np.clip((xs - 0.55) / 0.45, 0.0, 1.0) * 10.0
    arr[:, :, 0] += glow * 1.1
    arr[:, :, 1] += glow * 0.75
    arr[:, :, 2] += glow * 0.35
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGBA")
    d = ImageDraw.Draw(im)

    # Crisp brass/bronze archival border & filigree rules
    d.rectangle((0, 0, w - 1, h - 1), outline=_rgba((10, 15, 19)))
    d.rectangle((1, 1, w - 2, h - 2), outline=_rgba(BRONZE))
    d.line((2, 2, w - 3, 2), fill=_rgba(STEEL_HI))
    d.line((2, h - 4, w - 3, h - 4), fill=_rgba(BRASS_BRIGHT))
    d.line((2, h - 3, w - 3, h - 3), fill=_rgba(BRASS))
    d.line((12, 6, w - 13, 6), fill=_rgba((64, 80, 88)))
    # Subtle geometric brass corner brackets & archival endcaps
    for x0, x1 in ((4, 16), (w - 17, w - 5)):
        d.line((x0, 4, x1, 4), fill=_rgba(BRASS))
        d.line((x0, h - 6, x1, h - 6), fill=_rgba(BRONZE))
    for rx in (w - 64, w - 56, w - 48):
        d.line((rx, 10, rx - 14, h - 11), fill=_rgba(BRONZE, 110), width=1)
    for px, py in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        im.putpixel((px, py), (10, 15, 19, 0))
    return im


def make_decision_category_header_516x53(seed: int) -> Image.Image:
    w, h = 516, 53
    # Match original exact inset geometry (x=6..513, y=6..49) with soft drop shadow
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    x0, y0, x1, y1 = 6, 6, 513, 48
    # Soft archival drop shadow
    d.rectangle((x0 + 1, y0 + 2, x1 + 1, y1 + 3), fill=_rgba((6, 10, 13), 120))
    d.rectangle((x0, y0 + 1, x1, y1 + 2), fill=_rgba((8, 13, 17), 180))

    inner = _vertical_grad_rgba(x1 - x0 + 1, y1 - y0 + 1, (36, 55, 66), NAVY_DEEP, seed=seed, sigma=1.1)
    im.paste(inner, (x0, y0))
    d = ImageDraw.Draw(im)

    d.rectangle((x0, y0, x1, y1), outline=_rgba(BRONZE))
    d.line((x0 + 1, y0 + 1, x1 - 1, y0 + 1), fill=_rgba(STEEL_HI))
    d.line((x0 + 1, y1 - 2, x1 - 1, y1 - 2), fill=_rgba(BRASS_BRIGHT))
    d.line((x0 + 1, y1 - 1, x1 - 1, y1 - 1), fill=_rgba(BRASS))
    # Subtle brass rivets at header left/right margins
    _draw_rivet(d, x0 + 5, (y0 + y1) // 2)
    _draw_rivet(d, x1 - 5, (y0 + y1) // 2)
    return im


# =====================================================================
# Asset Registry & Serialization
# =====================================================================

class AssetSpec:
    def __init__(
        self,
        rel_path: str,
        size: tuple[int, int],
        fmt: str,
        builder: Callable[[], Image.Image],
        pixel_format: str | None = None,
    ) -> None:
        self.rel_path = rel_path
        self.size = size
        self.fmt = fmt
        self.builder = builder
        self.pixel_format = pixel_format

    @property
    def path(self) -> Path:
        return MOD_GFX / self.rel_path

    def render_bytes(self) -> tuple[bytes, tuple[int, int]]:
        im = self.builder()
        if im.mode != "RGBA":
            im = im.convert("RGBA")
        if im.size != self.size:
            raise ValueError(f"{self.rel_path}: expected {self.size}, got {im.size}")
        buf = io.BytesIO()
        if self.fmt == "PNG":
            im.save(buf, format="PNG", optimize=True, compress_level=9)
        elif self.fmt == "DDS":
            if self.pixel_format:
                im.save(buf, format="DDS", pixel_format=self.pixel_format)
            else:
                im.save(buf, format="DDS")
        else:
            raise ValueError(f"Unsupported format: {self.fmt}")
        return with_length_field(buf.getvalue()), im.size


def build_asset_specs() -> list[AssetSpec]:
    specs: list[AssetSpec] = [
        # Workstream A — Cabinet kit (7)
        AssetSpec("DHGE_redux/DHGE_d_cabinet_panel.png", (128, 128), "PNG",
                  lambda: make_panel(128, 128, NAVY_DEEP, 6901)),
        AssetSpec("DHGE_redux/DHGE_d_cabinet_header.png", (128, 24), "PNG",
                  lambda: make_header(128, 24, (36, 56, 68), NAVY_DEEP, 6902)),
        AssetSpec("DHGE_redux/DHGE_d_cabinet_slot.png", (64, 76), "PNG",
                  lambda: make_slot(64, 76, 6903)),
        AssetSpec("DHGE_redux/DHGE_d_cabinet_plaque.png", (128, 20), "PNG",
                  lambda: make_plaque(128, 20, 6904)),
        AssetSpec("DHGE_redux/DHGE_d_cabinet_btn.png", (96, 28), "PNG",
                  lambda: make_btn(96, 28, (50, 70, 80), (26, 40, 48), False, 6905)),
        AssetSpec("DHGE_redux/DHGE_d_cabinet_btn_accent.png", (96, 28), "PNG",
                  lambda: make_btn(96, 28, (162, 66, 50), BURGUNDY, True, 6906)),
        AssetSpec("DHGE_redux/DHGE_redux_topbar_btn.png", (94, 31), "PNG",
                  lambda: make_topbar_btn(94, 31, 6907)),
        # Workstream A — Econ kit (5)
        AssetSpec("DHGE_redux/DHGE_d_econ_panel.png", (128, 128), "PNG",
                  lambda: make_panel(128, 128, (23, 36, 40), 6911)),
        AssetSpec("DHGE_redux/DHGE_d_econ_header.png", (128, 24), "PNG",
                  lambda: make_header(128, 24, (44, 60, 62), (22, 34, 38), 6912)),
        AssetSpec("DHGE_redux/DHGE_d_econ_btn.png", (96, 28), "PNG",
                  lambda: make_btn(96, 28, (54, 72, 74), (28, 41, 45), False, 6913)),
        AssetSpec("DHGE_redux/DHGE_d_econ_btn_accent.png", (96, 28), "PNG",
                  lambda: make_btn(96, 28, (158, 74, 46), (94, 40, 24), True, 6914)),
        AssetSpec("DHGE_redux/DHGE_d_econ_ledger.png", (112, 44), "PNG",
                  lambda: make_econ_ledger(112, 44, 6915)),
        # Workstream A — SSR kit (4)
        AssetSpec("DHGE_redux/DHGE_d_ssr_panel.png", (128, 128), "PNG",
                  lambda: make_panel(128, 128, (27, 32, 38), 6921)),
        AssetSpec("DHGE_redux/DHGE_d_ssr_header.png", (128, 24), "PNG",
                  lambda: make_header(128, 24, (64, 36, 36), (32, 22, 25), 6922)),
        AssetSpec("DHGE_redux/DHGE_d_ssr_btn.png", (96, 28), "PNG",
                  lambda: make_btn(96, 28, (56, 66, 74), (30, 38, 45), False, 6923)),
        AssetSpec("DHGE_redux/DHGE_d_ssr_btn_accent.png", (96, 28), "PNG",
                  lambda: make_btn(96, 28, (164, 52, 44), (96, 24, 22), True, 6924)),
    ]

    # Workstream B — 20 Country/Regime Theme Banners x 2 (40 PNGs)
    for slug in THEME_SLUGS:
        specs.append(
            AssetSpec(
                f"DHGE_themes/DHGE_theme_pol_{slug}.png",
                (268, 32),
                "PNG",
                lambda s=slug: make_theme_banner(s, 268, 32, 101),
            )
        )
        specs.append(
            AssetSpec(
                f"DHGE_themes/DHGE_theme_hub_{slug}.png",
                (236, 28),
                "PNG",
                lambda s=slug: make_theme_banner(s, 236, 28, 202),
            )
        )

    # Workstream C — Focus Node State Hierarchy & Decision Headers (17 files)
    for idx, state in enumerate(("unavailable", "can_start", "completed")):
        specs.append(
            AssetSpec(
                f"focus_{state}_bg.dds",
                (164, 54),
                "DDS",
                lambda st=state, sd=7000 + idx: make_focus_bg(st, sd),
                pixel_format="DXT5",
            )
        )

    for s_idx, style in enumerate(("crimson", "imperial", "republic", "vanguard")):
        for st_idx, state in enumerate(("unavailable", "can_start", "completed")):
            specs.append(
                AssetSpec(
                    f"DHGE_titlebars/DHGE_style_{style}_{state}.png",
                    (164, 54),
                    "PNG",
                    lambda sy=style, st=state, sd=7100 + s_idx * 10 + st_idx: make_style_titlebar(sy, st, sd),
                )
            )

    specs.append(
        AssetSpec(
            "category_header.dds",
            (526, 67),
            "DDS",
            lambda: make_category_header_526x67(7201),
            pixel_format=None,  # preserve original 32-bit uncompressed RGBA DDS format
        )
    )
    specs.append(
        AssetSpec(
            "decisionview/category_header_bg.dds",
            (516, 53),
            "DDS",
            lambda: make_decision_category_header_516x53(7202),
            pixel_format="DXT5",
        )
    )
    return specs


def run_build() -> int:
    specs = build_asset_specs()
    total_bytes = 0
    for spec in specs:
        data, _ = spec.render_bytes()
        spec.path.parent.mkdir(parents=True, exist_ok=True)
        spec.path.write_bytes(data)
        total_bytes += len(data)
    print(f"Generated {len(specs)} UI overhaul assets ({total_bytes:,} bytes / {total_bytes / 1024:.1f} KB)")
    if total_bytes >= BUDGET_BYTES:
        print(f"ERROR: byte budget exceeded ({total_bytes} >= {BUDGET_BYTES})", file=sys.stderr)
        return 1
    return 0


def run_check() -> int:
    specs = build_asset_specs()
    errors: list[str] = []
    total_bytes = 0
    for spec in specs:
        p = spec.path
        if not p.is_file():
            errors.append(f"MISSING: {spec.rel_path}")
            continue
        disk_bytes = p.read_bytes()
        total_bytes += len(disk_bytes)
        try:
            with Image.open(p) as im:
                if im.size != spec.size:
                    errors.append(f"SIZE MISMATCH: {spec.rel_path} is {im.size}, expected {spec.size}")
                if im.format != spec.fmt:
                    errors.append(f"FORMAT MISMATCH: {spec.rel_path} is {im.format}, expected {spec.fmt}")
        except Exception as exc:
            errors.append(f"UNREADABLE: {spec.rel_path}: {exc}")
            continue
        expected_bytes, _ = spec.render_bytes()
        if hashlib.sha256(disk_bytes).hexdigest() != hashlib.sha256(expected_bytes).hexdigest():
            errors.append(f"DRIFT: {spec.rel_path} does not match deterministic generator output")

    if total_bytes >= BUDGET_BYTES:
        errors.append(f"BUDGET EXCEEDED: {total_bytes} bytes >= {BUDGET_BYTES} bytes")

    if errors:
        for e in errors:
            print(f"FAIL: {e}", file=sys.stderr)
        return 1

    print(f"OK: {len(specs)} UI overhaul assets verified (0 drift, {total_bytes:,} bytes / {total_bytes / 1024:.1f} KB < 1.0 MB)")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build or check v6.9.0 UI Overhaul Phase 1 art assets.")
    parser.add_argument("--check", action="store_true", help="Verify existing assets against deterministic output.")
    args = parser.parse_args(argv)
    return run_check() if args.check else run_build()


if __name__ == "__main__":
    raise SystemExit(main())
